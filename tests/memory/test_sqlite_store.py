"""Tests for the persistent SQLite-backed MemoryStore.

These touch the filesystem and the native ``sqlite-vec`` extension, so the module
is marked ``integration``. They use the deterministic ``HashingEmbedder`` so
retrieval is reproducible and offline.
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import json
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal, cast

import pytest
import sqlite_vec
import structlog
from aged_store import (
    AgedStoreSpec,
    ClusteredEmbedder,
    Instants,
    filtered_neighbours,
    install,
    plant,
)
from memory_store_contract import (
    _BEYOND_MARGIN,
    _CHANNEL_A,
    MemoryStoreContract,
    _activation_episode,
    _appended,
    _frozen,
    _on_channel,
    _open_episode,
)
from pydantic import ValidationError

from ai_assistant.core.errors import (
    CrossHomeWriteError,
    EmbeddingDeadlineExpiredError,
    IncompatibleStateError,
    MemoryStoreConflictError,
    MemoryStoreEmbeddingExpiredError,
    MemoryStoreError,
    MemoryStoreStaleError,
)
from ai_assistant.core.protocols import MemoryStore
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    Attestation,
    BeliefBand,
    EpisodicMemory,
    Memory,
    MemoryKind,
    MemoryRecord,
    MemorySource,
    MemorySupport,
    MemoryWrite,
    MemoryWriteMode,
    MemoryWriterName,
    PeopleSet,
    Placement,
    PlacementSetter,
    Provenance,
    RecordHome,
    Say,
    Score,
    Sight,
    SightMode,
    SituationLabel,
    Stamp,
    Validity,
    Viewers,
    band_of,
)
from ai_assistant.memory import SqliteMemoryStore
from ai_assistant.memory._home_columns import score_home
from ai_assistant.memory._sight import made_by
from ai_assistant.memory._walk import mint_position
from ai_assistant.memory.sqlite_store import (
    _VEC_KNN_MAX_K,
    _run_to_completion,
)
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeTraceSink
from ai_assistant.testing.cancellation import (
    ResourceLog,
    SuspendedMidWrite,
    ThreadSuspension,
    worker_finished_before_the_first_check,
)
from ai_assistant.testing.memories import (
    confirmed_support,
    memory,
    memory_in_band,
    remembered_support,
    said_support,
    sourced_support,
)
from ai_assistant.testing.scores import (
    OWNERS_SAY,
    STRANGERS_STAMPS,
    message_score,
    rescored,
)
from sight_equivalence import SIGHTS

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Mapping, Sequence

    from ai_assistant.core.protocols import Embedder
    from ai_assistant.core.types import Embedding
    from ai_assistant.testing.cancellation import SuspendedCall

pytestmark = pytest.mark.integration

_WHEN = datetime(2026, 1, 1, tzinfo=UTC)
_NOW = datetime(2026, 6, 1, tzinfo=UTC)
#: When the instant-column cases' episode occurred, comfortably before ``_NOW`` so
#: nothing is accidentally unreadable.
_MARCH = datetime(2026, 3, 1, tzinfo=UTC)
#: How long ``_GatedEmbedder`` waits for a call to arrive before declaring the
#: scenario broken. Generous — only reached when a case has already hung.
_GATE_SECONDS = 5.0
#: How long the first opener holds the meta-insert window open once it has
#: announced itself. A *bound* on how long the second is given to arrive and
#: collide, not a synchronisation primitive — the ordering comes from the
#: announcement. Under ``sqlite3.connect``'s 5.0 s default busy timeout, so a
#: blocked ``BEGIN IMMEDIATE`` waits it out rather than giving up.
_SETUP_HOLD_SECONDS = 1.0


def _fixed_now() -> datetime:
    return _NOW


def _journal_mode(database: Path) -> int | None:
    """The permission bits of the rollback journal beside ``database``, or ``None``."""
    journal = database.with_name(f"{database.name}-journal")
    return journal.stat().st_mode & 0o777 if journal.exists() else None


def _provenance(
    *, source: MemorySource = MemorySource.OBSERVED, last_updated: datetime = _WHEN
) -> Provenance:
    certain = source is MemorySource.USER_ASSERTED
    return Provenance(source=source, confidence=1.0 if certain else 0.6, last_updated=last_updated)


def _support(source: MemorySource, last_updated: datetime) -> MemorySupport:
    """One support in the band ``source`` names, added at ``last_updated`` (ADR-0328 §12)."""
    match band_of(source):
        case BeliefBand.ASSERTED:
            return said_support(when=last_updated, added_at=last_updated)
        case BeliefBand.ATTESTED:
            return sourced_support(
                Attestation(reported_by="source-instance", reported_at=last_updated),
                when=last_updated,
                added_at=last_updated,
            )
        case BeliefBand.DERIVED:
            return remembered_support(when=last_updated, added_at=last_updated)
        case _:  # pragma: no cover - exhaustive
            raise AssertionError(source)


def _semantic(  # noqa: PLR0913 — one keyword per record axis a case may need to vary
    record_id: str,
    content: str,
    *,
    expires_at: datetime | None = None,
    validity: Validity | None = None,
    source: MemorySource = MemorySource.OBSERVED,
    last_updated: datetime = _WHEN,
    subjects: tuple[str, ...] | None = None,
) -> MemoryRecord:
    """A memory in the band ``source`` names, resting on one support (ADR-0328 §3)."""
    return memory(
        record_id,
        content,
        _support(source, last_updated),
        expires_at=expires_at,
        validity=validity or Validity(),
        subjects=subjects,
    )


def _episode(record_id: str, content: str, *, about_person: str | None = None) -> MemoryRecord:
    """An episode, the store's other kind (ADR-0328 §2:1), stating a subject or none."""
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content=content,
        provenance=_provenance(),
        occurred_at=_WHEN,
        about_person=about_person,
    )


class _FlakyEmbedder:
    """A misbehaving embedder for exercising the store's error boundary.

    Returns valid vectors until one of the fault flags is set: ``fail`` yields a
    wrong-sized vector, ``boom`` raises (mimicking a provider outage),
    ``malformed`` returns a contract-violating result element (``None``), and
    ``expired`` raises the bounded embedder's deadline class (ADR-0118 §5) —
    which is what the wired embedder raises, not a stand-in for it.
    """

    def __init__(self) -> None:
        self._inner = HashingEmbedder(dimensions=8)
        self.fail = False
        self.boom = False
        self.malformed = False
        self.expired = False

    @property
    def model_id(self) -> str:
        return "flaky-8"

    @property
    def dimensions(self) -> int:
        return 8

    async def embed(self, texts: Sequence[str]) -> list[Embedding]:
        if self.expired:
            msg = "embedding 1 text(s) outlived its 30.0s deadline"
            raise EmbeddingDeadlineExpiredError(msg)
        if self.boom:
            msg = "provider outage"
            raise RuntimeError(msg)
        if self.malformed:
            return cast("list[Embedding]", [None for _ in texts])  # non-sized element
        if self.fail:
            return [[0.0, 0.0, 0.0] for _ in texts]  # wrong length (3 != 8)
        return await self._inner.embed(texts)


@pytest.fixture
def make_store(tmp_path: Path) -> Iterator[Callable[..., SqliteMemoryStore]]:
    """Build stores that are closed on teardown so temp files release cleanly."""
    created: list[SqliteMemoryStore] = []

    def _make(
        *,
        embedder: Embedder | None = None,
        dimensions: int = 256,
        now: Callable[[], datetime] = _fixed_now,
        name: str = "memory.db",
        sight_mode: SightMode = SightMode.COUNT,
    ) -> SqliteMemoryStore:
        store = SqliteMemoryStore(
            traces_sink=FakeTraceSink(),
            path=tmp_path / name,
            embedder=embedder if embedder is not None else HashingEmbedder(dimensions=dimensions),
            now=now,
            sight_mode=sight_mode,
        )
        created.append(store)
        return store

    yield _make
    for store in created:
        store.close()


def test_store_conforms_to_protocol(make_store: Callable[..., SqliteMemoryStore]) -> None:
    assert isinstance(make_store(), MemoryStore)


async def test_add_and_get_round_trips_typed_record(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()

    stored = _semantic("p1", "prefers concise replies")
    await store.add(stored)
    got = await store.get("p1")

    assert isinstance(got, Memory)
    assert got.id == "p1"
    assert got.model_copy(update={"revision": 0}) == stored


async def test_the_home_is_selectable_in_the_stores_own_query(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """ADR-0383 §2:2, §7:3: the home is kept in the stored record as its kind and its
    identifier, where a query over ``records`` selects on it with no further column, so
    the bound store can apply a sight before it ranks, limits, pages or counts with no
    second advance of the store's label.

    From ADR-0417's format step the record stores its score and no home: the home is
    derived from the row's score column by the functions the store registers on its
    connection (§9:2), so the query selects on those."""
    store = make_store()
    await store.add(_semantic("owners", "prefers concise replies"))
    await store.add(rescored(_semantic("shared", "the house wifi"), home=RecordHome.shared()))

    selected = {
        (kind, home_id): sorted(
            str(one)
            for (one,) in store._conn.execute(
                "SELECT id FROM records WHERE score_home_kind(score) = ? "
                "AND score_home_id(score) IS ?",
                (kind, home_id),
            )
        )
        for kind, home_id in (("person", OWNER_PERSON_ID), ("shared", None))
    }

    assert selected == {("person", OWNER_PERSON_ID): ["owners"], ("shared", None): ["shared"]}


async def test_get_missing_returns_none(make_store: Callable[..., SqliteMemoryStore]) -> None:
    store = make_store()
    assert await store.get("nope") is None


async def test_search_ranks_by_similarity_and_scores(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("c1", "coffee tea"))
    await store.add(_semantic("c2", "coffee milk"))
    await store.add(_semantic("r1", "rocket ship"))

    results = (await store.search("coffee")).records

    assert {results[0].id, results[1].id} == {"c1", "c2"}
    assert results[-1].id == "r1"
    assert results[0].relevance is not None
    assert results[0].relevance > results[-1].relevance  # type: ignore[operator]


async def test_a_blank_records_stored_vector_has_no_direction_so_vec_reports_no_distance(
    make_store: Callable[..., SqliteMemoryStore], tmp_path: Path
) -> None:
    """The premise the score arithmetic has to survive, pinned against sqlite-vec.

    ``HashingEmbedder`` sums one unit per whitespace-separated token and then
    normalises, so text carrying no token — ``""``, and anything else ``str.split``
    empties — embeds to the **zero vector**. ``vec_records`` is created
    ``distance_metric=cosine``, and cosine distance divides by each vector's
    magnitude: against a zero-magnitude row the quotient is ``0/0``, sqlite-vec
    hands SQLite a ``NaN``, and SQLite has no ``NaN`` — it renders one as ``NULL``.
    So ``v.distance`` comes back ``None`` for that row, meaning *the metric is
    undefined here*, and not "distance zero" or "distance infinite".

    **And a ``NaN`` compares false against everything**, so such a row neither
    displaces a ranked one from the KNN's top-``k`` nor is displaced by one: the
    row that took the slot first keeps it. #2355 read the trigger as an eligible
    set at or below ``k``, which is one sufficient condition — every eligible row
    comes back, this one included — but not the mechanism, and the case below
    pins the other half: written **first**, the blank row holds a slot at ``k =
    1`` against a record that actually matches. A store of any size can therefore
    serve it, which is measured in
    ``test_a_record_with_no_direction_reaches_a_result_over_a_crowded_eligible_set``.
    """
    store = make_store()
    await store.add(_semantic("blank", ""))
    await store.add(_semantic("c1", "coffee tea"))
    store.close()

    query = (await HashingEmbedder(dimensions=256).embed(["coffee"]))[0]
    raw = sqlite3.connect(tmp_path / "memory.db")
    try:
        raw.enable_load_extension(True)
        sqlite_vec.load(raw)
        raw.enable_load_extension(False)
        ranked = _knn(raw, query, k=2)
        alone = _knn(raw, query, k=1)
    finally:
        raw.close()

    assert dict(ranked)["blank"] is None
    assert isinstance(dict(ranked)["c1"], float)
    assert [record_id for record_id, _ in alone] == ["blank"]


def _knn(conn: sqlite3.Connection, query: Embedding, *, k: int) -> list[tuple[str, float | None]]:
    """``_search_sync``'s own KNN, by hand, so the distance column can be read raw."""
    rows = conn.execute(
        "SELECT r.id, v.distance FROM vec_records v JOIN records r ON r.rowid = v.rowid "
        "WHERE v.embedding MATCH ? AND k = ? ORDER BY v.distance",
        (sqlite_vec.serialize_float32(list(query)), k),
    ).fetchall()
    return [
        (str(record_id), None if distance is None else float(distance))
        for record_id, distance in rows
    ]


async def test_a_record_with_no_direction_is_served_at_the_floor_and_never_leads(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """#2355: an undefined distance is the documented floor, not a ``TypeError``.

    Before this, ``max(0.0, 1.0 - distance)`` met the ``None`` the test above pins
    and raised ``TypeError: unsupported operand type(s) for -: 'float' and
    'NoneType'`` — not a ``MemoryStoreError``, so not the class
    ``LoopEngine._retrieve`` and ``_supplement`` caught, and the turn aborted rather
    than degrading (ADR-0158 §4). The two records here are the whole eligible set
    and ``limit`` is above it, which is the shape that lets the undefined row back
    out of the KNN at all.

    It is **served, not dropped**, and the alternative was tried across a review
    round before the texts sent it back. ADR-0128 §1 rules that "what the KNN
    returns is servable, and the cut is a prefix of it"; and withholding the row
    leaves ``capped`` with no true value — §2's first clause has ``False`` on a
    short result assert that the store "holds **no** further record matching the
    call's filters and passing its read-time eligibility axes", which a withheld
    row contradicts, while its second has ``True`` mean the candidate ceiling bound
    the read, which it did not. ``0.0`` is where ``max(0.0, 1.0 - distance)``
    already puts every row no closer than orthogonal, so an undefined similarity
    joins a populated class rather than getting a value of its own.

    And it is ranked **last**: SQL sorts ``NULL`` first, so the unrankable row led
    the result until the ordering said otherwise — which contradicts ``search``'s
    "most relevant first" exactly where a caller reads the top of the list.
    """
    store = make_store()
    await store.add(_semantic("blank", ""))
    await store.add(_semantic("c1", "coffee tea"))

    found = await store.search("coffee", limit=10)

    assert [record.id for record in found.records] == ["c1", "blank"]
    assert found.records[-1].relevance == 0.0
    assert found.capped is False


async def test_a_direction_less_record_is_ranked_last_among_several_floored_ones(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """The floor is shared with orthogonal rows, and the ordering still holds.

    ``rocket ship`` scores ``0.0`` too — cosine distance ``1.0``, the same floor —
    so this pins that the undefined row is ordered against defined *distances*
    rather than against the scores they collapse to, and that the ranked row still
    leads.
    """
    store = make_store()
    await store.add(_semantic("blank", ""))
    await store.add(_semantic("r1", "rocket ship"))
    await store.add(_semantic("c1", "coffee tea"))

    records = (await store.search("coffee", limit=10)).records

    assert records[0].id == "c1"
    assert records[-1].id == "blank"
    assert [record.relevance for record in records[1:]] == [0.0, 0.0]


async def test_a_record_with_no_direction_reaches_a_result_over_a_crowded_eligible_set(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """The fault is not confined to a store smaller than the ``limit`` it is asked for.

    #2355 reasoned that "production stores hold hundreds of episodes, which is why
    this has not been seen there". That holds only while the degenerate row is not
    among the first the KNN sees: an undefined distance is never displaced from a
    top-``k`` slot it already holds, so a blank record written **before** thirty
    that match is served by a ``limit`` of five over an eligible set six times it.
    Ranked last, and the four best-matching records still lead it.

    **This is also where the slot it spent is visible** (#2363): the page's fifth
    record is the blank one rather than the fifth-best match, because that match
    was never fetched. Nothing this method does with the returned rows recovers it
    — removing the blank row from the page leaves four, not five — so the remedy
    is the second pass ADR-0128 §4 declines to pre-bless, or a write path that
    never indexes a directionless vector. ADR-0128 §2's third clause is why a full
    page carrying it breaks no promise: "a full page never asserts that the store
    holds no more eligible records below the cut".
    """
    store = make_store()
    await store.add(_semantic("blank", ""))
    for index in range(30):
        await store.add(_semantic(f"c{index}", f"coffee note {index}"))

    found = await store.search("coffee", limit=5)

    assert len(found.records) == 5
    assert found.records[-1].id == "blank"
    assert all((record.relevance or 0.0) > 0.0 for record in found.records[:4])
    assert found.records[-1].relevance == 0.0


async def test_add_overwrites_same_id(make_store: Callable[..., SqliteMemoryStore]) -> None:
    store = make_store()

    await store.add(_semantic("1", "old note about tea"))
    await store.add(_semantic("1", "new note about coffee"))

    got = await store.get("1")
    assert got is not None
    assert got.content == "new note about coffee"


async def test_search_filters_by_kind(make_store: Callable[..., SqliteMemoryStore]) -> None:
    store = make_store()
    await store.add(_semantic("s", "coffee fact"))
    await store.add(_episode("e", "coffee episode"))

    results = (await store.search("coffee", kinds=[MemoryKind.EPISODIC])).records

    assert [r.id for r in results] == ["e"]


async def test_a_band_scoped_search_reports_a_corrupt_row_as_a_store_error(
    make_store: Callable[..., SqliteMemoryStore], tmp_path: Path
) -> None:
    """A corrupt blob leaves the band-scoped read as ``MemoryStoreError``, not raw SQL.

    Both reads that reach the corrupt row are asserted, because the obligation is
    that the band filter did not *change* the failure mode: an unwrapped
    ``sqlite3`` error is not what ``core/protocols.py`` documents for a read.
    Corruption is injected against the raw file: the store only ever writes valid
    JSON, so nothing reachable through its own API produces this state, and the
    contract nonetheless names it ("a stored record is corrupt").

    Since ADR-0328 §7:11 the band is a derived column rather than a ``json_extract``
    over every row's blob, so a band-scoped search that does not select the corrupt
    row's band never decodes it, and answers from the rows it does select.
    """
    store = make_store()
    await store.add(_semantic("ok", "coffee", source=MemorySource.USER_ASSERTED))
    await store.add(_semantic("bad", "coffee too", source=MemorySource.OBSERVED))
    store.close()

    raw = sqlite3.connect(tmp_path / "memory.db")
    try:
        raw.execute("UPDATE records SET data = ? WHERE id = ?", ("{not json", "bad"))
        raw.commit()
    finally:
        raw.close()

    reopened = make_store()
    with pytest.raises(MemoryStoreError):
        await reopened.search("coffee")
    with pytest.raises(MemoryStoreError):
        await reopened.search("coffee", bands=[BeliefBand.DERIVED])
    found = await reopened.search("coffee", bands=[BeliefBand.ASSERTED])
    assert [record.id for record in found.records] == ["ok"]


#: The writes that overwrite a stored memory at its id: ``add``'s upsert, and
#: ``write_atomic``'s two modes that land on a present row (ADR-0046 §2, ADR-0219 §2).
_OverwritePath = Literal["add", "upsert", "if_unchanged"]


async def _overwrite(
    store: SqliteMemoryStore, path: _OverwritePath, record: Memory, *, read_revision: int
) -> None:
    """Overwrite ``record``'s stored row through ``path``."""
    match path:
        case "add":
            await store.add(record)
        case "upsert":
            await store.write_atomic([MemoryWrite(record=record, mode=MemoryWriteMode.UPSERT)])
        case "if_unchanged":
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=record,
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=read_revision,
                    )
                ]
            )


async def _found_in_each_band(store: SqliteMemoryStore) -> dict[BeliefBand, set[str]]:
    """The ids a ``coffee`` search scoped to each band alone finds."""
    return {
        band: {
            record.id for record in (await store.search("coffee", limit=10, bands=[band])).records
        }
        for band in BeliefBand
    }


@pytest.mark.parametrize("path", ["add", "upsert", "if_unchanged"])
@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(before, after, id=f"{before}-to-{after}")
        for before in BeliefBand
        for after in BeliefBand
        if before is not after
    ],
)
async def test_an_overwrite_that_changes_a_memorys_band_moves_it_between_band_scoped_searches(
    make_store: Callable[..., SqliteMemoryStore],
    path: _OverwritePath,
    before: BeliefBand,
    after: BeliefBand,
) -> None:
    """ADR-0328 §7:11: the persisted band is rewritten on every write of the row.

    A memory stored in one band and overwritten at its id by a version standing in
    another, promoted or demoted, is found by a search scoped to its new band and by
    none scoped to its old. ``search`` filters on the persisted ``band`` column, so an
    overwrite that left the column at the old band would keep the memory in the old
    band's search and out of the new one's. One neighbour stays in each band, so a
    scoped search that comes back without the moved memory is still answering
    (#3188 item 2).
    """
    store = make_store()
    for band in BeliefBand:
        await store.add(memory_in_band(f"stays-{band}", "coffee with oat milk", band))
    first = memory_in_band("moved", "coffee in the morning", before)
    assert first.band is before
    await store.add(first)
    stays = {band: {f"stays-{band}"} for band in BeliefBand}
    assert await _found_in_each_band(store) == stays | {before: stays[before] | {"moved"}}
    read = await store.get("moved")
    assert read is not None
    moved = memory_in_band("moved", "coffee in the morning", after)
    assert moved.band is after

    await _overwrite(store, path, moved, read_revision=read.revision)

    assert await _found_in_each_band(store) == stays | {after: stays[after] | {"moved"}}
    overwritten = await store.get("moved")
    assert isinstance(overwritten, Memory)
    assert overwritten.band is after


