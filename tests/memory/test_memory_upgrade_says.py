"""ADR-0326 §4:2's test, for ADR-0395 §4:5's step: a file the previous release wrote.

``tests/memory/legacy/memory-before-adr-0395.db`` was written by the previous release's own
``SqliteMemoryStore`` (the build at ``64a61b95b``, through its public ``add``, at the label
``31``), never by hand-built SQL, with an eight-dimension hashing embedder and invented
data: an own line input; a hub chat input recording its senders and no messages; a line
input holding a forward; an episode marked as resting on external content; one whose
round carries a marked note; one with a joined forward; an open episode; a memory on a
said support; and a memory on an outside legacy support.

No record that build wrote carries a say or a level, and every one this build writes
carries both, required: a build at 31 refuses them as extra, which is why the label moves
(ADR-0326 §2:3, §5:3). The head opens a copy and upgrades it in place: every record,
input and message takes §3's last row, its home's people's say, never a stranger's, and
weak where it is marked as resting on outside content, is an outside episode or, for an
input, is outside by its parties, lowering nothing otherwise; nothing else moves; one log
event gives the counts; and the previous release, which serves 12 to 31, refuses the file.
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
from memory_home_carry import unsaid

from ai_assistant.core.errors import IncompatibleStateError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationUnderstanding,
    EpisodicMemory,
    JoinedInput,
    LevelField,
    MemoryRecord,
    RecordedChannelTrigger,
    Say,
    SightMode,
    Sureness,
)
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory._episode_format import (
    MEMORY_RECORD_FORMAT,
    MEMORY_RECORD_FORMATS,
    SHOWN_RECORD_FORMAT,
    inspect_existing,
)
from ai_assistant.memory._says_upgrade import outside_episode, said_levels
from ai_assistant.models import HashingEmbedder
from ai_assistant.orchestration.outside_content import is_outside_episode
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "memory-before-adr-0395.db"

#: The instant the head opens the file at.
_NOW: Final = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)

_WEAK: Final = Sureness.WEAK
_NOTHING: Final = LOWERS_NOTHING

#: Each record's level, and each of its inputs' with its messages', as §3's last row
#: gives them: the record's; then the trigger's and each joined input's, each beside its
#: messages'.
_EXPECTED: Final[
    dict[str, tuple[LevelField, tuple[tuple[LevelField, tuple[LevelField, ...]], ...]]]
] = {
    "activation:own": (_NOTHING, ((_NOTHING, (_NOTHING,)),)),
    "activation:chat": (_NOTHING, ((_NOTHING, ()),)),
    "activation:forward": (_WEAK, ((_WEAK, (_NOTHING, _WEAK)),)),
    "activation:external": (_WEAK, ((_NOTHING, (_NOTHING,)),)),
    "activation:noted": (_WEAK, ((_NOTHING, (_NOTHING,)),)),
    "activation:joined": (_WEAK, ((_NOTHING, (_NOTHING,)), (_WEAK, (_WEAK,)))),
    "activation:open": (_NOTHING, ((_NOTHING, (_NOTHING,)),)),
    "mem-own": (_NOTHING, ()),
    "mem-outside": (_WEAK, ()),
}


#: The records whose own level ADR-0401's step, chained after this one under ADR-0409 §5,
#: gives again: its home's people at normal, an episode's taken with its own inputs', which
#: name the owner at normal (ADR-0407 §11:1, ADR-0409 §5:4). Every input and message naming
#: the owner ends the owner's at normal (ADR-0409 §5:1, §5:3), save :data:`_REDERIVED_INPUTS`.
_STEPPED: Final[dict[str, LevelField]] = {
    "activation:own": Sureness.NORMAL,
    "activation:chat": Sureness.NORMAL,
    "activation:external": Sureness.NORMAL,
    "activation:noted": Sureness.NORMAL,
    "activation:open": Sureness.NORMAL,
    "mem-own": Sureness.NORMAL,
    "mem-outside": Sureness.NORMAL,
}

#: The forwards this step gives the owner's say at weak, which ADR-0401's step, chained
#: after under ADR-0409 §5:2, gives anyone's voice at none: each such input's say, level and
#: messages', and its episode's, as they end.
_ANYONES: Final = (Say.a_stranger(), Sureness.NONE)
_REDERIVED_RECORDS: Final = {
    "activation:forward": (Say.owner_with_a_stranger(), Sureness.NORMAL),
    "activation:joined": (Say.owner_with_a_stranger(), Sureness.NORMAL),
}
_REDERIVED_INPUTS: Final = {
    ("activation:forward", 0): (
        (Say.owner_with_a_stranger(), Sureness.NORMAL),
        [(Say.owner(), Sureness.NORMAL), _ANYONES],
    ),
    ("activation:joined", 1): (_ANYONES, [_ANYONES]),
}


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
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


async def _exported(path: Path) -> dict[str, MemoryRecord]:
    store = _open(path)
    try:
        return {record.id: record for record in await store.export()}
    finally:
        store.close()


def _raw_rows(path: Path) -> dict[str, tuple[object, ...]]:
    """Every row's columns, read out of band."""
    with sqlite3.connect(path) as conn:
        return {
            str(row[0]): tuple(row[1:])
            for row in conn.execute(
                "SELECT id, rowid, kind, data, revision, is_open, home_kind, home_id, band "
                "FROM records"
            )
        }


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _held(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Every holder of a say and a level a stored record carries, its own first."""
    holders = [record]
    processing = record.get("processing_record")
    if processing is not None:
        for one in (processing["trigger"], *processing["joined"]):
            holders.append(one)
            holders.extend(one.get("messages", ()))
    return holders


def test_the_fixture_is_what_the_previous_release_wrote() -> None:
    """The file is at 31, and no record, input or message it holds carries either name."""
    assert _label(_FIXTURE) == SHOWN_RECORD_FORMAT
    rows = _raw_rows(_FIXTURE)
    assert set(rows) == set(_EXPECTED)
    for row in rows.values():
        for holder in _held(json.loads(str(row[2]))):
            assert "say" not in holder
            assert "level" not in holder


async def test_every_record_input_and_message_takes_the_last_row(legacy: Path) -> None:
    """§3's last row: the home's people's say, never a stranger's, as ADR-0401's step chained
    after it leaves it under ADR-0409 §5: each record's own level given again
    (:data:`_STEPPED`), every input and message naming the owner at normal, and the forwards
    given anyone's voice (:data:`_REDERIVED_INPUTS`)."""
    exported = await _exported(legacy)

    assert _label(legacy) == MEMORY_RECORD_FORMAT
    assert set(exported) == set(_EXPECTED)
    owner = Say.owner()
    for record_id, (level, inputs) in _EXPECTED.items():
        record = exported[record_id]
        said = _REDERIVED_RECORDS.get(record_id, (owner, _STEPPED.get(record_id, level)))
        assert (record.say, record.level) == said, record_id
        if not isinstance(record, EpisodicMemory):
            assert inputs == ()
            continue
        processing = record.processing_record
        assert processing is not None
        held: tuple[RecordedChannelTrigger | JoinedInput, ...] = (
            processing.trigger,
            *processing.joined,
        )
        assert len(held) == len(inputs), record_id
        for at, (one, (_, messages)) in enumerate(zip(held, inputs, strict=True)):
            whole_said, messages_said = _REDERIVED_INPUTS.get(
                (record_id, at),
                ((owner, Sureness.NORMAL), [(owner, Sureness.NORMAL) for _ in messages]),
            )
            assert (one.say, one.level) == whole_said, record_id
            assert [(m.say, m.level) for m in one.messages] == messages_said, record_id


async def test_nothing_but_the_say_and_the_level_moves(legacy: Path) -> None:
    """ADR-0326 §4:4: each row keeps every column and every other member of its record."""
    before = _raw_rows(legacy)

    await _exported(legacy)

    after = _raw_rows(legacy)
    for record_id, row in before.items():
        assert (after[record_id][:2], after[record_id][3:]) == (row[:2], row[3:]), record_id
        assert unsaid(json.loads(str(after[record_id][2]))) == json.loads(str(row[2]))


async def test_the_upgrade_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§6:3, §6:4: the store, and by kind of record how many it gave weak and how many
    lowers nothing; no text, no words and no identifier."""
    with structlog.testing.capture_logs() as logs:
        await _exported(legacy)

    events = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert events == [
        {
            "event": "store_said_upgraded",
            "log_level": "info",
            "store": "memory",
            "weak": {"episode": 4, "input": 2, "input_part": 2, "statement": 1},
            "lowers_nothing": {"episode": 3, "input": 6, "input_part": 6, "statement": 1},
        }
    ]
    # The log's redaction masks no field of it: every count reaches the hub's log.
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """The upgrade runs once: a file already at the new label is not upgraded again."""
    await _exported(legacy)
    once = (_label(legacy), _raw_rows(legacy))

    with structlog.testing.capture_logs() as logs:
        await _exported(legacy)

    assert (_label(legacy), _raw_rows(legacy)) == once
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release opens 12 to 31, so it refuses the file at 32."""
    await _exported(legacy)

    with pytest.raises(IncompatibleStateError):
        inspect_existing(str(legacy), accepted=MEMORY_RECORD_FORMATS - {MEMORY_RECORD_FORMAT})


def test_a_fresh_store_is_written_at_the_new_label(tmp_path: Path) -> None:
    path = tmp_path / "memory.db"
    _open(path).close()
    assert _label(path) == MEMORY_RECORD_FORMAT == SHOWN_RECORD_FORMAT + 2


async def test_the_upgrades_outside_episode_is_the_phases_outside_episode(legacy: Path) -> None:
    """The rule restated in ``memory`` agrees with
    :func:`~ai_assistant.orchestration.outside_content.is_outside_episode` on every
    episode, a relayed one among them, and the relay mark lowers no input's level (§3:7)."""
    exported = await _exported(legacy)
    episodes = [one for one in exported.values() if isinstance(one, EpisodicMemory)]
    own = exported["activation:own"]
    assert isinstance(own, EpisodicMemory)
    assert own.processing_record is not None
    relayed = own.model_copy(
        update={
            "processing_record": own.processing_record.model_copy(
                update={
                    "understanding": (
                        ActivationUnderstanding.model_validate(
                            {
                                "version": 1,
                                "recorded_at": _NOW,
                                "producer": "interpretation",
                                "meaning": "a relayed note",
                                "relayed": True,
                            }
                        ),
                    )
                }
            )
        }
    )
    for episode in (*episodes, relayed):
        assert outside_episode(episode) is is_outside_episode(episode), episode.id
    levels = said_levels(relayed)
    assert levels.record is Sureness.WEAK
    assert levels.inputs == ((LOWERS_NOTHING, (LOWERS_NOTHING,)),)
