"""The durable delivery outbox against ADR-0131 §3's clauses.

Two halves. The first binds :class:`~ai_assistant.memory.SqliteNotificationOutbox`
to the shared conformance suite, so the enqueue's four outcomes are held to the
same contract the canonical fake is. The second covers what only a *durable*
implementation can be held to: the byte bound, the cross-restart survival of
entries and of the delivery counter, and ADR-0131 §3b's two-store ordering, none of
which an in-memory fake has an honest answer for.
"""

from __future__ import annotations

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from notification_contract import A_STRANGERS_STAMPS, CLASS, candidate
from outbox_contract import NOW, NotificationOutboxContract

from ai_assistant.core.errors import NotificationOutboxError, NotificationStoreError
from ai_assistant.core.types import (
    ClassReach,
    HeldNotification,
    NotificationCandidate,
    NotificationEnqueue,
    NotificationPreferences,
    NotificationReach,
    Say,
    Score,
    Sureness,
    rule_score,
)
from ai_assistant.memory import SqliteNotificationOutbox
from ai_assistant.memory.notification_outbox import _run_to_completion
from ai_assistant.testing import OWNERS_SCORE, FakeNotificationPolicy, FakeNotificationStore

if TYPE_CHECKING:
    from pathlib import Path

    from ai_assistant.core.protocols import NotificationStore

#: A ceiling wide enough that no case here meets it by accident. The cases that
#: are *about* the ceiling set their own.
_ROOMY = 1024 * 1024


def _records() -> FakeNotificationStore:
    """A record store on the fixed clock every case here asserts against.

    **Not the wall clock, and that is a correctness property rather than a style.**
    ADR-0130 §5 admits a candidate only while it is still perishable, so a store left
    on the real clock rules a ``NOW + 2 hours`` expiry to ``DROP``/``EXPIRED`` from
    two hours after ``NOW`` onwards — a suite that passes when it is written and
    fails later against a wall clock nobody touched. Injecting the instant the cases
    are written against removes the fuse rather than resetting it.
    """
    return FakeNotificationStore(now=lambda: NOW)


class MovingClock:
    """A clock a case advances, so a lease can expire without anything waiting."""

    def __init__(self, at: datetime = NOW) -> None:
        """Start at ``at``."""
        self._at = at

    def __call__(self) -> datetime:
        """The current reading."""
        return self._at

    def advance(self, by: timedelta) -> datetime:
        """Move the clock forward and return the new reading."""
        self._at += by
        return self._at


def build(  # noqa: PLR0913 — one keyword per figure a case may vary, each defaulted
    path: Path | str,
    *,
    records: NotificationStore | None = None,
    now: object = None,
    lease: timedelta = timedelta(seconds=120),
    max_entries: int = 256,
    max_bytes: int = _ROOMY,
    candidate_ceiling: int = _ROOMY,
) -> SqliteNotificationOutbox:
    """One outbox, with everything a case is not about held constant."""
    return SqliteNotificationOutbox(
        path=path,
        records=records if records is not None else _records(),
        lease=lease,
        max_entries=max_entries,
        max_bytes=max_bytes,
        candidate_ceiling=candidate_ceiling,
        now=(lambda: NOW) if now is None else now,  # type: ignore[arg-type]
    )


async def interrupting(
    records: FakeNotificationStore, key: str = "k1"
) -> tuple[str, NotificationCandidate]:
    """Rule one candidate to ``INTERRUPT`` and return its record id and candidate.

    The only path to an ``INTERRUPT`` is ADR-0130 §5's conjunctive clause with all
    four conditions held — perishable, a class at ``interrupt``, no quiet window,
    and budget to spend — so the class has to be raised before the offer. Its
    rarity "is the decision rather than a side effect", which is why this is a
    helper rather than something a case can stumble into.
    """
    await records.set_preferences(
        NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),)
        )
    )
    subject = candidate(key=key, expires_at=NOW + timedelta(hours=2))
    ruled = await records.admit(
        subject, policy=FakeNotificationPolicy(), score=rule_score(OWNERS_SCORE)
    )
    assert ruled.notification_id is not None
    return ruled.notification_id, subject


class TestSqliteNotificationOutboxContract(NotificationOutboxContract):
    """The durable outbox against ADR-0131 §3b's shared suite."""

    @pytest.fixture
    def outbox(self, tmp_path: Path) -> SqliteNotificationOutbox:
        """An empty outbox on disk, on a clock nothing moves."""
        return build(tmp_path / "outbox.db")


