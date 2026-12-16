"""The stages before planning, driven through the engine on the phase path (ADR-0309 §3).

ADR-0309 §3's table keeps rows 1-5 as their own decisions placed them: the conversation,
the windows, recall, understanding and the story links run before planning on the
phases exactly as they do today. ``test_engine_understanding``, ``test_engine_windows``,
``test_engine_story_links`` and ``test_engine_recall_stories`` drove these cases through
the old table, which the switch lane retired; each case here is one of them run with
the phases wired, so it stays pinned once the switch lands. Recall's own cases are in
``test_phases_recall.py``.
"""

from __future__ import annotations

import json
from datetime import timedelta
from itertools import count
from typing import TYPE_CHECKING, Any, Final

from phases_support import chat_turn, entries, event, phases_harness, processing, written
from story_support import activation, address, episode, failing, memory_of, story
from structlog.testing import capture_logs
from test_engine import AT
from understanding_support import (
    EPISODE_LIMIT,
    STATED_PROPOSAL,
    Container,
    Rendered,
    bound_stores,
    recall_stage,
    rendered,
    understanding_stage,
)

from ai_assistant.core.types import (
    ControllerRule,
    ControllerStage,
    Placement,
    RecallOutcome,
    RecordHome,
    Sight,
    StageOutcome,
    StoryActor,
    StoryChange,
    UnderstandingProducer,
)
from ai_assistant.orchestration.story_links import StoryCandidates, StoryLinksStage
from ai_assistant.orchestration.understanding import RecentEpisodes, Windows, WindowsStage
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakeStoryStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.scores import placed_home_stamps
from ai_assistant.testing.tool_calling import DEFAULT_ROUND_TEXT

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from test_engine import Harness

    from ai_assistant.core.types import (
        EpisodicMemory,
        Message,
        OfferedTool,
        PlanningExchange,
        RoundResponse,
        StoryMember,
    )
    from ai_assistant.orchestration.disclosure import TurnSupply
    from ai_assistant.orchestration.understanding import ChannelWindow

_S = ControllerStage
_R = ControllerRule
_DONE = StageOutcome.DONE

_UTTERANCE: Final = "Is our camping trip still on?"
_TURN: Final = "The canoe is booked for Sunday."
#: The episode window's one episode on recall's cases: recent, and sharing no word
#: recall would keep it by.
_WINDOWED: Final = "Plan the drive to Riverside."
_SEEDED: Final = (address("a-old"), address("a-new"))


def _sent(model: FakeModelProvider, call: int = -1) -> Rendered:
    """What understanding's call ``call`` was sent, read back by its sections."""
    return rendered(model.calls[call].messages)


def _origin_memory(model: FakeModelProvider, call: int) -> list[Container]:
    """The stimuli in memory recorded at the stimulus's origin (ADR-0353 §2)."""
    return _sent(model, call).containers("Stimulus origin memory")


def _proposal(**fields: Any) -> str:
    return json.dumps(json.loads(STATED_PROPOSAL) | fields)


def _stories() -> FakeStoryStore:
    ids = count(1)
    return FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids)}")


async def _seeded() -> FakeMemoryStore:
    """A store holding one earlier activation's episode, ``a-1``, at the harness's instant."""
    return await memory_of(episode("a-1", at=AT), now=AT)


async def _recall_seeded() -> FakeMemoryStore:
    """``a-old``, which recall keeps by the turn's words, and ``a-new``, the window's one."""
    return await memory_of(
        episode("a-old", at=AT - timedelta(days=3), text=_TURN),
        episode("a-new", at=AT - timedelta(hours=1), text=_WINDOWED),
        now=AT,
    )


