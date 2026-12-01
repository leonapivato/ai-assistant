"""ADR-0401's step: a record from before the authority switch counts as sure (§2, §3).

Each of the memory, story, conversation and person-model stores runs it once, as an
upgrade under ADR-0326 §4, reading only its own file, and advances its label by one
(ADR-0401 §3:1). It reads the **level** of every record the file holds again by §2 and
changes **no say**:

- **What arrived keeps what it arrived with** (§2:2): an episode's inputs and their
  messages, and a user's transcript message, are not touched.
- **An episode is below sure only by its own inputs** (§2:3, §2:4): its trigger and each
  joined input. It takes the lowest of weak, where one is outside by its parties read
  with its relay mark (ADR-0351 §5:1, §5:7), and each level recorded on them, and is sure
  where none is lower. An approval's outcome or a task's occurrence that starts it does
  not lower it. An episode with no processing record is weak only where its provenance's
  source is external. Nothing it was shown, called, digested or recalled lowers it.
- **Every other record is sure** (§2:5): a memory whatever its supports, a note, a summary
  version, a suggestion and its change, and a message the assistant sent; the profile
  takes its fields' as ADR-0400 §2:2 gives them.

**Sure** is a level that lowers nothing (ADR-0395 §2:4). The marks a record carries, such
as ``derived_from_external`` or a note's ``outside``, stay stored as they are; only their
reading as a level ends (ADR-0401 §2's note).

Each store writes one :func:`log_sure` event (§3:2): the store, and by kind of record how
many levels it changed and how many it kept, codes and counts alone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

import structlog
from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.channel_validation import APPROVALS, TASK_SCHEDULER
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    EpisodicMemory,
    LevelField,
    MemorySource,
    Sureness,
    level_field_of,
    parties_are_outside,
)
from ai_assistant.memory._says_upgrade import joined_parties

if TYPE_CHECKING:
    from ai_assistant.core.types import MemoryRecord, RecordedChannelTrigger

_log = structlog.get_logger(__name__)

__all__ = [
    "SURE",
    "SureCounts",
    "episode_level",
    "json_level",
    "log_sure",
    "read_level",
    "record_level",
]

#: The level §2 calls sure: one that lowers nothing (ADR-0395 §2:4).
SURE: Final = LOWERS_NOTHING

#: How a stored level is read, to tell a level from a value no build wrote.
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)

#: The channel types whose input, starting an episode, does not lower it (ADR-0401 §2:4):
#: an approval's outcome and a task's occurrence.
_STARTS_UNLOWERED: Final = frozenset({APPROVALS, TASK_SCHEDULER})


@dataclass(slots=True)
class SureCounts:
    """How many levels of each kind of record the step changed and how many it kept.

    ADR-0401 §3:2's counts. Kinds are codes alone, none a name the log's redaction masks
    (``memory`` and ``message`` are among its key parts).
    """

    changed: dict[str, int] = field(default_factory=dict)
    kept: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, *, before: object, after: object) -> bool:
        """Count one ``kind`` re-read from ``before`` to ``after``.

        Args:
            kind: The record's kind's code.
            before: Its level as stored, in whatever form the store holds it.
            after: Its level as the step reads it, in the same form.

        Returns:
            Whether the level changed.
        """
        changed = before != after
        held = self.changed if changed else self.kept
        held[kind] = held.get(kind, 0) + 1
        return changed


def record_level(record: MemoryRecord) -> LevelField:
    """The level ADR-0401 §2 gives one record of the memory store.

    Args:
        record: An episode or a memory, carried by the chain to this build's shape.

    Returns:
        An episode's by :func:`episode_level`; sure for a memory, whatever its supports
        (§2:5).
    """
    if isinstance(record, EpisodicMemory):
        return episode_level(record)
    return SURE


def episode_level(record: EpisodicMemory) -> LevelField:
    """The level ADR-0401 §2:3 and §2:4 give an episode, by its own inputs alone.

    Args:
        record: The episode.

    Returns:
        The lowest of weak, where one of its own inputs is outside by its parties read
        with its relay mark, and each level recorded on them, an approval's outcome or a
        task's occurrence that starts it passed over; sure where none is lower. With no
        processing record, weak only where its provenance's source is external.
    """
    processing = record.processing_record
    if processing is None:
        return Sureness.WEAK if record.provenance.source is MemorySource.EXTERNAL else SURE
    levels: list[LevelField] = []
    trigger = processing.trigger
    if not _starts_unlowered(trigger):
        understanding = processing.understanding
        relayed = bool(understanding) and understanding[-1].relayed
        if parties_are_outside(trigger.parties, relayed=relayed):
            levels.append(Sureness.WEAK)
        levels.append(trigger.level)
    for one in processing.joined:
        parties = joined_parties(one)
        if parties != () and parties_are_outside(parties, relayed=one.relayed):
            levels.append(Sureness.WEAK)
        levels.append(one.level)
    return level_field_of(levels)


def read_level(stored: object, *, column: bool) -> LevelField | None:
    """A stored level, or ``None`` where it does not read as one.

    The step reads again only a level some build wrote: a value that is not one, which
    every read of its record refuses as corrupt, is left exactly as it is, never read as
    sure (ADR-0326 §4:4).

    Args:
        stored: A column's JSON text where ``column``, else the value under a stored
            record's ``level`` key.
        column: Whether ``stored`` is a column's JSON text.

    Returns:
        The level, or ``None``.
    """
    try:
        if column:
            if not isinstance(stored, str | bytes):
                return None
            return _LEVEL.validate_json(stored)
        return _LEVEL.validate_python(stored)
    except ValidationError:
        return None


def json_level(level: LevelField) -> str:
    """How a level is held inside a stored record's JSON: its value, ``lowers_nothing`` for sure."""
    return str(level.value)


def _starts_unlowered(trigger: RecordedChannelTrigger) -> bool:
    """Whether the trigger is an approval's outcome or a task's occurrence (§2:4)."""
    channel = trigger.channel
    return channel is not None and channel.channel_type in _STARTS_UNLOWERED


def log_sure(counts: SureCounts, *, store: str) -> None:
    """Write ADR-0401 §3:2's one event for a store's step.

    The store, and by kind of record how many levels the step changed and how many it
    kept: counts and codes alone, no text, no identifier and no person's words.

    Args:
        counts: The step's counts.
        store: The store's code: ``memory``, ``stories``, ``conversations`` or
            ``person_model``.
    """
    _log.info(
        "store_sure_upgraded",
        store=store,
        changed=dict(sorted(counts.changed.items())),
        kept=dict(sorted(counts.kept.items())),
    )
