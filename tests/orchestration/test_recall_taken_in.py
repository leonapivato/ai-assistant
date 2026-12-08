"""A run of recall is taken into a work's episode from the write at which its say takes it in.

ADR-0435 §2:2: where a re-run episode does not
leave it out, an episode takes a run of recall into its score from the first write at which
the work's say, as the build counts it (ADR-0395 §5:1), takes in what that run showed, and
not before: the moment a run is handed the recall
(:func:`~ai_assistant.orchestration.cut.handed_understanding`, "whether or not the run then
records a version"). Recall's second run is handed to planning's rounds alone
(:func:`~ai_assistant.orchestration.cut.handed_round`; ADR-0308 §2:8, §3), so it is taken
in from the first round handed after it. A re-run episode still leaves its first pass's
recall out of every write (ADR-0404 §2:1).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from test_activation_writer import _ADDRESS, _AT, _UUID, Wiring, _drain, _entry
from test_cut import _stories, _version
from test_mark_recorded_episode import _frozen

from ai_assistant.core.errors import UnderstandingError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ActivationRecall,
    BeliefBand,
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    ControllerRule,
    ControllerStage,
    EpisodicMemory,
    MemoryKind,
    Modality,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProcessingReason,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordHome,
    Say,
    Score,
    Stamp,
    Sureness,
    TextChannelPayload,
    UnderstandingOmission,
    Viewers,
    WholeTextReply,
    episode_taken_parts,
)
from ai_assistant.orchestration.activation_state import CaptureFacts, admit_channel
from ai_assistant.orchestration.cut import Block, BlockKind, counted_run, handed_round
from ai_assistant.orchestration.cut import handed_understanding as handed
from ai_assistant.orchestration.said import Said
from ai_assistant.testing import FakeMemoryStore
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.core.types import EpisodeCaptureReport
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)
#: A remembered fact the owner said at ``weak``, seen by the owner alone: what recall read.
LOWERING: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID, viewers=Viewers.named((OWNER_PERSON_ID,)), sureness=Sureness.WEAK
    )
)
#: The block its record is rendered as, its say and level as recorded on it (ADR-0395 §5:3).
LOWERING_BLOCK: Final = Block(
    kind=BlockKind.MEMORY, people=OWNER, said=Said(say=Say.owner(), level=Sureness.WEAK)
)
#: A fact seen by the owner and one entity alone, so its stamp is told apart.
SECOND: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID,
        viewers=Viewers.named((OWNER_PERSON_ID, "entity:second")),
        sureness=Sureness.NORMAL,
    )
)
#: The placement the tree before the format step gave both writes (14a5cad43, probed): the
#: owner alone, derived, its instant not stored.
OWNERS_ALONE: Final = Placement(reach=OWNER, set_by=PlacementSetter.DERIVED)
SECOND_BLOCK: Final = Block(
    kind=BlockKind.MEMORY, people=OWNER, said=Said(say=Say.owner(), level=Sureness.NORMAL)
)


def _found(item_id: str, score: Score) -> ActivationRecall:
    """A run of recall that kept one remembered fact, read as ``score``."""
    item = RecalledItem(
        kind=MemoryKind.MEMORY,
        id=item_id,
        excerpt="a remembered fact",
        provenance=RecallProvenance.USER,
        standing=BeliefBand.ASSERTED,
        rests_on_recorded_external_content=False,
        found_by=(RecallCue.ACTIVATION_INPUT,),
        score=score,
    )
    return ActivationRecall(
        outcome=RecallOutcome.FOUND, cues=(RecallCue.ACTIVATION_INPUT,), items=(item,)
    )


async def _state(wiring: Wiring) -> ActivationState:
    """The owner's work in their chat, its mark recorded, its input labelled anyone."""
    conversation = await wiring.conversations.start(score=OWNERS_STAMPS)
    state = admit_channel(
        ChannelInput(
            target=ChannelIdentity(channel_type="conversation", instance_id=conversation.id),
            payload=TextChannelPayload(text="  exact request  "),
            context=ChannelContext(),
        ),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _UUID,
        senders=(OWNER_SENDER,),
        labels=(ANYONE,),
        records_mark=True,
    )
    state.facts = CaptureFacts(
        modality=Modality.TEXT, supplied_withheld=False, derived_from_external=False
    )
    return state


def _handed(state: ActivationState) -> tuple[bool, bool, bool]:
    """Which runs of recall the work's say has taken in: first, second, the re-run's."""
    return state.recall_handed, state.second_recall_handed, state.rerun_recall_handed


