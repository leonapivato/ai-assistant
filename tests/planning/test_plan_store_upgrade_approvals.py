"""ADR-0326 §4:2's test, for ADR-0361: a file the release before the approval requests wrote.

``tests/planning/legacy/plans-before-approvals.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``1c03cc54b``, at the label ``18``), through its
public members alone, never by hand-built SQL. It holds:

- one stop record, ``act-before-stopped``;
- three effect records of ``act-before-1`` and ``act-before-2``: a call finished, a
  message claimed with no outcome, and a call spending a question part;
- one observation record, of ``activation:act-before-1``;
- two scheduled tasks spawned by ``act-before-spawner``, ``t-before-pending``, due at an
  instant, and ``t-before-pushed``, pushed to ``act-before-task`` and settled done, with
  their spawns' effect records.

The head opens a copy and must upgrade it in place (ADR-0326 §4:1, ADR-0361 §8:2): add
the empty ``approval_requests`` table, carry every record whole (§4:4), move the label to
19 (§4:5), and leave the file exactly as it found it where the open fails (§4:3). The
upgraded file then holds a request like any other, and the pushed mark on its outcome
outlives a reopen (ADR-0361 §3:7).
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_FIXTURE = Path(__file__).parent / "legacy" / "plans-before-approvals.db"

_NOW = datetime(2026, 11, 1, 12, tzinfo=UTC)

_TABLES_BEFORE = {
    "meta",
    "stopped_activations",
    "activation_effects",
    "observations",
    "scheduled_tasks",
}

_EFFECTS = [
    "effect-before-call",
    "effect-before-message",
    "effect-before-part",
    "spawn-t-before-pending",
    "spawn-t-before-pushed",
]


def _now() -> datetime:
    return _NOW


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


def _dump(path: Path) -> dict[str, list[tuple[Any, ...]]]:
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


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 18, the five tables, and the records the docstring names."""
    dumped = _dump(_FIXTURE)

    assert _label(_FIXTURE) == "18"
    assert set(dumped) == _TABLES_BEFORE
    assert dumped["stopped_activations"] == [("act-before-stopped",)]
    assert sorted(str(row[0]) for row in dumped["activation_effects"]) == sorted(_EFFECTS)
    assert [str(row[0]) for row in dumped["observations"]] == ["activation:act-before-1"]
    assert sorted(str(row[0]) for row in dumped["scheduled_tasks"]) == [
        "t-before-pending",
        "t-before-pushed",
    ]


async def test_a_failed_upgrade_leaves_the_file_as_it_found_it(legacy: Path) -> None:
    """§4:3: the upgrade completes or leaves the file as it found it, the label included."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("CREATE TRIGGER spoiled AFTER INSERT ON observations BEGIN SELECT 1; END")
    before = _dump(legacy)

    with pytest.raises(PlanningError):
        SqlitePlanStore(path=legacy, now=_now)

    assert _label(legacy) == "18"
    assert _dump(legacy) == before
