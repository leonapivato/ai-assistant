"""ADR-0326 §4:2's test, for ADR-0417 §8:3 as ADR-0428 §4 has it: conversation files.

``tests/memory/legacy/conversations-before-adr-0417.db`` was written by the build at
``0fbb79a5e``, the format step's base, through its own ``SqliteConversationStore`` and never
by hand-built SQL, at that build's label ``19``: "my devices", a conversation of the owner's
domain with its devices, a user's message, the assistant's reply to it claimed under an
effect record, a message the code ships and then deleted, a message taken in and a turn
recorded; a conversation of the shared things with a stranger's message; and a conversation
stamped deleted. Beside it, ``conversations-before-adr-0417.json`` is that build's export
and change stream, written by that code too. The files earlier releases wrote at the
earlier labels, kept beside this test, are opened here as well (ADR-0428 §4:2).

The head opens a copy of each and steps it to its new label with no earlier step run: the
older steps left the tree (ADR-0428 §2:3, §3). Under the owner's ruling recorded on issue
#3998 (ADR-0417 §8:6), every record is dropped and the store left as its code first creates
it (§8:3, ADR-0428 §4:1): no conversation, message, device or change, and the change
stream's counter at its start, and no other table. The file then takes a read and a write
after a reopen, and the step completes whole or leaves the file as it was (ADR-0326 §4:3).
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

from ai_assistant.core.errors import ConversationStoreError, IncompatibleStateError
from ai_assistant.core.types import (
    ChatDevice,
    DeviceAccess,
    MessageAuthor,
    NewMessage,
    RecordHome,
    SendOutcome,
)
from ai_assistant.memory import conversation_store as conversation_store_module
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.testing.scores import OWNERS_STAMPS

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "conversations-before-adr-0417.db"
_READ_BACK: Final = _LEGACY / "conversations-before-adr-0417.json"

#: Every conversation file an earlier release wrote that the tree keeps, by the label it
#: holds; the format step's base's last.
_EARLIER: Final = {
    "before-adr-0350": (_LEGACY / "conversations-before-adr-0350.db", 12),
    "before-adr-0378": (_LEGACY / "conversations-before-adr-0378.db", 13),
    "before-adr-0383": (_LEGACY / "conversations-before-adr-0383.db", 14),
    "before-adr-0389": (_LEGACY / "conversations-before-adr-0389.db", 15),
    "before-adr-0393": (_LEGACY / "conversations-before-adr-0393.db", 16),
    "before-adr-0395": (_LEGACY / "conversations-before-adr-0395.db", 17),
    "before-adr-0401": (_LEGACY / "conversations-before-adr-0401.db", 18),
    "before-adr-0417": (_FIXTURE, 19),
}

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
_LABEL: Final = 20

_NOW: Final = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)

_PHONE: Final = ChatDevice(device_id="phone", access=DeviceAccess.READ_WRITE)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _schema(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(conn.execute("SELECT type, name, sql FROM sqlite_master"))


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name != 'episode_record_format'"
            )
        ]
        return {
            table: sorted(conn.execute(f'SELECT * FROM "{table.replace('"', '""')}"').fetchall())  # noqa: S608 — names read from the file's own schema
            for table in tables
        }


def _copy(tmp_path: Path, source: Path) -> Path:
    """A copy of a file an earlier build wrote, so the fixture itself never changes."""
    target = tmp_path / "conversations.db"
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _store(path: Path) -> SqliteConversationStore:
    return SqliteConversationStore(path=path, now=lambda: _NOW)


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label, and the records its read-back holds."""
    assert _label(_FIXTURE) == 19
    read_back = json.loads(_READ_BACK.read_text())
    assert read_back["written_by"] == "0fbb79a5e"
    export = read_back["export"]
    assert export["schema_version"] == 10
    assert len(export["conversations"]) == 2
    assert {one["home"]["kind"] for one in export["conversations"]} == {"person", "shared"}
    assert sorted(one["text"] for one in export["messages"]) == [
        "Hello?",
        "Thursday at nine.",
        "When is the dentist?",
    ]
    rows = _rows(_FIXTURE)
    assert len(rows["conversations"]) == 3  # the stamped one is held, absent from the export
    assert len(rows["messages"]) == 4  # the deleted message's marker among them
    assert rows["chat_devices"]
    assert rows["taken_in"]
    assert rows["chat_changes"]


