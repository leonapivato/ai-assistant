"""Tests for the re-embedding migration (ADR-0104).

These touch the filesystem and the native ``sqlite-vec`` extension, so the module
is marked ``integration``. Both embedding spaces are ``HashingEmbedder`` at
different widths, which is enough to make the two ``model_id`` values differ and
keeps every case offline and deterministic.

The cases are organised around what ADR-0104 actually rules, because most of the
value here is in the failure paths: the live store is not written before the
swap, an interrupted run resumes without re-embedding what it already did, and
nothing is swapped in that has not been re-read against the source.
"""

from __future__ import annotations

import errno
import os
import sqlite3
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import sqlite_vec
from memory_store_contract import (
    _CHANNEL_A,
    _activation_episode,
    _on_channel,
    _open_episode,
)
from pydantic import TypeAdapter

from ai_assistant.core.errors import (
    EmbeddingDeadlineExpiredError,
    IncompatibleStateError,
    MemoryStoreEmbeddingExpiredError,
    MemoryStoreError,
)
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    Attestation,
    BeliefBand,
    EpisodicMemory,
    Memory,
    MemoryRecord,
    MemorySource,
    MemoryWriterName,
    Placement,
    Provenance,
    RecordHome,
    Say,
    Score,
    Sight,
    SightMode,
    SituationLabel,
    Stamp,
    Sureness,
    Validity,
    Viewers,
    derived_home,
)
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory import reembed as reembed_module
from ai_assistant.memory._episode_format import MEMORY_RECORD_FORMAT
from ai_assistant.memory.reembed import (
    BACKUP_SUFFIX,
    WORK_SUFFIX,
    Reembedder,
    ReembedPlan,
)
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink
from ai_assistant.testing.memories import memory, memory_in_band
from ai_assistant.testing.scores import OWNERS_SAY, message_score, rescored

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.protocols import Embedder
    from ai_assistant.core.types import Embedding

pytestmark = pytest.mark.integration

_WHEN = datetime(2026, 1, 1, tzinfo=UTC)

#: Every column of ``records``, for the case that asserts the migration changes
#: none of them. A module-level literal, never caller data.
_ALL_COLUMNS = (
    "SELECT rowid, id, kind, data, expires_at, valid_until, valid_from, about_person, band, "
    "score FROM records"
)

#: The two embedding spaces every case migrates between. Different widths, so the
#: ``vec0`` column is rebuilt too and a copied vector could not accidentally pass.
_OLD = 8
_NEW = 16


def _record(
    record_id: str,
    content: str,
    *,
    expires_at: datetime | None = None,
    validity: Validity | None = None,
    subject: str | None = None,
) -> MemoryRecord:
    return memory(
        record_id,
        content,
        expires_at=expires_at,
        validity=validity or Validity(),
        subjects=None if subject is None else (subject,),
    )


async def _seed(path: Path, records: Sequence[MemoryRecord], *, dimensions: int = _OLD) -> None:
    """Write ``records`` into a store tagged with the ``dimensions``-wide embedder."""
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=HashingEmbedder(dimensions=dimensions)
    )
    try:
        for record in records:
            await store.add(record)
    finally:
        store.close()


#: The epoch ``occurred_at`` is stored against, as exact integer microseconds.
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _read(path: Path, sql: str, *params: object) -> list[tuple[object, ...]]:
    conn = sqlite3.connect(str(path))
    try:
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        return [tuple(row) for row in conn.execute(sql, params)]
    finally:
        conn.close()


def _meta(path: Path) -> dict[str, str]:
    return {str(key): str(value) for key, value in _read(path, "SELECT key, value FROM meta")}


class _CountingEmbedder:
    """A ``HashingEmbedder`` that counts what it was asked to embed, and can fail.

    ``fail_after`` is what makes an interruption testable: the run dies partway
    with some chunks already committed, which is the state ADR-0104 §2 is about.
    ``expire_after`` interrupts it the other way — with the deadline class the
    bounded embedder raises (ADR-0118 §5) rather than a backend fault.
    """

    def __init__(
        self,
        *,
        dimensions: int = _NEW,
        fail_after: int | None = None,
        expire_after: int | None = None,
    ) -> None:
        self._inner = HashingEmbedder(dimensions=dimensions)
        self._fail_after = fail_after
        self._expire_after = expire_after
        self.embedded = 0

    @property
    def model_id(self) -> str:
        return self._inner.model_id

    @property
    def dimensions(self) -> int:
        return self._inner.dimensions

    async def embed(self, texts: Sequence[str]) -> list[Embedding]:
        if self._expire_after is not None and self.embedded >= self._expire_after:
            msg = f"embedding {len(texts)} text(s) outlived its 30.0s deadline"
            raise EmbeddingDeadlineExpiredError(msg)
        if self._fail_after is not None and self.embedded >= self._fail_after:
            msg = "the embedding runtime went away"
            raise RuntimeError(msg)
        self.embedded += len(texts)
        return await self._inner.embed(texts)


async def test_a_store_built_by_another_embedder_is_re_embedded_and_opens(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso"), _record("b", "oat milk")])

    target = HashingEmbedder(dimensions=_NEW)
    outcome = await Reembedder(store=store, embedder=target).run()

    assert outcome.swapped
    assert outcome.embedded == 2
    assert _meta(store) == {"embedding_model": target.model_id, "dimensions": str(_NEW)}
    # The store the refusal blocked now opens against the new embedder, which is
    # the whole point of the migration (#425).
    opened = SqliteMemoryStore(traces_sink=FakeTraceSink(), path=store, embedder=target)
    try:
        assert {record.id for record in await opened.export()} == {"a", "b"}
        assert [record.id for record in (await opened.search("espresso", limit=1)).records] == ["a"]
    finally:
        opened.close()


async def test_a_store_already_carrying_the_target_tag_is_left_alone(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")], dimensions=_NEW)
    before = store.read_bytes()

    outcome = await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert not outcome.swapped
    assert outcome.plan.required is False
    assert store.read_bytes() == before
    assert not (tmp_path / f"memory.db{WORK_SUFFIX}").exists()
    assert not (tmp_path / f"memory.db{BACKUP_SUFFIX}").exists()


async def test_the_pre_migration_store_is_retained_and_still_readable(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])

    await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    backup = tmp_path / f"memory.db{BACKUP_SUFFIX}"
    assert backup.is_file()
    # Retained means *usable*: it still opens against the embedder that wrote it,
    # which is what makes it a way back rather than a souvenir (ADR-0104 §3).
    old = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=backup, embedder=HashingEmbedder(dimensions=_OLD)
    )
    try:
        assert [record.id for record in await old.export()] == ["a"]
    finally:
        old.close()
    assert _meta(backup)["dimensions"] == str(_OLD)


