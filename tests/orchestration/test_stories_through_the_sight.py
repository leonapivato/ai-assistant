"""A work's story reads and story calls go through its sight (ADR-0383 §7, §8).

Milestone 22's B8c: understanding's story candidates, the story-links stage, the story
views planning reads and planning's story calls read and write only through the stores
:class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to the sight the work
carries (§7:7, §9:1). With stores built to withhold, an unidentified sender's work is
offered no candidates, shown no story, links to nothing, and a call naming a story of the
owner's is told exactly what one naming a story never written is told (§7:5, §8:2); a
story it starts takes its work's home (§4:1, §4:4). The owner's work reads and writes as
today at every level (§6:9). In the counting build every read answers as today and writes
its count as the work's (§11:1).
"""

from __future__ import annotations

from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import phases_harness
from sight_support import by_whom
from story_support import (
    AT,
    OWNER_ONLY,
    WORK_ACTIVATION,
    activation,
    address,
    episode,
    story,
    work_of,
)
from structlog.testing import capture_logs
from understanding_support import bound_stores

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActionRequest,
    InputSender,
    MemoryWrite,
    MemoryWriteMode,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    Placement,
    ProposedCall,
    RecordHome,
    Say,
    Score,
    SightBound,
    SightMode,
    SightReader,
    Stamp,
    StoryActor,
    StoryNoteAuthor,
    StoryRefusalReason,
    Sureness,
    ToolCall,
    ToolOutcome,
    Viewers,
    converted_score,
    privacy_of,
    said_score,
    with_hubs_stamp,
)
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.phase_path import StoryReads
from ai_assistant.orchestration.remembering import EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT
from ai_assistant.orchestration.story_calls import (
    EPISODES_ARGUMENT,
    GROUP_STORY,
    INSIDE_ARGUMENT,
    INTO_ARGUMENT,
    LINK_STORY,
    MERGE_STORY,
    MOVE_STORY,
    NOTE_ARGUMENT,
    NOTE_STORY,
    NOTES_ARGUMENT,
    SPLIT_STORY,
    START_STORY,
    STORIES_ARGUMENT,
    STORY_ARGUMENT,
    TO_ARGUMENT,
    UNLINK_STORY,
    StoryCalls,
)
from ai_assistant.orchestration.story_links import StoryCandidates, StoryLinksStage, links_nothing
from ai_assistant.orchestration.story_privacy import SummaryVisibility
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeMemoryStore,
    FakePlanStore,
    FakeStoryStore,
)
from ai_assistant.testing.scores import placed_home_stamps, rescored

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.types import FrozenJson, Sight, Speaker, ToolDefinition, ToolResult
    from ai_assistant.orchestration.activation_state import ActivationState

_BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
_OWNER: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.NORMAL)
_OWNER_WEAK: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
_UNIDENTIFIED: Final = ReadSender(InputSender(speaker=UNKNOWN))
#: An entity, as a provider's linked account is (ADR-0442 §14's row A3).
_AN_ENTITY: Final = "entity:a-provider"
_LEVELS: Final = pytest.mark.parametrize("sender", [_OWNER, _OWNER_WEAK], ids=["normal", "weak"])

#: An earlier work of the owner's, in their story.
_EARLIER: Final = "a-earlier"
#: An id of the store's shape that no story was ever written under.
_NEVER: Final = "story:never"
_NOTE: Final = "Bring the tent."


