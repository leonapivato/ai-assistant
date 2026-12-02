"""ADR-0326 §4:2's test, for ADR-0401's step under ADR-0407 §11: a conversation file as the
live build wrote it.

``tests/memory/legacy/conversations-before-adr-0401.db`` was written by a released build's
own ``SqliteConversationStore`` (the build at ``8424e7e1e``, at the label 18, whose
``memory/`` and ``core/`` are the live build ``65820ac1b``'s byte for byte), through its
public API and never by hand-built SQL, with invented data. It starts from a
copy of ``conversations-before-adr-0395.db``, which that build upgraded to 18, so it holds
users' messages, the assistant's reply and a deleted message's marker, each lowering
nothing, and adds to the owner's conversation a user's message that arrived at normal and
the assistant's reply, which a counting work wrote at weak. Beside it,
``conversations-before-adr-0401.json`` is what that build read back, written by that code
too.

A message the assistant sent is its home's people's at normal (ADR-0407 §11:1), and a
user's message, the hub chat's, is read by its stored say and level alone: the people its
say names at normal, or anyone's at none where it was recorded at none or names no person
(ADR-0409 §5:2). The head opens a copy and steps it in place, at the same label (ADR-0401
§3:1, ADR-0409 §6:1): it refuses nothing (ADR-0326 §5:1), drops nothing (§4:4), and reads
every record back as that build did save each message's say and level, now the owner's at
normal, a user's at normal and at lowering nothing among them. One log event gives the
counts (ADR-0407 §11:4). The live build, which serves 12 to 18, refuses the stepped file
(ADR-0326 §5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
import structlog
from pydantic import BaseModel

from ai_assistant.core.errors import ConversationStoreError, IncompatibleStateError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    DeletedMessage,
    MessageAuthor,
    Say,
    Sureness,
)
from ai_assistant.memory._episode_format import (
    CONVERSATION_RECORD_FORMAT,
    CONVERSATION_RECORD_FORMATS,
    SAID_CONVERSATION_RECORD_FORMAT,
    inspect_existing,
)
from ai_assistant.memory.conversation_store import SqliteConversationStore

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "conversations-before-adr-0401.db"
_READ_BACK: Final = _LEGACY / "conversations-before-adr-0401.json"

#: An instant shortly after the previous release wrote the file, so no retention reads it
#: as old: the head opens it at this one, as that release read it back.
_NOW: Final = datetime(2026, 11, 30, 13, 0, tzinfo=UTC)

_CONVERSATIONS: Final = ("conv-said-kept", "conv-said-gone", "conv-said-shared")

_SURE: Final = LOWERS_NOTHING.value

#: The voices the step gives an assistant's message: the owner's at normal (§11:1), stored
#: compact in its columns, as every write of a message stores them.
_OWNER: Final = {"people": ["person:owner"], "stranger": False}
_STRANGER: Final = {"people": [], "stranger": True}
_BOTH: Final = {"people": ["person:owner"], "stranger": True}
_NORMAL: Final = Sureness.NORMAL.value
_SAY_COLUMN: Final = json.dumps(_OWNER, separators=(",", ":"))
_LEVEL_COLUMN: Final = json.dumps(_NORMAL)


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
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
    target = tmp_path / "conversations.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqliteConversationStore:
    return SqliteConversationStore(path=path, now=lambda: _NOW)


def _json(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, (list, tuple)):
        return [_json(one) for one in value]
    if isinstance(value, dict):
        return {str(key): _json(one) for key, one in value.items()}
    return value


async def _read_back(path: Path) -> dict[str, Any]:
    """Every record the previous release read back, read the same way by the head."""
    store = _open(path)
    held: dict[str, Any] = {}
    try:
        held["export"] = _json(await store.export())
        held["changes"] = _json(await store.changes(after=0))
        for one in _CONVERSATIONS:
            held[f"get/{one}"] = _json(await store.get(one))
            held[f"transcript/{one}"] = _json(await store.transcript(one))
            held[f"untaken/{one}"] = _json(await store.untaken_messages(one))
    finally:
        store.close()
    return held


def _voiced(value: Any) -> Any:
    """``value`` with every message the owner's at normal: each the assistant sent, and each
    user's, every one of which the fixture holds under the owner's say and above none."""
    if isinstance(value, dict):
        held = {key: _voiced(one) for key, one in value.items()}
        if held.get("author") in {"assistant", "user"} and "level" in held:
            assert held["say"] == _OWNER
            held["say"], held["level"] = _OWNER, _NORMAL
        return held
    if isinstance(value, list):
        return [_voiced(one) for one in value]
    return value


def test_the_fixture_is_the_live_builds_file() -> None:
    """The file is at the label 18, holding an assistant's message at weak and a user's at
    normal beside the rest, each lowering nothing, every one under the owner's say."""
    assert _label(_FIXTURE) == SAID_CONVERSATION_RECORD_FORMAT == 18
    columns, messages = _tables(_FIXTURE)["messages"]
    author, level = columns.index("author"), columns.index("level")
    held = sorted((str(row[author]), json.loads(row[level])) for row in messages)
    assert held == sorted(
        [
            ("user", _SURE),
            ("assistant", _SURE),
            ("user", _SURE),
            ("None", _SURE),
            ("user", _SURE),
            ("user", Sureness.NORMAL.value),
            ("assistant", Sureness.WEAK.value),
        ]
    )


