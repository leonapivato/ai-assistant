"""A task listing's people come from the reads that built it (ADR-0394 §2:1, #3839).

A listing is a view code builds from records: each entry the Task Manager builds carries
the people of the records it was built from, as the reads that built it gave them (a
task's score and mark, a parent episode's score, an ended work's episode and its message
effect records), and the listing's people are the meet of its entries'.
:func:`~ai_assistant.orchestration.phase_path.listings_scored` passes them on and reads
no store, so nothing that changes after the listing is built changes its people.

Each case is named against the finding of PR #3836's review it closes, where it closes
one.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from channel_episodes import conversation_episode
from said_support import built, parts, people_in
from sight_support import in_a_work
from task_support import (
    AT,
    CHAT,
    activation,
    message,
    pushed,
    schedule_episode,
    spawn_effect,
    write_task,
)
from test_planning import _call as _planned
from test_planning import _inputs, _stage
from test_task_manager import _call, _listing, _spawner, _still_live, _World

from ai_assistant.core.errors import MemoryStoreError, PlanningError
from ai_assistant.core.types import (
    DueAt,
    PeopleSet,
    Placement,
    PlacementSetter,
    RoundResponse,
    ScheduledTask,
    ToolOutcome,
    ToolResult,
    converted_score,
)
from ai_assistant.orchestration.cut import BlockKind, BuiltFrom, people_of
from ai_assistant.orchestration.person_calls import NotDone
from ai_assistant.orchestration.phase_path import listings_scored
from ai_assistant.orchestration.planning import CallOutcome, CallOutcomeKind, PeerShown
from ai_assistant.orchestration.task_manager import TaskManagerLimits
from ai_assistant.orchestration.task_scheduler import (
    LIST_TASKS,
    SPAWN,
    UNREAD,
    ActivationEntry,
    StartingEntry,
    TaskEntry,
    TaskListing,
    decode_listing,
    encode_listing,
    spawning,
)
from ai_assistant.testing import OWNERS_MARK, OWNERS_SCORE, FakeMemoryStore, FakePlanStore
from ai_assistant.testing.scores import rescored

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import (
        ActivationEffect,
        ChannelEpisodePage,
        ChannelIdentity,
        MemoryRecord,
        OccurrenceState,
    )

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()

#: A record anyone may see, as an owner's act sets it.
ANYONES: Final = Placement(reach=ANYONE, set_by=PlacementSetter.OWNER_ACT, set_at=AT)


def _outcome(**fields: object) -> CallOutcome:
    return CallOutcome(
        round_id="r-1",
        call_id="c-1",
        kind=CallOutcomeKind.DONE,
        result_id="result:1",
        **fields,  # type: ignore[arg-type]  # each knob is the field's own
    )


def _scored(listing: TaskListing) -> BuiltFrom:
    """What the phases hand planning as the listing's people, as a round counts it."""
    (one,) = listings_scored((_outcome(tasks=decode_listing(encode_listing(listing))),))
    assert one.tasks_from is not None
    return one.tasks_from


# --- an empty listing (round 1's finding) ------------------------------------------------


async def test_an_empty_listing_is_built_from_no_record_so_anyone_s() -> None:
    """Round 1: an empty listing counted as no one's. It is built from no record."""
    world = _World()

    listing = await _listing(world)

    assert people_in(listing.built_from) == ()
    assert _scored(listing) == BuiltFrom(())
    assert people_of(_scored(listing)) == ANYONE


# --- a read that fails beside an empty listing (round 2's finding) -----------------------


class _ParentsUnread(FakeMemoryStore):
    """A memory store whose records cannot be read by id: the parents' read fails."""

    async def get_many(self, ids: Sequence[str], /) -> dict[str, MemoryRecord]:
        del ids
        msg = "the memory store is busy"
        raise MemoryStoreError(msg)


class _EffectsUnread(FakePlanStore):
    """A plan store whose effect records cannot be read."""

    async def activation_effects(
        self, activation_ids: Sequence[str], /
    ) -> tuple[ActivationEffect, ...]:
        del activation_ids
        msg = "the plan store is busy"
        raise PlanningError(msg)


