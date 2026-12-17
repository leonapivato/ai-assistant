"""The swap's tasks: a spawn's step, a task's own fields and a task's zone (ADR-0457 §4, §5).

From PI-b3b a work's sight carries a ``covers`` bound from its starting privacy (ADR-0449
§4:1), so the plan store bound to it holds only the tasks whose privacy covers it. In a
default chat with providers that bound is the owner and the providers, and a task a
default-chat work writes is at the owner alone (ADR-0449 §8:1), so such a work no longer
holds it. These pins drive the Task Manager's calls (``ScheduledTaskCalls``, over
``tests/orchestration/test_task_manager.py``'s harness and the canonical fakes) inside a
work admitted as the chat's reader admits one, at that chat's starting privacy: the owner
and the providers, as a command naming the common providers' group resolves them where
the group has a member and the line's carrier is linked and one (ADR-0455 §8:1's fixture;
``test_the_profiles_parts._Hub.with_the_providers``). The identity store is read by no
member driven here, so the fixture reaches this harness as that starting privacy alone. A
task "it holds" is one written at that privacy; a task "at the owner alone" is
``write_task``'s.

Each case was driven on this branch only; ``main`` is read, never run.
"""

from __future__ import annotations

import contextlib
from datetime import time, timedelta
from typing import TYPE_CHECKING, Any, Final
from zoneinfo import ZoneInfo

import pytest
from channel_episodes import conversation_episode
from sight_support import (
    OWNERS_DEFAULT_CHAT,
    UNIDENTIFIED,
    WORK_ID,
    admitted,
    covers_of,
    holder,
    sight_of,
)
from story_support import OWNER_ONLY
from story_support import episode as story_episode
from task_support import AT, CHAT, activation, pushed, seams, spawn_effect, write_task
from test_approval_calls import _asker
from test_approval_calls import _call as _ask_call
from test_approval_calls import _effect as _ask_effect
from test_task_manager import _call, _spawner, _World
from test_task_manager_rules import NOW as RULES_NOW
from test_task_manager_rules import _rule_task
from test_task_manager_rules import _world as _rules_world
from test_the_profiles_parts import ZONE, _Hub, _providers_part

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ActivationEffectClaim,
    DueAfterTasks,
    DueAt,
    OccurrenceState,
    PersonActHow,
    PersonModelAct,
    ProfileField,
    ProposedCall,
    RoundResponse,
    Score,
    Stamp,
    Sureness,
    TaskSpawn,
    TaskWriteAnswer,
    ToolResult,
    Viewers,
    privacy_of,
)
from ai_assistant.orchestration import task_manager as task_manager_module
from ai_assistant.orchestration.acting import Unwritten
from ai_assistant.orchestration.activation_state import CURRENT_ACTIVATION, ActivationScope
from ai_assistant.orchestration.approval_calls import ApprovalCalls, asking
from ai_assistant.orchestration.person_calls import NotDone
from ai_assistant.orchestration.task_rules import PersonZones, UnnamedZone
from ai_assistant.orchestration.task_scheduler import (
    CANCEL_TASK,
    LIST_TASKS,
    SPAWN,
    StillLive,
    TaskEntry,
    TaskListing,
    decode_listing,
    read_back,
    spawning,
    task_input,
    when_text,
)
from ai_assistant.testing import FakePersonModelStore, FakePlanStore, FakeToolCallingCompleter
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from ai_assistant.core.protocols import PlanStore
    from ai_assistant.core.types import (
        ActivationEffect,
        OfferedTool,
        PlanningExchange,
        ScheduledTask,
        TaskWhen,
    )
    from ai_assistant.orchestration.activation_state import ActivationState

#: The common providers' member and the line's carrier, as the identity store mints them.
PROVIDER: Final = "entity:a-provider"
CARRIER: Final = "entity:the-lines-carrier"

#: A default chat's starting privacy with the providers' group holding them: the owner and
#: the providers (ADR-0420 §8:5, ADR-0455 §8:1).
WITH_PROVIDERS: Final = Viewers.named((OWNER_PERSON_ID, PROVIDER, CARRIER))

#: A task, an episode or a profile part the owner's command wrote at the default chat's
#: privacy: one the default-chat work's sight holds.
HELD: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=WITH_PROVIDERS, sureness=Sureness.NORMAL)
)

#: A part the owner's command wrote at anyone.
ANYONES: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
)

#: The words of a spawn's, a replace's and a cancel's refusals (``task_manager._REFUSAL_TEXT``).
UNKNOWN_TASK: Final = "the Task Scheduler holds no such task"
INVALID_WAIT: Final = "it waits on a task that is not the person's or not held"

#: A held task's due text where a task it waits on is one the sight does not hold.
WAITS_UNHELD: Final = "once every task it waits on has ended"

#: The person's zone, and the hub's (``Settings.timezone``) where no part sets one.
NEW_YORK: Final = "America/New_York"


