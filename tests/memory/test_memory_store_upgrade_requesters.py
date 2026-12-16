"""ADR-0326 §4:2's test, for ADR-0418 §5:9: the memory store's step from 35 to 36.

The step (``ai_assistant.memory._requesters_upgrade``, run by ``SqliteMemoryStore``'s
open) carries every episode a file at label 35 holds to §5's shape: each processing
record's facts become its requesters, each joined input's facts go with no successor,
and each stored sender becomes its speaker; every other byte is kept (ADR-0326 §4:4).

**The file the previous release wrote.** ``tests/memory/legacy/memory-before-requesters.db``
was written by the build at ``ef8d6edaa``, this step's base, at its label 35, through its own
``SqliteMemoryStore`` and never by hand-built SQL; beside it, ``memory-before-requesters.json``
is that build's export of it, written by that code too. It holds eight episodes and one
memory: a hub chat input of the owner's, and one written on the hub's own machine, its
links unread; a line input of the owner's at weak with two joined inputs, one recording
facts and one recording none; a line input holding the owner's message, a forward the owner
sent, a person at none and a sender naming no one, its links unread; a line input of no one;
a task's work, in advance; an event recording an authority of none, and one recording no
facts. The head opens a copy (ADR-0326 §4:2): the label moves, every episode is carried as
§5:9 says and every other value kept, and each reads back through the store.

**The synthetic file, extra coverage.** The test also makes a file: it writes five episodes
and one memory with this build's own store, then rewrites each episode's stored JSON into the
shape the previous release wrote, by hand and out of band, and sets the label back to 35.
The hand-written shape is the release's: a processing record holding ``facts`` (a
``WorkFacts``), each joined input holding ``facts``, and each sender, on a trigger and on a
message, holding ``person``, ``level`` and ``links_unread``. The five episodes' facts are,
in order: its senders'
authority, the owner's; the owner's and an unidentified sender's; the owner's in advance;
none; and no facts recorded. One trigger's senders hold the owner, a person at none and a
sender naming no person, as that release could record them; the last two must become one
Unknown, marked unread where either was.

Opened by this build, the file is at 40 (36, then ADR-0418 §6:16's and §8:2's steps by
the label alone, ADR-0417 §6:2's channel items' scores, which carry nothing these
episodes hold, and ADR-0420 §4:7's step by the label alone), and each episode reads back
with the requesters §5:9 gives (the owner; the owner and Unknown; the in-advance person;
Unknown; Unknown) and, as stored JSON, exactly what this build first wrote: the senders
as speakers in the one order, no facts on a joined input, and every other value kept. A
damaged episode is refused and the open rolled back, the label and every row as they were
(§4:3, §5:1).
"""

from __future__ import annotations

import contextlib
import copy
import json
import shutil
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    AuthorityKind,
    ChannelContext,
    ChannelIdentity,
    EpisodeProcessingRecord,
    EpisodicMemory,
    InputSender,
    JoinedInput,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    Provenance,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    Say,
    Speaker,
    Sureness,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    said_score,
    scores_together,
)
from ai_assistant.memory._requesters_upgrade import requesters_record
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import ASSISTANTS_WORDS, OWNERS_WORDS
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS, message_score

pytestmark = pytest.mark.integration

_NOW: Final = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 35
#: The label the file is at once opened: ADR-0418 §5:9's step takes it to 36, §6:16's and
#: §8:2's steps, each by the label alone, on to 38, and ADR-0417 §6:2's channel items'
#: scores on to 39, and ADR-0420 §4:7's step, by the label alone, on to 40, and ADR-0458
#: §7:7's, by the label alone, on to 41 (ADR-0326 §4:5's chain).
_AFTER: Final = 41

_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:424242")
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
_SCHEDULE: Final = ChannelIdentity(channel_type="task_scheduler", instance_id="schedule")
_EVENT: Final = ChannelIdentity(channel_type="informational_event", instance_id="calendar")

