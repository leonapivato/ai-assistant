"""ADR-0326 §4:2's test, for ADR-0417 §8:3: person-model files every earlier build wrote.

``tests/memory/legacy/person-model-before-adr-0417.db`` was written by the build at
``0fbb79a5e``, the format step's base, at the label ``4``, through its own
``SqlitePersonModelStore`` and never by hand-built SQL: the owner with the hub's seed of
their zone, a name set on the panel and a language under a ticket, a pin made and removed,
a pin standing, a style mark, a field suggestion accepted and a pin suggestion pending.
Beside it, ``person-model-before-adr-0417.json`` is that build's export of the file, written
by that code too. The files earlier releases wrote at the labels ``1`` to ``3``, kept beside
the tests of the steps that once carried them, are opened here as well.

The head opens a copy and upgrades it in place to the label ``5`` (ADR-0417 §8:2), every
earlier step running first, in order (§8:8). Under the owner's ruling recorded on issue
#3998 (§8:6), every record is dropped and the store left as its code first creates it
(§8:3): the owner kept, as created, with a profile that sets no field and carries the hub's
stamp alone, and no change, pin, style mark or suggestion. The store then takes a read and a
write after a reopen, the owner's profile among them; and a build at the label ``4``, which
opens no later one, refuses the upgraded file (ADR-0326 §5:3).

What each earlier step carried is no longer read back by any build from this one on: the
format step drops it in the same transaction, so the tests that pinned those steps' shapes
are replaced by this one, which runs each over the file its release wrote.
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
    HUB_STAMP,
    OWNER_PERSON_ID,
    PersonActHow,
    PersonModelAct,
    PersonModelWriteKind,
    PersonRole,
    Profile,
    ProfileField,
    ProfilePart,
    Score,
    scores_together,
)
from ai_assistant.memory.person_model_store import (
    VOICED_PERSON_MODEL_SCHEMA_VERSION,
    SqlitePersonModelStore,
)
from ai_assistant.testing.scores import OWNERS_STAMPS

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "person-model-before-adr-0417.db"
_READ_BACK: Final = _LEGACY / "person-model-before-adr-0417.json"

#: Every person-model file an earlier release wrote that the tree keeps, by the label it
#: holds; the format step's base's last.
_EARLIER: Final = {
    "before-adr-0362": (_LEGACY / "person-model-before-adr-0362.db", 1),
    "before-adr-0393": (_LEGACY / "person-model-before-adr-0393.db", 1),
    "before-adr-0395": (_LEGACY / "person-model-before-adr-0395.db", 2),
    "before-adr-0401": (_LEGACY / "person-model-before-adr-0401.db", 3),
    "before-adr-0417": (_FIXTURE, 4),
}

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
_STAMPS_LABEL: Final = 5

_TABLES: Final = ("persons", "fields", "changes", "pins", "marks", "suggestions")

_PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("PRAGMA user_version").fetchone()
    return int(version)


def _schema(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(
            conn.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )


def _owner_created(path: Path) -> str:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (created,) = conn.execute(
            "SELECT created_at FROM persons WHERE id = ?", (OWNER_PERSON_ID,)
        ).fetchone()
    return str(created)


def _copy(tmp_path: Path, source: Path) -> Path:
    """A copy of a file an earlier build wrote, so the fixture itself never changes."""
    target = tmp_path / "person_model.db"
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _open(path: Path) -> SqlitePersonModelStore:
    return SqlitePersonModelStore(path=path, field_chars=200)


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the format step's base wrote."""
    return _copy(tmp_path, _FIXTURE)


def test_the_base_build_wrote_every_kind_of_record() -> None:
    """The fixture holds what the step drops: a record of every table, as the base read it."""
    exported = json.loads(_READ_BACK.read_text())["export"]
    assert _label(_FIXTURE) == VOICED_PERSON_MODEL_SCHEMA_VERSION == 4
    assert [one["id"] for one in exported["persons"]] == [OWNER_PERSON_ID]
    assert len(exported["changes"]) == 4
    assert len(exported["pins"]) == 2
    assert len(exported["style_marks"]) == 1
    assert len(exported["suggestions"]) == 2


@pytest.mark.parametrize("earlier", list(_EARLIER), ids=list(_EARLIER))
async def test_the_upgrade_drops_every_record_and_keeps_the_owner(
    tmp_path: Path, earlier: str
) -> None:
    """§8:3: the owner kept as created, with a profile that sets no field, and no other
    record; every earlier step runs first (§8:8)."""
    source, label = _EARLIER[earlier]
    path = _copy(tmp_path, source)
    assert _label(path) == label
    created = _owner_created(path)

    store = _open(path)
    try:
        exported = await store.export()
    finally:
        store.close()

    assert _label(path) == _STAMPS_LABEL
    [person] = exported.persons
    assert (person.id, person.role) == (OWNER_PERSON_ID, PersonRole.OWNER)
    assert person.created_at.isoformat() == created.replace("Z", "+00:00")
    assert exported.profiles == ((OWNER_PERSON_ID, Profile.unset()),)
    assert exported.profiles[0][1].score == Score.of(HUB_STAMP)
    assert (exported.changes, exported.pins, exported.style_marks, exported.suggestions) == (
        (),
        (),
        (),
        (),
    )


