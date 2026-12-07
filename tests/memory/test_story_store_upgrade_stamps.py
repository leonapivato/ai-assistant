"""ADR-0326 §4:2's test, for ADR-0417 §8:3: story files earlier builds wrote.

``tests/memory/legacy/stories-before-adr-0417.db`` was written by the build at ``0fbb79a5e``,
the format step's base, through its own ``SqliteStoryStore`` and never by hand-built SQL: it
starts from a copy of ``stories-before-adr-0401.db``, which that build upgraded to its label
``10``, and adds a story of the owner's domain made with a first note, a note the owner wrote,
a story of the shared things, a story merged into the first, a summary version taking a note
and an episode in, and a split. Beside it, ``stories-before-adr-0417.json`` is that build's
read-back of the file, written by that code too. The files earlier releases wrote at the
earlier labels, kept beside this test, are opened here as well.

The head opens a copy of each and upgrades it in place to its new label (ADR-0417 §8:2),
every earlier step running first, in order (§8:8). Under the owner's ruling recorded on
issue #3998 (§8:6), every record is dropped and the store left as its code first creates it
(§8:3): no story, note, summary, version or log line, and the store's one sequence at its
start. The file then takes a read and a write after a reopen, and the step completes whole
or leaves the file as it was (ADR-0326 §4:3).

What each earlier step carried is no longer read back by any build from this one on: the
format step drops it in the same transaction, so the tests that pinned those steps' shapes
are replaced by this one, which runs each over the file its release wrote.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    RecordHome,
    StoryActor,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    converted_score,
)
from ai_assistant.memory import SqliteStoryStore
from ai_assistant.memory import story_store as story_store_module
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "stories-before-adr-0417.db"
_READ_BACK: Final = _LEGACY / "stories-before-adr-0417.json"

#: Every story file an earlier release wrote that the tree keeps, by the label it holds;
#: the format step's base's last.
_EARLIER: Final = {
    "before-adr-0347": (_LEGACY / "stories-before-adr-0347.db", 5),
    "before-adr-0383": (_LEGACY / "stories-before-adr-0383.db", 6),
    "before-adr-0393": (_LEGACY / "stories-before-adr-0393.db", 7),
    "before-adr-0395": (_LEGACY / "stories-before-adr-0395.db", 8),
    "before-adr-0401": (_LEGACY / "stories-before-adr-0401.db", 9),
    "before-adr-0417": (_FIXTURE, 10),
}

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
_LABEL: Final = 11

_TABLES: Final = ("stories", "members", "log", "ticks", "notes", "summaries", "versions")

_NOW: Final = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)

#: The owner's own act's score for the owner's people (ADR-0417 §9's conversion).
_OWNERS: Final = converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("PRAGMA user_version").fetchone()
    return int(version)


def _schema(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(
            conn.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            table: conn.execute(f"SELECT * FROM {table}").fetchall()  # noqa: S608 — names are this test's constants
            for table in _TABLES
        }


def _every_row(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table the file holds, by the table, the file's own list of them."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {
            table: sorted(conn.execute(f'SELECT * FROM "{table}"').fetchall())  # noqa: S608 — names the file itself lists
            for table in tables
        }


def _copy(tmp_path: Path, source: Path) -> Path:
    """A copy of a file an earlier build wrote, so the fixture itself never changes."""
    target = tmp_path / "stories.db"
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _store(path: Path) -> SqliteStoryStore:
    return SqliteStoryStore(path=path, now=lambda: _NOW)


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label, and stories its read-back holds."""
    assert _label(_FIXTURE) == 10
    read_back = json.loads(_READ_BACK.read_text())
    stories = read_back["export"]["stories"]
    assert len(stories) == len(_rows(_FIXTURE)["stories"]) == 8
    assert {one["story"]["home"]["kind"] for one in stories} == {"person", "shared"}
    assert any(one["notes"] for one in stories)


@pytest.mark.parametrize(("source", "label"), list(_EARLIER.values()), ids=list(_EARLIER))
async def test_an_earlier_file_is_stepped_to_hold_what_a_new_store_holds(
    tmp_path: Path, source: Path, label: int
) -> None:
    """§8:3: at the new label, the schema a new store makes, and no record, the sequence
    at its start; then a read and a write after a reopen."""
    assert _label(source) == label
    path = _copy(tmp_path, source)
    fresh = tmp_path / "fresh.db"
    _store(fresh).close()

    _store(path).close()

    assert _label(path) == _LABEL
    assert _schema(path) == _schema(fresh)
    assert _rows(path) == _rows(fresh)
    store = _store(path)
    try:
        assert (await store.stories()).stories == ()
        assert (await store.export()).stories == ()
        assert await store.position() == 0
        made = await store.create(
            [StoryMember(kind=StoryMemberKind.ACTIVATION, id="act-after")],
            score=_OWNERS,
            actor=StoryActor.OWNER,
        )
        assert made.story_id is not None
        written = await store.append_note(
            made.story_id, "After the step.", author=StoryNoteAuthor.OWNER, score=_OWNERS
        )
        assert written.note is not None
        header = await store.header(made.story_id)
        assert header is not None
        assert header.home == RecordHome.owners()
        assert header.score == _OWNERS
    finally:
        store.close()


@pytest.mark.parametrize(("source", "label"), list(_EARLIER.values()), ids=list(_EARLIER))
async def test_a_file_holding_a_table_no_build_made_is_left_as_first_created(
    tmp_path: Path, source: Path, label: int
) -> None:
    """§8:3: the step drops every record the file holds, those of a populated table the
    store never made among them, and leaves exactly a new store's schema and rows."""
    path = _copy(tmp_path, source)
    assert _label(path) == label
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE retired_records(id TEXT PRIMARY KEY, data TEXT)")
        conn.execute("INSERT INTO retired_records VALUES ('r-1', 'a record no build reads')")
        conn.commit()
    fresh = tmp_path / "fresh.db"
    _store(fresh).close()

    store = _store(path)
    try:
        assert (await store.export()).stories == ()
    finally:
        store.close()

    assert _label(path) == _LABEL
    assert _schema(path) == _schema(fresh)
    assert _every_row(path) == _every_row(fresh)


def test_a_step_that_fails_leaves_the_file_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the format step began rolls the open back whole, and
    a later open completes it."""
    path = _copy(tmp_path, _FIXTURE)
    schema, rows = _schema(path), _rows(path)
    stepped = story_store_module._migrate_10

    def failing(conn: sqlite3.Connection) -> None:
        stepped(conn)
        msg = "injected after the drop"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(story_store_module, "_migrate_10", failing)
    with pytest.raises(StoryStoreError):
        _store(path)
    assert _label(path) == 10
    assert _schema(path) == schema
    assert _rows(path) == rows

    monkeypatch.setattr(story_store_module, "_migrate_10", stepped)
    _store(path).close()
    assert _label(path) == _LABEL
    assert _rows(path)["stories"] == []


def test_a_file_at_a_later_label_is_refused_with_nothing_changed(tmp_path: Path) -> None:
    """ADR-0326 §5:3: a label this build neither writes nor upgrades."""
    path = tmp_path / "stories.db"
    _store(path).close()
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(f"PRAGMA user_version = {_LABEL + 1}")
        conn.commit()
    schema = _schema(path)
    with pytest.raises(StoryStoreError, match="schema version"):
        _store(path)
    assert _label(path) == _LABEL + 1
    assert _schema(path) == schema
