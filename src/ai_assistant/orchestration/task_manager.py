"""The Task Manager, and planning's three calls on the Task Scheduler (ADR-0350 §4, §9, §10).

**The Task Manager** (§10) is the one way in from outside for managing activations and
scheduled tasks: a surface of commands and queries the assistant does not perceive
(ADR-0292 §1:3), not a spoke on a channel. Its queries are what is running, live from the
engine; what is scheduled, from the Task Scheduler; and what ran lately, from the
schedule's episodes (§10:2). Its commands are the stop, which is the one stop
``AssistantEngine.stop_activation`` runs (§10:3) and stops only the activation it names
(ADR-0352 §2:1); cancel (§9:5); and replace (§9:4). No operation reaches the local API
(§10:6): the engine holds this object, and the hub chat's stop control and the line's
``/stop`` reach its stop through the engine's.

**Inside, the same operations serve** (§10:4): planning's list pull is its queries, and
planning's cancel and its spawn that replaces a task are its commands under §4:4's checks,
each with one implementation here. :class:`ScheduledTaskCalls` is acting's runner for the
three capabilities, over this one :class:`TaskManager`.

**What a stopped activation set up** (ADR-0352 §3:1-§3:6). No stop reaches below the
activation it names, so a stop call's result shows what is still live below it:
:meth:`TaskManager.still_live` reads, and changes nothing.

**What keeps the schedule tidy** (§7:8). A task is kept while anything of it or below it
is live, while a task the Task Scheduler holds waits on it, and while its parent still
runs; once none of these holds it is removed. The store decides all but the last, which
is the engine's state: :meth:`TaskManager.tidy` asks the store to remove a task only
where its parent is not running, and walks up from each task removed to the task above it
and to the tasks it waited on, which may now be removable in turn.

**The place list** (§5:10-§5:13). :class:`PlaceLists` builds an activation's list when it
is shown: the line's chat, where the line is connected, and, for an activation the Task
Scheduler started, its task's suggested places that are not gone, marked as suggested;
for every other activation, the conversation its input came from. A conversation is gone
once deleted, and the line's chat once the line is disconnected or the settings name
another chat (§5:8). Nothing is cancelled because a place is gone (§5:9). Each place is
named from what the work holds; whether one of the work's own places still stands is
answered outside the filter, and whether any other does through the conversation store
bound to its sight (ADR-0387 §4).

**Tasks the person sets** (ADR-0340). A spawn may state a local date and time with no
offset, read in the zone it names or in the person's zone (§3:2-§3:4), or a rule, which
only a task the person set holds (§4); its refusals are each *not done*, with the reason
(§3:5, §4:4). Every rendering of a scheduled task's times, the queries' included, is in
the person's zone, read for the person each is for (§6:1), and a spawn's result carries
the read-back (§6:2).

**It logs stage and code-owned reason only** (ADR-0275 §8).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from functools import partial
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.channel_validation import APPROVALS
from ai_assistant.core.errors import (
    ConversationStoreError,
    MemoryStoreError,
    PersonModelStoreError,
    PlanningError,
)
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNKNOWN,
    ActivationEffect,
    ActivationEffectClaim,
    ChannelIdentity,
    DueAfterTasks,
    DueAt,
    DueNow,
    DueOnRule,
    EpisodicMemory,
    OccurrenceState,
    RecordHome,
    RuleDay,
    Say,
    ScheduledTaskAuthor,
    TapOnCard,
    TaskRefusal,
    TaskRuleKind,
    TaskSpawn,
    TaskWriteAnswer,
    ToolOutcome,
    ToolResult,
    Unknown,
    converted_score,
    home_score,
    parties_are_assistants,
    with_hubs_stamp,
)
from ai_assistant.orchestration.acting import TICKET_CLAIM_TEXT, Unwritten
from ai_assistant.orchestration.activation_state import (
    WriteScore,
    active_state,
    work_sight,
    writing_sight,
)
from ai_assistant.orchestration.channel_kinds import place_channel, place_of, takes_text
from ai_assistant.orchestration.cut import entry_built_from
from ai_assistant.orchestration.disclosure import admitted_to_understanding
from ai_assistant.orchestration.episode_reads import without_open_episodes
from ai_assistant.orchestration.matters import in_progress
from ai_assistant.orchestration.outside_content import holds_outside
from ai_assistant.orchestration.person_calls import NotDone
from ai_assistant.orchestration.said import NOTHING, Recorded
from ai_assistant.orchestration.task_rules import (
    PersonZones,
    UnnamedZone,
    first_occurrence,
    local_instant,
    resolve_zone,
    rule_text,
    task_zone,
)
from ai_assistant.orchestration.task_scheduler import (
    AFTER_ARGUMENT,
    AT_ARGUMENT,
    CANCEL_TASK_CAPABILITY,
    DAYS_PART,
    DELAY_ARGUMENT,
    FROM_PART,
    INSTRUCTION_ARGUMENT,
    LIST_TASKS_CAPABILITY,
    PLACES_ARGUMENT,
    REPEATS_PART,
    REPLACES_ARGUMENT,
    RULE_ARGUMENT,
    SCHEDULE,
    SPAWN_CAPABILITY,
    TASK_ARGUMENT,
    TIME_PART,
    UNREAD,
    UNTIL_PART,
    ZONE_ARGUMENT,
    ActivationEntry,
    ListedPlace,
    Spawner,
    StartingEntry,
    StillLive,
    TaskEntry,
    TaskListing,
    current_spawner,
    encode_listing,
    local_time,
    outcome_text,
    place_description,
    read_back,
    shown_occurrence,
    when_text,
)
from ai_assistant.orchestration.work_facts import held_senders, persons_work

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Sequence
    from zoneinfo import ZoneInfo

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import ConversationStore, MemoryStore, PlanStore
    from ai_assistant.core.types import (
        ApprovalTap,
        FrozenJson,
        LevelField,
        Placement,
        ProcessingReason,
        ProcessingStatus,
        SayField,
        ScheduledTask,
        ScheduledTaskCancel,
        ScheduledTaskWrite,
        Score,
        Sight,
        TaskWhen,
        ToolCall,
    )
    from ai_assistant.orchestration.acting import ClaimingAnswer, OwnRecordsAnswer
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.disclosure import TurnSupply

__all__ = [
    "PlaceLists",
    "ScheduledTaskCalls",
    "StatedWhen",
    "TaskManager",
    "TaskManagerLimits",
    "TaskParent",
    "TaskParents",
    "TaskSchedulerSeams",
    "spawn_when",
]

_log = structlog.get_logger(__name__)


class _NotOffered(Exception):  # noqa: N818 — a control-flow signal inside this module, never raised out
    """A work's spawn whose sight, at the write, does not see the task's home (ADR-0388 §6:2).

    Raised by :meth:`TaskManager.spawn` before anything is written, and answered by
    :meth:`ScheduledTaskCalls.run_claiming` as the call is where it is not offered.
    """


#: How much of a text the listing shows of it in brief.
_BRIEF_CHARS: Final = 160

#: The channel headings a place list groups its places under (§5:10).
_HUB_CHAT: Final = "The hub's chat"
_TELEGRAM: Final = "Telegram"

#: The code-owned reasons a call is refused, each as planning is shown it (§4:4-§4:5).
_REFUSAL_TEXT: Final = {
    TaskRefusal.UNKNOWN_TASK: "the Task Scheduler holds no such task",
    TaskRefusal.ANOTHER_PERSONS: "that task is another person's",
    TaskRefusal.NOT_ITS_SPAWN: (
        "this activation may cancel or replace only a task it spawned, since its "
        "input does not carry the person's authority"
    ),
    TaskRefusal.NOTHING_PENDING: "nothing of that task is pending",
    TaskRefusal.INVALID_WAIT: (
        "it waits on a task that is not the person's or not held, or it replaces a "
        "task without waiting on each task that one still waits on"
    ),
    TaskRefusal.CHAIN_LIMIT: "the chain of steps would exceed the chain limit",
    TaskRefusal.PENDING_LIMIT: (
        "it would take the person's pending scheduled tasks past the pending limit"
    ),
    TaskRefusal.ASSISTANTS_RULE: (
        "only a task the person asked for may repeat on a rule, and this "
        "activation's input does not carry the person's authority"
    ),
}
_NOT_OFFERED: Final = (
    "the Task Scheduler's calls are offered only to a person's activation started "
    "from a conversation, the line or the Task Scheduler"
)
_EARLIER_THAN_NOW: Final = "the instant it would fall due is earlier than now"
_NO_OFFSET: Final = "an instant states its UTC offset, such as 2026-10-25T20:00:00-04:00"
_ONE_WHEN: Final = "give at most one of at, delay_minutes, after and rule"
#: ADR-0340 §3:5 and §4:4's refusals, each made before the store is reached.
_OFFSET_AND_ZONE: Final = (
    "an instant states a UTC offset or names a zone, never both; a local time "
    "with no offset is read in the zone"
)
_UNKNOWN_ZONE: Final = "the zone is not an IANA zone name, such as Europe/Lisbon"
_ZONE_ALONE: Final = "a zone is named only with at or rule, which it is read in"
_UNTIL_BEFORE_FROM: Final = "the rule's until is earlier than its from"
_NO_OCCURRENCE: Final = "the rule yields no occurrence later than now before its until"
_RULE_DAYS: Final = "a weekly rule names one or more days of the week, and no other rule names any"
_RULE_TIME: Final = "a rule's time is a local time of day to the minute, such as 07:00"
_OFF_THE_LIST: Final = (
    "it suggests a connection this work may not speak in, so no task's work may speak there"
)
#: ADR-0364 §11:3: why a spawn suggesting a connection that takes no text is refused whole.
_TAKES_NO_TEXT: Final = (
    "it suggests a connection that takes no text message, where its work could never speak"
)
#: ADR-0364 §11:3: why a spawn suggesting a connection the work was not shown is refused.
_NOT_SHOWN: Final = "it suggests a connection this work was not shown"
_MALFORMED: Final = "the call's arguments are malformed"
_STORE_FAULT: Final = "the Task Scheduler could not be read or written"
_ZONE_UNREAD: Final = "the person's zone could not be read, so no time was read in it"


def _brief(text: str) -> str:
    """``text`` on one line, cut to :data:`_BRIEF_CHARS`."""
    flat = " ".join(text.split())
    return flat if len(flat) <= _BRIEF_CHARS else f"{flat[: _BRIEF_CHARS - 1]}…"


@dataclass(frozen=True, slots=True)
class TaskManagerLimits:
    """ADR-0350 §12:5's settings the Task Manager reads.

    Attributes:
        chain_limit: The longest chain of steps a spawn may extend (§9:7).
        pending_limit: The most pending occurrences one person may have (§9:8).
        listing_bound: The most items each part of a listing shows (§4:6, §10:2).
    """

    chain_limit: int
    pending_limit: int
    listing_bound: int


#: ADR-0361 §7:3: what a place an input taken by a take came from is said to be.
_TAKEN_FROM: Final = "a conversation an input this activation took came from"


class PlaceLists:
    """Build an activation's place list when it is shown (ADR-0350 §5:8, §5:11).

    It reads the conversation store for whether a conversation is gone, and asks
    ``line_connected`` whether the line is connected; the line's chat is the one the
    settings name, or none where no line is configured.

    **Each place is named from what the work holds** (ADR-0387 §4:1): its input's place,
    its task's or its asking work's suggested places, the places inputs it took came
    from. **Whether one of the work's own places still stands is answered outside the
    filter** (§4:2), through the chat space held unbound for that answer alone (§7:4),
    which gives the work that answer and nothing more; **whether any other place does is
    read through the conversation store bound to the work's sight** (§4:3), so a place it
    does not see is not listed, as a place gone is not.
    """

    def __init__(
        self,
        *,
        conversations: ConversationStore,
        stores: BoundStores,
        line: ChannelIdentity | None = None,
        line_connected: Callable[[], Awaitable[bool]] | None = None,
    ) -> None:
        """Wire the builder.

        Args:
            conversations: The chat space, whose conversations are places: read unbound
                for whether one of a work's own places stands, and for nothing else
                (ADR-0387 §4:2, §7:4).
            stores: The holder that binds stores for a pass, whose conversation store,
                bound to the work's sight, every other place is read through (§4:3).
            line: The line's chat, as the settings name it, or ``None`` with no line.
            line_connected: Whether the line is connected now; ``None`` reads it as
                connected wherever it is configured.
        """
        self._conversations = conversations
        self._stores = stores
        self._line = line
        self._line_connected = line_connected

    async def shown(
        self,
        *,
        input_place: ChannelIdentity | None,
        suggested: Sequence[str] | None,
        taken: Sequence[ChannelIdentity] = (),
        work: ActivationState,
    ) -> tuple[ListedPlace, ...]:
        """The place list, as it stands now.

        Args:
            input_place: The place the activation's input came from.
            suggested: For an activation the Task Scheduler started, its task's suggested
                places, or an approval's, its asking work's (ADR-0361 §6:7); ``None`` for
                every other activation.
            taken: The places inputs the activation took by a take came from, each of
                which is on its list where it is not gone (ADR-0361 §7:3).
            work: The work the list is for: its own places, decided from its inputs
                (ADR-0387 §2:4), and its sight, which every other place is read by.

        Returns:
            The places, the hub chat's before the line's, each once.
        """
        places: list[ListedPlace] = []
        if suggested is None:
            if (
                input_place is not None
                and input_place.channel_type == "conversation"
                and await self._held(input_place, work)
            ):
                places.append(
                    ListedPlace(
                        input_place, _HUB_CHAT, "the conversation this activation's input came from"
                    )
                )
        else:
            for one in dict.fromkeys(suggested):
                channel = place_channel(one)
                if channel is None or channel.channel_type != "conversation":
                    continue
                if await self._held(channel, work):
                    places.append(
                        ListedPlace(channel, _HUB_CHAT, place_description(channel), suggested=True)
                    )
        listed = {one.channel for one in places}
        for channel in dict.fromkeys(taken):
            if (
                channel.channel_type == "conversation"
                and channel not in listed
                and await self._held(channel, work)
            ):
                places.append(ListedPlace(channel, _HUB_CHAT, _TAKEN_FROM))
        line = await self._connected_line()
        if line is not None:
            mark = suggested is not None and place_of(line) in suggested
            input_line = suggested is None and input_place == line
            places.append(
                ListedPlace(
                    line,
                    _TELEGRAM,
                    "the person's Telegram chat with their assistant"
                    + (", where this activation's input came from" if input_line else ""),
                    suggested=mark,
                )
            )
        return tuple(places)

    async def _held(self, channel: ChannelIdentity, work: ActivationState) -> bool:
        """Whether a conversation is still held: one deleted is gone (§5:8).

        Answered outside the filter for one of the work's own places, and through the
        store bound to its sight for any other, which a place it does not see is gone
        to (ADR-0387 §4:2, §4:3). Only whether it stands is read.

        A read that fails is no answer that it was deleted, so the conversation stays
        listed: where it is gone, the message written into it is refused, and the
        activation does not end as though it had spoken.

        Raises:
            RuntimeError: If the place is not one of the work's own and the work has no
                sight, which a state ``admit_channel`` built always has.
        """
        try:
            return await self._store(channel, work).get(channel.instance_id) is not None
        except ConversationStoreError:
            _log.warning("place_list_unread", stage="planning", reason="store_failed")
            return True

    def _store(self, channel: ChannelIdentity, work: ActivationState) -> ConversationStore:
        """The store whether ``channel`` stands is read through (ADR-0387 §4:2, §4:3).

        The chat space for one of ``work``'s own places, and the conversation store bound
        to its sight for any other.

        Raises:
            RuntimeError: If the place is not its own and the work has no sight.
        """
        if work.owns(place_of(channel)):
            return self._conversations
        sight = work.sight
        if sight is None:
            msg = "a place that is not the work's own is read only by its sight (ADR-0387 §4:3)"
            raise RuntimeError(msg)
        return self._stores.conversations(sight)

    async def _connected_line(self) -> ChannelIdentity | None:
        """The line's chat, where the line is connected (§5:11)."""
        if self._line is None:
            return None
        if self._line_connected is None:
            return self._line
        try:
            return self._line if await self._line_connected() else None
        except Exception:  # whether it is connected is not known: it stays listed
            _log.warning("place_list_unread", stage="planning", reason="line_unknown")
            return self._line


