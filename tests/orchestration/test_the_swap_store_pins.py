"""The swap's store pins: a work's ``covers`` bound holds at every store a block comes from.

From the swap (ADR-0455 §2:3) a work's sight carries a ``covers`` bound from its starting
privacy (``ActivationState._see``; ``Sight.of_work(..., covers=, ask_answered=)``;
``SightBound.sees_privacy``'s ``COVERS`` case), and the floor keeping's people limb is
removed over every block kind a bound store returns (ADR-0449 §5:2; ``cut.py``
``NO_BOUND_STORE``). That removal is safe only because every route by which a record of such
a kind reaches a stage reads it through a store bound to the work's sight, which leaves out a
record whose privacy does not cover the ``covers`` bound (ADR-0420 §6:3, ADR-0442 §6:1,
ADR-0455 §2's note). So each kind ADR-0457 §7's table gives a bound store, by each store
read a production route fetches it with, is pinned here: an owner's work admitted to a place
set to anyone, so its sight carries a ``covers`` bound of anyone before any ask, reading
through the store the holder binds to that sight (``BoundStores``, as the composition root
builds it, over stores built in its ``SIGHT_MODE``) is not returned a record of the owner's
alone and is returned one anyone may see; and the same owner's work at the owner's default
chat's privacy is returned the owner's, so the record is withheld by the ``covers`` bound
alone and the owner's bound by requester admits both. And the same owner's work at ADR-0455
§8's default chat with providers, its ``covers`` bound the owner, the provider and the line's
carrier, is returned anyone's record and not the owner's alone: ADR-0442 §14's row B1, a work
whose present privacy names the common providers not shown a record whose privacy is the owner
alone, at every kind and route below (rows U8 and X2 named at theirs). Each pin runs over the
canonical fakes and over the durable stores.

Two parts of a block come from no store, and so are pinned nowhere here: a ``memory`` block
a tool or a reader mints (a ``SemanticMemory`` whose people are anyone, below nothing), and a
``task`` block's live part, its running entries and a stop's account's activations, which
come from the engine's live states (``TaskManager.running``, ``TaskManager._live``), over
which the floor keeping's built test stays (ADR-0457 §7:4) rather than a store's bound.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, field
from datetime import timedelta
from itertools import count
from typing import TYPE_CHECKING, Final

import pytest
from approvals_panel_contract import BOOK
from sight_support import OWNERS_DEFAULT_CHAT, admitted, covers_of
from story_support import AT, CONVERSATION, OWNER_ONLY, activation, episode, story
from task_support import LINE, spawn_effect
from test_places_stamps_and_connection_links import _written_score
from test_the_privacies_a_work_holds import _line_viewers, _providers_and_carrier
from test_the_profiles_parts import _providers
from understanding_support import bound_stores

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalWriteAnswer,
    DueNow,
    InputPart,
    MemoryKind,
    MemoryWrite,
    MemoryWriteMode,
    MessageAuthor,
    NewMessage,
    OccurrenceState,
    PersonActHow,
    PersonModelAct,
    ProfileField,
    ProposedSuggestion,
    RequestedCall,
    Score,
    SightMode,
    Stamp,
    StoryActor,
    StoryEffectState,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    StorySummaryRefusalReason,
    SuggestionKind,
    SupportOrigin,
    Sureness,
    TaskSpawn,
    TaskWriteAnswer,
    ToolOutcome,
    TranscriptMessage,
    Viewers,
    privacy_of,
)
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.memory.person_model_store import SqlitePersonModelStore
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.memory.story_store import SqliteStoryStore
from ai_assistant.models.embeddings import HashingEmbedder
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.story_links import StoryCandidates
from ai_assistant.orchestration.story_privacy import SummaryVisibility
from ai_assistant.orchestration.story_standing import story_standing_scored
from ai_assistant.orchestration.task_scheduler import SCHEDULE
from ai_assistant.planning.sqlite_store import SqlitePlanStore
from ai_assistant.testing import (
    FakeConversationStore,
    FakeIdentityStore,
    FakeMemoryStore,
    FakePersonModelStore,
    FakePlanStore,
    FakeStoryStore,
    FakeTraceSink,
)
from ai_assistant.testing.memories import memory as a_memory
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Iterable

    from ai_assistant.core.protocols import (
        ConversationStore,
        MemoryStore,
        PersonModelStore,
        PlanStore,
        StoryStore,
    )
    from ai_assistant.core.types import MemoryRecord, Sight, StoryNoteOutcome
    from ai_assistant.orchestration.bound_stores import BoundStores

pytestmark = pytest.mark.anyio

#: The label of a record anyone may see, and of one the owner's alone.
ANYONES: Final = "anyone's"
OWNERS: Final = "the owner's alone"

#: A score whose privacy is anyone: the owner's stamp, its viewers anyone, so it derives the
#: owner's domain as :data:`~ai_assistant.testing.scores.OWNERS_STAMPS` does and differs from
#: it by its privacy alone.
_ANYONE_MAY_SEE: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
)

#: ADR-0455 §8's fixture, a default chat with providers: the common providers' group has a
#: member and the line's carrier, linked, is one (``_Hub().with_providers()`` in
#: ``test_the_profiles_parts.py``), so a default chat's starting privacy, a hub chat's or the
#: line's, is the owner and both. A ``covers`` bound holds it as viewers; no identity store
#: is read for it.
_PROVIDER: Final = "entity:the-provider"
_CARRIER: Final = "entity:the-carrier"
_WITH_PROVIDERS: Final = Viewers.named((OWNER_PERSON_ID, _PROVIDER, _CARRIER))

#: The two privacies each kind of record is written at, by label.
_SCORES: Final[dict[str, Score]] = {ANYONES: _ANYONE_MAY_SEE, OWNERS: OWNERS_STAMPS}

#: The audience posture a pass hands the routes that take one.
_BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())

#: The place the hub's own lines into the line's chat are recorded in.
_LINE_PLACE: Final = f"{LINE.channel_type}:{LINE.instance_id}"

#: The words both memories and every episode hold, so one search finds each.
_ABOUT: Final = "camping trip Riverside"

_IMPLEMENTATIONS: Final = pytest.mark.parametrize("built", ["fake", "durable"])


@dataclass
class _World:
    """The five stores, as the holder binds them, holding each kind at both privacies.

    ``labels`` reads what a read returned, an id, a text or a version, as the privacy it
    was written at.
    """

    memory: MemoryStore
    stories: StoryStore
    plans: PlanStore
    conversations: ConversationStore
    people: PersonModelStore
    stores: BoundStores
    labels: dict[str, str] = field(default_factory=dict)
    conversation_id: str = ""
    story_id: str = ""
    parents: tuple[str, ...] = ()

    def label(self, read: Iterable[str]) -> set[str]:
        """The privacies of what ``read`` names."""
        return {self.labels[one] for one in read}


type _Five = tuple[MemoryStore, StoryStore, PlanStore, ConversationStore, PersonModelStore]


def _stores(built: str) -> tuple[_Five, tuple[Callable[[], None], ...]]:
    """The five stores, canonical fakes or durable ones in memory, in the root's sight
    mode, and how each durable one is closed."""
    ids = count(1)
    mode = SightMode.WITHHOLD
    if built == "fake":
        fakes: _Five = (
            FakeMemoryStore(now=lambda: AT, sight_mode=mode),
            FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids):04d}", sight_mode=mode),
            FakePlanStore(now=lambda: AT, sight_mode=mode),
            FakeConversationStore(now=lambda: AT, sight_mode=mode),
            FakePersonModelStore(now=lambda: AT, sight_mode=mode),
        )
        return fakes, ()
    memory = SqliteMemoryStore(
        path=":memory:",
        embedder=HashingEmbedder(dimensions=64),
        traces_sink=FakeTraceSink(),
        now=lambda: AT,
        sight_mode=mode,
    )
    stories = SqliteStoryStore(
        path=":memory:", now=lambda: AT, new_id=lambda: f"{next(ids):04d}", sight_mode=mode
    )
    plans = SqlitePlanStore(path=":memory:", now=lambda: AT, sight_mode=mode)
    conversations = SqliteConversationStore(path=":memory:", now=lambda: AT, sight_mode=mode)
    people = SqlitePersonModelStore(
        path=":memory:",
        field_chars=200,
        now=lambda: AT,
        new_id=lambda kind: f"{kind}-{next(ids):03d}",
        sight_mode=mode,
    )
    closers = (memory.close, stories.close, plans.close, conversations.close, people.close)
    return (memory, stories, plans, conversations, people), closers


@contextlib.asynccontextmanager
async def _world(built: str) -> AsyncIterator[_World]:
    """A world holding every kind of record a bound store returns, at both privacies."""
    (memory, stories, plans, conversations, people), closers = _stores(built)
    world = _World(
        memory=memory,
        stories=stories,
        plans=plans,
        conversations=conversations,
        people=people,
        stores=bound_stores(
            memory, stories, people=people, conversations=conversations, plans=plans
        ),
    )
    try:
        await _hold_memory(world)
        await _hold_stories(world)
        await _hold_plans(world)
        await _hold_conversation(world)
        await _hold_person(world)
        yield world
    finally:
        for close in closers:
            close()


def _suffix(label: str) -> str:
    return "any" if label == ANYONES else "own"


async def _hold_memory(world: _World) -> None:
    """Episodes on the hub chat, the line and the schedule, and two memories.

    An episode the owner's input started, placed by no one, holds the owner's stamp at
    anyone, its trigger's; placed for the owner alone, it holds the owner's stamp at the
    owner beside it, so its privacy is the owner's (ADR-0417 §4:13).
    """
    records: list[MemoryRecord] = []
    for label, score in _SCORES.items():
        placement = None if label == ANYONES else OWNER_ONLY
        for prefix, channel in (("a", CONVERSATION), ("l", LINE), ("s", SCHEDULE)):
            activation_id = f"{prefix}-{_suffix(label)}"
            held = episode(activation_id, placement=placement, channel=channel)
            assert privacy_of(held.score) == privacy_of(score)
            records.append(held)
            world.labels[held.id] = label
            world.labels[activation_id] = label
        memory_id = f"m-{_suffix(label)}"
        records.append(a_memory(memory_id, f"The {_ABOUT} is booked.", score=score))
        world.labels[memory_id] = label
    await world.memory.write_atomic(
        [MemoryWrite(record=one, mode=MemoryWriteMode.INSERT_IF_ABSENT) for one in records]
    )


async def _hold_stories(world: _World) -> None:
    """A story anyone may see holding both hub chat episodes, a note and a summary version
    of each privacy, and part of a story of each privacy."""
    made = await world.stories.create(
        [activation("a-any"), activation("a-own")], actor=StoryActor.OWNER, score=_ANYONE_MAY_SEE
    )
    assert made.story_id is not None, made
    world.story_id = made.story_id
    world.labels[made.story_id] = ANYONES
    parents = []
    for label, score in _SCORES.items():
        parent = await world.stories.create(
            [story(made.story_id), activation("a-any")], actor=StoryActor.OWNER, score=score
        )
        assert parent.story_id is not None, parent
        parents.append(parent.story_id)
        world.labels[parent.story_id] = label
        text = f"A note {label}."
        noted = await world.stories.append_note(
            made.story_id,
            text,
            author=StoryNoteAuthor.PLANNING,
            score=score,
            written_during="a-any",
        )
        assert noted.refusal is None, noted
        world.labels[text] = label
    world.parents = tuple(parents)
    # The owner's version replaces anyone's, so a sight not holding it reads anyone's.
    for label, score in _SCORES.items():
        state = await world.stories.current_summary(made.story_id)
        assert state is not None
        text = f"A summary {label}."
        written = await world.stories.write_summary(
            made.story_id,
            StorySummaryDraft(lines=(StorySummaryLine(text=text),), outside=False, score=score),
            as_of=state.as_of,
        )
        assert written.version is not None, written
        world.labels[text] = label
        world.labels[f"version:{written.version.version}"] = label


async def _hold_plans(world: _World) -> None:
    """A request, a task, a call's effect and a line into the line's chat, of each privacy."""
    for position, (label, score) in enumerate(_SCORES.items(), start=1):
        own = _suffix(label)
        request = ApprovalRequest(
            id=f"r-{own}",
            addressees=(OWNER_PERSON_ID,),
            activation_id=f"act-r-{own}",
            round="round:1",
            call=RequestedCall(tool=BOOK, values={"date": f"the day {label}"}),
            why="You asked me to book the table.",
            written_at=AT,
            expires_at=AT + timedelta(days=1),
            score=score,
        )
        asked = await world.plans.write_approval_request(
            request,
            spawn_effect(request.activation_id).model_copy(
                update={"capability": "request_approval", "request": request.id, "score": score}
            ),
            match=None,
        )
        assert asked.answer is ApprovalWriteAnswer.WRITTEN, asked
        world.labels[request.id] = label

        task = await world.plans.write_scheduled_task(
            TaskSpawn(
                id=f"task:{own}",
                requesters=(OWNER_PERSON_ID,),
                setting_connection=None,
                when=DueNow(),
                places=(),
                instruction="check the listings",
                set_in=LINE,
                set_at=AT,
                score=score,
            ),
            spawn_effect(f"act-t-{own}").model_copy(update={"score": score}),
            match=None,
            replace_any=True,
            chain_limit=10,
            pending_limit=50,
        )
        assert task.answer is TaskWriteAnswer.WRITTEN, task
        world.labels[f"task:{own}"] = label

        # Both calls are the anyone-may-see episode's, so the standing shown it reads both.
        call = spawn_effect("a-any").model_copy(
            update={"id": f"e-{own}", "capability": "book_stay", "score": score}
        )
        await world.plans.claim_activation_effect(call, match=None)
        outcome = ToolOutcome.SUCCEEDED if label == ANYONES else ToolOutcome.FAILED
        await world.plans.finish_activation_effect(call.id, outcome)
        world.labels[call.id] = label

        line = ActivationEffect(
            id=f"line-{own}",
            activation_id=f"l-{own}",
            round="round:1",
            place=_LINE_PLACE,
            claimed_at=AT,
            text=f"A line {label}.",
            score=score,
        )
        await world.plans.claim_activation_effect(line, match=None)
        await world.plans.finish_activation_effect(
            line.id, ToolOutcome.SUCCEEDED, position=position
        )
        world.labels[line.id] = label


async def _hold_conversation(world: _World) -> None:
    """A hub chat conversation holding a message of each privacy."""
    conversation = await world.conversations.start(score=OWNERS_STAMPS)
    world.conversation_id = conversation.id
    for label, score in _SCORES.items():
        text = f"A message {label}."
        await world.conversations.append_message(
            conversation.id, NewMessage(author=MessageAuthor.ASSISTANT, text=text, score=score)
        )
        world.labels[text] = label


async def _hold_person(world: _World) -> None:
    """The owner's profile with a field of each privacy, and a suggestion of each."""
    act = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
    for (label, score), (set_field, value), (suggested, proposed) in zip(
        _SCORES.items(),
        ((ProfileField.NAME, "Leo"), (ProfileField.ADDRESS, "1 Main Street")),
        ((ProfileField.TIME_ZONE, "Europe/Lisbon"), (ProfileField.LANGUAGE, "Portuguese")),
        strict=True,
    ):
        await world.people.set_field(OWNER_PERSON_ID, set_field, value, act=act, score=score)
        world.labels[set_field.value] = label
        await world.people.record_suggestion(
            OWNER_PERSON_ID,
            ProposedSuggestion(
                kind=SuggestionKind.FIELD,
                field=suggested,
                value=proposed,
                episode_id="activation:a-any",
                part=InputPart(episode="activation:a-any"),
                origin=SupportOrigin.USER_MESSAGE,
            ),
            score=score,
        )
        world.labels[suggested.value] = label


