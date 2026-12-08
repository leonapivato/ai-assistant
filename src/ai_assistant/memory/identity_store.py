"""A persistent :class:`~ai_assistant.core.protocols.IdentityStore` on SQLite (ADR-0366 §11).

The hub's identities, persons, entities and groups, and the accounts linked to them (§2,
§3; ADR-0417 §5), with each link's lowerings (§5:5), each group's changes of membership
and each trust mark, on a file of its own in the hub's data directory.

**Why it lives in ``memory/``.** Beside the other stores whose contracts are their own
Protocols, as the person-model store is: the architecture map names no subsystem for
it, and minting one is an ADR's decision. Nothing here imports another store, and it
holds no fact about a person (§2:2): only identities, the accounts tied to them, and who
lowered which link when. Every id and account identifier is held verbatim and compared
as given, since SQLite's text comparison is exact.

**The owner, the hub and the common providers, from the start** (§2:5; ADR-0417 §5:2,
§5:4). The transaction that first creates the file's tables also creates the identity
:data:`~ai_assistant.core.types.OWNER_PERSON_ID`, the hub's entity
:data:`~ai_assistant.core.types.HUB_ENTITY_ID` and the common providers' group
:data:`~ai_assistant.core.types.COMMON_PROVIDERS_GROUP_ID`, with no member, at one
reading of the clock. ``group:anyone`` is never stored (§5:8).
**Every open then follows the owner's configured accounts** in that same step: each
standing ``configured`` link whose account the composition root no longer hands over is
ended, since the setting it was recorded from no longer names it, and each account handed
over that no standing link holds is tied to the owner's identity by the owner's
``configured`` act. So the owner's existing accounts are present as links when the hub
starts, without the owner doing anything (#3642), and a setting changed or cleared ends
the link it named. A link recorded from any other act is left as it is.

**A person with no access** (ADR-0429 §3, §8:1) is a row of the identities table like the
owner's, made by ``create_person`` with a ``command`` link per account and a lowering to
Unknown on each, all in one transaction. Version 3's tables hold each of those records
already, its kind read from its identifier and no column checking a link's kind or act,
so the schema does not change for it.

**The house style** of the stores beside this one: one owned connection, an
:class:`asyncio.Lock` around SQL run in a worker thread that the lock outlives
(ADR-0054), every member that writes one ``BEGIN IMMEDIATE`` transaction — which is how
the contract's one step holds across processes as well as coroutines — and an owner-only
database file, restricted before the first write (ADR-0004 §4).

**What binds a new file under the data directory, and how each is met.**

* *Mode* (ADR-0004 §4): the file and any sidecar beside it are ``0600``.
* *Backup* (ADR-0123): the artifact carries every file in the data directory but the
  exclusions ADR-0123 §3 lists; nothing excludes this one, so it is backed up with the
  rest, and nothing is registered.
* *Purge* (ADR-0126 §1): the unit is the directory, with no per-store list, so deleting
  the owner's data destroys this file with everything else, and nothing is registered.
* *Upgrades* (ADR-0326): the schema is version 3, written as ``PRAGMA user_version``. A
  version-1 or version-2 file, the earlier ones a release wrote, is stepped to version 3
  in the transaction that opens it, before any read or write is admitted, carrying every
  record (:mod:`ai_assistant.memory._identity_upgrade`): version 1 to 2 as ADR-0417 §8:5
  has it, and version 2 to 3, which converts nothing, admitting a link from the owner's
  command (ADR-0420 §8:8). A file first created takes the same steps over the version-1
  tables it has just made, so all have one schema. A file carrying tables under any
  other version is refused before anything is written: a later version is one this code
  does not understand (§5:3), and no release wrote another. Every later schema change
  ships its upgrade from the version it replaces (§4:1). The upgrade check covers it
  (§7:3, ``scripts/upgrade_stores.py``).

Where the file goes, and which accounts are configured, are the composition root's.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import sqlite3
import threading
from collections.abc import Collection
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from uuid import uuid4

import structlog
from pydantic import BaseModel, ValidationError

from ai_assistant.core.channel_validation import most_sureness
from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import IdentityStoreError
from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    Group,
    GroupChange,
    Identity,
    IdentityExport,
    IdentityKind,
    Link,
    LinkAct,
    LinkActHow,
    LinkRefusal,
    LinkWrite,
    LinkWriteKind,
    Lowering,
    Sureness,
    TrustMark,
    Unknown,
    describe_untrusted,
    encodable_text,
    identity_kind,
)
from ai_assistant.memory._identity_upgrade import VERSION_1_SCHEMA, upgrade_to_2, upgrade_to_3
from ai_assistant.memory._transactions import transaction

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from contextlib import AbstractContextManager

__all__ = ["IDENTITY_SCHEMA_VERSION", "SqliteIdentityStore"]

_log = structlog.get_logger(__name__)

_OWNER_ONLY: Final = 0o600

#: The sidecars SQLite may keep beside a database file, each holding the same pages
#: the database does, so ADR-0004 §4 reaches them too (#490).
_SIDECARS: Final = ("-journal", "-wal", "-shm")

#: The schema this code writes (ADR-0326 §5:3). Versions 1 and 2, the earlier versions a
#: release wrote, are stepped to it when the store opens (ADR-0417 §8:5, ADR-0420 §8:8).
IDENTITY_SCHEMA_VERSION: Final = 3

#: The earlier versions this code steps.
_STEPPED_FROM: Final = frozenset({1, 2})

#: How many times a write re-mints an id that a held record already carries before it
#: fails as a store fault.
_MINT_BUDGET: Final = 8

_LINK_COLUMNS: Final = "id, person_id, kind, account, act, made_at, ended_at"
_LOWERING_COLUMNS: Final = "id, link_id, level, made_by, made_at, withdrawn_at"
_IDENTITY_COLUMNS: Final = "id, created_at, created_by"
_CHANGE_COLUMNS: Final = "group_id, members, made_by, made_at"
_MARK_COLUMNS: Final = "person_id, entity_id, made_at, withdrawn_at"

#: The act every configured account is linked by: the owner's own configuration.
_CONFIGURED: Final = LinkAct(how=LinkActHow.CONFIGURED, by=OWNER_PERSON_ID)

#: The kinds of account a person with no access is linked by (ADR-0429 §3:2).
_PERSON_ACCOUNT_KINDS: Final = frozenset({"email", "telegram"})


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes (ADR-0054).

    Duplicated from :mod:`ai_assistant.memory.person_model_store`, whose docstring
    points at the whole argument, rather than shared: subsystems depend on ADR-0060's
    obligation and not on one way of meeting it. In short: a cancelled caller keeps the
    lock until the thread using the connection has returned, every failure the worker
    sees is relayed, and the completion wait is submitted at most once (#697).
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


def _random_id(kind: str) -> str:
    """A fresh record id of ``kind``: the kind, then 128 random bits as lowercase hex."""
    return f"{kind}:{uuid4().hex}"


def _checked(value: object, *, name: str) -> str:
    """A non-blank ``str`` with a UTF-8 encoding, or a ``ValueError`` before any I/O."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-blank str, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return encodable_text(value)
    except ValueError as exc:
        msg = f"{name} must be text with a UTF-8 encoding"
        raise ValueError(msg) from exc