async def test_a_read_that_fails_beside_an_empty_listing_leaves_the_empty_one_anyone_s() -> None:
    """Round 2: an empty listing became no one's where another's read failed that round.

    Each listing carries its own entries' people: one whose entry was shown without its
    parent's read is no one's, and an empty one beside it, in the same round, anyone's.
    """
    world = _World(memory=_ParentsUnread(now=lambda: AT))
    await write_task(world.plans, activation(), when=DueAt(at=AT + timedelta(hours=1)))
    shown = await _listing(world)
    empty = await _listing(_World(memory=_ParentsUnread(now=lambda: AT)))

    unread, nothing = listings_scored((_outcome(tasks=shown), _outcome(tasks=empty)))

    assert unread.tasks_from is not None
    assert people_of(unread.tasks_from) == NO_ONE
    assert nothing.tasks_from == BuiltFrom(())


async def test_an_entry_shown_without_its_parent_s_read_is_no_one_s_and_renders_as_before() -> None:
    """Point 3: the parents' read failing leaves the task described from where it was set,
    as it is today; it is shown without a source, so it is no one's."""
    world = _World(memory=_ParentsUnread(now=lambda: AT))
    task = await write_task(world.plans, activation(), when=DueAt(at=AT + timedelta(hours=1)))

    (entry,) = (await _listing(world)).scheduled

    assert entry.parent_text == (
        "spawned by the person's message in a conversation in the system's own chat, "
        "Thu 01 Jan 2026 00:00 (UTC)"
    )
    assert entry.built_from[2:] == UNREAD
    assert people_in(entry.built_from[:2]) == (task.placement.reach, task.mark)


async def test_an_ended_work_shown_without_its_effect_records_is_no_one_s() -> None:
    """Point 3: an effect read failing says nothing of where the work spoke, as today; the
    entry is shown without those records, so it is no one's."""
    world = _World(plans=_EffectsUnread(now=lambda: AT))
    step = activation()
    await world.memory.add(schedule_episode(step))

    (entry,) = (await _listing(world)).recent

    assert entry.wrote_into is None
    assert people_of(BuiltFrom(entry.built_from)) == NO_ONE


async def test_a_listing_whose_episodes_cannot_be_read_fails_as_it_does_today() -> None:
    """Point 3: a read the listing itself rests on failing leaves the call not done."""

    class _EpisodesUnread(FakeMemoryStore):
        async def channel_episodes(
            self, channel: ChannelIdentity, *, after: int | None = None, limit: int
        ) -> ChannelEpisodePage:
            del channel, after, limit
            msg = "the memory store is busy"
            raise MemoryStoreError(msg)

    world = _World(memory=_EpisodesUnread(now=lambda: AT))

    with in_a_work(at=AT), spawning(_spawner(activation())):
        answer = await world.calls.run(_call(LIST_TASKS, {}))

    assert isinstance(answer, NotDone)


# --- an effect that changes between the build and the count (round 4's and 5's) ---------


async def test_an_effect_that_goes_from_pending_to_failed_after_the_build_keeps_its_people() -> (
    None
):
    """Rounds 4 and 5: a listing left out the effect records its places are read from,
    and then a second read of them raced the listing.

    An ended work anyone may see, whose one message to the chat is not yet known, is built
    from that effect record, the owner's. The effect then fails; the count still meets in
    what the build read, and the entry still shows what it showed.
    """
    world = _World()
    step = activation()
    await world.memory.add(rescored(schedule_episode(step), placement=ANYONES))
    effect = await message(world.plans, step, CHAT)

    listing = await _listing(world)
    await world.plans.finish_activation_effect(effect.id, ToolOutcome.FAILED)

    (entry,) = listing.recent
    assert entry.may_have_written_into == (f"conversation:{CHAT.instance_id}",)
    assert people_in(entry.built_from) == (ANYONE, OWNER)
    assert people_of(_scored(listing)) == OWNER
    again = (await _listing(world)).recent[0]
    assert again.may_have_written_into == ()
    assert people_in(again.built_from) == (ANYONE,), (
        "a fresh listing is built from what it now shows"
    )


