"""The swap's pins of what a default chat with providers no longer reaches (ADR-0449 §8).

From PI-b3b a work's sight carries a ``covers`` bound from its starting privacy (ADR-0449
§4:1). In a default chat with providers that is the owner and the providers' entities,
while a record a default-chat work writes once it has been shown a story's view, another
work's entry or a line window's message is scored or converted at the owner's people set,
entities left out: its privacy is the owner alone (ADR-0449 §8's table), which does not
cover the bound, so every store bound to a later default-chat work's sight leaves it out.

Each case here is a pin **of that outcome as it stands** (ADR-0449 §8:3, ADR-0457 §6:1),
not of a design: it holds until the test ADR-0449 §8:4 names passes, and the lane that
makes that test pass turns it. Every case runs on ADR-0455 §8:1's fixture: the common
providers' group has a member and the line's carrier is linked and a member, so a default
hub chat's and the line chat's starting privacy are both the owner and the two entities.
Where the engine is driven that is ``test_the_profiles_parts._Hub().with_providers()``,
whose starting privacy each case checks; where a reader or a stage is driven, the work is
admitted as the chat's reader admits one at that starting privacy
(``story_support.work_of``), and its stores are bound to its sight by the holder the
composition root builds.

**The earlier work's records** are written at the owner alone, the privacy each source of
ADR-0449 §8's table gives them, by the fixture rather than by a driven earlier work; the
one exception is a story an earlier default-chat work linked its episode into, whose
narrowing the links stage is driven to make (§8's fifth source). Each case beside them
holds a record the later work's bound covers, so it shows the read was made, and runs the
same read from a sensitive chat at the owner alone, from which the owner still reaches
every such record (ADR-0455 §7's note): a work there carries a ``covers`` bound of the
owner alone.

Each case was driven on this branch only; ``main`` is read, never run.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any, Final
from zoneinfo import ZoneInfo

import pytest
from sight_support import admitted, covers_of, holder
from story_support import AT, OWNER_ONLY, WORK_ACTIVATION, activation, episode, story, work_of
from task_support import LIMITS, OWNERS_SIGHT, pushed, write_task
from test_a_works_stop_and_tickets_sight import _ENDED, _ended
from test_a_works_stop_and_tickets_sight import _engine as _stop_engine
from test_acting import _authorized, _Invoker
from test_acting import _stage as _acting
from test_story_tidy_up import _reply, _shown, _tidy_up
from test_telegram_cards import _Rig
from test_the_profiles_parts import ADDRESS, ALONE, ASSISTANT, NAME, PINNED, _Hub, _owners
from understanding_support import bound_stores

from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ActivationStop,
    MessageAuthor,
    NewMessage,
    PeopleSet,
    ProfileField,
    RecordHome,
    Score,
    Sight,
    SightMode,
    Stamp,
    StoryActor,
    StoryNoteAuthor,
    StoryRefusalReason,
    StorySummaryDraft,
    StorySummaryLine,
    Sureness,
    ToolOutcome,
    Viewers,
    converted_score,
    privacy_of,
    viewers_cover,
)
from ai_assistant.orchestration.acting import _ALREADY_DONE, ActedOutcome, AuthorizedRound
from ai_assistant.orchestration.authorizer import _story_activations
from ai_assistant.orchestration.cut import take_cut
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.held_results import HeldResults
from ai_assistant.orchestration.story_links import StoryCandidates, StoryLinksStage
from ai_assistant.orchestration.story_privacy import SummaryVisibility
from ai_assistant.orchestration.task_manager import TaskManager
from ai_assistant.orchestration.task_rules import PersonZones
from ai_assistant.orchestration.task_scheduler import StartingEntry
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePlanStore,
    FakeStoryStore,
)
from ai_assistant.testing.parties import OWNER_READ, OWNER_SENDER

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ai_assistant.orchestration.bound_stores import BoundStores

pytestmark = pytest.mark.anyio

#: The common providers' member and the line's carrier, linked and a member, by identifier.
_PROVIDER: Final = "entity:web-search"
_CARRIER: Final = "entity:line-carrier"

#: The starting privacy of a default chat on ADR-0455 §8:1's fixture, and of a sensitive
#: chat the owner set to the owner alone (ADR-0424 §3:3).
_PLACES: Final = {
    "default": Viewers.named((OWNER_PERSON_ID, _PROVIDER, _CARRIER)),
    "sensitive": Viewers.named((OWNER_PERSON_ID,)),
}
_EACH_PLACE: Final = pytest.mark.parametrize("place", list(_PLACES))

#: What an earlier default-chat work writes once it has been shown a converted block: the
#: build's score at its mark, converted at the owner's people set, entities left out.
_EARLIERS: Final = converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE)
#: A record the later work's ``covers`` bound covers: the owner's, its viewers anyone.
_COVERING: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
)

#: The earlier default-chat work, by activation.
_EARLIER: Final = "3b0d6c5e-8f8a-4c43-9d55-2a6f0e9e1a01"
#: The line's place, as the hub's own lines into it are recorded.
_LINE_PLACE: Final = "telegram:poc-line"

_BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
_SHOWN: Final = SummaryVisibility(owner_records=True)


def test_the_fixtures_scores_are_the_owner_alone_and_anyone() -> None:
    """The premise of every case: the earlier work's records are at the owner alone, which
    covers a sensitive chat's bound and not a default chat's; the covering record covers
    both."""
    assert privacy_of(_EARLIERS) == _PLACES["sensitive"]
    assert privacy_of(_COVERING) == Viewers.anyone()


@contextlib.contextmanager
def _later(place: str) -> Iterator[Sight]:
    """A later work of the owner's runs here, admitted in ``place``: its sight carries a
    ``covers`` bound of that place's starting privacy (ADR-0449 §4:1)."""
    with work_of(OWNER_SENDER, starting_privacy=_PLACES[place]) as work:
        sight = work.sight
        assert sight is not None
        assert covers_of(sight) == (_PLACES[place],)
        yield sight