async def test_the_upgraded_file_is_as_the_store_first_creates_it(
    legacy: Path, tmp_path: Path
) -> None:
    """§8:3: every table, index and trigger as a new store's, and no row but the owner's."""
    fresh = tmp_path / "fresh.db"
    _open(fresh).close()

    _open(legacy).close()

    assert _schema(legacy) == _schema(fresh)
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        counts = {
            table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608 — names are this test's constants
            for table in _TABLES
        }
    assert counts == {
        "persons": 1,
        "fields": 0,
        "changes": 0,
        "pins": 0,
        "marks": 0,
        "suggestions": 0,
    }


def _every_row(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table the file holds, by the table, the file's own list of them."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {
            table: sorted(conn.execute(f'SELECT * FROM "{table}"').fetchall())  # noqa: S608 — names the file itself lists
            for table in tables
        }


#: Tables no build of the store made: an ordinary one, and a virtual table whose shadow
#: tables go with it (the review's adversarial 3 on tree ``15fa636afaf0``).
_EXTRA_TABLES: Final = {
    "a-table": "CREATE TABLE retired_records(id TEXT PRIMARY KEY, data TEXT)",
    "a-virtual-table": "CREATE VIRTUAL TABLE retired_records USING fts5(id, data)",
}


@pytest.mark.parametrize("extra", list(_EXTRA_TABLES), ids=list(_EXTRA_TABLES))
@pytest.mark.parametrize("earlier", list(_EARLIER), ids=list(_EARLIER))
async def test_a_file_holding_a_table_no_build_made_is_left_as_first_created(
    tmp_path: Path, earlier: str, extra: str
) -> None:
    """§8:3: the step drops every record the file holds, those of a populated table the
    store never made among them, a virtual table's and its shadow tables' included, and
    leaves exactly a new store's schema and rows, the owner kept as created."""
    source, _ = _EARLIER[earlier]
    path = _copy(tmp_path, source)
    created = _owner_created(path)
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(_EXTRA_TABLES[extra])
        conn.execute("INSERT INTO retired_records VALUES ('r-1', 'a record no build reads')")
        conn.commit()
    fresh = tmp_path / "fresh.db"
    _open(fresh).close()
    # A new store's owner, created when the upgraded one was: the one value §8:3 keeps.
    with contextlib.closing(sqlite3.connect(fresh)) as conn:
        conn.execute("UPDATE persons SET created_at = ? WHERE id = ?", (created, OWNER_PERSON_ID))
        conn.commit()

    _open(path).close()

    assert _label(path) == _STAMPS_LABEL
    assert _schema(path) == _schema(fresh)
    assert _every_row(path) == _every_row(fresh)


async def test_the_store_takes_a_read_and_a_write_after_a_reopen(legacy: Path) -> None:
    """ADR-0417 §8:7: the owner's profile among them, and a pin beside it."""
    _open(legacy).close()

    store = _open(legacy)
    try:
        assert (await store.read(OWNER_PERSON_ID)) is not None
        written = await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=_PANEL, score=OWNERS_STAMPS
        )
        pinned = await store.add_pin(OWNER_PERSON_ID, "memory-9", act=_PANEL, score=OWNERS_STAMPS)
    finally:
        store.close()
    store = _open(legacy)
    try:
        model = await store.read(OWNER_PERSON_ID)
    finally:
        store.close()

    assert (written.kind, pinned.kind) == (PersonModelWriteKind.WRITTEN,) * 2
    assert model is not None
    assert model.profile.name == "Robin"
    assert model.profile.parts == (ProfilePart(field=ProfileField.NAME, score=OWNERS_STAMPS),)
    assert model.profile.score == scores_together(Score.of(HUB_STAMP), OWNERS_STAMPS)
    assert [one.memory_id for one in model.pins] == ["memory-9"]
    assert _label(legacy) == _STAMPS_LABEL


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:1: the step runs once; the label then stands."""
    _open(legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        before = [conn.execute(f"SELECT * FROM {table}").fetchall() for table in _TABLES]  # noqa: S608 — names are this test's constants

    _open(legacy).close()

    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        after = [conn.execute(f"SELECT * FROM {table}").fetchall() for table in _TABLES]  # noqa: S608 — names are this test's constants
    assert after == before


async def test_an_upgrade_that_fails_leaves_the_file_as_it_was(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: the step completes or leaves the file as it found it.

    Every table is dropped before the store's tables are made again, and the making
    refused: only a rollback of the whole step leaves the file as it was. Once nothing
    refuses, a later open completes it.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        before = _schema(legacy)
        rows = [conn.execute(f"SELECT * FROM {table}").fetchall() for table in _TABLES]  # noqa: S608 — names are this test's constants

    def refused(*_args: object, **_kwargs: object) -> None:
        raise sqlite3.OperationalError("refused")

    with monkeypatch.context() as patched:
        patched.setattr(SqlitePersonModelStore, "_create", refused)
        with pytest.raises(PersonModelStoreError):
            _open(legacy)

    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        after = [conn.execute(f"SELECT * FROM {table}").fetchall() for table in _TABLES]  # noqa: S608 — names are this test's constants
    assert _schema(legacy) == before
    assert after == rows
    assert _label(legacy) == VOICED_PERSON_MODEL_SCHEMA_VERSION
    _open(legacy).close()
    assert _label(legacy) == _STAMPS_LABEL


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the base build opens ``4`` and upgrades ``1`` to ``3``, so it refuses
    ``5``; this build refuses the label above its own the same way, leaving it untouched."""
    _open(legacy).close()
    assert _label(legacy) == _STAMPS_LABEL
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {_STAMPS_LABEL + 1}")
        conn.commit()

    with pytest.raises(PersonModelStoreError, match=f"schema version {_STAMPS_LABEL + 1}"):
        _open(legacy)
    assert _label(legacy) == _STAMPS_LABEL + 1
