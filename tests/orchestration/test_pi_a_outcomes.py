"""Lane PI-a's outcomes (ADR-0442 §14): one test for each of rows A1 to A6, and the rest.

Each row of ADR-0442 §14 marked "PI-a" names a case where what a work is shown changes as
the sight by stamps lands (ADR-0420 §6:7 to §6:10). Each test is named for its row, states
``main``'s value in its docstring and asserts the new one, over the real code paths:
``admit_channel`` as the engine admits a work, the ``core`` constructors every caller
makes a sight by, and the canonical fakes bound to it as every reader binds a store.

Beside the six rows: the outcomes beyond §14's rows that ADR-0448 §5 records (an event's
work refused a note on the story it started where that story's privacy is not anyone,
ADR-0448 §2, with its production-mode rows; the fail-closed fallbacks of a records-built
result shown raw and of a place-settings read fault, ADR-0448 §3:1 and §3:3, each reached
only on a fault); and, for each bullet of §14's "Changes that move nothing shown" that
speaks of PI-a, and of ADR-0448 §5's, a test that nothing moves.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from channel_receiver_contract import event_input
from exchange_support import reported
from sight_support import by_whom, covers_of
from story_support import AT, activation
from test_activation_state import _admitted as _admitted_with_no_sender
from test_engine import AT as ENGINE_AT
from test_engine import Harness
from test_engine_phases import (
    _BOOK,
    _call,
    _conversation,
    _event,
    _phases,
    _remember,
    _say,
    _settled,
    _the_story,
)
from test_pass_sight import _admitted
from understanding_support import recall_stage, understanding_stage

from ai_assistant.core.errors import StartLevelRefusedError
from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationEnding,
    ChannelIdentity,
    ChannelInput,
    InputSender,
    MessageAuthor,
    NewConversation,
    NewMessage,
    RecordHome,
    RoundResponse,
    Score,
    Sight,
    SightBound,
    Stamp,
    StoryActor,
    StoryNoteAuthor,
    Sureness,
    TextChannelPayload,
    ToolOutcome,
    TranscriptMessage,
    Viewers,
    derived_home,
    privacy_of,
    scores_together,
)
from ai_assistant.orchestration import cut
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    admit_channel,
)
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.channel_kinds import place_of
from ai_assistant.orchestration.chat import ChatWriter
from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.orchestration.work_facts import ReadSender, persons_work
from ai_assistant.testing import (
    FakeConversationStore,
    FakeMemoryStore,
    FakePersonModelStore,
    FakeStoryStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.testing.place_settings import FakePlaceSettingsStore
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.core.types import EpisodicMemory
    from ai_assistant.orchestration.activation_state import ActivationState

_ENTITY: Final = "entity:a-provider"

_OWNER: Final = InputSender(speaker=OWNER_PERSON_ID)
_UNIDENTIFIED: Final = InputSender(speaker=UNKNOWN)


def _stamped(speaker: object, viewers: Viewers) -> Score:
    sureness = None if speaker is UNKNOWN else Sureness.NORMAL
    return Score.of(Stamp(speaker=speaker, viewers=viewers, sureness=sureness))  # type: ignore[arg-type]


#: Anyone's: a record in a place at anyone.
_ANYONES: Final = _stamped(OWNER_PERSON_ID, Viewers.anyone())
#: The owner's alone: a sensitive chat's record, or what the page wrote.
_OWNERS_ALONE: Final = OWNERS_STAMPS
#: The entity's alone.
_ENTITYS: Final = _stamped(_ENTITY, Viewers.named((_ENTITY,)))
#: A record a place gives whose starting viewers the owner's commands set without the
#: owner: an unidentified sender's words there, naming neither the owner nor anyone.
_SET_WITHOUT_THE_OWNER: Final = _stamped(UNKNOWN, Viewers.named((_ENTITY,)))


async def _held(sight: Sight, *scores: Score) -> list[bool]:
    """Whether a memory store bound to ``sight`` holds a memory of each of ``scores``."""
    store = FakeMemoryStore(now=lambda: AT)
    for number, score in enumerate(scores):
        record = memory(f"m-{number}", "kept", said_support(when=AT, added_at=AT))
        await store.add(record.model_copy(update={"score": score}))
    bound = store.bound(sight)
    return [await bound.get(f"m-{number}") is not None for number in range(len(scores))]


def _sight_of(state: ActivationState) -> Sight:
    sight = state.sight
    assert sight is not None
    return sight


# --- the rows (ADR-0442 §14) -------------------------------------------------------------


async def test_row_a1_an_unidentified_senders_work_holds_a_record_of_anyone() -> None:
    """A1: an input from an unidentified sender, and a record whose privacy is anyone.

    ``main``: not held; its ``anyone`` bound saw no home, and the owner's bound beside it
    (``_its_owner``) the owner's domain alone, so their meet saw nothing but a message by
    its score. Now: its one requester bound and its sender bound are ``anyone`` (ADR-0420
    §6:8), which sees a record of anyone (§6:7); the owner's alone stays withheld.
    """
    sight = _sight_of(_admitted(_UNIDENTIFIED))
    assert by_whom(sight) == (SightBound.anyone(),)
    assert await _held(sight, _ANYONES, _OWNERS_ALONE) == [True, False]


async def test_row_a2_an_events_work_with_unknown_requesting_holds_no_record_of_the_owners() -> (
    None
):
    """A2: a work with no sender whose requesters are Unknown, and a record not anyone's.

    ``main``: held; its bound for whom it was for was the owner's (``_its_owner``), seeing
    every home. Now: its one requester bound is ``anyone`` (ADR-0420 §6:8), so it holds
    a record of anyone alone.
    """
    state = _admitted_with_no_sender()
    assert state.requesters == (UNKNOWN,)
    sight = _sight_of(state)
    assert by_whom(sight) == (SightBound.anyone(),)
    assert await _held(sight, _OWNERS_ALONE, _ANYONES) == [False, True]


async def test_row_a3_an_entitys_work_holds_a_record_of_anyone_or_naming_it() -> None:
    """A3: a work whose sender and requester are identified as an entity.

    ``main``: a sender with no person was an ``anyone`` bound, which saw no home, so it
    held neither. Now: an ``entity`` bound (ADR-0420 §6:7, §6:8), seeing a record whose
    privacy is anyone or names that entity.
    """
    sight = Sight.of_work(
        (_ENTITY,),
        (InputSender(speaker=_ENTITY),),
        activation="a",
        covers=None,
        ask_answered=False,
    )
    assert by_whom(sight) == (SightBound.entity(_ENTITY),)
    assert await _held(sight, _ANYONES, _ENTITYS, _OWNERS_ALONE) == [True, True, False]


async def test_row_a3_an_entity_linked_sender_admitted_as_the_engine_admits_one() -> None:
    """A3 through ``admit_channel``, as the engine admits an entity-linked sender's input.

    Its requesters are the entity alone (ADR-0418 §5:2), its sight by whom one ``entity``
    bound, and it is no person's work (``persons_work``). A3 holds its records "where its
    other bounds see it": ``main`` holds both, the record of anyone and the one naming the
    entity alone. From PI-b3b its sight also carries the ``covers`` bound of its starting
    privacy, anyone here (ADR-0449 §4:1), so it holds A3's record of anyone and not A3's
    record naming the entity alone, which does not cover anyone; none of the owner's alone.
    That narrowing is ADR-0461's row T3b (in draft), not A3's.
    """
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        None,
        clock=lambda: AT,
        id_factory=lambda: "0f8fad5b-d9cb-469f-a165-70867728950e",
        senders=(ReadSender(InputSender(speaker=_ENTITY), Sureness.NORMAL),),
        check_decides=True,
        records_mark=True,
    )
    assert state.requesters == (_ENTITY,)
    sight = _sight_of(state)
    assert by_whom(sight) == (SightBound.entity(_ENTITY),)
    assert covers_of(sight) == (Viewers.anyone(),)
    assert persons_work(state.work_facts, state.held_senders) is None
    anyones, entitys, owners = await _held(sight, _ANYONES, _ENTITYS, _OWNERS_ALONE)
    assert anyones, "A3's record of anyone: held"
    assert not entitys, "A3's record naming the entity alone: not held, its covers bound"
    assert not owners


async def test_row_a4_the_owners_work_and_act_hold_no_record_naming_neither() -> None:
    """A4: a record whose privacy names neither the owner nor anyone.

    Given only by a place or a connection whose starting viewers the owner's commands set
    without the owner. ``main``: held; its derived home is the shared things, which the
    owner's ``person`` bound saw. Now: not held by the owner's work, the owner's act, or
    ``export_domain``'s sight of the shared things (ADR-0420 §6:7, §6:9; ADR-0442 §8:4).
    """
    assert derived_home(_SET_WITHOUT_THE_OWNER) == RecordHome.shared()
    for sight in (
        _sight_of(_admitted(_OWNER)),
        Sight.of_owners_act(None),
        Sight.of_owners_act(RecordHome.shared()),
    ):
        assert await _held(sight, _SET_WITHOUT_THE_OWNER) == [False]


async def test_row_a5_the_tidy_up_reads_by_its_works_sight_alone() -> None:
    """A5: the tidy-up a work asks for.

    ``main``: its work's sight with a one-domain bound for its story's home, so a record of
    the shared things was withheld from a tidy-up of the owner's story. Now: its work's
    sight whole (ADR-0442 §8:1, ADR-0416 §4:5).
    """
    work = _sight_of(_admitted(_OWNER))
    tidy = Sight.of_tidy_up(work)
    assert tidy == work
    shared = _stamped(UNKNOWN, Viewers.anyone())
    assert derived_home(shared) == RecordHome.shared()
    assert await _held(tidy, shared) == [True]


async def test_row_a6_a_run_reads_by_its_person_bound_alone() -> None:
    """A6 (test-only: no production code drives a run): a run's reads.

    ``main``: a one-domain bound and its person, so a run over the owner's domain held no
    record of the shared things. Now: its ``person`` bound alone (ADR-0442 §8:3).
    """
    run = Sight.of_run(RecordHome.owners())
    assert run.bounds == (SightBound.person(OWNER_PERSON_ID),)
    shared = _stamped(UNKNOWN, Viewers.anyone())
    assert await _held(run, shared, _OWNERS_ALONE) == [True, True]


# --- beyond §14's rows, as ADR-0448 §5 records them --------------------------------


async def test_ruled_an_events_work_is_refused_a_note_on_the_story_it_started() -> None:
    """ADR-0448 §2:1 (PI-a's case 2): only narrows what a work may write to.

    A2's consequence: the event's sight is an ``anyone`` bound, and a story whose privacy
    is the owner alone is one it does not hold, so a note on it is refused as on one never
    written (ADR-0383 §7:5). ``main``: the note was written. Such a story arises in an
    engine whose mark is not recorded (a counting mode, tests alone: the build's score for
    its home's people, ADR-0438 §3:1, §3:2); in production only on a label read fault, an
    event's place being one the owner's commands cannot narrow; and in a test that writes
    the place's settings directly. At an event place's declared audience the story is
    anyone's and the note is written (the production-mode rows below). It holds until a
    decision provides that a work holds a story it made (ADR-0448 §2:2).
    """
    stories = FakeStoryStore(now=lambda: AT)
    built = scores_together(
        _stamped(UNKNOWN, Viewers.anyone()), _stamped(UNKNOWN, Viewers.named((OWNER_PERSON_ID,)))
    )
    assert privacy_of(built) == Viewers.named((OWNER_PERSON_ID,))
    made = await stories.create([activation("a-1")], score=built, actor=StoryActor.OWNER)
    assert made.story_id is not None
    sight = _sight_of(_admitted_with_no_sender())
    bound = stories.bound(sight)
    assert await bound.header(made.story_id) is None
    noted = await bound.append_note(
        made.story_id,
        "again",
        author=StoryNoteAuthor.PLANNING,
        score=built,
        written_during=sight.activation,
    )
    assert noted.note is None
    assert noted.refusal is not None


async def test_ruled_a_records_built_result_shown_raw_leaves_the_works_records_seen_by_none() -> (
    None
):
    """The fail-closed fallback (ADR-0448 §3:1): only narrows; reached only on a fault.

    A result is shown raw only where no view of it is set (``planning._result_value``),
    which no records-built capability production registers reaches; there its people are
    no one (``cut._raw_result_people``), and its contribution to the activation's score
    (ADR-0438 §2:3) gives every record the work writes after it a privacy of no one.
    ``main``: such a record was held by its derived home, the owner's, and the same fault
    already left the work unable to send (its mark no one under the deciding send check).
    Now: no sight sees it, the owner's work and act among them. A path feeding it in
    ordinary running is a defect fixed at its source (§3:2); the answer to a taken offer
    was one, closed by #4127 (§3:4).
    """
    contribution = cut.score_of_block(cut.RawResult("search_memories"))
    assert privacy_of(contribution) == Viewers.no_one()
    written = scores_together(OWNERS_STAMPS, contribution)
    assert derived_home(written) == RecordHome.owners()
    for sight in (_sight_of(_admitted(_OWNER)), Sight.of_owners_act(None)):
        assert await _held(sight, written) == [False]


# --- changes that move nothing shown (§14) ----------------------------------------------


async def test_unmoved_an_owners_work_or_act_holds_every_other_stored_privacy() -> None:
    """An owner's work or act, its requesters and senders the owner, save row A4.

    Every other stored privacy is anyone or names the owner, which a ``person`` bound for
    the owner sees as its home did: as on ``main``, held.
    """
    owners_default = _stamped(OWNER_PERSON_ID, Viewers.named((OWNER_PERSON_ID, _ENTITY)))
    for sight in (_sight_of(_admitted(_OWNER)), Sight.of_owners_act(None)):
        assert await _held(sight, _ANYONES, _OWNERS_ALONE, owners_default) == [True] * 3


async def test_unmoved_a_person_and_their_profile_are_held_where_main_held_them() -> None:
    """A ``Person``, and a ``Profile`` with it until PI-b (ADR-0442 §9:3, §9:4).

    ``main``: the owner's work held the owner's model by the owner's domain, and an
    unidentified sender's work, its bounds the owner's and anyone, did not. As then.
    """
    people = FakePersonModelStore()
    owners = await people.bound(_sight_of(_admitted(_OWNER))).read(OWNER_PERSON_ID)
    assert owners is not None
    assert owners.profile is not None
    unidentified = people.bound(_sight_of(_admitted(_OWNER, _UNIDENTIFIED)))
    assert await unidentified.read(OWNER_PERSON_ID) is None


async def test_unmoved_a_conversation_is_held_where_main_held_it() -> None:
    """A ``Conversation`` (ADR-0442 §9:2): the owner's sight and works hold every one, an
    empty one among them; any other work one where it holds a message of it.

    ``main``: the owner's by its home, any other by a message seen by its score. As then.
    """
    chat = FakeConversationStore()
    empty = await chat.start(score=OWNERS_STAMPS)
    for sight in (_sight_of(_admitted(_OWNER)), Sight.of_owners_act(None)):
        assert await chat.bound(sight).get(empty.id) is not None
    assert await chat.bound(_sight_of(_admitted(_UNIDENTIFIED))).get(empty.id) is None


async def test_unmoved_tasks_and_requests_are_seen_by_their_stamps_for_the_owners_work() -> None:
    """Tasks and approval requests, by their stamps in place of their person's domain.

    For an owner's work every one as before: a task's or a request's score holds its
    person's stamp (``home_score``), anyone or naming the owner, which the owner's
    ``person`` bound sees, as the owner's domain was. The hub's stamp alone is anyone's.
    The score the work's own state gives a write in the owner's domain, the one a spawn
    takes (``written_now`` at ``score_for``), is among them.
    """
    state = _admitted(_OWNER)
    sight = _sight_of(state)
    hubs = _stamped(HUB_ENTITY_ID, Viewers.anyone())
    written = state.written_now().at(state.score_for(RecordHome.owners()))
    for score in (OWNERS_STAMPS, scores_together(OWNERS_STAMPS, hubs), hubs, written):
        assert sight.sees(score)


async def test_ruled_an_events_work_is_not_listed_or_written_the_owners_conversations() -> None:
    """ADR-0445 §13's row 21, and ADR-0447 §2: only narrows what a work is shown and writes.

    An informational event's work has no sender and Unknown requesting it. ``main``: its
    sight was the owner's (``_its_owner``), so it was listed the owner's hub chat
    conversations and wrote into them through the bound store. Now: its one requester
    bound is ``anyone`` (ADR-0420 §6:8, ADR-0442 §14's row A2), so it holds such a
    conversation only through a message of it it sees (ADR-0442 §9:2, whose own note names
    this): neither listed nor written. That stands until a decision on the assistant
    starting a conversation; such a work reaches the owner on the line's chat instead, and
    nothing is built for the hub chat (ADR-0447 §2).
    """
    ids = iter(("c-owners",))
    store = FakeConversationStore(now=lambda: AT, new_id=lambda: next(ids))
    owners = (await store.start(score=OWNERS_STAMPS)).id
    state = admit_channel(
        ChannelInput(
            target=ChannelIdentity(channel_type="informational_event", instance_id="sensor"),
            payload=TextChannelPayload(text="the door opened"),
        ),
        None,
        clock=lambda: AT,
        id_factory=lambda: "60f3c223-6a54-4b06-aab8-4fc397c3d43b",
    )
    assert state.requesters == (UNKNOWN,)
    sight = _sight_of(state)
    assert by_whom(sight) == (SightBound.anyone(),)
    bound = store.bound(sight)
    assert await bound.get(owners) is None
    assert [one.id for one in await bound.recent()] == []
    stores = BoundStores(memory=FakeMemoryStore(now=lambda: AT), conversations=store)
    writer = ChatWriter(conversations=store, stores=stores, max_payload_bytes=4096)
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        sent = await writer.send(
            owners,
            NewMessage(author=MessageAuthor.ASSISTANT, text="noted", score=OWNERS_STAMPS),
        )
    finally:
        CURRENT_ACTIVATION.reset(token)
    assert sent is None
    owners_sight = _sight_of(_admitted(_OWNER))
    assert [one.id for one in await store.bound(owners_sight).recent()] == [owners]
    page = await store.transcript(owners, limit=10)
    assert page is not None
    assert page.entries == (), "the event's work wrote nothing there"


# --- case 2 in the production modes (the coordinator's correction) -------------------------


class _Deciding(AuthorizingStage):
    """The authorizer as the composition root builds it: its check of a send decides."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **{**kwargs, "send_check": SendCheckMode.DECIDE})


def _story_script() -> FakeToolCallingCompleter:
    """An event's planning: remember, start a story, then note it in the next round."""
    return FakeToolCallingCompleter.scripted(
        RoundResponse(
            calls=(
                _remember("c1", "The thermostat goes to eco mode at 18:00."),
                _call("c2", "start_matter", notes=["The thermostat's schedule."]),
            ),
        ),
        RoundResponse(
            calls=(_call("c3", "note_matter", matter="S1", note="Eco mode at 18:00 again."),)
        ),
        RoundResponse(),
    )


async def _event_in_production_modes(
    places: FakePlaceSettingsStore | None,
) -> tuple[FakeToolCallingCompleter, FakeStoryStore, Harness, EpisodicMemory, str]:
    completer = _story_script()
    stories = FakeStoryStore(now=lambda: ENGINE_AT)
    # The deciding cut re-runs a work through recall, so recall is wired (ADR-0394 §4:3).
    memories = FakeMemoryStore(now=lambda: ENGINE_AT)
    harness = Harness(
        memory=memories,
        recall=recall_stage(memories),
        understanding=understanding_stage(),
        tools=(_BOOK,),
        phases=_phases(completer, stories=stories, story_calls=True, authorizing=_Deciding),
        cut_mode=CutMode.DECIDE,
        place_settings=places,
    )
    assert harness.engine._records_mark
    result, episode = await _event(harness)
    assert result.ended is ActivationEnding.DONE
    record = episode.processing_record
    assert record is not None
    return completer, stories, harness, episode, await _the_story(stories, record.activation_id)


async def test_ruled_an_events_work_notes_its_story_at_its_places_declared_audience() -> None:
    """Case 2 in the production modes: the cut's and the send check's both decide.

    The engine records the mark (ADR-0393 §4:4's end), so the story the event's work
    starts is built at the work's mark, its place's label: an event place's declared
    audience, anyone. Its privacy is anyone, which the event's ``anyone`` bound (row A2)
    sees, so the note on it is written, as on ``main`` (ADR-0448 §2's table, its second
    row; §5's first unmoved bullet). The harness's tables let Unknown call the matter
    calls, which production's starting rows do not (ADR-0448 §2).
    """
    completer, stories, _, episode, story = await _event_in_production_modes(None)
    header = await stories.header(story)
    assert header is not None
    assert privacy_of(header.score) == Viewers.anyone()
    assert privacy_of(episode.score) == Viewers.anyone()
    page = await stories.notes(story)
    assert page is not None
    assert [one.text for one in page.notes] == [
        "The thermostat's schedule.",
        "Eco mode at 18:00 again.",
    ]
    assert [one["outcome"] for one in reported(completer.calls[2], 1)] == ["done"]


async def test_test_only_an_events_work_is_refused_a_note_where_its_place_is_the_owners() -> None:
    """Case 2 in the production modes, **test-only**: the place's settings written directly.

    The owner's commands cannot narrow an event's place: ``set_place_audience`` and
    ``set_starting_viewers`` refuse it as no place the hub has (``place_acts._hub_has``
    takes only a held connection or a conversation, and no event place is held), pinned
    below. Written to the settings store directly, the event place's audience and starting
    viewers the owner's, the story the work starts is the owner's alone, which its
    ``anyone`` bound does not see: the story is started and the episode written, but the
    note on the story is refused as on one never written (ADR-0383 §7:5). In production
    the refusal is reached only on a label read fault (the fault-only row below). ADR-0448
    §2's table, its third row.
    """
    places = FakePlaceSettingsStore()
    owner = Viewers.named((OWNER_PERSON_ID,))
    target = event_input().target
    assert isinstance(target, ChannelIdentity)
    await places.set_audience(place_of(target), owner, starting_viewers=owner)
    completer, stories, harness, episode, story = await _event_in_production_modes(places)
    header = await stories.header(story)
    assert header is not None
    assert privacy_of(header.score) == owner
    assert privacy_of(episode.score) == owner
    page = await stories.notes(story)
    assert page is not None
    assert [one.text for one in page.notes] == ["The thermostat's schedule."]
    assert [one["outcome"] for one in reported(completer.calls[2], 1)] == ["refused"]
    record = episode.processing_record
    assert record is not None
    effects = await harness.plans.activation_effects([record.activation_id])
    assert [(one.capability, one.outcome) for one in effects] == [
        ("remember_fact", ToolOutcome.SUCCEEDED),
        ("start_matter", ToolOutcome.SUCCEEDED),
    ]
    for narrowing in (
        harness.engine.set_place_audience(place_of(target), audience=owner),
        harness.engine.set_starting_viewers(place_of(target), viewers=owner),
    ):
        with pytest.raises(StartLevelRefusedError, match="no place"):
            await narrowing


async def test_fault_only_a_place_settings_read_fault_leaves_an_events_records_seen_by_none() -> (
    None
):
    """Case 2's fault-only row: the place's settings cannot be read as the work starts.

    The work's label is then no one. An event's input names no speaker to keep among its
    viewers, so the story it starts and its episode are privacy no one, seen by no sight,
    the owner's act among them, and the note is refused; so too for an unidentified
    sender's. An identified person's message takes its speaker among its viewers
    (``speakers_under``), so the owner's own work stays the owner's on the same fault (the
    next row). Only a store fault reaches it (ADR-0448 §3:3; §2's table, its last row).
    ``main``: both were held by their derived home.
    """
    places = FakePlaceSettingsStore()
    places.fail_next()
    completer, stories, _, episode, story = await _event_in_production_modes(places)
    header = await stories.header(story)
    assert header is not None
    assert privacy_of(header.score) == Viewers.no_one()
    assert privacy_of(episode.score) == Viewers.no_one()
    for score in (header.score, episode.score):
        assert not Sight.of_owners_act(None).sees(score)
    page = await stories.notes(story)
    assert page is not None
    assert [one.text for one in page.notes] == ["The thermostat's schedule."]
    assert [one["outcome"] for one in reported(completer.calls[2], 1)] == ["refused"]


async def test_unmoved_an_owners_message_on_a_place_settings_read_fault_stays_the_owners() -> None:
    """The fault-only row's bound: an identified person's message keeps its speaker.

    In the production modes, the owner's message in their hub chat while the place's
    settings cannot be read: the label is no one, but the message takes its speaker among
    its viewers (``speakers_under``), so the message and the episode stay the owner's and
    the owner's act still sees them, as on ``main`` (ADR-0448 §3's note, "an identified
    person's input moves nothing"; §5's second unmoved bullet).
    """
    memories = FakeMemoryStore(now=lambda: ENGINE_AT)
    places = FakePlaceSettingsStore()
    harness = Harness(
        memory=memories,
        recall=recall_stage(memories),
        understanding=understanding_stage(),
        tools=(_BOOK,),
        phases=_phases(
            FakeToolCallingCompleter.scripted(RoundResponse(text="Noted.")),
            authorizing=_Deciding,
        ),
        cut_mode=CutMode.DECIDE,
        place_settings=places,
    )
    assert harness.engine._records_mark
    conversation = await _conversation(harness)
    places.fail_next()
    await _say(harness, conversation, "The thermostat goes to eco mode at 18:00.")
    episode = await _settled(harness, conversation)
    owner = Viewers.named((OWNER_PERSON_ID,))
    assert privacy_of(episode.score) == owner
    assert Sight.of_owners_act(None).sees(episode.score)
    page = await harness.conversation_store.transcript(conversation, limit=100)
    assert page is not None
    said = [
        one
        for one in page.entries
        if isinstance(one, TranscriptMessage) and one.author is MessageAuthor.USER
    ]
    assert said
    assert all(privacy_of(one.score) == owner for one in said)
