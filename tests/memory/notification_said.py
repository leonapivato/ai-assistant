"""The step to a notification file's label ``3``, taken back out for the older upgrade tests.

Every legacy notification file the head opens is carried on to the label ``3`` (ADR-0395
§4:5), which adds a ``say`` and a ``level`` column to every record's row and writes the
two into the candidate each holds: its home's people's say, the owner's, lowering nothing.
The tests of the earlier steps (the home's, the score's) take those back out here, each
held to be that step's, so each still pins only what it pinned;
``test_notification_store_upgrade_says.py`` pins the step itself.
"""

from __future__ import annotations

import json
from typing import Any, Final

from ai_assistant.core.types import LOWERS_NOTHING, Say

#: The two columns the step adds, after every other.
SAID_COLUMNS: Final = ("say", "level")

#: What the step writes in each, as its column holds it and as a record dumps it.
SAY_TEXT: Final = Say.owner().model_dump_json()
LEVEL_TEXT: Final = json.dumps(LOWERS_NOTHING.value)
SAY_JSON: Final = Say.owner().model_dump(mode="json")
LEVEL_JSON: Final = LOWERS_NOTHING.value


def unsaid_candidate_text(stored: str) -> str:
    """A stored candidate's JSON with the step's two members taken out, each held to be its.

    Args:
        stored: The candidate's JSON text as the head left it.

    Returns:
        The text the earlier build stored, which the head's encoding of the rest repeats.
    """
    decoded = json.loads(stored)
    assert decoded.pop("say") == SAY_JSON, stored
    assert decoded.pop("level") == LEVEL_JSON, stored
    return json.dumps(decoded, separators=(",", ":"), ensure_ascii=False)


def unsaid_record(record: dict[str, Any]) -> dict[str, Any]:
    """A dumped held record with the step's say and level taken out, its candidate's too."""
    assert record["say"] == SAY_JSON, record
    assert record["level"] == LEVEL_JSON, record
    candidate = dict(record["candidate"])
    assert candidate.pop("say") == SAY_JSON, record
    assert candidate.pop("level") == LEVEL_JSON, record
    kept = {key: one for key, one in record.items() if key not in SAID_COLUMNS}
    kept["candidate"] = candidate
    return kept


def unsaid_row(columns: tuple[str, ...], row: tuple[Any, ...]) -> tuple[Any, ...]:
    """One records' row with the step's two columns taken out and its candidate unsaid.

    Args:
        columns: The row's columns, the step's two last.
        row: The row as the head left it.

    Returns:
        The row as it stood before the step.
    """
    assert columns[-2:] == SAID_COLUMNS, columns
    assert row[-2:] == (SAY_TEXT, LEVEL_TEXT), row
    at = columns.index("candidate")
    kept = list(row[:-2])
    kept[at] = unsaid_candidate_text(str(kept[at]))
    return tuple(kept)
