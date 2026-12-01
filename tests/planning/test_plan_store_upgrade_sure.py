"""ADR-0326 §4:2's test, for ADR-0401 §3:1: a plan file the previous release wrote.

``tests/planning/legacy/plans-before-adr-0401.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``8424e7e1e``, at the label ``24``), through its
public members alone and never by hand-built SQL: it opened a copy of
``plans-before-adr-0395.db`` (label 23), upgrading it to 24, which gave §3's last row of
ADR-0395 (weak by the outside-content mark), and then wrote three tasks (one at weak, one
at none, and one the owner set at weak whose instruction is at normal), three requests
(one at weak, one at none, and one at normal whose answer's tap came at weak), an
observation record at weak holding a framed memory resting on outside content at weak and
a stranger's at none, and an observation record at none holding none.

The plan store holds no input, message or episode (ADR-0401 §2:2-§2:4), so the head reads
every record's level again as sure (§2:5), the level that lowers nothing, and changes no
say (§2:1): each task, request and observation record, and each memory an observation
record holds as framed, whatever its supports. The marks stay stored (§2's note); a task's
``setting_level`` and an answer's tap ``level`` are no record's level and stay; no effect
record changes; one event of counts (§3:2); and every other byte stays.

The expected values are stated from the ADR here (:mod:`record_sure`), never read from the
store's own upgrade.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
import structlog
from plan_store_contract import _written
from record_sure import SURE, levelless, sure, unsure

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationEffect,
    ApprovalRequest,
    ObservationRecord,
    Say,
    ScheduledTask,
    Sureness,
)
from ai_assistant.planning import SqlitePlanStore, sqlite_store
from ai_assistant.testing.scores import OWNERS_SAY

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0401.db"
_NOW: Final = datetime(2026, 12, 1, 21, tzinfo=UTC)

#: Each table, its key column, and the type a blob decodes as.
_TABLES: Final[dict[str, tuple[str, type[Any]]]] = {
    "activation_effects": ("id", ActivationEffect),
    "observations": ("episode_id", ObservationRecord),
    "scheduled_tasks": ("id", ScheduledTask),
    "approval_requests": ("id", ApprovalRequest),
}

#: The tables whose records carry a level.
_LEVELLED: Final = ("observations", "scheduled_tasks", "approval_requests")


def _now() -> datetime:
    return _NOW


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqlitePlanStore:
    return SqlitePlanStore(path=path, now=_now)


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _blobs(path: Path, table: str) -> dict[str, dict[str, Any]]:
    key, _ = _TABLES[table]
    with sqlite3.connect(path) as conn:
        rows = conn.execute(f"SELECT {key}, data FROM {table}").fetchall()  # noqa: S608 — constants only
    return {str(row_key): json.loads(str(data)) for row_key, data in rows}


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table, the blobs set aside, read out of band."""
    with sqlite3.connect(path) as conn:
        tables = [
            str(one)
            for (one,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        ]
        held: dict[str, list[tuple[Any, ...]]] = {}
        for table in tables:
            columns = [str(row[1]) for row in conn.execute(f"PRAGMA table_info('{table}')")]
            kept = ", ".join(one for one in columns if one != "data")
            held[table] = sorted(
                tuple(row)
                for row in conn.execute(f"SELECT {kept} FROM {table}")  # noqa: S608 — read from the schema
            )
    return held


def _levels(blob: dict[str, Any]) -> list[str]:
    """A blob's level and each framed memory's, in order."""
    framed = [
        one["memory"]["level"]
        for finding in blob.get("findings", [])
        for one in finding.get("framed", [])
    ]
    return [blob["level"], *framed]


def _says(blob: dict[str, Any]) -> list[object]:
    """A blob's say and each framed memory's, in order."""
    framed = [
        one["memory"]["say"]
        for finding in blob.get("findings", [])
        for one in finding.get("framed", [])
    ]
    return [blob["say"], *framed]


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Label 24, every record carrying a level, and below sure on every kind of record."""
    assert _label(_FIXTURE) == "24"
    held: dict[str, set[str]] = {}
    for table in _LEVELLED:
        for blob in _blobs(_FIXTURE, table).values():
            held.setdefault(table, set()).update(_levels(blob)[:1])
            held.setdefault("framed", set()).update(_levels(blob)[1:])
    assert held == {
        "scheduled_tasks": {"weak", "none", "normal", SURE},
        "approval_requests": {"weak", "none", "normal", SURE},
        "observations": {"weak", "none", SURE},
        "framed": {"weak", "none", SURE},
    }


async def test_every_record_reads_back_as_the_previous_release_wrote_it_sure(
    legacy: Path,
) -> None:
    """§4:4 of ADR-0326: each record reads back whole, with its level sure alone."""
    before = {table: _blobs(legacy, table) for table in _TABLES}
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    assert _label(legacy) == "25"
    read = {
        "activation_effects": {one.id: one for one in export.activation_effects},
        "observations": {one.episode: one for one in export.observations},
        "scheduled_tasks": {one.id: one for one in export.scheduled_tasks},
        "approval_requests": {one.id: one for one in export.approval_requests},
    }
    for table, (_, kind) in _TABLES.items():
        expected = {key: kind.model_validate(sure(blob)) for key, blob in before[table].items()}
        assert read[table] == expected, table


async def test_every_level_is_sure_and_every_mark_and_say_stays(legacy: Path) -> None:
    """§2:5, record by record: weak by the old mark, weak, none or normal, each is sure;
    the marks stay stored (§2's note); no say changes (§2:1), a stranger's included."""
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    tasks = {one.id: one for one in export.scheduled_tasks}
    requests = {one.id: one for one in export.approval_requests}
    records = {one.episode: one for one in export.observations}
    framed = {
        one.memory.id: one.memory
        for record in export.observations
        for finding in record.findings
        for one in finding.framed
    }
    levels = [
        *(one.level for one in tasks.values()),
        *(one.level for one in requests.values()),
        *(one.level for one in records.values()),
        *(one.level for one in framed.values()),
    ]
    assert len(levels) == 7 + 6 + 5 + 8
    assert set(levels) == {LOWERS_NOTHING}
    # A record weak by the old mark is sure, and keeps its mark.
    assert tasks["t-owner-outside"].outside_content
    assert records["activation:act-0395"].level is LOWERS_NOTHING
    assert framed["observed:outside"].rests_on_outside_content
    assert framed["observed:0401-outside"].rests_on_outside_content
    # A stranger's framed memory at none is sure, its say a stranger's still.
    assert framed["observed:0401-none"].say == Say.a_stranger()
    assert {one.say for one in tasks.values()} == {OWNERS_SAY, Say(people=("person:guest",))}


async def test_the_step_changes_no_say(legacy: Path) -> None:
    """§2:1: every say, the record's and each framed memory's, is stored as it was."""
    before = {table: _blobs(legacy, table) for table in _LEVELLED}
    _open(legacy).close()

    for table in _LEVELLED:
        after = _blobs(legacy, table)
        assert {key: _says(blob) for key, blob in after.items()} == {
            key: _says(blob) for key, blob in before[table].items()
        }, table


async def test_a_setting_level_and_a_taps_level_are_no_records_level(legacy: Path) -> None:
    """ADR-0368 §6:1's setting work's sureness and ADR-0377 §4:1's tap level stay as they
    were: neither is a record's level (ADR-0395 §3), and §2 reads no other."""
    store = _open(legacy)
    try:
        (task,) = await store.scheduled_tasks(["t-set-weak"])
        (request,) = await store.approval_requests(["r-tapped-weak"])
    finally:
        store.close()

    assert (task.setting_level, task.level) == (Sureness.WEAK, LOWERS_NOTHING)
    assert request.answer is not None
    assert (request.answer.level, request.level) == (Sureness.WEAK, LOWERS_NOTHING)


async def test_the_step_writes_the_level_and_moves_nothing_else(legacy: Path) -> None:
    """§4:4 of ADR-0326: every column of every row, and every other byte of a blob, stays;
    no effect record changes at all."""
    before_rows = _rows(legacy)
    before = {table: _blobs(legacy, table) for table in _TABLES}
    _open(legacy).close()

    after_rows = _rows(legacy)
    assert {k: v for k, v in after_rows.items() if k != "meta"} == {
        k: v for k, v in before_rows.items() if k != "meta"
    }
    assert dict(after_rows["meta"]) == {**dict(before_rows["meta"]), "schema_version": "25"}
    for table in _LEVELLED:
        after = _blobs(legacy, table)
        assert {key: unsure(blob) for key, blob in after.items()} == {
            key: levelless(blob) for key, blob in before[table].items()
        }, table
    assert _blobs(legacy, "activation_effects") == before["activation_effects"]


async def test_the_step_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§3:2: the store, and by kind of record how many levels the step changed and how
    many it kept; no text, no identifier, and nothing the redaction masks. A file at 24
    takes no step past 23, so that step's event is not written."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert not [one for one in logs if one["event"] == "store_said_upgraded"]
    events = [one for one in logs if one["event"] == "store_levels_upgraded"]
    assert events == [
        {
            "event": "store_levels_upgraded",
            "log_level": "info",
            "store": "plans",
            "changed": {"framed": 3, "observation": 3, "request": 3, "task": 4},
            "kept": {"framed": 5, "observation": 2, "request": 3, "task": 3},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3, ADR-0401 §3:1: the step ran once, and the file opens as it stands."""
    _open(legacy).close()
    once = {table: _blobs(legacy, table) for table in _TABLES}

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert {table: _blobs(legacy, table) for table in _TABLES} == once
    assert not [one for one in logs if one["event"] == "store_levels_upgraded"]


async def test_a_record_written_after_the_step_keeps_its_level(legacy: Path) -> None:
    """§2:1 reads again only what was written before the build first starts: a task the
    stepped store writes at weak reads back at weak, across a reopen."""
    store = _open(legacy)
    try:
        await _written(store, "t-after", person="person:owner", said=(OWNERS_SAY, Sureness.WEAK))
    finally:
        store.close()
    store = _open(legacy)
    try:
        (task,) = await store.scheduled_tasks(["t-after"])
    finally:
        store.close()

    assert task.level is Sureness.WEAK


async def test_an_older_build_refuses_the_stepped_file(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §5:3: the previous release reads 24 and upgrades 12 to 23, so it refuses 25.

    The previous release's open is this one with its two labels: the same refusal of a
    label newer than its own, which the head's open has not changed.
    """
    _open(legacy).close()
    monkeypatch.setattr(sqlite_store, "_SCHEMA_VERSION", 24)
    monkeypatch.setattr(sqlite_store, "_UPGRADABLE", tuple(range(12, 24)))

    with pytest.raises(PlanningError, match="newer than this code reads"):
        _open(legacy)


@pytest.mark.parametrize(
    ("table", "key", "change"),
    [
        ("scheduled_tasks", "t-at-weak", {"level": "very"}),
        ("approval_requests", "r-at-none", {"level": None}),
        ("observations", "activation:act-0401", {"findings": "none"}),
    ],
    ids=["a-level-of-no-form", "a-level-not-text", "findings-of-no-shape"],
)
async def test_a_record_in_no_shape_the_previous_release_wrote_is_refused_unchanged(
    legacy: Path, table: str, key: str, change: dict[str, object]
) -> None:
    """ADR-0326 §5:1, §4:3: the open is refused as damage, and the file left as it was."""
    key_column, _ = _TABLES[table]
    blob = {**_blobs(legacy, table)[key], **change}
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            f"UPDATE {table} SET data = ? WHERE {key_column} = ?",  # noqa: S608 — constants only
            (json.dumps(blob), key),
        )
    before = {name: _blobs(legacy, name) for name in _TABLES}

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "24"
    assert {name: _blobs(legacy, name) for name in _TABLES} == before


async def test_a_framed_memory_with_no_level_is_refused_unchanged(legacy: Path) -> None:
    """ADR-0326 §5:1: a framed memory a build at 24 wrote carries its level; one without
    is damage, and the open leaves the file as it was."""
    blob = _blobs(legacy, "observations")["activation:act-0401"]
    framed = [one for finding in blob["findings"] for one in finding.get("framed", [])]
    del framed[0]["memory"]["level"]
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE observations SET data = ? WHERE episode_id = ?",
            (json.dumps(blob), "activation:act-0401"),
        )

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "24"
