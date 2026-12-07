"""The mark recorded, and a work's writes scored from it (ADR-0394 §3:3 to §3:5, ADR-0393 §4:3).

ADR-0393 §4:4 ends only where the cut's mode and the send check's both decide
(:func:`~ai_assistant.orchestration.mark_recording.mark_recorded`, ADR-0394 §3:4, ADR-0396
§8:2), and the engine hands that one answer to each work's state at admission. While it
holds, every score a work's write reads off its state is its home's people, exactly as
before, and no shown and no mark is written. Once it has ended, each record a work writes
takes the mark then (§4:3), a message the work sends the mark alone (ADR-0412 §6:1), or
the place's audience on a yes (ADR-0396 §8:3's last limb, ADR-0412 §5:5), a task and a
request record the work's mark (ADR-0394 §3:5), each run records its shown, and the
episode's processing record its mark after each run that follows the cut and at freezing
(§3:3). A work with no floor has no mark, and its writes stay as they were.
"""

from __future__ import annotations

from typing import Final

import pytest
from story_support import AT
from test_cut import ANYONE, NO_ONE, OWNER, WORDS, _joined, _stories, _version

from ai_assistant.core.types import (
    ActivationDigest,
    ChannelInput,
    DigestOutcome,
    LabelKind,
    NewConversation,
    PeopleSet,
    Placement,
    PlacementSetter,
    PlanningLabel,
    PlanningRound,
    RecordHome,
    TextChannelPayload,
    WholeTextReply,
    home_people,
    home_score,
    reach_score,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    CutMode,
    counted_run,
    handed_digest,
    handed_round,
    handed_understanding,
)
from ai_assistant.orchestration.mark_recording import mark_recorded
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.testing import FakeMemoryStore
from ai_assistant.testing.parties import OWNER_SENDER

pytestmark = pytest.mark.anyio

WORK_ID: Final = "4f0c2a8e-6b1d-4e3a-9c5f-7d2e8b1a3c60"
HOME: Final = RecordHome.owners()
PERSONS_HOME: Final = RecordHome.person("owner")
ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)
ANYONES_MESSAGE: Final = Block(kind=BlockKind.MESSAGE, people=ANYONE)
OWNERS_EPISODE: Final = Block(kind=BlockKind.EPISODE, people=OWNER)
OWNERS_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=OWNER)
OWNERS_NOTE: Final = Block(kind=BlockKind.NOTE, people=OWNER)
NO_ONES_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=NO_ONE)
#: Owner-scored as a write's rule sets it, at the work's one clock reading.
OWNERS_SCORE: Final = Placement(reach=OWNER, set_by=PlacementSetter.DERIVED, set_at=AT)


def _work(*labels: PeopleSet, recorded: bool) -> ActivationState:
    """A work admitted with ``labels`` as its input's, its mark recorded or not."""
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_SENDER,),
        labels=labels,
        records_mark=recorded,
    )
    state.started_at = AT
    return state


async def _first_pass(state: ActivationState, *blocks: Block) -> None:
    """A first pass as the engine runs it: the blocks kept as its model is handed them,
    its version recorded, then the cut taken (ADR-0394 §3:1, §4:1)."""
    handed_understanding(state, 1, blocks)
    state.understood(_version(1), limit=8)
    sight = state.sight
    assert sight is not None
    await counted_run(
        state,
        _version(1),
        blocks,
        counting=False,
        stories=_stories().bound(sight),
        memory=FakeMemoryStore(now=lambda: AT).bound(sight),
    )
    assert state.taken_cut is not None


def _written(state: ActivationState) -> PeopleSet | None:
    """The mark an open write records (ADR-0417 §9: the processing record keeps none)."""
    return state.written_mark


def _frozen(state: ActivationState) -> PeopleSet | None:
    """The mark the freezing write scores the episode at (ADR-0417 §9)."""
    return state.frozen_mark


