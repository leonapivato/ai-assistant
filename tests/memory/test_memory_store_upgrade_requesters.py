"""ADR-0326 §4:2's test, for ADR-0418 §5:9: the memory store's step from 35 to 36.

The step (``ai_assistant.memory._requesters_upgrade``, run by ``SqliteMemoryStore``'s
open) carries every episode a file at label 35 holds to §5's shape: each processing
record's facts become its requesters, each joined input's facts go with no successor,
and each stored sender becomes its speaker; every other byte is kept (ADR-0326 §4:4).

**How the label-35 file is made.** No file the previous release wrote is kept for this
step, so the test makes one: it writes five episodes and one memory with this build's own
store, then rewrites each episode's stored JSON into the shape the previous release
wrote, by hand and out of band, and sets the label back to 35. The hand-written shape is
the release's: a processing record holding ``facts`` (a ``WorkFacts``), each joined input
holding ``facts``, and each sender, on a trigger and on a message, holding ``person``,
``level`` and ``links_unread``. The five episodes' facts are, in order: its senders'
authority, the owner's; the owner's and an unidentified sender's; the owner's in advance;
none; and no facts recorded. One trigger's senders hold the owner, a person at none and a
sender naming no person, as that release could record them; the last two must become one
Unknown, marked unread where either was.

Opened by this build, the file is at 36, and each episode reads back with the requesters
§5:9 gives (the owner; the owner and Unknown; the in-advance person; Unknown; Unknown)
and, as stored JSON, exactly what this build first wrote: the senders as speakers in the
one order, no facts on a joined input, and every other value kept. A damaged episode is
refused and the open rolled back, the label and every row as they were (§4:3, §5:1).
"""

from __future__ import annotations

import contextlib
import copy
import json
import sqlite3
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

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

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.integration

_NOW: Final = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = 35
_AFTER: Final = 36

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
