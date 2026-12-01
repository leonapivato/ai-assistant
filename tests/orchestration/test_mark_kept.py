"""The mark kept on the activation's state (ADR-0394 §3:1 to §3:3, §3:6).

A run's shown is the meet of its blocks' people
(:attr:`~ai_assistant.orchestration.cut.RunBlocks.shown`); the mark is the work's floor,
met at each join with the joined input's label, met with the shown of every run that
counts (:attr:`~ai_assistant.orchestration.activation_state.ActivationState.mark`). It is
derived from what the state keeps, so it narrows by every run kept and never widens; a
work with no floor has none; and only the re-run's step counts the runs kept before it for
nothing (ADR-0372 §6:8). Nothing here is written to any store.
"""

from __future__ import annotations

from itertools import pairwise
from typing import TYPE_CHECKING, Final

import pytest
from story_support import AT
from structlog.testing import capture_logs
from test_authorizer_send_check import _decided_alike, _email, _Hub
from test_cut import ANYONE, NO_ONE, OWNER, WORDS, _joined, _run, _version, _work

from ai_assistant.core.types import (
    ChannelInput,
    NewConversation,
    PeopleSet,
    TextChannelPayload,
    WholeTextReply,
    people_meet,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.authorizer import Verdict
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    RunBlocks,
    counted_round,
    handed_understanding,
)
from ai_assistant.orchestration.send_check import SEND_CHECK_COUNTED, SendCheckMode
from ai_assistant.testing.parties import OWNER_SENDER

if TYPE_CHECKING:
    from collections.abc import Callable

    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)
ANYONES_MESSAGE: Final = Block(kind=BlockKind.MESSAGE, people=ANYONE)
OWNERS_EPISODE: Final = Block(kind=BlockKind.EPISODE, people=OWNER)
OWNERS_NOTE: Final = Block(kind=BlockKind.NOTE, people=OWNER)
NO_ONES_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=NO_ONE)


def _round(state: ActivationState, run: str, *blocks: Block, briefing: bool = False) -> None:
    counted_round(state, run, blocks, briefing=briefing, counting=False)


# --- a run's shown (§3:2) ---------------------------------------------------------------


def test_a_run_s_shown_is_the_meet_of_its_blocks_people() -> None:
    assert RunBlocks(stage="planning", run="r", blocks=()).shown == ANYONE
    assert RunBlocks(stage="planning", run="r", blocks=(ANYONES_INPUT,)).shown == ANYONE
    assert (
        RunBlocks(stage="planning", run="r", blocks=(ANYONES_INPUT, OWNERS_EPISODE)).shown == OWNER
    )
    assert (
        RunBlocks(stage="understanding", run="1", blocks=(OWNERS_EPISODE, NO_ONES_MEMORY)).shown
        == NO_ONE
    )


# --- the mark (§3:2, §3:3) --------------------------------------------------------------


async def test_the_mark_is_the_floor_where_nothing_narrower_was_shown() -> None:
    wide = _work(ANYONE)
    assert wide.mark == ANYONE, "before any run, the floor"
    await _run(wide, _version(1), (ANYONES_INPUT, ANYONES_MESSAGE))
    _round(wide, "round:1", ANYONES_INPUT, ANYONES_MESSAGE, briefing=True)
    assert wide.mark == ANYONE

    own = _work(OWNER)
    await _run(own, _version(1), (ANYONES_MESSAGE,))
    assert own.mark == OWNER, "never wider than the floor"


@pytest.mark.parametrize("kind", list(BlockKind))
@pytest.mark.parametrize("stage", ["understanding", "planning"])
async def test_each_kind_of_block_narrows_the_mark(kind: BlockKind, stage: str) -> None:
    state = _work(ANYONE)
    block = Block(kind=kind, people=OWNER)
    if stage == "understanding":
        handed_understanding(state, 1, (ANYONES_INPUT, block))
    else:
        _round(state, "round:1", ANYONES_INPUT, block, briefing=True)
    assert state.mark == OWNER


async def test_a_block_scored_no_one_narrows_the_mark_to_no_one() -> None:
    state = _work(ANYONE)
    _round(state, "round:1", OWNERS_EPISODE, NO_ONES_MEMORY, briefing=True)
    assert state.mark == NO_ONE


async def test_a_join_narrows_the_mark_with_its_input_s_label() -> None:
    state = _work(ANYONE)
    await _run(state, _version(1), (ANYONES_INPUT,))
    assert state.mark == ANYONE
    state.take_inputs((_joined(OWNER),), merged=())
    assert state.mark == OWNER


