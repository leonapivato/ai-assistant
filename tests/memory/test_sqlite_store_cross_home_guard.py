"""The memory store's cross-home write guard over a row altered outside the store.

ADR-0383 §4:7 refuses a write naming a stored record of another home, and ADR-0431 §2:4
keeps that refusal on derived homes. The home the guard judges is the one the named
record's stored score derives, decoded as every read decodes it (ADR-0417 §9:2), and a
score column altered apart from the record beside it is a corrupt row: a write naming it
is refused and nothing it would write lands.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from memory_store_contract import _on_channel

from ai_assistant.core.errors import CrossHomeWriteError, MemoryStoreError
from ai_assistant.core.types import Memory, MemoryWrite, MemoryWriteMode, RecordHome
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.testing.scores import rescored, stored_home_stamps

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.integration

_NOW = datetime(2026, 6, 1, tzinfo=UTC)
#: The owner's episode a shared memory cites.
_EPISODE = "activation:owners"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteMemoryStore]:
    made = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "memory.db",
        embedder=HashingEmbedder(dimensions=8),
        now=lambda: _NOW,
    )
    try:
        yield made
    finally:
        made.close()


def _shared_citing(record_id: str) -> Memory:
    """A memory of the shared things whose support points at :data:`_EPISODE`."""
    return rescored(
        memory(record_id, "distinctive, citing", said_support(_EPISODE)),
        home=RecordHome.shared(),
    )


async def _written(store: SqliteMemoryStore, record: Memory, door: str) -> None:
    """Write ``record`` through ``door``: ``add`` or a batch's upsert."""
    if door == "add":
        await store.add(record)
    else:
        await store.write_atomic([MemoryWrite(record=record, mode=MemoryWriteMode.UPSERT)])


@pytest.mark.parametrize("door", ["add", "upsert"])
async def test_a_score_column_altered_to_derive_shared_does_not_let_a_shared_memory_cite_it(
    store: SqliteMemoryStore, door: str
) -> None:
    """An owner's episode whose score column alone was altered to derive the shared
    things: a shared memory citing it is refused, as the record it holds is the owner's,
    and nothing is written. The same memory citing the episode with its column as the
    store wrote it is refused as crossing homes, as it always was."""
    await store.add(_on_channel(_EPISODE))
    cited = await store.get(_EPISODE)
    assert cited is not None
    assert cited.home == RecordHome.owners()
    shared = _shared_citing("m-shared")
    assert shared.home == RecordHome.shared()

    with pytest.raises(CrossHomeWriteError):
        await store.add(shared)

    store._conn.execute(
        "UPDATE records SET score = ? WHERE id = ?",
        (stored_home_stamps("shared", None), _EPISODE),
    )
    with pytest.raises(MemoryStoreError, match="score column"):
        await _written(store, shared, door)
    assert await store.get("m-shared") is None
    assert {record.id for record in await store.export()} == {_EPISODE}
