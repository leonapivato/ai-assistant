"""ADR-0326 §4:2's test, for ADR-0401's step: a memory file the previous release wrote.

``tests/memory/legacy/memory-before-adr-0401.db`` was written by the previous release's own
``SqliteMemoryStore`` (the build at ``8424e7e1e``, at the label ``32``), never by hand-built
SQL, with an eight-dimension hashing embedder and invented data. It starts from a copy of
``memory-before-adr-0395.db``, which that build upgraded to ``32``, and adds through its
public ``add``: an episode whose owner's input came at normal and which a counting work
stored weak; an unidentified sender's input recorded at none; an approval's outcome
starting its own work, stored at none; a task's occurrence starting its work, its
instruction weak; two episodes with no processing record, an external source's and an
observed one, each stored weak; and a memory stored at normal. Beside it,
``memory-before-adr-0401.json`` is what that build read back, written by that code too.

The head opens a copy and steps it in place (ADR-0401 §3:1): it refuses nothing (ADR-0326
§5:1), drops nothing (§4:4), and reads every record back as that build did, save each
episode's and memory's own level, read again by ADR-0401 §2: an episode by its own inputs
alone, a memory as sure. Every input and message keeps the level it arrived with (§2:2),
no say moves, and no mark. One log event gives the counts (§3:2). The previous release,
which serves 12 to 32, refuses the stepped file (ADR-0326 §5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
import structlog

from ai_assistant.core.errors import IncompatibleStateError, MemoryStoreError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import LOWERS_NOTHING, EpisodicMemory, SightMode, Sureness
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory._episode_format import (
    MEMORY_RECORD_FORMAT,
    MEMORY_RECORD_FORMATS,
    SAID_RECORD_FORMAT,
    inspect_existing,
)
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "memory-before-adr-0401.db"
_READ_BACK: Final = _LEGACY / "memory-before-adr-0401.json"

#: The instant the head opens the file at.
_NOW: Final = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)

_SURE: Final = LOWERS_NOTHING.value

#: Each record's level as the previous release stored it, and as the step reads it again.
_LEVELS: Final[dict[str, tuple[str, str]]] = {
    # The owner's own input, lowering nothing: sure, as it was.
    "activation:own": (_SURE, _SURE),
    "activation:chat": (_SURE, _SURE),
    # Its own input outside by its parties, a forward: weak, as it was.
    "activation:forward": (Sureness.WEAK.value, Sureness.WEAK.value),
    # Weak by the old marks alone (recorded external content, a marked note): sure.
    "activation:external": (Sureness.WEAK.value, _SURE),
    "activation:noted": (Sureness.WEAK.value, _SURE),
    # A joined input outside by its parties: weak, as it was.
    "activation:joined": (Sureness.WEAK.value, Sureness.WEAK.value),
    "activation:open": (_SURE, _SURE),
    # Its input recorded at normal, stored weak by a counting work: the input's normal.
    "activation:owner-normal": (Sureness.WEAK.value, Sureness.NORMAL.value),
    # An unidentified sender's input recorded at none: none, as it was.
    "activation:stranger": (Sureness.NONE.value, Sureness.NONE.value),
    # Started by an approval's outcome, stored at none: sure (§2:4).
    "activation:approval": (Sureness.NONE.value, _SURE),
    # Started by a task's occurrence, its instruction weak: sure (§2:4).
    "activation:task": (Sureness.WEAK.value, _SURE),
    # No processing record: weak only where its provenance's source is external (§2:4).
    "episode:external": (Sureness.WEAK.value, Sureness.WEAK.value),
    "episode:observed": (Sureness.WEAK.value, _SURE),
    # A memory, whatever its supports or level: sure (§2:5).
    "mem-own": (_SURE, _SURE),
    "mem-outside": (Sureness.WEAK.value, _SURE),
    "mem-normal": (Sureness.NORMAL.value, _SURE),
}


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "memory.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqliteMemoryStore:
    return SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=path,
        embedder=HashingEmbedder(dimensions=8),
        now=lambda: _NOW,
        sight_mode=SightMode.WITHHOLD,
    )


async def _read_back(path: Path) -> dict[str, Any]:
    store = _open(path)
    try:
        return {record.id: record.model_dump(mode="json") for record in await store.export()}
    finally:
        store.close()


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _rows(path: Path) -> dict[str, tuple[Any, ...]]:
    """Every table's rows, in rowid order, read out of band; ``records`` keyed by id."""
    with sqlite3.connect(path) as conn:
        names = [
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'vec_%' "
                "ORDER BY name"
            )
        ]
        held: dict[str, tuple[Any, ...]] = {
            name: tuple(conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid'))  # noqa: S608 — names read from the file's own catalogue
            for name in names
            if name != "records"
        }
        for row in conn.execute("SELECT * FROM records ORDER BY rowid"):
            held[f"records/{row[1]}"] = tuple(row)
    return held


def test_the_fixture_is_the_previous_releases_file() -> None:
    """The file is at the label ``32``, and its records hold each level :data:`_LEVELS` names."""
    assert _label(_FIXTURE) == SAID_RECORD_FORMAT == MEMORY_RECORD_FORMAT - 1 == 32
    previous = json.loads(_READ_BACK.read_text())
    assert {key: value["level"] for key, value in previous.items()} == {
        key: before for key, (before, _) in _LEVELS.items()
    }


async def test_every_record_reads_back_as_the_previous_release_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, every say, mark, input and message as it was,
    and each record's own level as §2 reads it again."""
    head = await _read_back(legacy)

    assert _label(legacy) == MEMORY_RECORD_FORMAT
    expected = json.loads(_READ_BACK.read_text())
    for key, (_, after) in _LEVELS.items():
        expected[key]["level"] = after
    assert head == expected


async def test_only_each_changed_records_level_moves(legacy: Path) -> None:
    """ADR-0401 §2:1, ADR-0326 §4:4: a row whose level the step keeps is not rewritten,
    and one whose level it changes differs in that one member alone."""
    before = _rows(legacy)
    _open(legacy).close()
    after = _rows(legacy)

    assert set(after) == set(before)
    for name, row in before.items():
        if name == "episode_record_format":
            assert after[name] == ((MEMORY_RECORD_FORMAT,),)
            continue
        if not name.startswith("records/"):
            assert after[name] == row, name
            continue
        record_id = name.removeprefix("records/")
        stored_before, stored_after = _LEVELS[record_id]
        data = 3  # the ``data`` column
        if stored_before == stored_after:
            assert after[name] == row, name
            continue
        assert after[name][:data] + after[name][data + 1 :] == row[:data] + row[data + 1 :]
        held_before, held_after = json.loads(row[data]), json.loads(after[name][data])
        assert held_after.pop("level") == stored_after
        assert held_before.pop("level") == stored_before
        assert held_after == held_before, name


async def test_the_step_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§3:2: the store, and by kind of record how many levels it changed and how many it
    kept; no text, no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_sure_upgraded"]
    assert events == [
        {
            "event": "store_sure_upgraded",
            "log_level": "info",
            "store": "memory",
            "changed": {"episode": 6, "statement": 2},
            "kept": {"episode": 7, "statement": 1},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the step ran once, and the stepped file is opened as it stands."""
    _open(legacy).close()
    once = _rows(legacy)

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert _rows(legacy) == once
    assert not [one for one in logs if one["event"] == "store_sure_upgraded"]


def test_the_previous_release_refuses_the_stepped_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release serves 12 to 32, and refuses 33."""
    _open(legacy).close()

    with pytest.raises(IncompatibleStateError):
        inspect_existing(str(legacy), accepted=MEMORY_RECORD_FORMATS - {MEMORY_RECORD_FORMAT})


async def test_a_step_failing_part_way_leaves_the_file_as_it_found_it(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after some records are read again rolls every one back,
    and the label, and the file opens and steps after."""
    from ai_assistant.memory import sqlite_store  # noqa: PLC0415 — the seam patched
    from ai_assistant.memory._sure_upgrade import record_level  # noqa: PLC0415

    before = _rows(legacy)
    seen: list[str] = []
    real = record_level

    def failing(record: Any) -> Any:
        seen.append(record.id)
        if len(seen) > 3:
            msg = "the step failed part-way"
            raise sqlite3.OperationalError(msg)
        return real(record)

    monkeypatch.setattr(sqlite_store, "record_level", failing)
    with pytest.raises(MemoryStoreError):
        _open(legacy)

    assert len(seen) > 3
    assert _rows(legacy) == before
    monkeypatch.undo()
    _open(legacy).close()
    assert _label(legacy) == MEMORY_RECORD_FORMAT


async def test_a_record_written_after_the_step_keeps_the_level_it_is_handed(
    legacy: Path,
) -> None:
    """ADR-0401 §1:2, §3:1: the step reads old records once; a later write is not stepped."""
    store = _open(legacy)
    try:
        held = await store.get("activation:external")
        assert isinstance(held, EpisodicMemory)
        assert held.level is LOWERS_NOTHING
        assert held.processing_record is not None
        processing = held.processing_record.model_copy(update={"activation_id": "act-later"})
        await store.add(
            held.model_copy(
                update={
                    "id": "activation:later",
                    "level": Sureness.WEAK,
                    "processing_record": processing,
                }
            )
        )
    finally:
        store.close()
    store = _open(legacy)
    try:
        later = await store.get("activation:later")
    finally:
        store.close()
    assert later is not None
    assert later.level is Sureness.WEAK
