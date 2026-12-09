"""ADR-0326 §4:2's test, for ADR-0417 §6:2: the memory store's step from 38 to 39.

An ``UnderstandingReferent`` of kind ``channel_item`` holding a text, a non-empty excerpt,
requires its ``score``, that text's (issue #4081); a later lane of the build that changes a
stored shape ships its own upgrade and test (ADR-0428 §5:2). The step
(``ai_assistant.memory._channel_item_scores_upgrade``, run by ``SqliteMemoryStore``'s open)
gives each such referent stored with none its text's score where the store recorded it, the
trigger's in an episode whose window was supplied, and where it did not, in a hub chat's or
a line's episode, its own version's score taken together with the episode's own; each is a
score the episode already takes in as it takes that version, so no stored score moves;
every other byte is kept (ADR-0326 §4:4).

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-channel-item-
scores.db`` was written by the build at ``7dbdcceb3``, this step's base, at its label 38,
through its own ``SqliteMemoryStore`` and never by hand-built SQL; beside it,
``memory-before-channel-item-scores.json`` is that build's export of it, written by that
code too. It holds five episodes and one memory: the owner's line work understood twice,
its first version citing a line's window message and a deleted message's marker, its second
another window message, a message the input quoted (stored alike) and a hub chat message
read with its own score, the two versions scored differently; an event's work, its window
supplied, citing a supplied item holding text and a supplied reference holding none; a
line work that re-ran, whose replaced first version cites a line message with a stranger's
voice the episode, taking the second pass's say alone, does not hold; a line work that stood
at none, whose episode holds its parts' persons as Unknown; and a work that recorded no
understanding. The head opens a copy (ADR-0326 §4:2): the label moves, each text-holding
item stored with no score reads back with its score as the step gives it, no row's
``score`` column moves, every episode still holds its parts as its writes take them in, and
nothing else moves.
"""

from __future__ import annotations

import contextlib
import copy
import json
import shutil
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.errors import IncompatibleStateError, MemoryStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    EpisodicMemory,
    Score,
    holders_of,
    said_may_be_written,
    scores_together,
)
from ai_assistant.memory._channel_item_scores_upgrade import channel_item_scores_record
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.integration

#: Anyone, as a stamp's viewers are stored.
_ANYONE: Final = {"kind": "anyone", "names": []}

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 38
_AFTER: Final = 39

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "memory-before-channel-item-scores.db"
_BASE_READ_BACK: Final = _LEGACY / "memory-before-channel-item-scores.json"

#: The records the step carries, and those it leaves byte for byte.
_LINE: Final = "activation:line-understood"
_EVENT: Final = "activation:event-supplied"
_RERUN: Final = "activation:line-rerun"
_AT_NONE: Final = "activation:line-at-none"
_CARRIED: Final = frozenset({_LINE, _EVENT, _RERUN, _AT_NONE})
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
    """The fixture is what the base wrote: its label 38, seven items holding a text and
    carrying no score, two holding none, and one hub chat message carrying its own; a re-run
    episode whose replaced version's voice its score lacks, and one written at none."""
    read_back = _read_back()
    assert read_back["written_by"] == "7dbdcceb3"
    assert _label(_BASE_FILE) == _BEFORE
    items = [one for record in read_back["export"] for _, one in _items(record)]
    unscored = sorted(one["id"] or "" for one in items if "score" not in one and one["excerpt"])
    assert unscored == [
        "",
        "message:2",
        "message:3",
        "message:4",
        "message:7",
        "message:8",
        "message:9",
    ]
    assert sorted(one["id"] for one in items if not one["excerpt"]) == ["item-9", "message:5"]
    assert [one["id"] for one in items if "score" in one] == ["message:6"]
    assert set(_rows(_BASE_FILE)) == {one["id"] for one in read_back["export"]}
    by_id = {one["id"]: one for one in read_back["export"]}
    rerun = by_id[_RERUN]
    assert rerun["processing_record"]["rerun"]["replaced"] == 1
    replaced = _score(rerun["processing_record"]["understanding"][0]["score"])
    assert UNKNOWN in holders_of(replaced)
    assert UNKNOWN not in holders_of(_score(rerun["score"]))
    at_none = by_id[_AT_NONE]
    weak = _score(at_none["processing_record"]["understanding"][0]["score"])
    assert not set(weak.stamps) <= set(_score(at_none["score"]).stamps)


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