@dataclass(frozen=True, slots=True)
class StatedWhen:
    """A spawn's when, as its arguments state it, resolved when the task is set.

    Attributes:
        when: The when the task holds.
        first_due_at: For a rule, the instant of its first occurrence, computed in the
            zone it is read in (ADR-0340 §4:5, §9:1); ``None`` for any other when.
    """

    when: TaskWhen
    first_due_at: datetime | None = None


_WHENS: Final = (AT_ARGUMENT, DELAY_ARGUMENT, AFTER_ARGUMENT, RULE_ARGUMENT)


def spawn_when(  # noqa: PLR0911 — each of the when's forms and refusals is a return of its own
    arguments: Mapping[str, FrozenJson], *, now: datetime, zone: ZoneInfo
) -> StatedWhen | str:
    """A spawn's when, from its arguments, or why it is refused (ADR-0350 §5, ADR-0340 §3-§4).

    A delay is resolved to an instant now, and a spawn naming no when falls due now. An
    instant states its UTC offset, or is a local date and time with none, read in the
    zone the spawn names and in ``zone`` where it names none (ADR-0340 §3:2). A rule
    names its zone, or follows the person's, and its first occurrence is computed here
    (§4:3, §4:5). Each is refused as *not done*, with the reason: an instant earlier than
    now (ADR-0350 §4:5); an offset with a zone, or a zone ``zoneinfo`` does not resolve
    (§3:5); a zone with no instant or rule to read in it; and a rule malformed, whose
    until is earlier than its from, or that yields no occurrence later than now (§4:4).

    Args:
        arguments: The spawn's arguments.
        now: The instant it is set at.
        zone: The person's zone (ADR-0340 §3:3).
    """
    stated = [name for name in _WHENS if name in arguments]
    if len(stated) > 1:
        return _ONE_WHEN
    named = arguments.get(ZONE_ARGUMENT)
    read_in = zone
    if named is not None:
        if not isinstance(named, str):
            return _MALFORMED
        if stated not in ([AT_ARGUMENT], [RULE_ARGUMENT]):
            return _ZONE_ALONE
        found = resolve_zone(named)
        if found is None:
            return _UNKNOWN_ZONE
        read_in = found
    if not stated:
        return StatedWhen(DueNow())
    if AT_ARGUMENT in arguments:
        return _instant(arguments[AT_ARGUMENT], now=now, zone=read_in, named=named is not None)
    if RULE_ARGUMENT in arguments:
        return _rule(arguments[RULE_ARGUMENT], now=now, zone=read_in, named=named)
    if DELAY_ARGUMENT in arguments:
        return _delay(arguments[DELAY_ARGUMENT], now=now)
    return _after(arguments[AFTER_ARGUMENT])


def _instant(  # noqa: PLR0911 — each refusal is a return of its own
    text: FrozenJson, *, now: datetime, zone: ZoneInfo, named: bool
) -> StatedWhen | str:
    """An instant, with its UTC offset or read in ``zone``, not earlier than now.

    ADR-0350 §5:2 and §4:5, ADR-0340 §3:2-§3:5: an offset and a named zone together are
    refused; a local time with no offset resolves in ``zone``, a gap to the first instant
    after it and a repeated hour to the earlier of the two.
    """
    if not isinstance(text, str):
        return _MALFORMED
    try:
        at = datetime.fromisoformat(text)
    except ValueError:
        return _MALFORMED
    if at.tzinfo is None:
        at = local_instant(at, zone)
    elif at.utcoffset() is None:
        return _NO_OFFSET
    elif named:
        return _OFFSET_AND_ZONE
    if at < now:
        return _EARLIER_THAN_NOW
    try:
        return StatedWhen(DueAt(at=at))
    except ValueError:
        return _MALFORMED


def _rule(
    stated: FrozenJson, *, now: datetime, zone: ZoneInfo, named: str | None
) -> StatedWhen | str:
    """A rule, from its parts, with its first occurrence computed in ``zone`` (ADR-0340 §4).

    Its zone is ``named``, the one the spawn names, or none, so it follows the person's
    (§4:3). Refused, as not done with the reason, where its parts are malformed, a
    weekly rule names no day or another names any, its until is earlier than its from,
    or it yields no occurrence later than now (§4:4).
    """
    rule = _rule_of(stated, named=named)
    if isinstance(rule, str):
        return rule
    first = first_occurrence(rule, zone, now=now)
    if first is None:
        return _NO_OCCURRENCE
    return StatedWhen(rule, first_due_at=first)


def _rule_of(stated: FrozenJson, *, named: str | None) -> DueOnRule | str:  # noqa: PLR0911 — each refusal is a return of its own
    """The rule a spawn's ``rule`` argument states, or why it is refused (§4:2, §4:4)."""
    if not isinstance(stated, Mapping) or not set(stated) <= _RULE_PARTS:
        return _MALFORMED
    kind = _rule_kind(stated.get(REPEATS_PART), stated.get(DAYS_PART, []))
    if isinstance(kind, str):
        return kind
    clock = _clock(stated.get(TIME_PART))
    if clock is None:
        return _RULE_TIME
    since = _day(stated.get(FROM_PART))
    until = _day(stated.get(UNTIL_PART))
    if isinstance(since, str) or isinstance(until, str):
        return _MALFORMED
    if since is not None and until is not None and until < since:
        return _UNTIL_BEFORE_FROM
    try:
        return DueOnRule(
            repeats=kind[0],
            days=kind[1],
            time_of_day=clock,
            zone=named,
            from_date=since,
            until_date=until,
        )
    except ValueError:
        return _MALFORMED


