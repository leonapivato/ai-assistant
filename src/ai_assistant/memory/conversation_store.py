"""A persistent :class:`~ai_assistant.core.protocols.ConversationStore` on SQLite.

Local-first storage (ADR-0002) for ADR-0074's conversation record: the durable
identity of a conversation, and the hub's chat space beside it (ADR-0293). It
holds no history — a conversation's turns are the episodes on its channel in the
``MemoryStore`` (ADR-0283 §1, §4) — so this store
needs no embedder and no vector table, which is the whole of why it is a second
store rather than a widening of the first (ADR-0074 §9).

**Why this module lives in `memory/` while its contract does not.** ADR-0074 §9
rules that ``ConversationStore`` is its *own* Protocol and not an extension of
``MemoryStore``, and that separation is intact: the contract is a distinct
Protocol exchanging distinct types, and neither store holds the other. What is
shared is a package, because the architecture map (`CLAUDE.md`) names no
``conversations`` subsystem, and inventing one is an architecture decision owed
its own ADR rather than a side effect of an implementation lane. Placing the file
beside ``sqlite_store.py`` also keeps this change inside one subsystem. Nothing
here imports the memory store, and nothing in the memory store imports this.

The database file is created with owner-only permissions (ADR-0004 §4). Every
mutation runs inside one ``BEGIN IMMEDIATE`` transaction, which is how the
per-conversation exclusion ADR-0074 §8 puts on the *seam* holds across processes
as well as across coroutines — a lock inside one engine would not.

**A row kept under a conversation cannot name a conversation that does not
exist** (#452). Every such table carries a foreign key to ``conversations`` with
``ON DELETE CASCADE``, and enforcement is switched on for the connection at open —
``PRAGMA foreign_keys`` is off by default and is *per connection*, so it has to be.
The constraint is there for a writer that is not this module; this module deletes
the rows *explicitly* before the record rather than leaning on the cascade — see
:meth:`SqliteConversationStore.drop_if_eligible` for why the pragma's
per-connection scope makes that the safer of the two.

**There is no turn table** (ADR-0283 §6, §12). The turn index ADR-0074 gave this
store is retired: nothing here creates, reads or writes one. ADR-0283 §12 moves the
hub to a fresh data directory with no migration, so the schema simply lacks it; a
file written by an interim build of the same format that still carries a ``turns``
table is opened without the table being read, and its foreign key cascades away
with each conversation that is dropped.

**The chat space is five more tables** (ADR-0293 §3, §5, §6): ``messages`` (each
conversation's transcript; a deleted message keeps its row as its marker, its text
and every property but its id cleared), ``chat_devices`` ("my devices"),
``conversation_devices``, ``chat_changes`` (the change stream, numbered by an
``AUTOINCREMENT`` key, so a number is never reused even once its row is removed) and
``taken_in`` (the reader's bookkeeping). They are created with ``IF NOT EXISTS``,
so a file of this format written before them is brought forward on open with every
existing conversation's transcript empty; the episode-record format marker does not
move, because no existing row changes shape. Every write to them, and the change it
records, is in the one ``IMMEDIATE`` transaction of the act that makes it.

**A message records the claim it was written under** (ADR-0350 §12:9): ``messages``
holds ``effect_id``, the effect record an assistant's message was claimed under, kept
when the message is deleted and selected by no read a device is answered from. A file
written before the column, at the label 12, is upgraded in place when the store opens
(ADR-0326 §4:1): the column is added, every message it holds keeps every byte and
carries no effect id, and the label advances to the conversation store's own, which an
older build refuses (§5:3).

**A user's message records the device it came through** (ADR-0378 §4:2, §8:2):
``messages`` holds ``came_through``, the connecting device of the request that wrote it,
cleared on its marker as every property but its ids is. A file written before the
column, at the label 13, is upgraded in place when the store opens (ADR-0326 §4:1): the
column is added, each standing user's message is set as having come through the device
it is written from, and the label advances to 14, which an older build refuses (§5:3).

**Each conversation and each message carries its home** (ADR-0383 §3, ADR-0386 §4), as
both its kind and its identifier in two columns of its own row (``home_kind``,
``home_id``), so a read can be narrowed by it inside this store's own query. ``start``
writes the home it is handed and ``append_message`` the one its message carries; a
message's is its own, not its conversation's. No write changes one: deleting a message
clears every property but its ids and keeps its home with the marker's row, though the
marker a read gives back carries none (ADR-0293 §5:12, ADR-0383 §4:6). A home
:func:`~ai_assistant.core.types.home_may_be_written` does not allow is refused with
``ValueError`` before any I/O (ADR-0386 §6:2). A file written before the columns, at the
label 14, is upgraded in place when the store opens (ADR-0326 §4:1): the columns are
added, the owner's domain is written into every conversation and every message it holds
(ADR-0383 §5:1), and the label advances to 15, which an older build refuses (§5:3).

**A conversation's deletion keeps its home** (ADR-0389 §3:1). A ``conversation_deleted``
row of the change stream carries its conversation's home in two columns of its own
(``home_kind``, ``home_id``), written in the step that records the deletion, by a stamp
and by a reclaim alike, from the conversation's row as it then stands, and never
changed; no other change row carries one. So the home outlives the conversation's row,
which ``drop_if_eligible`` removes, and a bound store reads a deletion's home from the
deletion alone (§3:2). Nothing on the wire moves: ``ConversationDeletedChange`` carries
no home. A file written before the columns, at the label 15, is upgraded in place when
the store opens (ADR-0326 §4:1): the columns are added, every deletion it holds is given
its conversation row's home where that row stands and the owner's domain where it does
not (ADR-0389 §3:3), and the label advances to 16, which an older build refuses (§5:3).

**Each conversation and each message carries its score** (ADR-0393 §4:1, §4:2), as the
``placement`` column of its own row, holding the score's JSON text. ``start`` writes the
one it is handed and ``append_message`` the one its message carries; a message's is its
own, not its conversation's. No write changes one: deleting a message keeps its score with
the marker's row, as it keeps its home, though the marker a read gives back carries
neither. A score :func:`~ai_assistant.core.types.checked_score` refuses is refused with
``ValueError`` before any I/O, as a home is. A row whose score is missing or does not read
as one is corrupt, never anyone's. A file written before the column, at the label 16, is
upgraded in place when the store opens (ADR-0326 §4:1): the column is added, every
conversation and every message it holds, a deleted message's marker included, is written
its home's people, set by derivation with no instant, so none is anyone's (ADR-0393 §4:6),
and the label advances to 17, which an older build refuses (§5:3).

**Each message carries its say and its level** (ADR-0395 §3, §4:1), in the two names
ADR-0393 §8:1 reserved beside the score
(:data:`~ai_assistant.memory._episode_format.SCORE_RESERVED_NAMES`), whose reservation
ends here for this store: the ``say`` and ``level`` columns of its own row, each holding
its JSON text. A conversation carries neither. ``append_message`` writes the ones its
message carries, refused first with ``ValueError`` where
:func:`~ai_assistant.core.types.checked_said` refuses them, and no write changes either;
a marker a read gives back carries neither. A row whose say or level is missing or does
not read as one is corrupt. A file written before the columns, at the label 17, is
upgraded in place when the store opens: the columns are added, every message it holds is
written its home's people's say, never a stranger's, and a level that lowers nothing, no
message carrying a mark of outside content (ADR-0395 §3's last row, §4:5), one count
event is logged (§6:3), and the label advances to 18, which an older build refuses. A file
at 18 then takes ADR-0401's step (§3:1) under ADR-0407 §11's rule: every message the
assistant sent is given its home's people's say at normal (§11:1), every user's message
keeps the say and level it arrived with (§11:2), one count event is logged (§11:4), and
the label advances to 19, which an older build refuses.

**A reply stays in its home** (ADR-0383 §4:7, "a reply"). Inside ``append_message``'s
transaction, after every other answer, a message replying to a message of another home,
standing or deleted (its marker's row keeps its home), is answered ``another_home`` and
writes nothing. The homes are compared as their stored columns, so a row whose home is
missing or unreadable is another home than any a write carries, never read as the
message's (§5:3). A message's home is not compared with its conversation's.

**A store bound to a sight** (ADR-0383 §7:1). :meth:`SqliteConversationStore.bound`
returns this store over the same connection, bound to a sight; whether it withholds or
only counts is fixed when the store is built (§7:10). Withholding, it holds a
conversation whose home columns name a home the sight sees, and within it each message,
or marker, whose own columns do (:func:`~ai_assistant.memory._home_columns.seen_sql`);
every statement applies that before it orders, limits, pages or counts, so it answers
as this store would holding only those records (§7:2, §8). Device rows carry no home:
bound to the owner's sight it holds "my devices" and the device rows of each
conversation it holds, as the unbound store holds them (ADR-0389 §2), and bound to any
other sight it gives back none (ADR-0383 §3:3, ADR-0389 §4:1),
:meth:`SqliteConversationStore._holds_device_rows` deciding which. A conversation's
deletion is held by the home it carries (ADR-0389 §3:2). A write's own checks still read
every record over the whole file (§7:11). A conversation it does not hold is, for every
member naming it, one never started. Counting, it answers as unbound and logs
``sight_counted`` for each read (§11:1).

**Sight by score** (ADR-0393 §6, §7). Withholding, a store built to add
(:attr:`~ai_assistant.core.types.ScoreSightMode.ADD`) also holds a message, or a marker,
the sight sees by the score its ``placement`` column keeps, and a conversation keeping a
message every bound sees by its score, the one predicate deciding each row inside the
statement through ``sight_sees`` and ``sight_holds_with``
(:mod:`ai_assistant.memory._score_sight`). A store built to count
(:attr:`~ai_assistant.core.types.ScoreSightMode.COUNT`) answers by home alone, as above,
and reads each read member again through a copy built to add, writing one
``sight_score_counted`` event where that answer held a message or a conversation its own
did not (§7:2, §7:3). Neither reaches the owner's sight, which sees by home alone.

**There is no observation watermark** (ADR-0285 §4). The schema creates no
``observed_through`` column and nothing adds one to an existing file. Nothing drops
it either: a file written by an earlier build that still carries the column is
opened and served unchanged, because no statement here names it — every read
selects its columns by name, and the one ``INSERT`` names the columns it writes, so
the nullable column takes ``NULL`` on every new row.
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import sqlite3
import threading
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, cast
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import (
    ConversationStoreError,
    IncompatibleStateError,
    MemoryStoreError,
    UnknownConversationError,
)
from ai_assistant.core.types import (
    CHAT_SNAPSHOT_ENTRIES,
    ChatChanges,
    ChatDevice,
    Conversation,
    ConversationDeletedChange,
    ConversationExport,
    ConversationStartedChange,
    DeletedMessage,
    DeviceAccess,
    DeviceChange,
    DeviceChanges,
    DeviceConversation,
    DevicesChangedChange,
    ExportedMessage,
    Identifier,
    LevelField,
    MessageAddedChange,
    MessageAuthor,
    MessageDeletedChange,
    MessageReceipt,
    Placement,
    RecordHome,
    SayField,
    ScoreSightMode,
    SendOutcome,
    SightMode,
    SightReader,
    TranscriptMessage,
    TranscriptPage,
    UtcInstant,
    checked_chat_devices,
    checked_score,
    describe_untrusted,
    home_may_be_written,
    home_say,
    home_score,
    seen_by_score,
    stored_said,
)
from ai_assistant.memory._episode_format import (
    CAME_THROUGH_CONVERSATION_RECORD_FORMAT,
    CLAIMED_CONVERSATION_RECORD_FORMAT,
    CONVERSATION_RECORD_FORMAT,
    CONVERSATION_RECORD_FORMATS,
    DELETION_HOMES_CONVERSATION_RECORD_FORMAT,
    HOMED_CONVERSATION_RECORD_FORMAT,
    SAID_CONVERSATION_RECORD_FORMAT,
    SCORED_CONVERSATION_RECORD_FORMAT,
    inspect_existing,
    stored_format,
)
from ai_assistant.memory._home_columns import count_homes, seen_sql, stored_home
from ai_assistant.memory._says_upgrade import SaidCounts, log_said, weak_where
from ai_assistant.memory._score_sight import (
    count_additions,
    holds_with_sql,
    home_reads_sql,
    register_sight_functions,
    sees_sql,
    sight_key,
    stored_score,
)
from ai_assistant.memory._transactions import transaction
from ai_assistant.memory._voices_upgrade import (
    VoicesCounts,
    homes_said,
    hub_chat_voices,
    log_voices,
    read_said,
    said_text,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Mapping
    from contextlib import AbstractContextManager

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.types import ChatChange, NewMessage, Sight

_OWNER_ONLY = 0o600

#: The store's code in ADR-0383 §11:1's event.
_STORE_CODE: Final = "conversations"

#: The two kinds of record ADR-0393 §7:2's count counts, as a held record's key names them.
_MESSAGE: Final = "message"
_CONVERSATION: Final = "conversation"

#: The messages and conversations a read's answer holds, each by its kind, its
#: conversation and, for a message, its position, which is how the count of what sight
#: by score would add compares two answers (ADR-0393 §7:2).
type _Held = frozenset[tuple[str, str, int]]


def _of_conversations(found: Iterable[Conversation | str | None]) -> _Held:
    """The conversations an answer listing them, or their ids, holds."""
    return frozenset(
        (_CONVERSATION, one if isinstance(one, str) else one.id, 0)
        for one in found
        if one is not None
    )


def _of_messages(found: Iterable[TranscriptMessage | DeletedMessage | ExportedMessage]) -> _Held:
    """The messages, and markers, an answer listing them holds."""
    return frozenset((_MESSAGE, one.conversation_id, one.position) for one in found)


def _of_positions(conversation_id: str, positions: Iterable[int]) -> _Held:
    """The messages of ``conversation_id`` at ``positions``, as an answer naming them holds."""
    return frozenset((_MESSAGE, conversation_id, one) for one in positions)


def _of_page(page: TranscriptPage | None) -> _Held:
    """What a transcript's page holds: its conversation, and each entry on it."""
    if page is None:
        return frozenset()
    return _of_conversations([page.conversation_id]) | _of_messages(page.entries)


def _of_export(export: ConversationExport) -> _Held:
    """What an export holds: each conversation and each message."""
    return _of_conversations(export.conversations) | _of_messages(export.messages)


def _of_changes(page: ChatChanges) -> _Held:
    """What a page of the change stream holds by the kinds sight by score reaches.

    A conversation's start holds its conversation, and a message's addition or deletion
    its message or marker. A conversation's deletion and a change of a set of devices
    are seen by no score (ADR-0393 §6:3), so hold neither kind.
    """
    held: set[tuple[str, str, int]] = set()
    for one in page.changes:
        if isinstance(one, ConversationStartedChange):
            held.add((_CONVERSATION, one.conversation_id, 0))
        elif isinstance(one, MessageAddedChange):
            held.add((_MESSAGE, one.message.conversation_id, one.message.position))
        elif isinstance(one, MessageDeletedChange):
            held.add((_MESSAGE, one.marker.conversation_id, one.marker.position))
    return frozenset(held)


#: The sidecars SQLite may keep beside a database file. Each holds the same pages
#: the database does, so ADR-0004 §4 reaches them too. SQLite copies the database
#: file's mode onto a sidecar **it creates**, which is what makes restricting the
#: file before the first statement sufficient for those — but that inheritance does
#: not reach one that is *already there*: a ``-journal`` left behind by a crash, or
#: a ``-wal``/``-shm`` from a process that put this file into WAL mode, keeps its
#: own mode across a reopen and then takes Tier 1 pages (#490).
_SIDECARS = ("-journal", "-wal", "-shm")

#: One past the largest value a paging argument accepts: the signed 64-bit ceiling
#: a SQLite bind parameter tops out at (ADR-0073 §2), which this store inherits
#: rather than restates. Duplicated in the canonical fake rather than shared, for
#: the reason ``MemoryStore``'s own bound is: ``ai_assistant.testing`` may not
#: import a subsystem (golden rule 1), and ADR-0074 adds nothing to ``core``.
_PAGE_BOUND = 2**63

#: The default batch :meth:`SqliteConversationStore.stamped_conversation_ids`
#: yields (ADR-0076 §2).
_DEFAULT_PURGE_BATCH = 100

#: The retention horizon an idle conversation is judged against when nobody
#: injects one (ADR-0074 §7). **Finite**: an unbounded default would ship an
#: ever-growing Tier 1 index with no cap decision behind it. ``None`` means "keep
#: forever" and switches reclaim off entirely — the user's deliberate choice.
_DEFAULT_EPISODE_RETENTION = timedelta(days=30)

#: How long a tombstone outlives the deletion that stamped it (ADR-0074 §8):
#: positive and finite, with no ``None`` spelling, because an unbounded grace and
#: a zero one break the deletion protocol in opposite directions.
_DEFAULT_TOMBSTONE_GRACE = timedelta(hours=1)

#: How many times :meth:`SqliteConversationStore.start` re-mints before giving up.
_START_RETRY_BUDGET = 8

#: The two arguments :meth:`SqliteConversationStore.record_turn` checks before any
#: I/O through ``core``'s own annotated types, so the store and the fake refuse
#: exactly what a ``core`` model would.
_EPISODE_ID: Final[TypeAdapter[str]] = TypeAdapter(Identifier)
_INSTANT: Final[TypeAdapter[datetime]] = TypeAdapter(UtcInstant)

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

#: ADR-0238 §8's per-conversation search budget: one counter and one flag, on the
#: *conversation* row. **Both are vestigial and both stay** (ADR-0247 §5): the budget
#: is removed, nothing reads either column and nothing writes either one, and the two
#: are kept in the schema so that a database written before that decision and one
#: written after it have **one shape**. No rebuild migration is performed and no column
#: is dropped — SQLite drops a column by rebuilding the table, which is a destructive
#: act over the one table holding every conversation, and the pair costs a deployment
#: two integers per row. ADR-0247 §13 defers the rebuild with what fires it.
#:
#: Held apart from the fresh-database ``CREATE TABLE`` for
#: :meth:`SqliteConversationStore._migrate_search_draw` to add to a file written
#: before them — and the migration stays for the same one-shape reason (§5).
#:
#: **``NOT NULL DEFAULT 0`` on both.** SQLite adds such a column in constant time
#: without rewriting a row, and a build that names only the columns it knows in its
#: ``INSERT INTO conversations(...)`` goes on inserting against the upgraded file —
#: which is what ``start`` now does, because ADR-0247 §5 leaves the pair written by
#: nothing.
_SEARCH_DRAW_COLUMNS: Final = (
    "search_calls INTEGER NOT NULL DEFAULT 0, all_external_user_chosen INTEGER NOT NULL DEFAULT 0"
)

#: The chat space's tables (ADR-0293), created beside the conversation table. A
#: ``messages`` row is a message or, ``deleted = 1``, its marker (§5:12): the marker
#: keeps the position and the device's message id, so a late repeat is still
#: recognised (§4:3), and nothing else. The partial unique index is what makes a
#: device's message id name one message per conversation (§4:2). ``chat_changes`` is
#: numbered by ``AUTOINCREMENT`` so a sequence number is never reused once its row is
#: removed (§5:10); a change row holds no text, and a ``message_added`` row is read
#: with the message it names. A ``devices_changed`` or ``conversation_started`` row
#: holds the whole set it set, so a conversation's devices as of any change are the
#: set of the latest such row before it (ADR-0296 §4:5), which the partial
#: ``chat_changes_membership`` index finds without walking a conversation's messages.
#: Such a row naming a conversation also holds, in ``position``, the conversation's
#: highest message position when it was recorded, so the snapshot a device it adds is
#: given is the conversation as it stood then (ADR-0298 §7:7); ``NULL`` there is a row
#: written before it was kept, or a removal, which adds no device. A
#: ``conversation_deleted`` row holds every device that read the conversation at any
#: point of its recorded history, which no read presents and only
#: :meth:`SqliteConversationStore.device_changes` consults: the deletion clears every
#: earlier row of the conversation, a device's removal among them, so it stands in for
#: all of them (§4:8). ``NULL`` there is a row written before it was kept, and reaches
#: no device: no device followed the stream before it was kept, so none holds what it
#: names. The ``conversation_devices_device`` index serves a device's own reads and its
#: removal.
#: Every table but ``chat_changes`` and ``chat_devices``
#: cascades from its conversation, and each is also cleared explicitly where a
#: conversation goes, for the reason ``drop_if_eligible`` gives.
_CHAT_SCHEMA: Final = (
    "CREATE TABLE IF NOT EXISTS messages("
    "conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, "
    "position INTEGER NOT NULL, author TEXT, written_at INTEGER, text TEXT, "
    "replies_to INTEGER, options TEXT, cut_off INTEGER NOT NULL DEFAULT 0, "
    "device_id TEXT, message_id TEXT, deleted INTEGER NOT NULL DEFAULT 0, "
    "PRIMARY KEY(conversation_id, position))",
    "CREATE UNIQUE INDEX IF NOT EXISTS messages_sent "
    "ON messages(conversation_id, device_id, message_id) WHERE device_id IS NOT NULL",
    "CREATE TABLE IF NOT EXISTS chat_devices(device_id TEXT PRIMARY KEY, access TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS conversation_devices("
    "conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, "
    "device_id TEXT NOT NULL, access TEXT NOT NULL, PRIMARY KEY(conversation_id, device_id))",
    "CREATE INDEX IF NOT EXISTS conversation_devices_device "
    "ON conversation_devices(device_id, conversation_id)",
    "CREATE TABLE IF NOT EXISTS chat_changes("
    "seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, conversation_id TEXT, "
    "position INTEGER, devices TEXT)",
    "CREATE INDEX IF NOT EXISTS chat_changes_conversation ON chat_changes(conversation_id, seq)",
    "CREATE INDEX IF NOT EXISTS chat_changes_membership ON chat_changes(conversation_id, seq) "
    "WHERE kind IN ('conversation_started', 'devices_changed')",
    "CREATE TABLE IF NOT EXISTS taken_in("
    "conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, "
    "position INTEGER NOT NULL, activation_id TEXT NOT NULL, "
    "PRIMARY KEY(conversation_id, position))",
)

