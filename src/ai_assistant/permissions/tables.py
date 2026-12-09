"""A persistent :class:`~ai_assistant.core.protocols.PermissionTableStore` on SQLite.

ADR-0418 §2, §3: every kind's table of rows, each row under an identifier never reused,
with who made it and when, and each removal, by whom and when, keeping the removed row;
and the kinds held, each from the step that first wrote its starting table.

**It stores; it does not decide.** Nothing here sorts a call into a kind (ADR-0418 §4),
says whether a kind is one any declaration names or whether a speaker has an identity
(the row commands', §9:3), or reads a row for a call (the check's, §6). It holds the
rules of its own that only the step that writes can decide against every other writer:
a kind's table is written once (§3:2), a speaker has at most one standing row, and a row
never changes (§2:7).

**Each held kind's stated audience** (ADR-0420 §3:1, §3:10; ADR-0444 §3:2) is kept beside
its rows: every value it has held, with who made it and when, the latest being the
table's. The first is made by the hub: the starting table's, or, on a file stepped from
label ``2``, the step's no one; ``set_audience`` writes each one after. A value is stored
as named, a group included (ADR-0444 §4:3), as the canonical JSON of its ``Viewers``.

**The file is the line store's** (ADR-0418 §3:12): the table store is the line store's
successor in ``permission_lines.db``, and its schema advances that file's label, from the
line store's ``1`` to ``2``, and then, for the audience (ADR-0420 §12:3, ADR-0444 §12:2),
to ``3``. **This store opens a file at its own label, creates its tables on a new file,
and steps a file at either earlier label in place.** A file at the line store's label
(§3:13): the step **drops every line the file holds, standing or removed**, on the owner's
ruling recorded on issue #4008 (ADR-0326 §3:4, §4:4), since a made line cannot be carried
whole into rows (ADR-0418 §3's note), and creates this store's tables holding no kind.
Rows then start from the starting tables the hub writes as it starts (§3:14 to §3:16). A
file at label ``2``: the step adds the audiences and **writes no one as the stated
audience of every held kind** (ADR-0444 §12:1, §12:2), made by the hub at one reading of
the store's clock, keeping every row as it was. Each step runs in the one transaction that
opens the file. A file at any other label, or one at an earlier label that does not hold
that label's tables alone, is refused before anything is written, as ADR-0326 §5:3 refuses
a label this code does not step.

**The house style** of the stores beside this one: one owned connection, an
:class:`asyncio.Lock` around SQL run in a worker thread that the lock outlives (ADR-0054),
every member that writes one ``BEGIN IMMEDIATE`` transaction — which is how the contract's
one step holds across processes as well as coroutines — and an owner-only database file,
restricted before the first write (ADR-0004 §4). Every id and value is held verbatim and
compared as given, since SQLite's text comparison is exact.

**What binds a file under the data directory, and how each is met.**

* *Mode* (ADR-0004 §4): the file and any sidecar beside it are ``0600``.
* *Backup* (ADR-0123): the artifact carries every file in the data directory but the
  exclusions ADR-0123 §3 lists; nothing excludes this one, so it is backed up with the
  rest, and nothing is registered.
* *Purge* (ADR-0126 §1): the unit is the directory, with no per-store list, so deleting
  the owner's data destroys this file with everything else, and nothing is registered.
* *Upgrades* (ADR-0326): the schema is version 3, written as ``PRAGMA user_version`` when
  the tables are created; the step from the line store's version 1 drops its lines
  (§3:13), and the step from version 2 writes no one on every held kind (ADR-0444 §12:2).
  Its entry in ``scripts/upgrade_stores.py`` is the line store's, raised, with the carries
  that restate the drop and the audience.

Where the file goes is the composition root's.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import sqlite3
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from uuid import uuid4

import structlog
from pydantic import ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import PermissionTableStoreError
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    UNKNOWN,
    AnyKnownSpeaker,
    CallKind,
    IdentityKind,
    KindAudience,
    KindTable,
    Row,
    RowChange,
    RowChangeKind,
    RowRefusal,
    StartingTable,
    Sureness,
    Unknown,
    Viewers,
    describe_untrusted,
    encodable_text,
    identity_kind,
)
from ai_assistant.permissions._transactions import transaction

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractContextManager

__all__ = [
    "LINE_STORE_SCHEMA_VERSION",
    "PERMISSION_TABLES_SCHEMA_VERSION",
    "ROWS_ONLY_SCHEMA_VERSION",
    "SqlitePermissionTableStore",
]

_log = structlog.get_logger(__name__)

_OWNER_ONLY: Final = 0o600

#: The sidecars SQLite may keep beside a database file, each holding the same pages the
#: database does, so ADR-0004 §4 reaches them too (#490).
_SIDECARS: Final = ("-journal", "-wal", "-shm")

#: The schema this code writes (ADR-0326 §5:3): the line store's file's label advanced
#: (ADR-0418 §3:12), then again for each kind's stated audience (ADR-0420 §12:3).
PERMISSION_TABLES_SCHEMA_VERSION: Final = 3

#: The table store's label before each kind's stated audience, which this store steps
#: from, writing no one on every held kind (ADR-0444 §12:2).
ROWS_ONLY_SCHEMA_VERSION: Final = 2

#: The line store's label, the one this store steps from, dropping its lines (§3:13).
LINE_STORE_SCHEMA_VERSION: Final = 1

#: What a file the line store wrote holds: its one table of lines, whose index goes with it,
#: and SQLite's own sequence table, which its ``AUTOINCREMENT`` made.
_LINE_STORE_TABLES: Final = frozenset({"lines", "sqlite_sequence"})

#: What a file at :data:`ROWS_ONLY_SCHEMA_VERSION` holds: the kinds, the rows, and SQLite's
#: own sequence table.
_ROWS_ONLY_TABLES: Final = frozenset({"kinds", "rows", "sqlite_sequence"})

#: How many times a write re-mints an identifier that a row already carries before it
#: fails as a store fault.
_MINT_BUDGET: Final = 8

#: How a row's subject is held when it is not a speaker's identifier. Every identifier
#: carries a ``:`` (ADR-0417 §3:1) and neither of these does, so none is read as another.
_DEFAULT_SUBJECT: Final = "any_known_speaker"
_UNKNOWN_SUBJECT: Final = "unknown"

#: Both tables are ``STRICT``, so the file itself refuses a value of another storage
#: class in a ``TEXT`` column, a BLOB above all: a key a query filters on could otherwise
#: hold a value no query matches, and a row it hid would read as no row. ``STRICT`` needs
#: SQLite 3.37 or later.
_SCHEMA: Final = (
    # One row per held kind, in the order first held: a kind is held from the step that
    # first writes its starting table, whatever its rows become (ADR-0418 §3:2).
    "CREATE TABLE kinds(seq INTEGER PRIMARY KEY AUTOINCREMENT, capability TEXT NOT NULL, "
    "name TEXT NOT NULL, UNIQUE(capability, name)) STRICT",
    # One row per row ever made, in the order made, kept when removed. `seq` orders; `id`
    # is unique among every row, removed ones included, so it is never reused. A
    # threshold is NULL exactly on Unknown's row.
    "CREATE TABLE rows(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, "
    "capability TEXT NOT NULL, name TEXT NOT NULL, subject TEXT NOT NULL, threshold TEXT, "
    "made_by TEXT NOT NULL, made_at TEXT NOT NULL, removed_by TEXT, removed_at TEXT) STRICT",
    # At most one standing row naming one subject on one kind (ADR-0418 §2:9), held by
    # the file as well as by the code that writes it.
    "CREATE UNIQUE INDEX rows_standing ON rows(capability, name, subject) WHERE removed_at IS NULL",
    # A kind's history, in the order made, without walking every other kind's.
    "CREATE INDEX rows_by_kind ON rows(capability, name, seq)",
)

#: Each held kind's stated audience, every value it has held, in the order made: the
#: latest is the table's (ADR-0420 §3:10, ADR-0444 §3:2). Created with the tables above on
#: a new file, and by the step from :data:`ROWS_ONLY_SCHEMA_VERSION`.
_AUDIENCE_SCHEMA: Final = (
    "CREATE TABLE audiences(seq INTEGER PRIMARY KEY AUTOINCREMENT, capability TEXT NOT NULL, "
    "name TEXT NOT NULL, audience TEXT NOT NULL, made_by TEXT NOT NULL, "
    "made_at TEXT NOT NULL) STRICT",
    "CREATE INDEX audiences_by_kind ON audiences(capability, name, seq)",
)

_AUDIENCE_COLUMNS: Final = "capability, name, audience, made_by, made_at"

_COLUMNS: Final = (
    "id, capability, name, subject, threshold, made_by, made_at, removed_by, removed_at"
)
_FIELDS: Final = tuple(name.strip() for name in _COLUMNS.split(","))

#: The columns a row may hold NULL in: Unknown's row's threshold, and a standing row's
#: removal.
_NULLABLE: Final = frozenset({"threshold", "removed_by", "removed_at"})


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes (ADR-0054).

    Duplicated from :mod:`ai_assistant.permissions.grants`, whose docstring carries the
    whole argument, rather than imported: each SQLite store carries its own, and #506 and
    #563 track consolidating the family. In short: a cancelled caller keeps the lock until
    the thread using the connection has returned, every failure the worker sees is
    relayed, and the completion wait is submitted at most once (#697).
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


def _random_id() -> str:
    """A fresh row identifier: ``row:``, then 128 random bits as lowercase hex."""
    return f"row:{uuid4().hex}"


# --- arguments, checked before any I/O -------------------------------------------------
#
# Duplicated in :mod:`ai_assistant.testing.permission_tables`, which may not import this
# module (``lint-imports``), as the line store's helpers are.

#: A threshold a row may hold (ADR-0418 §2:6).
_THRESHOLDS: Final = frozenset({Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED})


def _text(value: object, *, name: str) -> str:
    """A non-blank ``str`` with a UTF-8 encoding, or a ``ValueError`` before any I/O."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-blank str, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return encodable_text(value)
    except ValueError as exc:
        msg = f"{name} must be text with a UTF-8 encoding"
        raise ValueError(msg) from exc


