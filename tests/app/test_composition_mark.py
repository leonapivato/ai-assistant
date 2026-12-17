"""The mark kept on the activation's state and handed to the send check, as composed.

ADR-0394 §3:1 to §3:3, ADR-0396 §4:2, §9:4. The root builds the cut and the check of a send
deciding; each work's mark is kept on its state from what each run put in front of its model,
and the phases hand it in with every round they authorize. A reply into the owner's chat is
never beyond its mark, since its audience is its kind's, the owner, and every mark here takes
in the owner (ADR-0396 §4's closing note), so it is sent as before and nothing is counted.
Where a case needs the cut counting, so that no work re-runs, it sets that back by hand.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_composition_support import REPLY, build_phased
from structlog.testing import capture_logs

from ai_assistant.app import composition
from ai_assistant.core.errors import UnderstandingError
from ai_assistant.core.types import PeopleSet, converted_viewers
from ai_assistant.orchestration.activation_state import active_state
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.cut import Block, BlockKind, CutMode
from ai_assistant.orchestration.planning import PlanningStage
from ai_assistant.orchestration.send_check import SEND_CHECK_COUNTED
from ai_assistant.orchestration.understanding import UnderstandingStage
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory, said_support

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from ai_assistant.core.types import Sight
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.authorizer import RoundAuthorization, RoundToAuthorize
    from ai_assistant.orchestration.planning import PlannedRound, PlanningInputs

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()


def _handed(monkeypatch: pytest.MonkeyPatch) -> list[RoundToAuthorize]:
    """Every round the phases hand the authorizer, in the order handed."""
    handed: list[RoundToAuthorize] = []
    authorize = AuthorizingStage.authorize

    async def recording(
        self: AuthorizingStage, given: RoundToAuthorize, *, sight: Sight
    ) -> RoundAuthorization:
        handed.append(given)
        return await authorize(self, given, sight=sight)

    monkeypatch.setattr(AuthorizingStage, "authorize", recording)
    return handed


def _counted(logs: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [one for one in logs if one["event"] == SEND_CHECK_COUNTED]


async def _two_turns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, level: PeopleSet | None
) -> tuple[list[RoundToAuthorize], list[RoundToAuthorize], Sequence[Mapping[str, Any]], list[str]]:
    """Two turns in one chat, its start level set to ``level`` first where one is given."""
    handed = _handed(monkeypatch)
    built = build_phased(tmp_path, monkeypatch)
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        if level is not None:
            await built.engine.set_starting_viewers(
                f"conversation:{conversation}", viewers=converted_viewers(level)
            )
        with capture_logs() as logs:
            await built.say("Is the camping trip still on?", conversation)
            first = list(handed)
            await built.say("And is the canoe booked?", conversation)
        answered = await built.answered(conversation)
    finally:
        await built.engine.aclose()
    return first, handed[len(first) :], logs, answered


async def test_in_a_chat_set_to_anyone_the_mark_stays_anyone_where_no_narrower_record_is_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§3:3, with ADR-0449's row U7 (test-only): in the counting build the work's ``covers``
    bound, the chat's starting privacy, anyone, decides whatever the mode, so the second
    turn's store does not return the earlier reply scored for the owner alone: neither turn
    is shown anything narrower, and both carry anyone. Each reply is sent inside its mark,
    and nothing is counted. On ``main`` the second turn was shown that reply and its mark
    narrowed to the owner; production decides (``test_composition_audience_decides``)."""
    monkeypatch.setattr(composition, "CUT_MODE", CutMode.COUNT)
    first, second, logs, answered = await _two_turns(tmp_path, monkeypatch, level=ANYONE)

    assert answered == [REPLY, REPLY]
    assert first
    assert second
    assert [one.mark for one in (*first, *second)] == [ANYONE] * (len(first) + len(second))
    assert all(one.writes_for == OWNER for one in (*first, *second))
    assert [m.audience for one in (*first, *second) for m in one.call_messages] == [OWNER, OWNER]
    assert logs, "the turns' logs are captured"
    assert _counted(logs) == []