async def test_each_item_reads_back_with_its_texts_score_or_its_versions_and_episodes(
    base_file: Path,
) -> None:
    """§6:2: each text-holding item stored with none carries its trigger's score in an
    episode whose window was supplied, and in a line's episode its own version's score taken
    together with the episode's; one holding no text stays with none, and one carrying a
    score keeps it. Every other value reads back as the base exported it."""
    read_back = {one["id"]: one for one in _read_back()["export"]}
    store = _store(base_file)
    try:
        exported = {one.id: one for one in await store.export()}
    finally:
        store.close()
    assert set(exported) == set(read_back)
    for ident, record in exported.items():
        assert record.model_dump(mode="json") == _carried(read_back[ident]), ident
    line = exported[_LINE].model_dump(mode="json")
    versions = {one["version"]: one["score"] for one in line["processing_record"]["understanding"]}
    assert versions[1] != versions[2]
    carried = {one["id"]: (number, one.get("score")) for number, one in _items(line)}
    assert carried["message:7"] == (1, _together(versions[1], line["score"]))
    # A window message and a message the input quoted, stored alike, take the same.
    assert (
        carried["message:8"] == carried["message:4"] == (2, _together(versions[2], line["score"]))
    )
    assert carried["message:5"] == (1, None)
    stored = read_back[_LINE]["processing_record"]["understanding"][1]["meaning_referents"]
    assert carried["message:6"][1] == stored[2]["score"]
    event = exported[_EVENT].model_dump(mode="json")
    trigger = event["processing_record"]["trigger"]["score"]
    assert trigger != event["score"]
    assert [one.get("score") for _, one in _items(event)] == [trigger, None]
    # The re-run's replaced version's item holds the stranger's voice its run was shown,
    # which the episode's score lacks; the at-none episode's item, the owner's weak stamp the
    # episode holds only as Unknown.
    rerun = exported[_RERUN].model_dump(mode="json")
    (replaced, _), (kept, _) = [(one["score"], number) for number, one in _items(rerun)]
    assert UNKNOWN in holders_of(_score(replaced))
    assert set(_score(rerun["score"]).stamps) < set(_score(replaced).stamps)
    assert set(_score(rerun["score"]).stamps) == set(_score(kept).stamps)
    at_none = exported[_AT_NONE].model_dump(mode="json")
    ((_, item),) = _items(at_none)
    weak = _score(at_none["processing_record"]["understanding"][0]["score"])
    assert set(weak.stamps) < set(_score(item["score"]).stamps)


def test_a_supplied_item_takes_its_trigger_s_score_not_its_version_s() -> None:
    """In an episode whose window was supplied, the item's text came with the trigger, so
    the trigger's score is the text's own, whichever version cites it; in a line's or the
    hub chat's episode the version's score taken together with the episode's, the text's own
    never having been kept."""
    trigger = {"stamps": [{"speaker": "unknown", "sureness": None, "viewers": _ANYONE}]}
    version = {"stamps": [{"speaker": OWNER_PERSON_ID, "sureness": "weak", "viewers": _ANYONE}]}
    whole = {"stamps": [{"speaker": OWNER_PERSON_ID, "sureness": "normal", "viewers": _ANYONE}]}
    both = _together(version, whole)

    def episode(channel_type: str) -> dict[str, object]:
        item = {"kind": "channel_item", "id": None, "source": "feed", "excerpt": "Shut."}
        return {
            "score": whole,
            "processing_record": {
                "trigger": {"channel": {"channel_type": channel_type}, "score": trigger},
                "understanding": [{"score": version, "meaning_referents": [item]}],
            },
        }

    def cited(record: dict[str, Any]) -> object:
        return record["processing_record"]["understanding"][0]["meaning_referents"][0]["score"]

    assert cited(channel_item_scores_record(episode("informational_event"))) == trigger
    assert cited(channel_item_scores_record(episode("task_scheduler"))) == trigger
    assert cited(channel_item_scores_record(episode("telegram"))) == both
    assert cited(channel_item_scores_record(episode("conversation"))) == both
    assert both not in (version, whole)


async def test_no_stored_episodes_score_moves(base_file: Path) -> None:
    """Each item takes a score its episode already takes in as it takes that version: every
    episode reads back with the score the base stored, and still holds its parts as its
    writes take them in (``said_may_be_written``: a re-run's replaced version and its items
    left out, a person held as Unknown while the work stood at none; ADR-0417 §4:13,
    ADR-0434)."""
    read_back = {one["id"]: one for one in _read_back()["export"]}
    store = _store(base_file)
    try:
        exported = await store.export()
    finally:
        store.close()
    episodes = [one for one in exported if isinstance(one, EpisodicMemory)]
    assert len(episodes) == 5
    for record in episodes:
        assert record.score.model_dump(mode="json") == read_back[record.id]["score"]
        assert said_may_be_written(record), record.id


