"""What a fetch returns, and digests, counted (ADR-0394 §2:1, §2:4, §6:3).

A call's result and a digest of one are what a fetch returned: the cut never keeps them
back, and a work with no sender's floor does. A raw result's people are reading 5's, by
what its tool is.

The floor keeping's people limb and fetch floor, and their counts, test only a kind no bound
store returns (ADR-0449 §5:1, §5:2; ADR-0457 §2:1), so the cases below keep a digest's
findings back, and a memory is kept back by neither.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from said_support import built, scored
from structlog.testing import capture_logs
from test_cut import ANYONE, NO_ONE, OWNER, _as_logged, _run, _version, _work, _zeros

from ai_assistant.orchestration.cut import (
    RAW_RESULT_CLASS,
    RUN_COUNTED,
    Block,
    BlockKind,
    BlockList,
    RawResult,
    ResultClass,
    RunBlocks,
    counted_digest,
    counted_round,
    fetch_kept_back,
    handed_digest,
    kept_back,
    people_of,
)

if TYPE_CHECKING:
    from ai_assistant.core.types import PeopleSet

pytestmark = pytest.mark.anyio

FETCHED_OWNERS: Final = Block(kind=BlockKind.MEMORY, people=OWNER, fetched=True)
SHOWN_OWNERS: Final = Block(kind=BlockKind.MEMORY, people=OWNER)
#: The owner's findings, of a result's digest and of recall's: a kind no bound store returns.
FETCHED_FINDINGS: Final = Block(kind=BlockKind.EVIDENCE, people=OWNER, fetched=True)
SHOWN_FINDINGS: Final = Block(kind=BlockKind.EVIDENCE, people=OWNER)


# --- reading 5 ----------------------------------------------------------------------------


@pytest.mark.parametrize("capability", ["search_web", "read_forecast", "book_stay"])
def test_a_provider_s_public_result_is_outside_text_anyone_s(capability: str) -> None:
    assert RAW_RESULT_CLASS[capability] is ResultClass.OUTSIDE
    assert people_of(RawResult(capability)) == ANYONE


@pytest.mark.parametrize("capability", ["report_current_time", "send_email", "pin_memory"])
def test_code_s_own_outcome_is_anyone_s(capability: str) -> None:
    assert RAW_RESULT_CLASS[capability] is ResultClass.OWN_OUTCOME
    assert people_of(RawResult(capability)) == ANYONE


def test_a_result_built_from_records_shown_raw_and_an_unplaced_tool_s_are_no_one_s() -> None:
    """Never wider than what is not placed: such a result shows its records by their own
    blocks, and one shown raw, or of a tool no ruling places, counts as no one's."""
    assert people_of(RawResult("search_memories")) == NO_ONE
    assert people_of(RawResult("a_tool_no_ruling_places")) == NO_ONE
    assert people_of(RawResult("")) == NO_ONE