async def test_an_effect_whose_place_the_entry_shows_counts_whatever_its_outcome() -> None:
    """A failed message into a place another message of the work went into is still a
    record the entry's place is read from; a failed one into a place it does not show
    is not."""
    world = _World()
    step = activation()
    await world.memory.add(rescored(schedule_episode(step), placement=ANYONES))
    await message(world.plans, step, CHAT, outcome=ToolOutcome.SUCCEEDED)
    await message(world.plans, step, CHAT, outcome=ToolOutcome.FAILED)
    await message(world.plans, step, _OTHER_CHAT, outcome=ToolOutcome.FAILED)

    (entry,) = (await _listing(world)).recent

    assert entry.wrote_into == (f"conversation:{CHAT.instance_id}",)
    assert people_in(entry.built_from) == (ANYONE, OWNER, OWNER)


_OTHER_CHAT: Final = CHAT.model_copy(update={"instance_id": "c-2"})


# --- a task whose score changes after the build (round 3's family) -----------------------


@dataclass
class _Moves:
    """What a plan store and every bound copy of it share: whether it moved, and its reads."""

    moved: bool = False
    reads: int = 0


class _ScoreMoves(FakePlanStore):
    """A plan store whose pending tasks read anyone's once moved, counting reads.

    Its bound copies are shallow, so they share :attr:`moves` with it.
    """

    def __init__(self, moves: _Moves) -> None:
        super().__init__(now=lambda: AT)
        self.moves = moves

    async def person_scheduled_tasks(
        self, person: str, states: Sequence[OccurrenceState], /
    ) -> tuple[ScheduledTask, ...]:
        self.moves.reads += 1
        held = await super().person_scheduled_tasks(person, states)
        if not self.moves.moved:
            return held
        # ADR-0417 §9:2: the placement and mark are derived from the score.
        return tuple(
            one.model_copy(update={"score": converted_score(one.say, one.level, ANYONES)})
            for one in held
        )


async def test_a_task_whose_score_changes_after_the_build_keeps_the_people_it_was_built_from() -> (
    None
):
    """The people are those of the read that built the entry: the count reads nothing."""
    moves = _Moves()
    world = _World(plans=_ScoreMoves(moves))
    task = await write_task(world.plans, activation(), when=DueAt(at=AT + timedelta(hours=1)))

    listing = await _listing(world)
    assert moves.reads == 1, "the listing is built from one read of the tasks"
    moves.moved = True
    scored = _scored(listing)

    assert moves.reads == 1, "the count reads no store"
    assert scored.people == (task.placement.reach, task.mark)
    assert people_of(scored) == OWNER
    (fresh,) = (await _listing(world)).scheduled
    assert people_in(fresh.built_from) == (ANYONE, ANYONE), "the store now says otherwise"


# --- the meet --------------------------------------------------------------------------


async def test_a_listing_whose_entries_differ_in_people_is_their_meet() -> None:
    """Each entry carries its own records' people; the listing's are the meet of all."""
    world = _World()
    wide, narrow = activation(), activation()
    await world.memory.add(rescored(schedule_episode(wide), placement=ANYONES))
    await world.memory.add(rescored(schedule_episode(narrow), placement=OWNERS_SCORE))

    listing = await _listing(world)

    entries = {one.activation_id: people_in(one.built_from) for one in listing.recent}
    assert entries == {wide: (ANYONE,), narrow: (OWNER,)}
    assert people_of(_scored(listing)) == OWNER


async def test_a_task_entry_is_built_from_its_score_its_mark_and_the_parent_that_describes_it() -> (
    None
):
    """The parent's episode, read to describe where and when the task was set, is a
    record the entry is built from; a task described from its own record adds none."""
    world = _World()
    parent, unheld = activation(), activation()
    await world.memory.add(
        rescored(
            conversation_episode(
                CHAT.instance_id, f"activation:{parent}", occurred_at=AT - timedelta(days=2)
            ),
            placement=ANYONES,
        )
    )
    described = await write_task(world.plans, parent, when=DueAt(at=AT + timedelta(hours=1)))
    on_its_own = await write_task(world.plans, unheld, when=DueAt(at=AT + timedelta(hours=2)))

    entries = {one.task_id: one for one in (await _listing(world)).scheduled}

    assert "Tue 30 Dec 2025" in entries[described.id].parent_text
    assert people_in(entries[described.id].built_from) == (OWNER, OWNERS_MARK, ANYONE)
    assert people_in(entries[on_its_own.id].built_from) == (OWNERS_SCORE.reach, OWNERS_MARK)


