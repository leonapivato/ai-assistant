"""Canonical fakes for the three notification Protocols (ADR-0130 §9).

The shared test doubles for :class:`~ai_assistant.core.protocols.NotificationPolicy`,
:class:`~ai_assistant.core.protocols.NotificationWriter` and
:class:`~ai_assistant.core.protocols.NotificationStore`, so a subsystem that
depends on proactive contact can test against a real, contract-correct trio
*without importing another subsystem's internals* (CLAUDE.md golden rule 1).

**The policy fake is not a stub, and it cannot be.** ADR-0130 §4 makes the
disposition mechanical and §5 states it as five conditions in a fixed order, so
"a fake that returns whatever the test wants" would be a fake of a *model* —
which is exactly what §11 forbids the real thing from being. There is nothing
here for a stub to stand in for: the ruling is a pure function of the candidate,
the standing preferences, the store's four facts and the instant, and
:class:`FakeNotificationPolicy` is that function.

**The store's critical sections really suspend.** Every ruling operation yields
to the event loop inside its exclusion, before reading the state it is about to
change. Without that, a fake backed by a dict would satisfy §3's atomicity
clause by accident — nothing in it ever awaits, so nothing can interleave — and
the shared suite's concurrency cases would be vacuous against exactly the
implementation they most need to hold for.

**The store defaults to ADR-0130's own figures**, not to whatever was convenient:
a cap of 100 actionable records and a retention of seven days. A fake looser than
the contract would certify consumers a real store rejects.

**Each record carries its score** (ADR-0417 §6): its candidate's, taken together with the
score its admission's rule gives, and a score no write may carry is a ``ValueError`` before
the atomic act, as the durable store refuses it (ADR-0386 §6:2, ADR-0417 §10:1). A
reconsideration, a dismissal and a re-arming narrow a record's privacy alone, adding no
speaker (``narrowed_to``, ruling A8), so its say, level and home never change after its
admission. Its home, placement, say and level are derived from it (§9:2).
:class:`FakeNotificationWriter` supplies the rule's score a producer's notification
takes: the hub's stamp, the owner's domain's people its viewers (ADR-0383 §4:3,
:func:`~ai_assistant.core.types.rule_score`).

**Bound to a sight** (ADR-0383 §7), :class:`FakeNotificationStore` is a copy sharing its
records, settings, spend ledger and lock by reference, with the sight set: withholding, a
record is held where its sight sees its home, and every read, every write naming a record
and the duplicate lookup and cap count an admission is ruled against read the held records
alone, as the durable store does; counting, it answers as unbound and logs the homes of
the records each read gave back.
"""

from __future__ import annotations

import asyncio
import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from itertools import count
from secrets import token_hex
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import NotificationOutboxError, NotificationStoreError
from ai_assistant.core.types import (
    DROP_CONDITIONS,
    INTERRUPT_CONDITIONS,
    MINUTES_IN_A_DAY,
    TIME_RESOLVED_CONDITIONS,
    HeldNotification,
    NotificationCondition,
    NotificationDelivery,
    NotificationDisposition,
    NotificationDispositionKind,
    NotificationEnqueue,
    NotificationPreferences,
    NotificationReach,
    RecordHome,
    Score,
    SightMode,
    checked_stamps,
    derived_home,
    describe_untrusted,
    home_score,
    minute_of_day,
    narrowed_to,
    privacy_of,
    rule_score,
    scores_together,
)
from ai_assistant.testing._home_count import count_homes

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import NotificationPolicy, NotificationStore
    from ai_assistant.core.types import NotificationCandidate, Sight

#: One past the largest value a paging argument accepts — the signed 64-bit
#: ceiling a SQLite bind parameter tops out at (ADR-0073 §2). Duplicated rather
#: than shared, because ``ai_assistant.testing`` may not import a subsystem
#: (golden rule 1).
_PAGE_BOUND = 2**63

#: The most actionable records the store holds (ADR-0130 §7). Strictly positive
#: with no "unlimited" spelling: a cap of zero is at capacity before its first
#: admission.
_DEFAULT_CAP = 100

#: How long a record is kept after it ceases to be actionable (ADR-0130 §7).
#: **Finite**, and deliberately shorter than the deferral queue's thirty days: a
#: question keeps its value until it is answered, a notification about a thing
#: that already happened does not.
_DEFAULT_RETENTION = timedelta(days=7)

#: The bounded default every enumeration here uses (ADR-0073 §2, §8).
_DEFAULT_PAGE_LIMIT = 50

#: How many records :class:`FakeNotificationOutbox` reads per page when it walks the
#: whole store. The durable outbox's own figure, so the two implementations page the
#: same way — what matters is that both *page* rather than asking for one wide page
#: and treating its size as a total.
_RECORD_PAGE = 200


#: The store's code in ADR-0383 §11:1's count event, as the durable store writes it.
_STORE_CODE = "notifications"


def _utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class _Standing:
    """What every binding of one fake reads and writes by reference, beside its records.

    The settings in force, and the instants each ``INTERRUPT`` was recorded at.
    """

    preferences: NotificationPreferences = field(default_factory=NotificationPreferences)
    spent: list[datetime] = field(default_factory=list)


def _checked_rule_score(score: object) -> Score | None:
    """A changing write's score: ``None``, or one :func:`checked_stamps` admits."""
    return None if score is None else checked_stamps(score)


def _narrowed(held: Score, score: Score | None) -> Score:
    """A changed record's score: the one it had, narrowed to ``score``'s privacy (A8).

    As the durable store narrows: a stamp under each speaker it already holds
    (``narrowed_to``), adding no speaker, so its home stays; a narrowing that leaves its
    privacy as it was leaves its score as it is.
    """
    if score is None:
        return held
    narrowed = narrowed_to(held, privacy_of(score))
    return held if privacy_of(narrowed) == privacy_of(held) else narrowed


def _check_page_bound(name: str, value: object, *, floor: int = 0) -> None:
    """Refuse a paging argument that is not an exact ``int`` in ``[floor, 2**63)``.

    **The type is part of the range**: without it this fake would slice a list on
    ``limit=1.5`` where a real store raises out of its driver, and two stores
    disagreeing about a bad argument is the failure ADR-0073 §2 exists to stop.
    ``bool`` is refused with the rest, being an ``int`` subclass that is not a
    page size.

    Args:
        name: The argument's name, for the message.
        value: What the caller supplied.
        floor: The smallest admissible value.

    Raises:
        ValueError: If ``value`` is not an ``int``, is below ``floor``, or is
            beyond the signed 64-bit range.
    """
    if type(value) is not int or not floor <= value < _PAGE_BOUND:
        msg = f"{name} must be an int in [{floor}, 2**63), got {describe_untrusted(value)}"
        raise ValueError(msg)