def _sight(privacy: Viewers) -> Sight:
    """The owner's work as production admits it, in a place whose privacy is ``privacy``:
    a hub chat input at that starting privacy, before any ask, so its sight carries a
    ``covers`` bound of it beside the owner's bound by requester and by sender."""
    sight = admitted(OWNER_READ, at=AT, starting_privacy=privacy).sight
    assert sight is not None
    assert covers_of(sight) == (privacy,)
    return sight


type _Read = Callable[[_World, Sight], Awaitable[Iterable[str]]]


async def _pin(built: str, read: _Read) -> None:
    """ADR-0449 §5:2, ADR-0420 §6:3: ``read`` through the stores bound to an owner's work's
    sight whose ``covers`` bound is anyone returns anyone's record and not the owner's; the
    same work's at the owner's default chat's privacy returns the owner's.

    ADR-0442 §14's row B1 (PI-b): the same work's at ADR-0455 §8's default chat with
    providers (:data:`_WITH_PROVIDERS`) returns anyone's record and not the owner's alone.
    ``main``: shown, its floor the owner alone (read). This branch: not shown, driven here.
    """
    async with _world(built) as world:
        covered = world.label(await read(world, _sight(Viewers.anyone())))
        assert ANYONES in covered
        assert OWNERS not in covered
        owners = world.label(await read(world, _sight(OWNERS_DEFAULT_CHAT)))
        assert OWNERS in owners
        providers = world.label(await read(world, _sight(_WITH_PROVIDERS)))
        assert ANYONES in providers
        assert OWNERS not in providers