async def test_empty_query_matches_nothing(make_store: Callable[..., SqliteMemoryStore]) -> None:
    store = make_store()
    await store.add(_semantic("1", "some content"))
    assert (await store.search("   ")).records == ()


async def test_non_positive_limit_matches_nothing(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("1", "coffee"))

    assert (await store.search("coffee", limit=0)).records == ()
    assert (await store.search("coffee", limit=-3)).records == ()


@pytest.mark.parametrize(
    "limit",
    [
        # Under the sqlite-vec KNN ``k`` cap of 4096 today, and over the
        # *effective* ceiling this case was written against, when the store still
        # multiplied it by an over-fetch of 8 (ADR-0128 §1 removed that). Kept as
        # the plausible-misconfiguration end of the range.
        1_000,
        # The value the issue theorised the crash against (signed 64-bit bind
        # range); the same clamp covers it.
        1_152_921_504_606_846_975,
    ],
)
async def test_over_large_limit_serves_instead_of_overflowing_knn(
    make_store: Callable[..., SqliteMemoryStore],
    limit: int,
) -> None:
    # Unclamped, a ``limit`` past sqlite-vec's KNN ``k`` cap of 4096 raises an
    # opaque ``sqlite3.OperationalError`` on the binding rather than returning
    # (issue #115). The clamp turns it into a clean result — no allocation the size
    # of the limit, and no crash. Since ADR-0128 §2 that clamp is also reportable:
    # where it shortens a result below ``limit`` the store says so through
    # ``capped``, which both limits here are far too sparse a store to reach.
    store = make_store()
    await store.add(_semantic("c1", "coffee tea"))
    await store.add(_semantic("c2", "coffee milk"))

    results = (await store.search("coffee", limit=limit)).records

    assert {record.id for record in results} == {"c1", "c2"}


async def test_failed_write_leaves_store_unchanged(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    embedder = _FlakyEmbedder()
    store = make_store(embedder=embedder)
    await store.add(_semantic("1", "original content"))

    embedder.fail = True
    with pytest.raises(MemoryStoreError):
        await store.add(_semantic("1", "corrupt overwrite"))

    embedder.fail = False
    got = await store.get("1")
    assert got is not None
    assert got.content == "original content"  # the failed overwrite did not apply
    assert [r.id for r in (await store.search("original")).records] == ["1"]  # still consistent


async def test_rollback_on_mid_transaction_failure(
    make_store: Callable[..., SqliteMemoryStore],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = make_store()
    await store.add(_semantic("1", "original content"))

    # A malformed serialized vector makes the vec_records INSERT fail *after* the
    # record UPDATE/DELETE in an overwrite, so this exercises the rollback path
    # itself (not the up-front length guard).
    monkeypatch.setattr(
        "ai_assistant.memory.sqlite_store.sqlite_vec.serialize_float32",
        lambda _vector: b"\x00",
    )
    with pytest.raises(MemoryStoreError):
        await store.add(_semantic("1", "overwrite that fails mid-write"))

    monkeypatch.undo()
    got = await store.get("1")
    assert got is not None
    assert got.content == "original content"  # UPDATE/DELETE were rolled back


async def test_write_atomic_rolls_back_a_mid_batch_backend_failure(
    make_store: Callable[..., SqliteMemoryStore],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Fault-injection the shared suite cannot drive (ADR-0046 §Consequences): make
    # the *second* element's vector write fail mid-transaction and assert the first
    # element's row AND its vector row did not persist — proving a real rollback,
    # not per-element commits — and that the raised error is MemoryStoreError with
    # the sqlite3 exception retained as its cause, never a leaked provider error
    # (ADR-0028 §5). Without this an accidental per-element commit passes every
    # logical case while violating §4's all-or-nothing.
    store = make_store()
    real = sqlite_vec.serialize_float32
    calls = {"n": 0}

    def flaky(vector: object) -> bytes:
        calls["n"] += 1
        if calls["n"] >= 2:  # the second element's vector: a malformed blob
            return b"\x00"  # a bad float32 blob makes the vec_records INSERT raise
        return cast("bytes", real(vector))

    monkeypatch.setattr("ai_assistant.memory.sqlite_store.sqlite_vec.serialize_float32", flaky)
    with pytest.raises(MemoryStoreError) as exc_info:
        await store.write_atomic(
            [
                MemoryWrite(record=_semantic("a", "first element")),
                MemoryWrite(record=_semantic("b", "second element")),
            ]
        )
    monkeypatch.undo()

    assert not isinstance(exc_info.value, MemoryStoreConflictError)  # a fault, not a conflict
    assert isinstance(exc_info.value.__cause__, sqlite3.Error)  # sqlite3 cause retained
    assert await store.get("a") is None  # the first element rolled back...
    assert await store.get("b") is None
    # ...its record row and its vector row both, not just the payload.
    assert store._conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0
    assert store._conn.execute("SELECT COUNT(*) FROM vec_records").fetchone()[0] == 0


async def test_write_atomic_rolls_back_a_non_sqlite_mid_batch_error(
    make_store: Callable[..., SqliteMemoryStore],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A mid-transaction failure that is *not* a sqlite3.Error — serializing a
    # malformed vector raises ValueError after the first element is already
    # written — must still roll the whole batch back and surface as
    # MemoryStoreError, never escape with the transaction left open (which would
    # leave the first element a committable partial batch, breaking §4).
    store = make_store()
    real = sqlite_vec.serialize_float32
    calls = {"n": 0}

    def raises_on_second(vector: object) -> bytes:
        calls["n"] += 1
        if calls["n"] >= 2:
            msg = "not a float32 vector"
            raise ValueError(msg)
        return cast("bytes", real(vector))

    monkeypatch.setattr(
        "ai_assistant.memory.sqlite_store.sqlite_vec.serialize_float32", raises_on_second
    )
    with pytest.raises(MemoryStoreError) as exc_info:
        await store.write_atomic(
            [
                MemoryWrite(record=_semantic("a", "first element")),
                MemoryWrite(record=_semantic("b", "second element")),
            ]
        )
    monkeypatch.undo()

    assert isinstance(exc_info.value.__cause__, ValueError)  # the raw fault retained, wrapped
    assert await store.get("a") is None  # first element rolled back, not committable
    assert store._conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0
    # The transaction was closed by the rollback, so the store is still usable —
    # proof no half-open transaction lingers to commit the partial batch later.
    await store.add(_semantic("c", "still works"))
    assert await store.get("c") is not None


async def test_a_frozen_record_cannot_be_mutated_in_the_construct_then_await_window(
    tmp_path: Path,
) -> None:
    # ADR-0056 pinned add()'s snapshot boundary at the coroutine's first line so a
    # mutation made after the coroutine was built but before it was awaited would
    # be captured consistently. ADR-0068 freezes the record, so that mutation is
    # now unrepresentable and the boundary question is moot: the write can only
    # ever reflect the record as it was constructed.
    #
    # The mid-embed aliasing tears that ADR-0056/#286 and ADR-0046 §3 guarded
    # against — an embedder rewriting a submitted record's id or content while the
    # write is suspended — are likewise unrepresentable now, and the generic
    # defence is verified for this backend by
    # ``TestSqliteMemoryStoreContract.test_add_cannot_tear_on_a_mid_flight_mutation_of_its_record``.
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "boundary.db",
        embedder=HashingEmbedder(dimensions=8),
    )
    try:
        rec = _semantic("orig", "alpha")
        pending = store.add(rec)  # coroutine built; body (and the snapshot) not run yet
        with pytest.raises(ValidationError):
            rec.content = "mutated coffee"  # frozen: the window carries no mutation
        returned = await pending

        assert returned == "orig"
        got = await store.get("orig")
        assert got is not None
        assert got.content == "alpha"  # the constructed record, unchanged
        assert [r.id for r in (await store.search("alpha")).records] == ["orig"]
    finally:
        store.close()


async def test_expiry_precision_survives_at_the_datetime_range_extreme(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    # issue #289: near year 9999 a REAL POSIX-seconds column cannot resolve
    # microseconds — its ulp is tens of µs — so an expires_at one µs after now
    # would collapse onto now and the ``expires_at > now`` pre-filter would hide a
    # record that is still live. With an integer µs epoch the comparison is exact.
    expires = datetime(9999, 1, 1, tzinfo=UTC)
    just_before = datetime(9998, 12, 31, 23, 59, 59, 999_999, tzinfo=UTC)  # 1 µs earlier
    assert expires.timestamp() == just_before.timestamp()  # the float collision, proven
    store = make_store(now=lambda: just_before)
    await store.add(_semantic("edge", "coffee at the range extreme", expires_at=expires))

    assert await store.get("edge") is not None  # not expired: expires_at > now, exactly
    assert [r.id for r in (await store.search("coffee")).records] == ["edge"]  # search agrees


async def test_valid_until_precision_survives_at_the_datetime_range_extreme(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    # issue #289, the validity axis: search has no exact backstop for valid_until,
    # so a float collision at the range extreme would wrongly retire a live record.
    # A valid_until one µs after now must keep the record live in get AND search.
    valid_until = datetime(9999, 1, 1, tzinfo=UTC)
    just_before = datetime(9998, 12, 31, 23, 59, 59, 999_999, tzinfo=UTC)  # 1 µs earlier
    assert valid_until.timestamp() == just_before.timestamp()  # the float collision
    store = make_store(now=lambda: just_before)
    await store.add(
        _semantic("edge", "coffee still valid", validity=Validity(valid_until=valid_until))
    )

    assert await store.get("edge") is not None  # window still open: now < valid_until
    assert [r.id for r in (await store.search("coffee")).records] == ["edge"]


async def test_write_atomic_recovers_to_neither_write_after_a_crash(tmp_path: Path) -> None:
    # ADR-0046 §4's durability obligation, which the in-process fault test above
    # cannot reach: a process killed mid-batch (after the first transactional write,
    # before COMMIT) must recover, on reopen, to *neither* write committed — never
    # the window-close alone, the ADR-0045 §8 regression this primitive prevents.
    db = tmp_path / "crash.db"
    child = Path(__file__).parent / "_atomic_crash_child.py"

    # Run the child off the event loop: subprocess.run blocks, and the crash test
    # only needs the child to have finished before it reopens the database.
    result = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, str(child), str(db)],
        capture_output=True,
        text=True,
        check=False,
    )

    # 42 is the child's mid-batch injection point; 99 would mean the batch ran to
    # completion (no crash), 0/other a clean exit — either would void the test.
    assert result.returncode == 42, f"child did not crash mid-batch: {result.stderr}"

    reopened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8)
    )
    try:
        target = await reopened.get("T")
        assert target is not None  # T not left window-closed: the UPSERT rolled back
        assert target.validity.valid_until is None  # still the open, pre-batch record
        assert await reopened.get("P") is None  # the correction never landed
    finally:
        reopened.close()


def _orphan_vector_rowids(database: Path) -> list[int]:
    """Vector rows whose ``rowid`` names no record — the #526 corruption, directly.

    ``records`` and ``vec_records`` are joined by ``rowid`` with **no foreign
    key**: ``vec_records`` is a ``vec0`` virtual table, so SQLite cannot enforce
    one, and nothing but the store's own transaction discipline keeps the two
    tables agreeing. That is why this is asserted against the raw file rather than
    through the store's API — ``search`` inner-joins the two, so an orphan makes a
    result quietly *missing* rather than wrong, and every public read would report
    a corrupt database as a healthy empty one.
    """
    raw = sqlite3.connect(database)
    try:
        raw.enable_load_extension(True)
        sqlite_vec.load(raw)
        raw.enable_load_extension(False)
        return [
            row[0]
            for row in raw.execute(
                "SELECT v.rowid FROM vec_records v "
                "LEFT JOIN records r ON r.rowid = v.rowid WHERE r.rowid IS NULL"
            )
        ]
    finally:
        raw.close()


@pytest.mark.skipif(sys.platform == "win32", reason="the child's hold assumes POSIX scheduling")
async def test_a_persist_holds_off_a_deletion_in_another_process(tmp_path: Path) -> None:
    """#526's exclusion, across the boundary the claim is actually about.

    Every other concurrency case in this module is one process, and each passes on
    the store's own ``asyncio.Lock`` alone — so none of them can tell
    ``BEGIN IMMEDIATE`` from the deferred transaction the driver would otherwise
    open. Only two engines really running at once can, which is the same reason
    ``SqliteConversationStore``'s suite drives its exclusion across processes.

    This is deliberately the condition **ADR-0083 §12 says makes the asymmetry
    urgent again** — exclusivity relaxed, two writers over one ``memory.db``. Under
    the hub there is one writing process and this cannot arise; the case exists so
    that the day exclusivity is relaxed, the discipline is already in place and
    provably so, rather than re-derived from the asymmetry.

    The child pauses between ``_persist_record``'s rowid read and its first write
    and announces itself from inside, so the collision is *attempted* on every run
    rather than whenever the scheduler arranges it. With the write lock taken up
    front the deletion below waits, the overwrite lands whole, and the deletion
    then removes both rows. Without it the deletion lands mid-sequence and the
    child's ``INSERT INTO vec_records`` writes a vector against a ``rowid`` that no
    longer names a record — an orphan ``search``'s KNN matches and then fails to
    join, which is worse than a lost write because no public read reports it.
    """
    db = tmp_path / "memory.db"
    child = Path(__file__).parent / "_begin_immediate_child.py"
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8)
    )
    try:
        await store.add(_semantic("T", "coffee target"))

        process = await asyncio.create_subprocess_exec(
            sys.executable,
            str(child),
            str(db),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        assert process.stdout is not None
        # The rendezvous. Generous, because it is only reached when the child has
        # already failed to start — not a bound on the interleaving itself.
        announcement = await asyncio.wait_for(process.stdout.readline(), timeout=_GATE_SECONDS * 6)
        assert announcement.strip() == b"inside", "the child never reached the window"

        # The competing writer, inside the window the announcement opened.
        deleted = await store.delete("T")
    finally:
        store.close()

    _, stderr = await process.communicate()
    # 43 is "the hold never fired": the child's write took a path it does not
    # recognise, so the deletion above raced nothing and a pass would be vacuous.
    assert process.returncode == 0, f"child did not complete its overwrite: {stderr.decode()}"
    assert deleted is True

    assert _orphan_vector_rowids(db) == [], (
        "a deletion interleaved with an overwrite left a vector row naming no "
        "record, so the read-then-write is not atomic across processes"
    )

    reopened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8)
    )
    try:
        # Whichever order the two landed in, the file is internally consistent:
        # the deletion is last, so nothing is left behind either.
        assert await reopened.get("T") is None
        assert (await reopened.search("coffee")).records == ()
    finally:
        reopened.close()


#: How long the parent holds a ``get_many`` chunk boundary open once the child has
#: been signalled — a *bound* on how long the competing write is given to land, not
#: a synchronisation primitive. Comfortably more than an unblocked ``add`` needs and
#: comfortably under ``sqlite3.connect``'s 5.0 s default busy timeout, so the child
#: waits the parent's read transaction out rather than giving up.
_INTERLEAVE_HOLD_SECONDS = 1.0
#: ``SQLITE_LIMIT_VARIABLE_NUMBER`` narrowed, per batch read, to leave room for
#: exactly one id beside that read's own ``now`` parameters — two for ``get_many``,
#: which filters both retention and the window, and one for ``get_history``, which
#: filters retention alone (ADR-0342 §3:1) — so a two-id call really is two
#: statements and there is a chunk boundary to interleave at. The production limit
#: is 32,766, which no test could reach by volume — and narrowing the *real* knob
#: exercises the real chunking path rather than a stubbed one.
_ONE_ID_PER_STATEMENT = {"get_many": 3, "get_history": 2}


