"""A work's facts and sight behind the check's mode (ADR-0397 §2:3, §2:7, ADR-0407 §7).

Every case runs in both modes, the mode set on the work as the engine's one reading hands it
in at admission (``check_decides``), or on the engine by hand as the switch's build would
read it from its phases (``test_phases_tap_carries_authority`` does the same):

- **In both modes, from lane Q2c**, the count mode's readings having left with the check's
  swap (ADR-0441 §8:1, ADR-0439 §10:2): on ``main`` a work admitted counting read a
  forward, and a relayed paste, as carrying no authority. A forward's input and one marked
  relayed carry the authority ADR-0392 §6:4 gives its author, at a start and at a join
  (§2:3), every reader built on ``persons_authority`` reads them so and a task such a work
  sets is its author's (§2:7); the stranger such words add reaches the check through the
  score it is handed, never the facts (ADR-0441 §4:3).
- **In either mode** the work's sight takes no bound from its say (ADR-0407 §7:2, which
  replaces ADR-0397 §4 whole): a stranger in it, at a start, a run, a join, a relay mark
  or a re-run, leaves the sight as its facts and senders give it, so the work still reads
  what its audience allows, and the freezing count of the sight a stranger would have
  capped is never written (ADR-0407 §16:3). An unidentified sender's own work, and the
  owner's own words with nothing outside, are the same, facts and sight alike (#3798).
"""

from __future__ import annotations

import ast
import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from exchange_support import reported, tags
from phases_support import chat_turn, phases_harness, processing, replying
from sight_support import OWNERS_DEFAULT_CHAT, by_whom
from structlog.testing import capture_logs
from task_support import seams
from test_engine import AT as HARNESS_AT
from test_phases_check import _linked
from test_phases_task_scheduler import _responder, _silent, _spawning
from understanding_support import recall_stage, understanding_stage

import ai_assistant.orchestration
from ai_assistant.core.channel_validation import arrived_message_score
from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    AuthorityKind,
    ChannelIdentity,
    ChannelInput,
    CheckedFor,
    ClaimedAuthor,
    InputSender,
    JoinedInput,
    NewConversation,
    PeopleSet,
    RecordedInputMessage,
    RecordHome,
    Say,
    ScheduledTaskAuthor,
    Score,
    Sight,
    SightBound,
    SightMode,
    SightReader,
    Stamp,
    Sureness,
    TextChannelPayload,
    Viewers,
    VoiceOutcome,
    WholeTextReply,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    lowest_sureness,
    said_score,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    admit_channel,
)
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.cut import Block, BlockKind, handed_round, handed_understanding
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.orchestration.phase_path import (
    PhasePath,
    PhaseWorking,
    Scheduling,
)
from ai_assistant.orchestration.planning import PlaceWindow
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_CALLS
from ai_assistant.orchestration.work_facts import ReadSender, check_runs_for, persons_authority
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePermissionTableStore,
    FakePersonModelStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.scores import OWNERS_STAMPS, placed_home_stamps

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

    from test_engine import Harness

    from ai_assistant.core.types import ActivationUnderstanding
    from ai_assistant.orchestration.authorizer import RoundToAuthorize
    from ai_assistant.orchestration.phase_path import PhasePass
    from ai_assistant.orchestration.task_scheduler import Spawner

_AT: Final = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
_ID: Final = "4d2a8c1e-7b3f-4e6a-9c5d-1f0e2b3a4c5d"
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:424242")

_OWNER: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.NORMAL)
_UNLINKED: Final = ReadSender(InputSender(speaker=UNKNOWN))
_SAM: Final = ClaimedAuthor(name="Sam", account_id=777)

_OWNERS_NOW: Final = WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,))
_FOR_THE_OWNER: Final = WorkFor.for_person(OWNER_PERSON_ID)
_THE_OWNER: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)
_OWNERS_ALONE: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID, viewers=Viewers.named((OWNER_PERSON_ID,)), sureness=Sureness.NORMAL
    )
)

#: ADR-0397 §7:4's first event, which ADR-0407 §16:3 says is no longer written.
_CAPPED_SIGHT_COUNTED: Final = "capped_sight_counted"

