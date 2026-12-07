"""The tidy-up reads through a sight (milestone 22's B9b).

ADR-0383 §6:8, §7:7 and ADR-0384 §5, §6, §7: a tidy-up reads and writes through the stores
:class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to the sight it is
handed: a run's, made from the domain it tends
(:func:`~ai_assistant.orchestration.upkeep.upkeep_run`), or, for the tidy-up a work asks
for, that work's sight with the story's domain's bound
(:meth:`~ai_assistant.core.types.Sight.of_tidy_up`).

The scheduled tidy-up, the matters pass and the notification reconsideration, whose runs
these cases also drove, are removed while ADR-0416 stands (§3:1, §5:1), and their cases
went with them (§7:3). What stays is the tidy-up's own reads by a sight, which planning's
call reaches (ADR-0416 §4:5).

With stores built to withhold, a tidy-up for the owner's domain reads, shows its model and
writes as the counting build does where every record is the owner's; with records of the
shared things beside them, the owner's reads none of them and the shared things' none of
the owner's. Two of the reads lane B5e left are pinned here: the tidy-up's look-alike
stories and the stories a recorded decision concerns. In the counting build every read
writes its count with the reader ``run`` (``work`` for a work's tidy-up), counting what a
withholding store would have kept back.
"""

from __future__ import annotations

import asyncio
import contextvars
import json
from datetime import timedelta
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import AT, WORK_ACTIVATION, activation, address, episode, work_of
from structlog.testing import capture_logs
from structured_support import structured

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActionRequest,
    InputSender,
    MemoryWrite,
    MemoryWriteMode,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    RecordHome,
    Sight,
    SightMode,
    SightReader,
    StoryActor,
    StoryFlag,
    StoryFlagKind,
    StoryFlagName,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    Sureness,
    ToolCall,
    ToolFailureKind,
    ToolOutcome,
    converted_score,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.remembering import EPISODE_ARGUMENT
from ai_assistant.orchestration.story_calls import (
    STORY_ARGUMENT,
    TIDY_STORY,
    StoryCalls,
    tidy_up_asked_by,
)
from ai_assistant.orchestration.story_tidy_up import (
    STORY_TIDY_UP_PROMPT,
    StoryTidyUp,
    TidyUpResult,
)
from ai_assistant.orchestration.upkeep import UPKEEP_DOMAINS, upkeep_run
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakeStoryStore,
    default_prompt,
)
from ai_assistant.testing.scores import placed_home_stamps

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

    from ai_assistant.core.types import EpisodicMemory, Message, ToolResult

_OWNERS: Final = RecordHome.owners()
_SHARED: Final = RecordHome.shared()
_BUDGET: Final = timedelta(seconds=10)
_QUIET: Final = timedelta(hours=24)
_MODES: Final = pytest.mark.parametrize("mode", list(SightMode), ids=lambda mode: mode.value)
_UNIDENTIFIED: Final = InputSender(person=None, level=Sureness.NONE)
_OWNER: Final = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL)
#: Above every score the fake memory store gives a match, so the look-alike search keeps
#: nothing and only a story sharing an episode is shown for the flag.
_NO_MATCH: Final = 1.5


def _of(home: RecordHome, record: EpisodicMemory) -> EpisodicMemory:
    """``record`` landed in ``home``."""
    return record.model_copy(update={"home": home})


class _Model:
    """Answers each completion with ``reply`` and keeps what each was shown, by its key."""

    def __init__(self, reply: str, *, key: str) -> None:
        self.shown: dict[str, dict[str, Any]] = {}
        self.messages: list[Sequence[Message]] = []
        self._key = key
        self.provider = FakeModelProvider(self._answer)
        self._reply = reply

    def _answer(self, messages: Sequence[Message]) -> str:
        self.messages.append(messages)
        shown: dict[str, Any] = json.loads(messages[-1].content)
        self.shown[_keyed(shown, self._key)] = shown
        return self._reply


def _keyed(shown: dict[str, Any], key: str) -> str:
    if key == "note":
        return str(shown["notes"][0]["text"])
    return str(shown["stories"][0]["its_summary"]["lines"][0])


