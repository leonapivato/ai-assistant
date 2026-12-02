"""ADR-0326 §4:2's test, for ADR-0395 §4:5: a plan file the previous release wrote.

``tests/planning/legacy/plans-before-adr-0395.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``56e9f3d4a``, at the label ``23``), through its
public members alone and never by hand-built SQL: it opened a copy of
``plans-before-scores.db`` (label 22), upgrading it to 23, and then wrote a task carrying
the outside-content mark and an observation record holding two framed memories, one
resting on outside content. It holds four tasks (the owner's rule, the assistant's
one-off, a guest's and the marked one), three requests (the owner's pending and approved,
a guest's), three observation records (two holding framed memories, one the shared
things') and nine effect records.

No task, request or observation record that build wrote carries a say or a level of its
own, nor does any framed memory in its blob (that build kept them out of the file), so
the label moves to 24. The head opens a copy and upgrades it in place, writing §3's last
row onto every one of them: its home's people's say, never a stranger's; weak where it
carries the outside-content mark (a task's ``outside_content``, a framed memory resting on
outside content, an observation record holding such a memory), lowering nothing
otherwise; no effect record changes; one event of counts; and every other byte stays.

The expected values are stated from the ADR here (:mod:`record_says`), never read from the
store's own upgrade.

**The head then takes the step past label 24 too** (ADR-0407 §11:1), which gives every one
of those records its home's people at normal, the marks kept, and then the label alone to
26, so what §3's last row gave a level is read through the head in its event's counts
alone.
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
import structlog
from record_says import said, unsaid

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
from ai_assistant.planning import SqlitePlanStore, _says_upgrade, sqlite_store

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0395.db"
_NOW: Final = datetime(2026, 11, 30, 21, tzinfo=UTC)
_GUEST: Final = "person:guest"

#: Each table, its key column, and the type a blob decodes as.
_TABLES: Final[dict[str, tuple[str, type[Any]]]] = {
    "activation_effects": ("id", ActivationEffect),
    "observations": ("episode_id", ObservationRecord),
    "scheduled_tasks": ("id", ScheduledTask),
    "approval_requests": ("id", ApprovalRequest),
}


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
    import json  # noqa: PLC0415 — this helper's alone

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


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Label 23, and no task, request, observation record or framed memory carries either."""
    assert _label(_FIXTURE) == "23"
    for table in ("scheduled_tasks", "approval_requests", "observations"):
        for blob in _blobs(_FIXTURE, table).values():
            assert not {"say", "level"} & set(blob), blob
            for finding in blob.get("findings", []):
                for one in finding.get("framed", []):
                    assert not {"say", "level"} & set(one["memory"]), one


async def test_every_record_reads_back_as_the_previous_release_wrote_it_said(
    legacy: Path,
) -> None:
    """§4:4 of ADR-0326: each record reads back whole, with the step's fields alone."""
    before = {table: _blobs(legacy, table) for table in _TABLES}
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    assert _label(legacy) == "26"
    read = {
        "activation_effects": {one.id: one for one in export.activation_effects},
        "observations": {one.episode: one for one in export.observations},
        "scheduled_tasks": {one.id: one for one in export.scheduled_tasks},
        "approval_requests": {one.id: one for one in export.approval_requests},
    }
    for table, (_, kind) in _TABLES.items():
        expected = {key: kind.model_validate(said(blob)) for key, blob in before[table].items()}
        assert read[table] == expected, table


async def test_the_marks_stay_and_every_level_ends_the_homes_at_normal(legacy: Path) -> None:
    """§3's last row gave weak exactly where the mark is (its event's counts say so), and
    the step past 24 gives each record its home's people at normal (ADR-0407 §11:1): the
    marks stay stored, and a guest's records, whose say no write may carry (§5:4), keep
    what §3's last row gave them."""
    with structlog.testing.capture_logs() as logs:
        store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    (said,) = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert said["weak"] == {"framed": 1, "observation": 1, "task": 1}
    (voices,) = [one for one in logs if one["event"] == "store_voices_upgraded"]
    assert voices["changed"] == {"framed": 6, "observation": 3, "request": 2, "task": 3}
    assert voices["kept"] == {"request": 1, "task": 1}
    tasks = {one.id: one for one in export.scheduled_tasks}
    assert tasks["t-owner-outside"].outside_content
    assert tasks["t-owner-outside"].level is Sureness.NORMAL
    for task_id in ("t-owner-rule", "t-owner-once"):
        assert not tasks[task_id].outside_content
        assert tasks[task_id].level is Sureness.NORMAL
    assert tasks["t-guest"].level is LOWERS_NOTHING
    requests = {one.person: one.level for one in export.approval_requests}
    assert requests == {"person:owner": Sureness.NORMAL, _GUEST: LOWERS_NOTHING}
    records = {one.episode: one for one in export.observations}
    marked = records["activation:act-0395"]
    framed = {one.memory.id: one.memory for one in marked.findings[0].framed}
    assert framed["observed:outside"].rests_on_outside_content
    assert framed["observed:outside"].level is Sureness.NORMAL
    assert not framed["observed:own"].rests_on_outside_content
    assert framed["observed:own"].level is Sureness.NORMAL
    assert marked.level is Sureness.NORMAL
    for episode in ("activation:act-before-0393", "activation:act-shared"):
        held = records[episode]
        assert held.level is Sureness.NORMAL
        for finding in held.findings:
            for one in finding.framed:
                assert not one.memory.rests_on_outside_content
                assert one.memory.level is Sureness.NORMAL


