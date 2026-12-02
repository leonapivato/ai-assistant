"""ADR-0326 §4:2's test, for ADR-0407 §11 (ADR-0401 §3:1's step): a plan file the live build wrote.

``tests/planning/legacy/plans-before-adr-0401.db`` was written by the build at ``8424e7e1e``,
at the label ``24``, through its public members alone and never by hand-built SQL; that
build's ``planning/`` and ``core/`` are the live build's (``65820ac1b``) byte for byte, so it
is a file as the live hub writes one. It opened a copy of ``plans-before-adr-0395.db``
(label 23), upgrading it to 24, which gave ADR-0395 §3's last row (weak by the
outside-content mark), and then wrote three tasks (one at weak, one at none, and one the
owner set at weak whose instruction is at normal), three requests (one at weak, one at
none, and one at normal whose answer's tap came at weak), an observation record at weak
holding a framed memory resting on outside content at weak and a stranger's at none, and an
observation record at none holding none.

The head opens a copy, upgrades it 24 → 25 → 26, and reads every record through its
validators. ADR-0407 §11:1 gives every task, request and observation record, and each
memory an observation record holds as framed, its home's people's say at normal, its say as
well as its level; a task's setting, the voice its work carries in advance, takes normal
where it names its home's person. The plan store holds no input, message or episode, so
nothing is folded here, and a request's answer, its tap, names its tapper at normal where
it names a person, whatever level it records, a tap naming no one keeping anyone's voice
(ADR-0409 §5:5). A guest's records, whose say no write may carry (§5:4), keep what they
hold. The marks stay;
no effect record changes; one event of counts (§11:4); and every other byte stays.

The expected values are stated from the ADR here (:mod:`record_voices`), never read from
the store's own upgrade.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import typing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
import structlog
from plan_store_contract import _written
from pydantic import BaseModel
from record_voices import NORMAL, voiced

from ai_assistant.core import types as core_types
from ai_assistant.core.errors import PlanningError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationEffect,
    ApprovalRequest,
    ObservationRecord,
    PlanExport,
    Say,
    ScheduledTask,
    Sureness,
)
from ai_assistant.planning import SqlitePlanStore, sqlite_store
from ai_assistant.testing.scores import OWNERS_SAY

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0401.db"
_NOW: Final = datetime(2026, 12, 1, 21, tzinfo=UTC)
_GUEST: Final = "person:guest"
_GUESTS_SAY: Final = Say(people=(_GUEST,))

#: Each table, its key column, and the type a blob decodes as.
_TABLES: Final[dict[str, tuple[str, type[Any]]]] = {
    "activation_effects": ("id", ActivationEffect),
    "observations": ("episode_id", ObservationRecord),
    "scheduled_tasks": ("id", ScheduledTask),
    "approval_requests": ("id", ApprovalRequest),
}

#: The tables whose records carry a say and a level.
_VOICED: Final = ("observations", "scheduled_tasks", "approval_requests")

#: The owner's say, as it is stored.
_OWNERS_JSON: Final = {"people": ["person:owner"], "stranger": False}


def _now() -> datetime:
    return _NOW


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the live build wrote, so the fixture itself never changes."""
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


def _rewrite(path: Path, table: str, key: str, blob: dict[str, Any]) -> None:
    """Store ``blob`` at ``key``, out of band."""
    key_column, _ = _TABLES[table]
    with sqlite3.connect(path) as conn:
        conn.execute(
            f"UPDATE {table} SET data = ? WHERE {key_column} = ?",  # noqa: S608 — constants only
            (json.dumps(blob), key),
        )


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