def _identifier(value: object, *, name: str) -> tuple[str, IdentityKind]:
    """An identifier of ADR-0417 §3:1's scheme and its kind, or a ``ValueError``."""
    held = _text(value, name=name)
    try:
        return held, identity_kind(held)
    except (TypeError, ValueError) as exc:
        msg = f"{name} must be a person's, an entity's or a group's identifier"
        raise ValueError(msg) from exc


def _by(value: object) -> str:
    """Whoever makes a change: a person's or an entity's identifier, or a ``ValueError``."""
    held, kind = _identifier(value, name="by")
    if kind is IdentityKind.GROUP:
        msg = "by must be a person's or an entity's identifier, not a group's"
        raise ValueError(msg)
    return held


def _speaker(value: object) -> str | Unknown:
    """A speaker as a writing member takes it: an identifier of the scheme, or Unknown."""
    if value is UNKNOWN:
        return UNKNOWN
    return _identifier(value, name="speaker")[0]


def _kind(value: object) -> CallKind:
    """``value`` as a ``CallKind`` whose every field passes validation, or a ``ValueError``.

    An instance is not proof of its own validity: ``model_copy(update=…)`` and
    ``model_construct`` skip validation, and a row the store committed from one would fail
    to read back. So the instance's contents are validated again before any I/O.
    """
    if not isinstance(value, CallKind):
        msg = f"kind must be a CallKind, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return CallKind.model_validate(value.model_dump())
    except ValidationError as exc:
        msg = "kind is not a valid CallKind"
        raise ValueError(msg) from exc