class TestTheDurableTransitions:
    """The engine-side transitions ``core`` declares no Protocol for."""

    async def test_a_claim_leases_the_oldest_entry(self, tmp_path: Path) -> None:
        """§2a: selection, mint and lease are one step, in enqueue order."""
        outbox = build(tmp_path / "outbox.db")
        await outbox.offer(candidate(key="k1"))
        await outbox.offer(candidate(key="k2"))

        delivery = await outbox.claim()

        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_an_entry_holds_its_candidate_s_score_across_a_restart(
        self, tmp_path: Path
    ) -> None:
        """ADR-0417 §6: the candidate a claim hands back is the one offered, its score
        among it, its say and level derived from that, from a file this build made."""
        offered = candidate(key="k1", score=A_STRANGERS_STAMPS)
        first = build(tmp_path / "outbox.db")
        await first.offer(offered)
        first.close()

        again = build(tmp_path / "outbox.db")
        delivery = await again.claim()

        assert delivery is not None
        assert delivery.notification == offered
        assert delivery.notification.score == A_STRANGERS_STAMPS
        assert (delivery.notification.say, delivery.notification.level) == (
            Say.a_stranger(),
            Sureness.NONE,
        )

    async def test_a_delivery_identifier_has_both_halves(self, tmp_path: Path) -> None:
        """§4: a counter for uniqueness, 128 secure bits for unguessability.

        Both halves, because neither carries both obligations: a bare UUID is
        collision-*resistant* rather than unique, and a bare counter is a
        capability anyone can forge — "a device that has seen ``41`` can send
        ``acknowledging='42'`` and retire an entry leased to *another* device".
        """
        outbox = build(tmp_path / "outbox.db")
        await outbox.offer(candidate(key="k1"))

        delivery = await outbox.claim()

        assert delivery is not None
        counter, token = delivery.delivery_id.split(".")
        assert counter.isdigit()
        assert len(token) == 32
        assert int(token, 16) >= 0
        assert len(delivery.delivery_id.encode("utf-8")) <= 96

    async def test_the_delivery_counter_never_goes_backwards_across_a_restart(
        self, tmp_path: Path
    ) -> None:
        """§4: "The counter advances once per delivery and never goes backwards, a
        restart included."

        This is what makes uniqueness a *guarantee* rather than a probability, and
        it is the property a fresh in-memory counter would silently lose.
        """
        path = tmp_path / "outbox.db"
        outbox = build(path)
        await outbox.offer(candidate(key="k1"))
        first = await outbox.claim()
        assert first is not None
        outbox.close()

        reopened = build(path)
        await reopened.recover_leases()
        second = await reopened.claim()

        assert second is not None
        assert int(second.delivery_id.split(".")[0]) > int(first.delivery_id.split(".")[0])

    async def test_an_entry_survives_a_restart(self, tmp_path: Path) -> None:
        """§3: "A notification the hub has disposed and not yet delivered is never
        held only in memory."

        ADR-0124 §11 records that "a laptop hub sleeps", so a hub that notices
        something at 02:00, restarts at 03:00 and has forgotten it by morning has
        produced exactly the failure this leg exists to close.
        """
        path = tmp_path / "outbox.db"
        outbox = build(path)
        await outbox.offer(candidate(key="k1"))
        outbox.close()

        reopened = build(path)
        delivery = await reopened.claim()

        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_a_restart_voids_every_lease(self, tmp_path: Path) -> None:
        """§3: "no lease survives the process that granted it".

        "An entry still leased at startup is one whose holder is definitionally
        gone", and carrying leases across would mean a hub back in ten seconds
        waited out a full lease before anyone could have the entry.
        """
        path = tmp_path / "outbox.db"
        outbox = build(path)
        await outbox.offer(candidate(key="k1"))
        assert await outbox.claim() is not None
        outbox.close()

        reopened = build(path)
        await reopened.recover_leases()

        assert await reopened.claim() is not None

    async def test_the_enqueue_order_survives_a_restart(self, tmp_path: Path) -> None:
        """§3: without stable ordering state, "the oldest entry" has no meaning
        after a restart — which is what the byte cost's definition-not-a-list is
        partly about."""
        path = tmp_path / "outbox.db"
        outbox = build(path)
        await outbox.offer(candidate(key="k1"))
        await outbox.offer(candidate(key="k2"))
        outbox.close()

        reopened = build(path, max_entries=2)
        await reopened.offer(candidate(key="k3"))

        delivery = await reopened.claim()
        assert delivery is not None
        assert delivery.notification.candidate_key == "k2"

    async def test_a_lease_expiry_returns_the_entry(self, tmp_path: Path) -> None:
        """§3: at-least-once, made observable."""
        clock = MovingClock()
        outbox = build(tmp_path / "outbox.db", now=clock, lease=timedelta(seconds=120))
        await outbox.offer(candidate(key="k1"))
        first = await outbox.claim()
        assert first is not None

        clock.advance(timedelta(seconds=121))

        second = await outbox.claim()
        assert second is not None
        assert second.delivery_id != first.delivery_id

    async def test_a_superseded_acknowledgement_is_a_no_op(self, tmp_path: Path) -> None:
        """§3: only the entry's *current* outstanding delivery retires it."""
        clock = MovingClock()
        outbox = build(tmp_path / "outbox.db", now=clock, lease=timedelta(seconds=120))
        await outbox.offer(candidate(key="k1"))
        stale = await outbox.claim()
        assert stale is not None
        clock.advance(timedelta(seconds=121))
        current = await outbox.claim()
        assert current is not None

        await outbox.acknowledge(stale.delivery_id)

        assert await outbox.offer(candidate(key="k1")) is NotificationEnqueue.ALREADY_HELD
        await outbox.acknowledge(current.delivery_id)
        assert await outbox.offer(candidate(key="k1")) is NotificationEnqueue.ENQUEUED