# --- message -------------------------------------------------------------------------


@_IMPLEMENTATIONS
async def test_a_hub_chats_messages_through_the_bound_conversation_stores_transcript(
    built: str,
) -> None:
    """Kind ``message``; route ``ChatReader._window`` (``ChatReader.windowed``), as
    ``LookUps``' ``_texts`` and ``EpisodeLookUpReads._medium`` read it:
    ``ConversationStore.transcript`` bound to the work's sight. ADR-0449 §5:2, ADR-0420
    §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        page = await world.stores.conversations(sight).transcript(world.conversation_id)
        assert page is not None
        return [one.text for one in page.entries if isinstance(one, TranscriptMessage)]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_lines_person_messages_through_the_bound_memory_stores_channel_episodes(
    built: str,
) -> None:
    """Kind ``message``; route ``TelegramReader.windowed``, the line's episodes:
    ``MemoryStore.channel_episodes`` bound to the work's sight. ADR-0449 §5:2, ADR-0420
    §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        page = await world.stores.memory(sight).channel_episodes(LINE, limit=20)
        return [one.record.id for one in page.entries]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_row_x2_a_lines_cards_through_the_bound_plan_stores_person_approval_requests(
    built: str,
) -> None:
    """Kind ``message``; route ``TelegramCards.on_line``, a card as its asking activation's
    message: ``PlanStore.person_approval_requests`` bound to the work's sight (its words
    then read through the bound memory store's ``get_many``, pinned below). ADR-0449 §5:2,
    ADR-0420 §6:3.

    ADR-0455 §9's row X2: the line window's cards, in the owner's line chat with providers,
    of requests other works asked at the owner alone. ``main``: shown (read). This branch:
    not shown, driven at the third sight of :func:`_pin`, a hub chat input's sight at the
    line's starting privacy (its bounds by requester and by sender are the owner's as a
    line input's are); the panel, by the owner's sight, is not driven here."""

    async def read(world: _World, sight: Sight) -> list[str]:
        held = await world.stores.plans(sight).person_approval_requests(
            OWNER_PERSON_ID, tuple(ApprovalRequestState)
        )
        return [str(one.id) for one in held]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_row_u8_a_lines_hubs_own_lines_through_the_bound_plan_stores_place_messages(
    built: str,
) -> None:
    """Kind ``message``; route ``TelegramReader._window``'s hub's lines
    (``TelegramReader._lines``): ``PlanStore.place_messages`` bound to the work's sight.
    ADR-0449 §5:2, ADR-0420 §6:3.

    ADR-0449 §9's row U8: the hub's own lines in the owner's default line chat with
    providers, each effect at the build's score at the mark at the claim, here the owner
    alone. ``main``: shown (read). This branch: not shown, driven at the third sight of
    :func:`_pin`, a hub chat input's sight at the line's starting privacy."""

    async def read(world: _World, sight: Sight) -> list[str]:
        held = await world.stores.plans(sight).place_messages(_LINE_PLACE, limit=20)
        return [one.id for one in held]

    await _pin(built, read)