class _World:
    """The story, memory and plan stores, all built to ``mode``, and the story stages over
    the one holder, as the composition root wires them; the owner's story holds an earlier
    episode of theirs and the running work's own, and carries a note."""

    def __init__(self, mode: SightMode) -> None:
        ids = count(1)
        self.stories = FakeStoryStore(
            now=lambda: AT, new_id=lambda: f"{next(ids)}", sight_mode=mode
        )
        self.memory = FakeMemoryStore(now=lambda: AT, sight_mode=mode)
        self.plans = FakePlanStore(now=lambda: AT, sight_mode=mode)
        stores = bound_stores(self.memory, self.stories, plans=self.plans)
        self.candidates = StoryCandidates(stores=stores, limit=5, lines=3, notes=2, episodes=2)
        self.links = StoryLinksStage(stores=stores)
        self.reads = StoryReads(stores=stores, short_views=self.candidates, episodes=2)
        self.calls = StoryCalls(stores=stores)
        self.trip = ""

    async def seed(self, *, own_home: RecordHome | None = None) -> None:
        """Seed the stores; ``own_home`` is the home the running work's own episode derives.

        ADR-0417 §9's note: an episode's home is derived from who speaks in it, so the
        episode of a work with no voice but an unidentified device's is the shared
        things', and so no member of the owner's story (ADR-0383 §4:7).
        """
        own = episode(WORK_ACTIVATION, open_=True)
        members = [activation(_EARLIER), activation(WORK_ACTIVATION)]
        if own_home is not None:
            own = rescored(own, home=own_home)
            members = [activation(_EARLIER)]
        await self.memory.write_atomic(
            [
                MemoryWrite(record=one, mode=MemoryWriteMode.INSERT_IF_ABSENT)
                for one in (episode(_EARLIER), own)
            ]
        )
        made = await self.stories.create(
            members,
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
        assert made.story_id is not None
        self.trip = made.story_id
        await self.stories.append_note(
            self.trip,
            _NOTE,
            author=StoryNoteAuthor.OWNER,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )

    async def candidates_of(self, sight: Sight) -> Any:
        return await self.candidates.assemble(
            (episode(_EARLIER),),
            sight=sight,
            audience=_BOUNDED,
            recalled=(self.trip,),
            place=(_EARLIER,),
        )

    async def held(self) -> tuple[Any, ...]:
        """What the store holds of the owner's story, read unbound: members and notes."""
        view = await self.stories.view(self.trip)
        notes = await self.stories.notes(self.trip)
        assert view is not None
        assert notes is not None
        return (
            tuple(entry.member for entry in view.entries),
            tuple(note.text for note in notes.notes),
        )


async def _world(mode: SightMode, *, own_home: RecordHome | None = None) -> _World:
    world = _World(mode)
    await world.seed(own_home=own_home)
    return world


def _sight(state: ActivationState) -> Sight:
    sight = state.sight
    assert sight is not None
    return sight


def _call(tool: ToolDefinition, arguments: Mapping[str, FrozenJson], *, decision: str) -> ToolCall:
    """The call acting hands the runner, the hub's arguments filled for the running work."""
    filled: dict[str, FrozenJson] = dict(arguments)
    if EPISODE_ARGUMENT in tool.system_supplied:
        filled.setdefault(EPISODE_ARGUMENT, address(WORK_ACTIVATION))
    if OUTSIDE_CONTENT_ARGUMENT in tool.system_supplied:
        filled.setdefault(OUTSIDE_CONTENT_ARGUMENT, False)
    request = ActionRequest(tool=tool, parameters=filled)
    ruling = PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")
    effect = None if tool.safe_to_repeat else f"effect:{decision}"
    made = PermissionDecision.from_request(
        request, ruling, id=decision, decided_at=AT, effect=effect
    )
    return ToolCall(request=request, decision=made)


def _naming(story_id: str) -> list[tuple[ToolDefinition, dict[str, FrozenJson]]]:
    """Every call but the tidy-up, each naming ``story_id`` wherever it names a story."""
    episodes: list[FrozenJson] = [address(_EARLIER)]
    return [
        (NOTE_STORY, {STORY_ARGUMENT: story_id, NOTE_ARGUMENT: "Pack light."}),
        (LINK_STORY, {STORY_ARGUMENT: story_id}),
        (UNLINK_STORY, {STORY_ARGUMENT: story_id}),
        (MERGE_STORY, {STORY_ARGUMENT: story_id, INTO_ARGUMENT: story_id}),
        (
            MOVE_STORY,
            {STORY_ARGUMENT: story_id, TO_ARGUMENT: story_id, EPISODES_ARGUMENT: episodes},
        ),
        (SPLIT_STORY, {STORY_ARGUMENT: story_id, EPISODES_ARGUMENT: episodes}),
        (GROUP_STORY, {STORIES_ARGUMENT: [story_id], NOTES_ARGUMENT: []}),
        (START_STORY, {NOTES_ARGUMENT: ["A trip."], INSIDE_ARGUMENT: story_id}),
    ]


async def _run_each(world: _World, story_id: str) -> list[ToolResult]:
    return [
        await world.calls.run(_call(tool, arguments, decision=f"d-{index}"))
        for index, (tool, arguments) in enumerate(_naming(story_id))
    ]


# --- an unidentified sender's work, with stores that withhold (§6's second row) -----------


async def test_an_unidentified_senders_work_is_offered_no_story_candidates() -> None:
    world = await _world(SightMode.WITHHOLD)
    with work_of(_UNIDENTIFIED) as work:
        candidates = await world.candidates_of(_sight(work))
        shown = await world.candidates.short_views(
            [world.trip],
            sight=_sight(work),
            audience=_BOUNDED,
            visibility=SummaryVisibility(owner_records=True),
        )
    assert (candidates.views, candidates.fetched, candidates.unreadable) == ((), (), False)
    assert shown == ()


async def test_an_unidentified_senders_work_sees_no_story_view() -> None:
    """Its own activation is in the owner's story, which it does not see (§7:4 names its
    episode, never a story holding it)."""
    world = await _world(SightMode.WITHHOLD)
    with work_of(_UNIDENTIFIED) as work:
        sight = _sight(work)
        read = await world.reads.read(
            WORK_ACTIVATION, sight=sight, understanding=None, audience=_BOUNDED, owner_records=True
        )
        view = await world.reads.view(
            world.trip, sight=sight, audience=_BOUNDED, owner_records=True
        )
        members = await world.reads.members([world.trip], sight=sight)
        states = await world.reads.states([world.trip], sight=sight)
    assert (read.stories, read.cited, read.unreadable) == ((), (), False)
    assert view is None
    assert members == {}
    assert states == {world.trip: None}


async def test_an_unidentified_senders_work_links_to_nothing() -> None:
    """A link naming the owner's story is refused as one naming a story never written."""
    world = await _world(SightMode.WITHHOLD)
    before = await world.held()
    with work_of(_UNIDENTIFIED) as work:
        sight = _sight(work)
        owners = await world.links.record(
            [story(world.trip)],
            sight=sight,
            activation_id=WORK_ACTIVATION,
            home=work.home,
            placement=OWNERS_SCORE,
            said=(OWNERS_SAY, Sureness.NORMAL),
            senders=(),
            requesters=(),
            facts_recorded=True,
        )
        never = await world.links.record(
            [story(_NEVER)],
            sight=sight,
            activation_id=WORK_ACTIVATION,
            home=work.home,
            placement=OWNERS_SCORE,
            said=(OWNERS_SAY, Sureness.NORMAL),
            senders=(),
            requesters=(),
            facts_recorded=True,
        )
    assert (owners.linked, owners.started) == (never.linked, never.started) == ((), None)
    assert [one.reason for one in owners.refused] == [one.reason for one in never.refused]
    assert [one.reason for one in owners.refused] == [StoryRefusalReason.UNKNOWN_STORY]
    assert await world.held() == before


@pytest.mark.parametrize(
    "home", [RecordHome.shared(), RecordHome.owners()], ids=["another-home", "owners"]
)
async def test_a_start_holding_an_episode_the_work_does_not_see_writes_nothing(
    home: RecordHome,
) -> None:
    """§4:7, §4:8 (round 1): an unidentified sender's work's understanding names an earlier
    episode in no story that its sight does not see, of the shared things or of the
    owner's. The stage cannot judge its home, so it starts no story, and its decision is,
    field for field, the one naming an episode never written gives. The episode's privacy
    names the owner alone: one of anyone that work sees (ADR-0442 §14's row A1)."""
    seen = await _world(SightMode.WITHHOLD)
    unwritten = await _world(SightMode.WITHHOLD)
    held = rescored(episode("a-unseen", placement=OWNERS_SCORE), home=home)
    await seen.memory.write_atomic(
        [MemoryWrite(record=held, mode=MemoryWriteMode.INSERT_IF_ABSENT)]
    )
    with work_of(_UNIDENTIFIED) as work:
        decisions = [
            await world.links.record(
                [activation("a-unseen")],
                sight=_sight(work),
                activation_id=WORK_ACTIVATION,
                home=work.home,
                placement=OWNERS_SCORE,
                said=(OWNERS_SAY, Sureness.NORMAL),
                senders=(),
                requesters=(),
                facts_recorded=True,
            )
            for world in (seen, unwritten)
        ]
    assert decisions[0] == decisions[1]
    assert decisions[0].started is None
    assert [(one.reason, one.member) for one in decisions[0].refused] == [
        (StoryRefusalReason.UNKNOWN_ACTIVATION, activation("a-unseen"))
    ]
    for world in (seen, unwritten):
        assert [one.story_id for one in (await world.stories.stories()).stories] == [world.trip]


@_LEVELS
async def test_the_owners_work_still_refuses_a_start_holding_a_shared_episode(
    sender: ReadSender,
) -> None:
    """§4:7: one it sees, of another home than its own, is refused as such, as today."""
    world = await _world(SightMode.WITHHOLD)
    shared = rescored(episode("a-shared"), home=RecordHome.shared())
    await world.memory.write_atomic(
        [MemoryWrite(record=shared, mode=MemoryWriteMode.INSERT_IF_ABSENT)]
    )
    with work_of(sender) as work:
        decision = await world.links.record(
            [activation("a-shared")],
            sight=_sight(work),
            activation_id=WORK_ACTIVATION,
            home=work.home,
            placement=OWNERS_SCORE,
            said=(OWNERS_SAY, Sureness.NORMAL),
            senders=(),
            requesters=(),
            facts_recorded=True,
        )
    assert decision.started is None
    assert [one.reason for one in decision.refused] == [StoryRefusalReason.ANOTHER_HOME]


async def test_a_story_call_naming_the_owners_story_is_told_what_one_never_written_is() -> None:
    """§8:2: every call naming a story the work does not see gets exactly the answer the
    same call naming a story never written gets, and nothing of the owner's is written."""
    world = await _world(SightMode.WITHHOLD)
    before = await world.held()
    with work_of(_UNIDENTIFIED):
        owners = await _run_each(world, world.trip)
        never = await _run_each(world, _NEVER)
    assert owners == never
    assert all(one.outcome is ToolOutcome.FAILED for one in owners)
    assert await world.held() == before


def _proposed(story_id: str) -> ProposedCall:
    """A move naming a note, its labels already ids, as planning's own check leaves it."""
    return ProposedCall(
        call_id="c1",
        name="move_to_matter",
        arguments={STORY_ARGUMENT: story_id, TO_ARGUMENT: _NEVER, NOTES_ARGUMENT: ["1"]},
    )


async def test_the_hub_check_naming_the_owners_story_says_what_one_never_written_says() -> None:
    world = await _world(SightMode.WITHHOLD)
    with work_of(_UNIDENTIFIED) as work:
        reasons = [
            await world.calls.refusal(_proposed(story_id), sight=_sight(work), owner_records=True)
            for story_id in (world.trip, _NEVER)
        ]
    assert reasons[0] == reasons[1] == "the story named is not there"


async def test_a_start_by_an_unidentified_senders_work_lands_in_its_works_home_whole() -> None:
    """ADR-0388 §3:1, §3:2: the story it creates is in the home its score derives (ADR-0417
    §9:2) and not its own (§7:4), and its first notes are written with it in the one
    create, so the start is done whole; the work then sees nothing of it, and a later
    note naming it is told what a note naming a story never written is told (§8:2)."""
    world = await _world(SightMode.WITHHOLD, own_home=RecordHome.shared())
    with work_of(_UNIDENTIFIED):
        result = await world.calls.run(
            _call(START_STORY, {NOTES_ARGUMENT: ["A trip."]}, decision="d")
        )
        page = await world.stories.stories()
        (started,) = [one for one in page.stories if one.story_id != world.trip]
        later = await world.calls.run(
            _call(
                NOTE_STORY,
                {STORY_ARGUMENT: started.story_id, NOTE_ARGUMENT: "Later."},
                decision="e",
            )
        )
        never = await world.calls.run(
            _call(NOTE_STORY, {STORY_ARGUMENT: _NEVER, NOTE_ARGUMENT: "Later."}, decision="e")
        )
    assert result.outcome is ToolOutcome.SUCCEEDED
    # ADR-0417 §9's note: the story carries the work's score, whose speakers do not include
    # the owner, so the home derived from it is the shared things.
    assert started.home == RecordHome.shared()
    notes = await world.stories.notes(started.story_id)
    assert notes is not None
    assert [one.text for one in notes.notes] == ["A trip."]
    assert later == never
    assert later.outcome is ToolOutcome.FAILED


# --- the owner's work, with stores that withhold: as today (§6's first row, §6:9) --------


@_LEVELS
async def test_the_owners_work_reads_its_stories_as_today(sender: ReadSender) -> None:
    withheld = await _world(SightMode.WITHHOLD)
    counted = await _world(SightMode.COUNT)
    with work_of(sender) as work:
        sight = _sight(work)
        assert await withheld.candidates_of(sight) == await counted.candidates_of(sight)
        for world in (withheld, counted):
            assert (await world.candidates_of(sight)).views
        reads = [
            (
                await world.reads.read(
                    WORK_ACTIVATION,
                    sight=sight,
                    understanding=None,
                    audience=_BOUNDED,
                    owner_records=True,
                ),
                await world.reads.view(
                    world.trip, sight=sight, audience=_BOUNDED, owner_records=True
                ),
                await world.reads.members([world.trip], sight=sight),
            )
            for world in (withheld, counted)
        ]
    assert reads[0] == reads[1]
    assert reads[0][0].stories
    assert reads[0][2] == {withheld.trip: 2}


@_LEVELS
async def test_the_owners_work_links_and_writes_as_today(sender: ReadSender) -> None:
    world = await _world(SightMode.WITHHOLD)
    other = await world.stories.create(
        [activation(_EARLIER)],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert other.story_id is not None
    with work_of(sender) as work:
        decision = await world.links.record(
            [story(other.story_id)],
            sight=_sight(work),
            activation_id=WORK_ACTIVATION,
            home=work.home,
            placement=OWNERS_SCORE,
            said=(OWNERS_SAY, Sureness.NORMAL),
            senders=(),
            requesters=(),
            facts_recorded=True,
        )
        noted = await world.calls.run(
            _call(
                NOTE_STORY, {STORY_ARGUMENT: world.trip, NOTE_ARGUMENT: "Pack light."}, decision="d"
            )
        )
    assert decision.linked == (other.story_id,)
    assert decision.refused == ()
    assert noted.outcome is ToolOutcome.SUCCEEDED
    _, notes = await world.held()
    assert notes == (_NOTE, "Pack light.")


# --- the engine's pass (ADR-0420 §6:8) ------------------------------------------------


async def test_the_engines_pass_hands_the_story_stages_its_works_sight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On a chat turn from the owner's device, every story read the candidates and the
    links stage make is a work's, bound to the owner's sight (ADR-0420 §6:8): the owner's
    ``person`` bound alone. No store writes a count (§6:10)."""
    from phases_support import chat_turn  # noqa: PLC0415 — one harness
    from test_phases_before_planning import (  # noqa: PLC0415 — one harness
        _TURN,
        _linked,
        _proposal,
        _seeded,
    )

    from ai_assistant.testing import FakeModelProvider  # noqa: PLC0415

    ids = count(1)
    stories = FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids)}")
    sights = _recording(monkeypatch, FakeStoryStore)
    trip = (
        await stories.create(
            [activation("a-1")],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
    ).story_id
    assert trip is not None
    harness = _linked(
        await _seeded(), stories, model=FakeModelProvider(_proposal(belongs_to=["S1"]))
    )
    with capture_logs() as logs:
        await chat_turn(harness, _TURN)
    works = [one for one in sights if one.reader is SightReader.WORK]
    assert works
    assert all(by_whom(one) == (SightBound.person(OWNER_PERSON_ID),) for one in works)
    assert not [one for one in logs if one["event"] == "sight_counted"]


def _recording(monkeypatch: pytest.MonkeyPatch, kind: type[Any]) -> list[Sight]:
    """Each sight a store of ``kind`` is bound to from now, in the order bound."""
    sights: list[Sight] = []
    original = kind.bound

    def bound(self: Any, sight: Sight) -> Any:
        sights.append(sight)
        return original(self, sight)

    monkeypatch.setattr(kind, "bound", bound)
    return sights


@pytest.mark.parametrize(
    "sender",
    [_UNIDENTIFIED, ReadSender(InputSender(speaker=_AN_ENTITY))],
    ids=["unidentified-row-a1", "entitys-row-a3"],
)
async def test_a_work_of_row_a1_or_a3_links_into_no_story(sender: ReadSender) -> None:
    """``links_nothing``, the coordinator's ruling: the outcome stays as on ``main``.

    ADR-0442 §14's rows A1 and A3 record what an unidentified sender's or an entity's work
    now holds, stories of anyone among it (ADR-0452 §2:1), and no row records that it may
    write a member into one. ``main``'s withholding store refused the link, the story held
    by no home that work's sight saw; so here, under the withholding build production
    makes, both links are refused as links to a story never written, and nothing is
    linked, into the owner's story and into one of the shared things alike."""
    world = await _world(SightMode.WITHHOLD)
    made = [
        (
            await world.stories.create(
                [activation(member)],
                actor=StoryActor.OWNER,
                score=placed_home_stamps(home, Placement()),
            )
        ).story_id
        for member, home in (("a-owners", RecordHome.owners()), ("a-shared", RecordHome.shared()))
    ]
    owners, shared = made
    assert owners is not None
    assert shared is not None
    with work_of(sender) as work:
        decision = await world.links.record(
            [story(owners), story(shared)],
            sight=_sight(work),
            activation_id=WORK_ACTIVATION,
            home=work.episode_home,
            placement=OWNERS_SCORE,
            said=work.said_now(),
            senders=work.held_senders,
            requesters=work.requesters or (),
            facts_recorded=work.work_facts is not None,
        )
    assert [(one.reason, one.story_id) for one in decision.refused] == [
        (StoryRefusalReason.UNKNOWN_STORY, owners),
        (StoryRefusalReason.UNKNOWN_STORY, shared),
    ]
    assert decision.linked == ()
    for story_id in (owners, shared):
        view = await world.stories.view(story_id)
        assert view is not None
        assert [entry.member for entry in view.entries] == [
            activation("a-owners" if story_id == owners else "a-shared")
        ]


@pytest.mark.parametrize(
    "sender",
    [_UNIDENTIFIED, ReadSender(InputSender(speaker=_AN_ENTITY))],
    ids=["unidentified-row-a1", "entitys-row-a3"],
)
async def test_a_work_of_row_a1_or_a3_starts_no_story_of_an_earlier_episode(
    sender: ReadSender,
) -> None:
    """``links_nothing``, the start limb: as on ``main``, where such a work saw no earlier
    episode of anyone, a start holding one is refused ``unknown_activation`` naming it, and
    no story is written. The earlier episode is anyone's, in no story."""
    world = await _world(SightMode.WITHHOLD)
    anyones = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
    earlier = episode("a-free").model_copy(update={"score": anyones})
    await world.memory.write_atomic(
        [MemoryWrite(record=earlier, mode=MemoryWriteMode.INSERT_IF_ABSENT)]
    )
    before = await world.stories.stories(limit=50)
    with work_of(sender) as work:
        decision = await world.links.record(
            [activation("a-free")],
            sight=_sight(work),
            activation_id=WORK_ACTIVATION,
            home=RecordHome.shared(),
            placement=Placement(),
            said=work.said_now(),
            senders=work.held_senders,
            requesters=work.requesters or (),
            facts_recorded=work.work_facts is not None,
        )
    assert decision.started is None
    assert [(one.reason, one.member) for one in decision.refused] == [
        (StoryRefusalReason.UNKNOWN_ACTIVATION, activation("a-free"))
    ]
    assert await world.stories.stories(limit=50) == before


_A1_A3_AND_JOINED: Final = pytest.mark.parametrize(
    "senders",
    [
        (_UNIDENTIFIED,),
        (ReadSender(InputSender(speaker=_AN_ENTITY)),),
        (_OWNER, _UNIDENTIFIED),
    ],
    ids=["unidentified-row-a1", "entitys-row-a3", "owner-and-an-unidentified-sender"],
)


@_A1_A3_AND_JOINED
async def test_a_work_with_an_unidentified_or_entity_sender_makes_no_story_call_write(
    senders: tuple[ReadSender, ...],
) -> None:
    """``links_nothing`` at planning's writing story calls: as on ``main``, where such a work
    held no story of anyone, every writing call naming a story of anyone is answered as
    the same call naming a story never written, and nothing is written. Its reads stay as
    rows A1 and A3 have them."""
    world = await _world(SightMode.WITHHOLD)
    anyones = (
        await world.stories.create(
            [activation(_EARLIER)],
            actor=StoryActor.OWNER,
            score=Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())),
        )
    ).story_id
    assert anyones is not None
    before = await world.stories.export()
    with work_of(*senders) as work:
        assert (await world.stories.bound(_sight(work)).header(anyones)) is not None
        named = await _run_each(world, anyones)
        never = await _run_each(world, _NEVER)
    assert named == never
    assert all(one.outcome is ToolOutcome.FAILED for one in named)
    assert await world.stories.export() == before