async def _stored(wiring: Wiring) -> EpisodicMemory:
    stored = await wiring.memory.get(_ADDRESS)
    assert isinstance(stored, EpisodicMemory)
    return stored


async def _recalled(wiring: Wiring, state: ActivationState) -> EpisodicMemory:
    """Recall's first run ends, keeping the lowering fact, and its stage's append is made."""
    state.recall = _found("m-lowering", LOWERING)
    state.stages.append(_entry(ControllerStage.RECALL, ControllerRule.NOT_RECALLED))
    await wiring.append(state)
    return await _stored(wiring)


async def _failed_freeze(wiring: Wiring, state: ActivationState) -> EpisodicMemory:
    """Understanding raised after its run was handed its blocks: the pass fails on it."""
    failure = UnderstandingError("unparseable")
    state.understanding_failed(failure)
    report: EpisodeCaptureReport = await wiring.writer.write(
        state,
        state.processing(_AT, failure),
        payload_limit=1024,
        checked_output=lambda: state.processing(_AT, failure),
        drain=_drain,
    )
    assert report.state == "recorded"
    return await _stored(wiring)


async def test_an_understanding_that_fails_after_being_handed_a_recall_takes_it_in() -> None:
    """The ruling's case: the run was handed the recall, its say took it in at that moment,
    and the run recorded no version. The write made before then (recall's own append)
    takes none of it; the freeze holds the recall's stamps, and derives the say, level,
    home and placement the tree before the format step gave it (head 14a5cad43, probed):
    the owner's say at weak, the owner's home, reached by the owner alone."""
    wiring = Wiring()
    state = await _state(wiring)
    await wiring.admit(state)
    before = await _recalled(wiring, state)

    assert _handed(state) == (False, False, False)
    assert not set(LOWERING.stamps) & set(before.score.stamps), "not before it is handed"
    assert (before.say, before.level, before.home, before.placement) == (
        Say.owner(),
        Sureness.NORMAL,
        RecordHome.owners(),
        OWNERS_ALONE,
    )

    handed(state, 1, (ANYONES_INPUT, LOWERING_BLOCK))
    assert _handed(state) == (True, False, False)
    frozen = await _failed_freeze(wiring, state)

    record = frozen.processing_record
    assert record is not None
    assert record.understanding == ()
    assert record.understanding_omitted is UnderstandingOmission.FAILED
    assert record.reason is ProcessingReason.UNDERSTANDING_FAILED
    assert record.recall == state.recall
    assert set(LOWERING.stamps) <= set(frozen.score.stamps)
    assert (frozen.say, frozen.level, frozen.home) == (
        Say.owner(),
        Sureness.WEAK,
        RecordHome.owners(),
    )
    assert frozen.placement == OWNERS_ALONE


async def test_an_open_write_after_the_handing_takes_the_recall_in() -> None:
    """From the first write at which the say has taken it in: an append made after the run
    was handed, its version not yet recorded, holds the recall's stamps."""
    wiring = Wiring()
    state = await _state(wiring)
    await wiring.admit(state)
    await _recalled(wiring, state)

    handed(state, 1, (ANYONES_INPUT, LOWERING_BLOCK))
    state.stages.append(_entry(ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD))
    await wiring.append(state)
    extended = await _stored(wiring)

    assert set(LOWERING.stamps) <= set(extended.score.stamps)


async def test_recalls_second_run_is_taken_in_from_the_first_round_handed_after_it() -> None:
    """Recall's second run is shown to planning alone (ADR-0308 §2:8, §3): its stage's
    append takes none of it, nor does a later understanding run's handing; the first
    planning round handed after it is when the say takes it in, and every write from
    then holds its stamps."""
    wiring = Wiring()
    state = await _state(wiring)
    await wiring.admit(state)
    await _recalled(wiring, state)
    handed(state, 1, (ANYONES_INPUT, LOWERING_BLOCK))
    state.understood(_version(1), limit=8)
    await wiring.append(state)

    state.recall_second_run = _found("m-second", SECOND)
    state.stages.append(_entry(ControllerStage.RECALL, ControllerRule.UNDERSTOOD_NOT_RECALLED))
    await wiring.append(state)
    appended = await _stored(wiring)
    handed(state, 2, (ANYONES_INPUT,))
    assert _handed(state) == (True, False, False), "understanding never reads the second run"

    handed_round(state, "round:1", (SECOND_BLOCK,))
    assert _handed(state) == (True, True, False)
    state.stages.append(_entry(ControllerStage.PLANNING, ControllerRule.FIRST_ROUND_DUE))
    await wiring.append(state)
    planned = await _stored(wiring)

    assert not set(SECOND.stamps) & set(appended.score.stamps)
    assert set(SECOND.stamps) <= set(planned.score.stamps)
    assert set(LOWERING.stamps) <= set(planned.score.stamps)


