"""Local times, the person's zone, and a rule's arithmetic, for scheduled tasks (ADR-0340).

**Local times** (§3:2-§3:4). A spawn may state a local date and time with no UTC offset,
read in the zone it names or in the person's zone, and resolved to an instant when the
task is written. :func:`local_instant` is that reading: a local time a daylight-saving
change skips resolves to the first instant after the gap, and one it repeats to the
earlier of the two (``fold=0``).

**The person's zone** (§3:3, ADR-0338 §3:6). :class:`PersonZones` reads it for the person
a task is for, through :func:`~ai_assistant.orchestration.person_block.person_zone`, the one
function that reads a profile's zone, and holds the hub's ``Settings.timezone`` for where
the profile sets none. Every scheduled task's times are read and rendered in it (§6:1),
and a rule naming a zone in that zone instead (:func:`task_zone`).

**A rule's arithmetic** (§4:5-§4:8, §9:5) is :func:`next_occurrence`, the one function
every caller uses: the first instant a rule yields on or after a local date, later than an
instant. A rule's first occurrence (:func:`first_occurrence`), its successor
(:func:`successor`) and what the sensor states when it first pushes one, the latest missed
included (:func:`rule_push`), are each that function, read in the zone the rule is
computed in then. The plan store computes no instant: it writes what this module gives.

**The rule in words** (§6:2, §7:1, §8:2): :func:`rule_text`, which the read-back, the list
pull and an occurrence's input share. A rule naming no zone is said with the person's zone
it follows, named, and an occurrence computed while their zone was another is found by
:func:`computed_elsewhere`, so its renderings can say so (§4:3, #3451).

It logs stage and code-owned reason only (ADR-0275 §8).
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING, Final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import structlog

from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.types import DueOnRule, RuleDay, RulePush, TaskRuleKind
from ai_assistant.orchestration.person_block import person_zone

if TYPE_CHECKING:
    from ai_assistant.core.protocols import PersonModelStore
    from ai_assistant.core.types import ScheduledTask, Sight
    from ai_assistant.orchestration.bound_stores import BoundStores

__all__ = [
    "PersonZones",
    "clock_text",
    "computed_elsewhere",
    "day_text",
    "first_occurrence",
    "local_instant",
    "next_occurrence",
    "resolve_zone",
    "rule_push",
    "rule_text",
    "successor",
    "task_zone",
]

_log = structlog.get_logger(__name__)

#: How far past its first candidate date a rule is looked at: a week holds every day a
#: version 1 rule can fall on (§4:2), and one more covers a candidate today already past.
_WEEK_AND_A_DAY: Final = 8

#: A rule's days, in the order of the week, as ``date.weekday()`` counts them.
_WEEK: Final = tuple(RuleDay)


class UnnamedZone(ZoneInfo):
    """The person's zone, to compute and render a task's times in, never named in them.

    ADR-0457 §5:5: where the zone the person-model store bound to a work's sight gives is
    not the one its writing sight gives (``TaskManager.zone_of``), a task's times are
    computed and rendered in the person's zone, read through the writing sight (§5:4), and
    no rendering of them to that work names the zone or its offset: each is a bare local
    time (:func:`zone_said`). A zone like any other in every computation.
    """


def zone_said(zone: ZoneInfo) -> str | None:
    """The name a task's rendering gives ``zone``, or ``None`` where it gives none.

    ``None`` for an :class:`UnnamedZone` alone (ADR-0457 §5:5); its key otherwise.
    """
    return None if isinstance(zone, UnnamedZone) else zone.key


def resolve_zone(name: str) -> ZoneInfo | None:
    """The zone an IANA name names, or ``None`` where ``zoneinfo`` does not resolve it.

    A spawn naming one that does not resolve is refused (§3:5).
    """
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError, ValueError:
        return None


def local_instant(local: datetime, zone: ZoneInfo) -> datetime:
    """A local date and time with no offset, read in ``zone``, as an instant in UTC (§3:4).

    A local time that exists once is that instant. One a daylight-saving change repeats
    is the earlier of the two (``fold=0``). One it skips, which no clock in ``zone``
    shows, is the first instant after the gap: the instant of the change itself.

    Args:
        local: The local date and time, naive.
        zone: The zone it is read in.

    Returns:
        The instant, in UTC.
    """
    wall = local.replace(tzinfo=None, fold=0)
    first = wall.replace(tzinfo=zone).astimezone(UTC)
    if first.astimezone(zone).replace(tzinfo=None) == wall:
        return first
    # A gap. ``fold=0`` reads it with the offset before the change, which lands after
    # the change; ``fold=1`` with the offset after it, which lands before. The change is
    # the first instant between them whose offset is no longer the earlier one.
    # It is searched in whole seconds, since every change in the tz database falls on
    # one, so each step narrows the bounds and the search ends.
    before = wall.replace(tzinfo=zone, fold=1).astimezone(UTC)
    offset = before.astimezone(zone).utcoffset()
    low = math.floor(before.timestamp())
    high = math.ceil(first.timestamp())
    while high - low > 1:
        middle = (low + high) // 2
        if datetime.fromtimestamp(middle, tz=UTC).astimezone(zone).utcoffset() == offset:
            low = middle
        else:
            high = middle
    return datetime.fromtimestamp(high, tz=UTC)


def _falls_on(rule: DueOnRule, day: date) -> bool:
    """Whether ``rule`` yields an occurrence on the local date ``day`` (§4:2)."""
    if rule.repeats is TaskRuleKind.DAILY:
        return True
    if rule.repeats is TaskRuleKind.WEEKDAYS:
        return day.weekday() < _WEEK.index(RuleDay.SATURDAY)
    return _WEEK[day.weekday()] in rule.days


def next_occurrence(
    rule: DueOnRule,
    zone: ZoneInfo,
    *,
    on_or_after: date,
    later_than: datetime | None = None,
) -> datetime | None:
    """The first instant ``rule`` yields on or after a local date, in ``zone`` (§9:5).

    The one computation of a rule's instants. Each candidate is a local date the rule
    falls on, no earlier than its from (§4:4), at its local time of day read in ``zone``
    as :func:`local_instant` reads a local time (§4:9); the first later than
    ``later_than``, where it is given, is the answer.

    Args:
        rule: The rule.
        zone: The zone the rule is computed in now: its own, or the person's (§4:3).
        on_or_after: The first local date a candidate may fall on.
        later_than: An instant the answer must be later than, or ``None``.

    Returns:
        The instant, in UTC; ``None`` where the next candidate would fall after the
        rule's until (§4:7).
    """
    day = on_or_after if rule.from_date is None else max(on_or_after, rule.from_date)
    for _ in range(_WEEK_AND_A_DAY):
        if rule.until_date is not None and day > rule.until_date:
            return None
        if _falls_on(rule, day):
            instant = local_instant(datetime.combine(day, rule.time_of_day), zone)
            if later_than is None or instant > later_than:
                return instant
        try:
            day += timedelta(days=1)
        except OverflowError:
            return None
    return None


def first_occurrence(rule: DueOnRule, zone: ZoneInfo, *, now: datetime) -> datetime | None:
    """A rule's first occurrence: the first instant it yields later than now (§4:5).

    On or after its from, read in ``zone``; ``None`` where it yields none later than now
    before its until, which the spawn refuses (§4:4).
    """
    return next_occurrence(rule, zone, on_or_after=now.astimezone(zone).date(), later_than=now)


def successor(rule: DueOnRule, due_at: datetime, zone: ZoneInfo) -> datetime | None:
    """The successor of an occurrence due at ``due_at`` (§4:6).

    The first instant the rule yields on a local date later than ``due_at``'s own, both
    read in ``zone``, so no local day holds two occurrences; ``None`` where it would fall
    after the rule's until.
    """
    own = due_at.astimezone(zone).date()
    try:
        after = own + timedelta(days=1)
    except OverflowError:
        return None
    return next_occurrence(rule, zone, on_or_after=after)


def rule_push(rule: DueOnRule, due_at: datetime, zone: ZoneInfo, *, now: datetime) -> RulePush:
    """What the sensor states when it first pushes a rule's pending occurrence (§4:6, §4:8).

    The pending occurrence keeps its stored instant, ``due_at``, unchanged. Its
    successors are computed in turn, in ``zone``, up to ``now``: where none is due by
    then, the pending occurrence is the one pushed; where any is, the rule missed more
    than one, and the latest of them is pushed in its place, the pending one and each
    other earlier one recorded *skipped*. Either way, the one pushed is followed by its
    own successor, or by none where the rule has ended.

    Args:
        rule: The rule.
        due_at: The pending occurrence's instant, as stored.
        zone: The zone the rule is computed in now.
        now: The instant of the push.

    Returns:
        The instants the plan store writes in the push's step.
    """
    missed: list[datetime] = []
    following = successor(rule, due_at, zone)
    while following is not None and following <= now:
        missed.append(following)
        following = successor(rule, following, zone)
    if not missed:
        return RulePush(successor=following)
    return RulePush(successor=following, skipped=tuple(missed[:-1]), latest=missed[-1])


class PersonZones:
    """The person's zone, read for the person a task is for (§3:3, ADR-0338 §3:6).

    Two reads, each its own call, so a caller that forgets its sight fails rather than
    reading unbound: :meth:`of`, through the person-model store the holder binds to the
    sight it is handed, a work's (ADR-0383 §7:7) or an owner's act's, the Task Manager's
    operations from outside (ADR-0385 §3:1); and :meth:`outside_a_work`, read by no sight,
    unbound: the Task Scheduler sensor's push of a due occurrence, before its work is
    admitted, as a sensor's finding of what is due reads (ADR-0383 §7:8), and nothing else.
    """

    def __init__(
        self,
        *,
        default: ZoneInfo,
        people: PersonModelStore | None = None,
        stores: BoundStores | None = None,
    ) -> None:
        """Wire the reading.

        Args:
            default: ``Settings.timezone``, the zone where a profile sets none.
            people: The person-model store, or ``None`` where the person model is off,
                so no profile is read and ``default`` governs. Read unbound by
                :meth:`outside_a_work` alone.
            stores: The holder that binds stores for a pass (ADR-0383 §9:1), wired with
                the same person-model store, which :meth:`of` reads bound to a work's
                sight. Required where ``people`` is given.

        Raises:
            ValueError: If ``people`` is given and ``stores`` is not.
        """
        if people is not None and stores is None:
            msg = "a work's read of a person's zone goes through the holder (ADR-0383 §9:1)"
            raise ValueError(msg)
        self._default = default
        self._modelled = people is not None
        self._people = people
        self._stores = stores

    @property
    def default(self) -> ZoneInfo:
        """``Settings.timezone``'s zone."""
        return self._default

    async def of(self, person: str, *, sight: Sight) -> ZoneInfo:
        """``person``'s zone, read by a sight: their profile's, and the hub's otherwise.

        Through the person-model store bound to ``sight``, a work's (ADR-0383 §7:7) or the
        owner's for an operation from outside (ADR-0385 §3:1): a profile the sight does
        not see is read as one never written, so the hub's zone governs (§8:2).

        A store that cannot be read is no answer that the profile sets none, so nothing
        is guessed: the read raises, and the caller writes or says nothing that rests on
        the zone (ADR-0340 §3:3).

        Raises:
            PersonModelStoreError: If the person-model store cannot be read.
        """
        if not self._modelled or self._stores is None:
            return self._default
        return await self._read(self._stores.people(sight), person)

    async def outside_a_work(self, person: str) -> ZoneInfo:
        """``person``'s zone, read where no work runs, so by no sight, unbound.

        One caller: the Task Scheduler sensor's push of a due occurrence (ADR-0383 §7:8),
        before its work is admitted: the zone its rule's successor and skipped instants
        are computed and written in, in the push's store step, and its input is told in.
        The Task Manager's operations from outside read :meth:`of` by the owner's sight
        (ADR-0385 §3:1).

        Raises:
            PersonModelStoreError: If the person-model store cannot be read.
        """
        if self._people is None:
            return self._default
        return await self._read(self._people, person)

    async def _read(self, people: PersonModelStore, person: str) -> ZoneInfo:
        """The zone ``people`` holds for ``person``, or the hub's where none is set."""
        try:
            model = await people.read(person)
        except PersonModelStoreError:
            _log.warning("task_zone_unread", stage="task_scheduler", reason="store_fault")
            raise
        zone = person_zone(None if model is None else model.profile, stage="task_scheduler")
        return self._default if zone is None else zone