async def test_never_a_strangers_say(legacy: Path) -> None:
    """§3's last row: its home's people's say, the owner's for the owner's and the shared
    things', the person's for a person's; never one holding a stranger."""
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    says = [
        *((one.person, one.say) for one in export.scheduled_tasks),
        *((one.person, one.say) for one in export.approval_requests),
    ]
    for person, say in says:
        assert isinstance(say, Say)
        assert not say.stranger
        assert say.people == (person,)
    assert {person for person, _ in says} == {"person:owner", _GUEST}
    for record in export.observations:
        assert record.say == Say.owner()
        for finding in record.findings:
            assert all(one.memory.say == Say.owner() for one in finding.framed)


async def test_the_upgrade_writes_the_say_and_level_and_moves_nothing_else(
    legacy: Path,
) -> None:
    """§4:4 of ADR-0326: every column of every row, and every other byte of a blob, stays;
    no effect record changes at all (§4:1)."""
    before_rows = _rows(legacy)
    before = {table: _blobs(legacy, table) for table in _TABLES}
    _open(legacy).close()

    after_rows = _rows(legacy)
    assert {k: v for k, v in after_rows.items() if k != "meta"} == {
        k: v for k, v in before_rows.items() if k != "meta"
    }
    for table in _TABLES:
        after = _blobs(legacy, table)
        assert {key: unsaid(blob) for key, blob in after.items()} == before[table], table
    assert _blobs(legacy, "activation_effects") == before["activation_effects"]


async def test_the_upgrade_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§6:3, §6:4: the store, and by kind of record how many it gave weak and how many
    lowers nothing; no text, no words and no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert events == [
        {
            "event": "store_said_upgraded",
            "log_level": "info",
            "store": "plans",
            "weak": {"framed": 1, "observation": 1, "task": 1},
            "lowers_nothing": {"framed": 5, "observation": 2, "request": 3, "task": 3},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the upgraded file is opened as it stands."""
    _open(legacy).close()
    once = {table: _blobs(legacy, table) for table in _TABLES}

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert {table: _blobs(legacy, table) for table in _TABLES} == once
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_an_older_build_refuses_the_upgraded_file(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §5:3: the previous release reads 23 and upgrades 12 to 22, so it refuses 24.

    The previous release's open is this one with its two labels: the same refusal of a
    label newer than its own, which the head's open has not changed.
    """
    _open(legacy).close()
    monkeypatch.setattr(sqlite_store, "_SCHEMA_VERSION", 23)
    monkeypatch.setattr(sqlite_store, "_UPGRADABLE", tuple(range(12, 23)))

    with pytest.raises(PlanningError, match="newer than this code reads"):
        _open(legacy)


@pytest.mark.parametrize(
    ("table", "key", "change"),
    [
        ("scheduled_tasks", "t-owner-once", {"say": {"people": [], "stranger": True}}),
        ("approval_requests", "r-guest", {"level": "weak"}),
        ("scheduled_tasks", "t-owner-rule", {"outside_content": "yes"}),
        ("observations", "activation:act-shared", {"home": {"kind": "group", "id": "g:1"}}),
    ],
    ids=["a-say-already", "a-level-already", "a-mark-of-no-shape", "a-group-home"],
)
async def test_a_record_in_no_shape_the_previous_release_wrote_is_refused_unchanged(
    legacy: Path, table: str, key: str, change: dict[str, object]
) -> None:
    """ADR-0326 §5:1, §4:3: the open is refused as damage, and the file left as it was."""
    import json  # noqa: PLC0415 — this case's alone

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

    assert _label(legacy) == "23"
    assert {name: _blobs(legacy, name) for name in _TABLES} == before


def test_the_rule_is_weak_by_the_mark_and_lowers_nothing_otherwise() -> None:
    """§3's last row, stated from the ADR: the one rule the plan store's upgrade gives a
    record's level by, the same words the memory store's upgrade reads (§4:5)."""
    assert _says_upgrade.weak_where(True) is Sureness.WEAK
    assert _says_upgrade.weak_where(False) is LOWERS_NOTHING
