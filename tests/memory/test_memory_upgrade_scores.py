"""ADR-0326 §4:2's test, for ADR-0393 §4:6's upgrade: a file the previous release wrote.

``tests/memory/legacy/memory-before-adr-0393.db`` was written by the previous release's own
``SqliteMemoryStore`` (the build at ``2db70e693``, at the label ``29``), never by hand-built
SQL, with an eight-dimension hashing embedder and invented data: that build opened a copy
of ``memory-before-home-columns.db``, upgrading it in place to 29, and then stored through
its public ``add`` five memories and two episodes placed as that build placed them: one
guarded (reach ``owner`` by the owner's act), one unguarded (reach ``anyone`` by the
owner's act), one a model proposed, one the derivation narrowed with its instant and one
without, an episode the derivation narrowed, and an episode of the shared things the
owner guarded. Beside them are the earlier file's records, every one reach ``anyone``
with no setter but the open episode.

The head opens a copy and upgrades it in place: never refuse it (§5:1), drop nothing
(§4:4), and write the home's people as every record's score, with the setter and instant
it had where its reach was ``owner`` and set by derivation with no instant otherwise, so
no record from before is anyone's (ADR-0393 §4:6); every episode's inputs take the home's
people as their label and its processing record as its floor, with no mark (§5, §8:1).
The previous release, which serves 12 to 29, refuses the upgraded file (§5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pytest
from memory_home_carry import scored_json, unsaid, unsaid_json

from ai_assistant.core.errors import IncompatibleStateError, MemoryStoreError
from ai_assistant.core.types import (
    EpisodicMemory,
    MemoryRecord,
    PeopleSet,
    Placement,
    PlacementSetter,
    SightMode,
)
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory._episode_format import (
    HOME_COLUMNS_RECORD_FORMAT,
    MEMORY_RECORD_FORMAT,
    MEMORY_RECORD_FORMATS,
    SCORE_RESERVED_NAMES,
    inspect_existing,
)
from ai_assistant.memory._says_upgrade import provisional_said
from ai_assistant.memory._scores_upgrade import scored_record
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "memory-before-adr-0393.db"

#: The instant the head opens the file at.
_NOW: Final = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)

_OWNER: Final = PeopleSet.owner()


def _at(hour: int) -> datetime:
    return datetime(2026, 11, 28, hour, 0, tzinfo=UTC)


#: The records the previous release placed narrower than anyone, or by an act, and the
#: score each must carry after: the setter and instant kept where the reach was ``owner``.
_KEPT: Final[dict[str, Placement]] = {
    "mem-guarded": Placement(reach=_OWNER, set_by=PlacementSetter.OWNER_ACT, set_at=_at(1)),
    "mem-proposed": Placement(reach=_OWNER, set_by=PlacementSetter.PROPOSED, set_at=_at(3)),
    "mem-derived": Placement(reach=_OWNER, set_by=PlacementSetter.DERIVED, set_at=_at(4)),
    "mem-untimed": Placement(reach=_OWNER, set_by=PlacementSetter.DERIVED),
    "mem-chat-derived": Placement(reach=_OWNER, set_by=PlacementSetter.DERIVED, set_at=_at(5)),
    "mem-shared-guarded": Placement(reach=_OWNER, set_by=PlacementSetter.OWNER_ACT, set_at=_at(6)),
    "mem-open": Placement(
        reach=_OWNER,
        set_by=PlacementSetter.DERIVED,
        set_at=datetime(2026, 11, 23, 9, 50, tzinfo=UTC),
    ),
}

#: The home's people, set by derivation with no instant: what every other record takes.
_DERIVED: Final = Placement(reach=_OWNER, set_by=PlacementSetter.DERIVED)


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


def _rows(path: Path) -> dict[str, tuple[object, ...]]:
    """Every row's columns, read out of band, its blob less ADR-0395 §4:5's say and level.

    The chain on writes those, which :mod:`test_memory_upgrade_says` holds.
    """
    with sqlite3.connect(path) as conn:
        return {
            str(row[0]): (*row[1:3], unsaid_json(str(row[3])), *row[4:])
            for row in conn.execute(
                "SELECT id, rowid, kind, data, revision, home_kind, home_id, band FROM records"
            )
        }


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def test_the_fixture_is_what_the_previous_release_wrote() -> None:
    """The file is at 29, and holds each placement the previous release could write."""
    assert _label(_FIXTURE) == HOME_COLUMNS_RECORD_FORMAT
    placements = {key: json.loads(str(row[2]))["placement"] for key, row in _rows(_FIXTURE).items()}
    assert placements["mem-guarded"]["reach"] == "owner"
    assert placements["mem-unguarded"] == {
        "reach": "anyone",
        "set_by": "owner_act",
        "set_at": "2026-11-28T02:00:00Z",
    }
    assert placements["mem-chat"] == {"reach": "anyone", "set_by": None, "set_at": None}
    assert {one["reach"] for one in placements.values()} == {"anyone", "owner"}


async def test_every_record_takes_its_home_s_people_and_none_is_anyone(legacy: Path) -> None:
    """ADR-0393 §4:6: the setter and instant kept where the reach was ``owner``; set by
    derivation with no instant otherwise, the unguarded memory among them."""
    before = _rows(legacy)

    exported = await _exported(legacy)

    assert set(exported) == set(before)
    for record_id, record in exported.items():
        assert record.placement == _KEPT.get(record_id, _DERIVED), record_id
        assert not record.placement.reach.is_anyone
    assert exported["mem-unguarded"].placement == _DERIVED


async def test_every_episode_s_inputs_take_the_home_s_people_and_no_mark(legacy: Path) -> None:
    """§5:2, §5:3, §8:1: the trigger's and each joined input's label, the floor, no mark."""
    exported = await _exported(legacy)

    episodes = [
        one
        for one in exported.values()
        if isinstance(one, EpisodicMemory) and one.processing_record is not None
    ]
    assert episodes
    assert any(one.processing_record and one.processing_record.joined for one in episodes)
    for episode in episodes:
        processing = episode.processing_record
        assert processing is not None
        assert processing.trigger.labels == (_OWNER,)
        assert all(one.labels == (_OWNER,) for one in processing.joined)
        assert (processing.floor, processing.mark) == (_OWNER, None)


async def test_the_upgrade_writes_the_score_and_moves_nothing_else(legacy: Path) -> None:
    """ADR-0326 §4:4: each row keeps every other column, its revision and its home; its
    record changes by the score and the inputs' fields alone, and nothing is dropped."""
    before = _rows(legacy)

    await _exported(legacy)

    after = _rows(legacy)
    assert set(after) == set(before)
    for record_id, row in before.items():
        assert after[record_id][:2] == row[:2], record_id
        assert after[record_id][3:] == row[3:], record_id
        assert after[record_id][2] == scored_json(str(row[2])), record_id
    assert _label(legacy) == MEMORY_RECORD_FORMAT


