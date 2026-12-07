"""What the upgrade check reads of a record stored before ADR-0328 (ADR-0328 §16).

The store's upgrade of such a record into a memory left the tree with the memory
store's older steps (ADR-0428 §3); the upgrade check's carries still read a stored
record's kind and §16:3's wording by these, so they stay.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

#: The kinds §16 upgrades. An episode is unchanged (§16's table, §16:7).
LEGACY_KINDS: Final = frozenset({"semantic", "preference", "procedural"})

#: The legacy support's note, in words (§4:1).
LEGACY_NOTE: Final = "carried over whole from the record stored before ADR-0328"


def legacy_wording(record: Mapping[str, Any]) -> str:
    """A memory's wording from a stored record (ADR-0328 §16:3).

    The record's ``content``, followed, for a preference record carrying a ``context``,
    by `` (context: `` + its context + ``)``, and, for a procedural record carrying
    steps, by `` Steps: `` + its steps in order, each preceded by its number, a full
    stop and a space, joined by ``; ``. A preference's ``strength`` is a number, which
    no wording carries; it stays on the legacy support alone.

    Args:
        record: The record as it was stored.

    Returns:
        The wording.
    """
    wording = str(record["content"])
    context = record.get("context")
    if record.get("kind") == "preference" and context:
        wording += f" (context: {context})"
    steps = record.get("steps") or ()
    if record.get("kind") == "procedural" and steps:
        numbered = "; ".join(f"{number}. {step}" for number, step in enumerate(steps, 1))
        wording += f" Steps: {numbered}"
    return wording