#: A rule argument's parts.
_RULE_PARTS: Final = frozenset({REPEATS_PART, DAYS_PART, TIME_PART, FROM_PART, UNTIL_PART})


def _rule_kind(
    repeats: FrozenJson, days: FrozenJson
) -> tuple[TaskRuleKind, tuple[RuleDay, ...]] | str:
    """A rule's kind and its days, or why they are refused (§4:2)."""
    kinds = {one.value: one for one in TaskRuleKind}
    week = {one.value: one for one in RuleDay}
    if not isinstance(repeats, str) or repeats not in kinds or not isinstance(days, list | tuple):
        return _MALFORMED
    if not all(isinstance(one, str) and one in week for one in days):
        return _MALFORMED
    named = tuple(week[str(one)] for one in days)
    kind = kinds[repeats]
    if (kind is TaskRuleKind.WEEKLY) != bool(named) or len(set(named)) != len(named):
        return _RULE_DAYS
    return kind, named


def _clock(text: FrozenJson) -> time | None:
    """A rule's local time of day, to the minute, or ``None`` where it is not one (§4:2)."""
    if not isinstance(text, str):
        return None
    try:
        clock = time.fromisoformat(text)
    except ValueError:
        return None
    if clock.tzinfo is not None or clock.second or clock.microsecond:
        return None
    return clock


def _day(text: FrozenJson) -> date | None | str:
    """A rule's from or until, a local date; ``None`` where it is not given (§4:4)."""
    if text is None:
        return None
    if not isinstance(text, str):
        return _MALFORMED
    try:
        return date.fromisoformat(text)
    except ValueError:
        return _MALFORMED


def _delay(minutes: FrozenJson, *, now: datetime) -> StatedWhen | str:
    """A delay from now, resolved to an instant when the task is set (§5:1)."""
    if isinstance(minutes, bool) or not isinstance(minutes, int | float) or not minutes > 0:
        return _MALFORMED
    try:
        return StatedWhen(DueAt(at=now + timedelta(minutes=float(minutes))))
    except OverflowError, ValueError:
        return _MALFORMED


def _after(named: FrozenJson) -> StatedWhen | str:
    """The hub event named tasks ending, by the tasks' ids (§5:4)."""
    if not isinstance(named, list | tuple) or not all(isinstance(one, str) for one in named):
        return _MALFORMED
    try:
        return StatedWhen(DueAfterTasks(tasks=tuple(str(one) for one in named)))
    except ValueError:
        return _MALFORMED


@dataclass(frozen=True, slots=True)
class TaskParent:
    """Where and when a task's parent, the activation that spawned it, started (§4:6).

    Attributes:
        channel: The place its input came from.
        started_at: When it started.
        score: The score, say and level of the episode both are read from, which a
            task's entry described by them is built from (ADR-0394 §2:1, ADR-0395 §5:3).
    """

    channel: ChannelIdentity
    started_at: datetime
    score: Recorded


@dataclass(frozen=True, slots=True)
class TaskParents:
    """What one read of tasks' parents found (§4:6), and whether it could be made.

    Attributes:
        found: Each parent the read describes a task by, by its activation.
        read: Whether the read was made: ``False`` where the episodes, or the waits
            through the plan store, could not be read; each task is then described from
            where and when it was set, its parent unread.
        held: The parents whose episode the read's sight holds, finished or not, which
            alone an entry names (ADR-0457 §4:5); ``None`` where the read was not made
            through a sight that can leave one out, and each is named as built.
        waits_held: The tasks the tasks read wait on that the read's sight holds, which
            alone an entry names (ADR-0457 §4:5); ``None`` where not read through a plan
            store, and each is named as built; empty where that read failed.
    """

    found: Mapping[str, TaskParent]
    read: bool = True
    held: frozenset[str] | None = None
    waits_held: frozenset[str] | None = None

    def built_from(self, task: ScheduledTask) -> tuple[Recorded, ...]:
        """What the read gave ``task``'s entry (ADR-0394 §2:1, ADR-0395 §5:3).

        Its parent's episode's score, say and level where that episode describes it;
        nothing where no episode does, the task being described from its own record; and
        no one's, unread, where the episodes could not be read, a source the entry is
        shown without.
        """
        if not self.read:
            return UNREAD
        parent = self.found.get(task.parent)
        return () if parent is None else (parent.score,)


#: A task's due text where a task it waits on is one the sight does not hold: as though
#: no such task were written, naming none and giving no instant (ADR-0457 §4:5).
_WAITS_UNHELD: Final = "once every task it waits on has ended"


async def _waits_held(plans: Bound[PlanStore], tasks: Sequence[ScheduledTask]) -> frozenset[str]:
    """The tasks ``tasks`` wait on that ``plans`` holds (ADR-0457 §4:5).

    Raises:
        PlanningError: If the store cannot be read.
    """
    waited = list(
        dict.fromkeys(
            one for task in tasks if isinstance(task.when, DueAfterTasks) for one in task.when.tasks
        )
    )
    if not waited:
        return frozenset()
    return frozenset(one.id for one in await plans.scheduled_tasks(waited))