async def test_every_record_reads_back_as_the_live_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, and every message, the user's and the
    assistant's, the owner's at normal (ADR-0407 §11:1, ADR-0409 §5:2)."""
    head = await _read_back(legacy)

    assert _label(legacy) == CONVERSATION_RECORD_FORMAT == 19
    previous = json.loads(_READ_BACK.read_text())
    assert head != previous, "the fixture holds messages that are not normal"
    assert head == _voiced(previous)
    levels = {
        (one.get("author"), one.get("level"))
        for one in head["transcript/conv-said-kept"]["entries"]
    }
    assert ("user", Sureness.NORMAL.value) in levels


async def test_only_each_messages_say_and_level_move(legacy: Path) -> None:
    """ADR-0326 §4:4: the ``say`` and ``level`` columns of a message alone, each the owner's
    at normal; a marker is not touched."""
    before = _tables(legacy)
    _open(legacy).close()
    after = _tables(legacy)

    assert set(after) == set(before)
    for name, (columns, rows) in before.items():
        if name == "episode_record_format":
            assert after[name] == (columns, [(CONVERSATION_RECORD_FORMAT,)])
        elif name != "messages":
            assert after[name] == (columns, rows), name
    columns, messages = before["messages"]
    author, say, level = columns.index("author"), columns.index("say"), columns.index("level")
    assert level == say + 1
    assert after["messages"] == (
        columns,
        [
            (*row[:say], _SAY_COLUMN, _LEVEL_COLUMN, *row[level + 1 :])
            if row[author] in {MessageAuthor.ASSISTANT.value, MessageAuthor.USER.value}
            else row
            for row in messages
        ],
    )


async def test_the_step_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """ADR-0407 §11:4: the store, and how many of the assistant's and the user's messages it
    changed and how many it kept; no text, no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_voices_upgraded"]
    assert events == [
        {
            "event": "store_voices_upgraded",
            "log_level": "info",
            "store": "conversations",
            "changed": {"assistant_entry": 2, "user_entry": 3},
            "kept": {"user_entry": 1},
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
    assert not [one for one in logs if one["event"] == "store_voices_upgraded"]


def test_the_previous_release_refuses_the_stepped_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the live build serves 12 to 18, and refuses 19."""
    _open(legacy).close()

    with pytest.raises(IncompatibleStateError):
        inspect_existing(
            str(legacy), accepted=CONVERSATION_RECORD_FORMATS - {CONVERSATION_RECORD_FORMAT}
        )


async def test_a_step_failing_part_way_leaves_the_file_as_it_found_it(legacy: Path) -> None:
    """ADR-0326 §4:3: a failure once the messages are stepped, as the label moves, rolls
    every row back with the label, and the file opens and steps after."""
    before = _tables(legacy)
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_label BEFORE UPDATE ON episode_record_format "
            "BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
    with pytest.raises(ConversationStoreError, match="refused"):
        _open(legacy)
    with sqlite3.connect(legacy) as conn:
        conn.execute("DROP TRIGGER refuse_the_label")

    assert _tables(legacy) == before
    _open(legacy).close()
    assert _label(legacy) == CONVERSATION_RECORD_FORMAT


@pytest.mark.parametrize("stored", ["not-json", '"bogus"', "null"])
async def test_a_level_no_build_wrote_is_left_for_the_read_to_refuse(
    legacy: Path, stored: str
) -> None:
    """ADR-0326 §4:4: an assistant's message whose level does not read as one is never
    given the owner's voice; its row stays as it was, the read refuses it, and every other
    is stepped."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE messages SET level = ? WHERE conversation_id = ? AND position = ?",
            (stored, "conv-said-kept", 6),
        )

    store = _open(legacy)
    try:
        with pytest.raises(ConversationStoreError):
            await store.transcript("conv-said-kept")
    finally:
        store.close()
    with sqlite3.connect(legacy) as conn:
        rows = dict(
            conn.execute(
                "SELECT position, level FROM messages WHERE conversation_id = ? AND author = ?",
                ("conv-said-kept", MessageAuthor.ASSISTANT.value),
            ).fetchall()
        )
    assert rows == {2: _LEVEL_COLUMN, 6: stored}


async def test_an_assistants_message_under_a_strangers_say_becomes_the_owners(
    legacy: Path,
) -> None:
    """ADR-0407 §11:1: the step gives the say as well as the level. A reply a work for an
    unknown sender wrote, anyone's voice alone at none, is the owner's at normal after it,
    and a user's message under it keeps anyone's voice (ADR-0409 §5:2); set out of band
    here, as the fixture holds none."""
    stranger = json.dumps(_STRANGER, separators=(",", ":"))
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE messages SET say = ?, level = ? WHERE conversation_id = ?",
            (stranger, json.dumps("none"), "conv-said-kept"),
        )

    store = _open(legacy)
    try:
        transcript = await store.transcript("conv-said-kept")
    finally:
        store.close()
    assert transcript is not None
    held = {
        (one.author, one.say, one.level)
        for one in transcript.entries
        if not isinstance(one, DeletedMessage)
    }
    assert held == {
        (MessageAuthor.USER, Say.a_stranger(), Sureness.NONE),
        (MessageAuthor.ASSISTANT, Say.owner(), Sureness.NORMAL),
    }