def test_the_base_file_reopens_as_it_is(base_file: Path) -> None:
    """The step is taken once: a second open at 39 rewrites nothing."""
    _store(base_file).close()
    upgraded = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == upgraded


def _version_damaged(value: dict[str, Any]) -> Callable[[dict[str, Any]], None]:
    return lambda record: record["processing_record"]["understanding"][0].update(value)


def _trigger_damaged(value: dict[str, Any]) -> Callable[[dict[str, Any]], None]:
    return lambda record: record["processing_record"]["trigger"].update(value)


def _episode_damaged(value: object) -> Callable[[dict[str, Any]], None]:
    return lambda record: record.update({"score": value})


@pytest.mark.parametrize(
    ("ident", "damage"),
    [
        pytest.param(_EVENT, _version_damaged({"meaning_referents": {}}), id="referents-no-list"),
        pytest.param(_EVENT, _version_damaged({"meaning_referents": [[]]}), id="no-object"),
        pytest.param(
            _EVENT,
            _version_damaged({"meaning_referents": [{"kind": "channel_item", "excerpt": 5}]}),
            id="an-excerpt-no-text",
        ),
        pytest.param(_EVENT, _trigger_damaged({"channel": None}), id="a-trigger-on-no-channel"),
        pytest.param(_EVENT, _trigger_damaged({"score": None}), id="a-trigger-with-no-score"),
        # Round 1's adversarial 1: a score this build would not read back is damage.
        pytest.param(
            _EVENT, _trigger_damaged({"score": {"stamps": []}}), id="a-trigger-score-no-stamp"
        ),
        pytest.param(
            _EVENT,
            _trigger_damaged({"score": {"stamps": [{"speaker": 5}]}}),
            id="a-trigger-score-malformed",
        ),
        pytest.param(_LINE, _episode_damaged(None), id="an-episode-with-no-score"),
        pytest.param(
            _LINE, _episode_damaged({"stamps": []}), id="an-episode-score-holding-no-stamp"
        ),
        pytest.param(_LINE, _version_damaged({"score": None}), id="a-version-with-no-score"),
        pytest.param(
            _LINE,
            _version_damaged({"score": {"stamps": [{"speaker": 5}]}}),
            id="a-version-score-malformed",
        ),
    ],
)
def test_a_damaged_episode_is_refused_and_the_open_rolled_back(
    base_file: Path, ident: str, damage: Callable[[dict[str, Any]], None]
) -> None:
    """ADR-0326 §5:1, §4:3: refused as damage, and the file left exactly as it was found,
    its label 38 and every row as it was."""
    with contextlib.closing(sqlite3.connect(base_file)) as conn:
        (data,) = conn.execute("SELECT data FROM records WHERE id = ?", (ident,)).fetchone()
        record = json.loads(data)
        damage(record)
        conn.execute(
            "UPDATE records SET data = ? WHERE id = ?",
            (json.dumps(record, separators=(",", ":")), ident),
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


def _score(stored: object) -> Score:
    return Score.model_validate(stored)


def _together(one: object, other: object) -> dict[str, Any]:
    """Two stored scores taken together, as stored."""
    return scores_together(_score(one), _score(other)).model_dump(mode="json")


def _carried(record: dict[str, Any]) -> dict[str, Any]:
    """``record`` as the base exported it, each text-holding item stored with no score given
    its trigger's score in an event's episode, and its version's taken together with its
    episode's in a line's."""
    processing = record.get("processing_record")
    if not isinstance(processing, dict):
        return record
    line = processing["trigger"]["channel"]["channel_type"] in {"telegram", "conversation"}
    versions = []
    for version in processing["understanding"]:
        taken = (
            _together(version["score"], record["score"]) if line else processing["trigger"]["score"]
        )
        referents = [
            {**one, "score": taken}
            if one["kind"] == "channel_item" and one["excerpt"] and "score" not in one
            else one
            for one in version["meaning_referents"]
        ]
        versions.append({**version, "meaning_referents": referents})
    return {**record, "processing_record": {**processing, "understanding": versions}}
