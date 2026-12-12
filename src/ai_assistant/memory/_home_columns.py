"""A sight over the memory stores' rows: their homes and their scores (ADR-0383 §7).

The conversation store keeps a conversation's home as two columns of its own row,
``home_kind`` and ``home_id`` (ADR-0383 §2:2); the stores of ADR-0417's format step keep
a record's score as the JSON text of a ``score`` column. This module is what a store bound
to a sight needs of them, shared by the memory stores:

- :func:`stored_home`, **the one reading of the two columns**, which each store's record
  decoder reads a home by and which nothing else may re-spell;
- :func:`stored_score`, **the one reading of a stored score**;
- :func:`seen_by_score_sql`, :func:`held_conversation_sql` and :func:`held_person_sql`,
  the sight expressed in the store's own query, each **the one predicate itself** called
  as an SQL function :func:`register_score_home` adds, with the sight bound as its text
  (:func:`sight_key`), rather than restated in SQL (ADR-0383 §7:3).

**A store that keeps a record's score** (ADR-0417 §9:1, §9:2; the format step's stores)
keeps no home column for it, and from ADR-0420's PI-a a sight sees such a record by its
stamps (ADR-0420 §6:7, ADR-0442 §3:2, §10:1). Such a store registers
:func:`register_score_home` on its connection, deterministic SQL functions over a stored
score's text, and expresses its sight by :func:`seen_by_score_sql`: **the one predicate
itself**, :meth:`~ai_assistant.core.types.Sight.sees` over the score
:func:`stored_score` reads, called from the store's query with the sight bound as its text
(:func:`sight_key`), rather than restated in SQL (ADR-0383 §7:3). A score that does not read
is seen by no sight, as an unreadable home column was (§5:3); the record decoder refuses the
same row as corrupt. The home a score derives (:func:`score_home`) is read here no more for
sight, only by writes that judge a record's home (ADR-0417 §9:7).

**Why the reading is strict.** A home is stored exactly as the store wrote it: the kind's
text and the identifier's text, or ``NULL`` for the shared things' identifier. A row whose
columns hold anything else, a ``NULL`` kind, a value stored as bytes, a kind no build
writes, a blank identifier, was altered outside the store, and its home is one the store
cannot read: the home of no one, withheld from every sight and never read as
the owner's or anyone else's (§5:3). Reading it strictly on both sides, in Python by type
and exact value and in SQL by ``typeof`` and exact comparison, is what makes the
statement and the decoder agree by construction, rather than by re-implementing a lax
coercion in SQL one corner at a time.

Nothing here decides what a sight sees: that is
:meth:`~ai_assistant.core.types.Sight.sees`'s, and for a record with no stamp
:meth:`~ai_assistant.core.types.Sight.holds_conversation`'s and
:meth:`~ai_assistant.core.types.Sight.holds_person`'s, alone.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from ai_assistant.core.types import (
    RecordHome,
    RecordHomeKind,
    Score,
    Sight,
    checked_stamps,
    derived_home,
)

if TYPE_CHECKING:
    import sqlite3

#: The SQL functions :func:`register_score_home` adds: the kind's text, and the
#: identifier's text or ``NULL``, of the home a stored score's text derives.
SCORE_HOME_KIND: Final = "score_home_kind"
SCORE_HOME_ID: Final = "score_home_id"

#: The SQL function :func:`register_score_home` adds: ``1`` where the sight a statement
#: binds (:func:`sight_key`) sees a row by its stored score, ``0`` otherwise.
SCORE_SEEN: Final = "score_seen"

#: The SQL function :func:`register_score_home` adds: ``1`` where a stored score reads
#: (:func:`stored_score`), ``0`` otherwise.
SCORE_READS: Final = "score_reads"

#: The SQL function :func:`register_score_home` adds: ``1`` where the sight a statement
#: binds holds a conversation of the home two columns hold (:func:`held_conversation_sql`).
CONVERSATION_HELD: Final = "conversation_held"

#: The SQL function :func:`register_score_home` adds: ``1`` where the sight a statement
#: binds holds the person a column names (:func:`held_person_sql`).
PERSON_HELD: Final = "person_held"

#: The SQL function :func:`register_score_home` adds: ``1`` where the sight a statement
#: binds sees a record held with its container (:func:`carried_by_score_sql`).
SCORE_CARRIED: Final = "score_carried"

#: How many distinct sights a process keeps decoded for its statements.
_SIGHTS_KEPT: Final = 64


def stored_home(kind: object, home_id: object) -> RecordHome | None:
    """The home two stored columns hold, or ``None`` where they hold none it can read.

    **The one reading** (ADR-0383 §2:2, §5:3): the kind is text naming a
    :class:`~ai_assistant.core.types.RecordHomeKind`, the identifier text, or ``NULL`` for
    the shared things, and the two make a valid home **exactly as stored**, with nothing
    coerced or normalised. Any other pair is a home the store cannot read.

    Args:
        kind: The ``home_kind`` column's value, as the driver gave it.
        home_id: The ``home_id`` column's value, as the driver gave it.

    Returns:
        The home, or ``None`` where the columns hold no home this reading accepts.
    """
    if type(kind) is not str or (home_id is not None and type(home_id) is not str):
        return None
    try:
        home = RecordHome.model_validate({"kind": kind, "id": home_id})
    except ValidationError:
        return None
    if home.kind.value != kind or home.id != home_id:
        return None
    return home


def held_conversation_sql(
    sight: Sight, *, kind_column: str = "home_kind", id_column: str = "home_id"
) -> tuple[str, list[object]]:
    """Whether ``sight`` holds a conversation by itself, over its two home columns.

    The call of :data:`CONVERSATION_HELD` with the sight bound as its text: a row is
    matched exactly where :meth:`~ai_assistant.core.types.Sight.holds_conversation` holds
    the home :func:`stored_home` reads in its columns (ADR-0442 §9:2), so a row with no
    home, or one the store cannot read, matches nothing (ADR-0383 §5:3). A conversation is
    held also through a message of it the sight sees, which the store adds.

    The condition is ``0`` or ``1`` on every row and never ``NULL``.

    Args:
        sight: The sight the store is bound to.
        kind_column: The kind's column, qualified where the statement joins.
        id_column: The identifier's column, qualified alike.

    Returns:
        The SQL condition and its parameters, in order.
    """
    return f"{CONVERSATION_HELD}(?, {kind_column}, {id_column})", [sight_key(sight)]


def held_person_sql(sight: Sight, *, column: str) -> tuple[str, list[object]]:
    """Whether ``sight`` holds the person a row's ``column`` names (ADR-0442 §9:3, §9:4).

    The call of :data:`PERSON_HELD` with the sight bound as its text: a row is matched
    exactly where the column holds, as text, a person whose domain :func:`stored_home`
    reads and :meth:`~ai_assistant.core.types.Sight.holds_person` holds that person.

    The condition is ``0`` or ``1`` on every row and never ``NULL``.

    Args:
        sight: The sight the store is bound to.
        column: The person's column, qualified where the statement joins.

    Returns:
        The SQL condition and its parameters, in order.
    """
    return f"{PERSON_HELD}(?, {column})", [sight_key(sight)]


@functools.lru_cache(maxsize=4096)
def score_home(stored: object) -> RecordHome | None:
    """The home a stored score's text derives, or ``None`` where it derives none.

    The score is read as the record decoder reads it (:func:`stored_score`) and its home
    is :func:`~ai_assistant.core.types.derived_home`'s (ADR-0417 §9's derivation): never
    stored, so never read from a column (§9:2). A value that is not text, a text that is no
    score, and a score no write may store, one naming a person other than the owner among
    them (§10:1), derive none.

    Args:
        stored: The score column's value, as the driver gave it.

    Returns:
        The home, or ``None``.
    """
    score = stored_score(stored)
    if score is None:
        return None
    try:
        return derived_home(score)
    except ValueError:
        return None


def stored_score(stored: object) -> Score | None:
    """The score a stored score column's value holds, or ``None`` where it holds none.

    **The one reading** of a record's stored score (ADR-0417 §9:1, §10:1): text, read as a
    score, and one a write may store (:func:`~ai_assistant.core.types.checked_stamps`), so
    a score altered outside the store is read as none, never as anyone's.

    Args:
        stored: The column's value, as the driver gave it.

    Returns:
        The score, or ``None``.
    """
    if type(stored) is not str:
        return None
    try:
        return checked_stamps(Score.model_validate_json(stored))
    except ValueError:  # a ValidationError among them
        return None


def _score_home_kind(stored: object) -> str | None:
    home = score_home(stored)
    return None if home is None else home.kind.value


def _score_home_id(stored: object) -> str | None:
    home = score_home(stored)
    return None if home is None else home.id


def sight_key(sight: Sight) -> str:
    """The text a statement binds for ``sight``: its JSON, which the functions read back."""
    return sight.model_dump_json()


@functools.lru_cache(maxsize=_SIGHTS_KEPT)
def _sight_of(key: str) -> Sight:
    """The sight :func:`sight_key` wrote, decoded once per distinct text."""
    return Sight.model_validate_json(key)


def bound_sight(key: object) -> Sight | None:
    """The sight a statement bound, or ``None`` where the key is no sight's."""
    if type(key) is not str:
        return None
    try:
        return _sight_of(key)
    except ValueError:  # a ValidationError among them
        return None