def _validated[M: BaseModel](value: object, kind: type[M], *, name: str) -> M:
    """``value`` as a ``kind`` whose every field passes validation, or a ``ValueError``.

    An instance is not proof of its own validity: ``model_copy(update=…)`` and
    ``model_construct`` skip validation, and a record the store committed from one would
    fail to read back. So the instance's contents are validated again before any I/O.
    """
    if not isinstance(value, kind):
        msg = f"{name} must be a {kind.__name__}, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return kind.model_validate(value.model_dump())
    except ValidationError as exc:
        msg = f"{name} is not a valid {kind.__name__}"
        raise ValueError(msg) from exc


def _lowered_to(value: object) -> Sureness | Unknown:
    """``weak`` or Unknown, what a link is lowered to, or a ``ValueError`` before any I/O.

    ADR-0417 §5:5: never ``none`` nor another level.
    """
    if value is Sureness.WEAK or value is UNKNOWN:
        return value
    msg = f"level must be Sureness.WEAK or UNKNOWN (ADR-0417 §5:5), got {describe_untrusted(value)}"
    raise ValueError(msg)


def _identifier(value: object, *, name: str, kinds: Collection[IdentityKind]) -> str:
    """A non-blank identifier of one of ``kinds``, or a ``ValueError`` before any I/O.

    ADR-0417 §3:1: every person, entity and group is named ``<kind>:<name>``.
    """
    checked = _checked(value, name=name)
    try:
        kind = identity_kind(checked)
    except ValueError as exc:
        msg = f"{name} must be an identifier <kind>:<name> (ADR-0417 §3:1)"
        raise ValueError(msg) from exc
    if kind not in kinds:
        allowed = " or ".join(sorted(one.value for one in kinds))
        msg = f"{name} must be a {allowed}'s identifier, not a {kind.value}'s"
        raise ValueError(msg)
    return checked


def _person(value: object, *, name: str) -> str:
    """A person's identifier, whose act a write records, or a ``ValueError``."""
    return _identifier(value, name=name, kinds=(IdentityKind.PERSON,))


def _speaker(value: object, *, name: str) -> str:
    """A person's or an entity's identifier, which a link ties to, or a ``ValueError``."""
    return _identifier(value, name=name, kinds=(IdentityKind.PERSON, IdentityKind.ENTITY))


def _stored_group(value: object) -> str:
    """A group's identifier the store may hold, never ``group:anyone`` (ADR-0417 §5:8)."""
    group_id = _identifier(value, name="group_id", kinds=(IdentityKind.GROUP,))
    if group_id == ANYONE_GROUP_ID:
        msg = "group_id must not be group:anyone, which is not stored (ADR-0417 §5:8)"
        raise ValueError(msg)
    return group_id


def _trusted_entity(value: object) -> str:
    """An entity's identifier a trust mark may name, never the hub's (ADR-0417 §5:7)."""
    entity_id = _identifier(value, name="entity_id", kinds=(IdentityKind.ENTITY,))
    if entity_id == HUB_ENTITY_ID:
        msg = "entity_id must not be the hub's, which every requester trusts (ADR-0417 §5:7)"
        raise ValueError(msg)
    return entity_id


def _members(value: object) -> tuple[str, ...]:
    """A group's members, each once in code-point order, or a ``ValueError`` before any I/O.

    ADR-0417 §5:3: persons and entities, never a group.
    """
    if isinstance(value, str | bytes) or not isinstance(value, Collection):
        msg = f"members must be a collection of identifiers, got {describe_untrusted(value)}"
        raise ValueError(msg)
    named = {_speaker(one, name="members") for one in value}
    return tuple(sorted(named))