# --- episode and memory --------------------------------------------------------------


@_IMPLEMENTATIONS
async def test_the_episode_windows_walk_through_the_bound_memory_stores_episodes(
    built: str,
) -> None:
    """Kind ``episode``; route ``RecentEpisodes.walk`` (``WindowsStage.windows``), its
    listing: ``MemoryStore.episodes`` bound to the work's sight. ADR-0449 §5:2, ADR-0420
    §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        page = await world.stores.memory(sight).episodes(limit=50)
        return [one.position.episode_id for one in page.items]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_episodes_and_memories_by_id_through_the_bound_memory_stores_get_many(
    built: str,
) -> None:
    """Kinds ``episode`` and ``memory``; routes ``RecentEpisodes.walk`` and ``fetch_held``
    (``WindowsStage.fetch``), ``story_standing``'s ``_shown``, ``StoryCandidates``'
    ``admitted_episodes``, ``PersonBlocks._assembled`` and ``PersonBlocks._reached``,
    ``EpisodeLookUpReads.full``, ``TaskManager._parents`` and ``TelegramCards.on_line``'s
    words: ``MemoryStore.get_many`` bound to the work's sight. ADR-0449 §5:2, ADR-0420
    §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        wanted = [one for one in world.labels if one.startswith(("activation:", "m-"))]
        return list(await world.stores.memory(sight).get_many(wanted))

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_an_episode_by_id_through_the_bound_memory_stores_get(built: str) -> None:
    """Kind ``episode``; route ``Matters.peer_read``: ``MemoryStore.get`` bound to the
    work's sight. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        memory = world.stores.memory(sight)
        found = [await memory.get(f"activation:a-{one}") for one in ("any", "own")]
        return [one.id for one in found if one is not None]

    await _pin(built, read)


@_IMPLEMENTATIONS
@pytest.mark.parametrize("kind", [MemoryKind.EPISODIC, MemoryKind.MEMORY])
async def test_episodes_and_memories_found_through_the_bound_memory_stores_search(
    built: str, kind: MemoryKind
) -> None:
    """Kinds ``episode`` and ``memory``; routes ``RecallStage.recall`` (its ``_search``),
    ``LookUps._banded`` and ``LookUps.similar``, ``EpisodeLookUpReads.search``:
    ``MemoryStore.search`` bound to the work's sight. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        found = await world.stores.memory(sight).search(_ABOUT, limit=20, kinds=(kind,))
        return [one.id for one in found.records]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_pinned_memory_through_the_bound_memory_stores_get_history(built: str) -> None:
    """Kind ``memory``; route ``PersonBlocks._reached``, a pin's or a mark's memory read
    whatever its status: ``MemoryStore.get_history`` bound to the work's sight. ADR-0449
    §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        return list(await world.stores.memory(sight).get_history(["m-any", "m-own"]))

    await _pin(built, read)


# --- matter, note, summary ------------------------------------------------------------


@_IMPLEMENTATIONS
@pytest.mark.parametrize("member", ["story", "activation"])
async def test_a_members_stories_through_the_bound_story_stores_stories_of(
    built: str, member: str
) -> None:
    """Kind ``matter``; routes ``StoryCandidates._chosen``, ``StoryReads.read``,
    ``story_standing``'s ``_related`` and ``EpisodeLookUpReads``: ``StoryStore.stories_of``
    bound to the work's sight, for a story member and an activation member. ADR-0449 §5:2,
    ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        named = story(world.story_id) if member == "story" else activation("a-any")
        held = await world.stores.stories(sight).stories_of(named)
        return [str(one.story_id) for one in held if one.story_id != world.story_id]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_storys_header_and_view_through_the_bound_story_store(built: str) -> None:
    """Kind ``matter``; routes ``StoryReads.members`` and ``story_standing_scored``, a
    story's view, and ``StoryLinks._of_another_home``, its header: ``StoryStore.view`` and
    ``StoryStore.header`` bound to the work's sight. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        stories = world.stores.stories(sight)
        held = []
        for one in world.parents:
            viewed = await stories.view(one, limit=1)
            header = await stories.header(one)
            assert (viewed is None) == (header is None)
            if viewed is not None:
                held.append(one)
        return held

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_storys_pending_notes_through_the_bound_story_stores_current_summary(
    built: str,
) -> None:
    """Kind ``note``; routes ``StoryCandidates._read`` and ``StoryReads._story``:
    ``StoryStore.current_summary``'s pending notes, bound to the work's sight. ADR-0449
    §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        state = await world.stores.stories(sight).current_summary(world.story_id)
        assert state is not None
        return [one.text for one in state.pending_notes]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_storys_notes_through_the_bound_story_stores_notes(built: str) -> None:
    """Kind ``note``; route ``StoryReads._older``, a full view's older notes:
    ``StoryStore.notes`` bound to the work's sight. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        page = await world.stores.stories(sight).notes(world.story_id)
        assert page is not None
        return [one.text for one in page.notes]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_row_u2_a_note_on_a_story_the_covers_bound_leaves_out_is_refused_as_never_written(
    built: str,
) -> None:
    """Row U2 (ADR-0449 §9), its notes' half: within one default-chat work with providers, a
    later note on a story it started, written at the owner alone (ADR-0449 §8:1). ``main``
    (read): written. From PI-b3b planning's note (``StoryCalls._note``) appends through the
    story store bound to the work's sight, whose ``covers`` bound is the owner and the
    providers, which holds no story at the owner alone: the note is refused as naming a
    story never written (ADR-0383 §8:2) and nothing is written; on a story anyone may see it
    is written, and the same work at the owner's default chat's privacy writes it on the
    owner's alone. Driven on this branch, over the fakes and the durable stores."""
    async with _world(built) as world:
        anyones, owners = world.parents
        assert (world.labels[anyones], world.labels[owners]) == (ANYONES, OWNERS)

        async def noted(story_id: str, privacy: Viewers) -> StoryNoteOutcome:
            return await world.stores.stories(_sight(privacy)).append_note(
                story_id,
                "One more thing.",
                author=StoryNoteAuthor.PLANNING,
                score=OWNERS_STAMPS,
                written_during="a-any",
            )

        before = await world.stories.notes(owners)
        assert before is not None
        refused = await noted(owners, _WITH_PROVIDERS)
        assert refused.refusal is not None
        assert refused.refusal.reason is StorySummaryRefusalReason.UNKNOWN_STORY
        after = await world.stories.notes(owners)
        assert after is not None
        assert after.notes == before.notes, "nothing is written"
        for story_id, privacy in ((anyones, _WITH_PROVIDERS), (owners, OWNERS_DEFAULT_CHAT)):
            written = await noted(story_id, privacy)
            assert written.refusal is None, written


