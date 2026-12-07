"""ADR-0326 §4:2's test, for #3205: a file holding findings from before their carry.

``tests/planning/legacy/plans-before-observation-carry.db`` was written by the previous
release's own ``SqlitePlanStore`` (the build at ``08685731``, through its public
``record_stop``, ``claim_activation_effect``, ``finish_activation_effect`` and
``write_observation``, at the label ``13``), never by hand-built SQL. Beside one stop
record and one effect record it holds five observation records (ADR-0329 §16:1): one
processed over two attempts, its findings covering a create, a track-record entry, a
replace naming two memories, a finding not kept and an ask; one waiting after a failed
attempt with a finding committed and one pending, written twice; one whose last attempt
was left open by a hub that stopped; one stuck with a pending finding; and one skipped.

The head opens a copy and must upgrade it in place (ADR-0326 §4:1): carry every record
whole (§4:4), each finding reading back with ``supply`` and ``written`` empty since
nothing was recorded of either (ADR-0329 §12:6, §16:4), and with ADR-0346's
annotations, declines, unclear and asked empty too, move the label through 14 to 15, and leave
the file exactly as it found it where the open fails (§4:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    ObservationState,
)
from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_FIXTURE = Path(__file__).parent / "legacy" / "plans-before-observation-carry.db"

#: The instant the head opens the file at: the day after the previous release wrote it.
_NOW = datetime(2026, 10, 19, 12, tzinfo=UTC)

_EPISODES = tuple(f"activation:act-legacy-{index}" for index in range(1, 6))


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


def _blobs(path: Path) -> dict[str, dict[str, Any]]:
    """Each observation record's stored blob, by episode, as JSON."""
    with sqlite3.connect(path) as conn:
        return {
            str(episode): json.loads(str(data))
            for episode, data in conn.execute("SELECT episode_id, data FROM observations")
        }


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 13, the three record tables, and findings written with no carry."""
    dumped = _dump(_FIXTURE)
    blobs = _blobs(_FIXTURE)

    assert _label(_FIXTURE) == "13"
    assert set(dumped) == {"meta", "stopped_activations", "activation_effects", "observations"}
    assert len(dumped["stopped_activations"]) == 1
    assert len(dumped["activation_effects"]) == 1
    assert sorted(blobs) == list(_EPISODES)
    findings = [one for blob in blobs.values() for one in blob["findings"]]
    assert len(findings) == 9
    assert not any({"supply", "written"} & set(one) for one in findings)
    assert {blob["state"] for blob in blobs.values()} == {state.value for state in ObservationState}


async def test_a_failed_upgrade_leaves_the_file_as_it_found_it(legacy: Path) -> None:
    """§4:3: the upgrade completes or leaves the file as it found it, the label included."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("CREATE TRIGGER spoiled AFTER INSERT ON observations BEGIN SELECT 1; END")
    before = _dump(legacy)
    with sqlite3.connect(legacy) as conn:
        schema = sorted(conn.execute("SELECT type, name, sql FROM sqlite_master").fetchall())

    with pytest.raises(PlanningError):
        SqlitePlanStore(path=legacy, now=_now)

    assert _label(legacy) == "13"
    assert _dump(legacy) == before
    with sqlite3.connect(legacy) as conn:
        assert sorted(conn.execute("SELECT type, name, sql FROM sqlite_master").fetchall()) == (
            schema
        )
