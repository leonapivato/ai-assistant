"""A persistent :class:`~ai_assistant.core.protocols.NotificationStore` on SQLite.

Local-first storage (ADR-0002) for ADR-0130's held notifications: the durable
home of a proposal the policy ruled ``HOLD`` or ``INTERRUPT`` on, together with
the three standing settings §6 tunes and the rate limiter's own spend ledger.

**Why this module lives in `memory/` while its contract does not.** ADR-0130 §9
rules ``NotificationStore`` its own Protocol, exchanging its own types, holding no
memory and held by none — and that separation is intact here: nothing in this
module imports the memory store, and nothing in the memory store imports this.
What is shared is a *package*, because the architecture map (`CLAUDE.md`) names no
``notifications`` subsystem and minting a top-level one is an architecture
decision an ADR makes rather than a side effect of an implementation lane. Every
top-level package this tree has gained was minted by a clause of its own ADR
naming the ``lint-imports`` edit — ``readers`` by ADR-0093 §2, ``evaluation`` by
ADR-0119 §6, ``secret_store`` by ADR-0125 §8 — and ADR-0130 §9 mints none. It is
therefore the placement ``conversation_store.py`` already has, for the reason
``memory/__init__.py`` already records.

The database file is created with owner-only permissions (ADR-0004 §4): a
candidate carries free text a producer wrote to be shown to a person, so this is
a Tier 1 store and inherits every obligation the ``MemoryStore`` carries.

**The ruling happens inside the transaction, and that is the whole of §3.** The
duplicate lookup, the cap check, the budget read, the policy's ruling and the
write of any record are one atomic act: this store opens ``BEGIN IMMEDIATE``,
reads the four facts §5 weighs, awaits the policy *with the write lock
still held*, and writes and commits under the same transaction. Holding a
transaction open across an ``await`` is deliberate rather than incidental — a
read-then-rule-then-write that released between the steps satisfies every word of
§3 except the one that matters, and the three guarantees §3 names (the last unit
of budget, the last free slot under the cap, the same absence of an actionable
record for one key) would each be advisory. The exposure it buys is bounded by
what §4 makes the policy: deterministic, in-process, reading no clock of its own
and consulting no provider (§11), so the section it holds is arithmetic rather
than I/O.

**Every boundary is judged by the record, never re-spelled in SQL.** SQL narrows
by *state* — the two cessation stamps, the presence of a due instant — which is
exact and cheap; whether a record is actionable, whether it has fallen due and
whether a sweep may take it are all answered by ``HeldNotification``'s own
predicates. ADR-0130 §7 fixes those boundaries half-open precisely so two
backends cannot disagree at the instant they name, and the surest way to honour
that is to have exactly one implementation of each.

**The spend ledger is a table of its own, holding instants and nothing else.**
§5 is unconditional that "no spent unit is refunded except by an act that says
so", so the count cannot be derived from the retained records: deriving it would
refund a unit on :meth:`~SqliteNotificationStore.delete`, on
:meth:`~SqliteNotificationStore.clear`, and on a :meth:`~SqliteNotificationStore.purge`
running under a retention horizon shorter than the budget window — the last a
*scheduler's* act, so the bound §5 exists to make computable would widen on a
timer. What is kept is a bare instant: no key, no summary, no class, so it is a
rate limiter's state rather than the user's content, it appears in no export, and
destroying a notification still destroys everything the notification said.

**Each record carries its home** (ADR-0383 §3, ADR-0386 §3), as both its kind and its
identifier in two columns of its own row (``home_kind``, ``home_id``), so a read can be
narrowed by it inside this store's own query. :meth:`~SqliteNotificationStore.admit`
writes the home it is handed beside the candidate, and every other write leaves it as it
was. A home :func:`~ai_assistant.core.types.home_may_be_written` does not allow is a
``ValueError`` before the atomic act, so no record and no unit of budget (ADR-0386 §6:2).

**A store bound to a sight** (ADR-0383 §7) is a copy of this one sharing its connection,
lock, clock and trace emitter by reference, with the sight set. A record is held where its
two home columns hold a home the sight sees
(:func:`~ai_assistant.memory._home_columns.seen_sql`, read strictly by
:func:`~ai_assistant.memory._home_columns.stored_home`, which this module's record decoder
reads a home by too). Withholding, every read, every write naming a record, and every
fact an admission is ruled against, the duplicate lookup and the cap's count, reads the
held records alone, so a record the sight does not see answers as one never written; a
write's own check that a minted id is fresh reads every record (§7:11), and the spend
ledger, a store-wide figure that counts writes and no record, answers alike (§8:5).
Counting, every statement is the unbound one, and each read logs the homes of the records
it gave back.

**The file carries a label** (``PRAGMA user_version``, :data:`NOTIFICATION_SCHEMA_VERSION`).
Its first, :data:`HOMES_NOTIFICATION_SCHEMA_VERSION`, the change that added the home gave it
(ADR-0383 §13). The file every earlier build wrote carries none: its table is the one shape
this store had before the home, so the upgrade tells it from a new file by whether it holds
that table, adds the home's two columns and writes the owner's domain into every record it
holds (ADR-0383 §5:1). Upgrades chain, each in the one transaction that opens the file
(ADR-0326 §4:3, §4:5). A label this build neither writes nor upgrades is refused at open
rather than read under the wrong layout (ADR-0326 §5:3).

**Each record carries its score** (ADR-0393 §4:1, §4:2), as the ``placement`` column of its
own row, holding the score's JSON text. :meth:`~SqliteNotificationStore.admit` writes the
one it is handed beside the home; a reconsideration, a dismissal and a settings write's
re-arming each give a record they change the meet of the score it had and the one their
caller hands, where it hands one (§4:5); nothing else moves it. A score
:func:`~ai_assistant.core.types.checked_score` refuses is a ``ValueError`` before the atomic
act, as a home is. A row whose score is missing or does not read as one is corrupt, never
anyone's. A file at the home's label is upgraded in place to
:data:`SCORED_NOTIFICATION_SCHEMA_VERSION`: the column is added and every record it holds,
dropped and dismissed ones included, is written its home's people, set by derivation with
no instant, so none is anyone's (§4:6); a row whose home does not read is left with none,
for the read to refuse. Nothing reads a score to decide a ruling.

**Each record carries its say and its level** (ADR-0395 §4:1), in the two names ADR-0393
§8:1 reserved beside the score, as the ``say`` and ``level`` columns of its own row, each
holding its JSON text: its candidate's, which the candidate carries too.
:meth:`~SqliteNotificationStore.admit` writes the candidate's, refused first with
``ValueError`` where :func:`~ai_assistant.core.types.stored_said` refuses them; a
reconsideration, a dismissal and a settings write's re-arming set values code sets, which
add no one and lower nothing (§3:5), so no write changes either. A row whose say or level
is missing or does not read is corrupt. A file at the scores' label is upgraded in place to
:data:`NOTIFICATION_SCHEMA_VERSION`, a step of its own (§4:5): the two columns are added,
and every record and the candidate it holds are written §3's last row, its home's people's
say and lowering nothing, with one ``store_said_upgraded`` event (§6:3). Nothing reads a say
or a level to decide a ruling (§6:1).

**Each ruling emits one trace, and this store is where ADR-0141 §3 puts the
emitter.** The facts §4 records — which of the eight conditions held — exist only
inside the transaction above: the duplicate lookup, the cap check and the budget
read are this store's own, and the reconsideration path never passes through the
writer stage, so an emitter one layer up "would satisfy the letter of 'we have
notification telemetry' and be blind to the reason". The trace is appended
**after** the act commits and is subordinate to it (ADR-0119 §5): a rolled-back
disposition is not a ruling and carries none of §4's keys, a crossing that never
read the clock emits nothing at all, a cancellation is never classified, and no
ruling has ever failed because a trace could not be written.
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import NotificationStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    HeldNotification,
    LevelField,
    NotificationCandidate,
    NotificationCondition,
    NotificationDisposition,
    NotificationDispositionKind,
    NotificationPreferences,
    NotificationReach,
    Placement,
    RecordHome,
    RecordHomeKind,
    SayField,
    SightMode,
    checked_score,
    describe_untrusted,
    home_may_be_written,
    home_say,
    home_score,
    stored_said,
)
from ai_assistant.memory._home_columns import count_homes, seen_sql, stored_home
from ai_assistant.memory._says_upgrade import SaidCounts, log_said, said_candidate, weak_where
from ai_assistant.memory._transactions import transaction
from ai_assistant.memory.notification_traces import (
    SEAM_ADMIT,
    SEAM_RECONSIDER,
    NotificationTraces,
    ruling_metrics,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterable, Sequence

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import NotificationPolicy, TraceSink
    from ai_assistant.core.types import Sight

#: This store's code in ADR-0383 §11:1's count event.
STORE_CODE: Final = "notifications"

_OWNER_ONLY = 0o600

#: The sidecars SQLite may keep beside a database file, each holding the same
#: Tier 1 pages the database does (ADR-0004 §4, #490). Duplicated in each store
#: rather than shared, for the reason ``_transactions.py`` records about
#: ``_restrict_permissions`` (#506).
_SIDECARS = ("-journal", "-wal", "-shm")

#: One past the largest value a paging argument accepts: the signed 64-bit
#: ceiling a SQLite bind parameter tops out at (ADR-0073 §2).
_PAGE_BOUND = 2**63

#: The most **actionable** records this store holds (ADR-0130 §7). Strictly
#: positive with no "unlimited" spelling: a cap of zero is at capacity before its
#: first admission.
_DEFAULT_CAP = 100

#: How long a record is kept after it ceases to be actionable (ADR-0130 §7).
#: Deliberately short: a notification about a thing that already happened does
#: not keep its value.
_DEFAULT_RETENTION = timedelta(days=7)

#: The longest retention this store can **persist**: it stamps a duration as
#: exact microseconds, and a SQLite ``INTEGER`` is a signed 64-bit value.
#: ``timedelta.max`` is roughly ten times this, so the gap is a real range of
#: durations ``Settings`` accepts and this backend cannot hold — an admission
#: under one binds an ``int`` the driver refuses with a raw ``OverflowError``,
#: which is not the :class:`~ai_assistant.core.errors.NotificationStoreError`
#: this seam documents. It is roughly 292,471 years, so no deployment loses
#: anything it meant by "keep them"; the honest spelling for that is
#: ``retention=None``, which §7 already gives and which is never purged.
_MAX_RETENTION = timedelta(microseconds=_PAGE_BOUND - 1)

#: The bounded default every enumeration here uses (ADR-0073 §2, §8).
_DEFAULT_PAGE_LIMIT = 50

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

#: The row shape every read decodes, in one place so the column order and
#: :func:`_notification_from` cannot drift apart. ``candidate_key`` is **not**
#: here: it is a narrowing key held beside the record and is read back off the
#: candidate itself.
_COLUMNS = (
    "id, candidate, kind, reason, failed, ruled_at, reconsider_at, "
    "admitted_at, retention, dismissed_at, dropped_at, home_kind, home_id, placement, "
    "say, level"
)

#: The store's first label, which the change adding a record's home gave it (ADR-0383
#: §13). A file every earlier build wrote is unlabelled (``0``) and holds the one table
#: shape this store had before it, which :data:`_UPGRADE_UNLABELLED` carries to this one.
HOMES_NOTIFICATION_SCHEMA_VERSION: Final = 1

#: The layout ADR-0393's scores wrote (ADR-0393 §8:1, §8:2): every record carries its
#: score, and none its say or level. A file at :data:`HOMES_NOTIFICATION_SCHEMA_VERSION` is
#: upgraded through it.
SCORED_NOTIFICATION_SCHEMA_VERSION: Final = 2

#: The layout this module writes, held in ``PRAGMA user_version``: every record carries its
#: say and its level (ADR-0395 §4:1, §4:5), and its candidate both. A file at either earlier
#: label is upgraded to it when the store opens; an earlier build, which writes 2 and
#: upgrades 0 and 1, refuses it (ADR-0326 §5:3).
NOTIFICATION_SCHEMA_VERSION: Final = 3

#: The records' table, as this layout makes it. The home's, the score's, the say's and the
#: level's columns are nullable so a file upgraded in place and a file made at this layout
#: hold the same table; every write sets them, and a row holding no home is read as no
#: one's and refused (ADR-0383 §5:3), and one holding no score, say or level as corrupt
#: (ADR-0393 §4:2, ADR-0395 §4:1).
_NOTIFICATIONS_TABLE: Final = (
    "CREATE TABLE IF NOT EXISTS notifications("
    "id TEXT PRIMARY KEY, candidate_key TEXT NOT NULL, candidate TEXT NOT NULL, "
    "kind TEXT NOT NULL, reason TEXT NOT NULL, failed TEXT NOT NULL, "
    "ruled_at INTEGER NOT NULL, reconsider_at INTEGER, admitted_at INTEGER NOT NULL, "
    "retention INTEGER, dismissed_at INTEGER, dropped_at INTEGER, "
    "home_kind TEXT, home_id TEXT, placement TEXT, say TEXT, level TEXT)"
)

#: The unlabelled file's table to this layout (ADR-0383 §5:1, ADR-0386 §3:1): every
#: record gains its home, as its kind and its identifier, and every record the file holds
#: is the owner's. No other byte of any row moves, and the preferences and the spend
#: ledger are left as they are.
_UPGRADE_UNLABELLED: Final = (
    "ALTER TABLE notifications ADD COLUMN home_kind TEXT",
    "ALTER TABLE notifications ADD COLUMN home_id TEXT",
)

#: The home's label to this layout (ADR-0393 §4:6, §8:1): every record gains its score's
#: column, which :meth:`SqliteNotificationStore._upgrade_to_scores` then fills. No other byte
#: of any row moves, and the preferences and the spend ledger are left as they are.
_UPGRADE_HOMES: Final = ("ALTER TABLE notifications ADD COLUMN placement TEXT",)

#: The scores' label to this layout (ADR-0395 §4:1, §4:5): every record gains its say's and
#: its level's columns, which :meth:`SqliteNotificationStore._upgrade_to_said` then fills.
_UPGRADE_SCORED: Final = (
    "ALTER TABLE notifications ADD COLUMN say TEXT",
    "ALTER TABLE notifications ADD COLUMN level TEXT",
)

#: This store's kind of record in ADR-0395 §6:3's upgrade event: a code the log's redaction
#: does not mask.
_SAID_KIND: Final = "notification"

#: The rows a ``DROP`` has not yet silenced, as of the instant bound beside the
#: key — the widest narrowing the *suppressing* population admits (ADR-0215
#: §§1-2). A dropped record speaks for its key at no instant **after it ceased**,
#: the ``DROP`` taking precedence over any dismissal beside it; before that
#: instant it is still actionable and still speaks, so the comparison is against
#: the ruling instant rather than against ``NULL`` alone. A store whose clock
#: never runs backwards finds the two spellings identical — and one whose clock
#: does would otherwise admit a candidate the canonical fake drops, which asks
#: every retained record the predicate and has no SQL to skip it. Nothing
#: narrower is available: the dismissal half of ADR-0130 §8's narrowing is
#: exactly what ADR-0215 removes, and the expiry that bounds a dismissed
#: record's speech lives inside the candidate's JSON.
_UNSILENCED = "(dropped_at IS NULL OR dropped_at > ?)"

#: The rows a state narrowing calls "not yet ceased by an act". Expiry is
#: deliberately absent: it lives inside the candidate and is judged by
#: :meth:`~ai_assistant.core.types.HeldNotification.is_actionable_at`.
_UNCEASED = "dismissed_at IS NULL AND dropped_at IS NULL"


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes (ADR-0054).

    The store serialises one ``sqlite3`` connection behind an :class:`asyncio.Lock`
    and runs the SQL in a worker thread. A thread cannot be interrupted, so if the
    awaiting coroutine were simply cancelled the enclosing ``async with self._lock``
    would unwind and release the lock **while the worker was still using the
    connection** — letting a second caller use the same connection concurrently,
    which SQLite refuses.

    That reasoning bites harder here than anywhere else in the tree, because this
    store's ruling transaction spans three worker hops with an ``await`` of the
    policy between them: a cancellation absorbed anywhere but at the physical
    completion of the running hop would unwind the rollback's own transaction.

    Deliberately duplicated in each store rather than shared. ADR-0060 refuses a
    common home for this helper precisely so that subsystems depend on the
    *obligation* and not on one way of meeting it, and
    reaching into another module for a private name would be the wrong way to
    spell "the same shape" in any case.

    **The completion wait is submitted at most once** (#697). Absorbing a
    cancellation hands the loop a blocking ``done.wait`` job on the default
    executor; a copy that submits a fresh one per cancellation leaves every earlier
    one running, because nothing can interrupt a thread parked in ``Event.wait``
    before the worker sets it. Repeated cancellation of one blocked call then
    occupies the whole pool, which turns one stalled store operation into a process
    that cannot run any thread work at all. Reusing the future costs a local and
    bounds the helper at two executor jobs however many cancellations arrive.
    """
    done = threading.Event()
    outcome: list[T] = []
    failure: list[BaseException] = []

    def worker() -> None:
        try:
            outcome.append(fn(*args))
        except BaseException as exc:  # relayed to the caller once the thread has finished
            failure.append(exc)
        finally:
            done.set()

    loop = asyncio.get_running_loop()
    pending: asyncio.Future[Any] = loop.run_in_executor(None, worker)
    waiting: asyncio.Future[Any] | None = None
    cancellation: asyncio.CancelledError | None = None
    while not done.is_set():
        try:
            await asyncio.shield(pending)
        except asyncio.CancelledError as exc:
            # Absorb the cancellation and keep waiting on the worker's physical
            # completion signal, so the lock outlives the still-running thread.
            # The signal is one job, reused: see the docstring.
            cancellation = exc
            if waiting is None:
                waiting = loop.run_in_executor(None, done.wait)
            pending = waiting
    if cancellation is not None:
        raise cancellation
    if failure:
        raise failure[0]
    return outcome[0]


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_notification_id() -> str:
    """Draw a record id.

    An **identity rather than a capability**, so this is a plain UUID and not a
    ``secrets`` draw: nothing is authorised by holding a notification's id, every
    read that names one already returns the record beside it, and the engine's
    dismissal and delete surfaces take an id the user was shown.
    """
    return uuid.uuid4().hex