@pytest.mark.parametrize(
    ("say", "level", "expected"),
    [
        (_OWNER, "weak", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "strong", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "lowers_nothing", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "none", (Say.a_stranger(), Sureness.NONE)),
        (_BOTH, "weak", (Say.owner_with_a_stranger(), Sureness.NORMAL)),
        (_BOTH, "none", (Say.a_stranger(), Sureness.NONE)),
        (_STRANGER, "weak", (Say.a_stranger(), Sureness.NONE)),
        (_STRANGER, "none", (Say.a_stranger(), Sureness.NONE)),
    ],
)
async def test_a_users_message_is_read_by_its_say_and_level_alone(
    legacy: Path, say: dict[str, Any], level: str, expected: tuple[Say, Sureness]
) -> None:
    """ADR-0409 §5:1, §5:2: a user's message, the hub chat's, is the people its say names at
    normal, whatever level it held, a weak one through the hub device (#3948) among them, or
    anyone's at none where it was recorded at none or names no person; set out of band here
    on every user's message of one conversation."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE messages SET say = ?, level = ? WHERE conversation_id = ? AND author = ?",
            (
                json.dumps(say, separators=(",", ":")),
                json.dumps(level),
                "conv-said-kept",
                MessageAuthor.USER.value,
            ),
        )

    store = _open(legacy)
    try:
        transcript = await store.transcript("conv-said-kept")
    finally:
        store.close()
    assert transcript is not None
    users = {
        (one.say, one.level)
        for one in transcript.entries
        if not isinstance(one, DeletedMessage) and one.author is MessageAuthor.USER
    }
    assert users == {expected}


@pytest.mark.parametrize("level", ["weak", "none", "strong", "lowers_nothing", "normal"])
async def test_no_message_leaves_the_step_naming_a_person_below_normal(
    legacy: Path, level: str
) -> None:
    """ADR-0409 §5:1: with every message, the user's and the assistant's, the owner's at
    ``level``, every message naming a person reads back at normal, and every other is
    anyone's alone at none."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE messages SET say = ?, level = ? WHERE deleted = 0",
            (_SAY_COLUMN, json.dumps(level)),
        )

    head = await _read_back(legacy)

    held = [
        one
        for one in head["transcript/conv-said-kept"]["entries"]
        + head["transcript/conv-said-shared"]["entries"]
        if "level" in one
    ]
    assert len(held) == 6
    for one in held:
        if one["say"]["people"]:
            assert one["level"] == _NORMAL, one
        else:
            assert (one["say"], one["level"]) == (_STRANGER, "none"), one
