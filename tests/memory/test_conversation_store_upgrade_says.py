"""ADR-0326 §4:2's test, for ADR-0395 §4:5: a conversation file the previous release wrote.

``tests/memory/legacy/conversations-before-adr-0395.db`` was written by the previous
release's own ``SqliteConversationStore`` (the build at ``d3de0dc24``, at the label 17),
through its public API and never by hand-built SQL, with invented data: an owner's
conversation on two devices holding a user's message, the assistant's reply claimed under
an effect record, a user's reply to it, and a user's message since deleted, whose marker
stands; a conversation stamped deleted; and a conversation in the shared things' home with
one message. Beside it, ``conversations-before-adr-0395.json`` is what that build read back
from the file through every read, written by that code too.

No message that build wrote carries a say or a level, which every one this build writes
does (ADR-0395 §4:1), so the label moves, in a step of its own (§4:5). The head opens a
copy and upgrades it in place: never refuse it (ADR-0326 §5:1), drop nothing (§4:4), read
back every record as that release did, and write §3's last row into every message, a
marker's row included: its own home's people's say, the owner's for both homes the file
holds, never a stranger's, and, since no stored message carries a mark of resting on
outside content or of the parties it is outside by, a level that lowers nothing. No
conversation, device, change or bookkeeping row gains either. It logs one event of counts
(§6:3). The previous release, which serves 12 to 17, refuses the upgraded file (§5:3).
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
from said_carry import unsaid, unsaid_tables

from ai_assistant.core.errors import ConversationStoreError, IncompatibleStateError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    MessageAuthor,
    NewMessage,
    RecordHome,
    Say,
    Sureness,
    TranscriptMessage,
)
from ai_assistant.memory._episode_format import (
    CONVERSATION_RECORD_FORMAT,
    CONVERSATION_RECORD_FORMATS,
    SCORE_RESERVED_NAMES,
    SCORED_CONVERSATION_RECORD_FORMAT,
    inspect_existing,
)
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.testing import OWNERS_SCORE

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "conversations-before-adr-0395.db"
_READ_BACK: Final = _LEGACY / "conversations-before-adr-0395.json"

#: An instant shortly after the previous release wrote the file, so no retention reads it
#: as old: the head opens it at this one.
_NOW: Final = datetime(2026, 11, 30, 13, 0, tzinfo=UTC)

_KEPT: Final = "conv-said-kept"
_CONVERSATIONS: Final = (_KEPT, "conv-said-gone", "conv-said-shared")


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


#: The level each author's message ends at once ADR-0401's step, under ADR-0407 §11 as
#: ADR-0409 §5 replaces it, has chained after this one.
_CHAINED_LEVEL: Final = {
    MessageAuthor.USER: Sureness.NORMAL,
    MessageAuthor.ASSISTANT: Sureness.NORMAL,
}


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
        held["recent"] = _json(await store.recent())
        held["my_devices"] = _json(await store.my_devices())
        held["stamped"] = _json(await store.stamped_conversation_ids())
        held["awaiting"] = _json(await store.conversations_awaiting())
        held["changes"] = _json(await store.changes(after=0))
        for one in _CONVERSATIONS:
            held[f"get/{one}"] = _json(await store.get(one))
            held[f"transcript/{one}"] = _json(await store.transcript(one))
            held[f"devices/{one}"] = _json(await store.conversation_devices(one))
            held[f"untaken/{one}"] = _json(await store.untaken_messages(one))
            held[f"taken_in/{one}"] = _json(await store.taken_in(one, positions=(1, 2, 3)))
        for device in ("phone", "laptop"):
            held[f"device_changes/{device}"] = _json(await store.device_changes(device, after=0))
            held[f"device_conversations/{device}"] = _json(await store.device_conversations(device))
    finally:
        store.close()
    return held


def test_the_fixture_is_the_previous_releases_file() -> None:
    """The file is at the previous label, and no message in it has a say or a level."""
    assert _label(_FIXTURE) == SCORED_CONVERSATION_RECORD_FORMAT == 17
    tables = _tables(_FIXTURE)
    for columns, _ in tables.values():
        assert not set(SCORE_RESERVED_NAMES) & set(columns)
    columns, messages = tables["messages"]
    deleted = columns.index("deleted")
    assert any(row[deleted] == 1 for row in messages), "a deleted message's marker"
    homes = {row[columns.index("home_kind")] for row in messages}
    assert homes == {"person", "shared"}


async def test_every_record_reads_back_as_the_previous_release_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, and every say and level the upgrade's.

    The export's label moves with its shape (ADR-0039 §10), 9 then and 10 now; and it is
    stamped with the instant it was read at, which is the reading's, not the file's.
    """
    head = await _read_back(legacy)
    before = json.loads(_READ_BACK.read_text())

    assert _label(legacy) == CONVERSATION_RECORD_FORMAT == 19
    exported = head["export"]
    assert exported["schema_version"] == 10
    head["export"] = {
        **exported,
        "schema_version": 9,
        "exported_at": before["export"]["exported_at"],
    }
    assert unsaid(head) == before


