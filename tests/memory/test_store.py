"""Tests for the in-memory MemoryStore."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from memory_store_contract import _BEYOND_MARGIN, MemoryStoreContract
from pydantic import ValidationError

from ai_assistant.core.errors import MemoryStoreError, MemoryStoreStaleError
from ai_assistant.core.protocols import MemoryStore
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    EpisodicMemory,
    MemoryKind,
    MemoryRecord,
    MemorySource,
    MemoryWrite,
    MemoryWriteMode,
    Placement,
    Provenance,
    RecordHome,
    SightMode,
)
from ai_assistant.memory import InMemoryMemoryStore
from ai_assistant.memory._walk import mint_position
from ai_assistant.testing.memories import memory, remembered_support
from ai_assistant.testing.scores import OWNERS_SAY, message_score

if TYPE_CHECKING:
    from collections.abc import Callable

_WHEN = datetime(2026, 1, 1, tzinfo=UTC)
_NOW = datetime(2026, 6, 1, tzinfo=UTC)


def _fixed_now() -> datetime:
    return _NOW


def _provenance() -> Provenance:
    return Provenance(source=MemorySource.OBSERVED, confidence=0.6, last_updated=_WHEN)


def _semantic(record_id: str, content: str, *, expires_at: datetime | None = None) -> MemoryRecord:
    return memory(
        record_id,
        content,
        remembered_support(when=_WHEN, added_at=_WHEN),
        expires_at=expires_at,
    )


def _episode(record_id: str, content: str) -> MemoryRecord:
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content=content,
        provenance=_provenance(),
        occurred_at=_WHEN,
    )


def test_store_conforms_to_protocol() -> None:
    assert isinstance(InMemoryMemoryStore(), MemoryStore)


async def test_add_returns_id_and_persists() -> None:
    store = InMemoryMemoryStore()

    returned = await store.add(_semantic("1", "the user likes espresso"))

    assert returned == "1"
    results = (await store.search("espresso")).records
    assert [r.id for r in results] == ["1"]


async def test_get_returns_record_or_none() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("1", "some fact"))

    got = await store.get("1")
    assert got is not None
    assert got.id == "1"
    assert await store.get("missing") is None


async def test_add_overwrites_same_id() -> None:
    store = InMemoryMemoryStore()

    await store.add(_semantic("1", "old content about tea"))
    await store.add(_semantic("1", "new content about coffee"))

    assert (await store.search("tea")).records == ()
    assert [r.id for r in (await store.search("coffee")).records] == ["1"]


async def test_search_orders_by_relevance_and_scores() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("both", "coffee and tea preferences"))
    await store.add(_semantic("one", "coffee only"))
    await store.add(_semantic("none", "unrelated note"))

    results = (await store.search("coffee tea")).records

    assert [r.id for r in results] == ["both", "one"]
    assert results[0].relevance == 1.0  # both query terms matched
    assert results[1].relevance == 0.5  # one of two terms matched


async def test_search_filters_by_kind() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("s", "shared coffee keyword"))
    await store.add(_episode("e", "shared coffee keyword"))

    results = (await store.search("coffee", kinds=[MemoryKind.EPISODIC])).records

    assert [r.id for r in results] == ["e"]
    assert results[0].kind == "episodic"


async def test_search_respects_limit() -> None:
    store = InMemoryMemoryStore()
    for i in range(5):
        await store.add(_semantic(str(i), "shared keyword here"))

    results = (await store.search("keyword", limit=3)).records

    assert len(results) == 3


async def test_non_positive_limit_matches_nothing() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("1", "shared keyword here"))

    assert (await store.search("keyword", limit=0)).records == ()
    assert (await store.search("keyword", limit=-2)).records == ()


async def test_empty_query_matches_nothing() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("1", "some content"))

    assert (await store.search("   ")).records == ()


async def test_no_match_returns_empty() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("1", "content about cats"))

    assert (await store.search("spacecraft")).records == ()


async def test_delete_removes_record_and_reports_existence() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("1", "a fact"))

    assert await store.delete("1") is True
    assert await store.get("1") is None
    assert await store.delete("1") is False  # already gone


async def test_clear_removes_all_and_returns_count() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("1", "one"))
    await store.add(_semantic("2", "two"))

    assert await store.clear() == 2
    assert await store.get("1") is None
    assert await store.clear() == 0  # empty now


async def test_export_returns_live_records_only() -> None:
    store = InMemoryMemoryStore(now=_fixed_now)
    await store.add(_semantic("live", "still valid"))
    await store.add(_semantic("dead", "gone", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))

    exported = await store.export()

    assert [r.id for r in exported] == ["live"]


async def test_expired_records_are_hidden_from_get_and_search() -> None:
    store = InMemoryMemoryStore(now=_fixed_now)
    await store.add(_semantic("1", "shared keyword", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))

    assert await store.get("1") is None
    assert (await store.search("keyword")).records == ()


async def test_expiry_boundary_is_exclusive_at_now() -> None:
    store = InMemoryMemoryStore(now=_fixed_now)
    # expires_at exactly == now counts as expired (<= now); one second later is live.
    await store.add(_semantic("at_now", "keyword one", expires_at=_NOW))
    await store.add(
        _semantic("future", "keyword two", expires_at=datetime(2026, 6, 1, 0, 0, 1, tzinfo=UTC))
    )

    assert await store.get("at_now") is None
    assert await store.get("future") is not None


async def test_a_naive_injected_clock_is_the_subsystems_error() -> None:
    """Inverted by ADR-0026: the reading used to be attributed UTC here."""
    store = InMemoryMemoryStore(now=lambda: datetime(2026, 6, 1))  # noqa: DTZ001  naive clock
    await store.add(_semantic("1", "keyword", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))

    with pytest.raises(MemoryStoreError, match="InMemoryMemoryStore"):
        await store.get("1")


async def test_exported_records_cannot_be_mutated_into_stored_state() -> None:
    store = InMemoryMemoryStore()
    await store.add(_semantic("1", "original"))

    exported = await store.export()
    # ADR-0068: an exported record is frozen, so it cannot reach into stored state.
    with pytest.raises(ValidationError):
        exported[0].content = "mutated"

    got = await store.get("1")
    assert got is not None
    assert got.content == "original"


def test_a_naive_expiry_never_reaches_the_store() -> None:
    """The crash this used to guard against is now impossible to construct.

    A naive ``expires_at`` was previously accepted and coerced, so the store had
    to tolerate one. ADR-0023 §3 refuses it at the model instead, which is the
    stronger guarantee: the aware-vs-naive comparison inside ``_is_expired``
    cannot be reached with a naive deadline at all.
    """
    with pytest.raises(ValidationError, match="expires_at must be timezone-aware"):
        _semantic("1", "keyword", expires_at=datetime(2026, 1, 2))  # noqa: DTZ001 — the subject


async def test_purge_expired_removes_only_expired_and_returns_count() -> None:
    store = InMemoryMemoryStore(now=_fixed_now)
    await store.add(_semantic("live", "keeps"))
    await store.add(_semantic("dead", "goes", expires_at=datetime(2026, 1, 2, tzinfo=UTC)))

    removed = await store.purge_expired()

    assert removed == 1
    assert await store.get("live") is not None
    assert await store.purge_expired() == 0  # nothing left to purge


async def test_an_absent_rows_refusal_says_no_record_is_stored_under_that_id() -> None:
    """ADR-0219 §3's third fact, on ``InMemoryMemoryStore``'s own wording.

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
    store = InMemoryMemoryStore(now=_fixed_now)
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