@_IMPLEMENTATIONS
async def test_a_storys_summary_through_the_bound_story_stores_current_summary(
    built: str,
) -> None:
    """Kind ``summary``; routes ``StoryCandidates._read`` and ``StoryReads._story``:
    ``StoryStore.current_summary``'s summary, bound to the work's sight, is the newest
    version that sight holds (anyone's, where the owner's replaced it). ADR-0449 §5:2,
    ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        state = await world.stores.stories(sight).current_summary(world.story_id)
        assert state is not None
        assert state.summary is not None
        return [one.text for one in state.summary.lines]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_storys_summary_versions_through_the_bound_story_store(built: str) -> None:
    """Kind ``summary``; route ``summary_score`` (``StoryCandidates._read``), the score of
    the version a view shows: ``StoryStore.summary_versions`` bound to the work's sight.
    ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        page = await world.stores.stories(sight).summary_versions(world.story_id)
        assert page is not None
        return [f"version:{one.version}" for one in page.versions]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_storys_short_view_through_story_candidates_over_the_bound_stores(
    built: str,
) -> None:
    """Kinds ``matter``, ``note``, ``summary`` and ``episode``; route
    ``StoryCandidates.short_views`` (``StoryCandidates.candidates`` reads each view so):
    every story, summary, pending note and episode a short view is built from, read through
    the story and memory stores bound to the work's sight. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        candidates = StoryCandidates(stores=world.stores, limit=5, lines=3, notes=2, episodes=2)
        views = await candidates.short_views(
            [world.story_id, *world.parents],
            sight=sight,
            audience=_BOUNDED,
            visibility=SummaryVisibility(owner_records=True),
        )
        return [
            text
            for view in views
            for text in (
                view.story_id,
                *(one.text for one in view.lines),
                *(one.text for one in view.notes),
                *(one.id for one in view.episodes),
            )
        ]

    await _pin(built, read)


# --- standing --------------------------------------------------------------------------


@_IMPLEMENTATIONS
async def test_where_a_story_stands_through_story_standing_over_the_bound_stores(
    built: str,
) -> None:
    """Kind ``standing``; route ``StoryReads._story`` and ``StoryReads.view``, which hand
    ``story_standing_scored`` the story, memory and plan stores bound to the work's sight:
    the episodes it shows, the calls done and the stories it is part of. ADR-0449 §5:2,
    ADR-0420 §6:3."""
    states = {StoryEffectState.DONE: "e-any", StoryEffectState.NOT_DONE: "e-own"}

    async def read(world: _World, sight: Sight) -> list[str]:
        stores = world.stores
        built_from = await story_standing_scored(
            stores.stories(sight),
            stores.memory(sight),
            world.story_id,
            reader=_BOUNDED,
            plans=stores.plans(sight),
        )
        assert built_from is not None
        standing = built_from[0]
        return [
            *(str(one.activation_id) for one in standing.recent),
            *(states[one.state] for one in standing.done),
            *(str(one.story_id) for one in standing.related),
        ]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_calls_effects_through_the_bound_plan_stores_activation_effects(
    built: str,
) -> None:
    """Kinds ``standing`` and ``task``; routes ``story_standing``'s ``_done`` and
    ``TaskManager._recent`` (its ``_where_written``): ``PlanStore.activation_effects`` bound
    to the work's sight. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        held = await world.stores.plans(sight).activation_effects(["a-any"])
        return [one.id for one in held]

    await _pin(built, read)