#: Each mode a build runs the check in: counting, as this build's, and deciding, as the
#: switch's (ADR-0397 §7:6).
_MODES: Final = pytest.mark.parametrize("decides", [False, True], ids=["counting", "deciding"])


def _message(
    text: str = "what's on today?", *, sender: ReadSender = _OWNER, forwarded: bool = False
) -> RecordedInputMessage:
    """A line message ``sender`` sent, a forward of Sam's where ``forwarded``, its say and
    level set by code as it arrives (ADR-0395 §3:1, §3:2)."""
    claimed = _SAM if forwarded else None
    return RecordedInputMessage(
        text=text,
        sent_at=_AT,
        position=7,
        forwarded_from=claimed,
        sender=sender.sender,
        score=arrived_message_score(sender.sender, sender.sureness, claimed, Viewers.anyone()),
    )


def _on_the_line(*messages: RecordedInputMessage, decides: bool) -> ActivationState:
    """A work on the line, admitted as the engine admits it, with the mode's one reading."""
    return admit_channel(
        ChannelInput(target=_LINE, payload=TextChannelPayload(text=messages[0].text)),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        messages=messages,
        check_decides=decides,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )


def _in_the_chat(sender: ReadSender = _OWNER, *, decides: bool) -> ActivationState:
    """A hub chat message ``sender`` wrote, as the chat's admission records it."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        senders=(sender,),
        check_decides=decides,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )


def _working(state: ActivationState, *, own_input: bool, authored_input: bool) -> PhaseWorking:
    """Its working set, its input's two readings as ``begin_line`` and ``begin`` make them."""
    return PhaseWorking(
        activation_id=str(state.activation_id),
        place=PlaceWindow(takes_message=True),
        conversation_id=None,
        trigger=state.trigger,
        owner_records=True,
        round_limit=3,
        own_input=own_input,
        authored_input=authored_input,
        activation=state,
    )


def _joining(message: RecordedInputMessage) -> JoinedInput:
    """``message`` joining a work on the line, as a merge brings it: its party set by the
    admission of the work it came from (ADR-0351 §2:6, §2:7)."""
    (held,) = _on_the_line(message, decides=False).trigger.messages
    return JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=(held,),
        score=said_score(held.say, held.level),
    )


def _version(state: ActivationState, *, relayed: bool = False) -> ActivationUnderstanding:
    from test_said import _version as version  # noqa: PLC0415 — one helper, read once

    understanding = version(state.next_understanding_version(), relayed=relayed)
    state.understood(understanding, limit=4)
    return understanding


def _block(say: Say, level: Sureness = Sureness.NORMAL) -> Block:
    """A memory a run puts in front of its model, carrying ``say`` (ADR-0395 §5:3)."""
    return Block(kind=BlockKind.MEMORY, people=PeopleSet.owner(), said=Said(say=say, level=level))


def _holds_anyone(sight: Sight | None) -> bool:
    assert sight is not None
    return SightBound.anyone() in sight.bounds


def _sees_the_owners(state: ActivationState) -> bool:
    """Whether a read the work makes now sees a record of the owner's alone.

    From ADR-0420's PI-a by its stamps (§6:7): a record whose privacy names the owner
    alone, as a record of the owner's domain read with stamps.
    """
    assert state.sight is not None
    return state.sight.sees(_OWNERS_ALONE)


# --- §2:3: a forward's facts, at a start and at a join -------------------------------------


@_MODES
def test_a_forward_at_its_start_records_its_authors_authority_once_the_check_decides(
    *, decides: bool
) -> None:
    """§2:3, ADR-0392 §6:4: the owner forwards Sam's words on the line. Counting: none, as
    built. Deciding: the owner's, at their level, and the stranger the words add is in the
    say alone, never in the facts."""
    state = _on_the_line(_message("see this", forwarded=True), decides=decides)

    assert state.check_decides is decides
    authority = _OWNERS_NOW
    assert state.started_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=authority, level=Sureness.NORMAL
    )
    # ADR-0439 §4: a forward's arrival score holds its sender's stamp: owner plus stranger.
    assert state.say == Say.owner_with_a_stranger(), "the stranger, in the say, in both"
    assert state.started_facts is not None
    assert not state.started_facts.authority.unidentified, "and never in the facts"


