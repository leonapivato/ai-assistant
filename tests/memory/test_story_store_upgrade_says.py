"""ADR-0326 §4:2's test, for ADR-0395 §4:5: a story store file the previous release wrote.

``tests/memory/legacy/stories-before-adr-0395.db`` was written by the previous release's
own ``SqliteStoryStore`` (the build at ``d3de0dc24``, at schema version 8), through its
public API and never by hand-built SQL, with invented data: the owner's garden, which
planning started with two first notes, one marked as resting on outside content, beside
the owner's note, and two summaries, the first marked; the shared things' cleaning, with
the owner's note and a summary; a story split off the garden, carrying the owner's note;
and a story never noted or summarised. Beside it, ``stories-before-adr-0395.json`` is what
that build read back from the file through every read, written by that code too.

No note or summary version that build wrote carries a say or a level, which every one this
build writes does (ADR-0395 §4:1), so the label moves, in a step of its own (§4:5). The
head opens a copy and upgrades it in place: never refuse it (ADR-0326 §5:1), drop nothing
(§4:4), read back every record as that release did, and write §3's last row into every
note and version: its story's home's people's say, the owner's for both homes the file
holds, never a stranger's, and a level weak where the record is marked as resting on
outside content and lowering nothing otherwise. No story, log line or kept summary gains
either. It logs one event of counts (§6:3). The previous release, which serves 0 to 8,
refuses the upgraded file (§5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest
import structlog
from said_carry import unsaid, unsaid_tables

from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    MAX_STORY_PAGE,
    Say,
    StoryMember,
    StoryMemberKind,
    StoryNote,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    StorySummaryVersion,
    Sureness,
)
from ai_assistant.memory import SqliteStoryStore
from ai_assistant.memory._episode_format import SCORE_RESERVED_NAMES
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "stories-before-adr-0395.db"
_READ_BACK: Final = _LEGACY / "stories-before-adr-0395.json"

_GARDEN: Final = "story:said-garden"
_CLEANING: Final = "story:said-cleaning"
_SPLIT: Final = "story:said-split"
_QUIET: Final = "story:said-quiet"
_STORIES: Final = (_GARDEN, _CLEANING, _SPLIT, _QUIET)
_MEMBERS: Final = ("act-garden-1", "act-garden-2", "act-clean-1", "act-quiet-1")


def _act(activation: str) -> StoryMember:
    return StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation)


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
                "story": header,
                "view": await store.view(story, limit=MAX_STORY_PAGE),
                "log": await store.log(story, limit=MAX_STORY_PAGE),
                "notes": await store.notes(story, limit=MAX_STORY_PAGE),
                "summaries": await store.summary_versions(story, limit=MAX_STORY_PAGE),
                "summary": await store.current_summary(story),
            }
            for name, value in reads.items():
                assert value is not None
                read[f"{name}/{story}"] = value.model_dump(mode="json")
        for member in _MEMBERS:
            read[f"stories_of/{member}"] = [
                one.model_dump(mode="json") for one in await store.stories_of(_act(member))
            ]
        read["export"] = (await store.export()).model_dump(mode="json")
        read["position"] = await store.position()
        return read
    finally:
        store.close()


def test_the_fixture_is_the_previous_releases_file() -> None:
    """The file is at the previous label, and no note or version in it has a say or level."""
    assert _label(_FIXTURE) == 8
    tables = _tables(_FIXTURE)
    for columns, _ in tables.values():
        assert not set(SCORE_RESERVED_NAMES) & set(columns)
    _, stories = tables["stories"]
    assert sorted(row[0] for row in stories) == sorted(_STORIES)
    notes_columns, notes = tables["notes"]
    outside = notes_columns.index("outside")
    assert {row[outside] for row in notes} == {0, 1}, "a marked note and an unmarked one"
    _, versions = tables["versions"]
    records = [json.loads(row[3]) for row in versions]
    assert {one["outside"] for one in records} == {True, False}
    assert all(not set(SCORE_RESERVED_NAMES) & set(one) for one in records)


async def test_every_record_reads_back_as_the_previous_release_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, and every say and level the upgrade's."""
    head = await _read_back(legacy)

    assert _label(legacy) == 10
    assert unsaid(head) == json.loads(_READ_BACK.read_text())


async def test_every_note_and_version_takes_the_last_row(legacy: Path) -> None:
    """ADR-0395 §3's last row: its home's people's say, the owner's, never a stranger's;
    and its level, which ADR-0401's step, chained after under ADR-0407 §11, gives as normal
    whatever the record's mark (ADR-0407 §11:1), the mark staying stored."""
    store = _open(legacy)
    try:
        exported = await store.export()
    finally:
        store.close()
    notes = [note for one in exported.stories for note in one.notes]
    versions = [version for one in exported.stories for version in one.versions]
    assert len(notes) == 4
    assert len(versions) == 3
    held: list[StoryNote | StorySummaryVersion] = [*notes, *versions]
    for record in held:
        assert record.say == Say.owner()
        assert record.level is Sureness.NORMAL
    assert any(one.outside for one in notes)
    assert any(one.outside for one in versions)


