"""ADR-0326 §4:2's test, for ADR-0417 §6:2: the memory store's step from 38 to 39.

An ``UnderstandingReferent`` of kind ``channel_item`` holding a text, a non-empty excerpt,
requires its ``score``, that text's (issue #4081); a later lane of the build that changes a
stored shape ships its own upgrade and test (ADR-0428 §5:2). The step
(``ai_assistant.memory._channel_item_scores_upgrade``, run by ``SqliteMemoryStore``'s open)
gives each such referent stored with none its own understanding version's score, already a
part the episode's score takes in, so no stored score moves; every other byte is kept
(ADR-0326 §4:4).

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-channel-item-
scores.db`` was written by the build at ``7dbdcceb3``, this step's base, at its label 38,
through its own ``SqliteMemoryStore`` and never by hand-built SQL; beside it,
``memory-before-channel-item-scores.json`` is that build's export of it, written by that
code too. It holds three episodes and one memory: the owner's line work understood twice,
its first version citing a line's message and a deleted message's marker, its second
another line's message and a hub chat message read with its own score, the two versions
scored differently; an event's work citing a supplied item holding text and a supplied
reference holding none; and a work that recorded no understanding. The head opens a copy
(ADR-0326 §4:2): the label moves, each text-holding item stored with no score reads back
with its own version's, and nothing else moves.
"""

from __future__ import annotations

import contextlib
import copy
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.errors import IncompatibleStateError, MemoryStoreError
from ai_assistant.core.types import (
    EpisodicMemory,
    episode_part_scores,
    holds_its_parts,
    said_may_be_written,
)
from ai_assistant.memory._channel_item_scores_upgrade import channel_item_scores_record
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 38
_AFTER: Final = 39

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "memory-before-channel-item-scores.db"
_BASE_READ_BACK: Final = _LEGACY / "memory-before-channel-item-scores.json"

#: The records the step carries, and those it leaves byte for byte.
_CARRIED: Final = frozenset({"activation:line-understood", "activation:event-supplied"})
_KEPT: Final = frozenset({"activation:chat-not-understood", "mem-kept"})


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


def _scores(path: Path) -> dict[str, str]:
    """Every record's ``score`` column by id, read out of band."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            str(ident): str(score)
            for ident, score in conn.execute("SELECT id, score FROM records").fetchall()
        }


def _read_back() -> dict[str, Any]:
    document = json.loads(_BASE_READ_BACK.read_text())
    assert isinstance(document, dict)
    return document


def _items(record: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    """Each channel item a record's versions cite, with its version's number."""
    processing = record.get("processing_record") or {}
    return [
        (version["version"], referent)
        for version in processing.get("understanding", [])
        for referent in version["meaning_referents"]
        if referent["kind"] == "channel_item"
    ]


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "memory.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 38, three items holding a text and
    carrying no score, two holding none, and one hub chat message carrying its own."""
    read_back = _read_back()
    assert read_back["written_by"] == "7dbdcceb3"
    assert _label(_BASE_FILE) == _BEFORE
    items = [one for record in read_back["export"] for _, one in _items(record)]
    unscored = sorted(one["excerpt"] for one in items if "score" not in one)
    assert unscored == ["", "", "Can we do Saturday?", "Eight works.", "The park closes at six."]
    assert [one["id"] for one in items if "score" in one] == ["message:6"]
    assert set(_rows(_BASE_FILE)) == {one["id"] for one in read_back["export"]}


def test_a_base_episode_holding_such_an_item_no_longer_validates() -> None:
    """§6:2: the step is owed, each carried episode being one this build refuses as stored."""
    for base in _read_back()["export"]:
        if base["id"] in _CARRIED:
            with pytest.raises(ValidationError, match="channel item holding a text"):
                EpisodicMemory.model_validate(base)
        elif base["kind"] == "episodic":
            EpisodicMemory.model_validate(base)


