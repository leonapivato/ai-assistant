"""ADR-0326 §4:2's test, for ADR-0420 §4:7: the memory store's step from 39 to 40.

Each ``RecordedCall`` gains ``privacy``, what ADR-0420 §4's privacy check decided of the
call, optional and absent by default, in a schema change of the memory store's own
(ADR-0444 §12:3, ADR-0417 §8:9), as ``authority`` was added at label 37. Nothing writes it
yet (ADR-0444 §2:4). A file at 39 is upgraded in place **by the label alone**: every row it
holds is kept byte for byte, and every entry reads back as one carrying no such record, its
``authority`` and built ``check`` unchanged.

ADR-0420 §15 names this step "the episode store's own schema change" and ADR-0444 §2:4 and
§12:3 "the memory store's": one step. A ``RecordedCall`` is held in an episode's
processing record, and episodes are held by the memory store (``SqliteMemoryStore``, in
``memory.db``), whose one label this is.

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-privacy.db``
was written by the build at ``89aaa7be6``, this step's base, at its label 39, through its
own ``SqliteMemoryStore`` and never by hand-built SQL; beside it,
``memory-before-privacy.json`` is that build's export of it, written by that code too. It
holds three episodes and one memory: the owner's hub chat work, whose five call entries
carry an authority check that passed, one that asked, one under a ticket, none (refused
before the checks) and the built check alone; an event's work, Unknown its requester,
whose one entry no check reached; and a work that proposed no call. The head opens a copy
(ADR-0326 §4:2): the label moves, no row changes, and each record reads back through the
store as the base exported it, with ``privacy`` absent on every entry.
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
#: the drift worth failing on. ADR-0458 §7:7's step, by the label alone, takes the file on
#: from 40 to 41 (ADR-0326 §4:5's chain).
_BEFORE: Final = 39
_AFTER: Final = 41

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "memory-before-privacy.db"
_BASE_READ_BACK: Final = _LEGACY / "memory-before-privacy.json"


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


def _entries(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        entry
        for one in records
        for entry in (one.get("processing_record") or {}).get("call_records", [])
    ]


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "memory.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 39, and each entry holding its
    authority check, where one was kept, and no ``privacy``."""
    read_back = _read_back()
    assert read_back["written_by"] == "89aaa7be6"
    assert _label(_BASE_FILE) == _BEFORE
    entries = _entries(read_back["export"])
    assert len(entries) == 6
    assert all("privacy" not in entry for entry in entries)
    verdicts = sorted(
        "none" if entry["authority"] is None else entry["authority"]["verdict"] for entry in entries
    )
    assert verdicts == ["asks", "none", "none", "none", "passes", "passes"]
    assert (
        sum(
            entry["authority"] is not None and entry["authority"]["confirmer"] is not None
            for entry in entries
        )
        == 1
    )
    assert set(_rows(_BASE_FILE)) == {one["id"] for one in read_back["export"]}


def test_the_step_moves_the_label_and_keeps_every_row(base_file: Path) -> None:
    """ADR-0326 §4:4: a file at 39 is carried by the label alone; no row changes."""
    before = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == before


async def test_the_base_file_reads_back_as_the_base_exported_it(base_file: Path) -> None:
    """ADR-0326 §4:2: every record the base wrote reads back through this build's model,
    each call's entry with its authority and built check as recorded and ``privacy``
    absent (ADR-0420 §4:7)."""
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
        assert record.model_dump(mode="json") == _with_no_privacy(base), record.id


def test_a_base_record_validates_unchanged() -> None:
    """ADR-0420 §4:7's field is optional and absent by default: each record the base
    exported validates as it stands, its entries carrying no privacy check."""
    seen = 0
    for base in _read_back()["export"]:
        if base["kind"] != "episodic":
            continue
        record = EpisodicMemory.model_validate(base)
        assert record.processing_record is not None
        for entry in record.processing_record.call_records:
            assert entry.privacy is None
            seen += 1
    assert seen == 6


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


def _with_no_privacy(record: dict[str, Any]) -> dict[str, Any]:
    """``record`` as the base exported it, each call's entry given ``privacy`` unset."""
    processing = record.get("processing_record")
    if not isinstance(processing, dict):
        return record
    entries = [{**entry, "privacy": None} for entry in processing["call_records"]]
    return {**record, "processing_record": {**processing, "call_records": entries}}