class _World:
    """The story and memory stores built to ``mode``, and the holder over them."""

    def __init__(self, mode: SightMode) -> None:
        ids = count(1)
        #: The story store's clock, which a case moves to link later.
        self.at = AT
        self.stories = FakeStoryStore(
            now=lambda: self.at, new_id=lambda: f"{next(ids)}", sight_mode=mode
        )
        self.memory = FakeMemoryStore(now=lambda: AT, sight_mode=mode)
        self.stores = BoundStores(memory=self.memory, stories=self.stories)

    async def hold(self, *records: EpisodicMemory) -> None:
        await self.memory.write_atomic(
            [MemoryWrite(record=one, mode=MemoryWriteMode.INSERT_IF_ABSENT) for one in records]
        )

    async def story(self, home: RecordHome, *activations: str, note: str | None = None) -> str:
        made = await self.stories.create(
            [activation(one) for one in activations],
            actor=StoryActor.UNDERSTANDING,
            score=placed_home_stamps(home, OWNERS_SCORE),
        )
        assert made.story_id is not None
        if note is not None:
            await self.stories.append_note(
                made.story_id,
                note,
                author=StoryNoteAuthor.OWNER,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            )
        return made.story_id

    async def summarise(self, story_id: str, line: str, *flags: StoryFlag) -> StoryFlagName:
        """Write a summary of ``line`` raising ``flags``; the first flag's name."""
        state = await self.stories.current_summary(story_id)
        assert state is not None
        draft = StorySummaryDraft(
            lines=(StorySummaryLine(text=line),),
            flags=flags,
            outside=False,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        written = await self.stories.write_summary(story_id, draft, as_of=state.as_of)
        assert written.version is not None
        return StoryFlagName(story=story_id, version=written.version.version, flag=flags[0])

    def tidy_up(
        self,
        model: _Model,
        *,
        decisions: int = 5,
        other_stories: int = 5,
        threshold: float = _NO_MATCH,
    ) -> StoryTidyUp:
        return StoryTidyUp(
            model=structured(model.provider),
            stores=self.stores,
            excerpt_chars=2000,
            other_stories=other_stories,
            decisions=decisions,
            budget=_BUDGET,
            threshold=threshold,
            prompt=default_prompt(STORY_TIDY_UP_PROMPT),
        )


def _counted(logs: Sequence[MutableMapping[str, Any]]) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == "sight_counted"]


_TIDIED: Final = json.dumps({"lines": ["Tidied."], "flags": []})


async def _tidy(world: _World, model: _Model, story_id: str, home: RecordHome) -> bool:
    """Tidy ``story_id`` by the run's sight of ``home``; whether a summary was written."""
    run = upkeep_run(home)
    outcome = await world.tidy_up(model).run(story_id, sight=run.sight, tends=run.tends)
    return outcome.result is TidyUpResult.WRITTEN


# --- a run's sight --------------------------------------------------------------------


@pytest.mark.parametrize("domain", UPKEEP_DOMAINS, ids=["owners", "shared"])
def test_a_run_s_sight_is_made_from_the_domain_it_tends_and_sees_that_domain_alone(
    domain: RecordHome,
) -> None:
    """§6:8: a one-domain bound and the domain's person's, the owner for the shared things."""
    run = upkeep_run(domain)

    assert run.tends == domain
    assert run.sight == Sight.of_run(domain)
    assert run.sight.reader is SightReader.RUN
    assert run.sight.homes_seen == frozenset({domain})


# --- where every record is the owner's: as the counting build ---------------------------


async def _owners_only(mode: SightMode) -> tuple[_World, str]:
    world = _World(mode)
    await world.hold(episode("a-1", text="Plan the camping trip."), episode("a-2"))
    trip = await world.story(_OWNERS, "a-1", note="trip")
    other = await world.story(_OWNERS, "a-1", note="other")
    flag = await world.summarise(
        trip, "A trip.", StoryFlag(kind=StoryFlagKind.LIKE_ANOTHER, story=other)
    )
    assert (await world.stories.leave_flag(flag, actor=StoryActor.MATTERS_PASS)).refusal is None
    await world.summarise(other, "Another.", StoryFlag(kind=StoryFlagKind.TWO_MATTERS))
    await world.stories.link(trip, [activation("a-2")], actor=StoryActor.OWNER)
    return world, trip


async def test_where_every_record_is_the_owners_a_withholding_run_is_as_the_counting_one() -> None:
    """§3:1 withholds nothing of the owner's own: the same reads, models shown and writes."""
    seen: dict[SightMode, tuple[object, ...]] = {}
    for mode in SightMode:
        world, trip = await _owners_only(mode)
        tidying = _Model(_TIDIED, key="note")

        written = await _tidy(world, tidying, trip, _OWNERS)

        state = await world.stories.current_summary(trip)
        assert state is not None
        seen[mode] = (
            written,
            [[message.content for message in one] for one in tidying.messages],
            state.summary,
        )

    assert seen[SightMode.WITHHOLD] == seen[SightMode.COUNT]
    assert seen[SightMode.COUNT][0] is True


# --- the shared things beside the owner's -----------------------------------------------


