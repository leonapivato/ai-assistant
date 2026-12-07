"""Sight by score, as the conversation store applies it (ADR-0393 §6, §7).

A message is the one kind of record a bound sees by its score (ADR-0393 §6:2, as ADR-0399
§2:1 narrows it; :func:`~ai_assistant.core.types.seen_by_score`), and the conversation
store keeps each message's one score as the JSON text of its row's ``score`` column, its
home and its placement derived from it (ADR-0417 §9:2). What this module gives that store:

- :func:`register_sight_functions`, which puts **the one predicate itself** into the
  store's query as SQL functions over a message's score column, its home read by
  :func:`~ai_assistant.memory._home_columns.score_home` and its reach by
  :func:`stored_reach`, rather than restating the predicate in SQL (ADR-0383 §7:3):
  ``sight_sees(sight, score)``, ``1`` where
  :meth:`~ai_assistant.core.types.Sight.sees` with the row's score sees it, the
  condition a message is held by; ``sight_holds_with(sight, score)``, ``1`` where
  :meth:`~ai_assistant.core.types.Sight.sees_by_its_score` holds, the message a
  conversation is held with (§6:2); and ``home_reads(home_kind, home_id)``, ``1`` where
  a conversation's two home columns read as a home (ADR-0383 §5:3). Each never raises,
  and answers ``0`` on a row or a key it cannot read;
- :func:`sight_key`, the text a statement binds for the sight;
- :func:`stored_reach`, the one reading of a message's score column for sight;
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

from ai_assistant.core.types import Sight, SightScoreCount, derived_reach
from ai_assistant.memory._home_columns import score_home, stored_home, stored_score

if TYPE_CHECKING:
    import sqlite3

    from ai_assistant.core.types import PeopleSet

_log = structlog.get_logger(__name__)

#: The event a read writes where a store only counts what sight by score would add.
SIGHT_SCORE_COUNTED: Final = "sight_score_counted"

#: The key the event carries its message count under: a code the log's redaction does not
#: mask, as ``message`` is among its key parts (``chat_entry`` names a message so in the
#: conversation store's upgrade event too).
COUNTED_MESSAGES: Final = "chat_entries"

#: The SQL functions :func:`register_sight_functions` adds to a connection.
SIGHT_SEES: Final = "sight_sees"
SIGHT_HOLDS_WITH: Final = "sight_holds_with"
HOME_READS: Final = "home_reads"

#: How many distinct sights a connection keeps decoded for its statements.
_SIGHTS_KEPT: Final = 64


def sight_key(sight: Sight) -> str:
    """The text a statement binds for ``sight``: its JSON, which the functions read back."""
    return sight.model_dump_json()


@functools.lru_cache(maxsize=_SIGHTS_KEPT)
def _sight_of(key: str) -> Sight:
    """The sight :func:`sight_key` wrote, decoded once per distinct text."""
    return Sight.model_validate_json(key)


def stored_reach(value: object) -> PeopleSet | None:
    """The reach a message's stored score derives, or ``None`` where no score reads.

    **The one reading for sight**: the score as the record decoder reads it
    (:func:`~ai_assistant.memory._home_columns.stored_score`) and its reach as §9's
    derivation gives it (:func:`~ai_assistant.core.types.derived_reach`, ADR-0417 §9:2).
    A row whose score does not read is seen by no score it does not hold (ADR-0393 §4:2):
    the store's decoder refuses such a row as corrupt wherever it gives one back.
    """
    score = stored_score(value)
    return None if score is None else derived_reach(score)


def _bound_sight(key: object) -> Sight | None:
    """The sight a statement bound, or ``None`` where the key is no sight's."""
    if type(key) is not str:
        return None
    try:
        return _sight_of(key)
    except ValidationError:
        return None


def _sight_sees(key: object, score: object) -> int:
    """``sight_sees``: whether the sight sees the row by its home or its score, ``0`` or ``1``."""
    sight = _bound_sight(key)
    if sight is None:
        return 0
    return int(sight.sees(score_home(score), score=stored_reach(score)))


def _sight_holds_with(key: object, score: object) -> int:
    """``sight_holds_with``: whether every bound sees the row by its score, ``0`` or ``1``."""
    sight = _bound_sight(key)
    reach = stored_reach(score)
    if sight is None or reach is None:
        return 0
    return int(sight.sees_by_its_score(score_home(score), reach))


def _home_reads(kind: object, home_id: object) -> int:
    """``home_reads``: whether two home columns hold a home the store reads, as ``0`` or ``1``."""
    return int(stored_home(kind, home_id) is not None)


def register_sight_functions(conn: sqlite3.Connection) -> None:
    """Add ``sight_sees``, ``sight_holds_with`` and ``home_reads`` to ``conn``, deterministic.

    Raises:
        sqlite3.Error: If the driver refuses a function.
    """
    conn.create_function(SIGHT_SEES, 2, _sight_sees, deterministic=True)
    conn.create_function(SIGHT_HOLDS_WITH, 2, _sight_holds_with, deterministic=True)
    conn.create_function(HOME_READS, 2, _home_reads, deterministic=True)


def _call(function: str, prefix: str) -> str:
    return f"{function}(?, {prefix}score)"


def sees_sql(prefix: str = "") -> str:
    """The call of ``sight_sees`` over a message's score, by ``prefix``; one placeholder."""
    return _call(SIGHT_SEES, prefix)


def holds_with_sql(prefix: str = "") -> str:
    """The call of ``sight_holds_with`` over a row, qualified by ``prefix``; one placeholder."""
    return _call(SIGHT_HOLDS_WITH, prefix)


def home_reads_sql(prefix: str = "") -> str:
    """The call of ``home_reads`` over a row's home columns, qualified by ``prefix``."""
    return f"{HOME_READS}({prefix}home_kind, {prefix}home_id)"


def count_additions(
    sight: Sight, *, store: str, member: str, messages: int, conversations: int
) -> None:
    """Write §7:2's event for one read, where sight by score would have added a record.

    To the hub's log alone, in numbers and codes (§7:3): no record's text and no
    identifier reach it, since :class:`~ai_assistant.core.types.SightScoreCount` carries
    none. Nothing is written where it would have added nothing. The message count goes
    under :data:`COUNTED_MESSAGES` rather than the model's ``messages``, which the log
    would mask.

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
    fields = count.model_dump(mode="json", exclude={"messages"})
    _log.info(SIGHT_SCORE_COUNTED, **fields, **{COUNTED_MESSAGES: count.messages})
