"""A persistent :class:`~ai_assistant.core.protocols.PlaceSettingsStore` on SQLite.

ADR-0393 §3:1: each place's settings, one record per place, keyed by its place string and
holding its starting viewers and, where one is set, its audience (ADR-0417 §6), on a file
of its own.

**It stores; it does not decide.** Nothing here derives a place's declared audience (§3:2),
its carrier or its starting viewers where it has no record, writes a lapse (§3:5), says
which places the hub has, or judges whether viewers cover a place's audience with its
carrier once groups are resolved (ADR-0420 §8:4). It holds the rules a writer owes: it
refuses viewers naming a person other than the owner (ADR-0417 §10:2) and a place string
that is not one, before anything is read, and an audience outside the starting viewers as
the record judges it (ADR-0414 §7:2): by identifier where neither names a group. Each
write sets one value and nothing else (:meth:`SqlitePlaceSettingsStore.set_starting_viewers`,
:meth:`SqlitePlaceSettingsStore.set_audience`); nothing here removes a record.

**The house style** of the stores beside this one: one owned connection, an
:class:`asyncio.Lock` around SQL run in a worker thread that the lock outlives (ADR-0054),
every member that writes one ``BEGIN IMMEDIATE`` transaction — which is how the contract's
one step holds across processes as well as coroutines, and how a fault leaves the record
as it stood (§3:5) — and an owner-only database file, restricted before the first write
(ADR-0004 §4). Every place string is held verbatim and compared as given, since SQLite's
text comparison is exact; the level is held as its model's JSON, the kind and the ids
alike, so naming a group or another person later changes no stored shape (ADR-0383 §2:2).

**What binds a new file under the data directory, and how each is met.**

* *Mode* (ADR-0004 §4): the file and any sidecar beside it are ``0600``.
* *Backup* (ADR-0123) and *purge* (ADR-0126 §1): the unit is the directory, with no
  per-store list, so nothing is registered.
* *Upgrades* (ADR-0326): the schema is version 1, the store's first label (ADR-0393
  §8:2), written as ``PRAGMA user_version`` when the table is created. A file carrying
  tables under any other version is refused before anything is written: a later version
  is one this code does not understand (§5:3), and no release wrote an earlier one. Every
  later schema change ships its upgrade from the version it replaces (§4:1).

Where the file goes is the composition root's, and so is adding the store to the upgrade
check (ADR-0326 §7:3) once a hub keeps it.
"""

from __future__ import annotations

import asyncio
import contextlib
import sqlite3
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import structlog
from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    PeopleSet,
    PlaceSettings,
    PlaceString,
    Viewers,
    converted_viewers,
    describe_untrusted,
    people_set_may_be_written,
    stamp_may_be_stored,
)
from ai_assistant.permissions._transactions import transaction

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from contextlib import AbstractContextManager

__all__ = ["PLACE_SETTINGS_SCHEMA_VERSION", "SqlitePlaceSettingsStore"]

_log = structlog.get_logger(__name__)

_OWNER_ONLY: Final = 0o600

#: The sidecars SQLite may keep beside a database file, each holding the same pages the
#: database does, so ADR-0004 §4 reaches them too (#490).
_SIDECARS: Final = ("-journal", "-wal", "-shm")

#: The store's first label (ADR-0393 §8:2): each place's start level, a people set. This
#: build upgrades it in place as it opens, converting every record (ADR-0417 §8:4).
START_LEVEL_SCHEMA_VERSION: Final = 1

#: The schema this code writes and the only one it opens unchanged (ADR-0326 §5:3):
#: each place's starting viewers and its audience, unset where none is (ADR-0417 §6,
#: §8:2).
PLACE_SETTINGS_SCHEMA_VERSION: Final = 2

_SCHEMA: Final = (
    # One row per place; the place string is the key, so a place has at most one record
    # (ADR-0393 §3:1); its starting viewers' and its audience's JSON beside it, the
    # audience NULL where none is set (ADR-0417 §6).
    "CREATE TABLE settings(place TEXT PRIMARY KEY NOT NULL, "
    "starting_viewers TEXT NOT NULL, audience TEXT)",
)

