"""ADR-0383 §5:1's and ADR-0393 §4:6's carries, as an earlier upgrade's test reads a file.

Every memory-store upgrade chains (ADR-0326 §4:5), so a test of an earlier upgrade opens
its file with this build and the chain runs on to the home's upgrade, which writes the
owner's domain into every record the file holds, ``"home"`` set last, and to the score's,
which writes the home's people as every record's score and every episode's inputs' label
and floor (ADR-0393 §4:6, §8:1), and moves nothing else. :func:`homed` is a row no earlier
upgrade rewrote as the chain leaves it, :func:`scored` a decoded record as the score's
upgrade leaves it, and :func:`without_home` takes the home away from a decoded record, so
an earlier test holds the rest of the record to what its own upgrade did, and nothing
else is let through.

The score's carry is stated here from ADR-0393 §4:6 itself, never by calling the store's
upgrade, so a test of the upgrade is not a test of the upgrade against itself.
"""

from __future__ import annotations

import copy
import json
from typing import Any, Final

from ai_assistant.core.types import PeopleSet, RecordHome

#: The owner's domain as a stored record carries it (ADR-0383 §5:1).
OWNERS_HOME: Final[dict[str, Any]] = RecordHome.owners().model_dump(mode="json")

#: The home's people of every record these files hold, the owner's domain's and the shared
#: things' alike: the owner, by name (ADR-0393 §2, ADR-0369 §7:1).
HOME_PEOPLE: Final[dict[str, Any]] = PeopleSet.owner().model_dump(mode="json")


def scored(stored: dict[str, Any]) -> dict[str, Any]:
    """A decoded record as ADR-0393 §4:6's upgrade leaves it.

    Its score is its home's people: with the setter and instant it had where its stored
    reach was ``owner``, set by derivation with no instant otherwise. An episode's trigger
    and each joined input take the home's people as their one label, and its processing
    record as its floor, with its mark unset. A record already carrying a people set is
    left as it is.

    Args:
        stored: The record as an earlier build stored it, as a dict.

    Returns:
        A new dict.
    """
    held = copy.deepcopy(stored)
    placement = held.get("placement")
    if isinstance(placement, dict) and isinstance(placement.get("reach"), dict):
        return held
    if isinstance(placement, dict) and placement.get("reach") == "owner":
        held["placement"] = {**placement, "reach": HOME_PEOPLE}
    else:
        held["placement"] = {"reach": HOME_PEOPLE, "set_by": "derived", "set_at": None}
    processing = held.get("processing_record")
    if isinstance(processing, dict):
        processing["trigger"]["labels"] = [HOME_PEOPLE]
        for joined in processing.get("joined") or ():
            joined["labels"] = [HOME_PEOPLE]
        processing["floor"] = HOME_PEOPLE
        processing["mark"] = None
    return held


def scored_json(data: str) -> str:
    """A stored row's JSON as the score's upgrade leaves it, compact as the store writes."""
    return json.dumps(scored(json.loads(data)), ensure_ascii=False, separators=(",", ":"))


def homed(data: str) -> str:
    """A stored row's JSON as the chain leaves a row no earlier upgrade rewrote.

    Args:
        data: The row's JSON as an earlier build stored it.

    Returns:
        The same record, with the owner's home set as its last member, then scored
        (:func:`scored_json`).
    """
    assert data.endswith("}"), data
    return scored_json(
        data[:-1] + ',"home":' + json.dumps(OWNERS_HOME, separators=(",", ":")) + "}"
    )


def without_home(stored: dict[str, Any]) -> dict[str, Any]:
    """A decoded record less its home, which must be the owner's domain.

    Args:
        stored: A stored or read-back record, as a dict.

    Returns:
        A new dict without ``home``.
    """
    held = copy.deepcopy(stored)
    assert held.pop("home") == OWNERS_HOME, stored
    return held


def homed_row[T: tuple[object, ...]](row: T) -> T:
    """A raw row ``(kind, data, ...)`` read out of band, its ``data`` :func:`homed`.

    Args:
        row: The row as an earlier build stored it, its JSON at index 1.

    Returns:
        The row as the chain leaves it, every other column the same.
    """
    data = row[1]
    assert isinstance(data, str), row
    return type(row)((row[0], homed(data), *row[2:]))
