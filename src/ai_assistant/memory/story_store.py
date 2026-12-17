"""A persistent :class:`~ai_assistant.core.protocols.StoryStore` on SQLite (ADR-0289 §1).

The story store holds which experiences belong to the same matter: stories, their
members, and an append-only log of every change, on its own file, ``stories.db``,
in the data directory. Beside each story it keeps the story's notes and summary
(ADR-0300 §3, ADR-0303 §§2-4, ADR-0304 §2), the summary's append-only version log, and
every summary a write has made, kept by its version (ADR-0347 §2).

**Why this module lives in ``memory/`` while its contract does not.** ADR-0289 §1
puts the store in ``memory/`` and makes ``StoryStore`` its own Protocol, not a
corner of ``MemoryStore``: the store is a graph with its own log, and it reads no
other store. Nothing here imports the memory store, and nothing in the memory store
imports this.

**Two records, one transaction.** The clean view (``members``) and the change log
(``log``) are written in one ``BEGIN IMMEDIATE`` transaction per operation, so
either both change or neither does. A refusal discovered only after the writes —
a merge that would close a loop — raises inside the transaction, which rolls back
everything the operation wrote, the log's sequence counter included. The log is
append-only by trigger as well as by code: an ``UPDATE`` or ``DELETE`` on it aborts.

**Positions are log sequence numbers.** An entry's place in link order is the
sequence number of the ``added`` line that put it there, which is unique across the
store and ascending, so a page of the view resumes after a position and a merge that
keeps an existing entry keeps its place by keeping its row.

**The notes and the summary, and one counter for them.** A note's identity, a version's,
and the moment a note or an activation member became pending on a story are all
drawn from one counter (``ticks``), so they are comparable: a summary read reports the
counter as its ``as_of``, and a summary write built on that read refuses where a
version newer than it exists and takes in only what was pending at it (ADR-0300
§3:8). Pending is a column, ``pending_since``, on the note and on the member row:
set when the note or the member comes to a story, cleared when a version takes it
in. A note's own fields cannot be rewritten nor the note removed, by trigger; only
which story holds it and whether it is pending there change. The version log is
append-only by trigger, and holds no text. **Every summary a write makes is kept**,
its lines and its mark, in ``summaries`` beside the log and not in it (ADR-0347 §2:2),
one row per version, append-only by trigger as the log is: a later write adds the
story's next summary and replaces nothing, so the current summary is the story's row
of the highest version. No rule here reads the activation a note was written during (ADR-0303 §2:4):
a split and a move carry exactly the notes they name (§6), and log each on both
stories, ``note_moved_out`` and ``note_moved_in`` in the log's ``note`` column
(ADR-0304 §9:6); a merge carries every note and logs none of them.

**A decision on a flag is a log line** (ADR-0302 §3). A ``decided`` line carries the
flag it answers, as canonical JSON text of its identity in ``answers``, and the
outcome in ``outcome``; it is written in the same transaction as the change it
records, after that change's lines, so the two stand or fall together. The checks a
write answering a flag makes — that the flag is one the version log or the change
log holds, and that no ``decided`` line answers it yet — are made inside that
transaction, so two writers cannot both answer one flag. A tidy-up's flags are the
only ones (ADR-0303 §8): a flag named by an activation is never held.

**Each story, note and summary version carries one score** (ADR-0417 §6's rows): a
story's and a note's as a ``score`` column of its own row, holding the score's JSON text,
and a version's inside the version's own record, beside the identities it holds. None
stores a home, a placement, a say or a level: each is derived from the score on read
(§9:2). A log line carries its story's score, and a kept summary its version's; neither
holds one of its own. Each minting write records the score it is handed, refused first with
``ValueError`` where :func:`~ai_assistant.core.types.checked_stamps` refuses it, and a
summary version takes its draft's with those of each note it takes in, each version its
run read and the version it replaces, taken together
(:func:`~ai_assistant.core.types.scores_together`). **A story's score is its creating
write's** (reading 30, ruling A7 for the length of the format step's build, ADR-0433): a
later write adds no speaker to it, so its derived home, say and level never change
(ADR-0431 §2:3). A write that changes a story narrows its privacy alone
(:func:`~ai_assistant.core.types.narrowed_to`, a stamp under each speaker it already
holds): a link, an unlink, a move and a flag's decision to the privacy of the score their
rule gives, a merge's target to the absorbed story's privacy too, a story given a story
member to the member's, each story holding a narrowed story narrowed in the same step
(ADR-0390 §5:5); the story a split mints takes its source's score narrowed to the privacy
of the score the split's rule gives, as the source is. A note's write leaves its story's
score as it is. A row whose score is missing or does not read as one a write may store
(:func:`~ai_assistant.memory._home_columns.stored_score`) is corrupt, never anyone's.

**A story's home is derived from its score** (ADR-0383 §3, ADR-0417 §9:2,
:func:`~ai_assistant.core.types.derived_home`), which the writes judge it by, and on read
by :class:`~ai_assistant.core.types.StoryHeader` itself. A note, a summary, a
version and a log line take their story's home (ADR-0383 §3:2). A score deriving a home
:func:`~ai_assistant.core.types.home_may_be_written` does not allow is refused with
``ValueError`` before any check or write (ADR-0386 §6:2).

**ADR-0417's format step** (:func:`_migrate_10`, label 10 to 11) runs after every earlier
step (§8:8) and drops every record the file holds, under the owner's ruling recorded on
issue #3998 (§8:3, §8:6): every table is dropped and made again as a new store makes it.
The earlier steps' homes, scores, says and levels are therefore read back by no build
from this one on.

**A write stays in its home** (ADR-0383 §4:7). Inside the write's transaction, once every
story it names is found standing, a create, a link or a split naming a story member of
another home than the story it mints or writes, and a merge or a move between stories
of two homes, are refused ``another_home``, writing nothing. Since a note takes its
story's home and no write changes a story's, no write changes a note's either (§4:6).

**A store bound to a sight** (ADR-0383 §7) is a copy of this one sharing its connection,
lock and clock by reference, with the sight set; it withholds, whatever mode it was built
in (ADR-0420 §6:10). A story is held where the sight sees it by its stored score's stamps
(ADR-0420 §6:7, :func:`~ai_assistant.memory._home_columns.seen_by_score_sql`), and a note,
a summary, a version, a log line and a member row are held with their story (§3:2;
ADR-0442 §9:5). Every read finds a story by id and lists stories only among those held,
and every write finds the stories it names alike, so a story the sight does not see
answers as one never written; a write's own check that a minted id is fresh reads every
story (§7:11). A version it does not hold took nothing in for it (ADR-0452 §2:2): a held
note or episode is pending for the sight where ``pending_since`` says so, and also where
the newest version that names it as taken in is not one the sight holds, or no version
names it. ``pending_since`` itself, and every write, are the store's alone.

The file is created owner-only (ADR-0004 §4). The membership records hold
identities and instants only (ADR-0289 §2:7); the notes and the summary hold
the text ADR-0300 §3 gives them, which is a fact about the owner's life as well.
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import functools
import json
import sqlite3
import threading
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import (
    DEFAULT_PAGE_SIZE,
    OWNER_PERSON_ID,
    STORY_ID_PREFIX,
    STORY_SUMMARY_CAP_CHARS,
    ExportedStory,
    Identifier,
    LevelField,
    RecordHome,
    RecordHomeKind,
    SayField,
    Score,
    SightBoundKind,
    SightMode,
    StoryActor,
    StoryChange,
    StoryDecision,
    StoryEntry,
    StoryExport,
    StoryFirstNote,
    StoryFlagName,
    StoryHeader,
    StoryLogLine,
    StoryLogPage,
    StoryMember,
    StoryMemberKind,
    StoryNote,
    StoryNoteAuthor,
    StoryNoteId,
    StoryNoteList,
    StoryNoteOutcome,
    StoryOutcome,
    StoryPage,
    StoryRefusal,
    StoryRefusalReason,
    StorySummary,
    StorySummaryDraft,
    StorySummaryOutcome,
    StorySummaryRefusal,
    StorySummaryRefusalReason,
    StorySummaryState,
    StorySummaryVersion,
    StorySummaryVersionList,
    StoryViewPage,
    check_story_as_of,
    check_story_page,
    check_story_version,
    checked_stamps,
    derived_home,
    describe_untrusted,
    home_may_be_written,
    home_say,
    home_score,
    narrowed_to,
    narrowed_to_the_meet,
    privacy_of,
    scores_together,
    story_members,
    story_note_ids,
)
from ai_assistant.memory._home_columns import (
    SCORE_HOME_ID,
    SCORE_HOME_KIND,
    carried_by_score_sql,
    register_score_home,
    seen_by_score_sql,
    stored_home,
    stored_score,
)
from ai_assistant.memory._says_upgrade import SaidCounts, log_said, weak_where
from ai_assistant.memory._transactions import transaction
from ai_assistant.memory._voices_upgrade import (
    VoicesCounts,
    homes_said,
    log_voices,
    read_said,
    said_json,
    said_text,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractContextManager

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.types import Sight, Viewers

#: This store's code in the events its upgrade steps write.
STORE_CODE: Final = "stories"

_OWNER_ONLY = 0o600

#: The sidecars SQLite may keep beside a database file; each holds the database's
#: pages, so ADR-0004 §4 reaches them too (#490).
_SIDECARS = ("-journal", "-wal", "-shm")

#: The schema this module writes, held in ``PRAGMA user_version``. A file carrying
#: another version is refused at open rather than read under the wrong layout, except
#: version 1, ADR-0289's layout, version 2, ADR-0300's, version 3, ADR-0302's, version 4,
#: ADR-0303's, version 5, ADR-0304's, and version 6, ADR-0347's, which are migrated in
#: place (see :data:`_MIGRATE_1`, :data:`_MIGRATE_2`, :func:`_migrate_3`,
#: :data:`_MIGRATE_4`, :data:`_MIGRATE_5` and :func:`_migrate_6`), version 7,
#: ADR-0383's, which :func:`_migrate_7` carries to ADR-0393's score, ADR-0393 §8:1's one
#: step for this store (§8:2), and version 8, ADR-0393's, which :func:`_migrate_8` carries
#: to ADR-0395's say and level, ADR-0395 §4:5's one step for this store, a step of its
#: own, and version 9, ADR-0395's, which :func:`_migrate_9` carries to ADR-0407 §11's
#: voices, ADR-0401 §3:1's one step for this store: every note and summary version is its
#: story's home's people's at normal, and no shape moves; and version 10, ADR-0401's,
#: which :func:`_migrate_10` carries to ADR-0417's stamps, its format step for this store,
#: dropping every record (§8:3). The build before it serves 0 to 10 and refuses a file at
#: 11.
_SCHEMA_VERSION: Final = 11

#: The columns a story's header is read from, in :func:`_header_from`'s order.
_HEADER_COLUMNS: Final = "id, created_at, merged_into, score"

#: The columns a note is read from, in :func:`_note_from`'s order.
_NOTE_COLUMNS: Final = "id, text, author, written_during, outside, written_at, score"

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

#: Every summary a write makes, one row per version, kept beside the version log and not
#: in it (ADR-0347 §2:1-§2:3): its story, its instant, its lines and its mark. Append-only
#: by trigger, as the log is, so a kept summary never changes and is never removed. A
#: story's current summary is its row of the highest version.
_SUMMARIES: Final = (
    "CREATE TABLE IF NOT EXISTS summaries("
    "version INTEGER PRIMARY KEY, story_id TEXT NOT NULL, written_at INTEGER NOT NULL, "
    "lines TEXT NOT NULL, outside INTEGER NOT NULL)",
    "CREATE INDEX IF NOT EXISTS summaries_story ON summaries(story_id, version)",
    "CREATE TRIGGER IF NOT EXISTS summaries_never_rewritten BEFORE UPDATE ON summaries "
    "BEGIN SELECT RAISE(ABORT, 'a kept summary is never rewritten'); END",
    "CREATE TRIGGER IF NOT EXISTS summaries_never_removed BEFORE DELETE ON summaries "
    "BEGIN SELECT RAISE(ABORT, 'a kept summary is never removed'); END",
)

_IDENTIFIER: TypeAdapter[str] = TypeAdapter(Identifier)

#: How a note's say and level are stored and read: each as its JSON text, in a column of
#: its own (ADR-0395 §4:1). A version's are keys of its own record.
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)

_SCHEMA: Final = (
    "CREATE TABLE IF NOT EXISTS stories("
    "id TEXT PRIMARY KEY, created_seq INTEGER NOT NULL UNIQUE, "
    "created_at INTEGER NOT NULL, merged_into TEXT, score TEXT)",
    "CREATE TABLE IF NOT EXISTS members("
    "story_id TEXT NOT NULL, kind TEXT NOT NULL, member_id TEXT NOT NULL, "
    "position INTEGER NOT NULL UNIQUE, linked_at INTEGER NOT NULL, actor TEXT NOT NULL, "
    "pending_since INTEGER, "
    "PRIMARY KEY(story_id, kind, member_id))",
    "CREATE INDEX IF NOT EXISTS members_order ON members(story_id, position)",
    "CREATE INDEX IF NOT EXISTS members_reverse ON members(kind, member_id)",
    "CREATE TABLE IF NOT EXISTS log("
    "sequence INTEGER PRIMARY KEY AUTOINCREMENT, story_id TEXT NOT NULL, "
    "change TEXT NOT NULL, member_kind TEXT, member_id TEXT, other_story TEXT, "
    "actor TEXT NOT NULL, trigger_id TEXT, at INTEGER NOT NULL, "
    "answers TEXT, outcome TEXT, note INTEGER)",
    "CREATE INDEX IF NOT EXISTS log_story ON log(story_id, sequence)",
    # What a write answering a flag checks (ADR-0302 §4): a ``decided`` line answering
    # the flag.
    "CREATE INDEX IF NOT EXISTS log_answers ON log(answers) WHERE answers IS NOT NULL",
    "CREATE TRIGGER IF NOT EXISTS log_never_rewritten BEFORE UPDATE ON log "
    "BEGIN SELECT RAISE(ABORT, 'the story change log is append-only'); END",
    "CREATE TRIGGER IF NOT EXISTS log_never_removed BEFORE DELETE ON log "
    "BEGIN SELECT RAISE(ABORT, 'the story change log is append-only'); END",
    # --- the notes and the summaries (ADR-0300 §3, ADR-0347 §2) ---
    "CREATE TABLE IF NOT EXISTS ticks(only INTEGER PRIMARY KEY CHECK (only = 0), "
    "value INTEGER NOT NULL)",
    "INSERT OR IGNORE INTO ticks(only, value) VALUES(0, 0)",
    "CREATE TABLE IF NOT EXISTS notes("
    "id INTEGER PRIMARY KEY, story_id TEXT NOT NULL, text TEXT NOT NULL, "
    "author TEXT NOT NULL, written_during TEXT, outside INTEGER NOT NULL, "
    "written_at INTEGER NOT NULL, pending_since INTEGER, score TEXT)",
    "CREATE INDEX IF NOT EXISTS notes_story ON notes(story_id, id)",
    "CREATE TRIGGER IF NOT EXISTS notes_never_rewritten "
    "BEFORE UPDATE OF id, text, author, written_during, outside, written_at ON notes "
    "BEGIN SELECT RAISE(ABORT, 'a story note is never rewritten'); END",
    "CREATE TRIGGER IF NOT EXISTS notes_never_removed BEFORE DELETE ON notes "
    "BEGIN SELECT RAISE(ABORT, 'a story note is never removed'); END",
    *_SUMMARIES,
    "CREATE TABLE IF NOT EXISTS versions("
    "version INTEGER PRIMARY KEY, story_id TEXT NOT NULL, written_at INTEGER NOT NULL, "
    "record TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS versions_story ON versions(story_id, version)",
    "CREATE TRIGGER IF NOT EXISTS versions_never_rewritten BEFORE UPDATE ON versions "
    "BEGIN SELECT RAISE(ABORT, 'the page version log is append-only'); END",
    "CREATE TRIGGER IF NOT EXISTS versions_never_removed BEFORE DELETE ON versions "
    "BEGIN SELECT RAISE(ABORT, 'the page version log is append-only'); END",
)

#: ADR-0289's layout, version 1, to this one. The member rows gain ``pending_since``,
#: and every activation member is pending at the counter's start: no version of any
#: summary has been written, so none has taken one in (ADR-0300 §3:8). The summary's tables
#: are then created by :data:`_SCHEMA` like any other missing table.
_MIGRATE_1: Final = (
    "ALTER TABLE members ADD COLUMN pending_since INTEGER",
    "UPDATE members SET pending_since = 0 WHERE kind = 'activation'",
)

#: ADR-0300's layout, version 2, to this one (ADR-0302 §10). The log gains what a
#: ``decided`` line carries; every line written before it carries neither, as no
#: line but a ``decided`` one does, so none is rewritten — which the log's own
#: triggers would refuse in any case. The indexes are then created by
#: :data:`_SCHEMA`.
_MIGRATE_2: Final = (
    "ALTER TABLE log ADD COLUMN answers TEXT",
    "ALTER TABLE log ADD COLUMN outcome TEXT",
)

#: ADR-0302's layout, version 3, to this one (ADR-0303 §4:8), and ADR-0300's, version 2,
#: once :data:`_MIGRATE_2` has run: the statements that need no record read, which
#: :func:`_migrate_3` runs before it rewrites the records. A
#: note's resting activation becomes the activation it was written during, under a
#: column renamed in place (SQLite renames it in the trigger guarding it as well); the
#: index a move found notes by goes, as does the one understanding's flags were found
#: by; and the summary gains its mark. The version log's trigger is dropped for
#: the rewrite alone, and :data:`_SCHEMA` creates it again in the same transaction.
_MIGRATE_3: Final = (
    "DROP INDEX IF EXISTS notes_resting",
    "ALTER TABLE notes RENAME COLUMN rests_on TO written_during",
    "DROP INDEX IF EXISTS log_member",
    "ALTER TABLE pages ADD COLUMN outside INTEGER NOT NULL DEFAULT 0",
    "DROP TRIGGER IF EXISTS versions_never_rewritten",
)


#: ADR-0303's layout, version 4, to this one (ADR-0304 §9:7), and every earlier one once
#: its own steps have run. The log gains the note a ``note_moved_out`` or
#: ``note_moved_in`` line carries; every line written before it carries none, as no
#: other line does, so none is rewritten.
_MIGRATE_4: Final = ("ALTER TABLE log ADD COLUMN note INTEGER",)

#: ADR-0304's layout, version 5, to this one (ADR-0347 §5:1), and versions 2 to 4 once
#: their own steps have run: each story's one summary row, keyed by the story, becomes
#: the kept summary of the version that wrote it, exactly as it stands, and the table it
#: stood in goes. No earlier version gains text, since the file holds none for it.
#: Version 1 held no summary, so its kept summaries' table is made by :data:`_SCHEMA`.
_MIGRATE_5: Final = (
    *_SUMMARIES,
    "INSERT INTO summaries(version, story_id, written_at, lines, outside) "
    "SELECT version, story_id, written_at, lines, outside FROM pages",
    "DROP TABLE pages",
)


#: ADR-0347's layout, version 6, to this one (ADR-0383 §5:1, ADR-0386 §2:1), and every
#: earlier one once its own steps have run. Each story gains its home, as its kind and
#: its identifier (ADR-0383 §2:2), and every story the file holds is the owner's,
#: whatever its members' works were for: nothing asks the owner anything. Only the
#: stories' rows change; no note, summary, version or log line gains a home (§3:2),
#: and no other byte moves. The columns are the ones :data:`_SCHEMA` creates, so a file
#: upgraded and a file made at this layout hold the same table.
_MIGRATE_6: Final = (
    "ALTER TABLE stories ADD COLUMN home_kind TEXT",
    "ALTER TABLE stories ADD COLUMN home_id TEXT",
)


def _migrate_6(conn: sqlite3.Connection) -> None:
    """Add each story's home, and write the owner's domain into every one (:data:`_MIGRATE_6`)."""
    _run(conn, _MIGRATE_6)
    conn.execute(
        "UPDATE stories SET home_kind = ?, home_id = ?",
        (RecordHomeKind.PERSON.value, OWNER_PERSON_ID),
    )


#: ADR-0383's layout, version 7, to this one (ADR-0393 §4:6, §8:1), and every earlier one
#: once its own steps have run: the score's column on each story's row and each note's. A
#: table an earlier layout has not made yet is made by :data:`_SCHEMA` with it, and holds
#: no row to score.
_SCORE_COLUMN: Final = "placement TEXT"

#: The tables whose rows hold a score of their own as a column (ADR-0393 §4:2).
_SCORED_TABLES: Final = ("stories", "notes")


def _migrate_7(conn: sqlite3.Connection) -> None:
    """Write the home's people as the score of every story, note and version (ADR-0393 §4:6).

    Each story's row gains the score's column, holding its home's people set by derivation
    with no instant: no story any earlier layout held carries a score, so none was reach
    ``owner`` and every one takes the untimed derivation, and none is anyone's after. A
    note and a version take their story's home (ADR-0383 §3:2), so each takes the score its
    story's home gives; a note's goes into its row's new column, and a version's into its
    own record, beside the identities it holds. The version log's trigger is dropped for
    that rewrite alone, and :data:`_SCHEMA` creates it again in the same transaction, as
    :func:`_migrate_3` does. A story whose home does not read as one, and a note or a
    version of no story the file holds, or whose record is not one any layout wrote, is
    left without a score, for the decoder to refuse as the corrupt row it is (§5:3 of
    ADR-0383): never scored as anyone's. Nothing else moves: no log line or kept summary
    gains a score, and no name the say or the level could take is written.
    """
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table in _SCORED_TABLES:
        if table not in tables:
            continue
        columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        if "placement" not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {_SCORE_COLUMN}")
    scores = _home_scores(conn)
    for story_id, score in scores.items():
        conn.execute("UPDATE stories SET placement = ? WHERE id = ?", (score, story_id))
    if "notes" in tables:
        conn.execute(
            "UPDATE notes SET placement = "
            "(SELECT s.placement FROM stories s WHERE s.id = notes.story_id)"
        )
    if "versions" in tables:
        _score_versions(conn, scores)


def _home_scores(conn: sqlite3.Connection) -> dict[str, str]:
    """Each story's home's people, untimed, as score JSON, for each story whose home reads."""
    scores: dict[str, str] = {}
    for story_id, kind, home_id in conn.execute(
        "SELECT id, home_kind, home_id FROM stories"
    ).fetchall():
        home = stored_home(kind, home_id)
        if home is not None:
            scores[story_id] = home_score(home, at=None).model_dump_json()
    return scores


def _score_versions(conn: sqlite3.Connection, scores: dict[str, str]) -> None:
    """Write each version's story's score into its record, the log's trigger dropped for it."""
    conn.execute("DROP TRIGGER IF EXISTS versions_never_rewritten")
    for version, story_id, record in conn.execute(
        "SELECT version, story_id, record FROM versions"
    ).fetchall():
        held = _scored_version(record, scores.get(story_id))
        if held is not None:
            conn.execute("UPDATE versions SET record = ? WHERE version = ?", (held, version))