_OWNER: Final = InputSender(speaker=OWNER_PERSON_ID)
_UNKNOWN: Final = InputSender(speaker=UNKNOWN)
_UNKNOWN_UNREAD: Final = InputSender(speaker=UNKNOWN, links_unread=True)

_FOR_THE_OWNER: Final = WorkFor.for_person(OWNER_PERSON_ID)


def _old_sender(person: str | None, level: str, *, unread: bool = False) -> dict[str, Any]:
    """A sender as the previous release stored one: a person, a level and the mark."""
    return {"person": person, "level": level, "links_unread": unread}


def _old_facts(authority: WorkAuthority, level: Sureness) -> dict[str, Any]:
    """Facts as the previous release stored them on a record or a joined input."""
    facts = WorkFacts(for_whom=_FOR_THE_OWNER, authority=authority, level=level)
    return facts.model_dump(mode="json")


def _message(text: str, sender: InputSender, say: Say, level: Sureness) -> RecordedInputMessage:
    return RecordedInputMessage(
        text=text, sent_at=_NOW, sender=sender, score=said_score(say, level)
    )


def _trigger(
    channel: ChannelIdentity,
    *,
    senders: tuple[InputSender, ...] = (),
    messages: tuple[RecordedInputMessage, ...] = (),
    parties: Any = OWNERS_WORDS,
    score: Any = None,
) -> RecordedChannelTrigger:
    held = score
    if held is None:
        held = said_score(OWNERS_SAY, LOWERS_NOTHING)
        for one in messages:
            held = scores_together(held, one.score)
    return RecordedChannelTrigger(
        target=channel,
        channel=channel,
        payload=RecordedTextInput(text="book the table"),
        context=ChannelContext(),
        reply=None,
        parties=parties,
        messages=messages,
        senders=senders,
        score=held,
    )


def _episode(
    name: str,
    trigger: RecordedChannelTrigger,
    requesters: tuple[Speaker, ...],
    joined: tuple[JoinedInput, ...] = (),
) -> EpisodicMemory:
    # The episode's score holds every stamp of its inputs', as its writes take them in.
    score = message_score(
        home=RecordHome.owners(),
        placement=Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_NOW),
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )
    for part in (trigger.score, *(one.score for one in joined)):
        score = scores_together(score, part)
    return EpisodicMemory(
        score=score,
        id=f"activation:{name}",
        # An open episode, as the admission write leaves one: it carries no content yet.
        content="",
        occurred_at=_NOW,
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_NOW),
        processing_record=EpisodeProcessingRecord(
            activation_id=name,
            started_at=_NOW,
            trigger=trigger,
            requesters=requesters,
            joined=joined,
        ),
    )


#: The joined input of the mixed work: the owner, at weak.
_JOINED: Final = JoinedInput(
    joined_at=_NOW,
    channel=_LINE,
    messages=(_message("and for four", _OWNER, Say.owner(), Sureness.WEAK),),
    score=said_score(Say.owner(), Sureness.WEAK),
)

#: The mixed work's messages: the owner's; a person the release held at none; and a
#: sender it could name no person for, its links unread.
_MIXED_MESSAGES: Final = (
    _message("book it", _OWNER, Say.owner(), Sureness.NORMAL),
    _message("me too", _UNKNOWN, Say.a_stranger(), Sureness.NONE),
    _message("and me", _UNKNOWN_UNREAD, Say.a_stranger(), Sureness.NONE),
)