@pytest.mark.parametrize(
    ("senders", "own_home"),
    [
        ((_UNIDENTIFIED,), RecordHome.shared()),
        ((ReadSender(InputSender(speaker=_AN_ENTITY)),), RecordHome.shared()),
        ((_OWNER, _UNIDENTIFIED), RecordHome.shared()),
    ],
    ids=["unidentified-row-a1", "entitys-row-a3", "owner-and-an-unidentified-sender"],
)
async def test_such_a_work_still_starts_a_story_of_its_own_episode_alone(
    senders: tuple[ReadSender, ...], own_home: RecordHome | None
) -> None:
    """The one write that stays: a ``start_matter`` holding the work's own episode alone,
    naming no earlier episode and placed inside no larger story, which ``main`` wrote, its
    episode one its activation made (ADR-0383 §7:4). The work's own episode is seeded in
    the home its say derives, so the start's own home check passes."""
    world = await _world(SightMode.WITHHOLD, own_home=own_home)
    with work_of(*senders):
        started = await world.calls.run(
            _call(START_STORY, {NOTES_ARGUMENT: ["A trip."]}, decision="d-start")
        )
    assert started.outcome is ToolOutcome.SUCCEEDED, started


def test_who_writes_to_no_story() -> None:
    """``links_nothing``: an unidentified or an entity sender, an entity requester, the hub
    among them, or facts not recorded; never Unknown requesting alone (an event's work,
    row A2, as ADR-0448 §2 records it), nor a person's work."""
    owner = InputSender(speaker=OWNER_PERSON_ID)
    assert links_nothing((InputSender(speaker=UNKNOWN),), (OWNER_PERSON_ID,), facts_recorded=True)
    assert links_nothing((InputSender(speaker=_AN_ENTITY),), (_AN_ENTITY,), facts_recorded=True)
    assert links_nothing((), (_AN_ENTITY,), facts_recorded=True)
    assert links_nothing((), (HUB_ENTITY_ID,), facts_recorded=True)
    assert links_nothing((owner,), (OWNER_PERSON_ID,), facts_recorded=False)
    assert not links_nothing((), (UNKNOWN,), facts_recorded=True)
    assert not links_nothing((owner,), (OWNER_PERSON_ID,), facts_recorded=True)


