"""A work's episode, scored and marked from its mark once ADR-0393 §4:4 has ended.

ADR-0393 §4:3, ADR-0394 §3:3, §5:1, ADR-0412 §6:1: while §4:4 holds every write of a
work's episode is scored for its home's people and records no mark, exactly as before.
Once it has ended the open episode takes the mark as it stands, each open write meeting the
score the stored record had (ADR-0393 §4:5, for the open writes); and the freezing write
sets the mark at freezing in place of that placeholder, rather than meeting it (ADR-0412
§6:1), ADR-0204's stamp meeting it. An episode whose work re-ran meets in the mark its
first pass held at the finding (ADR-0404 §4:2), while its processing record's mark is the
second pass's, as the state keeps it.

**An open episode is held narrower than anyone** (ADR-0286 §1:3, which stands, and the
type's validator with it): an open write meets the mark with the home's people, so a work
whose mark is anyone writes an open episode scored for its home's people, and freezes it
at anyone.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from test_activation_writer import _ADDRESS, _AT, _UUID, Wiring, _entry, _freeze
from test_cut import _stories, _version

from ai_assistant.core.types import (
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    ControllerRule,
    ControllerStage,
    EpisodicMemory,
    InputSender,
    Modality,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    Say,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
    holders_of,
    home_score,
)
from ai_assistant.orchestration.activation_state import CaptureFacts, admit_channel
from ai_assistant.orchestration.cut import Block, BlockKind, counted_run, handed_round
from ai_assistant.orchestration.cut import handed_understanding as handed
from ai_assistant.testing import FakeMemoryStore
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)
ANYONES_MESSAGE: Final = Block(kind=BlockKind.MESSAGE, people=ANYONE)
OWNERS_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=OWNER)
NO_ONE: Final = PeopleSet.no_one()
NO_ONES_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=NO_ONE)
#: The owner's home's people, set by a write's rule at the admission write's reading.
TODAYS: Final = home_score(RecordHome.owners(), at=_AT)
#: ``TODAYS`` as a stored episode derives it: ADR-0417 §9's note, its instant does not come back.
STORED_TODAYS: Final = TODAYS.model_copy(update={"set_at": None})


async def _state(
    wiring: Wiring,
    *,
    recorded: bool,
    withheld: bool = False,
    labels: tuple[PeopleSet, ...],
    sender: InputSender = OWNER_SENDER,
) -> ActivationState:
    """A conversational work in an anyone-level chat, its mark recorded or not, its input
    sent by ``sender``, the owner unless given."""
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
        senders=(sender,),
        labels=labels,
        records_mark=recorded,
    )
    state.facts = CaptureFacts(
        modality=Modality.TEXT, supplied_withheld=withheld, derived_from_external=False
    )
    state.response = "the complete reply"
    return state


async def _first_pass(wiring: Wiring, state: ActivationState, *blocks: Block) -> None:
    """Its first pass's version, kept, recorded and appended; then the cut taken."""
    handed(state, 1, blocks)
    state.understood(_version(1), limit=8)
    await wiring.append(state)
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


async def _stored(wiring: Wiring) -> EpisodicMemory:
    stored = await wiring.memory.get(_ADDRESS)
    assert isinstance(stored, EpisodicMemory)
    return stored


async def _round(wiring: Wiring, state: ActivationState, *blocks: Block) -> EpisodicMemory:
    handed_round(state, "round:1", blocks)
    state.stages.append(_entry(ControllerStage.PLANNING, ControllerRule.FIRST_ROUND_DUE))
    await wiring.append(state)
    return await _stored(wiring)


async def _frozen(wiring: Wiring, state: ActivationState) -> EpisodicMemory:
    state.stages.end(ControllerRule.NOTHING_DUE, _AT)
    report = await _freeze(wiring, state)
    assert report.state == "recorded"
    return await _stored(wiring)


async def test_while_section_4_4_holds_every_write_is_as_before() -> None:
    """Pinned against ``home_score``: a work shown only anyone's blocks, in a chat set to
    anyone, still writes its home's people at every write, and no shown and no mark."""
    wiring = Wiring()
    state = await _state(wiring, recorded=False, labels=(ANYONE,))
    await wiring.admit(state)
    opened = await _stored(wiring)
    await _first_pass(wiring, state, ANYONES_INPUT)
    extended = await _round(wiring, state, ANYONES_MESSAGE)
    frozen = await _frozen(wiring, state)

    assert state.mark == ANYONE
    assert [one.placement for one in (opened, extended, frozen)] == [STORED_TODAYS] * 3
    assert state.written_mark is None
    assert state.frozen_mark is None
    for one in (opened, extended, frozen):
        assert one.processing_record is not None
        # ADR-0417 §9: no shown written is a shown of anyone, derived from the run's score.
        assert [v.shown for v in one.processing_record.understanding] in ([], [ANYONE])


