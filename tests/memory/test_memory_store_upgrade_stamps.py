"""ADR-0326 §4:2's test, for ADR-0417 §8:3 as ADR-0428 §4 and ADR-0431 §5 have it: memory files.

``tests/memory/legacy/memory-before-adr-0417.db`` was written by the build at ``0fbb79a5e``,
the format step's base, through its own writer and never by hand-built SQL, at that build's
label ``33``: seven records, memories and episodes, of the owner's domain. Beside it,
``memory-before-adr-0417.json`` is that build's export, written by that code too. The
files earlier releases wrote at the earlier labels, kept beside this test, are opened here
as well (ADR-0428 §4:2), ``memory-before-adr-0418.db`` among them: the tree
keeps no file at 34, the rows lane's label, whose step left with the older steps (ADR-0431
§5:1, §5:2).

The head opens a copy of each and steps it to its new label, 41 (the format step's 35, then
ADR-0418 §5's requesters step, §6:16's step, §8:2's step, ADR-0417 §6:2's channel
items' scores, ADR-0420 §4:7's step and ADR-0458 §7:7's), with no earlier step run:
the older steps left the tree (ADR-0428 §2:3, §3). Under the owner's ruling recorded on
issue #3998 (ADR-0417 §8:6), every record is dropped and the store left as its code first
creates it (§8:3, ADR-0428 §4:1): no record, no situation label, no vector, and no other
table. The file then takes a read and a write after a reopen, and the step completes whole
or leaves the file as it was (ADR-0326 §4:3).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import IncompatibleStateError, MemoryStoreError
from ai_assistant.core.types import Memory, RecordHome
from ai_assistant.memory import sqlite_store as sqlite_store_module
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import OWNERS_STAMPS

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "memory-before-adr-0417.db"
_READ_BACK: Final = _LEGACY / "memory-before-adr-0417.json"

#: Every memory file an earlier release wrote that the tree keeps, by the label it holds;
#: the format step's base's, and the rows lane's fixture at the same label, last.
_EARLIER: Final = {
    "before-adr-0328": (_LEGACY / "memory-before-adr-0328.db", 12),
    "before-adr-0332": (_LEGACY / "memory-before-adr-0332.db", 13),
    "before-adr-0338": (_LEGACY / "memory-before-adr-0338.db", 14),
    "before-adr-0345": (_LEGACY / "memory-before-adr-0345.db", 15),
    "before-adr-0350": (_LEGACY / "memory-before-adr-0350.db", 16),
    "before-adr-0349": (_LEGACY / "memory-before-adr-0349.db", 17),
    "before-adr-0352": (_LEGACY / "memory-before-adr-0352.db", 18),
    "before-adr-0351": (_LEGACY / "memory-before-adr-0351.db", 19),
    "before-adr-0353": (_LEGACY / "memory-before-adr-0353.db", 20),
    "before-adr-0356": (_LEGACY / "memory-before-adr-0356.db", 21),
    "before-adr-0358": (_LEGACY / "memory-before-adr-0358.db", 22),
    "before-adr-0368": (_LEGACY / "memory-before-adr-0368.db", 23),
    "before-adr-0374": (_LEGACY / "memory-before-adr-0374.db", 24),
    "before-adr-0379": (_LEGACY / "memory-before-adr-0379.db", 25),
    "before-adr-0380": (_LEGACY / "memory-before-adr-0380.db", 25),
    "before-adr-0378": (_LEGACY / "memory-before-adr-0378.db", 26),
    "before-adr-0383": (_LEGACY / "memory-before-adr-0383.db", 27),
    "before-home-columns": (_LEGACY / "memory-before-home-columns.db", 28),
    "before-adr-0393": (_LEGACY / "memory-before-adr-0393.db", 29),
    "before-adr-0394": (_LEGACY / "memory-before-adr-0394.db", 30),
    "before-adr-0395": (_LEGACY / "memory-before-adr-0395.db", 31),
    "before-adr-0401": (_LEGACY / "memory-before-adr-0401.db", 32),
    "before-adr-0417": (_FIXTURE, 33),
    "before-adr-0418": (_LEGACY / "memory-before-adr-0418.db", 33),
}

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
# Q1 (ADR-0418 §5): the requesters step took the format step's 35 to 36; Q2a (ADR-0418
# §6:16): the call's authority took it on to 37; M (ADR-0418 §8:2): an understanding
# version's doubt of its sender took it on to 38; BK2 (ADR-0417 §6:2): a channel item's
# score took it on to 39; PO-c (ADR-0420 §4:7): a call's privacy check took it on to 40;
# PW-a0 (ADR-0458 §7:7): ``holder_ticket`` and a hub chat message's label take it on to 41.
_LABEL: Final = 41

_NOW: Final = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _schema(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(conn.execute("SELECT type, name, sql FROM sqlite_master"))


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every ordinary table's rows but the label's; a vector table's are its shadow tables'."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name != 'episode_record_format' "
                "AND sql NOT LIKE 'CREATE VIRTUAL TABLE%'"
            )
        ]
        return {
            table: sorted(conn.execute(f'SELECT * FROM "{table.replace('"', '""')}"').fetchall())  # noqa: S608 — names read from the file's own schema
            for table in tables
        }


def _copy(tmp_path: Path, source: Path) -> Path:
    """A copy of a file an earlier build wrote, so the fixture itself never changes."""
    target = tmp_path / "memory.db"
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _store(path: Path, *, dimensions: int = 8) -> SqliteMemoryStore:
    return SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=path,
        embedder=HashingEmbedder(dimensions=dimensions),
        now=lambda: _NOW,
    )


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label, and the records its read-back holds."""
    assert _label(_FIXTURE) == 33
    read_back = json.loads(_READ_BACK.read_text())
    assert read_back["written_by"] == "0fbb79a5e"
    export = read_back["export"]
    assert len(export) == 7
    assert {one["kind"] for one in export} == {"memory", "episodic"}
    assert {one["home"]["kind"] for one in export} == {"person"}
    rows = _rows(_FIXTURE)
    assert len(rows["records"]) == 7
    assert sorted(one["id"] for one in export) == sorted(row[1] for row in rows["records"])
    assert rows["situation_labels"]