@_A1_A3_AND_JOINED
async def test_a_guarded_works_move_is_answered_at_planning_as_main_answered_it(
    senders: tuple[ReadSender, ...],
) -> None:
    """ADR-0456 §4:1 at planning's check (``StoryCalls.refusal``): a guarded work's move
    naming a note, on a story of anyone it holds, is answered "the story named is not
    there", as the same move on a story never written, before it is authorized."""
    world = await _world(SightMode.WITHHOLD)
    anyones = (
        await world.stories.create(
            [activation(_EARLIER)],
            actor=StoryActor.OWNER,
            score=Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())),
        )
    ).story_id
    assert anyones is not None
    with work_of(*senders) as work:
        reasons = [
            await world.calls.refusal(_proposed(story_id), sight=_sight(work), owner_records=True)
            for story_id in (anyones, _NEVER)
        ]
    assert reasons[0] == reasons[1] == "the story named is not there"


@pytest.mark.parametrize(
    "by_its_requester", [True, False], ids=["entity-requester", "facts-not-recorded"]
)
async def test_a_work_guarded_by_its_requester_or_its_facts_makes_no_story_call_write(
    monkeypatch: pytest.MonkeyPatch,
    by_its_requester: bool,
) -> None:
    """ADR-0456 §4:1's other two limbs, read by the story calls from the running work: an
    owner's work whose requester is an entity, or whose facts were not recorded, writes to
    no story, each call answered as on a story never written."""
    world = await _world(SightMode.WITHHOLD)
    with work_of(_OWNER) as work:
        if by_its_requester:
            monkeypatch.setattr(work, "requesters", (_AN_ENTITY,))
        else:
            monkeypatch.setattr(type(work), "work_facts", property(lambda _state: None))
        noted = await world.calls.run(
            _call(
                NOTE_STORY, {STORY_ARGUMENT: world.trip, NOTE_ARGUMENT: "Pack light."}, decision="d"
            )
        )
        never = await world.calls.run(
            _call(NOTE_STORY, {STORY_ARGUMENT: _NEVER, NOTE_ARGUMENT: "Pack light."}, decision="e")
        )
    assert noted == never
    assert noted.outcome is ToolOutcome.FAILED