def _earlier_sight() -> Sight:
    """The earlier default-chat work's sight, as admission made it."""
    sight = admitted(
        OWNER_READ, at=AT, activation_id=_EARLIER, starting_privacy=_PLACES["default"]
    ).sight
    assert sight is not None
    return sight


class _World:
    """The memory, story and plan stores, and the holder that binds them to a work's sight."""

    def __init__(self) -> None:
        ids = iter(range(1, 1000))
        self.memory = FakeMemoryStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
        self.stories = FakeStoryStore(
            now=lambda: AT, new_id=lambda: f"{next(ids):04d}", sight_mode=SightMode.WITHHOLD
        )
        self.plans = FakePlanStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
        self.stores: BoundStores = bound_stores(self.memory, self.stories, plans=self.plans)

    async def story(self, *members: str, score: Score) -> str:
        made = await self.stories.create(
            [activation(one) for one in members], actor=StoryActor.UNDERSTANDING, score=score
        )
        assert made.story_id is not None, made
        return made.story_id

    async def note(self, story_id: str, text: str, score: Score) -> None:
        noted = await self.stories.append_note(
            story_id, text, author=StoryNoteAuthor.PLANNING, score=score, written_during=_EARLIER
        )
        assert noted.refusal is None, noted

    def views(self, sight: Sight, *story_ids: str) -> Any:
        candidates = StoryCandidates(stores=self.stores, limit=5, lines=3, notes=2, episodes=2)
        return candidates.short_views(story_ids, sight=sight, audience=_BOUNDED, visibility=_SHOWN)


def _texts(views: Any) -> set[str]:
    """Every story, summary line, note and episode the short views were built from."""
    return {
        text
        for view in views
        for text in (
            view.story_id,
            *(one.text for one in view.lines),
            *(one.text for one in view.notes),
            *(one.id for one in view.episodes),
        )
    }