@_MODES
def test_a_forward_joining_the_owners_work_keeps_their_authority_once_the_check_decides(
    *, decides: bool
) -> None:
    """§2:3 at a join, ADR-0368 §2:5: the owner's own words, then the owner's forward.
    Deciding, it keeps the authority. Counting, the forward's work carries another authority
    (none), so the join cannot occur (ADR-0439 §9:2)."""
    state = _on_the_line(_message(), decides=decides)
    assert state.work_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.NORMAL
    )
    state.take_inputs((_joining(_message("see this", forwarded=True)),), merged=("act-0",))

    assert state.work_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.NORMAL
    )
    # ADR-0418 §5:7: a joined input records no facts; the work's are derived (above).


@_MODES
def test_a_forward_an_unidentified_sender_sent_carries_theirs_only_once_it_decides(
    *, decides: bool
) -> None:
    """§2:3 for a sender no link ties: deciding, an unidentified sender's authority, so the
    check runs for a member of anyone alone (§2:2, ADR-0368 §7:2), and the work is still
    no person's; counting, none, as built."""
    state = _on_the_line(_message("see this", sender=_UNLINKED, forwarded=True), decides=decides)
    working = _working(state, own_input=False, authored_input=True)

    assert state.started_facts is not None
    assert state.started_facts.authority == WorkAuthority(
        kind=AuthorityKind.SENDERS, unidentified=True
    )
    assert working.authority is None
    assert working.check_subject().runs == (CheckedFor.anyone(),)


# --- §2:7: every reader built on persons_authority ----------------------------------------


@_MODES
def test_every_reader_reads_a_forwards_work_as_its_authors_once_the_check_decides(
    *, decides: bool
) -> None:
    """§2:7: the working set's authority, which the stop call, a task's author and the
    matter calls read, and whom the check runs for, which authorizing and the offer read.
    Its window's forward is read past only once the check decides."""
    state = _on_the_line(_message("see this", forwarded=True), decides=decides)
    working = _working(state, own_input=False, authored_input=True)

    assert working.authority == OWNER_PERSON_ID
    assert working.check_subject().runs == (_THE_OWNER,)


@_MODES
def test_a_paste_a_model_marks_relayed_keeps_its_authority_once_the_check_decides(
    *, decides: bool
) -> None:
    """§2:7, ADR-0368 §2:4: the relay mark changes no fact in either mode; while counting
    the readers take the authority away, as built; deciding, they read the facts. Its sight
    takes nothing from the stranger the mark adds to the say, in either (ADR-0407 §7:2)."""
    state = _in_the_chat(decides=decides)
    working = _working(state, own_input=True, authored_input=True)
    before = state.work_facts
    sight = state.sight
    assert working.authority == OWNER_PERSON_ID

    _version(state, relayed=True)
    working.understood(1, relayed=True)

    assert state.work_facts == before, "a relay mark changes no fact"
    assert state.say == Say.owner_with_a_stranger()
    assert working.authority == OWNER_PERSON_ID
    assert working.check_subject().runs == (_THE_OWNER,)
    assert not _holds_anyone(state.sight)
    assert state.sight == sight
    senders = state.held_senders
    assert persons_authority(before, senders) == OWNER_PERSON_ID


@_MODES
def test_a_tasks_work_holding_a_relayed_input_keeps_its_authors_once_it_decides(
    *, decides: bool
) -> None:
    """§2:7 for authority in advance (ADR-0368 §6:1): a relay mark takes it away while the
    check counts, as built, and not once it decides."""
    facts = WorkFacts(
        for_whom=_FOR_THE_OWNER,
        authority=WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)),
        level=Sureness.WEAK,
    )
    del decides
    runs = check_runs_for(facts, own_input=False)
    assert runs == (CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK),)


# --- the works the switch must leave alone (#3798) ----------------------------------------


def _read(state: ActivationState, *, own_input: bool = True) -> tuple[object, ...]:
    """Everything this lane's build may change of a work: its facts, its sight, and what
    the readers read of it."""
    working = _working(state, own_input=own_input, authored_input=own_input)
    return (
        state.started_facts,
        state.work_facts,
        state.sight,
        working.authority,
        working.check_subject(),
    )