async def test_the_work_file_is_gone_once_the_swap_has_happened(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])

    await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert not (tmp_path / f"memory.db{WORK_SUFFIX}").exists()


async def test_rowids_and_stored_json_survive_the_migration_byte_for_byte(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    records = [
        _record("a", "espresso", expires_at=_WHEN + timedelta(days=365)),
        _record("b", "oat milk", validity=Validity(valid_until=_WHEN + timedelta(days=30))),
        _record("c", "decaf after six", subject="Sam"),
    ]
    await _seed(store, records)
    before = _read(store, f"{_ALL_COLUMNS} ORDER BY rowid")

    await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    after = _read(store, f"{_ALL_COLUMNS} ORDER BY rowid")
    # Every column, the rowid included: ADR-0104 §1 preserves the rowid because
    # `SqliteMemoryStore.export` orders by it, so renumbering would silently
    # reorder a data-rights export.
    assert after == before


async def test_every_home_survives_a_re_embed_and_still_bounds_a_read(tmp_path: Path) -> None:
    """ADR-0383 §7:3: the rebuilt rows carry each record's home in their columns.

    A rebuild that left the columns ``NULL`` would withhold every record from every
    sight while every record round-tripped intact, so each home is seeded, compared
    before and after, and read back through stores bound to sights that see one each.
    From ADR-0417's format step the column is the score a home is derived from (§9:2).
    """
    store = tmp_path / "memory.db"
    records = [
        _record("owners", "the owner's own"),
        rescored(_record("shared", "the hub's shared"), home=RecordHome.shared()),
    ]
    await _seed(store, records)
    before = _read(store, "SELECT id, score FROM records ORDER BY rowid")

    target = HashingEmbedder(dimensions=_NEW)
    await Reembedder(store=store, embedder=target).run()

    after = _read(store, "SELECT id, score FROM records ORDER BY rowid")
    assert after == before
    homes = [(one, derived_home(Score.model_validate_json(str(score)))) for one, score in after]
    assert homes == [("owners", RecordHome.owners()), ("shared", RecordHome.shared())]
    opened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=store, embedder=target, sight_mode=SightMode.WITHHOLD
    )
    try:
        for record in records:
            # ``export_domain``'s sight sees one each, by the home a score derives
            # (ADR-0442 §8:4); a run's sees both from PI-a (§8:3).
            found = await opened.bound(Sight.of_owners_act(record.home)).export()
            assert [one.id for one in found] == [record.id]
    finally:
        opened.close()


async def test_every_band_survives_a_re_embed_and_still_scopes_a_search(tmp_path: Path) -> None:
    """ADR-0328 §7:11's persisted band is rebuilt as each memory's own, in every band.

    A rebuild that wrote one band for every row would leave the column comparison above
    blind if every row were derived, so each band is seeded, compared before and after,
    and read back through a band-scoped search.
    """
    store = tmp_path / "memory.db"
    records = [
        memory_in_band("said", "espresso every morning", BeliefBand.ASSERTED),
        memory_in_band(
            "sourced",
            "the café opens at seven",
            BeliefBand.ATTESTED,
            attestation=Attestation(reported_by="calendar", reported_at=_WHEN),
        ),
        memory_in_band("inferred", "prefers oat milk", BeliefBand.DERIVED),
    ]
    await _seed(store, records)
    before = {row[0]: row[1] for row in _read(store, "SELECT id, band FROM records")}

    target = HashingEmbedder(dimensions=_NEW)
    await Reembedder(store=store, embedder=target).run()

    after = {row[0]: row[1] for row in _read(store, "SELECT id, band FROM records")}
    assert (
        after
        == before
        == {
            "said": BeliefBand.ASSERTED.value,
            "sourced": BeliefBand.ATTESTED.value,
            "inferred": BeliefBand.DERIVED.value,
        }
    )
    opened = SqliteMemoryStore(traces_sink=FakeTraceSink(), path=store, embedder=target)
    try:
        for record in records:
            assert isinstance(record, Memory)
            found = await opened.search(record.content, limit=1, bands=[record.band])
            assert [one.id for one in found.records] == [record.id]
    finally:
        opened.close()