def test_the_step_moves_the_label_and_carries_only_what_it_names(base_file: Path) -> None:
    """§4:4: the label moves; the records citing no such item are kept byte for byte, and
    no row's ``score`` column moves."""
    before = _rows(base_file)
    scores = _scores(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    after = _rows(base_file)
    assert {key: after[key] for key in _KEPT} == {key: before[key] for key in _KEPT}
    assert all(after[key] != before[key] for key in _CARRIED)
    assert _scores(base_file) == scores


async def test_each_item_reads_back_with_its_own_versions_score(base_file: Path) -> None:
    """§6:2: each text-holding item stored with none carries its own version's score; one
    holding no text stays with none, and one carrying a score keeps it. Every other value
    reads back as the base exported it."""
    read_back = {one["id"]: one for one in _read_back()["export"]}
    store = _store(base_file)
    try:
        exported = {one.id: one for one in await store.export()}
    finally:
        store.close()
    assert set(exported) == set(read_back)
    for ident, record in exported.items():
        assert record.model_dump(mode="json") == _carried(read_back[ident]), ident
    line = exported["activation:line-understood"].model_dump(mode="json")
    versions = {one["version"]: one["score"] for one in line["processing_record"]["understanding"]}
    assert versions[1] != versions[2]
    carried = {one["id"]: (number, one.get("score")) for number, one in _items(line)}
    assert carried["message:7"] == (1, versions[1])
    assert carried["message:8"] == (2, versions[2])
    assert carried["message:5"] == (1, None)
    assert (
        carried["message:6"][1]
        == read_back["activation:line-understood"]["processing_record"]["understanding"][1][
            "meaning_referents"
        ][1]["score"]
    )
    event = exported["activation:event-supplied"].model_dump(mode="json")
    (version,) = event["processing_record"]["understanding"]
    assert [one.get("score") for _, one in _items(event)] == [version["score"], None]


async def test_no_stored_episodes_score_moves(base_file: Path) -> None:
    """The step gives each item a score its episode's already held: every episode reads back
    with the score the base stored, which holds each part's stamps, and may be written."""
    read_back = {one["id"]: one for one in _read_back()["export"]}
    store = _store(base_file)
    try:
        exported = await store.export()
    finally:
        store.close()
    episodes = [one for one in exported if isinstance(one, EpisodicMemory)]
    assert len(episodes) == 3
    for record in episodes:
        assert record.score.model_dump(mode="json") == read_back[record.id]["score"]
        assert record.processing_record is not None
        assert holds_its_parts(record.score, episode_part_scores(record.processing_record))
        assert said_may_be_written(record)


def test_the_base_file_reopens_as_it_is(base_file: Path) -> None:
    """The step is taken once: a second open at 39 rewrites nothing."""
    _store(base_file).close()
    upgraded = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == upgraded


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param({"score": None}, id="a-version-with-no-score"),
        # Round 1's adversarial 1: a score this build would not read back is damage.
        pytest.param({"score": {"stamps": []}}, id="a-score-holding-no-stamp"),
        pytest.param({"score": {"stamps": [{"speaker": 5}]}}, id="a-malformed-stamp"),
        pytest.param({"meaning_referents": {}}, id="referents-no-list"),
        pytest.param({"meaning_referents": [[]]}, id="a-referent-no-object"),
        pytest.param(
            {"meaning_referents": [{"kind": "channel_item", "excerpt": 5}]},
            id="an-excerpt-no-text",
        ),
    ],
)
def test_a_damaged_episode_is_refused_and_the_open_rolled_back(
    base_file: Path, damage: dict[str, Any]
) -> None:
    """ADR-0326 §5:1, §4:3: refused as damage, and the file left exactly as it was found,
    its label 38 and every row as it was."""
    with contextlib.closing(sqlite3.connect(base_file)) as conn:
        (data,) = conn.execute(
            "SELECT data FROM records WHERE id = 'activation:event-supplied'"
        ).fetchone()
        record = json.loads(data)
        record["processing_record"]["understanding"][0].update(damage)
        conn.execute(
            "UPDATE records SET data = ? WHERE id = 'activation:event-supplied'",
            (json.dumps(record, separators=(",", ":")),),
        )
        conn.commit()
    before = _rows(base_file)

    with pytest.raises(MemoryStoreError):
        _store(base_file)

    assert _label(base_file) == _BEFORE
    assert _rows(base_file) == before


def test_a_record_that_is_no_episode_is_left_untouched() -> None:
    """A memory, and an episode recording no processing, are carried as they are."""
    held: dict[str, object] = {"kind": "memory", "content": "x"}
    assert channel_item_scores_record(copy.deepcopy(held)) == held
    episode: dict[str, object] = {"kind": "episodic", "processing_record": None}
    assert channel_item_scores_record(copy.deepcopy(episode)) == episode


def test_a_file_past_this_builds_label_is_refused(base_file: Path) -> None:
    """ADR-0326 §5:3: no build opens a file whose label is newer than its own."""
    with contextlib.closing(sqlite3.connect(base_file)) as conn, conn:
        conn.execute("UPDATE episode_record_format SET version = ?", (_AFTER + 1,))
    before = base_file.read_bytes()

    with pytest.raises(IncompatibleStateError):
        _store(base_file)

    assert base_file.read_bytes() == before


def _carried(record: dict[str, Any]) -> dict[str, Any]:
    """``record`` as the base exported it, each text-holding item given its version's score."""
    processing = record.get("processing_record")
    if not isinstance(processing, dict):
        return record
    versions = []
    for version in processing["understanding"]:
        referents = [
            {**one, "score": version["score"]}
            if one["kind"] == "channel_item" and one["excerpt"] and "score" not in one
            else one
            for one in version["meaning_referents"]
        ]
        versions.append({**version, "meaning_referents": referents})
    return {**record, "processing_record": {**processing, "understanding": versions}}