# --- profile and suggestion ----------------------------------------------------------


@_IMPLEMENTATIONS
@pytest.mark.parametrize("part", ["profile", "suggestion"])
async def test_the_person_model_through_the_bound_person_model_stores_read(
    built: str, part: str
) -> None:
    """Kinds ``profile`` and ``suggestion``; routes ``PersonBlocks.assemble`` and
    ``PersonBlocks.pin``, and planning's re-read (``PhasePath._person_now``,
    ``place_named``): ``PersonModelStore.read`` bound to the work's sight, a profile's
    parts and the pending suggestions. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        model = await world.stores.people(sight).read(OWNER_PERSON_ID)
        assert model is not None
        if part == "profile":
            return [one.field.value for one in model.profile.parts]
        return [
            one.proposed.field.value for one in model.suggestions if one.proposed.field is not None
        ]

    await _pin(built, read)


# --- ticket and task -----------------------------------------------------------------


@_IMPLEMENTATIONS
async def test_a_works_tickets_through_the_bound_plan_stores_approval_requests(
    built: str,
) -> None:
    """Kind ``ticket``; route ``Engine._tickets_held``: ``PlanStore.approval_requests``
    bound to the work's sight. ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        held = await world.stores.plans(sight).approval_requests(["r-any", "r-own"])
        return [str(one.id) for one in held]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_listings_scheduled_tasks_through_the_bound_plan_store(built: str) -> None:
    """Kind ``task``, its scheduled part; route ``TaskManager._scheduled``:
    ``PlanStore.person_scheduled_tasks`` bound to the work's sight. The listing's running
    part comes from the engine's live states, no store: the floor keeping stays over it
    (ADR-0457 §7:4). ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        held = await world.stores.plans(sight).person_scheduled_tasks(
            OWNER_PERSON_ID, [OccurrenceState.PENDING]
        )
        return [one.id for one in held]

    await _pin(built, read)


@_IMPLEMENTATIONS
async def test_a_listings_recent_works_through_the_bound_memory_stores_schedule(
    built: str,
) -> None:
    """Kind ``task``, its recent part; route ``TaskManager._recent``: the schedule's
    episodes, ``MemoryStore.channel_episodes`` of ``SCHEDULE`` bound to the work's sight
    (their effects read as pinned above). ADR-0449 §5:2, ADR-0420 §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        page = await world.stores.memory(sight).channel_episodes(SCHEDULE, limit=20)
        return [one.record.id for one in page.entries]

    await _pin(built, read)


