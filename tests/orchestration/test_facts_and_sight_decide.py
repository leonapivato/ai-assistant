"""A work's facts and sight behind the check's mode (ADR-0397 §2:3, §2:7, §4, §7:4).

Every case runs in both modes, the mode set on the work as the engine's one reading hands it
in at admission (``check_decides``), or on the engine by hand as the switch's build would
read it from its phases (``test_phases_tap_carries_authority`` does the same):

- **While the check counts**, every fact, sight and reader is exactly as built: a forward,
  and a relayed paste, carry no authority; the sight takes no say.
- **Once it decides**, a forward's input and one marked relayed carry the authority
  ADR-0392 §6:4 gives its author, at a start and at a join (§2:3), every reader built on
  ``persons_authority`` reads them so and a task such a work sets is its author's (§2:7);
  the stranger such words add reaches the check through the say alone, never the facts.
  The work's sight takes its say (§4:1) and is made again at each step that changes it
  (§4:2), afresh at a re-run (§4:6), and nothing shown before it narrowed leaves the
  work's context (§4:3). The freezing count stops (§7:4).
- **In either mode** an unidentified sender's own work, and the owner's own words with
  nothing outside, are the same, facts and sight alike (#3798).
"""

from __future__ import annotations

import ast
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from exchange_support import reported, tags
from phases_support import chat_turn, phases_harness, processing, replying
from structlog.testing import capture_logs
from task_support import seams
from test_engine import AT as HARNESS_AT
from test_phases_check import _linked
from test_phases_task_scheduler import _responder, _silent, _spawning
from understanding_support import recall_stage, understanding_stage

import ai_assistant.orchestration
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    AuthorityKind,
    ChannelIdentity,
    ChannelInput,
    CheckedFor,
    ClaimedAuthor,
    GrantHow,
    InputSender,
    JoinedInput,
    LineParts,
    NewConversation,
    PeopleSet,
    PermissionLineKind,
    RecordedInputMessage,
    RecordHome,
    Say,
    ScheduledTaskAuthor,
    Sight,
    SightBound,
    SightMode,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    message_said,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    admit_channel,
)
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.cut import Block, BlockKind, handed_round, handed_understanding
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.orchestration.phase_path import (
    PhasePath,
    PhaseWorking,
    Scheduling,
)
from ai_assistant.orchestration.planning import PlaceWindow
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.say_check import CAPPED_SIGHT_COUNTED, SayCheckMode
from ai_assistant.orchestration.work_facts import check_runs_for, persons_authority
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePermissionLineStore,
    FakePersonModelStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolCallingCompleter,
)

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

_OWNER: Final = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL)
_UNLINKED: Final = InputSender(person=None, level=Sureness.NONE)
_SAM: Final = ClaimedAuthor(name="Sam", account_id=777)

_OWNERS_NOW: Final = WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,))
_FOR_THE_OWNER: Final = WorkFor.for_person(OWNER_PERSON_ID)
_THE_OWNER: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)
_OWNERS_HOME: Final = RecordHome.of_work(_FOR_THE_OWNER)

#: Each mode a build runs the check in: counting, as this build's, and deciding, as the
#: switch's (ADR-0397 §7:6).
_MODES: Final = pytest.mark.parametrize("decides", [False, True], ids=["counting", "deciding"])


def _message(
    text: str = "what's on today?", *, sender: InputSender = _OWNER, forwarded: bool = False
) -> RecordedInputMessage:
    """A line message ``sender`` sent, a forward of Sam's where ``forwarded``, its say and
    level set by code as it arrives (ADR-0395 §3:1, §3:2)."""
    claimed = _SAM if forwarded else None
    say, level = message_said(sender, claimed)
    return RecordedInputMessage(
        text=text,
        sent_at=_AT,
        position=7,
        forwarded_from=claimed,
        sender=sender,
        say=say,
        level=level,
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
    )