async def test_only_the_vectors_change(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    before = _read(store, "SELECT rowid, embedding FROM vec_records")

    await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    after = _read(store, "SELECT rowid, embedding FROM vec_records")
    assert [row[0] for row in after] == [row[0] for row in before]
    assert after[0][1] != before[0][1]
    widened = after[0][1]
    assert isinstance(widened, bytes)
    assert len(widened) == _NEW * 4  # float32 per dimension


async def test_pre_m36_reembedding_is_refused_without_modification(tmp_path: Path) -> None:
    """ADR-0275 requires a fresh directory rather than historical conversion."""
    store = tmp_path / "memory.db"
    conn = sqlite3.connect(str(store))
    try:
        conn.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.executemany(
            "INSERT INTO meta(key, value) VALUES (?, ?)",
            [("embedding_model", f"hashing-{_OLD}"), ("dimensions", str(_OLD))],
        )
        conn.execute(
            "CREATE TABLE records(rowid INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
            "kind TEXT NOT NULL, data TEXT NOT NULL)"
        )
        record = _record("a", "espresso", expires_at=_WHEN + timedelta(days=365))
        conn.execute(
            "INSERT INTO records(rowid, id, kind, data) VALUES (?, ?, ?, ?)",
            (1, record.id, record.kind, record.model_dump_json()),
        )
        conn.commit()
    finally:
        conn.close()

    before = store.read_bytes()
    with pytest.raises(IncompatibleStateError, match="fresh M39"):
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()
    assert store.read_bytes() == before
    assert sorted(path.name for path in tmp_path.iterdir()) == ["memory.db"]  # noqa: ASYNC240 — local test fixture


async def test_a_not_yet_live_record_stays_hidden_across_a_re_embed(tmp_path: Path) -> None:
    """The derived window column survives the rebuild, or the read comes out wrong.

    ADR-0128 §1 binds both ends of the validity window before ``search``'s ranking
    cut, which it can only do from a column — and ``NULL`` in that column is an
    *open* window. So a rebuild that carried every blob faithfully and dropped this
    one derived value would round-trip every record intact, pass a count check, and
    still hand back a record ADR-0045 §6 requires the read path to hide. Nothing
    above the store could tell.

    Asserted through ``search`` and through the column, because the two fail
    differently: ``get`` and ``export`` decode the blob and would answer correctly
    on a store whose column was never written at all.
    """
    store = tmp_path / "memory.db"
    await _seed(
        store,
        [
            _record("live", "espresso"),
            _record(
                "future",
                "espresso later",
                validity=Validity(valid_from=_WHEN + timedelta(days=365)),
            ),
        ],
    )

    target = HashingEmbedder(dimensions=_NEW)
    outcome = await Reembedder(store=store, embedder=target).run()

    assert outcome.swapped
    columns = {row[0]: row[1] for row in _read(store, "SELECT id, valid_from FROM records")}
    assert columns["live"] is None
    assert columns["future"] is not None, (
        "the re-embedded store lost the derived window column, so a not-yet-live "
        "record reads as open and search returns it (ADR-0128 §1, ADR-0045 §6)"
    )
    opened = SqliteMemoryStore(traces_sink=FakeTraceSink(), path=store, embedder=target)
    try:
        found = await opened.search("espresso", limit=10)
        assert [record.id for record in found.records] == ["live"]
    finally:
        opened.close()


async def test_the_instant_column_survives_a_re_embed(tmp_path: Path) -> None:
    """``occurred_at`` crosses the swap holding the record's own instant.

    The same class of quiet failure as the window column above. ``occurred_at`` is
    a column the episode read orders by and is not read from the blob, so a rebuild
    that carried every record faithfully and wrote the column ``NULL``, or wrote a
    wrong instant into it, would swap in a store whose episode order was silently
    wrong. The column is asserted to hold the instant itself (#3043).
    """
    store = tmp_path / "memory.db"
    when = _WHEN + timedelta(days=60)
    episode = EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id="captured",
        content="espresso renovation",
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.6, last_updated=_WHEN),
        occurred_at=when,
        participants=("Alex",),
        topics=("renovation",),
        about_person="Alex",
    )
    await _seed(store, [episode, _record("other", "espresso")])

    target = HashingEmbedder(dimensions=_NEW)
    outcome = await Reembedder(store=store, embedder=target).run()

    assert outcome.swapped
    opened = SqliteMemoryStore(traces_sink=FakeTraceSink(), path=store, embedder=target)
    try:
        found = await opened.search("espresso", limit=10)
        assert {r.id for r in found.records} == {"captured", "other"}
    finally:
        opened.close()
    occurred = _read(store, "SELECT id, occurred_at FROM records WHERE occurred_at IS NOT NULL")
    assert occurred == [("captured", (when - _EPOCH) // timedelta(microseconds=1))]


async def test_an_interrupted_run_leaves_the_live_store_untouched(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(6)])
    before = store.read_bytes()

    broken = _CountingEmbedder(fail_after=4)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    # The point of build-and-swap: a crash midway never produces a store carrying
    # two model ids, because the live file was never written (ADR-0104 §1).
    assert store.read_bytes() == before
    assert _meta(store)["dimensions"] == str(_OLD)
    assert not (tmp_path / f"memory.db{BACKUP_SUFFIX}").exists()


async def test_an_expired_embedding_survives_the_migrations_translation(tmp_path: Path) -> None:
    """ADR-0118 §5's second clause at the migration's own seam.

    The migration is wired the same bounded embedder the store is (ADR-0118 §8),
    so an operator watching a re-embedding stall must be able to tell a wedged
    embedding backend from a broken store — the discrimination ADR-0083 §6 records
    the cost of doing by message.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(6)])
    before = store.read_bytes()

    stalled = _CountingEmbedder(expire_after=4)
    with pytest.raises(MemoryStoreEmbeddingExpiredError) as caught:
        await Reembedder(store=store, embedder=stalled, batch_size=2).run()

    assert isinstance(caught.value, MemoryStoreError)  # the family still catches it
    cause = caught.value.__cause__
    assert isinstance(cause, EmbeddingDeadlineExpiredError)
    assert "30.0s deadline" in str(cause)

    # Nothing else about the halt changes: the live store is untouched, and the
    # half-built work store is resumable exactly as after any other interruption.
    assert store.read_bytes() == before
    assert _meta(store)["dimensions"] == str(_OLD)
    outcome = await Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2).run()
    assert outcome.swapped
    assert outcome.resumed == 4


async def test_an_ordinary_embedder_fault_is_not_reported_as_an_expiry(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed") as caught:
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    assert not isinstance(caught.value, MemoryStoreEmbeddingExpiredError)


async def test_a_resumed_run_re_embeds_only_what_is_left(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(6)])

    broken = _CountingEmbedder(fail_after=4)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()
    assert broken.embedded == 4

    resumed = _CountingEmbedder()
    outcome = await Reembedder(store=store, embedder=resumed, batch_size=2).run()

    assert outcome.swapped
    assert outcome.resumed == 4
    assert outcome.embedded == 2
    assert resumed.embedded == 2
    assert len(_read(store, "SELECT rowid FROM records")) == 6


async def test_a_source_that_changed_between_attempts_is_re_embedded_from_scratch(
    tmp_path: Path,
) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(6)])

    broken = _CountingEmbedder(fail_after=4)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    # The hub ran between the two attempts. A resumed scan starts past the cursor
    # and would never revisit the rows below it, so the half-built copy is stale
    # in a way no later chunk corrects (ADR-0104 §2).
    await _seed(store, [_record("late", "a memory written after the interruption")])

    resumed = _CountingEmbedder()
    outcome = await Reembedder(store=store, embedder=resumed, batch_size=2).run()

    assert outcome.resumed == 0
    assert outcome.embedded == 7
    assert len(_read(store, "SELECT rowid FROM records")) == 7


async def test_a_work_store_built_for_a_different_target_is_discarded(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(dimensions=_NEW, fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    other = _CountingEmbedder(dimensions=32)
    outcome = await Reembedder(store=store, embedder=other, batch_size=2).run()

    assert outcome.resumed == 0
    assert outcome.embedded == 4
    assert _meta(store)["dimensions"] == "32"


async def test_a_work_store_missing_a_record_is_refused_rather_than_swapped(
    tmp_path: Path,
) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(6)])

    broken = _CountingEmbedder(fail_after=4)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    # A chunk the cursor claims but the store does not hold — the exact failure a
    # count-only check would pass and §3's re-read is written for.
    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    conn = sqlite3.connect(str(work))
    try:
        conn.execute("DELETE FROM records WHERE rowid = 1")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(MemoryStoreError, match="was not swapped in"):
        await Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2).run()

    assert _meta(store)["dimensions"] == str(_OLD)


async def test_a_work_store_whose_record_was_edited_is_refused(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(6)])

    broken = _CountingEmbedder(fail_after=4)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    conn = sqlite3.connect(str(work))
    try:
        conn.execute("UPDATE records SET kind = 'tampered' WHERE rowid = 1")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(MemoryStoreError, match="differs from the live store"):
        await Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2).run()

    assert _meta(store)["dimensions"] == str(_OLD)


async def test_the_swapped_in_store_carries_no_migration_scaffolding(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])

    await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert set(_meta(store)) == {"embedding_model", "dimensions"}


async def test_an_occupied_backup_path_refuses_before_anything_is_swapped(
    tmp_path: Path,
) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    backup = tmp_path / f"memory.db{BACKUP_SUFFIX}"
    backup.write_text("somebody else's file")

    with pytest.raises(IncompatibleStateError) as caught:
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert "move or delete" in caught.value.operator_action
    assert backup.read_text() == "somebody else's file"
    assert _meta(store)["dimensions"] == str(_OLD)


async def test_a_backup_link_left_by_an_interrupted_swap_is_reused(tmp_path: Path) -> None:
    """A link to *this store's own inode* is a previous attempt's, not a stranger's."""
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    backup = tmp_path / f"memory.db{BACKUP_SUFFIX}"
    backup.hardlink_to(store)

    outcome = await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert outcome.swapped
    assert _meta(backup)["dimensions"] == str(_OLD)


async def test_a_sidecar_beside_the_store_refuses_before_any_embedding(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    (tmp_path / "memory.db-wal").write_bytes(b"committed pages a rename would destroy")

    embedder = _CountingEmbedder()
    with pytest.raises(IncompatibleStateError, match="another process") as caught:
        await Reembedder(store=store, embedder=embedder).run()

    assert embedder.embedded == 0
    assert "stop whatever has" in caught.value.operator_action


async def test_a_wal_mode_store_refuses_before_any_embedding(tmp_path: Path) -> None:
    """WAL survives a close in the header, so it presents as sidecar-free."""
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    conn = sqlite3.connect(str(store))
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    finally:
        conn.close()
    assert not (tmp_path / "memory.db-wal").exists()

    embedder = _CountingEmbedder()
    with pytest.raises(IncompatibleStateError, match="WAL mode"):
        await Reembedder(store=store, embedder=embedder).run()

    assert embedder.embedded == 0
    assert _meta(store)["dimensions"] == str(_OLD)


async def test_an_absent_store_is_refused(tmp_path: Path) -> None:
    with pytest.raises(MemoryStoreError, match="no memory store at"):
        Reembedder(store=tmp_path / "memory.db", embedder=HashingEmbedder(dimensions=_NEW)).plan()


async def test_a_file_that_is_not_a_memory_store_is_refused(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    store.write_text("not a database")

    with pytest.raises(MemoryStoreError):
        Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).plan()


async def test_a_path_the_driver_refuses_outright_is_still_a_memory_store_error() -> None:
    """A path with an embedded NUL leaves ``sqlite3.connect`` as a ``ValueError``.

    Neither a ``sqlite3.Error`` nor an ``OSError``, so a clause catching only those
    lets a bare builtin escape the ``MemoryStoreError`` boundary ``_connect``
    documents (#1933). The private function is exercised directly because no public
    caller reaches it with such a path: ``plan`` gates on ``Path.is_file()``, which
    swallows the ``ValueError`` and answers ``False``, so the run stops at "there is
    no memory store at" — and every other call site opens a path this class derived
    from one that already opened. No filesystem is touched.
    """
    with pytest.raises(MemoryStoreError, match="failed to open"):
        reembed_module._connect(Path("memory\x00.db"))


async def test_an_undecodable_record_aborts_and_names_it(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    conn = sqlite3.connect(str(store))
    try:
        conn.execute("UPDATE records SET data = ? WHERE id = 'a'", ('{"broken": true}',))
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(MemoryStoreError, match="'a'"):
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert _meta(store)["dimensions"] == str(_OLD)


#: A score whose one stamp names a person other than the owner: one a constructor builds
#: and no write may store (ADR-0417 §10:1).
_SAMS_SCORE: Final = Score.of(
    Stamp(speaker="person:sam", viewers=Viewers.named(("person:sam",)), sureness=Sureness.NORMAL)
).model_dump_json()

#: Rows a constructor reads but the store's reads refuse, each by the SQL that plants it
#: over a stored record's text, with the record it is planted over.
_STORAGE_INVALID: Final[dict[str, tuple[str, tuple[object, ...], str]]] = {
    # ADR-0417 §9:1: the record's say, level and placement where it stores a score, as
    # the constructor's conversion (§9:3) would read them.
    "legacy-triple": (
        "json_set(json_remove(data, '$.score'), '$.say', json(?), '$.level', ?, "
        "'$.placement', json(?))",
        (
            Say.owner().model_dump_json(),
            LOWERS_NOTHING.value,
            Placement().model_dump_json(),
        ),
        "memory",
    ),
    "stamp-naming-sam": ("json_set(data, '$.score', json(?))", (_SAMS_SCORE,), "memory"),
    # A part's score (§6:2), the record's own left as written.
    "nested-stamp-naming-sam": (
        "json_set(data, '$.processing_record.trigger.score', json(?))",
        (_SAMS_SCORE,),
        "episode",
    ),
}


@pytest.mark.parametrize("planted", list(_STORAGE_INVALID))
async def test_a_row_the_store_refuses_aborts_before_anything_is_replaced(
    tmp_path: Path, planted: str
) -> None:
    """ADR-0417 §9:1, §10:1-§10:2: re-embedding decodes as the store's reads do.

    A row a constructor would read (converting a say, a level and a placement, or
    taking a stamp naming another person, the record's own or a part's) but the store's
    reads refuse is refused by id before it is embedded or copied, and the live store is
    neither replaced nor retagged."""
    sql, params, kind = _STORAGE_INVALID[planted]
    store = tmp_path / "memory.db"
    planted_over = _record("a", "espresso") if kind == "memory" else _activation_episode("a")
    await _seed(store, [planted_over, _record("b", "tea")])
    conn = sqlite3.connect(str(store))
    try:
        conn.execute(f"UPDATE records SET data = {sql} WHERE id = 'a'", params)  # noqa: S608 — module literals
        conn.commit()
        (stored,) = conn.execute("SELECT data FROM records WHERE id = 'a'").fetchone()
    finally:
        conn.close()
    # The row is one the record's constructor reads: only the store's checks refuse it.
    assert TypeAdapter(MemoryRecord).validate_json(stored).id == "a"
    with pytest.raises(MemoryStoreError):
        SqliteMemoryStore._decode(stored)

    with pytest.raises(MemoryStoreError, match="'a'"):
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert _meta(store)["dimensions"] == str(_OLD)
    assert not (tmp_path / f"memory.db{BACKUP_SUFFIX}").exists()
    assert _read(store, "SELECT data FROM records WHERE id = 'a'") == [(stored,)]


class _WrongWidthEmbedder:
    """Returns vectors of the wrong width, which must not reach the store."""

    model_id = "wrong-width"
    dimensions = _NEW

    async def embed(self, texts: Sequence[str]) -> list[Embedding]:
        return [[0.0] * (_NEW + 1) for _ in texts]


async def test_a_wrong_shaped_batch_from_the_embedder_aborts(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])

    embedder: Embedder = _WrongWidthEmbedder()
    with pytest.raises(MemoryStoreError, match="expected 16"):
        await Reembedder(store=store, embedder=embedder).run()

    assert _meta(store)["dimensions"] == str(_OLD)


async def test_progress_is_reported_per_committed_chunk(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(5)])
    seen: list[tuple[int, int]] = []

    def record_progress(done: int, total: int) -> None:
        seen.append((done, total))

    await Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2).run(
        progress=record_progress
    )

    assert seen == [(2, 5), (4, 5), (5, 5)]