def test_a_result_read_through_a_person_s_account_is_its_home_s_people(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No tool of this build reads a person's account; one that did would be theirs."""
    monkeypatch.setitem(RAW_RESULT_CLASS, "read_mailbox", ResultClass.PERSONS_ACCOUNT)
    assert people_of(RawResult("read_mailbox")) == OWNER


# --- a fetch is never kept back by the cut (§2:4) ----------------------------------------


def test_what_a_fetch_returned_is_kept_back_by_a_floor_and_never_by_a_cut() -> None:
    assert not kept_back(FETCHED_FINDINGS, ANYONE)
    assert kept_back(SHOWN_FINDINGS, ANYONE)
    assert fetch_kept_back(FETCHED_FINDINGS, ANYONE)
    assert not fetch_kept_back(SHOWN_FINDINGS, ANYONE)
    assert not fetch_kept_back(FETCHED_FINDINGS, OWNER)


def test_a_memory_below_the_cut_or_the_floor_is_kept_back_by_neither() -> None:
    """ADR-0449 §5:2: both limbs are removed over a memory, a kind a bound store returns.
    On ``main`` the cut kept the shown one back and the floor the fetched one."""
    assert not kept_back(SHOWN_OWNERS, ANYONE)
    assert not fetch_kept_back(FETCHED_OWNERS, ANYONE)


def test_a_block_list_marks_what_a_fetch_returned() -> None:
    held = BlockList()
    held.add("m-1", BlockKind.MEMORY, scored(OWNER), fetched=True)
    assert held.blocks == (FETCHED_OWNERS,)


@pytest.mark.parametrize("order", [(ANYONE, OWNER), (OWNER, ANYONE)])
def test_a_record_rendered_twice_is_one_block_of_the_meet_of_its_views(
    order: tuple[PeopleSet, PeopleSet],
) -> None:
    """ADR-0394 §2:1, §3:2: never wider than any view of it a run was shown."""
    held = BlockList()
    for people in order:
        held.add("w-1", BlockKind.MEMORY, built(people), fetched=True)
    assert held.blocks == (FETCHED_OWNERS,)


def _counted(logs: list[Any]) -> list[dict[str, Any]]:
    return [_as_logged(one) for one in logs if one["event"] == RUN_COUNTED]


async def test_a_round_s_fetched_blocks_are_never_kept_back_for_a_work_with_a_sender() -> None:
    state = _work(ANYONE)
    await _run(state, _version(1), ())
    with capture_logs() as logs:
        counted_round(state, (SHOWN_FINDINGS, FETCHED_FINDINGS), briefing=True, counting=True)
    (event,) = _counted(logs)
    assert (event["against"], event["blocks"], event["kept"]) == ("cut", 2, _zeros(evidence=1))


async def test_a_work_with_no_sender_counts_its_fetches_against_its_floor() -> None:
    """§2:4: a work with no sender fetches only what is not below its floor."""
    state = _work(ANYONE, senders=())
    await _run(state, _version(1), ())
    with capture_logs() as logs:
        counted_round(state, (SHOWN_FINDINGS, FETCHED_FINDINGS), briefing=True, counting=True)
    cut_event, floor_event = _counted(logs)
    assert (cut_event["against"], cut_event["kept"]) == ("cut", _zeros(evidence=1))
    assert (floor_event["against"], floor_event["bound"]) == ("floor", "anyone")
    assert (floor_event["blocks"], floor_event["kept"]) == (1, _zeros(evidence=1))


async def test_a_digest_is_a_run_of_its_own_kept_and_counted() -> None:
    state = _work(ANYONE, senders=())
    await _run(state, _version(1), ())
    result = Block(kind=BlockKind.RESULT, people=OWNER, fetched=True)
    with capture_logs() as logs:
        handed_digest(state, "result:1", (result,))
        counted_digest(state, (result,), counting=True)
    assert state.run_blocks[-1] == RunBlocks(stage="digesting", run="result:1", blocks=(result,))
    cut_event, floor_event = _counted(logs)
    assert (cut_event["stage"], cut_event["kept"]) == ("digesting", _zeros())
    assert (floor_event["stage"], floor_event["kept"]) == ("digesting", _zeros(result=1))


async def test_recall_s_digest_counts_no_memory_below_the_cut() -> None:
    """ADR-0457 §2:1: recall is no fetch, so what its digest read is counted against the
    cut, and a memory below it is counted as kept by nothing, a kind a bound store returns.
    On ``main`` the count counted it."""
    state = _work(ANYONE)
    await _run(state, _version(1), ())
    with capture_logs() as logs:
        counted_digest(state, (SHOWN_OWNERS,), counting=True)
    (event,) = _counted(logs)
    assert (event["against"], event["kept"]) == ("cut", _zeros())


async def test_a_digest_before_any_cut_or_while_deciding_is_kept_and_not_counted() -> None:
    state = _work(ANYONE)
    with capture_logs() as logs:
        handed_digest(state, "recall", (SHOWN_OWNERS,))
        counted_digest(state, (SHOWN_OWNERS,), counting=True)
    assert _counted(logs) == []
    await _run(state, _version(1), ())
    with capture_logs() as logs:
        handed_digest(state, "recall", (SHOWN_OWNERS,))
        counted_digest(state, (SHOWN_OWNERS,), counting=False)
    assert _counted(logs) == []
    assert [one.stage for one in state.run_blocks] == ["digesting", "understanding", "digesting"]


def test_a_digest_that_handed_nothing_keeps_nothing() -> None:
    state = _work(ANYONE)
    handed_digest(state, "recall", ())
    assert state.run_blocks == ()
