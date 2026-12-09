"""Through the production root: a take's view is the offering work's entry's (reading 3).

The root as it is built, its send check and its cut deciding (ADR-0396 §9:1, ADR-0394
§6:1), over the routed understanding and planning of ``test_phases_matters``: an older work
that has acted on the owner's own chat is offered a newer message there, takes it, and the
offering work ends before its stop record is written. The older's message in the round
after the take is the owner's, people and voice, and is sent: the view its answer came back
with was read while the offering work ran, not after it had ended, which left it unread and
the older's every later record no one's (ADR-0438 §2:3).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import phases_composition_support
import pytest
from phases_composition_support import (
    UNDERSTANDING_INSTRUCTIONS,
    build_phased,
    until,
    wired_phases,
)
from test_phases_answer_first import _answer_and_spawn, _offered, _older_script, _outcome_of
from test_phases_matters import _has
from test_phases_matters import _Planner as _RoutedPlanner
from test_phases_matters import _Understanding as _RoutedUnderstanding

from ai_assistant.core.types import (
    UNKNOWN,
    MessageAuthor,
    PeopleSet,
    derived_placement,
    derived_say,
)
from ai_assistant.orchestration.matters import Matters
from ai_assistant.testing import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from ai_assistant.core.types import Message

pytestmark = pytest.mark.anyio

_OLDER: Final = "remind me about vitamins at 9:30"
_NEWER: Final = "make it 9pm, continues: vitamins"
#: The older's message in the round after the answer's.
_AFTER: Final = "Your reminder stays at 9:30 PM for now."


async def test_a_message_after_a_take_is_the_owners_and_is_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    understanding = _RoutedUnderstanding()

    def routed(messages: Sequence[Message]) -> str:
        """Understanding's call to the routed model; every other call as the suite's."""
        if messages[0].content in UNDERSTANDING_INSTRUCTIONS:
            return understanding._reply(messages)
        return phases_composition_support.REPLY

    monkeypatch.setattr(phases_composition_support, "_reply", routed)
    planner = _RoutedPlanner()
    _older_script(planner, _OLDER, _answer_and_spawn(("9pm", True)))
    built = build_phased(tmp_path, monkeypatch, completer=planner)
    # Its rounds bounded at six, so a round held back for the offer and the answer's fit.
    monkeypatch.setattr(wired_phases(built.engine), "_round_limit", 6)
    matters = built.engine._matters
    seen: list[str] = []
    newer: list[str] = []
    record_stop = Matters.record_stop

    async def ended() -> bool:
        return matters.state_of(newer[0]) is None

    async def stop_probe(self: Matters, activation_id: str, /, **kwargs: Any) -> None:
        if newer and activation_id == newer[0]:
            await until(ended, what="the offering work to end")
            seen.append("ended")
        await record_stop(self, activation_id, **kwargs)

    monkeypatch.setattr(Matters, "record_stop", stop_probe)
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        older = await built.taken_by(conversation, await built.write(conversation, _OLDER))
        await until(_has(planner, _OLDER, 2), what="the older to act and plan again")
        newer.append(await built.taken_by(conversation, await built.write(conversation, _NEWER)))
        await _offered(built, older)  # type: ignore[arg-type]  # the engine is all it reads
        planner.hold(_OLDER)[1].set()
        await until(_has(planner, _OLDER, 5), what="the older's round after the take's")
        await built.idle(conversation)
        messages = await built.messages(conversation)
    finally:
        await built.engine.aclose()

    assert seen == ["ended"], "the premise: the offering work ended before its stop record"
    shown = planner.requests[_OLDER][4].results(4)
    assert _outcome_of(shown, "send_text") == "done"
    (after,) = [
        one for one in messages if one.author is MessageAuthor.ASSISTANT and one.text == _AFTER
    ]
    assert derived_placement(after.score).reach == PeopleSet.owner()
    assert all(one.speaker != UNKNOWN for one in after.score.stamps)
    assert derived_say(after.score) == OWNERS_SAY