def test_the_fixture_is_the_live_builds_file() -> None:
    """Label 24, every record carrying a say and a level, at every level, a stranger's say
    and a guest's among them, and a task set at weak."""
    assert _label(_FIXTURE) == "24"
    held: dict[str, set[str]] = {}
    for table in _VOICED:
        for blob in _blobs(_FIXTURE, table).values():
            held.setdefault(table, set()).update(_levels(blob)[:1])
            held.setdefault("framed", set()).update(_levels(blob)[1:])
    assert held == {
        "scheduled_tasks": {"weak", "none", "normal", "lowers_nothing"},
        "approval_requests": {"weak", "none", "normal", "lowers_nothing"},
        "observations": {"weak", "none", "lowers_nothing"},
        "framed": {"weak", "none", "lowers_nothing"},
    }
    tasks = _blobs(_FIXTURE, "scheduled_tasks")
    assert tasks["t-set-weak"]["setting_level"] == "weak"
    assert tasks["t-guest"]["say"] == {"people": [_GUEST], "stranger": False}


def test_the_plan_store_holds_no_input() -> None:
    """§11:2 folds an input again from its messages; the plan store holds none to fold.

    No record it stores or exports reaches an input, a recorded message or an episode, by
    any field at any depth, so nothing ``inputs_said_as_messages`` validates is stored here.
    """
    reached: set[type[BaseModel]] = set()
    aliases: set[int] = set()

    def walk(annotation: object) -> None:
        if isinstance(annotation, typing.ForwardRef):
            walk(eval(annotation.__forward_arg__, vars(core_types)))  # noqa: S307 — the module's own names
            return
        if isinstance(annotation, typing.TypeAliasType):
            if id(annotation) not in aliases:
                aliases.add(id(annotation))
                walk(annotation.__value__)
            return
        if typing.get_origin(annotation) is not None:
            for one in typing.get_args(annotation):
                walk(one)
            return
        if (
            isinstance(annotation, type)
            and issubclass(annotation, BaseModel)
            and annotation not in reached
        ):
            reached.add(annotation)
            for one in annotation.model_fields.values():
                walk(one.annotation)

    walk(PlanExport)
    assert {
        ActivationEffect,
        ApprovalRequest,
        ObservationRecord,
        ScheduledTask,
        core_types.Memory,
    } <= reached
    arrived = {
        core_types.RecordedChannelTrigger,
        core_types.JoinedInput,
        core_types.RecordedInputMessage,
        core_types.EpisodicMemory,
    }
    assert not arrived & reached


async def test_every_record_reads_back_through_its_validators_voiced(legacy: Path) -> None:
    """§4:4 of ADR-0326: 24 → 25 → 26, and each record reads back whole, as §11 gives it."""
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
        expected = {key: kind.model_validate(voiced(blob)) for key, blob in before[table].items()}
        assert read[table] == expected, table


async def test_each_kind_of_record_takes_its_homes_people_at_normal(legacy: Path) -> None:
    """§11:1, record by record: weak by the old mark, weak, none or lowering nothing, each
    is its home's people's at normal, a stranger's framed memory and the shared things'
    record the owner's; the marks stay; a guest's records keep what they hold (§5:4)."""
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
    owners = [
        *((one.say, one.level) for key, one in tasks.items() if key != "t-guest"),
        *((one.say, one.level) for key, one in requests.items() if key != "r-guest"),
        *((one.say, one.level) for one in records.values()),
        *((one.say, one.level) for one in framed.values()),
    ]
    assert len(owners) == 6 + 5 + 5 + 8
    assert set(owners) == {(OWNERS_SAY, Sureness.NORMAL)}
    assert (tasks["t-guest"].say, tasks["t-guest"].level) == (_GUESTS_SAY, LOWERS_NOTHING)
    assert (requests["r-guest"].say, requests["r-guest"].level) == (_GUESTS_SAY, LOWERS_NOTHING)
    # A record weak by the old mark is the owner's at normal, and keeps its mark.
    assert tasks["t-owner-outside"].outside_content
    assert framed["observed:outside"].rests_on_outside_content
    assert framed["observed:0401-outside"].rests_on_outside_content
    # A stranger's framed memory at none is its home's people's: the say changes too.
    assert framed["observed:0401-none"].say == OWNERS_SAY
    # The shared things' record is the owner's.
    assert records["activation:act-shared"].say == OWNERS_SAY