#: ADR-0350 §12:9's column, held apart from :data:`_CHAT_SCHEMA`'s ``CREATE TABLE``:
#: :meth:`SqliteConversationStore._upgrade_to_claimed` adds it to every file that lacks
#: it, a fresh one and one written before it alike, so there is one path to the one
#: shape. Nullable, so SQLite adds it in constant time without rewriting a row, and
#: every message a file held before it carries no effect id (ADR-0326 §4:4).
_EFFECT_COLUMN: Final = "effect_id TEXT"

#: ADR-0378 §8:2's column, held apart from :data:`_CHAT_SCHEMA` as :data:`_EFFECT_COLUMN`
#: is: :meth:`SqliteConversationStore._upgrade_to_came_through` adds it to every file
#: that lacks it, and sets it on each standing user's message a file held before it to
#: the device that message is written from (ADR-0326 §4:4). Nullable: the assistant's
#: message and a marker carry none.
_CAME_THROUGH_COLUMN: Final = "came_through TEXT"

#: ADR-0383 §2:2's two columns, a home's kind and its identifier, on both the
#: ``conversations`` and the ``messages`` table (ADR-0386 §4:1, §4:2). Held apart from the
#: ``CREATE TABLE`` statements as :data:`_EFFECT_COLUMN` is:
#: :meth:`SqliteConversationStore._upgrade_to_homes` adds them to every table that lacks
#: them, a fresh file's and one written before them alike, and writes the owner's domain
#: into every row a file held before them (ADR-0383 §5:1). Nullable, as SQLite adds a
#: column only so; a row with none, or one that does not read as a home, is a corrupt
#: row, never anyone's (§5:3).
_HOME_COLUMNS: Final = ("home_kind TEXT", "home_id TEXT")

#: The tables that carry a home: a conversation and each message (ADR-0383 §3: device
#: rows carry none), and a conversation's deletion in ``chat_changes``, below.
_HOMED_TABLES: Final = ("conversations", "messages")

#: ADR-0393 §4:2's column, the score as its JSON text, on both the ``conversations`` and
#: the ``messages`` table. Held apart from the ``CREATE TABLE`` statements as
#: :data:`_HOME_COLUMNS` is: :meth:`SqliteConversationStore._upgrade_to_scores` adds it to
#: every table that lacks it, a fresh file's and one written before it alike, and writes
#: each row's home's people into every row a file held before it (§4:6). Nullable, as
#: SQLite adds a column only so; a row with none, or one that does not read as a score, is
#: a corrupt row, never anyone's.
_SCORE_COLUMN: Final = "placement TEXT"

#: The tables whose rows carry a score: a conversation and each message (ADR-0393 §4's
#: table). No device row, change or bookkeeping row carries one.
_SCORED_TABLES: Final = ("conversations", "messages")

#: ADR-0395 §4:1's two columns, the say and the level, each as its JSON text, on the
#: ``messages`` table alone: a conversation carries neither. Held apart from the ``CREATE
#: TABLE`` statements as :data:`_SCORE_COLUMN` is: :meth:`SqliteConversationStore.
#: _upgrade_to_said` adds them to a table that lacks them, a fresh file's and one written
#: before them alike, and writes §3's last row into every row a file held before them.
#: Nullable, as SQLite adds a column only so; a row with none, or one that does not read
#: as a say or a level, is a corrupt row, never anyone's.
_SAID_COLUMNS: Final = ("say TEXT", "level TEXT")

#: How the upgrade's count event names a message (ADR-0395 §6:3): a code the log's
#: redaction does not mask, as ``message`` and ``transcript`` are among its key parts.
_SAID_KIND: Final = "chat_entry"

#: The kind ADR-0407 §11:4's event counts a message the assistant sent under.
_VOICES_KIND: Final = "assistant_entry"

#: The kind it counts a user's message under (ADR-0409 §5:2): a code the log's redaction
#: does not mask, as ``message`` and ``username`` are among its key parts.
_USER_VOICES_KIND: Final = "user_entry"

#: The table whose ``conversation_deleted`` rows carry ADR-0389 §3:1's home, as
#: :data:`_HOME_COLUMNS`: the home of the conversation the deletion is of, which outlives
#: the conversation's row. Held apart from :data:`_CHAT_SCHEMA` as :data:`_HOME_COLUMNS`
#: is: :meth:`SqliteConversationStore._upgrade_to_deletion_homes` adds them to a file that
#: lacks them, a fresh one included. ``NULL`` on every other change row, whose home is
#: read as ADR-0389 §2:2 and ADR-0383 §3:3 have it.
_CHANGES_TABLE: Final = "chat_changes"

#: What makes an effect record name one message per conversation (ADR-0350 §12:9), and
#: what :meth:`SqliteConversationStore.effect_position` reads through. Created after
#: the column is there, so it is not in :data:`_CHAT_SCHEMA`.
_EFFECT_INDEX: Final = (
    "CREATE UNIQUE INDEX IF NOT EXISTS messages_claimed "
    "ON messages(conversation_id, effect_id) WHERE effect_id IS NOT NULL"
)

#: The most ids or positions one chat-space call takes: ``MemoryStore.channel_episodes``'
#: page bound, so one page is one call. Duplicated in the canonical fake rather than
#: shared, for :data:`_PAGE_BOUND`'s reason.
_MAX_NAMED: Final = 1000

#: The page sizes the chat-space reads default to. The snapshot's is the figure
#: ADR-0293 leaves open (What stays open), chosen here.
_DEFAULT_TRANSCRIPT_PAGE: Final = 50
_DEFAULT_CHANGES_PAGE: Final = 100
_DEFAULT_AWAITING_PAGE: Final = 100

#: The activation id ``take_in`` records goes through ``core``'s identifier type.
_ACTIVATION_ID: Final[TypeAdapter[str]] = TypeAdapter(Identifier)

#: The effect record ``effect_position`` names goes through the type ``NewMessage``
#: holds it in, so an id no message could carry is refused before I/O.
_EFFECT_ID: Final[TypeAdapter[str]] = TypeAdapter(Identifier)

#: The device a device-scoped read or a removal names goes through the same type a
#: ``ChatDevice`` holds its id in, so a name no set could hold is refused before I/O.
_DEVICE_ID: Final[TypeAdapter[str]] = TypeAdapter(Identifier)

#: The access values that leave a device an end for writing alone (ADR-0293 §3:5), as
#: the JSON array :meth:`SqliteConversationStore.device_conversations` excludes. Excluded
#: rather than the reading values selected, so a stored value that is neither reaches
#: :class:`DeviceConversation`'s validation and is a store fault, not a row withheld.
_WRITING_ONLY: Final = json.dumps(sorted(one.value for one in DeviceAccess if not one.reads))

#: The read behind :meth:`SqliteConversationStore.device_changes` (ADR-0296 §4:5): the
#: changes after a cursor, each with the message an addition names and with the set of
#: devices it was recorded under — the latest row before it that set the same
#: conversation's devices, or "my devices" where ``conversation_id`` is ``NULL``
#: (``IS`` matches the two ``NULL``s). A started conversation has none before it, read
#: as ``NULL``; a row that is there with no set is read as an empty blob, which no set
#: decodes from, so it is a store fault rather than an empty set. The filter itself is
#: :func:`_reaches`, in Python, so every set it consults is decoded and checked as
#: :meth:`SqliteConversationStore.changes` checks the sets it returns: a corrupt set is
#: a store fault, never a reason to withhold a change in silence. The message a
#: message's addition or deletion names is joined as ``m`` and the conversation a change
#: names as ``v``, so ``{held}``, :meth:`SqliteConversationStore._changes_held`'s
#: condition, is on the batch's own rows and applied before it is limited (ADR-0389
#: §2:3); the sets a change is judged against are read whole, since every set of a
#: conversation a bound store holds, and of "my devices", is one it holds. Its
#: parameters are the cursor, the condition's and the batch bound.
_DEVICE_CHANGES_SQL: Final = (
    "SELECT c.seq, c.kind, c.conversation_id, c.position, c.devices, "
    "m.conversation_id, m.position, m.author, m.written_at, m.text, m.replies_to, "
    "m.options, m.cut_off, m.device_id, m.message_id, m.deleted, m.came_through, "
    "m.home_kind, m.home_id, m.placement, m.say, m.level, "
    "(SELECT COALESCE(p.devices, X'') FROM chat_changes p "
    "WHERE p.conversation_id IS c.conversation_id "
    "AND p.kind IN ('conversation_started', 'devices_changed') AND p.seq < c.seq "
    "ORDER BY p.seq DESC LIMIT 1) "
    "FROM chat_changes c LEFT JOIN messages m "
    "ON c.kind IN ('message_added', 'message_deleted') "
    "AND m.conversation_id = c.conversation_id AND m.position = c.position "
    "LEFT JOIN conversations v ON v.id = c.conversation_id "
    "WHERE c.seq > ? AND {held} ORDER BY c.seq ASC LIMIT ?"
)

#: How many changes :meth:`SqliteConversationStore.device_changes` reads at a time
#: while it fills a page, all inside the one deferred transaction.
_DEVICE_CHANGES_BATCH: Final = 500

#: The page size :meth:`SqliteConversationStore.device_conversations` defaults to:
#: ``recent``'s, since it is ``recent`` for one device.
_DEFAULT_DEVICE_CONVERSATIONS_PAGE: Final = 50

