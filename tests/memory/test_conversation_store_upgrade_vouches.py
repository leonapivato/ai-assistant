"""ADR-0326 §4:2's test, for ADR-0458 §7:7: the conversation store's step from 20 to 21.

PW-a1's schema change (ADR-0458 §2:3): a message's vouch is kept beside its transcript, in a
``message_vouches`` table keyed by its original's conversation and position (§6:2, §7:1). A
file at 20 holds no vouch and reads correctly as it stands (ADR-0326 §4's note), so it is
upgraded in place by adding the empty table and moving the label: every row it holds is kept
as it is, and every record reads back as the base exported it.

**The file the previous release wrote.** ``tests/memory/legacy/conversations-before-vouches.db``
was written by the build at ``3815572e6``, this step's base, at its label 20, through its own
``SqliteConversationStore`` and never by hand-built SQL; beside it,
``conversations-before-vouches.json`` is that build's export and change stream, written by
that code too. It holds "my devices", the owner's conversation with its devices, a user's
message, the assistant's reply to it claimed under an effect record, a message deleted, a
message taken in and a turn recorded; a conversation of the owner's anyone may see, holding a
stranger's message; and a conversation stamped deleted. The head opens a copy
(ADR-0326 §4:2): the label moves, no row changes, the vouches' table is there and empty, and
the file then takes a vouch.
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

from ai_assistant.core.errors import IncompatibleStateError
from ai_assistant.core.types import OWNER_PERSON_ID, ChatChanges, ConversationExport, vouched
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.testing.scores import OWNERS_STAMPS

pytestmark = pytest.mark.integration

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 20
_AFTER: Final = 21

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "conversations-before-vouches.db"
_BASE_READ_BACK: Final = _LEGACY / "conversations-before-vouches.json"

_NOW: Final = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)


def _store(path: Path) -> SqliteConversationStore:
    return SqliteConversationStore(path=path, now=lambda: _NOW)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _tables(path: Path) -> set[str]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table the base made, read out of band."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            table: sorted(conn.execute(f'SELECT * FROM "{table}"').fetchall())  # noqa: S608 — names read from the file's own schema
            for table in sorted(_tables(_BASE_FILE) - {"episode_record_format"})
        }


def _read_back() -> dict[str, Any]:
    document = json.loads(_BASE_READ_BACK.read_text())
    assert isinstance(document, dict)
    return document


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "conversations.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 20, no vouches' table, and the records
    its read-back holds, a stamped conversation's row and a marker's among them."""
    read_back = _read_back()
    assert read_back["written_by"] == "3815572e6"
    assert _label(_BASE_FILE) == _BEFORE
    assert "message_vouches" not in _tables(_BASE_FILE)
    export = read_back["export"]
    assert export["schema_version"] == 11
    assert "vouches" not in export
    assert sorted(one["text"] for one in export["messages"]) == [
        "Hello?",
        "Thursday at nine.",
        "When is the dentist?",
    ]
    rows = _rows(_BASE_FILE)
    assert len(rows["conversations"]) == 3  # the stamped one is held, absent from the export
    assert len(rows["messages"]) == 4  # the deleted message's marker among them
    assert rows["chat_devices"]
    assert rows["taken_in"]
    assert rows["chat_changes"]


def test_the_step_moves_the_label_adds_the_table_and_keeps_every_row(base_file: Path) -> None:
    """ADR-0326 §4:4: a file at 20 takes the empty vouches' table and the label; no row of
    the base's changes."""
    before = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == before
    assert "message_vouches" in _tables(base_file)
    with contextlib.closing(sqlite3.connect(base_file)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM message_vouches").fetchone() == (0,)


async def test_the_base_file_reads_back_as_the_base_exported_it(base_file: Path) -> None:
    """ADR-0326 §4:2: every record the base wrote reads back through this build's model,
    the export at its new label carrying no vouch, and the change stream as it was."""
    read_back = _read_back()
    store = _store(base_file)
    try:
        exported = await store.export()
        changes = await store.changes(after=0, limit=1000)
    finally:
        store.close()
    base = ConversationExport.model_validate({**read_back["export"], "schema_version": 12})
    assert exported.conversations == base.conversations
    assert exported.messages == base.messages
    assert exported.vouches == ()
    assert changes == ChatChanges.model_validate(read_back["changes"])


async def test_the_upgraded_file_takes_a_vouch_and_keeps_it_across_a_reopen(
    base_file: Path,
) -> None:
    """The step's table is the one this build writes to: a vouch of the base's message is
    kept, carried by the export beside its original, and read back after a reopen."""
    store = _store(base_file)
    try:
        answer = await store.vouch_message("c-1", 1, score=vouched(OWNERS_STAMPS, OWNER_PERSON_ID))
        assert answer.vouch is not None
    finally:
        store.close()
    store = _store(base_file)
    try:
        assert (await store.export()).vouches == (answer.vouch,)
    finally:
        store.close()


def test_the_base_file_reopens_as_it_is(base_file: Path) -> None:
    """The step is taken once: a second open at the head's label rewrites nothing."""
    _store(base_file).close()
    upgraded = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    assert _rows(base_file) == upgraded


def test_a_file_past_this_builds_label_is_refused(base_file: Path) -> None:
    """ADR-0326 §5:3: no build opens a file whose label is newer than its own."""
    with contextlib.closing(sqlite3.connect(base_file)) as conn, conn:
        conn.execute("UPDATE episode_record_format SET version = ?", (_AFTER + 1,))
    before = base_file.read_bytes()

    with pytest.raises(IncompatibleStateError):
        _store(base_file)

    assert base_file.read_bytes() == before