#: Each episode as this build writes it, the requesters the step must give it, and how the
#: previous release stored its facts and senders: the record's facts (``None`` for none
#: recorded), the trigger's senders, each trigger message's sender and each joined input's
#: facts and messages' senders.
_CASES: Final[dict[str, dict[str, Any]]] = {
    "owners": {
        "episode": _episode(
            "owners", _trigger(_CHAT, senders=(_OWNER,)), requesters=(OWNER_PERSON_ID,)
        ),
        "requesters": (OWNER_PERSON_ID,),
        "facts": _old_facts(
            WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,)),
            Sureness.NORMAL,
        ),
        "senders": [_old_sender(OWNER_PERSON_ID, "normal")],
        "messages": [],
        "joined": [],
    },
    "mixed": {
        "episode": _episode(
            "mixed",
            _trigger(
                _LINE,
                senders=(_OWNER, _UNKNOWN_UNREAD),
                messages=_MIXED_MESSAGES,
                parties=None,
            ),
            requesters=(OWNER_PERSON_ID, UNKNOWN),
            joined=(_JOINED,),
        ),
        "requesters": (OWNER_PERSON_ID, UNKNOWN),
        "facts": _old_facts(
            WorkAuthority(
                kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,), unidentified=True
            ),
            Sureness.NONE,
        ),
        # The release held a person at none and a sender naming no one apart: the step
        # makes them one Unknown, marked unread where either was.
        "senders": [
            _old_sender(OWNER_PERSON_ID, "normal"),
            _old_sender("person:guest", "none"),
            _old_sender(None, "none", unread=True),
        ],
        "messages": [
            _old_sender(OWNER_PERSON_ID, "normal"),
            _old_sender("person:guest", "none"),
            _old_sender(None, "none", unread=True),
        ],
        "joined": [
            {
                "facts": _old_facts(
                    WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,)),
                    Sureness.WEAK,
                ),
                "messages": [_old_sender(OWNER_PERSON_ID, "weak")],
            }
        ],
    },
    "in-advance": {
        "episode": _episode(
            "in-advance",
            _trigger(_SCHEDULE, parties=ASSISTANTS_WORDS),
            requesters=(OWNER_PERSON_ID,),
        ),
        "requesters": (OWNER_PERSON_ID,),
        "facts": _old_facts(
            WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)),
            Sureness.NORMAL,
        ),
        "senders": [],
        "messages": [],
        "joined": [],
    },
    "none": {
        "episode": _episode(
            "none",
            _trigger(_EVENT, parties=(), score=said_score(Say.a_stranger(), Sureness.NONE)),
            requesters=(UNKNOWN,),
        ),
        "requesters": (UNKNOWN,),
        "facts": _old_facts(WorkAuthority.none(), Sureness.NONE),
        "senders": [],
        "messages": [],
        "joined": [],
    },
    "absent": {
        "episode": _episode(
            "absent",
            _trigger(_EVENT, parties=(), score=said_score(Say.a_stranger(), Sureness.NONE)),
            requesters=(UNKNOWN,),
        ),
        "requesters": (UNKNOWN,),
        "facts": None,
        "senders": [],
        "messages": [],
        "joined": [],
    },
}

#: A memory, no episode: the step leaves its row exactly as it was.
_MEMORY_ID: Final = "mem-kept"


def _store(path: Path) -> SqliteMemoryStore:
    return SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=path,
        embedder=HashingEmbedder(dimensions=8),
        now=lambda: _NOW,
    )


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _rows(path: Path) -> dict[str, tuple[Any, ...]]:
    """Every record's row by id, read out of band."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        cursor = conn.execute("SELECT * FROM records ORDER BY rowid")
        names = [column[0] for column in cursor.description]
        index = names.index("id")
        return {str(row[index]): tuple(row) for row in cursor.fetchall()}


def _data_index(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        cursor = conn.execute("SELECT * FROM records LIMIT 0")
        return [column[0] for column in cursor.description].index("data")


def _as_read(rows: dict[str, tuple[Any, ...]], data: int) -> dict[str, tuple[Any, ...]]:
    """Each row with its stored JSON decoded, so a value is compared and not a key order."""
    return {
        key: (*row[:data], json.loads(row[data]), *row[data + 1 :]) for key, row in rows.items()
    }


def _old_shape(stored: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    """``stored``, an episode as this build wrote it, as the previous release wrote it."""
    held = copy.deepcopy(stored)
    processing = held["processing_record"]
    processing.pop("requesters")
    if case["facts"] is not None:
        processing["facts"] = case["facts"]
    trigger = processing["trigger"]
    trigger["senders"] = case["senders"]
    for message, sender in zip(trigger.get("messages", []), case["messages"], strict=True):
        message["sender"] = sender
    for one, old in zip(processing.get("joined", []), case["joined"], strict=True):
        one["facts"] = old["facts"]
        for message, sender in zip(one["messages"], old["messages"], strict=True):
            message["sender"] = sender
    return held


async def _written(path: Path) -> None:
    """This build's store, holding the five episodes and the memory."""
    store = _store(path)
    try:
        for case in _CASES.values():
            await store.add(case["episode"])
        await store.add(memory(_MEMORY_ID, "The bins go out on Tuesday.", score=OWNERS_STAMPS))
    finally:
        store.close()