def test_an_unidentified_senders_own_work_is_the_same_in_both_modes() -> None:
    """ADR-0368 §3:4, §7:2: an unlinked device's message, its own words; its say is a
    stranger's, which its facts' anyone bound already sees for."""
    counting = _in_the_chat(_UNLINKED, decides=False)
    deciding = _in_the_chat(_UNLINKED, decides=True)

    assert _read(counting) == _read(deciding)
    assert _holds_anyone(deciding.sight)
    assert check_runs_for(deciding.work_facts, own_input=True) == (CheckedFor.anyone(),)


def test_the_owners_own_words_with_nothing_outside_are_the_same_in_both_modes() -> None:
    """#3798: "For the owner on their own private chats, with no outside content, nothing
    changes." The facts and the sight are equal, at the start, after a run shown the
    owner's own records, and after a join of more of their own words."""
    counting = _in_the_chat(decides=False)
    deciding = _in_the_chat(decides=True)
    assert _read(counting) == _read(deciding)

    for state in (counting, deciding):
        handed_understanding(state, 1, (_block(Say.owner()),))
        handed_round(state, "r-1", (_block(Say.owner()),))
    assert _read(counting) == _read(deciding)

    for state in (counting, deciding):
        state.take_inputs((_joining(_message("and Friday")),), merged=("act-0",))
    assert _read(counting) == _read(deciding)
    assert _sees_the_owners(deciding)


# --- ADR-0407 §7: the sight takes no bound from the say ----------------------------------


@_MODES
def test_a_run_shown_a_stranger_leaves_the_sight_as_its_facts_give_it(*, decides: bool) -> None:
    """ADR-0407 §7:2: once a run has handed its model a block holding a stranger, the work's
    say holds one, and in either mode its sight is not made again: it holds no anyone bound
    for the stranger, and a read after it still sees the owner's domain, what the work's
    audience allows."""
    state = _in_the_chat(decides=decides)
    start = state.sight
    assert _sees_the_owners(state)

    handed_round(state, "r-1", (_block(Say.owner_with_a_stranger(), Sureness.WEAK),))

    assert state.say == Say.owner_with_a_stranger()
    assert state.sight == start
    assert not _holds_anyone(state.sight)
    assert _sees_the_owners(state)


@_MODES
def test_a_join_that_brings_a_stranger_leaves_the_sight_unbounded_by_it(*, decides: bool) -> None:
    """ADR-0407 §7:2 at a join: an owner's forward joining adds a stranger to the say, and
    nothing to the sight, which is made again from the joined input's facts and sender
    alone (ADR-0383 §6:6)."""
    state = _on_the_line(_message(), decides=decides)
    state.take_inputs((_joining(_message("see this", forwarded=True)),), merged=("act-0",))

    assert state.say == Say.owner_with_a_stranger()
    assert not _holds_anyone(state.sight)
    assert _sees_the_owners(state)


@_MODES
def test_a_forward_the_owner_sends_sees_what_the_owner_sees(*, decides: bool) -> None:
    """ADR-0407 §6:2, §7:2 at the start: the forward's stranger is in the say from
    admission, and the work, which is for the owner, sees what the owner sees."""
    state = _on_the_line(_message("see this", forwarded=True), decides=decides)

    assert isinstance(state.say, Say)
    assert state.say.stranger
    assert not _holds_anyone(state.sight)
    assert _sees_the_owners(state)


@_MODES
def test_what_a_work_was_shown_stays_in_its_context_when_its_say_grows(*, decides: bool) -> None:
    """ADR-0391 §3:5's kept part: the run shown the owner's records before a stranger came,
    and every step of its say, are kept as they were."""
    state = _in_the_chat(decides=decides)
    shown = _block(Say.owner())
    handed_understanding(state, 1, (shown,))
    first = state.run_blocks
    steps = list(state.said_steps())

    handed_round(state, "r-1", (_block(Say.a_stranger(), Sureness.NONE),))

    assert state.run_blocks[: len(first)] == first
    assert state.run_blocks[0].blocks == (shown,)
    assert list(state.said_steps())[: len(steps)] == steps
    assert state.counted_runs == state.run_blocks, "and every run still counts toward its mark"