def _to_micros(instant: datetime) -> int:
    """Exact integer microsecond UTC epoch for an aware datetime (issue #289).

    Integer arithmetic rather than ``datetime.timestamp()``: an IEEE-754 double's
    53-bit mantissa cannot resolve microseconds near the far end of the datetime
    range, and every instant this store stamps has to stay exact there.
    """
    delta = instant - _EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds


def _duration_micros(duration: timedelta) -> int:
    """Exact integer microseconds for a duration, by the same argument as an instant."""
    return (duration.days * 86_400 + duration.seconds) * 1_000_000 + duration.microseconds


def _shift(instant: datetime, by: timedelta, *, backwards: bool = False) -> datetime | None:
    """``instant ± by``, or ``None`` where that is not a representable instant.

    Both callers reach a value a *user* chose: ``budget_window`` is a standing
    setting written through the engine surface and bounded only by being strictly
    positive (``gt=timedelta(0)``), so ``now - window`` and ``spent + window`` are
    each one edit away from ``OverflowError``. That would escape a seam
    documenting :class:`~ai_assistant.core.errors.NotificationStoreError` as a
    bare arithmetic failure, and each caller has an honest answer for the absent
    instant: a window wider than the representable range prunes nothing, and a
    unit whose window ends beyond it is one time alone will not free (§5).

    **The direction is a flag rather than a negated argument, and that is the
    whole reason it takes one.** ``-timedelta.max`` raises before any arithmetic
    on the instant is attempted, so a caller writing ``_shift(now, -window)``
    would have failed *outside* this guard for exactly the value the guard exists
    for.

    Args:
        instant: The instant to move.
        by: How far, strictly positive.
        backwards: Whether to subtract rather than add.

    Returns:
        The moved instant, or ``None`` where it is not representable.
    """
    try:
        return instant - by if backwards else instant + by
    except OverflowError, ValueError:
        return None


def _instant_from(value: object, *, what: str) -> datetime:
    """Rebuild the aware UTC instant a stored microsecond epoch encodes.

    **An exact ``int`` is required, and that is the point.** SQLite's ``INTEGER``
    affinity is a preference rather than a constraint: a ``REAL`` that is not
    losslessly integral stays a ``REAL`` in the column, and ``timedelta`` would
    silently *round* one into a plausible instant — so a corrupt value would read
    back as data instead of as the corruption it is. ``bool`` is an ``int``
    subclass and is refused with it, since ``True`` is not an epoch.

    Raises:
        NotificationStoreError: If the stored value is not an exact integer, or
            is outside the representable datetime range.
    """
    if type(value) is not int:
        msg = f"a stored {what} is not an integer epoch: {describe_untrusted(value)}"
        raise NotificationStoreError(msg)
    try:
        return _EPOCH + timedelta(microseconds=value)
    except (OverflowError, ValueError) as exc:
        msg = f"a stored {what} is out of range: {describe_untrusted(value)}"
        raise NotificationStoreError(msg) from exc


def _optional_instant_from(value: object, *, what: str) -> datetime | None:
    """As :func:`_instant_from`, passing a stored ``NULL`` through unchanged."""
    return None if value is None else _instant_from(value, what=what)