async def test_a_plan_reports_what_a_run_would_do(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(3)])

    plan = Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).plan()

    assert plan.required
    assert plan.source_model == f"hashing-{_OLD}"
    assert plan.source_dimensions == _OLD
    assert plan.target_model == f"hashing-{_NEW}"
    assert plan.records == 3
    assert plan.resumable == 0
    assert plan.outstanding == 3
    assert plan.work.name == f"memory.db{WORK_SUFFIX}"
    assert plan.backup.name == f"memory.db{BACKUP_SUFFIX}"


def test_a_batch_size_below_one_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="batch_size"):
        Reembedder(
            store=tmp_path / "memory.db",
            embedder=HashingEmbedder(dimensions=_NEW),
            batch_size=0,
        )


async def test_an_empty_store_migrates_to_the_new_tag(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [])

    target = HashingEmbedder(dimensions=_NEW)
    outcome = await Reembedder(store=store, embedder=target).run()

    assert outcome.swapped
    assert outcome.embedded == 0
    assert _meta(store) == {"embedding_model": target.model_id, "dimensions": str(_NEW)}


async def test_a_store_with_unreadable_metadata_is_reported_not_a_traceback(
    tmp_path: Path,
) -> None:
    """Every ``meta`` value is text somebody could have edited (review round 1)."""
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    conn = sqlite3.connect(str(store))
    try:
        conn.execute("UPDATE meta SET value = 'unknown' WHERE key = 'dimensions'")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(MemoryStoreError, match="not a number"):
        Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).plan()


