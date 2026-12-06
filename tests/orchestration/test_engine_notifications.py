"""The engine's notification surface.

ADR-0130 §9's five ``AssistantEngine`` methods are held to their *contract* by
``tests/core/notification_contract.py`` through the store they delegate to. What
is only true of the **façade** is asserted here: that an unwired deployment
refuses legibly rather than answering "none"; that the reconsideration run is
removed while ADR-0416 stands (§3:1, §5:1), so what the store holds stays as it is
and a person still reads and dismisses it; and that the retention sweep counts this
store alongside the other three.

The engine is built from the same canonical fakes ``test_engine.py``'s harness
uses, through that module's :class:`Harness`, so nothing here imports a
subsystem (CLAUDE.md golden rule 1).
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from test_engine import (
    AT,
    Harness,
    _connection_operations,
    _grant_operations,
)

from ai_assistant.core.errors import ConfigurationError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ClassReach,
    DataTier,
    NotificationCandidate,
    NotificationDispositionKind,
    NotificationPreferences,
    NotificationReach,
    RecordHome,
)
from ai_assistant.orchestration.engine import Engine
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeNotificationPolicy,
    FakeNotificationStore,
)

_CLASS = "calendar"


def _wired(
    harness: Harness,
    store: FakeNotificationStore | None = None,
    policy: FakeNotificationPolicy | None = None,
) -> Engine:
    """A façade over ``harness``'s durable state, holding a notification store.

    Built the way ``test_engine.Harness`` builds its engine — the same stage
    objects and the same fakes — with the two collaborators ADR-0130 §9 adds.
    """
    return Engine(
        chat_reader=False,
        grant_operations=_grant_operations(),
        connection_operations=_connection_operations(),
        plans=harness.plans,
        trail=harness.trail,
        spend=harness.trail,
        reads=harness.reads,
        memory=harness.memory,
        traces=harness.traces,
        trace_sink=harness.trace_sink,
        trace_retention=harness.trace_retention,
        conversations=harness.conversations,
        notifications=store,
        notification_policy=policy,
        now=lambda: AT,
    )


def _candidate(key: str, *, expires: datetime | None = None) -> NotificationCandidate:
    """One candidate a producer would have offered."""
    return NotificationCandidate(
        candidate_key=key,
        producer="a-producer",
        notification_class=_CLASS,
        summary="something the user did not ask for",
        noticed_at=AT,
        expires_at=expires,
        confidence=0.5,
        sensitivity=DataTier.PERSONAL,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )


# --- an unwired deployment refuses rather than answering "none" -------------


@pytest.mark.parametrize(
    "call",
    [
        lambda engine: engine.notifications(),
        lambda engine: engine.dismiss_notification("ntf-1"),
        lambda engine: engine.forget_notification("ntf-1"),
        lambda engine: engine.notification_preferences(),
        lambda engine: engine.set_notification_preferences(NotificationPreferences()),
    ],
    ids=["read", "dismiss", "forget", "preferences", "write"],
)
async def test_an_unwired_surface_refuses_legibly(call: object) -> None:
    """Refused, not answered empty.

    "No notification store is composed" and "nothing is held" are different
    facts, and a surface answering an empty page for the first reports the second
    — which a client renders as "you have no notifications" about a deployment
    that cannot have any.
    """
    engine = _wired(Harness())

    with pytest.raises(ConfigurationError, match="no notification store is wired"):
        await call(engine)  # type: ignore[operator]


def test_a_store_and_a_policy_are_wired_together_or_not_at_all() -> None:
    """§3 puts the ruling inside the store's critical section.

    So a store with no policy can rule nothing and a policy with no store has
    nothing to rule about; either alone is a composition-root defect, and it is
    caught where the wiring happens rather than on the first scheduler tick.
    """
    harness = Harness()

    with pytest.raises(ConfigurationError, match="wired together"):
        _wired(harness, FakeNotificationStore(now=lambda: AT), None)
    with pytest.raises(ConfigurationError, match="wired together"):
        _wired(harness, None, FakeNotificationPolicy())


# --- the read and write surface ---------------------------------------------


async def test_the_surface_reads_and_tunes_what_the_store_holds() -> None:
    """The five methods relay, and the write comes back as the store holds it."""
    store = FakeNotificationStore(now=lambda: AT)
    policy = FakeNotificationPolicy()
    engine = _wired(Harness(), store, policy)
    ruling = await store.admit(
        _candidate("k1"), home=RecordHome.owners(), policy=policy, placement=OWNERS_SCORE
    )
    assert ruling.notification_id is not None

    assert [record.id for record in await engine.notifications()] == [ruling.notification_id]
    assert (await engine.notification_preferences()).reach_for(_CLASS) is NotificationReach.HOLD

    written = await engine.set_notification_preferences(
        NotificationPreferences(
            reaches=(ClassReach(notification_class=_CLASS, reach=NotificationReach.OFF),)
        )
    )

    assert written.reach_for(_CLASS) is NotificationReach.OFF
    assert await engine.dismiss_notification(ruling.notification_id) is True
    assert len(await engine.notifications()) == 1, "a dismissal is not a deletion"
    assert await engine.forget_notification(ruling.notification_id) is True
    assert await engine.notifications() == ()


# --- no reconsideration runs (ADR-0416 §3:1, §5:1) ----------------------------


async def test_no_reconsideration_runs_and_a_due_record_stays_held_and_readable() -> None:
    """ADR-0416 §3:1, §5:1: the reconsideration is removed, not left unwired.

    The engine has no run to drive and the scheduler no row to drive it, so a held
    record whose instant has arrived stays as the store holds it: a person still reads
    it, dismisses it and forgets it through the surface (§4:6), and a changed setting
    re-arms it as before without anything re-ruling it.
    """
    store = FakeNotificationStore(now=lambda: AT)
    policy = FakeNotificationPolicy()
    engine = _wired(Harness(), store, policy)
    held = await store.admit(
        _candidate("k1"), home=RecordHome.owners(), policy=policy, placement=OWNERS_SCORE
    )
    assert held.notification_id is not None
    assert held.kind is NotificationDispositionKind.HOLD

    assert not hasattr(engine, "reconsider_notifications")
    await engine.set_notification_preferences(
        NotificationPreferences(
            reaches=(ClassReach(notification_class=_CLASS, reach=NotificationReach.INTERRUPT),)
        )
    )
    (record,) = await engine.notifications()
    assert record.id == held.notification_id
    # Re-armed and never re-ruled: the ruling it was held under stands.
    assert (record.kind, record.ruled_at) == (NotificationDispositionKind.HOLD, AT)
    assert await engine.dismiss_notification(record.id) is True
    assert await engine.forget_notification(record.id) is True
    assert await engine.notifications() == ()


# --- the retention sweep counts this store too ------------------------------


async def test_the_sweep_reports_the_notifications_it_reclaimed() -> None:
    """ADR-0130 §7: the purge job ADR-0083 §7 already runs calls this store's purge.

    Another call behind the one operation ADR-0083 §11 permits, rather than a
    second sweeping mechanism — the instruction ADR-0119 §10 applied to the trace
    store.
    """
    now = AT
    store = FakeNotificationStore(now=lambda: now, retention=timedelta(seconds=1))
    policy = FakeNotificationPolicy()
    engine = _wired(Harness(), store, policy)
    ruling = await store.admit(
        _candidate("k1"), home=RecordHome.owners(), policy=policy, placement=OWNERS_SCORE
    )
    assert ruling.notification_id is not None
    await store.dismiss(ruling.notification_id)
    now = AT + timedelta(hours=1)

    report = await engine.purge_expired()

    assert report.notifications == 1
    assert await store.held() == []


async def test_an_unwired_sweep_reports_none_rather_than_zero() -> None:
    """ "Not wired" and "found nothing" are different facts about a run.

    The same reason ADR-0083 §7 spells a disabled job's interval ``None`` and
    never ``0``, and the reason :attr:`PurgeReport.traces` already does it: a
    value that conflates them is the one an operator cannot recover afterwards.
    """
    report = await _wired(Harness()).purge_expired()

    assert report.notifications is None


async def test_the_sweep_never_purges_an_actionable_record() -> None:
    """§7: a record's key suppresses duplicates for the whole time §8 says it does."""
    store = FakeNotificationStore(now=lambda: AT, retention=timedelta(seconds=1))
    policy = FakeNotificationPolicy()
    engine = _wired(Harness(), store, policy)
    await store.admit(
        _candidate("k1"), home=RecordHome.owners(), policy=policy, placement=OWNERS_SCORE
    )

    report = await engine.purge_expired()

    assert report.notifications == 0
    assert len(await store.held()) == 1
