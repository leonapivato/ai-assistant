"""A framed memory's say and level, stored in ``plans.db`` as written (ADR-0395 §4:1, #3838).

An observation record's findings hold each memory framing kept, a ``Memory``, which carries
its say and level. From the plan store's step past label 23 the store keeps both as the
observer wrote them, so a later attempt reads back what an earlier one carried; the
translation that kept them out of the file, and gave each §3's last row on every read, is
gone. Each committed plan file from before the step still opens, its framed memories with
§3's last row's say, which its upgrade wrote, and sure, which the step past label 24 reads
every one of them again as (ADR-0401 §2:5).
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


@pytest.mark.parametrize(
    "name", ["plans-before-adr-0393.db", "plans-before-scores.db", "plans-before-adr-0395.db"]
)
async def test_each_committed_plan_file_still_opens_and_reads(tmp_path: Path, name: str) -> None:
    """Each fixture's framed memories, written before ADR-0395, read back as upgraded."""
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
    assert framed
    for one in framed:
        # §3's last row's say, the owner's; and sure whatever its supports (ADR-0401
        # §2:5), where §3's last row gave weak to one resting on outside content.
        assert (one.say, one.level) == (Say.owner(), LOWERS_NOTHING), one.id


async def _written(path: Path, framed: Memory) -> tuple[str, Memory]:
    """Write one observation record holding ``framed``; its stored blob and what reads back."""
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
    assert read == stored
    return str(blob), read.findings[1].framed[0].memory


@pytest.mark.parametrize(
    "framed",
    [
        memory("observed:1", "Ada is the sister.", say=Say.a_stranger(), level=Sureness.NONE),
        memory(
            "observed:2",
            "The listing is gone.",
            legacy_support({"id": "old-1", "content": "gone"}, outside=True),
            say=Say.owner_with_a_stranger(),
            level=Sureness.WEAK,
        ),
        memory("observed:3", "Ada lives in Lyon.", say=Say.owner(), level=LOWERS_NOTHING),
    ],
    ids=["a-strangers-at-none", "both-at-weak", "the-owners-lowering-nothing"],
)
async def test_a_framed_memory_is_stored_and_read_back_as_written(
    tmp_path: Path, framed: Memory
) -> None:
    """Its say and level are in the stored blob and read back exactly, whatever the last
    row would give a memory with its marks: a later attempt starts from them (#3838)."""
    blob, read = await _written(tmp_path / "plans.db", framed)

    (stored,) = [
        one["memory"]
        for finding in json.loads(blob)["findings"]
        for one in finding.get("framed", ())
    ]
    assert Say.model_validate(stored["say"]) == framed.say
    assert stored["level"] == framed.level.value
    assert read == framed