def _duration_from(value: object) -> timedelta | None:
    """Rebuild the stored retention, or ``None`` for "never purged".

    ``None`` is a real value with stated behaviour rather than a gap (ADR-0130
    §7), so a store that coerced it to a sentinel far-future instant would
    disagree with one that kept it about whether the record still exists.

    Raises:
        NotificationStoreError: If a stored non-``NULL`` value is not an exact
            integer number of microseconds, or is out of range.
    """
    if value is None:
        return None
    if type(value) is not int:
        msg = f"a stored retention is not an integer duration: {describe_untrusted(value)}"
        raise NotificationStoreError(msg)
    try:
        return timedelta(microseconds=value)
    except (OverflowError, ValueError) as exc:
        msg = f"a stored retention is out of range: {describe_untrusted(value)}"
        raise NotificationStoreError(msg) from exc


def _text_from(value: object, *, what: str) -> str:
    """Read a stored ``TEXT`` column, refusing anything that is not usable text.

    Raises:
        NotificationStoreError: If the value is not a non-blank ``str``.
    """
    if type(value) is not str or not value.strip():
        msg = f"a stored {what} is not usable: {describe_untrusted(value)}"
        raise NotificationStoreError(msg)
    return value


def _kind_from(value: object) -> NotificationDispositionKind:
    """Read a stored disposition kind as its enum member.

    Raises:
        NotificationStoreError: If the value names no known kind. A row in a
            state no code knows is corruption, not a state to guess at.
    """
    try:
        return NotificationDispositionKind(_text_from(value, what="disposition kind"))
    except ValueError as exc:
        msg = f"a stored disposition kind is not a known kind: {describe_untrusted(value)}"
        raise NotificationStoreError(msg) from exc


def _condition_from(value: object) -> NotificationCondition:
    """Read one stored condition name as its enum member.

    Raises:
        NotificationStoreError: If the value names no known condition.
    """
    try:
        return NotificationCondition(_text_from(value, what="ruling condition"))
    except ValueError as exc:
        msg = f"a stored ruling condition is not a known condition: {describe_untrusted(value)}"
        raise NotificationStoreError(msg) from exc


def _failed_from(value: object) -> tuple[NotificationCondition, ...]:
    """Rebuild the ordered failed set §6 reads when a standing setting changes.

    Stored as a JSON array rather than as a delimited string, so a condition name
    can never be split by a separator that happens to appear in it.

    Raises:
        NotificationStoreError: If the column is not a JSON array of known
            condition names.
    """
    text = _text_from(value, what="failed set")
    try:
        decoded = json.loads(text)
    except json.JSONDecodeError as exc:
        msg = f"a stored failed set is not readable JSON: {describe_untrusted(text)}"
        raise NotificationStoreError(msg) from exc
    if not isinstance(decoded, list):
        msg = f"a stored failed set is not a JSON array: {describe_untrusted(decoded)}"
        raise NotificationStoreError(msg)
    return tuple(_condition_from(entry) for entry in decoded)


def _failed_json(failed: Sequence[NotificationCondition]) -> str:
    """The stored form of a failed set."""
    return json.dumps([condition.value for condition in failed])


def _notification_from(row: Sequence[object]) -> HeldNotification:
    """Rebuild the frozen record one :data:`_COLUMNS` row encodes.

    Raises:
        NotificationStoreError: If any column is corrupt, or the reassembled
            record violates the type's own invariants — which is a store fault
            rather than a caller's, and is reported as one instead of escaping as
            a ``ValidationError`` no ``AssistantError`` boundary catches.
    """
    try:
        return HeldNotification(
            id=_text_from(row[0], what="notification id"),
            candidate=NotificationCandidate.model_validate_json(
                _text_from(row[1], what="stored candidate")
            ),
            kind=_kind_from(row[2]),
            reason=_condition_from(row[3]),
            failed=_failed_from(row[4]),
            ruled_at=_instant_from(row[5], what="ruling instant"),
            reconsider_at=_optional_instant_from(row[6], what="reconsideration instant"),
            admitted_at=_instant_from(row[7], what="admission instant"),
            retention=_duration_from(row[8]),
            dismissed_at=_optional_instant_from(row[9], what="dismissal instant"),
            dropped_at=_optional_instant_from(row[10], what="drop instant"),
            home=_home_from(row[11], row[12]),
            placement=Placement.model_validate_json(_text_from(row[13], what="score")),
            say=_SAY.validate_json(_text_from(row[14], what="say")),
            level=_LEVEL.validate_json(_text_from(row[15], what="level")),
        )
    except ValidationError as exc:
        msg = f"a stored notification is corrupt: {exc}"
        raise NotificationStoreError(msg) from exc


#: How a say and a level are stored and read: each as its JSON text (ADR-0395 §4:1).
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)


def _said_text(say: SayField, level: LevelField) -> tuple[str, str]:
    """A say and a level as their columns hold them."""
    return _SAY.dump_json(say).decode(), _LEVEL.dump_json(level).decode()


def _upgraded_said(
    home: RecordHome | None, stored: object
) -> tuple[str, str, str, LevelField] | None:
    """What the scores' label's upgrade writes on one record (ADR-0395 §4:5, §3's last row).

    Its home's people's say, never a stranger's, and its level by
    :func:`~ai_assistant.memory._says_upgrade.weak_where` over the mark a record here
    carries, which is none, so it lowers nothing; the candidate it holds is given the same.

    Args:
        home: The record's home as its columns read, or ``None`` where they do not.
        stored: The candidate's stored JSON text.

    Returns:
        The candidate's JSON text, the say's and the level's column text, and the level,
        or ``None`` where the home does not read, has no say of its people, or the
        candidate does not read: the row is left for the read to refuse as corrupt.
    """
    if home is None:
        return None
    try:
        say = home_say(home)
    except ValueError:
        return None
    level = weak_where(outside=False)
    candidate = said_candidate(stored, say, level)
    if candidate is None:
        return None
    return (candidate, *_said_text(say, level), level)


def _home_from(kind: object, home_id: object) -> RecordHome:
    """A stored record's home, by the one reading a bound store's query matches too.

    Read by :func:`~ai_assistant.memory._home_columns.stored_home`. A record with no home,
    or one that reading does not accept, is not read as anyone's: it is a corrupt record
    (ADR-0383 §5:3).

    Raises:
        NotificationStoreError: If the columns hold no home that reading accepts.
    """
    home = stored_home(kind, home_id)
    if home is None:
        msg = "a stored notification is corrupt: its home is missing or not one this store writes"
        raise NotificationStoreError(msg)
    return home


def _checked_home(home: object) -> RecordHome:
    """Validate the home an admission writes on the record it may write (ADR-0386 §6:2).

    Raises:
        ValueError: If it is not a :class:`~ai_assistant.core.types.RecordHome`, or is
            one :func:`~ai_assistant.core.types.home_may_be_written` does not allow
            (ADR-0383 §2:3, §4:7).
    """
    if not isinstance(home, RecordHome):
        msg = f"a notification's home must be a RecordHome, got {type(home).__name__}"
        raise ValueError(msg)
    checked = RecordHome.model_validate(home.model_dump())
    if not home_may_be_written(checked):
        msg = f"a {checked.kind} home is one no write may carry (ADR-0383 §2:3)"
        raise ValueError(msg)
    return checked


def _checked_rule_score(placement: object) -> Placement | None:
    """A changing write's score: ``None``, or one :func:`checked_score` admits, before I/O.

    Raises:
        ValueError: If it is a score :func:`~ai_assistant.core.types.checked_score`
            refuses.
    """
    return None if placement is None else checked_score(placement)


def _met(held: Placement, score: Placement | None) -> Placement:
    """A changed record's score: the meet of the one it had and ``score`` (ADR-0393 §4:5)."""
    return held if score is None else Placement.narrowest_of((held, score))


def _check_page_bound(name: str, value: object, *, floor: int = 0) -> None:
    """Refuse a paging argument that is not an exact ``int`` in ``[floor, 2**63)``.

    ADR-0073 §2's posture, and the check this backend most needs: a negative
    bound would reach SQLite, which reads ``LIMIT -1`` as *no limit at all*, and
    an over-wide one raises ``OverflowError`` out of the driver. **The type is
    part of the range**, because "a signed 64-bit integer" is what the rule is
    about and the two backends disagree without it. ``bool`` is refused with the
    rest — it is an ``int`` subclass, and ``limit=True`` is not a page size.

    Raises:
        ValueError: If ``value`` is not an ``int``, is below ``floor``, or is
            beyond the signed 64-bit range.
    """
    if type(value) is not int or not floor <= value < _PAGE_BOUND:
        msg = f"{name} must be an int in [{floor}, 2**63), got {describe_untrusted(value)}"
        raise ValueError(msg)


def check_notification_tuning(retention: timedelta | None, cap: object) -> None:
    """Refuse a retention or a cap the store cannot work under (ADR-0130 §7).

    The ``_check_tuning`` arrangement ADR-0022 §4a ratified, and for its reason: a
    bad value here disables a stage while the loop keeps reporting health, so it
    is refused when the store is built rather than per admission. Being
    constructor parameters is also what makes the retention read **once per
    store** — the other half of §7's rule that a stamped duration is never
    consulted from the setting afterwards.

    **Public because it touches no resource, and the composition root needs to
    ask it before it touches one.** The retention bound below is the first tuning
    in this tree that ``Settings`` accepts and a store refuses, so
    ``build_composition`` would otherwise create the data directory and open the
    stores that precede this one before learning the configuration was unusable —
    which is the contract #372 established, that "a bad configuration fails
    without ever touching disk: no directory is created and no database file is
    written for a build that was never going to succeed". The constructor still calls this
    itself: it is public and anyone may build a store directly, so the check
    belongs to the store whether or not a caller asked first.

    **The upper bound is this backend's own, and it is not decoration.**
    ``Settings.notification_retention`` accepts any strictly positive duration
    (§7 puts no ceiling on it, the deliberate escape being ``None``), and this
    store stamps a retention as exact microseconds into a signed 64-bit column.
    A duration past :data:`_MAX_RETENTION` therefore binds an ``int`` the driver
    refuses, and it refuses it at **every** admission that writes a record — with
    a raw ``OverflowError``, outside the
    :class:`~ai_assistant.core.errors.NotificationStoreError` this seam
    documents. Refused here, that configuration fails the composition root once,
    at startup, naming the value; accepted here, it is precisely ADR-0022 §4a's
    "a bad value disables a stage while the system reports health" — the store
    opens, the hub starts, and every notification is lost as an unhandled error.

    Refused rather than clamped, on §7's reasoning for the cap: a silently
    shortened retention would purge records the operator asked to keep, and
    ``None`` is already the spelling for keeping them forever.

    Raises:
        ValueError: If ``retention`` is set and is not a strictly positive
            ``timedelta`` this store can persist, or ``cap`` is not an ``int`` in
            ``[1, 2**63)``.
    """
    # The type is checked before the comparison, because `None <= timedelta(0)`
    # raises `TypeError` and this documents `ValueError` for a duration it will
    # not accept — whatever is wrong with it.
    if retention is not None and (
        not isinstance(retention, timedelta) or retention <= timedelta(0)
    ):
        described = describe_untrusted(retention)
        msg = f"retention must be a strictly positive timedelta or None, got {described}"
        raise ValueError(msg)
    if retention is not None and retention > _MAX_RETENTION:
        msg = (
            f"retention must be at most {_MAX_RETENTION} — the longest this store can "
            f"stamp as microseconds in a signed 64-bit column — got {retention}. Use "
            f"None for 'keep them', which is never purged (ADR-0130 §7)"
        )
        raise ValueError(msg)
    _check_page_bound("cap", cap, floor=1)


