"""The identity store's upgrades: version 1 to 2 (ADR-0417 §5, §8:5), and 2 to 3 (ADR-0420 §8:8).

ADR-0417 §8:5 makes the identity store's change its own schema change, outside the
format step, "whose upgrade converts every record, a lowering to none becoming a
lowering to Unknown". Every record a version-1 file holds is carried whole (ADR-0326
§4:4), and nothing is dropped:

* **Each identity** is kept as it is, its id, its instant and its links; it gains no
  maker, ``created_by`` being ``NULL`` for one the store holds by no one's act, as
  every version-1 identity is (the owner's, ADR-0366 §2:5).
* **Each link** is kept byte for byte.
* **Each lowering** is kept, its id, maker and instants with it; one to ``none`` is
  carried as one to Unknown (``unknown``), which is what ADR-0417 §2:3 reads a person at
  none as, and one to ``weak`` is kept. No release wrote any other level: a lowering was
  refused unless below its kind's declared most, which is ``normal`` or ``none``.
* **The hub's entity and the common providers' group** are added, which a store first
  created holds (§5:2, §5:4), at the owner's identity's instant: the store has held them
  "from when it is first created", and the owner's identity was created with the file.
  The group has no member (§5:4) and so no change of membership.
* **Two tables are added**, empty: each group's changes of membership (§5:3) and the
  trust marks (§5:6).

The step runs inside the transaction that opens the store, before any read or write is
admitted, so it completes or leaves the file as it found it (ADR-0326 §4:3). A store
first created runs the same step over the version-1 tables it has just made, so a file
first created and one upgraded have one schema and hold the same first records.

**Version 3** adds no table, column or row: it admits a link recorded from an act of
``LinkActHow.command``, the owner's command (ADR-0420 §8:8). A version-2 file reads
correctly as it stands, so its step converts nothing and only writes the label
(ADR-0326 §4's note): the label is what keeps a build before it, which cannot read a
``command`` act, from opening a file that may hold one (ADR-0326 §5:3, §5:4).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ai_assistant.core.errors import IdentityStoreError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    Sureness,
)

if TYPE_CHECKING:
    import sqlite3

__all__ = ["VERSION_1_SCHEMA", "upgrade_to_2", "upgrade_to_3"]

#: The tables version 1 wrote: the schema a store first created starts from, before
#: :func:`upgrade_to_2` steps it, exactly as an upgraded file does.
VERSION_1_SCHEMA: Final = (
    # One row per identity, in the order created. `seq` orders; `id` is the identity's.
    "CREATE TABLE identities(seq INTEGER PRIMARY KEY AUTOINCREMENT, "
    "id TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL)",
    # One row per link, kept when ended. A standing link ties an account, its kind and
    # identifier together, to one identity at most, which the partial unique index
    # holds; an ended one ties nothing. `act` is the `LinkAct` as JSON.
    "CREATE TABLE links(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, "
    "person_id TEXT NOT NULL, kind TEXT NOT NULL, account TEXT NOT NULL, "
    "act TEXT NOT NULL, made_at TEXT NOT NULL, ended_at TEXT)",
    "CREATE UNIQUE INDEX links_standing ON links(kind, account) WHERE ended_at IS NULL",
    "CREATE INDEX links_by_person ON links(person_id)",
    # One row per lowering, kept when withdrawn (ADR-0366 §5:5).
    "CREATE TABLE lowerings(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, "
    "link_id TEXT NOT NULL, level TEXT NOT NULL, made_by TEXT NOT NULL, "
    "made_at TEXT NOT NULL, withdrawn_at TEXT)",
    "CREATE INDEX lowerings_by_link ON lowerings(link_id)",
)

#: What version 2 adds to version 1's tables (ADR-0417 §5).
_VERSION_2_ADDS: Final = (
    # Who made the act that created an identity; NULL for one the store holds by no
    # one's act: the owner's, the hub's and the common providers' (§5's note).
    "ALTER TABLE identities ADD COLUMN created_by TEXT",
    # One row per change of a group's membership, in the order made: the members it set,
    # as a JSON array of identifiers, who made it and when (§5:3).
    "CREATE TABLE group_changes(seq INTEGER PRIMARY KEY AUTOINCREMENT, "
    "group_id TEXT NOT NULL, members TEXT NOT NULL, made_by TEXT NOT NULL, "
    "made_at TEXT NOT NULL)",
    "CREATE INDEX group_changes_by_group ON group_changes(group_id)",
    # One row per trust mark, kept when withdrawn: a person's that they trust an entity
    # (§5:6). A person has one standing mark on an entity at most, which the partial
    # unique index holds.
    "CREATE TABLE trust_marks(seq INTEGER PRIMARY KEY AUTOINCREMENT, "
    "person_id TEXT NOT NULL, entity_id TEXT NOT NULL, made_at TEXT NOT NULL, "
    "withdrawn_at TEXT)",
    "CREATE UNIQUE INDEX trust_marks_standing ON trust_marks(person_id, entity_id) "
    "WHERE withdrawn_at IS NULL",
    "CREATE INDEX trust_marks_by_person ON trust_marks(person_id)",
)


def upgrade_to_2(conn: sqlite3.Connection, *, path: str) -> int:
    """Step a version-1 file to version 2, in the caller's transaction (ADR-0417 §8:5).

    Args:
        conn: The connection, inside the transaction that opens the store.
        path: The file's path, for the refusal's message.

    Returns:
        How many lowerings to none it carried as lowerings to Unknown.

    Raises:
        IdentityStoreError: If the file holds no owner's identity, which no release
            leaves, so the hub's entity and the common providers would have no instant
            of the store's creation to be held from.
        sqlite3.Error: If a statement fails; the caller's transaction translates it and
            rolls the step back whole.
    """
    owner = conn.execute(
        "SELECT created_at FROM identities WHERE id = ?", (OWNER_PERSON_ID,)
    ).fetchone()
    if owner is None:
        msg = f"the identity store at {path!r} holds no owner's identity, which no release leaves"
        raise IdentityStoreError(msg)
    for statement in _VERSION_2_ADDS:
        conn.execute(statement)
    carried = conn.execute(
        "UPDATE lowerings SET level = ? WHERE level = ?", (UNKNOWN.value, Sureness.NONE.value)
    ).rowcount
    conn.executemany(
        "INSERT INTO identities(id, created_at) VALUES (?, ?)",
        [(HUB_ENTITY_ID, owner[0]), (COMMON_PROVIDERS_GROUP_ID, owner[0])],
    )
    conn.execute("PRAGMA user_version = 2")
    return int(carried)


def upgrade_to_3(conn: sqlite3.Connection) -> None:
    """Step a version-2 file to version 3, in the caller's transaction (ADR-0420 §8:8).

    Every record is kept byte for byte: version 3 differs only in admitting a link
    recorded from a ``command`` act, which no version-2 file holds, so nothing is
    converted (ADR-0326 §4's note) and only the label is written.

    Args:
        conn: The connection, inside the transaction that opens the store.

    Raises:
        sqlite3.Error: If the statement fails; the caller's transaction translates it and
            rolls the step back whole.
    """
    conn.execute("PRAGMA user_version = 3")
