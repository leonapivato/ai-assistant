"""ADR-0326 §4:2's test, for ADR-0393 §4:6 and §8:1: a person-model file the base build wrote.

``tests/memory/legacy/person-model-before-adr-0393.db`` was written by the build at
``11e82df6b``, the last before the scores, through its own ``SqlitePersonModelStore`` and
never by hand-built SQL: it starts from a copy of ``person-model-before-adr-0362.db`` and
adds a field set and a pin made under a ticket, a style mark, and a pin suggestion
accepted. Beside it, ``person-model-before-adr-0393.json`` is what that build read back,
written by that code too.

No record that build wrote carries a score, and the file is at the label ``1``. The head
opens a copy and upgrades it in place through ``2`` to ``3``: it refuses nothing (ADR-0326
§5:1), drops nothing (§4:4), reads every record back as that build did, and gives every
record, the profile, each change, pin, style mark and suggestion, removed and decided ones
included, its home's people as its score, set by derivation with no instant (ADR-0393
§4:6), so none is anyone's. The say and the level the step to ``3`` writes are in columns
of their own, never inside a score; that step's test is
``test_person_model_store_upgrade_says.py``. A build at the label ``1`` refuses the
upgraded file (ADR-0326 §5:3).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    home_score,
)
from ai_assistant.memory._episode_format import SCORE_RESERVED_NAMES
from ai_assistant.memory.person_model_store import (
    PERSON_MODEL_SCHEMA_VERSION,
    SCORED_PERSON_MODEL_SCHEMA_VERSION,
    UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
    SqlitePersonModelStore,
)

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "person-model-before-adr-0393.db"
_READ_BACK: Final = _LEGACY / "person-model-before-adr-0393.json"

#: The bound on a field's length the file was written under, and the head opens it with.
_FIELD_CHARS: Final = 200

#: The score the upgrade writes into every record (ADR-0393 §4:6): the owner's domain's
#: people, set by derivation, with no instant.
_UPGRADED: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)

#: Each table holding a record, and the column its score is in.
_SCORED: Final = (
    ("persons", "profile_placement"),
    ("changes", "placement"),
    ("pins", "placement"),
    ("marks", "placement"),
    ("suggestions", "placement"),
)


#: The file's triggers, each by its name and its text.
_TRIGGERS: Final = "SELECT name, sql FROM sqlite_master WHERE type = 'trigger'"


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


def _scores(path: Path, table: str, column: str) -> list[object]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return [one for (one,) in conn.execute(f"SELECT {column} FROM {table} ORDER BY seq")]  # noqa: S608 — names are this test's constants


def _previous() -> dict[str, Any]:
    loaded = json.loads(_READ_BACK.read_text())
    assert isinstance(loaded, dict)
    return loaded


#: What the step to ``3`` adds beside each score, taken out here and tested on its own.
_SAID: Final = frozenset({"say", "level"})


def _unscored(value: Any) -> Any:
    """``value`` with every score, say and level taken out, each score the upgrade's."""
    if isinstance(value, dict):
        if "placement" in value:
            assert value["placement"] == _UPGRADED.model_dump(mode="json"), value
        return {
            key: _unscored(one)
            for key, one in value.items()
            if key != "placement" and key not in _SAID
        }
    if isinstance(value, list):
        return [_unscored(one) for one in value]
    return value


def test_the_fixture_is_the_base_builds_file() -> None:
    """The file is at the label ``1``, and no table holds a score."""
    assert _label(_FIXTURE) == UNSCORED_PERSON_MODEL_SCHEMA_VERSION == 1
    for table, column in _SCORED:
        assert column not in _columns(_FIXTURE, table), table


def test_the_upgrades_score_is_the_home_s_people_derived_with_no_instant() -> None:
    """ADR-0393 §4:6: the owner's domain's people, by name, set by derivation, untimed."""
    assert home_score(RecordHome.person(OWNER_PERSON_ID), at=None) == _UPGRADED
    assert not _UPGRADED.reach.is_anyone


async def test_every_record_reads_back_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, and only each record's score added."""
    store = _open(legacy)
    try:
        model = await store.read(OWNER_PERSON_ID)
        exported = await store.export()
    finally:
        store.close()

    assert model is not None
    previous = _previous()
    assert _unscored(model.model_dump(mode="json")) == previous["read"]
    assert _unscored(exported.model_dump(mode="json")) == previous["export"]


async def test_every_record_is_its_home_s_people_and_none_is_anyone(legacy: Path) -> None:
    """ADR-0393 §4:6: removed and decided records included, every score is the upgrade's."""
    store = _open(legacy)
    try:
        exported = await store.export()
    finally:
        store.close()

    scores = [
        *(profile.placement for _, profile in exported.profiles),
        *(one.placement for one in exported.changes),
        *(one.placement for one in exported.pins),
        *(one.placement for one in exported.style_marks),
        *(one.placement for one in exported.suggestions),
    ]
    assert len(scores) == 1 + 5 + 5 + 3 + 4
    assert all(one == _UPGRADED for one in scores)
    assert not any(one.reach.is_anyone for one in scores)