def _round(round_id: str, *, follows: str | None = None) -> PlanningRound:
    return PlanningRound(id=round_id, follows=follows, recorded_at=AT, score=reach_score(None))


def _digest(result: str | None, *, shown: PeopleSet | None = None) -> ActivationDigest:
    return ActivationDigest(
        result=result,
        question="when?",
        outcome=DigestOutcome.ANSWERED,
        recorded_at=AT,
        score=reach_score(shown),
    )


# --- the one answer (ADR-0394 §3:4, ADR-0396 §8:2) ----------------------------------------


@pytest.mark.parametrize(
    ("cut", "send_check", "ended"),
    [
        (CutMode.COUNT, SendCheckMode.COUNT, False),
        (CutMode.DECIDE, SendCheckMode.COUNT, False),
        (CutMode.COUNT, SendCheckMode.DECIDE, False),
        (CutMode.DECIDE, SendCheckMode.DECIDE, True),
    ],
)
def test_section_4_4_ends_only_where_both_modes_decide(
    cut: CutMode, send_check: SendCheckMode, *, ended: bool
) -> None:
    assert mark_recorded(cut, send_check) is ended


# --- a work's write: today's while §4:4 holds, the mark once it has ended (ADR-0393 §4:3) --


@pytest.mark.parametrize("mark", [ANYONE, OWNER], ids=["anyone", "owner"])
def test_while_section_4_4_holds_every_write_is_scored_for_its_home_s_people(
    mark: PeopleSet,
) -> None:
    """Pinned against ``home_score``: whatever the mark, the score is today's."""
    state = _work(ANYONE, recorded=False)
    handed_understanding(state, 1, (Block(kind=BlockKind.MEMORY, people=mark),))
    assert state.mark == mark, "the mark is kept, whatever is recorded"

    assert state.recorded_mark is None
    assert state.score_for(HOME) == home_score(HOME, at=AT)
    assert state.score_at(PERSONS_HOME, AT) == home_score(PERSONS_HOME, at=AT)
    assert state.sent_score(HOME, OWNER) == home_score(HOME, at=AT)
    assert state.sent_score(HOME, ANYONE, on_a_yes=True) == home_score(HOME, at=AT)
    assert state.mark_for(PERSONS_HOME) == home_people(PERSONS_HOME)


def test_once_section_4_4_has_ended_a_work_s_write_takes_its_mark_then() -> None:
    state = _work(ANYONE, recorded=True)
    handed_understanding(state, 1, (ANYONES_INPUT, ANYONES_MESSAGE))

    assert state.score_for(HOME) == Placement(), "an anyone mark scores the write anyone"
    assert state.mark_for(PERSONS_HOME) == ANYONE

    handed_round(state, "round:1", (OWNERS_NOTE,))

    assert state.score_for(HOME) == OWNERS_SCORE, "and narrows with every run kept"
    assert state.score_at(HOME, AT) == OWNERS_SCORE
    assert state.mark_for(PERSONS_HOME) == OWNER


def test_a_message_the_work_sends_takes_its_mark_alone() -> None:
    """ADR-0412 §6:1, superseding ADR-0396 §8:3 and ADR-0372 §3:2 there: the work's mark,
    not met with the place's audience, set by the write's rule."""
    state = _work(ANYONE, recorded=True)
    handed_understanding(state, 1, (ANYONES_INPUT,))

    assert state.sent_score(HOME, OWNER) == Placement(), "anyone's mark, the owner's chat"
    assert state.sent_score(HOME, ANYONE) == Placement(), "anyone's mark, an unbounded place"

    handed_round(state, "round:1", (NO_ONES_MEMORY,))
    no_ones = Placement(reach=NO_ONE, set_by=PlacementSetter.DERIVED, set_at=AT)
    assert state.sent_score(HOME, OWNER) == no_ones


