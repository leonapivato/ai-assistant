"""ADR-0326 §4:2's test, for ADR-0401's step under ADR-0407 §11: a story store file as the live
build wrote it.

``tests/memory/legacy/stories-before-adr-0401.db`` was written by a released build's own
``SqliteStoryStore`` (the build at ``8424e7e1e``, at schema version 9, whose ``memory/`` and
``core/`` are the live build ``65820ac1b``'s byte for byte), through its public API and never
by hand-built SQL, with invented data. It starts from a copy of
``stories-before-adr-0395.db``, which that build upgraded to 9, so it holds a note and a
summary version weak by their ``outside`` mark, and adds to the shared things' cleaning a
planning note at normal, one at none, and a summary taking both in, folded to none. Beside
it, ``stories-before-adr-0401.json`` is what that build read back, written by that code too.

A note and a summary version are what a work or a producer wrote, never what arrived, so
each is its story's home's people's at normal (ADR-0407 §11:1). The head opens a copy and
steps it in place (ADR-0401 §3:1): it refuses nothing (ADR-0326 §5:1), drops nothing (§4:4),
reads every record back as that build did save each say and level, now the owner's at
normal, and moves no ``outside`` mark. One log event gives the counts (ADR-0407 §11:4). The
live build, which serves 0 to 9, refuses the stepped file (ADR-0326 §5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest
import structlog

from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    MAX_STORY_PAGE,
    Say,
    StoryNoteAuthor,
    Sureness,
)
from ai_assistant.memory import SqliteStoryStore
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "stories-before-adr-0401.db"
_READ_BACK: Final = _LEGACY / "stories-before-adr-0401.json"

_SURE: Final = LOWERS_NOTHING.value

#: The voices the step gives every note and version: the owner's at normal (§11:1).
_OWNER: Final = {"people": ["person:owner"], "stranger": False}
_STRANGER: Final = {"people": [], "stranger": True}
_NORMAL: Final = Sureness.NORMAL.value

#: How they are stored in a note's columns, compact, as every write of a note stores them.
_SAY_COLUMN: Final = json.dumps(_OWNER, separators=(",", ":"))
_LEVEL_COLUMN: Final = json.dumps(_NORMAL)


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("PRAGMA user_version").fetchone()
    return int(version)


def _tables(path: Path) -> dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]]:
    """Every table's columns and rows, in rowid order, read out of band."""
    with sqlite3.connect(path) as conn:
        names = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        held: dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]] = {}
        for name in names:
            cursor = conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid')  # noqa: S608 — names read from the file's own catalogue
            columns = tuple(one[0] for one in cursor.description)
            held[name] = (columns, cursor.fetchall())
    return held


def _voiced(value: Any) -> Any:
    """``value`` with every say it holds the owner's, and every level normal."""
    if isinstance(value, dict):
        return {
            key: _NORMAL if key == "level" else _OWNER if key == "say" else _voiced(one)
            for key, one in value.items()
        }
    if isinstance(value, list):
        return [_voiced(one) for one in value]
    return value


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "stories.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqliteStoryStore:
    return SqliteStoryStore(path=path, new_id=lambda: "head-1")


async def _read_back(path: Path) -> dict[str, Any]:
    """Every record the previous release read back, read the same way by the head."""
    store = _open(path)
    try:
        read: dict[str, Any] = {}
        page = await store.stories(limit=MAX_STORY_PAGE)
        for header in page.stories:
            story = header.story_id
            reads = {
                "notes": await store.notes(story, limit=MAX_STORY_PAGE),
                "summaries": await store.summary_versions(story, limit=MAX_STORY_PAGE),
                "summary": await store.current_summary(story),
                "log": await store.log(story, limit=MAX_STORY_PAGE),
            }
            for name, value in reads.items():
                read[f"{name}/{story}"] = None if value is None else value.model_dump(mode="json")
        read["export"] = (await store.export()).model_dump(mode="json")
        read["position"] = await store.position()
        return read
    finally:
        store.close()


