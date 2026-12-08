"""The conversation store's own SQL function beside the sight's (ADR-0383 §5:3, §7:3).

A conversation keeps its home as two columns of its own row and carries no stamp
(ADR-0417 §9:7), and from ADR-0420's PI-a a conversation is held through a message of it
the sight sees only where its own home reads (ADR-0442 §9:2, ADR-0383 §5:3). What this
module gives the conversation store:

- :func:`register_sight_functions`, which adds ``home_reads(home_kind, home_id)``, ``1``
  where a conversation's two home columns read as a home, and never raises;
- :func:`home_reads_sql`, its call over a row's home columns.

The sight's own predicate over a message's stored score is
:func:`~ai_assistant.memory._home_columns.seen_by_score_sql`'s, and nothing here decides
what a sight sees.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ai_assistant.memory._home_columns import stored_home

if TYPE_CHECKING:
    import sqlite3

#: The SQL function :func:`register_sight_functions` adds to a connection.
HOME_READS: Final = "home_reads"


def _home_reads(kind: object, home_id: object) -> int:
    """``home_reads``: whether two home columns hold a home the store reads, as ``0`` or ``1``."""
    return int(stored_home(kind, home_id) is not None)


def register_sight_functions(conn: sqlite3.Connection) -> None:
    """Add ``home_reads`` to ``conn``, deterministic.

    Raises:
        sqlite3.Error: If the driver refuses a function.
    """
    conn.create_function(HOME_READS, 2, _home_reads, deterministic=True)


def home_reads_sql(prefix: str = "") -> str:
    """The call of ``home_reads`` over a row's home columns, qualified by ``prefix``."""
    return f"{HOME_READS}({prefix}home_kind, {prefix}home_id)"
