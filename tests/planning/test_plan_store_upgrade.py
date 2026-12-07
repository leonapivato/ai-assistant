"""ADR-0326 §4:2's test, for ADR-0329 §16:10: a file the previous release wrote is upgraded.

``tests/planning/legacy/plans-before-adr-0329.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``4ad67aa5``, through its public ``record_stop``,
``claim_activation_effect`` and ``finish_activation_effect``, at the label ``12``),
never by hand-built SQL. It holds two stop records and eight effect records: a call
done, one not done with its reason, one unknown and one never finished; a message done
at its position, one never finished and the *couldn't finish* message, which names no
round; and a ``remember`` call run under an approval, spending its question part.

The head opens a copy and must upgrade it in place (ADR-0326 §4:1, §5:1): carry every
record whole (§4:4), move the label through 13 and 14 to the head's 15 (§4:5), add the empty
observation table, and leave the file exactly as it found it where the open fails (§4:3).
The step past 21 gives every effect record the owner's domain as its home (ADR-0383 §5:1),
and nothing else: :mod:`record_homes` holds each row to that.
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

_FIXTURE = Path(__file__).parent / "legacy" / "plans-before-adr-0329.db"

#: The instant the head opens the file at: the day after the previous release wrote it.
_NOW = datetime(2026, 10, 19, 12, tzinfo=UTC)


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
    """The file is labelled 12 and holds the two tables that release wrote, and no other."""
    dumped = _dump(_FIXTURE)

    assert _label(_FIXTURE) == "12"
    assert set(dumped) == {"meta", "stopped_activations", "activation_effects"}
    assert len(dumped["stopped_activations"]) == 2
    assert len(dumped["activation_effects"]) == 8


@pytest.mark.parametrize(
    "spoil",
    [
        # A table of the new name already there, of the wrong shape: the shape check after
        # the upgrade step refuses it.
        "CREATE TABLE observations(episode_id TEXT PRIMARY KEY, data TEXT NOT NULL)",
        # A trigger on a table the store writes: refused after the upgrade step too.
        "CREATE TRIGGER spoiled AFTER INSERT ON activation_effects BEGIN SELECT 1; END",
    ],
    ids=["a-wrong-shaped-observations-table", "a-trigger"],
)
async def test_a_failed_upgrade_leaves_the_file_as_it_found_it(legacy: Path, spoil: str) -> None:
    """§4:3: the upgrade completes or leaves the file as it found it, the label included."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(spoil)
    before = _dump(legacy)
    with sqlite3.connect(legacy) as conn:
        schema = sorted(conn.execute("SELECT type, name, sql FROM sqlite_master").fetchall())

    with pytest.raises(PlanningError):
        SqlitePlanStore(path=legacy, now=_now)

    assert _label(legacy) == "12"
    assert _dump(legacy) == before
    with sqlite3.connect(legacy) as conn:
        assert sorted(conn.execute("SELECT type, name, sql FROM sqlite_master").fetchall()) == (
            schema
        )