def _stepped_back(path: Path) -> None:
    """Rewrite each episode into the previous release's shape and the label to 35."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        for name, case in _CASES.items():
            record_id = f"activation:{name}"
            (data,) = conn.execute("SELECT data FROM records WHERE id = ?", (record_id,)).fetchone()
            old = _old_shape(json.loads(data), case)
            conn.execute(
                "UPDATE records SET data = ? WHERE id = ?",
                (json.dumps(old, separators=(",", ":")), record_id),
            )
        conn.execute("UPDATE episode_record_format SET version = ?", (_BEFORE,))
        conn.commit()


@pytest.fixture
async def files(tmp_path: Path) -> tuple[Path, dict[str, tuple[Any, ...]]]:
    """The label-35 file, and every row as this build first wrote it."""
    path = tmp_path / "memory.db"
    await _written(path)
    path.chmod(0o600)
    written = _rows(path)
    _stepped_back(path)
    return path, written


def test_the_file_holds_the_previous_releases_shape(
    files: tuple[Path, dict[str, tuple[Any, ...]]],
) -> None:
    """The file is at 35, each episode holding facts and old senders and no requesters."""
    path, _ = files
    assert _label(path) == _BEFORE
    data = _data_index(path)
    rows = _rows(path)
    for name, case in _CASES.items():
        processing = json.loads(rows[f"activation:{name}"][data])["processing_record"]
        assert "requesters" not in processing
        assert processing.get("facts") == case["facts"]
        assert processing["trigger"]["senders"] == case["senders"]
        for one in processing.get("joined", []):
            assert "facts" in one


async def test_every_episode_is_carried_to_its_requesters_and_kept_otherwise(
    files: tuple[Path, dict[str, tuple[Any, ...]]],
) -> None:
    """ADR-0418 §5:9, ADR-0326 §4:4: at 36, each episode's requesters as §5:9 gives them,
    its joined inputs holding no facts, its senders as speakers in the one order, and every
    other value of every row as this build first wrote it; the memory untouched."""
    path, written = files
    data = _data_index(path)
    before = _rows(path)

    _store(path).close()

    assert _label(path) == _AFTER
    after = _rows(path)
    assert _as_read(after, data) == _as_read(written, data)
    # The memory's row is not rewritten: byte for byte as it was.
    assert after[_MEMORY_ID] == before[_MEMORY_ID]
    for name in _CASES:
        processing = json.loads(after[f"activation:{name}"][data])["processing_record"]
        assert "facts" not in processing
        for one in processing.get("joined", []):
            assert "facts" not in one
    mixed = json.loads(after["activation:mixed"][data])["processing_record"]["trigger"]
    assert mixed["senders"] == [
        {"speaker": OWNER_PERSON_ID, "links_unread": False},
        {"speaker": "unknown", "links_unread": True},
    ]


async def test_each_episode_reads_back_with_its_requesters(
    files: tuple[Path, dict[str, tuple[Any, ...]]],
) -> None:
    """§5:9 read through the store: the owner; the owner and Unknown; the in-advance
    person; Unknown; Unknown. The mixed work's trigger holds the owner and one Unknown,
    marked unread; its joined input still holds its message's sender, the owner."""
    path, _ = files
    store = _store(path)
    try:
        for name, case in _CASES.items():
            record = await store.get(f"activation:{name}")
            assert isinstance(record, EpisodicMemory)
            assert record.processing_record is not None
            assert record.processing_record.requesters == case["requesters"], name
        mixed = await store.get("activation:mixed")
        assert isinstance(mixed, EpisodicMemory)
        assert mixed.processing_record is not None
        assert mixed.processing_record.trigger.senders == (_OWNER, _UNKNOWN_UNREAD)
        assert mixed.processing_record.joined[0].senders == (_OWNER,)
    finally:
        store.close()