class FakeNotificationPolicy:
    """The deterministic ruling of ADR-0130 §5, as a canonical fake.

    **No model is consulted and none may be** (§11). Every answer is a function
    of the arguments and of this object's one construction-time property, the
    timezone quiet windows are read in — so the same inputs return the same
    disposition however often it is asked, which is §4's obligation rather than a
    coincidence of the implementation.

    The order below is normative and is the order §5 states:

    1. the four conditions of
       :data:`~ai_assistant.core.types.DROP_CONDITIONS`, each yielding ``DROP``
       naming itself;
    2. then the four of
       :data:`~ai_assistant.core.types.INTERRUPT_CONDITIONS`, all of which must
       hold for ``INTERRUPT``, and the first failing one of which a ``HOLD``
       names while carrying the whole failed set.

    **Sensitivity is not a condition here** (§5): a ``DataTier.SECRET``
    candidate is refused by
    :class:`~ai_assistant.core.types.NotificationCandidate`'s own validator and
    never reaches a ruling.
    """

    def __init__(self, *, timezone: str | ZoneInfo = "UTC") -> None:
        """Build the policy over the zone its quiet windows are read in.

        Args:
            timezone: The IANA zone quiet windows are read in, or a
                :class:`zoneinfo.ZoneInfo`: the zone of the person the ruling is
                for, or ``Settings.timezone`` where theirs is empty (ADR-0130 §6,
                as ADR-0338 §3:6 supersedes §6:4). **The only configuration a
                ruling reads**, and a construction-time property rather than an
                argument because a caller free to vary it per call could move the
                user's night: a ruling in another zone is handed another instance.
        """
        self._zone = ZoneInfo(timezone) if isinstance(timezone, str) else timezone

    async def rule(  # noqa: PLR0913 — §4's determinism needs every input the ruling reads to be an argument
        self,
        candidate: NotificationCandidate,
        *,
        notification_id: str,
        preferences: NotificationPreferences,
        now: datetime,
        duplicate: bool,
        at_cap: bool,
        budget_spent: int,
        budget_frees_at: datetime | None,
    ) -> NotificationDisposition:
        """Rule on one candidate; see the Protocol for the whole contract.

        Args:
            candidate: The proposal to rule on.
            notification_id: The record this ruling would produce or update.
            preferences: The standing settings in force.
            now: The ruling instant, tz-aware.
            duplicate: Whether a record still **speaking for** this key
                carries it (§8 as ADR-0215 §2 replaces it).
            at_cap: Whether the store is at its cap of actionable records (§7).
            budget_spent: ``INTERRUPT`` rulings inside the budget window (§6).
            budget_frees_at: When that window next frees a unit, or ``None``.

        Returns:
            The ruling, naming the condition that decided it.
        """
        reach = preferences.reach_for(candidate.notification_class)
        dropped = {
            NotificationCondition.EXPIRED: (
                candidate.expires_at is not None and not candidate.is_perishable_at(now)
            ),
            NotificationCondition.REACH_OFF: reach is NotificationReach.OFF,
            NotificationCondition.DUPLICATE: duplicate,
            NotificationCondition.AT_CAP: at_cap,
        }
        for condition in DROP_CONDITIONS:
            if dropped[condition]:
                return NotificationDisposition(
                    kind=NotificationDispositionKind.DROP,
                    notification_id=notification_id,
                    notification_class=candidate.notification_class,
                    ruled_at=now,
                    reason=condition,
                )

        quiet, quiet_until = self._quiet(now, preferences)
        held = {
            NotificationCondition.PERISHABLE: candidate.is_perishable_at(now),
            NotificationCondition.REACH_INTERRUPT: reach is NotificationReach.INTERRUPT,
            NotificationCondition.QUIET_WINDOW: not quiet,
            NotificationCondition.BUDGET: budget_spent < preferences.interruption_budget,
        }
        failed = tuple(condition for condition in INTERRUPT_CONDITIONS if not held[condition])
        if not failed:
            return NotificationDisposition(
                kind=NotificationDispositionKind.INTERRUPT,
                notification_id=notification_id,
                notification_class=candidate.notification_class,
                ruled_at=now,
                reason=NotificationCondition.PERISHABLE,
            )
        return NotificationDisposition(
            kind=NotificationDispositionKind.HOLD,
            notification_id=notification_id,
            notification_class=candidate.notification_class,
            ruled_at=now,
            reason=failed[0],
            failed=failed,
            reconsider_at=_next_due(
                failed, quiet_until=quiet_until, budget_frees_at=budget_frees_at
            ),
        )

    def _quiet(
        self, now: datetime, preferences: NotificationPreferences
    ) -> tuple[bool, datetime | None]:
        """Whether quiet covers ``now``, and when the covering stretch ends.

        **Answered in minute-of-day space rather than by chasing instants**, and
        that is what makes both hard cases right. A stretch of adjacent windows
        reads as one — a candidate is not released at a seam — however many
        windows it is made of, where a bounded chase silently shortened the answer
        past its cap. And a set of windows covering **every** minute of the day is
        recognised as such: quiet then never ends, so no instant resolves the
        condition and ``None`` is the honest answer, which §5 spells as a ``HOLD``
        with no ``reconsider_at``. Returning a bounded future instant there would
        promise a re-ruling that can only re-hold, on every tick, for the life of
        the record.

        The day is a cycle of ``MINUTES_IN_A_DAY`` minutes, so walking it once
        settles both: the first uncovered minute at or after the current one is
        the answer, and its absence *is* the all-day case.

        Args:
            now: The ruling instant, tz-aware.
            preferences: The settings holding the windows.

        Returns:
            Whether ``now`` is quiet, and the instant the quiet ends — ``None``
            both when nothing covers ``now`` and when nothing ever will not.
        """
        local = now.astimezone(self._zone)
        here = minute_of_day(local.time().replace(tzinfo=None))
        if not preferences.is_quiet_at(here):
            return False, None
        for step in range(1, MINUTES_IN_A_DAY):
            minute = (here + step) % MINUTES_IN_A_DAY
            if not preferences.is_quiet_at(minute):
                return True, self._instant_of(now, time(minute // 60, minute % 60))
        return True, None  # every minute of the day is quiet; time resolves nothing

    def _instant_of(self, now: datetime, end: time) -> datetime:
        """The first instant **strictly after** ``now`` at which the clock reads ``end``.

        Stated over instants rather than over dates, because a wall-clock time is
        not a function of the day it falls on and both transitions prove it.

        **The autumn fall-back repeats an hour, and the earlier reading is
        already spent.** At 01:35 EST on 2026-11-01 — the *second* 01:35 — the
        ``fold=0`` reading of 01:45 is 05:45Z, fifty minutes in the past. Handing
        that back as a due instant made the record immediately due, so a
        reconsideration re-ruled it, recomputed the same past instant, and the
        maintenance drain ran forever. Filtering to instants after ``now`` picks
        06:45Z, the second 01:45, which is what the user's clock will actually
        read next.

        **Where both readings are still ahead, the earlier wins**, which is
        ADR-0093 §7b's ``fold=0`` rule reached by taking the minimum rather than
        by naming a fold.

        **The spring transition skips a local time entirely**, and then neither
        reading round-trips; the instant the clock next passes it is the
        transition itself (:meth:`_transition_between`). §5 asks for "the earliest
        instant at which every condition that failed could next hold", so that is
        the one to name.

        **Coverage stays a wall-clock question and is deliberately not
        fold-aware.** A user who sets quiet from 01:30 to 01:45 is speaking about
        what their clock reads, and on the night the hour repeats it reads that
        twice; quieting both is the reading that matches what they asked for.

        Args:
            now: The ruling instant, tz-aware.
            end: The local time-of-day to reach, naive.

        Returns:
            The first instant after ``now`` whose local time-of-day is ``end``,
            in UTC.
        """
        here = now.astimezone(self._zone).date()
        reachable: list[datetime] = []
        for offset in (-1, 0, 1):
            nominal = datetime.combine(here + timedelta(days=offset), end, tzinfo=self._zone)
            existing = [
                moment
                for fold in (0, 1)
                if (moment := nominal.replace(fold=fold).astimezone(UTC))
                .astimezone(self._zone)
                .time()
                == end
            ]
            reachable.extend(
                existing
                or [
                    self._transition_between(
                        nominal.replace(fold=1).astimezone(UTC), nominal.astimezone(UTC)
                    )
                ]
            )
        return min(moment for moment in reachable if moment > now)

    def _transition_between(self, before: datetime, after: datetime) -> datetime:
        """The instant the offset changes, somewhere in ``(before, after]``.

        Found by bisection rather than read off the zone, ``zoneinfo`` publishing
        no transition table. The bracket is the two ``fold`` readings of a local
        time inside the gap, which straddle the transition by construction: the
        earlier reading still carries the old offset and the later one already
        carries the new.

        **It bisects to the microsecond — datetime's own resolution — and that is
        not fastidiousness.** ADR-0130 §5 asks for "the earliest instant at which
        every condition that failed could next hold", and stopping a second short
        answers with an instant up to a second *after* the transition. That is a
        floor, not a hint: §5 makes ``reconsider_at`` the instant before which a
        record may not be reconsidered, so a fraction of a second late means a
        drain ticking exactly at the transition finds the record not yet due and
        leaves it a whole ``notification_reconsider_interval``.

        **The error hides at exactly one endpoint**, which is why this fake looked
        right for a whole release. A one-hour bracket's first midpoint *is* the
        transition when the window ends at the half hour, so 02:30 exits exact
        before a second-wide floor can bite; every other endpoint converges from
        one side and stops short. For ``America/New_York`` on 2026-03-08 a window
        ending at 02:01 answered ``07:00:00.234375Z`` where the transition is
        ``07:00:00Z``, and 56 of the gap's 60 minute-endpoints were late (#955).
        The shared suite now pins all sixty, so this cannot drift back.

        Microsecond bisection costs about twenty more halvings of a one-hour
        bracket, once per held record behind a window ending inside a gap.

        Args:
            before: An instant at the old offset.
            after: An instant at the new one.

        Returns:
            The first instant carrying the new offset, in UTC.
        """
        old = before.astimezone(self._zone).utcoffset()
        while after - before > timedelta(microseconds=1):
            middle = before + (after - before) / 2
            if middle.astimezone(self._zone).utcoffset() == old:
                before = middle
            else:
                after = middle
        return after


def _next_due(
    failed: Iterable[NotificationCondition],
    *,
    quiet_until: datetime | None,
    budget_frees_at: datetime | None,
) -> datetime | None:
    """The earliest instant at which **every** failing condition could next hold.

    ``None`` where any failing condition is not one time alone resolves — the
    reach level and an absent expiry are each such a condition — and ``None``
    again where a nominally time-resolvable condition has no instant to offer,
    which a budget of zero and an all-day quiet each are (ADR-0130 §5).

    Args:
        failed: The conditions that failed at the ruling.
        quiet_until: When the covering quiet stretch ends, if one covers.
        budget_frees_at: When the budget window next frees a unit, if it will.

    Returns:
        The due instant, or ``None``.
    """
    conditions = set(failed)
    if not conditions <= TIME_RESOLVED_CONDITIONS:
        return None
    instants: list[datetime] = []
    if NotificationCondition.QUIET_WINDOW in conditions:
        if quiet_until is None:
            return None  # quiet covers every minute of the day, so time never lifts it
        instants.append(quiet_until)
    if NotificationCondition.BUDGET in conditions:
        if budget_frees_at is None:
            return None
        instants.append(budget_frees_at)
    return max(instants) if instants else None


class FakeNotificationStore:
    """A dict-backed :class:`~ai_assistant.core.protocols.NotificationStore`.

    One dict of records, one held preferences value, an injected clock and an
    injected id source. It honours the whole contract, including the parts a
    dict gets for free only if they are written down: the atomicity of a ruling,
    the cap counting the actionable set, the duplicate rule reading that same
    set, the retention anchored on cessation rather than on admission, and §6's
    two setting-change sweeps.
    """

    def __init__(
        self,
        *,
        now: Callable[[], datetime] = _utcnow,
        retention: timedelta | None = _DEFAULT_RETENTION,
        cap: int = _DEFAULT_CAP,
        new_id: Callable[[], str] | None = None,
        sight_mode: SightMode = SightMode.COUNT,
    ) -> None:
        """Build the store over its injected seams, refusing unusable tuning.

        Args:
            now: The clock, wrapped by
                :func:`~ai_assistant.core.clock.checked_clock` exactly as a real
                store wraps it.
            retention: How long a record is kept after it ceases to be
                actionable, stamped onto each record at admission. ``None``
                means never purged.
            cap: The most actionable records this store holds.
            new_id: The record-id source; a counter by default, this being an
                identity rather than a capability.
            sight_mode: Whether a fake bound to a sight withholds or only counts
                (ADR-0383 §7:10), fixed here as the durable store fixes it.

        Raises:
            ValueError: If ``cap`` is not an exact ``int`` in ``(0, 2**63)``, or
                ``retention`` is a duration that is not strictly positive.
        """
        if type(cap) is not int or not 0 < cap < _PAGE_BOUND:
            msg = (
                f"cap must be an int in (0, 2**63), got {describe_untrusted(cap)}: a cap of "
                f"0 is at capacity before its first admission (ADR-0130 §7)"
            )
            raise ValueError(msg)
        if retention is not None and (
            not isinstance(retention, timedelta) or retention <= timedelta(0)
        ):
            msg = (
                f"retention must be a strictly positive duration or None, got "
                f"{describe_untrusted(retention)}"
            )
            raise ValueError(msg)
        self._clock: Clock = checked_clock(now, owner="FakeNotificationStore")
        self._retention = retention
        self._cap = cap
        self._counter = count(1)
        self._new_id = new_id or (lambda: f"ntf-{next(self._counter)}")
        self._records: dict[str, HeldNotification] = {}
        #: The settings, and when each ``INTERRUPT`` disposition was **recorded**
        #: (ADR-0130 §5), kept apart from the records themselves so that destroying a
        #: notification does not refund the unit it spent. See :meth:`_budget`.
        self._standing = _Standing()
        self._lock = asyncio.Lock()
        self._sight_mode = sight_mode
        self._sight: Sight | None = None

    @property
    def _preferences(self) -> NotificationPreferences:
        return self._standing.preferences

    @property
    def _spent(self) -> list[datetime]:
        return self._standing.spent

    # --- a sight (ADR-0383 §7, §8, §11) ----------------------------------------

    def bound(self, sight: Sight) -> FakeNotificationStore:
        """This fake, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing its records, settings, spend ledger, id source and lock by
        reference, with the sight set: the meet of the one it was already bound to,
        where it was (§6:6).

        The mode it answers in is :meth:`~ai_assistant.core.types.Sight.answered_in`'s:
        withholding for the owner's sight whatever mode this store was built in, with no
        count event (ADR-0385 §3:5), and the mode it was built in for every other.

        Raises:
            ValueError: If this fake is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        view._sight_mode = view._sight.answered_in(self._sight_mode)
        return view

    def _holds(self, record: HeldNotification) -> bool:
        """Whether this fake, as bound, holds ``record`` (ADR-0383 §7:2, §7:3)."""
        if self._sight is None or self._sight_mode is SightMode.COUNT:
            return True
        return self._sight.sees(record.home)

    def _held_records(self) -> list[HeldNotification]:
        """The records this fake, as bound, holds, in insertion order."""
        return [record for record in self._records.values() if self._holds(record)]

    def _held_one(self, notification_id: str) -> HeldNotification | None:
        """The record ``notification_id`` names, where this fake, as bound, holds it."""
        record = self._records.get(notification_id)
        return record if record is not None and self._holds(record) else None

    def _counted(self, member: str, records: Iterable[HeldNotification]) -> None:
        """Write §11:1's count of one read, where this fake is bound and only counts."""
        if self._sight is not None and self._sight_mode is SightMode.COUNT:
            count_homes(
                self._sight,
                store=_STORE_CODE,
                member=member,
                homes=(record.home for record in records),
            )

    @property
    def cap(self) -> int:
        """The most actionable records this store holds (ADR-0130 §7)."""
        return self._cap

    def _now(self) -> datetime:
        """The guarded clock's reading, as this store's own error (ADR-0026 §4).

        The guard's own text is carried through rather than replaced, as
        :meth:`~ai_assistant.memory.notification_store.SqliteNotificationStore._now`
        carries it: the ``owner`` label
        :func:`~ai_assistant.core.clock.checked_clock` was given is not inferable
        from anything `core` holds, so a constant message here would spend it and
        discard it — and this being a canonical double (ADR-0026 §7), a consumer
        asserting on the diagnostic would be certified against a message the real
        store never produces.

        Returns:
            The reading, aware and UTC.

        Raises:
            NotificationStoreError: If the clock's reading is unusable.
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise NotificationStoreError(str(exc)) from exc

    async def admit(
        self,
        candidate: NotificationCandidate,
        *,
        score: Score,
        policy: NotificationPolicy,
    ) -> NotificationDisposition:
        """Rule on an offered candidate and record the ruling atomically (§3).

        Args:
            candidate: What was noticed; its score is among the record's.
            score: The score the writer's rule gives, taken together with the
                candidate's (ADR-0417 §4:5, §6).
            policy: The ruling, asked inside the critical section.

        Returns:
            The disposition, carrying no ``notification_id`` where it is a
            ``DROP`` — §8 wrote no record for one.

        Raises:
            TypeError: If ``score`` or the candidate's is no score.
            ValueError: If the record's score is one
                :func:`~ai_assistant.core.types.checked_stamps` refuses, or, bound to a
                sight and withholding, derives a home that sight does not see (ADR-0388
                §6:2), before the critical section: nothing is ruled or written (ADR-0386
                §6:2). Counting, it answers as unbound (ADR-0388 §1, ruling A9).
        """
        # ADR-0417 §6, §10:1: the candidate's score with the rule's, judged whole first.
        record_score = checked_stamps(
            scores_together(checked_stamps(candidate.score), checked_stamps(score))
        )
        # ADR-0388 §6:2: withholding, made only where this store's sight sees the home the
        # record lands in, the one its score derives (ADR-0417 §9); counting, it answers
        # as unbound (§1, ruling A9).
        if (
            self._sight is not None
            and self._sight_mode is SightMode.WITHHOLD
            and not self._sight.sees(derived_home(record_score))
        ):
            msg = (
                "an admission whose record lands in a home the store's sight does not see "
                "is not made (ADR-0388 §6:2)"
            )
            raise ValueError(msg)
        async with self._lock:
            await asyncio.sleep(0)  # the suspension a real store's I/O has anyway
            now = self._now()
            record_id = self._fresh_id()
            spent, frees_at = self._budget(now)
            ruling = await policy.rule(
                candidate,
                notification_id=record_id,
                preferences=self._preferences,
                now=now,
                duplicate=self._is_duplicate(candidate.candidate_key, now),
                at_cap=len(self._actionable(now)) >= self._cap,
                budget_spent=spent,
                budget_frees_at=frees_at,
            )
            if ruling.kind is NotificationDispositionKind.DROP:
                return ruling.model_copy(update={"notification_id": None})
            # Built before anything is committed: a record the type refuses must
            # leave no spent unit behind it (ADR-0130 §5).
            record = HeldNotification(
                id=record_id,
                score=record_score,
                candidate=candidate,
                kind=ruling.kind,
                reason=ruling.reason,
                failed=ruling.failed,
                ruled_at=now,
                reconsider_at=ruling.reconsider_at,
                admitted_at=now,
                retention=self._retention,
            )
            self._record_spend(ruling)
            self._records[record_id] = record
            return ruling

    async def reconsider(
        self,
        notification_id: str,
        *,
        policy: NotificationPolicy,
        score: Score | None = None,
    ) -> NotificationDisposition | None:
        """Re-rule one due record in place, atomically (§5).

        Args:
            notification_id: The record to re-rule.
            policy: The ruling, asked inside the critical section.
            score: The score the re-ruling's rule gives, whose privacy the record is
                narrowed to (ruling A8), or ``None`` for one narrowing nothing.

        Returns:
            The fresh disposition, or ``None`` where nothing was due under that
            id.

        Raises:
            TypeError: If ``score`` is neither a score nor ``None``.
            ValueError: If ``score`` is one
                :func:`~ai_assistant.core.types.checked_stamps` refuses.
        """
        written = _checked_rule_score(score)
        async with self._lock:
            await asyncio.sleep(0)
            now = self._now()
            record = self._held_one(notification_id)
            if record is None or not record.is_due_at(now):
                return None
            spent, frees_at = self._budget(now)
            ruling = await policy.rule(
                record.candidate,
                notification_id=record.id,
                preferences=self._preferences,
                now=now,
                # A reconsideration is not an offer: it never matches itself
                # (§5), and the record already holds its slot under the cap.
                duplicate=False,
                at_cap=False,
                budget_spent=spent,
                budget_frees_at=frees_at,
            )
            ruled = HeldNotification(
                id=record.id,
                score=_narrowed(record.score, written),
                candidate=record.candidate,
                kind=ruling.kind,
                reason=ruling.reason,
                failed=ruling.failed,
                ruled_at=now,
                reconsider_at=ruling.reconsider_at,
                admitted_at=record.admitted_at,
                retention=record.retention,
                dismissed_at=record.dismissed_at,
                dropped_at=now if ruling.kind is NotificationDispositionKind.DROP else None,
            )
            self._record_spend(ruling)
            self._records[record.id] = ruled
            return ruling

    async def due(
        self, *, limit: int = _DEFAULT_PAGE_LIMIT, offset: int = 0
    ) -> list[HeldNotification]:
        """The records whose ``reconsider_at`` has arrived, oldest due first.

        Args:
            limit: How many to return.
            offset: How many to skip.

        Returns:
            A detached snapshot.

        Raises:
            ValueError: If a paging argument is outside ``[0, 2**63)``.
        """
        _check_page_bound("limit", limit)
        _check_page_bound("offset", offset)
        now = self._now()
        ordered = sorted(
            (record for record in self._held_records() if record.is_due_at(now)),
            key=lambda record: (record.reconsider_at or now, record.id),
        )
        page = ordered[offset : offset + limit]
        self._counted("due", page)
        return page

    async def held(
        self, *, limit: int = _DEFAULT_PAGE_LIMIT, offset: int = 0
    ) -> list[HeldNotification]:
        """Every retained record, oldest first (§7).

        Args:
            limit: How many to return.
            offset: How many to skip.

        Returns:
            A detached snapshot.

        Raises:
            ValueError: If a paging argument is outside ``[0, 2**63)``.
        """
        _check_page_bound("limit", limit)
        _check_page_bound("offset", offset)
        page = self._ordered()[offset : offset + limit]
        self._counted("held", page)
        return page

    async def get(self, notification_id: str) -> HeldNotification | None:
        """One record by id, or ``None``.

        Args:
            notification_id: The record to read.

        Returns:
            The record, or ``None`` where the id names nothing.
        """
        found = self._held_one(notification_id)
        self._counted("get", () if found is None else (found,))
        return found

    async def dismiss(self, notification_id: str, *, score: Score | None = None) -> bool:
        """End one record's actionability, leaving it readable (§7).

        It frees a slot under the cap at once and does **not** free the record's
        key, which goes on suppressing until the expiry its candidate declared —
        or, where the candidate declared none, no further than its actionability
        reached (ADR-0215 §§1-2).

        Args:
            notification_id: The record to dismiss.
            score: The score the dismissal's rule gives, whose privacy the record is
                narrowed to (ruling A8), or ``None`` for one narrowing nothing.

        Returns:
            Whether an actionable record was dismissed.

        Raises:
            TypeError: If ``score`` is neither a score nor ``None``.
            ValueError: If ``score`` is one
                :func:`~ai_assistant.core.types.checked_stamps` refuses.
        """
        written = _checked_rule_score(score)
        async with self._lock:
            await asyncio.sleep(0)
            now = self._now()
            record = self._held_one(notification_id)
            if record is None or not record.is_actionable_at(now):
                return False
            self._records[record.id] = record.model_copy(
                update={"dismissed_at": now, "score": _narrowed(record.score, written)}
            )
            return True

    async def preferences(self) -> NotificationPreferences:
        """The standing settings in force, defaulted where nothing is set (§6).

        Returns:
            The settings.
        """
        # A standing setting, not a record of any domain: alike bound or not (§11:1).
        self._counted("preferences", ())
        return self._preferences

    async def set_preferences(
        self, preferences: NotificationPreferences, *, score: Score | None = None
    ) -> int:
        """Write the settings and re-arm what the change reaches (§6).

        Args:
            preferences: The settings to hold from now on.
            score: The score the write's rule gives, whose privacy each record it
                re-arms is narrowed to (ruling A8), or ``None`` for one narrowing nothing.

        Returns:
            How many records the write made due for reconsideration.

        Raises:
            TypeError: If ``score`` is neither a score nor ``None``.
            ValueError: If ``score`` is one
                :func:`~ai_assistant.core.types.checked_stamps` refuses.
        """
        written = _checked_rule_score(score)
        async with self._lock:
            await asyncio.sleep(0)
            now = self._now()
            previous = self._preferences
            removable = _conditions_a_change_removes(previous, preferences)
            raised = _classes_reaching(previous, preferences, NotificationReach.INTERRUPT)
            silenced = _classes_reaching(previous, preferences, NotificationReach.OFF)
            touched = 0
            for record in self._held_records():
                if record.kind is not NotificationDispositionKind.HOLD:
                    continue  # no setting change reaches a record already ruled INTERRUPT
                if not record.is_actionable_at(now):
                    continue
                held_class = record.candidate.notification_class
                reaches = (
                    held_class in silenced
                    or (
                        held_class in raised
                        and NotificationCondition.REACH_INTERRUPT in record.failed
                    )
                    or bool(set(record.failed) & removable)
                )
                if reaches:
                    self._records[record.id] = record.model_copy(
                        update={"reconsider_at": now, "score": _narrowed(record.score, written)}
                    )
                    touched += 1
            self._standing.preferences = preferences
            return touched

    async def delete(self, notification_id: str) -> bool:
        """Destroy one record unconditionally (§9).

        Args:
            notification_id: The record to destroy.

        Returns:
            Whether a record was removed.
        """
        if self._held_one(notification_id) is None:
            return False
        del self._records[notification_id]
        return True

    async def clear(self) -> int:
        """Destroy every record, leaving the standing settings alone (§9).

        Returns:
            How many records were destroyed.
        """
        doomed = [record.id for record in self._held_records()]
        for record_id in doomed:
            del self._records[record_id]
        return len(doomed)

    async def export(self) -> list[HeldNotification]:
        """Every stored record, for the user's own data export (ADR-0004 §6).

        Returns:
            The records, oldest first.
        """
        exported = self._ordered()
        self._counted("export", exported)
        return exported

    async def purge(self) -> int:
        """Sweep the records retention has released (§7, ADR-0215 §4).

        The record answers both conditions — that it no longer speaks for its key
        and that its retention has elapsed — and nothing is composed around
        :meth:`~ai_assistant.core.types.HeldNotification.is_purgeable_at` here,
        which §4 forbids in terms.

        Returns:
            How many records were removed.
        """
        now = self._now()
        doomed = [record.id for record in self._held_records() if record.is_purgeable_at(now)]
        for record_id in doomed:
            del self._records[record_id]
        return len(doomed)

    # --- the store's own bookkeeping ---------------------------------------

    def _ordered(self) -> list[HeldNotification]:
        """Every record, oldest first, on ADR-0078 §7's ordering.

        Returns:
            The records by ``admitted_at`` then ``id``.
        """
        return sorted(self._held_records(), key=lambda record: (record.admitted_at, record.id))

    def _actionable(self, now: datetime) -> list[HeldNotification]:
        """The population the cap counts, and no other (§7, ADR-0215 §3).

        §8's duplicate rule reads the *suppressing* set instead, in
        :meth:`_is_duplicate`, which is a second pass over the records rather than
        a filter of this list: answering both from one population is the coupling
        ADR-0215 §3 forbids, and a dismissed record holds no capacity while its key
        still speaks.

        Args:
            now: The instant to judge at.

        Returns:
            The actionable records.
        """
        return [record for record in self._held_records() if record.is_actionable_at(now)]

    def _is_duplicate(self, candidate_key: str, now: datetime) -> bool:
        """Whether a record still **speaking for** this key exists (§8, ADR-0215 §2).

        Every retained record carrying the key is read, and the offer is a
        duplicate where any one of them speaks at ``now`` — never the most
        recently admitted alone, which ADR-0215 §2 refuses because a store that
        ran under ADR-0130 §8 can hold two records speaking for one key.

        Args:
            candidate_key: The offered candidate's key.
            now: The instant to judge speech at.

        Returns:
            Whether the key is already spoken for.
        """
        return any(
            record.candidate.candidate_key == candidate_key and record.speaks_for_its_key_at(now)
            for record in self._held_records()
        )

    def _fresh_id(self) -> str:
        """Draw a record id, refusing one this store already holds.

        **A store that overwrote a record here would lose one silently**, and the
        two dispositions would name the same id — which is ADR-0078's argument
        for making a present id "a hard error, not an overwrite" rather
        than letting "a dict-backed store silently overwrite someone else's
        pending question while a SQL one raises".

        A collision is the *store's* fault and never a caller's: ids are minted
        here and no caller supplies one, so this is a store fault and carries the
        store's error rather than a ``ValueError``.

        Returns:
            An id no record holds.

        Raises:
            NotificationStoreError: If the id source returns something blank or
                already present.
        """
        record_id = self._new_id()
        if not isinstance(record_id, str) or not record_id.strip():
            msg = (
                f"the notification store's id source returned "
                f"{describe_untrusted(record_id)}, which is not an identifier"
            )
            raise NotificationStoreError(msg)
        if record_id in self._records:
            msg = (
                f"the notification store's id source returned {record_id!r}, which a "
                f"stored record already holds: admitting over it would lose that record "
                f"and leave two dispositions naming one id"
            )
            raise NotificationStoreError(msg)
        return record_id

    def _record_spend(self, ruling: NotificationDisposition) -> None:
        """Note a unit spent, if this ruling spent one (ADR-0130 §5).

        A unit is spent when an ``INTERRUPT`` disposition is **recorded**, never
        when contact is attempted and never when it succeeds — and a
        reconsideration ruled ``INTERRUPT`` spends one like any other ruling.

        Args:
            ruling: What was just decided.
        """
        if ruling.kind is NotificationDispositionKind.INTERRUPT:
            self._standing.spent.append(ruling.ruled_at)

    def _budget(self, now: datetime) -> tuple[int, datetime | None]:
        """The two budget facts §5's conjunctive clause reads (§6).

        **The spend outlives the notification, and that is the whole reason it is
        kept apart from the records.** §5 is unconditional that "no spent unit is
        refunded except by an act that says so", and deriving the count from the
        retained records would have made three ordinary acts refund one silently:
        deleting a notification, clearing them all, and a retention purge running
        with a horizon shorter than the budget window. The last is not even a
        user's act — it is a scheduler's — so the budget would quietly widen on a
        timer, which is precisely the bound §5 exists to make computable.

        **What is kept is a bare instant.** No key, no summary, no class, nothing
        of the candidate: this is a rate limiter's state and not the user's
        content, so it is neither exported nor reached by ADR-0004 §6's delete
        right, and destroying a notification still destroys everything the
        notification said.

        **Widening the budget window does forget the older spends**, and that is
        the "act that says so" §5 leaves room for: the user asking to be
        interrupted more is the one party entitled to grant it. Entries outside
        the window in force are pruned here rather than accumulating, which is
        also what keeps this list bounded by the window rather than by uptime.

        Args:
            now: The ruling instant.

        Returns:
            How many units are spent inside the window, and when it next frees
            one — ``None`` where time alone will not.
        """
        preferences = self._preferences
        window = preferences.budget_window
        spent = self._standing.spent
        spent[:] = sorted(at for at in spent if at > now - window)
        budget = preferences.interruption_budget
        frees_at: datetime | None = None
        if budget > 0 and len(spent) >= budget:
            frees_at = spent[len(spent) - budget] + window
        return len(spent), frees_at


def _classes_reaching(
    previous: NotificationPreferences,
    current: NotificationPreferences,
    reach: NotificationReach,
) -> frozenset[str]:
    """The classes the write moved *to* ``reach`` from something else.

    Args:
        previous: The settings before the write.
        current: The settings after it.
        reach: The level to look for.

    Returns:
        The class names whose reach changed to ``reach``.
    """
    named = {row.notification_class for row in previous.reaches} | {
        row.notification_class for row in current.reaches
    }
    return frozenset(
        name
        for name in named
        if current.reach_for(name) is reach and previous.reach_for(name) is not reach
    )


def _conditions_a_change_removes(
    previous: NotificationPreferences, current: NotificationPreferences
) -> frozenset[NotificationCondition]:
    """The failed conditions this write could remove, other than the reach one.

    §6 stamps a due instant onto every actionable held record whose *failed set*
    holds a condition the change could remove — the whole set, never the first
    reason alone, which is what buys the user the hours they just paid for when
    a record failed two conditions and the change removed the second.

    Args:
        previous: The settings before the write.
        current: The settings after it.

    Returns:
        The conditions to look for in a record's failed set.
    """
    removable: set[NotificationCondition] = set()
    if previous.quiet_windows != current.quiet_windows:
        removable.add(NotificationCondition.QUIET_WINDOW)
    if (previous.interruption_budget, previous.budget_window) != (
        current.interruption_budget,
        current.budget_window,
    ):
        removable.add(NotificationCondition.BUDGET)
    return frozenset(removable)


class FakeNotificationWriter:
    """The single seam of ADR-0130 §3, over a store and a policy.

    Deliberately thin, and that thinness is the contract's shape rather than the
    fake's shortcut: §3 requires the duplicate lookup, the cap check, the budget
    read, the ruling and the write to be **one atomic act in the store**, so the
    seam's job is to hold the policy and hand it to the store, never to sequence
    those steps itself. A writer that read the state, ruled, and then wrote would
    satisfy every word of §3 except the one that matters.
    """

    def __init__(
        self,
        *,
        store: NotificationStore,
        policy: NotificationPolicy,
    ) -> None:
        """Wire the seam to the store it writes through and the policy it asks.

        Args:
            store: Where records live and where the atomic act happens.
            policy: The deterministic ruling of §4 and §5.
        """
        self._store = store
        self._policy = policy

    @property
    def store(self) -> NotificationStore:
        """The store this seam writes through.

        Public on the fake so a conformance suite can read back what an offer
        recorded without reaching into a private attribute — the seam itself
        publishes nothing of the sort, and a real writer need not.
        """
        return self._store

    async def offer(self, candidate: NotificationCandidate) -> NotificationDisposition:
        """Offer one candidate and report what was ruled about it (§3).

        Args:
            candidate: What the producer noticed.

        Returns:
            The ruling, naming the condition that decided it.
        """
        # A record brought in outside any work: the hub's stamp, the people of the home
        # of whoever its source belongs to, the owner, its viewers (ADR-0393 §4:3, §4:4;
        # ADR-0417 §6, §9's conversion).
        score = rule_score(home_score(RecordHome.owners(), at=candidate.noticed_at))
        return await self._store.admit(candidate, score=score, policy=self._policy)


def _check_outbox_bounds(*, lease: timedelta, max_entries: int) -> None:
    """Refuse a bound ADR-0131 §5a does not admit, at construction.

    Deliberately duplicated from the durable outbox's own guard rather than shared:
    ``ai_assistant.testing`` stands in *for* an implementation and may not reach into
    one, which is the same boundary ADR-0060 keeps for the cancellation helper. What
    matters is that the two refuse the same values, and the tests either side assert
    exactly that.

    Raises:
        ValueError: If either figure is not a strictly positive value of its type.
    """
    if lease.total_seconds() <= 0:
        msg = f"hub_notification_lease must be positive, got {lease!r} (ADR-0131 §5a)"
        raise ValueError(msg)
    if not isinstance(max_entries, int) or isinstance(max_entries, bool) or max_entries < 1:
        msg = (
            f"hub_notification_outbox_entries must be a positive integer, "
            f"got {max_entries!r} (ADR-0131 §5a)"
        )
        raise ValueError(msg)


class _OutboxEntry:
    """One entry of :class:`FakeNotificationOutbox`."""

    __slots__ = ("candidate", "delivery_id", "departing", "leased_at", "record_id", "sequence")

    def __init__(
        self, *, candidate: NotificationCandidate, record_id: str | None, sequence: int
    ) -> None:
        """Hold one enqueued candidate."""
        self.candidate = candidate
        self.record_id = record_id
        self.sequence = sequence
        self.delivery_id: str | None = None
        #: When the lease was *taken*, not when it expires — the expiry is the
        #: configured span past it, which may be past what a datetime can name.
        self.leased_at: datetime | None = None
        self.departing = False


class FakeNotificationOutbox:
    """The canonical :class:`~ai_assistant.core.protocols.NotificationOutbox`.

    ADR-0131 §3b's triad fake: a durable-shaped delivery queue in memory, so a
    subsystem that depends on proactive contact can test against a real,
    contract-correct outbox without importing another subsystem's internals
    (CLAUDE.md golden rule 1).

    **Its critical sections really suspend**, for the reason
    :class:`FakeNotificationStore`'s do: without a yield inside the exclusion a
    fake backed by a dict would satisfy ADR-0131 §3's linearizability clause by
    accident — nothing in it ever awaits, so nothing can interleave — and a shared
    suite's concurrency cases would be vacuous against exactly the implementation
    they most need to hold for.

    **Two clauses are deliberately not modelled, and both are recorded rather than
    left to be discovered.** The **byte** bound: an in-memory fake persists nothing,
    so it has no honest byte cost to count, and asserting one would be inventing a
    number rather than keeping a contract. And §4's **delivery-counter exhaustion**
    clause, which the durable outbox reaches at ``10**63`` deliveries: a fake that
    invented a smaller ceiling would refuse deliveries a real deployment serves, and
    the real one is unreachable by any test. Consumers that need either exercised
    drive a durable outbox.

    **It defaults to ADR-0131 §5a's own figures**, not to whatever was convenient:
    a 120-second lease and 256 entries. A fake looser than the contract would
    certify consumers a real outbox rejects. The byte bound is deliberately *not*
    modelled — an in-memory fake persists nothing, so it has no honest byte cost to
    count, and asserting one would be inventing a number rather than keeping a
    contract. Consumers that need the byte bound exercised drive a durable outbox.
    """

    def __init__(
        self,
        *,
        records: NotificationStore | None = None,
        now: Clock = _utcnow,
        lease: timedelta = timedelta(seconds=120),
        max_entries: int = 256,
        candidate_ceiling: int | None = None,
    ) -> None:
        """Build an empty outbox.

        Args:
            records: The ADR-0130 record store this dismisses through when an
                entry departs (ADR-0131 §3b), or ``None`` where a consumer is
                testing the outbox alone. ``None`` makes every dismissal a no-op,
                which is §3b's "where the act that removed the entry has already
                ended the record's actionability, nothing further is owed" reached
                by there being no record at all.
            now: The hub's clock. No value a caller supplies influences a lease.
            lease: ADR-0131 §5a's ``hub_notification_lease``.
            max_entries: ADR-0131 §5a's ``hub_notification_outbox_entries``.
            candidate_ceiling: ADR-0131 §4's delivery ceiling in bytes, or ``None``
                to enforce none. ``None`` is right for a fake with no frame behind
                it: the ceiling is settings-derived (§4), so a fake inventing one
                would refuse candidates a real deployment accepts.

        Raises:
            ValueError: If ``lease`` or ``max_entries`` is not strictly positive.
                ADR-0131 §5a admits no "off" for either, and **a fake looser than
                the contract certifies consumers a real outbox rejects** — a
                ``max_entries`` of 0 would hold entries a durable outbox refuses to
                construct at all, and a zero lease would expire every delivery the
                instant it was taken.
        """
        _check_outbox_bounds(lease=lease, max_entries=max_entries)
        self._clock = checked_clock(now, owner="FakeNotificationOutbox")
        self._records = records
        self._lease = lease
        self._max_entries = max_entries
        self._candidate_ceiling = candidate_ceiling
        self._entries: dict[str, _OutboxEntry] = {}
        #: Set by an ``offer``, so a parked poll wakes on an enqueue instead of
        #: waiting out its whole budget. In-process only, and never load-bearing.
        self._arrivals = asyncio.Event()
        self._sequence = count(1)
        self._deliveries = count(1)
        self._lock = asyncio.Lock()

    def _now(self) -> datetime:
        """The guarded clock's reading, as this seam's own error."""
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise NotificationOutboxError(str(exc)) from exc

    def _is_departing(self, entry: _OutboxEntry, now: datetime) -> bool:
        """ADR-0131 §3's departing predicate, spelled once."""
        expiry = entry.candidate.expires_at
        return entry.departing or (expiry is not None and expiry <= now)

    def _is_leased(self, entry: _OutboxEntry, now: datetime) -> bool:
        """Whether a live lease holds this entry — half-open at the expiry."""
        if entry.leased_at is None:
            return False
        # Compared as a *duration* against the configured span (ADR-0135 §2), so a
        # lease near `timedelta.max` runs for all of it rather than to the end of
        # representable time.
        return now - entry.leased_at < self._lease

    async def _dismiss(self, record_id: str | None) -> bool:
        """Dismiss the ADR-0130 record an entry carried, where there is one.

        Returns:
            Whether an actionable record was dismissed by this call.
        """
        if record_id is None or self._records is None:
            return False
        try:
            return await self._records.dismiss(record_id)
        except Exception as exc:  # re-raised as this seam's declared failure (ADR-0131 §3b)
            # **The translation belongs here and not at each call site**, which is
            # how the durable outbox does it. Two of the three callers used to let
            # the record store's own `NotificationStoreError` straight through, and
            # `NotificationOutbox` declares `NotificationOutboxError` as its
            # store-failure surface — so a consumer testing against this fake caught
            # a different exception type from the one the shipped hub raises.
            msg = f"failed to dismiss the notification record an outbox entry carried: {exc}"
            raise NotificationOutboxError(msg) from exc

    async def _settle_departing(self) -> None:
        """Finish every departure a previous call left half-done (ADR-0131 §3b).

        **Dismisses before it removes**, which is what keeps §3b's invariant true
        whichever point a previous attempt died at: an entry whose record is still
        actionable has it dismissed here and is then removed, and one whose record
        was already dismissed simply has the removal completed.

        **A failure here propagates, and swallowing it was the defect.** The durable
        outbox does not catch it either, and the position is what makes that right:
        this runs at the *head* of an offer, before anything has committed, so the
        offer transfers no custody and the producer is told so in the seam's declared
        error — where a suppressed failure would answer `ENQUEUED` over a repair that
        did not happen. The entry stays marked, so the next settle retries it rather
        than losing the record. The eviction loop *after* an insert is the opposite
        case and defers deliberately: custody has transferred there, so nothing may
        report that it has not.

        The caller holds the lock.

        Raises:
            NotificationOutboxError: If a departing entry's record cannot be
                dismissed. Nothing is removed then.
        """
        now = self._now()
        for entry in list(self._entries.values()):
            if not self._is_departing(entry, now):
                continue
            await self._dismiss(entry.record_id)
            self._entries.pop(entry.candidate.candidate_key, None)

    async def _all_records(self) -> list[HeldNotification]:
        """Every record the store retains, walked a page at a time.

        **Paged, and a single wide page was the defect.** Both callers used to ask
        for one page of a thousand, which is not a bound the store honours as a
        total: :class:`FakeNotificationStore`'s ``cap`` is caller-configurable, so a
        consumer holding more than that silently lost every record past the first
        page — the reconciliation never offered them, and ``_resolve`` answered
        ``None`` for a candidate whose record was simply further down. The durable
        outbox pages until a short page (``_held_records``), and a canonical fake
        that truncates where the shipped implementation does not certifies consumers
        against a contract nothing implements.
        """
        if self._records is None:
            return []
        gathered: list[HeldNotification] = []
        offset = 0
        while True:
            try:
                page = await self._records.held(limit=_RECORD_PAGE, offset=offset)
            except Exception as exc:  # re-raised as this seam's declared failure (§3b)
                # Reached from `_resolve`, so **every** `offer` can arrive here, and
                # from `reconcile` directly. Both Protocols declare
                # `NotificationOutboxError` for a store fault and nothing else.
                msg = (
                    f"failed to read the notification records the outbox reconciles against: {exc}"
                )
                raise NotificationOutboxError(msg) from exc
            gathered.extend(page)
            if len(page) < _RECORD_PAGE:
                return gathered
            offset += len(page)

    async def _resolve(self, candidate_key: str) -> str | None:
        """The actionable record this candidate belongs to, where one is readable."""
        if self._records is None:
            return None
        now = self._now()
        for record in await self._all_records():
            if record.candidate.candidate_key == candidate_key and record.is_actionable_at(now):
                return record.id
        return None

    async def offer(self, candidate: NotificationCandidate) -> NotificationEnqueue:
        """Take custody of one ruled interruption, or say why not (ADR-0131 §3).

        Raises:
            TypeError: If the candidate's score is no score.
            ValueError: If the candidate's score is one
                :func:`~ai_assistant.core.types.checked_stamps` refuses (ADR-0417
                §10:1), before anything is read or held.
        """
        checked_stamps(candidate.score)
        return await self._offer(candidate, reconciled=False)

    async def _offer(
        self, candidate: NotificationCandidate, *, reconciled: bool
    ) -> NotificationEnqueue:
        """Take custody, or say why not — the body :meth:`offer` and the repair share.

        ``reconciled`` decides one thing, and it is the parity that matters here:
        whether an offer may commit an entry that **no actionable record backs**.

        **A producer's offer may.** ADR-0131 §3b's live handoff arrives holding a
        candidate whose disposition was just ruled, and §3b's "nothing further is
        owed" covers a caller keeping no records of its own — which is also the
        ordinary case for this fake, constructed with ``records=None``.

        **The repair may not**, because it works from a snapshot. §3b's
        reconciliation reads the records, releases the lock and offers what is
        missing; the owner can dismiss or delete one of those records in the gap, and
        an unconditional re-offer would insert its entry *afterwards* — delivering a
        notification the owner had already removed. Re-resolving the record under
        this lock is what closes it. The durable outbox declines the same way, and a
        fake that resurrected what the shipped one declines would certify consumers
        against a contract nothing implements.
        """
        async with self._lock:
            await asyncio.sleep(0)  # a real critical section suspends; see the class docstring
            # At the head of every offer, as the durable outbox does it: a departure
            # a previous call left half-done is finished here rather than only at the
            # next reconciliation, so the repair is routine rather than restart-only
            # and a deferred eviction cannot pin the bounds indefinitely. It is a
            # store-wide sweep, so an offer under one key also clears departures
            # under others and frees the bounds they were still counting toward.
            await self._settle_departing()
            outcome = await self._attempt(candidate, reconciled=reconciled)
            if outcome is None:
                # **One retry, after the departure has been finished dismissal-first**
                # — the durable outbox's own bounded shape. A second decline means
                # another writer is re-opening departures under this key as fast as
                # they are cleared, and looping on that would spin rather than answer.
                await self._settle_departing()
                outcome = await self._attempt(candidate, reconciled=reconciled)
            if outcome is None:
                msg = (
                    "the outbox key this offer needs is held by an entry whose departure "
                    "another writer keeps re-opening, so no custody transferred"
                )
                raise NotificationOutboxError(msg)
            return outcome

    async def _attempt(
        self, candidate: NotificationCandidate, *, reconciled: bool
    ) -> NotificationEnqueue | None:
        """One enqueue attempt, or ``None`` where the key is held by a departure.

        **Declining is not the same as evicting**, and that distinction is ADR-0131
        §3b's. A departing row's record may not yet have been dismissed — the
        dismissal is exactly what can have failed — so overwriting it would remove an
        entry whose record nobody disposed of, breaking the invariant reconciliation
        rests on ("entry absent implies record dismissed") and losing the
        notification until a restart. So this hands the decision back and the caller
        finishes the departure through the dismiss-first path first.

        The caller holds the lock and has already settled once.
        """
        record_id = await self._resolve(candidate.candidate_key)
        if reconciled and record_id is None:
            # The record this repair was reading has ceased to be actionable
            # since the snapshot — dismissed, deleted or expired. There is
            # nothing to re-offer, and `ALREADY_HELD` is the outcome that means
            # "no entry was made and none was owed".
            return NotificationEnqueue.ALREADY_HELD
        now = self._now()
        if (
            self._candidate_ceiling is not None
            and len(candidate.model_dump_json().encode("utf-8")) > self._candidate_ceiling
        ):
            # A terminal refusal is terminal for the *record* too (ADR-0131
            # §3b): left actionable it is an incomplete handoff, and every
            # reconciliation would re-offer the same undeliverable candidate.
            await self._dismiss(record_id)
            return NotificationEnqueue.TOO_LARGE
        held = self._entries.get(candidate.candidate_key)
        if held is not None and not self._is_departing(held, now):
            if held.candidate == candidate:
                return NotificationEnqueue.ALREADY_HELD
            # Not where the record is the held entry's, which ADR-0130 §8's
            # duplicate suppression makes the ordinary case: dismissing it
            # would make the held entry departing and contradict §3's "The
            # held entry is not replaced", and that record has an entry
            # anyway, so §3b's invariant is not the one at risk.
            if record_id is not None and record_id != held.record_id:
                await self._dismiss(record_id)
            return NotificationEnqueue.KEY_COLLISION
        if held is not None:
            # Held by a **departing** row, whose record may not yet be dismissed —
            # the dismissal is precisely what can have failed. Overwriting it would
            # remove an entry nobody disposed of, so this declines and the caller
            # settles it dismissal-first instead.
            #
            # **Defensive here, and load-bearing in the durable outbox**, which is
            # why it is kept rather than asserted unreachable. There the settle and
            # the insert are separate transactions, so another writer can re-open a
            # departure between them; behind this fake's single lock a settle that
            # succeeded leaves no departing row for the insert to meet, and one that
            # failed has already raised. Dropping the branch would make the fake's
            # enqueue structurally unable to express an outcome the contract has.
            return None
        victims = self._victims(candidate.candidate_key, now)
        for victim in victims:
            victim.departing = True
        # **The key is taken before a single victim is dismissed**, which is the
        # durable outbox's own ordering and the whole of round 4's fix there:
        # evicting first meant an offer that then failed had already dismissed
        # and removed an unrelated entry, an outcome no serial order of two
        # offers produces. The victims are already marked departing, so no poll
        # can select one while the dismissals run.
        self._entries[candidate.candidate_key] = _OutboxEntry(
            candidate=candidate, record_id=record_id, sequence=next(self._sequence)
        )
        self._arrivals.set()
        # **Custody has transferred, so nothing below may report that it did
        # not.** ADR-0131 §4 rules this shape at the other end of an entry's
        # life, and the durable outbox defers here for the same reason: raising
        # would tell a producer it still owned a candidate this outbox will
        # deliver, and its retry would come back `ALREADY_HELD`, contradicting
        # the error it was just given. The victim stays marked departing — it is
        # deliverable to nobody — and the next settle finishes it.
        for victim in victims:
            try:
                await self._dismiss(victim.record_id)
            except NotificationOutboxError:
                continue
            self._entries.pop(victim.candidate.candidate_key, None)
        return NotificationEnqueue.ENQUEUED

    def _victims(self, incoming: str, now: datetime) -> list[_OutboxEntry]:
        """Which entries this enqueue drops, in ADR-0131 §3's order.

        Oldest first, preferring an entry that is not leased and, among those, one
        already departing — because evicting a departing entry is the removal
        already owed rather than a second decision. When every remaining entry is
        leased the oldest is taken and its lease broken, which is the *total* rule
        §3 states so that the all-leased case has a defined outcome.
        """
        remaining = [
            entry for entry in self._entries.values() if entry.candidate.candidate_key != incoming
        ]
        victims: list[_OutboxEntry] = []
        while remaining and len(remaining) + 1 > self._max_entries:
            available = [entry for entry in remaining if not self._is_leased(entry, now)]
            departing = [entry for entry in available if self._is_departing(entry, now)]
            pool = departing or available or remaining
            victim = min(pool, key=lambda entry: entry.sequence)
            remaining.remove(victim)
            victims.append(victim)
        return victims

    async def claim(self) -> NotificationDelivery | None:
        """Select, mint and lease in one step (ADR-0131 §2a)."""
        async with self._lock:
            await asyncio.sleep(0)
            now = self._now()
            available = [
                entry
                for entry in self._entries.values()
                if not self._is_leased(entry, now) and not self._is_departing(entry, now)
            ]
            if not available:
                # Cleared by the transition that observed the emptiness, never by
                # the wait — clearing there erases an arrival that landed between a
                # poll's empty claim and its call to wait.
                self._arrivals.clear()
                return None
            entry = min(available, key=lambda candidate_entry: candidate_entry.sequence)
            # **The expiry before the mint, so a refusal spends no identifier.** The
            # durable outbox gets that from its transaction rolling back; here the
            # order is the whole of it, and getting it backwards would leave the fake
            # advancing its counter on a call that raised.
            leased_at = now
            # Two halves, as §4 requires: a counter for uniqueness, and an
            # unguessable half so the identifier is a capability rather than a
            # number a device can increment to retire someone else's delivery.
            entry.delivery_id = f"{next(self._deliveries)}.{token_hex(16)}"
            entry.leased_at = leased_at
            return NotificationDelivery(delivery_id=entry.delivery_id, notification=entry.candidate)

    async def acknowledge(self, delivery_id: str) -> None:
        """Retire the entry this is the current outstanding delivery of (§3)."""
        async with self._lock:
            await asyncio.sleep(0)
            now = self._now()
            entry = next(
                (
                    candidate_entry
                    for candidate_entry in self._entries.values()
                    if candidate_entry.delivery_id == delivery_id
                ),
                None,
            )
            if entry is None or self._is_departing(entry, now):
                return
            entry.departing = True
            try:
                await self._dismiss(entry.record_id)
            except NotificationOutboxError:
                # Nothing is removed when the dismissal fails, which is what keeps
                # §3b's ordering true: an entry is never removed before its record's
                # dismissal has committed. The mark is reversed so the entry stays
                # selectable rather than becoming undeliverable for good.
                entry.departing = False
                raise
            self._entries.pop(entry.candidate.candidate_key, None)

    async def withdraw(self, record_id: str) -> bool:
        """Give up the entry carrying one record, as an eviction does (§3a)."""
        async with self._lock:
            await asyncio.sleep(0)
            entry = next(
                (
                    candidate_entry
                    for candidate_entry in self._entries.values()
                    if candidate_entry.record_id == record_id
                ),
                None,
            )
            if entry is None:
                return False
            entry.departing = True
            # **The store's own answer, not "an entry was here"**, which is the
            # parity the durable outbox keeps: a lingering entry whose record was
            # already dismissed must not report that this call ended something. A
            # fake answering `True` there would have consumers observe a different
            # promoted engine contract from the shipped one.
            dismissed = await self._dismiss(record_id)
            self._entries.pop(entry.candidate.candidate_key, None)
            return dismissed

    async def recover_leases(self) -> None:
        """Void every lease inherited from the process before this one (§3).

        **Unconditional, and the caller owns the once-ness** — the parity that
        matters, because the durable outbox reached the same shape by the same
        argument. §3 says "a hub restart voids every lease" and does not say who
        detects a restart; a guard here would be a guard per *object*, and a second
        outbox over one database in one live process would still take a lease from
        the device holding it. ``Engine.start`` calls this once per engine.
        """
        async with self._lock:
            await asyncio.sleep(0)
            for entry in self._entries.values():
                entry.delivery_id = None
                entry.leased_at = None

    async def reconcile(self) -> None:
        """Make the outbox and the records agree, in both directions (§3b).

        Touches no lease: voiding is :meth:`recover_leases`' step, so this one is
        repeatable, which is what ``Engine.start``'s "safe to call more than once"
        needs.
        """
        async with self._lock:
            await asyncio.sleep(0)
            now = self._now()
            # The same helper the offer's head uses, so there is one departure sweep
            # rather than two that can drift apart.
            await self._settle_departing()
            keys = set(self._entries)
        if self._records is None:
            return
        for record in await self._all_records():
            if record.kind is not NotificationDispositionKind.INTERRUPT:
                continue
            if not record.is_actionable_at(now) or record.candidate.candidate_key in keys:
                continue
            # The repair may not resurrect a record disposed of since the snapshot,
            # so it goes through the declining path rather than through `offer`.
            await self._offer(record.candidate, reconciled=True)

    async def wait_for_arrival(
        self,
        timeout: timedelta,  # noqa: ASYNC109 — the caller's own poll budget (ADR-0029 §4)
    ) -> bool:
        """Park until an :meth:`offer` lands, or until ``timeout`` elapses.

        **A fake that returned at once was the defect, not the shortcut**, and the
        appealing version is worth recording because it reads as conforming.
        A wake is only ever a hint (ADR-0131 §3), so returning immediately looks
        free: the caller re-reads the outbox and decides from what it finds. But
        the caller then finds nothing and asks to wait again — a spin against any
        positive budget, and an *unbounded* one against the injected fixed clock
        this tree tests with almost everywhere, because the deadline it is counting
        down to never arrives. A canonical fake that hangs its consumers is worse
        than a slow one.

        So this waits as the durable outbox does, on an event an ``offer`` sets,
        and reports which of the two ways it ended. A consumer that wants no
        waiting passes a budget of zero, which ADR-0131 §4 makes an immediate poll
        and which never reaches here.

        Args:
            timeout: How long to wait at most.

        Returns:
            Whether an arrival may have happened; ``False`` where the wait ran out.
        """
        remaining = timeout
        while True:
            horizon = self._next_lease_expiry()
            if horizon is None or horizon >= remaining or horizon <= timedelta(0):
                break
            try:
                await asyncio.wait_for(self._arrivals.wait(), horizon.total_seconds())
            except TimeoutError:
                remaining -= horizon
                # Only a hint that is true is reported, and the search continues where
                # nothing became available — a later lease may still expire inside the
                # caller's timeout. Bounded by ``remaining``, which falls whatever the
                # clock does. See the durable outbox's own note.
                if self._has_available():
                    return True
                continue
            return True
        try:
            await asyncio.wait_for(self._arrivals.wait(), remaining.total_seconds())
        except TimeoutError:
            return False
        return True

    def _has_available(self) -> bool:
        """Whether any entry could be claimed right now (ADR-0131 §3)."""
        now = self._now()
        return any(
            not self._is_leased(entry, now) and not self._is_departing(entry, now)
            for entry in self._entries.values()
        )

    def _next_lease_expiry(self) -> timedelta | None:
        """How long until the earliest live lease expires, or ``None`` if none is.

        Parity with the durable outbox. A lease expiry makes an entry available and
        sets no arrival event, so a poll parked before it would otherwise sleep out
        its whole budget with the entry available — ADR-0131 §3 returns the entry "on
        expiry" and §1 has the hub answer "the moment it has one".

        Returns:
            The shortest remaining lease, never negative, or ``None`` where none is
            held.
        """
        now = self._now()
        remaining = [
            self._lease - (now - entry.leased_at)
            for entry in self._entries.values()
            if entry.leased_at is not None
            and self._is_leased(entry, now)
            and not self._is_departing(entry, now)
        ]
        if not remaining:
            return None
        return max(min(remaining), timedelta(0))


__all__ = [
    "FakeNotificationOutbox",
    "FakeNotificationPolicy",
    "FakeNotificationStore",
    "FakeNotificationWriter",
]