class TestInMemoryMemoryStoreContract(MemoryStoreContract):
    """Runs InMemoryMemoryStore through the shared MemoryStore conformance suite."""

    #: Every method mutates a dict and returns without awaiting anything, so no
    #: ``CancelledError`` can arrive while the store holds something — there is no
    #: connection, lock or worker for ADR-0060's clause to bite on. Declared here
    #: rather than left to a silent skip: if this store ever grows a resource, the
    #: line has to be deleted deliberately.
    acquires_no_shared_resource = True

    #: ``add`` and ``write_atomic`` contain no ``await`` at all, so there is no
    #: window between reading the caller's record and committing it for a
    #: mid-flight mutation to land in: ``core.protocols``' input clause (ADR-0065)
    #: is discharged by "do not suspend", and its two cases reduce to the post-call
    #: assertion. Declared separately from the line above on purpose — the two
    #: clauses are different axes, and this store happens to be vacuous under both.
    writes_without_suspending = True

    #: ``search`` and ``list_beliefs`` contain no ``await`` either — both filter a
    #: dict in place — so there is no window between reading the caller's ``kinds``
    #: or ``bands`` and answering from it (#436). Both materialise on their first
    #: executed line anyway, so the discharge does not rest on the absence of a
    #: suspension point a later revision could add.
    reads_without_suspending = True

    async def record_unusable_walk_position(self, store: MemoryStore, walk: str) -> None:
        """Park text this build cannot read where this store keeps its positions.

        Reaches past the Protocol on purpose: every position the contract hands out
        is by construction usable, so ADR-0114 §4's discard-and-restart is reachable
        only by planting one the way an older or newer build would have left it.
        """
        assert isinstance(store, InMemoryMemoryStore)
        store._walks[walk] = "written-by-a-build-that-is-not-this-one"

    async def record_walk_position_beyond_the_store(self, store: MemoryStore, walk: str) -> None:
        """Park a number above this store's own issued-key counter."""
        assert isinstance(store, InMemoryMemoryStore)
        store._walks[walk] = mint_position(walk, store._issued.keys + _BEYOND_MARGIN).token

    @pytest.fixture
    def store(self) -> MemoryStore:
        return InMemoryMemoryStore(now=_fixed_now)

    @pytest.fixture
    def store_factory(self) -> Callable[[Callable[[], datetime]], MemoryStore]:
        return lambda now: InMemoryMemoryStore(now=now)

    @pytest.fixture
    def sight_store_factory(self) -> Callable[[SightMode], MemoryStore]:
        return lambda mode: InMemoryMemoryStore(now=_fixed_now, sight_mode=mode)