@pytest.mark.parametrize(("source", "label"), list(_EARLIER.values()), ids=list(_EARLIER))
async def test_an_earlier_file_is_stepped_to_hold_what_a_new_store_holds(
    tmp_path: Path, source: Path, label: int
) -> None:
    """ADR-0428 §4:1, §4:2: at the new label, the schema a new store makes and no other
    table, no record, and the change stream at its start; then a read and a write after a
    reopen."""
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
        assert await store.recent() == []
        export = await store.export()
        assert (export.conversations, export.messages) == ((), ())
        assert await store.my_devices() == ()
        changes = await store.changes(after=0, limit=100)
        assert (changes.changes, changes.next_after) == ((), 0)
        await store.set_my_devices((_PHONE,))
        started = await store.start(score=OWNERS_STAMPS)
        assert started.home == RecordHome.owners()
        receipt = await store.append_message(
            started.id,
            NewMessage(
                author=MessageAuthor.USER,
                score=OWNERS_STAMPS,
                text="After the step.",
                device_id="phone",
                message_id="phone-after",
            ),
        )
        assert receipt.outcome is SendOutcome.RECORDED
        page = await store.transcript(started.id)
        assert page is not None
        (entry,) = page.entries
        assert entry.model_dump()["score"] == OWNERS_STAMPS.model_dump()
    finally:
        store.close()


def test_a_step_that_fails_leaves_the_file_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the format step began rolls the open back whole, and
    a later open completes it."""
    path = _copy(tmp_path, _FIXTURE)
    schema, rows = _schema(path), _rows(path)
    stepped = conversation_store_module._drop_every_record

    def failing(conn: sqlite3.Connection) -> None:
        stepped(conn)
        msg = "injected after the drop"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(conversation_store_module, "_drop_every_record", failing)
    with pytest.raises(ConversationStoreError):
        _store(path)
    assert _label(path) == 19
    assert _schema(path) == schema
    assert _rows(path) == rows

    monkeypatch.setattr(conversation_store_module, "_drop_every_record", stepped)
    _store(path).close()
    assert _label(path) == _LABEL
    assert _rows(path)["messages"] == []


@pytest.mark.parametrize("table", ["turns", 'left"over'])
def test_a_table_the_store_never_made_goes_with_the_drop(tmp_path: Path, table: str) -> None:
    """ADR-0428 §4:1: the step leaves the store as first created, so no other table stays,
    as no earlier refusal stood on one (§4 of its table: none at open for this store),
    whatever name SQLite holds it under (one with a quote in it included)."""
    path = _copy(tmp_path, _FIXTURE)
    quoted = '"' + table.replace('"', '""') + '"'
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(f"CREATE TABLE {quoted}(id TEXT)")
        conn.execute(f"INSERT INTO {quoted} VALUES ('left over')")  # noqa: S608 — test literals
        conn.commit()
    fresh = tmp_path / "fresh.db"
    _store(fresh).close()

    _store(path).close()

    assert _label(path) == _LABEL
    assert _schema(path) == _schema(fresh)
    assert _rows(path) == _rows(fresh)


@pytest.mark.parametrize("found", [_LABEL + 1, 11])
def test_a_label_it_never_opened_is_refused_with_nothing_changed(
    tmp_path: Path, found: int
) -> None:
    """ADR-0428 §4:3, ADR-0326 §5:1: a label newer than the code, or one no build of this
    store wrote, is refused as built, before any write."""
    path = _copy(tmp_path, _FIXTURE)
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("UPDATE episode_record_format SET version = ?", (found,))
        conn.commit()
    schema, rows = _schema(path), _rows(path)
    with pytest.raises((ConversationStoreError, IncompatibleStateError)):
        _store(path)
    assert _label(path) == found
    assert _schema(path) == schema
    assert _rows(path) == rows