class TaskManager:
    """The Task Manager's queries and commands, with one implementation each (§10:4).

    The engine builds it over the holder that binds stores for a pass, the one plan
    store, and its own account of what runs; its stop is the engine's.

    **Whose sight each read is by** (ADR-0383 §7:7, §7:8). Every query and command a
    work's task calls reach, and the stop call's read of what it set up, reads and writes
    through the stores the holder binds to the calling work's sight
    (:func:`~ai_assistant.orchestration.activation_state.work_sight`), read as each store
    is reached, and fails where no work runs; save :meth:`spawn`, whose check and write
    are made through the plan store bound to the calling work's writing sight, its bounds
    by requester and by sender alone
    (:func:`~ai_assistant.orchestration.activation_state.writing_sight`; ADR-0452 §4:3,
    ADR-0455 §3:3), save a spawn naming a task the work's sight does not hold, made
    through the work's sight (ADR-0457 §4:2); and :meth:`zone_of`, which reads the person's
    zone through the writing sight to compute and render a task's times (ADR-0457 §5:4).
    The same operations from outside (§10:1,
    §10:2), :meth:`scheduled_outside_a_work`, :meth:`recent_outside_a_work`,
    :meth:`cancel_outside_a_work` and :meth:`replace`, are the owner's own acts and no
    work's (§10:5): they run with one implementation each, shared with a work's (§10:4),
    through the stores the holder binds to the sight their caller hands them, the owner's
    (ADR-0385 §3:1), and the person's zone through the person-model store bound alike.
    :meth:`tidy` and :meth:`parent_ended`, removing finished tasks, which ADR-0384 §2's
    table leaves unchanged, read the one plan store unbound (§7:8), whoever's write or end
    prompted them.
    """

    def __init__(  # noqa: PLR0913 — the holder, the store, the engine's three seams, the sensor's wake, the bounds, the zones, the clock and the id source
        self,
        *,
        stores: BoundStores,
        plans: PlanStore,
        running: Callable[[], Iterable[ActivationState]],
        is_running: Callable[[str], bool],
        starting: Callable[[str], bool],
        wake: Callable[[], None],
        limits: TaskManagerLimits,
        zones: PersonZones,
        now: Clock,
        new_task_id: Callable[[], str] | None = None,
    ) -> None:
        """Wire the Task Manager.

        Args:
            stores: The holder that binds stores for a pass (ADR-0383 §9:1), wired with
                the plan store and the memory store the schedule's episodes are read
                from (§7:9): every read and write a work makes through this goes through
                them, bound to its sight (§7:7), and every one an operation from outside
                makes, bound to the sight it is handed (ADR-0385 §3:1).
            plans: The same plan store, which holds the Task Scheduler's content, read
                unbound by :meth:`tidy` and :meth:`parent_ended` alone (§7:8).
            running: The activations the engine holds as running.
            is_running: Whether an activation is running, admitted or pushed.
            starting: Whether an occurrence was pushed to an activation that is not yet
                admitted and that no stop has named, so it is about to start
                (ADR-0352 §3:4).
            wake: Wakes the sensor, which every write to a task does (§7:2).
            limits: §12:5's chain, pending and listing bounds.
            zones: The person's zone, read for the person each task and query is for,
                which the hub's renderings tell local time in (ADR-0340 §6:1).
            now: The clock a spawn's now is read from.
            new_task_id: Mints a scheduled task's id.
        """
        self._stores = stores
        self._plans = plans
        self._running = running
        self._is_running = is_running
        self._starting = starting
        self._wake = wake
        self._limits = limits
        self._zones = zones
        self._now = now
        self._new_task_id = new_task_id or (lambda: f"task:{uuid.uuid4().hex}")

    # --- whose sight (ADR-0383 §7:7) ---

    @staticmethod
    def _sight() -> Sight:
        """The calling work's sight, read as a store is reached (§7:7, §9:2).

        Raises:
            RuntimeError: Where no admitted work is running here.
        """
        return work_sight()

    def _work_plans(self) -> Bound[PlanStore]:
        """The plan store, bound to the calling work's sight."""
        return self._stores.plans(self._sight())

    def _work_memory(self) -> Bound[MemoryStore]:
        """The memory store, bound to the calling work's sight."""
        return self._stores.memory(self._sight())

    # --- the queries (§10:2) ---

    async def zone_of(self, person: str) -> ZoneInfo:
        """``person``'s zone, which their tasks' times are read and rendered in (§3:3).

        A work's read (§7:7), made twice (ADR-0457 §5:4, §5:5): through the person-model
        store bound to its **writing sight**, the one read of that store the writing sight
        admits, to compute and render a task's times in, so they are in the person's zone
        as on ``main`` (ADR-0340 §6:1); and through the store bound to its **sight**, to
        tell whether that sight holds the part the zone came from. Where the two give
        different zones, the zone is returned unnamed (:class:`~ai_assistant.
        orchestration.task_rules.UnnamedZone`), so no rendering names it; where they
        agree, as built.
        """
        computed = await self._zones.of(person, sight=writing_sight())
        seen = await self._zones.of(person, sight=self._sight())
        if seen.key == computed.key or computed.key is None:
            return computed
        return UnnamedZone(computed.key)

    async def listing(self, spawner: Spawner) -> TaskListing:
        """The list pull: the three queries, for the person ``spawner`` is for (§4:6).

        Raises:
            PlanningError: If the plan store cannot be read.
            MemoryStoreError: If the schedule's episodes cannot be read.
        """
        zone = await self.zone_of(spawner.person)
        return TaskListing(
            running=self.running(
                spawner.person,
                asker=spawner.activation_id,
                supply=spawner.supply,
                shown=spawner.sees_running,
                zone=zone,
            ),
            scheduled=await self.scheduled(spawner.person, zone=zone),
            recent=await self.recent(spawner.person, supply=spawner.supply, zone=zone),
            listed=True,
        )

    def running(
        self,
        person: str,
        *,
        asker: str | None,
        supply: TurnSupply | None,
        shown: bool = True,
        zone: ZoneInfo | None = None,
    ) -> tuple[ActivationEntry, ...]:
        """What is running for ``person``, live from the engine (§4:6, §10:2).

        ADR-0349 §6:2: each activation understanding's in-progress section would enter
        (§5:2-§5:5), as its entry shows it (§5:6), its input read through the peer view,
        so an outside one is withheld with its mark shown (§4:7); nothing to a viewer
        whose author is not established (``shown``). Newest first, bounded by the
        listing bound. Its times are told in ``zone``, the person's (ADR-0340 §6:1), and
        in the hub's where it is ``None``.
        """
        if not shown:
            return ()
        told = self._zones.default if zone is None else zone
        entries = self._running_entries(
            self._running(), asker=asker, person=person, supply=supply, zone=told
        )
        return tuple(entries[: self._limits.listing_bound])

    @staticmethod
    def _running_entries(
        running: Iterable[ActivationState],
        *,
        asker: str | None,
        person: str,
        supply: TurnSupply | None,
        zone: ZoneInfo,
    ) -> list[ActivationEntry]:
        """Each of ``running`` the list pull's running part would show, newest first.

        Each built from its in-progress entry, whose people are its inputs' labels and
        its episode's score as it stands (ADR-0394 §2:1, reading 3).
        """
        states = {one.activation_id: one for one in running}
        entries: list[ActivationEntry] = []
        for entry in in_progress(states.values(), viewer=asker, person=person, supply=supply):
            state = states.get(entry.activation_id)
            started = None if state is None else state.started_at
            entries.append(
                ActivationEntry(
                    activation_id=entry.activation_id,
                    started="" if started is None else local_time(started, zone),
                    place=place_description(entry.channel),
                    status="running",
                    input=entry.input,
                    outside=entry.outside,
                    acted=entry.acted,
                    assistants=not entry.outside and parties_are_assistants(entry.parties),
                    built_from=entry_built_from(entry).parts,
                )
            )
        return entries

    async def scheduled(
        self, person: str, *, zone: ZoneInfo | None = None
    ) -> tuple[TaskEntry, ...]:
        """``person``'s pending scheduled tasks, each with its parent (§4:6, §10:2).

        Their times are told in ``zone``, or in ``person``'s, read here, where it is
        ``None`` (ADR-0340 §6:1).

        A work's query, by its sight (ADR-0383 §7:7).

        Raises:
            PlanningError: If the plan store cannot be read.
            RuntimeError: Where no admitted work is running here.
        """
        return await self._scheduled(
            self._work_plans(), self._work_memory(), person, zone, self.zone_of
        )

    async def scheduled_outside_a_work(
        self, person: str, *, sight: Sight, zone: ZoneInfo | None = None
    ) -> tuple[TaskEntry, ...]:
        """:meth:`scheduled`, asked from outside, the owner's own act (§10:2, §10:5).

        Through the stores bound to ``sight``, the owner's (ADR-0385 §3:1): a task it does
        not see is listed nowhere, as one never written.

        Raises:
            PlanningError: If the plan store cannot be read.
        """
        return await self._scheduled(
            self._stores.plans(sight),
            self._stores.memory(sight),
            person,
            zone,
            partial(self._zones.of, sight=sight),
        )

    async def _scheduled(
        self,
        plans: Bound[PlanStore],
        memory: Bound[MemoryStore],
        person: str,
        zone: ZoneInfo | None,
        read_zone: Callable[[str], Awaitable[ZoneInfo]],
    ) -> tuple[TaskEntry, ...]:
        """The one implementation of the pending query, over ``plans`` and ``memory``."""
        held = await plans.person_scheduled_tasks(person, [OccurrenceState.PENDING])
        told = await read_zone(person) if zone is None else zone
        shown = held[: self._limits.listing_bound]
        parents = await self._parents(memory, shown, plans)
        return tuple(self.entry(one, told, parents=parents) for one in shown)

    async def still_live(
        self,
        activation_id: str,
        *,
        person: str,
        viewer: str | None,
        supply: TurnSupply | None,
    ) -> StillLive:
        """What ``activation_id`` set up that is still live below it (ADR-0352 §3:1-§3:6).

        *Below* is ADR-0350 §9:6's walk, made as a read (§3:2): the tasks it spawned, and
        the tasks spawned by those tasks' activations in turn, whether or not those
        activations have ended. Each task with an occurrence pending is shown as the list
        pull shows one, with its parent's description (§3:3), in the order written; each
        activation running from a task below as the list pull's running part shows one,
        and one pushed and not yet admitted as starting under its task (§3:4), oldest
        first. A marked task and an outside input are withheld with their mark (§3:5).
        Each part shows at most the listing bound and counts the rest (§3:6). It reads
        only, and is called once the stop's record is written, or the activation was
        found ended or stopped. ``viewer``, the stop call's own activation, is never
        shown, and a running one ``supply`` does not admit is not shown, as the list pull
        shows neither.

        The person's zone is read first, and what runs below is read into entries in the
        walk's own step (:meth:`_below`), so nothing awaited after it, the parents' read
        included, can change what it shows as running or starting.

        Each entry carries the people of what built it, from the reads that built it
        (ADR-0394 §2:1), and so does each task and activation the counts count: a task's
        score and mark from the walk's read of it.

        Never raises but for a cancellation: where the tasks or the person's zone cannot
        be read, what it answers says it was not read, and is built from no record.
        """
        try:
            zone = await self.zone_of(person)
            below = await self._below(
                activation_id,
                lambda tasks: self._live(
                    tasks, viewer=viewer, person=person, supply=supply, zone=zone
                ),
            )
        except PlanningError, PersonModelStoreError:
            _log.warning("stop_set_up_unread", stage="acting", reason="store_failed")
            return StillLive(read=False)
        pending = [task for task in below.tasks if task.pending]
        bound = self._limits.listing_bound
        shown = pending[:bound]
        parents = await self.parents(shown)
        tasks = tuple(self.entry(one, zone, parents=parents) for one in shown)
        return StillLive(
            tasks=tasks,
            more_tasks=len(pending) - len(shown),
            activations=below.activations[:bound],
            more_activations=max(0, len(below.activations) - bound),
            more_from=tuple(part for one in pending[bound:] for part in _task_built_from(one)),
            more_live_from=tuple(
                part for one in below.activations[bound:] for part in one.built_from
            ),
        )

    def _live(
        self,
        tasks: Sequence[ScheduledTask],
        *,
        viewer: str | None,
        person: str,
        supply: TurnSupply | None,
        zone: ZoneInfo,
    ) -> tuple[ActivationEntry | StartingEntry, ...]:
        """Each activation running or starting from ``tasks``, as it is now, oldest first.

        Read in one synchronous step, into entries that nothing later changes: a running
        one as the list pull's running part shows it, and one pushed and not yet admitted
        as starting under its task (§3:4), built from that task as ``tasks`` read it.
        """
        from_task = {one: task for task in tasks for one in task.activations}
        live = [one for one in self._running() if one.activation_id in from_task]
        running = self._running_entries(live, asker=viewer, person=person, supply=supply, zone=zone)
        held = {one.activation_id for one in live if not one.ended}
        starting = [
            StartingEntry(task_id=task.id, built_from=_task_built_from(task))
            for one, task in from_task.items()
            if one not in held and one != viewer and self._starting(one)
        ]
        return (*reversed(running), *starting)

    async def _below(
        self,
        activation_id: str,
        live: Callable[[Sequence[ScheduledTask]], tuple[ActivationEntry | StartingEntry, ...]],
    ) -> _Below:
        """Every task below ``activation_id``, in the order written, and what runs from them.

        The walk finds every activation below, level by level; the tasks they spawned
        are then read in one read over all of them, which gives the store's order of
        writing across levels (§3:6): a child step's task written before a later direct
        spawn of the stopped activation is listed first.

        **The schedule moves on while it is read** (§3:1-§3:2). Where that read shows an
        activation the walk had not reached, pushed since and perhaps ended after
        spawning a step of its own, the walk goes on from it. Once it shows none, what
        runs and what is starting is read by ``live`` in one synchronous step, and the
        tasks are read once more: where they are as they were, nothing below that read
        reached spawned, started or ended between the schedule's read and what runs, so
        an activation ``live`` no longer found running had ended with nothing more below
        it. Where they moved, it all goes again. Every pass after the first is caused by
        a write below the stopped activation, which the chain and pending limits bound
        (ADR-0350 §9:7-§9:8), so it ends.

        Raises:
            PlanningError: If the plan store cannot be read.
        """
        plans = self._work_plans()
        walked = [activation_id]
        frontier = [activation_id]
        while True:
            while frontier:
                frontier = _unwalked(await plans.spawned_tasks(frontier), walked)
            ordered = await plans.spawned_tasks(walked)
            frontier = _unwalked(ordered, walked)
            if frontier:
                continue
            activations = live(ordered)
            again = await plans.spawned_tasks(walked)
            if _schedule_shape(again) == _schedule_shape(ordered):
                return _Below(tasks=again, activations=activations)
            frontier = _unwalked(again, walked)

    async def parents(self, tasks: Sequence[ScheduledTask]) -> TaskParents:
        """Where and when each of ``tasks``' parents started, from the record (§4:6, §9:4).

        A task's parent is the activation that spawned it, or on a replace the replaced
        task's, so where and when the task was set may describe the replacing spawn
        instead. Each is read only as its finished episode (ADR-0350 §6:6): no running
        activation's state is read through the pointer, and an open episode reaches no
        model (ADR-0286 §6:4). A parent still running, one whose episode is not held or
        came from no place, and every one where the episodes cannot be read, is left
        out, and its task is then described from where and when it was set, which is its
        parent's own unless a replace wrote it; where the episodes cannot be read, what
        it answers says so (ADR-0394 §2:1). A work's read, by its sight (§7:7).
        """
        return await self._parents(self._work_memory(), tasks, self._work_plans())

    async def _parents(
        self,
        memory: Bound[MemoryStore],
        tasks: Sequence[ScheduledTask],
        plans: Bound[PlanStore] | None = None,
    ) -> TaskParents:
        """The one implementation of :meth:`parents`, over ``memory``.

        With ``plans``, which parents' episodes ``memory`` holds, and which tasks the
        tasks wait on ``plans`` holds, each read through the same sight, so an entry names
        none it does not hold (ADR-0457 §4:5). Where ``plans`` cannot be read it fails
        closed, never raising (pre-review B-M1; ``main`` read no plan store here): no wait
        and no parent is named, and the read is said not made, as where the episodes
        cannot be read, so :meth:`parents`, :meth:`described` and :meth:`still_live`
        keep their contracts.
        """
        found: dict[str, TaskParent] = {}
        try:
            waits_held = None if plans is None else await _waits_held(plans, tasks)
        except PlanningError:
            _log.warning("task_waits_unread", stage="task_scheduler", reason="store_failed")
            return TaskParents(found, read=False, held=frozenset(), waits_held=frozenset())
        rest = sorted({one.parent for one in tasks})
        if not rest:
            return TaskParents(found, waits_held=waits_held)
        try:
            raw = await memory.get_many([f"activation:{one}" for one in rest])
        except MemoryStoreError:
            _log.warning("task_parent_unread", stage="task_scheduler", reason="store_failed")
            return TaskParents(
                found,
                read=False,
                held=None if plans is None else frozenset(),
                waits_held=waits_held,
            )
        held = (
            None if plans is None else frozenset(one for one in rest if f"activation:{one}" in raw)
        )
        read = without_open_episodes(raw)
        for one in rest:
            record = read.get(f"activation:{one}")
            if not isinstance(record, EpisodicMemory):
                continue
            processing = record.processing_record
            if processing is not None and processing.trigger.channel is not None:
                found[one] = TaskParent(
                    processing.trigger.channel, processing.started_at, Recorded.of(record)
                )
        return TaskParents(found, held=held, waits_held=waits_held)

    async def described(
        self, task: ScheduledTask, zone: ZoneInfo, *, spawner: Spawner | None = None
    ) -> TaskEntry:
        """``task`` as :meth:`entry` shows it, its parent read from the record (§4:6)."""
        return self.entry(task, zone, spawner=spawner, parents=await self.parents((task,)))

    async def recent(
        self, person: str, *, supply: TurnSupply | None, zone: ZoneInfo | None = None
    ) -> tuple[ActivationEntry, ...]:
        """The activations the Task Scheduler started for ``person`` that ended last (§7:9).

        Read from the schedule's episodes, newest first, bounded by the listing bound,
        their times told in ``zone``, or ``person``'s where it is ``None``. Each says
        where its messages went, read from their effect records (ADR-0350 §12:8), or
        nothing of it where those cannot be read.

        A work's query, by its sight (ADR-0383 §7:7).

        Raises:
            MemoryStoreError: If the episodes cannot be read.
            RuntimeError: Where no admitted work is running here.
        """
        told = await self.zone_of(person) if zone is None else zone
        return await self._recent(
            self._work_plans(), self._work_memory(), person, supply=supply, zone=told
        )

    async def recent_outside_a_work(
        self,
        person: str,
        *,
        sight: Sight,
        supply: TurnSupply | None,
        zone: ZoneInfo | None = None,
    ) -> tuple[ActivationEntry, ...]:
        """:meth:`recent`, asked from outside, the owner's own act (§10:2, §10:5).

        Through the stores bound to ``sight``, the owner's (ADR-0385 §3:1): an episode,
        or an effect record, it does not see is read as one never written.

        Raises:
            MemoryStoreError: If the episodes cannot be read.
        """
        told = await self._zones.of(person, sight=sight) if zone is None else zone
        return await self._recent(
            self._stores.plans(sight),
            self._stores.memory(sight),
            person,
            supply=supply,
            zone=told,
        )

    async def _recent(
        self,
        plans: Bound[PlanStore],
        memory: Bound[MemoryStore],
        person: str,
        *,
        supply: TurnSupply | None,
        zone: ZoneInfo,
    ) -> tuple[ActivationEntry, ...]:
        """The one implementation of the ran-lately query, over ``plans`` and ``memory``."""
        told = zone
        page = await memory.channel_episodes(SCHEDULE, limit=self._limits.listing_bound)
        shown: list[ActivationEntry] = []
        for row in reversed(page.entries):
            record = row.record
            processing = record.processing_record
            if processing is None or processing.is_open:
                continue
            # ADR-0368 §9:5: the episode is the person's where its facts make it theirs.
            if (
                persons_work(
                    processing.facts_now, held_senders(processing.trigger, processing.joined)
                )
                != person
            ):
                continue
            if supply is not None and not admitted_to_understanding(supply, (record,)):
                continue
            outside = holds_outside(processing.trigger, processing.understanding, processing.joined)
            payload = processing.trigger.payload
            text = getattr(payload, "text", None)
            status = _ended_text(processing.status, processing.reason)
            shown.append(
                ActivationEntry(
                    activation_id=processing.activation_id,
                    started=local_time(processing.started_at, told),
                    place=place_description(SCHEDULE),
                    status=status,
                    input=None if outside or not isinstance(text, str) else _brief(text),
                    outside=outside,
                    # ADR-0394 §2:1, ADR-0395 §5:3: built from its episode, as this read
                    # gave it.
                    built_from=(Recorded.of(record),),
                )
            )
        return await self._where_written(plans, shown)

    async def _where_written(
        self, plans: Bound[PlanStore], entries: Sequence[ActivationEntry]
    ) -> tuple[ActivationEntry, ...]:
        """``entries``, each with where its messages went, from their effect records.

        A message done went into its place; one whose outcome is not known, unfinished or
        unknown, may have; one not done went nowhere (ADR-0306 §5:5). Where the records
        cannot be read, nothing is said of where any spoke.

        Each entry is then built from every message effect record of its whose place it
        shows, whatever that record's outcome, as this one read gave them (ADR-0394 §2:1);
        where the records cannot be read, it is shown without them, so it is no one's.
        """
        if not entries:
            return ()
        try:
            effects = await plans.activation_effects([one.activation_id for one in entries])
        except PlanningError:
            _log.warning("task_messages_unread", stage="task_scheduler", reason="store_failed")
            return tuple(replace(one, built_from=(*one.built_from, *UNREAD)) for one in entries)
        wrote: dict[str, dict[str, None]] = {}
        unknown: dict[str, dict[str, None]] = {}
        messages: dict[str, list[ActivationEffect]] = {}
        for effect in effects:
            if effect.is_call or effect.place is None:
                continue
            messages.setdefault(effect.activation_id, []).append(effect)
            if effect.outcome is ToolOutcome.SUCCEEDED:
                wrote.setdefault(effect.activation_id, {})[effect.place] = None
            elif effect.outcome is not ToolOutcome.FAILED:
                unknown.setdefault(effect.activation_id, {})[effect.place] = None
        told: list[ActivationEntry] = []
        for one in entries:
            done = tuple(wrote.get(one.activation_id, {}))
            maybe = tuple(
                place for place in unknown.get(one.activation_id, {}) if place not in done
            )
            places = {*done, *maybe}
            told.append(
                replace(
                    one,
                    wrote_into=done,
                    may_have_written_into=maybe,
                    built_from=(
                        *one.built_from,
                        *(
                            # An effect record carries no say or level (ADR-0395 §4:1).
                            Recorded(people=effect.placement.reach, said=NOTHING)
                            for effect in messages.get(one.activation_id, ())
                            if effect.place in places
                        ),
                    ),
                )
            )
        return tuple(told)

    def entry(
        self,
        task: ScheduledTask,
        zone: ZoneInfo,
        *,
        parents: TaskParents,
        spawner: Spawner | None = None,
    ) -> TaskEntry:
        """``task`` as a listing shows it, with the hub's renderings from its record.

        Its times in ``zone``, the person's, or its rule's own (ADR-0340 §6:1); for a
        rule, the rule in words (§8:2). For the task ``spawner``'s spawn wrote, the
        read-back too (§6:2), which says the line may still message the person where the
        line's chat is on the spawner's place list. Its parent is described from what
        ``parents``, as :meth:`parents` read them, found of it, and from where and when
        the task was set where they found none (ADR-0350 §4:6).

        It is built from ``task``, as the read that gave it says its score and its mark,
        and from what ``parents`` gave it (ADR-0394 §2:1).

        **As though nothing the sight does not hold were written** (ADR-0457 §4:5): its
        wait names only the tasks ``parents`` found held, and where any task it waits on
        is not, it falls due "once every task it waits on has ended", with no instant; its
        parent is named only where its episode is held.
        """
        parent = parents.found.get(task.parent)
        waits = task.when.tasks if isinstance(task.when, DueAfterTasks) else ()
        waits_held = parents.waits_held
        unheld = waits_held is not None and any(one not in waits_held for one in waits)
        occurrence = shown_occurrence(task)
        now = self._now()
        shown = task_zone(task, zone)
        started_in, started_at = (
            (task.set_in, task.set_at) if parent is None else (parent.channel, parent.started_at)
        )
        who = (
            "a scheduled step"
            if started_in.channel_type == SCHEDULE.channel_type
            # ADR-0362 §3:4-§3:5: a ticket's spawn in the approval's own activation is the
            # person's by their tap on its card, not by a message.
            else "the person's tap on a card"
            if started_in.channel_type == APPROVALS
            else "the person's message"
            if task.author is ScheduledTaskAuthor.PERSON
            else "the assistant"
        )
        line = spawner is not None and any(
            (channel := place_channel(one)) is not None and channel.channel_type == "telegram"
            for one in spawner.places
        )
        return TaskEntry(
            task_id=task.id,
            state=outcome_text(occurrence),
            falls_due=_WAITS_UNHELD if unheld else when_text(task, zone, now=now),
            waits_on=tuple(one for one in waits if waits_held is None or one in waits_held),
            instruction=None if task.outside_content else _brief(task.instruction),
            outside=task.outside_content,
            places=tuple(place_of(one) for one in task.places),
            parent=(task.parent if parents.held is None or task.parent in parents.held else None),
            parent_text=(
                f"spawned by {who} in {place_description(started_in)}, "
                f"{local_time(started_at, shown)}"
            ),
            author=task.author.value,
            repeats=(
                rule_text(task.when, today=now.astimezone(shown).date(), zone=shown)
                if isinstance(task.when, DueOnRule)
                else None
            ),
            read_back=(None if spawner is None else read_back(task, zone, now=now, line=line)),
            built_from=(*_task_built_from(task), *parents.built_from(task)),
        )

    # --- the commands (§10:2) ---

    async def spawn(  # noqa: PLR0913 — the spawner, what it states, the record it is claimed under, and the claim's two
        self,
        spawner: Spawner,
        *,
        instruction: str,
        when: TaskWhen,
        places: tuple[ChannelIdentity, ...],
        replaces: str | None,
        effect: ActivationEffect,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool,
        first_due_at: datetime | None = None,
        said: WriteScore | None = None,
    ) -> ScheduledTaskWrite:
        """Write a spawn's task, claiming its effect record in the one step (§3:3).

        ``first_due_at`` is a rule's first occurrence, as :func:`spawn_when` computed it
        in the zone the rule is read in (ADR-0340 §4:5, §9:5).

        ``said`` is what the call's instruction is scored from, as the setting work's state
        gives it (``ActivationState.call_written``): the work's say and level, with its
        tapper's voice beside them where it runs under a ticket, and the activation's score
        (ADR-0438 §3:1, §4:1). ``None``, the default, is the setting work's own when acting
        runs it (ADR-0395 §4:3, ``ActivationState.written_now``).

        A work's write, through the plan store bound to its writing sight (ADR-0383 §7:5),
        its bounds by requester and by sender alone (ADR-0452 §4:3, ADR-0455 §3:3,
        :func:`~ai_assistant.orchestration.activation_state.writing_sight`); **save where
        it names a task its work's sight does not hold** (ADR-0457 §4:2, §4:3): where a task
        it names in ``replaces`` or in its wait, or a task the task it replaces waits on, is
        one the plan store bound to the work's sight does not give back, its whole step is
        made through that store, which answers in its own order, the claim's answers first,
        each such task as one never written. The choice is made after this member's own
        refusals and before the step, by a read that answers and writes nothing
        (:meth:`_names_unheld`).

        **Made only where that sight, as it stands at the write, sees the task it writes**
        (ADR-0388 §6:2): the store checks the write against the chain and pending limits,
        the replace and the wait, which are figures of the tasks the bound store holds
        (§6:1), so a work whose sight would not hold the task is not made the write. From
        ADR-0420's PI-a the sight sees the task by its score's stamps (§6:7), in place of
        the domain of its person, so it is judged once that score is made
        (:meth:`_spawned`). The sight is read here, at the write, not at the offer.

        **And only where the work is still the spawner's person's** (ADR-0452 §7: spawning
        is a person's work's, ``Engine._scheduling``): the offer is fixed at the pass's
        start, so a work that became no person's since, one a join gave an unidentified
        or an entity sender, is refused here, read at the write as ``_asker`` reads it
        each round; on ``main`` the guard by home refused it alike.

        Raises:
            ClaimStopped: If the store holds a stop record for the spawner.
            PlanningError: If the spawn does not validate or the store fails.
            _NotOffered: If the work's writing sight does not see the task, or the work
                is no longer the spawner's person's: nothing is written, and the call is
                answered as one not offered to the work.
        """
        state = _setting_work()
        if persons_work(state.work_facts, state.held_senders) != spawner.person:
            raise _NotOffered
        # ADR-0452 §4:3, ADR-0455 §3:3: the write check and the store it writes through read
        # the writing sight; ADR-0457 §4:2, §4:3: the work's sight's store where the spawn
        # names a task that sight does not hold.
        sight = writing_sight()

        async def unheld() -> Bound[PlanStore] | None:
            return self._work_plans() if await self._names_unheld(replaces, when) else None

        return await self._spawned(
            self._stores.plans(sight),
            spawner,
            seen_by=sight,
            # ADR-0457 §4:3: chosen after this member's own refusals, ``_NotOffered``'s
            # among them (pre-review B-m1), and before the step.
            unheld=unheld,
            # ADR-0395 §4:3: the instruction's say and level are the setting work's as its
            # state holds them when acting runs this call; a ticket's, its tapper's beside
            # them (ADR-0438 §4:1); with the activation's score (§3:1).
            said=_work_said() if said is None else said,
            # ADR-0394 §3:5: its mark and its score are the setting work's, on its state
            # when acting runs this call.
            setting=_setting_work(),
            instruction=instruction,
            when=when,
            places=places,
            replaces=replaces,
            effect=effect,
            match=match,
            deliberate_repeat=deliberate_repeat,
            first_due_at=first_due_at,
        )

    async def _names_unheld(self, replaces: str | None, when: TaskWhen) -> bool:
        """Whether a spawn names a task the calling work's sight does not hold (ADR-0457 §4:2).

        A task it names in ``replaces`` or in its wait, or a task the task it replaces
        waits on, that the plan store bound to the work's sight does not give back: one
        that sight does not hold, or one never written, which it reads the same way
        (§4:3). A read alone: it answers nothing and writes nothing.

        Raises:
            PlanningError: If the plan store cannot be read.
        """
        named = list(
            dict.fromkeys(
                (
                    *(() if replaces is None else (replaces,)),
                    *(when.tasks if isinstance(when, DueAfterTasks) else ()),
                )
            )
        )
        if not named:
            return False
        plans = self._work_plans()
        held = {one.id: one for one in await plans.scheduled_tasks(named)}
        if any(one not in held for one in named):
            return True
        replaced = None if replaces is None else held[replaces]
        if replaced is None or not isinstance(replaced.when, DueAfterTasks):
            return False
        waited = list(replaced.when.tasks)
        found = {one.id for one in await plans.scheduled_tasks(waited)}
        return any(one not in found for one in waited)

    async def _spawned(  # noqa: PLR0913 — the store, the spawner, what it states, the record it is claimed under, and the claim's two
        self,
        plans: Bound[PlanStore],
        spawner: Spawner,
        *,
        said: tuple[SayField, LevelField] | WriteScore,
        setting: ActivationState | None = None,
        instruction: str,
        when: TaskWhen,
        places: tuple[ChannelIdentity, ...],
        replaces: str | None,
        effect: ActivationEffect,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool,
        first_due_at: datetime | None,
        seen_by: Sight | None = None,
        unheld: Callable[[], Awaitable[Bound[PlanStore] | None]] | None = None,
    ) -> ScheduledTaskWrite:
        """Write a spawn's task through ``plans``: a work's bound store, or the replace's.

        ``unheld``, a work's spawn's, gives the store its step is made through in place of
        ``plans`` where the spawn names a task the work's sight does not hold, and ``None``
        where it does not (ADR-0457 §4:2); it is read only once ``seen_by``'s check has
        passed, so the choice follows every refusal of this member's own (§4:3).

        ``said`` is its instruction's say and level (ADR-0395 §4:1, §4:3): the setting
        work's when acting runs the call, with the activation's score it takes in
        (ADR-0438 §3:1), or the owner's own act's for a replace, which no work writes.
        ``setting`` is the setting work's state, whose mark the task records and is scored
        by (ADR-0394 §3:5, ADR-0393 §4:3); ``None`` for a replace, the owner's own act and
        no work's, whose task is scored for its home's people, and that is its mark too.
        ``seen_by`` is the writing work's sight, which must see the task by its score
        (ADR-0388 §6:2, ADR-0420 §6:7); ``None`` for the replace, the owner's own act.
        Read by its stamps with no maker, as a request's guard is: ADR-0388 §6:2 makes a
        write the store checks against a limit "only where the writer's sight, as it
        stands at the write, sees the home the record lands in", which from PI-a is the
        task by its stamps; a maker would pass every spawn, its writer's own. After
        ADR-0448 §3:1's fallback such a spawn is refused, not written (ADR-0452 §4:1,
        §4:2).

        Raises:
            _NotOffered: If ``seen_by`` does not see the task: nothing is written.
        """
        set_at = self._now()
        home = RecordHome.person(spawner.person)
        # ADR-0393 §4:4, §5:4, ADR-0394 §3:5: while the mark is not kept, the task is
        # scored for its home's people, the person it is for, and that is its mark too;
        # once it is, the setting work's mark as acting runs the call is both. ADR-0417
        # §6's plans row, §9:3: its instruction's say and level at that reach, converted,
        # so its derived reach and mark are that one people set; a work's, taken together
        # with the activation's score as it stands at the spawn (ADR-0438 §3:1).
        score = _spawn_score(
            said,
            home_score(home, at=set_at) if setting is None else setting.score_at(home, set_at),
        )
        # Refused before an id is minted: a task its writer would not see is never made.
        if seen_by is not None and not seen_by.sees(score):
            raise _NotOffered
        chosen = None if unheld is None else await unheld()
        if chosen is not None:
            plans = chosen
        spawn = TaskSpawn(
            id=self._new_task_id(),
            # ADR-0418 §5:3, §5:5: the setting work's requesters, or the confirmer's
            # alone for a call run under a ticket (:func:`_ticket_caller`), written once.
            requesters=spawner.requesters,
            setting_connection=spawner.connection,
            score=score,
            when=when,
            places=places,
            instruction=instruction,
            set_in=spawner.set_in,
            set_at=set_at,
            outside_content=spawner.read_outside_content,
            replaces=replaces,
            first_due_at=first_due_at,
        )
        written = await plans.write_scheduled_task(
            spawn,
            effect,
            match=match,
            deliberate_repeat=deliberate_repeat,
            replace_any=spawner.carries_the_persons,
            chain_limit=self._limits.chain_limit,
            pending_limit=self._limits.pending_limit,
        )
        if written.answer is TaskWriteAnswer.WRITTEN:
            self._wake()
            if replaces is not None:
                await self.tidy([replaces])
        return written

    async def ticket_tap(self, request_id: str) -> ApprovalTap | None:
        """The tap that answered the approval request ``request_id``, as the store holds it.

        A ticket's call is its tapper's, at the level the tap came by (ADR-0367 §5:5,
        ADR-0377 §4:2), which the request's answer records (§4:1).

        Returns:
            The answer; ``None`` where the store holds no such request, or it is
            unanswered.

        Raises:
            PlanningError: If the plan store cannot be read.
        """
        found = await self._work_plans().approval_requests([request_id])
        return found[0].answer if found else None

    async def cancel(
        self, task_id: str, *, person: str | None = None, spawned_by: str | None = None
    ) -> ScheduledTaskCancel:
        """Cancel what is pending of a task (§9:5); it stops nothing running.

        ``person`` and ``spawned_by`` are §4:4's checks for planning's cancel. A work's
        write, through the plan store bound to its sight (ADR-0383 §7:5): a task it does
        not see is cancelled as one never written.

        Raises:
            PlanningError: If the store fails.
            RuntimeError: Where no admitted work is running here.
        """
        return await self._cancel(self._work_plans(), task_id, person=person, spawned_by=spawned_by)

    async def cancel_outside_a_work(self, task_id: str, *, sight: Sight) -> ScheduledTaskCancel:
        """The Task Manager's cancel command, from outside, the owner's own act (§10:2).

        A structured act naming one operation (§10:5), with neither of §4:4's checks,
        written through the plan store bound to ``sight``, the owner's (ADR-0385 §3:1): a
        task it does not see is cancelled as one never written, and nothing changes.

        Raises:
            PlanningError: If the store fails.
        """
        return await self._cancel(self._stores.plans(sight), task_id, person=None, spawned_by=None)

    async def _cancel(
        self,
        plans: Bound[PlanStore],
        task_id: str,
        *,
        person: str | None,
        spawned_by: str | None,
    ) -> ScheduledTaskCancel:
        """The one implementation of the cancel, through ``plans``."""
        cancelled = await plans.cancel_scheduled_task(task_id, person=person, spawned_by=spawned_by)
        if cancelled.task is not None:
            self._wake()
            await self.tidy([task_id])
        return cancelled

    async def replace(
        self, task_id: str, *, sight: Sight, instruction: str, when: TaskWhen
    ) -> ScheduledTaskWrite:
        """The Task Manager's replace command, from outside (§9:4, §10:2).

        A structured act naming one operation (§10:5): it writes the new task, which takes
        the replaced task's parent, suggested places and chain length, claimed under an
        effect record of the command's own, and is the person's act. A rule's first
        occurrence is computed in its own zone or the person's (ADR-0340 §4:5).

        **The owner's own command, and no work's** (§10:5): no work runs, so it reads and
        writes the plan store, and reads the person's zone, through the stores bound to
        ``sight``, the owner's sight its caller made for it (ADR-0385 §3:1). A task that
        sight does not see is one not held, and nothing is written.

        Raises:
            PlanningError: If the store fails, the task is not held, a rule names a zone
                ``zoneinfo`` does not resolve (ADR-0340 §3:5), or it yields no occurrence
                later than now (§4:4). Nothing is written.
            PersonModelStoreError: If the person's zone cannot be read, which a rule
                naming none is computed in. Nothing is written.
        """
        plans = self._stores.plans(sight)
        held = await plans.scheduled_tasks([task_id])
        if not held:
            msg = f"the Task Scheduler holds no task {task_id}"
            raise PlanningError(msg)
        replaced = held[0]
        first = None
        if isinstance(when, DueOnRule):
            if when.zone is None:
                zone = await self._zones.of(replaced.person, sight=sight)
            else:
                named = resolve_zone(when.zone)
                if named is None:
                    msg = "the rule names a zone that is not an IANA zone name (ADR-0340 §3:5)"
                    raise PlanningError(msg)
                zone = named
            first = first_occurrence(when, zone, now=self._now())
            if first is None:
                msg = "the rule yields no occurrence later than now (ADR-0340 §4:4)"
                raise PlanningError(msg)
        command = str(uuid.uuid4())
        effect = _command_effect(command, self._now())
        # The command is the person's act and no work's (§10:5): the new task, whose
        # instruction is the command's, records no connection and never what the replaced
        # task's setting work established (ADR-0368 §6:4; ADR-0350 §9:4 passes on parent,
        # places and chain alone). Its requesters are the person (ADR-0418 §5:3), and its
        # setting level the instruction's score's: the owner's command at normal (ADR-0420
        # §9:1), where the built record held none (ADR-0439 §7:4).
        spawner = Spawner(
            activation_id=command,
            person=replaced.person,
            authority=replaced.person,
            set_in=replaced.set_in,
            # ADR-0418 §5:3: a task the person sets has the person as its requesters; its
            # setting level is read from the instruction's score (§5:7), which holds the
            # owner's command at normal (ADR-0420 §9:1).
            requesters=(replaced.person,),
        )
        written = await self._spawned(
            plans,
            spawner,
            # ADR-0395 §3's row for the owner's own act outside any work: the owner's say,
            # lowering nothing.
            said=(Say.owner(), LOWERS_NOTHING),
            instruction=instruction,
            when=when,
            places=(),
            replaces=task_id,
            effect=effect,
            match=None,
            deliberate_repeat=False,
            first_due_at=first,
        )
        if written.answer is TaskWriteAnswer.WRITTEN:
            await plans.finish_activation_effect(effect.id, ToolOutcome.SUCCEEDED)
        return written

    # --- keeping the schedule (§7:8) ---

    async def tidy(self, task_ids: Iterable[str]) -> None:
        """Remove each named task once nothing of it or below it is live (§7:8).

        **Unbound** (ADR-0383 §7:8): removing finished tasks selects them by a state and
        reads nothing of their content, a job ADR-0384 §2's table leaves unchanged, so it
        reads the plan store as it does today, whoever's write or end prompted it.

        A task whose parent still runs is kept. Each task removed may let the task above
        it, and the tasks it waited on, go in turn. Never raises but for a cancellation:
        a removal not made now is made at a later tidy, and nothing reads a task kept a
        little longer as anything but kept.
        """
        # A task kept now may go once another in the walk is removed, so one is read
        # again whenever a removal names it: each entry after the first is added by a
        # removal, and the store holds finitely many tasks, so the walk ends.
        work = list(dict.fromkeys(task_ids))
        while work:
            task_id = work.pop()
            try:
                held = await self._plans.scheduled_tasks([task_id])
                if not held or self._is_running(held[0].parent):
                    continue
                task = held[0]
                if not await self._plans.remove_scheduled_task(task_id):
                    continue
                above = await self._plans.scheduled_lineage(task.parent)
            except PlanningError:
                _log.warning("task_tidy_failed", stage="task_scheduler", reason="store_failed")
                continue
            if above:
                work.append(above[-1].id)
            if isinstance(task.when, DueAfterTasks):
                work.extend(task.when.tasks)

    async def parent_ended(self, activation_id: str) -> None:
        """An activation ended: the tasks it spawned may now be removed (§7:8).

        **Unbound** (ADR-0383 §7:8): removing finished tasks, as :meth:`tidy`, a job
        ADR-0384 §2's table leaves unchanged.
        """
        try:
            spawned = await self._plans.spawned_tasks([activation_id])
        except PlanningError:
            _log.warning("task_tidy_failed", stage="task_scheduler", reason="store_failed")
            return
        if spawned:
            await self.tidy(one.id for one in spawned)