class TestTheBounds:
    """ADR-0131 §3's two bounds, which only a durable outbox can be held to."""

    async def test_the_byte_bound_drops_until_both_bounds_hold(self, tmp_path: Path) -> None:
        """§3: "It drops until the bounds hold, not once, and the difference is not
        pedantry."

        One drop is enough for the count bound, where every entry costs exactly
        one, and not for the byte bound, where entries differ by orders of
        magnitude — the seventh round exhibited an outbox half a megabyte over
        after the single drop an earlier draft authorised.
        """
        outbox = build(tmp_path / "outbox.db", max_bytes=1200)
        for key in ("k1", "k2", "k3", "k4", "k5", "k6"):
            assert await outbox.offer(candidate(key=key)) is NotificationEnqueue.ENQUEUED

        seen = []
        while (delivery := await outbox.claim()) is not None:
            seen.append(delivery.notification.candidate_key)
            await outbox.acknowledge(delivery.delivery_id)

        assert "k6" in seen
        assert "k1" not in seen

    async def test_an_entry_over_the_byte_bound_alone_is_refused(self, tmp_path: Path) -> None:
        """§3: "An entry whose own byte cost exceeds ``hub_notification_outbox_bytes``
        is refused at the enqueue… It is never satisfied by evicting other entries."

        Which is what keeps the eviction rule from emptying the outbox for a single
        entry that could never fit.
        """
        outbox = build(tmp_path / "outbox.db", max_bytes=200)
        await outbox.offer(candidate(key="k1"))

        assert await outbox.offer(candidate(key="k2")) is NotificationEnqueue.TOO_LARGE

    async def test_the_delivery_ceiling_refuses_before_any_bound_is_consulted(
        self, tmp_path: Path
    ) -> None:
        """§4: a candidate over the contract limit less the delivery reserve
        "cannot be delivered… and it never reaches the outbox"."""
        outbox = build(tmp_path / "outbox.db", candidate_ceiling=10)

        assert await outbox.offer(candidate(key="k1")) is NotificationEnqueue.TOO_LARGE
        assert await outbox.claim() is None

    async def test_the_count_bound_prefers_an_unleased_victim(self, tmp_path: Path) -> None:
        """§3: "each drop taking the oldest entry that is not leased"."""
        outbox = build(tmp_path / "outbox.db", max_entries=2)
        await outbox.offer(candidate(key="k1"))
        await outbox.offer(candidate(key="k2"))
        leased = await outbox.claim()
        assert leased is not None
        assert leased.notification.candidate_key == "k1"

        await outbox.offer(candidate(key="k3"))

        await outbox.acknowledge(leased.delivery_id)
        remaining = await outbox.claim()
        assert remaining is not None
        assert remaining.notification.candidate_key == "k3"

    async def test_every_entry_leased_still_has_a_defined_victim(self, tmp_path: Path) -> None:
        """§3: the eviction rule is stated as a *total* function.

        "Drop the oldest undelivered entry" has no subject when every entry is
        leased, and an implementation reaching that state has two illegal moves
        available with nothing to choose between them. Breaking a lease forfeits
        the redelivery and not the notification, which is the cheapest thing
        available to break.
        """
        outbox = build(tmp_path / "outbox.db", max_entries=1)
        await outbox.offer(candidate(key="k1"))
        assert await outbox.claim() is not None

        assert await outbox.offer(candidate(key="k2")) is NotificationEnqueue.ENQUEUED

        delivery = await outbox.claim()
        assert delivery is not None
        assert delivery.notification.candidate_key == "k2"

    def test_a_bound_that_cannot_hold_is_refused_at_construction(self, tmp_path: Path) -> None:
        """§5a: none of the figures is nullable and none may be zero."""
        for kwargs in (
            {"lease": timedelta(0)},
            {"max_entries": 0},
            {"max_bytes": 0},
            {"candidate_ceiling": 0},
        ):
            with pytest.raises(ValueError, match="ADR-0131 §5a"):
                build(tmp_path / "outbox.db", **kwargs)


class TestTheTwoStoreOrdering:
    """ADR-0131 §3b: dismiss first, remove after, and reconcile both directions."""

    async def test_an_acknowledgement_dismisses_the_record(self, tmp_path: Path) -> None:
        """§3b: "**Every** way an entry leaves the outbox **dismisses** its ADR-0130
        record."

        Without it, a delivered and retired entry leaves an actionable record with
        no entry — indistinguishable from one that never reached the outbox — so
        the next startup would tell the owner again.
        """
        records = _records()
        record_id, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)
        await outbox.offer(subject)
        delivery = await outbox.claim()
        assert delivery is not None

        await outbox.acknowledge(delivery.delivery_id)

        held = await records.get(record_id)
        assert held is not None
        assert held.dismissed_at is not None

    async def test_reconciliation_offers_an_actionable_interrupt_with_no_entry(
        self, tmp_path: Path
    ) -> None:
        """§3b: the missing-entry direction — an incomplete handoff, repaired.

        ADR-0130 §3 makes recording the disposition and spending the budget one
        atomic act; ``offer`` is a second act with its own commit. Crash between
        them and the budget is spent, the record exists, no entry exists, and
        nothing brings the two back into agreement.
        """
        records = _records()
        await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)

        await outbox.reconcile()

        delivery = await outbox.claim()
        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_reconciliation_is_idempotent(self, tmp_path: Path) -> None:
        """§3b: "idempotent by §3's key rule, since every path keys on the
        candidate's own ``candidate_key``"."""
        records = _records()
        await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)

        await outbox.reconcile()
        await outbox.reconcile()

        first = await outbox.claim()
        assert first is not None
        await outbox.acknowledge(first.delivery_id)
        assert await outbox.claim() is None

    async def test_reconciliation_removes_a_departing_entry(self, tmp_path: Path) -> None:
        """§3b: the second direction, which a one-way sweep leaves accumulating."""
        clock = MovingClock()
        outbox = build(tmp_path / "outbox.db", now=clock)
        await outbox.offer(candidate(key="k1", expires_at=NOW + timedelta(minutes=5)))
        clock.advance(timedelta(minutes=6))

        await outbox.reconcile()

        assert await outbox.claim() is None

    async def test_a_withdrawal_removes_the_entry_carrying_a_record(self, tmp_path: Path) -> None:
        """§3a: "An entry the outbox still holds may be **withdrawn** by the act
        that disposes of it differently, and withdrawing it removes it as an
        eviction does."

        The delete right reaches the outbox: delete a record whose entry has not
        been written and nothing in §3 made that entry departing, so it would be
        delivered after the user deleted the thing it was about.
        """
        records = _records()
        record_id, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)
        await outbox.offer(subject)

        assert await outbox.withdraw(record_id) is True

        assert await outbox.claim() is None

    async def test_a_withdrawal_of_an_unheld_record_reports_nothing(self, tmp_path: Path) -> None:
        """§3a: a record with no entry is a no-op rather than a failure."""
        outbox = build(tmp_path / "outbox.db")

        assert await outbox.withdraw("no-such-record") is False