async def test_the_upgraded_file_reopens_as_it_is(
    files: tuple[Path, dict[str, tuple[Any, ...]]],
) -> None:
    """The step is taken once: a second open at 36 rewrites nothing."""
    path, _ = files
    _store(path).close()
    upgraded = _rows(path)

    _store(path).close()

    assert _rows(path) == upgraded
    assert _label(path) == _AFTER


@pytest.mark.parametrize(
    "damage",
    [
        {"facts": {"authority": 5}},
        {"facts": {"authority": {"kind": "senders", "persons": [7]}}},
        {"trigger": {"senders": "everyone"}},
        {"joined": "several"},
    ],
    ids=["facts-no-authority", "persons-not-text", "senders-not-a-list", "joined-not-a-list"],
)
async def test_a_damaged_episode_is_refused_and_the_open_rolled_back(
    files: tuple[Path, dict[str, tuple[Any, ...]]], damage: dict[str, Any]
) -> None:
    """ADR-0326 §5:1, §4:3: refused as damage, and the file left exactly as it was found,
    its label 35 and every row as it was, the rows the step had already rewritten too."""
    path, _ = files
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (data,) = conn.execute("SELECT data FROM records WHERE id = 'activation:mixed'").fetchone()
        record = json.loads(data)
        processing = record["processing_record"]
        for key, value in damage.items():
            if key == "trigger":
                processing["trigger"].update(value)
            else:
                processing[key] = value
        conn.execute(
            "UPDATE records SET data = ? WHERE id = 'activation:mixed'",
            (json.dumps(record, separators=(",", ":")),),
        )
        conn.commit()
    before = _rows(path)

    with pytest.raises(MemoryStoreError):
        _store(path)

    assert _label(path) == _BEFORE
    assert _rows(path) == before


def test_a_record_that_is_no_episode_is_left_untouched() -> None:
    """``requesters_record`` converts an episode alone: any other record comes back as it
    was, the same object, unchanged."""
    record: dict[str, Any] = {
        "id": "mem-kept",
        "kind": "memory",
        "content": "The bins go out on Tuesday.",
        "facts": {"authority": {"kind": "none"}},
        "sender": {"person": OWNER_PERSON_ID, "level": "normal"},
    }
    kept = copy.deepcopy(record)

    assert requesters_record(record) is record
    assert record == kept


# --- the file the previous release wrote (ADR-0326 §4:2) -----------------------------------

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "memory-before-requesters.db"
_BASE_READ_BACK: Final = _LEGACY / "memory-before-requesters.json"


def _speaker(speaker: str, *, unread: bool = False) -> dict[str, Any]:
    """A sender as this build stores one."""
    return {"speaker": speaker, "links_unread": unread}


_O: Final = _speaker(OWNER_PERSON_ID)
_U: Final = _speaker("unknown")
_U_UNREAD: Final = _speaker("unknown", unread=True)

