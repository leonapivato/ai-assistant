"""The memory store's side of a sight (ADR-0383 §7, §11).

What both memory stores share about a bound store: which activation the store records
as having made a record (§7:4), and the persistent store's expression of a sight in its
own query, over its ``score`` column's stamps (§7:3; ADR-0420 §6:7). What a sight sees is
:meth:`~ai_assistant.core.types.Sight.sees`'s alone; nothing here decides it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ai_assistant.core.types import EpisodicMemory, MemoryKind
from ai_assistant.memory._home_columns import SCORE_READS, seen_by_score_sql

if TYPE_CHECKING:
    from ai_assistant.core.types import MemoryRecord, Sight

#: An activation's episode's id is this prefix and the activation's id (ADR-0283 §2:1).
_EPISODE_PREFIX: Final = "activation:"


def episode_of(activation: str) -> str:
    """The id of ``activation``'s episode, ``activation:<activation_id>`` (ADR-0283 §2:1)."""
    return f"{_EPISODE_PREFIX}{activation}"


def made_by(record: MemoryRecord) -> str | None:
    """The activation this store records as having made ``record`` (ADR-0383 §7:4).

    An activation's episode, by its id; ``None`` for a memory, which the store records
    as made by no activation, whatever its supports name.
    """
    if isinstance(record, EpisodicMemory) and record.id.startswith(_EPISODE_PREFIX):
        return record.id.removeprefix(_EPISODE_PREFIX)
    return None


def made_by_id(kind: str, record_id: str) -> str | None:
    """:func:`made_by` from a stored row's kind and id, before the record is decoded."""
    if kind == MemoryKind.EPISODIC.value and record_id.startswith(_EPISODE_PREFIX):
        return record_id.removeprefix(_EPISODE_PREFIX)
    return None


def seen_sql(sight: Sight) -> tuple[str, list[object]]:
    """The persistent store's expression of ``sight`` over a ``records`` row (§7:3).

    A row is seen where the sight sees it by its stored score's stamps
    (:meth:`~ai_assistant.core.types.Sight.sees`, ADR-0420 §6:7), or where it is the
    episode of the sight's activation (§7:4) and its score reads. A row whose score does
    not read is seen by no sight, its own activation's included (§5:3).

    The predicate is called from the statement by the functions
    :func:`~ai_assistant.memory._home_columns.register_score_home` adds to the connection,
    over the row's ``score`` column, which the statement that writes the row writes from
    the record the row holds; nothing else writes it. So on every row the store wrote, the
    condition answers as :meth:`~ai_assistant.core.types.Sight.sees` does over the
    decoded record.

    The condition is ``0`` or ``1`` on every row and never ``NULL``, so its negation
    selects exactly the rows it does not, which the write refusals read (§7:5). Only
    placeholders are written into the text; every value is bound.

    Returns:
        The SQL condition and its parameters, in order.
    """
    seen, params = seen_by_score_sql(sight, column="score")
    if sight.activation is None:
        return seen, params
    activation = f"(kind = ? AND id = ? AND {SCORE_READS}(score))"
    return (
        f"coalesce(({seen}) OR {activation}, 0)",
        [*params, MemoryKind.EPISODIC.value, episode_of(sight.activation)],
    )