class TestTheSeamsFailures:
    """What this seam raises, and that it is always its own error."""

    async def test_a_lease_the_clock_cannot_add_is_honoured_not_refused(
        self, tmp_path: Path
    ) -> None:
        """ADR-0131 §5a bounds the lease below and not above, so this one is valid.

        ADR-0135 §2 judges a lease "by comparing the time elapsed since the lease was
        **taken** against ``hub_notification_lease``", so no expiry instant is ever
        materialized and there is nothing for the claim to be refused over. §1 leaves
        no other answer available: the span is neither shortened nor refused because
        something derived from it will not fit.
        """
        outbox = build(tmp_path / "outbox.db", lease=timedelta.max)
        await outbox.offer(candidate(key="k1"))

        delivery = await outbox.claim()

        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"
        # And it really is leased: no second poll may take it.
        assert await outbox.claim() is None

    def test_an_unopenable_database_is_the_seams_own_error(self, tmp_path: Path) -> None:
        """A backend fault is a ``NotificationOutboxError`` and never a raw
        ``sqlite3.Error`` leaking past the seam."""
        directory = tmp_path / "not-a-file"
        directory.mkdir()

        with pytest.raises(NotificationOutboxError):
            build(directory)

    def test_a_path_the_driver_refuses_outright_is_still_the_seams_own_error(self) -> None:
        """A path with an embedded NUL leaves ``sqlite3.connect`` as a ``ValueError``.

        Neither a ``sqlite3.Error`` nor an ``OSError``, so a constructor catching
        only those lets a bare builtin escape the ``NotificationOutboxError``
        boundary this constructor documents — and this one already raises
        ``ValueError`` for a bound it refuses, so an untranslated one from the path
        would read as that instead (#1933). No filesystem is touched: the driver
        refuses the argument before it opens anything.
        """
        with pytest.raises(NotificationOutboxError, match="failed to open"):
            build("outbox\x00.db")

    def test_a_naive_clock_reading_is_the_seams_own_error(self, tmp_path: Path) -> None:
        """ADR-0026 §4: the guard raises this seam's failure, not ``core``'s raw one."""
        outbox = build(tmp_path / "outbox.db", now=lambda: datetime(2026, 1, 1, 12, 0))  # noqa: DTZ001 — the naive reading under test

        with pytest.raises(NotificationOutboxError):
            outbox._now()

    def test_the_database_file_is_owner_only(self, tmp_path: Path) -> None:
        """ADR-0004 §4: an entry holds free text a producer wrote to be shown to a
        person, so the file carries the same mode every Tier 1 store does."""
        path = tmp_path / "outbox.db"
        build(path)

        assert path.stat().st_mode & 0o777 == 0o600


def test_the_default_clock_reads_utc(tmp_path: Path) -> None:
    """The shipped clock is tz-aware, so a hub is never accidentally naive."""
    outbox = SqliteNotificationOutbox(
        path=tmp_path / "outbox.db",
        records=_records(),
        lease=timedelta(seconds=120),
        max_entries=256,
        max_bytes=_ROOMY,
        candidate_ceiling=_ROOMY,
    )

    assert outbox._now().tzinfo is UTC


async def test_the_durable_wait_reports_its_timeout(tmp_path: Path) -> None:
    """The same contract the canonical fake is held to, from the durable side."""
    outbox = build(tmp_path / "outbox.db")

    assert await outbox.wait_for_arrival(timedelta(milliseconds=20)) is False


async def test_the_durable_wait_returns_early_on_an_offer(tmp_path: Path) -> None:
    """An enqueue wakes a parked poll rather than making it wait out its budget."""
    import asyncio  # noqa: PLC0415 — the scheduling is the subject

    outbox = build(tmp_path / "outbox.db")

    async def enqueue() -> None:
        await asyncio.sleep(0.01)
        await outbox.offer(candidate(key="k1"))

    woke, _ = await asyncio.gather(outbox.wait_for_arrival(timedelta(seconds=5)), enqueue())

    assert woke is True