async def _beside(mode: SightMode) -> tuple[_World, dict[str, str]]:
    """The owner's trip and the shared things' boiler, each holding, in error, an episode
    of the other's home; and a decision on the trip's flag naming the garage, a story of
    the owner's when the flag was raised and decided and of the shared things since."""
    world = _World(mode)
    await world.hold(
        episode("a-1", text="Plan the camping trip."),
        _of(_SHARED, episode("s-1", text="The boiler service.")),
        _of(_SHARED, episode("s-2", text="The garage door.")),
    )
    trip = await world.story(_OWNERS, "a-1", "s-1", note="trip")
    boiler = await world.story(_SHARED, "s-1", "a-1", note="boiler")
    garage = await world.story(_OWNERS, "s-2", note="garage")
    flag = await world.summarise(
        trip, "A trip.", StoryFlag(kind=StoryFlagKind.LIKE_ANOTHER, story=garage)
    )
    assert (await world.stories.leave_flag(flag, actor=StoryActor.MATTERS_PASS)).refusal is None
    world.stories.set_story_home(garage, _SHARED)
    return world, {"trip": trip, "boiler": boiler, "garage": garage}


def _episodes(shown: dict[str, Any]) -> list[str]:
    return [one["the_users_own_input"] for one in shown["episodes"]]


def _decisions(shown: dict[str, Any]) -> list[tuple[str, list[str], int]]:
    return [
        (
            one["flag"],
            one["stories_its_flag_concerns"],
            one["other_stories_its_flag_concerns"],
        )
        for one in shown["decisions"]
    ]


@_MODES
async def test_each_run_reads_its_own_domain_alone(mode: SightMode) -> None:
    """The look-alike stories (read 1), the stories a decision concerns (read 3) and the
    episodes: where the stores withhold, the owner's run is shown nothing of the shared
    things and the shared things' run nothing of the owner's; the counting build shows
    them as before. An episode of another home is taken in by neither (§4:2)."""
    world, named = await _beside(mode)
    model = _Model(_TIDIED, key="note")

    assert await _tidy(world, model, named["trip"], _OWNERS)
    assert await _tidy(world, model, named["boiler"], _SHARED)

    trip, boiler = model.shown["trip"], model.shown["boiler"]
    withholding = mode is SightMode.WITHHOLD
    assert _episodes(trip) == ["Plan the camping trip."]
    assert _episodes(boiler) == ["The boiler service."]
    assert [one["label"] for one in trip["other_stories"]] == ([] if withholding else ["S1"])
    assert [one["label"] for one in boiler["other_stories"]] == ([] if withholding else ["S1"])
    # The garage, of the shared things since, is neither named nor counted by the owner's.
    assert _decisions(trip) == [("like_another", ["this story"], 0 if withholding else 1)]
    for key, home in (("trip", _OWNERS), ("boiler", _SHARED)):
        state = await world.stories.current_summary(named[key])
        assert state is not None
        assert state.story.home == home
        assert state.pending_episodes == (("s-1",) if key == "trip" else ("a-1",))


async def test_the_counting_build_counts_what_a_withholding_store_would_keep_back() -> None:
    """§11:1: every run's read writes its event as the run's, by its bounds."""
    world, named = await _beside(SightMode.COUNT)

    with capture_logs() as logs:
        await _tidy(world, _Model(_TIDIED, key="note"), named["trip"], _OWNERS)
        await _tidy(world, _Model(_TIDIED, key="note"), named["boiler"], _SHARED)

    counted = _counted(logs)
    assert counted
    assert {one["reader"] for one in counted} == {"run"}
    assert {tuple(one["bounds"]) for one in counted} == {("domain", "person_owner")}
    assert sum(one["other_home"] for one in counted) > 0


# --- a tidy-up a work asks for (ADR-0384 §6) ---------------------------------------------


def _tidy_call(story_id: str) -> ToolCall:
    """A tidy-up call as acting hands it the runner, the hub's episode filled."""
    request = ActionRequest(
        tool=TIDY_STORY,
        parameters={STORY_ARGUMENT: story_id, EPISODE_ARGUMENT: address(WORK_ACTIVATION)},
    )
    ruling = PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")
    return ToolCall(
        request=request,
        decision=PermissionDecision.from_request(request, ruling, id="d-1", decided_at=AT),
    )


async def _asked(mode: SightMode) -> tuple[_World, str, _Model, StoryCalls]:
    world = _World(mode)
    await world.hold(
        episode("a-1", text="Plan the camping trip."), episode(WORK_ACTIVATION, open_=True)
    )
    trip = await world.story(_OWNERS, "a-1", note="trip")
    model = _Model(_TIDIED, key="note")
    return world, trip, model, StoryCalls(stores=world.stores, tidy_up=world.tidy_up(model))


