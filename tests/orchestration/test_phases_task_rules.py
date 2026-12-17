"""A task the person set coming due on the engine: the sensor's use of a rule (ADR-0340).

The sensor's push of a rule's occurrence (§4:6, §4:8), what its activation's input states
(§7:1), the restarts days later that push an occurrence again beside the latest missed
one (§4:8, §10:4), and the person's zone in the input and the schedule's window (§6:1),
each driven through the engine with the phases wired, over the canonical fakes.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING, Final

import pytest
import structlog
from exchange_support import section, tags
from phases_support import phases_harness, until
from task_support import AT, CHAT, LINE, activation, message, pushed, seams, spawn_effect

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    DueAt,
    DueOnRule,
    OccurrenceState,
    PersonActHow,
    PersonModelAct,
    Placement,
    ProfileField,
    RoundResponse,
    RulePush,
    Score,
    Stamp,
    Sureness,
    TaskRuleKind,
    TaskSpawn,
    ToolOutcome,
    Viewers,
    converted_score,
)
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.orchestration.task_scheduler import SCHEDULE
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakePlanStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.person_model import FakePersonModelStore
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from test_engine import Harness

    from ai_assistant.core.protocols import PlanStore
    from ai_assistant.core.types import OfferedTool, PlanningExchange, ScheduledTask

#: The person's profile zone: AT, midnight UTC on 1 January 2026, is 19:00 on Wednesday
#: 31 December 2025 there. The hub's ``Settings.timezone`` is UTC.
NEW_YORK: Final = "America/New_York"
#: How the stimulus's framing says a task's step came due (ADR-0353 §7:1).
_SCHEDULED_STEP: Final = "a step of scheduled work came due"


def _day(day: int) -> datetime:
    """08:00 in New York, as an instant, on a day of December 2025 (EST, so 13:00 UTC)."""
    return datetime(2025, 12, day, 13, 0, tzinfo=AT.tzinfo)


class _Inputs:
    """Planning's responder: a task's activation says nothing, and its input is kept."""

    def __init__(self) -> None:
        self.inputs: list[str] = []
        self.windows: list[list[str]] = []

    def completer(self) -> FakeToolCallingCompleter:
        def respond(exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
            briefing = exchange.briefing
            # Started by the Task Scheduler: since ADR-0364 §2:2 the situation names no
            # origin, and the stimulus's framing says a step of scheduled work came due.
            stimulus = section(briefing, "# The stimulus")
            if _SCHEDULED_STEP in stimulus.split("\n", 1)[0]:
                self.inputs.extend(str(one.text) for one in tags(stimulus))
                window = section(briefing, "## Stimulus origin knowledge")
                self.windows.append([one.text or "" for one in tags(window, "message")])
            return RoundResponse()

        return FakeToolCallingCompleter(response=respond)


async def _harness(
    inputs: _Inputs, *, zone: str | None = NEW_YORK, zone_score: Score = OWNERS_STAMPS
) -> Harness:
    harness, _ = await _harness_with_people(inputs, zone=zone, zone_score=zone_score)
    return harness


async def _harness_with_people(
    inputs: _Inputs, *, zone: str | None = NEW_YORK, zone_score: Score = OWNERS_STAMPS
) -> tuple[Harness, FakePersonModelStore]:
    memory = FakeMemoryStore(now=lambda: AT)
    people = FakePersonModelStore(now=lambda: AT)
    if zone is not None:
        await people.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            zone,
            act=PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID),
            score=zone_score,
        )
    # The harness's own clock is another instant: this case's is ``AT``, everywhere.
    return phases_harness(
        inputs.completer(),
        task_scheduler=seams(),
        memory=memory,
        plans=FakePlanStore(now=lambda: AT),
        now=lambda: AT,
        person_blocks=PersonBlocks(store=people, memory=memory),
    ), people


async def _daily(plans: PlanStore, first: datetime) -> ScheduledTask:
    """A daily rule at 08:00 the person set, following their zone, first due at ``first``."""
    written = await plans.write_scheduled_task(
        TaskSpawn(
            id=f"task:{activation()}",
            requesters=(OWNER_PERSON_ID,),
            setting_connection=None,
            when=DueOnRule(repeats=TaskRuleKind.DAILY, time_of_day=time(8, 0)),
            places=(CHAT,),
            instruction="remind them to take the pill",
            set_in=CHAT,
            set_at=first - timedelta(days=1),
            first_due_at=first,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        ),
        spawn_effect(activation(), at=first - timedelta(days=1)),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert written.task is not None
    return written.task


async def _ran(harness: Harness, count: int) -> None:
    async def done() -> bool:
        page = await harness.memory.channel_episodes(SCHEDULE, limit=100)
        return len(page.entries) >= count

    await until(done, what=f"{count} scheduled activation(s)")


async def _held(harness: Harness, task_id: str) -> ScheduledTask:
    (held,) = await harness.plans.scheduled_tasks([task_id])
    return held


async def _settled(harness: Harness, task_id: str, count: int) -> ScheduledTask:
    """The task once ``count`` of its occurrences have ended done."""

    async def done() -> bool:
        held = await _held(harness, task_id)
        return sum(one.state is OccurrenceState.DONE for one in held.occurrences) >= count

    await until(done, what=f"{count} occurrence(s) done")
    return await _held(harness, task_id)


def _states(task: ScheduledTask) -> list[tuple[datetime | None, OccurrenceState, int]]:
    return [(one.due_at, one.state, one.pushes) for one in task.occurrences]


async def test_a_rules_first_push_writes_its_successor_and_its_input_states_the_rule() -> None:
    """§4:6, §7:1: pushed on time, its successor pending at the next day's 08:00."""
    inputs = _Inputs()
    harness = await _harness(inputs)
    task = await _daily(harness.plans, AT - timedelta(minutes=1))
    await harness.engine.start()
    try:
        await _ran(harness, 1)
        held = await _settled(harness, task.id, 1)
    finally:
        await harness.engine.aclose()

    assert _states(held) == [
        (AT - timedelta(minutes=1), OccurrenceState.DONE, 1),
        (datetime(2026, 1, 1, 13, 0, tzinfo=AT.tzinfo), OccurrenceState.PENDING, 0),
    ]
    (text,) = inputs.inputs
    assert "it repeats every day at 8:00 AM" in text
    assert "due Wed 31 Dec 2025 18:59 (America/New_York)" in text
    assert "skipped" not in text
    assert "late" not in text