def task_zone(task: ScheduledTask, person: ZoneInfo) -> ZoneInfo:
    """The zone ``task``'s times are computed and rendered in (§4:3, §6:1).

    A rule naming a zone, in that zone; every other task, and a rule naming none, in the
    person's. A stored zone this host's tz database no longer resolves is logged, and the
    person's zone is used: the record is kept as written (ADR-0340 §9:1).
    """
    when = task.when
    if not isinstance(when, DueOnRule) or when.zone is None:
        return person
    named = resolve_zone(when.zone)
    if named is None:
        _log.warning("task_zone_unresolved", stage="task_scheduler", reason="rule_zone")
        return person
    return named


def clock_text(at: time) -> str:
    """A local time of day as the hub says it back: ``8:00 PM``."""
    hour = at.hour % 12 or 12
    return f"{hour}:{at.minute:02d} {'AM' if at.hour < 12 else 'PM'}"  # noqa: PLR2004 — noon


def day_text(day: date, *, today: date) -> str:
    """A local date as the hub says it back, ``Thursday 23 October``, its year if not today's."""
    year = "" if day.year == today.year else f" {day.year}"
    return f"{day:%A} {day.day} {day:%B}{year}"


def _days_text(days: tuple[RuleDay, ...]) -> str:
    named = [one.value.capitalize() for one in days]
    if len(named) == 1:
        return named[0]
    return f"{', '.join(named[:-1])} and {named[-1]}"