@pytest.mark.skipif(sys.platform == "win32", reason="the child's hold assumes POSIX scheduling")
@pytest.mark.parametrize("read", ["get_many", "get_history"])
async def test_a_batch_read_is_one_snapshot_across_its_chunks(tmp_path: Path, read: str) -> None:
    """The chunked batch read is one snapshot of the *store*, not only of the clock.

    Run over both batch reads, because both chunk through one reader and the history
    read owes the same snapshot (ADR-0342 §2:3).

    ``get_many`` carries no size cap (ADR-0086 §6), so an ``IN`` clause has to be
    chunked to SQLite's bound-parameter limit. The ``asyncio.Lock`` does not make
    that safe: it serialises coroutines on **this store instance** and does nothing
    about the file. Chunked without a read transaction, this call reads ``a`` in
    chunk 1, another process revises ``b``, chunk 2 reads ``b``, and the result
    pairs values that never coexisted — §6's snapshot violated by the very
    mechanism introduced to keep its promise never to refuse on size.

    Only this store has chunks to interleave between, which is why the case lives
    here and not in the shared suite (ADR-0086 §8): the shared suite asserts the
    observable snapshot and stops, because a conforming store may answer in one
    request, one statement or one in-memory snapshot and has no portable boundary
    to inject at.

    Deliberately the condition **ADR-0083 §12 says makes the asymmetry urgent
    again** — exclusivity relaxed, two processes over one ``memory.db`` — driven
    the way this module's other cross-process case is: the child announces itself,
    the parent releases it from inside the window, so the collision is *attempted*
    on every run.
    """
    db = tmp_path / "memory.db"
    child_path = Path(__file__).parent / "_get_many_snapshot_child.py"
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8)
    )
    # A blocking ``Popen`` rather than an asyncio subprocess: the go-signal is sent
    # from the worker thread ``_run_to_completion`` dispatched to, and an
    # ``asyncio.StreamWriter`` is not safe to touch from off the loop. A real OS
    # pipe is, so the reads that *do* happen on the loop go through ``to_thread``.
    process = await asyncio.to_thread(
        subprocess.Popen,  # spawned off the loop, like this module's other child
        [sys.executable, str(child_path), str(db)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert process.stdout is not None
    assert process.stdin is not None
    stdin = process.stdin
    stdout = process.stdout
    try:
        await store.add(_semantic("a", "a as the parent seeded it"))
        await store.add(_semantic("b", "b as the parent seeded it"))
        # The child opens its store *before* the window, so what contends inside it
        # is the write under test and not the child's own `_setup`.
        announcement = await asyncio.wait_for(
            asyncio.to_thread(stdout.readline), timeout=_GATE_SECONDS * 6
        )
        assert announcement.strip() == b"ready", "the child never opened its store"

        store._conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, _ONE_ID_PER_STATEMENT[read])
        seen = 0

        def release_the_writer_between_chunks(statement: str) -> None:
            # Fires as each statement *starts*, so acting on the second SELECT puts
            # the competing write after chunk 1 has already read `a` and before
            # chunk 2 reads `b` — the boundary, and nowhere else.
            nonlocal seen
            if not statement.lstrip().upper().startswith("SELECT DATA, REVISION FROM RECORDS"):
                return
            seen += 1
            if seen != 2:
                return
            stdin.write(b"go\n")
            stdin.flush()
            # This runs on the worker thread `_run_to_completion` dispatched to, so
            # blocking it holds the chunk boundary open without stalling the loop.
            time.sleep(_INTERLEAVE_HOLD_SECONDS)

        store._conn.set_trace_callback(release_the_writer_between_chunks)
        try:
            batch: Mapping[str, MemoryRecord] = (
                await store.get_many(["a", "b"])
                if read == "get_many"
                else await store.get_history(["a", "b"])
            )
        finally:
            store._conn.set_trace_callback(None)
    finally:
        store.close()

    _, stderr = await asyncio.to_thread(process.communicate)
    assert process.returncode == 0, f"the child's write failed: {stderr.decode()}"
    assert seen >= 2, "the read was not chunked, so nothing was interleaved and this proves nothing"
    assert batch["a"].content == "a as the parent seeded it"
    assert batch["b"].content == "b as the parent seeded it", (
        "the batch returned an old 'a' beside a revision of 'b' that landed after "
        "it — two values that never coexisted, so the chunks were not one snapshot"
    )


async def test_embedder_exception_is_wrapped_as_store_error(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    embedder = _FlakyEmbedder()
    store = make_store(embedder=embedder)

    embedder.boom = True
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await store.add(_semantic("1", "content"))
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await store.search("content")

    embedder.boom = False
    embedder.malformed = True  # a non-sized result element must not leak a TypeError
    with pytest.raises(MemoryStoreError, match="embedder failed"):
        await store.add(_semantic("1", "content"))


async def test_an_expired_embedding_survives_the_stores_translation(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """ADR-0118 §5's second clause, on every path that embeds.

    ``search`` is here beside the two write paths deliberately: it embeds the query
    through the same ``_embed_one``, which is the exposure ADR-0118's Context
    records as the one #820's table missed. All three must name the condition, or
    it is legible on the write path and invisible on the interactive one.
    """
    embedder = _FlakyEmbedder()
    store = make_store(embedder=embedder)
    embedder.expired = True

    paths: dict[str, Callable[[], Awaitable[object]]] = {
        "add": lambda: store.add(_semantic("1", "content")),
        "write_atomic": lambda: store.write_atomic([MemoryWrite(record=_semantic("2", "more"))]),
        "search": lambda: store.search("content"),
    }
    for name, call in paths.items():
        with pytest.raises(MemoryStoreEmbeddingExpiredError) as caught:
            await call()
        # A ``MemoryStoreError`` still, so ADR-0028 §5's "that is what crosses this
        # seam" holds and every existing ``except MemoryStoreError`` keeps working.
        assert isinstance(caught.value, MemoryStoreError), name
        # ...and the seam's own class is preserved as the cause, not summarised
        # into a message a caller would have to match on.
        cause = caught.value.__cause__
        assert isinstance(cause, EmbeddingDeadlineExpiredError), name
        assert "30.0s deadline" in str(cause), name

    embedder.expired = False
    assert await store.get("1") is None  # neither write reached the store
    assert await store.get("2") is None


async def test_an_ordinary_embedder_fault_is_not_reported_as_an_expiry(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """The discrimination has to cut both ways, or the class means nothing.

    ADR-0118 §5 asks for a class "distinct from every class an embedder raises for
    a backend fault"; a translation that reported a provider outage as an expiry
    would satisfy ``isinstance`` at the call site and mislead every reader of it.
    """
    embedder = _FlakyEmbedder()
    store = make_store(embedder=embedder)

    embedder.boom = True
    with pytest.raises(MemoryStoreError, match="embedder failed") as caught:
        await store.add(_semantic("1", "content"))
    assert not isinstance(caught.value, MemoryStoreEmbeddingExpiredError)

    embedder.boom = False
    embedder.fail = True  # a wrong-sized vector is a fault the store itself detects
    with pytest.raises(MemoryStoreError) as caught:
        await store.search("content")
    assert not isinstance(caught.value, MemoryStoreEmbeddingExpiredError)


async def test_wrong_sized_query_vector_raises_store_error(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    embedder = _FlakyEmbedder()
    store = make_store(embedder=embedder)
    await store.add(_semantic("1", "content"))

    embedder.fail = True  # search now embeds the query to a wrong-sized vector
    with pytest.raises(MemoryStoreError, match="expected 8"):
        await store.search("content")


async def test_connect_failure_is_wrapped(tmp_path: Path) -> None:
    # A path under a non-existent directory makes sqlite3.connect() itself raise,
    # before any connection exists to close.
    missing = tmp_path / "no_such_dir" / "memory.db"
    with pytest.raises(MemoryStoreError, match="failed to open memory store"):
        SqliteMemoryStore(
            traces_sink=FakeTraceSink(), path=missing, embedder=HashingEmbedder(dimensions=8)
        )


async def test_a_path_the_driver_refuses_outright_is_still_a_memory_store_error() -> None:
    """A path with an embedded NUL leaves ``sqlite3.connect`` as a ``ValueError``.

    Neither a ``sqlite3.Error`` nor an ``OSError``, so a constructor catching only
    those lets a bare builtin escape the ``MemoryStoreError`` boundary this
    constructor documents — a caller with one handler for "the store would not
    open" meets a second exception type it was never told about (#1933). No
    filesystem is touched: the driver refuses the argument before it opens
    anything.
    """
    with pytest.raises(MemoryStoreError, match="failed to open memory store"):
        SqliteMemoryStore(
            traces_sink=FakeTraceSink(),
            path="memory\x00.db",
            embedder=HashingEmbedder(dimensions=8),
        )


async def test_setup_failure_is_wrapped_and_closes_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Force a failure *after* the connection is opened; the store must translate
    # it to MemoryStoreError and close the half-open connection (no leak).
    captured: list[sqlite3.Connection] = []
    real_connect = sqlite3.connect

    # Every argument is required and forwarded, mirroring the store's own call
    # exactly: the store connects in autocommit mode so that its `BEGIN
    # IMMEDIATE`/`COMMIT` are its own, and a double that defaulted the argument
    # away would leave this case exercising a differently-configured connection
    # from the one the store actually opens — and would go on silently doing so if
    # the store ever stopped passing it.
    def _capturing_connect(
        database: str,
        *,
        check_same_thread: bool,
        isolation_level: Literal["DEFERRED", "EXCLUSIVE", "IMMEDIATE"] | None,
    ) -> sqlite3.Connection:
        conn = real_connect(
            database, check_same_thread=check_same_thread, isolation_level=isolation_level
        )
        captured.append(conn)
        return conn

    def _boom(_conn: object) -> None:
        raise sqlite3.OperationalError("cannot load extension")

    monkeypatch.setattr("ai_assistant.memory.sqlite_store.sqlite3.connect", _capturing_connect)
    monkeypatch.setattr("ai_assistant.memory.sqlite_store.sqlite_vec.load", _boom)

    with pytest.raises(MemoryStoreError, match="failed to open memory store"):
        SqliteMemoryStore(
            traces_sink=FakeTraceSink(),
            path=tmp_path / "memory.db",
            embedder=HashingEmbedder(dimensions=8),
        )

    assert len(captured) == 1  # a connection was opened
    with pytest.raises(sqlite3.ProgrammingError):
        captured[0].execute("SELECT 1")  # ...and closed on the failure path


def _connect_holding_the_first_meta_insert(
    real_connect: Callable[..., sqlite3.Connection], inside: threading.Event
) -> Callable[..., sqlite3.Connection]:
    """A ``sqlite3.connect`` whose *first* connection stops inside setup's window.

    The rendezvous the setup race needs: the hold is placed between
    ``_verify_or_init_meta``'s read and its insert, and ``inside`` is set from in
    there, so a second opener can be released at the one moment its own read would
    observe the same empty ``meta``. Later connections are returned unhooked, so
    the store the second thread opens behaves exactly as it does in production.
    """
    connections = 0
    guard = threading.Lock()

    def _connect(database: str, **kwargs: object) -> sqlite3.Connection:
        nonlocal connections
        conn = real_connect(database, **kwargs)
        with guard:
            connections += 1
            if connections != 1:
                return conn
        fired = False

        # Fires as each statement starts, so keying it on the meta insert places
        # the hold after the read above has already returned empty.
        def hold(statement: str) -> None:
            nonlocal fired
            if fired or not statement.lstrip().upper().startswith("INSERT INTO META"):
                return
            fired = True
            inside.set()
            time.sleep(_SETUP_HOLD_SECONDS)

        conn.set_trace_callback(hold)
        return conn

    return _connect


def test_a_second_open_of_a_fresh_file_waits_for_the_first_to_initialise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Setup's own read-then-write is under the write lock too (#526).

    ``_verify_or_init_meta`` reads ``meta`` and inserts the embedding model and
    dimension only if it found nothing, so setup has exactly the shape the
    mutations do — and ``SqlitePlanStore._setup`` and ``SqliteAuditTrail._setup``
    both take ``BEGIN IMMEDIATE`` for it. This is the case that says so here.

    **Staged rather than merely simultaneous**, which is what gives it teeth.
    ``SqlitePlanStore``'s equivalent releases two threads from a barrier, and a
    barrier only makes them *runnable*: the window between the meta read and the
    meta insert is a few microseconds wide, so both openers usually miss it and
    the case passes on a deferred setup as happily as on an immediate one —
    verified, by reverting. Here the first opener is stopped *inside* the window
    and the second is released only once it is in there, so the collision is
    attempted on every run.

    With the write lock taken at the top of setup the second opener's ``BEGIN
    IMMEDIATE`` waits, then finds ``meta`` already populated and skips the insert;
    both constructors succeed. Without it the second opener reads an empty ``meta``
    and inserts, and the first's insert then loses a primary-key race on
    ``meta.key`` — which surfaces as a store that will not open at all.
    """
    path = tmp_path / "memory.db"
    real_connect = sqlite3.connect
    inside = threading.Event()
    guard = threading.Lock()
    monkeypatch.setattr(
        "ai_assistant.memory.sqlite_store.sqlite3.connect",
        _connect_holding_the_first_meta_insert(real_connect, inside),
    )

    opened: list[SqliteMemoryStore] = []
    errors: list[BaseException] = []

    def _open(*, wait: bool) -> None:
        if wait and not inside.wait(timeout=_GATE_SECONDS):
            errors.append(AssertionError("the first opener never reached the meta insert"))
            return
        try:
            store = SqliteMemoryStore(
                traces_sink=FakeTraceSink(), path=path, embedder=HashingEmbedder(dimensions=8)
            )
        except BaseException as exc:
            with guard:
                errors.append(exc)
        else:
            with guard:
                opened.append(store)

    threads = [
        threading.Thread(target=_open, kwargs={"wait": False}),
        threading.Thread(target=_open, kwargs={"wait": True}),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    try:
        assert not errors, f"a concurrent first open failed: {errors}"
        assert len(opened) == 2
    finally:
        for store in opened:
            store.close()

    # `real_connect`, not `sqlite3.connect`: the patch above is on the shared
    # `sqlite3` module object, so it is still in force here.
    raw = real_connect(path)
    try:
        recorded = dict(raw.execute("SELECT key, value FROM meta").fetchall())
    finally:
        raw.close()
    # One row per key: the loser skipped the insert rather than duplicating or
    # half-writing the identity a later open judges its embedder against.
    assert recorded == {
        "embedding_model": HashingEmbedder(dimensions=8).model_id,
        "dimensions": "8",
    }


def _assert_opens_with_the_write_lock(statements: list[str], *, what: str) -> None:
    """Assert one write path took the write lock **before its first read**.

    The staged races elsewhere in this module prove the lock, once held, really
    does exclude a second process. They cannot prove *when* it was taken: each
    releases its competitor at the first write, so an implementation that left the
    read outside the transaction and issued ``BEGIN IMMEDIATE`` immediately before
    the write would satisfy them and still leave the read-to-``BEGIN`` window
    open — which is the entire window #526 is about. This is the deterministic
    other half, asserted on the statement stream rather than on a race.

    Also pins the two ends the store depends on structurally: exactly one
    transaction (a second ``BEGIN`` on the shared connection raises), and a
    ``COMMIT`` last, so a path that returns early cannot abandon an open
    transaction that would poison the next caller's ``BEGIN``.
    """
    assert statements, f"{what} ran no SQL at all"
    opened = statements[0].strip()
    assert opened.upper() == "BEGIN IMMEDIATE", (
        f"{what} began with {opened!r}. The write lock has to be the *first* "
        f"statement: a `BEGIN IMMEDIATE` issued any later leaves every read before "
        f"it outside the transaction, which is exactly the exposure #526 names."
    )
    begins = [one for one in statements if one.strip().upper().startswith("BEGIN")]
    assert len(begins) == 1, f"{what} opened {len(begins)} transactions: {begins}"
    assert statements[-1].strip().upper() == "COMMIT", (
        f"{what} ended with {statements[-1]!r} rather than COMMIT, so it left a "
        f"transaction open on the shared connection"
    )


def test_setup_takes_the_write_lock_before_it_inspects_the_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Setup's reads — the shape check and the meta read — are inside its transaction.

    The read of ``sqlite_master`` decides whether the file is a store first created or
    one to verify (the migrations that read ``PRAGMA table_info`` left with ADR-0417's
    format step, §8:3), and ``_verify_or_init_meta``'s ``SELECT`` decides whether to
    write the store's embedder identity. Both are reads that a write depends on, so both
    have to be under the lock; #526 names the first of them explicitly.
    """
    statements: list[str] = []
    real_connect: Callable[..., sqlite3.Connection] = sqlite3.connect

    def _connect(database: str, **kwargs: object) -> sqlite3.Connection:
        conn = real_connect(database, **kwargs)
        conn.set_trace_callback(statements.append)
        return conn

    monkeypatch.setattr("ai_assistant.memory.sqlite_store.sqlite3.connect", _connect)
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "memory.db",
        embedder=HashingEmbedder(dimensions=8),
    )
    store.close()

    _assert_opens_with_the_write_lock(statements, what="setup")
    # Named rather than left implicit, so a later change that moved either read
    # out of setup's transaction fails here instead of passing quietly.
    assert "SELECT name FROM sqlite_master WHERE type='table'" in statements
    assert "SELECT key, value FROM meta" in statements


async def test_every_mutation_takes_the_write_lock_before_its_first_read(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """The same assertion, over every write path the store has.

    Each of these reads before it writes — a rowid lookup, a presence check, a
    count, an expiry scan — and each read is the one #526 says must not be
    interleavable. The two that can return early (``delete`` on an absent id,
    ``purge_expired`` with nothing to purge) are driven down that arm too, since
    an early return is where an open transaction would be abandoned.
    """
    store = make_store()
    await store.add(_semantic("seed", "coffee target"))

    async def _recorded(what: str, run: Callable[[], Awaitable[object]]) -> None:
        statements: list[str] = []
        store._conn.set_trace_callback(statements.append)
        try:
            await run()
        finally:
            store._conn.set_trace_callback(None)
        _assert_opens_with_the_write_lock(statements, what=what)

    await _recorded("add (insert)", lambda: store.add(_semantic("fresh", "tea")))
    await _recorded("add (overwrite)", lambda: store.add(_semantic("seed", "cocoa")))
    await _recorded(
        "write_atomic",
        lambda: store.write_atomic(
            [MemoryWrite(record=_semantic("batched", "juice"), mode=MemoryWriteMode.UPSERT)]
        ),
    )
    await _recorded("delete (present)", lambda: store.delete("fresh"))
    await _recorded("delete (absent)", lambda: store.delete("no-such-record"))
    await _recorded("purge_expired (nothing to purge)", store.purge_expired)
    await _recorded("clear", store.clear)


async def test_delete_removes_record_and_reports_existence(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("1", "a fact"))

    assert await store.delete("1") is True
    assert await store.get("1") is None
    assert (await store.search("fact")).records == ()  # vector row gone too
    assert await store.delete("1") is False  # already gone


async def test_clear_removes_all_and_returns_count(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("1", "one"))
    await store.add(_semantic("2", "two"))

    assert await store.clear() == 2
    assert await store.get("1") is None
    assert (await store.search("one")).records == ()
    assert await store.clear() == 0


async def test_export_returns_live_records_only(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("live", "still valid"))
    await store.add(_semantic("dead", "gone", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))

    exported = await store.export()

    assert [r.id for r in exported] == ["live"]
    assert isinstance(exported[0], Memory)  # typed, not a blob


async def test_expired_records_are_hidden_from_get_and_search(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("1", "coffee fact", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))
    await store.add(_semantic("2", "coffee fact live"))

    assert await store.get("1") is None
    assert [r.id for r in (await store.search("coffee")).records] == [
        "2"
    ]  # expired one filtered out


async def test_a_naive_injected_clock_is_the_subsystems_error(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """Inverted by ADR-0026: the reading used to be attributed UTC here.

    This seam never reaches a `core` validator — the reading becomes a float
    through ``timestamp()`` — so the producer guard is the whole protection.
    """
    store = make_store(now=lambda: datetime(2026, 6, 1))  # noqa: DTZ001  naive clock
    await store.add(_semantic("1", "coffee", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))

    with pytest.raises(MemoryStoreError, match="SqliteMemoryStore"):
        await store.get("1")
    with pytest.raises(MemoryStoreError, match="SqliteMemoryStore"):
        await store.search("coffee")


async def test_purge_expired_removes_only_expired_and_returns_count(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("live", "keeps"))
    await store.add(_semantic("dead", "goes", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))

    assert await store.purge_expired() == 1
    assert await store.get("live") is not None
    assert await store.purge_expired() == 0


# --- the instant column, and a store that still holds the retired label index ---
# ``occurred_at`` is a column so the episode read orders by it (ADR-0283 §1). The
# label index ADR-0237 §1 added retired with its last reader (ADR-0320 §5), and no
# migration drops it from a store that holds it (§5:2, ADR-0309 §6:4).


def _captured_episode(record_id: str, content: str = "coffee") -> MemoryRecord:
    """An episode at :data:`_MARCH`, carrying the labels the retired index once held."""
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content=content,
        provenance=_provenance(),
        occurred_at=_MARCH,
        participants=("Alex",),
        topics=("renovation",),
        about_person="Alex",
    )


async def test_a_store_holding_the_retired_label_index_opens_and_never_touches_it(
    tmp_path: Path,
) -> None:
    """ADR-0320 §5: no migration, so an older file keeps its table and nothing reads it.

    A store written while the index was maintained still holds ``record_labels``.
    It opens, writes and deletes as any other, and the table is left exactly as it
    was: nothing writes it, nothing deletes from it and nothing drops it.
    """
    path = tmp_path / "memory.db"
    embedder = HashingEmbedder(dimensions=8)
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=embedder, now=_fixed_now
    )
    store.close()
    conn = sqlite3.connect(str(path))
    try:
        conn.execute(
            "CREATE TABLE record_labels(record_rowid INTEGER NOT NULL, axis TEXT NOT NULL, "
            "value TEXT NOT NULL, PRIMARY KEY (axis, value, record_rowid)) WITHOUT ROWID"
        )
        conn.execute("INSERT INTO record_labels VALUES (1, 'topic', 'renovation')")
        conn.commit()
    finally:
        conn.close()

    reopened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=embedder, now=_fixed_now
    )
    try:
        await reopened.add(_captured_episode("new"))
        assert await reopened.delete("new") is True
        assert await reopened.clear() == 0
    finally:
        reopened.close()
    conn = sqlite3.connect(str(path))
    try:
        rows = conn.execute("SELECT record_rowid, axis, value FROM record_labels").fetchall()
    finally:
        conn.close()
    assert rows == [(1, "topic", "renovation")]


def _write_legacy_db(
    path: Path, records: list[MemoryRecord], *, with_expires_at: bool = False
) -> None:
    """Create a legacy database whose ``records`` table predates a column.

    ``with_expires_at=False`` is the pre-ADR-0007 shape (neither ``expires_at``
    nor ``valid_until``). ``with_expires_at=True`` is the intermediate
    post-ADR-0007, pre-ADR-0045 shape: ``expires_at`` present, ``valid_until``
    absent — the table variant whose ``valid_until`` migration must run on its own.
    """
    legacy = sqlite3.connect(path)
    legacy.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    legacy.executemany(
        "INSERT INTO meta(key, value) VALUES (?, ?)",
        [("embedding_model", "hashing-8"), ("dimensions", "8")],
    )
    if with_expires_at:
        legacy.execute(
            "CREATE TABLE records(rowid INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
            "kind TEXT NOT NULL, data TEXT NOT NULL, expires_at REAL)"
        )
        legacy.executemany(
            "INSERT INTO records(id, kind, data, expires_at) VALUES (?, ?, ?, ?)",
            [(r.id, r.kind, r.model_dump_json(), _epoch_or_none(r.expires_at)) for r in records],
        )
    else:
        legacy.execute(
            "CREATE TABLE records(rowid INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
            "kind TEXT NOT NULL, data TEXT NOT NULL)"
        )
        legacy.executemany(
            "INSERT INTO records(id, kind, data) VALUES (?, ?, ?)",
            [(r.id, r.kind, r.model_dump_json()) for r in records],
        )
    legacy.commit()
    legacy.close()


def _write_pre_walk_db(path: Path, records: list[MemoryRecord], *, drop_top: bool = True) -> None:
    """Create a database on the schema that immediately precedes the walk surface.

    Every column current — ``INTEGER`` epoch lifecycle columns and
    ``about_person`` — so ``_migrate_records`` returns early and
    ``_migrate_walk_key`` is the only migration under test. What is missing is the
    one thing ADR-0114 §1 needs: ``rowid INTEGER PRIMARY KEY`` **without**
    ``AUTOINCREMENT``, which is what every deployment carries today.

    ``drop_top`` deletes the highest-positioned record before the migration runs,
    which is the case ADR-0114 §8 requires and the only one that can fail: with a
    bare rowid, SQLite reissues that released number to the next insert, so a walk
    that has already run to exhaustion never returns the new record. A store
    created fresh under the new schema cannot fail on this.
    """
    legacy = sqlite3.connect(path)
    legacy.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    legacy.executemany(
        "INSERT INTO meta(key, value) VALUES (?, ?)",
        [("embedding_model", "hashing-8"), ("dimensions", "8")],
    )
    legacy.execute(
        "CREATE TABLE records(rowid INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
        "kind TEXT NOT NULL, data TEXT NOT NULL, "
        "expires_at INTEGER, valid_until INTEGER, about_person TEXT)"
    )
    legacy.executemany(
        "INSERT INTO records(id, kind, data) VALUES (?, ?, ?)",
        [(r.id, r.kind, r.model_dump_json()) for r in records],
    )
    if drop_top:
        legacy.execute("DELETE FROM records WHERE rowid = (SELECT MAX(rowid) FROM records)")
    legacy.commit()
    legacy.close()


def _epoch_or_none(instant: datetime | None) -> float | None:
    return instant.timestamp() if instant is not None else None


def _micros(instant: datetime) -> int:
    """Exact integer microsecond UTC epoch, mirroring the store's representation."""
    delta = instant - datetime(1970, 1, 1, tzinfo=UTC)
    return (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds


def _valid_until_column(store: SqliteMemoryStore, record_id: str) -> int | None:
    """Read the raw ``records.valid_until`` column for a record, bypassing decode.

    The migration's whole job is to *populate this column* from the JSON blob, so
    a test of the backfill must assert the column itself — ``get``/``search``
    decode ``valid_from`` from JSON and could pass with the column empty, and
    ``search`` over an unpopulated ``vec_records`` yields nothing regardless. The
    column is an integer microsecond epoch (issue #289).
    """
    row = store._conn.execute(
        "SELECT valid_until FROM records WHERE id = ?", (record_id,)
    ).fetchone()
    assert row is not None
    return cast("int | None", row[0])


async def test_list_beliefs_orders_instants_of_differing_precision_chronologically(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    # The reason this store does not sort in SQL. ``last_updated`` is stored only
    # as ISO text inside the JSON blob, and pydantic emits "...:00Z" for a whole
    # second but "...:00.000001Z" otherwise — and '.' < 'Z', so a text ORDER BY
    # (or a json_extract one) puts the *later* instant last. Chronologically the
    # microsecond one is newer and must lead.
    store = make_store()
    whole = datetime(2026, 3, 1, tzinfo=UTC)
    await store.add(_semantic("whole", "a", last_updated=whole))
    await store.add(_semantic("micro", "b", last_updated=whole + timedelta(microseconds=1)))

    assert [r.id for r in await store.list_beliefs()] == ["micro", "whole"]


async def test_list_beliefs_kind_filter_reaches_the_sql_pre_filter(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    # The kind filter is the one predicate this read binds into the SQL, as an
    # ``IN`` list whose placeholder count varies with the filter. Two kinds at
    # once is what a single-placeholder mistake would break.
    store = make_store()
    await store.add(_semantic("s", "a fact"))
    await store.add(_episode("e", "an exchange"))

    both = await store.list_beliefs(kinds=[MemoryKind.MEMORY, MemoryKind.EPISODIC])
    one = await store.list_beliefs(kinds=[MemoryKind.EPISODIC])

    assert {r.id for r in both} == {"s", "e"}
    assert [r.id for r in one] == ["e"]


async def _write_real_schema_db(
    path: Path, records: list[MemoryRecord], embedder: HashingEmbedder
) -> None:
    """Create the pre-#289 installed schema: both lifecycle columns ``REAL``.

    Unlike :func:`_write_legacy_db` this builds the *complete* prior on-disk
    shape — ``expires_at REAL, valid_until REAL`` — with a populated
    ``vec_records`` virtual table, so a migration test can prove the affinity
    rebuild carries each row's vector forward (its rowid preserved) and search
    still finds it. Lifecycle deadlines are written through ``timestamp()``, the
    lossy ``REAL`` representation the rebuild then corrects from JSON.
    """
    conn = sqlite3.connect(path)
    try:
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        conn.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.executemany(
            "INSERT INTO meta(key, value) VALUES (?, ?)",
            [("embedding_model", embedder.model_id), ("dimensions", str(embedder.dimensions))],
        )
        conn.execute(
            "CREATE TABLE records(rowid INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
            "kind TEXT NOT NULL, data TEXT NOT NULL, expires_at REAL, valid_until REAL)"
        )
        conn.execute(
            "CREATE VIRTUAL TABLE vec_records "
            f"USING vec0(embedding float[{embedder.dimensions}] distance_metric=cosine)"
        )
        vectors = await embedder.embed([r.content for r in records])
        for record, vector in zip(records, vectors, strict=True):
            cursor = conn.execute(
                "INSERT INTO records(id, kind, data, expires_at, valid_until) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    record.id,
                    record.kind,
                    record.model_dump_json(),
                    _epoch_or_none(record.expires_at),
                    _epoch_or_none(record.validity.valid_until),
                ),
            )
            conn.execute(
                "INSERT INTO vec_records(rowid, embedding) VALUES (?, ?)",
                (cursor.lastrowid, sqlite_vec.serialize_float32(list(vector))),
            )
        conn.commit()
    finally:
        conn.close()


# --- the subject axis: the column and its migration (ADR-0100 §8) ------------


def _subject_column(store: SqliteMemoryStore, record_id: str) -> str | None:
    """Read the raw ``records.about_person`` column, bypassing the JSON decode.

    The column is what §8's migration is *about*, and nothing reads it yet — so a
    case asserting through ``get`` would pass with the column empty, since every
    read decodes the record from the blob. Asserting the column directly is the
    only way to see the write path populating it.
    """
    row = store._conn.execute(
        "SELECT about_person FROM records WHERE id = ?", (record_id,)
    ).fetchone()
    return None if row is None else row[0]


def _write_pre_subject_db(path: Path, records: list[MemoryRecord]) -> None:
    """Create a database on the *current* epoch schema but without the subject column.

    The shape a build immediately before ADR-0100 wrote: both lifecycle columns
    already ``INTEGER`` microsecond epochs, so the rebuild path correctly declines
    to run, and ``about_person`` absent. It is the case a migration keyed only on
    the epoch check would silently skip.
    """
    legacy = sqlite3.connect(path)
    legacy.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    legacy.executemany(
        "INSERT INTO meta(key, value) VALUES (?, ?)",
        [("embedding_model", "hashing-8"), ("dimensions", "8")],
    )
    legacy.execute(
        "CREATE TABLE records(rowid INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
        "kind TEXT NOT NULL, data TEXT NOT NULL, "
        "expires_at INTEGER, valid_until INTEGER)"
    )
    legacy.executemany(
        "INSERT INTO records(id, kind, data, expires_at, valid_until) VALUES (?, ?, ?, NULL, NULL)",
        [(r.id, r.kind, r.model_dump_json()) for r in records],
    )
    legacy.commit()
    legacy.close()


async def test_a_stated_subject_round_trips_and_reaches_its_column(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """An episode carries the subject, and so does the column beside it.

    The blob is the truth — every read decodes from it — and the column is the
    derived index ADR-0101 will query, exactly the arrangement ``expires_at`` and
    ``valid_until`` already have. A memory states no ``about_person`` (ADR-0345 §9:1):
    its people are its ``subjects`` and ``involved``, read off the record, and the
    column stays ``NULL`` for it.
    """
    store = make_store()
    stored = _episode("1", "prefers a window seat", about_person="Marta")

    await store.add(stored)
    await store.add(_semantic("2", "a fact about Marta", subjects=("Marta",)))

    got = await store.get("1")
    assert isinstance(got, EpisodicMemory)
    assert got.about_person == "Marta"
    assert _subject_column(store, "1") == "Marta"
    assert _subject_column(store, "2") is None


async def test_the_subject_column_keeps_the_label_verbatim(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """Nothing between the user and the column normalises a label (ADR-0100 §6)."""
    store = make_store()
    await store.add(_episode("1", "c", about_person="  marta  "))

    assert _subject_column(store, "1") == "  marta  "


async def test_an_unstated_subject_leaves_the_column_null(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("1", "the office moved"))

    assert _subject_column(store, "1") is None


async def test_an_overwrite_rewrites_the_subject_column(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """An upsert rewrites every column, this one included — in both directions.

    Clearing it back to ``NULL`` is the half a partial ``UPDATE`` would get wrong,
    and it is the one that matters: a stale label left behind would make the
    column disagree with the blob, and ADR-0101's query would then answer from a
    subject the record no longer states.
    """
    store = make_store()
    await store.add(_episode("1", "c", about_person="Marta"))

    await store.add(_episode("1", "c"))

    assert _subject_column(store, "1") is None
    got = await store.get("1")
    assert isinstance(got, EpisodicMemory)
    assert got.about_person is None


async def _write_pre_window_column_db(
    path: Path, records: list[MemoryRecord], embedder: HashingEmbedder
) -> None:
    """Create a database on the schema immediately before ADR-0128's ``valid_from``.

    Both lifecycle columns already ``INTEGER`` epochs and ``about_person`` present,
    so both older migrations correctly decline, and ``AUTOINCREMENT`` already
    adopted so the walk-key rebuild declines too. What is left is exactly the
    ``ALTER`` plus backfill under test — the case a migration keyed only on the
    epoch check would silently skip, as ``about_person``'s was.

    ``vec_records`` is populated, which is what lets the case assert through
    ``search``: the backfilled column is the one ``search`` binds, and ``get``
    would answer correctly from the blob whether or not the migration ran. No
    fixture record sets ``valid_until``, so that column is ``NULL`` and honestly so.
    """
    conn = sqlite3.connect(path)
    try:
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        conn.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.executemany(
            "INSERT INTO meta(key, value) VALUES (?, ?)",
            [("embedding_model", embedder.model_id), ("dimensions", str(embedder.dimensions))],
        )
        conn.execute(
            "CREATE TABLE records(rowid INTEGER PRIMARY KEY AUTOINCREMENT, "
            "id TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL, "
            "expires_at INTEGER, valid_until INTEGER, about_person TEXT)"
        )
        conn.execute(
            "CREATE VIRTUAL TABLE vec_records "
            f"USING vec0(embedding float[{embedder.dimensions}] distance_metric=cosine)"
        )
        vectors = await embedder.embed([record.content for record in records])
        for record, vector in zip(records, vectors, strict=True):
            cursor = conn.execute(
                "INSERT INTO records(id, kind, data, expires_at, valid_until, about_person) "
                "VALUES (?, ?, ?, NULL, NULL, NULL)",
                (record.id, record.kind, record.model_dump_json()),
            )
            conn.execute(
                "INSERT INTO vec_records(rowid, embedding) VALUES (?, ?)",
                (cursor.lastrowid, sqlite_vec.serialize_float32(list(vector))),
            )
        conn.commit()
    finally:
        conn.close()


async def test_export_wraps_corrupt_stored_record(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("1", "fine"))
    store._conn.execute("UPDATE records SET data = ? WHERE id = ?", ("not-json", "1"))
    store._conn.commit()

    with pytest.raises(MemoryStoreError, match="could not be decoded"):
        await store.export()


#: Every read that hands back a stored record, and the conditional write that compares
#: against one, each with the record it needs seeded and the call that meets it.
_REVISION_READS: dict[
    str, tuple[Callable[[], MemoryRecord], Callable[[SqliteMemoryStore], Awaitable[object]]]
] = {
    "get": (lambda: _semantic("1", "fine"), lambda store: store.get("1")),
    "get_many": (lambda: _semantic("1", "fine"), lambda store: store.get_many(["1"])),
    "get_history": (lambda: _semantic("1", "fine"), lambda store: store.get_history(["1"])),
    "search": (lambda: _semantic("1", "fine"), lambda store: store.search("fine")),
    "list_beliefs": (lambda: _semantic("1", "fine"), lambda store: store.list_beliefs()),
    "export": (lambda: _semantic("1", "fine"), lambda store: store.export()),
    "walk_records": (
        lambda: _semantic("1", "fine"),
        lambda store: store.walk_records("corrupt-revision", limit=10),
    ),
    "episodes": (lambda: _on_channel("1"), lambda store: store.episodes()),
    "channel_episodes": (
        lambda: _on_channel("1"),
        lambda store: store.channel_episodes(_CHANNEL_A, limit=10),
    ),
    "open_episodes": (lambda: _open_episode("1"), lambda store: store.open_episodes(limit=10)),
    # The real case's truncation would meet this expectation and let the write land.
    "write_if_unchanged": (
        lambda: _semantic("1", "fine"),
        lambda store: store.write_atomic(
            [
                MemoryWrite(
                    record=_semantic("1", "rewritten"),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=1,
                )
            ]
        ),
    ),
}


@pytest.mark.parametrize("read", list(_REVISION_READS))
@pytest.mark.parametrize("revision", ["broken", 1.5], ids=["text", "real"])
async def test_a_read_reports_a_corrupt_revision_as_a_store_error(
    make_store: Callable[..., SqliteMemoryStore], read: str, revision: object
) -> None:
    """A revision column holding no integer is a corrupt record (ADR-0342 §2:5, #3322).

    ``records`` is not ``STRICT``, so a damaged file can hold text or a real in the
    ``INTEGER`` column. Text once surfaced as a bare ``ValueError`` from ``int()``,
    past the transaction's translation, and a real was truncated into a stamp the
    store never issued. Every read, and the conditional write's comparison, now
    refuses either as ``MemoryStoreError`` that is not a stale refusal.
    """
    seed, call = _REVISION_READS[read]
    store = make_store()
    await store.add(seed())
    store._conn.execute("UPDATE records SET revision = ? WHERE id = ?", (revision, "1"))
    store._conn.commit()

    with pytest.raises(MemoryStoreError, match="could not be decoded: its revision") as raised:
        await call(store)

    assert not isinstance(raised.value, MemoryStoreStaleError)


async def test_persists_across_reopen(make_store: Callable[..., SqliteMemoryStore]) -> None:
    store = make_store()
    await store.add(_semantic("1", "durable memory"))
    store.close()

    reopened = make_store()
    got = await reopened.get("1")
    assert got is not None
    assert got.content == "durable memory"


async def test_reopening_with_different_embedder_raises(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """The refusal stands, and it is a **deployment** fault (ADR-0083 §6).

    What is detected and when is unchanged from ADR-0006 §4 and ADR-0024 §2 —
    only the class is, so an entry point can map "this build cannot serve this
    state" to a stay-down exit without matching on the message string. The
    assertion pins both halves: the new class, and that it is deliberately *not*
    a ``MemoryStoreError``, which is the distinction the hub's exit-code mapping
    rests on.
    """
    store = make_store(dimensions=256)
    await store.add(_semantic("1", "x"))
    store.close()

    with pytest.raises(IncompatibleStateError, match="re-embedding is required") as caught:
        make_store(dimensions=128)

    assert not isinstance(caught.value, MemoryStoreError)
    assert caught.value.expected == "embedding_model='hashing-128'"
    assert caught.value.found == "embedding_model='hashing-256'"
    assert "re-embed" in caught.value.operator_action


def test_database_file_is_owner_only(
    make_store: Callable[..., SqliteMemoryStore], tmp_path: Path
) -> None:
    make_store()
    mode = (tmp_path / "memory.db").stat().st_mode & 0o777
    assert mode == 0o600


def test_a_journal_opened_during_setup_is_owner_only(
    make_store: Callable[..., SqliteMemoryStore],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0004 §4 reaches the sidecars, and reaches them from the first write (#451).

    SQLite copies the *database file's* mode onto every rollback journal it
    creates for it, so restricting the file after the schema is built and migrated
    leaves every journal opened in between carrying the process umask — and an
    interrupted write leaves that journal on disk holding Tier 1 pages beside a
    ``0600`` base file.

    Observed **inside** ``_setup`` rather than after it, because that is the only
    place the difference is visible: by the time the constructor returns, the
    ordering has stopped mattering and a journal provoked afterwards inherits
    ``0600`` under either one. The hook is ``_verify_or_init_meta``, whose ``meta``
    insert opens the transaction whose journal is asserted here; on the unfixed
    ordering that journal is ``0644``.

    The file is pre-created ``0644`` so the case does not depend on the runner's
    umask — and because reopening an existing store is the common path anyway.
    """
    path = tmp_path / "memory.db"
    path.touch()
    path.chmod(0o644)
    observed: list[int | None] = []
    original = SqliteMemoryStore._verify_or_init_meta

    def observing(store: SqliteMemoryStore, conn: sqlite3.Connection) -> None:
        original(store, conn)
        observed.append(_journal_mode(path))

    monkeypatch.setattr(SqliteMemoryStore, "_verify_or_init_meta", observing)

    make_store()

    assert observed[0] is not None, "setup should have opened a journal"
    assert observed == [0o600]


def test_a_sidecar_that_was_already_there_is_restricted_at_open(
    make_store: Callable[..., SqliteMemoryStore], tmp_path: Path
) -> None:
    """ADR-0004 §4 reaches a sidecar this process did not create (#490).

    SQLite copies the database file's mode onto a sidecar **it creates**, which is
    what makes restricting the file before the first statement enough for those. It
    does nothing for one already on disk: a ``-wal``/``-shm`` left by a process that
    put this file into WAL mode keeps its own mode across a reopen and then takes
    Tier 1 pages.

    Planted at ``0644`` and asserted after a *reopen*, because that is the only shape
    that can fail: a sidecar SQLite makes for an already-``0600`` file is ``0600``
    however this store is written. Nothing in this codebase sets ``journal_mode``, so
    SQLite neither reads nor writes these two — the mode asserted is this store's own
    chmod and nothing else.
    """
    path = tmp_path / "memory.db"
    make_store().close()
    sidecars = [Path(f"{path}{suffix}") for suffix in ("-wal", "-shm")]
    for sidecar in sidecars:
        sidecar.touch()
        sidecar.chmod(0o644)

    make_store()

    assert [each.stat().st_mode & 0o777 for each in sidecars] == [0o600, 0o600]


# --- the #457 regression (ADR-0128 §1, §5 item 4) ---------------------------
#: The instants #457's fixture is dated against, on this module's own clock.
#: ``closed`` is strictly before ``now``, which is what makes a record the fixture
#: labels window-closed actually closed at the measurement instant.
_AGED_INSTANTS = Instants(
    now=_NOW,
    written=datetime(2026, 1, 1, tzinfo=UTC),
    closed=datetime(2026, 4, 1, tzinfo=UTC),
    opened=datetime(2026, 2, 1, tzinfo=UTC),
)

#: What ``_RESULT_OVERFETCH`` was before ADR-0128 §1 removed it, kept here as the
#: **counterfactual** and deliberately not read from the store module: it no longer
#: exists there, and the number's whole job now is to say how badly the fixture
#: below would have beaten the arithmetic #457 filed against. A store over-fetching
#: ``limit * 8`` candidates and filtering afterwards serves *nothing* eligible once
#: more than that many ineligible records rank nearer.
_RETIRED_OVERFETCH = 8

#: The conflict-probe shape ``MemoryIngestor._detect_conflicts`` reads with: the
#: ceiling plus two rows of headroom (ADR-0079 §1's overflow probe and the
#: proposal's own record). #457 is a report about this call.
_CONFLICT_PROBE_LIMIT = 5


async def test_an_above_threshold_same_kind_conflict_survives_a_crowd_that_used_to_hide_it(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """Issue #457's regression, in the shape the issue asks for (ADR-0128 §5 item 4).

    #457 asks for "a ``SqliteMemoryStore`` regression that plants enough filtered
    nearer neighbours (other-kind and window-closed) to hide an above-threshold
    same-kind conflict, since the shared conformance suite runs over
    ``FakeMemoryStore`` and cannot reach this path". This is that regression, over
    #799's aged-store fixture, which already builds a store at a chosen closure
    fraction with both of ADR-0112 §8's producers planting into it.

    **The fixture is above the threshold and the assertion says so.** One topical
    cluster, 90% of it window-closed, and half the live remainder a different kind
    — so the oracle counts far more ineligible records nearer than the fifth
    eligible one than the retired over-fetch could ever have held. Before ADR-0128
    §1 this call returned **zero** of the conflicts it asked for while every one of
    them was live, above threshold and the right kind, and nothing above the store
    could tell that from a store that simply held none: ``_detect_conflicts``
    records the consequence in its own docstring — "what it never surfaced is
    invisible here" — and ``DefaultMemoryPolicy``'s asserted-conflict gates are
    predicates over the set they are *handed*, so an unsurfaced ``USER_ASSERTED``
    conflict turns what should be an ``ASK_USER`` into a ``SUPERSEDE`` and the
    profile silently commits a self-contradiction.

    **The counterfactual is asserted first**, because without it this case passes
    on a store that was never crowded and would certify nothing. It is stated
    against a frozen 8 rather than a live constant: the constant is gone, and the
    number is a fact about the past.
    """
    spec = AgedStoreSpec.sized(
        total=1_200, crowding=1_200, closed_fraction=0.9, preference_share=0.5
    )
    aged = await plant(spec, embedder=ClusteredEmbedder(), instants=_AGED_INSTANTS)
    store = make_store(embedder=ClusteredEmbedder())
    await install(store, aged)
    query = aged.topic_query(0)
    ranked = await aged.rank(query, kinds=[MemoryKind.SEMANTIC])
    entitled = [entry.record_id for entry in ranked if entry.eligible]

    crowd = filtered_neighbours(ranked, limit=_CONFLICT_PROBE_LIMIT)
    assert crowd > _CONFLICT_PROBE_LIMIT * _RETIRED_OVERFETCH, (
        f"only {crowd} ineligible records rank nearer than the fifth eligible one, which the "
        f"retired over-fetch would have absorbed — this fixture cannot witness #457"
    )

    found = await store.search(query, limit=_CONFLICT_PROBE_LIMIT, kinds=[MemoryKind.SEMANTIC])

    assert [record.id for record in found.records] == entitled[:_CONFLICT_PROBE_LIMIT], (
        "the conflict probe did not surface the nearest eligible same-kind records — a "
        "window-closed or other-kind neighbour spent a candidate slot (ADR-0128 §1)"
    )
    assert found.capped is False  # a full page, which certifies nothing (§2's third clause)

    # And the other half of what #457 asks for: a caller can now tell "there are no
    # more" from "I ran out of candidates". This read exhausts the eligible set, so
    # `capped=False` is the certification ADR-0128 §2's first clause defines — the
    # thing the issue says nothing above the store could do.
    whole = await store.search(query, limit=len(entitled) + 5, kinds=[MemoryKind.SEMANTIC])

    assert [record.id for record in whole.records] == entitled
    assert whole.capped is False


async def test_an_absent_rows_refusal_says_no_record_is_stored_under_that_id(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """ADR-0219 §3's third fact, on ``SqliteMemoryStore``'s own wording.

    §3 requires the refusal to name "what the store found — the stored revision, or
    that the id named nothing", and ``MemoryStoreContract``'s two message arms hold
    every implementation to everything about that which is wording-free: the id, the
    expectation, no revision the store could not have found, and the two limbs
    reading differently. What they deliberately do **not** carry is a vocabulary for
    absence — §3 declares none, so a shared suite reading for one would fail a
    conforming store whose spelling it had not anticipated.

    A store's own sentence is a property of that store, so it is pinned here, where
    this backend's other own properties are. Without it every assertion in the suite
    is satisfied by "…at revision 1: stale request", which names both other facts and
    leaves an operator unable to tell the missing row from the moved one (#1835).
    """
    store = make_store()
    await store.add(_semantic("vanished", "the version the caller read"))
    read = await store.get("vanished")
    assert read is not None
    assert await store.delete("vanished") is True

    with pytest.raises(MemoryStoreStaleError) as absent:
        await store.write_atomic(
            [
                MemoryWrite(
                    record=_semantic("vanished", "computed over a record that is gone"),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=read.revision,
                )
            ]
        )

    assert "no record is stored under that id" in str(absent.value)


async def test_a_name_a_held_row_carries_in_an_escaped_form_is_found_carried(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """ADR-0388 §2:2 over a row whose JSON spells the name with an escape.

    A held memory's confirmation names an asking activation whose episode the store
    does not hold, and its stored row spells that id with a ``\\u`` escape, which
    decodes to the same record. A memory copying the same confirmation through a
    withholding store adds no name: the held row already carries it, found among its
    decoded strings though its text does not hold the id as written.
    """
    store = make_store(sight_mode=SightMode.WITHHOLD)
    await store.add(_on_channel("activation:ours"))
    asked = confirmed_support("activation:ours", asking_activation="act-gone")
    await store.add(memory("held", "distinctive, confirmed", asked))
    store._conn.execute(
        "UPDATE records SET data = replace(data, '\"act-gone\"', '\"\\u0061ct-gone\"') "
        "WHERE id = 'held'"
    )
    row = store._conn.execute("SELECT data FROM records WHERE id = 'held'").fetchone()
    assert "act-gone" not in row[0]
    held = await store.get("held")
    assert isinstance(held, Memory)
    assert held.supports == (asked,)

    await store.bound(Sight.of_run(RecordHome.owners())).add(
        memory("dispute", "distinctive, disputed", asked)
    )

    assert await store.get("dispute") is not None


class TestSqliteMemoryStoreContract(MemoryStoreContract):
    """Runs SqliteMemoryStore through the shared MemoryStore conformance suite.

    Inherits this module's ``integration`` mark (native sqlite-vec + filesystem);
    ``make_store`` closes the store on teardown.
    """

    @pytest.fixture
    def store(self, make_store: Callable[..., SqliteMemoryStore]) -> MemoryStore:
        return make_store()

    @pytest.fixture
    def candidate_ceiling(self) -> int | None:
        """sqlite-vec's own ``k`` cap, which is this store's whole ceiling.

        The number the suite's two ceiling cases are constructed against, and the
        only thing left that can shorten a ``SqliteMemoryStore`` result below
        ``limit`` now that every eligibility predicate binds before the cut
        (ADR-0128 §1). Read from the module rather than restated, so a lane that
        decouples it from the pinned dependency (#411 part 2) re-runs these cases at
        the new value instead of being failed by a stale literal.
        """
        return _VEC_KNN_MAX_K

    async def record_unusable_walk_position(self, store: MemoryStore, walk: str) -> None:
        """Write a position this build cannot read into ``walk_positions``.

        Reaches past the Protocol on purpose: every position the contract hands out
        is by construction usable, so ADR-0114 §4's discard-and-restart is reachable
        only by planting one the way an older or newer build would have left it. The
        column is ``TEXT`` precisely so a future encoding is storable and this
        build's response to one is a restart rather than a fault.
        """
        assert isinstance(store, SqliteMemoryStore)
        store._conn.execute(
            "INSERT INTO walk_positions(walk, position) VALUES (?, ?) "
            "ON CONFLICT(walk) DO UPDATE SET position = excluded.position",
            (walk, "written-by-a-build-that-is-not-this-one"),
        )

    async def corrupt_stored_record(self, store: MemoryStore, record_id: str) -> bool:
        """Overwrite the row's payload with text no decoder accepts (ADR-0342 §2:5).

        Reaches past the Protocol on purpose: every write the contract admits is
        validated, so a corrupt payload is reachable only by planting one the way a
        damaged file would leave it.
        """
        assert isinstance(store, SqliteMemoryStore)
        store._conn.execute("UPDATE records SET data = '{not json' WHERE id = ?", (record_id,))
        return True

    async def record_walk_position_beyond_the_store(self, store: MemoryStore, walk: str) -> None:
        """Write a rowid above ``sqlite_sequence``'s high-water mark for ``records``.

        Above what the table has ever *issued*, not merely above what it holds:
        the second is an ordinary state after a delete and must be left alone.
        """
        assert isinstance(store, SqliteMemoryStore)
        row = store._conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'records'"
        ).fetchone()
        beyond = (0 if row is None else int(row[0])) + _BEYOND_MARGIN
        store._conn.execute(
            "INSERT INTO walk_positions(walk, position) VALUES (?, ?) "
            "ON CONFLICT(walk) DO UPDATE SET position = excluded.position",
            (walk, mint_position(walk, beyond).token),
        )

    @pytest.fixture
    def store_factory(
        self, make_store: Callable[..., SqliteMemoryStore]
    ) -> Callable[[Callable[[], datetime]], MemoryStore]:
        return lambda now: make_store(now=now)

    @pytest.fixture
    def sight_store_factory(
        self, make_store: Callable[..., SqliteMemoryStore]
    ) -> Callable[[SightMode], MemoryStore]:
        """A store on a file of its own per call, so two compared stores share nothing."""
        made = itertools.count()
        return lambda mode: make_store(name=f"sight-{next(made)}.db", sight_mode=mode)

    @contextlib.asynccontextmanager
    async def store_suspended_mid_write(
        self,
    ) -> AsyncIterator[SuspendedMidWrite[MemoryStore]]:
        """Park a named write's worker thread inside the connection's turn.

        ``arm(operation)`` wraps that operation's ``_<operation>_sync`` — inside
        ``async with self._lock`` and inside the ``to_thread`` the event loop
        cannot interrupt, which is exactly where ADR-0054's bug lived — so the
        first worker to reach it blocks and every later one runs free. Each
        distinct lock site is a separate place the bug can reappear (#370), and
        the sync-method suffix matches the operation name (``add`` →
        ``_add_sync``, ``write_atomic`` → ``_write_atomic_sync``). Blocking there
        is what makes the case deterministic: left to run, a commit finishes in
        microseconds and whether the second caller arrives while the worker still
        holds the connection would be a race, so the invariant would be exercised
        only sometimes.

        Its own store on its own connection, not the ``store`` fixture's: the
        suspended worker is parked for the length of the case, and sharing would
        make an unrelated failure hang instead of fail.
        """
        store = SqliteMemoryStore(
            traces_sink=FakeTraceSink(), path=":memory:", embedder=HashingEmbedder(dimensions=8)
        )
        log = ResourceLog()
        suspension = ThreadSuspension()

        def arm(operation: str) -> SuspendedCall:
            # Detail delegates to get; suspend the resource it actually uses.
            operation = "get" if operation == "episode_chunk" else operation
            original = getattr(store, f"_{operation}_sync")
            armed = threading.Event()

            def blocking(*args: object) -> object:
                with log.inside():  # the span the connection is genuinely in use for
                    if not armed.is_set():  # the first worker only; later ones run free
                        armed.set()
                        suspension.hold()
                    return original(*args)

            setattr(store, f"_{operation}_sync", blocking)
            return suspension

        try:
            yield SuspendedMidWrite(store=store, log=log, arm=arm)
        finally:
            suspension.release()
            # An implementation that released the connection early leaves a
            # worker still using it; closing under that is a native crash rather
            # than a reported failure, so give the worker a turn to unwind and
            # let the assertion above be the thing that speaks.
            await asyncio.sleep(0.05)
            store.close()

    @contextlib.asynccontextmanager
    async def store_suspended_at_its_first_await(
        self,
    ) -> AsyncIterator[tuple[MemoryStore, Callable[[str], SuspendedCall]]]:
        """Park the named call at its own first ``await`` — which is not one place.

        A different position from ``store_suspended_mid_write`` above, and
        deliberately so. ADR-0060's hook goes *inside the connection*, which for
        this store is after the embedding; ADR-0065's must be at the method's own
        first suspension point. For ``add`` and ``write_atomic`` that is exactly
        the boundary the #286 tear straddled — the content read for the vector
        before it, the id and the JSON read after — so a hook at the later position
        would let the mutation land past every read, observe one coherent version,
        and certify the bug.

        **Three of the operations suspend on the embedder and the rest do not**,
        which is why the widened hook takes the operation's name (#436).
        ``add``, ``write_atomic`` and ``search`` all embed before they touch the
        connection, so the injected ``Embedder`` is their first ``await``.
        ``list_beliefs``, ``get_many``, ``get_history`` and ``select`` embed
        nothing: the first ``await`` of each is ``async with self._lock``, so the
        lever there is the lock itself, wrapped so one acquisition can be held at
        the door. ``select``
        joins them because it carries no query and so reaches no embedder at all
        (ADR-0237 §4). Suspending it anywhere later — inside
        ``_list_beliefs_sync``, say — would put the mutation past the point a
        non-conforming implementation would have read ``bands``, which is the
        entry-side mistake ADR-0065 §3 warns about, in mirror image.

        Arming is deferred to ``arm`` because the read cases must seed the store
        first, and every seeding ``add`` embeds: a hook armed at construction would
        spend its one suspension on a precondition.

        Its own store on its own connection, like the hook above, so a failure
        leaves nothing parked on the ``store`` fixture's.
        """
        embedder = _GatedEmbedder(HashingEmbedder(dimensions=8))
        store = SqliteMemoryStore(
            traces_sink=FakeTraceSink(), path=":memory:", embedder=embedder, now=_fixed_now
        )
        lock = _GatedLock(store._lock)

        def arm(operation: str) -> SuspendedCall:
            if operation in {"list_beliefs", "get_many", "get_history", "select"}:
                # Installed only when it is needed, so every other case runs on the
                # store's own lock. `_lock` is typed `asyncio.Lock`; this stands in
                # for one and is only ever entered through `async with`.
                store._lock = lock  # type: ignore[assignment]
                lock.arm()
                return lock
            embedder.arm()
            return embedder

        try:
            yield store, arm
        finally:
            embedder.release()
            lock.release()
            store.close()


class _GatedEmbedder:
    """An ``Embedder`` that parks its next call, once armed, until the suite releases it.

    ``FakeEmbedder``/``HashingEmbedder`` cannot suspend, and the first ``await`` of
    every store method that embeds is that embedding, so the input-observation
    cases need one that can. Only the call after ``arm`` is gated: the cases seed
    the store before arming and read it back afterwards, and both of those embed
    too.
    """

    def __init__(self, delegate: Embedder) -> None:
        """Wrap ``delegate``; unarmed, so nothing suspends until :meth:`arm`."""
        self._delegate = delegate
        self._armed = False
        self._entered = asyncio.Event()
        self._released = asyncio.Event()

    def arm(self) -> None:
        """Make the next :meth:`embed` suspend."""
        self._armed = True

    @property
    def model_id(self) -> str:
        """The wrapped embedder's identifier."""
        return self._delegate.model_id

    @property
    def dimensions(self) -> int:
        """The wrapped embedder's vector length."""
        return self._delegate.dimensions

    async def embed(self, texts: Sequence[str]) -> list[Embedding]:
        """Suspend on the first call, then delegate."""
        if self._armed:
            self._armed = False
            self._entered.set()
            await self._released.wait()
        return await self._delegate.embed(texts)

    async def reached(self) -> None:
        """Wait until the gated call has arrived."""
        async with asyncio.timeout(_GATE_SECONDS):
            await self._entered.wait()

    def release(self) -> None:
        """Let the gated call finish; idempotent."""
        self._released.set()


class _GatedLock:
    """The store's ``asyncio.Lock``, wrapped so one acquisition can be held at the door.

    ``list_beliefs`` is the one operation the input-observation cases drive that
    never embeds, so its first ``await`` is the lock rather than the embedder. The
    suspension goes *before* ``acquire``, not after: a conforming implementation
    has materialised both filters on its first executed lines and cannot be reached
    by the mutation, while one that read them after taking the lock would be.
    """

    def __init__(self, delegate: asyncio.Lock) -> None:
        """Wrap ``delegate``; unarmed, so nothing suspends until :meth:`arm`."""
        self._delegate = delegate
        self._armed = False
        self._entered = asyncio.Event()
        self._released = asyncio.Event()

    def arm(self) -> None:
        """Make the next acquisition suspend before it takes the lock."""
        self._armed = True

    async def __aenter__(self) -> None:
        """Suspend if armed, then take the real lock."""
        if self._armed:
            self._armed = False
            self._entered.set()
            await self._released.wait()
        await self._delegate.acquire()

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Release the real lock."""
        self._delegate.release()

    async def reached(self) -> None:
        """Wait until the gated call has arrived."""
        async with asyncio.timeout(_GATE_SECONDS):
            await self._entered.wait()

    def release(self) -> None:
        """Let the gated call take the lock; idempotent."""
        self._released.set()


async def _spin(iterations: int = 50) -> None:
    """Yield to the event loop repeatedly so a pending cancellation can unwind."""
    for _ in range(iterations):
        await asyncio.sleep(0)


async def test_cancelling_a_write_does_not_release_the_connection(tmp_path: Path) -> None:
    """A cancelled write must not free the lock while its worker thread runs (ADR-0054).

    The bug: ``asyncio.to_thread`` cannot interrupt a running worker, so if the
    awaiting coroutine were simply cancelled the ``async with self._lock`` would
    unwind and release the lock while the worker was still using the shared
    connection — letting a second caller use the same connection concurrently,
    which SQLite refuses. This blocks a worker mid-``add``, cancels the awaiting
    task, and asserts the lock stays held until the worker finishes, then that a
    second write lands on an intact connection.
    """
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "cancel.db",
        embedder=HashingEmbedder(dimensions=8),
    )
    entered = threading.Event()
    release = threading.Event()
    original_add = store._add_sync

    def blocking_add(
        record: MemoryRecord, vector: Embedding | None, labels: Sequence[Embedding]
    ) -> None:
        # Block only the first worker (record "a"): it enters, signals, and waits
        # inside the connection's turn until the test lets it finish.
        if not entered.is_set():
            entered.set()
            if not release.wait(timeout=5):  # pragma: no cover - only on a hang
                msg = "the blocked worker was never released"
                raise AssertionError(msg)
        original_add(record, vector, labels)

    store._add_sync = blocking_add  # type: ignore[method-assign]
    try:
        first = asyncio.ensure_future(store.add(_semantic("a", "alpha")))
        assert await asyncio.to_thread(entered.wait, 5), "worker never entered"
        assert store._lock.locked()  # the worker holds the connection under the lock

        first.cancel()
        await _spin()
        # The invariant: cancellation did NOT release the lock — the worker thread
        # is still running, so the connection is still exclusively held. On the
        # pre-ADR-0054 code the lock would already be free here.
        assert store._lock.locked()

        # A second write queues on the lock; it must not begin on the shared
        # connection while the first worker is still running.
        second = asyncio.ensure_future(store.add(_semantic("b", "bravo")))
        await _spin()
        assert not second.done()
        assert store._lock.locked()

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        await second  # must not raise "recursive use of cursors"/locked

        # The connection is intact: the deferred-to-completion first write did
        # commit, and the second landed cleanly on top of it.
        assert await store.get("a") is not None
        assert await store.get("b") is not None
        assert not store._lock.locked()
    finally:
        release.set()
        store.close()


async def test_cancellation_takes_precedence_over_a_worker_error(tmp_path: Path) -> None:
    """A cancelled call whose worker then fails still raises CancelledError (ADR-0054).

    Once a cancellation has been absorbed, the worker's own failure is moot: the
    caller asked to cancel, so it must see ``CancelledError`` — not the store error
    the worker happened to raise as it finished. And the connection must survive
    both, so the next call lands cleanly.
    """
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "cancel.db",
        embedder=HashingEmbedder(dimensions=8),
    )
    entered = threading.Event()
    release = threading.Event()

    def failing_add(
        record: MemoryRecord, vector: Embedding | None, labels: Sequence[Embedding]
    ) -> None:
        del labels
        entered.set()
        if not release.wait(timeout=5):  # pragma: no cover - only on a hang
            msg = "the blocked worker was never released"
            raise AssertionError(msg)
        raise MemoryStoreError("worker failed as it finished")

    store._add_sync = failing_add  # type: ignore[method-assign]
    try:
        first = asyncio.ensure_future(store.add(_semantic("a", "alpha")))
        assert await asyncio.to_thread(entered.wait, 5), "worker never entered"
        first.cancel()
        await _spin()
        assert store._lock.locked()

        release.set()
        # The worker raises MemoryStoreError as it finishes, but the caller was
        # cancelled: it must observe the cancellation, not the store error.
        with pytest.raises(asyncio.CancelledError):
            await first

        # The connection is intact despite the worker's error under cancellation.
        del store._add_sync  # restore the real implementation
        assert await store.add(_semantic("b", "bravo")) == "b"
        assert await store.get("b") is not None
        assert not store._lock.locked()
    finally:
        release.set()
        store.close()


async def test_a_base_exception_from_the_worker_reaches_the_caller() -> None:
    """ADR-0054's relay carries every failure, not only the ``Exception`` half (#680).

    ``_run_to_completion`` answers out of its relay lists alone whenever the worker
    finished before the wait loop's first check. A failure the relay never captured
    leaves both lists empty, so the caller is answered from an empty ``outcome`` —
    an ``IndexError`` standing in for the cause and not chained to it.

    The lever forces that path every time. Without it, which of the two paths a
    caller gets is a race, and a case that only sometimes reaches the defect is not
    evidence about it. ``KeyboardInterrupt`` stands in for the class; ``SystemExit``
    and a ``CancelledError`` raised by the work itself are the other members.

    Its own copy of the helper, deliberately: ADR-0060 refuses this shape a shared
    home, so each copy is a separate place the relay could be narrow (#680).
    """

    def aborts() -> None:
        raise KeyboardInterrupt

    with worker_finished_before_the_first_check(), pytest.raises(KeyboardInterrupt):
        await _run_to_completion(aborts)


async def test_repeated_cancellation_does_not_consume_the_executor() -> None:
    """Absorbing a cancellation costs one executor job, however many arrive (#697).

    Each absorbed cancellation hands the loop something to wait on. A copy that
    submits a fresh blocking ``done.wait`` per cancellation leaves every earlier
    one running, because nothing can interrupt a thread parked in ``Event.wait``
    before the worker sets it — so repeated cancellation of *one* blocked call
    occupies the whole default pool and starves unrelated thread work, which turns
    a single stalled store operation into a process that can run none.

    Pinned in this module rather than once for the family, because ADR-0060
    refuses this helper a shared home: each copy is a separate place the reuse can
    be lost, and a single pin on one copy is exactly how six later copies came to
    be written with the defect rather than without it (#697).

    The pool is deliberately small and the probe is the assertion: counting
    threads would measure the executor's growth policy, while the probe measures
    the property — that something else can still run. The cancellation is still
    re-raised at the end, because a "fix" that stopped absorbing it would bound
    the pool by abandoning ADR-0054's invariant instead.

    The bounded executor is installed as this loop's default because the helper
    submits to ``None``; pytest-asyncio gives each test its own loop, so the
    substitution dies with the test and only the pool needs shutting down.
    """
    workers = 4
    loop = asyncio.get_running_loop()
    executor = ThreadPoolExecutor(max_workers=workers)
    loop.set_default_executor(executor)
    release = threading.Event()
    entered = threading.Event()

    def blocked() -> str:
        entered.set()
        if not release.wait(timeout=5):  # pragma: no cover - only on a hang
            msg = "the blocked worker was never released"
            raise AssertionError(msg)
        return "done"

    call = asyncio.ensure_future(_run_to_completion(blocked))
    try:
        assert await asyncio.to_thread(entered.wait, 5), "worker never entered"
        for _ in range(workers * 3):
            call.cancel()
            await _spin()

        probe = loop.run_in_executor(executor, lambda: "probe")
        finished, _ = await asyncio.wait([probe], timeout=1)
        assert finished, "the absorbed cancellations consumed the whole executor"

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await call
    finally:
        # Released and settled *before* the pool is shut down, so a failing run
        # reports the assertion above rather than a "cannot schedule new futures
        # after shutdown" from the helper still submitting into a closing pool.
        release.set()
        await asyncio.gather(call, return_exceptions=True)
        executor.shutdown(wait=True)


# --- ADR-0109 §8: the field needs no column and no migration ----------------


async def test_a_confirming_instant_survives_the_stores_round_trip(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """The exact instant comes back, not merely a truthy one (ADR-0109 §10).

    The store persists each record as ``model_dump_json()`` in a ``data`` column
    and decodes it back through pydantic, so this is the check that ``Provenance``
    really is what round-trips rather than an inventory of columns somebody has to
    remember to extend. The instant is deliberately *not* ``last_updated``, so a
    codec that dropped the field and left the other stamp standing fails here.
    """
    confirmed_at = datetime(2025, 7, 4, 8, 30, tzinfo=UTC)
    store = make_store()
    record = EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id="s1",
        content="the office moved to Lisbon",
        occurred_at=_WHEN,
        provenance=Provenance(
            source=MemorySource.OBSERVED,
            confidence=0.6,
            last_updated=_WHEN,
            last_confirmed_at=confirmed_at,
        ),
    )

    await store.add(record)
    got = await store.get("s1")

    assert isinstance(got, EpisodicMemory)
    assert got.provenance.last_confirmed_at == confirmed_at
    assert got.provenance.last_updated == _WHEN


async def test_a_blob_written_before_the_field_existed_decodes_as_unknown(
    tmp_path: Path, make_store: Callable[..., SqliteMemoryStore]
) -> None:
    """ADR-0103 §9's fourth clause, satisfied by the default rather than a migration.

    "No migration writes a ``last_confirmed_at`` for a record stored before this
    decision" (ADR-0109 §8), and nothing has to: the field is additive with a
    ``None`` default, so a blob whose JSON has no such key decodes as *unknown*.
    This is what makes that a checked claim rather than a stated one — the key is
    stripped from the stored ``data`` out of band, which is exactly the shape a
    record written by an older build has.

    ``is None`` exactly, and its sibling over the same decode path is the
    round-trip above: without one, this case passes against a build that never
    writes the field at all.
    """
    database = tmp_path / "memory.db"
    store = make_store()
    await store.add(_episode("p1", "prefers concise replies"))
    store.close()

    raw = sqlite3.connect(str(database))
    try:
        (data,) = raw.execute("SELECT data FROM records WHERE id = 'p1'").fetchone()
        payload = json.loads(data)
        assert "last_confirmed_at" in payload["provenance"], (
            "the strip below would be vacuous if the field were never serialised"
        )
        del payload["provenance"]["last_confirmed_at"]
        raw.execute("UPDATE records SET data = ? WHERE id = 'p1'", (json.dumps(payload),))
        raw.commit()
    finally:
        raw.close()

    got = await make_store().get("p1")

    assert isinstance(got, EpisodicMemory)
    assert got.provenance.last_confirmed_at is None


# --- ADR-0217 §9: a record already in a store is decoded, never defaulted ----


async def test_a_blob_with_no_score_and_no_legacy_mark_is_refused(
    tmp_path: Path, make_store: Callable[..., SqliteMemoryStore]
) -> None:
    """The negative control, and the mapping's one direction (ADR-0217 §9).

    ``false`` and an **absent** member are both taken, because a build older still than
    ADR-0204 wrote neither key. Since ADR-0393 §4:2 the score is required with no
    default, and the upgrade scored every record from before (§4:6), so a row at this
    build's label carrying neither is no record a build wrote: it is refused rather than
    read as anyone's, which would be the default ADR-0393 removed.

    From ADR-0417's format step the record stores its score and no placement (§9:1), and
    a file at an earlier label is dropped whole (§8:3), so no record written under
    ADR-0204 is read: a row at this label carrying ADR-0204's ``true`` and no score is
    refused too, never decoded narrowed.
    """
    database = tmp_path / "memory.db"
    store = make_store()
    await store.add(_episode("p1", "prefers concise replies"))
    await store.add(_episode("p2", "prefers a written summary"))
    await store.add(_episode("p3", "prefers a phone call"))
    store.close()

    raw = sqlite3.connect(str(database))
    try:
        for record_id, legacy in (("p1", False), ("p2", None), ("p3", True)):
            (data,) = raw.execute("SELECT data FROM records WHERE id = ?", (record_id,)).fetchone()
            payload = json.loads(data)
            del payload["score"]
            if legacy is not None:
                payload["provenance"]["supplied_withheld_content"] = legacy
            raw.execute(
                "UPDATE records SET data = ? WHERE id = ?", (json.dumps(payload), record_id)
            )
        raw.commit()
    finally:
        raw.close()

    reopened = make_store()

    for record_id in ("p1", "p2", "p3"):
        with pytest.raises(MemoryStoreError):
            await reopened.get(record_id)


# --- the revision issuer, where its guarantees actually live (ADR-0219 §7) ------


def _revisions(database: Path) -> dict[str, int]:
    """Every row's stored ``revision``, keyed by record id, read out of band."""
    raw = sqlite3.connect(str(database))
    try:
        return {str(row[0]): int(row[1]) for row in raw.execute("SELECT id, revision FROM records")}
    finally:
        raw.close()


async def test_the_revision_issuer_survives_a_reopen(tmp_path: Path) -> None:
    """ADR-0219 §1's durability half, which no in-memory store can be asked for.

    "For the life of that store" is scoped by durability: for a durable store it is
    the life of the *data*, so the issuer's state is persisted beside the records
    and a stamp issued before a restart is never issued again after one. The record
    is deleted and a different one stored at its id across the reopen, because that
    is the sequence a per-id counter or a rebuilt-from-the-rows issuer would get
    wrong — and getting it wrong lands a stale write on a replacement it was never
    decided against.
    """
    db = tmp_path / "memory.db"
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8), now=_fixed_now
    )
    try:
        await store.add(_semantic("t", "the record the caller read"))
        first = await store.get("t")
        assert first is not None
    finally:
        store.close()

    reopened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8), now=_fixed_now
    )
    try:
        assert await reopened.delete("t") is True
        await reopened.add(_semantic("t", "a different record at the same id"))

        with pytest.raises(MemoryStoreStaleError):
            await reopened.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "computed over the destroyed row"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    )
                ]
            )

        survivor = await reopened.get("t")
        assert survivor is not None
        assert survivor.content == "a different record at the same id"
    finally:
        reopened.close()


@pytest.mark.skipif(sys.platform == "win32", reason="the child's exit assumes POSIX semantics")
async def test_the_revision_issuer_survives_a_crash_and_not_only_a_close(tmp_path: Path) -> None:
    """ADR-0219 §1's own word, and the trap the reopen arms cannot reach.

    An implementation holding the issuer in memory and flushing it on ``close``
    passes every one of them and reissues after a kill. The child stores records and
    is killed without closing the store, having first deleted the highest-revision
    row — the value no surviving row records, so reconstructing an issuer from the
    rows present (which §1 forbids by name) hands it out again on the very next
    write.
    """
    db = tmp_path / "memory.db"
    child = Path(__file__).parent / "_revision_crash_child.py"
    result = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, str(child), str(db)],
        capture_output=True,
        check=False,
    )
    assert result.returncode == 42, f"the child did not die where it meant to: {result.stderr!r}"
    destroyed = int(result.stdout.strip())
    assert destroyed > 0

    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8), now=_fixed_now
    )
    try:
        await store.add(_semantic("doomed", "stored again at the destroyed id"))
        reborn = await store.get("doomed")
        assert reborn is not None
        assert reborn.revision != destroyed, (
            "the first write after a crash reissued the stamp a deleted row held, so "
            "the issuer was rebuilt from the rows present rather than persisted"
        )

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("doomed", "computed over the pre-crash row"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=destroyed,
                    )
                ]
            )
    finally:
        store.close()


@pytest.mark.skipif(sys.platform == "win32", reason="the child assumes POSIX process semantics")
async def test_a_conditional_write_is_refused_over_another_processs_commit(
    tmp_path: Path,
) -> None:
    """The half of #248's residual no in-process lock can close (ADR-0219 §7).

    ``MemoryIngestor.ingest``'s docstring names it: "An in-process lock says nothing
    about two processes sharing a store file. Closing that needs a compare-and-swap
    on the store itself." So the case is driven across the boundary the claim is
    about — the parent reads a record's revision, a **second process** commits at
    that id, and the parent's conditional write is refused rather than silently
    discarding what the other process wrote.

    A contract arm could not carry this: a non-durable store has no second process,
    and a clause it cannot satisfy is the trap ADR-0046 §4 avoided by scoping
    durability obligations to durable backends (ADR-0219 §7).
    """
    db = tmp_path / "memory.db"
    child = Path(__file__).parent / "_revision_writer_child.py"
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=HashingEmbedder(dimensions=8), now=_fixed_now
    )
    try:
        await store.add(_semantic("t", "the version the parent read"))
        read = await store.get("t")
        assert read is not None

        result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, str(child), str(db), "t", "the version the other process wrote"],
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0, f"the child's write failed: {result.stderr.decode()}"

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "computed over what the parent read"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=read.revision,
                    )
                ]
            )

        survivor = await store.get("t")
        assert survivor is not None
        assert survivor.content == "the version the other process wrote", (
            "the other process's commit was overwritten by a write decided against a "
            "snapshot taken before it — the lost update #248 is about"
        )
    finally:
        store.close()


