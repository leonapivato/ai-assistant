"""The Approvals channel's sensor: its look and the restart's pass (ADR-0361 §3:4-§3:7).

Driven over the canonical plan store and memory store, with the engine's push stood in
for by a recorder, so each case holds the sensor to what it reads and writes.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Final

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CapabilityEffect,
    CapabilityResult,
    CostBasis,
    DataTier,
    Idempotency,
    RecordHome,
    RequestedCall,
    Reversibility,
    RiskLevel,
    TicketState,
    ToolCost,
    ToolDefinition,
    converted_score,
)
from ai_assistant.orchestration.approval_sensor import ApprovalsSensor
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakePlanStore
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

_AT: Final = datetime(2026, 10, 31, 12, 0, tzinfo=UTC)
_DAY: Final = timedelta(hours=24)
_RECHECK: Final = timedelta(seconds=30)
_TAP: Final = ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=_AT, speaker=UNKNOWN)

_BOOK: Final = ToolDefinition(
    id="book",
    capability="book",
    description="Book a table for a date.",
    risk_level=RiskLevel.HIGH,
    reversibility=Reversibility.RECOVERABLE,
    side_effecting=True,
    reads=(DataTier.PERSONAL,),
    writes=(DataTier.PERSONAL,),
    discloses=(),
    cost=ToolCost(basis=CostBasis.FREE),
    idempotency=Idempotency.NONE,
    effect=CapabilityEffect.WORLD,
    leaves_hub=False,
    result=CapabilityResult.NO_OUTSIDE_TEXT,
    outcome_can_be_unknown=True,
    safe_to_repeat=False,
    parameters_schema={
        "type": "object",
        "properties": {"date": {"type": "string"}},
        "required": ["date"],
    },
)


class _Clock:
    def __init__(self) -> None:
        self.at = _AT

    def __call__(self) -> datetime:
        return self.at


class _Pushes:
    """The engine's push, recorded: each request, and the id an earlier mark named."""

    def __init__(self) -> None:
        self.pushed: list[tuple[str, str | None]] = []

    async def __call__(self, request: ApprovalRequest, activation_id: str | None) -> None:
        self.pushed.append((str(request.id), activation_id))


def _sensor(
    plans: FakePlanStore, memory: FakeMemoryStore, pushes: _Pushes, clock: _Clock
) -> ApprovalsSensor:
    return ApprovalsSensor(
        plans=plans,
        memory=memory,
        push=pushes,
        is_running=lambda _activation: False,
        closing=lambda: False,
        recheck=_RECHECK,
        now=clock,
    )