async def test_once_it_has_ended_an_anyone_mark_s_episode_is_held_then_freezes_at_anyone() -> None:
    """ADR-0412 §6:1: open, the placeholder ADR-0286 §1:3 holds; frozen, the work's privacy."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    opened = await _stored(wiring)
    await _first_pass(wiring, state, ANYONES_INPUT)
    extended = await _round(wiring, state, ANYONES_MESSAGE)
    assert extended.processing_record is not None
    assert state.written_mark == ANYONE
    frozen = await _frozen(wiring, state)

    assert [one.placement for one in (opened, extended)] == [STORED_TODAYS] * 2
    assert frozen.placement == Placement(), "set in place of the placeholder, not met with it"
    assert frozen.processing_record is not None
    assert state.frozen_mark == ANYONE
    # ADR-0417 §9: a run's shown is its score's reach, anyone included.
    assert [one.shown for one in frozen.processing_record.understanding] == [ANYONE]


async def test_a_mark_narrower_than_the_home_s_people_narrows_the_episode() -> None:
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    await _first_pass(wiring, state, ANYONES_INPUT)
    extended = await _round(wiring, state, NO_ONES_MEMORY)
    frozen = await _frozen(wiring, state)

    # ADR-0417 §9's note: the owner's reach of no one comes back the owner alone, and the
    # instant does not come back.
    assert extended.placement == frozen.placement == STORED_TODAYS
    assert frozen.processing_record is not None
    assert state.frozen_mark == NO_ONE


async def test_a_narrower_run_narrows_every_later_write_and_none_widens() -> None:
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    await _first_pass(wiring, state, ANYONES_INPUT)
    extended = await _round(wiring, state, OWNERS_MEMORY)
    frozen = await _frozen(wiring, state)

    owners = Placement(reach=OWNER, set_by=PlacementSetter.DERIVED)
    assert extended.placement == frozen.placement == owners
    assert frozen.processing_record is not None
    assert state.frozen_mark == OWNER


async def test_the_stamp_of_a_withheld_supply_meets_the_frozen_score() -> None:
    """ADR-0394 §5:1's row: the placement an episode is stamped with meets its score."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, withheld=True, labels=(ANYONE,))
    await wiring.admit(state)
    opened = await _stored(wiring)
    await _first_pass(wiring, state, ANYONES_INPUT)
    frozen = await _frozen(wiring, state)

    assert opened.placement == STORED_TODAYS, "an open episode is never anyone's"
    assert frozen.placement == STORED_TODAYS
    assert frozen.processing_record is not None
    assert state.frozen_mark == ANYONE, "the stamp is the score's, not the mark's"


async def test_a_re_run_work_s_episode_keeps_its_first_pass_s_narrowing() -> None:
    """ADR-0404 §4:2: the first pass's mark at the finding is met in, the freezing write's
    included; its processing record's mark is the second pass's, which agrees with the
    state (ADR-0394 §4:4)."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    # ADR-0412 §4:3: owed on understanding's ask.
    state.asked_narrower()
    await _first_pass(wiring, state, ANYONES_INPUT, OWNERS_MEMORY)
    assert state.rerun_owed
    state.rerun_found()  # as the engine does where the mode decides
    assert state.first_pass_mark == OWNER
    first = await _stored(wiring)
    assert first.processing_record is not None
    assert state.written_mark is None, "no mark the re-run would widen"

    state.rerun_begins()
    handed(state, 2, (ANYONES_INPUT, ANYONES_MESSAGE))
    state.understood(_version(2), limit=8)
    await wiring.append(state)
    frozen = await _frozen(wiring, state)

    assert state.mark == ANYONE
    assert frozen.processing_record is not None
    assert state.frozen_mark == ANYONE
    # ADR-0417 §9: a run's shown is its score's reach, anyone included.
    assert [one.shown for one in frozen.processing_record.understanding] == [OWNER, ANYONE]
    assert first.placement.reach == OWNER
    assert frozen.placement.reach == OWNER, "the first pass's mark is met in at freezing"


async def test_a_work_whose_input_records_no_label_freezes_its_episode_at_its_derived_mark() -> (
    None
):
    """ADR-0431 §3:1: a work whose input records no label has the floor anyone, so the
    mark anyone, and its episode freezes at it as an anyone-labelled work's does."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=())
    await wiring.admit(state)
    await _first_pass(wiring, state, ANYONES_INPUT)
    frozen = await _frozen(wiring, state)

    assert state.mark == ANYONE
    assert frozen.placement == Placement()
    assert frozen.processing_record is not None
    assert state.frozen_mark == ANYONE


async def test_a_work_at_none_from_its_start_freezes_at_its_mark_as_built() -> None:
    """The coordinator's rulings on PR #4021 (issuecomment-7496784198), reading 94: a work
    at none from its start (an unidentified sender's, ADR-0368 §3:4) holds no person, so
    each write of its episode is exactly the one it builds. Open, the placeholder ADR-0286
    §1:3 holds, its home's people; frozen, its mark, anyone, set in place of the
    placeholder (ADR-0412 §6:1): exactly the privacy the tree before the format step gave
    each write (head 14a5cad43, probed), the open writes' narrower viewers not kept. Its
    say and level stay a stranger's at none, in the shared things (ADR-0434 §3:1)."""
    wiring = Wiring()
    unidentified = InputSender(person=None, level=Sureness.NONE)
    state = await _state(wiring, recorded=True, labels=(ANYONE,), sender=unidentified)
    await wiring.admit(state)
    opened = await _stored(wiring)
    await _first_pass(wiring, state, ANYONES_INPUT)
    extended = await _round(wiring, state, ANYONES_MESSAGE)
    frozen = await _frozen(wiring, state)

    assert state.episode_at_none()
    assert [one.placement.reach for one in (opened, extended, frozen)] == [OWNER, OWNER, ANYONE]
    assert frozen.placement == Placement()
    assert all(one.viewers.is_anyone for one in frozen.score.stamps)
    for one in (opened, extended, frozen):
        assert (one.say, one.level, one.home) == (
            Say.a_stranger(),
            Sureness.NONE,
            RecordHome.shared(),
        )
        assert not any(
            isinstance(speaker, str) and speaker.startswith("person:")
            for speaker in holders_of(one.score)
        )
