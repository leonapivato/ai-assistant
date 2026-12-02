"""ADR-0326 §4:2's test, for ADR-0401's step under ADR-0407 §11: a person-model file as the
live build wrote it.

``tests/memory/legacy/person-model-before-adr-0401.db`` was written by the build at
``8424e7e1e``, at the label ``3``, whose ``memory/`` and ``core/`` are the live build
``65820ac1b``'s byte for byte, through its own ``SqlitePersonModelStore`` and never by
hand-built SQL. It starts from a copy of ``person-model-before-adr-0395.db``, which that
build upgraded to ``3``, so three suggestions and the change an accepted outside suggestion
made are weak, and the profile with them; and it adds the language, set by a yes in a work
at normal. Beside it, ``person-model-before-adr-0401.json`` is what that build read back,
written by that code too.

A suggestion and its change are what a work, a producer or a person's act wrote, never what
arrived, so each is its home's people's at normal (ADR-0407 §11:1), and the profile takes its
fields' as ADR-0400 §2:2 gives them, the owner's at normal with them. The head opens a copy
and steps it in place to ``4`` (ADR-0401 §3:1): it refuses nothing (ADR-0326 §5:1), drops
nothing (§4:4), reads every record back as that build did save each say and level, now the
owner's at normal, and moves no suggestion's mark. One log event gives the counts (ADR-0407
§11:4). A build at the label ``3`` refuses the stepped file (ADR-0326 §5:3).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest
import structlog

from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    PersonActHow,
    PersonModelAct,
    ProfileField,
    Say,
    Sureness,
)
from ai_assistant.memory.person_model_store import (
    PERSON_MODEL_SCHEMA_VERSION,
    SAID_PERSON_MODEL_SCHEMA_VERSION,
    SCORED_PERSON_MODEL_SCHEMA_VERSION,
    UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
    SqlitePersonModelStore,
)
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "person-model-before-adr-0401.db"
_READ_BACK: Final = _LEGACY / "person-model-before-adr-0401.json"

#: The bound on a field's length the file was written under, and the head opens it with.
_FIELD_CHARS: Final = 200

#: Every table of the file.
_TABLES: Final = ("persons", "fields", "changes", "pins", "marks", "suggestions")

#: Each table's say and level columns.
_SAIDS: Final = {
    "persons": ("profile_say", "profile_level"),
    "changes": ("say", "level"),
    "suggestions": ("say", "level"),
}

_SURE: Final = LOWERS_NOTHING.value

#: The voices the step gives every record here: the owner's at normal (§11:1), stored compact
#: in their columns, as every write stores them.
_OWNER: Final = {"people": [OWNER_PERSON_ID], "stranger": False}
_STRANGER: Final = {"people": [], "stranger": True}
_NORMAL: Final = Sureness.NORMAL.value
_SAY_COLUMN: Final = json.dumps(_OWNER, separators=(",", ":"))
_LEVEL_COLUMN: Final = json.dumps(_NORMAL)


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "person_model.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqlitePersonModelStore:
    return SqlitePersonModelStore(path=path, field_chars=_FIELD_CHARS)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (value,) = conn.execute("PRAGMA user_version").fetchone()
    return int(value)


def _tables(path: Path) -> dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]]:
    """Every table's columns and rows, in rowid order, read out of band."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        held: dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]] = {}
        for name in _TABLES:
            cursor = conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid')  # noqa: S608 — a module constant
            held[name] = (tuple(one[0] for one in cursor.description), cursor.fetchall())
    return held


