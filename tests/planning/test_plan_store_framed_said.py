"""A framed memory's say and level, kept out of ``plans.db`` (ADR-0395 §4, the plan store's edge).

An observation record's findings hold each memory framing kept, a ``Memory``, which carries
its say and level from ADR-0395 §4 on. ``plans.db`` keeps the shape the previous release
wrote and its version does not move, until the lane that steps the plan store for the say
and the level stores both: a framed memory is written without either and read back with
§3's last row, read from the memory itself (the owner's say; weak where it rests on
outside content, lowering nothing otherwise).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pytest
from plan_store_contract import _observation

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    FramedMemory,
    Memory,
    ObservationState,
    Say,
    Sureness,
)
from ai_assistant.planning import SqlitePlanStore
from ai_assistant.testing.memories import legacy_support, memory

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_NOW: Final = datetime(2026, 11, 30, 12, tzinfo=UTC)
_EPISODE: Final = "activation:act-1"


def _now() -> datetime:
    return _NOW


def _last_row(framed: Memory) -> tuple[Say, object]:
    return Say.owner(), Sureness.WEAK if framed.rests_on_outside_content else LOWERS_NOTHING


@pytest.mark.parametrize("name", ["plans-before-adr-0393.db", "plans-before-scores.db"])
async def test_both_committed_plan_files_still_open_and_read(tmp_path: Path, name: str) -> None:
    """Each fixture's framed memories, written before ADR-0395, read back at the last row."""
    path = tmp_path / "plans.db"
    shutil.copyfile(_LEGACY / name, path)
    with sqlite3.connect(path) as conn:
        episodes = [str(one) for (one,) in conn.execute("SELECT episode_id FROM observations")]
    store = SqlitePlanStore(path=path, now=_now)
    try:
        records = await store.observations(episodes)
    finally:
        store.close()

    framed = [one.memory for record in records for f in record.findings for one in f.framed]
    assert len(framed) == 4
    for one in framed:
        assert (one.say, one.level) == _last_row(one), one.id


async def _written(path: Path, framed: Memory) -> tuple[str, Memory]:
    """Write one observation record holding ``framed``; its stored blob and what reads back.

    Everything else the record holds reads back as written: only the framed memory's say
    and level are the translation's.
    """
    record = _observation(_EPISODE, state=ObservationState.WAITING)
    first, pending = record.findings
    assert pending.outcome is None
    pending = pending.model_copy(update={"framed": (FramedMemory(memory=framed),)})
    record = record.model_copy(update={"findings": (first, pending)})
    store = SqlitePlanStore(path=path, now=_now)
    try:
        stored = await store.write_observation(record, expected_revision=0)
        (read,) = await store.observations([_EPISODE])
    finally:
        store.close()
    with sqlite3.connect(path) as conn:
        (blob,) = conn.execute(
            "SELECT data FROM observations WHERE episode_id = ?", (_EPISODE,)
        ).fetchone()
    back = read.findings[1].framed[0].memory
    restored = read.findings[1].model_copy(
        update={
            "framed": (
                read.findings[1]
                .framed[0]
                .model_copy(
                    update={
                        "memory": back.model_copy(update={"say": framed.say, "level": framed.level})
                    }
                ),
            )
        }
    )
    assert read.model_copy(update={"findings": (read.findings[0], restored)}) == stored
    return str(blob), back


@pytest.mark.parametrize(
    ("framed", "level"),
    [
        (
            memory("observed:1", "Ada is the sister.", say=Say.a_stranger(), level=Sureness.NONE),
            LOWERS_NOTHING,
        ),
        (
            memory(
                "observed:2",
                "The listing is gone.",
                legacy_support({"id": "old-1", "content": "gone"}, outside=True),
                say=Say.owner(),
                level=LOWERS_NOTHING,
            ),
            Sureness.WEAK,
        ),
    ],
    ids=["own-supports", "an-outside-support"],
)
async def test_a_framed_memory_is_stored_in_the_shape_the_previous_release_wrote(
    tmp_path: Path, framed: Memory, level: object
) -> None:
    """No ``say`` and no ``level`` in the stored blob; read back at the last row, whatever
    the framed memory carried, since the observer never writes from a framed memory's."""
    blob, read = await _written(tmp_path / "plans.db", framed)

    stored = json.loads(blob)
    for finding in stored["findings"]:
        for one in finding.get("framed", ()):
            assert "say" not in one["memory"]
            assert "level" not in one["memory"]
    assert (read.say, read.level) == (Say.owner(), level)
    assert read.model_copy(update={"say": framed.say, "level": framed.level}) == framed
