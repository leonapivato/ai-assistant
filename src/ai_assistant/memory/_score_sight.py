"""Sight by score, as the conversation store applies it (ADR-0393 §6, §7).

A message is the one kind of record a bound sees by its score (ADR-0393 §6:2, as ADR-0399
§2:1 narrows it; :func:`~ai_assistant.core.types.seen_by_score`), and the conversation
store keeps each message's score as the JSON text of its row's ``placement`` column. What
this module gives that store:

- :func:`register_sight_adds`, which puts **the one predicate itself** into the store's
  query as the SQL function ``sight_adds(sight, home_kind, home_id, placement)``: ``1`` where
  only the row's score makes the sight see it
  (:meth:`~ai_assistant.core.types.Sight.adds_by_score`), over the home
  :func:`~ai_assistant.memory._home_columns.stored_home` reads from the two home
  columns and the score :func:`stored_score` reads from the third, and ``0`` on every
  other row. The store's condition for a message is its home's positive match
  (:func:`~ai_assistant.memory._home_columns.seen_sql`) **or** this, which answers as
  :meth:`~ai_assistant.core.types.Sight.sees` with the score does on every row by
  construction, rather than by restating the predicate in SQL (ADR-0383 §7:3);
- :func:`sight_key`, the text a statement binds for the sight;
- :func:`stored_score`, the one reading of the score column for sight;
- :func:`count_additions`, the ``sight_score_counted`` event a read writes where the
  store only counts by score (§7:2, §7:3).

Nothing here decides what a sight sees: that is
:meth:`~ai_assistant.core.types.Sight.withheld`'s alone.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

import structlog
from pydantic import ValidationError

from ai_assistant.core.types import Placement, Sight, SightScoreCount
from ai_assistant.memory._home_columns import stored_home

if TYPE_CHECKING:
    import sqlite3

    from ai_assistant.core.types import PeopleSet

_log = structlog.get_logger(__name__)

#: The event a read writes where a store only counts what sight by score would add.
SIGHT_SCORE_COUNTED: Final = "sight_score_counted"

#: The SQL functions :func:`register_sight_adds` adds to a connection.
SIGHT_ADDS: Final = "sight_adds"
HOME_READS: Final = "home_reads"

#: How many distinct sights a connection keeps decoded for its statements.
_SIGHTS_KEPT: Final = 64


def sight_key(sight: Sight) -> str:
    """The text a statement binds for ``sight``: its JSON, which ``sight_adds`` reads back."""
    return sight.model_dump_json()


@functools.lru_cache(maxsize=_SIGHTS_KEPT)
def _sight_of(key: str) -> Sight:
    """The sight :func:`sight_key` wrote, decoded once per distinct text."""
    return Sight.model_validate_json(key)


def stored_score(value: object) -> PeopleSet | None:
    """The score a row's ``placement`` column holds, its reach, or ``None`` where none reads.

    **The one reading for sight.** A value that is not the JSON text of a score is no
    score, and a row with none is seen by its home alone, never by a score it does not
    hold (ADR-0393 §4:2): the store's decoder refuses such a row as corrupt wherever it
    gives one back.
    """
    if type(value) is not str:
        return None
    try:
        return Placement.model_validate_json(value).reach
    except ValidationError:
        return None


def _sight_adds(key: object, kind: object, home_id: object, placement: object) -> int:
    """``sight_adds``: whether only the row's score makes the sight see it, as ``0`` or ``1``.

    It never raises, so no row can fail a statement through it: a key that is not a
    sight's adds nothing, as no store binds one.
    """
    if type(key) is not str:
        return 0
    try:
        sight = _sight_of(key)
    except ValidationError:
        return 0
    score = stored_score(placement)
    if score is None:
        return 0
    return int(sight.adds_by_score(stored_home(kind, home_id), score))


def _home_reads(kind: object, home_id: object) -> int:
    """``home_reads``: whether two home columns hold a home the store reads, as ``0`` or ``1``."""
    return int(stored_home(kind, home_id) is not None)


def register_sight_adds(conn: sqlite3.Connection) -> None:
    """Add ``sight_adds`` and ``home_reads`` to ``conn``, deterministic, for a statement.

    ``home_reads(home_kind, home_id)`` is
    :func:`~ai_assistant.memory._home_columns.stored_home`'s reading, ``1`` where it reads
    a home: a conversation is held with a message only where its own home reads
    (ADR-0383 §5:3).

    Raises:
        sqlite3.Error: If the driver refuses either function.
    """
    conn.create_function(SIGHT_ADDS, 4, _sight_adds, deterministic=True)
    conn.create_function(HOME_READS, 2, _home_reads, deterministic=True)


def home_reads_sql(prefix: str = "") -> str:
    """The call of ``home_reads`` over a row's home columns, qualified by ``prefix``."""
    return f"{HOME_READS}({prefix}home_kind, {prefix}home_id)"


def adds_sql(prefix: str = "") -> str:
    """The call of ``sight_adds`` over a row's columns, qualified by ``prefix``; one placeholder."""
    return f"{SIGHT_ADDS}(?, {prefix}home_kind, {prefix}home_id, {prefix}placement)"


def count_additions(
    sight: Sight, *, store: str, member: str, messages: int, conversations: int
) -> None:
    """Write §7:2's event for one read, where sight by score would have added a record.

    To the hub's log alone, in numbers and codes (§7:3): no record's text and no
    identifier reach it, since :class:`~ai_assistant.core.types.SightScoreCount` carries
    none. Nothing is written where it would have added nothing.

    Args:
        sight: The sight the store is bound to.
        store: The store's code.
        member: The read member's name.
        messages: How many messages sight by score would have added.
        conversations: How many conversations it would have added.
    """
    if not messages and not conversations:
        return
    count = SightScoreCount(
        store=store,
        member=member,
        messages=messages,
        conversations=conversations,
        reader=sight.reader,
        bounds=sight.codes,
    )
    _log.info(SIGHT_SCORE_COUNTED, **count.model_dump(mode="json"))
