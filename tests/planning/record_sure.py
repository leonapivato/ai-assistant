"""What the plan store's step past label 24 does to a stored record's blob (ADR-0401 §2:5).

The step reads again the level of every task, request and observation record, and of each
memory an observation record's findings hold as framed, as sure: the level that lowers
nothing (ADR-0395 §2:4), stored as ``lowers_nothing``, in its place. It changes no say, no
mark and nothing else, and an effect record, which carries no level, not at all. A legacy
test written before that step, which held a record's level to be the one an earlier step
gave, holds it instead to be sure: :func:`unsure` takes the step back out of a blob the
head left, checking it wrote exactly that, and :func:`sure` puts it into a blob the file
held.

The rule is stated here from the ADR, not read from the store's upgrade, so a test using
it checks the upgrade rather than restating it.
"""

from __future__ import annotations

import json
from typing import Any, Final

#: How sure is stored: the level that lowers nothing.
SURE: Final = "lowers_nothing"


def _levelled(record: dict[str, Any]) -> list[dict[str, Any]]:
    """The blob itself and each framed memory's, where each carries a level."""
    memories = [
        one["memory"] for finding in record.get("findings", []) for one in finding.get("framed", [])
    ]
    return [blob for blob in (record, *memories) if "level" in blob]


def sure(record: dict[str, Any]) -> dict[str, Any]:
    """A blob a file at label 24 held, as the step past 24 leaves it (a copy)."""
    held = _copy(record)
    for blob in _levelled(held):
        blob["level"] = SURE
    return held


def unsure(record: dict[str, Any]) -> dict[str, Any]:
    """A blob the head left, with every level taken out (a copy).

    The step past 24 writes sure over whatever level it found, so what it found cannot be
    read back from the blob it leaves: the level is taken out, and a test compares the
    rest.

    Raises:
        AssertionError: If its level, or a framed memory's, is not sure, which is what the
            step writes on every record.
    """
    held = _copy(record)
    for blob in _levelled(held):
        assert blob.pop("level") == SURE, record
    return held


def levelless(record: dict[str, Any]) -> dict[str, Any]:
    """A blob with every level taken out, whatever it is (a copy)."""
    held = _copy(record)
    for blob in _levelled(held):
        del blob["level"]
    return held


def _copy(record: dict[str, Any]) -> dict[str, Any]:
    """A deep copy of a decoded blob, which is JSON."""
    copied: dict[str, Any] = json.loads(json.dumps(record))
    return copied
