"""A work's say and level kept as composed, deciding nothing (ADR-0395 §5, §6:1, §6:2).

The production root over the hashing embedder: a turn in the owner's chat, run once as the
keeping has it and once with every block a run is shown counted as a stranger's at none.
What each model is shown, each round handed the authorizer and its verdict, and the reply
sent are the same in both (§6:1: nothing decides on these values); only what the work
writes is stored differently (§5:6), and the freeze writes its event (§6:2).

§6:1 is ADR-0395's own build's: from ADR-0397 §7:6's switch, which this root's
:data:`~ai_assistant.app.composition.SAY_CHECK_MODE` makes, ADR-0397's check reads these
values and decides. So the comparison here is made on the root with that one value set back
to counting by hand, as the build before the switch composed it.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_composition_support import REPLY, build_phased, wired_phases
from structlog.testing import capture_logs

from ai_assistant.app import composition
from ai_assistant.core.types import CapabilityResult, Say, Sureness
from ai_assistant.orchestration import cut
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.cut import RAW_RESULT_CLASS, RAW_RESULT_DECLARES
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.person_calls import PIN, SET_PROFILE, UNPIN
from ai_assistant.orchestration.said import SAID_COUNTED, UNRULED
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.tools.booking import BOOKING_ACT, BOOKING_AVAILABILITY
from ai_assistant.tools.forecast import FORECAST_READ
from ai_assistant.tools.send_email import EMAIL
from ai_assistant.tools.web_search import WEB_SEARCH

if TYPE_CHECKING:
    from pathlib import Path

    from ai_assistant.core.types import LevelField, SayField, Sight
    from ai_assistant.orchestration.authorizer import RoundAuthorization, RoundToAuthorize

pytestmark = pytest.mark.anyio

#: What differs between two runs of one turn for no reason of the keeping's: ids minted
#: and instants read from the clock, each replaced before two renderings are compared.
_MINTED: Final = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"|\b[0-9a-f]{32}\b"
    r"|\d{4}-\d{2}-\d{2}[T ][0-9:.+]+Z?"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:am|pm)?"
    r"|\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d{1,2} \w{3} \d{4}"
)


def _plain(text: str) -> str:
    return _MINTED.sub("#", text)


async def _turn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, lowered: bool
) -> tuple[dict[str, Any], tuple[SayField, LevelField], list[dict[str, Any]]]:
    """One turn in the owner's chat: what was rendered and decided, what it stored, its event.

    Built with ADR-0397's check counting, as ADR-0395 §6:1 was built (the module's note)."""
    monkeypatch.setattr(composition, "SAY_CHECK_MODE", SayCheckMode.COUNT)
    if lowered:
        monkeypatch.setattr(cut, "said_of", lambda _source: UNRULED)
    handed: list[RoundToAuthorize] = []
    verdicts: list[RoundAuthorization] = []
    authorize = AuthorizingStage.authorize

    async def recording(
        self: AuthorizingStage, given: RoundToAuthorize, *, sight: Sight
    ) -> RoundAuthorization:
        handed.append(given)
        verdict = await authorize(self, given, sight=sight)
        verdicts.append(verdict)
        return verdict

    monkeypatch.setattr(AuthorizingStage, "authorize", recording)
    built = build_phased(tmp_path, monkeypatch)
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        with capture_logs() as logs:
            turn = await built.say("Is the camping trip still on?", conversation)
        answered = await built.answered(conversation)
        stored = await built.stored(turn.address)
    finally:
        await built.engine.aclose()
    assert stored is not None
    seen = {
        "understanding": [
            [_plain(message.content) for message in call.messages] for call in built.model.calls
        ],
        "planning": [_plain(call.exchange.model_dump_json()) for call in built.completer.calls],
        "rounds": [
            (one.mark, one.writes_for, [_plain(repr(call)) for call in one.calls]) for one in handed
        ],
        "verdicts": [_plain(repr(one)) for one in verdicts],
        "answered": answered,
    }
    events = [dict(one) for one in logs if one["event"] == SAID_COUNTED]
    return seen, (stored.say, stored.level), events


async def test_nothing_rendered_called_or_carded_changes_with_the_say_and_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§6:1: every model is shown the same, every call checked the same, the reply sent the
    same; the episode the work writes carries what its state held (§5:6)."""
    kept, kept_said, kept_events = await _turn(tmp_path / "kept", monkeypatch, lowered=False)
    lowered, lowered_said, lowered_events = await _turn(
        tmp_path / "lowered", monkeypatch, lowered=True
    )

    assert kept["answered"] == [REPLY]
    assert kept["understanding"], "understanding's model was asked"
    assert kept["planning"], "planning's model was asked"
    assert kept["rounds"], "a round was handed the authorizer"
    assert lowered == kept
    assert kept_said == (Say.owner(), Sureness.NORMAL)
    # ADR-0407 §5:2: the stranger's block adds anyone's voice and lowers no level.
    assert lowered_said == (Say.owner_with_a_stranger(), Sureness.NORMAL)
    assert [(one["say"], one["context_level"]) for one in kept_events] == [("owner", "normal")]
    assert [(one["say"], one["context_level"]) for one in lowered_events] == [("both", "normal")]


async def test_each_raw_result_s_declaration_is_the_capability_s_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The coordinator's ruling of 2026-12-01: a raw result lowers nothing only where its
    capability declares it holds no outside text, or nothing planning reads (ADR-0306 §2),
    so the table it is read from is each capability's own declaration, as the root wires
    it, and the providers the root wires only when they are configured. A capability that
    came to declare it may carry outside text could not keep lowering nothing."""
    built = build_phased(tmp_path, monkeypatch)
    try:
        wired = await wired_phases(built.engine)._tools.all_tools()
    finally:
        await built.engine.aclose()
    declared: dict[str, set[CapabilityResult]] = {}
    for one in (
        *wired,
        WEB_SEARCH,
        FORECAST_READ,
        BOOKING_AVAILABILITY,
        BOOKING_ACT,
        EMAIL,
        TEXT_CALL,
        SET_PROFILE,
        PIN,
        UNPIN,
    ):
        declared.setdefault(str(one.capability), set()).add(one.result)

    placed = {one for one in RAW_RESULT_CLASS if one in declared}
    assert set(RAW_RESULT_DECLARES) == placed
    assert {one: {RAW_RESULT_DECLARES[one]} for one in placed} == {
        one: declared[one] for one in placed
    }
