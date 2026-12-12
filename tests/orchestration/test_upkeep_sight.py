"""The tidy-up reads through a sight (milestone 22's B9b).

ADR-0383 §6:8, §7:7 and ADR-0384 §5, §6, §7: a tidy-up reads and writes through the stores
:class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to the sight it is
handed: a run's, made from the domain it tends
(:func:`~ai_assistant.orchestration.upkeep.upkeep_run`), or, for the tidy-up a work asks
for, that work's sight (:meth:`~ai_assistant.core.types.Sight.of_tidy_up`).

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
from dataclasses import dataclass
from datetime import timedelta
from itertools import count
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from story_support import AT, WORK_ACTIVATION, activation, address, episode, work_of
from structlog.testing import capture_logs
from structured_support import structured

from ai_assistant.core.types import (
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
    RecordHome,
    Score,
    Sight,
    SightBound,
    SightMode,
    SightReader,
    Stamp,
    StoryActor,
    StoryFlag,
    StoryFlagKind,
    StoryFlagName,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    ToolCall,
    ToolFailureKind,
    ToolOutcome,
    Viewers,
    converted_score,
    scores_together,
)
from ai_assistant.orchestration import phase_path
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.phase_path import PhasePath
from ai_assistant.orchestration.remembering import EPISODE_ARGUMENT
from ai_assistant.orchestration.story_calls import (
    STORY_ARGUMENT,
    TIDY_STORY,
    StoryCalls,
    tidy_up_asked_by,
    work_writes_to_no_story,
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
from ai_assistant.testing.scores import NO_ONES_STAMPS, placed_home_stamps, rescored

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

    from ai_assistant.core.types import EpisodicMemory, Message, ToolResult

_OWNERS: Final = RecordHome.owners()
_SHARED: Final = RecordHome.shared()
_BUDGET: Final = timedelta(seconds=10)
_QUIET: Final = timedelta(hours=24)
_MODES: Final = pytest.mark.parametrize("mode", list(SightMode), ids=lambda mode: mode.value)
_UNIDENTIFIED: Final = InputSender(speaker=UNKNOWN)
_OWNER: Final = InputSender(speaker=OWNER_PERSON_ID)
#: Above every score the fake memory store gives a match, so the look-alike search keeps
#: nothing and only a story sharing an episode is shown for the flag.
_NO_MATCH: Final = 1.5


def _of(home: RecordHome, record: EpisodicMemory) -> EpisodicMemory:
    """``record`` landed in ``home``."""
    return rescored(record, home=home)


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
def test_a_run_s_sight_is_its_domain_s_person_bound_alone(domain: RecordHome) -> None:
    """ADR-0442 §8:3 (§14's row A6): the person of the domain it tends, the owner for the
    shared things; its one-domain bound is made no more."""
    run = upkeep_run(domain)

    assert run.tends == domain
    assert run.sight == Sight.of_run(domain)
    assert run.sight.reader is SightReader.RUN
    assert run.sight.bounds == (SightBound.person(OWNER_PERSON_ID),)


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
async def test_each_run_reads_what_the_owner_may_see(mode: SightMode) -> None:
    """ADR-0442 §8:3 (§14's row A6, test-only: no production code drives a run).

    A run's sight is its person bound alone, the owner for both domains, so the look-alike
    stories (read 1), the stories a decision concerns (read 3) and the episodes are read by
    what the owner may see, in either build (ADR-0420 §6:10): each run is shown the other
    story and the decision's other story, as the counting build was. An episode of another
    home is still taken in by neither (§4:2), which is the run's own judging, not its sight.
    """
    world, named = await _beside(mode)
    model = _Model(_TIDIED, key="note")

    assert await _tidy(world, model, named["trip"], _OWNERS)
    assert await _tidy(world, model, named["boiler"], _SHARED)

    trip, boiler = model.shown["trip"], model.shown["boiler"]
    assert _episodes(trip) == ["Plan the camping trip."]
    assert _episodes(boiler) == ["The boiler service."]
    assert [one["label"] for one in trip["other_stories"]] == ["S1"]
    assert [one["label"] for one in boiler["other_stories"]] == ["S1"]
    assert _decisions(trip) == [("like_another", ["this story"], 1)]
    for key, home in (("trip", _OWNERS), ("boiler", _SHARED)):
        state = await world.stories.current_summary(named[key])
        assert state is not None
        assert state.story.home == home
        assert state.pending_episodes == (("s-1",) if key == "trip" else ("a-1",))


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
    # ADR-0420 §6:10: a store built to count withholds all the same and counts nothing.
    assert _counted(logs) == []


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
        with tidy_up_asked_by(carried, writes=True):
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


async def _anyones_story() -> tuple[_World, str, _Model, StoryCalls]:
    """A story of anyone of the shared things, an earlier episode of anyone and a note in it,
    the running work's own episode in the same home: one an A1 or an A3 work holds."""
    world = _World(SightMode.WITHHOLD)
    await world.hold(
        _of(_SHARED, episode("s-1", text="The boiler.")),
        _of(_SHARED, episode(WORK_ACTIVATION, open_=True)),
    )
    made = await world.stories.create(
        [activation("s-1")],
        actor=StoryActor.UNDERSTANDING,
        score=Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())),
    )
    assert made.story_id is not None
    await world.stories.append_note(
        made.story_id,
        "boiler",
        author=StoryNoteAuthor.PLANNING,
        written_during="s-1",
        score=Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())),
    )
    model = _Model(_TIDIED, key="note")
    return (
        world,
        made.story_id,
        model,
        StoryCalls(stores=world.stores, tidy_up=world.tidy_up(model)),
    )