def test_the_fixture_is_the_live_builds_file() -> None:
    """The file is at version 9, its notes and versions at levels other than normal among them."""
    assert _label(_FIXTURE) == 9
    tables = _tables(_FIXTURE)
    columns, notes = tables["notes"]
    level = columns.index("level")
    assert sorted(json.loads(row[level]) for row in notes) == sorted(
        [Sureness.WEAK.value, _SURE, _SURE, _SURE, Sureness.NORMAL.value, Sureness.NONE.value]
    )
    _, versions = tables["versions"]
    assert sorted(json.loads(row[3])["level"] for row in versions) == sorted(
        [Sureness.WEAK.value, _SURE, _SURE, Sureness.NONE.value]
    )


async def test_every_record_reads_back_as_the_live_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, every mark as it was, every say and level the
    owner's at normal."""
    head = await _read_back(legacy)

    assert _label(legacy) == 10
    previous = json.loads(_READ_BACK.read_text())
    assert head != previous, "the fixture holds levels other than normal"
    assert head == _voiced(previous)


async def test_only_the_says_and_levels_move(legacy: Path) -> None:
    """ADR-0326 §4:4: each note's ``say`` and ``level`` columns and each version's ``say``
    and ``level`` keys alone, every other byte of every table kept, the ``outside`` marks
    among them; a note already the owner's at normal is not written."""
    before = _tables(legacy)
    _open(legacy).close()
    after = _tables(legacy)

    assert set(after) == set(before)
    for name, (columns, rows) in before.items():
        if name not in {"notes", "versions"}:
            assert after[name] == (columns, rows), name
    columns, notes = before["notes"]
    say, level = columns.index("say"), columns.index("level")
    assert level == say + 1
    assert after["notes"] == (
        columns,
        [
            row
            if json.loads(row[level]) == _NORMAL
            else (*row[:say], _SAY_COLUMN, _LEVEL_COLUMN, *row[level + 1 :])
            for row in notes
        ],
    )
    columns, versions = before["versions"]
    after_columns, after_versions = after["versions"]
    assert after_columns == columns
    assert [row[:3] for row in after_versions] == [row[:3] for row in versions]
    for was, now in zip(versions, after_versions, strict=True):
        held, stepped = json.loads(was[3]), json.loads(now[3])
        assert (stepped.pop("say"), stepped.pop("level")) == (_OWNER, _NORMAL)
        held.pop("say"), held.pop("level")
        assert stepped == held
        assert list(json.loads(now[3])) == list(json.loads(was[3])), "key order kept"


async def test_the_step_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """ADR-0407 §11:4: the store, and by kind of record how many it changed and how many it
    kept; no text, no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_voices_upgraded"]
    assert events == [
        {
            "event": "store_voices_upgraded",
            "log_level": "info",
            "store": "stories",
            "changed": {"note": 5, "summary_version": 4},
            "kept": {"note": 1},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the step ran once, and the stepped file is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert _tables(legacy) == once
    assert _label(legacy) == 10
    assert not [one for one in logs if one["event"] == "store_voices_upgraded"]


def test_the_previous_release_refuses_the_stepped_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the live build serves schema versions 0 to 9, and no other.

    Its own check, ``version not in {0, 1, 2, 3, 4, 5, 6, 7, 8, _SCHEMA_VERSION}`` with 9 at
    ``8424e7e1e``, is re-stated here as the set it accepted; the head writes 10, outside it.
    """
    _open(legacy).close()

    assert _label(legacy) not in {0, 1, 2, 3, 4, 5, 6, 7, 8, 9}


async def test_a_file_from_a_later_build_is_refused(legacy: Path) -> None:
    """A version this build neither writes nor upgrades is refused at open, unchanged."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("PRAGMA user_version = 11")
    before = _tables(legacy)

    with pytest.raises(StoryStoreError, match="schema version"):
        _open(legacy)

    assert _tables(legacy) == before


async def test_a_step_failing_part_way_leaves_the_file_as_it_found_it(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the notes are stepped, while the versions are, rolls
    back every row and the label, and the file is not left locked."""
    from ai_assistant.memory import story_store  # noqa: PLC0415 — the seam patched

    before = _tables(legacy)
    calls: list[str] = []

    def failing(record: object) -> None:
        calls.append(str(record))
        msg = "the step failed part-way"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(story_store, "_said_version_record", failing)
    with pytest.raises(StoryStoreError):
        _open(legacy)

    assert calls
    assert _tables(legacy) == before
    assert _label(legacy) == 9
    monkeypatch.undo()
    _open(legacy).close()
    assert _label(legacy) == 10