async def test_a_tasks_setting_and_a_requests_tap(legacy: Path) -> None:
    """A task's setting names its person at normal where its author is that person, and an
    assistant's task carries no one's (ADR-0368 §6:1); a request's answer is its tap, an
    input from its tapper (ADR-0402 §2:1), which names its tapper at normal, and a tap
    naming no one keeps anyone's voice, unrecorded (ADR-0409 §5:5)."""
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    setting = {one.id: (one.author_person, one.setting_level) for one in export.scheduled_tasks}
    assert setting == {
        "t-set-weak": ("person:owner", Sureness.NORMAL),
        "t-owner-rule": ("person:owner", Sureness.NORMAL),
        "t-owner-once": (None, Sureness.NONE),
        "t-guest": (None, Sureness.NONE),
        "t-owner-outside": (None, Sureness.NONE),
        "t-at-weak": (None, Sureness.NONE),
        "t-at-none": (None, Sureness.NONE),
    }
    requests = {one.id: one for one in export.approval_requests}
    tapped = requests["r-tapped-weak"].answer
    assert tapped is not None
    assert (tapped.person, tapped.level) == ("person:owner", Sureness.NORMAL)
    unrecorded = requests["r-owner-approved"].answer
    assert unrecorded is not None
    assert (unrecorded.person, unrecorded.level) == (None, None)


@pytest.mark.parametrize("held", ["none", "weak", "strong"])
async def test_a_setting_naming_its_person_takes_normal_at_any_level(
    legacy: Path, held: str
) -> None:
    """§11:1: the owner's task set at none, as a forward's work set one, at weak or at
    strong, carries the owner's voice in advance at normal."""
    blob = _blobs(legacy, "scheduled_tasks")["t-set-weak"]
    _rewrite(legacy, "scheduled_tasks", "t-set-weak", {**blob, "setting_level": held})
    store = _open(legacy)
    try:
        (task,) = await store.scheduled_tasks(["t-set-weak"])
    finally:
        store.close()

    assert (task.author_person, task.setting_level) == ("person:owner", Sureness.NORMAL)


async def test_a_setting_naming_another_than_its_person_is_kept(legacy: Path) -> None:
    """§11:1 gives a record its home's people: a setting naming someone else is no voice
    of them, so it keeps what it holds."""
    blob = _blobs(legacy, "scheduled_tasks")["t-set-weak"]
    _rewrite(legacy, "scheduled_tasks", "t-set-weak", {**blob, "author_person": "person:someone"})
    store = _open(legacy)
    try:
        (task,) = await store.scheduled_tasks(["t-set-weak"])
    finally:
        store.close()

    assert (task.author_person, task.setting_level) == ("person:someone", Sureness.WEAK)
    assert (task.say, task.level) == (OWNERS_SAY, Sureness.NORMAL)


async def test_a_say_holding_a_stranger_is_its_homes_people(legacy: Path) -> None:
    """§11:1 changes the say as well as the level: an owner's task stored, as a build
    before the fold of ADR-0407 §5:2 wrote one, as the owner and a stranger at none is the
    owner's alone at normal."""
    blob = _blobs(legacy, "scheduled_tasks")["t-at-none"]
    mixed = {"people": ["person:owner"], "stranger": True}
    _rewrite(legacy, "scheduled_tasks", "t-at-none", {**blob, "say": mixed})
    store = _open(legacy)
    try:
        (task,) = await store.scheduled_tasks(["t-at-none"])
    finally:
        store.close()

    assert (task.say, task.level) == (OWNERS_SAY, Sureness.NORMAL)