_GUARDED: Final = pytest.mark.parametrize(
    "sender",
    [_UNIDENTIFIED, InputSender(speaker="entity:a-provider")],
    ids=["unidentified-row-a1", "entitys-row-a3"],
)


@_GUARDED
async def test_a_guarded_work_s_tidy_up_in_its_own_task_is_told_the_story_is_not_there(
    sender: InputSender,
) -> None:
    """ADR-0456 §4:1, the carrying alone: the guard read in the work, as the phases' glue
    reads it (``work_writes_to_no_story``), and carried with the sight into a task with a
    fresh context (``tidy_up_asked_by``), re-enacted here. The story of anyone the work
    holds is then answered as one never written, the model is not called and nothing is
    written, as on ``main``. The glue itself is driven by
    ``test_the_phases_glue_carries_the_guard_it_reads_in_the_work``."""
    world, story_id, model, calls = await _anyones_story()
    with work_of(sender) as work:
        sight = work.sight
        writes = not work_writes_to_no_story()
    assert sight is not None
    assert await world.stories.bound(sight).header(story_id) is not None
    assert not writes

    async def tidy(named: str) -> ToolResult:
        with tidy_up_asked_by(sight, writes=writes):
            return await calls.run(_tidy_call(named))

    loop = asyncio.get_running_loop()
    held = await loop.create_task(tidy(story_id), context=contextvars.Context())
    never = await loop.create_task(tidy("story:never"), context=contextvars.Context())

    assert held.outcome is ToolOutcome.FAILED
    assert held.failure is not None
    assert never.failure is not None
    assert (held.failure.kind, held.failure.message) == (
        never.failure.kind,
        never.failure.message,
    )
    assert model.messages == []
    state = await world.stories.current_summary(story_id)
    assert state is not None
    assert state.summary is None


@_GUARDED
async def test_a_guarded_work_s_tidy_up_inside_the_work_is_told_the_story_is_not_there(
    sender: InputSender,
) -> None:
    """ADR-0456 §4:1, the inline path: read in the work where it runs inside it."""
    _, story_id, model, calls = await _anyones_story()
    with work_of(sender):
        held = await calls.run(_tidy_call(story_id))
        never = await calls.run(_tidy_call("story:never"))
    assert held.failure is not None
    assert never.failure is not None
    assert (held.failure.kind, held.failure.message) == (
        never.failure.kind,
        never.failure.message,
    )
    assert model.messages == []


@dataclass(frozen=True)
class _Decided:
    """A round's authorization as the glue reads it: the calls it allowed."""

    allowed: tuple[Any, ...]


class _Acting:
    """Acting as the glue hands it a round's tidy-ups: each call to the story calls."""

    def __init__(self, calls: StoryCalls) -> None:
        self.calls = calls
        self.results: list[ToolResult] = []

    async def act(self, tidies: _Decided, **_: object) -> None:
        for one in tidies.allowed:
            self.results.append(await self.calls.run(one))


