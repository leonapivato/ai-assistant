"""ADR-0326 §4:2's test, for ADR-0393 §4:6: a conversation file the previous release wrote.

``tests/memory/legacy/conversations-before-adr-0393.db`` was written by the previous
release's own ``SqliteConversationStore`` (the build at ``bfb093845``, at the label ``16``),
through its public API and never by hand-built SQL, with invented data and a retention of
thirty days: "my devices" a phone and a watch; ``conv-owners``, the owner's, on the phone,
the laptop and the watch, a question that came through the laptop, the assistant's answer
with options claimed under an effect record, the owner's choice replying to it, both of
the owner's taken in by one activation, a cut-off message, and a message deleted, its
marker left, with a turn recorded; ``conv-shared``, the shared things', a message and its
answer; ``conv-gone``, the owner's, a message and then the conversation stamped deleted;
and ``conv-empty``, never written into. Beside it, ``conversations-before-adr-0393.json``
is what that build read back from the file through every read the store answers, written
by that code too.

No conversation or message that build wrote carries a score, which every one this build
writes does (ADR-0393 §4:2), so the label moves (§8:1, §8:2). The head opens a copy and
upgrades it in place: never refuse it (ADR-0326 §5:1), drop nothing (§4:4), read back every
record as that release did, and write each conversation's and each message's own home's
people as its score, a deleted message's marker included, set by derivation with no
instant, since none had a reach (§4:6), so none is anyone's after. The previous release,
which serves 12 to 16, refuses the upgraded file (§5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
from pydantic import BaseModel
from said_carry import unsaid, unsaid_tables

from ai_assistant.core.errors import ConversationStoreError, IncompatibleStateError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    MessageAuthor,
    NewMessage,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    SightMode,
    TranscriptMessage,
)
from ai_assistant.memory._episode_format import (
    CONVERSATION_RECORD_FORMAT,
    CONVERSATION_RECORD_FORMATS,
    DELETION_HOMES_CONVERSATION_RECORD_FORMAT,
    SCORE_RESERVED_NAMES,
    inspect_existing,
)
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "conversations-before-adr-0393.db"
_READ_BACK: Final = _LEGACY / "conversations-before-adr-0393.json"

#: The instant the previous release read the file back at, and the head opens it at.
_NOW: Final = datetime(2026, 11, 29, 9, 0, tzinfo=UTC)

_CONVERSATIONS: Final = ("conv-owners", "conv-shared", "conv-gone", "conv-empty")

#: The score the upgrade writes into every record: the home's people, by derivation, with
#: no instant (ADR-0393 §4:6). Every home in the file is the owner's or the shared
#: things', whose people are the owner (ADR-0369 §7:1).
_UPGRADED: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)

_SCORE: Final = "placement"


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


def _open(path: Path, mode: SightMode = SightMode.COUNT) -> SqliteConversationStore:
    return SqliteConversationStore(path=path, now=lambda: _NOW, sight_mode=mode)


def _json(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, (list, tuple)):
        return [_json(one) for one in value]
    if isinstance(value, dict):
        return {str(key): _json(one) for key, one in value.items()}
    return value


def _unscored(value: Any) -> Any:
    """``value`` with every score taken out, each held to be the upgrade's."""
    if isinstance(value, dict):
        if _SCORE in value:
            assert value[_SCORE] == _UPGRADED.model_dump(mode="json"), value
        return {key: _unscored(one) for key, one in value.items() if key != _SCORE}
    if isinstance(value, list):
        return [_unscored(one) for one in value]
    return value


async def _read_back(path: Path) -> dict[str, object]:
    """Every record the previous release read back, read the same way by the head."""
    store = _open(path)
    held: dict[str, object] = {}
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
        for device in ("phone", "watch", "laptop"):
            held[f"device_changes/{device}"] = _json(await store.device_changes(device, after=0))
            held[f"device_conversations/{device}"] = _json(await store.device_conversations(device))
    finally:
        store.close()
    return held


def test_the_fixture_is_the_previous_releases_file() -> None:
    """The file is at the previous label, and no conversation or message has a score."""
    assert _label(_FIXTURE) == DELETION_HOMES_CONVERSATION_RECORD_FORMAT == 16
    tables = _tables(_FIXTURE)
    for table in ("conversations", "messages"):
        columns, rows = tables[table]
        assert _SCORE not in columns, table
        assert rows, table
    _, conversations = tables["conversations"]
    assert sorted(row[0] for row in conversations) == sorted(_CONVERSATIONS)
    _, messages = tables["messages"]
    assert any(row[10] == 1 for row in messages), "a deleted message's marker"


async def test_every_record_reads_back_as_the_previous_release_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, and every score the upgrade's."""
    head = await _read_back(legacy)

    assert _label(legacy) == CONVERSATION_RECORD_FORMAT == 18
    # The export's label moves with its shape (ADR-0039 §10): 8 then, 9 for the score, and
    # 10 for ADR-0395's say and level, which ``said_carry`` takes back out.
    exported = head["export"]
    assert isinstance(exported, dict)
    assert exported["schema_version"] == 10
    head["export"] = {**exported, "schema_version": 8}
    assert _unscored(unsaid(head)) == json.loads(_READ_BACK.read_text())


