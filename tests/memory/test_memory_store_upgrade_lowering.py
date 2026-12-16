"""ADR-0326 §4:2's test, for ADR-0418 §8:2: the memory store's step from 37 to 38.

Each stored ``ActivationUnderstanding`` gains ``unsure_of_requester``, understanding's
doubt that the stimulus comes from its sender, a member of the closed ``RequesterDoubt``
defaulting to ``none``, in a schema change of the memory store's own (ADR-0417 §8:9). A
file at 37 is upgraded in place **by the label alone**: every row it holds is kept byte for
byte, and every version reads back as one doubting nothing, so a version recorded before
the field validates unchanged (§8:2).

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-lowering.db``
was written by the build at ``57a8aa433``, this step's base, at its label 37, through its
own ``SqliteMemoryStore`` and never by hand-built SQL; beside it,
``memory-before-lowering.json`` is that build's export of it, written by that code too. It
holds three episodes and one memory: the owner's hub chat work, understood twice, its
second version marking the input relayed, citing an earlier episode and leaving a point
unclear; an event's work, Unknown its requester, understood once; and a work that recorded
no understanding. The head opens a copy (ADR-0326 §4:2): the label moves, no row changes,
and each record reads back through the store as the base exported it, with
``unsure_of_requester`` at ``none`` on every version.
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
from ai_assistant.core.types import EpisodicMemory, RequesterDoubt
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 37
#: The label the file is at once opened: §8:2's step takes it to 38, and ADR-0417 §6:2's
#: channel items' scores, which carry no record this file holds, on to 39, and ADR-0420
#: §4:7's step, by the label alone, on to 40, and ADR-0458 §7:7's, by the label alone, on
#: to 41.
_AFTER: Final = 41

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "memory-before-lowering.db"
_BASE_READ_BACK: Final = _LEGACY / "memory-before-lowering.json"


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


def _versions(record: dict[str, Any]) -> list[dict[str, Any]]:
    processing = record.get("processing_record") or {}
    versions = processing.get("understanding", [])
    assert isinstance(versions, list)
    return versions


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "memory.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 37, and each version with no doubt."""
    read_back = _read_back()
    assert read_back["written_by"] == "57a8aa433"
    assert _label(_BASE_FILE) == _BEFORE
    versions = [one for record in read_back["export"] for one in _versions(record)]
    assert len(versions) == 3
    assert all("unsure_of_requester" not in one for one in versions)
    assert sorted(one["relayed"] for one in versions) == [False, False, True]
    assert set(_rows(_BASE_FILE)) == {one["id"] for one in read_back["export"]}


def test_the_step_moves_the_label_and_keeps_every_row(base_file: Path) -> None:
    """§4:4: a file at 37 is carried by the label alone; no row changes."""
    before = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == before


async def test_the_base_file_reads_back_as_the_base_exported_it(base_file: Path) -> None:
    """§4:2: every record the base wrote reads back through this build's model, each
    understanding version as recorded and doubting nothing (ADR-0418 §8:2)."""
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
        assert record.model_dump(mode="json") == _doubting_nothing(base), record.id


def test_a_base_record_validates_unchanged() -> None:
    """§8:2: each version the base exported validates as it stands, doubting nothing."""
    seen = 0
    for base in _read_back()["export"]:
        if base["kind"] != "episodic":
            continue
        record = EpisodicMemory.model_validate(base)
        assert record.processing_record is not None
        for version in record.processing_record.understanding:
            assert version.unsure_of_requester is RequesterDoubt.NONE
            seen += 1
    assert seen == 3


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


def _doubting_nothing(record: dict[str, Any]) -> dict[str, Any]:
    """``record`` as the base exported it, each version given ``unsure_of_requester`` none."""
    processing = record.get("processing_record")
    if not isinstance(processing, dict):
        return record
    versions = [{**one, "unsure_of_requester": "none"} for one in processing["understanding"]]
    return {**record, "processing_record": {**processing, "understanding": versions}}