@dataclass(frozen=True, slots=True)
class _Below:
    """What :meth:`TaskManager._below` read: the tasks, and what ran or was starting."""

    tasks: tuple[ScheduledTask, ...]
    activations: tuple[ActivationEntry | StartingEntry, ...]


def _schedule_shape(tasks: Iterable[ScheduledTask]) -> tuple[object, ...]:
    """What of ``tasks`` a walk reads: each task and its occurrences' states and pushes."""
    return tuple(
        (task.id, tuple((one.number, one.state, one.activations) for one in task.occurrences))
        for task in tasks
    )


def _task_built_from(task: ScheduledTask) -> tuple[Recorded, ...]:
    """What a task's record gives what is built from it: its score and its mark, say, level.

    ADR-0394 §2:1: the record's score, and the mark it records, which are its
    instruction's people; ADR-0395 §5:3: the say and level its instruction carries.
    """
    return (Recorded.of(task), Recorded(people=task.mark, said=NOTHING))


def _unwalked(tasks: Iterable[ScheduledTask], walked: list[str]) -> list[str]:
    """Each activation ``tasks`` were pushed to that ``walked`` lacks, now added to it."""
    found: list[str] = []
    for task in tasks:
        for one in task.activations:
            if one not in walked:
                walked.append(one)
                found.append(one)
    return found