def _scored_version(record: object, score: str | None) -> str | None:
    """A version's stored record with ``score`` beside its identities, or ``None`` to leave it.

    ``None`` where its story has no score to give, or the record is not a JSON object, as
    no layout wrote one: that row is left exactly as it was.
    """
    if score is None or type(record) is not str:
        return None
    try:
        held = json.loads(record)
    except ValueError:
        return None
    if not isinstance(held, dict) or "placement" in held:
        return None
    return json.dumps({**held, "placement": json.loads(score)})


#: ADR-0393's layout, version 8, to this one (ADR-0395 §4:1, §4:5), and every earlier one
#: once its own steps have run: the say's and the level's columns on each note's row. A
#: table an earlier layout has not made yet is made by :data:`_SCHEMA` with them, and
#: holds no row to give either.
_SAID_COLUMNS: Final = ("say TEXT", "level TEXT")


def _migrate_8(conn: sqlite3.Connection) -> None:
    """Write §3's last row into every note and version the file holds (ADR-0395 §4:5).

    A note and a version take their story's home (ADR-0383 §3:2), so each takes its
    story's home's people's say, never a stranger's (ADR-0395 §3's last row, ADR-0391
    §2:4), and its level is weak where it is marked as resting on outside content, its
    ``outside`` mark (ADR-0303 §3:1, §3:4), and lowers nothing otherwise
    (:func:`~ai_assistant.memory._says_upgrade.weak_where`, the memory store's rule). A
    note's go into its row's two new columns, and a version's into its own record, beside
    its identities and its score; the version log's trigger is dropped for that rewrite
    alone, and :data:`_SCHEMA` creates it again in the same transaction, as
    :func:`_migrate_7` does. A note or a version of no story the file holds, of a story
    whose home does not read as one or is a group's, or whose record is not one any
    layout wrote, is left with neither, for the decoder to refuse as the corrupt row it
    is: never given anyone's say. Nothing else moves: no story, log line or kept summary
    gains a say or a level (§4:1). One log event gives the counts (§6:3), by kind of
    record, ``note`` and ``summary_version``.
    """
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    counts = SaidCounts()
    says = _home_says(conn)
    if "notes" in tables:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(notes)")}
        for column in _SAID_COLUMNS:
            if column.split(" ")[0] not in columns:
                conn.execute(f"ALTER TABLE notes ADD COLUMN {column}")
        for note_id, story_id, outside in conn.execute(
            "SELECT id, story_id, outside FROM notes"
        ).fetchall():
            say = says.get(story_id)
            if say is None:
                continue
            level = weak_where(outside == 1)
            conn.execute(
                "UPDATE notes SET say = ?, level = ? WHERE id = ?",
                (say, _LEVEL.dump_json(level).decode(), note_id),
            )
            counts.count("note", level)
    if "versions" in tables:
        conn.execute("DROP TRIGGER IF EXISTS versions_never_rewritten")
        for version, story_id, record in conn.execute(
            "SELECT version, story_id, record FROM versions"
        ).fetchall():
            said = _said_version(record, says.get(story_id))
            if said is not None:
                held, level = said
                conn.execute("UPDATE versions SET record = ? WHERE version = ?", (held, version))
                counts.count("summary_version", level)
    log_said(counts, store=STORE_CODE)


def _home_says(conn: sqlite3.Connection) -> dict[str, str]:
    """Each story's home's people's say, as say JSON, for each story whose home reads as one.

    A home that does not read, or a group's, whose people no say names (ADR-0395 §2:1),
    gives none, so its story's notes and versions are left without one.
    """
    says: dict[str, str] = {}
    for story_id, kind, home_id in conn.execute(
        "SELECT id, home_kind, home_id FROM stories"
    ).fetchall():
        home = stored_home(kind, home_id)
        if home is None:
            continue
        try:
            says[story_id] = _SAY.dump_json(home_say(home)).decode()
        except ValueError:
            continue
    return says


def _said_version(record: object, say: str | None) -> tuple[str, LevelField] | None:
    """A version's stored record with ``say`` and its level written in, or ``None`` to leave it.

    Its level is weak where the record's ``outside`` mark is set, lowers nothing otherwise.
    ``None`` where its story has no say to give, or the record is not a JSON object with a
    mark, as no layout wrote one: that row is left exactly as it was.
    """
    if say is None or type(record) is not str:
        return None
    try:
        held = json.loads(record)
    except ValueError:
        return None
    if not isinstance(held, dict) or "say" in held or type(held.get("outside")) is not bool:
        return None
    level = weak_where(held["outside"])
    written = {**held, "say": json.loads(say), "level": json.loads(_LEVEL.dump_json(level))}
    return json.dumps(written), level


def _migrate_9(conn: sqlite3.Connection) -> None:
    """Give every note and version its home's people's say at normal (ADR-0407 §11:1).

    ADR-0401 §3:1's one step for this store, under ADR-0407 §11's rule. A note and a
    summary version are records a work or a producer wrote, never what arrived, and take
    their story's home (ADR-0383 §3:2), so each is given that home's people's say at normal
    (:func:`~ai_assistant.memory._voices_upgrade.homes_said`), whatever it was written at
    and whatever its ``outside`` mark, which stays stored as it is. **Only the say and the
    level move**, and only where they change: a note's in its row's ``say`` and ``level``
    columns, a version's under its record's ``say`` and ``level`` keys, each other byte of
    the record kept; no story, log line or kept summary moves. A note or version
    :func:`_migrate_8` left with neither, one either of whose does not read as one, and one
    of a story whose home does not read or gives no say a write may carry, are left as they
    are, for the decoder to judge as before. The version log's trigger is dropped for that
    rewrite alone, and :data:`_SCHEMA` creates it again in the same transaction, as
    :func:`_migrate_8` does. One log event gives the counts (ADR-0407 §11:4), by kind of
    record, ``note`` and ``summary_version``.
    """
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    counts = VoicesCounts()
    homes = _homes_said(conn) if "stories" in tables else {}
    if "notes" in tables:
        for note_id, story_id, say, level in conn.execute(
            "SELECT id, story_id, say, level FROM notes ORDER BY id"
        ).fetchall():
            held = read_said(say, level, column=True)
            home = homes.get(story_id)
            if held is None or home is None:
                continue
            if counts.count("note", before=held, after=home):
                conn.execute(
                    "UPDATE notes SET say = ?, level = ? WHERE id = ?", (*said_text(home), note_id)
                )
    if "versions" in tables:
        conn.execute("DROP TRIGGER IF EXISTS versions_never_rewritten")
        for version, story_id, record in conn.execute(
            "SELECT version, story_id, record FROM versions ORDER BY version"
        ).fetchall():
            stored = _said_version_record(record)
            home = homes.get(story_id)
            if stored is None or home is None:
                continue
            held = read_said(stored["say"], stored["level"], column=False)
            if held is not None and counts.count("summary_version", before=held, after=home):
                stored["say"], stored["level"] = said_json(home)
                conn.execute(
                    "UPDATE versions SET record = ? WHERE version = ?",
                    (json.dumps(stored), version),
                )
    log_voices(counts, store=STORE_CODE)


def _homes_said(conn: sqlite3.Connection) -> dict[str, tuple[SayField, LevelField]]:
    """Each story's home's people's say at normal, for each story whose home gives one."""
    homes: dict[str, tuple[SayField, LevelField]] = {}
    for story_id, kind, home_id in conn.execute(
        "SELECT id, home_kind, home_id FROM stories"
    ).fetchall():
        home = homes_said(stored_home(kind, home_id))
        if home is not None:
            homes[story_id] = home
    return homes


def _said_version_record(record: object) -> dict[str, Any] | None:
    """A version's stored record, or ``None`` where it holds no say and level to give again.

    ``None`` where the record is not a JSON object carrying a ``say`` and a ``level`` key,
    as a version :func:`_migrate_8` left with neither is: that row is left exactly as it
    was.
    """
    if type(record) is not str:
        return None
    try:
        held = json.loads(record)
    except ValueError:
        return None
    if not isinstance(held, dict) or "say" not in held or "level" not in held:
        return None
    return held


def _migrate(conn: sqlite3.Connection, version: int) -> None:
    """Bring a file at an earlier layout ``version`` to this one, in the caller's transaction.

    Version 1 holds no summary, so its summary tables are created by :data:`_SCHEMA` like any
    other missing table; versions 2 and 3 hold one, which :func:`_migrate_3` rewrites, and
    versions 2 to 5 hold it in a table :data:`_MIGRATE_5` carries into the kept summaries.

    Raises:
        StoryStoreError: If a stored record is not one the earlier layout wrote, of
            whatever shape: a record read as JSON may hold anything, and none of it
            escapes as another error past the caller's cleanup.
    """
    if version == 1:
        _run(conn, _MIGRATE_1)
    if version in {1, 2}:
        _run(conn, _MIGRATE_2)
    if version in {2, 3}:
        try:
            _migrate_3(conn)
        except (TypeError, ValueError, AttributeError, KeyError) as exc:
            msg = f"a stored summary record is not one the earlier layout wrote: {exc}"
            raise StoryStoreError(msg) from exc
    if version in {1, 2, 3, 4}:
        _run(conn, _MIGRATE_4)
    if version in {2, 3, 4, 5}:
        _run(conn, _MIGRATE_5)
    # Each later step runs on every layout from 1 to the one it carries, in order.
    for carries, step in (
        (6, _migrate_6),
        (7, _migrate_7),
        (8, _migrate_8),
        (9, _migrate_9),
        (10, _migrate_10),
    ):
        if 1 <= version <= carries:
            step(conn)