async def test_the_durable_wait_stops_at_the_next_lease_expiry(tmp_path: Path) -> None:
    """§1: the hub answers "the moment it has one", and a lease expiry is such a moment.

    Parity with the canonical fake. A lease expiring makes an entry available and
    sets no arrival event, so a poll parked before it slept out its whole budget with
    the entry sitting there — the lease *plus* a budget, where §5a prices the lease
    alone as "how long a *dead* device withholds a notification from a live one".
    """
    # A short lease: the horizon is spent in *real* time while this clock is injected.
    clock = MovingClock()
    outbox = build(tmp_path / "outbox.db", now=clock, lease=timedelta(milliseconds=50))
    await outbox.offer(candidate(key="k1"))
    assert await outbox.claim() is not None
    # Clears the arrival event, which is the state a parked poll is really in.
    assert await outbox.claim() is None

    async def expire() -> None:
        await asyncio.sleep(0.01)
        clock.advance(timedelta(seconds=1))

    woke, _ = await asyncio.gather(outbox.wait_for_arrival(timedelta(seconds=5)), expire())

    assert woke is True


async def test_the_durable_wait_reports_no_expiry_it_cannot_honour(tmp_path: Path) -> None:
    """Parity: a hint the caller cannot act on is what spins its loop."""
    outbox = build(tmp_path / "outbox.db", lease=timedelta(milliseconds=20))
    await outbox.offer(candidate(key="k1"))
    assert await outbox.claim() is not None
    assert await outbox.claim() is None

    assert await outbox.wait_for_arrival(timedelta(milliseconds=80)) is False


class TestATerminalRefusalIsTerminalForTheRecord:
    """ADR-0131 §3b: a refusal that left the record actionable was the defect."""

    async def test_too_large_dismisses_the_record(self, tmp_path: Path) -> None:
        """§3b, the fifty-seventh round.

        "Returning ``TOO_LARGE`` and doing nothing else left the record actionable
        with no entry, which is exactly the state §3b's invariant reads as an
        incomplete handoff: every reconciliation would offer the same permanently-
        undeliverable candidate again, until it expired, while a polling device
        received nothing."
        """
        records = _records()
        record_id, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records, candidate_ceiling=10)

        assert await outbox.offer(subject) is NotificationEnqueue.TOO_LARGE

        held = await records.get(record_id)
        assert held is not None
        assert held.dismissed_at is not None

    async def test_a_dismissed_refusal_is_not_re_offered_by_reconciliation(
        self, tmp_path: Path
    ) -> None:
        """The property the dismissal buys: no reconciliation retries it.

        Read through the sweep rather than through the record, because "not
        actionable" is what reconciliation turns on and asserting the flag alone
        would not show that the loop is actually broken.
        """
        records = _records()
        _, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records, candidate_ceiling=10)
        await outbox.offer(subject)

        await outbox.reconcile()

        assert await outbox.claim() is None

    async def test_a_too_large_entry_over_the_byte_bound_dismisses_too(
        self, tmp_path: Path
    ) -> None:
        """The second ceiling takes the same answer, being the same outcome."""
        records = _records()
        record_id, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records, max_bytes=200)

        assert await outbox.offer(subject) is NotificationEnqueue.TOO_LARGE

        held = await records.get(record_id)
        assert held is not None
        assert held.dismissed_at is not None

    async def test_a_collision_leaves_the_held_entrys_record_alone(self, tmp_path: Path) -> None:
        """§3 meets §3b: "The held entry is not replaced."

        ADR-0130 §8 suppresses duplicates by key, so a differing candidate offered
        under a held key ordinarily shares the held entry's record — and dismissing
        that would make the held entry departing. §3b's invariant is not the one at
        risk there, because that record still *has* an entry.
        """
        records = _records()
        record_id, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)
        await outbox.offer(subject)

        differing = subject.model_copy(update={"confidence": 0.9})
        assert await outbox.offer(differing) is NotificationEnqueue.KEY_COLLISION

        held = await records.get(record_id)
        assert held is not None
        assert held.dismissed_at is None
        delivery = await outbox.claim()
        assert delivery is not None


class TestTheEnqueueIsOneTransition:
    """ADR-0131 §3: the key decision and the insert may not be two steps."""

    async def test_a_second_writer_under_one_key_is_refused_not_overwritten(
        self, tmp_path: Path
    ) -> None:
        """Two outboxes on one database may not both report ENQUEUED.

        The victims' dismissals reach the other store, so the deciding transaction
        has to end before the inserting one begins — and across processes another
        writer can commit under this key in the gap. Both callers would have been
        told ``ENQUEUED`` and one entry would have silently replaced the other,
        losing the custody §3 says transfers at that commit. The insert re-reads the
        key and falls through to the rule the fresh state implies.
        """
        path = tmp_path / "outbox.db"
        first = build(path)
        second = build(path)
        assert await first.offer(candidate(key="k1")) is NotificationEnqueue.ENQUEUED

        differing = candidate(key="k1", confidence=0.9)
        assert await second.offer(differing) is NotificationEnqueue.KEY_COLLISION

        delivery = await second.claim()
        assert delivery is not None
        assert delivery.notification.confidence == 0.5

    async def test_a_second_writer_offering_the_same_candidate_is_a_no_op(
        self, tmp_path: Path
    ) -> None:
        """The discriminating half: an identical candidate is still a retry."""
        path = tmp_path / "outbox.db"
        first = build(path)
        second = build(path)
        subject = candidate(key="k1")
        await first.offer(subject)

        assert await second.offer(subject) is NotificationEnqueue.ALREADY_HELD


