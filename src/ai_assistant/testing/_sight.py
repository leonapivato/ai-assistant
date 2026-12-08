"""The canonical fake's side of a sight (ADR-0383 §7).

Duplicated from ``ai_assistant.memory._sight`` for the reason every shared piece of the
fake is: ``ai_assistant.testing`` may not import a subsystem (golden rule 1). The shared
``MemoryStore`` suite runs the same cases against the fake and both memory stores, so
the copies cannot drift unseen.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ai_assistant.core.types import EpisodicMemory

if TYPE_CHECKING:
    from ai_assistant.core.types import MemoryRecord

#: An activation's episode's id is this prefix and the activation's id (ADR-0283 §2:1).
_EPISODE_PREFIX: Final = "activation:"


def made_by(record: MemoryRecord) -> str | None:
    """The activation the store records as having made ``record`` (ADR-0383 §7:4).

    An activation's episode, by its id; ``None`` for a memory.
    """
    if isinstance(record, EpisodicMemory) and record.id.startswith(_EPISODE_PREFIX):
        return record.id.removeprefix(_EPISODE_PREFIX)
    return None