async def test_the_step_writes_the_voices_and_moves_nothing_else(legacy: Path) -> None:
    """§4:4 of ADR-0326: every column of every row, and every other byte of a blob, stays;
    the say, the level and the setting are written in their places; no effect record
    changes at all, and a row the step leaves is not rewritten."""
    before_rows = _rows(legacy)
    before = {table: _blobs(legacy, table) for table in _TABLES}
    with sqlite3.connect(legacy) as conn:
        texts = {
            str(key): str(data)
            for key, data in conn.execute("SELECT id, data FROM scheduled_tasks")
        }
    _open(legacy).close()

    after_rows = _rows(legacy)
    assert {k: v for k, v in after_rows.items() if k != "meta"} == {
        k: v for k, v in before_rows.items() if k != "meta"
    }
    assert dict(after_rows["meta"]) == {**dict(before_rows["meta"]), "schema_version": "26"}
    for table in _TABLES:
        after = _blobs(legacy, table)
        assert {key: list(blob) for key, blob in after.items()} == {
            key: list(blob) for key, blob in before[table].items()
        }, table
        assert after == {key: voiced(blob) for key, blob in before[table].items()}, table
    assert _blobs(legacy, "observations")["activation:act-shared"]["say"] == _OWNERS_JSON
    assert _blobs(legacy, "scheduled_tasks")["t-at-weak"]["level"] == NORMAL
    with sqlite3.connect(legacy) as conn:
        (guest,) = conn.execute("SELECT data FROM scheduled_tasks WHERE id = 't-guest'").fetchone()
    assert str(guest) == texts["t-guest"]


async def test_the_step_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§11:4: the store, and by kind of record how many the step changed and how many it
    kept; no text, no identifier, and nothing the redaction masks. A file at 24 takes no
    step past 23, so that step's event is not written."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert not [one for one in logs if one["event"] == "store_said_upgraded"]
    events = [one for one in logs if one["event"] == "store_voices_upgraded"]
    assert events == [
        {
            "event": "store_voices_upgraded",
            "log_level": "info",
            "store": "plans",
            "changed": {"framed": 8, "observation": 5, "request": 5, "task": 6},
            "kept": {"request": 1, "task": 1},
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
    assert not [one for one in logs if one["event"] == "store_voices_upgraded"]


async def test_a_record_written_after_the_step_keeps_its_voices(legacy: Path) -> None:
    """§11:1 gives voices only to what was written before the build first starts: a task the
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
    """ADR-0326 §5:3: the live build reads 24 and upgrades 12 to 23, so it refuses 26, and
    undoing the build is a restore (ADR-0401 §3).

    The live build's open is this one with its two labels: the same refusal of a label
    newer than its own, which the head's open has not changed.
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
        ("approval_requests", "r-at-weak", {"say": {"people": [], "stranger": False}}),
        ("scheduled_tasks", "t-set-weak", {"setting_level": "very"}),
        ("scheduled_tasks", "t-set-weak", {"author_person": 7}),
        ("observations", "activation:act-0401", {"findings": "none"}),
    ],
    ids=[
        "a-level-of-no-form",
        "a-level-not-text",
        "a-say-of-no-form",
        "a-setting-of-no-form",
        "an-author-not-text",
        "findings-of-no-shape",
    ],
)
async def test_a_record_in_no_shape_the_live_build_wrote_is_refused_unchanged(
    legacy: Path, table: str, key: str, change: dict[str, object]
) -> None:
    """ADR-0326 §5:1, §4:3: the open is refused as damage, and the file left as it was."""
    _rewrite(legacy, table, key, {**_blobs(legacy, table)[key], **change})
    before = {name: _blobs(legacy, name) for name in _TABLES}

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "24"
    assert {name: _blobs(legacy, name) for name in _TABLES} == before


@pytest.mark.parametrize(
    "change",
    [
        {"level": None},
        {"home": {"kind": "person"}},
    ],
    ids=["no-level", "a-home-of-no-shape"],
)
async def test_a_framed_memory_in_no_shape_is_refused_unchanged(
    legacy: Path, change: dict[str, object]
) -> None:
    """ADR-0326 §5:1: a framed memory a build at 24 wrote carries its level and its home;
    one without is damage, and the open leaves the file as it was."""
    blob = _blobs(legacy, "observations")["activation:act-0401"]
    framed = [one for finding in blob["findings"] for one in finding.get("framed", [])]
    framed[0]["memory"].update(change)
    _rewrite(legacy, "observations", "activation:act-0401", blob)

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "24"