@pytest.mark.parametrize(
    "sender",
    [_UNIDENTIFIED, ReadSender(InputSender(speaker=_AN_ENTITY))],
    ids=["unidentified-row-a1", "entitys-row-a3"],
)
async def test_a_guarded_works_earlier_episode_in_a_story_is_taken_as_in_none(
    sender: ReadSender,
) -> None:
    """ADR-0456 §4:1 at the links stage: a guarded work's earlier episode that sits in a
    story of anyone is taken as in none, so the run goes to the start and is refused
    ``unknown_activation`` naming it, as ``main``, where such a work held no story, answered;
    not ``unknown_story`` naming the story."""
    world = await _world(SightMode.WITHHOLD)
    anyones = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
    earlier = episode("a-in").model_copy(update={"score": anyones})
    await world.memory.write_atomic(
        [MemoryWrite(record=earlier, mode=MemoryWriteMode.INSERT_IF_ABSENT)]
    )
    held = (
        await world.stories.create([activation("a-in")], actor=StoryActor.OWNER, score=anyones)
    ).story_id
    assert held is not None
    with work_of(sender) as work:
        assert await world.stories.bound(_sight(work)).stories_of(activation("a-in"))
        decision = await world.links.record(
            [activation("a-in")],
            sight=_sight(work),
            activation_id=WORK_ACTIVATION,
            home=RecordHome.shared(),
            placement=Placement(),
            said=work.said_now(),
            senders=work.held_senders,
            requesters=work.requesters or (),
            facts_recorded=work.work_facts is not None,
        )
    assert decision.linked == ()
    assert [(one.reason, one.member) for one in decision.refused] == [
        (StoryRefusalReason.UNKNOWN_ACTIVATION, activation("a-in"))
    ]


