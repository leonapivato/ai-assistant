"""ADR-0326 §4:2's test, for ADR-0395 §4:5 and §3's last row: a person-model file the base
build wrote, before the say and the level.

``tests/memory/legacy/person-model-before-adr-0395.db`` was written by the build at
``9a9c87d16``, the last before this step, through its own ``SqlitePersonModelStore`` and
never by hand-built SQL: it starts from a copy of ``person-model-before-adr-0393.db``, which
that build upgraded to the label ``2``, and adds four field suggestions, one on each of
ADR-0328 §4's outside origins ``outside_input`` (accepted), ``evidence`` (pending) and
``remembered_over_outside`` (dismissed), and one on the owner's own message (accepted).
Beside it, ``person-model-before-adr-0395.json`` is what that build read back, written by
that code too.

The head opens a copy and upgrades it in place to ``3``: it refuses nothing (ADR-0326
§5:1), drops nothing (§4:4), reads every record back as that build did, and gives the
profile, each change and each suggestion, decided ones included, its home's people's say,
never a stranger's, and weak exactly where it rests on outside content (ADR-0338 §7:9's
mark, the one this store's records carry): a suggestion by its origin, and a change by the
suggestion whose acceptance made it, lowering nothing otherwise. The profile takes no row
of its own but its fields' as they stand (ADR-0400 §3:2): each field holding a value at its
latest change as the step labels it, one holding none at nothing; here weak, as the
address's latest change is the accepted outside suggestion's. A pin and a style mark carry
neither and do not move. One log event gives the counts (ADR-0395 §6:3). A build at the
label ``2`` refuses the upgraded file (ADR-0326 §5:3).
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
    RecordHome,
    Say,
    Sureness,
    home_say,
    origin_is_outside,
)
from ai_assistant.memory._says_upgrade import weak_where
from ai_assistant.memory.person_model_store import (
    PERSON_MODEL_SCHEMA_VERSION,
    SAID_PERSON_MODEL_SCHEMA_VERSION,
    SCORED_PERSON_MODEL_SCHEMA_VERSION,
    UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
    SqlitePersonModelStore,
)

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "person-model-before-adr-0395.db"
_READ_BACK: Final = _LEGACY / "person-model-before-adr-0395.json"

#: The file before the scores, which the head carries through both steps.
_UNSCORED: Final = _LEGACY / "person-model-before-adr-0393.db"

#: The bound on a field's length the file was written under, and the head opens it with.
_FIELD_CHARS: Final = 200

#: Each table carrying the say and the level, and its two columns (ADR-0395 §4:1).
_SAID: Final = (
    ("persons", "profile_say", "profile_level"),
    ("changes", "say", "level"),
    ("suggestions", "say", "level"),
)

#: Every table of the file, each of whose other columns the upgrade leaves as it was.
_TABLES: Final = ("persons", "fields", "changes", "pins", "marks", "suggestions")

#: The suggestion the base build recorded on outside content and accepted.
_OUTSIDE_ACCEPTED: Final = "suggestion-before-adr-0395-1"


@pytest.fixture(autouse=True)
def _held_at_the_said_label(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hold off ADR-0401's step, so this module pins ADR-0395's step alone.

    The step chains after this one and gives every record its home's people's say at
    normal (ADR-0407 §11:1, ADR-0401 §3:1), which would hide each level this step writes;
    it is pinned on its own by ``test_person_model_store_upgrade_voices.py``, through the
    file this step leaves.
    """
    monkeypatch.setattr(
        SqlitePersonModelStore, "_upgrade_to_voices", staticmethod(lambda conn: None)
    )


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the base build wrote, so the fixture itself never changes."""
    target = tmp_path / "person_model.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqlitePersonModelStore:
    return SqlitePersonModelStore(path=path, field_chars=_FIELD_CHARS)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (value,) = conn.execute("PRAGMA user_version").fetchone()
    return int(value)


def _columns(path: Path, table: str) -> list[str]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return [str(one[1]) for one in conn.execute(f"PRAGMA table_info({table})")]


def _rows(path: Path, table: str, columns: list[str]) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return conn.execute(
            f"SELECT {', '.join(columns)} FROM {table} ORDER BY rowid"  # noqa: S608 — names read from the file's own catalogue
        ).fetchall()


def _unsaid(value: Any) -> Any:
    """``value`` with every say and level taken out."""
    if isinstance(value, dict):
        return {k: _unsaid(one) for k, one in value.items() if k not in {"say", "level"}}
    if isinstance(value, list):
        return [_unsaid(one) for one in value]
    return value


def test_the_fixture_is_the_base_builds_file() -> None:
    """The file is at the label ``2``, and no table holds a say or a level."""
    assert _label(_FIXTURE) == SCORED_PERSON_MODEL_SCHEMA_VERSION == 2
    for table, say, level in _SAID:
        assert not {say, level} & set(_columns(_FIXTURE, table)), table


def test_the_rule_is_the_adr_s_last_row() -> None:
    """§3's last row: the home's people's say, the owner's here; weak where marked."""
    assert home_say(RecordHome.person(OWNER_PERSON_ID)) == Say.owner()
    assert weak_where(True) is Sureness.WEAK
    assert weak_where(False) is LOWERS_NOTHING


async def test_every_record_reads_back_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, and only each record's say and level added."""
    store = _open(legacy)
    try:
        model = await store.read(OWNER_PERSON_ID)
        exported = await store.export()
    finally:
        store.close()

    assert model is not None
    previous = json.loads(_READ_BACK.read_text())
    assert _unsaid(model.model_dump(mode="json")) == previous["read"]
    assert _unsaid(exported.model_dump(mode="json")) == previous["export"]