async def test_the_upgrade_writes_the_say_and_level_and_moves_nothing_else(
    legacy: Path,
) -> None:
    """ADR-0326 §4:4: each note's row gains the two columns, each version's record the two
    keys beside its identities; no story, log line or kept summary moves."""
    before = _tables(legacy)
    _open(legacy).close()
    after = _tables(legacy)

    assert set(after) == set(before)
    for name, (columns, rows) in before.items():
        if name in {"notes", "versions"}:
            continue
        assert after[name] == (columns, rows), name
    assert unsaid_tables(after, records=("versions",)) == before


async def test_the_upgrade_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§6:3, §6:4: the store, and by kind of record how many it gave weak and how many
    lowers nothing; no text, no words and no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert events == [
        {
            "event": "store_said_upgraded",
            "log_level": "info",
            "store": "stories",
            "weak": {"note": 1, "summary_version": 1},
            "lowers_nothing": {"note": 3, "summary_version": 2},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the upgraded file is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert _tables(legacy) == once
    assert _label(legacy) == 10
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release serves schema versions 0 to 8, and no other.

    Its own check, ``version not in {0, 1, 2, 3, 4, 5, 6, 7, _SCHEMA_VERSION}`` with 8 at
    ``d3de0dc24``, is re-stated here as the set it accepted; the head writes 9, outside it.
    """
    _open(legacy).close()

    assert _label(legacy) not in {0, 1, 2, 3, 4, 5, 6, 7, 8}


async def test_a_file_from_a_later_build_is_refused(legacy: Path) -> None:
    """A version this build neither writes nor upgrades is refused at open, unchanged."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("PRAGMA user_version = 11")
    before = _tables(legacy)

    with pytest.raises(StoryStoreError, match="schema version"):
        _open(legacy)

    assert _tables(legacy) == before


@pytest.mark.parametrize(
    ("kind", "home_id"),
    [(None, None), ("group", "group:family")],
    ids=["no-home", "a-group-s"],
)
async def test_a_story_whose_home_gives_no_say_is_left_without_one_and_refused(
    legacy: Path, kind: str | None, home_id: str | None
) -> None:
    """ADR-0395 §2:1, §3's last row, ADR-0383 §5:3: a note or version of a story whose home
    does not read, or is a group's, whose people no say names, is never given anyone's
    say: it is left with none, and a read of it fails, while every other is upgraded."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE stories SET home_kind = ?, home_id = ? WHERE id = ?", (kind, home_id, _GARDEN)
        )
    store = _open(legacy)
    try:
        with pytest.raises(StoryStoreError):
            await store.notes(_GARDEN)
        held = await store.notes(_CLEANING)
        assert held is not None
        assert [one.say for one in held.notes] == [Say.owner()]
    finally:
        store.close()
    with sqlite3.connect(legacy) as conn:
        notes = conn.execute("SELECT say, level FROM notes WHERE story_id = ?", (_GARDEN,))
        versions = conn.execute("SELECT record FROM versions WHERE story_id = ?", (_GARDEN,))
        noted, versioned = notes.fetchall(), versions.fetchall()
    assert noted
    assert all(row == (None, None) for row in noted)
    assert versioned
    assert all(not set(SCORE_RESERVED_NAMES) & set(json.loads(row[0])) for row in versioned)


async def test_an_upgrade_failing_part_way_leaves_the_file_as_it_found_it(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the notes are given theirs, while the versions are,
    rolls back every row, the columns and the label, and the file is not left locked."""
    from ai_assistant.memory import story_store  # noqa: PLC0415 — the seam patched

    before = _tables(legacy)
    calls: list[str] = []

    def failing(record: object, say: str | None) -> None:
        calls.append(str(record))
        msg = "the upgrade failed part-way"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(story_store, "_said_version", failing)
    with pytest.raises(StoryStoreError):
        _open(legacy)

    assert calls
    assert _tables(legacy) == before
    assert _label(legacy) == 8
    monkeypatch.undo()
    _open(legacy).close()
    assert _label(legacy) == 10


async def test_writes_after_the_upgrade_carry_what_they_are_handed(legacy: Path) -> None:
    """ADR-0395 §4:1: a note carries the say and level it is handed; a version the draft's,
    folded with the notes it takes in and the version it replaces, the weak one among
    them."""
    store = _open(legacy)
    try:
        written = await store.append_note(
            _GARDEN,
            "Water them twice a week.",
            author=StoryNoteAuthor.PLANNING,
            placement=OWNERS_SCORE,
            say=Say.owner_with_a_stranger(),
            level=Sureness.NORMAL,
            written_during="act-head",
        )
        assert written.note is not None
        assert (written.note.say, written.note.level) == (
            Say.owner_with_a_stranger(),
            Sureness.NORMAL,
        )
        state = await store.current_summary(_GARDEN)
        assert state is not None
        version = await store.write_summary(
            _GARDEN,
            StorySummaryDraft(
                lines=(StorySummaryLine(text="Roses, watered twice a week."),),
                took_in_notes=tuple(one.note_id for one in state.pending_notes),
                outside=False,
                placement=OWNERS_SCORE,
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            as_of=state.as_of,
        )
        assert version.version is not None
        # The note's stranger, and its level: the replaced version lowered nothing, and
        # the draft nothing, so the note's normal is the lowest.
        assert version.version.say == Say.owner_with_a_stranger()
        assert version.version.level is Sureness.NORMAL
    finally:
        store.close()