@_IMPLEMENTATIONS
@pytest.mark.parametrize("member", ["spawned_tasks", "scheduled_tasks"])
async def test_a_stops_account_and_a_listings_waits_through_the_bound_plan_store(
    built: str, member: str
) -> None:
    """Kind ``task``, its stored part; routes ``TaskManager._below``, a stop's account of
    the tasks below a work (``PlanStore.spawned_tasks``), and ``_waits_held``, the tasks a
    listed task waits on (``PlanStore.scheduled_tasks``), each bound to the work's sight.
    A stop's account's running and starting activations come from the engine's live states,
    no store: the floor keeping stays over them (ADR-0457 §7:4). ADR-0449 §5:2, ADR-0420
    §6:3."""

    async def read(world: _World, sight: Sight) -> list[str]:
        plans = world.stores.plans(sight)
        if member == "spawned_tasks":
            held = await plans.spawned_tasks(["act-t-any", "act-t-own"])
        else:
            held = await plans.scheduled_tasks(["task:any", "task:own"])
        return [one.id for one in held]

    await _pin(built, read)


# --- a default chat's record in the line chat, the carrier no member ------------------


async def _default_and_line(*, member: bool) -> tuple[Score, Viewers]:
    """The score a hub default chat message is written at, and the line chat's starting
    viewers, with the common providers' group holding a provider and the line's carrier
    linked: no member of the group (row X11's case), or one (ADR-0455 §8's fixture)."""
    if member:
        identities = FakeIdentityStore()
        provider, carrier = await _providers(identities)
    else:
        identities, provider, carrier = await _providers_and_carrier()
    written = await _written_score(identities)
    line = await _line_viewers(identities)
    assert line == Viewers.named((OWNER_PERSON_ID, provider, carrier)), "the premise"
    named = (provider, carrier) if member else (provider,)
    assert privacy_of(written) == Viewers.named((OWNER_PERSON_ID, *named)), "the premise"
    return written, line