async def test_each_record_is_weak_exactly_where_it_rests_on_outside_content(
    legacy: Path,
) -> None:
    """§3's last row, by ADR-0338 §7:9's mark: never a stranger's say, none raised."""
    store = _open(legacy)
    try:
        exported = await store.export()
    finally:
        store.close()

    for one in exported.suggestions:
        outside = one.proposed.origin is not None and origin_is_outside(one.proposed.origin)
        assert (one.say, one.level) == (Say.owner(), weak_where(outside)), one.id
    assert sum(one.level is Sureness.WEAK for one in exported.suggestions) == 3
    for change in exported.changes:
        weak = change.suggestion_id == _OUTSIDE_ACCEPTED
        assert (change.say, change.level) == (Say.owner(), weak_where(weak)), change
    [(_, profile)] = exported.profiles
    assert (profile.say, profile.level) == (Say.owner(), Sureness.WEAK)


async def test_the_profile_is_its_fields_as_they_stand_not_its_whole_log(legacy: Path) -> None:
    """ADR-0400 §2:1, §3:2: a weak change whose field holds no value now lowers nothing.

    The address, whose latest change is the outside suggestion's, is taken out of the
    fields as a clearing would leave it; the log still holds that weak change, and the
    profile, counted from its fields as they stand, lowers nothing.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DELETE FROM fields WHERE field = 'address'")
        conn.commit()

    store = _open(legacy)
    try:
        exported = await store.export()
    finally:
        store.close()

    assert any(one.level is Sureness.WEAK for one in exported.changes)
    [(_, profile)] = exported.profiles
    assert (profile.say, profile.level) == (Say.owner(), LOWERS_NOTHING)


async def test_a_file_before_the_scores_is_carried_through_both_steps(tmp_path: Path) -> None:
    """ADR-0326 §4:1: the steps chain; a file with no outside content lowers nothing."""
    target = tmp_path / "person_model.db"
    shutil.copyfile(_UNSCORED, target)
    assert _label(target) == UNSCORED_PERSON_MODEL_SCHEMA_VERSION

    with structlog.testing.capture_logs() as logs:
        store = _open(target)
    try:
        exported = await store.export()
    finally:
        store.close()

    assert _label(target) == SAID_PERSON_MODEL_SCHEMA_VERSION
    said = [
        *((one.say, one.level) for _, one in exported.profiles),
        *((one.say, one.level) for one in exported.changes),
        *((one.say, one.level) for one in exported.suggestions),
    ]
    assert set(said) == {(Say.owner(), LOWERS_NOTHING)}
    [event] = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert event["weak"] == {}


async def test_the_upgrade_adds_the_columns_and_moves_no_other_byte(legacy: Path) -> None:
    """ADR-0326 §4:4: every other column of every row, and every trigger, stays."""
    before = {table: _rows(legacy, table, _columns(legacy, table)) for table in _TABLES}
    columns = {table: _columns(legacy, table) for table in _TABLES}
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        triggers = sorted(conn.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'"))

    _open(legacy).close()

    for table in _TABLES:
        assert _rows(legacy, table, columns[table]) == before[table], table
    for table, say, level in _SAID:
        assert _columns(legacy, table) == [*columns[table], say, level], table
    for table in ("fields", "pins", "marks"):
        assert _columns(legacy, table) == columns[table], table
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        assert sorted(conn.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'")) == (
            triggers
        )
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("UPDATE changes SET new = 'x'")
    assert _label(legacy) == SAID_PERSON_MODEL_SCHEMA_VERSION == 3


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
            "store": "person_model",
            "weak": {"change": 1, "profile": 1, "suggestion": 3},
            "lowers_nothing": {"change": 6, "suggestion": 5},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the file at ``3`` is opened as it stands."""
    _open(legacy).close()
    once = {table: _rows(legacy, table, _columns(legacy, table)) for table in _TABLES}

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert {table: _rows(legacy, table, _columns(legacy, table)) for table in _TABLES} == once
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the base build opens ``2`` and upgrades ``1``, so it refuses ``3``.

    Its check is this one's with its two labels: a file under any label it does not know is
    refused before anything is written. This build refuses the label above its own the same
    way, leaving it untouched.
    """
    _open(legacy).close()
    assert _label(legacy) == SAID_PERSON_MODEL_SCHEMA_VERSION
    assert SAID_PERSON_MODEL_SCHEMA_VERSION not in {
        UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
        SCORED_PERSON_MODEL_SCHEMA_VERSION,
    }
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {PERSON_MODEL_SCHEMA_VERSION + 1}")
        conn.commit()

    with pytest.raises(
        PersonModelStoreError, match=f"schema version {PERSON_MODEL_SCHEMA_VERSION + 1}"
    ):
        _open(legacy)
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION + 1


async def test_an_upgrade_that_fails_leaves_the_file_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:3: every suggestion and change is written, and the change log's guard
    lifted, before the profile's write is refused; only a rollback of the whole step
    leaves the file as it was. Once nothing refuses, a later open completes it."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_profile BEFORE UPDATE ON persons "
            "BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
        conn.commit()
    columns = {table: _columns(legacy, table) for table in _TABLES}
    before = {table: _rows(legacy, table, columns[table]) for table in _TABLES}

    with pytest.raises(PersonModelStoreError):
        _open(legacy)

    assert {table: _columns(legacy, table) for table in _TABLES} == columns
    assert {table: _rows(legacy, table, columns[table]) for table in _TABLES} == before
    assert _label(legacy) == SCORED_PERSON_MODEL_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER refuse_the_profile")
        conn.commit()
    _open(legacy).close()
    assert _label(legacy) == SAID_PERSON_MODEL_SCHEMA_VERSION


async def test_a_suggestion_whose_proposal_does_not_decode_is_left_unsaid_and_refused(
    legacy: Path,
) -> None:
    """A row no release wrote is given no say, never anyone's, for the read to refuse; a
    change its acceptance made is read the lower way, weak, never raised."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "UPDATE suggestions SET proposed = 'not a proposal' WHERE id = ?",
            ("suggestion-before-adr-0395-3",),
        )
        conn.commit()

    store = _open(legacy)
    try:
        with contextlib.closing(sqlite3.connect(legacy)) as conn:
            unsaid = conn.execute(
                "SELECT say, level FROM suggestions WHERE id = ?",
                ("suggestion-before-adr-0395-3",),
            ).fetchone()
            changed = conn.execute(
                "SELECT level FROM changes WHERE suggestion_id = ?",
                ("suggestion-before-adr-0395-3",),
            ).fetchone()
        assert unsaid == (None, None)
        assert changed == ('"weak"',)
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.export()
    finally:
        store.close()


async def test_a_record_whose_person_reads_as_no_home_is_left_unsaid_and_refused(
    legacy: Path,
) -> None:
    """ADR-0383 §5:3: a row with no readable home is given no say, never anyone's."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER changes_append_only_update")
        conn.execute("UPDATE changes SET person_id = x'00' WHERE seq = 1")
        conn.execute(
            "CREATE TRIGGER changes_append_only_update BEFORE UPDATE ON changes "
            "BEGIN SELECT RAISE(ABORT, 'the change log is append-only'); END"
        )
        conn.commit()

    store = _open(legacy)
    try:
        with contextlib.closing(sqlite3.connect(legacy)) as conn:
            row = conn.execute("SELECT say, level FROM changes WHERE seq = 1").fetchone()
        assert row == (None, None)
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.export()
    finally:
        store.close()