_UPSERT: Final = (
    "INSERT INTO settings(place, starting_viewers, audience) VALUES (?, ?, ?) "
    "ON CONFLICT(place) DO UPDATE SET starting_viewers = excluded.starting_viewers, "
    "audience = excluded.audience"
)

_COLUMNS: Final = "place, starting_viewers, audience"

_PLACE: Final = TypeAdapter[str](PlaceString)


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


def _place(value: object) -> str:
    """``value`` as a place string, or a ``ValueError`` before any I/O (ADR-0393 §3:1).

    Only a ``str`` itself is taken, never a subclass, so what is stored and compared is
    exactly the text the caller named.
    """
    if type(value) is not str:
        msg = f"place must be a place string, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return _PLACE.validate_python(value)
    except ValidationError as exc:
        msg = f"place is not a place string: {describe_untrusted(value)}"
        raise ValueError(msg) from exc


def _viewers(value: object) -> Viewers:
    """``value`` as starting viewers a write may store, or a ``ValueError`` (ADR-0417 §10:1).

    Judged by :func:`~ai_assistant.core.types.stamp_may_be_stored` from their stored
    fields alone, so viewers built round validation are refused rather than read.
    """
    if not isinstance(value, Viewers) or not stamp_may_be_stored(value):
        msg = (
            "a place's starting viewers name no person but the owner "
            f"(ADR-0417 §10:2), got {describe_untrusted(value)}"
        )
        raise ValueError(msg)
    return value


def _settings_from(row: Sequence[Any]) -> PlaceSettings:
    """A place's settings from its row.

    Raises:
        PlaceSettingsStoreError: If the row does not make a place's settings.
    """
    msg = "a stored place settings row is corrupt"
    place, starting, audience = row
    if type(place) is not str or type(starting) is not str:
        raise PlaceSettingsStoreError(msg)
    if audience is not None and type(audience) is not str:
        raise PlaceSettingsStoreError(msg)
    try:
        settings = PlaceSettings(
            place=place,
            starting_viewers=Viewers.model_validate_json(starting),
            audience=None if audience is None else Viewers.model_validate_json(audience),
        )
    except (ValidationError, ValueError) as exc:
        raise PlaceSettingsStoreError(msg) from exc
    held = (settings.starting_viewers, settings.audience)
    if not all(one is None or stamp_may_be_stored(one) for one in held):
        raise PlaceSettingsStoreError(msg)
    return settings


def _upgrade_start_levels(conn: sqlite3.Connection) -> None:
    """Convert every place's start level to starting viewers (ADR-0417 §8:4).

    Run in the opening transaction. A people set becomes viewers, anyone as anyone and
    named people as named persons (:func:`~ai_assistant.core.types.converted_viewers`),
    and the audience is left unset. Every record is carried (ADR-0326 §4:4); a start
    level the earlier build could not have written is a damaged file, refused whole with
    nothing changed (§5:1).

    Raises:
        PlaceSettingsStoreError: If a stored start level does not convert.
    """
    rows = conn.execute("SELECT place, start_level FROM settings").fetchall()
    converted: list[tuple[str, str]] = []
    for place, start_level in rows:
        try:
            if type(start_level) is not str:
                raise ValueError(start_level)
            people = PeopleSet.model_validate_json(start_level)
            if not people_set_may_be_written(people):
                raise ValueError(start_level)
            viewers = converted_viewers(people)
        except (ValidationError, ValueError) as exc:
            msg = "a stored start level is corrupt and cannot be converted (ADR-0417 §8:4)"
            raise PlaceSettingsStoreError(msg) from exc
        converted.append((viewers.model_dump_json(), place))
    conn.execute("ALTER TABLE settings RENAME COLUMN start_level TO starting_viewers")
    conn.execute("ALTER TABLE settings ADD COLUMN audience TEXT")
    conn.executemany("UPDATE settings SET starting_viewers = ? WHERE place = ?", converted)