@functools.lru_cache(maxsize=8192)
def _read_text(stored: str) -> Score | None:
    """:func:`stored_score` over a stored score's text, read once per distinct text.

    Keyed on the text alone, never on a sight, so what one work's reads parsed serves
    the next work's (a score being frozen, the one read is shared safely).
    """
    return stored_score(stored)


def _score_seen(key: object, stored: object) -> int:
    """``score_seen``: :meth:`~ai_assistant.core.types.Sight.sees` over a stored score."""
    if type(stored) is not str:
        return 0
    sight = bound_sight(key)
    return int(sight is not None and sight.sees(_read_text(stored)))


def _score_reads(stored: object) -> int:
    """``score_reads``: whether a stored score reads, as ``0`` or ``1``."""
    return int(type(stored) is str and _read_text(stored) is not None)


def _conversation_held(key: object, kind: object, home_id: object) -> int:
    """``conversation_held``: whether the sight holds a conversation of the home read."""
    sight = bound_sight(key)
    return int(sight is not None and sight.holds_conversation(stored_home(kind, home_id)))


def _person_held(key: object, person_id: object) -> int:
    """``person_held``: whether the sight holds the person the column names."""
    sight = bound_sight(key)
    if sight is None or stored_home(RecordHomeKind.PERSON.value, person_id) is None:
        return 0
    return int(sight.holds_person(str(person_id)))