@pytest.mark.parametrize(("source", "label"), list(_EARLIER.values()), ids=list(_EARLIER))
async def test_an_earlier_file_is_stepped_to_hold_what_a_new_store_holds(
    tmp_path: Path, source: Path, label: int
) -> None:
    """ADR-0417 §8:7, ADR-0428 §4:1, §4:2: at the new label, the schema a new store makes and
    no other table, and no record; then a read and a write after a reopen."""
    assert _label(source) == label
    path = _copy(tmp_path, source)
    fresh = tmp_path / "fresh.db"
    _store(fresh).close()

    _store(path).close()

    assert _label(path) == _LABEL
    assert _schema(path) == _schema(fresh)
    assert _rows(path) == _rows(fresh)
    store = _store(path)
    try:
        assert await store.export() == []
        written = memory("mem-after", "The step left the store empty.", score=OWNERS_STAMPS)
        await store.add(written)
        held = await store.get("mem-after")
        assert isinstance(held, Memory)
        assert held.home == RecordHome.owners()
        assert held.score == OWNERS_STAMPS
        assert [one.id for one in await store.export()] == ["mem-after"]
    finally:
        store.close()


async def test_an_earlier_file_another_embedder_built_is_dropped_not_refused(
    tmp_path: Path,
) -> None:
    """ADR-0428 §4:5: the embedder's check runs after the drop, so a file at an earlier label
    built by another embedder opens empty under this one."""
    path = _copy(tmp_path, _FIXTURE)

    store = _store(path, dimensions=16)
    try:
        assert await store.export() == []
    finally:
        store.close()
    assert _label(path) == _LABEL


def test_a_step_that_fails_leaves_the_file_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the format step began rolls the open back whole, and
    a later open completes it."""
    path = _copy(tmp_path, _FIXTURE)
    schema, rows = _schema(path), _rows(path)
    stepped = sqlite_store_module._drop_every_record

    def failing(conn: sqlite3.Connection) -> None:
        stepped(conn)
        msg = "injected after the drop"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(sqlite_store_module, "_drop_every_record", failing)
    with pytest.raises((MemoryStoreError, sqlite3.OperationalError)):
        _store(path)
    assert _label(path) == 33
    assert _schema(path) == schema
    assert _rows(path) == rows

    monkeypatch.setattr(sqlite_store_module, "_drop_every_record", stepped)
    _store(path).close()
    assert _label(path) == _LABEL
    assert _rows(path)["records"] == []


@pytest.mark.parametrize("table", ["turns", 'left"over'])
def test_a_table_the_store_never_made_goes_with_the_drop(tmp_path: Path, table: str) -> None:
    """ADR-0428 §4:1: the step leaves the store as first created, so no other table stays,
    whatever name SQLite holds it under (one with a quote in it included)."""
    path = _copy(tmp_path, _FIXTURE)
    quoted = '"' + table.replace('"', '""') + '"'
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(f"CREATE TABLE {quoted}(id TEXT)")
        conn.execute(f"INSERT INTO {quoted} VALUES ('left over')")  # noqa: S608 — test literals
        conn.commit()
    fresh = tmp_path / "fresh.db"
    _store(fresh).close()

    _store(path).close()

    assert _label(path) == _LABEL
    assert _schema(path) == _schema(fresh)
    assert _rows(path) == _rows(fresh)


@pytest.mark.parametrize("found", [_LABEL + 1, 11])
def test_a_label_it_never_opened_is_refused_with_nothing_changed(
    tmp_path: Path, found: int
) -> None:
    """ADR-0428 §4:3, ADR-0326 §5:1: a label newer than the code, or one no build of this
    store wrote, is refused as built, before any write."""
    path = _copy(tmp_path, _FIXTURE)
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("UPDATE episode_record_format SET version = ?", (found,))
        conn.commit()
    schema, rows = _schema(path), _rows(path)
    with pytest.raises((MemoryStoreError, IncompatibleStateError)):
        _store(path)
    assert _label(path) == found
    assert _schema(path) == schema
    assert _rows(path) == rows