def computed_elsewhere(rule: DueOnRule, due_at: datetime, zone: ZoneInfo) -> bool:
    """Whether an occurrence of ``rule`` due at ``due_at`` was computed in another zone.

    Only a rule naming no zone follows the person's, and an occurrence already pending
    when their zone changes keeps the instant it was computed in under the old one
    (ADR-0340 §4:3). Every instant this module computes in ``zone`` is the rule's local
    time on a date it falls on, read by :func:`local_instant`; one that is not was
    computed elsewhere. A daylight-saving gap moves a skipped local time forward to the
    change, which may fall on the next local date, so the date before is read too.

    Args:
        rule: The rule.
        due_at: The occurrence's stored instant.
        zone: The person's zone now.
    """
    if rule.zone is not None:
        return False
    day = due_at.astimezone(zone).date()
    candidates = (day,) if day == date.min else (day, day - timedelta(days=1))
    for candidate in candidates:
        if _falls_on(rule, candidate) and (
            local_instant(datetime.combine(candidate, rule.time_of_day), zone) == due_at
        ):
            return False
    return True


def rule_text(rule: DueOnRule, *, today: date, zone: ZoneInfo) -> str:
    """A rule in words, with the zone it follows, and its from and until (§6:2).

    Such as ``every weekday at 7:00 AM, until Friday 31 October``. A rule naming its
    zone is said in it, and one naming none with the person's zone it follows, named
    (§4:3, §6:1), so whose 7:00 AM it is never needs guessing (#3451), save where the
    zone is not to be named (:class:`UnnamedZone`, ADR-0457 §5:5). A from on or
    before ``today`` constrains nothing (§4:4), so it is not said.

    Args:
        rule: The rule.
        today: The local date it is said on, in the zone it is rendered in.
        zone: The zone it is rendered in: its own, or the person's.
    """
    if rule.repeats is TaskRuleKind.WEEKLY:
        repeats = f"every {_days_text(rule.days)}"
    elif rule.repeats is TaskRuleKind.WEEKDAYS:
        repeats = "every weekday"
    else:
        repeats = "every day"
    said = f"{repeats} at {clock_text(rule.time_of_day)}"
    named = zone_said(zone)
    if rule.zone is not None:
        said += f" {rule.zone} time"
    elif named is None:
        # ADR-0457 §5:5: the person's zone, not named where the work's sight does not
        # hold its part.
        said += " in the person's zone, which it follows"
    else:
        said += f" in the person's zone, which it follows (now {named})"
    if rule.from_date is not None and rule.from_date > today:
        said += f", from {day_text(rule.from_date, today=today)}"
    if rule.until_date is not None:
        said += f", until {day_text(rule.until_date, today=today)}"
    return said
