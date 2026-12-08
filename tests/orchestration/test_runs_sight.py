"""The upcoming-event producer reads and writes by a run's sight (ADR-0388 §7).

ADR-0388 §4's pin pass ran inside each observer run, and is removed with the observer
while ADR-0416 stands (§3:1, §5:1), its tests with it.

ADR-0388 §7: the upcoming-event producer reads the zone and rules into the notification
store through the stores bound to the run's sight of the domain its source's home is in,
the owner's, so the cap and the duplicate lookup (§9's tests) count every record of that
home and no other.

The producer is removed while ADR-0416 stands (§3:1, §5:1). The write stage it held, which
these cases drive, stays as ADR-0130 §3's seam, so its reads and writes keep their cases.

Driven over the canonical fakes, built to withhold or to count: from ADR-0420's PI-a each
withholds whatever its mode (§6:10), the run's sight its person bound alone (ADR-0442
§8:3, §14's row A6, test-only), and nothing it does not see by stamps is read, counted or
written.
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
    SightReader,
    rule_score,
    scores_together,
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
from ai_assistant.testing.scores import NO_ONES_STAMPS, OWNERS_STAMPS, home_stamps

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


#: The instant every store here is clocked at.
AT: Final = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)
_MODES: Final = pytest.mark.parametrize(
    "mode", [SightMode.COUNT, SightMode.WITHHOLD], ids=["count", "withhold"]
)


def _counted(logs: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [one for one in logs if one["event"] == "sight_counted"]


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
    """A held notification the run's sight does not see, written as a store holds one.

    From ADR-0420's PI-a a run's sight is the owner's person bound alone (ADR-0442 §8:3,
    §14's row A6), which sees a record of the shared things whose privacy is anyone or
    names the owner; so the one it does not see is of the shared things with Unknown's
    stamp at no one taken in, its privacy naming neither the owner nor anyone (ADR-0420
    §6:7).
    """
    ruled = await store.admit(
        _candidate(key).model_copy(
            update={"score": scores_together(home_stamps(RecordHome.shared()), NO_ONES_STAMPS)}
        ),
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
    held notification the run's sight does not see filling a cap of one, the store counts
    what it holds alone and admits the candidate, in either build (ADR-0420 §6:10)."""
    store = await _notifications(mode, cap=1)
    await _of_the_shared_things(store, "shared-1")
    stage = _stage(store, FakePersonModelStore(now=lambda: AT, sight_mode=mode))

    ruling = await stage.offer(_candidate())

    assert ruling.kind is NotificationDispositionKind.INTERRUPT
    assert ruling.notification_id is not None
    record = await store.get(ruling.notification_id)
    assert record is not None
    assert record.home == RecordHome.owners()


@_MODES
async def test_the_duplicate_lookup_counts_only_the_notifications_of_the_home_written_into(
    mode: SightMode,
) -> None:
    """§7:2, §6:1, §9: a held notification the run's sight does not see, speaking for the
    same key, is no duplicate to the bound store, which holds what it sees alone, in
    either build (ADR-0420 §6:10)."""
    store = await _notifications(mode)
    await _of_the_shared_things(store, "same")
    stage = _stage(store, FakePersonModelStore(now=lambda: AT, sight_mode=mode))

    ruling = await stage.offer(_candidate("same"))

    assert ruling.kind is NotificationDispositionKind.INTERRUPT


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


async def test_the_producers_zone_read_is_the_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """§7:1: the zone is read through the person-model store bound to the owner's run's
    sight, its person bound alone (ADR-0442 §8:3, §14's row A6); no store writes a count
    (ADR-0420 §6:10)."""
    store = await _notifications(SightMode.COUNT)
    people = FakePersonModelStore(now=lambda: AT)
    sights = _recording(monkeypatch, FakePersonModelStore)
    stage = _stage(store, people)

    with structlog.testing.capture_logs() as logs:
        await stage.offer(_candidate())

    assert sights == [Sight.of_run(RecordHome.owners())]
    assert sights[0].reader is SightReader.RUN
    assert _counted(logs) == []


def _recording(monkeypatch: pytest.MonkeyPatch, kind: type[Any]) -> list[Sight]:
    """Each sight a store of ``kind`` is bound to from now, in the order bound."""
    sights: list[Sight] = []
    original = kind.bound

    def bound(self: Any, sight: Sight) -> Any:
        sights.append(sight)
        return original(self, sight)

    monkeypatch.setattr(kind, "bound", bound)
    return sights