async def test_every_message_takes_the_last_row(legacy: Path) -> None:
    """ADR-0395 §3's last row: its home's people's say, the owner's, never a stranger's,
    and, with no mark to read, a level that lowers nothing; every read gives it back. The
    step chained after it gives the assistant's message normal (ADR-0407 §11:1) and leaves
    a user's message as this step wrote it (§11:2)."""
    store = _open(legacy)
    try:
        exported = await store.export()
        page = await store.transcript(_KEPT)
    finally:
        store.close()
    assert len(exported.messages) == 4
    assert {one.home for one in exported.messages} == {RecordHome.owners(), RecordHome.shared()}
    for message in exported.messages:
        assert message.say == Say.owner()
        assert message.level is _CHAINED_LEVEL[message.author]
    assert page is not None
    standing = [one for one in page.entries if isinstance(one, TranscriptMessage)]
    assert [(one.say, one.level) for one in standing] == [
        (Say.owner(), _CHAINED_LEVEL[one.author]) for one in standing
    ]
    assert {one.author for one in standing} == set(MessageAuthor)


async def test_the_upgrade_writes_the_say_and_level_and_moves_nothing_else(
    legacy: Path,
) -> None:
    """ADR-0326 §4:4: each message's row, a marker's included, gains the two columns; no
    conversation, device, change or bookkeeping row moves."""
    before = _tables(legacy)
    _open(legacy).close()
    after = _tables(legacy)

    assert set(after) == set(before)
    for name, (columns, rows) in before.items():
        if name in {"messages", "episode_record_format"}:
            continue
        assert after[name] == (columns, rows), name
    assert after["episode_record_format"] == (("version",), [(CONVERSATION_RECORD_FORMAT,)])
    assert unsaid_tables(after)["messages"] == before["messages"]


async def test_the_upgrade_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§6:3, §6:4: the store, and by kind of record how many it gave weak and how many
    lowers nothing; no text, no words and no identifier, and nothing the redaction masks
    (``message`` and ``transcript`` among its masked parts, so the kind is a code)."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert events == [
        {
            "event": "store_said_upgraded",
            "log_level": "info",
            "store": "conversations",
            "weak": {},
            "lowers_nothing": {"chat_entry": 5},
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
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release opens 12 to 17, so it refuses the file at 18."""
    _open(legacy).close()

    with pytest.raises(IncompatibleStateError):
        inspect_existing(
            str(legacy), accepted=CONVERSATION_RECORD_FORMATS - {CONVERSATION_RECORD_FORMAT}
        )


async def test_a_message_whose_home_gives_no_say_is_left_without_one_and_refused(
    legacy: Path,
) -> None:
    """ADR-0395 §2:1, §3's last row, ADR-0383 §5:3: a message whose home does not read is
    never given anyone's say: it is left with none, and a read of it fails, while every
    other is upgraded."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE messages SET home_kind = NULL WHERE conversation_id = 'conv-said-shared'"
        )
    _open(legacy).close()
    with sqlite3.connect(legacy) as conn:
        rows = conn.execute(
            "SELECT conversation_id, say, level FROM messages ORDER BY rowid"
        ).fetchall()
    assert [row[1:] for row in rows if row[0] == "conv-said-shared"] == [(None, None)]
    assert all(row[1] is not None for row in rows if row[0] == _KEPT)


async def test_writes_after_the_upgrade_carry_what_they_are_handed(legacy: Path) -> None:
    """ADR-0395 §4:1: a message carries the say and level it is handed, a reply taking
    nothing from the message it replies to."""
    store = _open(legacy)
    try:
        receipt = await store.append_message(
            _KEPT,
            NewMessage(
                author=MessageAuthor.ASSISTANT,
                home=RecordHome.owners(),
                placement=OWNERS_SCORE,
                say=Say.owner_with_a_stranger(),
                level=Sureness.NONE,
                text="Forwarded: the nursery's note.",
                replies_to=3,
            ),
        )
        assert receipt.position is not None
        page = await store.transcript(_KEPT)
    finally:
        store.close()
    assert page is not None
    written = page.entries[-1]
    assert isinstance(written, TranscriptMessage)
    assert (written.say, written.level) == (Say.owner_with_a_stranger(), Sureness.NONE)


async def test_an_upgrade_failing_part_way_leaves_the_file_as_it_found_it(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure while the messages are given theirs rolls back every row,
    the columns and the label, and the file is not left locked."""
    from ai_assistant.memory import conversation_store  # noqa: PLC0415 — the seam patched

    before = _tables(legacy)

    def failing(*_: object, **__: object) -> None:
        msg = "the upgrade failed part-way"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(conversation_store, "log_said", failing)
    with pytest.raises(ConversationStoreError):
        _open(legacy)

    assert _tables(legacy) == before
    monkeypatch.undo()
    _open(legacy).close()
    assert _label(legacy) == CONVERSATION_RECORD_FORMAT