@pytest.mark.parametrize(
    "shape", ["empty", "expiry", "subject", "walk", "real", "window", "corrupt"]
)
async def test_pre_m36_stores_are_refused_without_modification(tmp_path: Path, shape: str) -> None:
    db = tmp_path / "old.db"
    embedder = HashingEmbedder(dimensions=8)
    records = [_semantic("legacy", "coffee")]
    if shape == "empty":
        _write_legacy_db(db, [])
    elif shape == "expiry":
        _write_legacy_db(db, records, with_expires_at=True)
    elif shape == "subject":
        _write_pre_subject_db(db, records)
    elif shape == "walk":
        _write_pre_walk_db(db, records, drop_top=False)
    elif shape == "window":
        await _write_pre_window_column_db(db, records, embedder)
    else:
        await _write_real_schema_db(db, records, embedder)
        if shape == "corrupt":
            with sqlite3.connect(db) as conn:
                conn.execute("UPDATE records SET data = 'not-json'")
    before = db.read_bytes()
    mode = db.stat().st_mode
    with pytest.raises(IncompatibleStateError, match="fresh M39"):
        SqliteMemoryStore(traces_sink=FakeTraceSink(), path=db, embedder=embedder)
    assert db.read_bytes() == before
    assert db.stat().st_mode == mode