@_MODES
def test_a_re_run_leaves_the_sight_as_its_inputs_gave_it(*, decides: bool) -> None:
    """ADR-0407 §7:2, §17 (ADR-0391 §8:4 from its inputs alone): the first pass was shown a
    stranger, the second pass is shown the owner's and then a stranger again; at no step,
    the re-run included, is the sight made again from the say."""
    state = _in_the_chat(decides=decides)
    start = state.sight
    handed_understanding(state, 1, (_block(Say.a_stranger(), Sureness.NONE),))
    _version(state)
    assert state.sight == start

    state.rerun_begins()

    assert state.sight == start
    handed_understanding(state, 2, (_block(Say.owner()),))
    handed_round(state, "r-2", (_block(Say.a_stranger(), Sureness.NONE),))
    assert state.sight == start
    assert _sees_the_owners(state)


@_MODES
def test_a_relay_mark_leaves_the_sight_unbounded_before_and_after_a_re_run(
    *, decides: bool
) -> None:
    """ADR-0407 §7:2 with ADR-0395 §5:4: a relay mark holds for the rest of the work, its
    second pass included, in the say; the sight takes nothing from it."""
    state = _in_the_chat(decides=decides)
    start = state.sight
    handed_understanding(state, 1, (_block(Say.owner()),))
    _version(state, relayed=True)
    assert state.sight == start

    state.rerun_begins()

    assert state.say == Say.owner_with_a_stranger()
    assert state.sight == start
    assert not _holds_anyone(state.sight)


@_MODES
async def test_a_pin_understanding_was_shown_reaches_planning_after_a_relay_mark(
    *, decides: bool
) -> None:
    """ADR-0407 §7:2 through the engine, a memory store that withholds: the owner's pinned
    memory is shown to understanding, which marks the paste relayed. The mark adds a
    stranger to the work's say and nothing to its sight, so the block planning is shown
    still holds the pin, the owner's still held (ADR-0338 §7:10). The same in both modes."""
    from test_phases_person_block import DIET, PANEL, _planned  # noqa: PLC0415 — its world

    memory_store = FakeMemoryStore(now=lambda: HARNESS_AT, sight_mode=SightMode.WITHHOLD)
    await memory_store.add(DIET)
    people = FakePersonModelStore()
    await people.add_pin(OWNER_PERSON_ID, DIET.id, act=PANEL, score=OWNERS_STAMPS)
    blocks = PersonBlocks(store=people, memory=memory_store)
    completer = FakeToolCallingCompleter()
    harness = phases_harness(
        completer,
        memory=memory_store,
        understanding=understanding_stage(model=_relaying()),
        person_blocks=blocks,
    )
    _deciding(harness, decides=decides)
    try:
        _, episode = await chat_turn(harness, "a note someone sent me")
    finally:
        await harness.engine.aclose()

    assert [one.relayed for one in processing(episode).understanding] == [True]
    (pinned,) = tags(_planned(completer), "memory")
    assert (pinned.get("pinned"), pinned.text) == ("yes", "Eats no meat.")


@_MODES
async def test_a_memory_recall_showed_understanding_reaches_planning_after_a_relay_mark(
    *, decides: bool
) -> None:
    """ADR-0407 §7:2 through the engine, a memory store that withholds: recall keeps the
    owner's memory and understanding is shown it, then marks the paste relayed. Planning,
    which fetches recall's records again by the work's sight, a stranger in its say leaving
    it as it was, is still shown the memory. The same in both modes."""
    from ai_assistant.testing.memories import memory  # noqa: PLC0415 — one record

    store = FakeMemoryStore(now=lambda: HARNESS_AT, sight_mode=SightMode.WITHHOLD)
    await store.add(
        memory(
            "m:camp",
            "The campsite at Pine Flat is booked for Friday.",
            placement=OWNERS_SCORE,
        )
    )
    completer = FakeToolCallingCompleter()
    harness = phases_harness(
        completer,
        memory=store,
        recall=recall_stage(store),
        understanding=understanding_stage(model=_relaying()),
    )
    _deciding(harness, decides=decides)
    try:
        _, episode = await chat_turn(harness, "is the campsite at Pine Flat booked?")
    finally:
        await harness.engine.aclose()

    record = processing(episode)
    assert [one.relayed for one in record.understanding] == [True]
    assert record.recall is not None
    assert [one.id for one in record.recall.items] == ["m:camp"]
    assert "Pine Flat is booked for Friday" in completer.calls[0].exchange.briefing