async def test_a_work_store_with_an_unreadable_cursor_is_discarded(tmp_path: Path) -> None:
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    conn = sqlite3.connect(str(work))
    try:
        conn.execute("UPDATE meta SET value = 'halfway' WHERE key = 'reembed_cursor'")
        conn.commit()
    finally:
        conn.close()

    # Unusable is unusable: the work store is discarded, exactly as it is when its
    # target or its source fingerprint does not match.
    outcome = await Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2).run()

    assert outcome.resumed == 0
    assert outcome.embedded == 4


async def test_a_work_store_with_rows_but_no_cursor_is_discarded(tmp_path: Path) -> None:
    """Rows no cursor accounts for are damage, not progress (#738).

    The rows and the cursor commit in one transaction (ADR-0104 §2), so this
    module cannot produce the shape and external damage to the work file is what
    leaves it. Read as "resumable, from the beginning" it restarts at the first
    source row and collides with the rows already there, which fails identically
    on every retry — a permanent, opaque stall where the sibling conditions all
    discard and restart.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    conn = sqlite3.connect(str(work))
    try:
        conn.execute("DELETE FROM meta WHERE key = 'reembed_cursor'")
        conn.commit()
    finally:
        conn.close()
    # The shape under test, asserted rather than assumed: rows present, and no
    # cursor accounting for them.
    assert _read(work, "SELECT count(*) FROM records") == [(2,)]
    assert "reembed_cursor" not in _meta(work)

    reembedder = Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2)
    assert reembedder.plan().resumable == 0
    outcome = await reembedder.run()

    assert outcome.resumed == 0
    assert outcome.embedded == 4
    assert outcome.swapped
    assert _meta(store)["dimensions"] == str(_NEW)
    assert len(_read(store, "SELECT rowid FROM records")) == 4


async def test_a_work_store_whose_cursor_does_not_account_for_its_rows_is_discarded(
    tmp_path: Path,
) -> None:
    """The other way for the two to disagree, and the same answer (review round 3).

    ADR-0104 §2 commits the rows and the cursor naming the last source ``rowid``
    copied in one transaction, "so the recorded cursor can never claim progress
    the work store does not hold". External damage can break that with a cursor
    that parses perfectly: pointing below the rows it should name, it resumes into
    rows already present, which is the same permanent failure #738 names.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    conn = sqlite3.connect(str(work))
    try:
        conn.execute("UPDATE meta SET value = '0' WHERE key = 'reembed_cursor'")
        conn.commit()
    finally:
        conn.close()
    # The shape under test: a readable cursor, and rows it does not account for.
    assert _read(work, "SELECT max(rowid) FROM records") == [(2,)]
    assert _meta(work)["reembed_cursor"] == "0"

    reembedder = Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2)
    assert reembedder.plan().resumable == 0
    outcome = await reembedder.run()

    assert outcome.resumed == 0
    assert outcome.embedded == 4
    assert outcome.swapped
    assert len(_read(store, "SELECT rowid FROM records")) == 4