async def test_a_push_whose_persons_zone_cannot_be_read_waits_and_is_pushed_after() -> None:
    """§3:3, §4:6: nothing is pushed on a guessed zone; a later look pushes it in theirs."""
    inputs = _Inputs()
    harness, people = await _harness_with_people(inputs)
    task = await _daily(harness.plans, AT - timedelta(minutes=1))
    people.fail_next()
    with structlog.testing.capture_logs() as captured:
        await harness.engine.start()
        try:
            await _ran(harness, 1)
            held = await _settled(harness, task.id, 1)
        finally:
            await harness.engine.aclose()

    # The fault met the push's read of the zone, and nothing was pushed on it.
    assert [one["event"] for one in captured].count("task_zone_unread") == 1
    assert held.occurrences[0].pushes == 1
    assert held.occurrences[1].due_at == datetime(2026, 1, 1, 13, 0, tzinfo=AT.tzinfo)
    (text,) = inputs.inputs
    assert "(America/New_York)" in text


async def test_a_rule_missed_for_three_days_pushes_one_late_occurrence_that_skipped_two() -> None:
    """§4:8, §10:4: the pending one and the next skipped; the latest pushed, late."""
    inputs = _Inputs()
    harness = await _harness(inputs)
    task = await _daily(harness.plans, _day(29))
    await harness.engine.start()
    try:
        await _ran(harness, 1)
        held = await _settled(harness, task.id, 1)
    finally:
        await harness.engine.aclose()

    assert _states(held) == [
        (_day(29), OccurrenceState.SKIPPED, 0),
        (_day(30), OccurrenceState.SKIPPED, 0),
        (_day(31), OccurrenceState.DONE, 1),
        (datetime(2026, 1, 1, 13, 0, tzinfo=AT.tzinfo), OccurrenceState.PENDING, 0),
    ]
    (text,) = inputs.inputs
    assert "due Wed 31 Dec 2025 08:00 (America/New_York)" in text
    assert "it skipped 2 earlier occurrences" in text
    assert "late: it was started only Wed 31 Dec 2025 19:00 (America/New_York)" in text


@pytest.mark.parametrize("second_try", [False, True])
async def test_a_push_again_days_later_is_pushed_itself_beside_the_latest_missed(
    *, second_try: bool
) -> None:
    """§4:8, §10:4: no next occurrence written by the push again; the successor's own push
    finds the latest missed one, once with no effect claimed and once as a second try."""
    inputs = _Inputs()
    harness = await _harness(inputs)
    task = await _daily(harness.plans, _day(27))
    cut_off = activation()
    await harness.plans.mark_occurrence_pushed(
        task.id, 1, cut_off, rule=RulePush(successor=_day(28))
    )
    if second_try:
        # A message on the line, whose delivery the line cannot confirm (ADR-0350 §8:6).
        await message(harness.plans, cut_off, LINE)
    await harness.engine.start()
    try:
        await _ran(harness, 2)
        held = await _settled(harness, task.id, 2)
    finally:
        await harness.engine.aclose()

    first = held.occurrences[0]
    assert first.state is OccurrenceState.DONE
    assert first.pushes == 2
    assert first.second_try is second_try
    assert _states(held)[1:] == [
        (_day(28), OccurrenceState.SKIPPED, 0),
        (_day(29), OccurrenceState.SKIPPED, 0),
        (_day(30), OccurrenceState.SKIPPED, 0),
        (_day(31), OccurrenceState.DONE, 1),
        (datetime(2026, 1, 1, 13, 0, tzinfo=AT.tzinfo), OccurrenceState.PENDING, 0),
    ]
    assert sum("a second try" in one for one in inputs.inputs) == int(second_try)
    assert sum("it skipped 3 earlier occurrences" in one for one in inputs.inputs) == 1