@_MODES
async def test_an_owners_work_tidies_its_story_as_today(mode: SightMode) -> None:
    world, trip, model, calls = await _asked(mode)

    with work_of(_OWNER), capture_logs() as logs:
        result = await calls.run(_tidy_call(trip))

    assert result.outcome is ToolOutcome.SUCCEEDED
    assert _episodes(model.shown["trip"]) == ["Plan the camping trip."]
    state = await world.stories.current_summary(trip)
    assert state is not None
    assert state.summary is not None
    if mode is SightMode.COUNT:
        counted = _counted(logs)
        assert counted
        assert {one["reader"] for one in counted} == {"work"}
        assert {tuple(one["bounds"]) for one in counted} == {("domain", "person_owner")} | {
            ("person_owner",)
        }


async def test_an_unidentified_senders_work_is_told_the_story_is_not_there() -> None:
    """§6:1: it reads as every read of its work does, and its work sees nothing of the
    owner's, so the story named is one never written, and nothing is tidied."""
    world, trip, model, calls = await _asked(SightMode.WITHHOLD)

    with work_of(_UNIDENTIFIED):
        result = await calls.run(_tidy_call(trip))
        never = await calls.run(_tidy_call("story:never"))

    assert result.outcome is ToolOutcome.FAILED
    assert result.failure is not None
    assert never.failure is not None
    assert (result.failure.kind, result.failure.message) == (
        never.failure.kind,
        never.failure.message,
    )
    assert (result.failure.kind, result.failure.message) == (
        ToolFailureKind.INVALID_REQUEST,
        "the story named is not there",
    )
    assert model.messages == []
    state = await world.stories.current_summary(trip)
    assert state is not None
    assert state.summary is None


async def test_the_asking_work_s_sight_is_carried_into_the_task_the_tidy_up_runs_in() -> None:
    """ADR-0307 §7:2: the task inherits no work's state; the sight carried is read alone."""
    world, trip, model, calls = await _asked(SightMode.WITHHOLD)
    with work_of(_OWNER) as work:
        sight = work.sight

    async def tidy(carried: Sight | None) -> ToolResult:
        with tidy_up_asked_by(carried):
            return await calls.run(_tidy_call(trip))

    loop = asyncio.get_running_loop()
    unasked = await loop.create_task(tidy(None), context=contextvars.Context())
    asked = await loop.create_task(tidy(sight), context=contextvars.Context())

    assert unasked.outcome is ToolOutcome.FAILED
    assert unasked.failure is not None
    assert unasked.failure.kind is ToolFailureKind.INTERNAL
    assert asked.outcome is ToolOutcome.SUCCEEDED
    assert list(model.shown) == ["trip"]
    state = await world.stories.current_summary(trip)
    assert state is not None
    assert state.summary is not None


async def test_a_work_s_tidy_up_of_a_story_of_the_shared_things_is_not_done() -> None:
    """§6:2: an owner's work may see the shared things, but its records land in the
    owner's domain, so it tidies none of theirs."""
    world = _World(SightMode.WITHHOLD)
    await world.hold(_of(_SHARED, episode("s-1")), episode(WORK_ACTIVATION, open_=True))
    boiler = await world.story(_SHARED, "s-1", note="boiler")
    model = _Model(_TIDIED, key="note")
    calls = StoryCalls(stores=world.stores, tidy_up=world.tidy_up(model))

    with work_of(_OWNER):
        result = await calls.run(_tidy_call(boiler))

    assert result.failure is not None
    assert (result.failure.kind, result.failure.message) == (
        ToolFailureKind.REFUSED,
        "the tidy-up wrote nothing: no_story",
    )
    assert model.messages == []


# --- the tidy-up's look-alike search: its allowance from what the store gives back -------


def _matching(record: EpisodicMemory) -> EpisodicMemory:
    """``record``, its content one the look-alike search's query matches."""
    return record.model_copy(update={"content": "camping"})


@_MODES
async def test_a_withheld_member_does_not_widen_the_look_alike_search(mode: SightMode) -> None:
    """Round 4's regression (ADR-0384 §5:2): the search asks for one story's worth more
    than the members it may pass over. An own member, an orphan and another story's
    member match, in that order, with room for one other story: where the stores
    withhold, a shared episode linked in error into the story asks for nothing more, so
    the other story is not reached; the counting build reaches it, as before."""
    world = _World(mode)
    await world.hold(
        _matching(episode("a-1", text="camping")),
        _matching(episode("o-1")),
        _matching(episode("b-1")),
        _of(_SHARED, _matching(episode("s-1"))),
    )
    trip = await world.story(_OWNERS, "a-1", "s-1", note="camping")
    await world.story(_OWNERS, "b-1", note="other")
    model = _Model(_TIDIED, key="note")
    run = upkeep_run(_OWNERS)

    await world.tidy_up(model, other_stories=1, threshold=0.0).run(
        trip, sight=run.sight, tends=run.tends
    )

    shown = [one["label"] for one in model.shown["camping"]["other_stories"]]
    assert shown == ([] if mode is SightMode.WITHHOLD else ["S1"])