# PW-a0 (ADR-0458 §7:7): the label is 41 now, so the one past it is 42.
@pytest.mark.parametrize("marker", [None, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 42, 0])
def test_current_shape_with_missing_or_unsupported_marker_is_refused(
    tmp_path: Path, marker: int | None
) -> None:
    db = tmp_path / "memory.db"
    embedder = HashingEmbedder(dimensions=8)
    SqliteMemoryStore(traces_sink=FakeTraceSink(), path=db, embedder=embedder).close()
    with sqlite3.connect(db) as conn:
        if marker is None:
            conn.execute("DROP TABLE episode_record_format")
        else:
            conn.execute("UPDATE episode_record_format SET version = ?", (marker,))
    before = db.read_bytes()
    with pytest.raises(IncompatibleStateError, match="fresh M39"):
        SqliteMemoryStore(traces_sink=FakeTraceSink(), path=db, embedder=embedder)
    assert db.read_bytes() == before


async def test_processing_record_and_inspection_survive_reopen(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    embedder = HashingEmbedder(dimensions=8)
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=embedder, now=_fixed_now
    )
    try:
        await store.add(_activation_episode("activation", completed=False))
        before = await store.episode_chunk("activation")
    finally:
        store.close()
    reopened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=db, embedder=embedder, now=_fixed_now
    )
    try:
        assert await reopened.episode_chunk("activation") == before
        assert len((await reopened.episodes()).items) == 1
        # ADR-0284 §6:1: the failed episode is read like any other.
        assert [record.id for record in (await reopened.search("coffee")).records] == ["activation"]
    finally:
        reopened.close()