def _person_accounts(value: object) -> tuple[Account, ...]:
    """``create_person``'s accounts, each once in the order first named (ADR-0429 §3:2).

    Raises:
        ValueError: Before any I/O, if ``value`` is a ``str``, no collection or empty, or
            an account in it is no valid ``Account`` or of a kind but ``email`` and
            ``telegram``.
    """
    if isinstance(value, str | bytes) or not isinstance(value, Collection):
        msg = f"accounts must be a collection of accounts, got {describe_untrusted(value)}"
        raise ValueError(msg)
    # Each once, in the order first named: a dict, so a long collection is read in one pass.
    held: dict[Account, None] = {}
    for one in value:
        account = _validated(one, Account, name="an account")
        if account.kind not in _PERSON_ACCOUNT_KINDS:
            msg = (
                "a person with no access is linked by an email address or a Telegram "
                f"account (ADR-0429 §3:2), not by a {describe_untrusted(account.kind)} one"
            )
            raise ValueError(msg)
        held.setdefault(account, None)
    if not held:
        msg = "accounts must name one account at least (ADR-0429 §3:2)"
        raise ValueError(msg)
    return tuple(held)


def _refused(refusal: LinkRefusal) -> LinkWrite:
    return LinkWrite(kind=LinkWriteKind.REFUSED, refusal=refusal)


def _instant(value: datetime) -> str:
    """An instant as the file holds it: ISO 8601 text, in UTC."""
    return value.astimezone(UTC).isoformat()


def _corrupt(what: str) -> IdentityStoreError:
    """The store fault a row that does not make its record is."""
    return IdentityStoreError(f"a stored {what} row is corrupt")


def _lowering_from(row: Sequence[Any]) -> Lowering:
    try:
        return Lowering.model_validate(
            {
                "id": row[0],
                "level": row[2],
                "by": row[3],
                "made_at": row[4],
                "withdrawn_at": row[5],
            }
        )
    except ValidationError as exc:
        raise _corrupt("lowering") from exc


def _link_from(row: Sequence[Any], lowerings: Sequence[Sequence[Any]]) -> Link:
    """A link from its row and its lowerings' rows, in the order made."""
    made = tuple(_lowering_from(one) for one in lowerings if one[1] == row[0])
    try:
        return Link(
            id=row[0],
            person_id=row[1],
            account=Account(kind=row[2], identifier=row[3]),
            act=LinkAct.model_validate_json(row[4]),
            made_at=row[5],
            lowerings=made,
            ended_at=row[6],
        )
    except (ValidationError, TypeError) as exc:
        raise _corrupt("link") from exc


def _identity_from(row: Sequence[Any], links: Sequence[Link]) -> Identity:
    """An identity from its row and every link the caller read, its own picked out."""
    try:
        return Identity.model_validate(
            {
                "id": row[0],
                "kind": identity_kind(row[0]),
                "created_at": row[1],
                "created_by": row[2],
                "links": [one for one in links if one.person_id == row[0]],
            }
        )
    except (ValueError, TypeError) as exc:  # a ValidationError is a ValueError
        raise _corrupt("identity") from exc


def _change_from(row: Sequence[Any]) -> GroupChange:
    try:
        return GroupChange.model_validate(
            {"members": json.loads(row[1]), "by": row[2], "made_at": row[3]}
        )
    except (ValueError, TypeError) as exc:  # a JSONDecodeError is a ValueError too
        raise _corrupt("group change") from exc


def _group_from(group_id: str, changes: Sequence[Sequence[Any]]) -> Group:
    """A group from its id and its changes' rows, in the order made."""
    made = tuple(_change_from(one) for one in changes if one[0] == group_id)
    try:
        return Group(id=group_id, members=made[-1].members if made else (), changes=made)
    except ValidationError as exc:
        raise _corrupt("group") from exc


def _mark_from(row: Sequence[Any]) -> TrustMark:
    try:
        return TrustMark.model_validate(
            {"person": row[0], "entity": row[1], "made_at": row[2], "withdrawn_at": row[3]}
        )
    except ValidationError as exc:
        raise _corrupt("trust mark") from exc