def _threshold(value: object, *, name: str) -> Sureness:
    """``weak``, ``normal`` or ``confirmed``, or a ``ValueError`` (ADR-0418 §2:6)."""
    if isinstance(value, Sureness) and value in _THRESHOLDS:
        return value
    msg = f"{name} must be weak, normal or confirmed, got {describe_untrusted(value)}"
    raise ValueError(msg)


def _viewers(value: object) -> Viewers:
    """``value`` as a ``Viewers`` whose every field passes validation, or a ``ValueError``."""
    if not isinstance(value, Viewers):
        msg = f"audience must be a Viewers, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return Viewers.model_validate(value.model_dump())
    except ValidationError as exc:
        msg = "audience is not a valid Viewers"
        raise ValueError(msg) from exc


def _starting(value: object) -> tuple[StartingTable, ...]:
    """The starting tables, each validated again and each kind once, or a ``ValueError``."""
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        msg = f"tables must be a sequence of StartingTable, got {describe_untrusted(value)}"
        raise ValueError(msg)
    held: dict[CallKind, StartingTable] = {}
    for one in tuple(value):
        if not isinstance(one, StartingTable):
            msg = f"each starting table must be a StartingTable, got {describe_untrusted(one)}"
            raise ValueError(msg)
        try:
            table = StartingTable.model_validate(one.model_dump())
        except ValidationError as exc:
            msg = "a starting table is not a valid StartingTable"
            raise ValueError(msg) from exc
        if held.setdefault(table.kind, table) != table:
            msg = "two starting tables name one kind with different starting rows or audiences"
            raise ValueError(msg)
    return tuple(held.values())


def _not_a_rows_speaker(speaker: str) -> bool:
    """Whether no row names ``speaker`` as its own: a group or the hub (ADR-0418 §2:4)."""
    return speaker == HUB_ENTITY_ID or identity_kind(speaker) is IdentityKind.GROUP


# --- what a write decides, against a kind's standing table -----------------------------

type _Subject = str | AnyKnownSpeaker | Unknown


@dataclass(frozen=True)
class _Step:
    """One writing step's maker and instant, and the identifiers it has minted so far."""

    by: str
    at: datetime
    taken: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class _Plan:
    """What one write decided against a table: an outcome, or rows to remove and make."""

    refusal: RowRefusal | None = None
    remove: tuple[Row, ...] = ()
    make: tuple[tuple[_Subject, Sureness | None], ...] = ()


def _naming(table: KindTable, subject: _Subject) -> Row | None:
    return next((one for one in table.rows if one.subject == subject), None)


def _plan_add(table: KindTable, speaker: str) -> _Plan:
    if _naming(table, speaker) is not None:
        return _Plan()
    default = _naming(table, ANY_KNOWN_SPEAKER)
    threshold = Sureness.WEAK if default is None else default.threshold
    return _Plan(make=((speaker, threshold),))


def _plan_set(table: KindTable, speaker: str, threshold: Sureness) -> _Plan:
    standing = _naming(table, speaker)
    if standing is None:
        return _Plan(refusal=RowRefusal.NO_SUCH_ROW)
    if standing.threshold is threshold:
        return _Plan()
    return _Plan(remove=(standing,), make=((speaker, threshold),))


def _plan_remove(table: KindTable, speaker: str) -> _Plan:
    standing = _naming(table, speaker)
    if standing is None:
        return _Plan(refusal=RowRefusal.NO_SUCH_ROW)
    return _Plan(remove=(standing,))


def _plan_defaults(table: KindTable, default: Sureness | None, *, unknown_may: bool) -> _Plan:
    if unknown_may and default is not None and default > Sureness.WEAK:
        return _Plan(refusal=RowRefusal.STRICTER_THAN_UNKNOWNS)
    remove: list[Row] = []
    make: list[tuple[_Subject, Sureness | None]] = []
    standing_default = _naming(table, ANY_KNOWN_SPEAKER)
    if (None if standing_default is None else standing_default.threshold) != default:
        if standing_default is not None:
            remove.append(standing_default)
        if default is not None:
            make.append((ANY_KNOWN_SPEAKER, default))
    unknowns = _naming(table, UNKNOWN)
    if (unknowns is not None) != unknown_may:
        if unknowns is not None:
            remove.append(unknowns)
        else:
            make.append((UNKNOWN, None))
    return _Plan(remove=tuple(remove), make=tuple(make))


# --- the file's spelling ---------------------------------------------------------------


def _instant(value: datetime) -> str:
    """An instant as the file holds it: ISO 8601 text, in UTC."""
    return value.astimezone(UTC).isoformat()


def _subject_text(subject: _Subject) -> str:
    """A row's subject as the file holds it."""
    if isinstance(subject, AnyKnownSpeaker):
        return _DEFAULT_SUBJECT
    if isinstance(subject, Unknown):
        return _UNKNOWN_SUBJECT
    return subject


