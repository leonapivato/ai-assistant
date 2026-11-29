"""ADR-0394 §3:2's and §4:6's fields, as an earlier upgrade's test reads a record back.

Every memory-store upgrade chains (ADR-0326 §4:5), so a test of an earlier upgrade reads
its records back with this build's model, and a record an earlier step rewrites through
the model is written with them. Each run's ``shown`` and the processing record's
``rerun`` are added unset (ADR-0394 §3:3, §4:6). :func:`without_reading_side` takes them
away from a decoded record, asserting each is unset, so an earlier test holds the rest of
the record to what its own upgrade did, and nothing else is let through.
"""

from __future__ import annotations

import copy
from typing import Any


def without_reading_side_processing(processing: dict[str, Any]) -> dict[str, Any]:
    """A decoded processing record less ``rerun`` and each run's ``shown``, each unset.

    Args:
        processing: A read-back or rewritten processing record, as a dict.

    Returns:
        A new dict without them.
    """
    held = copy.deepcopy(processing)
    assert held.pop("rerun", None) is None, processing
    for name in ("understanding", "rounds", "digests"):
        for run in held.get(name) or ():
            assert run.pop("shown", None) is None, processing
    return held


def without_reading_side(record: dict[str, Any]) -> dict[str, Any]:
    """A decoded record, its processing record (where it has one) less ADR-0394's fields.

    Args:
        record: A read-back or rewritten record, as a dict.

    Returns:
        A new dict.
    """
    held = copy.deepcopy(record)
    processing = held.get("processing_record")
    if isinstance(processing, dict):
        held["processing_record"] = without_reading_side_processing(processing)
    return held