def _in_the_chat(sender: InputSender = _OWNER, *, decides: bool) -> ActivationState:
    """A hub chat message ``sender`` wrote, as the chat's admission records it."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        senders=(sender,),
        check_decides=decides,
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
        say=held.say,
        level=held.level,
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
    """Whether a read the work makes now sees a record of the owner's domain."""
    assert state.sight is not None
    return state.sight.sees(_OWNERS_HOME)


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
    authority = _OWNERS_NOW if decides else WorkAuthority.none()
    assert state.started_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=authority, level=Sureness.NORMAL
    )
    assert state.say == Say.a_stranger(), "the stranger, in the say, in both"
    assert state.started_facts is not None
    assert not state.started_facts.authority.unidentified, "and never in the facts"


@_MODES
def test_a_forward_joining_the_owners_work_keeps_their_authority_once_the_check_decides(
    *, decides: bool
) -> None:
    """§2:3 at a join, ADR-0368 §2:5: the owner's own words, then the owner's forward. While
    counting the join drops the authority, as built; deciding, it keeps it."""
    state = _on_the_line(_message(), decides=decides)
    assert state.work_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.NORMAL
    )

    state.take_inputs((_joining(_message("see this", forwarded=True)),), merged=("act-0",))

    authority = _OWNERS_NOW if decides else WorkAuthority.none()
    assert state.work_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=authority, level=Sureness.NORMAL
    )
    (joined,) = state.joined
    assert joined.facts == state.work_facts, "the join records the facts again (§2:4)"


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
    assert state.started_facts.authority == (
        WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True)
        if decides
        else WorkAuthority.none()
    )
    assert working.authority is None
    assert working.check_subject().runs == (
        (CheckedFor.anyone(),) if decides else (CheckedFor.no_one(),)
    )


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

    assert working.authority == (OWNER_PERSON_ID if decides else None)
    assert working.check_subject().runs == ((_THE_OWNER,) if decides else (CheckedFor.no_one(),))


@_MODES
def test_a_paste_a_model_marks_relayed_keeps_its_authority_once_the_check_decides(
    *, decides: bool
) -> None:
    """§2:7, ADR-0368 §2:4: the relay mark changes no fact in either mode; while counting
    the readers take the authority away, as built; deciding, they read the facts. Its sight
    takes the stranger the mark adds to the say once it decides (§4:2), from the mark."""
    state = _in_the_chat(decides=decides)
    working = _working(state, own_input=True, authored_input=True)
    before = state.work_facts
    sight = state.sight
    assert working.authority == OWNER_PERSON_ID

    _version(state, relayed=True)
    working.understood(1, relayed=True)

    assert state.work_facts == before, "a relay mark changes no fact"
    assert state.say == Say.owner_with_a_stranger()
    assert working.authority == (OWNER_PERSON_ID if decides else None)
    assert working.check_subject().runs == ((_THE_OWNER,) if decides else (CheckedFor.no_one(),))
    assert _holds_anyone(state.sight) is decides
    assert (state.sight == sight) is not decides
    senders = state.held_senders
    assert persons_authority(before, senders, relayed=True, decides=decides) == (
        OWNER_PERSON_ID if decides else None
    )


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
    runs = check_runs_for(facts, own_input=False, relayed=True, decides=decides)
    assert runs == (
        (CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK),)
        if decides
        else (CheckedFor.no_one(),)
    )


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
    assert check_runs_for(deciding.work_facts, own_input=True, relayed=False) == (
        CheckedFor.anyone(),
    )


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


# --- §4: the sight takes the say ------------------------------------------------------------