async def test_an_arrival_before_the_wait_is_not_lost(tmp_path: Path) -> None:
    """The clear belongs to the claim that observed emptiness, not to the wait."""
    outbox = build(tmp_path / "outbox.db")
    assert await outbox.claim() is None
    await outbox.offer(candidate(key="k1"))

    assert await outbox.wait_for_arrival(timedelta(seconds=5)) is True


class TestARefusedOfferEvictsNothing:
    """ADR-0131 §3: an eviction an offer did not earn is not a serial outcome."""

    async def test_a_collision_leaves_the_bound_alone(self, tmp_path: Path) -> None:
        """A refused offer may not have spent another entry's slot.

        The eviction used to be finalised on the strength of a decision that could
        still change: another writer taking the key between the decision and the
        insert left the offer refused as a collision and an unrelated entry already
        dismissed and removed. No serial order of the two offers produces "A was
        refused *and* A's eviction happened", which is what §3's linearizability
        rule forbids. Reserving the key before touching a victim closes it.
        """
        path = tmp_path / "outbox.db"
        first = build(path, max_entries=2)
        second = build(path, max_entries=2)
        await first.offer(candidate(key="old"))
        await second.offer(candidate(key="k1"))

        # `k1` is held by the other instance, so this offer is refused — and the
        # bound it would have needed to satisfy must not have cost `old` its slot.
        assert await first.offer(candidate(key="k1", confidence=0.9)) is (
            NotificationEnqueue.KEY_COLLISION
        )

        delivered = []
        while (delivery := await first.claim()) is not None:
            delivered.append(delivery.notification.candidate_key)
            await first.acknowledge(delivery.delivery_id)
        assert "old" in delivered

    async def test_an_already_held_offer_evicts_nothing(self, tmp_path: Path) -> None:
        """The same for the duplicate arm: a retry spends nobody's slot."""
        outbox = build(tmp_path / "outbox.db", max_entries=2)
        await outbox.offer(candidate(key="old"))
        subject = candidate(key="k1")
        await outbox.offer(subject)

        assert await outbox.offer(subject) is NotificationEnqueue.ALREADY_HELD

        delivered = []
        while (delivery := await outbox.claim()) is not None:
            delivered.append(delivery.notification.candidate_key)
            await outbox.acknowledge(delivery.delivery_id)
        assert sorted(delivered) == ["k1", "old"]


class TestWithdrawalReportsItsDismissal:
    """The answer a dismissal surface needs, from the act that performs it."""

    async def test_a_withdrawal_reports_the_actionable_record_it_ended(
        self, tmp_path: Path
    ) -> None:
        """``True`` means "an actionable record was dismissed by this withdrawal"."""
        records = _records()
        record_id, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)
        await outbox.offer(subject)

        assert await outbox.withdraw(record_id) is True

    async def test_a_second_withdrawal_reports_nothing(self, tmp_path: Path) -> None:
        """The discriminating half: nothing left to end is ``False``."""
        records = _records()
        record_id, subject = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)
        await outbox.offer(subject)
        await outbox.withdraw(record_id)

        assert await outbox.withdraw(record_id) is False


class TestAFailureAfterTheInsertDoesNotUnsayCustody:
    """ADR-0131 §3: an errored offer means nothing was enqueued — so an offer that
    *did* enqueue may not error."""

    async def test_a_failing_eviction_dismissal_still_reports_enqueued(
        self, tmp_path: Path
    ) -> None:
        """§4's shape at the other end of an entry's life, applied to eviction.

        The entry is durably committed before the victims' records are dismissed, so
        raising there would tell a producer it still owned a candidate the outbox
        will deliver — and its retry would come back ``ALREADY_HELD``, contradicting
        the error it was just given. §4 rules the same case for the acknowledgement:
        "a failure of the entry's subsequent removal does **not** fail the call".
        """
        records = _RefusingStore()
        outbox = build(tmp_path / "outbox.db", records=records, max_entries=1)
        assert await outbox.offer(candidate(key="old")) is NotificationEnqueue.ENQUEUED
        records.refuse = True

        assert await outbox.offer(candidate(key="k1")) is NotificationEnqueue.ENQUEUED

        # And the entry the producer was told about is the one a poll finds.
        records.refuse = False
        delivery = await outbox.claim()
        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_a_deferred_eviction_is_finished_by_the_next_settle(self, tmp_path: Path) -> None:
        """The victim is left departing, so it reaches nobody and is cleared later."""
        records = _RefusingStore()
        outbox = build(tmp_path / "outbox.db", records=records, max_entries=1)
        await outbox.offer(candidate(key="old"))
        records.refuse = True
        await outbox.offer(candidate(key="k1"))
        records.refuse = False

        await outbox.reconcile()

        delivered = []
        while (delivery := await outbox.claim()) is not None:
            delivered.append(delivery.notification.candidate_key)
            await outbox.acknowledge(delivery.delivery_id)
        assert delivered == ["k1"]