def _triggers(path: Path) -> list[tuple[str, str]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(conn.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'"))


def _voiced(value: Any) -> Any:
    """``value`` with every say it holds the owner's, and every level normal."""
    if isinstance(value, dict):
        return {
            key: _NORMAL if key == "level" else _OWNER if key == "say" else _voiced(one)
            for key, one in value.items()
        }
    if isinstance(value, list):
        return [_voiced(one) for one in value]
    return value


def test_the_fixture_is_the_live_builds_file() -> None:
    """The file is at the label ``3``, with weak and normal levels among its records."""
    assert _label(_FIXTURE) == SAID_PERSON_MODEL_SCHEMA_VERSION == 3
    tables = _tables(_FIXTURE)
    held = {
        table: sorted(json.loads(row[tables[table][0].index(column)]) for row in tables[table][1])
        for table, (_, column) in _SAIDS.items()
    }
    assert held == {
        "persons": [Sureness.WEAK.value],
        "changes": sorted([_SURE] * 6 + [Sureness.WEAK.value, Sureness.NORMAL.value]),
        "suggestions": sorted([_SURE] * 5 + [Sureness.WEAK.value] * 3),
    }


async def test_every_record_reads_back_as_the_live_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, every mark as it was, every say and level the
    owner's at normal, the profile's with its fields'."""
    store = _open(legacy)
    try:
        model = await store.read(OWNER_PERSON_ID)
        exported = await store.export()
    finally:
        store.close()

    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION == 4
    previous = json.loads(_READ_BACK.read_text())
    head = {"read": model.model_dump(mode="json") if model else None}
    head["export"] = exported.model_dump(mode="json")
    assert head != previous, "the fixture holds levels other than normal"
    assert head == _voiced(previous)
    [(_, profile)] = exported.profiles
    assert (profile.say, profile.level) == (Say.owner(), Sureness.NORMAL)


async def test_only_the_says_and_levels_move(legacy: Path) -> None:
    """ADR-0326 §4:4: each say and level column alone, every other column and trigger kept,
    and the change log's guard put back."""
    before = _tables(legacy)
    triggers = _triggers(legacy)
    _open(legacy).close()
    after = _tables(legacy)

    for table, (columns, rows) in before.items():
        said = _SAIDS.get(table)
        if said is None:
            assert after[table] == (columns, rows), table
            continue
        say, level = (columns.index(one) for one in said)
        assert level == say + 1
        assert after[table] == (
            columns,
            [(*row[:say], _SAY_COLUMN, _LEVEL_COLUMN, *row[level + 1 :]) for row in rows],
        ), table
    assert _triggers(legacy) == triggers
    with (
        contextlib.closing(sqlite3.connect(legacy)) as conn,
        pytest.raises(sqlite3.DatabaseError, match="append-only"),
    ):
        conn.execute("UPDATE changes SET new = 'x'")


async def test_the_step_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """ADR-0407 §11:4: the store, and by kind of record how many it changed and how many it
    kept; no text, no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_voices_upgraded"]
    assert events == [
        {
            "event": "store_voices_upgraded",
            "log_level": "info",
            "store": "person_model",
            "changed": {"change": 7, "profile": 1, "suggestion": 8},
            "kept": {"change": 1},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the step ran once, and the file at ``4`` is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert _tables(legacy) == once
    assert not [one for one in logs if one["event"] == "store_voices_upgraded"]


def test_a_build_at_the_earlier_label_refuses_the_stepped_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the base build opens ``3`` and upgrades ``1`` and ``2``, so it refuses
    ``4``; this build refuses the label above its own the same way, leaving it untouched."""
    _open(legacy).close()
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION
    assert PERSON_MODEL_SCHEMA_VERSION not in {
        UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
        SCORED_PERSON_MODEL_SCHEMA_VERSION,
        SAID_PERSON_MODEL_SCHEMA_VERSION,
    }
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {PERSON_MODEL_SCHEMA_VERSION + 1}")
        conn.commit()

    with pytest.raises(
        PersonModelStoreError, match=f"schema version {PERSON_MODEL_SCHEMA_VERSION + 1}"
    ):
        _open(legacy)
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION + 1


async def test_a_step_that_fails_leaves_the_file_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:3: every suggestion and change is stepped, and the change log's guard
    lifted, before the profile's write is refused; only a rollback of the whole step leaves
    the file as it was. Once nothing refuses, a later open completes it."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_profile BEFORE UPDATE ON persons "
            "BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(PersonModelStoreError):
        _open(legacy)

    assert _tables(legacy) == before
    assert _label(legacy) == SAID_PERSON_MODEL_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER refuse_the_profile")
        conn.commit()
    _open(legacy).close()
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION


async def test_a_write_after_the_step_keeps_the_level_it_is_handed(legacy: Path) -> None:
    """ADR-0401 §3:1, ADR-0407 §11:1: the step reads old records once; a later change, and
    the profile with it, carry the level the write is handed (ADR-0400 §2:1)."""
    store = _open(legacy)
    try:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.LANGUAGE,
            "Spanish",
            act=PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID),
            placement=OWNERS_SCORE,
            say=OWNERS_SAY,
            level=Sureness.WEAK,
        )
    finally:
        store.close()
    store = _open(legacy)
    try:
        exported = await store.export()
    finally:
        store.close()
    assert exported.changes[-1].level is Sureness.WEAK
    [(_, profile)] = exported.profiles
    assert profile.level is Sureness.WEAK


@pytest.mark.parametrize("stored", ["not-json", '"bogus"', "null"])
@pytest.mark.parametrize("table", ["suggestions", "changes"])
async def test_a_level_no_build_wrote_is_left_for_the_read_to_refuse(
    legacy: Path, table: str, stored: str
) -> None:
    """ADR-0326 §4:4: a suggestion or a change whose level does not read as one is never
    given the owner's voice; its row stays as it was, the read refuses it, and every other
    is stepped."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        (guard,) = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'changes_append_only_update'"
        ).fetchone()
        conn.execute("DROP TRIGGER changes_append_only_update")
        conn.execute(f"UPDATE {table} SET level = ? WHERE seq = 1", (stored,))  # noqa: S608 — a test constant
        conn.execute(guard)
        conn.commit()

    store = _open(legacy)
    try:
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.export()
    finally:
        store.close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        levels = dict(conn.execute(f"SELECT seq, level FROM {table}").fetchall())  # noqa: S608 — a test constant
    assert levels.pop(1) == stored
    assert set(levels.values()) == {_LEVEL_COLUMN}


async def test_records_under_a_strangers_say_become_the_owners(legacy: Path) -> None:
    """ADR-0407 §11:1: the step gives the say as well as the level. A suggestion, a change
    and the profile under anyone's voice alone at none are the owner's at normal after it,
    the profile as its fields stand; set out of band here, as the fixture holds none."""
    stranger = json.dumps(_STRANGER, separators=(",", ":"))
    none = json.dumps("none")
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        (guard,) = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'changes_append_only_update'"
        ).fetchone()
        conn.execute("DROP TRIGGER changes_append_only_update")
        conn.execute("UPDATE changes SET say = ?, level = ?", (stranger, none))
        conn.execute(guard)
        conn.execute("UPDATE suggestions SET say = ?, level = ?", (stranger, none))
        conn.execute("UPDATE persons SET profile_say = ?, profile_level = ?", (stranger, none))
        conn.commit()

    store = _open(legacy)
    try:
        exported = await store.export()
    finally:
        store.close()
    held = {(one.say, one.level) for one in exported.changes}
    held.update((one.say, one.level) for one in exported.suggestions)
    assert held == {(Say.owner(), Sureness.NORMAL)}
    [(_, profile)] = exported.profiles
    assert (profile.say, profile.level) == (Say.owner(), Sureness.NORMAL)
