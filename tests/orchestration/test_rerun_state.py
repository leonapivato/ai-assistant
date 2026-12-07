"""The re-run on the activation's state (ADR-0394 §4:3, §4:4, §4:6).

Whether a work's re-run is owed is read from its cut as it stands and its first pass's
blocks (:attr:`~ai_assistant.orchestration.activation_state.ActivationState.rerun_owed`);
the re-run begins once, replacing every version recorded by then and meeting the mark
afresh from the floor (:meth:`~ai_assistant.orchestration.activation_state.ActivationState.
rerun_begins`); and it is recorded once, when its run of recall ends, beside the first
pass's recall, on the record the episode is written from. A join after the cut is taken
narrows the cut and makes nothing re-run (ADR-0372 §6:6). A work that re-ran is settled
for the waits on it by its second pass's first version (ADR-0349 §7:12, §7:15).
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from story_support import AT
from test_cut import ANYONE, NO_ONE, OWNER, _joined, _run, _version, _work

from ai_assistant.core.types import (
    ActivationRecall,
    ActivationRerun,
    ActivationUnderstanding,
    RecallCue,
    RecallOutcome,
)
from ai_assistant.orchestration.cut import Block, BlockKind, TakenCut, handed_understanding
from ai_assistant.orchestration.matters import settled

if TYPE_CHECKING:
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)
ANYONES_MESSAGE: Final = Block(kind=BlockKind.MESSAGE, people=ANYONE)
OWNERS_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=OWNER)
OWNERS_INPUT: Final = Block(kind=BlockKind.INPUT, people=OWNER)
#: An activation a version may say the input continues.
OLDER: Final = "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
FOUND_NOTHING: Final = ActivationRecall(
    outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
)


# --- whether it is owed (§4:3) ------------------------------------------------------------


async def test_a_re_run_is_owed_where_understanding_asked_and_never_for_a_block_below() -> None:
    """ADR-0412 §3:4: a block below the cut is no ground; §4:3: understanding's ask is."""
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), (ANYONES_INPUT, OWNERS_MEMORY), counting=False)
    assert state.cut == ANYONE
    assert not state.rerun_owed

    asking = _work(ANYONE)
    assert not asking.rerun_owed, "no cut is taken before the first pass's version"
    asking.asked_narrower()
    asking.understood(_version(1), limit=8)
    await _run(asking, _version(1), (ANYONES_INPUT,), counting=False)

    assert asking.rerun_owed


@pytest.mark.parametrize(
    "blocks",
    [
        pytest.param((ANYONES_INPUT, ANYONES_MESSAGE), id="nothing-below"),
        pytest.param((OWNERS_INPUT,), id="its-own-input-is-never-below"),
    ],
)
async def test_no_re_run_is_owed_where_nothing_shown_was_below_the_cut(
    blocks: tuple[Block, ...],
) -> None:
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), blocks, counting=False)

    assert not state.rerun_owed


async def test_a_cut_that_could_not_be_read_owes_no_re_run() -> None:
    """A no-one cut, below which nothing is (``cut.below``)."""
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    state.take_cut(TakenCut(people=NO_ONE, links=1, unread=1, first_pass=(OWNERS_MEMORY,)))

    assert not state.rerun_owed


# --- a join (§4:1, ADR-0372 §6:6) ---------------------------------------------------------


async def test_a_join_never_puts_a_block_of_the_first_pass_below_the_cut() -> None:
    """A join only narrows the cut, and what takes in a cut takes in a narrower one, so a
    work its first pass did not owe a re-run is owed none after a join (§4:3's cut as it
    stands, ADR-0372 §6:6)."""
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), (ANYONES_INPUT, ANYONES_MESSAGE), counting=False)

    for label in (OWNER, NO_ONE):
        state.take_inputs((_joined(label),), merged=())
        assert not state.rerun_owed
    # ADR-0417 §9's note: the joined input's reach of no one comes back its sender alone.
    assert state.cut == OWNER


async def test_a_join_that_narrows_the_cut_makes_nothing_re_run() -> None:
    """A block below the cut owed nothing before the join (ADR-0412 §3:4), and the join,
    which only narrows the cut, owes nothing either."""
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), (ANYONES_INPUT, OWNERS_MEMORY), counting=False)
    assert not state.rerun_owed

    state.take_inputs((_joined(OWNER),), merged=())

    assert state.cut == OWNER
    assert not state.rerun_owed


async def test_after_the_re_run_a_join_narrows_the_cut_and_the_mark_and_re_runs_nothing() -> None:
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), (ANYONES_INPUT, OWNERS_MEMORY), counting=False)
    state.rerun_begins()
    handed_understanding(state, 2, (ANYONES_INPUT,))
    assert state.mark == ANYONE

    state.take_inputs((_joined(OWNER),), merged=())

    assert (state.cut, state.mark) == (OWNER, OWNER)
    assert not state.rerun_owed


# --- the re-run begins once (§4:3, §4:4) --------------------------------------------------