class _RefusingStore(FakeNotificationStore):
    """The canonical store, with a ``dismiss`` a test can make fail on demand.

    A subclass rather than a wrapper, so it *is* the contract-correct fake in every
    respect but the one method under test — nothing is reimplemented and nothing is
    asserted past the type checker.
    """

    def __init__(self) -> None:
        """Start refusing nothing, on the fixed clock the cases assert against."""
        super().__init__(now=lambda: NOW)
        self.refuse = False

    async def dismiss(self, notification_id: str, *, score: Score | None = None) -> bool:
        """Refuse when armed, so a caller's post-commit path can be exercised."""
        if self.refuse:
            msg = "the notification store is unavailable"
            raise NotificationStoreError(msg)
        return await super().dismiss(notification_id, score=score)


class TestCleanupNeverTakesAReplacement:
    """ADR-0131 §3b: "entry absent implies record dismissed", across writers."""

    async def test_a_settle_does_not_delete_a_row_enqueued_under_the_same_key(
        self, tmp_path: Path
    ) -> None:
        """A departure finishes the row it decided against, and no other.

        The dismissal reaches the other store, so a departure yields between the
        read that marked a row and the delete that finishes it. Another writer can
        remove the old row and enqueue a fresh candidate under the same key in that
        window; an unqualified delete then takes the *new* row without its record
        having been dismissed — the invariant broken, and a notification lost until
        a restart. Sequences are drawn from a durable monotonic counter, so a
        replacement never shares one and the delete matches nothing.
        """
        clock = MovingClock()
        path = tmp_path / "outbox.db"
        first = build(path, now=clock)
        await first.offer(candidate(key="k1", expires_at=NOW + timedelta(minutes=5)))
        clock.advance(timedelta(minutes=6))

        # A second writer clears the expired row and enqueues a fresh candidate
        # under the same key, exactly as it would while the first was dismissing.
        second = build(path, now=clock)
        await second.reconcile()
        fresh = candidate(key="k1", noticed_at=clock(), expires_at=clock() + timedelta(hours=1))
        assert await second.offer(fresh) is NotificationEnqueue.ENQUEUED

        # The first instance now finishes the departure it decided on earlier.
        await first.reconcile()

        delivery = await second.claim()
        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_a_removal_names_the_row_its_sequence_identifies(self, tmp_path: Path) -> None:
        """The mechanism, asserted directly: a stale generation deletes nothing."""
        outbox = build(tmp_path / "outbox.db")
        await outbox.offer(candidate(key="k1"))

        await _run_to_completion(outbox._remove_sync, "k1", 9999)

        delivery = await outbox.claim()
        assert delivery is not None


async def _spin(iterations: int = 50) -> None:
    """Yield to the event loop repeatedly so a pending cancellation can unwind."""
    for _ in range(iterations):
        await asyncio.sleep(0)


async def test_repeated_cancellation_does_not_consume_the_executor() -> None:
    """Absorbing a cancellation costs one executor job, however many arrive (#697).

    Each absorbed cancellation hands the loop something to wait on. A copy that
    submits a fresh blocking ``done.wait`` per cancellation leaves every earlier
    one running, because nothing can interrupt a thread parked in ``Event.wait``
    before the worker sets it — so repeated cancellation of *one* blocked call
    occupies the whole default pool and starves unrelated thread work, which turns
    a single stalled store operation into a process that can run none.

    Pinned in this module rather than once for the family, because ADR-0060
    refuses this helper a shared home: each copy is a separate place the reuse can
    be lost, and a single pin on one copy is exactly how six later copies came to
    be written with the defect rather than without it (#697).

    The pool is deliberately small and the probe is the assertion: counting
    threads would measure the executor's growth policy, while the probe measures
    the property — that something else can still run. The cancellation is still
    re-raised at the end, because a "fix" that stopped absorbing it would bound
    the pool by abandoning ADR-0054's invariant instead.

    The bounded executor is installed as this loop's default because the helper
    submits to ``None``; pytest-asyncio gives each test its own loop, so the
    substitution dies with the test and only the pool needs shutting down.
    """
    workers = 4
    loop = asyncio.get_running_loop()
    executor = ThreadPoolExecutor(max_workers=workers)
    loop.set_default_executor(executor)
    release = threading.Event()
    entered = threading.Event()

    def blocked() -> str:
        entered.set()
        if not release.wait(timeout=5):  # pragma: no cover - only on a hang
            msg = "the blocked worker was never released"
            raise AssertionError(msg)
        return "done"

    call = asyncio.ensure_future(_run_to_completion(blocked))
    try:
        assert await asyncio.to_thread(entered.wait, 5), "worker never entered"
        for _ in range(workers * 3):
            call.cancel()
            await _spin()

        probe = loop.run_in_executor(executor, lambda: "probe")
        finished, _ = await asyncio.wait([probe], timeout=1)
        assert finished, "the absorbed cancellations consumed the whole executor"

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await call
    finally:
        # Released and settled *before* the pool is shut down, so a failing run
        # reports the assertion above rather than a "cannot schedule new futures
        # after shutdown" from the helper still submitting into a closing pool.
        release.set()
        await asyncio.gather(call, return_exceptions=True)
        executor.shutdown(wait=True)


