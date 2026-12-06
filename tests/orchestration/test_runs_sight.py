"""The upcoming-event producer reads and writes by a run's sight (ADR-0388 §7).

ADR-0388 §4's pin pass ran inside each observer run, and is removed with the observer
while ADR-0416 stands (§3:1, §5:1), its tests with it.

ADR-0388 §7: the upcoming-event producer reads the zone and rules into the notification
store through the stores bound to the run's sight of the domain its source's home is in,
the owner's, so the cap and the duplicate lookup (§9's tests) count every record of that
home and no other.

The producer is removed while ADR-0416 stands (§3:1, §5:1). The write stage it held, which
these cases drive, stays as ADR-0130 §3's seam, so its reads and writes keep their cases.

Driven over the canonical fakes, built to withhold or to count (ADR-0383 §7:10): in the
counting build every answer is as today and each read writes its ``sight_counted`` event,
its reader ``run`` (or ``producer`` for the episode's pass); in a withholding one nothing of
another home is read, counted or written.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
import structlog.testing

from ai_assistant.core.types import (
    ClassReach,
    DataTier,
    NotificationCandidate,
    NotificationCondition,
    NotificationDispositionKind,
    NotificationPreferences,
    NotificationReach,
    RecordHome,
    Sight,
    SightMode,
    rule_score,
)
from ai_assistant.orchestration import NotificationWriteStage
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeNotificationPolicy,
    FakeNotificationStore,
    FakePersonModelStore,
)
from ai_assistant.testing.scores import OWNERS_STAMPS, home_stamps

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


#: The instant every store here is clocked at.
AT: Final = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)
_MODES: Final = pytest.mark.parametrize(
    "mode", [SightMode.COUNT, SightMode.WITHHOLD], ids=["count", "withhold"]
)


def _counted(logs: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [one for one in logs if one["event"] == "sight_counted"]


def _run_sight_codes() -> tuple[str, ...]:
    """The codes of the run's sight of the owner's domain, the one person domain."""
    return Sight.of_run(RecordHome.owners()).codes


# --- the upcoming-event producer (§7) --------------------------------------------------

_CLASS: Final = "upcoming_event"


def _candidate(key: str = "k-1") -> NotificationCandidate:
    return NotificationCandidate(
        candidate_key=key,
        producer="calendar-upcoming",
        notification_class=_CLASS,
        summary="something is about to start",
        noticed_at=AT,
        expires_at=AT + timedelta(hours=1),
        confidence=0.9,
        sensitivity=DataTier.PERSONAL,
        score=OWNERS_STAMPS,
    )


async def _notifications(mode: SightMode, *, cap: int = 10) -> FakeNotificationStore:
    store = FakeNotificationStore(now=lambda: AT, cap=cap, sight_mode=mode)
    await store.set_preferences(
        NotificationPreferences(
            reaches=(ClassReach(notification_class=_CLASS, reach=NotificationReach.INTERRUPT),)
        )
    )
    return store


async def _of_the_shared_things(store: FakeNotificationStore, key: str) -> None:
    """A held notification of another home than the owner's, written as a store holds one."""
    ruled = await store.admit(
        _candidate(key).model_copy(update={"score": home_stamps(RecordHome.shared())}),
        policy=FakeNotificationPolicy(),
        score=rule_score(OWNERS_SCORE),
    )
    assert ruled.kind is NotificationDispositionKind.INTERRUPT


def _stage(store: FakeNotificationStore, people: FakePersonModelStore) -> NotificationWriteStage:
    return NotificationWriteStage(
        stores=BoundStores(
            memory=FakeMemoryStore(now=lambda: AT), notifications=store, people=people
        ),
        policy=FakeNotificationPolicy(timezone="UTC"),
        outbox=None,
        policy_for=lambda zone: FakeNotificationPolicy(timezone=zone),
        read_zone=True,
    )


@_MODES
async def test_the_cap_counts_only_the_notifications_of_the_home_written_into(
    mode: SightMode,
) -> None:
    """§7:2, §6:1, §9: the cap is a figure of the records the bound store holds. With a
    held notification of the shared things filling a cap of one, a withholding build
    counts the owner's alone and admits the candidate; the counting build is as today."""
    store = await _notifications(mode, cap=1)
    await _of_the_shared_things(store, "shared-1")
    stage = _stage(store, FakePersonModelStore(now=lambda: AT, sight_mode=mode))

    ruling = await stage.offer(_candidate())

    if mode is SightMode.WITHHOLD:
        assert ruling.kind is NotificationDispositionKind.INTERRUPT
        assert ruling.notification_id is not None
        record = await store.get(ruling.notification_id)
        assert record is not None
        assert record.home == RecordHome.owners()
    else:
        assert ruling.reason is NotificationCondition.AT_CAP, "as today"


@_MODES
async def test_the_duplicate_lookup_counts_only_the_notifications_of_the_home_written_into(
    mode: SightMode,
) -> None:
    """§7:2, §6:1, §9: a held notification of the shared things speaking for the same key
    is no duplicate to a withholding build, which holds the owner's alone; the counting
    build is as today."""
    store = await _notifications(mode)
    await _of_the_shared_things(store, "same")
    stage = _stage(store, FakePersonModelStore(now=lambda: AT, sight_mode=mode))

    ruling = await stage.offer(_candidate("same"))

    if mode is SightMode.WITHHOLD:
        assert ruling.kind is NotificationDispositionKind.INTERRUPT
    else:
        assert ruling.kind is NotificationDispositionKind.DROP
        assert ruling.reason is NotificationCondition.DUPLICATE, "as today"


@_MODES
async def test_the_producer_writes_for_the_owner_as_today(mode: SightMode) -> None:
    """§7:1: with every record the owner's, both builds rule and write alike: one record
    of the owner's home, and a re-offer of its key a duplicate of it."""
    store = await _notifications(mode)
    stage = _stage(store, FakePersonModelStore(now=lambda: AT, sight_mode=mode))

    first = await stage.offer(_candidate("k"))
    second = await stage.offer(_candidate("k"))

    assert first.kind is NotificationDispositionKind.INTERRUPT
    assert first.notification_id is not None
    record = await store.get(first.notification_id)
    assert record is not None
    assert record.home == RecordHome.owners()
    assert second.reason is NotificationCondition.DUPLICATE


async def test_counting_the_producers_reads_are_the_runs() -> None:
    """§7:1, ADR-0383 §11:1: in the counting build the zone is read through the
    person-model store bound to the owner's run's sight, its count event's reader
    ``run``."""
    store = await _notifications(SightMode.COUNT)
    stage = _stage(store, FakePersonModelStore(now=lambda: AT))

    with structlog.testing.capture_logs() as logs:
        await stage.offer(_candidate())

    counted = _counted(logs)
    assert [(one["store"], one["member"]) for one in counted] == [("person_model", "read")]
    assert {one["reader"] for one in counted} == {"run"}
    assert {tuple(one["bounds"]) for one in counted} == {_run_sight_codes()}