async def test_a_spawn_s_task_carries_its_people_to_planning() -> None:
    """A spawn's result is a listing of the task it wrote, built from that task."""
    world = _World()
    spawner = _spawner(activation())

    with in_a_work(at=AT), spawning(spawner):
        answer = await world.calls.run_claiming(
            _call(SPAWN, {"instruction": "check back", "delay_minutes": 30}),
            spawn_effect(spawner.activation_id),
            match=None,
            deliberate_repeat=False,
        )

    assert isinstance(answer, ToolResult)
    listing = decode_listing(answer.output)
    assert listing is not None
    assert listing.spawned is not None
    assert listing.built_from == listing.spawned.built_from
    assert UNREAD[0] not in listing.built_from


# --- the listing a stop is set up from ----------------------------------------------------


async def test_what_a_stop_set_up_carries_the_people_of_what_built_it_and_what_it_counts() -> None:
    """ADR-0352 §3: each task shown, each one starting under its task, and each task the
    count counts and no entry shows, as the walk read them."""
    world = _World(limits=TaskManagerLimits(chain_limit=10, pending_limit=50, listing_bound=1))
    step = activation()
    shown = await write_task(world.plans, step, when=DueAt(at=AT + timedelta(hours=1)))
    await write_task(world.plans, step, when=DueAt(at=AT + timedelta(hours=2)))
    following = await write_task(world.plans, step)
    world.starting.add(await pushed(world.plans, following))

    left = await _still_live(world, step)

    assert [one.task_id for one in left.tasks] == [shown.id]
    assert left.more_tasks == 1
    assert people_in(left.tasks[0].built_from) == (OWNER, OWNERS_MARK)
    (starting,) = left.activations
    assert isinstance(starting, StartingEntry)
    assert starting.task_id == following.id
    assert people_in(starting.built_from) == (OWNER, OWNERS_MARK)
    assert people_in(left.more_from) == (OWNER, OWNERS_MARK)
    (scored,) = listings_scored(
        (_outcome(peer=PeerShown(activation_id=step, ended=True, set_up=left)),)
    )
    assert scored.tasks_from == BuiltFrom(left.built_from)
    assert people_of(scored.tasks_from) == OWNER


async def test_adr_0457_7_4_listings_scored_hands_on_the_live_part_of_a_listing_and_a_stop() -> (
    None
):
    """ADR-0457 §7:4 and row Y11: the people of a listing's live part, which the keeping as
    built stays over, are what production supplies the stage as ``tasks_live_from``.

    ``listings_scored`` is its only supplier (``phase_path._live_from``): a list pull's running
    entries, and a stop's account's running and starting activations, each read from the
    engine's live states; a pending task, a bound store's record, is in ``tasks_from`` alone.
    ``main`` (read): the keeping tested the whole listing, so no live part was supplied. Were
    the live part supplied empty, it would be anyone's, and a work with no sender would be
    shown an account whose running work is below its floor.
    """
    from test_matters import _running  # noqa: PLC0415 — a running state, as that suite builds one

    world = _World()
    stopped = activation()
    pending = await write_task(world.plans, stopped, when=DueAt(at=AT + timedelta(hours=1)))
    step = await pushed(world.plans, await write_task(world.plans, stopped))
    world.states.append(_running("a", step, order=1))
    world.starting.add(await pushed(world.plans, await write_task(world.plans, stopped)))
    left = await _still_live(world, stopped)
    assert [one.task_id for one in left.tasks] == [pending.id], "the premise: one pending"
    assert left.running == (step,), "the premise: one running"
    assert len(left.activations) == 2, "the premise: one running, one starting"
    running = left.activations[0]
    assert isinstance(running, ActivationEntry), "the premise: the running one first"
    # A list pull's listing, its running part as the Task Manager builds one (``running``).
    listing = TaskListing(listed=True, running=(running,), scheduled=left.tasks)

    pulled, stop = listings_scored(
        (
            _outcome(tasks=listing),
            _outcome(peer=PeerShown(activation_id=stopped, ended=True, set_up=left)),
        )
    )

    assert listing.live_from, "built from the running entry"
    assert pulled.tasks_live_from == BuiltFrom(listing.live_from)
    assert left.live_from, "built from the running and the starting activation"
    assert stop.tasks_live_from == BuiltFrom(left.live_from)
    assert left.live_from == (*left.activations[0].built_from, *left.activations[1].built_from)
    assert stop.tasks_from == BuiltFrom(left.built_from)
    assert len(left.live_from) < len(left.built_from), "the pending task is not live"


