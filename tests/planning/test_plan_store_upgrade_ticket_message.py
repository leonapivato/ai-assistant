"""ADR-0326 §4:2's test, for ADR-0408 §7: a plan file the release before a text's ticket wrote.

``tests/planning/legacy/plans-before-adr-0408.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``b4e923898``, at the label ``25``), through its
public members alone and never by hand-built SQL. It holds:

- one stop record, ``act-before-stopped``;
- nine effect records: a call finished, ``e-before-call``; a message done at position 7,
  ``m-before-sent``; a message claimed with no outcome, ``m-before-open``; a call spending
  a question part, ``e-before-part``; three ``request_approval`` records, each naming the
  request it wrote; a call claimed under a ticket and finished, ``e-before-ticket``; and a
  spawn's record, ``spawn-t-before``;
- three approval requests for ``person:owner``: ``q-before-used``, approved, its ticket
  used by ``e-before-ticket``; ``q-before-pending``, pending, with a card carrying
  ``tok-before-pending``; and ``q-before-pin``, a ``pin`` carrying its wording, denied;
- one scheduled task, ``t-before``, and one observation record, of
  ``activation:act-before-1``.

No request holds a ``send_text`` call and no message carries a ticket (ADR-0408 §7:2), so
the head upgrades the file in place by the label alone (ADR-0326 §4:1, §4:4): every row of
every table stays as the file holds it, every record reads back and serialises to the
bytes the file holds, and only the label moves, to 26. The upgraded file then holds what
a build at 25 refuses, a request's place and a message carrying a ticket, across a reopen;
and a build at 25 refuses the file at 26 at the open (ADR-0326 §5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.types import (
    ActivationEffect,
    ApprovalRequest,
    ObservationRecord,
    ScheduledTask,
)

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0408.db"

#: Each table, its key column, the column it is ordered by, and the type a blob decodes as.
_TABLES: Final[dict[str, tuple[str, str, type[Any]]]] = {
    "activation_effects": ("id", "claimed_seq", ActivationEffect),
    "observations": ("episode_id", "episode_id", ObservationRecord),
    "scheduled_tasks": ("id", "written_seq", ScheduledTask),
    "approval_requests": ("id", "written_seq", ApprovalRequest),
}

_EFFECTS: Final = [
    "e-before-call",
    "m-before-sent",
    "m-before-open",
    "e-before-part",
    "ask-q-before-used",
    "e-before-ticket",
    "ask-q-before-pending",
    "ask-q-before-pin",
    "spawn-t-before",
]
_REQUESTS: Final = ["q-before-used", "q-before-pending", "q-before-pin"]


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table's rows, read out of band and in a fixed order."""
    with sqlite3.connect(path) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        return {
            table: sorted(conn.execute(f"SELECT * FROM {table}").fetchall(), key=repr)  # noqa: S608 — names read from the file's own catalogue
            for table in tables
        }


def _blobs(path: Path, table: str) -> dict[str, str]:
    """A table's blobs, as the bytes the file holds, by key, in the table's own order."""
    key, order, _ = _TABLES[table]
    with sqlite3.connect(path) as conn:
        return {
            str(one): str(data)
            for one, data in conn.execute(f"SELECT {key}, data FROM {table} ORDER BY {order}")  # noqa: S608 — names are this module's constants
        }


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 25, the records the docstring names, and no place and no message's ticket."""
    rows = _rows(_FIXTURE)

    assert _label(_FIXTURE) == "25"
    assert rows["stopped_activations"] == [("act-before-stopped",)]
    assert list(_blobs(_FIXTURE, "activation_effects")) == _EFFECTS
    assert list(_blobs(_FIXTURE, "approval_requests")) == _REQUESTS
    assert list(_blobs(_FIXTURE, "scheduled_tasks")) == ["t-before"]
    assert list(_blobs(_FIXTURE, "observations")) == ["activation:act-before-1"]
    requests = [json.loads(blob) for blob in _blobs(_FIXTURE, "approval_requests").values()]
    assert all("place" not in one["call"] for one in requests)
    effects = [json.loads(blob) for blob in _blobs(_FIXTURE, "activation_effects").values()]
    assert all("ticket" not in one for one in effects if one.get("capability") is None)
