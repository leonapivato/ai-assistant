"""ADR-0326 §4:2's test, for ADR-0418 §6:16: the memory store's step from 36 to 37.

Each ``RecordedCall`` gains ``authority``, what ADR-0418 §6's check decided of the call,
optional and absent by default, in a schema change of the memory store's own (ADR-0417
§8:9), as ``check`` was added at label 26. Nothing writes it yet (ADR-0441 §2:2). A file at
36 is upgraded in place **by the label alone**: every row it holds is kept byte for byte,
and every entry reads back as one carrying no such record, its built ``check`` unchanged
(ADR-0418 §10:6).

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-authority.db``
was written by the build at ``8e7a26f6c``, this step's base, at its label 36, through its
own ``SqliteMemoryStore`` and never by hand-built SQL; beside it,
``memory-before-authority.json`` is that build's export of it, written by that code too.
It holds three episodes and one memory: the owner's hub chat work, whose eight call
entries carry each record the built check makes (checked, resting on a row, on no row, for
the owner and for anyone, short at ``confirmed``, with no row; outside; the tables unread;
failed) and one refused before the check; an event's work, Unknown its requester, whose
one entry the check never reached; and a work that proposed no call. The head opens a copy
(ADR-0326 §4:2): the label moves, no row changes, and each record reads back through the
store as the base exported it, with ``authority`` absent on every entry.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import IncompatibleStateError
from ai_assistant.core.types import EpisodicMemory
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 36
#: The label the file is at once opened: §6:16's step takes it to 37, ADR-0418 §8:2's
#: step, by the label alone too, on to 38, and ADR-0417 §6:2's channel items' scores, which
#: carry no record this file holds, on to 39, and ADR-0420 §4:7's step, by the label alone,
#: on to 40, and ADR-0458 §7:7's, by the label alone, on to 41 (ADR-0326 §4:5's chain).
_AFTER: Final = 41

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "memory-before-authority.db"
_BASE_READ_BACK: Final = _LEGACY / "memory-before-authority.json"


def _store(path: Path) -> SqliteMemoryStore:
    return SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=HashingEmbedder(dimensions=8)
    )


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _rows(path: Path) -> dict[str, tuple[Any, ...]]:
    """Every record's row by id, read out of band."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        cursor = conn.execute("SELECT * FROM records ORDER BY rowid")
        names = [column[0] for column in cursor.description]
        index = names.index("id")
        return {str(row[index]): tuple(row) for row in cursor.fetchall()}


def _read_back() -> dict[str, Any]:
    document = json.loads(_BASE_READ_BACK.read_text())
    assert isinstance(document, dict)
    return document


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "memory.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 36, and each entry holding the built
    check's record and no ``authority``."""
    read_back = _read_back()
    assert read_back["written_by"] == "8e7a26f6c"
    assert _label(_BASE_FILE) == _BEFORE
    entries = [
        entry
        for one in read_back["export"]
        for entry in (one.get("processing_record") or {}).get("call_records", [])
    ]
    assert len(entries) == 9
    assert all("authority" not in entry for entry in entries)
    kinds = [None if entry["check"] is None else entry["check"]["kind"] for entry in entries]
    assert sorted(kinds, key=str) == sorted(
        ["checked"] * 4 + ["outside", "lines_unread", "failed", None, None], key=str
    )
    assert set(_rows(_BASE_FILE)) == {one["id"] for one in read_back["export"]}


def test_the_step_moves_the_label_and_keeps_every_row(base_file: Path) -> None:
    """§4:4: a file at 36 is carried by the label alone; no row changes."""
    before = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == before


async def test_the_base_file_reads_back_as_the_base_exported_it(base_file: Path) -> None:
    """§4:2: every record the base wrote reads back through this build's model, each call's
    entry with its built ``check`` as recorded and ``authority`` absent (§6:16)."""
    read_back = _read_back()
    store = _store(base_file)
    try:
        exported = await store.export()
    finally:
        store.close()
    assert len(exported) == len(read_back["export"])
    for record, base in zip(
        sorted(exported, key=lambda one: one.id),
        sorted(read_back["export"], key=lambda one: one["id"]),
        strict=True,
    ):
        assert record.model_dump(mode="json") == _with_no_authority(base), record.id


def test_a_base_record_validates_unchanged() -> None:
    """§6:16's field is optional: each record the base exported validates as it stands."""
    for base in _read_back()["export"]:
        if base["kind"] != "episodic":
            continue
        record = EpisodicMemory.model_validate(base)
        assert record.processing_record is not None
        for entry in record.processing_record.call_records:
            assert entry.authority is None


def test_the_base_file_reopens_as_it_is(base_file: Path) -> None:
    """The step is taken once: a second open at the head's label rewrites nothing."""
    _store(base_file).close()
    upgraded = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == upgraded


def test_a_file_past_this_builds_label_is_refused(base_file: Path) -> None:
    """ADR-0326 §5:3: no build opens a file whose label is newer than its own."""
    with contextlib.closing(sqlite3.connect(base_file)) as conn, conn:
        conn.execute("UPDATE episode_record_format SET version = ?", (_AFTER + 1,))
    before = base_file.read_bytes()

    with pytest.raises(IncompatibleStateError):
        _store(base_file)

    assert base_file.read_bytes() == before


def _with_no_authority(record: dict[str, Any]) -> dict[str, Any]:
    """``record`` as the base exported it, each call's entry given ``authority`` unset, and
    ``privacy`` too, ADR-0420 §4:7's later field, which no entry this file holds carries."""
    processing = record.get("processing_record")
    if not isinstance(processing, dict):
        return record
    entries = [
        {**entry, "authority": None, "privacy": None} for entry in processing["call_records"]
    ]
    return {**record, "processing_record": {**processing, "call_records": entries}}