async def test_a_second_run_no_round_was_handed_is_never_taken_in() -> None:
    """Where no planning round is handed after it, the build never counts recall's second
    run into the say, so no write takes it in; the record keeps its items' scores."""
    wiring = Wiring()
    state = await _state(wiring)
    await wiring.admit(state)
    await _recalled(wiring, state)
    handed(state, 1, (ANYONES_INPUT, LOWERING_BLOCK))
    state.understood(_version(1), limit=8)
    state.recall_second_run = _found("m-second", SECOND)
    state.stages.end(ControllerRule.NOTHING_DUE, _AT)
    report = await wiring.writer.write(
        state,
        state.processing(_AT, None),
        payload_limit=1024,
        checked_output=lambda: state.processing(_AT, None),
        drain=_drain,
    )
    assert report.state == "recorded"
    frozen = await _stored(wiring)

    assert not set(SECOND.stamps) & set(frozen.score.stamps)
    assert frozen.processing_record is not None
    assert frozen.processing_record.recall_second_run == state.recall_second_run


async def _first_pass_cut(wiring: Wiring, state: ActivationState, *blocks: Block) -> None:
    """Its first pass's version recorded, then the cut, then the stage's end appended.

    Production's order (``_recorded_and_cut`` in ``orchestration/engine.py``): the cut is
    taken on the recorded version and a re-run it finds owed is kept
    (:meth:`~ai_assistant.orchestration.activation_state.ActivationState.rerun_found`)
    before the stage's end is appended, so no write is made between the recall's handing
    and the cut (ADR-0435 §2's note), and the append it would have made is withheld
    (ADR-0404 §2:3).
    """
    handed(state, 1, blocks)
    state.understood(_version(1), limit=8)
    sight = state.sight
    assert sight is not None
    await counted_run(
        state,
        _version(1),
        blocks,
        counting=False,
        stories=_stories().bound(sight),
        memory=FakeMemoryStore(now=lambda: _AT).bound(sight),
    )
    if state.rerun_owed:
        state.rerun_found()
    await wiring.append(state)


async def test_a_re_run_s_recall_is_taken_in_from_its_second_pass_s_handing_alone() -> None:
    """The re-run's run of recall (ADR-0394 §4:6) is taken in from the second pass's run
    that is handed it; and no write of the re-run episode takes its first pass's recall in
    (ADR-0435 §2:1, ADR-0404 §2:1), though its say took it in at version 1's handing. In
    production's order (the final round's architecture 7 and adversarial 7 on tree
    ``d8db10566bc8``): the cut, then the re-run kept, then the write, so the frozen
    episode's score leaves the first pass's recall and its weak level out, and the
    processing record keeps that recall with its score."""
    wiring = Wiring()
    state = await _state(wiring)
    await wiring.admit(state)
    await _recalled(wiring, state)
    state.asked_narrower()  # ADR-0412 §4:3: the re-run owed on understanding's ask
    await _first_pass_cut(wiring, state, ANYONES_INPUT, LOWERING_BLOCK)
    assert _handed(state) == (True, False, False)
    assert state.rerun_owed
    assert state.episode_withheld
    withheld = await _stored(wiring)
    assert not set(LOWERING.stamps) & set(withheld.score.stamps), "no write in the window"
    state.rerun_begins()
    state.rerun_recalled(_found("m-second", SECOND))
    assert _handed(state) == (True, False, False)

    handed(state, 2, (ANYONES_INPUT, SECOND_BLOCK))
    assert _handed(state) == (True, False, True)
    state.understood(_version(2), limit=8)
    await wiring.append(state)
    frozen = await _frozen(wiring, state)

    record = frozen.processing_record
    assert record is not None
    assert record.recall == state.recall
    assert record.recall is not None
    assert [item.score for item in record.recall.items] == [LOWERING]
    assert set(SECOND.stamps) <= set(frozen.score.stamps)
    assert not set(LOWERING.stamps) & set(frozen.score.stamps)
    assert (frozen.say, frozen.level) == (Say.owner(), Sureness.NORMAL)
    taken = episode_taken_parts(
        record,
        at_none=False,
        recall_taken=state.recall_handed,
        second_recall_taken=state.second_recall_handed,
        rerun_recall_taken=state.rerun_recall_handed,
    )
    assert SECOND in taken
    assert LOWERING not in taken