#: Each episode the base wrote, by name: the requesters §5:9 gives it; its trigger's
#: senders, each trigger message's sender and each joined input's messages' senders, as
#: the step leaves them; and the facts derived from them and the record's scores (§5:7)
#: as they started.
_BASE_CASES: Final[dict[str, dict[str, Any]]] = {
    "hub-chat-owner": {
        "requesters": [OWNER_PERSON_ID],
        "senders": [_O],
        "messages": [],
        "joined": [],
    },
    "hub-chat-owner-unread": {
        "requesters": [OWNER_PERSON_ID],
        "senders": [_speaker(OWNER_PERSON_ID, unread=True)],
        "messages": [],
        "joined": [],
    },
    "line-owner-weak": {
        "requesters": [OWNER_PERSON_ID],
        "senders": [_O],
        "messages": [_O],
        "joined": [[_O], [_O]],
    },
    # The person at none and the sender naming no one become one Unknown, unread where
    # either was; the forward's sender is the owner who sent it.
    "line-mixed": {
        "requesters": [OWNER_PERSON_ID, "unknown"],
        "senders": [_O, _U_UNREAD],
        "messages": [_O, _O, _U, _U_UNREAD],
        "joined": [],
    },
    "line-no-one": {
        "requesters": ["unknown"],
        "senders": [_U],
        "messages": [_U],
        "joined": [],
    },
    "task-in-advance": {
        "requesters": [OWNER_PERSON_ID],
        "senders": [],
        "messages": [],
        "joined": [],
    },
    "event-none": {"requesters": ["unknown"], "senders": [], "messages": [], "joined": []},
    "event-no-facts": {"requesters": ["unknown"], "senders": [], "messages": [], "joined": []},
}

_BASE_MEMORY: Final = "mem-kept"