def _plan(store: SqliteMemoryStore, sql: str, params: Sequence[object]) -> str:
    """SQLite's query plan for ``sql``, flattened to one string."""
    rows = store._conn.execute(f"EXPLAIN QUERY PLAN {sql}", params).fetchall()
    return " | ".join(str(row[-1]) for row in rows)


async def test_a_channel_is_two_indexed_columns_written_with_the_record(tmp_path: Path) -> None:
    """ADR-0283 §1: channel type, instance and number are columns, and reads use the index.

    The reads' own statements are planned against the live schema, so a read that
    reached into the blob for the channel — or scanned the table for a parked
    binding — would show it here rather than as slowness at scale.
    """
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "memory.db",
        embedder=HashingEmbedder(dimensions=8),
        now=_fixed_now,
    )
    try:
        await store.add(_on_channel("on-a"))
        await store.add(_on_channel("nowhere", channel=None))
        await store.add(_activation_episode("other"))
        rows = store._conn.execute(
            "SELECT id, channel_type, channel_instance, rowid FROM records ORDER BY rowid"
        ).fetchall()
        assert [row[:3] for row in rows] == [
            ("on-a", _CHANNEL_A.channel_type, _CHANNEL_A.instance_id),
            ("nowhere", None, None),
            ("other", "informational_event", "source"),
        ]
        assert (await store.channel_episode_ids(_CHANNEL_A, limit=10))[0].number == rows[0][3]

        channel_plan = _plan(
            store,
            "SELECT rowid, id FROM records WHERE channel_type = ? AND channel_instance = ? "
            "AND rowid > ? ORDER BY rowid LIMIT ?",
            ("informational_event", "a", 0, 10),
        )
        assert "records_by_channel" in channel_plan
        assert "TEMP B-TREE" not in channel_plan  # the index already orders by number
        # ADR-0318 §8: the parks index left with ``links.parks``.
        indexes = {
            row[0]
            for row in store._conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'records'"
            )
        }
        assert "records_by_parking" not in indexes
    finally:
        store.close()


