"""ADR-0326 §4:2's test, for ADR-0418 §10:2's own schema change: a file the previous release wrote.

``tests/memory/legacy/memory-before-adr-0418.db`` was written by the previous release's own
``SqliteMemoryStore`` (the build at ``7f93210e8``, at the label ``33``), through its public
``add`` alone, never by hand-built SQL, with an eight-dimension hashing embedder and
invented data: an ended episode whose two call entries each carry the check's record, one
allowed resting on a made line, the other short of ``normal`` for the owner at weak and
refused by a made limit for anyone's voice; and a bare episode. Beside it,
``memory-before-adr-0418.json`` is what that build read back.

From lane R, ``CheckOutcome.bar`` admits ``confirmed``, a row's threshold, and
``CheckOutcome.line`` names a row (§10:2). No stored value changes, so the head opens a
copy and upgrades it in place by the label alone: it refuses nothing (§5:1), drops
nothing (§4:4), rewrites no row, and reads every record back as that build did. The
previous release, which serves 12 to 33, refuses the upgraded file (§5:3), whose outcomes
it could not read once one holds ``confirmed``.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pytest

from ai_assistant.core.errors import IncompatibleStateError
from ai_assistant.core.types import (
    CheckOutcome,
    CheckOutcomeKind,
    EpisodicMemory,
    MemoryRecord,
    Sureness,
)
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory._episode_format import (
    MEMORY_RECORD_FORMAT,
    MEMORY_RECORD_FORMATS,
    VOICES_RECORD_FORMAT,
    inspect_existing,
)
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "memory-before-adr-0418.db"
_READ_BACK: Final = _LEGACY / "memory-before-adr-0418.json"

#: The instant the head opens the file at: an hour after the previous release wrote it.
_NOW: Final = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)

_EPISODE: Final = "mem-before-rows"


def _label(path: Path) -> int:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT version FROM episode_record_format").fetchone()
    return int(version)


def _raw_rows(path: Path) -> dict[str, tuple[str, str, int]]:
    with sqlite3.connect(path) as conn:
        return {
            str(record_id): (str(kind), str(data), int(revision))
            for record_id, kind, data, revision in conn.execute(
                "SELECT id, kind, data, revision FROM records"
            )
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
    )


async def _exported(path: Path) -> dict[str, MemoryRecord]:
    store = _open(path)
    try:
        return {record.id: record for record in await store.export()}
    finally:
        store.close()


def test_the_fixture_is_what_the_previous_release_wrote() -> None:
    """At the previous label, two episodes, one holding a shortfall's bar of normal."""
    assert _label(_FIXTURE) == VOICES_RECORD_FORMAT == MEMORY_RECORD_FORMAT - 1 == 33
    rows = _raw_rows(_FIXTURE)
    assert set(rows) == {_EPISODE, "mem-before-rows-bare"}
    assert '"needs_yes_shortfall"' in rows[_EPISODE][1]
    assert '"line:legacy-limit"' in rows[_EPISODE][1]


async def test_every_record_reads_back_as_the_previous_release_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: every record whole, its check's outcomes as written."""
    exported = await _exported(legacy)

    read_back = json.loads(_READ_BACK.read_text())
    assert {key: one.model_dump(mode="json") for key, one in exported.items()} == read_back
    episode = exported[_EPISODE]
    assert isinstance(episode, EpisodicMemory)
    assert episode.processing_record is not None
    outcomes = [
        run.outcome
        for entry in episode.processing_record.call_records
        if entry.check is not None
        for run in entry.check.runs
    ]
    assert outcomes == [
        CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line="line:legacy-grant"),
        CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.NORMAL),
        CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_LIMIT, line="line:legacy-limit"),
    ]
    assert _label(legacy) == MEMORY_RECORD_FORMAT


async def test_the_upgrade_moves_the_label_alone(legacy: Path) -> None:
    """ADR-0326 §4:4: no row is rewritten; every one is byte for byte what it was."""
    before = _raw_rows(legacy)

    await _exported(legacy)

    assert _raw_rows(legacy) == before
    assert _label(legacy) == MEMORY_RECORD_FORMAT


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    await _exported(legacy)
    once = (_label(legacy), _raw_rows(legacy))

    await _exported(legacy)

    assert (_label(legacy), _raw_rows(legacy)) == once


async def test_an_outcome_short_of_confirmed_is_stored_and_read_back(legacy: Path) -> None:
    """§10:2: a shortfall's bar of ``confirmed``, a row's threshold, which 33 refused."""
    exported = await _exported(legacy)
    episode = exported[_EPISODE]
    assert isinstance(episode, EpisodicMemory)
    assert episode.processing_record is not None
    entries = episode.processing_record.call_records
    assert entries[1].check is not None
    short = CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.CONFIRMED)
    run = entries[1].check.runs[0].model_copy(update={"outcome": short})
    check = entries[1].check.model_copy(update={"runs": (run,)})
    changed = episode.model_copy(
        update={
            "id": "mem-after-rows",
            "processing_record": episode.processing_record.model_copy(
                update={"call_records": (entries[1].model_copy(update={"check": check}),)}
            ),
        }
    )
    store = _open(legacy)
    try:
        await store.add(EpisodicMemory.model_validate(changed.model_dump()))
    finally:
        store.close()

    again = await _exported(legacy)
    held = again["mem-after-rows"]
    assert isinstance(held, EpisodicMemory)
    assert held.processing_record is not None
    (entry,) = held.processing_record.call_records
    assert entry.check is not None
    assert entry.check.runs[0].outcome.bar is Sureness.CONFIRMED


async def test_an_older_build_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the previous release opens 12 to 33, so it refuses the file at 34."""
    await _exported(legacy)

    with pytest.raises(IncompatibleStateError):
        inspect_existing(str(legacy), accepted=MEMORY_RECORD_FORMATS - {MEMORY_RECORD_FORMAT})