def test_a_message_sent_on_a_yes_beyond_its_mark_takes_the_place_s_audience() -> None:
    """ADR-0396 §8:3's last limb: the place's audience, and the mark stays as it was."""
    state = _work(OWNER, recorded=True)
    handed_understanding(state, 1, (NO_ONES_MEMORY,))
    assert state.mark == NO_ONE

    assert state.sent_score(HOME, OWNER, on_a_yes=True) == OWNERS_SCORE
    assert state.sent_score(HOME, ANYONE, on_a_yes=True) == Placement()
    assert state.mark == NO_ONE, "a yes widens no mark"
    assert state.score_for(HOME) == Placement(
        reach=NO_ONE, set_by=PlacementSetter.DERIVED, set_at=AT
    )


def test_a_work_whose_input_records_no_label_writes_at_its_derived_mark() -> None:
    """ADR-0431 §3:1: a pass whose input records no label has the floor anyone, so a mark
    of anyone, and §4:3 gives its writes that mark, as a work whose input is labelled
    anyone, in place of the home's own score."""
    state = _work(recorded=True)
    handed_understanding(state, 1, (ANYONES_INPUT,))
    assert state.floor == ANYONE
    assert state.mark == ANYONE

    assert state.score_for(HOME) == Placement()
    assert state.sent_score(HOME, ANYONE, on_a_yes=True) == Placement()
    assert state.mark_for(PERSONS_HOME) == ANYONE
    state.understood(_version(1), limit=8)
    # ADR-0417 §9: a run's shown is its score's reach, anyone included (as ADR-0431 §3:1).
    assert state.understanding[0].shown == ANYONE, "a run's shown is written all the same"
    assert _written(state) is None
    assert _frozen(state) is None


def test_a_joined_input_narrows_the_score_of_every_later_write() -> None:
    state = _work(ANYONE, recorded=True)
    handed_understanding(state, 1, (ANYONES_INPUT,))
    assert state.score_for(HOME) == Placement()

    state.take_inputs((_joined(OWNER),), merged=())

    assert state.score_for(HOME) == OWNERS_SCORE
    assert state.mark_for(PERSONS_HOME) == OWNER


# --- each run's shown (ADR-0394 §3:2, §3:3) -----------------------------------------------


def test_while_section_4_4_holds_no_shown_is_written() -> None:
    state = _work(ANYONE, recorded=False)
    handed_understanding(state, 1, (OWNERS_EPISODE,))
    state.understood(_version(1), limit=8)
    handed_round(state, "round:1", (OWNERS_NOTE,))
    state.recorded_round(_round("round:1"), ())
    handed_digest(state, "recall", (OWNERS_MEMORY,))
    state.recorded_digest(_digest(None, shown=OWNER), ())

    # ADR-0417 §9: no shown written is a shown of anyone, derived from the run's score.
    record = state.open_processing()
    assert [one.shown for one in record.understanding] == [ANYONE]
    assert [one.shown for one in record.rounds] == [ANYONE]
    assert [one.shown for one in record.digests] == [ANYONE]


def test_each_understanding_version_records_its_own_run_s_shown() -> None:
    state = _work(ANYONE, recorded=True)
    handed_understanding(state, 1, (ANYONES_INPUT, ANYONES_MESSAGE))
    state.understood(_version(1), limit=8)
    handed_understanding(state, 2, (ANYONES_INPUT, OWNERS_EPISODE))
    state.understood(_version(2), limit=8)

    # ADR-0417 §9: a run's shown is its score's reach, anyone included.
    assert [one.shown for one in state.understanding] == [ANYONE, OWNER]


def test_a_round_s_shown_takes_in_the_exchange_its_model_is_handed() -> None:
    """Each round's model is handed every earlier round's rendering beside its own."""
    state = _work(ANYONE, recorded=True)
    handed_round(state, "round:1", (ANYONES_INPUT,))
    state.recorded_round(_round("round:1"), ())
    handed_round(state, "round:2", (OWNERS_NOTE,))
    state.recorded_round(_round("round:2", follows="round:1"), ())
    handed_round(state, "round:3", (ANYONES_MESSAGE,))
    state.recorded_round(_round("round:3", follows="round:2"), ())

    # ADR-0417 §9: a run's shown is its score's reach, anyone included.
    assert [one.shown for one in state.rounds] == [ANYONE, OWNER, OWNER]