@pytest.mark.parametrize("guarded", [True, False], ids=["unidentified-row-a1", "owners-work"])
async def test_the_phases_glue_carries_the_guard_it_reads_in_the_work(
    monkeypatch: pytest.MonkeyPatch,
    guarded: bool,
) -> None:
    """ADR-0456 §4:1 through the glue itself: ``PhasePath._start_tidies`` reads the guard in
    the work, ``_spawn_held`` starts the tidy-up in a fresh context, and ``_tidy`` carries
    the guard into it; only ``self``'s acting, closing and holding stand in.

    An unidentified sender's work on a story of anyone is handed ``writes=False`` and told
    the story is not there, with no model call and no summary; the owner's work on its
    story is handed ``writes=True`` and its summary is written."""
    world, story_id, model, calls = await (
        _anyones_story() if guarded else _asked(SightMode.WITHHOLD)
    )
    acting = _Acting(calls)
    handed: list[bool] = []
    path = SimpleNamespace(_closing=lambda: False, _acting=acting, _held=set())

    async def tidy(*args: Any, **kwargs: Any) -> None:
        handed.append(kwargs["writes"])
        await PhasePath._tidy(cast("PhasePath", path), *args, **kwargs)

    path._spawn = lambda work: PhasePath._spawn_held(cast("PhasePath", path), work)
    path._tidy = tidy
    monkeypatch.setattr(phase_path, "authorized_round", lambda decided: decided)
    with work_of(_UNIDENTIFIED if guarded else _OWNER):
        PhasePath._start_tidies(
            cast("PhasePath", path),
            cast("Any", SimpleNamespace(held=None)),
            cast("Any", _Decided(())),
            cast("Any", (_tidy_call(story_id),)),
        )
        started = tuple(path._held)
    await asyncio.gather(*started)

    assert handed == [not guarded]
    (result,) = acting.results
    state = await world.stories.current_summary(story_id)
    assert state is not None
    if guarded:
        assert result.failure is not None
        assert (result.failure.kind, result.failure.message) == (
            ToolFailureKind.INVALID_REQUEST,
            "the story named is not there",
        )
        assert model.messages == []
        assert state.summary is None
    else:
        assert result.outcome is ToolOutcome.SUCCEEDED, result
        assert state.summary is not None


async def test_a_persons_work_s_tidy_up_in_its_own_task_still_runs() -> None:
    """The guard refuses nothing ``main`` allows: the owner's work's tidy-up, carried into
    its own task with the guard it read, writes the summary as before."""
    world, trip, _, calls = await _asked(SightMode.WITHHOLD)
    with work_of(_OWNER) as work:
        sight = work.sight
        writes = not work_writes_to_no_story()
    assert writes

    async def tidy() -> ToolResult:
        with tidy_up_asked_by(sight, writes=writes):
            return await calls.run(_tidy_call(trip))

    result = await asyncio.get_running_loop().create_task(tidy(), context=contextvars.Context())
    assert result.outcome is ToolOutcome.SUCCEEDED, result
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


def _no_ones(record: EpisodicMemory) -> EpisodicMemory:
    """``record`` with Unknown's stamp at no one taken in: its privacy is no one.

    A privacy naming neither the owner nor anyone (ADR-0420 §6:7), which a run, the
    owner's person bound, does not see; the record keeps every stamp it held.
    """
    return record.model_copy(update={"score": scores_together(record.score, NO_ONES_STAMPS)})


def _matching(record: EpisodicMemory) -> EpisodicMemory:
    """``record``, its content one the look-alike search's query matches."""
    return record.model_copy(update={"content": "camping"})


@_MODES
async def test_a_withheld_member_does_not_widen_the_look_alike_search(mode: SightMode) -> None:
    """Round 4's regression (ADR-0384 §5:2): the search asks for one story's worth more
    than the members it may pass over. An own member, an orphan and another story's
    member match, in that order, with room for one other story: an episode the run does
    not see, linked in error into the story, asks for nothing more, so the other story is
    not reached. From PI-a the run's sight is the owner's person bound (ADR-0442 §8:3), so
    the member it does not see is one whose privacy is no one (ADR-0420 §6:7),
    and a store built to count withholds it all the same (§6:10)."""
    world = _World(mode)
    await world.hold(
        _matching(episode("a-1", text="camping")),
        _matching(episode("o-1")),
        _matching(episode("b-1")),
        _no_ones(_of(_SHARED, _matching(episode("s-1")))),
    )
    trip = await world.story(_OWNERS, "a-1", "s-1", note="camping")
    await world.story(_OWNERS, "b-1", note="other")
    model = _Model(_TIDIED, key="note")
    run = upkeep_run(_OWNERS)

    await world.tidy_up(model, other_stories=1, threshold=0.0).run(
        trip, sight=run.sight, tends=run.tends
    )

    shown = [one["label"] for one in model.shown["camping"]["other_stories"]]
    assert shown == []