async def test_a_work_store_from_an_older_schema_is_discarded_rather_than_resumed(
    tmp_path: Path,
) -> None:
    """An upgrade between two attempts, which is the one route needing no damage.

    ``_prepare_work`` builds a work store by constructing a
    :class:`SqliteMemoryStore` on it and never rebuilds it on a resume, so the file
    carries the schema of the build that made it. The live store is read here
    through plain connections and is never opened by the store class, so an upgrade
    does not touch it and :func:`_fingerprint` does not move — the work file stays
    inheritable by every other condition while the copy has gained a column and a
    table it has no place for.

    Simulated by taking the two ADR-0237 added back off a half-built work store,
    which is what a file left by the previous build holds. Read as resumable it
    raises ``MemoryStoreError`` on its first insert and raises it identically on
    every retry: the permanent stall #738 names, reached without any damage. The
    answer is ADR-0104 §2's for every unusable work store — discard and restart —
    so all four records are re-embedded rather than the two left behind.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    before = reembed_module._fingerprint(store)
    conn = sqlite3.connect(str(work))
    try:
        conn.execute("ALTER TABLE records DROP COLUMN occurred_at")
        conn.commit()
    finally:
        conn.close()
    # The shape under test, asserted rather than assumed: a work store every other
    # condition would inherit — rows, a cursor accounting for them, the same target
    # — that this build cannot write into.
    assert _read(work, "SELECT count(*) FROM records") == [(2,)]
    assert _meta(work)["reembed_cursor"] == "2"
    assert "occurred_at" not in {row[1] for row in _read(work, "PRAGMA table_info(records)")}
    assert reembed_module._fingerprint(store) == before, (
        "the live store is untouched between the attempts, so nothing but the work "
        "store's own schema can make this run discard it"
    )

    reembedder = Reembedder(store=store, embedder=_CountingEmbedder(), batch_size=2)
    assert reembedder.plan().resumable == 0
    outcome = await reembedder.run()

    assert outcome.resumed == 0
    assert outcome.embedded == 4
    assert outcome.swapped
    assert len(_read(store, "SELECT rowid FROM records")) == 4
    assert "occurred_at" in {row[1] for row in _read(store, "PRAGMA table_info(records)")}, (
        "the swapped store carries the current schema — the column the discarded work "
        "file had lost is back"
    )


async def test_a_cursor_lost_after_the_plan_restarts_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same rule at the second gate, where a plan can go stale (#738).

    ``_resumable`` reports nothing to keep for a cursorless work store, so
    ``_prepare_work`` reaches its own cursor read with a positive count only when
    the file changed under the plan. It discards there too — and the run then
    reports the restart it actually did: nothing carried over, and progress that
    counts from zero rather than from a figure the work store no longer holds
    (review round 1).
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    conn = sqlite3.connect(str(work))
    try:
        conn.execute("DELETE FROM meta WHERE key = 'reembed_cursor'")
        conn.commit()
    finally:
        conn.close()
    # A plan taken before the damage and acted on after it. The window between
    # `plan()` and `_prepare_work()` is real but too narrow to hit by writing to
    # the file, so the stale count is injected where the plan reads it.
    monkeypatch.setattr(Reembedder, "_resumable", lambda _self: 2)

    seen: list[tuple[int, int]] = []

    def record_progress(done: int, total: int) -> None:
        seen.append((done, total))

    resumed_target = _CountingEmbedder()
    outcome = await Reembedder(store=store, embedder=resumed_target, batch_size=2).run(
        progress=record_progress
    )

    assert outcome.plan.resumable == 2  # the plan as taken, not rewritten after the fact
    assert outcome.resumed == 0  # what was actually inherited: nothing
    assert outcome.embedded == 4
    assert resumed_target.embedded == 4
    assert seen == [(2, 4), (4, 4)]
    assert outcome.swapped
    assert len(_read(store, "SELECT rowid FROM records")) == 4


async def test_what_is_reported_as_resumed_is_what_the_work_store_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plan counts a moment before the copy; the work store is what is copied.

    Stale the other way from the case above: the plan under-counts what the work
    store carries. ``resumed`` and every progress call are read off the store at
    ``_prepare_work`` rather than off the plan, so neither can report rows the
    store does not hold or omit rows it does (review round 2).
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record(str(index), f"memory {index}") for index in range(4)])

    broken = _CountingEmbedder(fail_after=2)
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await Reembedder(store=store, embedder=broken, batch_size=2).run()

    # Two rows and a cursor naming the second are on disk; the plan says one.
    work = tmp_path / f"memory.db{WORK_SUFFIX}"
    assert _read(work, "SELECT count(*) FROM records") == [(2,)]
    monkeypatch.setattr(Reembedder, "_resumable", lambda _self: 1)

    seen: list[tuple[int, int]] = []

    def record_progress(done: int, total: int) -> None:
        seen.append((done, total))

    resumed_target = _CountingEmbedder()
    outcome = await Reembedder(store=store, embedder=resumed_target, batch_size=2).run(
        progress=record_progress
    )

    assert outcome.plan.resumable == 1
    assert outcome.resumed == 2
    assert outcome.embedded == 2
    assert resumed_target.embedded == 2
    assert seen == [(4, 4)]
    assert outcome.swapped
    assert len(_read(store, "SELECT rowid FROM records")) == 4


async def test_a_source_written_after_verification_is_not_swapped_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The gap between the re-read and the rename, narrowed (review round 1, finding 2).

    The instance lock stops the hub but is advisory (ADR-0083 §10), so it does not
    stop a ``sqlite3`` shell left open on the same machine. A write landing in this
    window would otherwise be thrown away by the rename with nothing reporting it.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    verify = reembed_module._verify

    def _verify_then_write(
        source: sqlite3.Connection,
        work: sqlite3.Connection,
        plan: ReembedPlan,
        embedder: Embedder,
        columns: str,
    ) -> None:
        verify(source, work, plan, embedder, columns)
        late = _record("late", "written behind the lock's back")
        interloper = sqlite3.connect(str(store))
        try:
            interloper.execute(
                "INSERT INTO records(id, kind, data) VALUES (?, ?, ?)",
                (late.id, late.kind, late.model_dump_json()),
            )
            interloper.commit()
        finally:
            interloper.close()

    monkeypatch.setattr(reembed_module, "_verify", _verify_then_write)

    with pytest.raises(MemoryStoreError, match="changed while the re-embedded store"):
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    # The write survived, and the live store was not replaced by a copy missing it.
    assert _meta(store)["dimensions"] == str(_OLD)
    assert len(_read(store, "SELECT rowid FROM records")) == 2


async def test_a_same_sized_write_after_verification_is_still_caught(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The stat fields alone would miss this (review round 2, finding 2).

    A same-sized update inside one timestamp tick leaves inode, size and
    ``st_mtime_ns`` where they were. SQLite's file change counter moves anyway,
    which is why the fingerprint reads it.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    verify = reembed_module._verify

    def _verify_then_overwrite(
        source: sqlite3.Connection,
        work: sqlite3.Connection,
        plan: ReembedPlan,
        embedder: Embedder,
        columns: str,
    ) -> None:
        verify(source, work, plan, embedder, columns)
        before = store.stat()
        interloper = sqlite3.connect(str(store))
        try:
            # Same id, same-length content: the row is rewritten in place.
            interloper.execute(
                "UPDATE records SET data = ? WHERE id = 'a'",
                (_record("a", "ESPRESSO").model_dump_json(),),
            )
            interloper.commit()
        finally:
            interloper.close()
        # The premise of the case: the stat fields did not move.
        after = store.stat()
        assert (after.st_ino, after.st_size) == (before.st_ino, before.st_size)

    monkeypatch.setattr(reembed_module, "_verify", _verify_then_overwrite)

    with pytest.raises(MemoryStoreError, match="changed while the re-embedded store"):
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert _meta(store)["dimensions"] == str(_OLD)


async def test_a_record_at_rowid_zero_or_below_is_migrated(tmp_path: Path) -> None:
    """``rowid`` is an explicit primary key here, so it need not be positive.

    Reviewed as minor (round 2, finding 3) and fixed rather than filed because the
    fix removes a sentinel instead of adding one: SQLite has no integer below its
    own minimum ``rowid``, so ``0`` as "nothing copied yet" silently skipped every
    row at or below it and surfaced as a count mismatch nobody could act on.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record("positive", "espresso")])
    conn = sqlite3.connect(str(store))
    try:
        for rowid, record_id in ((0, "zero"), (-5, "negative")):
            record = _record(record_id, f"memory at rowid {rowid}")
            conn.execute(
                "INSERT INTO records(rowid, id, kind, data) VALUES (?, ?, ?, ?)",
                (rowid, record.id, record.kind, record.model_dump_json()),
            )
        conn.commit()
    finally:
        conn.close()

    outcome = await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert outcome.swapped
    assert outcome.embedded == 3
    assert _read(store, "SELECT rowid FROM records ORDER BY rowid") == [(-5,), (0,), (1,)]