# --- ADR-0449 §8:3: row U1 and §8:4's records, the engine driven ---------------------------


@_EACH_PLACE
async def test_row_u1_the_earlier_works_episode_reply_part_and_pin_through_the_engine(
    place: str,
) -> None:
    """Row U1 (ADR-0449 §9), ADR-0449 §8:1 and §8:4's episode, reply in the hub chat and
    ticketed profile change or pin: in the owner's default chat with providers a later work
    is shown none of an earlier default-chat work's episode (the episode window), its reply
    in the hub chat (the hub chat's window, read from the conversation store), a profile
    part or a pin, each at the owner alone; the address renders as not set (ADR-0454 §4:2).
    A record at anyone beside each is shown. From a sensitive chat at the owner alone each
    is shown. ``main`` (read): shown, the floor keeping reading people sets, entities left
    out. Holds until the test ADR-0449 §8:4 names passes."""
    hub = await _Hub().with_providers()
    await hub.store.add(
        episode("a-earlier", text="Book the tent at Riverside.", placement=OWNERS_SCORE)
    )
    await hub.store.add(episode("a-anyones", text="Ask about the canoe at Riverside."))
    await hub.part(ProfileField.ADDRESS, ADDRESS, ALONE)
    await hub.part(ProfileField.ASSISTANT_NAME, ASSISTANT, _owners(Viewers.anyone()))
    await hub.pinned(PINNED, ALONE)
    await hub.open(None if place == "default" else _PLACES["sensitive"])
    assert hub.conversation is not None
    for text, score in (
        ("A reply of the earlier work.", _EARLIERS),
        ("A reply anyone may see.", _COVERING),
    ):
        await hub.harness.conversation_store.append_message(
            hub.conversation, NewMessage(author=MessageAuthor.ASSISTANT, text=text, score=score)
        )

    await hub.turn("the trip to Riverside")

    (start, _) = hub.blocks.assembled[0]
    assert start is not None
    starting = hub.with_the_providers if place == "default" else _PLACES["sensitive"]
    assert start.start_privacy == starting
    shown = place == "sensitive"
    for rendered in (hub.understood(), hub.briefing()):
        assert ("Book the tent at Riverside." in rendered) is shown
        assert ("A reply of the earlier work." in rendered) is shown
        assert (ADDRESS in rendered) is shown
        assert (PINNED in rendered) is shown
        assert "Ask about the canoe at Riverside." in rendered
        assert "A reply anyone may see." in rendered
        assert ASSISTANT in rendered
    assert ("has not set how they like to be addressed" in hub.understood()) is not shown


# --- ADR-0449 §8:3: §8:4's records, through the readers bound to the later work's sight -------


@_EACH_PLACE
async def test_row_u1_the_story_it_started_its_note_and_its_tidy_ups_summary(
    place: str,
) -> None:
    """Row U1 and ADR-0449 §8:4's story it started, note it wrote on it and summary a
    tidy-up it asked for wrote: through ``StoryCandidates.short_views`` over the stores
    bound to the later work's sight, in a default chat with providers a story the earlier
    work started at the owner alone is no view, and on a story the later work holds the
    earlier work's note and the summary version at the owner alone are left out, a note
    at anyone beside them shown. From a sensitive chat each is shown. ``main`` (read): each
    shown. Holds until the test ADR-0449 §8:4 names passes."""
    world = _World()
    await world.memory.add(episode("a-anyones"))
    started = await world.story("a-anyones", score=_EARLIERS)
    held = await world.story("a-anyones", score=_COVERING)
    await world.note(held, "The earlier work's note.", _EARLIERS)
    await world.note(held, "A note anyone may see.", _COVERING)
    state = await world.stories.current_summary(held)
    assert state is not None
    written = await world.stories.write_summary(
        held,
        StorySummaryDraft(
            lines=(StorySummaryLine(text="The earlier tidy-up's summary."),),
            outside=False,
            score=_EARLIERS,
        ),
        as_of=state.as_of,
    )
    assert written.version is not None, written

    with _later(place) as sight:
        texts = _texts(await world.views(sight, started, held))

    shown = place == "sensitive"
    assert {held, "A note anyone may see.", "activation:a-anyones"} <= texts
    assert (started in texts) is shown
    assert ("The earlier work's note." in texts) is shown
    assert ("The earlier tidy-up's summary." in texts) is shown