def _score_carried(key: object, stored: object, kind: object, home_id: object) -> int:
    """``score_carried``: :meth:`~ai_assistant.core.types.Sight.sees_carried` over a row.

    The record's stored score, and the container's home its two columns or expressions
    give; either that does not read is seen by none.
    """
    if type(stored) is not str:
        return 0
    sight = bound_sight(key)
    return int(
        sight is not None and sight.sees_carried(_read_text(stored), stored_home(kind, home_id))
    )


def register_score_home(conn: sqlite3.Connection) -> None:
    """Add this module's SQL functions to ``conn``, each deterministic.

    :data:`SCORE_HOME_KIND` and :data:`SCORE_HOME_ID`, the home a stored score derives,
    which writes judge a record's home by; :data:`SCORE_SEEN`, the sight's predicate over
    a stored score; :data:`SCORE_READS`, whether a stored score reads; and
    :data:`CONVERSATION_HELD` and :data:`PERSON_HELD`, the sight's holding of a record with
    no stamp (ADR-0442 §9:2, §9:3); and :data:`SCORE_CARRIED`, a record held with its
    container (ADR-0456 §1:3). Each reads nothing but its arguments and never raises.
    """
    conn.create_function(SCORE_HOME_KIND, 1, _score_home_kind, deterministic=True)
    conn.create_function(SCORE_HOME_ID, 1, _score_home_id, deterministic=True)
    conn.create_function(SCORE_SEEN, 2, _score_seen, deterministic=True)
    conn.create_function(SCORE_READS, 1, _score_reads, deterministic=True)
    conn.create_function(CONVERSATION_HELD, 3, _conversation_held, deterministic=True)
    conn.create_function(PERSON_HELD, 2, _person_held, deterministic=True)
    conn.create_function(SCORE_CARRIED, 4, _score_carried, deterministic=True)


def seen_by_score_sql(sight: Sight, *, column: str = "score") -> tuple[str, list[object]]:
    """``sight`` over a row's stored score, by its stamps (ADR-0420 §6:7, ADR-0383 §7:3).

    The call of :data:`SCORE_SEEN` over ``column`` with the sight bound as its text, so a
    row is matched exactly where :meth:`~ai_assistant.core.types.Sight.sees` sees the
    score :func:`stored_score` reads in it, and a row whose score does not read matches
    nothing (§5:3). It reads no activation: a store that records a row as made by one
    adds that term itself (§7:4).

    The condition is ``0`` or ``1`` on every row and never ``NULL``, so its negation
    selects exactly the rows it does not. Only placeholders and the column given are
    written into the text; the sight is bound.

    Args:
        sight: The sight the store is bound to.
        column: The score's column, qualified where the statement joins.

    Returns:
        The SQL condition and its parameters, in order.
    """
    return f"{SCORE_SEEN}(?, {column})", [sight_key(sight)]


def carried_by_score_sql(
    sight: Sight, *, column: str, kind: str, home_id: str
) -> tuple[str, list[object]]:
    """``sight`` over a row held with its container (ADR-0456 §1:3, §2:1; ADR-0383 §7:3).

    The call of :data:`SCORE_CARRIED` over the row's score ``column`` and the container's
    home, given by the SQL expressions ``kind`` and ``home_id``, so a row is matched
    exactly where :meth:`~ai_assistant.core.types.Sight.sees_carried` sees it. With no
    ``domain`` bound in the sight it matches exactly where :func:`seen_by_score_sql` does.
    Never ``NULL``. Only placeholders and the expressions given are written into the text.

    Args:
        sight: The sight the store is bound to.
        column: The record's score column, qualified where the statement joins.
        kind: The SQL expression for the container's home kind.
        home_id: The SQL expression for the container's home id.

    Returns:
        The SQL condition and its parameters, in order.
    """
    return f"{SCORE_CARRIED}(?, {column}, {kind}, {home_id})", [sight_key(sight)]