class _DisposingStore(FakeNotificationStore):
    """The canonical store, with a ``held`` that disposes of a record on its way out.

    A subclass for :class:`_RefusingStore`'s reason — it *is* the contract-correct
    fake in every respect but the one method under test. What it buys is a snapshot
    that is stale **by construction**: the page it hands back still names the record,
    and the record is no longer actionable by the time the caller acts on it. That is
    the reconciliation race spelled as a fixture rather than raced for.
    """

    def __init__(self) -> None:
        """Start disposing of nothing, on the fixed clock the cases assert against."""
        super().__init__(now=lambda: NOW)
        #: The record to dismiss on the next read, disarmed by that read.
        self.dismiss_on_read: str | None = None

    async def held(self, *, limit: int = 50, offset: int = 0) -> list[HeldNotification]:
        """Answer the page, then dismiss the armed record behind the caller's back."""
        page = await super().held(limit=limit, offset=offset)
        if self.dismiss_on_read is not None:
            disposing, self.dismiss_on_read = self.dismiss_on_read, None
            await super().dismiss(disposing)
        return page


class TestAReconciliationNeverResurrectsADisposedRecord:
    """ADR-0131 §3a's ordering, kept across the snapshot the repair works from.

    §3b's reconciliation reads the records, releases the lock and offers what is
    missing. The owner can dismiss or delete one of those records in that gap: the
    withdrawal its disposal performs finds no entry to take, and an unconditional
    re-offer then inserts one *afterwards* — delivering a notification the owner had
    already removed, which is precisely what §3a's "withdraws the record's outbox
    entry **first**" exists to make impossible.
    """

    async def test_a_record_dismissed_since_the_snapshot_is_not_re_offered(
        self, tmp_path: Path
    ) -> None:
        """The repair re-resolves under the outbox's own lock, and finds nothing."""
        records = _DisposingStore()
        record_id, _ = await interrupting(records)
        outbox = build(tmp_path / "outbox.db", records=records)
        records.dismiss_on_read = record_id

        await outbox.reconcile()

        assert await outbox.claim() is None

    async def test_a_producers_offer_still_needs_no_record_behind_it(self, tmp_path: Path) -> None:
        """The discriminating half: only the *repair* declines a recordless offer.

        §3b's live handoff arrives holding a candidate whose disposition was just
        ruled, and its "nothing further is owed" covers a caller keeping records of
        its own — or none. Declining there would make the outbox unusable by anything
        but ADR-0130's store, so the rule is the repair's alone.
        """
        outbox = build(tmp_path / "outbox.db", records=_records())

        assert await outbox.offer(candidate(key="k1")) is NotificationEnqueue.ENQUEUED
        assert await outbox.claim() is not None


class TestRecoveringLeasesIsItsOwnStep:
    """ADR-0131 §3: "no lease survives the process that granted it" — that one.

    The voiding is :meth:`recover_leases`, not a first act of ``reconcile``. Hanging
    it off the repair made it happen once per outbox *object*, which is not once per
    restart, and the case below that two live instances cannot steal each other's
    leases is what that distinction buys.
    """

    async def test_a_reconciliation_leaves_every_lease_alone(self, tmp_path: Path) -> None:
        """`Engine.start` promises it is safe to call more than once.

        An unconditional void would take a lease from the device currently holding
        it and let another claim the same entry — one entry outstanding to two
        devices, which §3 forbids outright. The voiding argument is about the
        *previous* process: "an entry still leased at startup is one whose holder is
        definitionally gone" is true of an inherited lease and false of one this
        process granted a moment ago. So the repair touches no lease at all.
        """
        outbox = build(tmp_path / "outbox.db")
        await outbox.reconcile()
        await outbox.offer(candidate(key="k1"))
        held = await outbox.claim()
        assert held is not None

        await outbox.reconcile()

        assert await outbox.claim() is None
        # And the device that holds it can still retire it.
        await outbox.acknowledge(held.delivery_id)
        assert await outbox.offer(candidate(key="k1")) is NotificationEnqueue.ENQUEUED

    async def test_a_restart_still_voids_an_inherited_lease(self, tmp_path: Path) -> None:
        """The discriminating half: a new process does void what it inherited."""
        path = tmp_path / "outbox.db"
        first = build(path)
        await first.offer(candidate(key="k1"))
        assert await first.claim() is not None
        first.close()

        reopened = build(path)
        await reopened.recover_leases()

        assert await reopened.claim() is not None

    async def test_a_second_live_instance_cannot_take_the_firsts_lease(
        self, tmp_path: Path
    ) -> None:
        """The regression: recovery guarded per *object* is not guarded per restart.

        A second :class:`SqliteNotificationOutbox` over the same database in the same
        live process used to begin with its own un-voided flag, so its first
        ``reconcile()`` stripped the lease from the device the first instance was
        delivering to and let a second device claim the same entry — ADR-0131 §3's
        "one entry outstanding to two devices", reached by a longer route than the
        second ``start()`` the flag was added for. With the voiding moved to
        ``recover_leases()``, a repair from any instance takes no lease.
        """
        path = tmp_path / "outbox.db"
        first = build(path)
        await first.offer(candidate(key="k1"))
        held = await first.claim()
        assert held is not None

        second = build(path)
        await second.reconcile()

        assert await second.claim() is None
        assert await first.claim() is None

    async def test_the_rest_of_the_reconciliation_stays_repeatable(self, tmp_path: Path) -> None:
        """Nothing in the repair is once-only; departing entries are swept every time."""
        clock = MovingClock()
        outbox = build(tmp_path / "outbox.db", now=clock)
        await outbox.reconcile()
        await outbox.offer(candidate(key="k1", expires_at=NOW + timedelta(minutes=5)))
        clock.advance(timedelta(minutes=6))

        await outbox.reconcile()

        assert await outbox.claim() is None