async def test_row_u1_a_story_the_earlier_work_linked_into_is_narrowed_out_of_sight() -> None:
    """Row U1's story it later wrote into, ADR-0449 §8:4's story it later linked its
    episode into, §8's fifth source (``rule_score`` at ``StoryLinksStage``): the earlier
    default-chat work's links stage, driven, links its episode into a story at anyone the
    later work holds; the link narrows the story to the owner alone, the rule's score at
    its mark, so the later default-chat work no longer holds it, while a sensitive chat's
    still does. ``main`` (read): shown. Holds until the test ADR-0449 §8:4 names passes."""
    world = _World()
    trip = await world.story("a-anyones", score=_COVERING)
    with _later("default") as sight:
        assert trip in _texts(await world.views(sight, trip))

    linked = await StoryLinksStage(stores=world.stores).record(
        [story(trip)],
        sight=_earlier_sight(),
        activation_id=_EARLIER,
        home=RecordHome.owners(),
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert linked.linked == (trip,)
    header = await world.stories.header(trip)
    assert header is not None
    assert not viewers_cover(privacy_of(header.score), _PLACES["default"])
    assert viewers_cover(privacy_of(header.score), _PLACES["sensitive"])
    for place, shown in (("default", False), ("sensitive", True)):
        with _later(place) as sight:
            assert (trip in _texts(await world.views(sight, trip))) is shown


@_EACH_PLACE
async def test_row_u1_the_hubs_own_lines_in_the_line_window(place: str) -> None:
    """ADR-0449 §8:4's hub's own lines in the line window (row U8's read): the line work's
    window reads them from their effect records through the plan store bound to its sight
    (``PlanStore.place_messages``, ``TelegramReader._lines``); a line the earlier work sent
    at the owner alone is left out where the line chat's starting privacy names the
    providers and the carrier, one at anyone shown, and a sensitive line chat reads both.
    The window's own assembly is not driven: the store's member is its one read. ``main``
    (read): shown. Holds until the test ADR-0449 §8:4 names passes."""
    world = _World()
    for position, (name, score) in enumerate(
        (("line-earlier", _EARLIERS), ("line-anyones", _COVERING)), start=1
    ):
        line = ActivationEffect(
            id=name,
            activation_id=_EARLIER,
            round="round:1",
            place=_LINE_PLACE,
            claimed_at=AT,
            text=f"The {name}.",
            score=score,
        )
        await world.plans.claim_activation_effect(line, match=None)
        await world.plans.finish_activation_effect(name, ToolOutcome.SUCCEEDED, position=position)

    with _later(place) as sight:
        held = await world.stores.plans(sight).place_messages(_LINE_PLACE, limit=20)

    expected = ["line-earlier", "line-anyones"] if place == "sensitive" else ["line-anyones"]
    assert sorted(one.id for one in held) == sorted(expected)


# --- the Task Manager: row U1's task it spawned, X1 and §6:1's stop's account ---------------


def _manager(world: _World, *, starting: str | None = None) -> TaskManager:
    return TaskManager(
        stores=holder(plans=world.plans, memory=world.memory),
        plans=world.plans,
        running=lambda: (),
        is_running=lambda _one: False,
        starting=lambda one: one == starting,
        wake=lambda: None,
        limits=LIMITS,
        zones=PersonZones(default=ZoneInfo("UTC")),
        now=lambda: AT,
    )


@_EACH_PLACE
async def test_row_u1_and_x1_a_task_the_earlier_work_spawned_is_not_listed_nor_cancelled(
    place: str,
) -> None:
    """Row U1's task it spawned (ADR-0449 §8:4) and row X1 (ADR-0455 §7:2's first case):
    in a default chat with providers the later work's listing (``TaskManager.scheduled``)
    holds no task the earlier default-chat work spawned at the owner alone, and its cancel
    (``TaskManager.cancel``, through ``_work_plans``) is answered as for a task never
    written and cancels nothing. From a sensitive chat it is listed and cancelled, and the
    owner's own cancel, by the owner's sight, cancels it too. ``main`` (read): listed and
    cancelled. Holds until the test ADR-0449 §8:4 names passes."""
    world = _World()
    task = await write_task(world.plans, _EARLIER)
    assert privacy_of(task.score) == _PLACES["sensitive"]
    manager = _manager(world)

    with _later(place):
        listed = await manager.scheduled(OWNER_PERSON_ID)
        cancelled = await manager.cancel(task.id, person=OWNER_PERSON_ID)
        never = await manager.cancel("task:never-written", person=OWNER_PERSON_ID)

    if place == "default":
        assert listed == ()
        assert (cancelled.task, cancelled.reason) == (never.task, never.reason)
        (held,) = await world.plans.scheduled_tasks([task.id])
        assert held.pending
        owners = await manager.cancel_outside_a_work(task.id, sight=OWNERS_SIGHT)
        assert owners.task is not None
        assert not owners.task.pending
    else:
        assert [one.task_id for one in listed] == [task.id]
        assert cancelled.task is not None
        assert not cancelled.task.pending


@_EACH_PLACE
async def test_row_y5_a_stops_account_leaves_out_the_earlier_works_tasks(place: str) -> None:
    """Row Y5, ADR-0457 §6:1's second case: a later default-chat work's stop of the
    earlier one, running, accounts (``TaskManager.still_live``, its walk ``_below``
    through the plan store bound to the work's sight) for none of the tasks the earlier
    work spawned that are still pending, at the owner alone, nor the activation starting
    from one of them (``_live`` reads them from those tasks); a sensitive chat's stop
    accounts for both. ``main`` (read): listed as still live. Holds until the test
    ADR-0449 §8:4 names passes."""
    world = _World()
    waiting = await write_task(world.plans, _EARLIER)
    fired = await write_task(world.plans, _EARLIER)
    starting = await pushed(world.plans, fired)
    manager = _manager(world, starting=starting)

    with _later(place):
        live = await manager.still_live(
            _EARLIER, person=OWNER_PERSON_ID, viewer=WORK_ACTIVATION, supply=None
        )

    assert live.read
    if place == "default":
        assert (live.tasks, live.activations) == ((), ())
    else:
        assert [one.task_id for one in live.tasks] == [waiting.id]
        assert [one.task_id for one in live.activations if isinstance(one, StartingEntry)] == [
            fired.id
        ]
        assert len(live.activations) == 1


# --- ADR-0455 §7:2's other four cases ---------------------------------------------------


async def test_row_x2_the_line_windows_card_of_the_earlier_works_request() -> None:
    """Row X2, ADR-0455 §7:2's second case: the line chat's window (``TelegramCards.on_line``,
    through the plan and memory stores bound to the line work's sight) shows no card of a
    request the earlier work asked at the owner alone, waiting, where the line chat's
    starting privacy names the providers and the carrier; a sensitive line chat's window
    shows it, and the approvals panel, by the owner's sight, lists it. ``main`` (read):
    shown. Holds until the test ADR-0449 §8:4 names passes."""
    rig = _Rig()
    _, request = await rig.ask()
    assert privacy_of(request.score) == _PLACES["sensitive"]
    # The asking work's episode, at the owner alone as its request is: a card is shown only
    # where the sight returns its asking episode (second read BLK-1).
    asking = episode(str(request.activation_id), placement=OWNER_ONLY)
    assert privacy_of(asking.score) == _PLACES["sensitive"]
    await rig.memory.add(asking)

    shown: dict[str, list[str]] = {}
    for place in _PLACES:
        with _later(place) as sight:
            cards = await rig.cards.on_line(
                plans=rig.plans.bound(sight), memory=rig.memory.bound(sight)
            )
        shown[place] = [asked for _, asked in cards.values()]

    assert shown == {"default": [], "sensitive": [str(request.activation_id)]}
    panel = await rig.plans.bound(OWNERS_SIGHT).person_approval_requests(
        OWNER_PERSON_ID, (request.state,)
    )
    assert [one.id for one in panel] == [request.id]


@_EACH_PLACE
async def test_row_x3_a_tidy_up_leaves_out_the_earlier_works_notes_and_episode(
    place: str,
) -> None:
    """Row X3, ADR-0455 §7:2's third case: a tidy-up the later work asks for in a default
    chat with providers, its sight the work's (``Sight.of_tidy_up``), is shown neither the
    note the earlier work wrote on the story nor its episode, each at the owner alone, and
    is shown the note and episode at anyone; from a sensitive chat it is shown all four.
    ``main`` (read): read into the summary. Holds until the test ADR-0449 §8:4 names
    passes."""
    world = _World()
    await world.memory.add(episode("a-anyones", text="Ask about the canoe."))
    await world.memory.add(episode(_EARLIER, text="Book the tent.", placement=OWNERS_SCORE))
    trip = await world.story("a-anyones", _EARLIER, score=_COVERING)
    await world.note(trip, "The earlier work's note.", _EARLIERS)
    await world.note(trip, "A note anyone may see.", _COVERING)
    model = FakeModelProvider(_reply(["A camping trip."]))

    with _later(place) as sight:
        await _tidy_up(model, world.stories, world.memory).run(
            trip, sight=Sight.of_tidy_up(sight), tends=RecordHome.owners()
        )

    read = str(_shown(model))
    shown = place == "sensitive"
    assert "A note anyone may see." in read
    assert "Ask about the canoe." in read
    assert ("The earlier work's note." in read) is shown
    assert ("Book the tent." in read) is shown


@_EACH_PLACE
async def test_row_x4_the_cut_takes_no_voice_of_the_earlier_works_linked_episode(
    place: str,
) -> None:
    """Row X4, ADR-0455 §7:2's fourth case: the cut (``take_cut``, its link reads
    ``_linked_said`` through the stores bound to the work's sight) of a later default-chat
    work whose first pass links the earlier work's episode, at the owner alone, and the
    earlier work's story, at the owner alone, takes no voice of either, as members not
    given back; from a sensitive chat it takes the episode's voice, once for the two links
    reaching it (each episode once, ADR-0407 §5:2). ``main``
    (read): their voices count. Holds until the test ADR-0449 §8:4 names passes."""
    world = _World()
    await world.memory.add(episode(_EARLIER, placement=OWNERS_SCORE))
    trip = await world.story(_EARLIER, score=_EARLIERS)

    with _later(place) as sight:
        cut = await take_cut(
            PeopleSet.owner(),
            [activation(_EARLIER), story(trip)],
            first_pass=(),
            stories=world.stores.stories(sight),
            memory=world.stores.memory(sight),
        )

    assert (cut.links, cut.unread) == (2, 0)
    assert len(cut.linked) == (1 if place == "sensitive" else 0)


@_EACH_PLACE
async def test_row_x5_a_stop_of_the_ended_earlier_work_says_no_such_activation(
    place: str,
) -> None:
    """Row X5, ADR-0455 §7:2's fifth case: a later default-chat work's stop
    (``Engine._work_stop`` through ``Matters.stop``) of the earlier work, ended, its episode
    at the owner alone, answers ``no_such_activation``; a sensitive chat's stop, and the
    owner's own ``stop_activation`` by the owner's sight, answer ``already_ended``. ``main``
    (read): ``already_ended``. Holds until the test ADR-0449 §8:4 names passes."""
    harness = _stop_engine(SightMode.WITHHOLD)
    await _ended(harness)

    with _later(place):
        answer = await harness.engine._matters.stop(_ENDED)

    expected = (
        ActivationStop.ALREADY_ENDED if place == "sensitive" else ActivationStop.NO_SUCH_ACTIVATION
    )
    assert answer is expected
    assert await harness.engine.stop_activation(_ENDED) is ActivationStop.ALREADY_ENDED


# --- ADR-0457 §6:1's first and third cases: rows Y2 and Y12 ---------------------------------


@_EACH_PLACE
async def test_row_y2_the_earlier_works_story_is_no_candidate_and_no_link_is_made(
    place: str,
) -> None:
    """Row Y2, ADR-0457 §6:1's first case and §6:2: in a default chat with providers the
    later work is not shown the story the earlier work started at the owner alone
    (``StoryCandidates``), its links stage (``StoryLinksStage.record``) refuses a link
    naming it as one naming a story never written, and an earlier episode at anyone that
    story holds, named by understanding, belongs to no story the sight holds, so the stage
    starts a second story of it. From a sensitive chat the story is shown and both link
    into it, starting none. ``main`` (read): linked into, its episode a member. Whether a
    model proposes the start is not driven. Holds until the test ADR-0449 §8:4 names
    passes."""
    world = _World()
    await world.memory.add(episode("a-anyones"))
    trip = await world.story("a-anyones", _EARLIER, score=_EARLIERS)
    stage = StoryLinksStage(stores=world.stores)

    with _later(place) as sight:
        views = _texts(await world.views(sight, trip))
        decision = await stage.record(
            [story(trip), activation("a-anyones")],
            sight=sight,
            activation_id=WORK_ACTIVATION,
            home=RecordHome.owners(),
            placement=OWNERS_SCORE,
            said=(OWNERS_SAY, Sureness.NORMAL),
            senders=(),
            requesters=(),
            facts_recorded=True,
        )

    in_stories = await world.stories.stories_of(activation("a-anyones"))
    if place == "default":
        assert trip not in views
        assert decision.linked == ()
        assert [one.reason for one in decision.refused] == [StoryRefusalReason.UNKNOWN_STORY]
        assert decision.started is not None
        assert len(in_stories) == 2
        # §6:2: the start is at the owner alone, so no later default-chat work holds it.
        header = await world.stories.header(decision.started)
        assert header is not None
        assert not viewers_cover(privacy_of(header.score), _PLACES["default"])
    else:
        assert trip in views
        assert set(decision.linked) == {trip}
        assert decision.started is None
        assert [one.story_id for one in in_stories] == [trip]


async def _booked_earlier() -> _World:
    """The earlier default-chat work's booking, done, its effect at the owner alone, and
    the earlier work's story, at the owner alone, holding it and the later work, as
    ``main``'s links stage would have joined them."""
    world = _World()
    earlier = await _acting(world.plans).act(
        scores=lambda _call, _home, _at: _EARLIERS,
        home=RecordHome.owners(),
        sight=_earlier_sight(),
        held=HeldResults(),
        authorized=AuthorizedRound(
            activation_id=_EARLIER, round_id="r0", calls=(_authorized("book", effect="e0"),)
        ),
    )
    assert earlier.calls[0].outcome is ActedOutcome.DONE
    (effect,) = await world.plans.activation_effects([_EARLIER])
    assert privacy_of(effect.score) == _PLACES["sensitive"]
    await world.story(_EARLIER, WORK_ACTIVATION, score=_EARLIERS)
    return world


@_EACH_PLACE
@pytest.mark.parametrize("matched", ["its-stories", "the-earlier-activation"])
async def test_row_y12_a_repeat_of_the_earlier_works_booking_runs_again(
    place: str, matched: str
) -> None:
    """Row Y12, ADR-0457 §6:1's third case: the earlier default-chat work made a call not
    safe to repeat (a booking), its effect at the owner alone; the later work is a member
    of the earlier work's story, at the owner alone, as ``main``'s links stage would make
    it. In a default chat with providers acting's match (``AuthorizedRound.match``, its
    stories' activations from ``_story_activations`` through the story store bound to its
    sight) is its own alone, and even matched against the earlier activation the plan store
    bound to its sight does not hold the earlier effect (row U1's effects), so the repeat
    is claimed and runs again; from a sensitive chat it is answered ``ALREADY_DONE`` and
    nothing runs. ``main`` (read): ``ALREADY_DONE``. Acting is driven over its seams with
    the round authorizing would hand it; authorizing is not driven. Holds until the test
    ADR-0449 §8:4 names passes."""
    world = await _booked_earlier()
    invoker = _Invoker()

    with _later(place) as sight:
        stories = await _story_activations(world.stores.stories(sight), WORK_ACTIVATION)
        acted = await _acting(world.plans, invoker).act(
            scores=lambda _call, _home, _at: _EARLIERS,
            home=RecordHome.owners(),
            sight=sight,
            held=HeldResults(),
            authorized=AuthorizedRound(
                activation_id=WORK_ACTIVATION,
                round_id="r1",
                calls=(_authorized("book", decision="d1", effect="e1"),),
                story_activations=stories if matched == "its-stories" else (_EARLIER,),
            ),
        )

    (one,) = acted.calls
    assert (_EARLIER in stories) is (place == "sensitive")
    if place == "default":
        assert one.outcome is ActedOutcome.DONE
        assert len(invoker.calls) == 1
    else:
        assert (one.outcome, one.reason) == (ActedOutcome.NOT_DONE, _ALREADY_DONE)
        assert invoker.calls == []


# --- row Y3: a provider added after records were written -------------------------------------


@pytest.mark.parametrize("change", ["added", "removed", "sensitive"])
async def test_row_y3_a_provider_added_after_a_part_was_written(change: str) -> None:
    """Row Y3 (ADR-0457 §9): a profile part set at the owner and the group's members as
    resolved when it was written is not shown to a later default-chat work once a common
    provider is added to the group (its starting privacy names the new one, which the
    part's privacy does not), rendering as not set; a part at anyone and one written since,
    at the owner and every member, are shown. From a sensitive chat at the owner alone all
    are shown, and removing a provider instead hides nothing. ``main`` (read): shown, the
    floor keeping reading people sets, entities left out. The hub chat's earlier person
    messages, the row's other named record, are not driven here. Holds until the test
    ADR-0449 §8:4 names passes."""
    hub = await _Hub().with_providers()
    await hub.part(ProfileField.NAME, NAME, _owners(hub.with_the_providers))
    newer = (await hub.identities.create_entity(by=OWNER_PERSON_ID)).record_id
    assert newer is not None
    members = (hub.provider, hub.carrier, newer) if change != "removed" else (hub.carrier,)
    await hub.identities.set_group_members(COMMON_PROVIDERS_GROUP_ID, members, by=OWNER_PERSON_ID)
    since = Viewers.named((OWNER_PERSON_ID, *members))
    await hub.part(ProfileField.ADDRESS, ADDRESS, _owners(since))
    await hub.part(ProfileField.ASSISTANT_NAME, ASSISTANT, _owners(Viewers.anyone()))
    await hub.open(_PLACES["sensitive"] if change == "sensitive" else None)

    await hub.turn()

    (start, _) = hub.blocks.assembled[0]
    assert start is not None
    assert start.start_privacy == (_PLACES["sensitive"] if change == "sensitive" else since)
    for rendered in (hub.understood(), hub.briefing()):
        assert ADDRESS in rendered
        assert ASSISTANT in rendered
        assert (NAME in rendered) is (change != "added")