class _CountingEmbedder(HashingEmbedder):
    """A hashing embedder that records every text it is asked to embed."""

    def __init__(self, *, dimensions: int) -> None:
        super().__init__(dimensions=dimensions)
        self.texts: list[str] = []

    async def embed(self, texts: Sequence[str]) -> list[Embedding]:
        self.texts.extend(texts)
        return await super().embed(texts)


async def test_an_open_episode_is_an_indexed_column_and_carries_no_vector(
    tmp_path: Path,
) -> None:
    """ADR-0286 §12:4-§12:5: the open column is written with every write, and indexed.

    The store embeds no open episode — the embedder is never asked, and no vector row
    exists — and the write that freezes it embeds its content. The walk's lowest open
    episode and ``open_episodes``' page are planned on the index, not a scan.
    """
    embedder = _CountingEmbedder(dimensions=8)
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "memory.db", embedder=embedder, now=_fixed_now
    )
    try:
        opened = _open_episode("episode")
        await store.add(opened)
        staged = _appended(opened, _fixed_now())
        await store.write_atomic([MemoryWrite(record=staged, mode=MemoryWriteMode.UPSERT)])

        def columns() -> tuple[int, int]:
            (is_open,) = store._conn.execute(
                "SELECT is_open FROM records WHERE id = 'episode'"
            ).fetchone()
            (vectors,) = store._conn.execute("SELECT COUNT(*) FROM vec_records").fetchone()
            return int(is_open), int(vectors)

        assert columns() == (1, 0)
        assert embedder.texts == []

        frozen = _frozen(staged, content="the frozen content")
        await store.write_atomic([MemoryWrite(record=frozen, mode=MemoryWriteMode.UPSERT)])

        assert columns() == (0, 1)
        assert embedder.texts == ["the frozen content"]
        assert [record.id for record in (await store.search("frozen content")).records] == [
            "episode"
        ]
        for sql, params in (
            ("SELECT MIN(rowid) FROM records WHERE is_open = 1", ()),
            (
                "SELECT rowid, data, revision FROM records WHERE is_open = 1 AND rowid > ? "
                "ORDER BY rowid LIMIT ?",
                (0, 10),
            ),
        ):
            plan = _plan(store, sql, params)
            assert "records_by_open" in plan
            assert "TEMP B-TREE" not in plan
    finally:
        store.close()


async def test_episode_numbers_survive_a_reopen_and_are_never_reissued(tmp_path: Path) -> None:
    """ADR-0283 §1: a durable store's counter outlives the process that issued it.

    The highest-numbered episode is deleted before the close, so a counter rebuilt
    from the rows present would hand its number out again after the reopen.
    """
    path = tmp_path / "memory.db"
    embedder = HashingEmbedder(dimensions=8)
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=embedder, now=_fixed_now
    )
    try:
        for record_id in ("first", "second", "third"):
            await store.add(_on_channel(record_id))
        top = (await store.channel_episode_ids(_CHANNEL_A, limit=10))[-1].number
        await store.delete("third")
    finally:
        store.close()
    reopened = SqliteMemoryStore(
        traces_sink=FakeTraceSink(), path=path, embedder=embedder, now=_fixed_now
    )
    try:
        await reopened.add(_on_channel("fourth"))
        held = await reopened.channel_episode_ids(_CHANNEL_A, limit=10)
        assert [entry.episode_id for entry in held] == ["first", "second", "fourth"]
        assert held[-1].number > top
    finally:
        reopened.close()


async def test_a_corrupt_blob_is_still_deletable(tmp_path: Path) -> None:
    """No index the store keeps evaluates a corrupt blob so as to refuse its deletion.

    The parks index ADR-0318 §8 removed was the expression index this was pinned for;
    the property stands for whatever the store indexes.
    """
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "memory.db",
        embedder=HashingEmbedder(dimensions=8),
        now=_fixed_now,
    )
    try:
        await store.add(_on_channel("corrupt"))
        store._conn.execute("UPDATE records SET data = '{not json' WHERE id = 'corrupt'")
        assert await store.delete("corrupt") is True
        assert await store.channel_episode_ids(_CHANNEL_A, limit=10) == ()
    finally:
        store.close()


def test_a_stored_record_that_does_not_decode_renders_none_of_its_values() -> None:
    """ADR-0145 §8, ADR-0321 §2:8: the decode error names no argument an episode keeps.

    An episode's rounds keep the user's arguments, its asked calls' values among them,
    and pydantic renders an error by the configuration of what validated at the top, so
    the decoder hides its input itself and the message it raises carries none of them.
    """
    stored = {
        "kind": "episodic",
        "processing_record": {
            "rounds": [{"asked": [{"part": 1, "values": {"to": "kept@secret.example"}}]}]
        },
    }

    with pytest.raises(MemoryStoreError) as caught:
        SqliteMemoryStore._decode(json.dumps(stored))

    assert "kept@secret.example" not in str(caught.value)


# --- ADR-0345 §7:4: the store embeds each label as it embeds a memory's wording ----------


def _labelled(record_id: str, *texts: str) -> Memory:
    labels = tuple(
        SituationLabel(text=text, added_at=_WHEN, added_by=MemoryWriterName.OBSERVER)
        for text in texts
    )
    return memory(record_id, f"a fact {record_id}", said_support(), labels=labels)


def _label_rows(store: SqliteMemoryStore, record_id: str) -> list[tuple[str, int]]:
    """Each label row the store keeps for ``record_id``, and how many vectors it has."""
    return [
        (str(text), int(vectors))
        for text, vectors in store._conn.execute(
            "SELECT l.text, (SELECT COUNT(*) FROM vec_situation_labels v "
            "WHERE v.rowid = l.label_rowid) FROM situation_labels l "
            "JOIN records r ON r.rowid = l.record_rowid WHERE r.id = ? ORDER BY l.label_rowid",
            (record_id,),
        )
    ]


