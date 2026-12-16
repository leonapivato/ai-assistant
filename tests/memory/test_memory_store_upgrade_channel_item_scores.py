"""ADR-0326 §4:2's test, for ADR-0417 §6:2: the memory store's step from 38 to 39.

An ``UnderstandingReferent`` of kind ``channel_item`` holding a text, a non-empty excerpt,
requires its ``score``, that text's (issue #4081); a later lane of the build that changes a
stored shape ships its own upgrade and test (ADR-0428 §5:2). The step
(``ai_assistant.memory._channel_item_scores_upgrade``, run by ``SqliteMemoryStore``'s open)
gives each such referent stored with none what ADR-0446 §2 gives it: the trigger's stored
score where it names an item the trigger supplied in its ``context`` (§2:1), and otherwise its
own version's score taken together with the episode's own (§2:2, §2:3). No stored episode's
score moves, and each upgraded record is one the store's write check admits (§4:2, §4:3,
§4:4's four cases); every other byte is kept (ADR-0326 §4:4).

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-channel-item-
scores.db`` was written by the build at ``7dbdcceb3``, this step's base, at its label 38,
through its own ``SqliteMemoryStore`` and never by hand-built SQL; beside it,
``memory-before-channel-item-scores.json`` is that build's export of it, written by that
code too. It holds five episodes and one memory: the owner's line work understood twice,
its first version citing a line's window message and a deleted message's marker, its second
another window message, a message the input quoted (stored alike) and a hub chat message
read with its own score, the two versions scored differently; an event's work, its window
supplied, citing a supplied item holding text, a supplied reference holding none, and an
item its trigger's context does not hold (§2:3); a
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
from ai_assistant.memory import sqlite_store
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
#: The label the file is at once opened: §6:2's step takes it to 39, and ADR-0420 §4:7's,
#: by the label alone, on to 40, and ADR-0458 §7:7's, by the label alone, on to 41 (ADR-0326
#: §4:5's chain).
_AFTER: Final = 41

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
    """The fixture is what the base wrote: its label 38, eight items holding a text and
    carrying no score, two holding none, and one hub chat message carrying its own; a re-run
    episode whose replaced version's voice its score lacks, and one written at none."""
    read_back = _read_back()
    assert read_back["written_by"] == "7dbdcceb3"
    assert _label(_BASE_FILE) == _BEFORE
    items = [one for record in read_back["export"] for _, one in _items(record)]
    unscored = sorted(one["id"] or "" for one in items if "score" not in one and one["excerpt"])
    assert unscored == [
        "",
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
    (version,) = event["processing_record"]["understanding"]
    # ADR-0446 §2:1 for the item its trigger's context supplied, none for the text-less
    # reference, and §2:3 for an item the context does not hold.
    assert [one.get("score") for _, one in _items(event)] == [
        trigger,
        None,
        _together(version["score"], event["score"]),
    ]
    assert trigger != _together(version["score"], event["score"])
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


@pytest.mark.parametrize(
    ("named", "supplied"),
    [
        pytest.param({"id": None, "source": "feed"}, True, id="its-history-item"),
        pytest.param({"id": "f-2", "source": "feed"}, True, id="the-item-it-replies-to"),
        pytest.param({"id": "f-3", "source": "feed"}, False, id="another-identifier"),
        pytest.param({"id": None, "source": "other"}, False, id="another-source"),
        pytest.param({"id": "message:4", "source": "chat"}, False, id="a-line-message"),
    ],
)
def test_an_item_its_trigger_supplied_takes_the_trigger_s_score(
    named: dict[str, Any], *, supplied: bool
) -> None:
    """ADR-0446 §2:1: a referent naming an item its stored trigger supplied in its
    ``context``, by its identifier, source and excerpt, takes the trigger's stored score;
    §2:2, §2:3: every other, its version's score taken together with the episode's, which
    is neither alone."""
    trigger = {"stamps": [{"speaker": "unknown", "sureness": None, "viewers": _ANYONE}]}
    version = {"stamps": [{"speaker": OWNER_PERSON_ID, "sureness": "weak", "viewers": _ANYONE}]}
    whole = {"stamps": [{"speaker": OWNER_PERSON_ID, "sureness": "normal", "viewers": _ANYONE}]}
    context = {
        "history": [{"item_id": None, "source": "feed", "text": "Shut."}],
        "reply_to": {"item_id": "f-2", "source": "feed", "text": "Shut."},
    }
    item = {"kind": "channel_item", "excerpt": "Shut.", **named}
    record: dict[str, Any] = {
        "score": whole,
        "processing_record": {
            "trigger": {"context": context, "score": trigger},
            "understanding": [{"score": version, "meaning_referents": [item]}],
        },
    }

    channel_item_scores_record(record)

    cited = record["processing_record"]["understanding"][0]["meaning_referents"][0]["score"]
    both = _together(version, whole)
    assert both not in (version, whole)
    assert cited == (trigger if supplied else both)


def test_an_item_whose_excerpt_differs_from_the_supplied_text_takes_the_bound() -> None:
    """ADR-0446 §2:3: an item the match cannot place, its excerpt not the supplied text's,
    takes §2:2's score."""
    trigger = {"stamps": [{"speaker": "unknown", "sureness": None, "viewers": _ANYONE}]}
    whole = {"stamps": [{"speaker": OWNER_PERSON_ID, "sureness": "normal", "viewers": _ANYONE}]}
    item: dict[str, Any] = {
        "kind": "channel_item",
        "id": None,
        "source": "feed",
        "excerpt": "Open.",
    }
    record: dict[str, Any] = {
        "score": whole,
        "processing_record": {
            "trigger": {
                "context": {"history": [{"source": "feed", "text": "Shut."}]},
                "score": trigger,
            },
            "understanding": [{"score": trigger, "meaning_referents": [item]}],
        },
    }

    channel_item_scores_record(record)

    assert item["score"] == _together(trigger, whole)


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
    """The step is taken once: a second open at the head's label rewrites nothing."""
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
        pytest.param(_EVENT, _trigger_damaged({"context": []}), id="a-context-no-object"),
        pytest.param(
            _EVENT, _trigger_damaged({"context": {"history": {}}}), id="a-history-no-list"
        ),
        pytest.param(
            _EVENT, _trigger_damaged({"context": {"history": [[]]}}), id="an-item-no-object"
        ),
        pytest.param(
            _EVENT,
            _trigger_damaged({"context": {"history": [{"text": 5}]}}),
            id="an-item-text-no-text",
        ),
        # Round 2's adversarial 1: an identifier or a source that is no text is damage,
        # refused before it is compared, and the open rolled back.
        pytest.param(
            _EVENT,
            _trigger_damaged({"context": {"history": [{"text": "x", "item_id": []}]}}),
            id="an-item-identifier-no-text",
        ),
        pytest.param(
            _EVENT,
            _trigger_damaged({"context": {"history": [{"text": "x", "source": {}}]}}),
            id="an-item-source-no-text",
        ),
        pytest.param(
            _EVENT,
            _version_damaged(
                {"meaning_referents": [{"kind": "channel_item", "id": {}, "excerpt": "x"}]}
            ),
            id="a-referent-identifier-no-text",
        ),
        pytest.param(
            _EVENT,
            _version_damaged(
                {"meaning_referents": [{"kind": "channel_item", "source": [], "excerpt": "x"}]}
            ),
            id="a-referent-source-no-text",
        ),
        # Round 3's adversarial 1: a lone surrogate a JSON escape holds is no text SQLite
        # stores, refused before the row is written.
        pytest.param(
            _EVENT,
            _version_damaged(
                {"meaning_referents": [{"kind": "channel_item", "excerpt": "\ud800"}]}
            ),
            id="an-excerpt-no-unicode",
        ),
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


def test_an_open_that_fails_otherwise_releases_the_file(
    base_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3 (round 3's adversarial 1): an open that fails with anything but a store
    error closes its connection, so its transaction is discarded and the file left as it was
    found, free for the next writer."""
    before = _rows(base_file)

    def failing(conn: sqlite3.Connection) -> int:
        conn.execute("UPDATE records SET data = 'half' WHERE id = ?", (_LINE,))
        raise RuntimeError

    monkeypatch.setattr(sqlite_store, "upgrade_channel_item_scores", failing)
    with pytest.raises(RuntimeError):
        _store(base_file)

    with contextlib.closing(sqlite3.connect(base_file, timeout=0.5)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.rollback()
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
    ADR-0446 §2's: its trigger's where the trigger's context supplied it, and otherwise its
    version's taken together with its episode's."""
    processing = record.get("processing_record")
    if not isinstance(processing, dict):
        return record
    trigger = processing["trigger"]
    context = trigger["context"]
    supplied = {
        (one.get("item_id"), one.get("source"), (one.get("text") or "")[:240])
        for one in [*context["history"], *[context["reply_to"]] * (context["reply_to"] is not None)]
    }
    versions = []
    for version in processing["understanding"]:

        def taken(one: dict[str, Any], version: dict[str, Any] = version) -> object:
            if (one.get("id"), one.get("source"), one["excerpt"]) in supplied:
                return trigger["score"]
            return _together(version["score"], record["score"])

        referents = [
            {**one, "score": taken(one)}
            if one["kind"] == "channel_item" and one["excerpt"] and "score" not in one
            else one
            for one in version["meaning_referents"]
        ]
        versions.append({**version, "meaning_referents": referents})
    return {**record, "processing_record": {**processing, "understanding": versions}}