async def test_every_record_reads_back_whole(legacy: Path) -> None:
    """ADR-0326 §4:2: every record decodes, by each read that gives one back, as the
    store's decoder reads its scored row."""
    before = _rows(legacy)
    store = _open(legacy)
    try:
        exported = {record.id: record for record in await store.export()}
        fetched = await store.get_many(sorted(before))
    finally:
        store.close()

    for record_id, row in before.items():
        # ADR-0395 §4:5's say and level, held by their own test: given so the row decodes,
        # and left out of the comparison.
        held = json.loads(scored_json(str(row[2])))
        assert provisional_said(held)
        stored = SqliteMemoryStore._decode(json.dumps(held))
        assert exported[record_id].revision == row[3]
        assert unsaid(exported[record_id].model_dump(mode="json", exclude={"revision"})) == (
            unsaid(stored.model_dump(mode="json", exclude={"revision"}))
        )
        assert fetched[record_id] == exported[record_id]


async def test_the_reserved_names_are_filled_beside_each_score_and_label_alone(
    legacy: Path,
) -> None:
    """§8:1 reserved the say and the level beside each score and label, and ADR-0395 §4:5
    fills them in this store: on each record, its trigger and each joined input, and on no
    score and no processing record."""
    await _exported(legacy)

    with sqlite3.connect(legacy) as conn:
        blobs = [str(data) for (data,) in conn.execute("SELECT data FROM records")]
    for blob in blobs:
        record = json.loads(blob)
        filled = [record]
        unfilled = [record["placement"]]
        processing = record.get("processing_record")
        if processing is not None:
            filled.extend([processing["trigger"], *processing["joined"]])
            unfilled.append(processing)
        for holder in filled:
            assert set(SCORE_RESERVED_NAMES) <= set(holder)
        for holder in unfilled:
            assert not set(SCORE_RESERVED_NAMES) & set(holder)


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """The upgrade runs once: a file already at the new label is not upgraded again."""
    await _exported(legacy)
    once = (_label(legacy), _rows(legacy))

    await _exported(legacy)

    assert (_label(legacy), _rows(legacy)) == once


