"""ADR-0326 §4:2's test, for ADR-0401's step under ADR-0409 §5: a memory file the live build wrote.

``tests/memory/legacy/memory-before-adr-0401.db`` was written by released builds' own
``SqliteMemoryStore`` at the label ``32``, never by hand-built SQL, with an eight-dimension
hashing embedder and invented data. It starts from a copy of ``memory-before-adr-0395.db``,
which the build at ``8424e7e1e`` upgraded to ``32``, and that build added through its public
``add``: an episode whose owner's input came at normal and which a counting work stored
weak; an input recorded at none; an approval's outcome starting its own work, stored at
none; a task's occurrence starting its work, its instruction weak; two episodes with no
processing record, an external source's and an observed one, each stored weak; and a memory
stored at normal. The live build, ``65820ac1b``, whose ``memory/`` and ``core/`` are those
of ``8424e7e1e`` byte for byte, then added through its own ``add`` what it folds the old
way: the owner's message beside a forward in one input, and in a joined input, each stored
at ``none`` with a stranger, as the lowest of every message's level; an unidentified
sender's input, anyone's voice alone; and a memory a stranger's work learnt, anyone's voice
alone. Beside it, ``memory-before-adr-0401.json`` is what the live build read back, written
by that code too.

The head opens a copy and steps it in place (ADR-0401 §3:1, ADR-0407 §11 as ADR-0409 §5
replaces it, at the same label, ADR-0409 §6:1): it refuses nothing (ADR-0326 §5:1), drops
nothing (§4:4), and reads every record back through its validators as the live build did,
save the say and level of each record, input and message. A message naming a person is
that person at normal, and one ADR-0395's upgrade gave the owner's say where no person was
established for its words anyone's at none (ADR-0409 §5:2); an input that records messages
is folded again from them by ADR-0407 §5:2, which is what makes the old-folded inputs
readable at all, and one that records none names its people at normal (§5:3); a memory is
its home's people's at normal (ADR-0407 §11:1); an episode its home's people at normal
taken with its own inputs' (ADR-0409 §5:4). So no text naming a person is left below
normal: an approval's and a task's episode, two of the kinds #3948 found weak, are the
owner at normal. No mark moves. One log event gives the counts (ADR-0407 §11:4). The live
build, which serves 12 to 32, refuses the stepped file (ADR-0326 §5:3).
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
from pydantic import ValidationError

from ai_assistant.core.errors import IncompatibleStateError, MemoryStoreError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    EpisodicMemory,
    JoinedInput,
    Memory,
    RecordedChannelTrigger,
    Say,
    SightMode,
    Sureness,
)
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory._episode_format import (
    MEMORY_RECORD_FORMAT,
    MEMORY_RECORD_FORMATS,
    SAID_RECORD_FORMAT,
    VOICES_RECORD_FORMAT,
    inspect_existing,
)
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "memory-before-adr-0401.db"
_READ_BACK: Final = _LEGACY / "memory-before-adr-0401.json"

#: The instant the head opens the file at.
_NOW: Final = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)

_OWNER: Final = {"people": ["person:owner"], "stranger": False}
_STRANGER: Final = {"people": [], "stranger": True}
_BOTH: Final = {"people": ["person:owner"], "stranger": True}

_NORMAL: Final = Sureness.NORMAL.value
_WEAK: Final = Sureness.WEAK.value
_NONE: Final = Sureness.NONE.value
_SURE: Final = "lowers_nothing"

type _Said = tuple[dict[str, Any], str]

#: Each record's own say and level as the live build stored them, and as the step gives them.
_VOICES: Final[dict[str, tuple[_Said, _Said]]] = {
    # The owner's own input, lowering nothing: the home's people at normal.
    "activation:own": ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    "activation:chat": ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    "activation:open": ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    # Weak by the old marks alone: normal.
    "activation:external": ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    "activation:noted": ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    # A forward ADR-0395's upgrade gave the owner's say at weak: the forward anyone's at
    # none, so the owner at normal with anyone's voice, as its arrival would be.
    "activation:forward": ((_OWNER, _WEAK), (_BOTH, _NORMAL)),
    "activation:joined": ((_OWNER, _WEAK), (_BOTH, _NORMAL)),
    # Its input recorded at normal, stored weak by a counting work: normal.
    "activation:owner-normal": ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    # An outside party's message off the hub chat, stored naming the owner at none:
    # anyone's at none, and the episode its home's people with anyone's voice.
    "activation:stranger": ((_OWNER, _NONE), (_BOTH, _NORMAL)),
    # Started by an approval's outcome recorded at none, and by a task's occurrence whose
    # instruction is weak: each input names its people at normal (ADR-0409 §5:3), so the
    # episode is the owner at normal (#3948's two records of the kind).
    "activation:approval": ((_OWNER, _NONE), (_OWNER, _NORMAL)),
    "activation:task": ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    # No processing record: the home's people at normal, whatever the provenance.
    "episode:external": ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    "episode:observed": ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    # The owner's message beside a forward, folded the old way to none: the owner at
    # normal with anyone's voice, the input's and the episode's.
    "activation:mixed": ((_BOTH, _NONE), (_BOTH, _NORMAL)),
    "activation:joined-mixed": ((_BOTH, _NONE), (_BOTH, _NORMAL)),
    # An unidentified sender's input keeps anyone's voice; the episode adds its home's people.
    "activation:unknown": ((_STRANGER, _NONE), (_BOTH, _NORMAL)),
    # A memory, whatever its supports, marks, say or level: the home's people at normal.
    "mem-own": ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    "mem-outside": ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    "mem-normal": ((_OWNER, _NORMAL), (_OWNER, _NORMAL)),
    "mem-stranger": ((_STRANGER, _NONE), (_OWNER, _NORMAL)),
}

#: Each input the step changes (ADR-0409 §5:3): its episode, its place (``-1`` the trigger,
#: else the joined input's index), and its say and level before and after. Every other
#: input already held what the step gives it.
_INPUTS: Final[dict[tuple[str, int], tuple[_Said, _Said]]] = {
    # Each recording no messages: its people at normal.
    ("activation:approval", -1): ((_OWNER, _NONE), (_OWNER, _NORMAL)),
    ("activation:chat", -1): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:task", -1): ((_OWNER, _WEAK), (_OWNER, _NORMAL)),
    # Each folded again from its messages.
    ("activation:own", -1): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:open", -1): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:external", -1): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:noted", -1): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:joined", -1): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:mixed", -1): ((_BOTH, _NONE), (_BOTH, _NORMAL)),
    ("activation:joined-mixed", 0): ((_BOTH, _NONE), (_BOTH, _NORMAL)),
    ("activation:forward", -1): ((_OWNER, _WEAK), (_BOTH, _NORMAL)),
    ("activation:joined", 0): ((_OWNER, _WEAK), (_STRANGER, _NONE)),
    ("activation:stranger", -1): ((_OWNER, _NONE), (_STRANGER, _NONE)),
}

#: Each message the step changes (ADR-0409 §5:1, §5:2): its episode, its input's place, its
#: index, and its say and level before and after. The owner's own message at normal; a
#: forward, and an outside party's message off the hub chat, each stored by ADR-0395's
#: upgrade naming the owner, anyone's at none. Every other already held what it is given.
_MESSAGES: Final[dict[tuple[str, int, int], tuple[_Said, _Said]]] = {
    ("activation:own", -1, 0): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:open", -1, 0): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:external", -1, 0): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:noted", -1, 0): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:joined", -1, 0): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:forward", -1, 0): ((_OWNER, _SURE), (_OWNER, _NORMAL)),
    ("activation:forward", -1, 1): ((_OWNER, _WEAK), (_STRANGER, _NONE)),
    ("activation:joined", 0, 0): ((_OWNER, _WEAK), (_STRANGER, _NONE)),
    ("activation:stranger", -1, 0): ((_OWNER, _NONE), (_STRANGER, _NONE)),
}


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the live build wrote, so the fixture itself never changes."""
    target = tmp_path / "memory.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqliteMemoryStore:
    return SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=path,
        embedder=HashingEmbedder(dimensions=8),
        now=lambda: _NOW,
        sight_mode=SightMode.WITHHOLD,
    )