async def test_a_restart_days_after_a_confirmed_message_settles_it_and_pushes_the_latest() -> None:
    """§10:4: its message confirmed done ends it done; then the latest missed, late."""
    inputs = _Inputs()
    harness = await _harness(inputs)
    task = await _daily(harness.plans, _day(29))
    said = await pushed_rule(harness.plans, task, successor=_day(30))
    await message(harness.plans, said, CHAT, outcome=ToolOutcome.SUCCEEDED)
    await harness.engine.start()
    try:
        await _ran(harness, 1)
        held = await _settled(harness, task.id, 2)
    finally:
        await harness.engine.aclose()

    assert _states(held) == [
        (_day(29), OccurrenceState.DONE, 1),
        (_day(30), OccurrenceState.SKIPPED, 0),
        (_day(31), OccurrenceState.DONE, 1),
        (datetime(2026, 1, 1, 13, 0, tzinfo=AT.tzinfo), OccurrenceState.PENDING, 0),
    ]
    (text,) = inputs.inputs
    assert "it skipped 1 earlier occurrence," in text
    assert "late:" in text


async def pushed_rule(plans: PlanStore, task: ScheduledTask, *, successor: datetime) -> str:
    """Push a rule's first occurrence to a fresh activation, with its successor."""
    one = activation()
    await plans.mark_occurrence_pushed(task.id, 1, one, rule=RulePush(successor=successor))
    return one


@pytest.mark.parametrize("held", [True, False], ids=["zone-at-anyone", "zone-at-the-owner-alone"])
async def test_a_task_the_assistant_set_is_told_in_the_persons_zone_in_input_and_window(
    *, held: bool
) -> None:
    """§6:1, §10:4: its activation's input and the schedule's window, in the profile's zone,
    not ``Settings.timezone``'s.

    ADR-0457 §5:5 (with ADR-0461, in draft): the step is at anyone, and the push decides from
    the stamps alone (``Engine._zone_told``), so the zone is named only where its part's
    privacy covers the step's, at anyone; there it is named, as on ``main``. Where the part is
    the owner's alone the times are still the person's zone's, and bare: no rendering names
    the zone (on ``main`` both named it).

    This is not the firing's own sight's answer (the second read's MAJ-1, ruled kept): Unknown
    requests the step, so that sight holds no person (``Sight.holds_person``, ADR-0442 §9:3)
    and would give the hub's zone at either privacy of the part. The push names the person's
    zone where the part covers the step's privacy, as ``main`` does and as §5:5's words have
    it (the writing sight §5:4 reads through holds no person either), and so names only what
    the step's whole audience may see."""
    inputs = _Inputs()
    harness = await _harness(inputs, zone_score=_ANYONES_ZONE if held else OWNERS_STAMPS)
    above = await _step(harness.plans, activation(), due=AT - timedelta(hours=1))
    ran = await pushed(harness.plans, above)
    await harness.plans.settle_occurrence(ran, OccurrenceState.DONE)
    await _step(harness.plans, ran, due=AT)
    await harness.engine.start()
    try:
        await _ran(harness, 1)
    finally:
        await harness.engine.aclose()

    (text,) = inputs.inputs
    assert (
        "set by the assistant in a conversation in the system's own chat, Wed 31 Dec 2025 19:00"
        in text
    )
    assert ("(America/New_York)" in text) is held
    assert "(UTC)" not in text
    (window,) = inputs.windows
    named = " (America/New_York)" if held else ""
    assert any(one.startswith(f"Step 1, Wed 31 Dec 2025 19:00{named}, done:") for one in window)
    assert not any("(UTC)" in one for one in window)


async def test_with_no_profile_zone_the_input_is_told_in_the_hubs() -> None:
    inputs = _Inputs()
    harness = await _harness(inputs, zone=None)
    await _step(harness.plans, activation(), due=AT)
    await harness.engine.start()
    try:
        await _ran(harness, 1)
    finally:
        await harness.engine.aclose()

    (text,) = inputs.inputs
    assert "due Thu 01 Jan 2026 00:00 (UTC)" in text


#: The zone's part at anyone, whose privacy covers every task's (ADR-0457 §5:5).
_ANYONES_ZONE: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
)


async def _step(plans: PlanStore, parent: str, *, due: datetime) -> ScheduledTask:
    """A one-off step the assistant set, spawned by ``parent``.

    Its score's privacy is anyone: the assistant set it, so its work, Unknown requesting
    it, holds an ``anyone`` bound alone from ADR-0420's PI-a and reads no step narrower in
    its window (ADR-0442 §14's row A2).
    """
    written = await plans.write_scheduled_task(
        TaskSpawn(
            id=f"task:{activation()}",
            requesters=(UNKNOWN,),
            setting_connection=None,
            when=DueAt(at=due),
            places=(CHAT,),
            instruction="check back on the flight",
            set_in=CHAT,
            set_at=AT,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement()),
        ),
        spawn_effect(parent, at=AT),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert written.task is not None
    return written.task