@_LEVELS
async def test_a_persons_work_with_no_such_sender_is_refused_no_story_write(
    sender: ReadSender,
) -> None:
    """The guard refuses nothing ``main`` allows: the owner's work, with no unidentified or
    entity sender, writes a note into its story as before."""
    world = await _world(SightMode.WITHHOLD)
    with work_of(sender):
        noted = await world.calls.run(
            _call(
                NOTE_STORY, {STORY_ARGUMENT: world.trip, NOTE_ARGUMENT: "Pack light."}, decision="d"
            )
        )
    assert noted.outcome is ToolOutcome.SUCCEEDED, noted


async def test_a_link_is_judged_against_the_home_the_works_episode_derives() -> None:
    """ADR-0383 §4:7, ADR-0431 §2:1 (the review's adversarial 1 on tree ``15fa636afaf0``):
    a link names the captured episode, so it is judged against the home that episode's
    score derives. Through the stage with no senders handed, as ``main``'s counting build
    ran it: an unidentified sender's work's episode, written at none, derives the shared
    things' home, so a link into the owner's story is refused as of another home and one
    into a story of the shared things is written. A work of row A1 links nothing in
    production (``test_a_work_of_row_a1_or_a3_links_into_no_story``)."""
    world = await _world(SightMode.WITHHOLD)
    made = [
        (
            await world.stories.create(
                [activation(member)],
                actor=StoryActor.OWNER,
                score=placed_home_stamps(home, Placement()),
            )
        ).story_id
        for member, home in (("a-owners", RecordHome.owners()), ("a-shared", RecordHome.shared()))
    ]
    owners, shared = made
    assert owners is not None
    assert shared is not None
    with work_of(_UNIDENTIFIED) as work:
        assert work.episode_home == work.home == RecordHome.owners()
        work.episode_score(with_hubs_stamp(said_score(Say.a_stranger(), Sureness.NONE)))
        assert work.episode_home == RecordHome.shared()
        decision = await world.links.record(
            [story(owners), story(shared)],
            sight=_sight(work),
            activation_id=WORK_ACTIVATION,
            home=work.episode_home,
            placement=OWNERS_SCORE,
            said=work.said_now(),
            senders=(),
            requesters=(),
            facts_recorded=True,
        )
    assert [(one.reason, one.story_id) for one in decision.refused] == [
        (StoryRefusalReason.ANOTHER_HOME, owners)
    ]
    assert decision.linked == (shared,)