def _ended_text(status: ProcessingStatus | None, reason: ProcessingReason | None) -> str:
    """How an ended activation's episode froze, in words."""
    if status is None:
        return "ended"
    return status.value if reason is None else f"{status.value} ({reason.value})"


def _spawn_score(said: tuple[SayField, LevelField] | WriteScore, placement: Placement) -> Score:
    """A spawn's score at ``placement``: a work's by ADR-0438 §3:1, an act's as built."""
    if isinstance(said, WriteScore):
        return said.at(placement)
    return converted_score(*said, placement)


def _work_said() -> WriteScore:
    """The say and level the setting work's state holds now (ADR-0395 §4:3, §5:6).

    ``ActivationState.written_now``: with them, the activation's score as a write it makes
    now takes it in (ADR-0438 §3:1, §3:3), read at the same moment.

    Raises:
        RuntimeError: Where no admitted work is running here, which has no say to set a
            task under.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a task has no say to be written with"
        raise RuntimeError(msg)
    return state.written_now()


def _call_said(call: ToolCall) -> WriteScore | None:
    """What ``call`` writes is scored from, as the setting work's state gives it (§10:2).

    ``ActivationState.call_written``: the work's say and level, a ticket's call's tapper's
    voice beside them (ADR-0438 §4:1), and the activation's score; ``None`` where no
    admitted work is running here, which :meth:`TaskManager.spawn` then refuses as it
    refuses a spawn with no say to write.
    """
    state = active_state()
    return None if state is None else state.call_written(call)


def _setting_work() -> ActivationState:
    """The setting work's state as acting runs its call (ADR-0394 §3:5).

    Raises:
        RuntimeError: Where no admitted work is running here, which sets no task.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a task has no mark to be written with"
        raise RuntimeError(msg)
    return state