@_MODES
def test_a_run_shown_a_stranger_narrows_the_sight_before_the_next_read(*, decides: bool) -> None:
    """§4:1, §4:2: once the run has handed its model a block holding a stranger, the work's
    say holds one, and, deciding, its sight is made again with an anyone bound before any
    read after it, which no longer sees the owner's domain (ADR-0397 §4:4). Counting, the
    sight stays as built."""
    state = _in_the_chat(decides=decides)
    assert _sees_the_owners(state)

    handed_round(state, "r-1", (_block(Say.owner_with_a_stranger(), Sureness.WEAK),))

    assert state.say == Say.owner_with_a_stranger()
    assert _holds_anyone(state.sight) is decides
    assert _sees_the_owners(state) is not decides


@_MODES
def test_a_join_that_brings_a_stranger_narrows_the_sight(*, decides: bool) -> None:
    """§4:2 at a join: an owner's forward joining adds a stranger to the say."""
    state = _on_the_line(_message(), decides=decides)
    state.take_inputs((_joining(_message("see this", forwarded=True)),), merged=("act-0",))

    assert state.say == Say.owner_with_a_stranger()
    assert _holds_anyone(state.sight) is decides


@_MODES
def test_a_forwards_work_starts_with_its_sight_capped(*, decides: bool) -> None:
    """§4:1 at the start: the forward's stranger is in the say from admission."""
    state = _on_the_line(_message("see this", forwarded=True), decides=decides)
    assert _holds_anyone(state.sight) is decides


@_MODES
def test_what_a_work_was_shown_before_its_sight_narrowed_stays_in_its_context(
    *, decides: bool
) -> None:
    """§4:3, ADR-0391 §3:5: the run shown the owner's records before the narrowing, and
    every step of its say, are kept as they were; only later reads are bound."""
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
def test_after_a_re_run_the_sight_is_made_from_its_inputs_and_its_second_pass(
    *, decides: bool
) -> None:
    """§4:6, ADR-0391 §8:4: the first pass was shown a stranger; at the re-run, deciding,
    the sight is made afresh from the inputs and the say the second pass counts, not met
    with the first pass's. A later run of the second pass narrows it again as any run does.
    Counting, it is left as it was."""
    state = _in_the_chat(decides=decides)
    start = state.sight
    handed_understanding(state, 1, (_block(Say.a_stranger(), Sureness.NONE),))
    _version(state)
    assert _holds_anyone(state.sight) is decides

    state.rerun_begins()

    assert state.sight == start
    assert _sees_the_owners(state)
    handed_understanding(state, 2, (_block(Say.owner()),))
    assert state.sight == start, "the second pass shown the owner's alone"
    handed_round(state, "r-2", (_block(Say.a_stranger(), Sureness.NONE),))
    assert _holds_anyone(state.sight) is decides


@_MODES
def test_a_relay_mark_still_holds_after_a_re_run(*, decides: bool) -> None:
    """§4:6 with ADR-0395 §5:4: a relay mark holds for the rest of the work, its second pass
    included, so the sight made afresh still holds its anyone bound."""
    state = _in_the_chat(decides=decides)
    handed_understanding(state, 1, (_block(Say.owner()),))
    _version(state, relayed=True)

    state.rerun_begins()

    assert state.say == Say.owner_with_a_stranger()
    assert _holds_anyone(state.sight) is decides


@_MODES
def test_what_was_shown_is_rechecked_by_the_sight_its_facts_alone_give(*, decides: bool) -> None:
    """§4:3: whether a record the work already showed is still held is read by the sight
    its facts and senders give, which a stranger in its say does not narrow, so a record
    the narrowed sight withholds is not read as forgotten. While counting, it is the sight
    itself."""
    state = _in_the_chat(decides=decides)
    handed_round(state, "r-1", (_block(Say.a_stranger(), Sureness.NONE),))

    assert state.shown_sight is not None
    assert state.shown_sight.sees(_OWNERS_HOME)
    assert (state.shown_sight is state.sight) is not decides
    assert not _holds_anyone(state.shown_sight)