async def test_the_engines_pass_hands_the_links_stage_its_episodes_home() -> None:
    """ADR-0431 §2:1: on a chat turn from a sender no link ties, the links stage is handed
    the home the work's captured episode derives, the shared things', not the work's, and
    the work's held senders, which ``links_nothing`` reads."""
    from phases_support import chat_turn  # noqa: PLC0415 — one harness
    from test_phases_before_planning import (  # noqa: PLC0415 — one harness
        _TURN,
        _proposal,
        _seeded,
        _stories,
    )
    from understanding_support import understanding_stage  # noqa: PLC0415

    from ai_assistant.testing import FakeIdentityStore, FakeModelProvider  # noqa: PLC0415

    handed: list[RecordHome] = []
    senders: list[tuple[InputSender, ...]] = []
    whom: list[tuple[tuple[Speaker, ...], bool]] = []

    class _Handed(StoryLinksStage):
        async def record(self, *args: Any, **kwargs: Any) -> Any:
            handed.append(kwargs["home"])
            senders.append(tuple(kwargs["senders"]))
            whom.append((tuple(kwargs["requesters"]), kwargs["facts_recorded"]))
            return await super().record(*args, **kwargs)

    memory = await _seeded()
    stories = _stories()
    model = FakeModelProvider(_proposal(belongs_to=["P1"]))
    harness = phases_harness(
        memory=memory,
        identities=FakeIdentityStore(),
        understanding=understanding_stage(model=model),
        stories=stories,
        story_candidates=StoryCandidates(
            stores=bound_stores(memory, stories), limit=5, lines=3, notes=2, episodes=2
        ),
        story_links=_Handed(stores=bound_stores(memory, stories)),
    )

    _, captured = await chat_turn(harness, _TURN)

    assert captured.home == RecordHome.shared()
    assert handed == [RecordHome.shared()]
    # ``links_nothing``'s wiring: the engine hands the stage the work's held senders, an
    # unidentified one among them, so the guard reads what the work's sight is made from.
    (given,) = senders
    ((requesters, facts_recorded),) = whom
    assert given
    assert facts_recorded
    record = captured.processing_record
    assert record is not None
    assert requesters == tuple(record.requesters)
    assert links_nothing(given, requesters, facts_recorded=facts_recorded)