async def test_on_a_hub_where_no_chat_was_set_every_mark_is_the_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A chat at its own level: the floor is the owner, and so is every mark; nothing counted."""
    first, second, logs, answered = await _two_turns(tmp_path, monkeypatch, level=None)

    assert answered == [REPLY, REPLY]
    assert [one.mark for one in (*first, *second)] == [OWNER] * (len(first) + len(second))
    assert logs, "the turns' logs are captured"
    assert _counted(logs) == []


async def test_understanding_meets_the_mark_as_its_model_is_handed_its_rendering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§3:1: by the time understanding's model is asked, the mark has met what its rendering
    shows; and a run that then fails has met it all the same. In a chat set to anyone a
    first pass is shown only what anyone may see (ADR-0412 §3:2), so the second turn's
    understanding asks to look narrower (§4:3), and its second pass, shown a memory scored
    for the owner, fails. The earlier reply and episode are anyone's, as the first work's
    privacy was (§6:1), so nothing else it is shown is narrower."""
    states: list[ActivationState] = []
    marks: list[PeopleSet | None] = []
    understand = UnderstandingStage.understand

    async def asked(self: UnderstandingStage, *args: Any, **kwargs: Any) -> Any:
        state = active_state()
        assert state is not None
        states.append(state)
        marks.append(state.mark)
        if len(states) == 2:  # the second turn's first run asks to look narrower
            sink = kwargs["asked"]
            kwargs["asked"] = lambda _ask: sink(True)
        if len(states) == 3:  # the second turn's second pass fails
            msg = "the reply did not parse"
            raise UnderstandingError(msg)
        return await understand(self, *args, **kwargs)

    monkeypatch.setattr(UnderstandingStage, "understand", asked)
    built = build_phased(tmp_path, monkeypatch)
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        await built.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(ANYONE)
        )
        first = await built.say("Is the camping trip still on?", conversation)
        await built.memory.add(
            memory(
                "m-canoe",
                "The canoe is booked for the camping trip.",
                said_support(first.address),
                placement=OWNERS_SCORE,
            )
        )
        await built.say("And is the canoe booked?", conversation)
    finally:
        await built.engine.aclose()

    assert marks == [ANYONE, ANYONE, OWNER]
    failed = states[2]
    assert failed is states[1]
    assert [one.version for one in failed.understanding] == [1]
    assert [(one.stage, one.run) for one in failed.counted_runs] == [("understanding", "2")]
    assert failed.mark == OWNER


async def test_a_round_s_own_briefing_narrows_the_mark_its_calls_are_checked_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§3:1, point 3 of the lane: a round's blocks are met before any of its calls is
    authorized, as its model is handed them (#3834). Here the first round's briefing is
    made to show one more record, a memory scored for the owner alone, which understanding
    was not shown."""
    entered: list[PeopleSet | None] = []
    plan = PlanningStage.plan

    async def briefed(self: PlanningStage, inputs: PlanningInputs) -> PlannedRound:
        state = active_state()
        assert state is not None
        entered.append(state.mark)
        keep = inputs.handed
        if len(entered) > 1 or keep is None:
            return await plan(self, inputs)
        owners = Block(kind=BlockKind.MEMORY, people=OWNER)

        def handed(run: str, blocks: tuple[Block, ...]) -> None:
            assert keep is not None
            keep(run, (*blocks, owners))

        return await plan(self, replace(inputs, handed=handed))

    monkeypatch.setattr(PlanningStage, "plan", briefed)
    handed = _handed(monkeypatch)
    built = build_phased(tmp_path, monkeypatch)
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        await built.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(ANYONE)
        )
        with capture_logs() as logs:
            await built.say("Is the camping trip still on?", conversation)
        answered = await built.answered(conversation)
    finally:
        await built.engine.aclose()

    assert entered[0] == ANYONE, "before the round, the work had seen nothing narrower"
    assert handed
    assert handed[0].mark == OWNER, "the round's own calls are checked at the narrowed mark"
    assert answered == [REPLY]
    assert _counted(logs) == []