async def _story(stories: FakeStoryStore, activation_id: str) -> str:
    story_id = (
        await stories.create(
            [activation(activation_id)],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
    ).story_id
    assert story_id is not None
    return story_id


async def _members(stories: FakeStoryStore, story_id: str) -> list[tuple[StoryMember, StoryActor]]:
    view = await stories.view(story_id)
    assert view is not None
    return [(entry.member, entry.actor) for entry in view.entries]


class _Order:
    """One list every seam a case orders appends to, so the sequence is one fact."""

    def __init__(self) -> None:
        self.seen: list[str] = []

    def model(
        self, name: str, reply: str | Callable[[Sequence[Message]], str]
    ) -> FakeModelProvider:
        def answer(messages: Sequence[Message]) -> str:
            self.seen.append(name)
            return reply(messages) if callable(reply) else reply

        return FakeModelProvider(answer)


class _ForgetsWhatItChose(WindowsStage):
    """A windows stage whose chosen episodes are deleted before understanding fetches them."""

    def __init__(self, memory: FakeMemoryStore) -> None:
        super().__init__(
            episodes=RecentEpisodes(memory=memory, limit=EPISODE_LIMIT).walk,
            stores=bound_stores(memory),
        )
        self._memory = memory
        self.chosen: list[tuple[str, ...] | None] = []

    async def assemble(
        self,
        channel: ChannelWindow,
        *,
        sight: Sight,
        audience: TurnSupply,
        episodes: bool,
        admits: Callable[[EpisodicMemory], bool] | None = None,
    ) -> Windows:
        windows = await super().assemble(
            channel, sight=sight, audience=audience, episodes=episodes, admits=admits
        )
        self.chosen.append(windows.episode_ids)
        for episode_id in windows.episode_ids or ():
            await self._memory.delete(episode_id)
        return windows


# --- understanding (ADR-0276) ----------------------------------------------------------------


class _OrderedCompleter(FakeToolCallingCompleter):
    """The default planning round, appending ``plan`` to the case's one order first."""

    def __init__(self, order: _Order) -> None:
        super().__init__()
        self._order = order

    async def respond(
        self,
        exchange: PlanningExchange,
        tools: Sequence[OfferedTool],
        *,
        model: str | None = None,
    ) -> RoundResponse:
        self._order.seen.append("plan")
        return await super().respond(exchange, tools, model=model)


async def test_a_turn_records_version_one_understood_before_it_was_planned() -> None:
    """§5: once the conversation resolved, and before planning's first round."""
    order = _Order()
    model = order.model("understand", STATED_PROPOSAL)
    harness = phases_harness(
        _OrderedCompleter(order), understanding=understanding_stage(model=model)
    )
    _, episode = await chat_turn(harness, _UTTERANCE)
    assert order.seen == ["understand", "plan"]
    assert _sent(model).stimulus == _UTTERANCE
    record = processing(episode)
    (understood,) = record.understanding
    assert understood.version == 1
    assert understood.producer is UnderstandingProducer.INTERPRETATION
    assert understood.meaning == "The input means what it says."
    assert record.understanding_omitted is None
    assert record.understanding_elided == 0


async def test_an_event_is_understood_before_planning_over_its_supplied_window() -> None:
    order = _Order()
    model = order.model("understand", STATED_PROPOSAL)
    harness = phases_harness(
        _OrderedCompleter(order), understanding=understanding_stage(model=model)
    )
    result, episode = await event(harness)
    assert result.capture.state == "recorded"
    assert order.seen == ["understand", "plan"]
    sent = _sent(model)
    (words,) = sent.tags("The stimulus")
    assert (words.name, words.get("from")) == ("received", "informational_event:thermostat-1")
    assert "a report from informational_event:thermostat-1" in sent.section("The stimulus")
    assert sent.labelled("Stimulus origin knowledge") == ["H1"]
    record = processing(episode)
    assert [u.version for u in record.understanding] == [1]
    assert record.understanding_omitted is None


async def test_an_event_captured_on_one_channel_is_in_a_conversations_episode_window() -> None:
    """§4: across every channel, attributed from the record as a report received."""
    model = FakeModelProvider(STATED_PROPOSAL)
    harness = phases_harness(understanding=understanding_stage(model=model))
    await event(harness)
    await chat_turn(harness, _UTTERANCE)
    (episode,) = _sent(model).containers("Short-term memory")
    assert episode.label == "P1"
    assert episode.get("origin") == "a connected source"
    assert episode.get("outside") == "yes"
    words, understood, _ = episode.tags
    assert (words.name, words.get("from")) == ("received", "informational_event:thermostat-1")
    assert words.text == "The thermostat entered eco mode at 18:00."
    assert understood.text == "The input means what it says."


async def test_a_second_turn_sees_the_first_under_h_and_not_again_under_p() -> None:
    """§3's same-exchange rule, end to end: the earlier turn is not in the P window (#2899).

    The reader links the first message to the activation that took it in and the reply
    to the one that wrote it (ADR-0303 §7:1), so both are identified by that
    activation's episode: the exchange is rendered once, as its two messages.
    """
    model = FakeModelProvider(STATED_PROPOSAL)
    harness = phases_harness(understanding=understanding_stage(model=model))
    conversation, _ = await chat_turn(harness, "Find a campsite.")
    await chat_turn(harness, _UTTERANCE, conversation=conversation, message_id="m-2")
    sent = _sent(model)
    # The window is the transcript: the first message, then the reply planning wrote.
    asked, understood, replied = sent.tags("Stimulus origin knowledge")
    assert [asked.get("label"), replied.get("label")] == ["H1", "H2"]
    assert (asked.get("from"), replied.get("from")) == ("the owner", "the system")
    # ADR-0353 §2:4: the first message carries its episode's latest understanding, once.
    assert (understood.name, understood.text) == ("understood", "The input means what it says.")
    assert sent.containers("Short-term memory") == []
    assert sent.containers("Stimulus origin memory") == []


# --- the windows (ADR-0282) ----------------------------------------------------------------


async def test_understanding_renders_the_episodes_the_windows_stage_chose() -> None:
    memory = FakeMemoryStore(now=lambda: AT)
    model = FakeModelProvider(STATED_PROPOSAL)
    harness = phases_harness(memory=memory, understanding=understanding_stage(model=model))
    await chat_turn(harness, "My dentist is Dr Rao.")
    await chat_turn(harness, "Who is my dentist?")
    # The earlier turn is another conversation of the hub chat, so another origin.
    (shown,) = _sent(model, 1).containers("Short-term memory")
    assert shown.label == "P1"
    assert shown.tags[0].text == "My dentist is Dr Rao."


async def test_a_window_episode_forgotten_before_understanding_is_not_rendered() -> None:
    """ADR-0282 §2, §5: a fetch returns current versions; a missing id is recorded and
    left out, and is not an error."""
    memory = FakeMemoryStore(now=lambda: AT)
    model = FakeModelProvider(STATED_PROPOSAL)
    await chat_turn(
        phases_harness(memory=memory, understanding=understanding_stage(model=model)),
        "My dentist is Dr Rao.",
    )
    windows = _ForgetsWhatItChose(memory)
    harness = phases_harness(
        memory=memory, understanding=understanding_stage(model=model), windows=windows
    )
    with capture_logs() as logs:
        await chat_turn(harness, "Who is my dentist?")
    (chosen,) = windows.chosen
    assert chosen is not None
    assert len(chosen) == 1
    assert _sent(model, 1).section("Short-term memory").startswith("Nothing is shown")
    (fetch,) = [
        log for log in logs if log["event"] == "stage_fetch" and log["stage"] == "understanding"
    ]
    assert (fetch["fetched"], fetch["missing"]) == (1, 1)


# --- the story links (ADR-0300 §6) ---------------------------------------------------------


def _linked(
    memory: FakeMemoryStore,
    stories: FakeStoryStore,
    *,
    model: FakeModelProvider,
    wired: bool = True,
) -> Harness:
    return phases_harness(
        memory=memory,
        understanding=understanding_stage(model=model),
        stories=stories,
        story_candidates=StoryCandidates(
            stores=bound_stores(memory, stories), limit=5, lines=3, notes=2, episodes=2
        )
        if wired
        else None,
        story_links=StoryLinksStage(stores=bound_stores(memory, stories)) if wired else None,
    )


async def test_a_turn_links_its_activation_into_the_story_it_named() -> None:
    stories = _stories()
    trip = (
        await stories.create(
            [activation("a-1")],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
    ).story_id
    assert trip is not None
    model = FakeModelProvider(_proposal(belongs_to=["S1"]))
    harness = _linked(await _seeded(), stories, model=model)

    _, episode = await chat_turn(harness, _TURN)

    record = processing(episode)
    assert entries(record)[2:4] == [
        (_S.UNDERSTANDING, _R.NOT_UNDERSTOOD, _DONE),
        (_S.STORY_LINKS, _R.STORY_LINKS_UNRECORDED, _DONE),
    ]
    assert record.understanding[-1].story_links == (story(trip),)
    now = activation(record.activation_id)
    assert (now, StoryActor.UNDERSTANDING) in await _members(stories, trip)
    log = await stories.log(trip)
    assert log is not None
    assert (log.lines[-1].change, log.lines[-1].trigger) == (
        StoryChange.ADDED,
        record.activation_id,
    )
    # §6:5: the candidate was shown under its label.
    (shown,) = _sent(model, 0).containers("Matters")
    assert shown.label == "S1"


async def test_an_earlier_episode_in_no_story_starts_one_with_the_activation() -> None:
    stories = _stories()
    harness = _linked(
        await _seeded(), stories, model=FakeModelProvider(_proposal(belongs_to=["P1"]))
    )

    _, episode = await chat_turn(harness, _TURN)

    record = processing(episode)
    assert record.understanding[-1].story_links == (activation("a-1"),)
    (started,) = (await stories.stories()).stories
    assert await _members(stories, started.story_id) == [
        (activation("a-1"), StoryActor.UNDERSTANDING),
        (activation(record.activation_id), StoryActor.UNDERSTANDING),
    ]


async def test_a_follow_up_links_the_conversation_s_earlier_turn_through_its_h_label() -> None:
    """ADR-0301 §1: the earlier turn reaches the call only as H1, and still starts a story."""
    stories = _stories()
    model = FakeModelProvider.scripted(STATED_PROPOSAL, _proposal(belongs_to=["H1"]))
    harness = _linked(FakeMemoryStore(now=lambda: AT), stories, model=model)
    conversation, first = await chat_turn(harness, "Plan the camping trip.")
    earlier = processing(first).activation_id

    _, episode = await chat_turn(harness, _TURN, conversation=conversation, message_id="m-2")

    item, *_ = _sent(model, 1).tags("Stimulus origin knowledge")
    assert item.get("label") == "H1"
    record = processing(episode)
    assert record.understanding[-1].story_links == (activation(earlier),)
    (started,) = (await stories.stories()).stories
    assert await _members(stories, started.story_id) == [
        (activation(earlier), StoryActor.UNDERSTANDING),
        (activation(record.activation_id), StoryActor.UNDERSTANDING),
    ]


async def test_an_input_linked_to_nothing_still_records_the_decision() -> None:
    stories = _stories()
    harness = _linked(
        FakeMemoryStore(now=lambda: AT), stories, model=FakeModelProvider(STATED_PROPOSAL)
    )

    _, episode = await chat_turn(harness, _TURN)

    record = processing(episode)
    assert (_S.STORY_LINKS, _R.STORY_LINKS_UNRECORDED, _DONE) in entries(record)
    assert record.understanding[-1].story_links == ()
    assert (await stories.stories()).stories == ()


async def test_a_deployment_without_the_story_pieces_runs_as_before() -> None:
    stories = _stories()
    model = FakeModelProvider(STATED_PROPOSAL)
    harness = _linked(FakeMemoryStore(now=lambda: AT), stories, model=model, wired=False)

    _, episode = await chat_turn(harness, _TURN)

    assert _S.STORY_LINKS not in [entry.stage for entry in processing(episode).stages]
    # ADR-0353 §8:1: the section is always rendered, and says the system has none.
    assert _sent(model, 0).section("Matters").startswith("The system does not have it")


async def test_an_event_s_links_are_recorded_before_planning() -> None:
    """An event's links are recorded before planning. Its episode, which no person's words
    are in, derives the shared things' home (ADR-0431 §2:1), and a link naming it is judged
    against that home (ADR-0383 §4:7; the review's adversarial 1 on tree
    ``15fa636afaf0``), so the story it is linked into is one of the shared things.

    The story's privacy is anyone: an event's work, Unknown requesting it, holds an
    ``anyone`` bound alone from ADR-0420's PI-a and sees no story narrower (ADR-0442 §14's
    row A2)."""
    stories = _stories()
    trip = (
        await stories.create(
            [activation("a-1")],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.shared(), Placement()),
        )
    ).story_id
    assert trip is not None
    harness = _linked(
        await _seeded(), stories, model=FakeModelProvider(_proposal(belongs_to=["S1"]))
    )

    _, episode = await event(harness)

    record = processing(episode)
    assert entries(record)[:4] == [
        (_S.WINDOWS, _R.WINDOWS_UNASSEMBLED, _DONE),
        (_S.UNDERSTANDING, _R.NOT_UNDERSTOOD, _DONE),
        (_S.STORY_LINKS, _R.STORY_LINKS_UNRECORDED, _DONE),
        (_S.PLANNING, _R.FIRST_ROUND_DUE, _DONE),
    ]
    assert (activation(record.activation_id), StoryActor.UNDERSTANDING) in await _members(
        stories, trip
    )


async def test_a_story_store_failure_in_the_stage_is_tolerated_and_the_turn_goes_on() -> None:
    stories = _stories()
    trip = (
        await stories.create(
            [activation("a-1")],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
    ).story_id
    assert trip is not None
    stories = failing(stories, "link")
    harness = _linked(
        await _seeded(), stories, model=FakeModelProvider(_proposal(belongs_to=["S1"]))
    )

    conversation, episode = await chat_turn(harness, _TURN)

    assert [one.text for one in await written(harness, conversation)][-1] == DEFAULT_ROUND_TEXT
    record = processing(episode)
    assert (_S.STORY_LINKS, _R.STORY_LINKS_UNRECORDED, StageOutcome.FAILED) in entries(record)
    assert entries(record)[-1] == (_S.END, _R.NOTHING_DUE, _DONE)


async def test_unreadable_candidates_say_so_and_understanding_proceeds() -> None:
    stories = failing(_stories(), "stories_of")
    model = FakeModelProvider(STATED_PROPOSAL)
    harness = _linked(await _seeded(), stories, model=model)

    _, episode = await chat_turn(harness, _TURN)

    section = _sent(model, 0).section("Matters")
    assert section.startswith("It could not be read")
    assert (_S.STORY_LINKS, _R.STORY_LINKS_UNRECORDED, _DONE) in entries(processing(episode))


# --- recall's stories (ADR-0300 §7) ----------------------------------------------------------


def _recalling(
    memory: FakeMemoryStore,
    stories: FakeStoryStore,
    *,
    model: FakeModelProvider,
    recall_stories: FakeStoryStore | None = None,
) -> Harness:
    """The engine over one memory store and one story store, recall's unless named."""
    return phases_harness(
        memory=memory,
        understanding=understanding_stage(model=model),
        windows=WindowsStage(
            episodes=RecentEpisodes(memory=memory, limit=1).walk, stores=bound_stores(memory)
        ),
        recall=recall_stage(memory, stories=stories if recall_stories is None else recall_stories),
        stories=stories,
        story_candidates=StoryCandidates(
            stores=bound_stores(memory, stories), limit=5, lines=3, notes=2, episodes=2
        ),
        story_links=StoryLinksStage(stores=bound_stores(memory, stories)),
    )


def _shown(model: FakeModelProvider) -> list[Container]:
    return _sent(model, 0).containers("Matters")


async def test_recalls_story_is_recorded_and_joins_the_candidates_after_the_windows() -> None:
    stories = _stories()
    windowed = await _story(stories, "a-new")
    recalled = await _story(stories, "a-old")
    model = FakeModelProvider(_proposal(belongs_to=["S2"]))
    harness = _recalling(await _recall_seeded(), stories, model=model)

    _, episode = await chat_turn(harness, _TURN)

    record = processing(episode)
    assert episode.id not in _SEEDED
    assert record.recall is not None
    assert record.recall.outcome is RecallOutcome.FOUND
    kept = {item.id: item.stories for item in record.recall.items}
    # §7:2: the kept episode carries its story; the window's episode is not recalled.
    assert kept[address("a-old")] == (recalled,)
    assert address("a-new") not in kept
    # §6:1: the window's story first, then recall's.
    first, second = _shown(model)
    assert (first.label, second.label) == ("S1", "S2")
    # ADR-0353 §3:2: a matter's latest stimuli render as their meaning, and neither
    # seeded episode has one, so which is which is read off the label's resolution below.
    assert (first.tags, second.tags) == ([], [])
    # The S2 label resolves to recall's story, and the stage links the activation there.
    assert record.understanding[-1].story_links == (story(recalled),)
    view = await stories.view(recalled)
    assert view is not None
    assert activation(record.activation_id) in [entry.member for entry in view.entries]
    assert windowed != recalled


async def test_a_story_already_a_candidate_through_the_window_is_not_repeated() -> None:
    stories = _stories()
    both = (
        await stories.create(
            [activation("a-new"), activation("a-old")],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
    ).story_id
    assert both is not None
    model = FakeModelProvider(STATED_PROPOSAL)
    harness = _recalling(await _recall_seeded(), stories, model=model)

    _, episode = await chat_turn(harness, _TURN)

    record = processing(episode)
    assert record.recall is not None
    assert {item.id: item.stories for item in record.recall.items}[address("a-old")] == (both,)
    (only,) = _shown(model)
    assert only.label == "S1"


async def test_a_story_store_failure_in_recall_is_tolerated_and_the_turn_goes_on() -> None:
    stories = _stories()
    await _story(stories, "a-old")
    model = FakeModelProvider(STATED_PROPOSAL)
    # Recall's own reads of the story store fail; the candidates' still answer.
    harness = _recalling(
        await _recall_seeded(),
        stories,
        model=model,
        recall_stories=failing(_stories(), "stories_of"),
    )

    conversation, episode = await chat_turn(harness, _TURN)

    assert [one.text for one in await written(harness, conversation)][-1] == DEFAULT_ROUND_TEXT
    record = processing(episode)
    assert record.recall is not None
    assert record.recall.outcome is RecallOutcome.FAILED
    stages = entries(record)
    assert (_S.RECALL, _R.NOT_RECALLED, StageOutcome.FAILED) in stages
    assert (_S.UNDERSTANDING, _R.NOT_UNDERSTOOD, _DONE) in stages
    # Recall's failure brings no candidate, and the window's episode is in no story.
    assert _shown(model) == []
    assert _sent(model, 0).section("Matters").startswith("Nothing is shown")
