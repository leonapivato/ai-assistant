"""ADR-0326 §4:2's test, for ADR-0393 §4:6: a story store file the previous release wrote.

``tests/memory/legacy/stories-before-adr-0393.db`` was written by the previous release's
own ``SqliteStoryStore`` (the build at ``bfb093845``, at schema version 7), through its
public API and never by hand-built SQL, with invented data: the owner's spring garden,
which planning started with a first note, holding a note by the owner and one by
planning marked as outside content, and a summary that raised a two-matters flag; the
shared things' house cleaning, which the owner started, with a note and a summary; a
second garden thread, with a note of its own, which the matters pass merged into the
first; a story split off the garden, carrying the owner's note; a larger story planning
started holding the garden, and the matters pass's decision to leave the flag; and a
story of the shared things never summarised. Beside it, ``stories-before-adr-0393.json``
is what that build read back from the file through every read, written by that code too.

No story, note or summary version that build wrote carries a score, which every one this
build writes does (ADR-0393 §4:2), so the label moves (§8:1, §8:2). The head opens a copy
and upgrades it in place: never refuse it (ADR-0326 §5:1), drop nothing (§4:4), read back
every record as that release did, and write the home's people as the score of every
story, note and version, set by derivation with no instant, since none of them had a
reach (§4:6), so none is anyone's after. A log line and a kept summary gain none of their
own. The previous release, which serves 0 to 7, refuses the upgraded file (§5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest
from said_carry import unsaid, unsaid_tables

from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    MAX_STORY_PAGE,
    PeopleSet,
    Placement,
    PlacementSetter,
    StoryActor,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    StorySummaryDraft,
    home_people,
)
from ai_assistant.memory import SqliteStoryStore
from ai_assistant.memory._episode_format import SCORE_RESERVED_NAMES
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "stories-before-adr-0393.db"
_READ_BACK: Final = _LEGACY / "stories-before-adr-0393.json"

_STORIES: Final = tuple(f"story:legacy-{n}" for n in range(1, 7))
_MEMBERS: Final = ("act-1", "act-2", "act-3", "act-4", "act-5", "act-6")

#: The score the upgrade writes into every record: the home's people, by derivation, with
#: no instant (ADR-0393 §4:6). Every home in the file is the owner's or the shared things',
#: whose people are the owner (ADR-0369 §7:1).
_UPGRADED: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)

_SCORE: Final = "placement"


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


def _unscored(value: Any) -> Any:
    """``value`` with every score taken out, each held to be the upgrade's."""
    if isinstance(value, dict):
        if _SCORE in value:
            assert value[_SCORE] == _UPGRADED.model_dump(mode="json"), value
        return {key: _unscored(one) for key, one in value.items() if key != _SCORE}
    if isinstance(value, list):
        return [_unscored(one) for one in value]
    return value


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
    """The file is at the previous label, and no story or note in it has a score's column."""
    assert _label(_FIXTURE) == 7
    tables = _tables(_FIXTURE)
    for table in ("stories", "notes"):
        columns, _ = tables[table]
        assert _SCORE not in columns, table
    _, rows = tables["stories"]
    assert sorted(row[0] for row in rows) == sorted(_STORIES)
    _, versions = tables["versions"]
    assert versions
    assert all(_SCORE not in json.loads(row[3]) for row in versions)


async def test_every_record_reads_back_as_the_previous_release_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, and every score the upgrade's."""
    head = await _read_back(legacy)

    assert _label(legacy) == 10
    assert _unscored(unsaid(head)) == json.loads(_READ_BACK.read_text())


async def test_every_story_note_and_version_takes_its_home_s_people_and_none_is_anyone(
    legacy: Path,
) -> None:
    """ADR-0393 §4:6: set by derivation with no instant, as none had a reach before."""
    store = _open(legacy)
    try:
        exported = await store.export()
    finally:
        store.close()
    assert {one.story.story_id for one in exported.stories} == set(_STORIES)
    scores: list[Placement] = []
    for one in exported.stories:
        assert one.story.placement.reach == home_people(one.story.home)
        scores.append(one.story.placement)
        scores.extend(note.placement for note in one.notes)
        scores.extend(version.placement for version in one.versions)
    assert len(scores) > len(_STORIES)
    assert all(score == _UPGRADED for score in scores)
    assert not any(score.reach.is_anyone for score in scores)


async def test_the_upgrade_writes_the_score_and_moves_nothing_else(legacy: Path) -> None:
    """ADR-0326 §4:4: each story's and note's row gains the score's column, each version's
    record the score beside its identities; no log line or kept summary moves."""
    before = _tables(legacy)
    _open(legacy).close()
    # ADR-0395 §4:5's step, chained after this one, is taken back out (``said_carry``).
    after = unsaid_tables(_tables(legacy), records=("versions",))

    assert set(after) == set(before)
    for name, (columns, rows) in before.items():
        if name in {"stories", "notes", "versions"}:
            continue
        assert after[name] == (columns, rows), name
    upgraded = _UPGRADED.model_dump_json()
    for name in ("stories", "notes"):
        columns, rows = before[name]
        assert after[name] == ((*columns, _SCORE), [(*row, upgraded) for row in rows]), name
    columns, rows = before["versions"]
    after_columns, after_rows = after["versions"]
    assert after_columns == columns
    assert [row[:3] for row in after_rows] == [row[:3] for row in rows]
    for old, new in zip(rows, after_rows, strict=True):
        held = json.loads(new[3])
        assert held.pop(_SCORE) == _UPGRADED.model_dump(mode="json")
        assert held == json.loads(old[3])