def _classes_reaching(
    previous: NotificationPreferences,
    current: NotificationPreferences,
    reach: NotificationReach,
) -> frozenset[str]:
    """The classes the write moved *to* ``reach`` from something else.

    Duplicated in the canonical fake rather than shared: ``ai_assistant.testing``
    may not import a subsystem (golden rule 1), and ``lint-imports`` fails the
    gate on the edge rather than merely discouraging it.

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
    reason alone, which is what buys the user the hours they just paid for when a
    record failed two conditions and the change removed the second.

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


@dataclass(frozen=True, slots=True)
class _StoreFacts:
    """The four store-side facts §5 weighs, plus the settings in force.

    Read inside the ruling transaction and handed straight to the policy, so no
    window exists between reading the state and writing the record it was ruled
    against.

    Attributes:
        preferences: The standing settings, defaulted where nothing is held.
        duplicate: Whether a record still **speaking for** this candidate's key
            carries it (ADR-0215 §2) — a different population from ``at_cap``'s,
            read separately for that reason (ADR-0215 §3).
        at_cap: Whether the store holds its cap of actionable records.
        budget_spent: ``INTERRUPT`` rulings recorded inside the budget window.
        budget_frees_at: When that window next frees a unit, or ``None``.
    """

    preferences: NotificationPreferences
    duplicate: bool
    at_cap: bool
    budget_spent: int
    budget_frees_at: datetime | None


class SqliteNotificationStore:
    """A persistent ``NotificationStore`` backed by ``sqlite3``."""

    def __init__(  # noqa: PLR0913 — one per injected seam and per §7 tuning
        self,
        *,
        path: Path | str,
        traces_sink: TraceSink,
        now: Clock = _utcnow,
        retention: timedelta | None = _DEFAULT_RETENTION,
        cap: int = _DEFAULT_CAP,
        new_id: Callable[[], str] = _new_notification_id,
        sight_mode: SightMode = SightMode.COUNT,
    ) -> None:
        """Open (or create) the notification store at ``path``.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
            traces_sink: Where ADR-0141 §3's ruling traces are appended.
                **Required and with no default**, in the shape
                :class:`~ai_assistant.memory.sqlite_store.SqliteMemoryStore`
                already takes one, on ADR-0119 §7's clause that "a composition
                that omits it does not type-check" (ADR-0141 §10). A
                :class:`~ai_assistant.core.protocols.TraceSink` and never a
                ``TraceStore``: an emitter holds the write and not the walk.
                Emission is **not** an obligation of the ``NotificationStore``
                contract — ADR-0130 §9's conformance suite gains no case for it
                and no canonical fake emits — so this argument is the concrete
                store's and nothing reads it back.
            now: Clock the store stamps and judges instants with; injectable for
                deterministic tests. Guarded by
                :func:`~ai_assistant.core.clock.checked_clock`, because this seam
                never reaches a `core` field validator — every reading becomes an
                integer microsecond epoch — so the producer is the only place a
                naive or indeterminate reading can be caught (ADR-0026 §7).
            retention: How long a record is kept after it ceases to be
                actionable. Read **once**, here, and stamped onto each record at
                admission; no operation consults it again, which is what keeps a
                later configuration change from reaching back into a record
                already admitted (ADR-0130 §7). ``None`` means never purged.
            cap: The most **actionable** records this store holds. Strictly
                positive, with no unlimited spelling (§7).
            new_id: The record-id source. The store mints every id and no caller
                supplies one, so this exists for determinism in tests rather than
                as a capability seam.
            sight_mode: Whether a store bound to a sight withholds or only counts
                (ADR-0383 §7:10): fixed here, by the composition root, and read from
                no setting and no running act.

        Raises:
            ValueError: If ``retention`` is set and not strictly positive, or
                ``cap`` is not an ``int`` in ``[1, 2**63)``. Refused rather than
                clamped, because a zero cap and an unbounded store break
                ADR-0130's promises in opposite directions.
            NotificationStoreError: If the database cannot be opened or prepared.
        """
        check_notification_tuning(retention, cap)
        self._clock = checked_clock(now, owner="SqliteNotificationStore")
        self._traces = NotificationTraces(sink=traces_sink)
        self._retention = retention
        self._cap = cap
        self._new_id = new_id
        self._sight_mode = sight_mode
        self._sight: Sight | None = None
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    # --- opening -------------------------------------------------------------

    def _setup(self) -> sqlite3.Connection:
        """Open the connection and create or upgrade the schema, or fail with the seam's error.

        Raises:
            NotificationStoreError: If the database cannot be opened or prepared, or
                carries a label this build neither writes nor upgrades.
        """
        try:
            # `isolation_level=None` puts the driver in autocommit mode, so every
            # transaction below is an explicit `BEGIN ... COMMIT` this module
            # controls. The implicit transactions the driver would otherwise open
            # are *deferred*, upgrading to a write lock only at the first write —
            # which leaves §3's read-rule-write open to exactly the interleaving
            # it exists to forbid.
            conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # ``ValueError`` is named because a path carrying an embedded NUL
            # raises it out of the driver rather than a ``sqlite3.Error``, and a
            # bad path is this layer's fault to report rather than a raw builtin
            # escaping past the ``NotificationStoreError`` boundary this
            # constructor documents. Doubly so here: the constructor already
            # documents ``ValueError`` for a tuning figure it refuses, so an
            # untranslated one from the path reads as that instead (#1933).
            msg = f"failed to open notification store at {self._path!r}: {exc}"
            raise NotificationStoreError(msg) from exc
        try:
            # Restricted *before* the first write, not after the schema is built:
            # SQLite copies the database file's mode onto every rollback journal
            # it creates for it, and an interrupted write leaves that journal on
            # disk holding Tier 1 pages (ADR-0004 §4).
            self._restrict_permissions()
            # One transaction for the upgrade and the schema, so a file is upgraded
            # whole or left as it was found (ADR-0326 §4:3).
            with transaction(
                conn, f"open notification store at {self._path!r}", error=NotificationStoreError
            ):
                self._prepare(conn)
        except (sqlite3.Error, OSError, NotificationStoreError) as exc:
            conn.close()  # never leak the connection when opening fails
            if isinstance(exc, NotificationStoreError):
                raise
            msg = f"failed to open notification store at {self._path!r}: {exc}"
            raise NotificationStoreError(msg) from exc
        return conn

    def _prepare(self, conn: sqlite3.Connection) -> None:
        """Bring the file to :data:`NOTIFICATION_SCHEMA_VERSION`, in the caller's transaction.

        An unlabelled file holding the records' table is every earlier build's, which
        :data:`_UPGRADE_UNLABELLED` carries to the home's label; an unlabelled file without
        it is new. A file at the home's label, or carried to it here, is carried on to this
        layout (ADR-0326 §4:5). Any other label is refused before anything is written
        (ADR-0326 §5:3).

        Raises:
            NotificationStoreError: If the file carries a label this build neither writes
                nor upgrades.
        """
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        known = {
            0,
            HOMES_NOTIFICATION_SCHEMA_VERSION,
            SCORED_NOTIFICATION_SCHEMA_VERSION,
            NOTIFICATION_SCHEMA_VERSION,
        }
        if version not in known:
            msg = (
                f"the notification store at {self._path!r} carries schema version "
                f"{version}, and this build writes {NOTIFICATION_SCHEMA_VERSION}"
            )
            raise NotificationStoreError(msg)
        if version == 0 and self._holds_records_table(conn):
            for statement in _UPGRADE_UNLABELLED:
                conn.execute(statement)
            conn.execute(
                "UPDATE notifications SET home_kind = ?, home_id = ?",
                (RecordHomeKind.PERSON.value, OWNER_PERSON_ID),
            )
            version = HOMES_NOTIFICATION_SCHEMA_VERSION
        if version == HOMES_NOTIFICATION_SCHEMA_VERSION:
            self._upgrade_to_scores(conn)
            version = SCORED_NOTIFICATION_SCHEMA_VERSION
        if version == SCORED_NOTIFICATION_SCHEMA_VERSION:
            self._upgrade_to_said(conn)
        self._create_schema(conn)
        conn.execute(f"PRAGMA user_version = {NOTIFICATION_SCHEMA_VERSION}")

    @staticmethod
    def _upgrade_to_said(conn: sqlite3.Connection) -> None:
        """The scores' label to this layout, in the caller's transaction (ADR-0395 §4:5).

        ADR-0395 §4:5's one step for this store, a step of its own, run after
        :meth:`_upgrade_to_scores` where the file was at an earlier label, so the upgrades
        chain. Every record gains its say's and its level's columns, and every one the
        file holds, dropped and dismissed ones included, is written §3's last row, as is
        the candidate it holds: its home's people's say
        (:func:`~ai_assistant.core.types.home_say`, the owner's for the owner's domain and
        the shared things alike), never a stranger's (ADR-0391 §2:4), and lowering
        nothing, as no record here carries a mark of resting on outside content: a
        candidate holds a producer's text and the records it references, and nothing
        marks either (:func:`~ai_assistant.memory._says_upgrade.weak_where`, the memory
        store's rule, read over no mark). The candidate is read and written again through
        its own type, so it is stored as this build stores one, its two members added
        after its others.

        A row whose home does not read, or reads as one with no say of its people, or
        whose candidate does not read, is left with neither and its candidate as it was,
        for the read to refuse as the corrupt row it is, never given anyone's say. No
        other byte moves (ADR-0326 §4:4), and the preferences and the spend ledger are
        left as they are. One log event gives the counts (ADR-0395 §6:3).
        """
        for statement in _UPGRADE_SCORED:
            conn.execute(statement)
        counts = SaidCounts()
        rows = conn.execute(
            "SELECT id, home_kind, home_id, candidate FROM notifications"
        ).fetchall()
        for record_id, kind, home_id, stored in rows:
            upgraded = _upgraded_said(stored_home(kind, home_id), stored)
            if upgraded is None:
                continue
            candidate, say, level, written = upgraded
            conn.execute(
                "UPDATE notifications SET candidate = ?, say = ?, level = ? WHERE id = ?",
                (candidate, say, level, record_id),
            )
            counts.count(_SAID_KIND, written)
        log_said(counts, store=STORE_CODE)

    @staticmethod
    def _upgrade_to_scores(conn: sqlite3.Connection) -> None:
        """The home's label to this layout, in the caller's transaction (ADR-0393 §4:6).

        Every record the file holds, dropped and dismissed ones included, is written its
        home's people as its score, set by derivation with no instant, so none is anyone's;
        the shared things' people are the owner (ADR-0369 §7:1). A row whose home does not
        read is left with none, for the read to refuse as corrupt (ADR-0383 §5:3).
        """
        for statement in _UPGRADE_HOMES:
            conn.execute(statement)
        rows = conn.execute("SELECT id, home_kind, home_id FROM notifications").fetchall()
        scores: list[tuple[str | None, object]] = []
        for record_id, kind, home_id in rows:
            home = stored_home(kind, home_id)
            score = None if home is None else home_score(home, at=None).model_dump_json()
            scores.append((score, record_id))
        conn.executemany("UPDATE notifications SET placement = ? WHERE id = ?", scores)

    @staticmethod
    def _holds_records_table(conn: sqlite3.Connection) -> bool:
        """Whether the file already holds the records' table, as an earlier build left it."""
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'notifications'"
        ).fetchone()
        return row is not None

    @staticmethod
    def _create_schema(conn: sqlite3.Connection) -> None:
        """Create every table and index this layout holds that the file does not."""
        conn.execute(_NOTIFICATIONS_TABLE)
        # The key is *indexed* rather than unique: several records may share
        # one over time, and only one still **speaking for** it suppresses a
        # new arrival (ADR-0130 §8 as ADR-0215 §§1-2 replace it) — a predicate
        # the record answers rather than a constraint a column can carry, and
        # a store that crossed ADR-0215 may hold two speaking at once.
        conn.execute("CREATE INDEX IF NOT EXISTS notifications_key ON notifications(candidate_key)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS notifications_order ON notifications(admitted_at, id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS notifications_due ON notifications(reconsider_at, id)"
        )
        # One row, holding the whole preferences value: §6's write replaces
        # what is held rather than merging into it, and the contract is
        # explicit that the last write wins.
        conn.execute(
            "CREATE TABLE IF NOT EXISTS notification_preferences("
            "id INTEGER PRIMARY KEY CHECK(id = 1), value TEXT NOT NULL)"
        )
        # The rate limiter's own state, and nothing of the user's content.
        conn.execute(
            "CREATE TABLE IF NOT EXISTS notification_interruptions(spent_at INTEGER NOT NULL)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS notification_interruptions_at "
            "ON notification_interruptions(spent_at)"
        )

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case rather than a fault — a cleanly
        closed database has none of them — so absence is tolerated one name at a
        time. A *symlink* under a sidecar's name is skipped rather than followed:
        ``chmod`` follows links, so restricting one would silently narrow a file
        that holds none of this store's data. SQLite does not follow such a link
        either, so nothing is stranded by skipping it: a symlinked ``-journal`` is
        unlinked and replaced by a real file, which inherits the owner-only mode set
        on the database, and a symlinked ``-wal`` is refused rather than written
        through.

        A no-op in memory, where there is no file to restrict.
        """
        if self._path == ":memory:":
            return
        database = Path(self._path)
        database.chmod(_OWNER_ONLY)
        for suffix in _SIDECARS:
            sidecar = database.with_name(database.name + suffix)
            if sidecar.is_symlink():
                continue
            with contextlib.suppress(FileNotFoundError):
                sidecar.chmod(_OWNER_ONLY)

    def close(self) -> None:
        """Close the underlying database connection."""
        self._conn.close()

    # --- a sight (ADR-0383 §7, §8, §11) ----------------------------------------

    def bound(self, sight: Sight) -> SqliteNotificationStore:
        """This store, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing this store's connection, lock, clock and trace emitter by
        reference, with the sight set: the meet of the one it was already bound to,
        where it was (§6:6). It opens nothing, and closing either closes both.

        The mode it answers in is :meth:`~ai_assistant.core.types.Sight.answered_in`'s:
        withholding for the owner's sight whatever mode this store was built in, with no
        count event (ADR-0385 §3:5), and the mode it was built in for every other.

        Raises:
            ValueError: If this store is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        view._sight_mode = view._sight.answered_in(self._sight_mode)
        return view

    def _seen(self) -> tuple[str, list[object]]:
        """The sight's condition over a record's row, ``1`` where nothing is withheld.

        Unbound, and bound in the counting mode, no row is held back (ADR-0383 §7:10,
        §11:1); withholding, a row is held where its home is one the sight sees.
        """
        if self._sight is None or self._sight_mode is SightMode.COUNT:
            return "1", []
        return seen_sql(self._sight)

    def _counted(self, member: str, records: Iterable[HeldNotification]) -> None:
        """Write §11:1's count of one read, where this store is bound and only counts."""
        if self._sight is not None and self._sight_mode is SightMode.COUNT:
            count_homes(
                self._sight,
                store=STORE_CODE,
                member=member,
                homes=(record.home for record in records),
            )

    # --- internals -----------------------------------------------------------

    @property
    def cap(self) -> int:
        """The most **actionable** records this store holds (ADR-0130 §7)."""
        return self._cap

    def _now(self) -> datetime:
        """The guarded clock's reading, as this store's own error (ADR-0026 §4).

        Raises:
            NotificationStoreError: If the reading is naive, indeterminate, or
                outside the localizable range.
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise NotificationStoreError(str(exc)) from exc

    def _transaction(
        self, what: str, *, immediate: bool = True
    ) -> contextlib.AbstractContextManager[sqlite3.Connection]:
        """Run the block inside one transaction, translating backend failures.

        ``IMMEDIATE`` takes the write lock up front, so §3's read-then-rule-then-write
        cannot interleave with another writer's — which is how the atomicity holds
        **across processes** and not merely across coroutines on one loop.
        ``immediate=False`` is the read form: a deferred transaction, so several
        ``SELECT`` statements in one block see one consistent snapshot.

        Raises:
            NotificationStoreError: If the backend fails at any point.
        """
        return transaction(self._conn, what, error=NotificationStoreError, immediate=immediate)

    @contextlib.asynccontextmanager
    async def _ruling_transaction(self, what: str) -> AsyncIterator[None]:
        """Hold one ``IMMEDIATE`` transaction open across the policy's ruling (§3).

        The transaction spans three worker hops — read the facts, ``await`` the
        ruling, write the record — because §3 requires them to be **one atomic
        act in the store**. Every hop runs on a worker thread through
        :func:`_run_to_completion`, including the rollback, so a cancellation
        arriving mid-block cannot unwind while the connection is in use.

        The block's own failure is re-raised after the rollback, unchanged unless
        it is a backend fault, which becomes this seam's error.

        **The ``BEGIN`` is inside the cleanup, not above it, and that placement
        is the decision.** :func:`_run_to_completion` re-raises a cancellation
        only once the worker has *physically finished*, so a cancellation landing
        on the acquiring hop leaves the transaction genuinely open and then
        raises. Begun above a ``try``, that raise leaves ``__aenter__`` without
        ever entering the block, so no rollback runs, the lock is released, and
        the connection stays in-transaction — the next ``BEGIN`` fails with
        "cannot start a transaction within a transaction" and the store is
        poisoned for every later caller. That is the unconditional resource
        clause of ADR-0060 and the failure ``memory/_transactions.py`` records in
        as many words; the sibling stores are not exposed to it because their
        whole transaction runs inside **one** worker hop, where the cancellation
        cannot land part-way. This one spans three hops by construction, so it
        has to close the window itself.

        Rolling back a ``BEGIN`` that never opened is harmless and deliberate:
        :meth:`_rollback_sync` suppresses the backend's "no transaction is
        active", and where a *previous* caller poisoned the connection this
        clears it rather than inheriting it.

        Args:
            what: What the caller is doing, read as the tail of ``failed to {what}``.

        Yields:
            Nothing; the connection is this store's own.

        Raises:
            NotificationStoreError: If the backend fails opening, running or
                committing the transaction.
        """
        try:
            await _run_to_completion(self._begin_sync, what)
            yield
        except BaseException as exc:
            await _run_to_completion(self._rollback_sync)
            if isinstance(exc, sqlite3.Error):
                msg = f"failed to {what}: {exc}"
                raise NotificationStoreError(msg) from exc
            raise
        await _run_to_completion(self._commit_sync, what)

    def _begin_sync(self, what: str) -> None:
        """Open the write transaction.

        Raises:
            NotificationStoreError: If the backend refuses.
        """
        try:
            self._conn.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as exc:
            msg = f"failed to {what}: {exc}"
            raise NotificationStoreError(msg) from exc

    def _rollback_sync(self) -> None:
        """Abandon the open transaction, absorbing a backend failure.

        A rollback that itself fails must not replace the failure that caused it;
        the connection is poisoned either way and the caller's exception is the
        one worth seeing.
        """
        with contextlib.suppress(sqlite3.Error):
            self._conn.execute("ROLLBACK")

    def _commit_sync(self, what: str) -> None:
        """Commit the open transaction, rolling back if the commit itself fails.

        Raises:
            NotificationStoreError: If the backend refuses.
        """
        try:
            self._conn.execute("COMMIT")
        except sqlite3.Error as exc:
            self._rollback_sync()
            msg = f"failed to {what}: {exc}"
            raise NotificationStoreError(msg) from exc

    @staticmethod
    def _fetch(
        conn: sqlite3.Connection, what: str, sql: str, params: Sequence[object] = ()
    ) -> list[Any]:
        """Run one read on an open connection, translating a backend failure.

        Raises:
            NotificationStoreError: If the store cannot be read.
        """
        try:
            return conn.execute(sql, tuple(params)).fetchall()
        except sqlite3.Error as exc:
            msg = f"failed to {what}: {exc}"
            raise NotificationStoreError(msg) from exc

    def _row(self, conn: sqlite3.Connection, notification_id: str) -> HeldNotification | None:
        """The stored record with ``notification_id``, decoded, or ``None``."""
        where, params = self._seen()
        rows = self._fetch(
            conn,
            "read a notification",
            f"SELECT {_COLUMNS} FROM notifications WHERE id = ? AND {where}",  # noqa: S608 — module text; values bound
            (notification_id, *params),
        )
        return _notification_from(rows[0]) if rows else None

    def _all(self, conn: sqlite3.Connection) -> list[HeldNotification]:
        """Every stored record, oldest first (ADR-0078 §7's ordering, via §7)."""
        where, params = self._seen()
        rows = self._fetch(
            conn,
            "enumerate notifications",
            f"SELECT {_COLUMNS} FROM notifications WHERE {where} "  # noqa: S608 — module text; values bound
            "ORDER BY admitted_at ASC, id ASC",
            params,
        )
        return [_notification_from(row) for row in rows]

    def _actionable(self, conn: sqlite3.Connection, now: datetime) -> list[HeldNotification]:
        """The population the cap counts, and no other (§7, ADR-0215 §3).

        **§8's duplicate rule reads a different one** and is a second read of the
        table, :meth:`_is_duplicate`. Answering both from this list is the
        coupling ADR-0215 §3 forbids in terms, in the direction opposite to
        #1372's: capacity is about the list a person reads, and suppression is
        about repeat contact over one fact.

        SQL narrows to the rows no *act* has ceased; expiry is then judged by the
        record's own predicate, because §7 fixes that boundary half-open and
        re-spelling it here is how two conforming stores come to disagree about
        whether a record is still actionable.

        **The expired-but-retained tail is therefore decoded on every admission,
        and that is accepted rather than overlooked.** It could be narrowed away
        by stamping the candidate's expiry into a column of its own, at the cost
        of a denormalised value that has to keep agreeing with the record it was
        copied from. It is not worth that here: the actionable set is bounded by
        the cap, the tail is bounded by retention, and ADR-0130 §7 answers the
        remaining case in terms — under ``retention is None`` "the storage the
        non-actionable tail occupies is bounded by retention and emptied by §9's
        delete surface", which is the user's own choice and the user's own
        remedy.
        """
        where, params = self._seen()
        rows = self._fetch(
            conn,
            "enumerate actionable notifications",
            f"SELECT {_COLUMNS} FROM notifications WHERE {_UNCEASED} AND {where} "  # noqa: S608 — module text; values bound
            f"ORDER BY admitted_at ASC, id ASC",
            params,
        )
        return [record for record in map(_notification_from, rows) if record.is_actionable_at(now)]

    def _is_duplicate(self, conn: sqlite3.Connection, key: str, now: datetime) -> bool:
        """Whether a record still **speaking for** this key exists (§8, ADR-0215 §2).

        **Every record retained under the key is read**, and the offer is a
        duplicate where any one of them speaks at the ruling instant. Narrowing to
        one row — the most recently admitted, say — is refused in terms by
        ADR-0215 §2: at most one record per key speaks among those *this* decision
        admitted, but a store that ran under ADR-0130 §8 admitted a second the
        moment the first was dismissed, and where that first declared the later
        expiry both speak until the earlier horizon passes. No marker distinguishes
        the two vintages, and none is added.

        **The dismissal half of the SQL narrowing is what ADR-0215 removes**, so
        the dismissed-and-undropped rows under the key are decoded too, and the
        cost is named rather than argued away. The rows *examined* are unchanged
        and were never bounded: the two stamp columns are not carried by the
        ``candidate_key`` index, so every row under the key is fetched today and
        was before — #1801 records that against the ratified store, where it
        already stands, and ADR-0215 §7 neither requires nor forbids the
        denormalised expiry column that would narrow the decode.

        **The one narrowing kept is bound to the ruling instant rather than
        spelled as a bare ``IS NULL``.** A ``DROP`` silences a record from the
        instant it ceased and not before, so a drop stamp *later* than ``now`` —
        which only a clock that ran backwards between the two writes produces —
        leaves the record actionable and still speaking. Excluding it in SQL would
        let this store admit a candidate the canonical fake drops, and two
        conforming stores disagreeing about the instant a key stops speaking is
        what keeping the predicate on the type is for.
        """
        where, params = self._seen()
        rows = self._fetch(
            conn,
            "look up a candidate key",
            f"SELECT {_COLUMNS} FROM notifications "  # noqa: S608 — module text; values bound
            f"WHERE candidate_key = ? AND {_UNSILENCED} AND {where}",
            (key, _to_micros(now), *params),
        )
        return any(record.speaks_for_its_key_at(now) for record in map(_notification_from, rows))

    def _fresh_id(self, conn: sqlite3.Connection) -> str:
        """Draw a record id, refusing one this store already holds.

        **A store that overwrote a record here would lose one silently**, and the
        two dispositions would name the same id — which is ADR-0078's argument
        for making a present id "a hard error, not an overwrite". A
        collision is the *store's* fault and never a caller's, ids being minted
        here, so it carries this seam's error rather than a ``ValueError``.

        Raises:
            NotificationStoreError: If the id source returns something blank, not
                a ``str``, or already present.
        """
        record_id = self._new_id()
        if not isinstance(record_id, str) or not record_id.strip():
            msg = (
                f"the notification store's id source returned "
                f"{describe_untrusted(record_id)}, which is not an identifier"
            )
            raise NotificationStoreError(msg)
        held = self._fetch(
            conn,
            "check a notification id",
            "SELECT 1 FROM notifications WHERE id = ?",
            (record_id,),
        )
        if held:
            msg = (
                f"the notification store's id source returned {record_id!r}, which a "
                f"stored record already holds: admitting over it would lose that record "
                f"and leave two dispositions naming one id"
            )
            raise NotificationStoreError(msg)
        return record_id

    def _preferences_row(self, conn: sqlite3.Connection) -> NotificationPreferences:
        """The standing settings in force, defaulted where nothing is held (§6).

        Raises:
            NotificationStoreError: If the stored value is corrupt.
        """
        rows = self._fetch(
            conn,
            "read the notification preferences",
            "SELECT value FROM notification_preferences WHERE id = 1",
        )
        if not rows:
            return NotificationPreferences()
        try:
            return NotificationPreferences.model_validate_json(
                _text_from(rows[0][0], what="stored preferences")
            )
        except ValidationError as exc:
            msg = f"the stored notification preferences are corrupt: {exc}"
            raise NotificationStoreError(msg) from exc

    def _budget(
        self, conn: sqlite3.Connection, preferences: NotificationPreferences, now: datetime
    ) -> tuple[int, datetime | None]:
        """The two budget facts §5's conjunctive clause reads (§6).

        Entries outside the window in force are **deleted** rather than merely
        skipped, which is what keeps the ledger bounded by the window rather than
        by uptime — and widening the budget window is the "act that says so" §5
        leaves room for, the user asking to be interrupted more being the one
        party entitled to grant it.

        Args:
            conn: The open transaction.
            preferences: The settings whose window and budget are in force.
            now: The ruling instant.

        Returns:
            How many units are spent inside the window, and when it next frees
            one — ``None`` where time alone will not.
        """
        window = preferences.budget_window
        floor = _shift(now, window, backwards=True)
        if floor is not None:
            conn.execute(
                "DELETE FROM notification_interruptions WHERE spent_at <= ?", (_to_micros(floor),)
            )
        spent = [
            _instant_from(row[0], what="interruption instant")
            for row in self._fetch(
                conn,
                "read the interruption budget",
                "SELECT spent_at FROM notification_interruptions ORDER BY spent_at ASC",
            )
        ]
        budget = preferences.interruption_budget
        frees_at: datetime | None = None
        if budget > 0 and len(spent) >= budget:
            frees_at = _shift(spent[len(spent) - budget], window)
        return len(spent), frees_at

    def _facts(self, conn: sqlite3.Connection, key: str | None, now: datetime) -> _StoreFacts:
        """Read everything §5 weighs that is not the candidate itself.

        Args:
            conn: The open ruling transaction.
            key: The offered candidate's key, or ``None`` for a reconsideration —
                which is not an offer, never matches itself, and already holds
                its slot under the cap (§5).
            now: The ruling instant.

        Returns:
            The facts, ready to hand to the policy.
        """
        preferences = self._preferences_row(conn)
        spent, frees_at = self._budget(conn, preferences, now)
        return _StoreFacts(
            preferences=preferences,
            duplicate=key is not None and self._is_duplicate(conn, key, now),
            at_cap=key is not None and len(self._actionable(conn, now)) >= self._cap,
            budget_spent=spent,
            budget_frees_at=frees_at,
        )

    def _record_spend(self, conn: sqlite3.Connection, ruling: NotificationDisposition) -> None:
        """Note a unit spent, if this ruling spent one (ADR-0130 §5).

        A unit is spent when an ``INTERRUPT`` disposition is **recorded**, never
        when contact is attempted and never when it succeeds — and a
        reconsideration ruled ``INTERRUPT`` spends one like any other ruling.
        """
        if ruling.kind is NotificationDispositionKind.INTERRUPT:
            conn.execute(
                "INSERT INTO notification_interruptions(spent_at) VALUES(?)",
                (_to_micros(ruling.ruled_at),),
            )

    def _write(self, conn: sqlite3.Connection, record: HeldNotification) -> None:
        """Insert or replace one record, in the one column order this store uses.

        **One write path for both callers**, so the column list and
        :data:`_COLUMNS` cannot drift apart — which is the same argument
        :func:`_notification_from` makes from the reading side.

        ``OR REPLACE`` is the *reconsideration's* clause and never the
        admission's: an admission has already drawn a
        :meth:`_fresh_id` inside this very transaction, which **raises** on an id
        a stored record holds rather than letting a dict-backed store overwrite
        while a SQL one raised. So there is no admission this can silently absorb
        — a collision has already failed the call and rolled the transaction back
        before reaching here.
        """
        conn.execute(
            "INSERT OR REPLACE INTO notifications(id, candidate_key, candidate, kind, reason, "
            "failed, ruled_at, reconsider_at, admitted_at, retention, dismissed_at, dropped_at, "
            "home_kind, home_id, placement, say, level) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                record.id,
                record.candidate.candidate_key,
                record.candidate.model_dump_json(),
                record.kind.value,
                record.reason.value,
                _failed_json(record.failed),
                _to_micros(record.ruled_at),
                None if record.reconsider_at is None else _to_micros(record.reconsider_at),
                _to_micros(record.admitted_at),
                None if record.retention is None else _duration_micros(record.retention),
                None if record.dismissed_at is None else _to_micros(record.dismissed_at),
                None if record.dropped_at is None else _to_micros(record.dropped_at),
                record.home.kind.value,
                record.home.id,
                record.placement.model_dump_json(),
                *_said_text(record.say, record.level),
            ),
        )

    # --- the contract --------------------------------------------------------

    async def admit(
        self,
        candidate: NotificationCandidate,
        *,
        home: RecordHome,
        placement: Placement,
        policy: NotificationPolicy,
    ) -> NotificationDisposition:
        """Rule on an offered candidate and record the ruling — atomically (§3).

        **A home, a score, or a candidate's say or level no write may carry is refused
        before the atomic act** (ADR-0386 §6:2, ADR-0393 §2:3, ADR-0395 §2:5), with
        ``ValueError``: no lock is taken, no transaction opened, the policy is not asked
        and no trace is emitted, since no ruling was made.

        **One crossing, at most one trace, emitted after the act commits**
        (ADR-0141 §3). The trace is built and appended outside the transaction and
        is subordinate to it: a sink call inside :meth:`_ruling_transaction` would
        let a trace-store fault roll back a committed disposition, spending
        nothing and telling nobody. What it carries is decided by where the
        crossing got to — §4's keys once the ruling committed, and none of them if
        anything raised before that, because a disposition the transaction rolled
        back is not a ruling.

        Raises:
            ValueError: If ``home`` is no ``RecordHome``, or one
                :func:`~ai_assistant.core.types.home_may_be_written` does not allow, or
                ``placement`` is a score :func:`~ai_assistant.core.types.checked_score`
                refuses, or the candidate's say or level is one
                :func:`~ai_assistant.core.types.stored_said` refuses. Nothing is read,
                ruled or written.
            NotificationStoreError: If the clock's reading is unusable, the id
                source returns an unusable id, or the store cannot be read or
                written. Nothing is committed by a failed admission — no record,
                and **no unit of budget**.
        """
        checked_home = _checked_home(home)
        score = checked_score(placement)
        # ADR-0395 §2:5, §4:1: the candidate's say and level, as a write may carry them,
        # judged off its stored fields before the act, as the home and the score are.
        said = stored_said(candidate)
        # The fault path's instant, absent until the clock reads. A crossing that
        # never obtained a reading emits nothing at all (ADR-0141 §3): there is no
        # instant to stamp, `occurred_at` is not optional, and inventing one would
        # put a fabricated instant in a window and move a rate.
        stamped: datetime | None = None
        try:
            async with self._lock, self._ruling_transaction("admit a notification"):
                # **The ruling instant is read inside the exclusion**, as every
                # comparison §5 makes is against it: a reading taken before the
                # lock would be however old the queue ahead of this call was, so a
                # candidate that perished while waiting could still be ruled
                # perishable and spend a unit of budget on an opportunity that had
                # already gone. It is read on this side of the worker hop because
                # it touches no connection, and ADR-0141 §3 pins the trace's
                # `occurred_at` to this one reading rather than to the emission.
                now = stamped = self._now()
                record_id, facts = await _run_to_completion(self._admit_facts, candidate, now)
                ruling = await policy.rule(
                    candidate,
                    notification_id=record_id,
                    preferences=facts.preferences,
                    now=now,
                    duplicate=facts.duplicate,
                    at_cap=facts.at_cap,
                    budget_spent=facts.budget_spent,
                    budget_frees_at=facts.budget_frees_at,
                )
                recorded = await _run_to_completion(
                    self._admit_write, candidate, checked_home, score, said, ruling, record_id, now
                )
        # `Exception` and not `BaseException`: a cancellation is never classified
        # and no trace records one (ADR-0141 §3, ADR-0119 §3, ADR-0060 §1).
        except Exception as error:
            await self._traces.failed(SEAM_ADMIT, occurred_at=stamped, error=error)
            raise
        await self._traces.ruled(
            SEAM_ADMIT,
            occurred_at=now,
            observe=lambda: ruling_metrics(
                candidate=candidate,
                ruling=ruling,
                preferences=facts.preferences,
                duplicate=facts.duplicate,
                at_cap=facts.at_cap,
                now=now,
            ),
        )
        return recorded

    def _admit_facts(
        self, candidate: NotificationCandidate, now: datetime
    ) -> tuple[str, _StoreFacts]:
        """Mint the id and read the four facts, in the transaction.

        Args:
            candidate: The offered proposal, for the key the duplicate lookup
                narrows by.
            now: The ruling instant, already read inside this transaction.

        Returns:
            The record id this ruling would produce, and the facts to rule
            against.

        Raises:
            NotificationStoreError: If the id source returns an unusable id, or
                the store cannot be read. Nothing is committed either way.
        """
        record_id = self._fresh_id(self._conn)
        return record_id, self._facts(self._conn, candidate.candidate_key, now)

    def _admit_write(  # noqa: PLR0913 — the record's every part, each the act's own
        self,
        candidate: NotificationCandidate,
        home: RecordHome,
        score: Placement,
        said: tuple[SayField, LevelField],
        ruling: NotificationDisposition,
        record_id: str,
        now: datetime,
    ) -> NotificationDisposition:
        """Record what was ruled, inside the same transaction the facts were read in.

        **A ``DROP`` writes no durable record** (§8), and the disposition returned
        for one carries no ``notification_id``: there is no record to name.

        Raises:
            ValueError: If the ruling and the candidate make an unconstructable
                record. Raised **before** anything is written, so a record the
                type refuses leaves no spent unit behind it (§5), and the
                enclosing transaction rolls back.
        """
        if ruling.kind is NotificationDispositionKind.DROP:
            return ruling.model_copy(update={"notification_id": None})
        # Built before anything is committed, for the reason above. The record carries
        # its candidate's say and level (ADR-0395 §4:1), judged before the act.
        say, level = said
        record = HeldNotification(
            id=record_id,
            home=home,
            placement=score,
            say=say,
            level=level,
            candidate=candidate,
            kind=ruling.kind,
            reason=ruling.reason,
            failed=ruling.failed,
            ruled_at=now,
            reconsider_at=ruling.reconsider_at,
            admitted_at=now,
            retention=self._retention,
        )
        self._record_spend(self._conn, ruling)
        self._write(self._conn, record)
        return ruling

    async def reconsider(
        self,
        notification_id: str,
        *,
        policy: NotificationPolicy,
        placement: Placement | None = None,
    ) -> NotificationDisposition | None:
        """Re-rule one held record that has fallen due, in place (§5).

        **One record per call, so one trace at most** (ADR-0141 §3), emitted after
        the act commits and subordinate to it exactly as :meth:`admit`'s is. A
        call that **found nothing to rule emits none**: no ruling was made, and a
        trace for one would put a crossing in §5's ruling population that decided
        nothing. A ruling of ``INTERRUPT`` here is the only trace in the stream
        carrying ``held_seconds`` (§4).

        Returns:
            The fresh disposition, or ``None`` where the id named nothing, or
            named a record that is not actionable or has not fallen due.

        Raises:
            ValueError: If ``placement`` is a score
                :func:`~ai_assistant.core.types.checked_score` refuses, before the act.
            NotificationStoreError: If the clock's reading is unusable, or the
                store cannot be read or written.
        """
        score = _checked_rule_score(placement)
        stamped: datetime | None = None  # see :meth:`admit`
        try:
            async with self._lock, self._ruling_transaction("reconsider a notification"):
                now = stamped = self._now()
                held = await _run_to_completion(self._reconsider_facts, notification_id, now)
                if held is None:
                    return None
                record, facts = held
                ruling = await policy.rule(
                    record.candidate,
                    notification_id=record.id,
                    preferences=facts.preferences,
                    now=now,
                    # A reconsideration is not an offer: it never matches itself
                    # (§5), and the record already holds its slot under the cap.
                    duplicate=facts.duplicate,
                    at_cap=facts.at_cap,
                    budget_spent=facts.budget_spent,
                    budget_frees_at=facts.budget_frees_at,
                )
                recorded = await _run_to_completion(
                    self._reconsider_write, record, ruling, now, score
                )
        # `Exception` and not `BaseException`, for :meth:`admit`'s reason.
        except Exception as error:
            await self._traces.failed(SEAM_RECONSIDER, occurred_at=stamped, error=error)
            raise
        await self._traces.ruled(
            SEAM_RECONSIDER,
            occurred_at=now,
            observe=lambda: ruling_metrics(
                candidate=record.candidate,
                ruling=ruling,
                preferences=facts.preferences,
                duplicate=facts.duplicate,
                at_cap=facts.at_cap,
                now=now,
                # The one seam that carries it, and only where the ruling
                # interrupted: the store already holds the instant this is
                # measured from, so the duration travels as a number rather than
                # as a join a later reader would have to make (§4).
                admitted_at=record.admitted_at,
            ),
        )
        return recorded

    def _reconsider_facts(
        self, notification_id: str, now: datetime
    ) -> tuple[HeldNotification, _StoreFacts] | None:
        """The due record and the facts to re-rule it against.

        ``None`` where the id named nothing, or named a record that is not
        actionable or has not fallen due — which a job driving this over a page
        of due records races other writers into by construction.

        Args:
            notification_id: The record to re-rule.
            now: The ruling instant, already read inside this transaction.

        Returns:
            The record and the facts, or ``None`` where there is nothing to rule.

        Raises:
            NotificationStoreError: If the store cannot be read.
        """
        record = self._row(self._conn, notification_id)
        if record is None or not record.is_due_at(now):
            return None
        return record, self._facts(self._conn, None, now)

    def _reconsider_write(
        self,
        record: HeldNotification,
        ruling: NotificationDisposition,
        now: datetime,
        score: Placement | None,
    ) -> NotificationDisposition:
        """Update the record in place, never writing a second one (§5).

        Ruled ``DROP`` it records that disposition and the record ceases to be
        actionable; §7's retention is what removes it. Its score is the meet of the one
        it had and ``score`` (ADR-0393 §4:5). Its say and level stay as they were: a
        ruling is a value code sets, which adds no one and lowers nothing (ADR-0395 §3:5).

        Raises:
            ValueError: If the ruling makes the updated record unconstructable.
                Nothing is written and the enclosing transaction rolls back.
        """
        ruled = HeldNotification(
            id=record.id,
            home=record.home,
            placement=_met(record.placement, score),
            say=record.say,
            level=record.level,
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
        self._record_spend(self._conn, ruling)
        self._write(self._conn, ruled)
        return ruling

    async def due(
        self, *, limit: int = _DEFAULT_PAGE_LIMIT, offset: int = 0
    ) -> list[HeldNotification]:
        """The actionable records whose ``reconsider_at`` has arrived, oldest due first.

        Raises:
            ValueError: If either paging argument is not an ``int`` in
                ``[0, 2**63)``. Refused **before the first await**, so a bad call
                reaches no state at all.
            NotificationStoreError: If the store cannot be read, or a row is
                corrupt.
        """
        _check_page_bound("limit", limit)
        _check_page_bound("offset", offset)
        # One clock reading for the whole page (ADR-0073 §8): a row dropping out
        # mid-scan would otherwise shift every subsequent offset.
        now = self._now()
        async with self._lock:
            due = await _run_to_completion(self._due_sync, limit, offset, now)
        self._counted("due", due)
        return due

    def _due_sync(self, limit: int, offset: int, now: datetime) -> list[HeldNotification]:
        with self._transaction("enumerate due notifications", immediate=False) as conn:
            where, params = self._seen()
            rows = self._fetch(
                conn,
                "enumerate due notifications",
                f"SELECT {_COLUMNS} FROM notifications "  # noqa: S608 — module text; values bound
                f"WHERE {_UNCEASED} AND reconsider_at IS NOT NULL AND reconsider_at <= ? "
                f"AND {where} ORDER BY reconsider_at ASC, id ASC",
                (_to_micros(now), *params),
            )
            # Paging is applied **after** the record's own predicate rather than
            # in SQL, so `offset` counts the rows a caller can actually see.
            records = [record for record in map(_notification_from, rows) if record.is_due_at(now)]
            return records[offset : offset + limit]

    async def held(
        self, *, limit: int = _DEFAULT_PAGE_LIMIT, offset: int = 0
    ) -> list[HeldNotification]:
        """Every retained record, oldest first (§7).

        **Every retained record, not only the actionable ones**: §7 is explicit
        that expiry "deletes nothing, and an expired record stays enumerable and
        renders as expired", so filtering here would hide from the user the record
        whose moment passed.

        Raises:
            ValueError: If either paging argument is not an ``int`` in
                ``[0, 2**63)``.
            NotificationStoreError: If the store cannot be read, or a row is
                corrupt.
        """
        _check_page_bound("limit", limit)
        _check_page_bound("offset", offset)
        async with self._lock:
            held = await _run_to_completion(self._held_sync, limit, offset)
        self._counted("held", held)
        return held

    def _held_sync(self, limit: int, offset: int) -> list[HeldNotification]:
        with self._transaction("enumerate notifications", immediate=False) as conn:
            # Withholding, the sight narrows the rows before the order, the limit and
            # the offset (ADR-0383 §7:2, §8:1).
            where, params = self._seen()
            rows = self._fetch(
                conn,
                "enumerate notifications",
                f"SELECT {_COLUMNS} FROM notifications WHERE {where} "  # noqa: S608 — module text; values bound
                f"ORDER BY admitted_at ASC, id ASC LIMIT ? OFFSET ?",
                (*params, limit, offset),
            )
            return [_notification_from(row) for row in rows]

    async def get(self, notification_id: str) -> HeldNotification | None:
        """One record by id, or ``None`` where the id names nothing.

        Raises:
            NotificationStoreError: If the store cannot be read, or the row is
                corrupt.
        """
        async with self._lock:
            found = await _run_to_completion(self._get_sync, notification_id)
        self._counted("get", () if found is None else (found,))
        return found

    def _get_sync(self, notification_id: str) -> HeldNotification | None:
        with self._transaction("read a notification", immediate=False) as conn:
            return self._row(conn, notification_id)

    async def dismiss(self, notification_id: str, *, placement: Placement | None = None) -> bool:
        """End one record's actionability, leaving it readable (§7, §9).

        It frees a slot under the cap at once and does **not** free the record's
        key: the record goes on suppressing that key until the expiry its own
        candidate declared — or, where the candidate declared none, no further
        than its actionability reached (ADR-0215 §§1-2).

        Returns:
            ``True`` if an actionable record was dismissed, ``False`` if the id
            named nothing or named a record that was already not actionable —
            the cessation instant a retention horizon is measured from may not be
            moved by a second call.

        The record dismissed takes the meet of its score and ``placement`` (ADR-0393
        §4:5).

        Raises:
            ValueError: If ``placement`` is a score
                :func:`~ai_assistant.core.types.checked_score` refuses, before any I/O.
            NotificationStoreError: If the store cannot be written.
        """
        score = _checked_rule_score(placement)
        async with self._lock:
            return await _run_to_completion(self._dismiss_sync, notification_id, score)

    def _dismiss_sync(self, notification_id: str, score: Placement | None) -> bool:
        with self._transaction("dismiss a notification") as conn:
            # Read inside the exclusion: this instant is what a retention horizon
            # is measured from, and a second call may not move it (§7).
            now = self._now()
            record = self._row(conn, notification_id)
            if record is None or not record.is_actionable_at(now):
                return False
            conn.execute(
                "UPDATE notifications SET dismissed_at = ?, placement = ? WHERE id = ?",
                (_to_micros(now), _met(record.placement, score).model_dump_json(), record.id),
            )
            return True

    async def preferences(self) -> NotificationPreferences:
        """The three standing settings in force, defaulted where nothing is set (§6).

        Raises:
            NotificationStoreError: If the store cannot be read, or the stored
                value is corrupt.
        """
        async with self._lock:
            preferences = await _run_to_completion(self._preferences_sync)
        # A standing setting, not a record of any domain: answered alike bound or not,
        # and its event counts no record (ADR-0383 §3, §11:1).
        self._counted("preferences", ())
        return preferences

    def _preferences_sync(self) -> NotificationPreferences:
        with self._transaction("read the notification preferences", immediate=False) as conn:
            return self._preferences_row(conn)

    async def set_preferences(
        self, preferences: NotificationPreferences, *, placement: Placement | None = None
    ) -> int:
        """Write the standing settings, and re-arm what the change reaches (§6).

        Each record re-armed takes the meet of its score and ``placement`` (ADR-0393
        §4:5).

        Returns:
            How many records the write made due for reconsideration.

        Raises:
            ValueError: If ``placement`` is a score
                :func:`~ai_assistant.core.types.checked_score` refuses, before any I/O.
            NotificationStoreError: If the store cannot be written.
        """
        score = _checked_rule_score(placement)
        async with self._lock:
            return await _run_to_completion(self._set_preferences_sync, preferences, score)

    def _set_preferences_sync(
        self, preferences: NotificationPreferences, score: Placement | None
    ) -> int:
        """The write and the re-arming, as one atomic act (§6).

        **Nothing here re-rules anything.** Stamping the write instant routes the
        act through §5's one ruling path instead of adding a second, and the
        reconsideration job picks the records up on its next run.
        """
        with self._transaction("write the notification preferences") as conn:
            now = self._now()
            previous = self._preferences_row(conn)
            removable = _conditions_a_change_removes(previous, preferences)
            raised = _classes_reaching(previous, preferences, NotificationReach.INTERRUPT)
            silenced = _classes_reaching(previous, preferences, NotificationReach.OFF)
            touched = 0
            for record in self._actionable(conn, now):
                # No setting change reaches a record already ruled INTERRUPT (§6).
                if record.kind is not NotificationDispositionKind.HOLD:
                    continue
                held_class = record.candidate.notification_class
                reaches = (
                    # Lowering a class to `off` is the one change that reads no
                    # failed set: "never tell me this" reaches what is already
                    # held, including a record held only for an absent expiry.
                    held_class in silenced
                    or (
                        held_class in raised
                        and NotificationCondition.REACH_INTERRUPT in record.failed
                    )
                    or bool(set(record.failed) & removable)
                )
                if reaches:
                    conn.execute(
                        "UPDATE notifications SET reconsider_at = ?, placement = ? WHERE id = ?",
                        (
                            _to_micros(now),
                            _met(record.placement, score).model_dump_json(),
                            record.id,
                        ),
                    )
                    touched += 1
            conn.execute(
                "INSERT OR REPLACE INTO notification_preferences(id, value) VALUES(1, ?)",
                (preferences.model_dump_json(),),
            )
            return touched

    async def delete(self, notification_id: str) -> bool:
        """Destroy one record — **unconditionally** (§9, ADR-0004 §6).

        **It does not refund a unit of budget** (§5): destroying the record of an
        interruption does not unmake the interruption, and a store that let it
        would hand any caller a way to spend the budget twice per window.

        Raises:
            NotificationStoreError: If the store cannot be written.
        """
        async with self._lock:
            return await _run_to_completion(self._delete_sync, notification_id)

    def _delete_sync(self, notification_id: str) -> bool:
        with self._transaction("delete a notification") as conn:
            where, params = self._seen()
            deleted = conn.execute(
                f"DELETE FROM notifications WHERE id = ? AND {where}",  # noqa: S608 — module text; values bound
                (notification_id, *params),
            ).rowcount
            return deleted > 0

    async def clear(self) -> int:
        """Destroy every record, whatever its state (§9, ADR-0007).

        It does **not** reset the standing preferences: those are the user's
        settings rather than the user's notifications, and a sweep that silently
        restored every class to ``hold`` would undo a "never tell me this" the
        user meant to keep. It does **not** refund the budget either, for
        :meth:`delete`'s reason.

        Raises:
            NotificationStoreError: If the store cannot be written.
        """
        async with self._lock:
            return await _run_to_completion(self._clear_sync)

    def _clear_sync(self) -> int:
        with self._transaction("clear the notification store") as conn:
            where, params = self._seen()
            return int(
                conn.execute(
                    f"DELETE FROM notifications WHERE {where}",  # noqa: S608 — module text; values bound
                    params,
                ).rowcount
            )

    async def export(self) -> list[HeldNotification]:
        """Every stored record, for the user's own data export (ADR-0004 §6).

        Every record is included, dismissed, expired and dropped alike: the
        content is the user's. **No spend instant appears**: the ledger is a rate
        limiter's state rather than the user's content.

        Raises:
            NotificationStoreError: If the store cannot be read, or a row is
                corrupt.
        """
        async with self._lock:
            exported = await _run_to_completion(self._export_sync)
        self._counted("export", exported)
        return exported

    def _export_sync(self) -> list[HeldNotification]:
        with self._transaction("export the notification store", immediate=False) as conn:
            return self._all(conn)

    async def purge(self) -> int:
        """Sweep the records retention has released (§7).

        **No record is purged while it still speaks for its key, whatever its
        retention** (ADR-0215 §4, replacing §7's actionability guard), so a
        record's key suppresses duplicates for the whole time §8 says it does; and
        ``retention is None`` is a complete answer rather than an undefined
        expression. Both conditions are answered by
        :meth:`~ai_assistant.core.types.HeldNotification.is_purgeable_at` and
        neither is composed here (§4). **It refunds no unit of budget** (§5), which
        matters here more than at :meth:`delete`: this is a *scheduler's* act, so
        a store deriving its spend count from the retained records would widen the
        budget on a timer wherever a deployment configured a retention shorter
        than the budget window.

        Raises:
            NotificationStoreError: If the store cannot be written.
        """
        async with self._lock:
            return await _run_to_completion(self._purge_sync)

    def _purge_sync(self) -> int:
        with self._transaction("purge the notification store") as conn:
            now = self._now()
            # `retention IS NULL` is excluded in SQL because the exclusion is
            # about the *column* and nothing else; the horizon and whether the
            # record still speaks for its key are then judged by the record,
            # which is where their one definition lives (`is_purgeable_at`) and
            # where ADR-0215 §4 requires them to stay.
            where, params = self._seen()
            rows = self._fetch(
                conn,
                "purge the notification store",
                f"SELECT {_COLUMNS} FROM notifications WHERE retention IS NOT NULL AND {where}",  # noqa: S608 — module text; values bound
                params,
            )
            doomed = [
                record.id for record in map(_notification_from, rows) if record.is_purgeable_at(now)
            ]
            for notification_id in doomed:
                conn.execute("DELETE FROM notifications WHERE id = ?", (notification_id,))
            return len(doomed)