@contextlib.contextmanager
def _work(privacy: Viewers = WITH_PROVIDERS) -> Iterator[ActivationState]:
    """The owner's hub chat message, admitted at ``privacy`` as the chat's reader admits it,
    with the Task Manager's calls offered to it as the person's (``spawning``)."""
    state = admitted(OWNER_READ, at=AT, starting_privacy=privacy)
    assert state.sight is not None
    assert covers_of(state.sight) == (privacy,), "the premise: a work at that privacy"
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        with spawning(_spawner(WORK_ID)):
            yield state
    finally:
        CURRENT_ACTIVATION.reset(token)


async def _world(zone: Score | None = None) -> _World:
    """``test_task_manager``'s world, the hub's zone UTC, the person's New York where
    ``zone`` scores a part setting it; the work's own episode written, as the engine writes
    every work's (``conversation_episode``)."""
    people = FakePersonModelStore(now=lambda: AT)
    if zone is not None:
        await people.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            NEW_YORK,
            act=PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID),
            score=zone,
        )
    world = _World(
        zones=PersonZones(default=ZoneInfo("UTC"), people=people, stores=holder(people=people))
    )
    await world.memory.add(
        conversation_episode(CHAT.instance_id, f"activation:{WORK_ID}", occurred_at=AT)
    )
    return world