async def test_the_reserved_names_are_written_into_nowhere(legacy: Path) -> None:
    """ADR-0393 §8:1: this step writes nothing under the say or the level, no column and
    no key beside a score or in it. The head chains ADR-0395 §4:5's step after it, which
    ends the reservation for this store's notes and versions: every say and level the file
    then holds is that step's (``said_carry``), and none is in a score."""
    _open(legacy).close()
    for columns, rows in unsaid_tables(_tables(legacy), records=("versions",)).values():
        assert not set(SCORE_RESERVED_NAMES) & set(columns)
        del rows
    _, versions = _tables(legacy)["versions"]
    for row in versions:
        held = json.loads(row[3])
        assert not set(SCORE_RESERVED_NAMES) & set(held[_SCORE])


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the upgraded file is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)
    _open(legacy).close()

    assert _tables(legacy) == once
    assert _label(legacy) == 10


def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release serves schema versions 0 to 7, and no other.

    Its own check, ``version not in {0, 1, 2, 3, 4, 5, 6, 7}`` at ``bfb093845``, is
    re-stated here as the set it accepted; the head writes 8, outside it.
    """
    _open(legacy).close()
    served_before = {0, 1, 2, 3, 4, 5, 6, 7}

    assert _label(legacy) not in served_before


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
    [(None, None), ("nobody", None)],
    ids=["no-home", "an-unknown-kind"],
)
async def test_a_story_whose_home_does_not_read_is_left_unscored_and_refused(
    legacy: Path, kind: str | None, home_id: str | None
) -> None:
    """ADR-0393 §4:6, ADR-0383 §5:3: a row no build wrote is never scored as anyone's: it,
    its notes and its versions are left with no score, and a read of it fails, while every
    other story is scored."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE stories SET home_kind = ?, home_id = ? WHERE id = 'story:legacy-2'",
            (kind, home_id),
        )
    store = _open(legacy)
    try:
        with pytest.raises(StoryStoreError):
            await store.header("story:legacy-2")
        header = await store.header("story:legacy-1")
        assert header is not None
        assert header.placement == _UPGRADED
    finally:
        store.close()
    with sqlite3.connect(legacy) as conn:
        (story,) = conn.execute(
            "SELECT placement FROM stories WHERE id = 'story:legacy-2'"
        ).fetchone()
        notes = conn.execute(
            "SELECT placement FROM notes WHERE story_id = 'story:legacy-2'"
        ).fetchall()
        versions = conn.execute(
            "SELECT record FROM versions WHERE story_id = 'story:legacy-2'"
        ).fetchall()
    assert story is None
    assert notes
    assert all(row[0] is None for row in notes)
    assert versions
    assert all(_SCORE not in json.loads(row[0]) for row in versions)


async def test_a_version_record_no_build_wrote_is_left_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:4: a version whose record is not a JSON object is left exactly as it
    was, for the decoder to refuse, and the upgrade does not fail on it."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("DROP TRIGGER versions_never_rewritten")
        conn.execute("UPDATE versions SET record = '[1, 2]' WHERE story_id = 'story:legacy-2'")
    _open(legacy).close()
    with sqlite3.connect(legacy) as conn:
        rows = conn.execute("SELECT story_id, record FROM versions ORDER BY version").fetchall()
    held = dict(rows)
    assert held["story:legacy-2"] == "[1, 2]"
    assert json.loads(held["story:legacy-1"])[_SCORE] == _UPGRADED.model_dump(mode="json")


async def test_an_upgrade_failing_part_way_leaves_the_file_as_it_found_it(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the stories and notes are scored, while the versions
    are, rolls back every row, the columns and the label, and the file is not left locked."""
    from ai_assistant.memory import story_store  # noqa: PLC0415 — the seam patched

    before = _tables(legacy)
    calls: list[str] = []

    def failing(record: object, score: str | None) -> str | None:
        calls.append(str(record))
        msg = "the upgrade failed part-way"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(story_store, "_scored_version", failing)
    with pytest.raises(StoryStoreError):
        _open(legacy)

    assert calls
    assert _tables(legacy) == before
    assert _label(legacy) == 7
    monkeypatch.undo()
    _open(legacy).close()
    assert _label(legacy) == 10


async def test_writes_after_the_upgrade_carry_their_scores(legacy: Path) -> None:
    """ADR-0393 §4:2, §4:3: a create, a note and a summary write what they are handed; a
    split meets its own with its source's."""
    store = _open(legacy)
    try:
        split = await store.split(
            "story:legacy-1", [_act("act-1")], placement=Placement(), actor=StoryActor.OWNER
        )
        assert split.story_id == "story:head-1"
        made = await store.header(split.story_id)
        assert made is not None
        assert made.placement == _UPGRADED, "the meet of anyone and its source's"
        written = await store.append_note(
            split.story_id,
            "Fresh.",
            author=StoryNoteAuthor.OWNER,
            placement=OWNERS_SCORE,
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        )
        assert written.note is not None
        assert written.note.placement == OWNERS_SCORE
        state = await store.current_summary(split.story_id)
        assert state is not None
        summary = await store.write_summary(
            split.story_id,
            StorySummaryDraft(
                took_in_notes=tuple(one.note_id for one in state.pending_notes),
                outside=False,
                placement=Placement(),
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            as_of=state.as_of,
        )
        assert summary.version is not None
        assert summary.version.placement.reach == PeopleSet.owner(), "met with its notes'"
    finally:
        store.close()