def _subject_from(text: object) -> object:
    """A row's subject from the file, left for the row's validation to judge."""
    if text == _DEFAULT_SUBJECT:
        return ANY_KNOWN_SPEAKER
    if text == _UNKNOWN_SUBJECT:
        return UNKNOWN
    return text


def _row_from(stored: Sequence[Any]) -> Row:
    """A row from its stored record.

    Raises:
        PermissionTableStoreError: If the record does not make a row.
    """
    # Every column is text or, where a row may leave it empty, NULL. Anything else, a BLOB
    # above all, is refused here rather than coerced: a row read back under an identifier
    # the file does not hold could not be written to by that identifier.
    if len(stored) != len(_FIELDS) or any(
        not isinstance(value, str) and (value is not None or field not in _NULLABLE)
        for field, value in zip(_FIELDS, stored, strict=False)
    ):
        msg = "a stored row is corrupt: a column holds no text"
        raise PermissionTableStoreError(msg)
    try:
        (row_id, capability, name, subject, threshold, made_by, made_at, removed_by, gone) = stored
        return Row.model_validate(
            {
                "id": row_id,
                "kind": {"capability": capability, "name": name},
                "subject": _subject_from(subject),
                "threshold": threshold,
                "made_by": made_by,
                "made_at": made_at,
                "removed_by": removed_by,
                "removed_at": gone,
            }
        )
    except (ValidationError, ValueError) as exc:
        msg = "a stored row is corrupt"
        raise PermissionTableStoreError(msg) from exc