class SqlitePlaceSettingsStore:
    """Each place's settings, on SQLite (ADR-0393 §3:1)."""

    def __init__(self, *, path: Path | str) -> None:
        """Open the store at ``path``, creating it where new.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.

        Raises:
            PlaceSettingsStoreError: If the database cannot be opened or prepared, or it
                carries tables under another schema version.
        """
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    # --- opening -------------------------------------------------------------------

    def _setup(self) -> sqlite3.Connection:
        """Open the connection, and create the schema where new.

        Raises:
            PlaceSettingsStoreError: If the database cannot be opened or prepared, or it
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
            msg = f"failed to open the place settings store at {self._path!r}: {exc}"
            raise PlaceSettingsStoreError(msg) from exc
        try:
            try:
                # Restricted before the first write: SQLite copies the file's mode onto
                # every journal it creates (ADR-0004 §4).
                self._restrict_permissions()
            except OSError as exc:
                msg = f"failed to open the place settings store at {self._path!r}: {exc}"
                raise PlaceSettingsStoreError(msg) from exc
            with self._transaction("prepare the place settings store", conn=conn) as held:
                self._prepare(held)
        except BaseException:
            conn.close()  # never leak the connection when opening fails
            raise
        return conn

    def _prepare(self, conn: sqlite3.Connection) -> None:
        """Check the file's version, and create the table where the file is new.

        Raises:
            PlaceSettingsStoreError: If the file carries tables under another version.
        """
        tables = conn.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        # A file is created only where it holds no table and no label. Every other label
        # is refused before anything is written, a table-free file's included: a newer
        # one is a label this code does not understand (ADR-0326 §5:3), and a file that
        # holds tables under any other version, or a label with no tables, is not one
        # any release wrote.
        if tables[0] or version != 0:
            known = {START_LEVEL_SCHEMA_VERSION, PLACE_SETTINGS_SCHEMA_VERSION}
            if not tables[0] or version not in known:
                msg = (
                    f"the place settings store at {self._path!r} has schema version "
                    f"{version}; this build opens version {PLACE_SETTINGS_SCHEMA_VERSION} "
                    f"and upgrades version {START_LEVEL_SCHEMA_VERSION}"
                )
                raise PlaceSettingsStoreError(msg)
            if version == START_LEVEL_SCHEMA_VERSION:
                _upgrade_start_levels(conn)
                conn.execute(f"PRAGMA user_version = {PLACE_SETTINGS_SCHEMA_VERSION}")
                _log.info("place_settings_store_upgraded")
            return
        for statement in _SCHEMA:
            conn.execute(statement)
        conn.execute(f"PRAGMA user_version = {PLACE_SETTINGS_SCHEMA_VERSION}")
        _log.info("place_settings_store_created")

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

        ``IMMEDIATE`` takes the write lock up front, so a write cannot be interleaved by
        another writer, in this process or another, and a failure anywhere in it rolls
        the whole step back: that is the contract's one step, and what keeps a fault from
        changing a place's settings (ADR-0393 §3:5).

        Raises:
            PlaceSettingsStoreError: If the backend fails at any point.
        """
        return transaction(
            conn or self._conn, what, error=PlaceSettingsStoreError, immediate=immediate
        )

    async def _run[T](self, fn: Callable[..., T], /, *args: object) -> T:
        """Run one member's SQL under the lock, in a worker thread the lock outlives."""
        async with self._lock:
            return await _run_to_completion(fn, *args)

    # --- reads ---------------------------------------------------------------------

    async def settings(self, place: str) -> PlaceSettings | None:
        """Read the settings of the place ``place`` names, or ``None`` where it has none.

        Raises:
            ValueError: If ``place`` is not a place string.
            PlaceSettingsStoreError: If the store cannot be read, or the row is corrupt.
        """
        held = _place(place)
        return await self._run(self._settings_sync, held)

    def _settings_sync(self, place: str) -> PlaceSettings | None:
        with self._transaction("read a place's settings", immediate=False) as conn:
            row: Sequence[Any] | None = conn.execute(
                f"SELECT {_COLUMNS} FROM settings WHERE place = ?",  # noqa: S608 — a fixed column list
                (place,),
            ).fetchone()
        return None if row is None else _settings_from(row)

    async def export(self) -> tuple[PlaceSettings, ...]:
        """Every place's settings, each once, ordered by place string.

        Raises:
            PlaceSettingsStoreError: If the store cannot be read, or a row is corrupt.
        """
        return await self._run(self._export_sync)

    def _export_sync(self) -> tuple[PlaceSettings, ...]:
        with self._transaction("export the place settings", immediate=False) as conn:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM settings ORDER BY place COLLATE BINARY"  # noqa: S608 — a fixed column list
            ).fetchall()
        return tuple(_settings_from(row) for row in rows)

    # --- writes --------------------------------------------------------------------

    async def set_starting_viewers(self, place: str, viewers: Viewers) -> PlaceSettings:
        """Set the starting viewers of ``place``, and nothing else, in one step.

        Raises:
            ValueError: If ``place`` is not a place string, or ``viewers`` are not ones a
                write may store (ADR-0417 §10:1), or would leave the standing audience
                outside them (ADR-0414 §7:2); nothing is written.
            PlaceSettingsStoreError: If the store cannot be read or written, or the
                record that stands is corrupt; the place's settings are then as they
                stood (§3:5).
        """
        held = _place(place)
        starting = _viewers(viewers)
        settings = await self._run(self._set_starting_sync, held, starting)
        _log.info("place_starting_viewers_set")
        return settings

    def _set_starting_sync(self, place: str, starting: Viewers) -> PlaceSettings:
        with self._transaction("set a place's starting viewers") as conn:
            # A standing row that is not a place's settings is a fault, and no fault
            # changes a place's settings (ADR-0393 §3:5): it is raised, never overwritten.
            # Its audience stands as it was (ADR-0414 §7:2).
            standing = self._standing(conn, place)
            audience = None if standing is None else standing.audience
            return self._write(conn, place, starting, audience)

    async def set_audience(
        self, place: str, audience: Viewers, *, starting_viewers: Viewers
    ) -> PlaceSettings:
        """Set the audience of ``place``, and nothing else, in one step (ADR-0420 §8:1).

        Where the place has no record, the one written holds ``starting_viewers``.

        Raises:
            ValueError: If ``place`` is not a place string, either viewers are not ones a
                write may store (ADR-0417 §10:1), or the audience would fall outside the
                starting viewers the record holds (ADR-0414 §7:2); nothing is written.
            PlaceSettingsStoreError: If the store cannot be read or written, or the
                record that stands is corrupt; the place's settings are then as they
                stood (§3:5).
        """
        held = _place(place)
        set_to = _viewers(audience)
        unset_starting = _viewers(starting_viewers)
        settings = await self._run(self._set_audience_sync, held, set_to, unset_starting)
        _log.info("place_audience_set")
        return settings

    def _set_audience_sync(
        self, place: str, audience: Viewers, unset_starting: Viewers
    ) -> PlaceSettings:
        with self._transaction("set a place's audience") as conn:
            standing = self._standing(conn, place)
            starting = unset_starting if standing is None else standing.starting_viewers
            return self._write(conn, place, starting, audience)

    @staticmethod
    def _standing(conn: sqlite3.Connection, place: str) -> PlaceSettings | None:
        """The place's standing record, or ``None``; a corrupt one is raised (§3:5)."""
        row: Sequence[Any] | None = conn.execute(
            f"SELECT {_COLUMNS} FROM settings WHERE place = ?",  # noqa: S608 — a fixed column list
            (place,),
        ).fetchone()
        return None if row is None else _settings_from(row)

    @staticmethod
    def _write(
        conn: sqlite3.Connection, place: str, starting: Viewers, audience: Viewers | None
    ) -> PlaceSettings:
        """Write the place's record, refusing an audience outside its starting viewers.

        Raises:
            ValueError: If the audience falls outside the starting viewers (ADR-0414 §7:2);
                nothing is written.
        """
        try:
            settings = PlaceSettings(place=place, starting_viewers=starting, audience=audience)
        except ValidationError as exc:
            msg = "a place's audience is inside its starting viewers (ADR-0414 §7:2)"
            raise ValueError(msg) from exc
        conn.execute(
            _UPSERT,
            (
                settings.place,
                settings.starting_viewers.model_dump_json(),
                None if audience is None else audience.model_dump_json(),
            ),
        )
        return settings