class SqliteIdentityStore:
    """The hub's identities and links, on SQLite (ADR-0366 §2, §3, §5:5)."""

    def __init__(
        self,
        *,
        path: Path | str,
        configured: Sequence[Account] | None = None,
        now: Callable[[], datetime] = _utcnow,
        new_id: Callable[[str], str] = _random_id,
    ) -> None:
        """Open the store at ``path``: create it and the owner if new, and link the configured.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
            configured: The accounts the owner's configuration names, followed in the
                step that opens the store: each standing ``configured`` link whose account
                it does not name is ended, and each account it names that no standing
                link holds is linked to the owner's identity by a ``configured`` act of
                the owner's, in the order given. ``None``, for an opening that is not the
                hub's start, such as a tool reading the file, follows nothing and leaves
                every link as it is; only the composition root hands the configuration.
            now: The clock every instant the store records is read from.
            new_id: Mints a record's id from its kind (``link``, ``lowering``,
                ``entity`` or ``person``). An id a held record already carries is minted
                again; an entity's is refused as a store fault unless it is
                ``entity:<name>``, and a person's unless it is ``person:<name>``.

        Raises:
            ValueError: If an entry of ``configured`` is not a valid ``Account``.
            IdentityStoreError: If the database cannot be opened or prepared, it carries
                tables under another schema version, or the clock's reading is not an
                aware instant.
        """
        self._configured = (
            None
            if configured is None
            else tuple(_validated(one, Account, name="a configured account") for one in configured)
        )
        # ADR-0026 §2: every reading aware and converted to UTC, checked where it is read.
        self._clock = checked_clock(now, owner="SqliteIdentityStore")
        self._new_id = new_id
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    # --- opening -------------------------------------------------------------------

    def _setup(self) -> sqlite3.Connection:
        """Open the connection; create the schema and the owner if new; link the configured.

        Raises:
            IdentityStoreError: If the database cannot be opened or prepared, or it
                carries tables under another schema version.
        """
        try:
            # Autocommit, so every transaction is an explicit BEGIN this module
            # controls: the driver's implicit ones are deferred, which would open a
            # read-decide-write member to interleaving.
            conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # ``ValueError`` for a path carrying a NUL, which the driver raises
            # rather than a ``sqlite3.Error`` (#1933).
            msg = f"failed to open the identity store at {self._path!r}: {exc}"
            raise IdentityStoreError(msg) from exc
        try:
            try:
                # Restricted before the first write: SQLite copies the file's mode onto
                # every journal it creates (ADR-0004 §4).
                self._restrict_permissions()
            except OSError as exc:
                msg = f"failed to open the identity store at {self._path!r}: {exc}"
                raise IdentityStoreError(msg) from exc
            # Outside the file's own translation: an exception the injected clock raises
            # itself propagates unwrapped (ADR-0026 §2), after the step rolls back.
            with self._transaction("prepare the identity store", conn=conn) as held:
                self._prepare(held)
                self._follow_configured(held)
        except BaseException:
            conn.close()  # never leak the connection when opening fails
            raise
        return conn

    def _prepare(self, conn: sqlite3.Connection) -> None:
        """Check the file's version; create the tables and the first identities if new.

        A version-1 file is stepped to version 2 and a version-2 file to version 3 here,
        in the opening transaction (ADR-0417 §8:5, ADR-0420 §8:8, ADR-0326 §4:1, §4:3).

        Raises:
            IdentityStoreError: If the file carries tables under another version, a
                version-1 file holds no owner's identity, or the clock's reading for the
                first identities' creation is not an aware instant.
        """
        tables = conn.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        # A file is created only where it holds no table and no label. Every other label
        # is refused before anything is written, a table-free file's included, save the
        # earlier labels a release wrote, which are stepped: a newer one is a label this
        # code does not understand (ADR-0326 §5:3), and a file that holds tables under any
        # other version, or a label with no tables, is not one any release wrote.
        if tables[0] or version != 0:
            if not tables[0] or version not in {*_STEPPED_FROM, IDENTITY_SCHEMA_VERSION}:
                msg = (
                    f"the identity store at {self._path!r} has schema version {version}; "
                    f"this build opens versions 1 to {IDENTITY_SCHEMA_VERSION}"
                )
                raise IdentityStoreError(msg)
            if version == 1:
                carried = upgrade_to_2(conn, path=str(self._path))
                _log.info("identity_store_upgraded", to=2, lowerings_to_unknown=carried)
            if version < IDENTITY_SCHEMA_VERSION:
                upgrade_to_3(conn)
                _log.info("identity_store_upgraded", to=3)
            return
        # The version-1 tables, the owner's identity, then the step every version-1 file
        # takes, which adds the hub's entity and the common providers at the owner's
        # instant: one reading of the clock for all three (ADR-0417 §5:2, §5:4).
        for statement in VERSION_1_SCHEMA:
            conn.execute(statement)
        conn.execute(
            "INSERT INTO identities(id, created_at) VALUES (?, ?)",
            (OWNER_PERSON_ID, _instant(self._now())),
        )
        upgrade_to_2(conn, path=str(self._path))
        upgrade_to_3(conn)
        _log.info("identity_store_created")

    def _follow_configured(self, conn: sqlite3.Connection) -> None:
        """End the configured links no longer configured; link the accounts newly so.

        #3642's "already linked", followed at every open: a standing ``configured`` link
        whose account the configuration no longer names is ended, and each configured
        account no standing link holds is tied to the owner's identity. Where the
        owner's identity is not held, as no release leaves a file, nothing is linked: a
        link ties an account to an identity the store holds. With no configuration handed
        over, nothing is followed.
        """
        configured = self._configured
        if configured is None:
            return
        at: datetime | None = None
        standing = conn.execute(
            "SELECT id, kind, account, act FROM links WHERE ended_at IS NULL ORDER BY seq"
        ).fetchall()
        ended: list[str] = []
        for row in standing:
            try:
                act = LinkAct.model_validate_json(row[3])
                account = Account(kind=row[1], identifier=row[2])
            except (ValidationError, TypeError) as exc:
                raise _corrupt("link") from exc
            if act.how is LinkActHow.CONFIGURED and account not in configured:
                ended.append(row[0])
        if ended:
            at = self._now()
            conn.executemany(
                "UPDATE links SET ended_at = ? WHERE id = ?",
                [(_instant(at), one) for one in ended],
            )
        linked = 0
        if self._holds(conn, OWNER_PERSON_ID):
            for account in configured:
                if self._held_link_row(conn, account) is not None:
                    continue
                at = at or self._now()
                self._insert_link(conn, OWNER_PERSON_ID, account, _CONFIGURED, at)
                linked += 1
        if linked or ended:
            # No account is logged: which accounts the owner has is the owner's.
            _log.info("identity_store_followed_configured", linked=linked, ended=len(ended))

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case, and a *symlink* under a sidecar's
        name is skipped rather than followed, since ``chmod`` follows links.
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
        cannot be interleaved by another writer, in this process or another: that is
        the contract's one step.

        Raises:
            IdentityStoreError: If the backend fails at any point.
        """
        return transaction(conn or self._conn, what, error=IdentityStoreError, immediate=immediate)

    async def _run[T](self, fn: Callable[..., T], /, *args: object) -> T:
        """Run one member's SQL under the lock, in a worker thread the lock outlives."""
        async with self._lock:
            return await _run_to_completion(fn, *args)

    def _now(self) -> datetime:
        """One reading of the clock, taken before the write it dates changes anything.

        Raises:
            IdentityStoreError: If the reading is not an aware instant (ADR-0026 §4).
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            msg = f"the identity store cannot record its clock's reading: {exc}"
            raise IdentityStoreError(msg) from exc

    def _mint(self, conn: sqlite3.Connection, kind: str) -> str:
        """A new record's id that no identity, link or lowering carries, ended ones included.

        Raises:
            IdentityStoreError: If the factory kept minting a held id, or minted
                something that is not a non-blank encodable id.
        """
        for _ in range(_MINT_BUDGET):
            try:
                minted = _checked(self._new_id(kind), name="a minted id")
            except ValueError as exc:
                msg = f"the identity store minted an id that is not one: {kind}"
                raise IdentityStoreError(msg) from exc
            held = conn.execute(
                "SELECT 1 FROM links WHERE id = ?1 UNION ALL "
                "SELECT 1 FROM lowerings WHERE id = ?1 UNION ALL "
                "SELECT 1 FROM identities WHERE id = ?1 LIMIT 1",
                (minted,),
            ).fetchone()
            if held is None:
                return minted
        msg = f"the identity store minted a held {kind} id {_MINT_BUDGET} times running"
        raise IdentityStoreError(msg)

    @staticmethod
    def _holds(conn: sqlite3.Connection, person_id: str) -> bool:
        row = conn.execute("SELECT 1 FROM identities WHERE id = ?", (person_id,)).fetchone()
        return row is not None

    @staticmethod
    def _held_link_row(conn: sqlite3.Connection, account: Account) -> Sequence[Any] | None:
        row: Sequence[Any] | None = conn.execute(
            f"SELECT {_LINK_COLUMNS} FROM links "  # noqa: S608 — only constants are interpolated
            "WHERE kind = ? AND account = ? AND ended_at IS NULL",
            (account.kind, account.identifier),
        ).fetchone()
        return row

    def _insert_link(
        self, conn: sqlite3.Connection, person_id: str, account: Account, act: LinkAct, at: datetime
    ) -> str:
        link_id = self._mint(conn, "link")
        conn.execute(
            "INSERT INTO links(id, person_id, kind, account, act, made_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                link_id,
                person_id,
                account.kind,
                account.identifier,
                act.model_dump_json(),
                _instant(at),
            ),
        )
        return link_id

    @staticmethod
    def _lowerings_where(conn: sqlite3.Connection, where: str, value: str) -> list[Any]:
        """Every lowering of the links ``where`` selects, in the order made.

        A subquery rather than one bound parameter per link, so a person's link history,
        ended links included, is read whole however long it grows.
        """
        rows: list[Any] = conn.execute(
            f"SELECT {_LOWERING_COLUMNS} FROM lowerings "  # noqa: S608 — only constants are interpolated
            f"WHERE link_id IN (SELECT id FROM links WHERE {where} = ?) ORDER BY seq",
            (value,),
        ).fetchall()
        return rows

    # --- reads ---------------------------------------------------------------------

    async def identity(self, identity_id: str) -> Identity | None:
        """Read one identity of any kind, with every link and every lowering of each.

        Raises:
            ValueError: If ``identity_id`` is not a non-blank identifier of the scheme.
            IdentityStoreError: If the store cannot be read, or a row is corrupt.
        """
        held = _identifier(
            identity_id,
            name="identity_id",
            kinds=(IdentityKind.PERSON, IdentityKind.ENTITY, IdentityKind.GROUP),
        )
        return await self._run(self._identity_sync, held)

    def _identity_sync(self, identity_id: str) -> Identity | None:
        with self._transaction("read an identity", immediate=False) as conn:
            row = conn.execute(
                f"SELECT {_IDENTITY_COLUMNS} FROM identities WHERE id = ?",  # noqa: S608 — only constants are interpolated
                (identity_id,),
            ).fetchone()
            if row is None:
                return None
            links = conn.execute(
                f"SELECT {_LINK_COLUMNS} FROM links WHERE person_id = ? ORDER BY seq",  # noqa: S608 — only constants are interpolated
                (identity_id,),
            ).fetchall()
            lowerings = self._lowerings_where(conn, "person_id", identity_id)
        return _identity_from(row, [_link_from(one, lowerings) for one in links])

    async def find_link(self, account: Account) -> Link | None:
        """Find the link ``account`` is tied to, where one is.

        Raises:
            ValueError: If ``account`` is not a valid ``Account``.
            IdentityStoreError: If the store cannot be read, or a row is corrupt.
        """
        checked = _validated(account, Account, name="account")
        return await self._run(self._find_link_sync, checked)

    def _find_link_sync(self, account: Account) -> Link | None:
        with self._transaction("find a link", immediate=False) as conn:
            row = self._held_link_row(conn, account)
            if row is None:
                return None
            # A link whose identity is not held is no record any write made: never an
            # identification (§4:1), and the export refuses it as corrupt too.
            if not self._holds(conn, row[1]):
                raise _corrupt("link")
            lowerings = self._lowerings_where(conn, "id", row[0])
        return _link_from(row, lowerings)

    async def group(self, group_id: str) -> Group | None:
        """Read one group's present members and every change of them (ADR-0417 §5:3).

        Raises:
            ValueError: If ``group_id`` is not a group's identifier.
            IdentityStoreError: If the store cannot be read, or a row is corrupt.
        """
        held = _identifier(group_id, name="group_id", kinds=(IdentityKind.GROUP,))
        return await self._run(self._group_sync, held)

    def _group_sync(self, group_id: str) -> Group | None:
        with self._transaction("read a group", immediate=False) as conn:
            if not self._holds(conn, group_id):
                return None
            changes = conn.execute(
                f"SELECT {_CHANGE_COLUMNS} FROM group_changes WHERE group_id = ? ORDER BY seq",  # noqa: S608 — only constants are interpolated
                (group_id,),
            ).fetchall()
            group = _group_from(group_id, changes)
            # A member no identity row holds is no record any write made (a change names
            # only held identities), so it is never read as a member.
            named = {member for change in group.changes for member in change.members}
            if not all(self._holds(conn, one) for one in named):
                raise _corrupt("group change")
        return group

    async def trusted_by(self, person_id: str) -> tuple[str, ...]:
        """The entities ``person_id`` has marked trusted and not withdrawn (ADR-0417 §5:6).

        Raises:
            ValueError: If ``person_id`` is not a person's identifier.
            IdentityStoreError: If the store cannot be read, or a row is corrupt.
        """
        person = _person(person_id, name="person_id")
        return await self._run(self._trusted_by_sync, person)

    def _trusted_by_sync(self, person_id: str) -> tuple[str, ...]:
        with self._transaction("read a person's trust marks", immediate=False) as conn:
            rows = conn.execute(
                f"SELECT {_MARK_COLUMNS} FROM trust_marks "  # noqa: S608 — only constants are interpolated
                "WHERE person_id = ? AND withdrawn_at IS NULL ORDER BY seq",
                (person_id,),
            ).fetchall()
            marks = tuple(_mark_from(one) for one in rows)
            # A mark whose person or entity no identity row holds is no record any write
            # made, so it is never read as trust, as the export refuses it too.
            if marks and not all(
                self._holds(conn, one) for one in (person_id, *(mark.entity for mark in marks))
            ):
                raise _corrupt("trust mark")
        return tuple(one.entity for one in marks)

    async def export(self) -> IdentityExport:
        """Return every record the store holds, from one consistent reading.

        Raises:
            IdentityStoreError: If the store cannot be read, or a row is corrupt.
        """
        return await self._run(self._export_sync)

    def _export_sync(self) -> IdentityExport:
        with self._transaction("export the identities", immediate=False) as conn:
            identities = conn.execute(
                f"SELECT {_IDENTITY_COLUMNS} FROM identities ORDER BY seq"  # noqa: S608 — only constants are interpolated
            ).fetchall()
            links = conn.execute(f"SELECT {_LINK_COLUMNS} FROM links ORDER BY seq").fetchall()  # noqa: S608 — only constants are interpolated
            lowerings = conn.execute(
                f"SELECT {_LOWERING_COLUMNS} FROM lowerings ORDER BY seq"  # noqa: S608 — only constants are interpolated
            ).fetchall()
            changes = conn.execute(
                f"SELECT {_CHANGE_COLUMNS} FROM group_changes ORDER BY seq"  # noqa: S608 — only constants are interpolated
            ).fetchall()
            marks = conn.execute(
                f"SELECT {_MARK_COLUMNS} FROM trust_marks ORDER BY seq"  # noqa: S608 — only constants are interpolated
            ).fetchall()
        held = [_link_from(one, lowerings) for one in links]
        # A link, a lowering, a change or a mark whose holder is not held is no record any
        # write made, and an export that left it out would not carry every record the file
        # holds.
        known = {row[0] for row in identities}
        if any(one.person_id not in known for one in held):
            raise _corrupt("link")
        linked = {one.id for one in held}
        if any(row[1] not in linked for row in lowerings):
            raise _corrupt("lowering")
        exported = tuple(_identity_from(row, held) for row in identities)
        groups = [one.id for one in exported if one.kind is IdentityKind.GROUP]
        if any(row[0] not in groups for row in changes):
            raise _corrupt("group change")
        read_groups = tuple(_group_from(one, changes) for one in groups)
        named = {member for group in read_groups for one in group.changes for member in one.members}
        if not named <= known:
            raise _corrupt("group change")
        if any(row[0] not in known or row[1] not in known for row in marks):
            raise _corrupt("trust mark")
        try:
            return IdentityExport(
                identities=exported,
                groups=read_groups,
                trust_marks=tuple(_mark_from(one) for one in marks),
            )
        except ValidationError as exc:
            raise _corrupt("identity") from exc

    # --- writes --------------------------------------------------------------------

    async def link(self, identity_id: str, account: Account, *, act: LinkAct) -> LinkWrite:
        """Tie ``account`` to a person's or an entity's identity by ``act``, in one step.

        Raises:
            ValueError: If an argument is malformed.
            IdentityStoreError: If the store cannot be read or written.
        """
        held = _speaker(identity_id, name="identity_id")
        checked = _validated(account, Account, name="account")
        made = _validated(act, LinkAct, name="act")
        _person(made.by, name="act.by")
        return await self._run(self._link_sync, held, checked, made)

    def _link_sync(self, identity_id: str, account: Account, act: LinkAct) -> LinkWrite:
        with self._transaction("make a link") as conn:
            if not self._holds(conn, identity_id) or not self._holds(conn, act.by):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            row = self._held_link_row(conn, account)
            if row is not None:
                if row[1] != identity_id:
                    return _refused(LinkRefusal.ALREADY_LINKED)
                return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=row[0])
            at = self._now()
            link_id = self._insert_link(conn, identity_id, account, act, at)
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=link_id)

    async def lower(self, link_id: str, level: Sureness | Unknown, *, by: str) -> LinkWrite:
        """Lower a link to ``weak`` or Unknown, by the owner or its person, in one step.

        Raises:
            ValueError: If an argument is malformed.
            IdentityStoreError: If the store cannot be read or written.
        """
        held = _checked(link_id, name="link_id")
        lowered = _lowered_to(level)
        maker = _person(by, name="by")
        return await self._run(self._lower_sync, held, lowered, maker)

    def _lower_sync(self, link_id: str, level: Sureness | Unknown, by: str) -> LinkWrite:
        with self._transaction("lower a link") as conn:
            row = conn.execute(
                "SELECT person_id, kind FROM links WHERE id = ? AND ended_at IS NULL", (link_id,)
            ).fetchone()
            if row is None:
                return _refused(LinkRefusal.UNKNOWN_RECORD)
            if not self._holds(conn, by):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            if by not in {OWNER_PERSON_ID, row[0]}:
                return _refused(LinkRefusal.NOT_ALLOWED)
            same = conn.execute(
                "SELECT id FROM lowerings WHERE link_id = ? AND made_by = ? AND level = ? "
                "AND withdrawn_at IS NULL ORDER BY seq LIMIT 1",
                (link_id, by, level.value),
            ).fetchone()
            if same is not None:
                return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=same[0])
            # Unknown is below every level but none, at which a person is Unknown already
            # (ADR-0417 §2:3), so it lowers a link of a kind declaring none no further.
            below = Sureness.NONE if isinstance(level, Unknown) else level
            if below >= most_sureness(row[1]):
                return _refused(LinkRefusal.NOT_A_LOWERING)
            at = self._now()
            lowering_id = self._mint(conn, "lowering")
            conn.execute(
                "INSERT INTO lowerings(id, link_id, level, made_by, made_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (lowering_id, link_id, level.value, by, _instant(at)),
            )
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=lowering_id)

    async def end_link(self, link_id: str) -> LinkWrite:
        """End a link whose act no longer stands, keeping it, in one step.

        Raises:
            ValueError: If ``link_id`` is not a non-blank ``str``.
            IdentityStoreError: If the store cannot be read or written.
        """
        held = _checked(link_id, name="link_id")
        return await self._run(self._end_sync, held)

    def _end_sync(self, link_id: str) -> LinkWrite:
        with self._transaction("end a link") as conn:
            row = conn.execute("SELECT ended_at FROM links WHERE id = ?", (link_id,)).fetchone()
            if row is None:
                return _refused(LinkRefusal.UNKNOWN_RECORD)
            if row[0] is not None:
                return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=link_id)
            conn.execute(
                "UPDATE links SET ended_at = ? WHERE id = ?", (_instant(self._now()), link_id)
            )
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=link_id)

    async def withdraw_lowering(self, lowering_id: str, *, by: str) -> LinkWrite:
        """Withdraw a lowering, by its maker alone, in one step.

        Raises:
            ValueError: If an argument is malformed.
            IdentityStoreError: If the store cannot be read or written.
        """
        held = _checked(lowering_id, name="lowering_id")
        maker = _person(by, name="by")
        return await self._run(self._withdraw_sync, held, maker)

    def _withdraw_sync(self, lowering_id: str, by: str) -> LinkWrite:
        with self._transaction("withdraw a lowering") as conn:
            row = conn.execute(
                "SELECT made_by, withdrawn_at FROM lowerings WHERE id = ?", (lowering_id,)
            ).fetchone()
            if row is None:
                return _refused(LinkRefusal.UNKNOWN_RECORD)
            if not self._holds(conn, by):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            if row[0] != by:
                return _refused(LinkRefusal.NOT_ALLOWED)
            if row[1] is not None:
                return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=lowering_id)
            conn.execute(
                "UPDATE lowerings SET withdrawn_at = ? WHERE id = ?",
                (_instant(self._now()), lowering_id),
            )
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=lowering_id)

    async def create_entity(self, *, by: str) -> LinkWrite:
        """Mint an entity's identity, by ``by``'s act, in one step (ADR-0417 §5:1).

        Raises:
            ValueError: If ``by`` is not a person's identifier.
            IdentityStoreError: If the store cannot be read or written, or mints an id
                that is not an entity's.
        """
        maker = _person(by, name="by")
        return await self._run(self._create_entity_sync, maker)

    def _create_entity_sync(self, by: str) -> LinkWrite:
        with self._transaction("create an entity") as conn:
            if not self._holds(conn, by):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            entity_id = self._mint(conn, "entity")
            try:
                minted_kind = identity_kind(entity_id)
            except ValueError:
                minted_kind = None
            if minted_kind is not IdentityKind.ENTITY:
                msg = "the identity store minted an entity's id that is not one"
                raise IdentityStoreError(msg)
            conn.execute(
                "INSERT INTO identities(id, created_at, created_by) VALUES (?, ?, ?)",
                (entity_id, _instant(self._now()), by),
            )
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=entity_id)

    async def create_person(self, accounts: Collection[Account], *, by: str) -> LinkWrite:
        """Make a person with no access, their accounts linked and lowered, in one step.

        ADR-0429 §3:1 to §3:3: the identity, a ``command`` link per account and a lowering
        to Unknown on each, at one reading of the clock, in the one ``IMMEDIATE``
        transaction, so no reading finds such a link standing unlowered (§4:1). The
        lowering is inserted here rather than through :meth:`lower`, which refuses one on a
        kind that declares no most (§4's note).

        Raises:
            ValueError: If an argument is malformed.
            IdentityStoreError: If the store cannot be read or written, or mints an id
                that is not a person's.
        """
        held = _person_accounts(accounts)
        maker = _person(by, name="by")
        return await self._run(self._create_person_sync, held, maker)

    def _create_person_sync(self, accounts: tuple[Account, ...], by: str) -> LinkWrite:
        with self._transaction("create a person") as conn:
            if not self._holds(conn, by):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            if any(self._held_link_row(conn, one) is not None for one in accounts):
                return _refused(LinkRefusal.ALREADY_LINKED)
            person_id = self._mint(conn, "person")
            try:
                minted_kind = identity_kind(person_id)
            except ValueError:
                minted_kind = None
            if minted_kind is not IdentityKind.PERSON:
                msg = "the identity store minted a person's id that is not one"
                raise IdentityStoreError(msg)
            at = self._now()
            conn.execute(
                "INSERT INTO identities(id, created_at, created_by) VALUES (?, ?, ?)",
                (person_id, _instant(at), by),
            )
            act = LinkAct(how=LinkActHow.COMMAND, by=by)
            for account in accounts:
                link_id = self._insert_link(conn, person_id, account, act, at)
                lowering_id = self._mint(conn, "lowering")
                conn.execute(
                    "INSERT INTO lowerings(id, link_id, level, made_by, made_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (lowering_id, link_id, UNKNOWN.value, by, _instant(at)),
                )
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=person_id)

    async def set_group_members(
        self, group_id: str, members: Collection[str], *, by: str
    ) -> LinkWrite:
        """Set a group's members, recording who changed them and when (ADR-0417 §5:3).

        Raises:
            ValueError: If an argument is malformed.
            IdentityStoreError: If the store cannot be read or written.
        """
        group = _stored_group(group_id)
        named = _members(members)
        maker = _person(by, name="by")
        return await self._run(self._set_members_sync, group, named, maker)

    def _set_members_sync(self, group_id: str, members: tuple[str, ...], by: str) -> LinkWrite:
        with self._transaction("change a group's members") as conn:
            if not self._holds(conn, group_id):
                return _refused(LinkRefusal.UNKNOWN_RECORD)
            if not all(self._holds(conn, one) for one in (by, *members)):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            last = conn.execute(
                f"SELECT {_CHANGE_COLUMNS} FROM group_changes "  # noqa: S608 — only constants are interpolated
                "WHERE group_id = ? ORDER BY seq DESC LIMIT 1",
                (group_id,),
            ).fetchone()
            present = () if last is None else _change_from(last).members
            if present == members:
                return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=group_id)
            conn.execute(
                "INSERT INTO group_changes(group_id, members, made_by, made_at) "
                "VALUES (?, ?, ?, ?)",
                (group_id, json.dumps(list(members)), by, _instant(self._now())),
            )
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=group_id)

    async def mark_trusted(self, entity_id: str, *, by: str) -> LinkWrite:
        """Record ``by``'s trust mark on an entity, in one step (ADR-0417 §5:6).

        Raises:
            ValueError: If an argument is malformed.
            IdentityStoreError: If the store cannot be read or written.
        """
        entity = _trusted_entity(entity_id)
        person = _person(by, name="by")
        return await self._run(self._mark_sync, entity, person)

    def _mark_sync(self, entity_id: str, by: str) -> LinkWrite:
        with self._transaction("mark an entity trusted") as conn:
            if not self._holds(conn, by) or not self._holds(conn, entity_id):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            standing = conn.execute(
                "SELECT 1 FROM trust_marks WHERE person_id = ? AND entity_id = ? "
                "AND withdrawn_at IS NULL",
                (by, entity_id),
            ).fetchone()
            if standing is not None:
                return LinkWrite(kind=LinkWriteKind.UNCHANGED)
            conn.execute(
                "INSERT INTO trust_marks(person_id, entity_id, made_at) VALUES (?, ?, ?)",
                (by, entity_id, _instant(self._now())),
            )
        return LinkWrite(kind=LinkWriteKind.WRITTEN)

    async def withdraw_trust(self, entity_id: str, *, by: str) -> LinkWrite:
        """Withdraw ``by``'s standing trust mark on an entity, in one step (ADR-0417 §5:6).

        Raises:
            ValueError: If an argument is malformed.
            IdentityStoreError: If the store cannot be read or written.
        """
        entity = _trusted_entity(entity_id)
        person = _person(by, name="by")
        return await self._run(self._withdraw_trust_sync, entity, person)

    def _withdraw_trust_sync(self, entity_id: str, by: str) -> LinkWrite:
        with self._transaction("withdraw a trust mark") as conn:
            if not self._holds(conn, by):
                return _refused(LinkRefusal.UNKNOWN_PERSON)
            marks = conn.execute(
                "SELECT seq, withdrawn_at FROM trust_marks WHERE person_id = ? AND entity_id = ?",
                (by, entity_id),
            ).fetchall()
            if not marks:
                return _refused(LinkRefusal.UNKNOWN_RECORD)
            standing = [row[0] for row in marks if row[1] is None]
            if not standing:
                return LinkWrite(kind=LinkWriteKind.UNCHANGED)
            at = _instant(self._now())
            conn.executemany(
                "UPDATE trust_marks SET withdrawn_at = ? WHERE seq = ?",
                [(at, one) for one in standing],
            )
        return LinkWrite(kind=LinkWriteKind.WRITTEN)
