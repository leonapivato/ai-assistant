"""ADR-0326 §4:2's test, for ADR-0340: a file the release before task rules wrote.

``tests/planning/legacy/plans-before-task-rules.db`` was written by the previous
release's own ``SqlitePlanStore`` (the build at ``989a98ffe``, at the label ``16``),
through its public members alone, never by hand-built SQL. It holds one stop record, one
cascade record, the five spawns' effect records, and five scheduled tasks, each one-off:
``t-pending``, due at an instant and suggesting the line; ``t-done``, due now, pushed and
settled done; ``t-step``, which ``t-done``'s activation spawned, pushed and then pushed
again as a second try; ``t-waiting``, waiting on ``t-pending``; and ``t-cancelled``.

The head opens a copy and must upgrade it in place (ADR-0326 §4:1, ADR-0340 §9:4): carry
every record whole (§4:4), rewrite no row, and move the label to 17, and leave the file
exactly as it found it where the open fails (§4:3). The upgraded file then holds a task
with a rule like any other. The step past 17 retires the cascade record (ADR-0352 §2:6),
which names an activation outside every lineage, so it reaches no task and the table
goes with nothing else changed.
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

_FIXTURE = Path(__file__).parent / "legacy" / "plans-before-task-rules.db"

_NOW = datetime(2026, 10, 25, 12, tzinfo=UTC)

_TABLES = {
    "meta",
    "stopped_activations",
    "activation_effects",
    "observations",
    "scheduled_tasks",
    "cascade_records",
}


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
    """Labelled 16, the five record tables, and the records the docstring names."""
    dumped = _dump(_FIXTURE)

    assert _label(_FIXTURE) == "16"
    assert set(dumped) == _TABLES
    assert dumped["stopped_activations"] == [("act-before-stopped",)]
    assert dumped["cascade_records"] == [("act-before-cascade",)]
    assert sorted(str(row[0]) for row in dumped["scheduled_tasks"]) == [
        "t-cancelled",
        "t-done",
        "t-pending",
        "t-step",
        "t-waiting",
    ]
    assert len(dumped["activation_effects"]) == 5


async def test_a_failed_upgrade_leaves_the_file_as_it_found_it(legacy: Path) -> None:
    """§4:3: the upgrade completes or leaves the file as it found it, the label included."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("CREATE TRIGGER spoiled AFTER INSERT ON scheduled_tasks BEGIN SELECT 1; END")
    before = _dump(legacy)

    with pytest.raises(PlanningError):
        SqlitePlanStore(path=legacy, now=_now)

    assert _label(legacy) == "16"
    assert _dump(legacy) == before