@_MODES
async def test_planning_still_reads_the_owners_story_after_a_relay_mark(*, decides: bool) -> None:
    """ADR-0407 §7:1, §7:2 for the stories, stores that withhold: understanding marked the
    owner's paste relayed, so the work's say holds a stranger; planning's read of its
    stories, by the work's sight, still brings the owner's story the work belongs to, what
    its audience allows. The same in both modes."""
    from story_support import activation  # noqa: PLC0415 — its world
    from understanding_support import bound_stores  # noqa: PLC0415

    from ai_assistant.core.types import StoryActor  # noqa: PLC0415
    from ai_assistant.orchestration.disclosure import BoundedAudienceSupply  # noqa: PLC0415
    from ai_assistant.orchestration.phase_path import StoryReads  # noqa: PLC0415
    from ai_assistant.orchestration.story_links import StoryCandidates  # noqa: PLC0415

    stories = FakeStoryStore(now=lambda: _AT, new_id=lambda: "1", sight_mode=SightMode.WITHHOLD)
    memory_store = FakeMemoryStore(now=lambda: _AT, sight_mode=SightMode.WITHHOLD)
    stores = bound_stores(
        memory_store,
        stories,
        plans=FakePlanStore(now=lambda: _AT),
    )
    reads = StoryReads(
        stores=stores,
        short_views=StoryCandidates(stores=stores, limit=5, lines=3, notes=2, episodes=2),
        episodes=2,
    )
    state = _in_the_chat(decides=decides)
    created = await stories.create(
        [activation(_ID)],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert created.story_id is not None
    _version(state, relayed=True)
    assert state.say == Say.owner_with_a_stranger()

    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        assert state.sight is not None
        read = await reads.read(
            _ID,
            sight=state.sight,
            understanding=None,
            audience=BoundedAudienceSupply(speakable_attested_sources=frozenset()),
            owner_records=True,
        )
    finally:
        CURRENT_ACTIVATION.reset(token)

    assert [one.story_id for one in read.stories] == [created.story_id]


# --- the one reading, at every admission ----------------------------------------------------


def test_every_place_the_engine_admits_a_work_hands_it_the_one_reading() -> None:
    """ADR-0397 §7:6: each ``admit_channel`` call in the engine passes its one reading of the
    check's mode, so no work is admitted with a mode of its own."""
    engine = Path(ai_assistant.orchestration.__file__).parent / "engine.py"
    calls = [
        node
        for node in ast.walk(ast.parse(engine.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "admit_channel"
    ]
    assert len(calls) == 5, "an event, the chat, the line, an approval's outcome, a task's"
    for call in calls:
        (handed,) = [one.value for one in call.keywords if one.arg == "check_decides"]
        assert ast.unparse(handed) == "self._check_decides"


# --- through the engine -----------------------------------------------------------------------


def _deciding(harness: Harness, *, decides: bool) -> None:
    """The engine's check mode, as the switch's build would read it from its phases."""
    if decides:
        harness.engine._say_check = SayCheckMode.DECIDE


def _noting(monkeypatch: pytest.MonkeyPatch) -> list[RoundToAuthorize]:
    """Every round authorizing is handed, as the phases built it."""
    handed: list[RoundToAuthorize] = []
    authorize = AuthorizingStage.authorize

    async def noted(self: AuthorizingStage, given: RoundToAuthorize, **kwargs: Any) -> Any:
        handed.append(given)
        return await authorize(self, given, **kwargs)

    monkeypatch.setattr(AuthorizingStage, "authorize", noted)
    return handed


async def _tables() -> FakePermissionTableStore:
    """The starting tables of the calls these turns can make, so the check reads rows
    (ADR-0418 §3:14)."""
    tables = FakePermissionTableStore()
    await tables.write_starting_tables(
        starting_tables((REMEMBER_CANDIDATE, TEXT_CALL, *TASK_SCHEDULER_CALLS))
    )
    return tables


def _relaying() -> FakeModelProvider:
    """Understanding's model: it marks the owner's paste relayed."""
    return FakeModelProvider(
        reply=lambda _messages: json.dumps(
            {"understanding": "A pasted note about a trip.", "relayed": True}
        )
    )


def _events(logs: Sequence[MutableMapping[str, Any]], name: str) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == name]


@_MODES
async def test_a_relayed_paste_through_the_engine(
    monkeypatch: pytest.MonkeyPatch, *, decides: bool
) -> None:
    """§2:7 through the engine: the owner's paste, its model marking it relayed. Its rounds
    are checked for no one while counting, as built, and for the owner at their level once
    the check decides; its episode records the same facts in both; and the freezing count
    of a capped sight is written in neither (ADR-0407 §16:3)."""
    handed = _noting(monkeypatch)
    harness = phases_harness(
        replying(),
        understanding=understanding_stage(model=_relaying()),
        identities=_linked(),
        phases={"tables": await _tables()},
    )
    _deciding(harness, decides=decides)
    try:
        with capture_logs() as logs:
            _, episode = await chat_turn(harness, "a note someone sent me")
    finally:
        await harness.engine.aclose()

    record = processing(episode)
    assert [one.relayed for one in record.understanding] == [True]
    assert record.facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.NORMAL
    )
    assert handed
    # ADR-0441 §4:3: the owner the requester, and the relay mark's voice, Unknown's, in the
    # score the check is handed, in either mode: the count mode's reading of a relayed
    # input as carrying none (``main``'s counting value, no one) left with the swap (§8:1).
    assert {one.requesters for one in handed} == {(OWNER_PERSON_ID,)}
    assert all(
        one.score is not None and UNKNOWN in {each.speaker for each in one.score.stamps}
        for one in handed
    )
    assert _events(logs, _CAPPED_SIGHT_COUNTED) == []


@_MODES
async def test_the_owners_own_chat_turn_through_the_engine_is_the_same_in_both_modes(
    monkeypatch: pytest.MonkeyPatch, *, decides: bool
) -> None:
    """#3798 through the engine: the owner's own words in their chat, nothing outside. Every
    read its stages make is bound by the owner's bound alone (ADR-0420 §6:8), its rounds are
    checked for the owner at their level, its episode records the owner's facts, and no
    count is written, in either mode (§6:10)."""
    handed = _noting(monkeypatch)
    memory = _Binding(now=lambda: HARNESS_AT)
    harness = phases_harness(
        replying(), memory=memory, identities=_linked(), phases={"tables": await _tables()}
    )
    _deciding(harness, decides=decides)
    try:
        with capture_logs() as logs:
            _, episode = await chat_turn(harness, "book a table for four on Friday")
    finally:
        await harness.engine.aclose()

    record = processing(episode)
    assert record.facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.NORMAL
    )
    assert {one.requesters for one in handed} == {(OWNER_PERSON_ID,)}
    assert all(
        one.score is not None and lowest_sureness(one.score, OWNER_PERSON_ID) is Sureness.NORMAL
        for one in handed
    )
    # Every read is a work's, by the owner's ``person`` bound alone (ADR-0420 §6:8); no
    # store writes a count (§6:10).
    works = [one for one in memory.sights if one.reader is SightReader.WORK]
    assert works
    assert {by_whom(one) for one in works} == {(SightBound.person(OWNER_PERSON_ID),)}
    assert _events(logs, "sight_counted") == []
    assert _events(logs, _CAPPED_SIGHT_COUNTED) == []