def _command_effect(command: str, at: datetime) -> ActivationEffect:
    """The effect record a Task Manager's replace is claimed under (§10:2).

    A call's effect names the round that proposed it (ADR-0307 §10); the command's is
    its own, named for it. The command is the owner's own act and no work's (§10:5), so
    the record takes the owner's domain (ADR-0383 §4:5), never one a model or the
    replaced task names.
    """
    home = RecordHome.owners()
    return ActivationEffect(
        id=f"effect:{uuid.uuid4().hex}",
        activation_id=command,
        # ADR-0393 §4:3: a record brought in outside any work is its home's people's; the
        # owner's own act, lowering nothing, with the hub's stamp (ADR-0417 §6's plans row).
        score=with_hubs_stamp(
            converted_score(Say.owner(), LOWERS_NOTHING, home_score(home, at=at))
        ),
        round=f"command:{command}",
        capability=SPAWN_CAPABILITY,
        values_digest="0" * 64,
        decision_id=f"command:{command}",
        claimed_at=at,
    )


class ScheduledTaskCalls:
    """Acting's runner for spawn, cancel and the list pull (ADR-0350 §4:3, §10:4).

    Structurally acting's ``OwnRecordsCalls`` and its ``ClaimingOwnRecordsCalls``: each
    call runs directly against the plan store, through the one :class:`TaskManager`, and
    is awaited to its end. Who calls is read from :func:`current_spawner`, which the
    phases open around acting, never from what the call carries.

    **Under a ticket** (ADR-0362 §3:3-§3:5), a call runs in the work holding the ticket's
    input, the approval's own activation included, and is the person's: its input's
    authority is read as carried for that call alone. A spawn's write spends the ticket
    in its one step, and its refusal of the ticket writes nothing.
    """

    def __init__(self, *, manager: TaskManager, now: Clock) -> None:
        """Wire the runner.

        Args:
            manager: The Task Manager, whose operations the calls are.
            now: The clock a delay and an instant are read against.
        """
        self._manager = manager
        self._now = now

    async def _caller(self, call: ToolCall) -> Spawner | None:
        """Who calls the Task Scheduler, as :func:`current_spawner` holds it, for ``call``.

        A call run under a ticket is its tapper's, read from the answer the plan store
        holds for the ticket's request (:func:`_ticket_caller`).

        Raises:
            PlanningError: If the ticket's request cannot be read.
        """
        spawner = current_spawner()
        approval = call.decision.approval
        if spawner is None or approval is None or not isinstance(approval.how, TapOnCard):
            return spawner
        return _ticket_caller(spawner, await self._manager.ticket_tap(str(approval.how.request)))

    async def run(self, call: ToolCall) -> OwnRecordsAnswer:  # noqa: PLR0911 — each refusal is a return of its own
        """Run a cancel or a list pull; a spawn reaches :meth:`run_claiming` alone."""
        try:
            spawner = await self._caller(call)
        except PlanningError:
            _log.warning("task_call_not_done", stage="acting", reason="store_failed")
            return NotDone(reason=_STORE_FAULT)
        if spawner is None:
            return NotDone(reason=_NOT_OFFERED)
        capability = str(call.request.tool.capability)
        try:
            if capability == LIST_TASKS_CAPABILITY:
                listing = await self._manager.listing(spawner)
                return ToolResult(outcome=ToolOutcome.SUCCEEDED, output=encode_listing(listing))
            if capability == CANCEL_TASK_CAPABILITY:
                return await self._cancel(spawner, call.request.parameters)
        except PlanningError, MemoryStoreError:
            _log.warning("task_call_not_done", stage="acting", reason="store_failed")
            return NotDone(reason=_STORE_FAULT)
        except PersonModelStoreError:
            return NotDone(reason=_ZONE_UNREAD)
        return NotDone(reason=_MALFORMED)

    async def _cancel(
        self, spawner: Spawner, arguments: Mapping[str, FrozenJson]
    ) -> OwnRecordsAnswer:
        task_id = arguments.get(TASK_ARGUMENT)
        if not isinstance(task_id, str) or not task_id.strip():
            return NotDone(reason=_MALFORMED)
        # Read before the cancel is written, so a zone that cannot be read leaves it unmade.
        zone = await self._manager.zone_of(spawner.person)
        cancelled = await self._manager.cancel(
            task_id,
            person=spawner.person,
            spawned_by=None if spawner.carries_the_persons else spawner.activation_id,
        )
        if cancelled.reason is not None or cancelled.task is None:
            reason = TaskRefusal.UNKNOWN_TASK if cancelled.reason is None else cancelled.reason
            _log.info("task_call_not_done", stage="acting", reason=reason.value)
            return NotDone(reason=_REFUSAL_TEXT[reason])
        listing = TaskListing(cancelled=await self._manager.described(cancelled.task, zone))
        return ToolResult(outcome=ToolOutcome.SUCCEEDED, output=encode_listing(listing))

    async def _stated(
        self, spawner: Spawner, arguments: Mapping[str, FrozenJson]
    ) -> tuple[ZoneInfo, StatedWhen] | str:
        """The person's zone and the spawn's when read in it, or why it is refused."""
        try:
            zone = await self._manager.zone_of(spawner.person)
        except PersonModelStoreError:
            # ADR-0340 §3:3: no zone is guessed, so nothing is read or written in one.
            return _ZONE_UNREAD
        stated = spawn_when(arguments, now=self._now(), zone=zone)
        return stated if isinstance(stated, str) else (zone, stated)

    async def run_claiming(  # noqa: PLR0911 — each of §4:5's refusals is a return of its own
        self,
        call: ToolCall,
        effect: ActivationEffect,
        *,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool,
    ) -> ClaimingAnswer:
        """Run a spawn, its task and its effect claim written in one step (§3:3).

        Refused, writing nothing, where its instant is earlier than now, it suggests a
        place off its activation's list, or the store refuses it (§4:5); and on ADR-0340
        §3:5's and §4:4's grounds. A local time and a rule are read in the person's zone,
        or the one the spawn names, and the result carries the read-back (§6:2).

        Raises:
            ClaimStopped: If the store holds a stop record for the spawning activation.
        """
        try:
            spawner = await self._caller(call)
        except PlanningError:
            _log.warning("task_call_not_done", stage="acting", reason="store_failed")
            return Unwritten(reason=_STORE_FAULT)
        if spawner is None or str(call.request.tool.capability) != SPAWN_CAPABILITY:
            return Unwritten(reason=_NOT_OFFERED)
        arguments = call.request.parameters
        instruction = arguments.get(INSTRUCTION_ARGUMENT)
        if not isinstance(instruction, str) or not instruction.strip():
            return Unwritten(reason=_MALFORMED)
        read = await self._stated(spawner, arguments)
        if isinstance(read, str):
            return Unwritten(reason=read)
        zone, stated = read
        places = _suggested(spawner, arguments)
        if isinstance(places, str):
            return Unwritten(reason=places)
        replaces = arguments.get(REPLACES_ARGUMENT)
        if replaces is not None and not isinstance(replaces, str):
            return Unwritten(reason=_MALFORMED)
        try:
            written = await self._manager.spawn(
                spawner,
                instruction=instruction,
                when=stated.when,
                places=places,
                replaces=replaces,
                effect=effect,
                match=match,
                deliberate_repeat=deliberate_repeat,
                first_due_at=stated.first_due_at,
                # ADR-0438 §4:1: under a ticket, its tapper's voice at the tap's strength
                # beside the setting work's own; otherwise the setting work's own.
                said=_call_said(call),
            )
        except ValueError:
            return Unwritten(reason=_MALFORMED)
        except _NotOffered:
            # ADR-0388 §6:2: as where spawn is not offered to this work; nothing written.
            return Unwritten(reason=_NOT_OFFERED)
        refused = _refused(written)
        if refused is not None:
            return refused
        assert written.task is not None  # noqa: S101 — a write not refused carries its task
        listing = TaskListing(
            spawned=await self._manager.described(written.task, zone, spawner=spawner)
        )
        return ToolResult(outcome=ToolOutcome.SUCCEEDED, output=encode_listing(listing))