def _audience_text(audience: Viewers) -> str:
    """A stated audience as the file holds it: its ``Viewers``' canonical JSON, as named."""
    return json.dumps(
        audience.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def _audience_from(stored: Sequence[Any]) -> KindAudience:
    """One value of a kind's stated audience from its stored record.

    Raises:
        PermissionTableStoreError: If the record does not make a value.
    """
    if len(stored) != len(_AUDIENCE_COLUMNS.split(",")) or any(
        not isinstance(value, str) for value in stored
    ):
        msg = "a stored audience is corrupt: a column holds no text"
        raise PermissionTableStoreError(msg)
    try:
        capability, name, audience, made_by, made_at = stored
        return KindAudience.model_validate(
            {
                "kind": {"capability": capability, "name": name},
                "audience": Viewers.model_validate_json(audience),
                "made_by": made_by,
                "made_at": made_at,
            }
        )
    except (ValidationError, ValueError) as exc:
        msg = "a stored audience is corrupt"
        raise PermissionTableStoreError(msg) from exc


class SqlitePermissionTableStore:
    """Every kind's table of rows and its stated audience, on SQLite (ADR-0418 §2, §3)."""

    def __init__(
        self,
        *,
        path: Path | str,
        now: Callable[[], datetime] = _utcnow,
        new_id: Callable[[], str] = _random_id,
    ) -> None:
        """Open the store at ``path``, creating its tables, holding no kind, where it is new.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
            now: The clock every instant the store records is read from.
            new_id: Mints a row's identifier. An identifier a row already carries, a
                removed one's included, is minted again.

        Raises:
            PermissionTableStoreError: If the database cannot be opened or prepared, or it
                carries tables under a schema version this build neither opens nor steps.
        """
        # ADR-0026 §2: every reading aware and converted to UTC, checked where it is read.
        self._clock = checked_clock(now, owner="SqlitePermissionTableStore")
        self._new_id = new_id
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    # --- opening -------------------------------------------------------------------

    def _setup(self) -> sqlite3.Connection:
        """Open the connection, and create the schema where the file is new.

        Raises:
            PermissionTableStoreError: If the database cannot be opened or prepared, or it
                carries tables under another schema version.
        """
        try:
            # Autocommit, so every transaction is an explicit BEGIN this module
            # controls: the driver's implicit ones are deferred, which would open a
            # read-decide-write member to interleaving.
            conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # ``ValueError`` for a path carrying a NUL, which the driver raises rather
            # than a ``sqlite3.Error`` (#1933).
            msg = f"failed to open the table store at {self._path!r}: {exc}"
            raise PermissionTableStoreError(msg) from exc
        try:
            try:
                # Restricted before the first write: SQLite copies the file's mode onto
                # every journal it creates (ADR-0004 §4).
                self._restrict_permissions()
            except OSError as exc:
                msg = f"failed to open the table store at {self._path!r}: {exc}"
                raise PermissionTableStoreError(msg) from exc
            with self._transaction("prepare the table store", conn=conn) as held:
                self._prepare(held)
        except BaseException:
            conn.close()  # never leak the connection when opening fails
            raise
        return conn

    def _prepare(self, conn: sqlite3.Connection) -> None:
        """Check the file's version, step an earlier one, and create the tables where new.

        Raises:
            PermissionTableStoreError: If the file carries tables under a version this build
                neither opens nor steps, or an earlier label over other tables, or the step
                cannot read its clock.
        """
        tables = {
            str(name)
            for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        # A file is created only where it holds no table and no label, and stepped only
        # where it holds an earlier label's tables at that label: the line store's
        # (ADR-0418 §3:13) or the table store's before the audience (ADR-0444 §12:2). Every
        # other label is refused before anything is written, a table-free file's included:
        # a newer one is a label this code does not understand (ADR-0326 §5:3), and a file
        # that holds tables under any other version, or a label with no tables, is not one
        # any release wrote.
        if version == LINE_STORE_SCHEMA_VERSION and "lines" in tables:
            if not tables <= _LINE_STORE_TABLES:
                msg = (
                    f"the file at {self._path!r} holds the line store's label beside tables "
                    "the line store never wrote, so it is not stepped"
                )
                raise PermissionTableStoreError(msg)
            self._drop_the_lines(conn, sequenced="sqlite_sequence" in tables)
        elif version == ROWS_ONLY_SCHEMA_VERSION and tables:
            if tables != _ROWS_ONLY_TABLES:
                msg = (
                    f"the file at {self._path!r} holds the table store's label "
                    f"{ROWS_ONLY_SCHEMA_VERSION} beside tables it never wrote, so it is not "
                    "stepped"
                )
                raise PermissionTableStoreError(msg)
            self._write_no_one(conn)
            return
        elif tables or version != 0:
            if not tables or version != PERMISSION_TABLES_SCHEMA_VERSION:
                msg = (
                    f"the table store at {self._path!r} has schema version {version}; "
                    f"this build opens only version {PERMISSION_TABLES_SCHEMA_VERSION}, and "
                    f"steps only versions {LINE_STORE_SCHEMA_VERSION} and "
                    f"{ROWS_ONLY_SCHEMA_VERSION}"
                )
                raise PermissionTableStoreError(msg)
            return
        for statement in (*_SCHEMA, *_AUDIENCE_SCHEMA):
            conn.execute(statement)
        conn.execute(f"PRAGMA user_version = {PERMISSION_TABLES_SCHEMA_VERSION}")
        _log.info("permission_table_store_created")

    def _write_no_one(self, conn: sqlite3.Connection) -> None:
        """Step a file at :data:`ROWS_ONLY_SCHEMA_VERSION`: no one on every held kind.

        ADR-0444 §12:1, §12:2 (ADR-0420 §3:2, §12:3): the audiences are created and every
        held kind's stated audience written as no one, made by the hub at one reading of
        the store's clock, in the order the kinds were first held; every kind and row is
        kept as it was. Inside the transaction that opens the file, so the audiences and the
        new label land together or not at all (ADR-0326 §4:3). The count alone is logged.

        Raises:
            PermissionTableStoreError: If the clock's reading is not an aware instant.
        """
        kinds = conn.execute("SELECT capability, name FROM kinds ORDER BY seq").fetchall()
        for statement in _AUDIENCE_SCHEMA:
            conn.execute(statement)
        if kinds:
            at, no_one = _instant(self._now()), _audience_text(Viewers.no_one())
            conn.executemany(
                f"INSERT INTO audiences({_AUDIENCE_COLUMNS}) VALUES (?, ?, ?, ?, ?)",  # noqa: S608 — only constants are interpolated
                [(capability, name, no_one, HUB_ENTITY_ID, at) for capability, name in kinds],
            )
        conn.execute(f"PRAGMA user_version = {PERMISSION_TABLES_SCHEMA_VERSION}")
        _log.info("permission_audiences_written", kinds=len(kinds))

    @staticmethod
    def _drop_the_lines(conn: sqlite3.Connection, *, sequenced: bool) -> None:
        """Drop every line a file the line store wrote holds, standing or removed (§3:13).

        Inside the transaction that opens the file, so the drop, the new tables and the
        new label land together or not at all (ADR-0326 §4:3). The counts alone are
        logged: no line's parts, maker or identifier (ADR-0326 §4:4's record of the drop).
        """
        standing, removed = conn.execute(
            "SELECT count(*) FILTER (WHERE removed_at IS NULL), "
            "count(*) FILTER (WHERE removed_at IS NOT NULL) FROM lines"
        ).fetchone()
        conn.execute("DROP TABLE lines")
        if sequenced:
            conn.execute("DELETE FROM sqlite_sequence WHERE name = 'lines'")
        _log.info(
            "permission_lines_dropped",
            standing=int(standing),
            removed=int(removed),
            ruling="issue 4008",
        )

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case, and a *symlink* under a sidecar's name is
        skipped rather than followed, since ``chmod`` follows links.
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

    # --- internals -----------------------------------------------------------------

    def _transaction(
        self, what: str, *, immediate: bool = True, conn: sqlite3.Connection | None = None
    ) -> AbstractContextManager[sqlite3.Connection]:
        """Run the block inside one transaction, translating backend failures.

        ``IMMEDIATE`` takes the write lock up front, so the read each write decides on
        cannot be interleaved by another writer, in this process or another: that is the
        contract's one step, and what keeps a kind's table from being written twice or a
        speaker from holding two standing rows.

        Raises:
            PermissionTableStoreError: If the backend fails at any point.
        """
        return transaction(
            conn or self._conn, what, error=PermissionTableStoreError, immediate=immediate
        )

    async def _run[T](self, fn: Callable[..., T], /, *args: object) -> T:
        """Run one member's SQL under the lock, in a worker thread the lock outlives."""
        async with self._lock:
            return await _run_to_completion(fn, *args)

    def _now(self) -> datetime:
        """One reading of the clock, taken before the write it dates changes anything.

        Raises:
            PermissionTableStoreError: If the reading is not an aware instant (ADR-0026 §4).
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            msg = f"the table store cannot record its clock's reading: {exc}"
            raise PermissionTableStoreError(msg) from exc

    def _mint(self, conn: sqlite3.Connection, taken: set[str]) -> str:
        """A new row's identifier that no row carries, removed ones included.

        Raises:
            PermissionTableStoreError: If the factory kept minting a held identifier, or
                minted something that is not a non-blank encodable identifier.
        """
        for _ in range(_MINT_BUDGET):
            try:
                minted = _text(self._new_id(), name="a minted identifier")
            except ValueError as exc:
                msg = "the table store minted an identifier that is not one"
                raise PermissionTableStoreError(msg) from exc
            held = conn.execute("SELECT 1 FROM rows WHERE id = ?", (minted,)).fetchone()
            if held is None and minted not in taken:
                taken.add(minted)
                return minted
        msg = f"the table store minted a held identifier {_MINT_BUDGET} times running"
        raise PermissionTableStoreError(msg)

    @staticmethod
    def _intact(conn: sqlite3.Connection) -> sqlite3.Connection:
        """``conn``, once every row and audience is of a held kind, and each has an audience.

        Run first in every member that reads by kind, inside its own step: a row or an
        audience whose kind's text is damaged, or whose kind's record is gone, falls outside
        every query by kind, so it would be one hidden, from a table, a history or a
        listing, rather than one refused; and a held kind with no audience has no table.

        Raises:
            PermissionTableStoreError: If such a row or audience is held, or such a kind.
        """
        orphaned = conn.execute(
            "SELECT 1 FROM rows WHERE NOT EXISTS (SELECT 1 FROM kinds "
            "WHERE kinds.capability = rows.capability AND kinds.name = rows.name) LIMIT 1"
        ).fetchone()
        if orphaned is not None:
            msg = "a stored row is corrupt: it is of no kind the store holds"
            raise PermissionTableStoreError(msg)
        stray = conn.execute(
            "SELECT 1 FROM audiences WHERE NOT EXISTS (SELECT 1 FROM kinds "
            "WHERE kinds.capability = audiences.capability AND kinds.name = audiences.name) "
            "LIMIT 1"
        ).fetchone()
        if stray is not None:
            msg = "a stored audience is corrupt: it is of no kind the store holds"
            raise PermissionTableStoreError(msg)
        bare = conn.execute(
            "SELECT 1 FROM kinds WHERE NOT EXISTS (SELECT 1 FROM audiences "
            "WHERE audiences.capability = kinds.capability AND audiences.name = kinds.name) "
            "LIMIT 1"
        ).fetchone()
        if bare is not None:
            msg = "a stored kind is corrupt: it holds no stated audience"
            raise PermissionTableStoreError(msg)
        return conn

    @staticmethod
    def _held(conn: sqlite3.Connection, kind: CallKind) -> bool:
        found = conn.execute(
            "SELECT 1 FROM kinds WHERE capability = ? AND name = ?", (kind.capability, kind.name)
        ).fetchone()
        return found is not None

    @staticmethod
    def _audiences_of(conn: sqlite3.Connection, kind: CallKind) -> tuple[KindAudience, ...]:
        """Every value of a kind's stated audience, in the order made, each validated.

        Raises:
            PermissionTableStoreError: If a stored value is corrupt.
        """
        stored = conn.execute(
            f"SELECT {_AUDIENCE_COLUMNS} FROM audiences WHERE capability = ? AND name = ? "  # noqa: S608 — only constants are interpolated
            "ORDER BY seq",
            (kind.capability, kind.name),
        ).fetchall()
        return tuple(map(_audience_from, stored))

    @classmethod
    def _audience_now(cls, conn: sqlite3.Connection, kind: CallKind) -> Viewers:
        """A held kind's stated audience: the latest value of its history.

        Every value is read and validated, so a corrupt one fails the read rather than
        leave an earlier value standing in for it.

        Raises:
            PermissionTableStoreError: If a stored value is corrupt, or there is none.
        """
        values = cls._audiences_of(conn, kind)
        if not values:
            msg = "a stored kind is corrupt: it holds no stated audience"
            raise PermissionTableStoreError(msg)
        return values[-1].audience

    @classmethod
    def _table_of(cls, conn: sqlite3.Connection, kind: CallKind) -> KindTable:
        """The standing table of a held kind, with its stated audience.

        Every row the kind ever had is read and validated, and the standing ones chosen
        from the rows as validated, never by the file's ``removed_at`` alone: a removal
        the file holds corrupt must fail the read, not hide a row that may be stricter
        than the default it would leave a speaker reading.

        Raises:
            PermissionTableStoreError: If a stored row or audience is corrupt, or the rows
                standing do not make a table.
        """
        stored = conn.execute(
            f"SELECT {_COLUMNS} FROM rows WHERE capability = ? AND name = ? "  # noqa: S608 — only constants are interpolated
            "ORDER BY seq",
            (kind.capability, kind.name),
        ).fetchall()
        rows = tuple(one for one in map(_row_from, stored) if one.standing)
        audience = cls._audience_now(conn, kind)
        try:
            return KindTable(kind=kind, rows=rows, audience=audience)
        except ValidationError as exc:
            msg = "the stored rows of a kind do not make a table"
            raise PermissionTableStoreError(msg) from exc

    def _write(
        self,
        conn: sqlite3.Connection,
        kind: CallKind,
        rows: Sequence[tuple[_Subject, Sureness | None]],
        step: _Step,
    ) -> tuple[Row, ...]:
        """Make ``rows`` on ``kind``, by ``step``'s maker at its instant, inside the step."""
        made = tuple(
            Row(
                id=self._mint(conn, step.taken),
                kind=kind,
                subject=subject,
                threshold=threshold,
                made_by=step.by,
                made_at=step.at,
            )
            for subject, threshold in rows
        )
        for one in made:
            conn.execute(
                "INSERT INTO rows(id, capability, name, subject, threshold, made_by, made_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    one.id,
                    kind.capability,
                    kind.name,
                    _subject_text(one.subject),
                    None if one.threshold is None else one.threshold.value,
                    one.made_by,
                    _instant(one.made_at),
                ),
            )
        return made

    @staticmethod
    def _write_audience(
        conn: sqlite3.Connection, kind: CallKind, audience: Viewers, step: _Step
    ) -> None:
        """Keep ``audience`` as ``kind``'s latest value, by ``step``'s maker at its instant."""
        conn.execute(
            f"INSERT INTO audiences({_AUDIENCE_COLUMNS}) VALUES (?, ?, ?, ?, ?)",  # noqa: S608 — only constants are interpolated
            (
                kind.capability,
                kind.name,
                _audience_text(audience),
                step.by,
                _instant(step.at),
            ),
        )

    def _apply(self, conn: sqlite3.Connection, kind: CallKind, plan: _Plan, by: str) -> RowChange:
        """Write what ``plan`` decided inside the open step, and answer what it did."""
        if plan.refusal is not None:
            return RowChange(kind=RowChangeKind.REFUSED, refusal=plan.refusal)
        if not plan.remove and not plan.make:
            return RowChange(kind=RowChangeKind.UNCHANGED)
        at = self._now()
        removed = tuple(
            one.model_copy(update={"removed_by": by, "removed_at": at}) for one in plan.remove
        )
        for one in removed:
            cursor = conn.execute(
                "UPDATE rows SET removed_by = ?, removed_at = ? "
                "WHERE id = ? AND removed_at IS NULL",
                (by, _instant(at), one.id),
            )
            # The row was read standing in this step, so exactly one is removed; anything
            # else is a file that does not hold what it was read as, and the step is undone
            # rather than answered as a removal that did not happen.
            if cursor.rowcount != 1:
                msg = "a stored row is corrupt: its removal matched no standing row"
                raise PermissionTableStoreError(msg)
        made = self._write(conn, kind, plan.make, _Step(by=by, at=at))
        _log.info("permission_rows_changed", made=len(made), removed=len(removed))
        return RowChange(kind=RowChangeKind.CHANGED, made=made, removed=removed)

    def _speakers_write(
        self,
        conn: sqlite3.Connection,
        kind: CallKind,
        speaker: str | Unknown,
        plan: Callable[[KindTable, str], _Plan],
    ) -> _Plan:
        """The plan of a write naming a speaker, after the refusals every such write has."""
        if not self._held(conn, kind):
            return _Plan(refusal=RowRefusal.KIND_NOT_HELD)
        if isinstance(speaker, Unknown) or _not_a_rows_speaker(speaker):
            return _Plan(refusal=RowRefusal.NOT_A_ROWS_SPEAKER)
        return plan(self._table_of(conn, kind), speaker)

    # --- reads ---------------------------------------------------------------------

    async def tables(self) -> tuple[KindTable, ...]:
        """Every held kind's table, by kind.

        Raises:
            PermissionTableStoreError: If the store cannot be read, or a row is corrupt.
        """
        return await self._run(self._tables_sync)

    def _tables_sync(self) -> tuple[KindTable, ...]:
        with self._transaction("list the tables", immediate=False) as conn:
            self._intact(conn)
            kinds = conn.execute("SELECT capability, name FROM kinds").fetchall()
            held: list[CallKind] = []
            for capability, name in kinds:
                try:
                    held.append(CallKind(capability=capability, name=name))
                except ValidationError as exc:
                    msg = "a stored kind is corrupt"
                    raise PermissionTableStoreError(msg) from exc
            held.sort(key=lambda one: (one.capability, one.name))
            return tuple(self._table_of(conn, one) for one in held)

    async def table(self, kind: CallKind) -> KindTable | None:
        """One kind's table, or ``None`` where it is not held.

        Raises:
            ValueError: If ``kind`` is malformed.
            PermissionTableStoreError: If the store cannot be read, or a row is corrupt.
        """
        held = _kind(kind)
        return await self._run(self._table_sync, held)

    def _table_sync(self, kind: CallKind) -> KindTable | None:
        with self._transaction("read a table", immediate=False) as conn:
            self._intact(conn)
            return self._table_of(conn, kind) if self._held(conn, kind) else None

    async def row(self, row_id: str) -> Row | None:
        """One row by its identifier, standing or removed.

        Raises:
            ValueError: If ``row_id`` is not a non-blank ``str``.
            PermissionTableStoreError: If the store cannot be read, or the row is corrupt.
        """
        held = _text(row_id, name="row_id")
        return await self._run(self._row_sync, held)

    def _row_sync(self, row_id: str) -> Row | None:
        with self._transaction("read a row", immediate=False) as conn:
            stored = conn.execute(
                f"SELECT {_COLUMNS} FROM rows WHERE id = ?",  # noqa: S608 — only constants are interpolated
                (row_id,),
            ).fetchone()
        return None if stored is None else _row_from(stored)

    async def history(self, kind: CallKind) -> tuple[Row, ...]:
        """Every row ever made for one kind, in the order made.

        Raises:
            ValueError: If ``kind`` is malformed.
            PermissionTableStoreError: If the store cannot be read, or a row is corrupt.
        """
        held = _kind(kind)
        return await self._run(self._history_sync, held)

    def _history_sync(self, kind: CallKind) -> tuple[Row, ...]:
        with self._transaction("read a kind's history", immediate=False) as conn:
            self._intact(conn)
            stored = conn.execute(
                f"SELECT {_COLUMNS} FROM rows WHERE capability = ? AND name = ? "  # noqa: S608 — only constants are interpolated
                "ORDER BY seq",
                (kind.capability, kind.name),
            ).fetchall()
        return tuple(_row_from(one) for one in stored)

    async def audience_history(self, kind: CallKind) -> tuple[KindAudience, ...]:
        """Every value one kind's stated audience has held, in the order made.

        Raises:
            ValueError: If ``kind`` is malformed.
            PermissionTableStoreError: If the store cannot be read, or a value is corrupt.
        """
        held = _kind(kind)
        return await self._run(self._audience_history_sync, held)

    def _audience_history_sync(self, kind: CallKind) -> tuple[KindAudience, ...]:
        with self._transaction("read a kind's audience history", immediate=False) as conn:
            self._intact(conn)
            return self._audiences_of(conn, kind)

    # --- writes --------------------------------------------------------------------

    async def write_starting_tables(self, tables: Sequence[StartingTable]) -> tuple[CallKind, ...]:
        """Write the starting rows of each kind never held, made by the hub, in one step.

        Raises:
            ValueError: If ``tables`` is malformed.
            PermissionTableStoreError: If the store cannot be read or written.
        """
        given = _starting(tables)
        return await self._run(self._starting_sync, given)

    def _starting_sync(self, given: tuple[StartingTable, ...]) -> tuple[CallKind, ...]:
        with self._transaction("write the starting tables") as conn:
            self._intact(conn)
            fresh = [one for one in given if not self._held(conn, one.kind)]
            if not fresh:
                return ()
            step = _Step(by=HUB_ENTITY_ID, at=self._now())
            for one in fresh:
                conn.execute(
                    "INSERT INTO kinds(capability, name) VALUES (?, ?)",
                    (one.kind.capability, one.kind.name),
                )
                rows: list[tuple[_Subject, Sureness | None]] = []
                if one.default_threshold is not None:
                    rows.append((ANY_KNOWN_SPEAKER, one.default_threshold))
                if one.unknown_may:
                    rows.append((UNKNOWN, None))
                self._write(conn, one.kind, rows, step)
                self._write_audience(conn, one.kind, one.audience, step)
        _log.info("permission_starting_tables_written", kinds=len(fresh))
        return tuple(one.kind for one in fresh)

    async def add_row(self, kind: CallKind, speaker: str | Unknown, *, by: str) -> RowChange:
        """Make a row naming ``speaker`` on a held kind, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If the store cannot be read or written.
        """
        held, who, maker = _kind(kind), _speaker(speaker), _by(by)
        return await self._run(self._speaker_sync, "add a row", held, who, maker, _plan_add)

    async def set_threshold(
        self, kind: CallKind, speaker: str | Unknown, threshold: Sureness, *, by: str
    ) -> RowChange:
        """Replace the standing row naming ``speaker`` by one at ``threshold``, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If the store cannot be read or written.
        """
        held, who, maker = _kind(kind), _speaker(speaker), _by(by)
        level = _threshold(threshold, name="threshold")

        def plan(table: KindTable, one: str) -> _Plan:
            return _plan_set(table, one, level)

        return await self._run(self._speaker_sync, "set a row's threshold", held, who, maker, plan)

    async def remove_row(self, kind: CallKind, speaker: str | Unknown, *, by: str) -> RowChange:
        """Remove the standing row naming ``speaker``, keeping it, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If the store cannot be read or written.
        """
        held, who, maker = _kind(kind), _speaker(speaker), _by(by)
        return await self._run(self._speaker_sync, "remove a row", held, who, maker, _plan_remove)

    def _speaker_sync(
        self,
        what: str,
        kind: CallKind,
        speaker: str | Unknown,
        by: str,
        plan: Callable[[KindTable, str], _Plan],
    ) -> RowChange:
        with self._transaction(what) as conn:
            self._intact(conn)
            return self._apply(conn, kind, self._speakers_write(conn, kind, speaker, plan), by)

    async def set_default_rows(
        self,
        kind: CallKind,
        default_threshold: Sureness | None,
        *,
        unknown_may: bool,
        by: str,
    ) -> RowChange:
        """Set a kind's default row and whether Unknown may, together, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If the store cannot be read or written.
        """
        held, maker = _kind(kind), _by(by)
        level = (
            None
            if default_threshold is None
            else _threshold(default_threshold, name="default_threshold")
        )
        may: object = unknown_may
        if not isinstance(may, bool):
            msg = f"unknown_may must be a bool, got {describe_untrusted(may)}"
            raise ValueError(msg)
        return await self._run(self._defaults_sync, held, level, may, maker)

    def _defaults_sync(
        self, kind: CallKind, default: Sureness | None, unknown_may: bool, by: str
    ) -> RowChange:
        with self._transaction("set a kind's default rows") as conn:
            self._intact(conn)
            if not self._held(conn, kind):
                plan = _Plan(refusal=RowRefusal.KIND_NOT_HELD)
            else:
                plan = _plan_defaults(self._table_of(conn, kind), default, unknown_may=unknown_may)
            return self._apply(conn, kind, plan, by)

    async def set_audience(self, kind: CallKind, audience: Viewers, *, by: str) -> RowChange:
        """Set a held kind's stated audience, keeping every earlier value, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If the store cannot be read or written.
        """
        held, value, maker = _kind(kind), _viewers(audience), _by(by)
        return await self._run(self._audience_sync, held, value, maker)

    def _audience_sync(self, kind: CallKind, audience: Viewers, by: str) -> RowChange:
        with self._transaction("set a kind's stated audience") as conn:
            self._intact(conn)
            if not self._held(conn, kind):
                return RowChange(kind=RowChangeKind.REFUSED, refusal=RowRefusal.KIND_NOT_HELD)
            if self._audience_now(conn, kind) == audience:
                return RowChange(kind=RowChangeKind.UNCHANGED)
            self._write_audience(conn, kind, audience, _Step(by=by, at=self._now()))
        _log.info("permission_audience_changed")
        return RowChange(kind=RowChangeKind.CHANGED, audience=audience)