async def test_each_label_is_embedded_and_replaced_with_its_memory(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """§7:4: one row and one vector per label, rewritten with every write of the memory."""
    store = make_store()
    await store.add(_labelled("m", "when travelling", "at the dentist"))
    assert _label_rows(store, "m") == [("when travelling", 1), ("at the dentist", 1)]

    await store.add(_labelled("m", "at the dentist"))

    assert _label_rows(store, "m") == [("at the dentist", 1)]
    assert store._conn.execute("SELECT COUNT(*) FROM vec_situation_labels").fetchone()[0] == 1


async def test_a_removed_memory_takes_its_labels_with_it(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """§7:4: a delete, a purge and a clear leave no label row and no label vector behind."""
    store = make_store()
    await store.add(_labelled("deleted", "a"))
    await store.add(
        _labelled("expired", "b").model_copy(update={"expires_at": _WHEN - timedelta(days=1)})
    )
    await store.add(_labelled("kept", "c"))

    assert await store.delete("deleted")
    assert await store.purge_expired() == 1
    assert _label_rows(store, "kept") == [("c", 1)]
    assert store._conn.execute("SELECT COUNT(*) FROM situation_labels").fetchone()[0] == 1

    await store.clear()

    assert store._conn.execute("SELECT COUNT(*) FROM situation_labels").fetchone()[0] == 0
    assert store._conn.execute("SELECT COUNT(*) FROM vec_situation_labels").fetchone()[0] == 0


async def test_each_label_vector_is_its_own_texts_embedding(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """§7:4: a label is embedded as its wording would be, never as its memory's content."""
    embedder = HashingEmbedder(dimensions=64)
    store = make_store(embedder=embedder)
    await store.add(_labelled("m", "when travelling", "at the dentist"))
    await store.add(_labelled("m", "at the dentist", "on a train"))

    stored = {
        str(text): bytes(vector)
        for text, vector in store._conn.execute(
            "SELECT l.text, v.embedding FROM situation_labels l "
            "JOIN vec_situation_labels v ON v.rowid = l.label_rowid"
        )
    }

    expected = await embedder.embed(["at the dentist", "on a train"])
    assert stored == {
        "at the dentist": sqlite_vec.serialize_float32(list(expected[0])),
        "on a train": sqlite_vec.serialize_float32(list(expected[1])),
    }


# --- a stored score, as a row altered outside the store holds it (ADR-0383 §5:3, §7:3,
# §7:5; ADR-0417 §9:2) ---------------------------------------------------------------------
#
# From ADR-0417's format step a record stores its score and no home, and the row's
# ``score`` column is the score a bound store derives the home from (§9:2). These rows are
# planted over a stored owner's episode's score, in its record and in its column alike, as
# a file altered outside the store could hold them: the column holds the score the record
# decoder reads, and nothing where it reads none, as the retired upgrade to the home
# columns filled them from the decoder's reading.

#: The owner's episode's score, as the store writes it into the record's text.
_OWNERS_SCORE_TEXT = (
    '{"stamps":[{"speaker":"person:owner","viewers":{"kind":"anyone","names":[]},'
    '"sureness":"normal"}]}'
)
_OWNERS_STORED = f'"score":{_OWNERS_SCORE_TEXT}'
#: A score whose derived home is the shared things (ADR-0417 §9's derivations).
_SHARED_SCORE_TEXT = STRANGERS_STAMPS.model_dump_json()
#: A score the decoder refuses for its escape, a lone surrogate as the speaker.
_REFUSED_SCORE_TEXT = (
    '{"stamps":[{"speaker":"\\ud800","viewers":{"kind":"anyone","names":[]},"sureness":"normal"}]}'
)

#: Stored scores no write leaves, each planted over an owner's episode's score, by the
#: SQL that plants it, with the home the record decoder reads there (``None`` where the
#: row has no score it can read, or cannot be decoded at all).
_PLANTED_HOMES: Final[dict[str, tuple[str, RecordHome | None]]] = {
    "none": ("json_remove(data, '$.score')", None),
    "extra-key": (
        f"""json_set(data, '$.score', json('{_OWNERS_SCORE_TEXT[:-1]},"x":1}}'))""",
        None,
    ),
    "string": (f"""json_set(data, '$.score', '{_SHARED_SCORE_TEXT}')""", None),
    "number-speaker": ("json_set(data, '$.score.stamps[0].speaker', 7)", None),
    "object-speaker": ("json_set(data, '$.score.stamps[0].speaker', json('{}'))", None),
    "array-speaker": (
        """json_set(data, '$.score.stamps[0].speaker', json('["person:owner"]'))""",
        None,
    ),
    "no-stamp": ("json_set(data, '$.score.stamps', json('[]'))", None),
    "number-viewers": ("json_set(data, '$.score.stamps[0].viewers', 1)", None),
    # An earlier value of a repeated key the decoder refuses, before one it would read.
    "refused-earlier-duplicate": (
        f"replace(data, '{_OWNERS_STORED}', "
        f"""'"score":{_REFUSED_SCORE_TEXT[:-1]},"stamps":{_SHARED_SCORE_TEXT[10:]}')""",
        None,
    ),
    # The whole record's text read as the decoder reads it: an earlier score key whose
    # value is a JSON5 number SQLite refuses but the decoder parses, and an earlier one
    # whose escape the decoder refuses, beside a later score it would read.
    "earlier-nan-score": (
        f"""replace(data, '{_OWNERS_STORED}', '"score":NaN,"score":{_SHARED_SCORE_TEXT}')""",
        RecordHome.shared(),
    ),
    "earlier-refused-score": (
        f"replace(data, '{_OWNERS_STORED}', "
        f"""'"score":{_REFUSED_SCORE_TEXT},"score":{_SHARED_SCORE_TEXT}')""",
        None,
    ),
    # A payload that is not UTF-8 at all, which no driver reads as text.
    "not-utf-8": ("CAST(x'ff' AS TEXT)", None),
    # A lone surrogate's escape, which SQLite decodes to bytes no driver can read.
    "lone-surrogate-speaker": (
        f"""replace(data, '{_OWNERS_STORED}', '"score":{_REFUSED_SCORE_TEXT}')""",
        None,
    ),
    # Planted over the episode's score and its trigger's alike, as every ``replace`` above
    # does: an episode's score holds every stamp of its parts' (ADR-0417 §4:13; the
    # coordinator's ruling A3 on PR #4021), so a shared score over the owner's trigger
    # alone is no episode the decoder reads.
    "reordered": (
        """json_set(data, '$.score', json('{"stamps":[{"sureness":null,"""
        """"viewers":{"names":["person:owner"],"kind":"named"},"speaker":"unknown"}]}'), """
        """'$.processing_record.trigger.score', json('{"stamps":[{"sureness":null,"""
        """"viewers":{"names":["person:owner"],"kind":"named"},"speaker":"unknown"}]}'))""",
        RecordHome.shared(),
    ),
    "shared": (
        f"json_set(data, '$.score', json('{_SHARED_SCORE_TEXT}'), "
        f"'$.processing_record.trigger.score', json('{_SHARED_SCORE_TEXT}'))",
        RecordHome.shared(),
    ),
    # A key given twice: the decoder keeps the last, inside a score and of the score.
    "inner-duplicate": (
        f"replace(data, '{_OWNERS_STORED}', "
        f"""'"score":{_OWNERS_SCORE_TEXT[:-1]},"stamps":{_SHARED_SCORE_TEXT[10:]}')""",
        RecordHome.shared(),
    ),
    "outer-duplicate": (
        f"""replace(data, '{_OWNERS_STORED}', '{_OWNERS_STORED},"score":{_SHARED_SCORE_TEXT}')""",
        RecordHome.shared(),
    ),
    "outer-duplicate-owner-last": (
        f"""replace(data, '{_OWNERS_STORED}', '"score":{_SHARED_SCORE_TEXT},{_OWNERS_STORED}')""",
        RecordHome.owners(),
    ),
}


#: A placement of the owner alone: a record so placed has a privacy naming the owner alone.
_OWNERS_PLACEMENT: Final = Placement(
    reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_WHEN
)
#: A score whose privacy is anyone: Unknown's stamp at anyone.
_ANYONES_SCORE: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))


def _fill_score_column(store: SqliteMemoryStore, record_id: str) -> None:
    """Set the row's score column to the score its record decodes to, or ``NULL``.

    As a file altered outside the store could hold it, column and record agreeing: the
    retired upgrade filled the home columns from the decoder's reading so (ADR-0383 §5:3).
    """
    try:
        row = store._conn.execute("SELECT data FROM records WHERE id = ?", (record_id,)).fetchone()
        score: str | None = SqliteMemoryStore._decode(str(row[0])).score.model_dump_json()
    except MemoryStoreError, sqlite3.OperationalError:
        score = None
    store._conn.execute("UPDATE records SET score = ? WHERE id = ?", (score, record_id))


async def _planted(
    make_store: Callable[..., SqliteMemoryStore], planted: str, mode: SightMode
) -> tuple[SqliteMemoryStore, MemoryRecord]:
    """A store holding one owner's episode on ``_CHANNEL_A`` with its score replanted,
    and its score column filled from it as the decoder reads it."""
    store = make_store(name=f"planted-{planted}-{mode}.db", sight_mode=mode)
    await store.add(_on_channel("activation:planted"))
    stored = await store.get("activation:planted")
    assert stored is not None
    assert _OWNERS_STORED in store._conn.execute("SELECT data FROM records").fetchone()[0]
    store._conn.execute(
        f"UPDATE records SET data = {_PLANTED_HOMES[planted][0]} WHERE id = ?",  # noqa: S608 — module literals
        ("activation:planted",),
    )
    _fill_score_column(store, "activation:planted")
    return store, stored


def _home_columns(store: SqliteMemoryStore, record_id: str) -> tuple[object, object]:
    """The home the row's score column derives, kind and identifier, read out of band.

    By the SQL functions the store registers on its connection (ADR-0417 §9:2), as a
    bound store's statement reads it.
    """
    row = store._conn.execute(
        "SELECT score_home_kind(score), score_home_id(score) FROM records WHERE id = ?",
        (record_id,),
    ).fetchone()
    assert row is not None
    return row[0], row[1]


@pytest.mark.parametrize("planted", list(_PLANTED_HOMES))
async def test_the_score_column_derives_each_planted_rows_home_as_the_decoder_reads_it(
    make_store: Callable[..., SqliteMemoryStore], planted: str
) -> None:
    """The column derives the home the decoder reads, and none where it reads none (§5:3)."""
    store, _ = await _planted(make_store, planted, SightMode.COUNT)
    home = _PLANTED_HOMES[planted][1]
    assert _home_columns(store, "activation:planted") == (
        (None, None) if home is None else (home.kind.value, home.id)
    )


@pytest.mark.parametrize("planted", list(_PLANTED_HOMES))
async def test_the_decoder_reads_each_planted_home_as_the_table_says(
    make_store: Callable[..., SqliteMemoryStore], planted: str
) -> None:
    """The table's second column is the decoder's own reading, not an assumption."""
    store, _ = await _planted(make_store, planted, SightMode.COUNT)
    expected = _PLANTED_HOMES[planted][1]
    if expected is None:
        # A payload that is not UTF-8 fails in the driver, before the decoder: raised
        # raw today, which #3738 tracks; either way the decoder reads no record there.
        with pytest.raises((MemoryStoreError, sqlite3.OperationalError)):
            await store.get("activation:planted")
    else:
        decoded = await store.get("activation:planted")
        assert decoded is not None
        assert decoded.home == expected


def _decoded_score(store: SqliteMemoryStore, record_id: str) -> Score | None:
    """The score the row's record decodes to, or ``None`` where it decodes to none."""
    try:
        row = store._conn.execute("SELECT data FROM records WHERE id = ?", (record_id,)).fetchone()
        return SqliteMemoryStore._decode(str(row[0])).score
    except MemoryStoreError, sqlite3.OperationalError:
        return None


@pytest.mark.parametrize("planted", list(_PLANTED_HOMES))
@pytest.mark.parametrize("sight_name", list(SIGHTS))
async def test_a_bound_store_reads_a_planted_score_as_the_decoder_and_the_predicate_do(
    make_store: Callable[..., SqliteMemoryStore], planted: str, sight_name: str
) -> None:
    """§7:3: the statement's answer equals the predicate's over the decoded score, on
    every row planted, a key given twice or in another order included; §5:3: a row with
    no score the decoder could read is held by no bound store (ADR-0420 §6:7).

    The row is given back, named and counted exactly where the sight sees the decoded
    score's stamps; a row it does not hold is refused to a conditional write and to an
    upsert as one the store does not hold (§7:5), deleted by nothing and cleared by
    nothing.
    """
    sight = SIGHTS[sight_name]
    store, stored = await _planted(make_store, planted, SightMode.WITHHOLD)
    score = _decoded_score(store, "activation:planted")
    assert (score is None) == (_PLANTED_HOMES[planted][1] is None)
    sees = sight.sees(score)
    bound = store.bound(sight)
    held = [one.episode_id for one in await bound.channel_episode_ids(_CHANNEL_A, limit=10)]
    assert held == (["activation:planted"] if sees else [])
    if sees:
        found = await bound.get("activation:planted")
        assert found is not None
        assert found.score == score
        assert (await bound.channel_episodes(_CHANNEL_A, limit=10)).total == 1
    else:
        assert await bound.get("activation:planted") is None
        assert await bound.get_many(["activation:planted"]) == {}
        assert (await bound.channel_episodes(_CHANNEL_A, limit=10)).total == 0
        assert await bound.export() == []
        with pytest.raises(MemoryStoreStaleError):
            await bound.write_atomic(
                [
                    MemoryWrite(
                        record=stored,
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=stored.revision,
                    )
                ]
            )
        with pytest.raises(MemoryStoreConflictError):
            await bound.add(stored)
        assert await bound.delete("activation:planted") is False
        assert await bound.clear() == 0
        assert len(await store.channel_episode_ids(_CHANNEL_A, limit=10)) == 1


async def test_a_works_own_episode_with_no_home_is_held_by_no_bound_store(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """§5:3 over §7:4: the activation's own episode with no home is no one's either.

    From ADR-0417's format step a row with no home is one with no score (§9:2)."""
    store = make_store(name="own-no-home.db", sight_mode=SightMode.WITHHOLD)
    own = "activation:own"
    await store.add(_on_channel(own))
    store._conn.execute(
        "UPDATE records SET data = json_remove(data, '$.score'), score = NULL WHERE id = ?",
        (own,),
    )
    bound = store.bound(SIGHTS["unidentified-senders-work"])
    assert SIGHTS["unidentified-senders-work"].activation == "own"
    assert await bound.channel_episode_ids(_CHANNEL_A, limit=10) == ()
    assert await bound.get(own) is None
    assert await bound.delete(own) is False


# --- the home in columns: written with the record, never apart (ADR-0383 §7:3) -------


def _columns_disagree(store: SqliteMemoryStore) -> dict[str, object]:
    """Every row whose score column derives other than its decoded record's home.

    From ADR-0417's format step the column is the record's score, its home derived
    (§9:2), so it is also held to be the score the record stores.
    """
    disagree: dict[str, object] = {}
    for record_id, data, score in store._conn.execute("SELECT id, data, score FROM records"):
        record = SqliteMemoryStore._decode(str(data))
        if score_home(score) != record.home or score != record.score.model_dump_json():
            disagree[str(record_id)] = score
    return disagree


def _shared(record: MemoryRecord) -> MemoryRecord:
    """``record`` of the shared things; an episode's trigger a stranger's with it.

    An episode's score holds every stamp of its parts' (ADR-0417 §4:13; the coordinator's
    ruling A3 on PR #4021), so an episode of the shared things is one whose trigger the
    owner does not speak in.
    """
    if isinstance(record, EpisodicMemory) and record.processing_record is not None:
        processing = record.processing_record
        trigger = processing.trigger.model_copy(update={"score": STRANGERS_STAMPS})
        record = record.model_copy(
            update={"processing_record": processing.model_copy(update={"trigger": trigger})}
        )
    return rescored(record, home=RecordHome.shared())


async def test_every_door_writes_the_records_home_into_its_columns(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """``add`` and each ``write_atomic`` mode write the record's home into the row's
    columns in the statement that writes the row, for the owner's domain and the
    shared things alike."""
    store = make_store()
    await store.add(_on_channel("activation:owners"))
    await store.add(_shared(_on_channel("activation:shared")))
    await store.write_atomic(
        [
            MemoryWrite(
                record=memory("m-inserted", "inserted"), mode=MemoryWriteMode.INSERT_IF_ABSENT
            ),
            MemoryWrite(
                record=_shared(memory("m-upserted", "upserted")), mode=MemoryWriteMode.UPSERT
            ),
        ]
    )
    held = await store.get("m-inserted")
    assert held is not None
    await store.write_atomic(
        [
            MemoryWrite(
                record=held.model_copy(update={"content": "rewritten"}),
                mode=MemoryWriteMode.IF_UNCHANGED,
                expected_revision=held.revision,
            )
        ]
    )

    assert _home_columns(store, "activation:owners") == ("person", OWNER_PERSON_ID)
    assert _home_columns(store, "activation:shared") == ("shared", None)
    assert _home_columns(store, "m-inserted") == ("person", OWNER_PERSON_ID)
    assert _home_columns(store, "m-upserted") == ("shared", None)
    assert _columns_disagree(store) == {}


async def test_no_sequence_of_writes_leaves_a_row_whose_columns_and_record_disagree(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """Item 4's direction: through the Protocol, the columns and the decoded record
    never disagree, so no bound store gives back a record its sight does not see.

    Every door, both homes, overwrites, a refused change of home (§4:6), a batch that
    rolls back, a delete and a purge: after each, every row's columns name its decoded
    record's home, and each sight's withholding store gives back exactly the records
    whose decoded score it sees by its stamps (ADR-0420 §6:7).
    """
    store = make_store(sight_mode=SightMode.WITHHOLD)
    await store.add(_on_channel("activation:own"))
    await store.add(_shared(_on_channel("activation:other")))
    await store.add(memory("m-owners", "the owner's"))
    await store.add(_shared(memory("m-shared", "the hub's")))
    assert _columns_disagree(store) == {}

    # An overwrite, through each door, keeps the home it had.
    owners = await store.get("m-owners")
    assert owners is not None
    await store.add(owners.model_copy(update={"content": "the owner's, again"}))
    await store.write_atomic(
        [
            MemoryWrite(
                record=_shared(memory("m-shared", "the hub's, again")),
                mode=MemoryWriteMode.UPSERT,
            )
        ]
    )
    assert _columns_disagree(store) == {}

    # A change of home is refused by every door, and leaves the row as it was. A move out
    # of the owner's domain takes the owner out of the say its score derives (ADR-0417
    # §9's derivations), and may be refused as that (ADR-0395 §3:5) before its home is.
    with pytest.raises(MemoryStoreError):
        await store.add(_shared(memory("m-owners", "moved")))
    # Into it, the stranger the shared record's score derives is kept in the say, so it
    # is the home that is refused.
    moved = memory("m-shared", "moved", say=Say.owner_with_a_stranger())
    with pytest.raises(CrossHomeWriteError):
        await store.write_atomic(
            [
                MemoryWrite(record=memory("m-new", "new"), mode=MemoryWriteMode.UPSERT),
                MemoryWrite(record=moved, mode=MemoryWriteMode.UPSERT),
            ]
        )
    assert await store.get("m-new") is None
    assert _home_columns(store, "m-owners") == ("person", OWNER_PERSON_ID)
    assert _home_columns(store, "m-shared") == ("shared", None)

    await store.add(
        memory("m-expired", "gone").model_copy(update={"expires_at": _WHEN - timedelta(days=1)})
    )
    assert await store.purge_expired() == 1
    assert await store.delete("activation:other") is True
    assert _columns_disagree(store) == {}

    everything = {record.id: record for record in await store.bound(SIGHTS["owners-work"]).export()}
    for name, sight in SIGHTS.items():
        given = await store.bound(sight).export()
        assert {record.id for record in given} == {
            record.id
            for record in everything.values()
            if sight.sees(record.score, made_by=made_by(record))
        }, name


async def test_a_row_altered_outside_the_store_is_never_read_wider_than_it_is(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """§5:3's rule for a row whose record and score column were made to disagree by hand.

    A row whose column the sight does not see is withheld, whatever its record says. A
    row whose column the sight sees but whose record carries a score it does not is
    refused as a row that does not decode is, never given back. A row whose record and
    column the sight both sees is given back, as it is: nothing wider. The unbound store
    reads the record as it is stored. By stamps (ADR-0420 §6:7): an unidentified sender's
    work sees anyone's alone, the owner's work the owner's too.
    """
    store = make_store(sight_mode=SightMode.WITHHOLD)
    owners = rescored(memory("m-record-moved", "the record moved"), placement=_OWNERS_PLACEMENT)
    await store.add(owners)
    await store.add(
        rescored(memory("m-columns-moved", "the columns moved"), placement=_OWNERS_PLACEMENT)
    )
    store._conn.execute(
        "UPDATE records SET data = json_set(data, '$.score', json(?)) WHERE id = ?",
        (_ANYONES_SCORE.model_dump_json(), "m-record-moved"),
    )
    store._conn.execute(
        "UPDATE records SET score = ? WHERE id = ?",
        (_ANYONES_SCORE.model_dump_json(), "m-columns-moved"),
    )
    unidentified = store.bound(SIGHTS["unidentified-senders-work"])
    owners_work = store.bound(SIGHTS["owners-work"])

    # A column the sight does not see: withheld, as a record never written.
    assert await unidentified.get("m-record-moved") is None
    # A column it sees over a record it does not: refused, never given back.
    with pytest.raises(MemoryStoreError):
        await unidentified.get("m-columns-moved")
    with pytest.raises(MemoryStoreError):
        await unidentified.export()
    # Both seen: given back as the record carries it.
    moved = await owners_work.get("m-record-moved")
    assert moved is not None
    assert moved.score == _ANYONES_SCORE
    # The unbound store reads each record as stored.
    unbound = await store.get("m-columns-moved")
    assert unbound is not None
    assert unbound.score == owners.score


@pytest.mark.parametrize("mode", list(SightMode))
async def test_the_owners_sight_holds_no_record_with_no_home_in_either_mode(
    make_store: Callable[..., SqliteMemoryStore], mode: SightMode
) -> None:
    """ADR-0385 §3:3, §3:5 with ADR-0383 §5:3: the owner's sight from none sees no such record.

    Bound to the owner's sight, in either mode, a record whose score column was cleared
    outside the store, so that no home derives (ADR-0417 §9:2), is given back by no read,
    a delete naming it answers ``False``, and no count event is written; the shared record
    beside it is held.
    """
    store = make_store(sight_mode=mode)
    await store.add(memory("m-no-home", "no home"))
    await store.add(_shared(memory("m-kept", "kept")))
    store._conn.execute("UPDATE records SET score = NULL WHERE id = ?", ("m-no-home",))
    bound = store.bound(Sight.of_owners_act(None))
    with structlog.testing.capture_logs() as events:
        assert await bound.get("m-no-home") is None
        assert [record.id for record in await bound.export()] == ["m-kept"]
        assert await bound.delete("m-no-home") is False
    assert not [event for event in events if event["event"] == "sight_counted"]


@pytest.mark.parametrize("encoding", ["UTF-16le", "UTF-16be"])
async def test_a_file_in_another_text_encoding_reads_and_fills_its_homes(
    tmp_path: Path, encoding: str
) -> None:
    """No home is read off a row's bytes in the database's own encoding: a file made
    by hand in UTF-16 is read, withheld and its homes derived as a UTF-8 one's are
    (#3732), from the score column (ADR-0417 §9:2)."""
    path = tmp_path / "memory.db"
    with sqlite3.connect(path) as conn:
        # The encoding is fixed when the file is first written, so one table is made
        # and dropped: the file is then empty, in that encoding, for the store to set up.
        conn.execute(f"PRAGMA encoding = '{encoding}'")
        conn.execute("CREATE TABLE made(x)")
        conn.execute("DROP TABLE made")
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=path,
        embedder=HashingEmbedder(dimensions=8),
        now=_fixed_now,
        sight_mode=SightMode.WITHHOLD,
    )
    try:
        assert store._conn.execute("PRAGMA encoding").fetchone()[0] == encoding
        await store.add(rescored(_on_channel("activation:owners"), placement=_OWNERS_PLACEMENT))
        await store.add(_shared(_on_channel("activation:shared")))

        assert _home_columns(store, "activation:owners") == ("person", OWNER_PERSON_ID)
        assert _home_columns(store, "activation:shared") == ("shared", None)
        # By stamps (ADR-0420 §6:7): an anyone bound sees the shared episode, whose
        # privacy is anyone, and not the owner's alone.
        unidentified = store.bound(SIGHTS["unidentified-senders-work"])
        held = await unidentified.channel_episode_ids(_CHANNEL_A, limit=10)
        assert [one.episode_id for one in held] == ["activation:shared"]
        assert await unidentified.get("activation:shared") is not None
        assert await unidentified.get("activation:owners") is None
    finally:
        store.close()


async def test_get_wraps_recursion_error_on_deeply_nested_stored_json(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    store = make_store()
    await store.add(_semantic("1", "fine"))
    store._conn.execute(
        "UPDATE records SET data = ? WHERE id = ?", ("[" * 100_000 + "]" * 100_000, "1")
    )
    store._conn.commit()

    with pytest.raises(MemoryStoreError, match="could not be decoded"):
        await store.get("1")