async def test_a_storys_changes_count_no_pending_episode_the_sight_does_not_hold() -> None:
    """ADR-0420 §6:6: no count of a record left out.

    A story anyone may see holds two pending episodes, one anyone may see and one the
    owner's alone (its member entries are held with the story, ADR-0442 §9:5). An
    unidentified sender's work holds the story and is shown the first episode only, and
    its view counts that one change alone; the owner's work counts both.
    """
    world = _World(SightMode.WITHHOLD)
    anyones = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
    shared = episode("a-shared").model_copy(update={"score": anyones})
    owners = episode("a-owners", placement=OWNER_ONLY)
    await world.memory.write_atomic(
        [MemoryWrite(record=one, mode=MemoryWriteMode.INSERT_IF_ABSENT) for one in (shared, owners)]
    )
    made = await world.stories.create(
        [activation("a-shared"), activation("a-owners")], actor=StoryActor.OWNER, score=anyones
    )
    assert made.story_id is not None
    counts = []
    for sender in (_UNIDENTIFIED, _OWNER):
        with work_of(sender) as work:
            view = await world.reads.view(
                made.story_id, sight=_sight(work), audience=_BOUNDED, owner_records=True
            )
        assert view is not None
        counts.append(view.changes)
    assert privacy_of(owners.score) == Viewers.named((OWNER_PERSON_ID,))
    assert counts == [1, 2]