@_MODES
async def test_a_pin_understanding_was_shown_reaches_planning_after_a_relay_mark(
    *, decides: bool
) -> None:
    """§4:3 through the engine, a memory store that withholds: the owner's pinned memory is
    shown to understanding, which marks the paste relayed. Once the check decides the
    work's sight is capped from the mark, and the block planning is shown still holds the
    pin: a memory the narrowed sight withholds is not dropped as forgotten (ADR-0338
    §7:10). The same in both modes."""
    from test_phases_person_block import DIET, PANEL, _planned  # noqa: PLC0415 — its world

    memory_store = FakeMemoryStore(now=lambda: HARNESS_AT, sight_mode=SightMode.WITHHOLD)
    await memory_store.add(DIET)
    people = FakePersonModelStore()
    await people.add_pin(OWNER_PERSON_ID, DIET.id, act=PANEL, placement=OWNERS_SCORE)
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
    """§4:3 through the engine, a memory store that withholds: recall keeps the owner's
    memory and understanding is shown it, then marks the paste relayed. Once the check
    decides the work's sight is capped from the mark, and planning, which fetches recall's
    records again, is still shown the memory as understanding was. The same in both modes."""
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
async def test_a_candidate_story_understanding_was_shown_stays_in_planning_after_a_relay_mark(
    *, decides: bool
) -> None:
    """§4:3 for the stories, stores that withhold: understanding was shown the owner's story
    the work belongs to as a candidate, then marked the paste relayed. Once the check
    decides, planning's read by the work's capped sight no longer brings it, and it is kept
    as understanding was shown it, among the cited short views, with only the episodes still
    held and admitted, one forgotten or expired since left out, and only the notes still
    pending (ADR-0282 §2:6). Counting, the read brings it whole, as built, and nothing is
    added."""
    from story_support import activation, episode  # noqa: PLC0415 — its world
    from understanding_support import bound_stores  # noqa: PLC0415

    from ai_assistant.core.types import StoryActor, StoryNoteAuthor  # noqa: PLC0415
    from ai_assistant.orchestration.disclosure import BoundedAudienceSupply  # noqa: PLC0415
    from ai_assistant.orchestration.phase_path import StoryReads  # noqa: PLC0415
    from ai_assistant.orchestration.story_links import (  # noqa: PLC0415
        Candidates,
        ShortView,
        StoryCandidates,
    )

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
        [activation(_ID)], home=RecordHome.owners(), actor=StoryActor.OWNER, placement=OWNERS_SCORE
    )
    assert created.story_id is not None
    # Its episodes as understanding was shown them: one still held, one forgotten since, one
    # expired since; and a note still pending and one no longer.
    held, forgotten, expired = (episode(one, at=_AT) for one in ("e-held", "e-gone", "e-old"))
    await memory_store.add(held)
    await memory_store.add(expired.model_copy(update={"expires_at": _AT}))
    written = await stories.append_note(
        created.story_id,
        "Booked the site.",
        author=StoryNoteAuthor.PLANNING,
        written_during="earlier",
        outside=False,
        placement=OWNERS_SCORE,
        say=Say.owner(),
        level=Sureness.NORMAL,
    )
    assert written.refusal is None
    summary = await stories.current_summary(created.story_id)
    assert summary is not None
    (note,) = summary.pending_notes
    taken = note.model_copy(update={"note_id": note.note_id + 100})
    candidate = ShortView(
        story_id=created.story_id,
        lines=(),
        notes=(note, taken),
        episodes=(held, forgotten, expired),
    )
    _version(state, relayed=True)
    audience = BoundedAudienceSupply(speakable_attested_sources=frozenset())
    given = SimpleNamespace(
        story_candidates=Candidates(views=(candidate,)), understanding=None, supply=audience
    )
    path = SimpleNamespace(_stores=stores, _story_reads=reads)
    working = _working(state, own_input=True, authored_input=True)

    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        assert state.sight is not None
        read = await reads.read(
            _ID,
            sight=state.sight,
            understanding=None,
            audience=audience,
            owner_records=True,
        )
        planned = await PhasePath._kept_shown_stories(
            cast("PhasePath", path), read, cast("PhasePass", given), working
        )
    finally:
        CURRENT_ACTIVATION.reset(token)

    belonged = [one.story_id for one in read.stories]
    assert belonged == ([] if decides else [created.story_id])
    kept = replace(candidate, notes=(note,), episodes=(held,))
    assert planned.cited == ((kept,) if decides else ())
    assert planned.stories == read.stories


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