async def _written(plans: FakePlanStore, request_id: str, *, at: datetime = _AT) -> ApprovalRequest:
    request = ApprovalRequest(
        id=request_id,
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-ask",
        round="round:ask",
        call=RequestedCall(tool=_BOOK, values={"date": request_id}),
        why="You asked me to book the table.",
        written_at=at,
        expires_at=at + _DAY,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    effect = ActivationEffect(
        id=f"effect:{request_id}",
        activation_id="act-ask",
        round="round:ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id=f"decision:{request_id}",
        claimed_at=at,
        request=request_id,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await plans.write_approval_request(request, effect, match=None)
    return request


async def test_a_look_pushes_each_answered_outcome_and_sleeps_until_the_next_expiry() -> None:
    """§3:4: each outcome on its own; the sleep the earliest expiry, at most the recheck."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    await _written(plans, "approval:a")
    await _written(plans, "approval:b")
    await plans.answer_approval_request("approval:a", ApprovalRequestState.DENIED, _TAP)
    sensor = _sensor(plans, memory, pushes, clock)

    wait = await sensor.look()

    assert pushes.pushed == [("approval:a", None)]
    assert wait == _RECHECK.total_seconds(), "the next expiry is a day off"
    clock.at = _AT + _DAY - timedelta(seconds=10)
    assert 0 < await sensor.look() <= 10, "and sleeps until it, nearer than the recheck"


async def test_a_request_past_its_expiry_ends_expired_and_is_pushed_nowhere() -> None:
    """§3:5, ADR-0403 §2:1-§2:2: a pending request ends expired at 24 hours, a held ticket
    expires with its request, and the expiry is pushed nowhere and marked for no push."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    await _written(plans, "approval:a")
    await _written(plans, "approval:b")
    await plans.answer_approval_request("approval:b", ApprovalRequestState.APPROVED, _TAP)
    await plans.mark_approval_outcome_pushed("approval:b", "act-b")
    clock.at = _AT + _DAY

    await _sensor(plans, memory, pushes, clock).look()

    expired, approved = await plans.approval_requests(["approval:a", "approval:b"])
    assert expired.state is ApprovalRequestState.EXPIRED
    assert expired.ticket is None
    assert expired.pushed_to is None, "no push is marked for an expiry"
    assert approved.ticket is TicketState.VOID, "a ticket expires with its request"
    assert pushes.pushed == [], "an expiry starts no work; an outcome already pushed not again"


async def test_an_expiry_left_unmarked_is_read_past_at_every_look() -> None:
    """ADR-0403 §7: the store still returns the expiry among the outcomes no push has
    marked, and each look reads past it, while an answer beside it is pushed once."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    await _written(plans, "approval:a")
    await _written(plans, "approval:b")
    clock.at = _AT + _DAY

    async def marking(request: ApprovalRequest, activation_id: str | None) -> None:
        """The engine's push as far as its mark: each outcome marked once pushed."""
        await pushes(request, activation_id)
        await plans.mark_approval_outcome_pushed(str(request.id), f"act-{request.id}")

    sensor = ApprovalsSensor(
        plans=plans,
        memory=memory,
        push=marking,
        is_running=lambda _activation: False,
        closing=lambda: False,
        recheck=_RECHECK,
        now=clock,
    )
    await sensor.look()
    await _written(plans, "approval:c", at=clock.at)
    tap = ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=clock.at, speaker=UNKNOWN)
    await plans.answer_approval_request("approval:c", ApprovalRequestState.DENIED, tap)

    await sensor.look()
    await sensor.look()

    due = await plans.due_approval_outcomes(clock.at)
    assert [str(one.id) for one in due.outcomes] == ["approval:a", "approval:b"]
    assert all(one.state is ApprovalRequestState.EXPIRED for one in due.outcomes)
    assert pushes.pushed == [("approval:c", None)]


async def test_beside_an_unmarked_expiry_a_look_still_sleeps_until_the_next_expiry() -> None:
    """ADR-0361 §3:4, ADR-0403 §2:2: the sensor still wakes at the earliest expiry ahead,
    an expiry left unmarked changing nothing, and ends that request expired at its time."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    await _written(plans, "approval:a")
    await _written(plans, "approval:b", at=_AT + timedelta(hours=1))
    sensor = _sensor(plans, memory, pushes, clock)
    clock.at = _AT + _DAY
    await sensor.look()
    clock.at = _AT + _DAY + timedelta(hours=1) - timedelta(seconds=10)

    assert 0 < await sensor.look() <= 10, "it sleeps until b's expiry"
    clock.at = _AT + _DAY + timedelta(hours=1)
    await sensor.look()

    a, b = await plans.approval_requests(["approval:a", "approval:b"])
    assert (a.state, b.state) == (ApprovalRequestState.EXPIRED, ApprovalRequestState.EXPIRED)
    assert b.pushed_to is None
    assert pushes.pushed == []


async def test_an_expiry_marked_pushed_and_never_admitted_is_left_so_after_a_restart() -> None:
    """ADR-0403 §2:3: an expiry an earlier build marked pushed, its activation never
    admitted, is not pushed again and keeps its mark; an answer beside it still is."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    await _written(plans, "approval:a")
    await _written(plans, "approval:b")
    await plans.answer_approval_request("approval:b", ApprovalRequestState.APPROVED, _TAP)
    await plans.mark_approval_outcome_pushed("approval:b", "act-b-never")
    clock.at = _AT + _DAY
    await plans.expire_approval_request("approval:a", clock.at)
    await plans.mark_approval_outcome_pushed("approval:a", "act-a-never")

    assert await _sensor(plans, memory, pushes, clock).settle_restart()

    assert pushes.pushed == [("approval:b", "act-b-never")]
    (expired,) = await plans.approval_requests(["approval:a"])
    assert expired.state is ApprovalRequestState.EXPIRED
    assert expired.pushed_to == "act-a-never", "left so"


async def test_at_a_start_a_request_that_expired_while_down_is_ended_and_pushed_nowhere() -> None:
    """ADR-0403 §2:3: the first look after a start ends it expired, and pushes nothing."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    await _written(plans, "approval:a")
    clock.at = _AT + timedelta(days=3)
    sensor = _sensor(plans, memory, pushes, clock)
    running = asyncio.ensure_future(sensor.run())

    async def ended() -> bool:
        (one,) = await plans.approval_requests(["approval:a"])
        return one.state is ApprovalRequestState.EXPIRED

    for _ in range(100):
        if await ended():
            break
        await asyncio.sleep(0.01)
    sensor.close()
    await asyncio.wait_for(running, 1)

    (expired,) = await plans.approval_requests(["approval:a"])
    assert expired.state is ApprovalRequestState.EXPIRED
    assert expired.pushed_to is None
    assert pushes.pushed == []


async def test_after_a_restart_an_outcome_never_admitted_is_pushed_again_under_its_mark() -> None:
    """§3:7: one never admitted is pushed again; one admitted that a restart cut off is void."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    await _written(plans, "approval:a")
    await _written(plans, "approval:b")
    for one in ("approval:a", "approval:b"):
        await plans.answer_approval_request(one, ApprovalRequestState.APPROVED, _TAP)
    await plans.mark_approval_outcome_pushed("approval:a", "act-never")
    await plans.mark_approval_outcome_pushed("approval:b", "act-admitted")
    from story_support import episode  # noqa: PLC0415 — a sibling helper

    await memory.add(episode("act-admitted"))

    assert await _sensor(plans, memory, pushes, clock).settle_restart()

    assert pushes.pushed == [("approval:a", "act-never")]
    (cut_off,) = await plans.approval_requests(["approval:b"])
    assert cut_off.ticket is TicketState.VOID, "running the call takes a new request"


async def test_the_loop_wakes_on_a_write_and_stops_with_the_hub() -> None:
    """§3:4: every write to a request wakes it; it ends at its next look once closed."""
    plans, memory, pushes, clock = FakePlanStore(), FakeMemoryStore(), _Pushes(), _Clock()
    sensor = _sensor(plans, memory, pushes, clock)
    running = asyncio.ensure_future(sensor.run())
    await asyncio.sleep(0.01)
    await _written(plans, "approval:a")
    await plans.answer_approval_request("approval:a", ApprovalRequestState.APPROVED, _TAP)
    sensor.wake()
    for _ in range(100):
        if pushes.pushed:
            break
        await asyncio.sleep(0.01)
    assert pushes.pushed == [("approval:a", None)]
    sensor.close()
    await asyncio.wait_for(running, 1)


async def test_a_restart_push_that_fails_is_owed_again() -> None:
    """§3:7: a push again after a restart that fails leaves the pass owed, not settled."""
    plans, memory, clock = FakePlanStore(), FakeMemoryStore(), _Clock()
    await _written(plans, "approval:a")
    await plans.answer_approval_request("approval:a", ApprovalRequestState.APPROVED, _TAP)
    await plans.mark_approval_outcome_pushed("approval:a", "act-never")
    tries: list[str | None] = []

    async def failing(request: ApprovalRequest, activation_id: str | None) -> None:
        del request
        tries.append(activation_id)
        if len(tries) == 1:
            msg = "the store is down"
            raise PlanningError(msg)

    sensor = ApprovalsSensor(
        plans=plans,
        memory=memory,
        push=failing,
        is_running=lambda _activation: False,
        closing=lambda: False,
        recheck=_RECHECK,
        now=clock,
    )
    assert not await sensor.settle_restart(), "a failed push leaves it unsettled"
    assert await sensor.settle_restart()
    assert tries == ["act-never", "act-never"]