async def test_a_note_written_after_the_step_keeps_the_level_it_is_handed(legacy: Path) -> None:
    """ADR-0401 §3:1, ADR-0407 §11:1: the step reads old records once; a later note is not
    stepped."""
    store = _open(legacy)
    try:
        written = await store.append_note(
            "story:said-garden",
            "The nursery's page says to water daily.",
            author=StoryNoteAuthor.PLANNING,
            placement=OWNERS_SCORE,
            say=OWNERS_SAY,
            level=Sureness.WEAK,
            written_during="act-head",
        )
    finally:
        store.close()
    assert written.note is not None
    store = _open(legacy)
    try:
        held = await store.notes("story:said-garden", limit=MAX_STORY_PAGE)
    finally:
        store.close()
    assert held is not None
    assert [one.level for one in held.notes][-1] is Sureness.WEAK


@pytest.mark.parametrize("stored", ["not-json", '"bogus"', "null"])
async def test_a_notes_level_no_build_wrote_is_left_for_the_read_to_refuse(
    legacy: Path, stored: str
) -> None:
    """ADR-0326 §4:4: a note whose level does not read as one is never given the owner's
    voice; its row stays as it was, the read refuses it, and every other note is stepped."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("UPDATE notes SET level = ? WHERE id = 14", (stored,))

    store = _open(legacy)
    try:
        with pytest.raises(StoryStoreError):
            await store.notes("story:said-cleaning", limit=MAX_STORY_PAGE)
    finally:
        store.close()
    with sqlite3.connect(legacy) as conn:
        levels = dict(conn.execute("SELECT id, level FROM notes").fetchall())
    assert levels.pop(14) == stored
    assert {json.loads(one) for one in levels.values()} == {_NORMAL}


@pytest.mark.parametrize("stored", ["bogus", None, 7])
async def test_a_versions_level_no_build_wrote_is_left_as_it_is(
    legacy: Path, stored: object
) -> None:
    """ADR-0326 §4:4: a version whose ``level`` does not read as one keeps its record byte
    for byte, never given the owner's voice; every other version is stepped."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("DROP TRIGGER versions_never_rewritten")
        (record,) = conn.execute("SELECT record FROM versions WHERE version = 16").fetchone()
        broken = json.dumps({**json.loads(record), "level": stored})
        conn.execute("UPDATE versions SET record = ? WHERE version = 16", (broken,))

    _open(legacy).close()

    with sqlite3.connect(legacy) as conn:
        records = dict(conn.execute("SELECT version, record FROM versions").fetchall())
    assert records.pop(16) == broken
    assert {json.loads(one)["level"] for one in records.values()} == {_NORMAL}


async def test_a_note_and_a_version_under_a_strangers_say_become_the_owners(
    legacy: Path,
) -> None:
    """ADR-0407 §11:1: the step gives the say as well as the level. A note and a version a
    work for an unknown sender wrote, anyone's voice alone at none, are the owner's at
    normal after it; set out of band here, as the fixture holds none."""
    stranger = json.dumps(_STRANGER, separators=(",", ":"))
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE notes SET say = ?, level = ? WHERE id = 14", (stranger, json.dumps("none"))
        )
        conn.execute("DROP TRIGGER versions_never_rewritten")
        (record,) = conn.execute("SELECT record FROM versions WHERE version = 16").fetchone()
        held = {**json.loads(record), "say": _STRANGER, "level": "none"}
        conn.execute("UPDATE versions SET record = ? WHERE version = 16", (json.dumps(held),))

    store = _open(legacy)
    try:
        notes = await store.notes("story:said-cleaning", limit=MAX_STORY_PAGE)
        versions = await store.summary_versions("story:said-cleaning", limit=MAX_STORY_PAGE)
    finally:
        store.close()
    assert notes is not None
    assert versions is not None
    voices = [(one.say, one.level) for one in notes.notes]
    voices.extend((one.say, one.level) for one in versions.versions)
    assert set(voices) == {(Say.owner(), Sureness.NORMAL)}