class _Binding(FakeMemoryStore):
    """A memory fake that keeps each sight it is bound to; a binding shares the list."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.sights: list[Sight] = []

    def bound(self, sight: Sight) -> FakeMemoryStore:
        self.sights.append(sight)
        return super().bound(sight)


def _spawner(state: ActivationState, working: PhaseWorking) -> Spawner:
    """Who calls the Task Scheduler in a round of ``working``, as the phases hand it in."""

    async def nothing_listed() -> Any:
        return (), {}

    working.scheduling = Scheduling(
        person=OWNER_PERSON_ID, set_in=_LINE, build=nothing_listed, task=None
    )
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        spawner = PhasePath._spawner(cast("PhasePass", SimpleNamespace(supply=None)), working)
    finally:
        CURRENT_ACTIVATION.reset(token)
    assert spawner is not None
    return spawner


@_MODES
def test_a_task_a_forwards_work_sets_takes_its_author_once_the_check_decides(
    *, decides: bool
) -> None:
    """§2:7, ADR-0368 §6:1: a task a work sets is authored by the one whose authority it
    carries, at its work's level, and may replace any of their tasks; so a task the owner's
    forward's work sets is the owner's once the check decides, and the assistant's, at
    none, while it counts, as built."""
    state = _on_the_line(_message("see this", forwarded=True), decides=decides)
    spawner = _spawner(state, _working(state, own_input=False, authored_input=True))

    # ADR-0418 §5:3: a task's author is the person among the requesters it stores, else
    # the assistant; its setting level is read from its score (§5:6), not the spawner.
    # The count mode's reading, a forward carrying none, ended with the check's swap
    # (ADR-0441 §8:1): on ``main`` a work admitted counting did not carry the person's.
    del decides
    assert spawner.requesters == (OWNER_PERSON_ID,)
    assert spawner.carries_the_persons


@_MODES
async def test_a_relayed_pastes_work_sets_a_task_whose_sight_it_does_not_cap(
    *, decides: bool
) -> None:
    """ADR-0407 §7:2 with ADR-0388 §6:2, through the engine: a spawn's task lands in its
    person's domain, which a work's sight must see at the write. The stranger the relay mark
    adds to the say no longer caps the work's sight, so in either mode the sight still sees
    the owner's domain and the spawn writes its task: the assistant's while the check
    counts, as built, and the owner's once it decides (§2:7). Whether such a write asks the
    first card is the check's (ADR-0407 §3, §8:3), never the sight's, and this harness
    builds its authorizer counting: the next case builds it deciding."""
    completer = _responder(_spawning(delay_minutes=90), _silent)
    harness = phases_harness(
        completer,
        task_scheduler=seams(),
        understanding=understanding_stage(model=_relaying()),
    )
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        _, episode = await chat_turn(harness, "remind me")
        tasks = (await harness.plans.export()).scheduled_tasks
    finally:
        await harness.engine.aclose()

    assert [one.relayed for one in processing(episode).understanding] == [True]
    (task,) = tasks
    (done,) = reported(completer.calls[1], 0)
    assert done["outcome"] == "done"
    # ADR-0439 §10: counting too, the task stores the work's requesters: the owner's.
    assert task.author is ScheduledTaskAuthor.PERSON
    assert task.author_person == OWNER_PERSON_ID


async def test_a_relayed_pastes_spawn_takes_the_first_card_once_the_authorizer_decides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0407 §3:2 to §3:4, §4:3, §8:3, through the engine with its authorizer deciding:
    the relay mark adds anyone's voice and the owner keeps their strength, so the spawn, a
    write and a person's, is checked for the owner at normal and for anyone at none; anyone's
    voice has no row on a spawn (Unknown may not, ADR-0415 §5:12), and the call comes back
    needing the owner's yes, setting no task."""
    completer = _responder(_spawning(delay_minutes=90), _silent)
    decisions: list[Any] = []
    harness = phases_harness(
        completer,
        task_scheduler=seams(),
        understanding=understanding_stage(model=_relaying()),
        phases={"tables": await _tables()},
    )
    harness.engine._say_check = SayCheckMode.DECIDE
    authorizing = harness.engine._phases._authorizing  # type: ignore[union-attr]
    authorizing._say_check = SayCheckMode.DECIDE
    authorize = authorizing.authorize

    async def noted(given: Any, **kwargs: Any) -> Any:
        decided = await authorize(given, **kwargs)
        decisions.append(decided)
        return decided

    monkeypatch.setattr(authorizing, "authorize", noted)
    await harness.engine.start()
    try:
        _, episode = await chat_turn(harness, "remind me")
        tasks = (await harness.plans.export()).scheduled_tasks
    finally:
        await harness.engine.aclose()

    assert [one.relayed for one in processing(episode).understanding] == [True]
    assert tasks == ()
    spawned = next(one for one in decisions if one.verdicts)
    (verdict,) = spawned.verdicts
    assert verdict.verdict.value == "needs_you"
    assert verdict.authority is not None
    # ADR-0445 §13's row 17: the hub's voice, a kept step of every score, skipped.
    assert [(one.speaker, one.sureness, one.outcome) for one in verdict.authority.voices] == [
        (HUB_ENTITY_ID, Sureness.NORMAL, VoiceOutcome.SKIPPED),
        (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_NO_ROW),
        (UNKNOWN, None, VoiceOutcome.SHORT_BY_SPEAKER),
    ]