async def test_an_unflushable_rename_is_a_warning_not_a_failed_migration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Directory ``fsync`` is refused on some filesystems (review round 2, finding 1)."""
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])

    real = os.fsync

    def _refuse_directories(fd: int) -> None:
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError(errno.EINVAL, "fsync not supported on this filesystem")
        real(fd)

    monkeypatch.setattr(os, "fsync", _refuse_directories)

    outcome = await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    # The swap *happened*. Only its durability is unconfirmed, and the two are
    # different facts.
    assert outcome.swapped
    assert not outcome.durable
    assert _meta(store)["dimensions"] == str(_NEW)


async def test_a_symlinked_backup_path_is_refused_and_the_original_survives(
    tmp_path: Path,
) -> None:
    """A symlink is a name for the path, not for the inode (review round 3, blocker).

    ``Path.stat`` follows it and reports the live store's inode, so it looked like
    a previous attempt's own hard link. After the rename it would resolve to the
    *new* store, leaving the old inode with no name at all — the migration would
    delete the thing it reports having kept, and say so in the same breath.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    backup = tmp_path / f"memory.db{BACKUP_SUFFIX}"
    backup.symlink_to(store)

    with pytest.raises(IncompatibleStateError, match="has nowhere to go") as caught:
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert "hard link" in caught.value.expected
    # Nothing was swapped, so the original is still the live store rather than a
    # dangling name for one that was unlinked.
    assert _meta(store)["dimensions"] == str(_OLD)
    assert backup.is_symlink()


async def test_a_backup_path_on_another_inode_is_refused_even_at_the_same_number(
    tmp_path: Path,
) -> None:
    """The check reads the device too: an inode number is unique per filesystem."""
    store = tmp_path / "memory.db"
    await _seed(store, [_record("a", "espresso")])
    backup = tmp_path / f"memory.db{BACKUP_SUFFIX}"
    backup.write_text("a different file that happens to be here")

    with pytest.raises(IncompatibleStateError, match="has nowhere to go"):
        await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert backup.read_text() == "a different file that happens to be here"


async def test_the_stamps_and_the_issuer_survive_the_swap(tmp_path: Path) -> None:
    """ADR-0219 §10's re-embedding pin, and it is two assertions for two failures.

    This module copies an **explicit column list** and re-derives the derived
    columns from each decoded record, so a column it is not told about is dropped at
    the swap. A record's ``revision`` is store-authored and deliberately outside the
    payload (§1), so it cannot be re-derived from anything: dropped, the swapped
    store would start every row at the reserved ``0`` and every conditional write a
    caller was holding across the migration would be refused for a change that never
    happened.

    The issuer is the second half and is not implied by the first. Carrying the
    stamps but not the counter leaves the swapped store issuing from zero, which
    reissues every value the old store had handed out — §1's hole reopened through
    an ordinary operational migration rather than through any write. The record is
    **rewritten** before the migration precisely so its stamp is not the store's
    first, and a stamp a *deleted* row took is what the surviving rows cannot record.
    """
    store = tmp_path / "memory.db"
    await _seed(store, [_record("kept", "espresso"), _record("doomed", "decaf")])

    live = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=store, embedder=HashingEmbedder(dimensions=_OLD)
    )
    try:
        # "kept" is rewritten so its stamp is not the store's first, and "doomed" is
        # rewritten after it so the **highest** stamp in the store is the one that is
        # then destroyed with the row holding it. That is the value no surviving row
        # records, which is what an issuer rebuilt from the rows present would hand
        # out again on the very next write.
        issued: set[int] = {record.revision for record in await live.export()}
        await live.add(_record("kept", "espresso, revised"))
        await live.add(_record("doomed", "decaf, revised"))
        before = await live.get("kept")
        doomed = await live.get("doomed")
        assert before is not None
        assert doomed is not None
        issued |= {before.revision, doomed.revision}
        assert len(issued) == 4, f"the four writes did not take four stamps: {sorted(issued)}"
        await live.delete("doomed")
    finally:
        live.close()

    outcome = await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()
    assert outcome.swapped

    swapped = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=store, embedder=HashingEmbedder(dimensions=_NEW)
    )
    try:
        after = await swapped.get("kept")
        assert after is not None
        assert after.revision == before.revision, (
            "the swap moved a record's stamp, so a conditional write a caller was "
            "holding across the migration is refused for a change that never happened"
        )

        await swapped.add(_record("fresh", "cortado"))
        stamped = await swapped.get("fresh")
        assert stamped is not None
        assert stamped.revision not in issued, (
            "the first write after the swap took a stamp the replaced store had "
            "already issued — the issuer was not carried across"
        )
    finally:
        swapped.close()