async def test_what_a_stop_set_up_that_could_not_be_read_is_built_from_no_record() -> None:
    """Point 3: where the walk cannot be read, nothing below is shown or counted."""

    class _Failing(FakePlanStore):
        async def spawned_tasks(
            self, activation_ids: Sequence[str], /
        ) -> tuple[ScheduledTask, ...]:
            del activation_ids
            msg = "the store is down"
            raise PlanningError(msg)

    left = await _still_live(_World(plans=_Failing(now=lambda: AT)), activation())

    assert not left.read
    assert people_in(left.built_from) == ()


# --- carried, never shown ---------------------------------------------------------------


def test_an_entry_s_people_survive_the_encoding_and_an_entry_without_them_is_no_one_s() -> None:
    """The listing reaches planning as its call's result, so its people go with it; an
    entry that says none fails closed."""
    entry = TaskEntry(
        task_id="task:1",
        state="pending",
        falls_due="soon",
        instruction="check back",
        outside=False,
        places=(),
        parent="a-1",
        parent_text="spawned by the person's message",
        author="person",
        built_from=parts(ANYONE, OWNER),
    )
    listing = TaskListing(scheduled=(entry,), listed=True)
    encoded = encode_listing(listing)

    assert decode_listing(encoded) == listing
    assert isinstance(encoded, dict)
    older = dict(encoded)
    older["scheduled"] = [
        {key: value for key, value in dict(one).items() if key != "built_from"}
        for one in encoded["scheduled"]
    ]
    decoded = decode_listing(older)
    assert decoded is not None
    assert decoded.scheduled == (replace(entry, built_from=UNREAD),)


def test_listings_scored_passes_each_listing_s_people_on_and_leaves_other_outcomes() -> None:
    """The stand-in is gone: a listing that shows an entry is its entries' meet."""
    entry = TaskEntry(
        task_id="task:1",
        state="pending",
        falls_due="soon",
        instruction=None,
        outside=False,
        places=(),
        parent="",
        parent_text="",
        author="",
        built_from=parts(ANYONE),
    )
    plain = _outcome()
    shown, other = listings_scored(
        (_outcome(tasks=TaskListing(listed=True, scheduled=(entry,))), plain)
    )

    assert shown.tasks_from == built(ANYONE)
    assert other == plain


# --- nothing decides on them ----------------------------------------------------------


async def _rendered(listing: TaskListing) -> tuple[object, list[tuple[object, PeopleSet]]]:
    """What planning's next round is handed after a list pull came back with ``listing``,
    and the blocks it records, as the phases hand it the listing's people."""
    stage, completer, _ = _stage(
        RoundResponse(calls=(_planned("c1", "list_tasks"),)), RoundResponse(text="done")
    )
    given = _inputs()
    planned = await stage.plan(given)
    (outcome,) = listings_scored(
        (
            CallOutcome(
                round_id=planned.round.id,
                call_id="c1",
                kind=CallOutcomeKind.DONE,
                result_id="result:1",
                tasks=listing,
            ),
        )
    )
    second = await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            outcomes=(outcome,),
        )
    )
    return completer.last_call.exchange, [(one.kind, one.people) for one in second.blocks]


async def test_a_listing_s_people_are_counted_and_change_nothing_planning_is_shown() -> None:
    """The cut's mode counts: the people go into the round's blocks alone."""
    entry = TaskEntry(
        task_id="task:1",
        state="pending",
        falls_due="soon",
        instruction="check back",
        outside=False,
        places=(),
        parent="a-1",
        parent_text="spawned by the person's message",
        author="person",
    )
    wide = TaskListing(listed=True, scheduled=(replace(entry, built_from=parts(ANYONE)),))
    narrow = TaskListing(listed=True, scheduled=(replace(entry, built_from=parts(OWNER, NO_ONE)),))

    shown_wide, counted_wide = await _rendered(wide)
    shown_narrow, counted_narrow = await _rendered(narrow)

    assert shown_wide == shown_narrow
    assert (BlockKind.TASK, ANYONE) in counted_wide
    assert (BlockKind.TASK, NO_ONE) in counted_narrow