async def test_the_upgrade_adds_each_score_column_and_moves_no_other_byte(legacy: Path) -> None:
    """ADR-0326 §4:4: each table gains its score, every row its upgrade's; nothing else.

    The step to ``3`` adds the say and level columns after the score's, on three tables;
    they are left out here and are that step's test's.
    """
    widths = {table: len(_columns(legacy, table)) for table, _ in _SCORED}
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        before = {
            table: conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()  # noqa: S608 — names are this test's constants
            for table, _ in (*_SCORED, ("fields", ""))
        }
        triggers = sorted(
            conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")
        )

    _open(legacy).close()

    upgraded = _UPGRADED.model_dump_json()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        for table, column in _SCORED:
            width = widths[table]
            assert _columns(legacy, table)[width] == column
            after = conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()  # noqa: S608 — names are this test's constants
            kept = [one[: width + 1] for one in after]
            assert kept == [(*row, upgraded) for row in before[table]], table
        assert conn.execute("SELECT * FROM fields ORDER BY rowid").fetchall() == before["fields"]
        assert (
            sorted(conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'"))
            == triggers
        )
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION == SCORED_PERSON_MODEL_SCHEMA_VERSION + 2


async def test_the_change_log_stays_append_only_after_the_upgrade(legacy: Path) -> None:
    """§3:5: the guard the upgrade lifts for its one write is back as it was."""
    _open(legacy).close()

    with (
        contextlib.closing(sqlite3.connect(legacy)) as conn,
        pytest.raises(sqlite3.DatabaseError, match="append-only"),
    ):
        conn.execute("UPDATE changes SET new = 'x'")


async def test_neither_reserved_name_is_written_into_a_score(legacy: Path) -> None:
    """ADR-0393 §8:1, ADR-0395 §4:1: the say and the level are no part of a score.

    The step to ``3`` writes them in columns of their own beside the score, on the
    profile, the change log and the suggestions alone; a pin and a mark carry neither.
    """
    _open(legacy).close()

    for table, column in _SCORED:
        columns = _columns(legacy, table)
        said = table in {"persons", "changes", "suggestions"}
        assert bool(set(SCORE_RESERVED_NAMES) & {c.removeprefix("profile_") for c in columns}) == (
            said
        ), table
        for score in _scores(legacy, table, column):
            assert isinstance(score, str)
            assert not set(SCORE_RESERVED_NAMES) & set(json.loads(score)), table


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the file at ``2`` is opened as it stands."""
    _open(legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        once = [conn.execute(f"SELECT * FROM {table}").fetchall() for table, _ in _SCORED]  # noqa: S608 — names are this test's constants

    _open(legacy).close()

    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        again = [conn.execute(f"SELECT * FROM {table}").fetchall() for table, _ in _SCORED]  # noqa: S608 — names are this test's constants
    assert again == once
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION


async def test_a_record_whose_person_reads_as_no_home_is_left_unscored_and_refused(
    legacy: Path,
) -> None:
    """ADR-0383 §5:3: a row with no readable home is given no score, never anyone's."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        # Not text, so it is no person's home exactly as stored.
        conn.execute("UPDATE pins SET person_id = x'00' WHERE id = 'pin-before-4'")
        conn.commit()

    store = _open(legacy)
    try:
        assert _scores(legacy, "pins", "placement")[0] is None
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.export()
    finally:
        store.close()


async def test_an_upgrade_that_fails_leaves_the_file_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade completes or leaves the file as it found it.

    Every table before the suggestions is given its column and scored, and the change
    log's guard lifted, before the last suggestion's score is refused: only a rollback of
    the whole step leaves the file as it was. Once nothing refuses, a later open
    completes it.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_last_score BEFORE UPDATE ON suggestions "
            "WHEN OLD.id = 'suggestion-before-22' BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
        conn.commit()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        before = [conn.execute(f"SELECT * FROM {table}").fetchall() for table, _ in _SCORED]  # noqa: S608 — names are this test's constants
        triggers = sorted(conn.execute(_TRIGGERS))

    with pytest.raises(PersonModelStoreError):
        _open(legacy)

    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        after = [conn.execute(f"SELECT * FROM {table}").fetchall() for table, _ in _SCORED]  # noqa: S608 — names are this test's constants
        assert sorted(conn.execute(_TRIGGERS)) == triggers
    for table, column in _SCORED:
        assert column not in _columns(legacy, table), table
    assert after == before
    assert _label(legacy) == UNSCORED_PERSON_MODEL_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER refuse_the_last_score")
        conn.commit()
    _open(legacy).close()
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION
    assert set(_scores(legacy, "suggestions", "placement")) == {_UPGRADED.model_dump_json()}


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: a build opening ``1`` alone refuses ``2``, as this one refuses ``3``.

    The earlier build's own check is ``version != 1``, so it refuses a file at ``2``;
    this build, at ``2``, refuses the label above it the same way, leaving it untouched.
    """
    _open(legacy).close()
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION
    assert UNSCORED_PERSON_MODEL_SCHEMA_VERSION < PERSON_MODEL_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {PERSON_MODEL_SCHEMA_VERSION + 1}")
        conn.commit()

    with pytest.raises(
        PersonModelStoreError, match=f"schema version {PERSON_MODEL_SCHEMA_VERSION + 1}"
    ):
        _open(legacy)
    assert _label(legacy) == PERSON_MODEL_SCHEMA_VERSION + 1