async def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release opens 12 to 29, so it refuses the file at 30."""
    await _exported(legacy)

    with pytest.raises(IncompatibleStateError):
        inspect_existing(str(legacy), accepted=MEMORY_RECORD_FORMATS - {MEMORY_RECORD_FORMAT})


@pytest.mark.parametrize(
    "payload",
    [
        '\'{"not": "a record"\'',
        "json_set(data, '$.processing_record.joined', 1)",
        "json_set(data, '$.processing_record.trigger', 'gone')",
        'json_set(data, \'$.placement\', json(\'{"reach": "owner", "set_by": "proposed"}\'))',
        "json_set(data, '$.placement', json('[]'))",
        "json_set(data, '$.placement', json('{\"reach\": \"everyone\"}'))",
        'json_set(data, \'$.placement\', json(\'{"reach": "owner", "set_by": null}\'))',
        "json_set(data, '$.placement', json('null'))",
    ],
    ids=[
        "not-json",
        "joined-not-a-list",
        "trigger-not-an-object",
        "a-state-no-build-wrote",
        "placement-not-an-object",
        "an-unknown-reach",
        "owner-with-no-setter",
        "placement-null",
    ],
)
async def test_a_row_no_build_wrote_is_kept_as_it_was_and_the_rest_are_scored(
    legacy: Path, payload: str
) -> None:
    """ADR-0326 §4:4: a row whose record no build wrote is left exactly as it was, for the
    decoder to refuse as before, and the upgrade does not fail on it."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            f"UPDATE records SET data = {payload} WHERE id = 'mem-line'"  # noqa: S608 — module literals
        )
    before = _rows(legacy)

    _open(legacy).close()

    after = _rows(legacy)
    assert after["mem-line"] == before["mem-line"]
    assert after["mem-chat"][2] == scored_json(str(before["mem-chat"][2]))
    assert _label(legacy) == MEMORY_RECORD_FORMAT


async def test_an_upgrade_failing_part_way_leaves_the_file_as_it_found_it(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure in a later page of the score's rewrite rolls back every
    row an earlier page rewrote and the label, and the file is not left locked."""
    from ai_assistant.memory import sqlite_store  # noqa: PLC0415 — the seam patched

    monkeypatch.setattr(sqlite_store, "_BACKFILL_CHUNK", 2)
    seen: list[str] = []

    def failing(record: dict[str, object]) -> bool:
        seen.append(str(record.get("id")))
        if len(seen) > 4:
            msg = "the upgrade failed part-way"
            raise MemoryStoreError(msg)
        return scored_record(record)

    monkeypatch.setattr(sqlite_store, "scored_record", failing)
    before = (_label(legacy), _rows(legacy))

    with pytest.raises(MemoryStoreError, match="part-way"):
        _open(legacy)

    assert (_label(legacy), _rows(legacy)) == before
    with sqlite3.connect(legacy, timeout=0) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.rollback()