async def test_the_upgrade_writes_each_row_s_home_s_people_and_moves_nothing_else(
    legacy: Path,
) -> None:
    """ADR-0393 §4:6, ADR-0326 §4:4: each conversation's and message's row, a marker's and
    a stamped conversation's included, gains its own home's people, untimed and derived;
    no device, change or bookkeeping row moves."""
    before = _tables(legacy)
    _open(legacy).close()
    # ADR-0395 §4:5's step, chained after this one, is taken back out (``said_carry``).
    after = unsaid_tables(_tables(legacy))

    assert set(after) - {"episode_record_format"} == set(before) - {"episode_record_format"}
    for name, (columns, rows) in before.items():
        if name in {"conversations", "messages", "episode_record_format"}:
            continue
        assert after[name] == (columns, rows), name
    upgraded = _UPGRADED.model_dump_json()
    for name in ("conversations", "messages"):
        columns, rows = before[name]
        assert after[name] == ((*columns, _SCORE), [(*row, upgraded) for row in rows]), name


async def test_no_record_from_before_is_anyone_s(legacy: Path) -> None:
    """ADR-0393 §4:6: every conversation and message read back is its home's people's."""
    store = _open(legacy)
    try:
        exported = await store.export()
        scores = [one.placement for one in exported.conversations]
        scores.extend(one.placement for one in exported.messages)
    finally:
        store.close()
    assert len(scores) > len(_CONVERSATIONS)
    assert all(score == _UPGRADED for score in scores)
    assert not any(score.reach.is_anyone for score in scores)


async def test_the_reserved_names_are_written_into_nowhere(legacy: Path) -> None:
    """ADR-0393 §8:1: this step writes nothing under the say or the level: no column it
    adds holds either, and no score names either. The head chains ADR-0395 §4:5's step
    after it, which ends the reservation for this store's messages: every say and level
    the file then holds is that step's (``said_carry``)."""
    _open(legacy).close()
    for name, (columns, rows) in unsaid_tables(_tables(legacy)).items():
        assert not set(SCORE_RESERVED_NAMES) & set(columns), name
        if _SCORE in columns:
            at = columns.index(_SCORE)
            for row in rows:
                assert not set(SCORE_RESERVED_NAMES) & set(json.loads(row[at]))


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the upgraded file is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)
    _open(legacy).close()

    assert _tables(legacy) == once


async def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release opens 12 to 16, so it refuses the file at 17."""
    _open(legacy).close()

    with pytest.raises(IncompatibleStateError):
        inspect_existing(
            str(legacy), accepted=CONVERSATION_RECORD_FORMATS - {CONVERSATION_RECORD_FORMAT}
        )


async def test_a_row_whose_home_does_not_read_is_left_unscored_and_refused(
    legacy: Path,
) -> None:
    """ADR-0393 §4:6, ADR-0383 §5:3: a conversation row no build wrote is never scored as
    anyone's: it is left with no score, and a read of it fails, while the rest are scored."""
    with sqlite3.connect(legacy) as conn:
        conn.execute("UPDATE conversations SET home_kind = 'nobody' WHERE id = 'conv-empty'")
    store = _open(legacy)
    try:
        with pytest.raises(ConversationStoreError):
            await store.get("conv-empty")
        kept = await store.get("conv-owners")
        assert kept is not None
        assert kept.placement == _UPGRADED
    finally:
        store.close()
    with sqlite3.connect(legacy) as conn:
        (score,) = conn.execute(
            "SELECT placement FROM conversations WHERE id = 'conv-empty'"
        ).fetchone()
    assert score is None


async def test_an_upgrade_failing_part_way_leaves_the_file_as_it_found_it(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the columns are added and while the rows are scored
    rolls back every row, the columns and the label, and the file is not left locked."""
    from ai_assistant.memory import conversation_store  # noqa: PLC0415 — the seam patched

    before = _tables(legacy)
    calls: list[object] = []

    def failing(home: RecordHome, *, at: datetime | None) -> Placement:
        calls.append(home)
        if len(calls) > 1:
            msg = "the upgrade failed part-way"
            raise sqlite3.OperationalError(msg)
        return _UPGRADED

    monkeypatch.setattr(conversation_store, "home_score", failing)
    with pytest.raises(ConversationStoreError):
        _open(legacy)

    assert len(calls) > 1
    assert _tables(legacy) == before
    monkeypatch.undo()
    _open(legacy).close()
    assert _label(legacy) == CONVERSATION_RECORD_FORMAT


async def test_writes_after_the_upgrade_carry_their_scores(legacy: Path) -> None:
    """ADR-0393 §4:2: a conversation and a message carry the score they are handed."""
    store = _open(legacy)
    try:
        started = await store.start(home=RecordHome.owners(), placement=OWNERS_SCORE)
        assert started.placement == OWNERS_SCORE
        receipt = await store.append_message(
            "conv-shared",
            NewMessage(
                author=MessageAuthor.ASSISTANT,
                home=RecordHome.shared(),
                placement=Placement(),
                text="Noted again.",
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
        )
        assert receipt.position is not None
        page = await store.transcript("conv-shared")
        assert page is not None
        (written,) = [
            one
            for one in page.entries
            if isinstance(one, TranscriptMessage) and one.position == receipt.position
        ]
        assert written.placement == Placement()
    finally:
        store.close()