def _expected(stored: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    """An episode the base wrote, as §5:9 carries it, from this test's own table."""
    held = copy.deepcopy(stored)
    processing = held["processing_record"]
    processing.pop("facts", None)
    processing["requesters"] = case["requesters"]
    trigger = processing["trigger"]
    trigger["senders"] = case["senders"]
    for message, sender in zip(trigger.get("messages", []), case["messages"], strict=True):
        message["sender"] = sender
    for one, senders in zip(processing.get("joined", []), case["joined"], strict=True):
        one.pop("facts", None)
        for message, sender in zip(one["messages"], senders, strict=True):
            message["sender"] = sender
    return held


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "memory.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 35, and each episode holding facts
    (or none recorded) and senders as that release stored them, no requesters."""
    read_back = json.loads(_BASE_READ_BACK.read_text())
    assert read_back["written_by"] == "ef8d6edaa"
    assert _label(_BASE_FILE) == _BEFORE
    data = _data_index(_BASE_FILE)
    rows = _rows(_BASE_FILE)
    exported = {one["id"]: one for one in read_back["export"]}
    assert (
        set(rows)
        == set(exported)
        == {f"activation:{name}" for name in _BASE_CASES} | {_BASE_MEMORY}
    )
    for name in _BASE_CASES:
        processing = json.loads(rows[f"activation:{name}"][data])["processing_record"]
        assert "requesters" not in processing
        assert processing.get("facts") == exported[f"activation:{name}"]["processing_record"].get(
            "facts"
        )
        for sender in processing["trigger"]["senders"]:
            assert set(sender) == {"person", "level", "links_unread"}
    joined = json.loads(rows["activation:line-owner-weak"][data])["processing_record"]["joined"]
    assert [one.get("facts") is None for one in joined] == [False, True]


async def test_the_base_file_is_carried_to_its_requesters_and_kept_otherwise(
    base_file: Path,
) -> None:
    """ADR-0418 §5:9, ADR-0326 §4:2, §4:4: at 36, each episode the base wrote holds the
    requesters its facts name, no facts on it or a joined input, its senders as speakers
    in the one order, and every other value as the base wrote it; the memory's row byte for
    byte as it was."""
    data = _data_index(base_file)
    before = _rows(base_file)

    _store(base_file).close()

    assert _label(base_file) == _AFTER
    after = _rows(base_file)
    assert set(after) == set(before)
    assert after[_BASE_MEMORY] == before[_BASE_MEMORY]
    for name, case in _BASE_CASES.items():
        key = f"activation:{name}"
        assert after[key][:data] == before[key][:data], name
        assert after[key][data + 1 :] == before[key][data + 1 :], name
        assert json.loads(after[key][data]) == _expected(json.loads(before[key][data]), case), name


async def test_the_base_file_reads_back_with_what_its_requesters_derive(
    base_file: Path,
) -> None:
    """§5:7 read through the store: every record the base wrote reads back through this
    build's model, each episode with its requesters and senders, and facts derived from
    them and its scores. Each derived fact is the base's recorded fact, save an event's: an
    authority of none and no facts recorded both carry to Unknown (§5:9), which the
    derivation reads as an unidentified sender's, at none (ADR-0418 §5's derivations;
    ADR-0440)."""
    read_back = json.loads(_BASE_READ_BACK.read_text())
    recorded = {
        one["id"]: (one.get("processing_record") or {}).get("facts") for one in read_back["export"]
    }
    unknowns = WorkFacts(
        for_whom=_FOR_THE_OWNER,
        authority=WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True),
        level=Sureness.NONE,
    )
    store = _store(base_file)
    try:
        exported = await store.export()
        assert {one.id for one in exported} == set(recorded)
        for name, case in _BASE_CASES.items():
            record = await store.get(f"activation:{name}")
            assert isinstance(record, EpisodicMemory)
            processing = record.processing_record
            assert processing is not None
            assert processing.model_dump(mode="json")["requesters"] == case["requesters"], name
            assert [one.model_dump(mode="json") for one in processing.trigger.senders] == case[
                "senders"
            ], name
            base = recorded[f"activation:{name}"]
            if name.startswith("event-"):
                assert processing.facts == unknowns, name
            else:
                assert processing.facts == WorkFacts.model_validate(base), name
        weak = await store.get("activation:line-owner-weak")
        assert isinstance(weak, EpisodicMemory)
        assert weak.processing_record is not None
        assert weak.processing_record.facts_now.level is Sureness.WEAK
        assert [one.senders for one in weak.processing_record.joined] == [(_OWNER,), (_OWNER,)]
    finally:
        store.close()


def test_the_base_file_reopens_as_it_is(base_file: Path) -> None:
    """The step is taken once: a second open at 36 rewrites nothing."""
    _store(base_file).close()
    upgraded = _rows(base_file)

    _store(base_file).close()

    assert _rows(base_file) == upgraded


type _Damage = Callable[[dict[str, Any]], None]


def _set(where: Callable[[dict[str, Any]], dict[str, Any]], key: str, value: object) -> _Damage:
    def damage(processing: dict[str, Any]) -> None:
        held = where(processing)
        if value is _MISSING:
            held.pop(key)
        else:
            held[key] = value

    return damage


_MISSING: Final = object()


def _object(value: object) -> dict[str, Any]:
    assert isinstance(value, dict)
    return value


def _trigger_sender(processing: dict[str, Any]) -> dict[str, Any]:
    return _object(processing["trigger"]["senders"][0])


def _message_sender(processing: dict[str, Any]) -> dict[str, Any]:
    return _object(processing["trigger"]["messages"][0]["sender"])


def _authority(processing: dict[str, Any]) -> dict[str, Any]:
    return _object(processing["facts"]["authority"])


def _facts(processing: dict[str, Any]) -> dict[str, Any]:
    return _object(processing["facts"])


#: Each malformed field, on an episode the base wrote: by the episode's name, what it
#: changes in its processing record.
_MALFORMED: Final[dict[str, tuple[str, _Damage]]] = {
    "sender-level-a-list": ("line-mixed", _set(_trigger_sender, "level", [])),
    "sender-level-no-level": ("line-mixed", _set(_trigger_sender, "level", "invalid-level")),
    "sender-level-confirmed": ("line-mixed", _set(_trigger_sender, "level", "confirmed")),
    "sender-level-missing": ("line-mixed", _set(_trigger_sender, "level", _MISSING)),
    "sender-person-a-list": ("line-mixed", _set(_trigger_sender, "person", [])),
    "sender-person-blank": ("line-mixed", _set(_trigger_sender, "person", "")),
    "sender-person-a-group": ("hub-chat-owner", _set(_trigger_sender, "person", "group:family")),
    "sender-person-no-scheme": ("hub-chat-owner", _set(_trigger_sender, "person", "someone")),
    "sender-person-unencodable": ("hub-chat-owner", _set(_trigger_sender, "person", "\ud800")),
    "message-sender-a-group": ("line-mixed", _set(_message_sender, "person", "group:family")),
    "persons-a-group": ("hub-chat-owner", _set(_authority, "persons", ["group:family"])),
    "persons-no-scheme": ("hub-chat-owner", _set(_authority, "persons", ["someone"])),
    "sender-no-person-above-none": (
        "line-no-one",
        _set(_trigger_sender, "level", "normal"),
    ),
    "sender-unread-not-a-bool": ("line-mixed", _set(_trigger_sender, "links_unread", "yes")),
    "sender-unread-naming-a-guest": (
        "line-mixed",
        _set(_trigger_sender, "links_unread", True),
    ),
    "sender-another-field": ("line-mixed", _set(_trigger_sender, "speaker", "unknown")),
    "message-sender-level-a-list": ("line-mixed", _set(_message_sender, "level", [])),
    "message-sender-no-level": ("line-mixed", _set(_message_sender, "level", "loud")),
    "kind-a-list": ("line-mixed", _set(_authority, "kind", [])),
    "kind-no-kind": ("line-mixed", _set(_authority, "kind", "robot")),
    "kind-missing": ("line-mixed", _set(_authority, "kind", _MISSING)),
    "persons-twice": (
        "line-mixed",
        _set(_authority, "persons", [OWNER_PERSON_ID, OWNER_PERSON_ID]),
    ),
    "persons-out-of-order": (
        "line-mixed",
        _set(_authority, "persons", [OWNER_PERSON_ID, "person:a"]),
    ),
    "unidentified-not-a-bool": ("line-mixed", _set(_authority, "unidentified", "yes")),
    "authority-another-field": ("line-mixed", _set(_authority, "requesters", [])),
    "facts-level-a-list": ("line-mixed", _set(_facts, "level", [])),
    "facts-level-no-level": ("line-mixed", _set(_facts, "level", "invalid-level")),
    "unidentified-above-none": ("line-mixed", _set(_facts, "level", "normal")),
    "identified-at-none": ("hub-chat-owner", _set(_facts, "level", "none")),
    "none-naming-someone": (
        "event-none",
        _set(_authority, "persons", [OWNER_PERSON_ID]),
    ),
    "in-advance-naming-two": (
        "task-in-advance",
        _set(_authority, "persons", [OWNER_PERSON_ID, "person:other"]),
    ),
    "senders-naming-no-one": ("line-no-one", _set(_authority, "unidentified", False)),
    "joined-facts-no-kind": (
        "line-owner-weak",
        lambda processing: processing["joined"][0]["facts"]["authority"].update(kind="robot"),
    ),
    "joined-message-sender-level-a-list": (
        "line-owner-weak",
        lambda processing: processing["joined"][1]["messages"][0]["sender"].update(level=[]),
    ),
}


@pytest.mark.parametrize("case", sorted(_MALFORMED))
def test_a_malformed_field_in_the_base_file_is_refused_and_the_open_rolled_back(
    base_file: Path, case: str
) -> None:
    """ADR-0326 §5:1, §4:3: an episode whose sender or facts are not of the types, the
    values or the pairings the release before ADR-0418 §5 wrote is refused as damage, a
    ``MemoryStoreError`` and never another error, and the file left exactly as it was
    found, its label 35, the episodes the step had already rewritten too."""
    name, damage = _MALFORMED[case]
    record_id = f"activation:{name}"
    with contextlib.closing(sqlite3.connect(base_file)) as conn:
        (data,) = conn.execute("SELECT data FROM records WHERE id = ?", (record_id,)).fetchone()
        record = json.loads(data)
        damage(record["processing_record"])
        conn.execute(
            "UPDATE records SET data = ? WHERE id = ?",
            (json.dumps(record, separators=(",", ":")), record_id),
        )
        conn.commit()
    before = _rows(base_file)

    with pytest.raises(MemoryStoreError):
        _store(base_file)

    assert _label(base_file) == _BEFORE
    assert _rows(base_file) == before
