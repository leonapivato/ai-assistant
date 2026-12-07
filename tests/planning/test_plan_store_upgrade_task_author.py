"""ADR-0326 §4:2's test, for ADR-0368 §6:3: a file the release before a task's setter wrote.

``tests/planning/legacy/plans-before-task-author.db`` was written by the previous
release's own ``SqlitePlanStore`` (the build at ``db9203e1d``, at the label ``19``),
through its public members alone, never by hand-built SQL. It holds one stop record, the
five spawns' effect records, and five scheduled tasks for ``person:owner``, three the
person set and two the assistant set, none recording who set it:

- ``t-person-at``, the person's, due at an instant and suggesting the line;
- ``t-person-rule``, the person's, on a weekday rule, its first occurrence pushed and its
  successor pending;
- ``t-person-cancelled``, the person's, set in the line and cancelled;
- ``t-assistant-done``, the assistant's, due now, marked outside content, pushed and
  settled done;
- ``t-assistant-waiting``, the assistant's, waiting on ``t-person-at``.

The head opens a copy and must upgrade it in place (ADR-0326 §4:1): move the label to 21,
carry every record (§4:4), and give each task who set it, and nothing else: a task the
person set records the person it is for, at normal, and one the assistant set no person,
at none, neither recording a connection (ADR-0368 §6:1, §6:4; #3678's "every existing
task carries the owner's authority"). A file it cannot carry so is refused and left
exactly as it was found (§4:3, §5:1).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-task-author.db"

#: When the previous release wrote the file, and when the head opens it: an hour later.
_WROTE_AT: Final = datetime(2026, 11, 24, 12, tzinfo=UTC)
_NOW: Final = _WROTE_AT + timedelta(hours=1)

_PERSONS: Final = ["t-person-at", "t-person-rule", "t-person-cancelled"]
_ASSISTANTS: Final = ["t-assistant-done", "t-assistant-waiting"]
_TASKS: Final = [*_PERSONS, *_ASSISTANTS]
_TABLES: Final = {
    "meta",
    "stopped_activations",
    "activation_effects",
    "observations",
    "scheduled_tasks",
    "approval_requests",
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


def _open(path: Path) -> SqlitePlanStore:
    return SqlitePlanStore(path=path, now=_now)


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 19, its tables and tasks as the docstring names, none recording a setter."""
    dumped = _dump(_FIXTURE)

    assert _label(_FIXTURE) == "19"
    assert set(dumped) == _TABLES
    assert dumped["stopped_activations"] == [("act-before-stopped",)]
    assert len(dumped["activation_effects"]) == len(_TASKS)
    records = {row[0]: json.loads(row[-1]) for row in dumped["scheduled_tasks"]}
    assert sorted(records) == sorted(_TASKS)
    assert {one: records[one]["author"] for one in _TASKS} == {
        **dict.fromkeys(_PERSONS, "person"),
        **dict.fromkeys(_ASSISTANTS, "assistant"),
    }
    assert not any("author_person" in one or "setting_level" in one for one in records.values())


async def test_the_upgraded_file_reopens_as_it_is(legacy: Path) -> None:
    """The step is taken once: a second open at the head's label rewrites nothing."""
    _open(legacy).close()
    upgraded = _dump(legacy)

    _open(legacy).close()

    assert _dump(legacy) == upgraded


async def test_a_failed_upgrade_leaves_the_file_as_it_found_it(legacy: Path) -> None:
    """§4:3: the upgrade completes or leaves the file as it found it, the label included."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("CREATE TRIGGER spoiled AFTER UPDATE ON scheduled_tasks BEGIN SELECT 1; END")
    before = _dump(legacy)

    with pytest.raises(PlanningError):
        _open(legacy)

    assert _label(legacy) == "19"
    assert _dump(legacy) == before


@pytest.mark.parametrize(
    "damage",
    [
        "not json",
        "[]",
        '{"id":"t-person-at","author":"person"}',
        '{"id":"t-person-at","person":"person:owner","author":"robot"}',
        '{"id":"t-person-at","person":"person:owner","author":["person"]}',
        '{"id":"t-person-at","person":"person:owner","author":"person","setting_level":"strong"}',
        '{"id":"t-person-at","person":"person:owner","author":"person","instruction":"\\ud800"}',
    ],
    ids=[
        "not-json",
        "not-an-object",
        "no-person",
        "no-author",
        "author-not-text",
        "set-already",
        "unencodable",
    ],
)
async def test_a_task_no_earlier_release_wrote_is_refused_as_damage(
    legacy: Path, damage: str
) -> None:
    """ADR-0326 §5:1: refused, and the file left exactly as it was found (§4:3)."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("UPDATE scheduled_tasks SET data = ? WHERE id = 't-person-at'", (damage,))
    before = _dump(legacy)

    with pytest.raises(PlanningError, match="t-person-at"):
        _open(legacy)

    assert _label(legacy) == "19"
    assert _dump(legacy) == before