async def test_the_mark_never_widens() -> None:
    """Each step meets it: what it had met stays met, whatever a later run or join shows."""
    state = _work(ANYONE)
    steps: tuple[Callable[[], None], ...] = (
        lambda: handed_understanding(state, 1, (ANYONES_INPUT, OWNERS_EPISODE)),
        lambda: _round(state, "round:1", ANYONES_INPUT, ANYONES_MESSAGE, briefing=True),
        lambda: state.take_inputs((_joined(ANYONE),), merged=()),
        lambda: handed_understanding(state, 2, (ANYONES_INPUT,)),
        lambda: _round(state, "round:2", NO_ONES_MEMORY),
        lambda: _round(state, "round:3", ANYONES_MESSAGE),
        lambda: state.take_inputs((_joined(OWNER),), merged=()),
    )
    marks: list[PeopleSet | None] = [state.mark]
    for step in steps:
        step()
        marks.append(state.mark)
    assert marks == [ANYONE, OWNER, OWNER, OWNER, OWNER, NO_ONE, NO_ONE, NO_ONE]
    for before, after in pairwise(marks):
        assert before is not None
        assert after is not None
        assert people_meet(before, after) == after, "each mark lies within the one before"


def test_a_work_with_no_floor_has_no_mark() -> None:
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: "9b1c3f6e-2f44-4f0f-9d6a-2d1b7c1f4a10",
        senders=(OWNER_SENDER,),
    )
    assert state.floor is None
    handed_understanding(state, 1, (OWNERS_EPISODE,))
    _round(state, "round:1", NO_ONES_MEMORY, briefing=True)
    assert state.mark is None


async def test_an_understanding_run_s_blocks_are_kept_once() -> None:
    """Kept as the model is handed them; the cut, taken after, keeps no second copy."""
    state = _work(ANYONE)
    await _run(state, _version(1), (ANYONES_INPUT, OWNERS_EPISODE))
    assert state.run_blocks == (
        RunBlocks(stage="understanding", run="1", blocks=(ANYONES_INPUT, OWNERS_EPISODE)),
    )
    assert state.taken_cut is not None
    assert state.taken_cut.first_pass == (ANYONES_INPUT, OWNERS_EPISODE)


# --- the re-run's seam (§4:4, ADR-0372 §6:8) ----------------------------------------------


async def test_a_re_run_counts_its_first_pass_for_nothing() -> None:
    state = _work(ANYONE)
    handed_understanding(state, 1, (ANYONES_INPUT, OWNERS_EPISODE))
    assert state.mark == OWNER

    state.rerun_mark()

    assert state.mark == ANYONE, "met afresh from the floor"
    assert state.counted_runs == ()
    assert len(state.run_blocks) == 1, "what was shown stays kept"
    handed_understanding(state, 2, (ANYONES_INPUT,))
    _round(state, "round:1", ANYONES_INPUT, briefing=True)
    assert state.mark == ANYONE
    _round(state, "round:2", OWNERS_NOTE)
    assert state.mark == OWNER, "every run after the re-run counts"


async def test_a_re_run_keeps_the_floor_and_each_join_s_label() -> None:
    state = _work(ANYONE)
    handed_understanding(state, 1, (ANYONES_INPUT,))
    state.take_inputs((_joined(OWNER),), merged=())

    state.rerun_mark()

    assert state.mark == OWNER


# --- handed to the send check (ADR-0396 §4:2, §9:2) ---------------------------------------


async def test_an_email_is_counted_against_the_mark_the_state_keeps_and_runs_as_today() -> None:
    """A wide work shown nothing narrower carries anyone, so its email is inside the mark
    and writes no count; once it is shown the owner's record, the same email is counted
    beyond the mark. Counting, both are asked about by rule exactly as before."""
    state = _work(ANYONE)
    handed_understanding(state, 1, (ANYONES_INPUT,))
    with capture_logs() as wide_logs:
        wide = await _Hub(SendCheckMode.COUNT).authorize(_email(mark=state.mark))
    _round(state, "round:1", ANYONES_INPUT, OWNERS_EPISODE, briefing=True)
    with capture_logs() as narrowed_logs:
        narrowed = await _Hub(SendCheckMode.COUNT).authorize(_email(mark=state.mark))

    assert [one for one in wide_logs if one["event"] == SEND_CHECK_COUNTED] == []
    (event,) = [one for one in narrowed_logs if one["event"] == SEND_CHECK_COUNTED]
    assert (event["send"], event["outcome"], event["another_needs_yes"]) == (
        "email",
        "beyond_the_mark",
        True,
    )
    _decided_alike(wide, narrowed)
    assert [one.verdict for one in wide.verdicts] == [Verdict.NEEDS_YOU]