def test_a_digest_keeps_the_shown_digesting_wrote_from_its_own_calls() -> None:
    """Digesting writes each digest's shown from what its own calls handed its model
    (``test_digest_shown``); the state keeps it as written once §4:4 has ended."""
    state = _work(ANYONE, recorded=True)
    label = PlanningLabel(label="R1", kind=LabelKind.RESULT, id="result-1")
    state.recorded_digest(_digest("R1", shown=OWNER), (label,))
    state.recorded_digest(_digest("R1", shown=ANYONE), ())

    # ADR-0417 §9: a run's shown is its score's reach, anyone included.
    assert [one.shown for one in state.digests] == [OWNER, ANYONE]


# --- the processing record's mark (ADR-0394 §3:3) -----------------------------------------


async def test_while_section_4_4_holds_no_mark_is_written() -> None:
    state = _work(ANYONE, recorded=False)
    await _first_pass(state, ANYONES_INPUT)
    handed_round(state, "round:1", (OWNERS_NOTE,))

    assert state.mark == OWNER
    assert _written(state) is None
    assert _frozen(state) is None


async def test_the_mark_is_written_after_each_run_that_follows_the_cut_and_at_freezing() -> None:
    state = _work(ANYONE, recorded=True)
    assert _written(state) is None, "no mark before the cut is taken"
    await _first_pass(state, ANYONES_INPUT)
    assert _written(state) is None, "no run follows the cut yet"
    assert _frozen(state) == ANYONE, "but freezing writes it"

    handed_round(state, "round:1", (ANYONES_MESSAGE,))
    assert _written(state) == ANYONE
    handed_round(state, "round:2", (OWNERS_NOTE,))
    assert _written(state) == OWNER
    assert _frozen(state) == OWNER


async def test_a_join_after_the_cut_narrows_the_mark_written() -> None:
    state = _work(ANYONE, recorded=True)
    await _first_pass(state, ANYONES_INPUT)
    handed_round(state, "round:1", (ANYONES_MESSAGE,))
    assert _written(state) == ANYONE

    state.take_inputs((_joined(OWNER),), merged=())

    assert _written(state) == OWNER


async def test_a_re_run_work_writes_no_mark_the_re_run_would_widen() -> None:
    """ADR-0393 §5:5, ADR-0394 §3:3, §4:4: the first pass's mark is never written; the mark
    written is the second pass's, met afresh from the floor, and agrees with the state's."""
    state = _work(ANYONE, recorded=True)
    # ADR-0412 §4:3: owed on understanding's ask.
    state.asked_narrower()
    await _first_pass(state, ANYONES_INPUT, OWNERS_MEMORY)
    assert state.rerun_owed
    assert state.mark == OWNER
    assert _written(state) is None, "owed, so nothing is written"

    state.rerun_begins()
    handed_understanding(state, 2, (ANYONES_INPUT, ANYONES_MESSAGE))
    state.understood(_version(2), limit=8)

    assert state.mark == ANYONE, "the first pass counts for nothing"
    record = state.open_processing()
    assert _written(state) == state.mark == ANYONE
    # ADR-0417 §9: a run's shown is its score's reach, anyone included.
    assert [one.shown for one in record.understanding] == [OWNER, ANYONE]
    assert state.score_for(HOME) == Placement()
    assert _frozen(state) == ANYONE


async def test_a_work_that_never_re_ran_freezes_with_its_first_pass_s_mark() -> None:
    state = _work(ANYONE, recorded=True)
    # ADR-0412 §4:3: owed on understanding's ask.
    state.asked_narrower()
    await _first_pass(state, ANYONES_INPUT, OWNERS_MEMORY)
    assert state.rerun_owed

    assert _frozen(state) == OWNER