async def test_reembedding_preserves_processing_record_marker_and_digest(tmp_path: Path) -> None:
    path = tmp_path / "memory.db"
    await _seed(path, [_activation_episode("activation", completed=False)])
    original = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=HashingEmbedder(dimensions=_OLD)
    )
    try:
        before = await original.episode_chunk("activation")
    finally:
        original.close()
    assert before is not None
    outcome = await Reembedder(store=path, embedder=HashingEmbedder(dimensions=_NEW)).run()
    assert outcome.swapped
    assert _read(path, "SELECT version FROM episode_record_format") == [(MEMORY_RECORD_FORMAT,)]
    opened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=HashingEmbedder(dimensions=_NEW)
    )
    try:
        assert await opened.episode_chunk("activation") == before
        # ADR-0284 §6:1: the failed episode is read like any other.
        assert [record.id for record in (await opened.search("coffee")).records] == ["activation"]
    finally:
        opened.close()


async def test_reembedding_carries_an_open_episode_without_a_vector(tmp_path: Path) -> None:
    """ADR-0286 §12:4-§12:5: the rebuild embeds no open episode and keeps it open.

    The swap's verification holds every frozen record, and no open one, to a vector,
    and checks the open column against each blob, so the swapped store still passes
    over the open episode and still holds the walk at it.
    """
    path = tmp_path / "memory.db"
    await _seed(path, [_on_channel("frozen"), _open_episode("open"), _on_channel("after")])

    outcome = await Reembedder(store=path, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert outcome.swapped
    assert _read(path, "SELECT id, is_open FROM records ORDER BY rowid") == [
        ("frozen", 0),
        ("open", 1),
        ("after", 0),
    ]
    assert _read(path, "SELECT COUNT(*) FROM vec_records") == [(2,)]
    opened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=HashingEmbedder(dimensions=_NEW)
    )
    try:
        assert [entry.record.id for entry in await opened.open_episodes(limit=10)] == ["open"]
        page = await opened.channel_episodes(_CHANNEL_A, limit=10)
        assert [entry.record.id for entry in page.entries] == ["frozen", "after"]
        chunk = await opened.walk_records("walk", limit=10)
        assert [record.id for record in chunk.records] == ["frozen"]
    finally:
        opened.close()


async def test_reembed_reports_a_corrupt_format_marker_as_a_store_error(tmp_path: Path) -> None:
    path = tmp_path / "memory.db"
    await _seed(path, [_record("one", "coffee")])
    with sqlite3.connect(path) as conn:
        conn.execute("ALTER TABLE episode_record_format RENAME COLUMN version TO broken")
    before = path.read_bytes()
    with pytest.raises(MemoryStoreError, match="cannot read episode record format"):
        await Reembedder(store=path, embedder=HashingEmbedder(dimensions=_NEW)).run()
    assert path.read_bytes() == before


def _channel_store(path: Path, dimensions: int) -> SqliteMemoryStore:
    return SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=HashingEmbedder(dimensions=dimensions)
    )


async def test_reembedding_keeps_channels_and_never_reissues_a_number(tmp_path: Path) -> None:
    """ADR-0283 §1 across a build-and-swap: the channel columns and the counter come along.

    The top-numbered episode is deleted before the run, so a swapped store whose
    ``AUTOINCREMENT`` mark was rebuilt from the rows it was given would issue that
    number again; and a copy that left the channel columns ``NULL`` would read the
    channel as empty while every record round-tripped intact.
    """
    path = tmp_path / "memory.db"
    await _seed(path, [_on_channel(f"a{index}") for index in range(3)])
    original = _channel_store(path, _OLD)
    try:
        held = await original.channel_episode_ids(_CHANNEL_A, limit=10)
        await original.delete("a2")
    finally:
        original.close()

    outcome = await Reembedder(store=path, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert outcome.swapped
    opened = _channel_store(path, _NEW)
    try:
        page = await opened.channel_episodes(_CHANNEL_A, limit=10)
        assert [(entry.record.id, entry.number) for entry in page.entries] == [
            (entry.episode_id, entry.number) for entry in held[:2]
        ]
        await opened.add(_on_channel("after"))
        (after,) = await opened.channel_episode_ids(_CHANNEL_A, after=held[1].number, limit=10)
        assert after.episode_id == "after"
        assert after.number > held[2].number
    finally:
        opened.close()


async def test_reembedding_refuses_a_store_whose_counter_fell_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The verification catches a swapped store standing below the live one's counter."""
    path = tmp_path / "memory.db"
    await _seed(path, [_on_channel(f"a{index}") for index in range(3)])
    original = _channel_store(path, _OLD)
    try:
        await original.delete("a2")
    finally:
        original.close()
    finalise = Reembedder._finalise

    def _forgetful(self: Reembedder, source: sqlite3.Connection, work: sqlite3.Connection) -> None:
        finalise(self, source, work)
        work.execute("UPDATE sqlite_sequence SET seq = 1 WHERE name = 'records'")

    monkeypatch.setattr(Reembedder, "_finalise", _forgetful)
    before = path.read_bytes()

    with pytest.raises(MemoryStoreError, match="record counter"):
        await Reembedder(store=path, embedder=HashingEmbedder(dimensions=_NEW)).run()

    assert path.read_bytes() == before


async def test_a_memorys_labels_are_re_embedded_beside_its_wording(tmp_path: Path) -> None:
    """ADR-0345 §7:4: the rebuild embeds each label in the target space, one row each."""
    store = tmp_path / "memory.db"
    labels = tuple(
        SituationLabel(text=text, added_at=_WHEN, added_by=MemoryWriterName.OBSERVER)
        for text in ("when travelling", "at the dentist")
    )
    labelled = _record("labelled", "a window seat").model_copy(update={"labels": labels})
    await _seed(store, [labelled, _record("plain", "an aisle seat")])

    await Reembedder(store=store, embedder=HashingEmbedder(dimensions=_NEW)).run()

    rows = _read(
        store,
        "SELECT l.text, v.embedding FROM situation_labels l "
        "JOIN vec_situation_labels v ON v.rowid = l.label_rowid ORDER BY l.label_rowid",
    )
    # Each label's own embedding in the target space, never its memory's wording's.
    target = await HashingEmbedder(dimensions=_NEW).embed(["when travelling", "at the dentist"])
    assert rows == [
        ("when travelling", sqlite_vec.serialize_float32(list(target[0]))),
        ("at the dentist", sqlite_vec.serialize_float32(list(target[1]))),
    ]