# **The eight columns every conversation read selects**, its home's two and then its
# score last. An
# ordinary comment and not a ``#:`` attribute block, because there is deliberately no
# name here to attach one to: the list is written out at each read that needs it,
# because ruff's ``S608`` reads
# a query assembled from a name as a possible injection vector whatever the name
# holds, and a literal at the call site is the cheaper answer than a suppression on
# each of them. What keeps the reads in step is
# ``SqliteConversationStore._decode_conversation``, which every one of them feeds.


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes (ADR-0054).

    The store serialises one ``sqlite3`` connection behind an :class:`asyncio.Lock`
    and runs the SQL in a worker thread. A thread cannot be interrupted, so if the
    awaiting coroutine were simply cancelled the enclosing ``async with self._lock``
    would unwind and release the lock **while the worker was still using the
    connection** — letting a second caller use the same connection concurrently,
    which SQLite refuses.

    Deliberately duplicated from :mod:`ai_assistant.memory.sqlite_store` rather
    than shared. ADR-0060 refuses a common home for this helper precisely so that
    subsystems depend on the *obligation* and not on one way of meeting it, and
    reaching into another module for a private name would be the wrong way to
    spell "the same shape" in any case.

    Every failure the worker sees is relayed, ``BaseException`` included. A
    narrower ``except Exception`` catches nothing when ``fn`` raises outside it, so
    both lists stay empty while ``finally: done.set()`` still fires — and the
    caller is then answered out of an empty ``outcome``, an ``IndexError`` standing
    in for the cause rather than chained to it (#680). Which of the two waits below
    runs decides whether the caller sees that or the real failure, which is why it
    presented as an intermittent fault rather than a reproducible one.

    **The completion wait is submitted at most once** (#697). Absorbing a
    cancellation hands the loop a blocking ``done.wait`` job on the default
    executor; a copy that submits a fresh one per cancellation leaves every earlier
    one running, because nothing can interrupt a thread parked in ``Event.wait``
    before the worker sets it. Repeated cancellation of one blocked call then
    occupies the whole pool, which turns one stalled store operation into a process
    that cannot run any thread work at all. Reusing the future costs a local and
    bounds the helper at two executor jobs however many cancellations arrive.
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
            # Absorb the cancellation and keep waiting on the worker's physical
            # completion signal, so the lock outlives the still-running thread.
            # The signal is one job, reused: see the docstring.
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


def _random_id() -> str:
    """Mint an opaque, random, device-agnostic conversation id (ADR-0074 §1)."""
    return str(uuid4())


def _to_micros(instant: datetime) -> int:
    """Exact integer microsecond UTC epoch for an aware datetime (issue #289).

    Integer arithmetic rather than ``datetime.timestamp()``: an IEEE-754 double's
    53-bit mantissa cannot resolve microseconds near the far end of the datetime
    range, and every deadline this store compares — a retention horizon, a
    tombstone grace — has to stay exact there.
    """
    delta = instant - _EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds


def _instant_from(value: object, *, what: str) -> datetime:
    """Rebuild the aware UTC instant a stored microsecond epoch encodes.

    **An exact ``int`` is required, and that is the point.** SQLite's ``INTEGER``
    affinity is a preference rather than a constraint: a ``REAL`` that is not
    losslessly integral stays a ``REAL`` in the column, and ``timedelta`` would
    silently *round* one into a plausible instant — so a corrupt value would read
    back as data instead of as the corruption it is. ``bool`` is an ``int``
    subclass and is refused with it, since ``True`` is not an epoch.

    Raises:
        ConversationStoreError: If the stored value is not an exact integer, or
            is outside the representable datetime range. Both are store faults,
            and the contract owes this seam's error for a store fault rather than
            a raw ``OverflowError`` from the arithmetic.
    """
    if type(value) is not int:
        msg = f"a stored {what} is not an integer epoch: {describe_untrusted(value)}"
        raise ConversationStoreError(msg)
    try:
        return _EPOCH + timedelta(microseconds=value)
    except (OverflowError, ValueError) as exc:
        msg = f"a stored {what} is out of range: {describe_untrusted(value)}"
        raise ConversationStoreError(msg) from exc


def _stamped_id_of(value: object) -> str:
    """Read a stored conversation id, refusing anything that is not usable.

    :meth:`SqliteConversationStore.stamped_conversation_ids` hands its result
    straight to a caller that will act on it, and it reaches no frozen type whose
    ``Identifier`` would refuse a ``BLOB`` or a stray number first. Coercing one
    with ``str()`` would send a sweep after an id nothing holds — and, worse, place
    the *next* batch's lexical cursor after a string no row ever carried, silently
    skipping every tombstone between the two.

    Raises:
        ConversationStoreError: If the stored value is not a non-blank ``str``.
    """
    if type(value) is not str or not value.strip():
        msg = f"a stored conversation id is not usable: {describe_untrusted(value)}"
        raise ConversationStoreError(msg)
    return value


def _checked_turn(episode_id: object, occurred_at: object) -> tuple[str, datetime]:
    """Check ``record_turn``'s arguments before any I/O (ADR-0283 §6:3).

    The id and the instant go through ``core``'s own annotated types, so a naive or
    indeterminate instant is refused rather than localised to the host's zone
    (ADR-0023 §3), and a blank id is refused rather than written as a key nothing
    will ever name.

    Returns:
        The episode id and the instant, as ``core`` normalises them.

    Raises:
        ValueError: If ``episode_id`` is not a non-blank ``str``, or ``occurred_at``
            is not an aware instant.
    """
    try:
        checked_id = _EPISODE_ID.validate_python(episode_id, strict=True)
    except ValidationError as exc:
        msg = f"episode_id must be a non-blank str, got {describe_untrusted(episode_id)}"
        raise ValueError(msg) from exc
    try:
        checked_at = _INSTANT.validate_python(occurred_at, strict=True)
    except ValidationError as exc:
        msg = (
            f"occurred_at must be a timezone-aware instant with a determinate offset, "
            f"got {describe_untrusted(occurred_at)}"
        )
        raise ValueError(msg) from exc
    return checked_id, checked_at


def _check_page_bound(name: str, value: object) -> None:
    """Refuse a paging argument that is not an exact ``int`` in ``[0, 2**63)``.

    ADR-0073 §2's posture, and the check this backend most needs: a negative bound
    would reach SQLite, which reads ``LIMIT -1`` as *no limit at all*, and an
    over-wide one raises ``OverflowError`` out of the driver.

    **The type is part of the range**, because "a signed 64-bit integer" is what
    the rule is about and the two backends disagree without it: ``LIMIT 1.5``
    reaches SQLite as a datatype error while an in-memory store slices a list and
    raises ``TypeError``. Two stores disagreeing about a bad argument is exactly
    the failure ADR-0073 §2 exists to stop. ``bool`` is refused with the rest —
    it is an ``int`` subclass, and ``limit=True`` is not a page size.

    Raises:
        ValueError: If ``value`` is not an ``int``, is negative, or is beyond the
            signed 64-bit range.
    """
    if type(value) is not int or not 0 <= value < _PAGE_BOUND:
        msg = f"{name} must be an int in [0, 2**63), got {describe_untrusted(value)}"
        raise ValueError(msg)


def _check_position(name: str, value: object) -> int:
    """Refuse a position that is not an exact ``int`` in ``[1, 2**63)``.

    ``bool`` is refused with the rest: ``True`` is not a position.

    Raises:
        ValueError: If ``value`` is not such an ``int``.
    """
    if type(value) is not int or not 1 <= value < _PAGE_BOUND:
        msg = f"{name} must be an int in [1, 2**63), got {describe_untrusted(value)}"
        raise ValueError(msg)
    return value


def _checked_positions(positions: object) -> tuple[int, ...]:
    """Check a sequence of positions once, before any I/O (ADR-0065).

    Raises:
        ValueError: If ``positions`` is a ``str`` or not a sequence, holds more than
            :data:`_MAX_NAMED`, or holds a value that is not a position.
    """
    if isinstance(positions, (str, bytes)) or not isinstance(positions, Sequence):
        msg = f"positions must be a sequence of int, got {describe_untrusted(positions)}"
        raise ValueError(msg)
    held = tuple(positions)
    if len(held) > _MAX_NAMED:
        msg = f"positions holds {len(held)}; at most {_MAX_NAMED} are named at once"
        raise ValueError(msg)
    for one in held:
        _check_position("a position", one)
    return held


def _checked_conversation_ids(conversation_ids: object) -> tuple[str, ...] | None:
    """Check ``changes``' restriction once, before any I/O (ADR-0065).

    Raises:
        ValueError: If ``conversation_ids`` is a ``str`` or not a sequence, holds more
            than :data:`_MAX_NAMED` ids, or holds an element that is not a ``str``.
    """
    if conversation_ids is None:
        return None
    if isinstance(conversation_ids, (str, bytes)) or not isinstance(conversation_ids, Sequence):
        described = describe_untrusted(conversation_ids)
        msg = f"conversation_ids must be a sequence of str, got {described}"
        raise ValueError(msg)
    held = tuple(conversation_ids)
    if len(held) > _MAX_NAMED:
        msg = f"conversation_ids holds {len(held)}; at most {_MAX_NAMED} are named at once"
        raise ValueError(msg)
    for one in held:
        if type(one) is not str:
            msg = f"conversation_ids holds an id that is not a str: {describe_untrusted(one)}"
            raise ValueError(msg)
    return held


def _checked_activation_id(activation_id: object) -> str:
    """Check ``take_in``'s activation through ``core``'s own identifier type.

    Raises:
        ValueError: If ``activation_id`` is not a non-blank ``str``.
    """
    try:
        return _ACTIVATION_ID.validate_python(activation_id, strict=True)
    except ValidationError as exc:
        msg = f"activation_id must be a non-blank str, got {describe_untrusted(activation_id)}"
        raise ValueError(msg) from exc


def _checked_device_id(device_id: object) -> str:
    """Check the device a device-scoped call names, before any I/O.

    Raises:
        ValueError: If ``device_id`` is not a non-blank ``str``.
    """
    try:
        return _DEVICE_ID.validate_python(device_id, strict=True)
    except ValidationError as exc:
        msg = f"device_id must be a non-blank str, got {describe_untrusted(device_id)}"
        raise ValueError(msg) from exc


def _check_stored_position(value: object) -> int:
    """Read a stored position, refusing anything that is not one.

    Raises:
        ConversationStoreError: If the stored value is not an ``int`` of at least 1.
    """
    if type(value) is not int or value < 1:
        msg = f"a stored position is not usable: {describe_untrusted(value)}"
        raise ConversationStoreError(msg)
    return value


def _checked_stored_activation(value: object) -> str:
    """Read a stored activation id, refusing anything that is not a usable identifier.

    Raises:
        ConversationStoreError: If the stored value is not a non-blank ``str``.
    """
    if type(value) is not str or not value.strip():
        msg = f"a stored activation id is not usable: {describe_untrusted(value)}"
        raise ConversationStoreError(msg)
    return value


def _devices_json(devices: tuple[ChatDevice, ...]) -> str:
    """Render a set of devices as the JSON a change row holds."""
    return json.dumps([one.model_dump(mode="json") for one in devices])


def _json_list_of(value: object) -> list[object]:
    """Decode a stored JSON array, refusing any other stored shape.

    The container is checked as well as the text: a stored ``"yes"`` is valid JSON
    that ``tuple()`` would read as three one-letter options, and a stored ``{}``
    one that iterates as nothing, so either would read back as plausible data.

    Raises:
        TypeError: If the stored value is not text, or does not decode to an array.
        ValueError: If the stored text is not JSON.
    """
    if type(value) is not str:
        raise TypeError(describe_untrusted(value))
    decoded = json.loads(value)
    if type(decoded) is not list:
        msg = f"a stored JSON value is not an array: {describe_untrusted(value)}"
        raise TypeError(msg)
    return decoded


def _devices_from(conversation_id: object, value: object) -> tuple[ChatDevice, ...]:
    """Rebuild a change row's set of devices, surfacing corruption as this seam's error.

    Raises:
        ConversationStoreError: If the stored value is not a JSON list of devices.
    """
    try:
        decoded = _json_list_of(value)
        return checked_chat_devices([ChatDevice.model_validate(one) for one in decoded])
    except (ValueError, TypeError) as exc:
        described = describe_untrusted(conversation_id)
        msg = f"a stored change's devices could not be decoded for {described}"
        raise ConversationStoreError(msg) from exc


def _bool_of(value: object) -> bool:
    """Read a stored ``0``/``1`` flag, refusing anything else.

    Raises:
        ConversationStoreError: If the stored value is not exactly ``0`` or ``1``.
    """
    if type(value) is not int or value not in {0, 1}:
        msg = f"a stored flag is not 0 or 1: {describe_untrusted(value)}"
        raise ConversationStoreError(msg)
    return bool(value)


def _checked_home(home: object) -> RecordHome:
    """Validate the home a write carries (ADR-0386 §4, §6:2), before any I/O.

    Re-validated from its dump, so a home built without validation cannot reach a row.

    Raises:
        ValueError: If it is not a :class:`~ai_assistant.core.types.RecordHome`, or is
            one :func:`~ai_assistant.core.types.home_may_be_written` does not allow
            (ADR-0383 §2:3, §4:7).
    """
    if not isinstance(home, RecordHome):
        msg = f"a home must be a RecordHome, got {type(home).__name__}"
        raise ValueError(msg)
    checked = RecordHome.model_validate(home.model_dump())
    if not home_may_be_written(checked):
        msg = f"a {checked.kind} home is one no write may carry (ADR-0383 §2:3)"
        raise ValueError(msg)
    return checked


def _home_from(kind: Any, home_id: Any) -> RecordHome:
    """Rebuild a stored home from its two columns.

    A row with no home, or one that does not read as a home, is not read as anyone's:
    it raises, as any other corrupt row does (ADR-0383 §5:3).

    Raises:
        ValidationError: If the two columns do not make a home.
    """
    return RecordHome(kind=kind, id=home_id)


def _message_from(row: Sequence[Any]) -> TranscriptMessage | DeletedMessage:
    """Rebuild a message, or its marker, from the message columns.

    The columns are ``conversation_id, position, author, written_at, text,
    replies_to, options, cut_off, device_id, message_id, deleted, came_through,
    home_kind, home_id, placement, say, level``. A marker carries no home, no score, no
    say and no level (ADR-0293 §5:12), and its row's are not read.

    Raises:
        ConversationStoreError: If the stored row does not decode.
    """
    try:
        if _bool_of(row[10]):
            return DeletedMessage(conversation_id=row[0], position=row[1])
        options = _json_list_of(row[6])
        return TranscriptMessage(
            conversation_id=row[0],
            position=row[1],
            written_at=_instant_from(row[3], what="written_at"),
            author=MessageAuthor(str(row[2])),
            text=row[4],
            replies_to=row[5],
            options=cast("tuple[str, ...]", tuple(options)),  # validated by the model
            cut_off=_bool_of(row[7]),
            device_id=row[8],
            message_id=row[9],
            came_through=row[11],
            home=_home_from(row[12], row[13]),
            placement=_placement_from(row[14]),
            say=_say_from(row[15]),
            level=_level_from(row[16]),
        )
    except (ValidationError, ValueError, TypeError, OverflowError) as exc:
        msg = f"a stored message could not be decoded: {exc}"
        raise ConversationStoreError(msg) from exc


def _placement_from(value: object) -> Placement:
    """Rebuild a stored score from its column (ADR-0393 §4:2).

    A row with none, or one that does not read as a score, is not read as anyone's: it
    raises, as any other corrupt row does.

    Raises:
        ValueError: If the column holds no score's JSON text.
    """
    if type(value) is not str:
        msg = f"a stored record carries no score: {describe_untrusted(value)}"
        raise ValueError(msg)
    return Placement.model_validate_json(value)


def _say_from(value: object) -> SayField:
    """Rebuild a stored say from its column (ADR-0395 §4:1).

    A row with none, or one that does not read as a say, is not read as anyone's: it
    raises, as any other corrupt row does.

    Raises:
        ValueError: If the column holds no say's JSON text.
    """
    if type(value) is not str:
        msg = f"a stored message carries no say: {describe_untrusted(value)}"
        raise ValueError(msg)
    return _SAY.validate_json(value)


def _level_from(value: object) -> LevelField:
    """Rebuild a stored level from its column (ADR-0395 §4:1), refusing none as corrupt.

    Raises:
        ValueError: If the column holds no level's JSON text.
    """
    if type(value) is not str:
        msg = f"a stored message carries no level: {describe_untrusted(value)}"
        raise ValueError(msg)
    return _LEVEL.validate_json(value)


#: How a message's say and level are stored and read: each as its JSON text, in a column
#: of its own (ADR-0395 §4:1).
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)

#: How many columns :func:`_message_from` reads.
_MESSAGE_COLUMNS: Final = 17


def _exported_from(row: Sequence[Any]) -> ExportedMessage:
    """Rebuild a standing message as the export carries it, with its effect id.

    The columns are :func:`_message_from`'s, then ``effect_id`` (ADR-0350 §12:9).

    Raises:
        ConversationStoreError: If the stored row does not decode, or is a marker,
            which the export does not carry.
    """
    message = _message_from(row[:_MESSAGE_COLUMNS])
    if not isinstance(message, TranscriptMessage):
        msg = "a deleted message's marker was read as a standing message"
        raise ConversationStoreError(msg)
    try:
        return ExportedMessage(**dict(message), effect_id=row[_MESSAGE_COLUMNS])
    except ValidationError as exc:
        msg = f"a stored message's effect id could not be decoded: {exc}"
        raise ConversationStoreError(msg) from exc


def _checked_effect_id(effect_id: object) -> str:
    """Check the effect record ``effect_position`` names, through ``core``'s type.

    Raises:
        ValueError: If ``effect_id`` is not a non-blank ``str``.
    """
    try:
        return _EFFECT_ID.validate_python(effect_id, strict=True)
    except ValidationError as exc:
        msg = f"effect_id must be a non-blank str, got {describe_untrusted(effect_id)}"
        raise ValueError(msg) from exc


def _change_from(row: Sequence[Any]) -> ChatChange:
    """Rebuild one change from its row and, for an addition, the message it names.

    The columns are ``seq, kind, conversation_id, position, devices`` and then the
    message columns of the joined row, ``NULL`` where none joined.

    Raises:
        ConversationStoreError: If the stored row does not decode, or an addition
            names a message the transcript does not hold standing.
    """
    seq, kind, conversation_id = row[0], row[1], row[2]
    try:
        if kind == "message_added":
            message = _message_from(row[5:])
            if not isinstance(message, TranscriptMessage):
                msg = "an addition names a message that was deleted"
                raise ConversationStoreError(msg)
            return MessageAddedChange(seq=seq, message=message)
        if kind == "message_deleted":
            marker = DeletedMessage(conversation_id=conversation_id, position=row[3])
            return MessageDeletedChange(seq=seq, marker=marker)
        if kind == "conversation_started":
            return ConversationStartedChange(
                seq=seq,
                conversation_id=conversation_id,
                devices=_devices_from(conversation_id, row[4]),
            )
        if kind == "conversation_deleted":
            return ConversationDeletedChange(seq=seq, conversation_id=conversation_id)
        if kind == "devices_changed":
            return DevicesChangedChange(
                seq=seq,
                conversation_id=conversation_id,
                devices=_devices_from(conversation_id, row[4]),
            )
    except ConversationStoreError:
        raise
    except (ValidationError, ValueError, TypeError) as exc:
        msg = f"a stored change could not be decoded: {exc}"
        raise ConversationStoreError(msg) from exc
    msg = f"a stored change carries an unknown kind: {describe_untrusted(kind)}"
    raise ConversationStoreError(msg)


def _readers_from(conversation_id: object, value: object) -> tuple[ChatDevice, ...]:
    """Rebuild the readers a deletion row keeps, surfacing corruption as this seam's error.

    Unlike a set of devices, the readers of a conversation's whole history are not
    bounded by :data:`~ai_assistant.core.types.CHAT_DEVICES_MAX`: each set was, and a
    device may have come and gone.

    Raises:
        ConversationStoreError: If the stored value is not a JSON list of distinct
            devices.
    """
    try:
        decoded = [ChatDevice.model_validate(one) for one in _json_list_of(value)]
    except (ValueError, TypeError) as exc:
        described = describe_untrusted(conversation_id)
        msg = f"a stored deletion's readers could not be decoded for {described}"
        raise ConversationStoreError(msg) from exc
    if len({one.device_id for one in decoded}) != len(decoded):
        msg = f"a stored deletion names a reader twice for {describe_untrusted(conversation_id)}"
        raise ConversationStoreError(msg)
    return tuple(decoded)


def _set_before(conversation_id: object, value: object) -> tuple[ChatDevice, ...]:
    """The set a change was recorded under, ``NULL`` read as none: no row before it.

    A row that is there and holds no set reaches here as an empty blob (see
    :data:`_DEVICE_CHANGES_SQL`), which :func:`_devices_from` refuses.

    Raises:
        ConversationStoreError: If the stored set does not decode.
    """
    return () if value is None else _devices_from(conversation_id, value)


def _named(device: str, devices: tuple[ChatDevice, ...]) -> ChatDevice | None:
    """The entry ``devices`` holds for ``device``, or ``None``."""
    return next((one for one in devices if one.device_id == device), None)


def _reaches(device: str, row: Sequence[Any]) -> bool:
    """Whether the change in ``row`` reaches ``device`` (ADR-0296 §4:5).

    ``row`` is one of :data:`_DEVICE_CHANGES_SQL`'s: the change's own set is column 4
    and the set it was recorded under the last. A change that sets a set reaches every
    device in it before or after; a deletion, every device that read the conversation
    at any point of its recorded history (none, where a row written before those were
    kept holds none); every other change, the ends that read its conversation as
    its devices stood when it was recorded.

    Raises:
        ConversationStoreError: If a stored set of devices does not decode, or the
            change's kind is none this store writes.
    """
    kind, conversation_id, own, before = row[1], row[2], row[4], row[-1]
    if kind in {"conversation_started", "devices_changed"}:
        return (
            _named(device, _devices_from(conversation_id, own)) is not None
            or _named(device, _set_before(conversation_id, before)) is not None
        )
    if kind == "conversation_deleted":
        ends = () if own is None else _readers_from(conversation_id, own)
    elif kind in {"message_added", "message_deleted"}:
        ends = _set_before(conversation_id, before)
    else:
        msg = f"a stored change carries an unknown kind: {describe_untrusted(kind)}"
        raise ConversationStoreError(msg)
    held = _named(device, ends)
    return held is not None and held.access.reads


def _adds_reader(device: str, row: Sequence[Any]) -> bool:
    """Whether the change in ``row`` makes ``device`` an end for reading (ADR-0298 §7:6).

    A change setting a conversation's devices — its start among them — under which the
    device reads where, in the set it was recorded under, it did not. A "my devices"
    change belongs to no conversation and adds the device to none.

    Raises:
        ConversationStoreError: If a stored set of devices does not decode.
    """
    kind, conversation_id, own, before = row[1], row[2], row[4], row[-1]
    if kind not in {"conversation_started", "devices_changed"} or conversation_id is None:
        return False
    now = _named(device, _devices_from(conversation_id, own))
    then = _named(device, _set_before(conversation_id, before))
    return now is not None and now.access.reads and (then is None or not then.access.reads)


def _device_change_from(row: Sequence[Any], snapshot: Sequence[Any] | None) -> DeviceChange:
    """Rebuild one change a device may see, with its snapshot's rows where it has one.

    Raises:
        ConversationStoreError: If a stored row does not decode.
    """
    change = _change_from(row)
    if snapshot is None:
        return DeviceChange(change=change)
    try:
        return DeviceChange(
            change=change, snapshot=tuple(_message_from(one) for one in reversed(snapshot))
        )
    except ValidationError as exc:
        msg = f"a stored snapshot is inconsistent: {exc}"
        raise ConversationStoreError(msg) from exc


class SqliteConversationStore:
    """A persistent ``ConversationStore`` backed by ``sqlite3``."""

    def __init__(  # noqa: PLR0913 — one keyword per injected seam the contract names
        self,
        *,
        path: Path | str,
        now: Clock = _utcnow,
        new_id: Callable[[], str] = _random_id,
        retention: timedelta | None = _DEFAULT_EPISODE_RETENTION,
        tombstone_grace: timedelta = _DEFAULT_TOMBSTONE_GRACE,
        purge_batch: int = _DEFAULT_PURGE_BATCH,
        sight_mode: SightMode = SightMode.COUNT,
        score_mode: ScoreSightMode = ScoreSightMode.COUNT,
    ) -> None:
        """Open (or create) the store at ``path``.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
            now: Clock the store stamps and judges deadlines with; injectable for
                deterministic tests. Guarded by
                :func:`~ai_assistant.core.clock.checked_clock`, because this seam
                never reaches a `core` field validator — every reading becomes an
                integer microsecond epoch — so the producer is the only place a
                naive or indeterminate reading can be caught (ADR-0026 §7).
            new_id: The injected id factory ``start`` mints through (ADR-0074 §1).
            retention: The horizon an idle conversation is reclaimed against;
                ``None`` disables reclaim entirely (ADR-0074 §7).
            tombstone_grace: How long a stamped conversation's record outlives the
                stamp (ADR-0074 §8).
            purge_batch: The batch size :meth:`stamped_conversation_ids` uses by
                default.
            sight_mode: Whether a store bound to a sight withholds or only counts
                (ADR-0383 §7:10), fixed here and read from no setting.
            score_mode: Whether a store bound to a sight and withholding also sees a
                message by its score or only counts what that would add (ADR-0393
                §7:1), fixed here, apart from ``sight_mode``, and read from no setting.

        Raises:
            ValueError: If ``tombstone_grace`` is not strictly positive, if
                ``retention`` is set and not strictly positive, or if the default
                batch size is out of range. The two durations are refused
                rather than clamped for ADR-0074 §8's reason: a zero or negative
                grace and an unbounded one break the deletion protocol in opposite
                directions.
            ConversationStoreError: If the database cannot be opened or prepared.
        """
        # The type is checked before the comparison, because `None <= timedelta(0)`
        # raises `TypeError` and this constructor documents `ValueError` for a
        # duration it will not accept — whatever is wrong with it.
        if not isinstance(tombstone_grace, timedelta) or tombstone_grace <= timedelta(0):
            described = describe_untrusted(tombstone_grace)
            msg = f"tombstone_grace must be a strictly positive timedelta, got {described}"
            raise ValueError(msg)
        if retention is not None and (
            not isinstance(retention, timedelta) or retention <= timedelta(0)
        ):
            described = describe_untrusted(retention)
            msg = f"retention must be a strictly positive timedelta or None, got {described}"
            raise ValueError(msg)
        _check_page_bound("purge_batch", purge_batch)
        self._clock = checked_clock(now, owner="SqliteConversationStore")
        self._new_id = new_id
        self._retention = retention
        self._grace = tombstone_grace
        self._purge_batch = purge_batch
        self._sight_mode = sight_mode
        self._score_mode = score_mode
        #: Whether this is a copy reading inside :meth:`_counted_read`'s snapshot.
        self._snapshotted = False
        self._sight: Sight | None = None
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    # --- opening -------------------------------------------------------------

    def _setup(self) -> sqlite3.Connection:
        """Open the connection and create the schema, or fail with the seam's error."""
        try:
            inspect_existing(self._path, accepted=CONVERSATION_RECORD_FORMATS)
        except MemoryStoreError as exc:
            raise ConversationStoreError("cannot inspect conversation store format") from exc
        try:
            # `isolation_level=None` puts the driver in autocommit mode, so every
            # transaction below is an explicit `BEGIN ... COMMIT` this module
            # controls. The implicit transactions the driver would otherwise open
            # are *deferred*, upgrading to a write lock only at the first write —
            # which leaves a read-then-write mutation open to exactly the
            # interleaving the exclusion exists to forbid.
            conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
            # The one predicate, callable from a statement, so a bound store's condition
            # for a message seen by its score is the predicate's own (ADR-0393 §6).
            register_sight_functions(conn)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # ``ValueError`` is named because a path carrying an embedded NUL
            # raises it out of the driver rather than a ``sqlite3.Error``, and a
            # bad path is this layer's fault to report rather than a raw builtin
            # escaping past the ``ConversationStoreError`` boundary this
            # constructor documents. Doubly so here: the constructor already
            # documents ``ValueError`` for a duration it refuses, so an
            # untranslated one from the path reads as that instead (#1933).
            msg = f"failed to open conversation store at {self._path!r}: {exc}"
            raise ConversationStoreError(msg) from exc
        try:
            # Restricted *before* the first write, not after the schema is built.
            # SQLite copies the database file's mode onto every rollback journal
            # it creates for it, so a journal written while the file still
            # carried the process umask would be world-readable — and an
            # interrupted write leaves that journal on disk holding Tier 1 pages
            # (ADR-0004 §4). `connect` creates the file, so there is something to
            # restrict by the time this runs.
            # Refuse incompatible state before chmod or a write transaction. The
            # format marker is the whole test: the turn table whose shape was
            # probed here is retired (ADR-0283 §6, §12).
            stored_format(conn, allow_empty=True, accepted=CONVERSATION_RECORD_FORMATS)
            self._restrict_permissions()
            conn.execute("BEGIN IMMEDIATE")
            existing_format = stored_format(
                conn, allow_empty=True, accepted=CONVERSATION_RECORD_FORMATS
            )
            if existing_format is None:
                conn.execute("CREATE TABLE episode_record_format(version INTEGER NOT NULL)")
                conn.execute(
                    "INSERT INTO episode_record_format VALUES (?)", (CONVERSATION_RECORD_FORMAT,)
                )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS conversations("
                "id TEXT PRIMARY KEY, started_at INTEGER NOT NULL, "
                "last_active_at INTEGER NOT NULL, last_turn_at INTEGER, deleted_at INTEGER, "
                + _SEARCH_DRAW_COLUMNS
                + ")"
            )
            # Straight after the table it belongs to: `CREATE TABLE IF NOT EXISTS` is
            # a no-op against a file that already holds `conversations`, so a
            # database written before ADR-0238 would otherwise fail its first read on
            # two columns that are not there.
            self._migrate_search_draw(conn)
            # No turn table is created: the index is retired (ADR-0283 §6, §12). No
            # delivery table either: the spoken delivery report retired (ADR-0313
            # §3:3).
            # ADR-0293's chat space, beside the conversation it belongs to.
            for statement in _CHAT_SCHEMA:
                conn.execute(statement)
            self._upgrade_to_claimed(conn, existing_format)
            self._upgrade_to_came_through(conn, existing_format)
            self._upgrade_to_homes(conn, existing_format)
            self._upgrade_to_deletion_homes(conn, existing_format)
            self._upgrade_to_scores(conn, existing_format)
            self._upgrade_to_said(conn, existing_format)
            self._upgrade_to_voices(conn, existing_format)
            conn.execute(_EFFECT_INDEX)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS conversations_activity "
                "ON conversations(last_active_at DESC, id)"
            )
            conn.execute("COMMIT")
            self._set_foreign_keys(conn, enforced=True)
        except MemoryStoreError as exc:
            conn.close()
            raise ConversationStoreError("cannot read conversation record format") from exc
        except ConversationStoreError, IncompatibleStateError:
            conn.close()  # never leak the connection when opening fails
            raise
        except (sqlite3.Error, OSError) as exc:
            conn.close()
            msg = f"failed to open conversation store at {self._path!r}: {exc}"
            raise ConversationStoreError(msg) from exc
        return conn

    @staticmethod
    def _set_foreign_keys(conn: sqlite3.Connection, *, enforced: bool) -> None:
        """Set foreign key enforcement for this connection, and prove the setting took.

        ``PRAGMA foreign_keys`` is **per connection**, so switching it on here is
        what makes the constraints in :data:`_CHAT_SCHEMA` mean anything at all
        — a schema carrying a key nobody enforces is documentation.

        Reading the setting back is the point of the method rather than a flourish:
        the statement is a **silent no-op** in a build compiled with
        ``SQLITE_OMIT_FOREIGN_KEY`` and inside an open transaction alike, and either
        way the store would go on believing something about a setting it had not
        changed. The call is issued at open, where nothing has begun one.

        A build that omits foreign keys altogether reads back ``0`` whatever is
        asked of it, so it fails the ``enforced=True`` call — loudly, at
        construction, which is where to discover that this store cannot keep its
        own invariant. ``enforced=False`` is kept for a caller that must copy rows
        the constraint would refuse; nothing in this module is one today.

        Raises:
            ConversationStoreError: If the setting did not take.
        """
        statement, wanted = (
            ("PRAGMA foreign_keys = ON", 1)
            if enforced
            else (
                "PRAGMA foreign_keys = OFF",
                0,
            )
        )
        conn.execute(statement)
        reading = conn.execute("PRAGMA foreign_keys").fetchone()
        if not reading or reading[0] != wanted:
            msg = (
                "this SQLite build does not enforce foreign keys, so a row kept under a "
                "conversation could not be kept from naming one that does not exist"
                if enforced
                else "foreign key enforcement could not be switched off for the schema rebuild"
            )
            raise ConversationStoreError(msg)

    @staticmethod
    def _migrate_search_draw(conn: sqlite3.Connection) -> None:
        """Add ADR-0238 §8's counter and flag to a ``conversations`` table without them.

        **It stays although nothing reads either column** (ADR-0247 §5). What it buys
        is one shape: a file written before ADR-0238, one written under it and one
        written after the budget's removal all hold the same ``conversations`` table,
        so no read, export or backup has to know which of the three it is looking at.
        Dropping the pair instead would mean rebuilding the one table holding every
        conversation, which ADR-0247 §13 defers with what fires it.

        ``NOT NULL DEFAULT 0`` on both is what makes it free — SQLite adds the columns
        in constant time **without rewriting a row**, and no existing column changes.
        **Nothing back-fills either one** (ADR-0247 §10): no inference, repair or
        reconstruction is performed on any row, and a conversation whose flag reads
        ``0`` behaves exactly as one whose flag reads ``1``, because neither is read.

        An ``ALTER TABLE ... ADD COLUMN`` rather than a rebuild, because that is the
        whole of what is owed. ``PRAGMA table_info`` is read rather than the stored DDL
        text, because what decides is the shape the table actually has. Each column is
        checked on its own, so a file interrupted between the two ``ALTER`` statements
        is brought forward rather than left half-migrated.
        """
        present = {str(row[1]) for row in conn.execute("PRAGMA table_info(conversations)")}
        for column in _SEARCH_DRAW_COLUMNS.split(", "):
            if column.split(" ")[0] not in present:
                conn.execute("ALTER TABLE conversations ADD COLUMN " + column)

    @staticmethod
    def _upgrade_to_claimed(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at the label 12 to ADR-0350 §12:9's, in place (ADR-0326 §4:1).

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after :data:`_CHAT_SCHEMA`, so
        it completes or rolls back with the transaction (§4:3). The ``messages`` table
        gains :data:`_EFFECT_COLUMN` where it lacks it — read from ``PRAGMA table_info``,
        as :meth:`_migrate_search_draw` reads its columns, so a fresh file, whose table
        :data:`_CHAT_SCHEMA` has just created, gains it here too. No row is rewritten:
        every message the file holds carries no effect id, since no build before this
        one recorded a claim (§4:4). The label then advances, so an older build, which
        reads 12 alone, refuses the file (§5:3).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        present = {str(row[1]) for row in conn.execute("PRAGMA table_info(messages)")}
        if _EFFECT_COLUMN.split(" ")[0] not in present:
            conn.execute("ALTER TABLE messages ADD COLUMN " + _EFFECT_COLUMN)
        if found is not None and found < CLAIMED_CONVERSATION_RECORD_FORMAT:
            conn.execute(
                "UPDATE episode_record_format SET version = ?",
                (CLAIMED_CONVERSATION_RECORD_FORMAT,),
            )

    @staticmethod
    def _upgrade_to_came_through(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0378 §8:2's, in place (ADR-0326 §4:1).

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_claimed` has carried a file to 13, so the upgrades chain
        (§4:5), and it completes or rolls back with the transaction (§4:3). The
        ``messages`` table gains :data:`_CAME_THROUGH_COLUMN` where it lacks it, read from
        ``PRAGMA table_info`` as :meth:`_upgrade_to_claimed` reads its column, so a fresh
        file gains it here too. Each standing user's message a file held before it is set
        as having come through the device it is written from, which is what a message
        from before reads as (ADR-0378 §8:2); every other byte is kept (§4:4). The label
        then advances, so an older build, which reads 12 and 13 alone, refuses the file
        (§5:3).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        present = {str(row[1]) for row in conn.execute("PRAGMA table_info(messages)")}
        if _CAME_THROUGH_COLUMN.split(" ")[0] not in present:
            conn.execute("ALTER TABLE messages ADD COLUMN " + _CAME_THROUGH_COLUMN)
        if found is not None and found < CAME_THROUGH_CONVERSATION_RECORD_FORMAT:
            conn.execute(
                "UPDATE messages SET came_through = device_id "
                "WHERE deleted = 0 AND device_id IS NOT NULL AND came_through IS NULL"
            )
            conn.execute(
                "UPDATE episode_record_format SET version = ?",
                (CAME_THROUGH_CONVERSATION_RECORD_FORMAT,),
            )

    @staticmethod
    def _upgrade_to_homes(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0383 §5:1's, in place (ADR-0326 §4:1).

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_came_through` has carried a file to 14, so the upgrades chain
        (§4:5), and it completes or rolls back with the transaction (§4:3). Each table of
        :data:`_HOMED_TABLES` gains :data:`_HOME_COLUMNS` where it lacks them, read from
        ``PRAGMA table_info`` as the earlier upgrades read their columns, so a fresh file
        gains them here too. Every conversation and every message a file held before them,
        a deleted message's marker included, is written as the owner's domain, whatever
        the works that wrote them were for: nothing asks the owner anything (ADR-0383
        §5:1). No other byte moves (§4:4), and no device row, change or bookkeeping row
        gains a home (ADR-0383 §3). The label then advances, so an older build, which reads
        12 to 14, refuses the file (§5:3).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        for table in _HOMED_TABLES:
            present = {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}
            for column in _HOME_COLUMNS:
                if column.split(" ")[0] not in present:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
        if found is not None and found < HOMED_CONVERSATION_RECORD_FORMAT:
            owners = RecordHome.owners()
            for table in _HOMED_TABLES:
                conn.execute(
                    f"UPDATE {table} SET home_kind = ?, home_id = ?",  # noqa: S608 — a module constant, no input
                    (owners.kind.value, owners.id),
                )
            conn.execute(
                "UPDATE episode_record_format SET version = ?",
                (HOMED_CONVERSATION_RECORD_FORMAT,),
            )

    @staticmethod
    def _upgrade_to_deletion_homes(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0389 §3:1's, in place (ADR-0326 §4:1).

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after :meth:`_upgrade_to_homes`
        has carried a file to 15 and every conversation row holds a home, so the upgrades
        chain (§4:5), and it completes or rolls back with the transaction (§4:3). The
        ``chat_changes`` table gains :data:`_HOME_COLUMNS` where it lacks them, read from
        ``PRAGMA table_info`` as the earlier upgrades read their columns, so a fresh file
        gains them here too and there is one shape. Every ``conversation_deleted`` row a
        file held before them is written its conversation row's two home columns, as they
        stand, where that row stands, and the owner's domain where it does not, a dropped
        conversation's home being one nothing in the file recalls (ADR-0389 §3:3, as
        ADR-0383 §5:1 writes the owner's domain whatever a record's facts say). No other
        change row gains a home, and no other byte moves (§4:4). The label then advances,
        so an older build, which reads 12 to 15, refuses the file (§5:3).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        present = {str(row[1]) for row in conn.execute(f"PRAGMA table_info({_CHANGES_TABLE})")}
        for column in _HOME_COLUMNS:
            if column.split(" ")[0] not in present:
                conn.execute(f"ALTER TABLE {_CHANGES_TABLE} ADD COLUMN {column}")
        if found is not None and found < DELETION_HOMES_CONVERSATION_RECORD_FORMAT:
            owners = RecordHome.owners()
            conn.execute(
                "UPDATE chat_changes SET "
                "home_kind = (SELECT v.home_kind FROM conversations v "
                "WHERE v.id = chat_changes.conversation_id), "
                "home_id = (SELECT v.home_id FROM conversations v "
                "WHERE v.id = chat_changes.conversation_id) "
                "WHERE kind = 'conversation_deleted' AND EXISTS "
                "(SELECT 1 FROM conversations v WHERE v.id = chat_changes.conversation_id)"
            )
            conn.execute(
                "UPDATE chat_changes SET home_kind = ?, home_id = ? "
                "WHERE kind = 'conversation_deleted' AND NOT EXISTS "
                "(SELECT 1 FROM conversations v WHERE v.id = chat_changes.conversation_id)",
                (owners.kind.value, owners.id),
            )
            conn.execute(
                "UPDATE episode_record_format SET version = ?",
                (DELETION_HOMES_CONVERSATION_RECORD_FORMAT,),
            )

    @staticmethod
    def _upgrade_to_scores(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0393 §4's, in place (ADR-0326 §4:1).

        ADR-0393 §8:1's one step for this store (§8:2). Runs inside :meth:`_setup`'s
        ``BEGIN IMMEDIATE``, after :meth:`_upgrade_to_deletion_homes` has carried a file to
        16 and every conversation and message row holds a home, so the upgrades chain
        (§4:5), and it completes or rolls back with the transaction (§4:3). Each table of
        :data:`_SCORED_TABLES` gains :data:`_SCORE_COLUMN` where it lacks it, read from
        ``PRAGMA table_info`` as the earlier upgrades read their columns, so a fresh file
        gains it here too and there is one shape. Every conversation and every message a
        file held before it, a deleted message's marker included, is written its own
        home's people as its score, set by derivation with no instant (ADR-0393 §4:6): no
        record any earlier label held carries a score, so none was reach ``owner``, and
        none is anyone's after. A row whose home does not read as one is left with none,
        for the decoder to refuse as the corrupt row it is, never scored as anyone's. No
        other byte moves (§4:4), no device, change or bookkeeping row gains a score, and
        no name the say or the level could take is written. The label then advances, so
        an older build, which reads 12 to 16, refuses the file (§5:3).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        for table in _SCORED_TABLES:
            present = {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}
            if _SCORE_COLUMN.split(" ")[0] not in present:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {_SCORE_COLUMN}")
        if found is None or found >= SCORED_CONVERSATION_RECORD_FORMAT:
            return
        for table in _SCORED_TABLES:
            homes = conn.execute(
                f"SELECT DISTINCT home_kind, home_id FROM {table}"  # noqa: S608 — a module constant, no input
            ).fetchall()
            for kind, home_id in homes:
                home = stored_home(kind, home_id)
                if home is None:
                    continue
                conn.execute(
                    f"UPDATE {table} SET placement = ? "  # noqa: S608 — a module constant, no input
                    "WHERE home_kind IS ? AND home_id IS ?",
                    (home_score(home, at=None).model_dump_json(), kind, home_id),
                )
        conn.execute(
            "UPDATE episode_record_format SET version = ?", (SCORED_CONVERSATION_RECORD_FORMAT,)
        )

    @staticmethod
    def _upgrade_to_said(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0395 §4's, in place (ADR-0326 §4:1).

        ADR-0395 §4:5's one step for this store, a step of its own. Runs inside
        :meth:`_setup`'s ``BEGIN IMMEDIATE``, after :meth:`_upgrade_to_scores` has carried
        a file to 17 and every message row holds a home, so the upgrades chain (§4:5), and
        it completes or rolls back with the transaction (§4:3). The ``messages`` table
        gains :data:`_SAID_COLUMNS` where it lacks them, read from ``PRAGMA table_info`` as
        the earlier upgrades read their columns, so a fresh file gains them here too and
        there is one shape. Every message a file held before them, a deleted message's
        marker included, is written §3's last row: its own home's people's say, never a
        stranger's (ADR-0391 §2:4), and a level that lowers nothing, since no message
        carries a mark of resting on outside content or the parties it is outside by
        (:func:`~ai_assistant.memory._says_upgrade.weak_where`, the memory store's rule,
        over a mark no message holds). A row whose home does not read as one, or is a
        group's, is left with neither, for the decoder to refuse as the corrupt row it is,
        never given anyone's say. No other byte moves (§4:4): no conversation, device,
        change or bookkeeping row gains either. The label then advances, so an older
        build, which reads 12 to 17, refuses the file (§5:3), and one log event gives the
        counts (§6:3).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        present = {str(row[1]) for row in conn.execute("PRAGMA table_info(messages)")}
        for column in _SAID_COLUMNS:
            if column.split(" ")[0] not in present:
                conn.execute(f"ALTER TABLE messages ADD COLUMN {column}")
        if found is None or found >= SAID_CONVERSATION_RECORD_FORMAT:
            return
        counts = SaidCounts()
        level = weak_where(False)
        stored_level = _LEVEL.dump_json(level).decode()
        homes = conn.execute("SELECT DISTINCT home_kind, home_id FROM messages").fetchall()
        for kind, home_id in homes:
            home = stored_home(kind, home_id)
            if home is None:
                continue
            try:
                say = _SAY.dump_json(home_say(home)).decode()
            except ValueError:
                continue
            written = conn.execute(
                "UPDATE messages SET say = ?, level = ? WHERE home_kind IS ? AND home_id IS ?",
                (say, stored_level, kind, home_id),
            ).rowcount
            for _ in range(written):
                counts.count(_SAID_KIND, level)
        conn.execute(
            "UPDATE episode_record_format SET version = ?", (SAID_CONVERSATION_RECORD_FORMAT,)
        )
        log_said(counts, store=_STORE_CODE)

    @staticmethod
    def _upgrade_to_voices(conn: sqlite3.Connection, found: int | None) -> None:
        """Give every message the voices ADR-0409 §5 names, and move the label to 19.

        ADR-0401 §3:1's one step for this store, under ADR-0407 §11's rule as ADR-0409 §5
        replaces its §11:2, in place at the same label (ADR-0409 §6:1). Runs inside
        :meth:`_setup`'s ``BEGIN IMMEDIATE``, after :meth:`_upgrade_to_said` has carried a
        file to 18 and every message row holds a say and a level, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3). A
        message the assistant sent is its home's people's at normal (ADR-0407 §11:1,
        :func:`~ai_assistant.memory._voices_upgrade.homes_said`). A user's message is the
        hub chat's, read by its stored say and level alone (ADR-0409 §5:2,
        :func:`~ai_assistant.memory._voices_upgrade.hub_chat_voices`): the people its say
        names at normal, whatever level it held, or anyone's at none where it was recorded
        at none or names no person; so none is left naming a person below normal or at
        strong (§5:1). **Only the ``say`` and ``level`` columns of a message move**, and
        only where they change: no deleted message's marker, whose author is gone and whose
        say and level no read gives back. A row with no say or level, one
        :meth:`_upgrade_to_said` left for the decoder to refuse, one either of whose does
        not read as one, and an assistant's message whose home gives no say a write may
        carry, stay as they are, for every read to judge as before. The label then
        advances, so an older build, which reads 12 to 18, refuses the file (§5:3), and one
        log event gives the counts (ADR-0407 §11:4), by kind: ``assistant_entry`` and
        ``user_entry``.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= CONVERSATION_RECORD_FORMAT:
            return
        counts = VoicesCounts()
        for rowid, author, kind, home_id, say, level in conn.execute(
            "SELECT rowid, author, home_kind, home_id, say, level FROM messages "
            "WHERE author IN (?, ?) AND deleted = 0 ORDER BY rowid",
            (MessageAuthor.ASSISTANT.value, MessageAuthor.USER.value),
        ).fetchall():
            held = read_said(say, level, column=True)
            if held is None:
                continue
            if author == MessageAuthor.USER.value:
                code, given = _USER_VOICES_KIND, hub_chat_voices(held)
            else:
                code, home = _VOICES_KIND, homes_said(stored_home(kind, home_id))
                if home is None:
                    continue
                given = home
            if counts.count(code, before=held, after=given):
                conn.execute(
                    "UPDATE messages SET say = ?, level = ? WHERE rowid = ?",
                    (*said_text(given), rowid),
                )
        conn.execute("UPDATE episode_record_format SET version = ?", (CONVERSATION_RECORD_FORMAT,))
        log_voices(counts, store=_STORE_CODE)

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case rather than a fault — :data:`_SIDECARS`
        names every file SQLite *may* keep, and a cleanly closed database has none of
        them — so absence is tolerated one name at a time. Nothing else is: a sidecar
        this process cannot restrict is a Tier 1 file it is about to write through, so
        that failure propagates and the open fails.

        A *symlink* under a sidecar's name is skipped rather than followed. ``chmod``
        follows links, and ``os.chmod(follow_symlinks=False)`` is unsupported on
        Linux, so restricting one would silently narrow a file that holds none of
        this store's data and that this store has no business modifying.

        Skipping it strands no page anywhere this method could not reach, because
        SQLite does not follow such a link either (verified against 3.53.1, and
        asserted in the conversation store's tests): a symlinked ``-journal`` is not
        a hot journal, so SQLite unlinks *the link* at the first statement and writes
        a real file in its place — which inherits the ``0600`` set just above — and a
        symlinked ``-wal`` on a WAL-mode database is refused outright rather than
        written through. What is left is a check-then-chmod race, and winning it
        needs write access to the database's own directory, which is already past
        ADR-0004 §4 by routes this method could never close.

        A no-op in memory, where there is no file to restrict.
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

    # --- a store bound to a sight (ADR-0383 §7, §11) --------------------------

    def bound(self, sight: Sight) -> SqliteConversationStore:
        """This store, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing this store's connection and lock by reference, with the
        sight set: the meet of the one it was already bound to, where it was (§6:6). It
        opens nothing, and closing either closes both.

        The mode it answers in is :meth:`~ai_assistant.core.types.Sight.answered_in`'s:
        withholding for the owner's sight whatever mode this store was built in, with no
        count event (ADR-0385 §3:5), and the mode it was built in for every other.

        Raises:
            ValueError: If this store is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        view._sight_mode = view._sight.answered_in(self._sight_mode)
        return view

    def _withholding(self) -> Sight | None:
        """The sight this store withholds by, where it is bound and withholds."""
        return None if self._sight_mode is SightMode.COUNT else self._sight

    def _seen(self, prefix: str = "") -> tuple[str, list[object]]:
        """The sight's condition over a row's home columns; ``1`` where none is held back.

        Args:
            prefix: The table alias the columns are qualified by, with its dot, or
                nothing.
        """
        sight = self._withholding()
        if sight is None:
            return "1", []
        return seen_sql(sight, kind_column=f"{prefix}home_kind", id_column=f"{prefix}home_id")

    def _holds(self, kind: object, ident: object) -> bool:
        """Whether this store, as bound, holds a record whose home columns are these, by home.

        For a record seen by its home alone: a conversation's deletion, and the home half
        of a conversation's or a message's (:meth:`_holds_conversation`,
        :meth:`_holds_message`).
        """
        sight = self._withholding()
        return sight is None or sight.sees(stored_home(kind, ident))

    # --- sight by score (ADR-0393 §6, §7) --------------------------------------

    def _adding(self) -> Sight | None:
        """The sight this store sees messages by their score through, where it does.

        Where it is bound, withholds by home, was built to add
        (:attr:`~ai_assistant.core.types.ScoreSightMode.ADD`), and the sight is not the
        owner's (:attr:`~ai_assistant.core.types.Sight.sees_by_score`); a message being
        the kind :func:`~ai_assistant.core.types.seen_by_score` names.
        """
        sight = self._withholding()
        if (
            sight is None
            or self._score_mode is not ScoreSightMode.ADD
            or not sight.sees_by_score
            or not seen_by_score(TranscriptMessage)
        ):
            return None
        return sight

    def _score_counting(self) -> Sight | None:
        """The sight this store counts what sight by score would add for, where it does.

        As :meth:`_adding`, for a store built to count
        (:attr:`~ai_assistant.core.types.ScoreSightMode.COUNT`): never the owner's sight,
        and never a store that does not withhold (ADR-0393 §7:2, §7:3).
        """
        sight = self._withholding()
        if (
            sight is None
            or self._snapshotted
            or self._score_mode is not ScoreSightMode.COUNT
            or not sight.sees_by_score
            or not seen_by_score(TranscriptMessage)
        ):
            return None
        return sight

    def _message_seen(self, prefix: str = "") -> tuple[str, list[object]]:
        """The sight's condition over a message's row; ``1`` where none is held back.

        Its home's positive match (:meth:`_seen`), and, where this store adds by score,
        or the one predicate's own answer with the row's score (``sight_sees``), so the
        condition answers as
        :meth:`~ai_assistant.core.types.Sight.sees` with the row's score does.

        Args:
            prefix: The table alias the columns are qualified by, with its dot, or
                nothing.
        """
        held, params = self._seen(prefix)
        sight = self._adding()
        if sight is None:
            return held, params
        return f"({held} OR {sees_sql(prefix)})", [*params, sight_key(sight)]

    def _conversation_seen(self, prefix: str = "") -> tuple[str, list[object]]:
        """The sight's condition over a conversation's row; ``1`` where none is held back.

        Its home's positive match (:meth:`_seen`), and, where this store adds by score,
        or that it keeps a message every bound sees by its score
        (:meth:`~ai_assistant.core.types.Sight.sees_by_its_score`, ADR-0393 §6:2): a rule
        that only narrows as bounds are added, so binding again never widens (§6:6).

        Args:
            prefix: The alias the conversation's columns are qualified by, with its dot,
                or nothing for a statement over ``conversations`` itself.
        """
        held, params = self._seen(prefix)
        sight = self._adding()
        if sight is None:
            return held, params
        outer = f"{prefix}id" if prefix else "conversations.id"
        # Only a conversation whose own home reads is held with a message: one with no
        # home, or one the store cannot read, is withheld from every sight (ADR-0383
        # §5:3), whatever any message of it is scored.
        return (
            f"({held} OR ({home_reads_sql(prefix)} AND EXISTS (SELECT 1 FROM messages sm "  # noqa: S608 — module text; values bound
            f"WHERE sm.conversation_id = {outer} AND {holds_with_sql('sm.')})))",
            [*params, sight_key(sight)],
        )

    def _holds_message(self, kind: object, ident: object, placement: object) -> bool:
        """Whether this store, as bound, holds a message whose row holds these columns.

        By its home, and, where it adds by score, by the score its row holds
        (:func:`~ai_assistant.memory._score_sight.stored_score`), as
        :meth:`_message_seen` decides it in a statement. Its conversation's being held
        is the caller's.
        """
        sight = self._withholding()
        if sight is None:
            return True
        home = stored_home(kind, ident)
        if self._adding() is None:
            return sight.sees(home)
        return sight.sees(home, score=stored_score(placement))

    def _holds_conversation(
        self, conn: sqlite3.Connection, conversation_id: str, kind: object, ident: object
    ) -> bool:
        """Whether this store, as bound, holds the conversation whose row holds these columns.

        By its home, or, where it adds by score, by a message of it every bound sees by
        its score (ADR-0393 §6:2), as :meth:`_conversation_seen` decides it.

        Raises:
            ConversationStoreError: If the store cannot be read.
        """
        if self._holds(kind, ident):
            return True
        sight = self._adding()
        if sight is None or stored_home(kind, ident) is None:
            # One with no home, or one it cannot read, is held by no sight (§5:3).
            return False
        return bool(
            self._fetch(
                conn,
                "read a conversation's messages seen by their score",
                "SELECT 1 FROM messages sm WHERE sm.conversation_id = ? "  # noqa: S608 — module text; values bound
                f"AND {holds_with_sql('sm.')} LIMIT 1",
                [conversation_id, sight_key(sight)],
            )
        )

    def _in_snapshot(self, score_mode: ScoreSightMode) -> SqliteConversationStore:
        """This store as bound, inside the read snapshot :meth:`_counted_read` holds.

        Built in ``score_mode``, on a lock of its own that nothing else takes, since the
        caller already holds this store's, and opening no transaction of its own: every
        read of it is a read of the one snapshot. It counts nothing by score.
        """
        view = copy.copy(self)
        view._score_mode = score_mode
        view._lock = asyncio.Lock()
        view._snapshotted = True
        return view

    async def _counted_read[T](
        self,
        member: str,
        read: Callable[[SqliteConversationStore], Awaitable[T]],
        held: Callable[[T], _Held],
    ) -> T:
        """Answer a read member, counting what sight by score would add to it (§7:2).

        Where this store does not count by score (:meth:`_score_counting`) the read is
        made as it is. Where it does, the read is made twice **in one snapshot**: under
        this store's lock, so no write of this process lands between, and inside one
        deferred transaction, so no other process's does either. Once as built, by home
        alone, which is the answer; and once through a copy built to add. What the second
        answer holds and the first does not is counted, by kind, in one
        ``sight_score_counted`` event where it is any. A read the first makes that fails
        fails as it would have, after the count; a second read that fails counts
        nothing. Neither changes the answer (§7:2).

        Args:
            member: The read member's name.
            read: The member's reading, on the store it is handed.
            held: The messages and conversations an answer of it holds.

        Returns:
            The answer the read made as built.

        Raises:
            ConversationStoreError: Whatever the read as built raises.
        """
        sight = self._score_counting()
        if sight is None:
            return await read(self)
        failed: ConversationStoreError | None = None
        async with self._lock:
            try:
                # Inside the ``try``: a cancellation that lands while ``BEGIN`` runs is
                # re-raised once it has run (ADR-0054), and the ``finally`` then closes
                # the snapshot it opened before the lock is let go (ADR-0060 §1).
                await _run_to_completion(self._snapshot_sync, "BEGIN")
                try:
                    answer = await read(self._in_snapshot(ScoreSightMode.COUNT))
                    given = held(answer)
                except ConversationStoreError as exc:
                    # Not held, or not readable: what it gave back is nothing.
                    failed, given = exc, frozenset()
                try:
                    adding = held(await read(self._in_snapshot(ScoreSightMode.ADD)))
                except ConversationStoreError:
                    adding = frozenset()
            finally:
                if self._snapshot_open():
                    await _run_to_completion(self._snapshot_sync, "ROLLBACK")
        added = adding - given
        count_additions(
            sight,
            store=_STORE_CODE,
            member=member,
            messages=sum(1 for one in added if one[0] == _MESSAGE),
            conversations=sum(1 for one in added if one[0] == _CONVERSATION),
        )
        if failed is not None:
            raise failed
        return answer

    def _snapshot_open(self) -> bool:
        """Whether a snapshot is open on the connection: ``False`` on a closed one.

        Read where the snapshot is closed, so a store closed under a read keeps the
        error the read raised rather than the driver's (ADR-0383 §7:2 changes no error).
        """
        try:
            return self._conn.in_transaction
        except sqlite3.ProgrammingError:
            return False

    def _snapshot_sync(self, statement: str) -> None:
        """Open (``BEGIN``) or close (``ROLLBACK``) the read snapshot on the connection.

        Deferred, so it takes no write lock: it reads one state of the file until it is
        closed, and closing a transaction that read alone writes nothing.

        Raises:
            ConversationStoreError: If the backend refuses it.
        """
        try:
            self._conn.execute(statement)
        except sqlite3.Error as exc:
            msg = f"failed to hold a read snapshot ({statement}): {exc}"
            raise ConversationStoreError(msg) from exc

    def _holds_device_rows(self) -> bool:
        """Whether this store, as bound, holds device rows: **the one place that decides it**.

        Unbound, or bound and only counting, it holds every one. Bound to a sight
        :meth:`~ai_assistant.core.types.Sight.of_owners_act` made, it holds "my devices"
        and the device rows of each conversation it holds, as the unbound store holds them
        (ADR-0389 §2:1); each member then narrows them to the conversations it holds.
        Bound to a work's, a producer's or a run's sight and withholding, it holds none
        (ADR-0383 §3:3, ADR-0389 §4:1).
        """
        sight = self._withholding()
        return sight is None or sight.reader is SightReader.OWNERS_ACT

    def _standing(self, conn: sqlite3.Connection, conversation_id: str) -> Sequence[Any] | None:
        """The conversation's row where it stands and this store, as bound, holds it.

        ``None`` where the id names nothing, a stamped conversation, or, bound and
        withholding, one it does not hold (:meth:`_holds_conversation`): a conversation
        never started, for every member naming it (ADR-0383 §7:5, §8:2).
        """
        row = self._row_of(conn, conversation_id)
        if (
            row is None
            or row[4] is not None
            or not self._holds_conversation(conn, conversation_id, row[5], row[6])
        ):
            return None
        return row

    def _keeps_unheld(self, conn: sqlite3.Connection, conversation_id: str) -> bool:
        """Whether the conversation keeps a message or marker this store, as bound, does not hold.

        A write that would remove it changes a record the bound store does not give
        back, which is refused (ADR-0383 §7:5).
        """
        if self._withholding() is None:
            return False
        where, params = self._message_seen()
        return bool(
            self._fetch(
                conn,
                "read a conversation's messages not held",
                f"SELECT 1 FROM messages WHERE conversation_id = ? AND NOT {where} LIMIT 1",  # noqa: S608 — module text; values bound
                [conversation_id, *params],
            )
        )

    def _counted(self, member: str, given: Iterable[RecordHome | None]) -> None:
        """Write §11:1's count of one read, where this store is bound and only counts."""
        if self._sight is not None and self._sight_mode is SightMode.COUNT:
            count_homes(self._sight, store=_STORE_CODE, member=member, homes=given)

    def _deciding(self, conversation: RecordHome | None, message: object) -> RecordHome | None:
        """The home a message in ``conversation`` is withheld by, for §11:1's count.

        Its conversation's, where the sight does not see that, since every message of a
        conversation it does not hold is withheld with it; otherwise its own, read from
        ``message``, the row's two home columns.
        """
        own = stored_home(*cast("Sequence[object]", message))
        if self._sight is None or self._sight.sees(conversation):
            return own
        return conversation

    # --- internals -----------------------------------------------------------

    def _now(self) -> datetime:
        """The guarded clock's reading, as this store's own error (ADR-0026 §4).

        Raises:
            ConversationStoreError: If the reading is naive, indeterminate, or
                outside the localizable range.
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise ConversationStoreError(str(exc)) from exc

    def _transaction(
        self, what: str, *, immediate: bool = True
    ) -> AbstractContextManager[sqlite3.Connection]:
        """Run the block inside one transaction, translating backend failures.

        ``IMMEDIATE`` takes the write lock up front, so a read-then-write mutation
        cannot interleave with another writer's — which is how the exclusion
        ADR-0074 §8 places on the seam holds **across processes** and not merely
        across coroutines on one loop. ``immediate=False`` is the read form: a
        deferred transaction, so several ``SELECT``s in one block see one
        consistent snapshot rather than two states either side of a racing write.

        Anything other than a backend failure propagates unchanged, after the
        transaction is rolled back, so a refusal raised inside a block leaves
        nothing of that block written.

        Raises:
            ConversationStoreError: If the backend fails at any point.
        """
        if self._snapshotted:
            # Inside :meth:`_counted_read`'s snapshot, which already holds the one
            # transaction the reads of it share; such a copy is never written through.
            if immediate:  # pragma: no cover — no write is made through a snapshot's copy
                msg = f"cannot {what} inside a read snapshot"
                raise ConversationStoreError(msg)
            return contextlib.nullcontext(self._conn)
        return transaction(self._conn, what, error=ConversationStoreError, immediate=immediate)

    @staticmethod
    def _fetch(
        conn: sqlite3.Connection, what: str, sql: str, params: Sequence[object] = ()
    ) -> list[Any]:
        """Run one read on an open connection, translating a backend failure.

        Raises:
            ConversationStoreError: If the store cannot be read.
        """
        try:
            return conn.execute(sql, tuple(params)).fetchall()
        except sqlite3.Error as exc:
            msg = f"failed to {what}: {exc}"
            raise ConversationStoreError(msg) from exc

    @staticmethod
    def _decode_conversation(row: Sequence[Any]) -> Conversation:
        """Rebuild a :class:`Conversation` from its row, surfacing corruption.

        The row is the eight columns every conversation read selects, in the order
        each of them names them, the score last. A row with no home or no score, or one
        that does not read as one, is not read as anyone's: it is corrupt (ADR-0383
        §5:3, ADR-0393 §4:2).

        Raises:
            ConversationStoreError: If the stored row does not validate.
        """
        try:
            return Conversation(
                id=row[0],
                started_at=_instant_from(row[1], what="started_at"),
                last_active_at=_instant_from(row[2], what="last_active_at"),
                last_turn_at=(
                    None if row[3] is None else _instant_from(row[3], what="last_turn_at")
                ),
                deleted_at=None if row[4] is None else _instant_from(row[4], what="deleted_at"),
                home=_home_from(row[5], row[6]),
                placement=_placement_from(row[7]),
            )
        except (ValidationError, ValueError, TypeError, OverflowError) as exc:
            msg = f"a stored conversation could not be decoded: {exc}"
            raise ConversationStoreError(msg) from exc

    @classmethod
    def _row_of(cls, conn: sqlite3.Connection, conversation_id: str) -> Sequence[Any] | None:
        """Read one conversation row inside an open transaction, or ``None``."""
        rows = cls._fetch(
            conn,
            "read a conversation",
            "SELECT c.id, c.started_at, c.last_active_at, c.last_turn_at, c.deleted_at, "
            "c.home_kind, c.home_id, c.placement "
            "FROM conversations c WHERE c.id = ?",
            (conversation_id,),
        )
        return rows[0] if rows else None

    @staticmethod
    def _record_change(
        conn: sqlite3.Connection,
        kind: str,
        conversation_id: str | None,
        *,
        position: int | None = None,
        devices: tuple[ChatDevice, ...] | None = None,
    ) -> None:
        """Record one change in the stream, inside the transaction making it (§5:10).

        Not a conversation's deletion, which :meth:`_record_deletion` records with its home.
        """
        conn.execute(
            "INSERT INTO chat_changes(kind, conversation_id, position, devices) "
            "VALUES (?, ?, ?, ?)",
            (kind, conversation_id, position, None if devices is None else _devices_json(devices)),
        )

    @classmethod
    def _record_deletion(cls, conn: sqlite3.Connection, conversation: Sequence[Any]) -> None:
        """Clear a conversation's chat and record its deletion, with its home (ADR-0389 §3:1).

        ``conversation`` is its row as :meth:`_row_of` read it, inside the transaction that
        stamps or reclaims it. The deletion keeps every device that read the conversation
        (ADR-0296 §4:5, §4:8) and the row's two home columns, as they stand: a home the
        store cannot read is kept as it is, and withholds the deletion from every bound
        store as it withholds the conversation (ADR-0389 §3:4). Nothing changes it after.
        """
        conversation_id = conversation[0]
        ends = cls._readers_of(conn, conversation_id)
        cls._clear_chat_of(conn, conversation_id)
        conn.execute(
            "INSERT INTO chat_changes(kind, conversation_id, position, devices, home_kind, "
            "home_id) VALUES ('conversation_deleted', ?, NULL, ?, ?, ?)",
            (conversation_id, _devices_json(ends), conversation[5], conversation[6]),
        )

    @classmethod
    def _highest_position(cls, conn: sqlite3.Connection, conversation_id: str) -> int:
        """The conversation's highest message position, ``0`` where it holds none.

        What a change setting a conversation's devices records beside the set, so the
        snapshot a device it adds is given is the conversation as it stood at that
        change (ADR-0298 §7:7): a position is assigned once, in the order the messages
        are written, so the messages recorded at or before the change are exactly
        those at or below it, deleted ones included as their markers.
        """
        rows = cls._fetch(
            conn,
            "read a conversation's highest position",
            "SELECT COALESCE(MAX(position), 0) FROM messages WHERE conversation_id = ?",
            (conversation_id,),
        )
        return int(rows[0][0])

    @classmethod
    def _readers_of(cls, conn: sqlite3.Connection, conversation_id: str) -> tuple[ChatDevice, ...]:
        """Every device that read the conversation at any point of its recorded history.

        What its deletion keeps (ADR-0296 §4:8): the deletion clears every change of
        the conversation, so a device removed before it, whose removal it clears, is
        told by the deletion instead. Read from each set the stream recorded, and
        from the devices the conversation has now, since one started before the chat
        space had a stream has no set recorded. Each device with its latest reading
        access, ``device_id`` ascending.

        Raises:
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        rows = cls._fetch(
            conn,
            "read a conversation's history of devices",
            "SELECT devices FROM chat_changes WHERE conversation_id = ? "
            "AND kind IN ('conversation_started', 'devices_changed') ORDER BY seq ASC",
            (conversation_id,),
        )
        readers: dict[str, ChatDevice] = {}
        for (value,) in rows:
            for one in _devices_from(conversation_id, value):
                if one.access.reads:
                    readers[one.device_id] = one
        for one in cls._devices_of(conn, conversation_id):
            if one.access.reads:
                readers[one.device_id] = one
        return tuple(readers[one] for one in sorted(readers))

    @staticmethod
    def _clear_chat_of(conn: sqlite3.Connection, conversation_id: str) -> None:
        """Delete the transcript, devices, bookkeeping and changes kept under a conversation.

        Explicitly rather than by the cascade, for the reason ``drop_if_eligible``
        gives; the change rows have no key to cascade from.
        """
        conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        conn.execute(
            "DELETE FROM conversation_devices WHERE conversation_id = ?", (conversation_id,)
        )
        conn.execute("DELETE FROM taken_in WHERE conversation_id = ?", (conversation_id,))
        conn.execute("DELETE FROM chat_changes WHERE conversation_id = ?", (conversation_id,))

    @classmethod
    def _head(cls, conn: sqlite3.Connection) -> int:
        """The change stream's latest sequence number, ``0`` before the first change.

        Read from ``sqlite_sequence``, which ``AUTOINCREMENT`` keeps, so a number
        whose row was removed still counts.
        """
        rows = cls._fetch(
            conn,
            "read the change stream's head",
            "SELECT seq FROM sqlite_sequence WHERE name = 'chat_changes'",
        )
        if not rows:
            return 0
        head = rows[0][0]
        if type(head) is not int or head < 0:
            msg = f"the change stream's head is corrupt: {describe_untrusted(head)}"
            raise ConversationStoreError(msg)
        return head

    @classmethod
    def _devices_of(
        cls, conn: sqlite3.Connection, conversation_id: str | None
    ) -> tuple[ChatDevice, ...]:
        """Read "my devices" (``None``) or one conversation's devices, ``device_id`` ascending.

        Raises:
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        if conversation_id is None:
            rows = cls._fetch(
                conn,
                "read my devices",
                "SELECT device_id, access FROM chat_devices ORDER BY device_id ASC",
            )
        else:
            rows = cls._fetch(
                conn,
                "read a conversation's devices",
                "SELECT device_id, access FROM conversation_devices WHERE conversation_id = ? "
                "ORDER BY device_id ASC",
                (conversation_id,),
            )
        try:
            return tuple(ChatDevice(device_id=row[0], access=row[1]) for row in rows)
        except (ValidationError, TypeError) as exc:
            msg = f"a stored device could not be decoded: {exc}"
            raise ConversationStoreError(msg) from exc

    @staticmethod
    def _unknown(conversation_id: str) -> UnknownConversationError:
        """The refusal §1 requires: an id the store does not know is not created.

        The narrow subclass (ADR-0076 §2), so a sweep can tell an id another
        sweeper already finished from a database that is failing.
        """
        described = describe_untrusted(conversation_id)
        return UnknownConversationError(f"no such conversation: {described}")

    # --- the contract --------------------------------------------------------

    async def start(self, *, home: RecordHome, placement: Placement) -> Conversation:
        """Mint an id, insert the record in ``home`` if that id is absent, and return it.

        The presence check and the insert are one ``IMMEDIATE`` transaction, so a
        second writer cannot land the row between them; a collision re-mints, and
        an exhausted budget raises rather than returning someone else's
        conversation (ADR-0074 §1). The home and the score are checked first, before
        the id factory is drawn on or the store is reached (ADR-0386 §6:2, ADR-0393
        §2:3).

        Raises:
            ValueError: If ``home`` or ``placement`` is one no write may carry.
            ConversationStoreError: If the retry budget is exhausted, the id
                factory produced something unusable, or the store cannot be
                written.
        """
        checked = _checked_home(home)
        score = checked_score(placement)
        for _ in range(_START_RETRY_BUDGET):
            minted = self._new_id()
            async with self._lock:
                conversation = await _run_to_completion(self._insert_sync, minted, checked, score)
            if conversation is not None:
                return conversation
        msg = (
            f"could not mint an unused conversation id in {_START_RETRY_BUDGET} attempts; "
            f"the injected id factory is repeating"
        )
        raise ConversationStoreError(msg)

    def _insert_sync(
        self, minted: str, home: RecordHome, placement: Placement
    ) -> Conversation | None:
        """Insert a conversation in ``home`` under ``minted``, or ``None`` if that id is taken.

        The clock is read **inside** the transaction, after the write exclusion is
        held. A reading taken before it could go stale while this call queues
        behind another writer — or behind a cross-process ``BEGIN IMMEDIATE`` —
        and a conversation would then be created carrying an activity stamp
        already in the past, which the retention reclaim judges against
        (ADR-0074 §2, §7).
        """
        with self._transaction("start a conversation") as conn:
            now = self._now()
            # Validated before it reaches the database, so a misbehaving factory
            # is this seam's error rather than a raw one from a bind parameter.
            try:
                conversation = Conversation(
                    id=minted, started_at=now, last_active_at=now, home=home, placement=placement
                )
            except (ValidationError, TypeError) as exc:
                msg = f"the id factory minted an unusable id: {describe_untrusted(minted)}"
                raise ConversationStoreError(msg) from exc
            if self._row_of(conn, conversation.id) is not None:
                return None
            conn.execute(
                # **Neither vestigial column is named** (ADR-0247 §5). The budget is
                # removed, so `start` no longer creates a draw and the two columns take
                # the `DEFAULT 0` their declaration carries — "read by nothing and
                # written by nothing", which is what makes them costless to keep.
                "INSERT INTO conversations(id, started_at, last_active_at, last_turn_at, "
                "deleted_at, home_kind, home_id, placement) "
                "VALUES (?, ?, ?, NULL, NULL, ?, ?, ?)",
                (
                    conversation.id,
                    _to_micros(conversation.started_at),
                    _to_micros(conversation.last_active_at),
                    conversation.home.kind.value,
                    conversation.home.id,
                    conversation.placement.model_dump_json(),
                ),
            )
            # ADR-0293 §2:1, §3:1: empty, on "my devices" as they stand, and the
            # change recorded in the same transaction.
            devices = self._devices_of(conn, None)
            conn.executemany(
                "INSERT INTO conversation_devices(conversation_id, device_id, access) "
                "VALUES (?, ?, ?)",
                [(conversation.id, one.device_id, one.access.value) for one in devices],
            )
            # Position 0: the conversation holds no message as of its start, which is
            # the snapshot a device it starts on is given (ADR-0298 §7:7).
            self._record_change(
                conn, "conversation_started", conversation.id, position=0, devices=devices
            )
            return conversation

    async def get(self, conversation_id: str) -> Conversation | None:
        """Return the conversation, or ``None`` if it is absent or stamped.

        Raises:
            ConversationStoreError: If the store cannot be read, or the stored row
                is corrupt.
        """
        return await self._counted_read(
            "get",
            lambda store: store._get_read(conversation_id),
            lambda found: _of_conversations([found]),
        )

    async def _get_read(self, conversation_id: str) -> Conversation | None:
        """What :meth:`get` reads, as this store is bound and built."""
        async with self._lock:
            rows = await _run_to_completion(self._get_sync, conversation_id)
        self._counted("get", (stored_home(row[5], row[6]) for row in rows))
        return self._decode_conversation(rows[0]) if rows else None

    def _get_sync(self, conversation_id: str) -> list[Any]:
        held, params = self._conversation_seen("c.")
        return self._fetch(
            self._conn,
            "read a conversation",
            "SELECT c.id, c.started_at, c.last_active_at, c.last_turn_at, c.deleted_at, "  # noqa: S608 — module text; values bound
            "c.home_kind, c.home_id, c.placement "
            f"FROM conversations c WHERE c.id = ? AND c.deleted_at IS NULL AND {held}",
            (conversation_id, *params),
        )

    async def mark_active(
        self, conversation_id: str, *, placement: Placement | None = None
    ) -> Conversation:
        """Record that a turn has begun, leaving ``last_turn_at`` alone.

        ``placement``, where given, is the score the writer's own rule gives the
        conversation it changes, met into it (ADR-0393 §4:5); it is checked first.

        The clock is read **inside** the exclusion, not before it. A reading taken
        first could go stale while this call queues behind another writer — or
        behind a cross-process ``BEGIN IMMEDIATE`` — and stamp the conversation
        active at an instant that has already passed, which is the reading a
        reclaim then judges against (ADR-0074 §9.4). Matching ``SqliteMemoryStore``,
        whose reads take the same care for the same reason.

        Raises:
            UnknownConversationError: If the id names nothing or names a stamped
                conversation.
            ConversationStoreError: If the store cannot be written.
        """
        score = None if placement is None else checked_score(placement)
        async with self._lock:
            row = await _run_to_completion(self._mark_active_sync, conversation_id, score)
        return self._decode_conversation(row)

    def _mark_active_sync(self, conversation_id: str, score: Placement | None) -> Sequence[Any]:
        with self._transaction("mark a conversation active") as conn:
            now = self._now()
            if self._standing(conn, conversation_id) is None:
                raise self._unknown(conversation_id)
            conn.execute(
                "UPDATE conversations SET last_active_at = ? WHERE id = ?",
                (_to_micros(now), conversation_id),
            )
            self._meet_score(conn, conversation_id, score)
            marked = self._row_of(conn, conversation_id)
            if marked is None:  # pragma: no cover — the row was just updated in this transaction
                raise self._unknown(conversation_id)
            return marked

    async def record_turn(
        self,
        conversation_id: str,
        *,
        episode_id: str,
        occurred_at: datetime,
        placement: Placement | None = None,
    ) -> Conversation | None:
        """Record that a conversational episode landed, under the exclusion (ADR-0283 §6:2).

        ``placement``, where given, is the score the writer's own rule gives the
        conversation it changes, met into it in the same step (ADR-0393 §4:5).

        The read of the conversation and the write are one ``IMMEDIATE``
        transaction, so a ``stamp_deleted`` or a ``drop_if_eligible`` lands wholly
        before or wholly after it — which is what lets the writer read a ``None``
        here as "the conversation was gone when the episode landed" (§7:2).

        The argument checks are **before the lock and before any I/O** (§6:3).

        Raises:
            ValueError: If ``episode_id`` is blank, or ``occurred_at`` is not an
                aware instant.
            ConversationStoreError: If the store cannot be written.
        """
        _, checked_at = _checked_turn(episode_id, occurred_at)
        score = None if placement is None else checked_score(placement)
        async with self._lock:
            row = await _run_to_completion(
                self._record_turn_sync, conversation_id, checked_at, score
            )
        return None if row is None else self._decode_conversation(row)

    def _meet_score(
        self, conn: sqlite3.Connection, conversation_id: str, score: Placement | None
    ) -> None:
        """Meet ``score``, where a changing write's rule gives one, into the conversation.

        ADR-0393 §4:5: a write that changes a record gives it the meet of the score it had
        and the score its own rule gives, every side kept.

        Raises:
            ConversationStoreError: If the stored score does not decode.
        """
        if score is None:
            return
        rows = self._fetch(
            conn,
            "read a conversation's score",
            "SELECT placement FROM conversations WHERE id = ?",
            (conversation_id,),
        )
        try:
            held = _placement_from(rows[0][0])
        except (IndexError, ValueError) as exc:
            msg = f"a stored conversation's score could not be decoded: {exc}"
            raise ConversationStoreError(msg) from exc
        conn.execute(
            "UPDATE conversations SET placement = ? WHERE id = ?",
            (Placement.narrowest_of((held, score)).model_dump_json(), conversation_id),
        )

    def _record_turn_sync(
        self, conversation_id: str, occurred_at: datetime, score: Placement | None
    ) -> Sequence[Any] | None:
        with self._transaction("record a conversational episode") as conn:
            if self._standing(conn, conversation_id) is None:
                # Absent, stamped, or not held: nothing is written and nothing is
                # raised. The writer reads this as the deletion verification failing
                # (§7:2).
                return None
            conn.execute(
                "UPDATE conversations SET last_turn_at = ? WHERE id = ?",
                (_to_micros(occurred_at), conversation_id),
            )
            self._meet_score(conn, conversation_id, score)
            recorded = self._row_of(conn, conversation_id)
            if recorded is None:  # pragma: no cover — the row was just updated here
                return None
            return recorded

    async def stamped_conversation_ids(
        self,
        *,
        limit: int | None = None,
        after_id: str | None = None,
    ) -> list[str]:
        """Return the next batch of stamped-but-not-dropped ids, ``id`` ascending.

        The cursor is a **lexical bound on the id space** — ``id > ?`` — and never
        a row lookup, because this walk's rows are dropped by the very sweep
        walking them: by the time the caller asks for the next batch, the id it
        carries may name nothing, and a cursor resolved by lookup would stall
        exactly when the sweep was working correctly (ADR-0076 §2). Grace is not a
        filter here; :meth:`drop_if_eligible` judges it under the exclusion.

        Raises:
            ValueError: If ``limit`` is outside ``[0, 2**63)``.
            ConversationStoreError: If the store cannot be read.
        """
        # Every argument is judged, and a read of nothing answered, before any I/O.
        batch = self._purge_batch if limit is None else limit
        _check_page_bound("limit", batch)
        if batch == 0:
            return await self._stamped_conversation_ids_read(limit=limit, after_id=after_id)
        return await self._counted_read(
            "stamped_conversation_ids",
            lambda store: store._stamped_conversation_ids_read(limit=limit, after_id=after_id),
            _of_conversations,
        )

    async def _stamped_conversation_ids_read(
        self,
        *,
        limit: int | None = None,
        after_id: str | None = None,
    ) -> list[str]:
        """What :meth:`stamped_conversation_ids` reads, as this store is bound and built."""
        batch = self._purge_batch if limit is None else limit
        _check_page_bound("limit", batch)
        if batch == 0:
            self._counted("stamped_conversation_ids", ())
            return []
        async with self._lock:
            rows = await _run_to_completion(self._stamped_ids_sync, batch, after_id)
        self._counted("stamped_conversation_ids", (stored_home(*row[1:3]) for row in rows))
        return [_stamped_id_of(row[0]) for row in rows]

    def _stamped_ids_sync(self, batch: int, after_id: str | None) -> list[Any]:
        held, params = self._conversation_seen()
        if after_id is None:
            return self._fetch(
                self._conn,
                "list stamped conversations",
                "SELECT id, home_kind, home_id FROM conversations "  # noqa: S608 — module text; values bound
                f"WHERE deleted_at IS NOT NULL AND {held} ORDER BY id ASC LIMIT ?",
                (*params, batch),
            )
        return self._fetch(
            self._conn,
            "list stamped conversations",
            "SELECT id, home_kind, home_id FROM conversations "  # noqa: S608 — module text; values bound
            f"WHERE deleted_at IS NOT NULL AND id > ? AND {held} ORDER BY id ASC LIMIT ?",
            (after_id, *params, batch),
        )

    async def recent(self, *, limit: int = 50, offset: int = 0) -> list[Conversation]:
        """List unstamped conversations, last activity first, ``id`` breaking ties.

        Raises:
            ValueError: If ``limit`` or ``offset`` is outside ``[0, 2**63)``.
            ConversationStoreError: If the store cannot be read.
        """
        # Every argument is judged, and a read of nothing answered, before any I/O.
        _check_page_bound("limit", limit)
        _check_page_bound("offset", offset)
        if limit == 0:
            return await self._recent_read(limit=limit, offset=offset)
        return await self._counted_read(
            "recent",
            lambda store: store._recent_read(limit=limit, offset=offset),
            _of_conversations,
        )

    async def _recent_read(self, *, limit: int = 50, offset: int = 0) -> list[Conversation]:
        """What :meth:`recent` reads, as this store is bound and built."""
        _check_page_bound("limit", limit)
        _check_page_bound("offset", offset)
        if limit == 0:
            self._counted("recent", ())
            return []
        async with self._lock:
            rows = await _run_to_completion(self._recent_sync, limit, offset)
        self._counted("recent", (stored_home(row[5], row[6]) for row in rows))
        return [self._decode_conversation(row) for row in rows]

    def _recent_sync(self, limit: int, offset: int) -> list[Any]:
        held, params = self._conversation_seen("c.")
        return self._fetch(
            self._conn,
            "list recent conversations",
            "SELECT c.id, c.started_at, c.last_active_at, c.last_turn_at, c.deleted_at, "  # noqa: S608 — module text; values bound
            "c.home_kind, c.home_id, c.placement "
            f"FROM conversations c WHERE c.deleted_at IS NULL AND {held} "
            "ORDER BY c.last_active_at DESC, c.id ASC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )

    async def stamp_deleted(self, conversation_id: str) -> bool:
        """Stamp the conversation deleted, returning whether this call did it.

        The clock is read inside the exclusion: a reading taken before it would
        date the tombstone earlier than the stamp actually landed, and the grace
        that outlives the deletion is measured from that instant (ADR-0074 §8).
        """
        async with self._lock:
            return await _run_to_completion(self._stamp_deleted_sync, conversation_id)

    def _stamp_deleted_sync(self, conversation_id: str) -> bool:
        with self._transaction("stamp a conversation deleted") as conn:
            now = self._now()
            row = self._standing(conn, conversation_id)
            if row is None or self._keeps_unheld(conn, conversation_id):
                # Bound and withholding, a conversation it does not hold is one never
                # started, and one keeping a message it does not hold is not deleted,
                # since that would delete a record it does not give back (ADR-0383 §7:5).
                return False
            conn.execute(
                "UPDATE conversations SET deleted_at = ? WHERE id = ?",
                (_to_micros(now), conversation_id),
            )
            # ADR-0293 §2:3: the transcript goes with the conversation, and its
            # devices learn of it from the one change left in the stream, which
            # keeps every device that read it and the conversation's home (ADR-0296
            # §4:5, §4:8; ADR-0389 §3:1).
            self._record_deletion(conn, row)
            return True

    async def drop_if_eligible(self, conversation_id: str) -> bool:
        """Remove the record and what is kept under it if still eligible, under the exclusion.

        The eligibility re-check happens *inside* the transaction that drops, which
        is what stops a reclaim destroying a conversation the user has just come
        back to (ADR-0074 §9.4) — and so is the clock reading it is judged
        against, because a reading taken before the exclusion could have gone
        stale while this call queued behind the very continuation that should
        defeat it.
        """
        async with self._lock:
            return await _run_to_completion(self._drop_if_eligible_sync, conversation_id)

    def _drop_if_eligible_sync(self, conversation_id: str) -> bool:
        with self._transaction("drop a conversation") as conn:
            now = self._now()
            row = self._row_of(conn, conversation_id)
            if row is None:
                return False  # nothing to drop; the sweep is idempotent by re-running
            if not self._holds_conversation(
                conn, conversation_id, row[5], row[6]
            ) or self._keeps_unheld(conn, conversation_id):
                # Bound and withholding: one it does not hold, or one keeping what it
                # does not hold, is not dropped (ADR-0383 §7:5).
                return False
            # Decoded through the same guard every read uses, rather than by
            # reaching into the row: a corrupt stamp is a store fault and owes
            # `ConversationStoreError` like any other, and converting a raw epoch
            # here would let an `OverflowError` escape a method the contract
            # documents as returning a bool.
            conversation = self._decode_conversation(row)
            # `now - stamp >= duration` rather than `stamp + duration <= now`:
            # the two are equivalent, but only the first cannot overflow.
            # `checked_clock` admits a reading a day short of `datetime.max`
            # (ADR-0026 §3), and adding a horizon to one raises `OverflowError`
            # out of that same comparison.
            stamped = conversation.deleted_at is not None
            if conversation.deleted_at is not None:
                eligible = now - conversation.deleted_at >= self._grace
            else:
                # ADR-0293 §5:4: reclaim never drops a conversation holding a message.
                eligible = (
                    self._retention is not None
                    and now - conversation.last_active_at >= self._retention
                    and not self._fetch(
                        conn,
                        "read a conversation's transcript",
                        "SELECT 1 FROM messages WHERE conversation_id = ? AND deleted = 0 LIMIT 1",
                        (conversation_id,),
                    )
                )
            if not eligible:
                return False
            # The rows kept under the conversation go **explicitly**, with ``ON
            # DELETE CASCADE`` behind them as a backstop rather than as the mechanism
            # (#452). ``PRAGMA foreign_keys`` is per connection and off by default, so
            # a cascade this module *relied* on would stop happening on any connection
            # that had not enabled it — and the failure mode is the silent one: every
            # drop would leave rows behind for a conversation minted later under the
            # same id to inherit. Deleting them here makes the drop correct whatever
            # the pragma says; the cascade then only ever fires for a writer that is
            # not this module.
            if stamped:
                # The stamp cleared the chat and recorded the deletion; what is left
                # is the change that tells devices so, which stays.
                conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
                conn.execute(
                    "DELETE FROM conversation_devices WHERE conversation_id = ?",
                    (conversation_id,),
                )
                conn.execute("DELETE FROM taken_in WHERE conversation_id = ?", (conversation_id,))
            else:
                # A reclaim is a deletion as far as the conversation's devices go, and
                # its deletion keeps the home the row is about to take with it (ADR-0389
                # §3:1), recorded in this same step.
                self._record_deletion(conn, row)
            conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            return True

    async def export(self) -> ConversationExport:
        """Return the store's own snapshot: its unstamped conversations (ADR-0283 §4:3).

        No liveness filtering — this store cannot ask the ``MemoryStore`` whether a
        conversation's channel still holds an episode (ADR-0074 §9). The clock and
        the rows are read in one deferred transaction.

        Raises:
            ConversationStoreError: If the store cannot be read, or a stored row is
                corrupt.
        """
        return await self._counted_read("export", lambda store: store._export_read(), _of_export)

    async def _export_read(self) -> ConversationExport:
        """What :meth:`export` reads, as this store is bound and built."""
        async with self._lock:
            exported_at, conversation_rows, message_rows = await _run_to_completion(
                self._export_sync
            )
        homes = {row[0]: stored_home(row[5], row[6]) for row in conversation_rows}
        self._counted(
            "export",
            [
                *homes.values(),
                *(self._deciding(homes.get(row[0]), row[12:14]) for row in message_rows),
            ],
        )
        conversations = tuple(self._decode_conversation(row) for row in conversation_rows)
        order = {one.id: index for index, one in enumerate(conversations)}
        messages = sorted(
            (_exported_from(row) for row in message_rows),
            key=lambda one: (order.get(one.conversation_id, len(order)), one.position),
        )
        try:
            return ConversationExport(
                exported_at=exported_at, conversations=conversations, messages=tuple(messages)
            )
        except ValidationError as exc:
            msg = f"the stored conversations do not make a consistent export: {exc}"
            raise ConversationStoreError(msg) from exc

    def _export_sync(self) -> tuple[datetime, list[Any], list[Any]]:
        held, held_params = self._conversation_seen("c.")
        own, own_params = self._message_seen("m.")
        with self._transaction("export conversations", immediate=False) as conn:
            exported_at = self._now()
            conversations = self._fetch(
                conn,
                "export conversations",
                "SELECT c.id, c.started_at, c.last_active_at, c.last_turn_at, c.deleted_at, "  # noqa: S608 — module text; values bound
                "c.home_kind, c.home_id, c.placement "
                f"FROM conversations c WHERE c.deleted_at IS NULL AND {held} "
                "ORDER BY c.last_active_at DESC, c.id ASC",
                held_params,
            )
            messages = self._fetch(
                conn,
                "export transcripts",
                "SELECT m.conversation_id, m.position, m.author, m.written_at, m.text, "  # noqa: S608 — module text; values bound
                "m.replies_to, m.options, m.cut_off, m.device_id, m.message_id, m.deleted, "
                "m.came_through, m.home_kind, m.home_id, m.placement, m.say, m.level, m.effect_id "
                "FROM messages m JOIN conversations c ON c.id = m.conversation_id "
                f"WHERE c.deleted_at IS NULL AND m.deleted = 0 AND {held} AND {own} "
                "ORDER BY m.conversation_id ASC, m.position ASC",
                [*held_params, *own_params],
            )
            return exported_at, conversations, messages

    # --- the chat space (ADR-0293) --------------------------------------------

    async def append_message(self, conversation_id: str, message: NewMessage) -> MessageReceipt:
        """Write one message into the transcript, in one ``IMMEDIATE`` transaction.

        The repeat check, the device check, the reply check, the home check, the
        insert and the change are one step, so two sends of one message cannot both
        record it, a device removed concurrently either wrote before the removal or
        not at all, and a reply is compared with the home the store holds for what
        it replies to as it writes (ADR-0383 §4:7).
        The message's home, score, say and level are checked first, before the lock and
        any I/O (ADR-0386 §6:2, ADR-0393 §2:3, ADR-0395 §2:5), and written with it.

        Raises:
            ValueError: If the message's home, score, say or level is one no write may
                carry.
            UnknownConversationError: If the id names nothing or names a stamped
                conversation.
            ConversationStoreError: If the store cannot be written.
        """
        _checked_home(message.home)
        checked_score(message.placement)
        stored_said(message)
        async with self._lock:
            return await _run_to_completion(self._append_message_sync, conversation_id, message)

    def _append_message_sync(self, conversation_id: str, message: NewMessage) -> MessageReceipt:
        with self._transaction("write a message") as conn:
            # Bound and withholding, a conversation it does not hold is one never
            # started, for an append as for every member naming it (ADR-0383 §8:2, §7:2):
            # whether it stands is no write's own check (§7:11).
            if self._standing(conn, conversation_id) is None:
                raise self._unknown(conversation_id)
            if message.author is MessageAuthor.USER:
                sent = self._fetch(
                    conn,
                    "read a sent message",
                    "SELECT position FROM messages WHERE conversation_id = ? "
                    "AND device_id = ? AND message_id = ?",
                    (conversation_id, message.device_id, message.message_id),
                )
                if sent:
                    return MessageReceipt(
                        conversation_id=conversation_id,
                        outcome=SendOutcome.REPEATED,
                        position=_check_stored_position(sent[0][0]),
                    )
                ends = {
                    one.device_id
                    for one in self._devices_of(conn, conversation_id)
                    if one.access.writes
                }
                if message.device_id not in ends:
                    return MessageReceipt(
                        conversation_id=conversation_id, outcome=SendOutcome.NOT_AN_END
                    )
            elif message.effect_id is not None:
                claimed = self._claimed(conn, conversation_id, message.effect_id)
                if claimed is not None:
                    return MessageReceipt(
                        conversation_id=conversation_id,
                        outcome=SendOutcome.REPEATED,
                        position=claimed,
                    )
            last = self._fetch(
                conn,
                "read a transcript's last position",
                "SELECT COALESCE(MAX(position), 0) FROM messages WHERE conversation_id = ?",
                (conversation_id,),
            )[0][0]
            if type(last) is not int or last < 0:
                msg = f"a stored transcript position is corrupt: {describe_untrusted(last)}"
                raise ConversationStoreError(msg)
            position = last + 1
            if refused := self._names_refusal(conn, conversation_id, message, position):
                return MessageReceipt(conversation_id=conversation_id, outcome=refused)
            try:
                recorded = TranscriptMessage(
                    conversation_id=conversation_id,
                    position=position,
                    written_at=self._now(),
                    **message.model_dump(exclude={"effect_id", "placement"}),
                    placement=self._reply_score(conn, conversation_id, message),
                )
            except ValidationError as exc:
                msg = f"the message could not be placed at position {position}: {exc}"
                raise ConversationStoreError(msg) from exc
            conn.execute(
                "INSERT INTO messages(conversation_id, position, author, written_at, text, "
                "replies_to, options, cut_off, device_id, message_id, deleted, came_through, "
                "effect_id, home_kind, home_id, placement, say, level) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)",
                (
                    conversation_id,
                    position,
                    recorded.author.value,
                    _to_micros(recorded.written_at),
                    recorded.text,
                    recorded.replies_to,
                    json.dumps(list(recorded.options)),
                    int(recorded.cut_off),
                    recorded.device_id,
                    recorded.message_id,
                    recorded.came_through,
                    message.effect_id,
                    recorded.home.kind.value,
                    recorded.home.id,
                    recorded.placement.model_dump_json(),
                    _SAY.dump_json(recorded.say).decode(),
                    _LEVEL.dump_json(recorded.level).decode(),
                ),
            )
            self._record_change(conn, "message_added", conversation_id, position=position)
            return MessageReceipt(
                conversation_id=conversation_id, outcome=SendOutcome.RECORDED, position=position
            )

    def _names_refusal(
        self,
        conn: sqlite3.Connection,
        conversation_id: str,
        message: NewMessage,
        position: int,
    ) -> SendOutcome | None:
        """Refuse a message naming what it may not, or ``None`` (§4:5, ADR-0383 §4:7).

        ``NO_SUCH_REPLY`` where it replies to a position the conversation never held,
        ``position`` being the one it would take; then ``ANOTHER_HOME`` where the
        message it replies to, standing or deleted, whose marker's row keeps its home,
        is of another home, compared as its two stored columns. Bound and withholding,
        a reply to a message this store does not hold is refused as one to a position
        never held, ``NO_SUCH_REPLY``, the refusal had it never existed (ADR-0383 §4:8).

        Raises:
            ConversationStoreError: If the store cannot be read.
        """
        if message.replies_to is not None:
            if message.replies_to >= position:
                return SendOutcome.NO_SUCH_REPLY
            home = (message.home.kind.value, message.home.id)
            target = self._fetch(
                conn,
                "read the home of the message replied to",
                "SELECT home_kind, home_id, placement FROM messages WHERE conversation_id = ? "
                "AND position = ?",
                (conversation_id, message.replies_to),
            )
            if target and not self._holds_message(*target[0]):
                return SendOutcome.NO_SUCH_REPLY
            if target and tuple(target[0][:2]) != home:
                return SendOutcome.ANOTHER_HOME
        return None

    def _reply_score(
        self, conn: sqlite3.Connection, conversation_id: str, message: NewMessage
    ) -> Placement:
        """The score a message is recorded with: its own, met with the one it replies to.

        ADR-0390 §5:5: a reply names the message it replies to, and the write that adds a
        name gives the naming record the meet of its score and the named one's. A deleted
        message is no longer held, so its marker bounds nothing; a message that replies to
        nothing carries the score it was handed.

        Raises:
            ConversationStoreError: If the message replied to cannot be read, or its
                stored score does not decode.
        """
        if message.replies_to is None:
            return message.placement
        rows = self._fetch(
            conn,
            "read the score of the message replied to",
            "SELECT placement FROM messages WHERE conversation_id = ? AND position = ? "
            "AND deleted = 0",
            (conversation_id, message.replies_to),
        )
        if not rows:
            return message.placement
        try:
            replied = _placement_from(rows[0][0])
        except ValueError as exc:
            msg = f"a stored message's score could not be decoded: {exc}"
            raise ConversationStoreError(msg) from exc
        return Placement.narrowest_of((message.placement, replied))

    async def delete_message(self, conversation_id: str, position: int) -> bool:
        """Delete one message, leaving its marker, in one ``IMMEDIATE`` transaction.

        Raises:
            ValueError: If ``position`` is not an ``int`` in ``[1, 2**63)``.
            UnknownConversationError: If the id names nothing or names a stamped
                conversation.
            ConversationStoreError: If the store cannot be written.
        """
        _check_position("position", position)
        async with self._lock:
            return await _run_to_completion(self._delete_message_sync, conversation_id, position)

    def _delete_message_sync(self, conversation_id: str, position: int) -> bool:
        held, params = self._message_seen()
        with self._transaction("delete a message") as conn:
            if self._standing(conn, conversation_id) is None:
                raise self._unknown(conversation_id)
            # The marker keeps the position, the device's message id (§4:3, §5:12)
            # and the effect record an assistant's message was claimed under (ADR-0350
            # §12:9), and its row its home and its score (ADR-0383 §4:6, ADR-0393 §4:2);
            # the text and every other property are cleared in place. Bound and
            # withholding, a message it does not hold is one never held (§7:5).
            deleted = conn.execute(
                "UPDATE messages SET deleted = 1, author = NULL, written_at = NULL, "  # noqa: S608 — module text; values bound
                "text = NULL, replies_to = NULL, options = NULL, cut_off = 0, "
                "came_through = NULL "
                f"WHERE conversation_id = ? AND position = ? AND deleted = 0 AND {held}",
                (conversation_id, position, *params),
            ).rowcount
            if not deleted:
                return False
            conn.execute(
                "DELETE FROM chat_changes WHERE kind = 'message_added' "
                "AND conversation_id = ? AND position = ?",
                (conversation_id, position),
            )
            self._record_change(conn, "message_deleted", conversation_id, position=position)
            return True

    @classmethod
    def _claimed(cls, conn: sqlite3.Connection, conversation_id: str, effect_id: str) -> int | None:
        """The position of the message written under ``effect_id``, deleted or not.

        **The row must be one this module wrote under a claim**, an assistant's message
        or its marker, before its position is taken as the answer: a claim confirms
        delivery (ADR-0350 §8:11), so a claim on any other row — a user's message, or
        its marker, which keeps the device and its message id (ADR-0293 §5:12) — is
        corruption and never a message sent.

        Raises:
            ConversationStoreError: If the store cannot be read, or the stored row is
                not an assistant's message or its marker, or its position is corrupt.
        """
        rows = cls._fetch(
            conn,
            "read a claimed message",
            "SELECT position, author, deleted, device_id, message_id FROM messages "
            "WHERE conversation_id = ? AND effect_id = ?",
            (conversation_id, effect_id),
        )
        if not rows:
            return None
        position, author, deleted, device_id, message_id = rows[0]
        written_by = None if _bool_of(deleted) else MessageAuthor.ASSISTANT.value
        if author != written_by or device_id is not None or message_id is not None:
            msg = (
                "a stored claim names a row that is not an assistant's message: "
                f"{describe_untrusted(author)}"
            )
            raise ConversationStoreError(msg)
        return _check_stored_position(position)

    async def effect_position(self, conversation_id: str, effect_id: str, /) -> int | None:
        """Read where the message claimed under ``effect_id`` stands, in one reading.

        Raises:
            ValueError: If ``effect_id`` is not a non-blank ``str``.
            UnknownConversationError: If the id names nothing or names a stamped
                conversation.
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """

        def held(position: int | None) -> _Held:
            claimed = () if position is None else (position,)
            return _of_conversations([conversation_id]) | _of_positions(conversation_id, claimed)

        # Every argument is judged, and a read of nothing answered, before any I/O.
        _checked_effect_id(effect_id)
        return await self._counted_read(
            "effect_position",
            lambda store: store._effect_position_read(conversation_id, effect_id),
            held,
        )

    async def _effect_position_read(self, conversation_id: str, effect_id: str, /) -> int | None:
        """What :meth:`effect_position` reads, as this store is bound and built."""
        effect = _checked_effect_id(effect_id)
        async with self._lock:
            found = await _run_to_completion(self._effect_position_sync, conversation_id, effect)
        if found is None:
            self._counted("effect_position", ())
            return None
        conversation, position, message = found
        self._counted(
            "effect_position",
            [conversation, *(() if message is None else [self._deciding(conversation, message)])],
        )
        return position

    def _effect_position_sync(
        self, conversation_id: str, effect_id: str
    ) -> tuple[RecordHome | None, int | None, Sequence[Any] | None] | None:
        """The conversation's home, the claimed position and its message's home columns.

        Bound and withholding, a claimed message it does not hold is one never written.

        Raises:
            UnknownConversationError: If the conversation is absent, stamped, or not
                held.
        """
        with self._transaction("read a claimed message", immediate=False) as conn:
            row = self._standing(conn, conversation_id)
            if row is None:
                raise self._unknown(conversation_id)
            conversation = stored_home(row[5], row[6])
            # Whether the claimed message is held is read from its home columns before
            # anything of it is validated: a message it does not hold is one never
            # written, whatever its row holds (ADR-0383 §8:2).
            claimed = self._fetch(
                conn,
                "read the home of a claimed message",
                "SELECT home_kind, home_id, placement FROM messages WHERE conversation_id = ? "
                "AND effect_id = ?",
                (conversation_id, effect_id),
            )
            if not claimed or not self._holds_message(*claimed[0]):
                return conversation, None, None
            return conversation, self._claimed(conn, conversation_id, effect_id), claimed[0][:2]

    async def transcript(
        self,
        conversation_id: str,
        *,
        before: int | None = None,
        limit: int = _DEFAULT_TRANSCRIPT_PAGE,
    ) -> TranscriptPage | None:
        """Read the last ``limit`` entries before ``before``, in one deferred transaction.

        Raises:
            ValueError: If ``before`` or ``limit`` is out of range.
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        # Every argument is judged, and a read of nothing answered, before any I/O.
        if before is not None:
            _check_position("before", before)
        _check_page_bound("limit", limit)
        return await self._counted_read(
            "transcript",
            lambda store: store._transcript_read(conversation_id, before=before, limit=limit),
            _of_page,
        )

    async def _transcript_read(
        self,
        conversation_id: str,
        *,
        before: int | None = None,
        limit: int = _DEFAULT_TRANSCRIPT_PAGE,
    ) -> TranscriptPage | None:
        """What :meth:`transcript` reads, as this store is bound and built."""
        if before is not None:
            _check_position("before", before)
        _check_page_bound("limit", limit)
        async with self._lock:
            read = await _run_to_completion(self._transcript_sync, conversation_id, before, limit)
        if read is None:
            self._counted("transcript", ())
            return None
        conversation, rows, as_of = read
        self._counted(
            "transcript",
            [conversation, *(self._deciding(conversation, row[12:14]) for row in rows)],
        )
        try:
            return TranscriptPage(
                conversation_id=conversation_id,
                entries=tuple(_message_from(row) for row in reversed(rows)),
                as_of=as_of,
            )
        except ValidationError as exc:
            msg = f"a stored transcript page is inconsistent: {exc}"
            raise ConversationStoreError(msg) from exc

    def _transcript_sync(
        self, conversation_id: str, before: int | None, limit: int
    ) -> tuple[RecordHome | None, list[Any], int] | None:
        held, params = self._message_seen()
        with self._transaction("read a transcript", immediate=False) as conn:
            row = self._standing(conn, conversation_id)
            if row is None:
                return None
            columns = (
                "SELECT conversation_id, position, author, written_at, text, replies_to, "
                "options, cut_off, device_id, message_id, deleted, came_through, home_kind, "
                "home_id, placement, say, level FROM messages "
            )
            # Bound and withholding, a message or marker it does not hold is not on the
            # page, and the page is the last `limit` of those it holds (ADR-0383 §7:2).
            if before is None:
                rows = self._fetch(
                    conn,
                    "read a transcript",
                    columns
                    + f"WHERE conversation_id = ? AND {held} ORDER BY position DESC LIMIT ?",
                    (conversation_id, *params, limit),
                )
            else:
                rows = self._fetch(
                    conn,
                    "read a transcript",
                    columns + f"WHERE conversation_id = ? AND position < ? AND {held} "
                    "ORDER BY position DESC LIMIT ?",
                    (conversation_id, before, *params, limit),
                )
            # `as_of` is the change stream's head, a store-wide figure that counts
            # writes: alike bound or not, gaps included (ADR-0383 §8:5).
            return stored_home(row[5], row[6]), rows, self._head(conn)

    async def changes(
        self,
        *,
        after: int,
        conversation_ids: Sequence[str] | None = None,
        limit: int = _DEFAULT_CHANGES_PAGE,
    ) -> ChatChanges:
        """Read every change after ``after``, in one deferred transaction (§5:10, §5:11).

        Raises:
            ValueError: If ``after`` or ``limit`` is out of range, or
                ``conversation_ids`` is malformed.
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        _check_page_bound("after", after)
        _check_page_bound("limit", limit)
        # Observed here, before the first await, as the caller's list (ADR-0065).
        named = _checked_conversation_ids(conversation_ids)
        # Every argument is judged, and a read of nothing answered, before any I/O.
        if limit == 0:
            return await self._changes_read(after=after, conversation_ids=named, limit=limit)
        return await self._counted_read(
            "changes",
            lambda store: store._changes_read(after=after, conversation_ids=named, limit=limit),
            _of_changes,
        )

    async def _changes_read(
        self,
        *,
        after: int,
        conversation_ids: Sequence[str] | None = None,
        limit: int = _DEFAULT_CHANGES_PAGE,
    ) -> ChatChanges:
        """What :meth:`changes` reads, as this store is bound and built."""
        _check_page_bound("after", after)
        _check_page_bound("limit", limit)
        named = _checked_conversation_ids(conversation_ids)
        if limit == 0:
            self._counted("changes", ())
            return ChatChanges(next_after=after)
        async with self._lock:
            rows, head = await _run_to_completion(self._changes_sync, after, named, limit)
        self._counted("changes", (self._change_home(row) for row in rows))
        page = tuple(_change_from(self._without_devices(row)) for row in rows)
        try:
            return ChatChanges(
                changes=page, next_after=page[-1].seq if len(page) == limit else head
            )
        except ValidationError as exc:
            msg = f"the stored change stream is inconsistent: {exc}"
            raise ConversationStoreError(msg) from exc

    def _changes_sync(
        self, after: int, named: tuple[str, ...] | None, limit: int
    ) -> tuple[list[Any], int]:
        restriction = None if named is None else json.dumps(list(named))
        held, params = self._changes_held()
        # One statement for both forms: a ``NULL`` restriction reads every change. The
        # message an addition or a deletion names is joined, and the conversation a
        # change names, so a bound store's condition is on the page's own rows.
        with self._transaction("read the change stream", immediate=False) as conn:
            rows = self._fetch(
                conn,
                "read the change stream",
                "SELECT c.seq, c.kind, c.conversation_id, c.position, c.devices, "  # noqa: S608 — module text; values bound
                "m.conversation_id, m.position, m.author, m.written_at, m.text, m.replies_to, "
                "m.options, m.cut_off, m.device_id, m.message_id, m.deleted, m.came_through, "
                "m.home_kind, m.home_id, m.placement, m.say, m.level, v.home_kind, v.home_id, "
                "c.home_kind, "
                "c.home_id "
                "FROM chat_changes c LEFT JOIN messages m "
                "ON c.kind IN ('message_added', 'message_deleted') "
                "AND m.conversation_id = c.conversation_id AND m.position = c.position "
                "LEFT JOIN conversations v ON v.id = c.conversation_id "
                "WHERE c.seq > ? AND (? IS NULL OR c.conversation_id IS NULL OR "
                f"c.conversation_id IN (SELECT value FROM json_each(?))) AND {held} "
                "ORDER BY c.seq ASC LIMIT ?",
                (after, restriction, restriction or "[]", *params, limit),
            )
            # `next_after`, where the page is not full, is the stream's head: a
            # store-wide figure that counts writes, alike bound or not (ADR-0383 §8:5).
            return rows, self._head(conn)

    def _changes_held(self) -> tuple[str, list[object]]:
        """The sight's condition over a change, ``1`` where nothing is held back.

        Over a statement whose change is ``c``, the conversation it names ``v`` and, for
        a message's addition or deletion, the message or marker it names ``m``. Bound and
        withholding, a conversation's deletion is held where the sight sees the home the
        deletion carries, whether or not the conversation's row stands, and never by the
        row's (ADR-0389 §3:2, §3:4); a conversation's start where the store holds the
        conversation; a message's addition or deletion where it holds the conversation
        and the message or marker. A change of a set of devices is held only where the
        store holds device rows (:meth:`_holds_device_rows`): a change to "my devices",
        and one to a conversation's devices where it holds the conversation (ADR-0389
        §2:2); bound to any other sight, none is (ADR-0383 §3:3).
        """
        if self._withholding() is None:
            return "1", []
        # A conversation's deletion is seen by its home alone (ADR-0393 §6:3).
        deletion, deletion_params = self._seen("c.")
        conversation, conversation_params = self._conversation_seen("v.")
        message, message_params = self._message_seen("m.")
        if self._holds_device_rows():
            devices = f"(c.conversation_id IS NULL OR {conversation})"
            devices_params = conversation_params
        else:
            devices, devices_params = "0", []
        return (
            f"((c.kind = 'conversation_deleted' AND {deletion}) "
            f"OR (c.kind = 'devices_changed' AND {devices}) "
            "OR (c.kind NOT IN ('conversation_deleted', 'devices_changed') "
            f"AND {conversation} "
            f"AND (c.kind NOT IN ('message_added', 'message_deleted') OR {message})))",
            [*deletion_params, *devices_params, *conversation_params, *message_params],
        )

    def _change_home(self, row: Sequence[Any]) -> RecordHome | None:
        """The home a change of the stream is withheld by, for §11:1's count.

        A change of a set of devices has none (§3:3); a conversation's start has its
        conversation's; a conversation's deletion the one it carries, read from the
        deletion's own row and never from the conversation's (ADR-0389 §3:2); a
        message's addition or deletion has what :meth:`_deciding` gives the message it
        names.
        """
        kind = row[1]
        if kind == "devices_changed":
            return None
        if kind == "conversation_deleted":
            return stored_home(row[24], row[25])
        conversation = stored_home(row[22], row[23])
        if kind in {"message_added", "message_deleted"}:
            return self._deciding(conversation, row[17:19])
        return conversation

    def _without_devices(self, row: Sequence[Any]) -> Sequence[Any]:
        """A change's row as a bound store holding no device row reads it (ADR-0383 §3:3).

        Bound to a sight whose store holds no device row (:meth:`_holds_device_rows`), a
        conversation's start is read with no devices, put in place of its stored set
        **before** anything is decoded, so a set the store does not give back can neither
        be shown nor fail the read; unbound, counting, or bound to the owner's sight, the
        row is as stored (ADR-0389 §2:2).
        """
        if self._holds_device_rows() or row[1] != "conversation_started":
            return row
        return (*row[:4], "[]", *row[5:])

    async def my_devices(self) -> tuple[ChatDevice, ...]:
        """Return "my devices", ``device_id`` ascending (ADR-0293 §3:1).

        Raises:
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        if not self._holds_device_rows():
            return ()  # given back by no store bound to such a sight (ADR-0383 §3:3)
        async with self._lock:
            devices = await _run_to_completion(self._my_devices_sync)
        self._counted("my_devices", (None for _ in devices))
        return devices

    def _my_devices_sync(self) -> tuple[ChatDevice, ...]:
        with self._transaction("read my devices", immediate=False) as conn:
            return self._devices_of(conn, None)

    async def set_my_devices(self, devices: Sequence[ChatDevice]) -> bool:
        """Replace "my devices" in one ``IMMEDIATE`` transaction (ADR-0293 §3:1).

        Raises:
            ValueError: If ``devices`` is malformed.
            ConversationStoreError: If the store cannot be written.
        """
        wanted = checked_chat_devices(devices)
        async with self._lock:
            return await _run_to_completion(self._set_my_devices_sync, wanted)

    def _set_my_devices_sync(self, wanted: tuple[ChatDevice, ...]) -> bool:
        with self._transaction("set my devices") as conn:
            if self._devices_of(conn, None) == wanted:
                return False
            conn.execute("DELETE FROM chat_devices")
            conn.executemany(
                "INSERT INTO chat_devices(device_id, access) VALUES (?, ?)",
                [(one.device_id, one.access.value) for one in wanted],
            )
            self._record_change(conn, "devices_changed", None, devices=wanted)
            return True

    async def conversation_devices(self, conversation_id: str) -> tuple[ChatDevice, ...] | None:
        """Return a conversation's devices, or ``None`` if absent or stamped (§3:3).

        Raises:
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """

        def held(devices: tuple[ChatDevice, ...] | None) -> _Held:
            return frozenset() if devices is None else _of_conversations([conversation_id])

        return await self._counted_read(
            "conversation_devices",
            lambda store: store._conversation_devices_read(conversation_id),
            held,
        )

    async def _conversation_devices_read(
        self, conversation_id: str
    ) -> tuple[ChatDevice, ...] | None:
        """What :meth:`conversation_devices` reads, as this store is bound and built."""
        async with self._lock:
            found = await _run_to_completion(self._conversation_devices_sync, conversation_id)
        if found is None:
            self._counted("conversation_devices", ())
            return None
        conversation, devices = found
        self._counted("conversation_devices", [conversation, *(None for _ in devices)])
        return devices

    def _conversation_devices_sync(
        self, conversation_id: str
    ) -> tuple[RecordHome | None, tuple[ChatDevice, ...]] | None:
        with self._transaction("read a conversation's devices", immediate=False) as conn:
            row = self._standing(conn, conversation_id)
            if row is None:
                return None
            home = stored_home(row[5], row[6])
            if not self._holds_device_rows():
                return home, ()  # given back by no store bound to such a sight (§3:3)
            return home, self._devices_of(conn, conversation_id)

    async def set_conversation_devices(
        self, conversation_id: str, devices: Sequence[ChatDevice]
    ) -> bool:
        """Replace a conversation's devices in one ``IMMEDIATE`` transaction (§3:3).

        Raises:
            ValueError: If ``devices`` is malformed.
            UnknownConversationError: If the id names nothing or names a stamped
                conversation.
            ConversationStoreError: If the store cannot be written.
        """
        wanted = checked_chat_devices(devices)
        async with self._lock:
            return await _run_to_completion(
                self._set_conversation_devices_sync, conversation_id, wanted
            )

    def _set_conversation_devices_sync(
        self, conversation_id: str, wanted: tuple[ChatDevice, ...]
    ) -> bool:
        with self._transaction("set a conversation's devices") as conn:
            if self._standing(conn, conversation_id) is None:
                raise self._unknown(conversation_id)
            if self._devices_of(conn, conversation_id) == wanted:
                return False
            conn.execute(
                "DELETE FROM conversation_devices WHERE conversation_id = ?", (conversation_id,)
            )
            conn.executemany(
                "INSERT INTO conversation_devices(conversation_id, device_id, access) "
                "VALUES (?, ?, ?)",
                [(conversation_id, one.device_id, one.access.value) for one in wanted],
            )
            self._record_change(
                conn,
                "devices_changed",
                conversation_id,
                position=self._highest_position(conn, conversation_id),
                devices=wanted,
            )
            return True

    async def take_in(
        self, conversation_id: str, *, positions: Sequence[int], activation_id: str
    ) -> tuple[int, ...]:
        """Mark the named user's messages taken in, in one ``IMMEDIATE`` transaction.

        Raises:
            ValueError: If ``positions`` or ``activation_id`` is malformed.
            UnknownConversationError: If the id names nothing or names a stamped
                conversation.
            ConversationStoreError: If the store cannot be written.
        """
        named = _checked_positions(positions)
        activation = _checked_activation_id(activation_id)
        async with self._lock:
            return await _run_to_completion(self._take_in_sync, conversation_id, named, activation)

    def _take_in_sync(
        self, conversation_id: str, named: tuple[int, ...], activation: str
    ) -> tuple[int, ...]:
        held, params = self._message_seen("m.")
        with self._transaction("record messages taken in") as conn:
            if self._standing(conn, conversation_id) is None:
                raise self._unknown(conversation_id)
            if not named:
                return ()
            # Bound and withholding, a message it does not hold is a position holding
            # nothing, passed over (ADR-0383 §7:5).
            candidates = self._fetch(
                conn,
                "read the messages to take in",
                "SELECT m.position FROM messages m WHERE m.conversation_id = ? "  # noqa: S608 — module text; values bound
                "AND m.deleted = 0 AND m.author = ? "
                f"AND m.position IN (SELECT value FROM json_each(?)) AND {held} "
                "AND NOT EXISTS (SELECT 1 FROM taken_in t WHERE t.conversation_id = "
                "m.conversation_id AND t.position = m.position) ORDER BY m.position ASC",
                (
                    conversation_id,
                    MessageAuthor.USER.value,
                    json.dumps(sorted(set(named))),
                    *params,
                ),
            )
            marked = tuple(_check_stored_position(one[0]) for one in candidates)
            conn.executemany(
                "INSERT INTO taken_in(conversation_id, position, activation_id) VALUES (?, ?, ?)",
                [(conversation_id, one, activation) for one in marked],
            )
            return marked

    async def untaken_messages(
        self, conversation_id: str, *, limit: int = _DEFAULT_AWAITING_PAGE
    ) -> tuple[TranscriptMessage, ...]:
        """Return the user's standing messages not yet taken in (ADR-0293 §6:3, §6:9).

        Raises:
            ValueError: If ``limit`` is outside ``[0, 2**63)``.
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        # Every argument is judged, and a read of nothing answered, before any I/O.
        _check_page_bound("limit", limit)
        if limit == 0:
            return await self._untaken_messages_read(conversation_id, limit=limit)
        return await self._counted_read(
            "untaken_messages",
            lambda store: store._untaken_messages_read(conversation_id, limit=limit),
            _of_messages,
        )

    async def _untaken_messages_read(
        self, conversation_id: str, *, limit: int = _DEFAULT_AWAITING_PAGE
    ) -> tuple[TranscriptMessage, ...]:
        """What :meth:`untaken_messages` reads, as this store is bound and built."""
        _check_page_bound("limit", limit)
        if limit == 0:
            self._counted("untaken_messages", ())
            return ()
        async with self._lock:
            conversation, rows = await _run_to_completion(
                self._untaken_sync, conversation_id, limit
            )
        self._counted(
            "untaken_messages",
            [
                *(() if conversation is None else [conversation]),
                *(self._deciding(conversation, row[12:14]) for row in rows),
            ],
        )
        found: list[TranscriptMessage] = []
        for row in rows:
            message = _message_from(row)
            if not isinstance(message, TranscriptMessage):  # pragma: no cover — `deleted = 0`
                msg = "an untaken message read back as deleted"
                raise ConversationStoreError(msg)
            found.append(message)
        return tuple(found)

    def _untaken_sync(
        self, conversation_id: str, limit: int
    ) -> tuple[RecordHome | None, list[Any]]:
        held, params = self._message_seen("m.")
        with self._transaction("read untaken messages", immediate=False) as conn:
            row = self._standing(conn, conversation_id)
            if row is None:
                return None, []
            return stored_home(row[5], row[6]), self._fetch(
                conn,
                "read untaken messages",
                "SELECT m.conversation_id, m.position, m.author, m.written_at, m.text, "  # noqa: S608 — module text; values bound
                "m.replies_to, m.options, m.cut_off, m.device_id, m.message_id, m.deleted, "
                "m.came_through, m.home_kind, m.home_id, m.placement, m.say, m.level "
                f"FROM messages m WHERE m.conversation_id = ? AND m.deleted = 0 AND {held} "
                "AND m.author = ? AND NOT EXISTS (SELECT 1 FROM taken_in t WHERE "
                "t.conversation_id = m.conversation_id AND t.position = m.position) "
                "ORDER BY m.position ASC LIMIT ?",
                (conversation_id, *params, MessageAuthor.USER.value, limit),
            )

    async def conversations_awaiting(
        self, *, limit: int = _DEFAULT_AWAITING_PAGE, after_id: str | None = None
    ) -> list[str]:
        """Page over conversations holding an untaken user's message (ADR-0293 §6:9).

        Raises:
            ValueError: If ``limit`` is outside ``[0, 2**63)``.
            ConversationStoreError: If the store cannot be read.
        """
        # Every argument is judged, and a read of nothing answered, before any I/O.
        _check_page_bound("limit", limit)
        if limit == 0:
            return await self._conversations_awaiting_read(limit=limit, after_id=after_id)
        return await self._counted_read(
            "conversations_awaiting",
            lambda store: store._conversations_awaiting_read(limit=limit, after_id=after_id),
            _of_conversations,
        )

    async def _conversations_awaiting_read(
        self, *, limit: int = _DEFAULT_AWAITING_PAGE, after_id: str | None = None
    ) -> list[str]:
        """What :meth:`conversations_awaiting` reads, as this store is bound and built."""
        _check_page_bound("limit", limit)
        if limit == 0:
            self._counted("conversations_awaiting", ())
            return []
        async with self._lock:
            rows, waiting = await _run_to_completion(self._awaiting_sync, limit, after_id)
        if waiting is not None:
            self._counted(
                "conversations_awaiting",
                (
                    self._awaiting_home(stored_home(*row[1:3]), homes)
                    for row, homes in zip(rows, waiting, strict=True)
                ),
            )
        return [_stamped_id_of(row[0]) for row in rows]

    def _awaiting_sync(
        self, limit: int, after_id: str | None
    ) -> tuple[list[Any], list[list[Any]] | None]:
        """The page of conversations awaiting, and, counting, their untaken messages' homes.

        Both in one deferred transaction, so the count is of the very reading the page is
        (ADR-0383 §11:1): no write lands between the listing and its evidence.
        """
        held, held_params = self._conversation_seen("c.")
        own, own_params = self._message_seen("m.")
        counting = self._sight is not None and self._sight_mode is SightMode.COUNT
        with self._transaction("list conversations awaiting the reader", immediate=False) as conn:
            rows = self._fetch(
                conn,
                "list conversations awaiting the reader",
                "SELECT c.id, c.home_kind, c.home_id FROM conversations c "  # noqa: S608 — module text; values bound
                f"WHERE c.deleted_at IS NULL AND c.id > ? AND {held} "
                "AND EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = c.id "
                f"AND m.deleted = 0 AND m.author = ? AND {own} "
                "AND NOT EXISTS (SELECT 1 FROM taken_in t "
                "WHERE t.conversation_id = m.conversation_id AND t.position = m.position)) "
                "ORDER BY c.id ASC LIMIT ?",
                (
                    "" if after_id is None else after_id,
                    *held_params,
                    MessageAuthor.USER.value,
                    *own_params,
                    limit,
                ),
            )
            if not counting:
                return rows, None
            return rows, [
                self._fetch(
                    conn,
                    "read the homes of untaken messages",
                    "SELECT m.home_kind, m.home_id FROM messages m WHERE m.conversation_id = ? "
                    "AND m.deleted = 0 AND m.author = ? AND NOT EXISTS (SELECT 1 FROM taken_in t "
                    "WHERE t.conversation_id = m.conversation_id AND t.position = m.position) "
                    "ORDER BY m.position ASC",
                    (row[0], MessageAuthor.USER.value),
                )
                for row in rows
            ]

    def _awaiting_home(
        self, conversation: RecordHome | None, waiting: Sequence[Sequence[Any]]
    ) -> RecordHome | None:
        """The home a conversation listed as awaiting is withheld by, for §11:1's count.

        It is listed for its messages not taken in, so a sight withholds it where it does
        not see the conversation, or sees none of those messages: its own home in the
        first case, the first such message's in the second.
        """
        if self._sight is None or not self._sight.sees(conversation):
            return conversation
        homes = [stored_home(*one) for one in waiting]
        if not homes or any(self._sight.sees(home) for home in homes):
            return conversation
        return homes[0]

    async def taken_in(
        self, conversation_id: str, *, positions: Sequence[int]
    ) -> Mapping[int, str]:
        """Return which activation took in each named message, where one did (§6:6).

        Raises:
            ValueError: If ``positions`` is malformed.
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        # Observed here, before the first await, as the caller's list (ADR-0065).
        named = _checked_positions(positions)

        def held(taken: Mapping[int, str]) -> _Held:
            return _of_positions(conversation_id, taken)

        # Every argument is judged, and a read of nothing answered, before any I/O.
        if not named:
            return await self._taken_in_read(conversation_id, positions=named)
        return await self._counted_read(
            "taken_in", lambda store: store._taken_in_read(conversation_id, positions=named), held
        )

    async def _taken_in_read(
        self, conversation_id: str, *, positions: Sequence[int]
    ) -> Mapping[int, str]:
        """What :meth:`taken_in` reads, as this store is bound and built."""
        named = _checked_positions(positions)
        if not named:
            self._counted("taken_in", ())
            return {}
        async with self._lock:
            conversation, rows = await _run_to_completion(
                self._taken_in_sync, conversation_id, named
            )
        self._counted(
            "taken_in",
            [
                *(() if conversation is None else [conversation]),
                *(self._deciding(conversation, row[2:4]) for row in rows),
            ],
        )
        found: dict[int, str] = {}
        for row in rows:
            found[_check_stored_position(row[0])] = _checked_stored_activation(row[1])
        return found

    def _taken_in_sync(
        self, conversation_id: str, named: tuple[int, ...]
    ) -> tuple[RecordHome | None, list[Any]]:
        held, params = self._message_seen("m.")
        with self._transaction("read messages taken in", immediate=False) as conn:
            row = self._standing(conn, conversation_id)
            if row is None:
                return None, []
            # The bookkeeping is about a message, read with that message's row, so a
            # bound store gives back none about a message it does not hold (§7:2).
            return stored_home(row[5], row[6]), self._fetch(
                conn,
                "read messages taken in",
                "SELECT t.position, t.activation_id, m.home_kind, m.home_id FROM taken_in t "  # noqa: S608 — module text; values bound
                "LEFT JOIN messages m ON m.conversation_id = t.conversation_id "
                "AND m.position = t.position WHERE t.conversation_id = ? "
                f"AND t.position IN (SELECT value FROM json_each(?)) AND {held}",
                (conversation_id, json.dumps(sorted(set(named))), *params),
            )

    # --- the chat space: one device's view (ADR-0296 §3, §4) ------------------

    async def device_changes(
        self, device_id: str, *, after: int, limit: int = _DEFAULT_CHANGES_PAGE
    ) -> DeviceChanges:
        """Read the changes after ``after`` that ``device_id`` may see (ADR-0296 §4:5).

        Read in batches inside one deferred transaction, so the page is one
        consistent reading however many changes the device is passed over: each
        change is judged by :func:`_reaches` against the set of devices it was
        recorded under, and the page fills with changes the device may see. A change
        that adds the device as an end for reading (:func:`_adds_reader`) has its
        snapshot read in the same transaction (ADR-0298 §7:6, §7:7).

        Raises:
            ValueError: If ``device_id`` is malformed, or ``after`` or ``limit`` is
                out of range.
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        device = _checked_device_id(device_id)
        _check_page_bound("after", after)
        _check_page_bound("limit", limit)
        if limit == 0:
            self._counted("device_changes", ())
            return DeviceChanges(next_after=after)
        async with self._lock:
            rows, head = await _run_to_completion(self._device_changes_sync, device, after, limit)
        # Every change reaches a device only by a set of devices, a device row a bound
        # store gives back none of, so each is counted as having no home (§3:3).
        self._counted("device_changes", (None for _ in rows))
        page = tuple(_device_change_from(row, snapshot) for row, snapshot in rows)
        try:
            return DeviceChanges(
                changes=page, next_after=page[-1].seq if len(page) == limit else head
            )
        except ValidationError as exc:
            msg = f"the stored change stream is inconsistent: {exc}"
            raise ConversationStoreError(msg) from exc

    def _device_changes_sync(
        self, device: str, after: int, limit: int
    ) -> tuple[list[tuple[Any, list[Any] | None]], int]:
        seen: list[tuple[Any, list[Any] | None]] = []
        with self._transaction("read a device's changes", immediate=False) as conn:
            if not self._holds_device_rows():
                # Holding no device row, a bound store reaches no device with any
                # change, and its cursor moves to the head, as a store's does across
                # changes it passes over (ADR-0383 §3:3, §8:5).
                return seen, self._head(conn)
            held, params = self._changes_held()
            statement = _DEVICE_CHANGES_SQL.format(held=held)  # module text; values bound
            cursor = after
            while len(seen) < limit:
                batch = self._fetch(
                    conn,
                    "read a device's changes",
                    statement,
                    (cursor, *params, _DEVICE_CHANGES_BATCH),
                )
                for row in batch:
                    if _reaches(device, row):
                        snapshot = (
                            self._snapshot_at(conn, row) if _adds_reader(device, row) else None
                        )
                        seen.append((row[:-1], snapshot))
                        if len(seen) == limit:
                            break
                if len(batch) < _DEVICE_CHANGES_BATCH:
                    break
                cursor = batch[-1][0]
            return seen, self._head(conn)

    def _snapshot_at(self, conn: sqlite3.Connection, row: Sequence[Any]) -> list[Any]:
        """The message rows of a conversation as it stood at the change in ``row``.

        The newest :data:`~ai_assistant.core.types.CHAT_SNAPSHOT_ENTRIES` it holds at or
        below the highest position the change recorded beside its set
        (:meth:`_highest_position`), newest first: bound and withholding, of the messages
        and markers it holds, the sight applied before the limit (ADR-0389 §2:3).

        **A change recorded before that position was kept carries none**, and a
        message deleted since has lost the addition that dated it, so its position
        then is read from what the stream still holds: the highest position of a
        standing message added at or before the change, or of a message deleted at or
        before it — each recorded no later than the change, since a position is
        assigned in the order messages are written. What that cannot place is a
        message added before the change, deleted after it, and positioned above every
        such record; its marker is left out, and nothing recorded after the change is
        ever shown.
        """
        seq, conversation_id, recorded = row[0], row[2], row[3]
        held, params = self._message_seen()
        if recorded is None and self._withholding() is None:
            placed = self._fetch(
                conn,
                "read a conversation's position at a change",
                "SELECT COALESCE(MAX(position), 0) FROM chat_changes "
                "WHERE conversation_id = ? AND kind IN ('message_added', 'message_deleted') "
                "AND seq <= ?",
                (conversation_id, seq),
            )
            recorded = placed[0][0]
        elif recorded is None:
            # Bound and withholding, from the records of the messages and markers it
            # holds alone, as the same store holding only those would place it.
            message, message_params = self._message_seen("m.")
            placed = self._fetch(
                conn,
                "read a conversation's position at a change",
                "SELECT COALESCE(MAX(c.position), 0) FROM chat_changes c JOIN messages m "  # noqa: S608 — module text; values bound
                "ON m.conversation_id = c.conversation_id AND m.position = c.position "
                "WHERE c.conversation_id = ? "
                "AND c.kind IN ('message_added', 'message_deleted') "
                f"AND c.seq <= ? AND {message}",
                (conversation_id, seq, *message_params),
            )
            recorded = placed[0][0]
        return self._fetch(
            conn,
            "read a conversation's snapshot at a change",
            "SELECT conversation_id, position, author, written_at, text, replies_to, "  # noqa: S608 — module text; values bound
            "options, cut_off, device_id, message_id, deleted, came_through, home_kind, home_id, "
            f"placement, say, level FROM messages WHERE conversation_id = ? AND position <= ? "
            f"AND {held} "
            "ORDER BY position DESC LIMIT ?",
            (conversation_id, recorded, *params, CHAT_SNAPSHOT_ENTRIES),
        )

    async def device_conversations(
        self,
        device_id: str,
        *,
        limit: int = _DEFAULT_DEVICE_CONVERSATIONS_PAGE,
        offset: int = 0,
    ) -> list[DeviceConversation]:
        """List the unstamped conversations ``device_id`` reads, as ``recent`` orders them.

        Raises:
            ValueError: If ``device_id`` is malformed, or ``limit`` or ``offset`` is
                out of range.
            ConversationStoreError: If the store cannot be read, or a row is corrupt.
        """
        device = _checked_device_id(device_id)
        _check_page_bound("limit", limit)
        _check_page_bound("offset", offset)
        if limit == 0:
            self._counted("device_conversations", ())
            return []
        if not self._holds_device_rows():
            return []  # each entry is a device row's access, which §3:3 gives back none of
        async with self._lock:
            rows = await _run_to_completion(self._device_conversations_sync, device, limit, offset)
        self._counted("device_conversations", (None for _ in rows))
        listed: list[DeviceConversation] = []
        for row in rows:
            conversation = self._decode_conversation(row)
            try:
                listed.append(DeviceConversation(conversation=conversation, access=row[8]))
            except ValidationError as exc:
                msg = f"a stored device could not be decoded: {exc}"
                raise ConversationStoreError(msg) from exc
        return listed

    def _device_conversations_sync(self, device: str, limit: int, offset: int) -> list[Any]:
        # Bound to the owner's sight, the conversations it holds alone, the sight applied
        # before the page is ordered and cut (ADR-0389 §2:3); ``1`` unbound or counting.
        held, params = self._conversation_seen("c.")
        return self._fetch(
            self._conn,
            "list a device's conversations",
            "SELECT c.id, c.started_at, c.last_active_at, c.last_turn_at, c.deleted_at, "  # noqa: S608 — module text; values bound
            "c.home_kind, c.home_id, c.placement, d.access "
            "FROM conversations c JOIN conversation_devices d "
            "ON d.conversation_id = c.id WHERE c.deleted_at IS NULL AND d.device_id = ? "
            f"AND d.access NOT IN (SELECT value FROM json_each(?)) AND {held} "
            "ORDER BY c.last_active_at DESC, c.id ASC LIMIT ? OFFSET ?",
            (device, _WRITING_ONLY, *params, limit, offset),
        )

    async def remove_device(self, device_id: str) -> bool:
        """Remove a device from every set of devices, in one ``IMMEDIATE`` transaction.

        One transaction is the exclusion against "my devices" and every
        conversation at once (ADR-0296 §3:6): no act lands between two removals.

        Raises:
            ValueError: If ``device_id`` is malformed.
            ConversationStoreError: If the store cannot be written.
        """
        device = _checked_device_id(device_id)
        async with self._lock:
            return await _run_to_completion(self._remove_device_sync, device)

    def _remove_device_sync(self, device: str) -> bool:
        with self._transaction("remove a device") as conn:
            removed = False
            mine = self._devices_of(conn, None)
            if any(one.device_id == device for one in mine):
                conn.execute("DELETE FROM chat_devices WHERE device_id = ?", (device,))
                kept = tuple(one for one in mine if one.device_id != device)
                self._record_change(conn, "devices_changed", None, devices=kept)
                removed = True
            # A stamped conversation's devices went with its stamp; the join is the
            # same guarantee read rather than assumed.
            ends = self._fetch(
                conn,
                "read the conversations a device is an end of",
                "SELECT d.conversation_id FROM conversation_devices d JOIN conversations c "
                "ON c.id = d.conversation_id WHERE d.device_id = ? AND c.deleted_at IS NULL "
                "ORDER BY d.conversation_id ASC",
                (device,),
            )
            for (conversation_id,) in ends:
                conn.execute(
                    "DELETE FROM conversation_devices WHERE conversation_id = ? AND device_id = ?",
                    (conversation_id, device),
                )
                kept = self._devices_of(conn, conversation_id)
                self._record_change(conn, "devices_changed", conversation_id, devices=kept)
                removed = True
            return removed
