"""ADR-0326 §4:2's test, for ADR-0458 §7:7: the memory store's step from 40 to 41.

PW-a0's schema change (ADR-0458 §2:2): ``FixedGround`` gains ``holder_ticket``, which a
stored ``RecordedCall.authority`` may name among its fixed grounds, and ``LabelKind``
gains ``hub_chat_message``, which a stored processing record's ``PlanningLabel`` may name:
members of closed enumerations a stored episode names (ADR-0326 §2:3). Nothing writes
either before PW-c1 (ADR-0458 §2:5). A file at 40 is upgraded in place **by the label
alone**: every row it holds is kept byte for byte, and every record reads back as the base
exported it.

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-holder-ticket.db``
was written by the build at ``80a270534``, this step's base, at its label 40, through its
own ``SqliteMemoryStore`` and never by hand-built SQL; beside it,
``memory-before-holder-ticket.json`` is that build's export of it, written by that code too.
It holds the records of ``memory-before-privacy``'s fixture as the base validated them, the
owner's checked work given a label of every kind the base has, ``S1`` to ``P1``, and its
asking call both of the base's fixed grounds and a privacy check found short: the values
whose enumerations this step adds to. The head opens a copy (ADR-0326 §4:2): the label
moves, no row changes, and each record reads back through the store as the base exported
it.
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
from ai_assistant.core.types import EpisodicMemory, FixedGround, LabelKind
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 40
_AFTER: Final = 41

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "memory-before-holder-ticket.db"
_BASE_READ_BACK: Final = _LEGACY / "memory-before-holder-ticket.json"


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


def _processing(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [one["processing_record"] for one in records if one.get("processing_record")]


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "memory.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 40, a label of each of the base's nine
    kinds, both of its fixed grounds and a privacy check, and neither new member."""
    read_back = _read_back()
    assert read_back["written_by"] == "80a270534"
    assert _label(_BASE_FILE) == _BEFORE
    processing = _processing(read_back["export"])
    labels = [label for one in processing for label in one["labels"]]
    assert [label["label"] for label in labels] == [
        "S1",
        "E1",
        "N1",
        "M1",
        "R1",
        "A1",
        "T1",
        "L1",
        "P1",
    ]
    assert all(label["kind"] != LabelKind.HUB_CHAT_MESSAGE.value for label in labels)
    grounds = [
        ground
        for one in processing
        for entry in one["call_records"]
        if entry["authority"] is not None
        for ground in entry["authority"]["fixed_grounds"]
    ]
    assert grounds == ["deliberate_repeat", "privacy_shortfall"]
    assert FixedGround.HOLDER_TICKET.value not in grounds
    assert (
        sum(entry.get("privacy") is not None for one in processing for entry in one["call_records"])
        == 1
    )
    assert set(_rows(_BASE_FILE)) == {one["id"] for one in read_back["export"]}


def test_the_step_moves_the_label_and_keeps_every_row(base_file: Path) -> None:
    """ADR-0326 §4:4: a file at 40 is carried by the label alone; no row changes."""
    before = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == before


async def test_the_base_file_reads_back_as_the_base_exported_it(base_file: Path) -> None:
    """ADR-0326 §4:2: every record the base wrote reads back through this build's model,
    its labels, fixed grounds and privacy check as recorded."""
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
        assert record.model_dump(mode="json") == base, record.id


def test_a_base_record_validates_unchanged() -> None:
    """The step adds members to closed enumerations alone: each episode the base exported
    validates as it stands."""
    seen = 0
    for base in _read_back()["export"]:
        if base["kind"] != "episodic":
            continue
        record = EpisodicMemory.model_validate(base)
        assert record.model_dump(mode="json") == base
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