async def test_the_re_run_replaces_every_version_recorded_by_then_and_runs_once() -> None:
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), (ANYONES_INPUT, OWNERS_MEMORY), counting=False)

    assert state.rerun_begins() == 1

    assert state.rerun_replaced == 1
    assert not state.rerun_owed, "it has re-run"
    with pytest.raises(RuntimeError, match="re-runs once"):
        state.rerun_begins()


def test_elided_versions_count_among_those_replaced() -> None:
    """§4:6: elided ones counted (ADR-0276 §7:4)."""
    state = _work(ANYONE)
    for version in (1, 2, 3):
        state.understood(_version(version), limit=2)
    assert (len(state.understanding), state.understanding_elided) == (2, 1)

    assert state.rerun_begins() == 3


def test_no_re_run_begins_before_a_version_is_recorded() -> None:
    with pytest.raises(RuntimeError, match="after its first pass"):
        _work(ANYONE).rerun_begins()


async def test_the_mark_is_met_afresh_from_the_floor_at_the_re_run() -> None:
    """§4:4, ADR-0372 §6:8: the first pass's shown counts for nothing; every run after the
    re-run counts."""
    state = _work(ANYONE)
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), (ANYONES_INPUT, OWNERS_MEMORY), counting=False)
    assert state.mark == OWNER

    state.rerun_begins()

    assert state.mark == ANYONE
    handed_understanding(state, 2, (ANYONES_INPUT, ANYONES_MESSAGE))
    assert state.mark == ANYONE
    handed_understanding(state, 3, (OWNERS_MEMORY,))
    assert state.mark == OWNER


# --- the record (§4:6) --------------------------------------------------------------------


async def test_the_re_run_is_recorded_once_beside_the_first_pass_s_recall() -> None:
    state = _work(ANYONE)
    state.started_at = AT
    first = ActivationRecall(outcome=RecallOutcome.FAILED, cues=(RecallCue.ACTIVATION_INPUT,))
    state.recall = first
    state.understood(_version(1), limit=8)
    await _run(state, _version(1), (ANYONES_INPUT, OWNERS_MEMORY), counting=False)
    assert state.open_processing().rerun is None
    with pytest.raises(RuntimeError, match="recorded once"):
        state.rerun_recalled(FOUND_NOTHING)

    state.rerun_begins()
    assert state.open_processing().rerun is None, "unset until its run of recall ends"
    state.rerun_recalled(FOUND_NOTHING)

    rerun = ActivationRerun(recall=FOUND_NOTHING, replaced=1)
    assert state.rerun == rerun
    assert state.recall == first
    assert state.open_processing().rerun == rerun
    assert state.processing(AT + timedelta(seconds=1), None).rerun == rerun
    with pytest.raises(RuntimeError, match="recorded once"):
        state.rerun_recalled(FOUND_NOTHING)


# --- the waits on a work that re-ran (ADR-0349 §7:12, §7:15) ------------------------------


def _naming(version: int, *continues: str) -> ActivationUnderstanding:
    return _version(version).model_copy(update={"continues": continues})


async def _rerun_naming_an_activation() -> ActivationState:
    """A work whose replaced first version named an activation, re-run."""
    state = _work(ANYONE)
    state.understood(_naming(1, OLDER), limit=8)
    await _run(state, _naming(1, OLDER), (ANYONES_INPUT, OWNERS_MEMORY), counting=False)
    assert not settled(state), "version 1 names an activation, undecided"
    state.rerun_begins()
    return state


async def test_a_work_that_re_ran_is_not_settled_before_its_second_pass_records() -> None:
    """The replaced version takes no takeover decision; the second pass has none yet."""
    state = await _rerun_naming_an_activation()

    assert not settled(state)


async def test_a_work_whose_second_pass_names_an_activation_settles_at_its_decision() -> None:
    state = await _rerun_naming_an_activation()
    state.understood(_naming(2, OLDER), limit=8)
    assert not settled(state), "version 2 names an activation, undecided"

    state.takeovers[2] = []  # the takeover stage's decision

    assert settled(state)
    assert 1 not in state.takeovers  # none for the replaced


async def test_a_work_whose_second_pass_names_none_settles_as_it_records() -> None:
    state = await _rerun_naming_an_activation()

    state.understood(_naming(2), limit=8)

    assert settled(state)


async def test_a_work_that_did_not_re_run_settles_by_its_first_version_as_before() -> None:
    state = _work(ANYONE)
    state.understood(_naming(1, OLDER), limit=8)
    assert not settled(state)
    state.takeovers[1] = []
    assert settled(state)


async def test_a_work_whose_re_run_is_pending_is_not_settled() -> None:
    """ADR-0349 §7:15: a first version naming nothing settles a work, unless its re-run may
    yet be owed or has not begun (ADR-0394 §4:3); the re-run's start leaves it to the second
    pass's version."""
    state = _work(ANYONE)
    state.understood(_naming(1), limit=8)
    assert settled(state), "as before: a first version naming nothing"

    state.rerun_pending = True
    assert not settled(state)
    state.rerun_begins()
    assert not state.rerun_pending
    assert not settled(state), "no second-pass version yet"
    state.understood(_naming(2), limit=8)
    assert settled(state)