async def _held(
    plans: PlanStore, parent: str, *, when: TaskWhen | None = None, score: Score = HELD
) -> ScheduledTask:
    """A task ``parent`` spawned, written at ``score`` through the store's own step."""
    written = await plans.write_scheduled_task(
        TaskSpawn(
            id=f"task:held-{activation()}",
            requesters=(OWNER_PERSON_ID,),
            setting_connection=None,
            when=DueAt(at=AT + timedelta(hours=1)) if when is None else when,
            places=(),
            instruction="check the listings",
            set_in=CHAT,
            set_at=AT,
            score=score,
        ),
        spawn_effect(parent),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert written.answer is TaskWriteAnswer.WRITTEN, written
    assert written.task is not None
    return written.task


async def _ended(world: _World, task: ScheduledTask) -> ScheduledTask:
    """``task`` with its one occurrence pushed and ended, kept (no tidy), so a wait names it."""
    ran = await pushed(world.plans, task)
    await world.plans.settle_occurrence(ran, OccurrenceState.DONE)
    return task


async def _spawn(
    world: _World,
    privacy: Viewers = WITH_PROVIDERS,
    *,
    effect: ActivationEffect | None = None,
    match: tuple[str, ...] | None = None,
    **arguments: Any,
) -> object:
    """The work's spawn, claimed under ``effect`` (a fresh one of the work's by default)."""
    call = _call(SPAWN, {"instruction": "check back", **arguments})
    with _work(privacy):
        return await world.calls.run_claiming(
            call, effect or spawn_effect(WORK_ID), match=match, deliberate_repeat=False
        )


async def _run(
    world: _World, tool: Any, privacy: Viewers = WITH_PROVIDERS, **arguments: Any
) -> object:
    with _work(privacy):
        return await world.calls.run(_call(tool, arguments))


def _listing(answer: object) -> TaskListing:
    assert isinstance(answer, ToolResult), answer
    listing = decode_listing(answer.output)
    assert listing is not None
    return listing


async def _still_live(
    world: _World, activation_id: str, privacy: Viewers = WITH_PROVIDERS
) -> StillLive:
    with _work(privacy):
        return await world.manager.still_live(
            activation_id, person=OWNER_PERSON_ID, viewer=WORK_ID, supply=None
        )


async def _export(world: _World) -> tuple[object, object]:
    held = await world.plans.export()
    return held.scheduled_tasks, held.activation_effects


# --- §4:4, row Y6: a spawn naming a task the work's sight does not hold ---------------------


async def _alone(world: _World) -> ScheduledTask:
    """A pending task an earlier default-chat work spawned, at the owner alone."""
    return await write_task(world.plans, activation(), when=DueAt(at=AT + timedelta(hours=2)))


async def _own_earlier(world: _World) -> ScheduledTask:
    """A task this work spawned earlier, its identifier from that spawn's answer."""
    entry = _listing(await _spawn(world, delay_minutes=30)).spawned
    assert entry is not None
    (task,) = await world.plans.scheduled_tasks([entry.task_id])
    return task


@pytest.mark.parametrize("named", [_alone, _own_earlier], ids=["earlier-works", "its-own"])
async def test_row_y6_a_replace_naming_a_task_at_the_owner_alone_is_unknown(named: Any) -> None:
    """ADR-0457 §4:4's first case, row Y6: a default-chat work with providers names in
    ``replaces`` a task at the owner alone, an earlier default-chat work's or one it spawned
    itself; ``main`` read it through the writing sight and replaced it. From PI-b3b the step
    is made through the work's sight, which answers ``UNKNOWN_TASK`` as for a task never
    written, and nothing is written; the earlier task stands. Driven on this branch."""
    world = await _world()
    task = await named(world)
    before = await _export(world)

    refused = await _spawn(world, replaces=task.id, delay_minutes=5)

    assert isinstance(refused, Unwritten), refused
    assert refused.reason == UNKNOWN_TASK
    assert await _export(world) == before
    assert await world.held(task.id) is OccurrenceState.PENDING


async def test_row_y6_a_wait_on_a_task_at_the_owner_alone_is_invalid() -> None:
    """ADR-0457 §4:4's second case, row Y6: a spawn waiting on a task at the owner alone;
    ``main`` wrote it. From PI-b3b ``INVALID_WAIT`` as for a task never written, nothing
    written. Driven on this branch."""
    world = await _world()
    task = await _alone(world)
    before = await _export(world)

    refused = await _spawn(world, after=[task.id])

    assert isinstance(refused, Unwritten), refused
    assert refused.reason.startswith(INVALID_WAIT)
    assert await _export(world) == before


@pytest.mark.parametrize("names_it", [False, True], ids=["unnamed", "named"])
async def test_row_y6_a_replace_of_a_held_task_waiting_on_an_ended_unheld_one_is_invalid(
    *, names_it: bool
) -> None:
    """ADR-0457 §4:4's third case, row Y6: the work replaces a task it holds that waits on a
    task at the owner alone that has ended, naming that task in its own wait or not. ``main``
    read the ended task through the writing sight and wrote the replace where it was named
    (ADR-0457 §4's note, the pre-review's probe). From PI-b3b ``INVALID_WAIT`` either way,
    nothing written; the held task stands. Driven on this branch."""
    world = await _world()
    ended = await _ended(world, await _alone(world))
    gather = await _held(world.plans, activation(), when=DueAfterTasks(tasks=(ended.id,)))
    before = await _export(world)

    arguments: dict[str, Any] = {"after": [ended.id]} if names_it else {"delay_minutes": 5}
    refused = await _spawn(world, replaces=gather.id, **arguments)

    assert isinstance(refused, Unwritten), refused
    assert refused.reason.startswith(INVALID_WAIT)
    assert await _export(world) == before
    assert await world.held(gather.id) is OccurrenceState.PENDING


async def test_row_y6_a_repeated_replace_after_a_tidy_is_already_done() -> None:
    """ADR-0457 §4:4's fourth case, row Y6: the work replaces a task it holds, which is
    written and the replaced task tidied away, then repeats that replace, claimed as the same
    call. ``main``: ``ALREADY_DONE``, its claim answered first. From PI-b3b the repeat names a
    task the work's sight no longer finds, so its step is made through that sight, whose
    backstop holds the work's own effect: ``ALREADY_DONE`` as on ``main``, nothing written
    (§4:2's "the claim's answers first"). Driven on this branch."""
    world = await _world()
    replaced = await _held(world.plans, activation())
    first = spawn_effect(WORK_ID)

    written = await _spawn(
        world, effect=first, match=(WORK_ID,), replaces=replaced.id, delay_minutes=5
    )
    assert isinstance(written, ToolResult), written
    assert await world.held(replaced.id) is None, "the premise: tidied away"
    before = await _export(world)

    again = await _spawn(
        world,
        effect=first.model_copy(update={"id": f"effect:again-{activation()}"}),
        match=(WORK_ID,),
        replaces=replaced.id,
        delay_minutes=5,
    )

    assert again is ActivationEffectClaim.ALREADY_DONE
    assert await _export(world) == before


# --- §4:5, §4:6: a held task rendered as though nothing unheld were written -----------------


class _Rendered:
    """§4:6's world: a task at the owner alone and one held, each ended and kept; held tasks
    waiting on both, and on the unheld one alone; and held tasks whose parent's episode is
    at the owner alone and at anyone."""

    async def build(self, world: _World) -> _Rendered:
        self.alone_parent = activation()
        self.held_parent = activation()
        # An episode placed by no one is at anyone, which the sight holds.
        for parent, placement in ((self.alone_parent, OWNER_ONLY), (self.held_parent, None)):
            await world.memory.add(story_episode(parent, at=AT, placement=placement))
        self.unheld = await _ended(world, await _alone(world))
        self.ended = await _ended(world, await _held(world.plans, activation()))
        both = DueAfterTasks(tasks=(self.unheld.id, self.ended.id))
        self.including = await _held(world.plans, self.alone_parent, when=both)
        self.all_unheld = await _held(
            world.plans, self.alone_parent, when=DueAfterTasks(tasks=(self.unheld.id,))
        )
        self.dated = await _held(world.plans, self.alone_parent)
        self.named = await _held(world.plans, self.held_parent)
        return self

    def as_though_unwritten(self, entries: tuple[TaskEntry, ...]) -> None:
        """§4:5 over the three tasks below the parent at the owner alone."""
        by_id = {one.task_id: one for one in entries}
        assert self.unheld.id not in by_id
        including, all_unheld, dated = (
            by_id[one.id] for one in (self.including, self.all_unheld, self.dated)
        )
        assert (including.waits_on, including.falls_due) == ((self.ended.id,), WAITS_UNHELD)
        assert (all_unheld.waits_on, all_unheld.falls_due) == ((), WAITS_UNHELD)
        assert dated.falls_due == "at Thu 01 Jan 2026 01:00 (UTC)"
        for one in (including, all_unheld, dated):
            assert one.parent is None
            # Described from where and when it was set, as for a parent never written.
            assert one.parent_text == (
                "spawned by the person's message in a conversation in the system's own chat, "
                "Thu 01 Jan 2026 00:00 (UTC)"
            )


async def test_adr_0457_4_6_a_held_task_is_rendered_as_though_nothing_unheld_were_written() -> None:
    """ADR-0457 §4:6, pinning §4:5: a default-chat work with providers lists tasks it holds
    whose waits include, or are all, tasks at the owner alone that have ended, and tasks
    whose parent's episode is at the owner alone; a stop of that parent accounts for them,
    and the work cancels one. ``main`` named every waited task and the parent, and gave the
    instant the last waited task ended. From PI-b3b the listing, the stop's account and the
    cancel's description name only the waited tasks the sight holds, fall due "once every
    task it waits on has ended" with no instant where any is not, and name no parent whose
    episode is not held; a parent whose episode is held is named, as built. A spawn's
    read-back meets §4:5 only for a task whose waits it holds (§4:5's note): a spawn waiting
    on a held task that ended is told its wait, its instant and its parent, the work, as
    built; one naming an unheld task is refused (row Y6). Driven on this branch."""
    world = await _world()
    held = await _Rendered().build(world)

    listing = _listing(await _run(world, LIST_TASKS))
    left = await _still_live(world, held.alone_parent)
    spawned = _listing(await _spawn(world, after=[held.ended.id])).spawned
    cancelled = _listing(await _run(world, CANCEL_TASK, task=held.including.id)).cancelled

    held.as_though_unwritten(listing.scheduled)
    assert {one.task_id: one.parent for one in listing.scheduled}[held.named.id] == (
        held.held_parent
    )
    held.as_though_unwritten(left.tasks)
    assert cancelled is not None
    assert (cancelled.task_id, cancelled.waits_on, cancelled.falls_due, cancelled.parent) == (
        held.including.id,
        (held.ended.id,),
        WAITS_UNHELD,
        None,
    )
    assert spawned is not None
    assert (spawned.waits_on, spawned.falls_due, spawned.parent, spawned.read_back) == (
        (held.ended.id,),
        "once the tasks it waits on ended, at Thu 01 Jan 2026 00:00 (UTC)",
        WORK_ID,
        "Now, since the tasks it waits on have all ended. It suggests no place.",
    )


# --- rows Y5, X1, U2: what a default chat with providers stops reaching ---------------------


async def test_row_y5_a_stops_account_leaves_out_an_earlier_default_chat_works_tasks() -> None:
    """Row Y5 (ADR-0457 §6:1's second case): a default-chat work with providers stops an
    earlier default-chat work that is running; the tasks that work spawned, pending, at the
    owner alone, and the activation starting from one, were listed as still live on
    ``main``. From PI-b3b the account reads them through the plan store bound to the work's
    sight (``TaskManager._below``), so neither is in it: it says nothing is still live. A
    sensitive chat at the owner alone is given both. A pin of ADR-0449 §8:1's outcome as it
    stands (ADR-0457 §7:2): it holds until the test ADR-0449 §8:4 names passes. Driven on
    this branch, with a starting activation standing for a running one, which
    ``TaskManager._live`` reads from the same tasks."""
    world = await _world()
    earlier = activation()
    world.running.add(earlier)
    started = await pushed(world.plans, await write_task(world.plans, earlier))
    world.starting.add(started)
    pending = await write_task(world.plans, earlier, when=DueAt(at=AT + timedelta(hours=3)))

    providers = await _still_live(world, earlier)
    sensitive = await _still_live(world, earlier, OWNERS_DEFAULT_CHAT)

    assert providers.nothing
    assert providers.read
    assert [one.task_id for one in sensitive.tasks] == [pending.id]
    assert len(sensitive.activations) == 1


@pytest.mark.parametrize("named", [_alone, _own_earlier], ids=["earlier-works", "its-own"])
async def test_row_x1_a_cancel_of_a_default_chat_works_task_is_unknown(named: Any) -> None:
    """Row X1 (ADR-0455 §7:1): a default-chat work with providers cancels a task an earlier
    default-chat work spawned, or one it spawned itself, each at the owner alone; ``main``
    cancelled it. From PI-b3b it is answered as for a task never written, "the Task Scheduler
    holds no such task", and the task stands; a sensitive chat's cancel does it. Driven on
    this branch."""
    world = await _world()
    task = await named(world)

    refused = await _run(world, CANCEL_TASK, task=task.id)
    assert isinstance(refused, NotDone), refused
    assert refused.reason == UNKNOWN_TASK
    assert await world.held(task.id) is OccurrenceState.PENDING

    done = _listing(await _run(world, CANCEL_TASK, OWNERS_DEFAULT_CHAT, task=task.id))
    assert done.cancelled is not None
    assert done.cancelled.task_id == task.id


async def test_row_u2_a_task_a_default_chat_work_spawned_is_not_listed_to_it() -> None:
    """Row U2 (ADR-0449 §9), its tasks' half: within one default-chat work with providers,
    the listing of a task it spawned; ``main`` listed it. From PI-b3b the task, written at
    the owner alone (ADR-0449 §8:1), is not listed to that work, while a task it holds is; its
    own effects stay its own (ADR-0383 §7:4), so the spawn's effect is held. The row's other
    half, a later note on a story it started, is the story store's and is not reached by
    this harness. Driven on this branch."""
    world = await _world()
    other = await _held(world.plans, activation())
    task = await _own_earlier(world)
    assert privacy_of(task.score) == OWNERS_DEFAULT_CHAT, "the premise: at the owner alone"

    listing = _listing(await _run(world, LIST_TASKS))

    assert [one.task_id for one in listing.scheduled] == [other.id]
    with _work():
        effects = await world.manager._work_plans().activation_effects([WORK_ID])
    assert [one.activation_id for one in effects] == [WORK_ID]


# --- row Y10: the claim's backstop through the writing sight ------------------------------


async def test_row_y10_a_repeat_of_an_effect_the_sight_does_not_hold_is_already_done() -> None:
    """Row Y10 (ADR-0457 §4:7): a spawn naming no task the work's sight does not hold, whose
    claim matches an effect of a linked story's activation that the sight does not hold (an
    effect at the owner alone), its step through the writing sight. ``main``:
    ``ALREADY_DONE``. From PI-b3b the same, the backstop matching the effects the writing
    sight's store holds, accepted on the owner's word (§14); nothing is written. Beside it,
    §4:2's other side: the same repeat naming an unheld task in its wait is made through the
    work's sight, which does not match that effect and refuses on the wait. Driven on this
    branch, the spawn alone; a request's claim (``ApprovalCalls``) is not driven here."""
    world = await _world()
    linked = activation()
    earlier = spawn_effect(linked)
    claimed = await world.plans.claim_activation_effect(earlier, match=None)
    assert claimed is ActivationEffectClaim.CLAIMED
    unheld = await _alone(world)
    with _work():
        assert await world.manager._work_plans().activation_effects([linked]) == ()
    before = await _export(world)
    repeat = earlier.model_copy(update={"id": "effect:repeat", "activation_id": WORK_ID})

    again = await _spawn(world, effect=repeat, match=(WORK_ID, linked), delay_minutes=5)
    waiting = await _spawn(world, effect=repeat, match=(WORK_ID, linked), after=[unheld.id])

    assert again is ActivationEffectClaim.ALREADY_DONE
    assert isinstance(waiting, Unwritten), waiting
    assert waiting.reason.startswith(INVALID_WAIT)
    assert await _export(world) == before


async def test_row_y10_a_requests_repeat_of_an_effect_the_sight_does_not_hold_is_already_done() -> (
    None
):
    """Row Y10 (ADR-0457 §4:7), its request half (pre-review C-m6): a default-chat work with
    providers asks a request (``ApprovalCalls``) whose claim matches an effect of a linked
    story's activation that the work's sight does not hold, an effect at the owner alone; the
    step is made through the writing sight (``ApprovalCalls._writing``). ``main``:
    ``ALREADY_DONE``. From PI-b3b the same, the backstop matching the effects the writing
    sight's store holds, accepted on the owner's word (§14); nothing is written. Driven on
    this branch, over ``test_approval_calls``' call, effect and asker."""
    world = await _world()
    linked = activation()
    earlier = _ask_effect().model_copy(
        update={"id": "effect:earlier", "activation_id": linked, "decision_id": "decision:early"}
    )
    claimed = await world.plans.claim_activation_effect(earlier, match=None)
    assert claimed is ActivationEffectClaim.CLAIMED
    runner = ApprovalCalls(
        stores=holder(plans=world.plans), expiry=timedelta(hours=24), now=lambda: AT
    )
    before = await world.plans.export()
    repeat = _ask_effect()

    with _work(), asking(_asker()):
        assert await world.manager._work_plans().activation_effects([linked]) == ()
        again = await runner.run_claiming(
            _ask_call(), repeat, match=(repeat.activation_id, linked), deliberate_repeat=False
        )

    assert again is ActivationEffectClaim.ALREADY_DONE
    assert await world.plans.export() == before


# --- §5:3 to §5:6, row Y1: a task's zone ----------------------------------------------------


async def _times(world: _World, privacy: Viewers, held: Score) -> tuple[str, ...]:
    """Every rendering of a task's time a work at ``privacy`` is given: a spawn's due text
    and read-back, a rule's words and due text, and a listing's, a stop's account's and a
    cancel's due text and parent, each of a task at ``held``, which that work holds, set at
    the hub's 00:00 UTC on 1 January 2026 and due an hour later."""
    parent = activation()
    task = await _held(world.plans, parent, score=held)
    spawned = _listing(await _spawn(world, privacy, at="2026-01-01T15:00")).spawned
    ruled = _listing(
        await _spawn(world, privacy, rule={"repeats": "daily", "time": "07:00"})
    ).spawned
    listing = _listing(await _run(world, LIST_TASKS, privacy))
    (listed,) = (one for one in listing.scheduled if one.task_id == task.id)
    (accounted,) = (await _still_live(world, parent, privacy)).tasks
    cancelled = _listing(await _run(world, CANCEL_TASK, privacy, task=task.id)).cancelled
    assert spawned is not None
    assert ruled is not None
    assert ruled.repeats is not None
    assert cancelled is not None
    return (
        spawned.falls_due,
        str(spawned.read_back),
        ruled.repeats,
        ruled.falls_due,
        *(
            text
            for one in (listed, accounted, cancelled)
            for text in (one.falls_due, one.parent_text)
        ),
    )


def _in_new_york(zone: str) -> tuple[str, ...]:
    """The renderings :func:`_times` gives in New York, ``zone`` after each named time."""
    set_at = (
        "spawned by the person's message in a conversation in the system's own chat, "
        f"Wed 31 Dec 2025 19:00{zone}"
    )
    now = zone and f" (now {NEW_YORK})"
    rule = f"every day at 7:00 AM in the person's zone, which it follows{now}"
    return (
        f"at Thu 01 Jan 2026 15:00{zone}",
        "Tomorrow, Thursday 1 January 2026, at 3:00 PM. It suggests no place.",
        rule,
        f"{rule}; next at Thu 01 Jan 2026 07:00{zone}",
        *(f"at Wed 31 Dec 2025 20:00{zone}", set_at) * 3,
    )


@pytest.mark.parametrize(
    ("part", "zone"),
    [(OWNERS_STAMPS, ""), (HELD, f" ({NEW_YORK})")],
    ids=["part-at-the-owner-alone", "part-held"],
)
async def test_row_y1_a_tasks_times_are_the_persons_named_only_where_the_sight_holds_the_part(
    part: Score, zone: str
) -> None:
    """ADR-0457 §5:6's first test, row Y1 (§5:3 to §5:5): a default-chat work with providers
    whose sight does not hold the person's zone's part, a part at the owner alone, spawns,
    lists, cancels and is given a stop's account of tasks. ``main`` computed and rendered
    them in the person's zone and named it. From PI-b3b they are computed and rendered in
    the person's zone, read through the writing sight (§5:4), and shown as bare local times
    naming no zone (§5:5): the spawn's instant is 15:00 New York's, 20:00 UTC. Where the
    sight holds the part, the zone is named as built. Driven on this branch."""
    world = await _world(part)

    shown = await _times(world, WITH_PROVIDERS, HELD)

    assert shown == _in_new_york(zone)
    written = await world.plans.person_scheduled_tasks(OWNER_PERSON_ID, [OccurrenceState.PENDING])
    assert DueAt(at=AT + timedelta(hours=20)) in {one.when for one in written}


@pytest.mark.parametrize(
    ("part", "zone"),
    [(OWNERS_STAMPS, ""), (HELD, ""), (ANYONES, f" ({NEW_YORK})")],
    ids=["part-at-the-owner-alone", "part-at-the-default-chats", "part-at-anyone"],
)
async def test_adr_0461_in_draft_task_times_are_shown_bare_in_a_place_set_to_anyone(
    part: Score, zone: str
) -> None:
    """ADR-0461 (in draft); ADR-0457 §5:5's own outcome in a place set to anyone: the owner's
    work there, whose sight's ``covers`` bound is anyone, holds the zone's part only where it
    is at anyone, so a part at the owner alone or at the default chat's privacy leaves every
    task time it is given a bare local time in the person's zone; ``main`` named the zone.
    A part at anyone is named, as built. Driven on this branch."""
    world = await _world(part)

    assert await _times(world, Viewers.anyone(), ANYONES) == _in_new_york(zone)


# --- row W10, and row Y1 beside the briefing, through the engine ---------------------------


def _spawning_a_rule() -> FakeToolCallingCompleter:
    """Planning that spawns a daily 07:00 rule in its first round and then says nothing."""

    def respond(exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        if exchange.steps:
            return RoundResponse(text="")
        rule = {"repeats": "daily", "time": "07:00"}
        call = ProposedCall(
            call_id="spawn-1", name="spawn_task", arguments={"instruction": "stretch", "rule": rule}
        )
        return RoundResponse(calls=(call,))

    return FakeToolCallingCompleter(response=respond)


#: How a briefing renders a zone its block does not hold (ADR-0454 §4:2, row Y4).
SYSTEMS_ZONE: Final = "has not set a time zone, so every time below is in the system's zone"


@pytest.mark.parametrize("row", ["w10", "y1"])
async def test_row_w10_and_y1_the_briefing_in_the_systems_zone_and_the_rule_in_the_persons(
    row: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Rows W10 (ADR-0454 §7) and Y1 (ADR-0457 §5:3 to §5:5) through the engine as
    production composes it, with ADR-0455 §8:1's fixture (``_Hub().with_providers()``).

    W10: a work whose block leaves the time zone out while its sight holds its part, a part
    at anyone in a provider's voice the owner has not trusted (ADR-0454 §2:4), in the
    owner's own chat: its briefing's times are in the system's zone, the part said nothing
    of (ADR-0454 §4:1), and the rule it spawns is read back in the person's zone, which it
    names. ``main``: the same disagreement. Y1: a default chat with providers whose sight
    does not hold the part, at the owner alone: the briefing's times are in the system's
    zone and it says the person has not set one (row Y4), and the rule is read back in the
    person's zone, naming none (§5:5); ``main`` named it. Each is computed in the person's
    zone: its first occurrence is 07:00 there. The briefing and the task disagree in both,
    as ADR-0457 §5's note has W10 stand for such a part too. Driven on this branch."""
    hub = await _Hub(task_scheduler=seams(), planning=_spawning_a_rule()).with_providers()
    # The composition root's holder carries the person-model store (``app/composition.py``,
    # ``pass_stores``), which the Task Manager's zone is read through; the engine harness's
    # does not, so the case wires it as the root does.
    monkeypatch.setattr(hub.harness.engine._stores, "_people", hub.people)
    if row == "w10":
        await hub.part(ProfileField.TIME_ZONE, ZONE, _providers_part(hub))
        await hub.open(OWNERS_DEFAULT_CHAT)
    else:
        await hub.part(ProfileField.TIME_ZONE, ZONE, OWNERS_STAMPS)
        await hub.open()

    await hub.turn()

    briefing = hub.briefing()
    assert "in the system's time zone (UTC)" in briefing
    assert ZONE not in briefing
    # W10: the part the block left out is said nothing of (ADR-0454 §4:1); Y1: the part
    # the sight does not hold is rendered as not set (§4:2, row Y4).
    assert (SYSTEMS_ZONE in briefing) is (row == "y1")
    (_, block) = hub.blocks.assembled[0]
    assert block is not None
    # W10: the block left the part out (the voices' filter); Y1: it never held it.
    assert (ProfileField.TIME_ZONE in block.withheld | block.at_start) is (row == "w10")
    follows = "Every day at 7:00 AM in the person's zone, which it follows"
    named = f" (now {ZONE})" if row == "w10" else ""
    read_back = f"{follows}{named}; next: Tomorrow, Friday 24 July, at 7:00 AM."
    shown = hub.exchange(1)
    assert read_back in shown
    assert (ZONE in shown) is (row == "w10")
    (task,) = (await hub.harness.plans.export()).scheduled_tasks
    (due,) = (one.due_at for one in task.occurrences)
    assert due is not None
    assert due.astimezone(ZoneInfo(ZONE)).time() == time(7, 0)


# --- pre-review B-M1: the waits read fails closed, never raising --------------------------


def _scheduled_tasks_fail(monkeypatch: pytest.MonkeyPatch, *, after: str | None = None) -> None:
    """The plan store's ``scheduled_tasks`` raises ``PlanningError``: at once, or once its
    member ``after`` has been made, so a write and the reads before it go through."""
    broken = after is None
    reads = FakePlanStore.scheduled_tasks

    async def failing(self: FakePlanStore, task_ids: Sequence[str], /) -> tuple[Any, ...]:
        if broken:
            msg = "injected: the store cannot be read"
            raise PlanningError(msg)
        return await reads(self, task_ids)

    monkeypatch.setattr(FakePlanStore, "scheduled_tasks", failing)
    if after is None:
        return
    made = getattr(FakePlanStore, after)

    async def making(self: FakePlanStore, *args: Any, **kwargs: Any) -> Any:
        nonlocal broken
        done = await made(self, *args, **kwargs)
        broken = True
        return done

    monkeypatch.setattr(FakePlanStore, after, making)


def _failed_closed(entry: TaskEntry, *, waits: str) -> None:
    """``entry`` as a waits read that failed leaves it: no wait, no instant, no parent."""
    assert (entry.waits_on, entry.falls_due, entry.parent) == ((), WAITS_UNHELD, None), waits
    assert entry.parent_text.startswith("spawned by the person's message in ")


async def test_b_m1_a_stops_account_whose_waits_read_fails_is_made_failing_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pre-review B-M1, the stop's account: ``still_live`` is documented never to raise but
    for a cancellation, and ``main`` read no plan store for its entries' waits. From PI-b3b
    ``TaskManager._parents`` reads the waits through the work's sight (ADR-0457 §4:5); where
    that read fails, the account is still made, its entry failing closed: no wait named, no
    instant, no parent. Driven on this branch; without the fix ``still_live`` raised."""
    world = await _world()
    parent = activation()
    first = await _held(world.plans, parent)
    waiting = await _held(world.plans, parent, when=DueAfterTasks(tasks=(first.id,)))
    _scheduled_tasks_fail(monkeypatch)

    left = await _still_live(world, parent)

    assert left.read
    by_id = {one.task_id: one for one in left.tasks}
    _failed_closed(by_id[waiting.id], waits=first.id)


async def test_b_m1_a_written_spawn_whose_read_back_waits_read_fails_is_answered_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pre-review B-M1, a spawn that was written: ``main`` read no plan store for the
    read-back's waits, so a written spawn was answered. From PI-b3b, where that read fails
    after the write, the spawn is still answered written, its entry failing closed; without
    the fix the ``PlanningError`` escaped ``run_claiming`` past the written task, its effect
    record left unfinished. Driven on this branch."""
    world = await _world()
    ended = await _ended(world, await _held(world.plans, activation()))
    _scheduled_tasks_fail(monkeypatch, after="write_scheduled_task")

    spawned = _listing(await _spawn(world, after=[ended.id])).spawned

    assert spawned is not None
    _failed_closed(spawned, waits=ended.id)
    written = await world.plans.person_scheduled_tasks(OWNER_PERSON_ID, [OccurrenceState.PENDING])
    assert spawned.task_id in {one.id for one in written}


async def test_b_m1_a_made_cancel_whose_description_waits_read_fails_is_answered_cancelled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pre-review B-M1, a cancel that was made: ``main`` answered it with its description.
    From PI-b3b, where the description's waits read fails after the cancel is written, the
    cancel is still answered made, its entry failing closed; without the fix it was answered
    "the Task Scheduler could not be read or written" though the cancel stood. Driven on this
    branch."""
    world = await _world()
    ended = await _ended(world, await _held(world.plans, activation()))
    waiting = await _held(world.plans, activation(), when=DueAfterTasks(tasks=(ended.id,)))
    _scheduled_tasks_fail(monkeypatch, after="cancel_scheduled_task")

    cancelled = _listing(await _run(world, CANCEL_TASK, task=waiting.id)).cancelled

    assert cancelled is not None
    assert cancelled.task_id == waiting.id
    _failed_closed(cancelled, waits=ended.id)


# --- pre-review B-m1: the store is chosen after the spawn's own refusals --------------------


async def test_b_m1_minor_a_spawn_its_writing_sight_does_not_see_is_not_offered_before_any_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pre-review B-m1, ADR-0457 §4:3: the choice of store is made "after its own refusals
    and before the step". A spawn naming a task, whose writing sight does not see the task it
    would write, is answered as not offered whether or not the plan store can be read; on the
    lane's head the choice's read came first, so a store fault there escaped as a fault
    (``main`` made no such read). A stranger's sight stands in for that writing sight.
    Driven on this branch."""
    world = await _world()
    named = await _held(world.plans, activation())
    stranger = sight_of(UNIDENTIFIED, at=AT)
    monkeypatch.setattr(task_manager_module, "writing_sight", lambda: stranger)
    before = await _export(world)
    readable = await _spawn(world, replaces=named.id, delay_minutes=5)
    assert isinstance(readable, Unwritten), "the premise: the writing sight does not see it"
    _scheduled_tasks_fail(monkeypatch)

    unread = await _spawn(world, replaces=named.id, delay_minutes=5)

    assert unread == readable
    assert await _export(world) == before


# --- pre-review B-m4: an unnamed zone's occurrence computed elsewhere says nothing of it -----


async def test_b_m4_an_occurrence_computed_in_an_earlier_zone_is_bare_in_an_unnamed_one() -> None:
    """Pre-review B-m4, ADR-0457 §5:5 and its note on the remainder: a rule's pending
    occurrence computed while the person's zone was another one, rendered in an unnamed zone
    (``UnnamedZone``), to a work whose sight does not hold the zone's part. ``main`` said it
    was "computed while the person's zone was an earlier one" and named the zone now; from
    PI-b3b the list pull's due text, the occurrence's input and the read-back give the bare
    ``next at`` time alone, telling nothing of a part that changed. In a zone named, as built.
    Driven on this branch."""
    world = await _rules_world()
    task = await _rule_task(world, {"repeats": "daily", "time": "07:00"})
    (due,) = [one.due_at for one in task.occurrences]
    assert due is not None
    elsewhere = "computed while the person's zone was an earlier one"
    named = ZoneInfo("America/Los_Angeles")
    unnamed = UnnamedZone("America/Los_Angeles")

    def shown(zone: ZoneInfo) -> tuple[str, str, str]:
        return (
            when_text(task, zone, now=RULES_NOW),
            task_input(task, due_at=due, second_try=False, zone=zone, late_at=None, now=RULES_NOW),
            read_back(task, zone, now=RULES_NOW, line=False),
        )

    assert all(elsewhere in one for one in shown(named)), "the premise: computed elsewhere"
    falls_due, told, said = shown(unnamed)

    assert falls_due == (
        "every day at 7:00 AM in the person's zone, which it follows; next at Sat 24 Oct 2026 04:00"
    )
    assert "due Sat 24 Oct 2026 04:00" in told
    for one in (falls_due, told, said):
        assert elsewhere not in one
        assert "America/" not in one