async def _read_back(path: Path) -> dict[str, Any]:
    store = _open(path)
    try:
        return {record.id: record.model_dump(mode="json") for record in await store.export()}
    finally:
        store.close()


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _rows(path: Path) -> dict[str, tuple[Any, ...]]:
    """Every table's rows, in rowid order, read out of band; ``records`` keyed by id."""
    with sqlite3.connect(path) as conn:
        names = [
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'vec_%' "
                "ORDER BY name"
            )
        ]
        held: dict[str, tuple[Any, ...]] = {
            name: tuple(conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid'))  # noqa: S608 — names read from the file's own catalogue
            for name in names
            if name != "records"
        }
        for row in conn.execute("SELECT * FROM records ORDER BY rowid"):
            held[f"records/{row[1]}"] = tuple(row)
    return held


def _input(record: dict[str, Any], place: int) -> dict[str, Any]:
    processing = record["processing_record"]
    held: dict[str, Any] = processing["trigger"] if place < 0 else processing["joined"][place]
    return held


def _expected(previous: dict[str, Any]) -> dict[str, Any]:
    """What the head reads back: the live build's read-back, with ADR-0409 §5's voices."""
    for key, (_, (say, level)) in _VOICES.items():
        previous[key]["say"], previous[key]["level"] = say, level
    for (key, place), (_, (say, level)) in _INPUTS.items():
        one = _input(previous[key], place)
        one["say"], one["level"] = say, level
    for (key, place, index), (_, (say, level)) in _MESSAGES.items():
        one = _input(previous[key], place)["messages"][index]
        one["say"], one["level"] = say, level
    return previous


def test_the_fixture_is_the_live_builds_file() -> None:
    """The file is at the label ``32``, and its records hold what :data:`_VOICES` names."""
    assert _label(_FIXTURE) == SAID_RECORD_FORMAT == VOICES_RECORD_FORMAT - 1 == 32
    previous = json.loads(_READ_BACK.read_text())
    assert {key: (value["say"], value["level"]) for key, value in previous.items()} == {
        key: before for key, (before, _) in _VOICES.items()
    }
    for (key, place), (before, _) in _INPUTS.items():
        one = _input(previous[key], place)
        assert (one["say"], one["level"]) == before
    for (key, place, index), (before, _) in _MESSAGES.items():
        one = _input(previous[key], place)["messages"][index]
        assert (one["say"], one["level"]) == before


def test_this_build_refuses_an_input_the_live_build_folded_the_old_way() -> None:
    """Why the step folds on the stored record (ADR-0409 §5:3): this build's validator refuses the
    stored inputs, the owner's message at normal beside a forward's at none, stored at none."""
    previous = json.loads(_READ_BACK.read_text())
    with pytest.raises(ValidationError, match=r"its messages. taken together"):
        RecordedChannelTrigger.model_validate(_input(previous["activation:mixed"], -1))
    with pytest.raises(ValidationError, match=r"its messages. taken together"):
        JoinedInput.model_validate(_input(previous["activation:joined-mixed"], 0))


async def test_every_record_reads_back_through_the_validators(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, every mark and message as it was, each input
    folded again, and each text's say and level as ADR-0409 §5 gives them."""
    head = await _read_back(legacy)

    assert _label(legacy) == MEMORY_RECORD_FORMAT
    assert head == _expected(json.loads(_READ_BACK.read_text()))


async def test_an_old_input_holding_the_owners_message_beside_a_forward_reads(
    legacy: Path,
) -> None:
    """ADR-0409 §5:2, §5:3, ADR-0407 §5:2: the owner's message at normal, the forward
    anyone's at none, and the input the owner at normal with anyone's voice."""
    store = _open(legacy)
    try:
        mixed = await store.get("activation:mixed")
        joined = await store.get("activation:joined-mixed")
    finally:
        store.close()

    assert isinstance(mixed, EpisodicMemory)
    assert mixed.processing_record is not None
    trigger = mixed.processing_record.trigger
    assert [(one.say, one.level) for one in trigger.messages] == [
        (Say.owner(), Sureness.NORMAL),
        (Say.a_stranger(), Sureness.NONE),
    ]
    assert (trigger.say, trigger.level) == (Say.owner_with_a_stranger(), Sureness.NORMAL)
    assert (mixed.say, mixed.level) == (Say.owner_with_a_stranger(), Sureness.NORMAL)
    assert isinstance(joined, EpisodicMemory)
    assert joined.processing_record is not None
    (one,) = joined.processing_record.joined
    assert (one.say, one.level) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


async def test_a_forward_the_old_upgrade_gave_the_owners_say_is_anyones_again(
    legacy: Path,
) -> None:
    """ADR-0409 §5:2: ADR-0395's upgrade gave a forward the owner's say at weak; the step
    gives it anyone's voice at none, as its arrival would, the owner's own message the owner
    at normal, and the input and the episode fold again: the owner at normal with anyone's
    voice."""
    store = _open(legacy)
    try:
        held = await store.get("activation:forward")
    finally:
        store.close()

    assert isinstance(held, EpisodicMemory)
    assert held.processing_record is not None
    trigger = held.processing_record.trigger
    own, forward = trigger.messages
    assert forward.forwarded_from is not None
    assert (own.say, own.level) == (Say.owner(), Sureness.NORMAL)
    assert (forward.say, forward.level) == (Say.a_stranger(), Sureness.NONE)
    assert (trigger.say, trigger.level) == (Say.owner_with_a_stranger(), Sureness.NORMAL)
    assert (held.say, held.level) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


async def test_an_unknown_senders_input_keeps_anyones_voice(legacy: Path) -> None:
    """ADR-0409 §5:2 to §5:4: the input and its message stay anyone's at none; the episode
    holds its home's people at normal with anyone's voice."""
    store = _open(legacy)
    try:
        held = await store.get("activation:unknown")
    finally:
        store.close()

    assert isinstance(held, EpisodicMemory)
    assert held.processing_record is not None
    trigger = held.processing_record.trigger
    assert (trigger.say, trigger.level) == (Say.a_stranger(), Sureness.NONE)
    assert [(one.say, one.level) for one in trigger.messages] == [(Say.a_stranger(), Sureness.NONE)]
    assert (held.say, held.level) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


async def test_a_memory_learnt_from_outside_is_its_homes_peoples_at_normal(legacy: Path) -> None:
    """§11:1, ADR-0407 §21 question 3: a memory resting on outside content, and one a
    stranger's work learnt, are the owner's at normal; the mark stays stored."""
    store = _open(legacy)
    try:
        outside = await store.get("mem-outside")
        stranger = await store.get("mem-stranger")
    finally:
        store.close()

    for held in (outside, stranger):
        assert isinstance(held, Memory)
        assert (held.say, held.level) == (Say.owner(), Sureness.NORMAL)
        assert held.rests_on_outside_content


async def test_only_each_changed_records_say_and_level_move(legacy: Path) -> None:
    """ADR-0409 §5, ADR-0326 §4:4: a row the step keeps is not rewritten, and one it
    changes differs in the say and level of itself, its inputs and its messages, alone."""
    before = _rows(legacy)
    _open(legacy).close()
    after = _rows(legacy)

    assert set(after) == set(before)
    data = 3  # the ``data`` column
    for name, row in before.items():
        if name == "episode_record_format":
            assert after[name] == ((MEMORY_RECORD_FORMAT,),)
            continue
        if not name.startswith("records/"):
            assert after[name] == row, name
            continue
        record_id = name.removeprefix("records/")
        said_before, said_after = _VOICES[record_id]
        inputs = {place: one for (key, place), one in _INPUTS.items() if key == record_id}
        messages = {
            (place, index): one
            for (key, place, index), one in _MESSAGES.items()
            if key == record_id
        }
        if said_before == said_after and not inputs:
            assert after[name] == row, name
            continue
        assert after[name][:data] + after[name][data + 1 :] == row[:data] + row[data + 1 :]
        held_before, held_after = json.loads(row[data]), json.loads(after[name][data])
        for held, (say, level) in ((held_before, said_before), (held_after, said_after)):
            assert (held.pop("say"), held.pop("level")) == (say, level)
        for place, (input_before, input_after) in inputs.items():
            for held, (say, level) in ((held_before, input_before), (held_after, input_after)):
                one = _input(held, place)
                assert (one.pop("say"), one.pop("level")) == (say, level)
        for (place, index), (message_before, message_after) in messages.items():
            pairs = ((held_before, message_before), (held_after, message_after))
            for held, (say, level) in pairs:
                one = _input(held, place)["messages"][index]
                assert (one.pop("say"), one.pop("level")) == (say, level)
        assert held_after == held_before, name


async def test_the_step_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§11:4: the store, and by kind of record how many it changed and how many it kept;
    no text, no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_voices_upgraded"]
    assert events == [
        {
            "event": "store_voices_upgraded",
            "log_level": "info",
            "store": "memory",
            "changed": {"episode": 16, "input": 13, "input_part": 9, "statement": 3},
            "kept": {"input": 3, "input_part": 7, "statement": 1},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the step ran once, and the stepped file is opened as it stands."""
    _open(legacy).close()
    once = _rows(legacy)

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert _rows(legacy) == once
    assert not [one for one in logs if one["event"] == "store_voices_upgraded"]


def test_the_live_build_refuses_the_stepped_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the live build serves 12 to 32, and refuses 33."""
    _open(legacy).close()

    with pytest.raises(IncompatibleStateError):
        inspect_existing(str(legacy), accepted=MEMORY_RECORD_FORMATS - {MEMORY_RECORD_FORMAT})


async def test_a_step_failing_part_way_leaves_the_file_as_it_found_it(legacy: Path) -> None:
    """ADR-0326 §4:3: a failure once every record is written, as the label moves, rolls
    every record back with the label, and the file opens and steps after."""
    before = _rows(legacy)
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_label BEFORE UPDATE ON episode_record_format "
            "BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
    with pytest.raises(MemoryStoreError, match="refused"):
        _open(legacy)
    with sqlite3.connect(legacy) as conn:
        conn.execute("DROP TRIGGER refuse_the_label")

    assert _rows(legacy) == before
    _open(legacy).close()
    assert _label(legacy) == MEMORY_RECORD_FORMAT
    assert _rows(legacy) != before


@pytest.mark.parametrize("kind", [[], {}], ids=["list", "dict"])
async def test_a_row_whose_channel_type_no_build_wrote_is_left_for_the_read_to_refuse(
    legacy: Path, kind: object
) -> None:
    """ADR-0326 §4:4: a row whose input's channel type is not text opens: the step does not
    fail on it, leaves it exactly as it was, and every later read refuses it as before."""
    with sqlite3.connect(legacy) as conn:
        (data,) = conn.execute(
            "SELECT data FROM records WHERE id = ?", ("activation:mixed",)
        ).fetchone()
        held = json.loads(data)
        held["processing_record"]["trigger"]["channel"]["channel_type"] = kind
        spoiled = json.dumps(held, separators=(",", ":"))
        conn.execute("UPDATE records SET data = ? WHERE id = ?", (spoiled, "activation:mixed"))

    store = _open(legacy)
    try:
        with pytest.raises(MemoryStoreError):
            await store.get("activation:mixed")
        assert await store.get("activation:forward") is not None
    finally:
        store.close()
    assert _label(legacy) == MEMORY_RECORD_FORMAT
    with sqlite3.connect(legacy) as conn:
        (data,) = conn.execute(
            "SELECT data FROM records WHERE id = ?", ("activation:mixed",)
        ).fetchone()
    assert data == spoiled


async def test_a_record_written_after_the_step_keeps_what_it_is_handed(legacy: Path) -> None:
    """ADR-0401 §3:1, ADR-0407 §11:1: the step reads old records once; a later write is
    not stepped."""
    store = _open(legacy)
    try:
        held = await store.get("activation:external")
        assert isinstance(held, EpisodicMemory)
        assert held.level is Sureness.NORMAL
        assert held.processing_record is not None
        processing = held.processing_record.model_copy(update={"activation_id": "act-later"})
        await store.add(
            held.model_copy(
                update={
                    "id": "activation:later",
                    "level": Sureness.WEAK,
                    "processing_record": processing,
                }
            )
        )
    finally:
        store.close()
    store = _open(legacy)
    try:
        later = await store.get("activation:later")
    finally:
        store.close()
    assert later is not None
    assert later.level is Sureness.WEAK


# --- ADR-0409 §5:1: no row leaves the step naming a person below normal ------------------

_HUB_CHAT: Final = {"kind": "channel", "channel_type": "conversation", "instance_id": "conv-1"}
_APPROVALS: Final = {"kind": "channel", "channel_type": "approvals", "instance_id": "approvals"}
_EVENTS: Final = {"kind": "channel", "channel_type": "informational_event", "instance_id": "cal"}
_PERSON: Final = {"kind": "person", "identifier": "person:owner", "claimed": None, "made": None}
_SOURCE: Final = {
    "kind": "outside_source",
    "identifier": "informational_event:cal",
    "claimed": False,
    "made": None,
}
_RELAYED: Final = {
    "version": 1,
    "recorded_at": "2026-11-30T09:00:01Z",
    "producer": "interpretation",
    "meaning": "Pass on what the plumber said.",
    "relayed": True,
}


def _at(one: dict[str, Any], level: str) -> None:
    """``one``, a stored text, set to the owner's say at ``level``."""
    one["say"], one["level"] = _OWNER, level


def _persons_message(record: dict[str, Any], level: str) -> None:
    _at(record["processing_record"]["trigger"]["messages"][0], level)


def _forward(record: dict[str, Any], level: str) -> None:
    _at(record["processing_record"]["trigger"]["messages"][1], level)


def _outside_party(record: dict[str, Any], level: str) -> None:
    _at(record["processing_record"]["trigger"]["messages"][0], level)


def _hub_chat_message(record: dict[str, Any], level: str) -> None:
    joined = record["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "forwarded_from": None, "party": _PERSON}
    _at(message, level)
    joined.update(channel=_HUB_CHAT, messages=[message])


def _approvals_message(record: dict[str, Any], level: str) -> None:
    joined = record["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "forwarded_from": None, "party": None}
    _at(message, level)
    joined.update(channel=_APPROVALS, messages=[message])


def _recording_none(record: dict[str, Any], level: str) -> None:
    _at(record["processing_record"]["trigger"], level)


def _sources_report(record: dict[str, Any], level: str) -> None:
    trigger = record["processing_record"]["trigger"]
    trigger.update(target=_EVENTS, channel=_EVENTS, messages=[], senders=[], parties=[_SOURCE])
    _at(trigger, level)


def _relayed(record: dict[str, Any], level: str) -> None:
    record["processing_record"]["understanding"] = [_RELAYED]
    _persons_message(record, level)


def _own_alone(record: dict[str, Any], level: str) -> None:
    """The record's own say and level alone, set below."""


#: One stored row of each kind (ADR-0409 §5:1 to §5:4), by the fixture record it is made from.
_KINDS: Final[dict[str, Any]] = {
    "activation:own": _persons_message,
    "activation:forward": _forward,
    "activation:stranger": _outside_party,
    "activation:joined": _hub_chat_message,
    "activation:joined-mixed": _approvals_message,
    "activation:approval": _recording_none,
    "activation:task": _recording_none,
    "activation:chat": _recording_none,
    "activation:external": _sources_report,
    "activation:open": _relayed,
    "episode:external": _own_alone,
    "mem-own": _own_alone,
}


def _texts(record: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Every text a read-back record holds: itself, each input and each input's messages."""
    held = [("record", record)]
    processing = record.get("processing_record")
    if processing is not None:
        for place, one in enumerate([processing["trigger"], *processing["joined"]]):
            held.append((f"input {place - 1}", one))
            held.extend((f"input {place - 1} part", part) for part in one["messages"])
    return held


@pytest.mark.parametrize("level", [_WEAK, _NONE, "strong", _SURE, _NORMAL])
async def test_no_row_leaves_the_step_naming_a_person_below_normal(
    legacy: Path, level: str
) -> None:
    """ADR-0409 §5:1: over a file holding one row of each kind with every text it holds the
    owner's at ``level``, every text naming a person reads back at normal, an old one at
    strong among them, and every other is anyone's alone at none or adds no one."""
    with sqlite3.connect(legacy) as conn:
        for record_id, made in _KINDS.items():
            (data,) = conn.execute("SELECT data FROM records WHERE id = ?", (record_id,)).fetchone()
            held = json.loads(data)
            made(held, level)
            _at(held, level)
            conn.execute(
                "UPDATE records SET data = ? WHERE id = ?",
                (json.dumps(held, separators=(",", ":")), record_id),
            )

    head = await _read_back(legacy)

    assert set(head) == set(_VOICES)
    for record_id, record in head.items():
        for name, text in _texts(record):
            say, held_level = text["say"], text["level"]
            if say != "adds_no_one" and say["people"]:
                assert held_level == _NORMAL, (record_id, name, say, held_level)
            elif say != "adds_no_one":
                assert held_level == _NONE, (record_id, name, say, held_level)
    for record_id in _KINDS:
        if record_id.startswith("activation:"):
            assert head[record_id]["say"]["people"] == ["person:owner"], record_id
    # Words no person was established for keep anyone's voice, whatever level they held.
    assert head["activation:forward"]["say"] == _BOTH
    assert head["activation:stranger"]["say"] == _BOTH
    assert head["activation:external"]["say"] == _BOTH
    assert head["activation:open"]["say"] == _BOTH
    hub_chat = head["activation:joined"]["processing_record"]["joined"][0]["messages"][0]
    assert hub_chat["say"] == (_STRANGER if level == _NONE else _OWNER)
    approvals = head["activation:joined-mixed"]["processing_record"]["joined"][0]["messages"][0]
    assert approvals["say"] == _OWNER