@_IMPLEMENTATIONS
@pytest.mark.parametrize("member", [False, True], ids=["carrier-no-member", "carrier-a-member"])
async def test_row_x11_a_line_work_is_not_returned_a_default_chats_record_the_carrier_no_member(
    built: str, *, member: bool
) -> None:
    """ADR-0455 §9's row X11: the owner's line chat with the carrier linked and no member of
    the group, and a record at the owner and the providers. ``main``: shown (read). This
    branch: not shown, driven: a memory and a profile part at the score a hub default chat
    writes, read through the memory and person model stores bound to a work's sight at the
    line chat's starting privacy, are not returned; the hub default chat's own work is
    returned both. "Not reached once ADR-0420 §14's fifth step is done": with the carrier a
    member (ADR-0455 §8's fixture), the line's work is returned both. Each premise's
    privacies are read off the identity store, not set."""
    written, line = await _default_and_line(member=member)
    (memory, stories, plans, conversations, people), closers = _stores(built)
    try:
        await memory.add(a_memory("m-default", f"The {_ABOUT} is booked.", score=written))
        act = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
        await people.set_field(OWNER_PERSON_ID, ProfileField.NAME, "Leo", act=act, score=written)
        stores = bound_stores(
            memory, stories, people=people, conversations=conversations, plans=plans
        )

        async def held(privacy: Viewers) -> tuple[bool, bool]:
            sight = _sight(privacy)
            model = await stores.people(sight).read(OWNER_PERSON_ID)
            assert model is not None
            return (
                await stores.memory(sight).get("m-default") is not None,
                ProfileField.NAME in {one.field for one in model.profile.parts},
            )

        assert await held(privacy_of(written)) == (True, True)
        assert await held(line) == (member, member)
    finally:
        for close in closers:
            close()