def _refused(written: ScheduledTaskWrite) -> ClaimingAnswer | None:
    """What a spawn's write that wrote nothing answers acting, or ``None`` where it wrote.

    The backstop's and the spend's answers as a claim's; the ticket's refusal in the words
    a ticket's refusal of any other call is said in (ADR-0362 §3:1); and a refusal as not
    done with its reason (§4:5).
    """
    if written.answer is TaskWriteAnswer.ALREADY_DONE:
        return ActivationEffectClaim.ALREADY_DONE
    if written.answer is TaskWriteAnswer.ALREADY_USED:
        return ActivationEffectClaim.ALREADY_USED
    if written.answer is TaskWriteAnswer.TICKET_REFUSED and written.ticket is not None:
        # Nothing was written, so the ticket is as it was.
        _log.info("task_call_not_done", stage="acting", reason=f"ticket_{written.ticket.value}")
        return Unwritten(reason=TICKET_CLAIM_TEXT[written.ticket])
    if written.task is None:
        reason = TaskRefusal.UNKNOWN_TASK if written.reason is None else written.reason
        _log.info("task_call_not_done", stage="acting", reason=reason.value)
        return Unwritten(reason=_REFUSAL_TEXT[reason])
    return None


def _ticket_caller(spawner: Spawner, tap: ApprovalTap | None) -> Spawner:
    """Who calls the Task Scheduler under a ticket the tap ``tap`` granted (ADR-0367 §5:5).

    ADR-0362 §3:5: for a call run under a ticket, the rules reading whether the calling
    activation's input carries the person's authority read it as carried, for that call
    alone. ADR-0367 §5:5 and ADR-0368 §6:1 make that authority the tapper's, at the
    sureness the tap came by, which the answer records (ADR-0418 §7:2): so where the
    tapper is the person, the task it spawns is the person's (ADR-0350 §3:7), records them
    at that sureness, and the call may replace or cancel any of the person's tasks (§4:4).
    A tap whose speaker is Unknown carries no authority over the person's tasks. No
    connection is recorded: a tap arrived by no connection a grant's condition names
    (ADR-0368 §4:2).
    """
    if tap is None:
        return replace(spawner, authority=None, requesters=(UNKNOWN,), connection=None)
    # ADR-0418 §5:3, §7:4: a task a confirmed call set has its confirmer alone as
    # requesters, the speaker of the approve that settled its request; ADR-0439 §9:3's
    # reading of any other tapper as Unknown ends with the check's swap (§11).
    named = None if isinstance(tap.speaker, Unknown) else tap.speaker
    return replace(spawner, authority=named, requesters=(tap.speaker,), connection=None)


def _suggested(
    spawner: Spawner, arguments: Mapping[str, FrozenJson]
) -> tuple[ChannelIdentity, ...] | str:
    """The connections a spawn suggests, or why it is refused whole (ADR-0364 §11:3).

    Any connection the work was shown that takes a text message; one that takes none is
    refused, with the reason. A spawn from a work that keeps a list, a task's or an
    approval's, may suggest only connections on that list, so no task widens where such a
    work may speak (§9:4). A spawn stating none from an activation the Task Scheduler
    started carries its own task's suggested places forward (ADR-0350 §5:6).
    """
    named = arguments.get(PLACES_ARGUMENT)
    if named is None:
        chosen = spawner.carried
    elif isinstance(named, list | tuple) and all(isinstance(one, str) for one in named):
        chosen = tuple(str(one) for one in named)
        refused = _not_suggestible(spawner, chosen)
        if refused is not None:
            return refused
    else:
        return _MALFORMED
    channels: list[ChannelIdentity] = []
    for one in dict.fromkeys(chosen):
        channel = place_channel(one)
        if channel is None:
            return _MALFORMED
        channels.append(channel)
    return tuple(channels)


def _not_suggestible(spawner: Spawner, chosen: Sequence[str]) -> str | None:
    """Why a spawn may not suggest ``chosen``, or ``None`` where it may (ADR-0364 §11:3)."""
    if any(not takes_text(one) for one in chosen):
        return _TAKES_NO_TEXT
    if spawner.keeps_list:
        return _OFF_THE_LIST if any(one not in spawner.places for one in chosen) else None
    allowed = {*spawner.shown, *spawner.places}
    return _NOT_SHOWN if any(one not in allowed for one in chosen) else None


@dataclass(frozen=True, slots=True)
class TaskSchedulerSeams:
    """What the composition root hands the engine for the Task Scheduler (ADR-0350 §12:5).

    Attributes:
        limits: The chain, pending and listing bounds.
        recheck: The sensor's recheck interval (§7:2).
        lateness_grace: How long after it was due an occurrence may be pushed before its
            input says it is late (§8:9).
        push_limit: The most times one occurrence is pushed (§8:5).
        zone: The IANA name of ``Settings.timezone``, the zone a person's times are read
            and rendered in where their profile sets none (ADR-0340 §3:3).
        persons: The people whose pushed occurrences a restart settles (§8:1).
    """

    limits: TaskManagerLimits
    recheck: timedelta
    lateness_grace: timedelta
    push_limit: int
    zone: str
    persons: tuple[str, ...]
