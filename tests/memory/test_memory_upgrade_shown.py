"""ADR-0326 §4:2's test, for ADR-0394 §3:2's and §4:6's record: a file the previous release wrote.

``tests/memory/legacy/memory-before-adr-0394.db`` was written by the previous release's own
``SqliteMemoryStore`` (the build at ``7636ed79a``, through its public ``add``, at the label
``30``), never by hand-built SQL, with an eight-dimension hashing embedder and invented
data: an ended episode with two understanding versions, both recall runs, two rounds and a
digest; an **open** episode, as a hub stopped mid-activation leaves it, with one version,
recall and one round; and a memory.

No run that build wrote holds ``shown`` and no processing record ``rerun``, and every one
this build writes carries them, ``null`` where unset: a build at 30 would refuse them as
extra on the read, which is why the label moves (ADR-0326 §2:3, §5:3; ADR-0394 §9). The
head opens a copy and must upgrade it in place by the label alone: never refuse it (§5:1),
drop nothing and rewrite nothing (§4:4), and read every record back whole with each new
field unset (ADR-0394 §3:3, §4:6). The open episode then takes a round with its shown and a
re-run through the upgraded file, and the previous release, which serves 12 to 30, refuses
the file (§5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
from memory_home_carry import unsaid, unsaid_json

from ai_assistant.core.errors import IncompatibleStateError
from ai_assistant.core.types import (
    ActivationRerun,
    EpisodeProcessingRecord,
    EpisodicMemory,
    MemoryRecord,
    PeopleSet,
    PlanningRound,
    SightMode,
)
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory._episode_format import (
    MEMORY_RECORD_FORMAT,
    MEMORY_RECORD_FORMATS,
    SCORED_RECORD_FORMAT,
    SHOWN_RECORD_FORMAT,
    inspect_existing,
)
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "memory-before-adr-0394.db"

#: The instant the head opens the file at: three hours after the previous release wrote it.
_NOW: Final = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)

_ENDED: Final = "activation:ended"
_OPEN: Final = "activation:open"
_IDS: Final = {_ENDED, _OPEN, "mem-dentist"}


def _raw_rows(path: Path) -> dict[str, tuple[object, ...]]:
    """Every row's columns, read out of band."""
    with sqlite3.connect(path) as conn:
        return {
            str(row[0]): tuple(row[1:])
            for row in conn.execute(
                "SELECT id, rowid, kind, data, revision, is_open, home_kind, home_id, band "
                "FROM records"
            )
        }


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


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


async def _exported(path: Path) -> dict[str, MemoryRecord]:
    store = _open(path)
    try:
        return {record.id: record for record in await store.export()}
    finally:
        store.close()


def _processing(record: MemoryRecord | None) -> EpisodeProcessingRecord:
    assert isinstance(record, EpisodicMemory)
    assert record.processing_record is not None
    return record.processing_record


def _runs(processing: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        *processing.get("understanding", ()),
        *processing.get("rounds", ()),
        *processing.get("digests", ()),
    ]


def test_the_fixture_is_what_the_previous_release_wrote() -> None:
    """The file is at 30, and no run or processing record it holds carries the fields."""
    assert _label(_FIXTURE) == SCORED_RECORD_FORMAT
    rows = _raw_rows(_FIXTURE)
    assert set(rows) == _IDS
    runs = 0
    for record_id in (_ENDED, _OPEN):
        processing = json.loads(str(rows[record_id][2]))["processing_record"]
        assert "rerun" not in processing
        for run in _runs(processing):
            assert "shown" not in run
            runs += 1
    assert runs == 7
    assert rows[_OPEN][4] == 1


async def test_the_file_is_upgraded_in_place_by_its_label_alone(legacy: Path) -> None:
    """ADR-0326 §4:1, §4:4: the label advances and no stored byte of any row moves."""
    before = _raw_rows(legacy)

    exported = await _exported(legacy)

    assert _label(legacy) == MEMORY_RECORD_FORMAT
    assert set(exported) == _IDS
    # The chain on to ADR-0395 §4:5 writes each row's say and level, which their own test
    # holds; less those, no byte moves.
    after = _raw_rows(legacy)
    assert {key: (*row[:2], unsaid_json(str(row[2])), *row[3:]) for key, row in after.items()} == (
        before
    )


async def test_every_record_reads_back_whole_with_every_new_field_unset(legacy: Path) -> None:
    """ADR-0394 §3:3, §4:6: each run reads back with no shown, each processing record with
    no re-run, and every other field as it was written (ADR-0326 §4:2)."""
    before = _raw_rows(legacy)

    exported = await _exported(legacy)

    for record_id, row in before.items():
        record = exported[record_id]
        stored: dict[str, Any] = json.loads(str(row[2]))
        stored.pop("revision", None)
        read = unsaid(record.model_dump(mode="json", exclude={"revision"}))
        processing = read.get("processing_record")
        if processing is not None:
            assert processing.pop("rerun") is None
            for run in _runs(processing):
                assert run.pop("shown") is None
        assert read == stored, record_id
    ended = _processing(exported[_ENDED])
    assert (len(ended.understanding), len(ended.rounds), len(ended.digests)) == (2, 2, 1)
    assert ended.recall is not None
    assert ended.recall_second_run is not None
    assert _processing(exported[_OPEN]).is_open


async def test_the_open_episode_takes_a_shown_and_a_rerun_through_the_upgraded_file(
    legacy: Path,
) -> None:
    """ADR-0286 §3, as ADR-0394 §8 adds to it: an episode the old build opened is extended
    by a round carrying its shown and by its re-run, and both read back."""
    store = _open(legacy)
    try:
        held = await store.get(_OPEN)
        assert isinstance(held, EpisodicMemory)
        record = _processing(held)
        assert record.recall is not None
        later = PlanningRound(
            id="r2", follows="r1", recorded_at=_NOW, text="Nothing today.", shown=PeopleSet.owner()
        )
        extended = held.model_copy(
            update={
                "processing_record": EpisodeProcessingRecord.model_validate(
                    {
                        **dict(record),
                        "rounds": (*record.rounds, later),
                        "rerun": ActivationRerun(recall=record.recall, replaced=1),
                    }
                )
            }
        )
        await store.add(extended)
        written = await store.get(_OPEN)
    finally:
        store.close()

    processing = _processing(written)
    assert processing.rounds[-1].shown == PeopleSet.owner()
    assert processing.rerun == ActivationRerun(recall=record.recall, replaced=1)
    assert (await _exported(legacy))[_OPEN] == written


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """The upgrade runs once: a file already at the new label is not upgraded again."""
    await _exported(legacy)
    once = (_label(legacy), _raw_rows(legacy))

    await _exported(legacy)

    assert (_label(legacy), _raw_rows(legacy)) == once


def test_a_fresh_store_is_written_at_the_new_label(tmp_path: Path) -> None:
    path = tmp_path / "memory.db"
    _open(path).close()
    assert _label(path) == SHOWN_RECORD_FORMAT + 1 == SCORED_RECORD_FORMAT + 2


async def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release opens 12 to 30, so it refuses the file at 31."""
    await _exported(legacy)

    with pytest.raises(IncompatibleStateError):
        inspect_existing(str(legacy), accepted=MEMORY_RECORD_FORMATS - {MEMORY_RECORD_FORMAT})