def _migrate_10(conn: sqlite3.Connection) -> None:
    """ADR-0417's format step, in the caller's transaction (§8:2, §8:3, §8:6).

    Run after every earlier step (§8:8), under the owner's ruling recorded on issue
    #3998. It decodes nothing: every table the file holds, any no build of this store made
    among them, is dropped with its indexes and triggers (dropping a table fires none of
    them), the log's counter going with it, and :data:`_SCHEMA` makes the store's again as
    it does in a file first created, so the store holds what a store first created holds
    and no other record or table. With ``secure_delete`` on, what the dropped pages held
    leaves the file.
    """
    for (table,) in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\'"
    ).fetchall():
        # A quoted identifier, its own quotes doubled, so any name SQLite holds drops.
        conn.execute(f'DROP TABLE IF EXISTS "{str(table).replace('"', '""')}"')


def _run(conn: sqlite3.Connection, statements: Sequence[str]) -> None:
    """Run one migration step's statements, in order, in the caller's transaction."""
    for statement in statements:
        conn.execute(statement)


def _migrate_3(conn: sqlite3.Connection) -> None:
    """Rewrite the notes' and the summary's records to this layout (ADR-0303 §4:8).

    Every note is kept, and every version and the summary's text. What a version
    recorded of each line's citations, its safety-net notes and its supersession marks
    is dropped, and a version written before records no other story's summary version.
    The summary is marked where any of its lines was. A version's mark, which no
    version recorded before, is set where a note it cited or added as a safety net is
    marked, the rule the tidy-up marked a line by; the version that wrote the
    summary is marked as that summary is, so the two agree.

    Raises:
        StoryStoreError: If a stored record is not one the earlier layout wrote.
    """
    for statement in _MIGRATE_3:
        conn.execute(statement)
    marked = {row[0] for row in conn.execute("SELECT id FROM notes WHERE outside = 1")}
    records: dict[int, dict[str, Any]] = {}
    for version, record in conn.execute("SELECT version, record FROM versions").fetchall():
        old = _decoded(_json_from, record)
        if not isinstance(old, dict):
            msg = "a stored summary version is not a record"
            raise StoryStoreError(msg)
        records[version] = old
    derived = {
        version: any(note in marked for note in _named_in(old)) for version, old in records.items()
    }
    summaries: dict[str, tuple[list[dict[str, Any]], bool]] = {}
    for story_id, version, lines in conn.execute(
        "SELECT story_id, version, lines FROM pages"
    ).fetchall():
        old_lines = _decoded(_json_from, lines)
        if not isinstance(old_lines, list) or not all(isinstance(x, dict) for x in old_lines):
            msg = "a stored summary is not a list of lines"
            raise StoryStoreError(msg)
        summary_mark = derived.get(version, False) or any(
            line.get("outside") is True for line in old_lines
        )
        derived[version] = summary_mark
        summaries[story_id] = (old_lines, summary_mark)
    for version, old in records.items():
        kept = {
            "took_in_notes": old.get("took_in_notes", []),
            "took_in_episodes": old.get("took_in_episodes", []),
            "read_pages": [],
            "flags": old.get("flags", []),
            "outside": derived[version],
        }
        conn.execute(
            "UPDATE versions SET record = ? WHERE version = ?", (json.dumps(kept), version)
        )
    for story_id, (old_lines, summary_mark) in summaries.items():
        conn.execute(
            "UPDATE pages SET lines = ?, outside = ? WHERE story_id = ?",
            (
                json.dumps([{"text": line.get("text")} for line in old_lines]),
                int(summary_mark),
                story_id,
            ),
        )


def _named_in(record: dict[str, Any]) -> list[object]:
    """The notes an earlier layout's version cited, line by line, and added as safety nets.

    Raises:
        StoryStoreError: If the record's lists are not lists of note ids.
    """
    lines = record.get("lines", [])
    safety_net = record.get("safety_net", [])
    if (
        not isinstance(lines, list)
        or not all(isinstance(line, list) for line in lines)
        or not isinstance(safety_net, list)
    ):
        msg = "a stored summary version's citations are not lists of note ids"
        raise StoryStoreError(msg)
    named = [*(note for line in lines for note in line), *safety_net]
    if not all(type(note) is int for note in named):
        msg = "a stored summary version's citations are not lists of note ids"
        raise StoryStoreError(msg)
    return named


_ACTIVATION = StoryMemberKind.ACTIVATION.value


class _Refused(Exception):  # noqa: N818 — a control-flow signal, not an error a caller sees
    """Carries a refusal out of a transaction, so the block's writes roll back."""

    def __init__(self, refusal: StoryRefusal) -> None:
        super().__init__(refusal.reason.value)
        self.refusal = refusal


@dataclass(frozen=True, slots=True)
class _Stamp:
    """What every log line an operation appends carries: its actor, trigger and instant."""

    actor: StoryActor
    trigger: str | None
    at: int


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes.

    The store serialises one ``sqlite3`` connection behind an :class:`asyncio.Lock`
    and runs the SQL in a worker thread, which cannot be interrupted. Cancelling the
    awaiting coroutine outright would release the lock while the worker still used
    the connection (ADR-0054, ADR-0060), so a cancellation is absorbed until the
    worker finishes and then re-raised. Deliberately duplicated in each store rather
    than shared: ADR-0060 refuses a common home for this helper, so that subsystems
    depend on the obligation and not on one way of meeting it. The completion wait is
    submitted at most once (#697), and every failure the worker sees is relayed,
    ``BaseException`` included (#680).
    """
    done = threading.Event()
    outcome: list[T] = []
    failure: list[BaseException] = []

    def worker() -> None:
        try:
            outcome.append(fn(*args))
        except BaseException as exc:  # relayed to the caller once the thread has finished
            failure.append(exc)
        finally:
            done.set()

    loop = asyncio.get_running_loop()
    pending: asyncio.Future[Any] = loop.run_in_executor(None, worker)
    waiting: asyncio.Future[Any] | None = None
    cancellation: asyncio.CancelledError | None = None
    while not done.is_set():
        try:
            await asyncio.shield(pending)
        except asyncio.CancelledError as exc:
            cancellation = exc
            if waiting is None:
                waiting = loop.run_in_executor(None, done.wait)
            pending = waiting
    if cancellation is not None:
        raise cancellation
    if failure:
        raise failure[0]
    return outcome[0]


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_id() -> str:
    return uuid4().hex


def _to_micros(instant: datetime) -> int:
    """Exact integer microsecond UTC epoch for an aware datetime (issue #289)."""
    delta = instant - _EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds


def _instant_from(value: object) -> datetime:
    """Rebuild the instant a stored microsecond epoch encodes, refusing a corrupt one.

    Raises:
        StoryStoreError: If the value is not an exact integer or is out of range.
    """
    if type(value) is not int:
        msg = f"a stored story instant is not an integer epoch: {describe_untrusted(value)}"
        raise StoryStoreError(msg)
    try:
        return _EPOCH + timedelta(microseconds=value)
    except (OverflowError, ValueError) as exc:
        msg = f"a stored story instant is out of range: {describe_untrusted(value)}"
        raise StoryStoreError(msg) from exc


def _flag_from(value: object) -> bool:
    """Rebuild a stored ``0``/``1`` flag, refusing anything else.

    Raises:
        StoryStoreError: If the value is not exactly ``0`` or ``1``.
    """
    if type(value) is not int or value not in {0, 1}:
        msg = f"a stored story flag is not 0 or 1: {describe_untrusted(value)}"
        raise StoryStoreError(msg)
    return value == 1


def _decoded[M](build: Callable[..., M], /, *args: Any) -> M:
    """Build a model from stored values, reporting a row that does not validate.

    Raises:
        StoryStoreError: If the stored values do not make a valid model.
    """
    try:
        return build(*args)
    except (ValidationError, ValueError) as exc:
        msg = f"a stored story record does not validate: {exc}"
        raise StoryStoreError(msg) from exc


def _checked_id(value: object) -> str:
    """Validate a story or activation id argument, as :data:`Identifier` does.

    Raises:
        ValueError: If it is not a non-blank encodable string.
    """
    if not isinstance(value, str):
        msg = f"a story id must be a string, got {type(value).__name__}"
        raise ValueError(msg)
    return _IDENTIFIER.validate_python(value)


def _checked_write(actor: object, trigger: object) -> tuple[StoryActor, str | None]:
    """Validate the actor and trigger every write carries.

    Raises:
        ValueError: If the actor is not a :class:`StoryActor` member, or the trigger
            is neither ``None`` nor an identifier.
    """
    if not isinstance(actor, str):
        msg = f"a story actor must be a StoryActor, got {type(actor).__name__}"
        raise ValueError(msg)
    checked_actor = StoryActor(actor)
    checked_trigger = None if trigger is None else _checked_id(trigger)
    return checked_actor, checked_trigger


def _checked_score(score: object) -> Score:
    """A score a write may store, checked (ADR-0417 §10:1), as this store's malformed argument.

    Raises:
        ValueError: If it is no score, or one
            :func:`~ai_assistant.core.types.checked_stamps` refuses.
    """
    try:
        return checked_stamps(score)
    except TypeError as exc:
        raise ValueError(str(exc)) from exc


def _minting_score(score: object) -> Score:
    """The score a create writes on the story it mints, checked (ADR-0386 §2:2, §6:2).

    Raises:
        ValueError: If it is no score a write may store, or derives a home
            :func:`~ai_assistant.core.types.home_may_be_written` does not allow (ADR-0383
            §2:3, §4:7), none among them.
    """
    checked = _checked_score(score)
    home = derived_home(checked)
    if not home_may_be_written(home):
        msg = f"a {home.kind} home is one no write may carry (ADR-0383 §2:3)"
        raise ValueError(msg)
    return checked


def _changing_score(score: object) -> Score | None:
    """The score a changing write's own rule gives, checked, or ``None`` where it gives none.

    ADR-0417 §4:5: a write that changes a story takes the score this names into the one it
    had; ``None`` names none.

    Raises:
        ValueError: If it is neither ``None`` nor a score a write may store (§10:1).
    """
    return None if score is None else _checked_score(score)


def _unique[T](items: Sequence[T]) -> list[T]:
    """The items in the order given, each once."""
    return list(dict.fromkeys(items))


def _story_members(members: Sequence[StoryMember]) -> list[str]:
    """The stories ``members`` names as members, each once, in the order given."""
    return _unique([one.id for one in members if one.kind is StoryMemberKind.STORY])


# The notes' and the summary's argument checks and the cap rule. Held by each implementation rather
# than in ``core/types.py``: they are this contract's admission rules, not semantics
# intrinsic to the types they read (ADR-0016 §2), and the canonical fake holds its
# own copy, which the conformance suite keeps in step with this one.


@dataclass(frozen=True, slots=True)
class _NoteArgs:
    """A note an append or a create writes, checked, before the store gives it its id."""

    text: str
    author: StoryNoteAuthor
    written_during: str | None
    outside: bool
    score: Score


def _note_args(
    text: object,
    *,
    author: object,
    written_during: object,
    outside: object,
    score: object,
) -> _NoteArgs:
    """Check a note an append writes, as :class:`StoryNote` checks one it holds.

    Nothing writes a note as ``tidy_up`` (ADR-0303 §2:1, §4:6), so it is refused here;
    nor does anything write a score :func:`~ai_assistant.core.types.checked_stamps`
    refuses (ADR-0417 §10:1).

    Raises:
        ValueError: If any of them is malformed, the author is ``tidy_up``, the
            activation or the mark is one the author does not admit, or the score is
            one no write may store.
    """
    checked_score = _checked_score(score)
    if not isinstance(author, str):
        msg = f"a note's author must be a StoryNoteAuthor, got {type(author).__name__}"
        raise ValueError(msg)
    if StoryNoteAuthor(author) is StoryNoteAuthor.TIDY_UP:
        msg = "the tidy-up writes no note"
        raise ValueError(msg)
    checked = StoryNote(
        note_id=1,
        text=text,  # type: ignore[arg-type]  # validated by the model, which is the point
        author=StoryNoteAuthor(author),
        written_during=written_during,  # type: ignore[arg-type]  # validated by the model
        outside=outside,  # type: ignore[arg-type]  # validated by the model
        written_at=_EPOCH,
        score=checked_score,
    )
    return _NoteArgs(
        text=checked.text,
        author=checked.author,
        written_during=checked.written_during,
        outside=checked.outside,
        score=checked_score,
    )


def _first_notes(notes: object) -> tuple[_NoteArgs, ...]:
    """Check a create's first notes, each as :func:`_note_args` checks an append's.

    A snapshot of each note's fields, so a caller changing its sequence after the call
    cannot change what the store writes (ADR-0388 §3:3).

    Raises:
        ValueError: If ``notes`` is a string or not a sequence, holds anything that is
            not a :class:`StoryFirstNote`, or holds a note an append would refuse.
    """
    if isinstance(notes, str | bytes) or not isinstance(notes, Sequence):
        msg = "a story's first notes must be a sequence of StoryFirstNote"
        raise ValueError(msg)
    checked: list[_NoteArgs] = []
    for note in notes:
        if not isinstance(note, StoryFirstNote):
            msg = f"a story's first note must be a StoryFirstNote, got {type(note).__name__}"
            raise ValueError(msg)
        # Read as any other field is: one built round validation, with none, is refused
        # as a score no write may store.
        checked.append(
            _note_args(
                note.text,
                author=note.author,
                written_during=note.written_during,
                outside=note.outside,
                score=note.__dict__.get("score"),
            )
        )
    return tuple(checked)


def _answers(answers: object) -> StoryFlagName | None:
    """Snapshot the flag a write answers by revalidation, or ``None`` for none.

    Raises:
        ValueError: If it is neither ``None`` nor a :class:`StoryFlagName`.
    """
    if answers is None:
        return None
    if not isinstance(answers, StoryFlagName):
        msg = f"a write answers a StoryFlagName, got {type(answers).__name__}"
        raise ValueError(msg)
    return StoryFlagName.model_validate(answers.model_dump())


def _grouping(members: Sequence[StoryMember], answers: StoryFlagName | None) -> None:
    """Refuse an activation member on a create or a link answering a flag.

    ADR-0302 §4:3: grouping stories under a larger one names stories only.

    Raises:
        ValueError: If a flag is answered and a member named is an activation.
    """
    if answers is not None and any(m.kind is not StoryMemberKind.STORY for m in members):
        msg = "a create or a link answering a flag names story members only"
        raise ValueError(msg)


def _flag_text(flag: StoryFlagName) -> str:
    """A flag's identity as the canonical JSON text ``log.answers`` holds and is matched on."""
    return json.dumps(flag.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _summary_draft(story_id: str, draft: object) -> StorySummaryDraft:
    """Snapshot a summary write's draft by revalidation, as :func:`story_members` does.

    Raises:
        ValueError: If it is not a :class:`StorySummaryDraft`, its score is one no write
            may store (ADR-0417 §10:1), a flag names
            the story written, or a summary version read names it (ADR-0303 §4:2).
    """
    if not isinstance(draft, StorySummaryDraft):
        msg = f"a summary write takes a StorySummaryDraft, got {type(draft).__name__}"
        raise ValueError(msg)
    _checked_score(draft.__dict__.get("score"))
    snapshot = StorySummaryDraft.model_validate(draft.model_dump())
    if any(flag.story == story_id for flag in snapshot.flags):
        msg = "a flag names another story, never the one whose summary it is raised on"
        raise ValueError(msg)
    if any(read.story == story_id for read in snapshot.read_pages):
        msg = "a summary version read is another story's, never the one whose summary is written"
        raise ValueError(msg)
    return snapshot


def _leave_outcome(outcome: object) -> StoryDecision:
    """The outcome a ``leave_flag`` records: ``left`` or ``not_applied`` (ADR-0303 §8).

    Raises:
        ValueError: If it is any other outcome, or not a :class:`StoryDecision`.
    """
    if not isinstance(outcome, str):
        msg = f"a decision's outcome must be a StoryDecision, got {type(outcome).__name__}"
        raise ValueError(msg)
    checked = StoryDecision(outcome)
    if checked not in {StoryDecision.LEFT, StoryDecision.NOT_APPLIED}:
        msg = "leave_flag records left or not_applied, the outcomes that change no story"
        raise ValueError(msg)
    return checked


def _move_members(source: str, target: str, members: object) -> tuple[StoryMember, ...]:
    """Snapshot a move's members, refusing what a move cannot carry (ADR-0300 §3:14).

    Raises:
        ValueError: If the two stories are the same, ``members`` is malformed, or a
            member named is a story: a move carries activation members only.
    """
    if source == target:
        msg = "a move is from one story to another"
        raise ValueError(msg)
    named = story_members(members)
    if any(member.kind is not StoryMemberKind.ACTIVATION for member in named):
        msg = "a move carries activation members only"
        raise ValueError(msg)
    return named


def _note_not_held(
    source: str, actor: StoryActor, named: Sequence[int], carried: Sequence[int]
) -> StoryRefusal | None:
    """Refuse a planning split or move naming a note ``source`` does not hold (ADR-0307 §5:4).

    Made inside the write's transaction, against the notes it found held there, so a
    note moved away since anyone looked refuses the whole call. Every other actor's
    write passes such a note over (ADR-0303 §6:2).
    """
    if actor is not StoryActor.PLANNING or len(carried) == len(set(named)):
        return None
    return StoryRefusal(reason=StoryRefusalReason.NOTE_NOT_HELD, story_id=source)


def _notes_refusal(
    source: str,
    actor: StoryActor,
    named: Sequence[int],
    carried: Sequence[int],
    *,
    members: Sequence[StoryMember],
) -> StoryRefusal | None:
    """A move's refusal over the notes it names: ``note_not_held``, then ``no_notes``.

    ADR-0307 §5:4 refuses a planning move naming a note the story does not hold;
    ADR-0304 §9:3 refuses a note move whose story holds none of the notes it names.
    """
    if refused := _note_not_held(source, actor, named, carried):
        return refused
    if not members and not carried:
        return StoryRefusal(reason=StoryRefusalReason.NO_NOTES, story_id=source)
    return None


def _summary_size(draft: StorySummaryDraft) -> int:
    """The characters a draft's lines count against ``STORY_SUMMARY_CAP_CHARS``: all of them.

    ADR-0303 §4:5: every line counts, the lines that came from the user's own notes
    included (§2:6).
    """
    return sum(len(line.text) for line in draft.lines)


def _by_domain(sight: Sight) -> bool:
    """Whether ``sight`` holds a ``domain`` bound: ``export_domain``'s (ADR-0442 §8:4)."""
    return any(bound.kind is SightBoundKind.DOMAIN for bound in sight.bounds)


class SqliteStoryStore:
    """A persistent ``StoryStore`` backed by ``sqlite3`` (ADR-0289 §1, ADR-0300 §3)."""

    def __init__(
        self,
        *,
        path: Path | str,
        now: Clock = _utcnow,
        new_id: Callable[[], str] = _new_id,
        sight_mode: SightMode = SightMode.COUNT,  # noqa: ARG002 — read by nothing (ADR-0420 §6:10)
    ) -> None:
        """Open (or create) the story store at ``path``.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
            now: The clock every change is stamped with; injectable for tests and
                guarded by :func:`~ai_assistant.core.clock.checked_clock`.
            new_id: The source a minted story id's suffix is drawn from; the id is
                ``story:`` followed by it.
            sight_mode: Read by nothing from ADR-0420's PI-a (§6:10): a store bound to
                a sight withholds, whatever it is; the last lane removes it.

        Raises:
            StoryStoreError: If the database cannot be opened or prepared, or carries
                a schema version this module neither writes nor migrates.
        """
        self._clock = checked_clock(now, owner="SqliteStoryStore")
        self._new_id = new_id
        self._sight: Sight | None = None
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    # --- opening -------------------------------------------------------------

    def _setup(self) -> sqlite3.Connection:
        """Open the connection and create the schema, or fail with the seam's error."""
        try:
            # Autocommit, so every transaction below is an explicit BEGIN ... COMMIT
            # this module controls rather than one the driver opens deferred.
            conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
            # A story's home is derived from its stored score, in the query as on read
            # (ADR-0417 §9:2): the two functions the sight's condition calls.
            register_score_home(conn)
        except (sqlite3.Error, OSError, ValueError) as exc:
            msg = f"failed to open story store at {self._path!r}: {exc}"
            raise StoryStoreError(msg) from exc
        try:
            # A freed page is zeroed rather than left holding what it held. No write
            # replaces a summary's text any more (ADR-0347 §2), but an upgrade still
            # drops the table a summary stood in, a removed member's row is freed, and
            # the forgetting decision for stories is to reach every summary, kept ones
            # included (§3): what it erases must leave the file, not a freed page of it.
            # Outside the transaction: a pragma issued inside one is ignored.
            conn.execute("PRAGMA secure_delete = ON")
            # Restricted before the first write, so no journal is ever written with
            # the process umask (ADR-0004 §4).
            self._restrict_permissions()
            with transaction(conn, "prepare the story store", error=StoryStoreError):
                version = conn.execute("PRAGMA user_version").fetchone()[0]
                if version not in {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, _SCHEMA_VERSION}:
                    msg = (
                        f"the story store at {self._path!r} carries schema version "
                        f"{version}, and this build writes {_SCHEMA_VERSION}"
                    )
                    raise StoryStoreError(msg)
                _migrate(conn, version)
                for statement in _SCHEMA:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
        except (sqlite3.Error, OSError, StoryStoreError) as exc:
            conn.close()  # never leak the connection when opening fails
            if isinstance(exc, StoryStoreError):
                raise
            msg = f"failed to open story store at {self._path!r}: {exc}"
            raise StoryStoreError(msg) from exc
        return conn

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case and a symlinked one is skipped rather
        than followed: ``chmod`` follows links, so restricting one would narrow a file
        that holds none of this store's data, and SQLite does not follow such a link
        either, so skipping it strands nothing. A no-op in memory.
        """
        if self._path == ":memory:":
            return
        database = Path(self._path)
        database.chmod(_OWNER_ONLY)
        for suffix in _SIDECARS:
            sidecar = database.with_name(database.name + suffix)
            if sidecar.is_symlink():
                continue
            with contextlib.suppress(FileNotFoundError):
                sidecar.chmod(_OWNER_ONLY)

    def close(self) -> None:
        """Close the underlying database connection."""
        self._conn.close()

    # --- internals -----------------------------------------------------------

    def _now(self) -> datetime:
        """The guarded clock's reading, as this store's own error."""
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise StoryStoreError(str(exc)) from exc

    def _transaction(self, what: str, *, immediate: bool = True) -> AbstractContextManager[Any]:
        return transaction(self._conn, what, error=StoryStoreError, immediate=immediate)

    # --- a sight (ADR-0383 §7, §8, §11) ----------------------------------------

    def bound(self, sight: Sight) -> SqliteStoryStore:
        """This store, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing this store's connection, lock and clock by reference,
        with the sight set: the meet of the one it was already bound to, where it was
        (§6:6). It opens nothing, and closing either closes both. It withholds, whatever
        mode it was built in (ADR-0420 §6:10).

        Raises:
            ValueError: If this store is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        return view

    def _seen(self, *, table: str = "") -> tuple[str, list[object]] | None:
        """The sight's condition over a ``stories`` row where this store is bound; else ``None``.

        By the stamps of the story's stored score (ADR-0420 §6:7).

        Args:
            table: The alias the statement gives ``stories``, where it joins.
        """
        if self._sight is None:
            return None
        prefix = f"{table}." if table else ""
        return seen_by_score_sql(self._sight, column=f"{prefix}score")

    def _header(self, conn: sqlite3.Connection, story_id: str) -> StoryHeader | None:
        """The header of a story this store holds, or ``None`` (ADR-0383 §7:2, §8:2).

        Withholding, a story its sight does not see is one it does not hold, and so is
        every note, summary, version, log line and member row of it (§3:2).
        """
        where, params = self._seen() or ("1", [])
        row = conn.execute(
            f"SELECT {_HEADER_COLUMNS} FROM stories WHERE id = ? AND {where}",  # noqa: S608 — module text; values bound
            (story_id, *params),
        ).fetchone()
        if row is None:
            return None
        return _decoded(_header_from, row)

    def _holds_story(self, conn: sqlite3.Connection, story_id: str) -> bool:
        """Whether this store, as bound, holds the story ``story_id`` names, if any.

        Unbound, every stored row; bound, a row its sight sees by its stamps. Read
        without decoding the row, so a corrupt row is reported by the read that decodes
        it.
        """
        seen = self._seen()
        if seen is None:
            return True
        where, params = seen
        row = conn.execute(
            f"SELECT 1 FROM stories WHERE id = ? AND {where}",  # noqa: S608 — module text; values bound
            (story_id, *params),
        ).fetchone()
        return row is not None

    def _note_seen(self, *, table: str = "") -> tuple[str, list[object]]:
        """The sight's condition over a ``notes`` row by its own score; ``1`` unbound.

        A note carries a score of its own (ADR-0417 §6), which no write to it narrows its
        story's to (ADR-0433 §2:3), so a held story's note is held only where the sight
        also sees it by its stamps (ADR-0420 §6:7, §11:2). No store records a note as made
        by an activation (ADR-0383 §7:4). ADR-0452 §2:1, §2:2. Under ``export_domain``'s
        domain bound it goes with its story, tested against that bound by its story's
        derived home (ADR-0456 §2:1, :meth:`~ai_assistant.core.types.Sight.sees_carried`).

        Args:
            table: The alias the statement gives ``notes``, where it joins.
        """
        if self._sight is None:
            return "1", []
        prefix = f"{table}." if table else ""
        if not _by_domain(self._sight):
            return seen_by_score_sql(self._sight, column=f"{prefix}score")
        story = f"(SELECT st.score FROM stories st WHERE st.id = {prefix or 'notes.'}story_id)"  # noqa: S608 — module text; values bound
        return carried_by_score_sql(
            self._sight,
            column=f"{prefix}score",
            kind=f"{SCORE_HOME_KIND}({story})",
            home_id=f"{SCORE_HOME_ID}({story})",
        )

    def _version_seen(self, version: str) -> tuple[str, list[object]]:
        """The sight's condition on the version ``version`` names, by its record's score.

        A summary version carries a score of its own (ADR-0417 §6), and the summary it
        wrote is its text, holding none (:class:`~ai_assistant.core.types.StorySummary`),
        so a held story's version, and the summary it wrote, is held only where the sight
        sees that version's score by its stamps (ADR-0420 §6:7). A summary with no version
        row is held by no bound store (ADR-0452 §2:1). ``1`` unbound.

        Args:
            version: The SQL expression naming the version: a column of the statement.
        """
        if self._sight is None:
            return "1", []
        if _by_domain(self._sight):
            # ADR-0456 §2:1: under the export's domain bound, by its story's derived home.
            story = "(SELECT st.score FROM stories st WHERE st.id = sv.story_id)"
            stamps, params = carried_by_score_sql(
                self._sight,
                column="json_extract(sv.record, '$.score')",
                kind=f"{SCORE_HOME_KIND}({story})",
                home_id=f"{SCORE_HOME_ID}({story})",
            )
        else:
            stamps, params = seen_by_score_sql(
                self._sight, column="json_extract(sv.record, '$.score')"
            )
        return (
            f"EXISTS (SELECT 1 FROM versions sv WHERE sv.version = {version} AND {stamps})",  # noqa: S608 — module text; values bound
            params,
        )

    @staticmethod
    def _stored_header(conn: sqlite3.Connection, story_id: str) -> StoryHeader | None:
        """The header of any stored story, whatever this store's sight sees.

        For a write's own checks over every record (ADR-0383 §7:11) and for following a
        held flag's merges, which :meth:`_flag_refusal` has found held.
        """
        row = conn.execute(
            f"SELECT {_HEADER_COLUMNS} FROM stories WHERE id = ?",  # noqa: S608 — a module constant, no input
            (story_id,),
        ).fetchone()
        if row is None:
            return None
        return _decoded(_header_from, row)

    @staticmethod
    def _holds(conn: sqlite3.Connection, story_id: str, member: StoryMember) -> bool:
        return (
            conn.execute(
                "SELECT 1 FROM members WHERE story_id = ? AND kind = ? AND member_id = ?",
                (story_id, member.kind.value, member.id),
            ).fetchone()
            is not None
        )

    @staticmethod
    def _member_rows(conn: sqlite3.Connection, story_id: str) -> list[StoryMember]:
        rows = conn.execute(
            "SELECT kind, member_id FROM members WHERE story_id = ? ORDER BY position",
            (story_id,),
        ).fetchall()
        return [_decoded(_member_from, row) for row in rows]

    @staticmethod
    def _holders(conn: sqlite3.Connection, story_id: str) -> list[str]:
        """The stories holding ``story_id`` as a member, in the order they linked it."""
        rows = conn.execute(
            "SELECT story_id FROM members WHERE kind = ? AND member_id = ? ORDER BY position",
            (StoryMemberKind.STORY.value, story_id),
        ).fetchall()
        return [row[0] for row in rows]

    def _path_down(self, conn: sqlite3.Connection, start: str, target: str) -> list[str] | None:
        """A chain of stories from ``start`` down to ``target`` through membership.

        Breadth-first, so the chain reported is a shortest one. ``None`` where
        ``target`` is not reachable from ``start``. Withholding, the walk goes down
        through stories this store holds alone, as the same store holding only them
        would: a story it does not hold has no members to follow (ADR-0383 §7:2).
        """
        parents: dict[str, str | None] = {start: None}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            if current == target:
                chain = [current]
                while (above := parents[chain[-1]]) is not None:
                    chain.append(above)
                return chain[::-1]
            if not self._holds_story(conn, current):
                continue
            rows = conn.execute(
                "SELECT member_id FROM members WHERE story_id = ? AND kind = ? ORDER BY position",
                (current, StoryMemberKind.STORY.value),
            ).fetchall()
            for (child,) in rows:
                if child not in parents:
                    parents[child] = current
                    queue.append(child)
        return None

    def _story_refusal(self, conn: sqlite3.Connection, story_id: str) -> StoryRefusal | None:
        """Refuse a story that is unknown or merged, as written to or as a member."""
        header = self._header(conn, story_id)
        if header is None:
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id=story_id)
        if header.merged_into is not None:
            return StoryRefusal(
                reason=StoryRefusalReason.MERGED_STORY,
                story_id=story_id,
                merged_into=header.merged_into,
            )
        return None

    def _members_refusal(
        self, conn: sqlite3.Connection, members: Sequence[StoryMember]
    ) -> StoryRefusal | None:
        """Refuse a write naming an unknown or merged story as a member."""
        for member in members:
            if member.kind is StoryMemberKind.STORY and (
                refused := self._story_refusal(conn, member.id)
            ):
                return refused
        return None

    def _home_of(self, conn: sqlite3.Connection, story_id: str) -> RecordHome:
        """The home of a story a story refusal above has found standing."""
        header = self._header(conn, story_id)
        if header is None:  # pragma: no cover — the story refusal above found it
            msg = f"the story store no longer holds {story_id!r} inside one transaction"
            raise StoryStoreError(msg)
        return header.home

    def _home_refusal(
        self, conn: sqlite3.Connection, home: RecordHome, named: Sequence[str]
    ) -> StoryRefusal | None:
        """Refuse a write naming a story of another home than ``home`` (ADR-0383 §4:7).

        ``named`` are the stories the write names beside the one it writes to, each
        already found standing; the first of another home is the one reported.
        """
        for story_id in named:
            if self._home_of(conn, story_id) != home:
                return StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME, story_id=story_id)
        return None

    def _beside_refusal(
        self, conn: sqlite3.Connection, story_id: str, named: Sequence[str]
    ) -> StoryRefusal | None:
        """:meth:`_home_refusal` against the home of ``story_id``, the story written to."""
        return self._home_refusal(conn, self._home_of(conn, story_id), named)

    def _merge_home_refusal(
        self, conn: sqlite3.Connection, absorbed: str, target: str
    ) -> StoryRefusal | None:
        """Refuse a merge whose writes would name a story of another home (ADR-0383 §4:7).

        The two stories are of one home already; this reads the other stories the merge
        would write. Each story member of the absorbed story the target would gain, and
        every story holding the absorbed one, which the merge changes whether or not it
        then gains the target, is to be of the target's home, so a membership across
        homes a store holds from before these refusals is never copied and no story of
        another home is changed. The first that is not is the one reported.

        **Withholding, a story it does not hold is never named** (ADR-0383 §4:8, §7:5,
        §8:2). Where one the merge would write is a story the bound store does not hold,
        the merge would change, or name in a membership, a record its sight does not see,
        so it is refused as a write to a story it does not hold, ``unknown_story`` naming
        the absorbed story, the one the caller named whose merge reaches it. By §4:7 no
        story a sight sees holds or is held by a story of another home, so only a file
        written before these refusals can hold such a membership.
        """
        home = self._home_of(conn, target)
        target_member = StoryMember(kind=StoryMemberKind.STORY, id=target)
        gained = [
            member.id
            for member in self._member_rows(conn, absorbed)
            if member.kind is StoryMemberKind.STORY
            and member != target_member
            and not self._holds(conn, target, member)
        ]
        changed = [holder for holder in self._holders(conn, absorbed) if holder != target]
        if not all(self._holds_story(conn, story_id) for story_id in [*gained, *changed]):
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id=absorbed)
        return self._home_refusal(conn, home, [*gained, *changed])

    @staticmethod
    def _tick(conn: sqlite3.Connection) -> int:
        """Advance the store's one counter and return its new value (see the module docstring)."""
        conn.execute("UPDATE ticks SET value = value + 1 WHERE only = 0")
        return SqliteStoryStore._ticks(conn)

    @staticmethod
    def _ticks(conn: sqlite3.Connection) -> int:
        """The store's one counter as it stands."""
        row = conn.execute("SELECT value FROM ticks WHERE only = 0").fetchone()
        if row is None or type(row[0]) is not int or row[0] < 0:
            msg = "the story store's counter is missing or corrupt"
            raise StoryStoreError(msg)
        return int(row[0])

    @staticmethod
    def _append(  # noqa: PLR0913 — the connection, the line's story and change, and its fields
        conn: sqlite3.Connection,
        story_id: str,
        change: StoryChange,
        stamp: _Stamp,
        *,
        member: StoryMember | None = None,
        other: str | None = None,
        decision: tuple[StoryFlagName, StoryDecision] | None = None,
        note: int | None = None,
    ) -> int:
        cursor = conn.execute(
            "INSERT INTO log(story_id, change, member_kind, member_id, other_story, actor, "
            "trigger_id, at, answers, outcome, note) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                story_id,
                change.value,
                None if member is None else member.kind.value,
                None if member is None else member.id,
                other,
                stamp.actor.value,
                stamp.trigger,
                stamp.at,
                None if decision is None else _flag_text(decision[0]),
                None if decision is None else decision[1].value,
                note,
            ),
        )
        sequence = cursor.lastrowid
        if sequence is None:  # pragma: no cover — an INSERT always sets it
            msg = "the story log did not report the sequence it assigned"
            raise StoryStoreError(msg)
        return sequence

    # --- decisions on flags (ADR-0302 §§2-4) ---------------------------------

    def _followed(self, conn: sqlite3.Connection, story_id: str) -> str:
        """The story ``story_id`` was merged into, through every merge, or itself."""
        seen = {story_id}
        while True:
            header = self._stored_header(conn, story_id)
            if header is None:
                msg = f"the story store has no story {story_id!r} that its records name"
                raise StoryStoreError(msg)
            onward = header.merged_into
            if onward is None:
                return story_id
            if onward in seen:
                msg = f"story {story_id!r} is merged into a chain that loops"
                raise StoryStoreError(msg)
            seen.add(onward)
            story_id = onward

    def _flag_refusal(self, conn: sqlite3.Connection, flag: StoryFlagName) -> StoryRefusal | None:
        """``unknown_flag``, then ``already_decided``, read off the store's own records.

        A flag named by an activation is never held: understanding raises no flag
        (ADR-0303 §8). Withholding, nor is a flag concerning a story this store does not
        hold, the story that raised it, the story it names, or either as followed through
        its merges: such a flag is answered as one never raised (ADR-0383 §4:8, §8:2),
        since no flag naming a story never written could have been recorded, and a
        decision on it would write a line into a story the sight does not see (§3:2,
        §7:5). Whether a ``decided`` line already answers it is read over every story, a
        write's own check that one flag is answered once (§7:11); a line answering a
        held flag lies on the stories it concerns, which are held.

        Whether the story that raised it is held is decided first, by its home columns
        alone, so a record of a story this store does not hold is never decoded for it;
        then the version is read, as the same store holding only what it holds would read
        it; then the stories the flag names and their merges, again by the columns alone
        (§7:2, §8:2).
        """
        if flag.activation is not None or (
            flag.story is not None and not self._holds_story(conn, flag.story)
        ):
            held = False
        else:
            # A flag in a version the sight does not see by its own stamps is one never
            # raised (ADR-0452 §2:5; ADR-0383 §8:2).
            seen, params = self._version_seen("versions.version")
            row = conn.execute(
                "SELECT version, written_at, record FROM versions WHERE version = ? "  # noqa: S608 — module text; values bound
                f"AND story_id = ? AND {seen}",
                (flag.version, flag.story, *params),
            ).fetchone()
            held = (
                row is not None
                and flag.flag in _decoded(_version_from, row).flags
                and self._flag_seen(conn, flag)
            )
        if not held:
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_FLAG, flag=flag)
        answered = conn.execute(
            "SELECT 1 FROM log WHERE answers = ? AND change = ? LIMIT 1",
            (_flag_text(flag), StoryChange.DECIDED.value),
        ).fetchone()
        if answered is not None:
            return StoryRefusal(reason=StoryRefusalReason.ALREADY_DECIDED, flag=flag)
        return None

    def _flag_seen(self, conn: sqlite3.Connection, flag: StoryFlagName) -> bool:
        """Whether every story a flag names, and each as followed through its merges, is held.

        Read off each story's home columns and merge target alone, decoding no row, so
        nothing of a story this store does not hold is read, and a held story is read no
        more than the same store holding only what it holds reads it. **It decides
        whether the stories are held and validates nothing**: a story is not held where
        the file stores it and the sight does not see it, and the walk ends at a story
        already walked, a merge target that is no id, or an id the file stores no story
        under. Whatever is wrong with a held story's records is found, or not, where the
        unbound store finds it, so the two answer alike (§7:2). Unbound, every flag is.
        """
        seen_where = self._seen()
        if seen_where is None:
            return True
        where, params = seen_where
        named = [one for one in (flag.story, flag.flag.story if flag.flag else None) if one]
        for story_id in named:
            walked = {story_id}
            current = story_id
            while True:
                row = conn.execute(
                    f"SELECT merged_into, {where} FROM stories WHERE id = ?",  # noqa: S608 — module text; values bound
                    (*params, current),
                ).fetchone()
                if row is None:
                    break
                if not row[1]:
                    return False
                onward = row[0]
                if type(onward) is not str or onward in walked:
                    break
                walked.add(onward)
                current = onward
        return True

    def _concerned(self, conn: sqlite3.Connection, flag: StoryFlagName) -> list[str]:
        """The stories a held flag concerns, followed through merges, each once (§2:3)."""
        if flag.story is None or flag.flag is None:  # pragma: no cover — never held (§8)
            msg = "a held flag names its story and the flag"
            raise ValueError(msg)
        raised = [flag.story] if flag.flag.story is None else [flag.story, flag.flag.story]
        return _unique([self._followed(conn, story_id) for story_id in raised])

    def _answer_refusal(
        self, conn: sqlite3.Connection, flag: StoryFlagName, home: RecordHome | None = None
    ) -> StoryRefusal | None:
        """Refuse deciding ``flag`` in a write of ``home``, if it is refused.

        ``unknown_flag``, then ``already_decided``, then ``another_home`` naming the
        first story the flag concerns that is of another home than ``home``, since its
        ``decided`` line would be written into a story of another home (ADR-0383 §3:2,
        §4:7). ``home`` is the write's own; ``None``, for a decision that changes no
        story, takes the home of the first story the flag concerns, so a flag whose
        stories span two homes is refused. Then the stories the flag names as recorded,
        the one that raised it and the one it names, since each ``decided`` line carries
        the flag and so names them too: only a file written before these refusals holds
        a merge across homes that would part a story from the one it was merged into.
        Withholding, a flag concerning a story this store does not hold is
        ``unknown_flag`` first (§4:8), so ``another_home`` is answered between stories it
        holds alone.
        """
        if refused := self._flag_refusal(conn, flag):
            return refused
        concerned = self._concerned(conn, flag)
        own = self._home_of(conn, concerned[0]) if home is None else home
        named = [one for one in (flag.story, flag.flag.story if flag.flag else None) if one]
        return self._home_refusal(conn, own, _unique([*concerned, *named]))

    def _decide(
        self,
        conn: sqlite3.Connection,
        flag: StoryFlagName,
        outcome: StoryDecision,
        stamp: _Stamp,
        score: Score | None = None,
    ) -> list[str]:
        """Write one ``decided`` line on each story the flag concerns, as they now stand.

        A ``decided`` line changes the story it is written on, so each is narrowed to the
        privacy of ``score``, where the deciding write's rule gives one (:meth:`_narrow`).
        """
        decided = _Stamp(actor=stamp.actor, trigger=None, at=stamp.at)
        concerned = self._concerned(conn, flag)
        for story_id in concerned:
            self._append(conn, story_id, StoryChange.DECIDED, decided, decision=(flag, outcome))
        self._narrow_each(conn, score, *concerned)
        return concerned

    def _add(
        self, conn: sqlite3.Connection, story_id: str, member: StoryMember, stamp: _Stamp
    ) -> None:
        position = self._append(conn, story_id, StoryChange.ADDED, stamp, member=member)
        # An activation member is pending on the story it comes to (ADR-0300 §3:8).
        pending = self._tick(conn) if member.kind is StoryMemberKind.ACTIVATION else None
        conn.execute(
            "INSERT INTO members(story_id, kind, member_id, position, linked_at, actor, "
            "pending_since) VALUES(?, ?, ?, ?, ?, ?, ?)",
            (
                story_id,
                member.kind.value,
                member.id,
                position,
                stamp.at,
                stamp.actor.value,
                pending,
            ),
        )
        if member.kind is StoryMemberKind.STORY:
            # ADR-0390 §5:5: the write that adds a name narrows the naming story to the
            # named one's privacy, narrowing every story naming it in turn.
            named = self._stored_header(conn, member.id)
            if named is not None:
                self._narrow(conn, story_id, privacy_of(named.score))

    def _narrow(self, conn: sqlite3.Connection, story_id: str, viewers: Viewers) -> None:
        """Narrow ``story_id``'s privacy to ``viewers``, and narrow each story that names it.

        ADR-0390 §5:5, as the coordinator ruled it for the format step (A7, reading 30): a
        header's score is its creating write's, and a later write that narrows a story adds
        no speaker to it. The story takes, for each speaker its score already holds, a stamp
        of that speaker at its own lowest sureness with ``viewers``
        (:func:`~ai_assistant.core.types.narrowed_to`), so its derived say, level and home
        stay as they were (ADR-0431 §2:3) and its privacy is met with ``viewers``. In the
        same step each story holding it as a member, and so on up, is narrowed to the
        privacy of the story it holds. A narrowing is written whenever it adds a stamp the
        story did not hold, its privacy unchanged included (ADR-0433 §2:1 adds the stamp
        under every speaker), and passes the story's privacy on to each story holding it; a
        narrowing that adds no stamp changes nothing, so the walk ends, a loop a later
        check refuses included, the stamps a walk can add being finite. Every
        score is read and written inside the caller's transaction, over every story the
        file holds (ADR-0383 §7:11).
        """
        pending = [(story_id, viewers)]
        while pending:
            current, narrower = pending.pop()
            header = self._stored_header(conn, current)
            if header is None:
                continue
            narrowed = narrowed_to(header.score, narrower)
            if narrowed == header.score:
                continue
            privacy = privacy_of(narrowed)
            conn.execute(
                "UPDATE stories SET score = ? WHERE id = ?", (_score_text(narrowed), current)
            )
            pending.extend((holder, privacy) for holder in self._holders(conn, current))

    def _narrow_each(self, conn: sqlite3.Connection, score: Score | None, *stories: str) -> None:
        """Narrow each story named to ``score``'s privacy, where a changing write gives one."""
        if score is not None:
            viewers = privacy_of(score)
            for story_id in stories:
                self._narrow(conn, story_id, viewers)

    def _remove(
        self, conn: sqlite3.Connection, story_id: str, member: StoryMember, stamp: _Stamp
    ) -> None:
        conn.execute(
            "DELETE FROM members WHERE story_id = ? AND kind = ? AND member_id = ?",
            (story_id, member.kind.value, member.id),
        )
        self._append(conn, story_id, StoryChange.REMOVED, stamp, member=member)

    def _carry_notes(self, conn: sqlite3.Connection, note_ids: Sequence[int], to: str) -> None:
        """Move notes to story ``to``, each pending there from now (ADR-0300 §3:8)."""
        for note_id in note_ids:
            conn.execute(
                "UPDATE notes SET story_id = ?, pending_since = ? WHERE id = ?",
                (to, self._tick(conn), note_id),
            )

    def _carry_logged(
        self,
        conn: sqlite3.Connection,
        note_ids: Sequence[int],
        source: str,
        target: str,
        stamp: _Stamp,
    ) -> int:
        """Carry notes a split or a move names, logging each on both stories (ADR-0304 §9:6).

        Each note is logged ``note_moved_out`` on ``source`` and ``note_moved_in`` on
        ``target``, in note order, and returns how many lines that appended.
        """
        for note_id in note_ids:
            self._append(
                conn, source, StoryChange.NOTE_MOVED_OUT, stamp, other=target, note=note_id
            )
            self._append(conn, target, StoryChange.NOTE_MOVED_IN, stamp, other=source, note=note_id)
        self._carry_notes(conn, note_ids, target)
        return 2 * len(note_ids)

    def _named_notes(
        self, conn: sqlite3.Connection, story_id: str, named: Sequence[int]
    ) -> list[int]:
        """The notes named that ``story_id`` holds, in note order (ADR-0303 §6:2).

        Whoever wrote them; a name it does not hold is passed over. Bound, a note the sight
        does not see by its own stamps is one it does not hold, so a split or a move naming
        it answers as for a note never written (ADR-0452 §2:4; ADR-0383 §7:5, §8:2).
        """
        seen, params = self._note_seen()
        return sorted(
            note_id
            for note_id in _unique(named)
            if conn.execute(
                f"SELECT 1 FROM notes WHERE id = ? AND story_id = ? AND {seen}",  # noqa: S608 — module text; values bound
                (note_id, story_id, *params),
            ).fetchone()
            is not None
        )

    def _unheld_notes_refusal(self, conn: sqlite3.Connection, absorbed: str) -> StoryRefusal | None:
        """Refuse a merge whose absorbed story carries a note the sight does not hold.

        A merge carries every note of the absorbed story (ADR-0300 §3:12), so it would
        change a note the bound store does not give back: refused as a write to a story it
        does not hold (ADR-0452 §2:4; ADR-0383 §7:5, §8:2), ``unknown_story`` naming the
        absorbed story,
        in the place and the words a merge of an absorbed story never written is refused
        in. ``None`` unbound, or where every note is held.
        """
        if self._sight is None:
            return None
        seen, params = self._note_seen()
        row = conn.execute(
            f"SELECT 1 FROM notes WHERE story_id = ? AND NOT {seen} LIMIT 1",  # noqa: S608 — module text; values bound
            (absorbed, *params),
        ).fetchone()
        if row is None:
            return None
        return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id=absorbed)

    def _mint(self, conn: sqlite3.Connection, stamp: _Stamp, score: Score) -> str:
        """Mint a story id, write its row carrying its score, and log ``created``."""
        suffix = self._new_id()
        if type(suffix) is not str or not suffix.strip():
            msg = f"the story id source returned an unusable id: {describe_untrusted(suffix)}"
            raise StoryStoreError(msg)
        story_id = _checked_id(STORY_ID_PREFIX + suffix.strip())
        # A write's own check, over every story the store holds (ADR-0383 §7:11).
        if self._stored_header(conn, story_id) is not None:
            msg = f"the story id source minted {story_id!r}, which the store already holds"
            raise StoryStoreError(msg)
        sequence = self._append(conn, story_id, StoryChange.CREATED, stamp)
        conn.execute(
            "INSERT INTO stories(id, created_seq, created_at, merged_into, score) "
            "VALUES(?, ?, ?, NULL, ?)",
            (story_id, sequence, stamp.at, _score_text(score)),
        )
        return story_id

    async def _locked[T](self, fn: Callable[..., T], /, *args: object) -> T:
        async with self._lock:
            return await _run_to_completion(fn, *args)

    def _stamp(self, actor: StoryActor, trigger: str | None) -> _Stamp:
        return _Stamp(actor=actor, trigger=trigger, at=_to_micros(self._now()))

    # --- writes --------------------------------------------------------------

    async def create(  # noqa: PLR0913 — ADR-0388 §3:3 adds the first notes as a keyword
        self,
        members: Sequence[StoryMember],
        *,
        score: Score,
        actor: StoryActor,
        trigger: Identifier | None = None,
        answers: StoryFlagName | None = None,
        notes: Sequence[StoryFirstNote] = (),
    ) -> StoryOutcome:
        """Mint a story holding ``members``, scored ``score``, with its first ``notes``.

        ADR-0289 §3, ADR-0386 §2:2, ADR-0388 §3:3, ADR-0417 §6; the Protocol states the
        rest.
        """
        minted = _minting_score(score)
        named = story_members(members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        flag = _answers(answers)
        _grouping(named, flag)
        first_notes = _first_notes(notes)
        return await self._locked(
            self._create_sync,
            named,
            minted,
            checked_actor,
            checked_trigger,
            flag,
            first_notes,
        )

    def _create_sync(  # noqa: PLR0913 — ADR-0388 §3:3 adds the first notes to a create
        self,
        members: tuple[StoryMember, ...],
        score: Score,
        actor: StoryActor,
        trigger: str | None,
        flag: StoryFlagName | None,
        notes: tuple[_NoteArgs, ...],
    ) -> StoryOutcome:
        if not members:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        home = derived_home(score)
        stamp = self._stamp(actor, trigger)
        with self._transaction("create a story") as conn:
            if refused := self._members_refusal(conn, members) or self._home_refusal(
                conn, home, _story_members(members)
            ):
                return StoryOutcome(refusal=refused)
            if flag is not None and (refused := self._answer_refusal(conn, flag, home)):
                return StoryOutcome(refusal=refused)
            story_id = self._mint(conn, stamp, score)
            unique = _unique(members)
            for member in unique:
                self._add(conn, story_id, member, stamp)
            decided = (
                []
                if flag is None
                else self._decide(conn, flag, StoryDecision.GROUPED, stamp, score)
            )
            # The first notes, after the members and in the same transaction, each as an
            # append writes one to the story just minted (ADR-0388 §3:3). The story is
            # this write's own, so no sight it is bound to is asked whether it holds it
            # (§3:2), and a note writes no change-log line, as an append writes none.
            for note in notes:
                self._write_note(conn, story_id, note, stamp.at)
        return StoryOutcome(story_id=story_id, logged=1 + len(unique) + len(decided))

    async def link(  # noqa: PLR0913 — ADR-0393 §4:5 adds the score its rule gives
        self,
        story_id: Identifier,
        members: Sequence[StoryMember],
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        answers: StoryFlagName | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Add ``members`` to a story (ADR-0289 §3, ADR-0302 §4, ADR-0393 §4:5)."""
        target = _checked_id(story_id)
        named = story_members(members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        flag = _answers(answers)
        _grouping(named, flag)
        score = _changing_score(score)
        return await self._locked(
            self._link_sync, target, named, checked_actor, checked_trigger, flag, score
        )

    def _link_sync(  # noqa: PLR0913 — the story, its members, the stamp's parts, flag, score
        self,
        story_id: str,
        members: tuple[StoryMember, ...],
        actor: StoryActor,
        trigger: str | None,
        flag: StoryFlagName | None,
        score: Score | None,
    ) -> StoryOutcome:
        if not members:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        stamp = self._stamp(actor, trigger)
        with self._transaction("link to a story") as conn:
            if refused := (
                self._story_refusal(conn, story_id)
                or self._members_refusal(conn, members)
                or self._beside_refusal(conn, story_id, _story_members(members))
            ):
                return StoryOutcome(refusal=refused)
            fresh = [m for m in _unique(members) if not self._holds(conn, story_id, m)]
            for member in fresh:
                if member.kind is not StoryMemberKind.STORY:
                    continue
                chain = self._path_down(conn, member.id, story_id)
                if chain is not None:
                    # The story would hold ``member``, which already reaches the story:
                    # the loop is the story, then the chain down from the member to the
                    # story that holds it — just the story, where it would hold itself.
                    return StoryOutcome(
                        refusal=StoryRefusal(
                            reason=StoryRefusalReason.LOOP,
                            story_id=story_id,
                            loop=(story_id, *chain[:-1]),
                        )
                    )
            if flag is not None and (
                refused := self._answer_refusal(conn, flag, self._home_of(conn, story_id))
            ):
                return StoryOutcome(refusal=refused)
            for member in fresh:
                self._add(conn, story_id, member, stamp)
            self._narrow_each(conn, score, story_id)
            decided = (
                []
                if flag is None
                else self._decide(conn, flag, StoryDecision.GROUPED, stamp, score)
            )
        return StoryOutcome(story_id=story_id, logged=len(fresh) + len(decided))

    async def unlink(
        self,
        story_id: Identifier,
        members: Sequence[StoryMember],
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Remove ``members`` from a story (ADR-0289 §3, ADR-0393 §4:5)."""
        target = _checked_id(story_id)
        named = story_members(members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        score = _changing_score(score)
        return await self._locked(
            self._unlink_sync, target, named, checked_actor, checked_trigger, score
        )

    def _unlink_sync(
        self,
        story_id: str,
        members: tuple[StoryMember, ...],
        actor: StoryActor,
        trigger: str | None,
        score: Score | None,
    ) -> StoryOutcome:
        if not members:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        stamp = self._stamp(actor, trigger)
        with self._transaction("unlink from a story") as conn:
            if refused := self._story_refusal(conn, story_id) or self._members_refusal(
                conn, members
            ):
                return StoryOutcome(refusal=refused)
            held = [m for m in _unique(members) if self._holds(conn, story_id, m)]
            for member in held:
                self._remove(conn, story_id, member, stamp)
            self._narrow_each(conn, score, story_id)
        return StoryOutcome(story_id=story_id, logged=len(held))

    async def merge(  # noqa: PLR0913 — ADR-0393 §4:5 adds the score its rule gives
        self,
        story_id: Identifier,
        into: Identifier,
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        answers: StoryFlagName | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Merge story ``story_id`` into story ``into`` (ADR-0289 §3, ADR-0300 §3)."""
        absorbed = _checked_id(story_id)
        target = _checked_id(into)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        flag = _answers(answers)
        score = _changing_score(score)
        return await self._locked(
            self._merge_sync, absorbed, target, checked_actor, checked_trigger, flag, score
        )

    def _merge_sync(  # noqa: PLR0913 — both stories, the stamp's parts, flag, score
        self,
        absorbed: str,
        target: str,
        actor: StoryActor,
        trigger: str | None,
        flag: StoryFlagName | None,
        score: Score | None,
    ) -> StoryOutcome:
        stamp = self._stamp(actor, trigger)
        try:
            with self._transaction("merge stories") as conn:
                # A merge moves every member and note of the absorbed story into the
                # target, so the two are of one home (ADR-0383 §3:2, §4:7), and names
                # no story of another home in any membership it writes.
                if refused := (
                    self._story_refusal(conn, absorbed)
                    or self._unheld_notes_refusal(conn, absorbed)
                    or self._story_refusal(conn, target)
                    or self._beside_refusal(conn, absorbed, [target])
                    or self._merge_home_refusal(conn, absorbed, target)
                ):
                    return StoryOutcome(refusal=refused)
                if absorbed == target:
                    return StoryOutcome(
                        refusal=StoryRefusal(
                            reason=StoryRefusalReason.SELF_MERGE, story_id=absorbed
                        )
                    )
                # The flag is read off the records before the merge writes anything,
                # and reported only after the merge's own loop check (ADR-0302 §4:5);
                # the homes of the stories it concerns are judged then too.
                flag_refused = (
                    None
                    if flag is None
                    else self._answer_refusal(conn, flag, self._home_of(conn, target))
                )
                logged = self._merge_writes(conn, absorbed, target, stamp)
                # ADR-0393 §4:5: each story the write changes takes the meet of its
                # score and the one the write's own rule gives.
                self._narrow_each(conn, score, target, absorbed)
                # Every edge the merge added touches the target — it gained the
                # absorbed story's members, and the absorbed story's holders gained
                # it — so any loop the merge closed runs through the target.
                for child in self._story_children(conn, target):
                    chain = self._path_down(conn, child, target)
                    if chain is not None:
                        raise _Refused(
                            StoryRefusal(
                                reason=StoryRefusalReason.LOOP,
                                story_id=target,
                                loop=(target, *chain[:-1]),
                            )
                        )
                if flag_refused is not None:
                    raise _Refused(flag_refused)
                if flag is not None:
                    logged += len(self._decide(conn, flag, StoryDecision.MERGED, stamp, score))
        except _Refused as refused:
            return StoryOutcome(refusal=refused.refusal)
        return StoryOutcome(story_id=target, logged=logged)

    @staticmethod
    def _story_children(conn: sqlite3.Connection, story_id: str) -> list[str]:
        rows = conn.execute(
            "SELECT member_id FROM members WHERE story_id = ? AND kind = ? ORDER BY position",
            (story_id, StoryMemberKind.STORY.value),
        ).fetchall()
        return [row[0] for row in rows]

    def _merge_writes(
        self, conn: sqlite3.Connection, absorbed: str, target: str, stamp: _Stamp
    ) -> int:
        """Apply a merge's writes, returning how many log lines they appended."""
        self._append(conn, absorbed, StoryChange.MERGED_INTO, stamp, other=target)
        self._append(conn, target, StoryChange.ABSORBED, stamp, other=absorbed)
        logged = 2
        target_member = StoryMember(kind=StoryMemberKind.STORY, id=target)
        for member in self._member_rows(conn, absorbed):
            self._remove(conn, absorbed, member, stamp)
            logged += 1
            if member == target_member or self._holds(conn, target, member):
                continue
            self._add(conn, target, member, stamp)
            logged += 1
        absorbed_member = StoryMember(kind=StoryMemberKind.STORY, id=absorbed)
        for holder in self._holders(conn, absorbed):
            self._remove(conn, holder, absorbed_member, stamp)
            logged += 1
            if holder == target or self._holds(conn, holder, target_member):
                continue
            self._add(conn, holder, target_member, stamp)
            logged += 1
        conn.execute("UPDATE stories SET merged_into = ? WHERE id = ?", (target, absorbed))
        # The target folds the absorbed story in, so it is narrowed to the absorbed story's
        # privacy, and every story naming the target narrows with it (ADR-0390 §5:5). The
        # absorbed story's own score does not change.
        gone = self._stored_header(conn, absorbed)
        assert gone is not None  # noqa: S101 — the refusals found it
        self._narrow(conn, target, privacy_of(gone.score))
        # The absorbed story's notes go with it (ADR-0300 §3:12).
        rows = conn.execute(
            "SELECT id FROM notes WHERE story_id = ? ORDER BY id", (absorbed,)
        ).fetchall()
        self._carry_notes(conn, [row[0] for row in rows], target)
        return logged

    async def split(  # noqa: PLR0913 — ADR-0302 §4:2 adds ``answers`` as a keyword to this operation
        self,
        story_id: Identifier,
        members: Sequence[StoryMember],
        *,
        score: Score,
        actor: StoryActor,
        trigger: Identifier | None = None,
        notes: Sequence[StoryNoteId] = (),
        answers: StoryFlagName | None = None,
    ) -> StoryOutcome:
        """Move a non-empty subset of a story's members into a new story (ADR-0289 §3)."""
        source = _checked_id(story_id)
        named = story_members(members)
        score = _checked_score(score)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        named_notes = story_note_ids(notes)
        flag = _answers(answers)
        return await self._locked(
            self._split_sync,
            source,
            named,
            score,
            checked_actor,
            checked_trigger,
            named_notes,
            flag,
        )

    def _split_sync(  # noqa: PLR0913 — the story, its members, the score, the stamp's parts, notes, flag
        self,
        story_id: str,
        members: tuple[StoryMember, ...],
        score: Score,
        actor: StoryActor,
        trigger: str | None,
        notes: tuple[int, ...],
        flag: StoryFlagName | None,
    ) -> StoryOutcome:
        if not members:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        stamp = self._stamp(actor, trigger)
        with self._transaction("split a story") as conn:
            # The story a split mints takes the home of the story split (ADR-0386 §2:3),
            # so a story member of another home is refused as a create's is.
            if refused := (
                self._story_refusal(conn, story_id)
                or self._members_refusal(conn, members)
                or self._beside_refusal(conn, story_id, _story_members(members))
            ):
                return StoryOutcome(refusal=refused)
            for member in members:
                if not self._holds(conn, story_id, member):
                    return StoryOutcome(
                        refusal=StoryRefusal(
                            reason=StoryRefusalReason.NOT_A_MEMBER,
                            story_id=story_id,
                            member=member,
                        )
                    )
            moving = set(members)
            moved = [m for m in self._member_rows(conn, story_id) if m in moving]
            carried = self._named_notes(conn, story_id, notes)
            if refused := _note_not_held(story_id, actor, notes, carried):
                return StoryOutcome(refusal=refused)
            if flag is not None and (
                refused := self._answer_refusal(conn, flag, self._home_of(conn, story_id))
            ):
                return StoryOutcome(refusal=refused)
            source = self._header(conn, story_id)
            assert source is not None  # noqa: S101 — the story refusal above found it
            # The story a split mints is written from the story it is split from: it takes
            # that story's score narrowed to the privacy of the score its caller's rule
            # gives, so that story's home, say and level (ADR-0386 §2:3) and the two
            # privacies met exactly, adding no voice (ADR-0436 §4:1, `narrowed_to_the_meet`).
            narrower = privacy_of(score)
            split_off = self._mint(conn, stamp, narrowed_to_the_meet(source.score, narrower))
            # The story split is changed by the write too, so it is narrowed alike.
            self._narrow(conn, story_id, narrower)
            self._append(conn, story_id, StoryChange.SPLIT_OFF, stamp, other=split_off)
            self._append(conn, split_off, StoryChange.SPLIT_OFF, stamp, other=story_id)
            for member in moved:
                self._remove(conn, story_id, member, stamp)
                self._add(conn, split_off, member, stamp)
            noted = self._carry_logged(conn, carried, story_id, split_off, stamp)
            decided = (
                [] if flag is None else self._decide(conn, flag, StoryDecision.SPLIT, stamp, score)
            )
        return StoryOutcome(story_id=split_off, logged=3 + 2 * len(moved) + noted + len(decided))

    async def move(  # noqa: PLR0913 — ADR-0302 §4:2 and ADR-0303 §6:2 add keywords to this operation
        self,
        story_id: Identifier,
        to: Identifier,
        members: Sequence[StoryMember] = (),
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        notes: Sequence[StoryNoteId] = (),
        answers: StoryFlagName | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Move activation members, notes, or both (ADR-0300 §3, ADR-0303 §6, ADR-0304 §9)."""
        source = _checked_id(story_id)
        target = _checked_id(to)
        named = _move_members(source, target, members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        named_notes = story_note_ids(notes)
        flag = _answers(answers)
        score = _changing_score(score)
        return await self._locked(
            self._move_sync,
            source,
            target,
            named,
            checked_actor,
            checked_trigger,
            named_notes,
            flag,
            score,
        )

    def _move_sync(  # noqa: PLR0913 — both stories, the members, the stamp's parts, notes, flag, score
        self,
        source: str,
        target: str,
        members: tuple[StoryMember, ...],
        actor: StoryActor,
        trigger: str | None,
        notes: tuple[int, ...],
        flag: StoryFlagName | None,
        score: Score | None,
    ) -> StoryOutcome:
        # A move naming no member is a note move where it names a note (ADR-0304 §9:1-§9:2).
        if not members and not notes:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        stamp = self._stamp(actor, trigger)
        with self._transaction("move story members") as conn:
            # A move puts members and notes of one story into the other (ADR-0383 §4:7).
            if refused := (
                self._story_refusal(conn, source)
                or self._story_refusal(conn, target)
                or self._beside_refusal(conn, source, [target])
            ):
                return StoryOutcome(refusal=refused)
            for member in members:
                if not self._holds(conn, source, member):
                    return StoryOutcome(
                        refusal=StoryRefusal(
                            reason=StoryRefusalReason.NOT_A_MEMBER,
                            story_id=source,
                            member=member,
                        )
                    )
            moving = set(members)
            moved = [m for m in self._member_rows(conn, source) if m in moving]
            carried = self._named_notes(conn, source, notes)
            if refused := _notes_refusal(source, actor, notes, carried, members=members):
                return StoryOutcome(refusal=refused)
            if flag is not None and (
                refused := self._answer_refusal(conn, flag, self._home_of(conn, source))
            ):
                return StoryOutcome(refusal=refused)
            logged = 0
            for member in moved:
                self._remove(conn, source, member, stamp)
                logged += 1
                if self._holds(conn, target, member):
                    continue
                self._add(conn, target, member, stamp)
                logged += 1
            logged += self._carry_logged(conn, carried, source, target, stamp)
            # ADR-0393 §4:5: each story the write changes takes the meet.
            self._narrow_each(conn, score, source, target)
            if flag is not None:
                logged += len(self._decide(conn, flag, StoryDecision.MOVED, stamp, score))
        return StoryOutcome(story_id=target, logged=logged)

    async def leave_flag(
        self,
        flag: StoryFlagName,
        *,
        actor: StoryActor,
        outcome: StoryDecision = StoryDecision.LEFT,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Record a decision on a flag that changed no story (ADR-0302 §4:1, ADR-0303 §8)."""
        checked = _answers(flag)
        if checked is None:
            msg = "leave_flag takes the flag it decides"
            raise ValueError(msg)
        checked_actor, _ = _checked_write(actor, None)
        recorded = _leave_outcome(outcome)
        score = _changing_score(score)
        return await self._locked(self._leave_flag_sync, checked, checked_actor, recorded, score)

    def _leave_flag_sync(
        self,
        flag: StoryFlagName,
        actor: StoryActor,
        outcome: StoryDecision,
        score: Score | None,
    ) -> StoryOutcome:
        stamp = self._stamp(actor, None)
        with self._transaction("leave a flag") as conn:
            if refused := self._answer_refusal(conn, flag):
                return StoryOutcome(refusal=refused)
            decided = self._decide(conn, flag, outcome, stamp, score)
        return StoryOutcome(story_id=decided[0], logged=len(decided))

    # --- the notes and the summary: writes (ADR-0300 §3) ----------------------

    async def append_note(  # noqa: PLR0913 — ADR-0417 §6 gives the note its score as a keyword
        self,
        story_id: Identifier,
        text: str,
        *,
        author: StoryNoteAuthor,
        score: Score,
        written_during: Identifier | None = None,
        outside: bool = False,
    ) -> StoryNoteOutcome:
        """Write a note to a story, pending there (ADR-0303 §2, §4:7, ADR-0417 §6)."""
        target = _checked_id(story_id)
        checked = _note_args(
            text,
            author=author,
            written_during=written_during,
            outside=outside,
            score=score,
        )
        return await self._locked(self._append_note_sync, target, checked)

    def _append_note_sync(self, story_id: str, note: _NoteArgs) -> StoryNoteOutcome:
        at = _to_micros(self._now())
        with self._transaction("write a story note") as conn:
            if refused := self._summary_refusal(conn, story_id):
                return StoryNoteOutcome(refusal=refused)
            written = self._write_note(conn, story_id, note, at)
        return StoryNoteOutcome(note=written)

    def _write_note(
        self, conn: sqlite3.Connection, story_id: str, note: _NoteArgs, at: int
    ) -> StoryNote:
        """Write one note to a story found standing, pending there, and return it."""
        note_id = self._tick(conn)
        written = _decoded(
            lambda: StoryNote(
                note_id=note_id,
                text=note.text,
                author=note.author,
                written_during=note.written_during,
                outside=note.outside,
                written_at=_instant_from(at),
                score=note.score,
            )
        )
        self._insert_note(conn, story_id, written, pending=note_id)
        return written

    @staticmethod
    def _insert_note(
        conn: sqlite3.Connection, story_id: str, note: StoryNote, *, pending: int | None
    ) -> None:
        conn.execute(
            "INSERT INTO notes(id, story_id, text, author, written_during, outside, "
            "written_at, pending_since, score) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                note.note_id,
                story_id,
                note.text,
                note.author.value,
                note.written_during,
                int(note.outside),
                _to_micros(note.written_at),
                pending,
                _score_text(note.score),
            ),
        )

    def _pending(self, table: str, took_in: str, record: str) -> tuple[str, list[object]]:
        """The condition that a ``notes`` or ``members`` row is pending, as this store reads it.

        Unbound, the stored column alone: pending from when the record came to its story
        until a version took it in. Bound, a version the sight does not hold is one never
        written (ADR-0452 §2:2), so it took nothing in for that sight: a record is pending
        where the column says so, and also where the version that took in its present stay
        on the story, the newest of the story's versions naming it in ``took_in``, is not
        one the sight holds, or where no version names it. A record that came to the story
        again after a version took it in is pending there afresh (ADR-0300 §3:8), so an
        earlier version that took in an earlier stay does not count.

        Args:
            table: The table read, whose row is the record: ``notes`` or ``members``.
            took_in: The version record's list naming such records as taken in.
            record: The row's column holding the identity that list names.
        """
        stored = f"{table}.pending_since IS NOT NULL"
        if self._sight is None:
            return stored, []
        took = (
            f"(SELECT MAX(tv.version) FROM versions tv, json_each(tv.record, '$.{took_in}') tj "  # noqa: S608 — module text; values bound
            f"WHERE tv.story_id = {table}.story_id AND tj.value = {table}.{record})"
        )
        held, params = self._version_seen(took)
        return f"({stored} OR NOT {held})", params

    def _summary_refusal(
        self, conn: sqlite3.Connection, story_id: str
    ) -> StorySummaryRefusal | None:
        """Refuse a note or summary write to a story that is unknown or merged."""
        header = self._header(conn, story_id)
        if header is None:
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.UNKNOWN_STORY, story_id=story_id
            )
        if header.merged_into is not None:
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.MERGED_STORY,
                story_id=story_id,
                merged_into=header.merged_into,
            )
        return None

    async def write_summary(
        self,
        story_id: Identifier,
        draft: StorySummaryDraft,
        *,
        as_of: int,
    ) -> StorySummaryOutcome:
        """Write a new summary and its version, and no note (ADR-0303 §4)."""
        target = _checked_id(story_id)
        checked = _summary_draft(target, draft)
        basis = check_story_as_of(as_of)
        return await self._locked(self._write_summary_sync, target, checked, basis)

    def _write_summary_sync(
        self, story_id: str, draft: StorySummaryDraft, as_of: int
    ) -> StorySummaryOutcome:
        at = _instant_from(_to_micros(self._now()))
        with self._transaction("write a story's summary") as conn:
            if refused := self._summary_refusal(conn, story_id):
                return StorySummaryOutcome(refusal=refused)
            if as_of > self._ticks(conn):
                msg = "a summary's as_of is one no read of this store has returned"
                raise ValueError(msg)
            if refused := self._draft_refusal(conn, story_id, draft, as_of):
                return StorySummaryOutcome(refusal=refused)
            version = self._summary_writes(conn, story_id, draft, as_of, at)
        return StorySummaryOutcome(version=version)

    def _draft_refusal(
        self, conn: sqlite3.Connection, story_id: str, draft: StorySummaryDraft, as_of: int
    ) -> StorySummaryRefusal | None:
        """The first of the summary's refusals a draft meets after the story's own, if any.

        ADR-0303 §4:4: ``summary_moved_on``, a flag's unknown story, a summary version read
        naming an unknown story (§4:2), ``not_held``, ``over_cap``; ADR-0383 §4:7's
        ``another_home`` sits after the unknown stories and before ``not_held``.

        Raises:
            ValueError: If a summary version read names a version its story's log does not
                hold: an identity naming nothing is malformed (§4:2).
        """
        newest = conn.execute(
            "SELECT MAX(version) FROM versions WHERE story_id = ?", (story_id,)
        ).fetchone()[0]
        if newest is not None and newest > as_of:
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.SUMMARY_MOVED_ON, story_id=story_id
            )
        for flag in draft.flags:
            if flag.story is not None and self._header(conn, flag.story) is None:
                return StorySummaryRefusal(
                    reason=StorySummaryRefusalReason.UNKNOWN_STORY, story_id=flag.story
                )
        for read in draft.read_pages:
            if self._header(conn, read.story) is None:
                return StorySummaryRefusal(
                    reason=StorySummaryRefusalReason.UNKNOWN_STORY, story_id=read.story
                )
            # A version the sight does not see by its own stamps is one never written
            # (ADR-0452 §2:5; ADR-0383 §8:2), named as such.
            seen, params = self._version_seen("versions.version")
            if (
                conn.execute(
                    f"SELECT 1 FROM versions WHERE version = ? AND story_id = ? AND {seen}",  # noqa: S608 — module text; values bound
                    (read.version, read.story, *params),
                ).fetchone()
                is None
            ):
                msg = "a summary version read names a version its story's log does not hold"
                raise ValueError(msg)
        if refused := self._draft_home_refusal(conn, story_id, draft) or self._not_held(
            conn, story_id, draft
        ):
            return refused
        if _summary_size(draft) > STORY_SUMMARY_CAP_CHARS:
            return StorySummaryRefusal(reason=StorySummaryRefusalReason.OVER_CAP, story_id=story_id)
        return None

    def _draft_home_refusal(
        self, conn: sqlite3.Connection, story_id: str, draft: StorySummaryDraft
    ) -> StorySummaryRefusal | None:
        """Refuse a version naming a story of another home than ``story_id`` (ADR-0383 §4:7).

        The flags' stories first, then the summary versions read, each already found
        held; each named story's own home is compared, never followed through its merges.
        """
        home = self._home_of(conn, story_id)
        named = [flag.story for flag in draft.flags if flag.story is not None]
        for other in [*named, *(read.story for read in draft.read_pages)]:
            if self._home_of(conn, other) != home:
                return StorySummaryRefusal(
                    reason=StorySummaryRefusalReason.ANOTHER_HOME, story_id=other
                )
        return None

    def _not_held(
        self, conn: sqlite3.Connection, story_id: str, draft: StorySummaryDraft
    ) -> StorySummaryRefusal | None:
        """The first thing a draft takes in that its story does not hold.

        ADR-0302 §7: the episodes taken in, then the notes taken in, each against what
        the story holds inside the write's own transaction.
        """
        for activation in draft.took_in_episodes:
            member = StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation)
            if not self._holds(conn, story_id, member):
                return StorySummaryRefusal(
                    reason=StorySummaryRefusalReason.NOT_HELD,
                    story_id=story_id,
                    activation=activation,
                )
        # ADR-0452 §2:3, ADR-0383 §7:5: a note the sight does not see by its own stamps
        # is not held.
        seen, seen_params = self._note_seen()
        for note_id in draft.took_in_notes:
            row = conn.execute(
                f"SELECT 1 FROM notes WHERE id = ? AND story_id = ? AND {seen}",  # noqa: S608 — module text; values bound
                (note_id, story_id, *seen_params),
            ).fetchone()
            if row is None:
                return StorySummaryRefusal(
                    reason=StorySummaryRefusalReason.NOT_HELD, story_id=story_id, note=note_id
                )
        return None

    def _summary_writes(
        self,
        conn: sqlite3.Connection,
        story_id: str,
        draft: StorySummaryDraft,
        as_of: int,
        at: datetime,
    ) -> StorySummaryVersion:
        """Take in, keep the new summary and append its version, writing no note (ADR-0303 §4).

        The new summary is a row of its own beside every summary before it (ADR-0347 §2),
        so the summary it succeeds stays as it was written.
        """
        took_notes = [
            note_id
            for note_id in _unique(draft.took_in_notes)
            if conn.execute(
                "UPDATE notes SET pending_since = NULL WHERE id = ? AND story_id = ? "
                "AND pending_since IS NOT NULL AND pending_since <= ?",
                (note_id, story_id, as_of),
            ).rowcount
        ]
        took_episodes = [
            activation
            for activation in _unique(draft.took_in_episodes)
            if conn.execute(
                "UPDATE members SET pending_since = NULL WHERE story_id = ? AND kind = ? "
                "AND member_id = ? AND pending_since IS NOT NULL AND pending_since <= ?",
                (story_id, _ACTIVATION, activation, as_of),
            ).rowcount
        ]
        # The scores of this store's records the version is written from, read before the
        # version is ticked, so the version it replaces is this story's newest, each taken
        # together with the draft's (ADR-0417 §6's row, §4:5).
        score = functools.reduce(
            scores_together, self._written_from(conn, story_id, draft), draft.score
        )
        version = StorySummaryVersion(
            version=self._tick(conn),
            written_at=at,
            took_in_notes=tuple(took_notes),
            took_in_episodes=tuple(took_episodes),
            read_pages=tuple(_unique(draft.read_pages)),
            flags=draft.flags,
            outside=draft.outside,
            score=score,
        )
        record = version.model_dump(mode="json", exclude={"version", "written_at"})
        conn.execute(
            "INSERT INTO versions(version, story_id, written_at, record) VALUES(?, ?, ?, ?)",
            (version.version, story_id, _to_micros(at), json.dumps(record)),
        )
        conn.execute(
            "INSERT INTO summaries(version, story_id, written_at, lines, outside) "
            "VALUES(?, ?, ?, ?, ?)",
            (
                version.version,
                story_id,
                _to_micros(at),
                json.dumps([line.model_dump(mode="json") for line in draft.lines]),
                int(draft.outside),
            ),
        )
        return version

    @staticmethod
    def _written_from(
        conn: sqlite3.Connection, story_id: str, draft: StorySummaryDraft
    ) -> list[Score]:
        """The scores of the records of this store a summary version is written from.

        ADR-0417 §6's row: each note the draft names as taken in, which the write's checks
        found the story holding; each summary version it names as read, which they found
        held; and the story's newest version, the one this write replaces, where it has
        one. Read inside the write's own transaction.

        Raises:
            StoryStoreError: If a stored score or version does not decode.
        """
        held: list[Score] = []
        for note_id in _unique(draft.took_in_notes):
            row = conn.execute(
                "SELECT score FROM notes WHERE id = ? AND story_id = ?",
                (note_id, story_id),
            ).fetchone()
            if row is not None:
                held.append(_decoded(_score_from, row[0]))
        read = [(one.story, one.version) for one in _unique(draft.read_pages)]
        newest = conn.execute(
            "SELECT version FROM versions WHERE story_id = ? ORDER BY version DESC LIMIT 1",
            (story_id,),
        ).fetchone()
        if newest is not None:
            read.append((story_id, newest[0]))
        for other, number in read:
            row = conn.execute(
                "SELECT version, written_at, record FROM versions WHERE version = ? "
                "AND story_id = ?",
                (number, other),
            ).fetchone()
            if row is not None:
                held.append(_decoded(_version_from, row).score)
        return held

    # --- reads ---------------------------------------------------------------

    async def header(self, story_id: Identifier) -> StoryHeader | None:
        """Read a story's header (ADR-0289 §3)."""
        target = _checked_id(story_id)
        return await self._locked(self._header_sync, target)

    def _header_sync(self, story_id: str) -> StoryHeader | None:
        with self._transaction("read a story", immediate=False) as conn:
            return self._header(conn, story_id)

    async def view(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryViewPage | None:
        """Read a page of a story's clean view, in link order (ADR-0289 §3)."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        return await self._locked(self._view_sync, target, cursor, limit)

    def _view_sync(self, story_id: str, cursor: int | None, limit: int) -> StoryViewPage | None:
        with self._transaction("read a story's view", immediate=False) as conn:
            header = self._header(conn, story_id)
            if header is None:
                return None
            count = conn.execute(
                "SELECT COUNT(*) FROM members WHERE story_id = ?", (story_id,)
            ).fetchone()[0]
            rows = conn.execute(
                "SELECT position, kind, member_id, linked_at, actor FROM members "
                "WHERE story_id = ? AND position > ? ORDER BY position LIMIT ?",
                (story_id, -1 if cursor is None else cursor, limit + 1),
            ).fetchall()
        entries = [_decoded(_entry_from, row) for row in rows[:limit]]
        more = len(rows) > limit
        return _decoded(
            lambda: StoryViewPage(
                story=header,
                member_count=count,
                entries=tuple(entries),
                next_cursor=entries[-1].position if more else None,
            )
        )

    async def log(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryLogPage | None:
        """Read a page of a story's change log, in sequence order (ADR-0289 §3)."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        return await self._locked(self._log_sync, target, cursor, limit)

    def _log_sync(self, story_id: str, cursor: int | None, limit: int) -> StoryLogPage | None:
        with self._transaction("read a story's log", immediate=False) as conn:
            header = self._header(conn, story_id)
            if header is None:
                return None
            rows = conn.execute(
                "SELECT sequence, story_id, change, member_kind, member_id, other_story, "
                "actor, trigger_id, at, answers, outcome, note FROM log "
                "WHERE story_id = ? AND sequence > ? ORDER BY sequence LIMIT ?",
                (story_id, -1 if cursor is None else cursor, limit + 1),
            ).fetchall()
        lines = [_decoded(_line_from, row) for row in rows[:limit]]
        more = len(rows) > limit
        return _decoded(
            lambda: StoryLogPage(
                story=header,
                lines=tuple(lines),
                next_cursor=lines[-1].sequence if more else None,
            )
        )

    async def stories(
        self,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryPage:
        """Read a page of every story the store holds, newest first (ADR-0289 §3)."""
        check_story_page(cursor, limit)
        return await self._locked(self._stories_sync, cursor, limit)

    def _stories_sync(self, cursor: int | None, limit: int) -> StoryPage:
        # Withholding, the sight narrows the rows before the order, the limit and the
        # cursor, so a page holds ``limit`` stories it holds and a cursor's next page
        # passes over a story it does not hold without counting it (ADR-0383 §7:2, §8:1).
        where, params = self._seen() or ("1", [])
        with self._transaction("list stories", immediate=False) as conn:
            if cursor is None:
                rows = conn.execute(
                    f"SELECT {_HEADER_COLUMNS}, created_seq FROM stories "  # noqa: S608 — module text; values bound
                    f"WHERE {where} ORDER BY created_seq DESC LIMIT ?",
                    (*params, limit + 1),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT {_HEADER_COLUMNS}, created_seq FROM stories "  # noqa: S608 — module text; values bound
                    f"WHERE created_seq < ? AND {where} ORDER BY created_seq DESC LIMIT ?",
                    (cursor, *params, limit + 1),
                ).fetchall()
        kept = rows[:limit]
        headers = [_decoded(_header_from, row) for row in kept]
        more = len(rows) > limit
        return _decoded(
            lambda: StoryPage(stories=tuple(headers), next_cursor=kept[-1][4] if more else None)
        )

    async def stories_of(self, member: StoryMember) -> tuple[StoryHeader, ...]:
        """Read the stories ``member`` belongs to directly, newest first (ADR-0289 §3)."""
        (named,) = story_members((member,))
        return await self._locked(self._stories_of_sync, named)

    def _stories_of_sync(self, member: StoryMember) -> tuple[StoryHeader, ...]:
        where, params = self._seen(table="s") or ("1", [])
        with self._transaction("read a member's stories", immediate=False) as conn:
            rows = conn.execute(
                "SELECT s.id, s.created_at, s.merged_into, s.score "  # noqa: S608 — module text; values bound
                "FROM members m "
                "JOIN stories s ON s.id = m.story_id "
                f"WHERE m.kind = ? AND m.member_id = ? AND {where} ORDER BY s.created_seq DESC",
                (member.kind.value, member.id, *params),
            ).fetchall()
        return tuple(_decoded(_header_from, row) for row in rows)

    # --- the notes and the summary: reads (ADR-0300 §3) -----------------------

    async def current_summary(self, story_id: Identifier) -> StorySummaryState | None:
        """Read a story's summary with the notes and episodes pending on it."""
        target = _checked_id(story_id)
        return await self._locked(self._current_summary_sync, target)

    def _current_summary_sync(self, story_id: str) -> StorySummaryState | None:
        with self._transaction("read a story's summary", immediate=False) as conn:
            header = self._header(conn, story_id)
            if header is None:
                return None
            as_of = self._ticks(conn)
            # A version or a note the sight does not see by its own stamps is one never
            # written (ADR-0452 §2:1, §2:2): the summary is the newest one held.
            kept, kept_params = self._version_seen("summaries.version")
            summary_row = conn.execute(
                "SELECT version, written_at, lines, outside FROM summaries "  # noqa: S608 — module text; values bound
                f"WHERE story_id = ? AND {kept} ORDER BY version DESC LIMIT 1",
                (story_id, *kept_params),
            ).fetchone()
            seen, seen_params = self._note_seen()
            # What is pending is read against the versions the sight holds (ADR-0452
            # §2:2): a record only a version it does not hold took in is pending for it.
            notes_pending, notes_params = self._pending("notes", "took_in_notes", "id")
            note_rows = conn.execute(
                f"SELECT {_NOTE_COLUMNS} FROM notes "  # noqa: S608 — module text; values bound
                f"WHERE story_id = ? AND {notes_pending} AND {seen} ORDER BY id",
                (story_id, *notes_params, *seen_params),
            ).fetchall()
            members_pending, members_params = self._pending(
                "members", "took_in_episodes", "member_id"
            )
            episode_rows = conn.execute(
                "SELECT member_id FROM members WHERE story_id = ? AND kind = ? "  # noqa: S608 — module text; values bound
                f"AND {members_pending} ORDER BY position",
                (story_id, _ACTIVATION, *members_params),
            ).fetchall()
        summary = None if summary_row is None else _decoded(_summary_from, summary_row)
        notes = tuple(_decoded(_note_from, row) for row in note_rows)
        return _decoded(
            lambda: StorySummaryState(
                story=header,
                summary=summary,
                pending_notes=notes,
                pending_episodes=tuple(row[0] for row in episode_rows),
                as_of=as_of,
            )
        )

    async def notes(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryNoteList | None:
        """Read a page of the notes a story holds, in the order they were written."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        return await self._locked(self._notes_sync, target, cursor, limit)

    def _notes_sync(self, story_id: str, cursor: int | None, limit: int) -> StoryNoteList | None:
        with self._transaction("read a story's notes", immediate=False) as conn:
            header = self._header(conn, story_id)
            if header is None:
                return None
            # Applied before the page is cut, so a note not seen is no gap and no count
            # (ADR-0452 §2:2).
            seen, seen_params = self._note_seen()
            rows = conn.execute(
                f"SELECT {_NOTE_COLUMNS} FROM notes "  # noqa: S608 — module text; values bound
                f"WHERE story_id = ? AND id > ? AND {seen} "
                "ORDER BY id LIMIT ?",
                (story_id, -1 if cursor is None else cursor, *seen_params, limit + 1),
            ).fetchall()
        notes = [_decoded(_note_from, row) for row in rows[:limit]]
        more = len(rows) > limit
        return _decoded(
            lambda: StoryNoteList(
                story=header,
                notes=tuple(notes),
                next_cursor=notes[-1].note_id if more else None,
            )
        )

    async def summary_versions(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StorySummaryVersionList | None:
        """Read a page of a story's version log, oldest first."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        return await self._locked(self._versions_sync, target, cursor, limit)

    def _versions_sync(
        self, story_id: str, cursor: int | None, limit: int
    ) -> StorySummaryVersionList | None:
        with self._transaction("read a story's summary versions", immediate=False) as conn:
            header = self._header(conn, story_id)
            if header is None:
                return None
            seen, seen_params = self._version_seen("versions.version")
            rows = conn.execute(
                "SELECT version, written_at, record FROM versions "  # noqa: S608 — module text; values bound
                f"WHERE story_id = ? AND version > ? AND {seen} ORDER BY version LIMIT ?",
                (story_id, -1 if cursor is None else cursor, *seen_params, limit + 1),
            ).fetchall()
        versions = [_decoded(_version_from, row) for row in rows[:limit]]
        more = len(rows) > limit
        return _decoded(
            lambda: StorySummaryVersionList(
                story=header,
                versions=tuple(versions),
                next_cursor=versions[-1].version if more else None,
            )
        )

    async def summary_at(self, story_id: Identifier, version: int) -> StorySummary | None:
        """Read the summary a version of a story wrote, as it was written (ADR-0347 §2:4)."""
        target = _checked_id(story_id)
        wanted = check_story_version(version)
        return await self._locked(self._summary_at_sync, target, wanted)

    def _summary_at_sync(self, story_id: str, version: int) -> StorySummary | None:
        """The kept summary.

        Bound, a story this store does not hold has no summary it gives back (ADR-0383
        §3:2, §8:2), and nor does a version the sight does not see by its own stamps.
        """
        with self._transaction("read a kept summary", immediate=False) as conn:
            if not self._holds_story(conn, story_id):
                return None
            seen, seen_params = self._version_seen("summaries.version")
            row = conn.execute(
                "SELECT version, written_at, lines, outside FROM summaries "  # noqa: S608 — module text; values bound
                f"WHERE version = ? AND story_id = ? AND {seen}",
                (version, story_id, *seen_params),
            ).fetchone()
            if row is None:
                return None
        return _decoded(_summary_from, row)

    async def position(self) -> int:
        """Read where the store's one sequence stands (ADR-0347 §2:5).

        A store-wide figure that counts writes, answered alike bound or not (ADR-0383
        §8:5).
        """
        return await self._locked(self._position_sync)

    def _position_sync(self) -> int:
        with self._transaction("read the story store's position", immediate=False) as conn:
            return self._ticks(conn)

    # --- the export (ADR-0385 §6:4, §11) ---------------------------------------

    async def export(self) -> StoryExport:
        """Read every story this store holds, whole, for its export (ADR-0385 §11)."""
        return await self._locked(self._export_sync)

    def _export_sync(self) -> StoryExport:
        # One reading for the stories and every part of each. Bound, the sight narrows
        # the stories as :meth:`stories` narrows them; a log line and a member entry are
        # read with their story (ADR-0442 §9:5), and a note, a version and the summary it
        # wrote also by their own stamps (ADR-0420 §6:7); unbound, every story is read,
        # and a row whose score cannot be read reports a corrupt row, as that list does.
        where, params = self._seen() or ("1", [])
        with self._transaction("export the story store", immediate=False) as conn:
            rows = conn.execute(
                f"SELECT {_HEADER_COLUMNS} FROM stories "  # noqa: S608 — module text; values bound
                f"WHERE {where} ORDER BY created_seq DESC",
                params,
            ).fetchall()
            stories = [self._exported(conn, _decoded(_header_from, row)) for row in rows]
        return _decoded(lambda: StoryExport(stories=tuple(stories)))

    def _exported(self, conn: sqlite3.Connection, header: StoryHeader) -> ExportedStory:
        """One story whole: its rows of each part, in the order each part's read gives them."""
        story_id = header.story_id
        entries = conn.execute(
            "SELECT position, kind, member_id, linked_at, actor FROM members "
            "WHERE story_id = ? ORDER BY position",
            (story_id,),
        ).fetchall()
        lines = conn.execute(
            "SELECT sequence, story_id, change, member_kind, member_id, other_story, "
            "actor, trigger_id, at, answers, outcome, note FROM log "
            "WHERE story_id = ? ORDER BY sequence",
            (story_id,),
        ).fetchall()
        seen, seen_params = self._note_seen()
        notes = conn.execute(
            f"SELECT {_NOTE_COLUMNS} FROM notes "  # noqa: S608 — module text; values bound
            f"WHERE story_id = ? AND {seen} ORDER BY id",
            (story_id, *seen_params),
        ).fetchall()
        kept, kept_params = self._version_seen("versions.version")
        versions = conn.execute(
            "SELECT version, written_at, record FROM versions "  # noqa: S608 — module text; values bound
            f"WHERE story_id = ? AND {kept} ORDER BY version",
            (story_id, *kept_params),
        ).fetchall()
        wrote, wrote_params = self._version_seen("summaries.version")
        summaries = conn.execute(
            "SELECT version, written_at, lines, outside FROM summaries "  # noqa: S608 — module text; values bound
            f"WHERE story_id = ? AND {wrote} ORDER BY version",
            (story_id, *wrote_params),
        ).fetchall()
        return _decoded(
            lambda: ExportedStory(
                story=header,
                members=tuple(_entry_from(row) for row in entries),
                log=tuple(_line_from(row) for row in lines),
                notes=tuple(_note_from(row) for row in notes),
                versions=tuple(_version_from(row) for row in versions),
                summaries=tuple(_summary_from(row) for row in summaries),
            )
        )


def _line_from(row: Sequence[Any]) -> StoryLogLine:
    """Decode one stored log row, a ``decided`` line's flag and outcome and a note included."""
    member = None if row[3] is None and row[4] is None else StoryMember(kind=row[3], id=row[4])
    answers = None if row[9] is None else StoryFlagName.model_validate(_json_from(row[9]))
    return StoryLogLine(
        sequence=row[0],
        story_id=row[1],
        change=row[2],
        member=member,
        other_story=row[5],
        actor=row[6],
        trigger=row[7],
        at=_instant_from(row[8]),
        answers=answers,
        outcome=row[10],
        note=row[11],
    )


def _header_from(row: Sequence[Any]) -> StoryHeader:
    """Decode a stored story row: id, creation instant, merge target, and score.

    Its home is derived from the score (ADR-0417 §9:2), as a bound store's query derives
    it. A row with no score, or one :func:`_score_from` does not read, is not read as
    anyone's: it raises, as any other corrupt row does (ADR-0383 §5:3).
    """
    return StoryHeader(
        story_id=row[0],
        created_at=_instant_from(row[1]),
        merged_into=row[2],
        score=_score_from(row[3]),
    )


def _score_text(score: Score) -> str:
    """A score as the JSON text its column holds."""
    return score.model_dump_json()


def _score_from(value: object) -> Score:
    """Decode a stored score: a row with none, or one that does not read as one, is corrupt.

    Read by :func:`~ai_assistant.memory._home_columns.stored_score`, the one reading a
    bound store's query derives a home by too: a score no write may store (ADR-0417 §10:1)
    is read as none. Never read as anyone's: it raises, as any other corrupt row does.
    """
    score = stored_score(value)
    if score is None:
        msg = f"a stored story record carries no score to read: {describe_untrusted(value)}"
        raise ValueError(msg)
    return score


def _member_from(row: Sequence[Any]) -> StoryMember:
    """Decode a stored member's kind and id."""
    return StoryMember(kind=row[0], id=row[1])


def _entry_from(row: Sequence[Any]) -> StoryEntry:
    """Decode one stored clean-view row."""
    return StoryEntry(
        position=row[0],
        member=StoryMember(kind=row[1], id=row[2]),
        linked_at=_instant_from(row[3]),
        actor=row[4],
    )


def _note_from(row: Sequence[Any]) -> StoryNote:
    """Decode one stored note: id, text, author, its activation, mark, instant and score."""
    return StoryNote(
        note_id=row[0],
        text=row[1],
        author=row[2],
        written_during=row[3],
        outside=_flag_from(row[4]),
        written_at=_instant_from(row[5]),
        score=_score_from(row[6]),
    )


def _json_from(value: object) -> object:
    """Parse a stored JSON column, reporting one that is not JSON text as a ``ValueError``."""
    if type(value) is not str:
        msg = f"a stored story record is not JSON text: {describe_untrusted(value)}"
        raise ValueError(msg)
    return json.loads(value)


def _summary_from(row: Sequence[Any]) -> StorySummary:
    """Decode a stored summary: its version, instant, lines and mark."""
    return StorySummary.model_validate(
        {
            "version": row[0],
            "written_at": _instant_from(row[1]),
            "lines": _json_from(row[2]),
            "outside": _flag_from(row[3]),
        }
    )


def _version_from(row: Sequence[Any]) -> StorySummaryVersion:
    """Decode one stored version: its number, instant and identity record.

    **The stored shape is required first** (ADR-0417 §9:1, §9:3): the record holds a
    score and none of the built fields its type derives, so a record altered to hold a
    say, a level and a placement in place of its score is refused rather than converted
    by the constructor, and no later write takes in stamps rebuilt from it.
    """
    record = _json_from(row[2])
    if not isinstance(record, dict):
        msg = "a stored summary version is not a record"
        raise ValueError(msg)
    if "score" not in record or StorySummaryVersion.derived_fields().intersection(record):
        msg = "a stored summary version holds no score, or a built field, where it stores one"
        raise ValueError(msg)
    version = StorySummaryVersion.model_validate(
        {**record, "version": row[0], "written_at": _instant_from(row[1])}
    )
    # The one reading of a stored score (ADR-0417 §10:1): a version's as a row's.
    _score_from(version.score.model_dump_json())
    return version