async def _lines() -> FakePermissionLineStore:
    """A grant the owner made, so the check runs over a line (ADR-0376)."""
    lines = FakePermissionLineStore()
    await lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action="book",
            how=GrantHow.ALLOWED,
            bar=Sureness.WEAK,
        ),
        by=OWNER_PERSON_ID,
    )
    return lines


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
    """§2:7, §7:4 through the engine: the owner's paste, its model marking it relayed. Its
    rounds are checked for no one while counting, as built, and for the owner at their
    level once the check decides; its episode records the same facts in both; and the
    freezing count is written only while the check counts."""
    handed = _noting(monkeypatch)
    harness = phases_harness(
        replying(),
        understanding=understanding_stage(model=_relaying()),
        identities=_linked(),
        phases={"lines": await _lines()},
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
    expected = _THE_OWNER if decides else CheckedFor.no_one()
    assert {run for one in handed for run in one.check_for.runs} == {expected}
    assert len(_events(logs, CAPPED_SIGHT_COUNTED)) == (0 if decides else 1)


@_MODES
async def test_the_owners_own_chat_turn_through_the_engine_is_the_same_in_both_modes(
    monkeypatch: pytest.MonkeyPatch, *, decides: bool
) -> None:
    """#3798 through the engine: the owner's own words in their chat, nothing outside. Every
    read its stages make is bound by the owner's bound alone, its rounds are checked for
    the owner at their level, its episode records the owner's facts, and no freezing count
    is written, in either mode."""
    handed = _noting(monkeypatch)
    harness = phases_harness(replying(), identities=_linked(), phases={"lines": await _lines()})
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
    assert {run for one in handed for run in one.check_for.runs} == {_THE_OWNER}
    reads = _events(logs, "sight_counted")
    assert reads
    assert {tuple(one["bounds"]) for one in reads if one["reader"] == "work"} == {("person_owner",)}
    assert _events(logs, CAPPED_SIGHT_COUNTED) == []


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

    if decides:
        assert spawner.author is ScheduledTaskAuthor.PERSON
        assert spawner.author_person == OWNER_PERSON_ID
        assert spawner.setting_level is Sureness.NORMAL
        assert spawner.carries_the_persons
    else:
        assert spawner.author is ScheduledTaskAuthor.ASSISTANT
        assert spawner.author_person is None
        assert spawner.setting_level is Sureness.NONE
        assert not spawner.carries_the_persons


@_MODES
async def test_a_relayed_pastes_work_writes_no_task_once_deciding_as_the_adrs_build_it(
    *, decides: bool
) -> None:
    """§4:1 with ADR-0388 §6:2, through the engine: a spawn's task lands in its person's
    domain, which a work's sight must see at the write. While the check counts, the owner's
    relayed paste sets the assistant's task, as built. Once it decides, the stranger the
    relay mark adds to the say caps the work's sight, which no longer sees the owner's
    domain, so the spawn writes nothing and is answered as not offered: no task is set,
    whoever would have authored it. Pinned as the ADRs build it, and to be ruled (the
    coordinator's ruling 2 on #3900): nothing works round it."""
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
    if decides:
        assert tasks == ()
        (refused,) = reported(completer.calls[1], 0)
        assert refused["outcome"] == "not done"
    else:
        (task,) = tasks
        assert task.author is ScheduledTaskAuthor.ASSISTANT
        assert task.author_person is None
