"""ADR-0119 §8's two `memory` emitters: what each trace carries, and what it omits.

The omissions are as load-bearing as the contents here, which is why so many cases
assert a key is *absent*. §3's observation rule says "an absent key means *not
observed* and never zero", and §8 spells out why that matters at exactly this
seam: satisfying a "carries" clause with zeros "would make a read that never ran
indistinguishable from one that excluded everything — which is #824's trigger
condition, fabricated".

**Nothing here asks a fake or a conformance suite to emit.** Emission is a
property of the *wired deployment* — §7's required-constructor mechanism — and not
of the ``MemoryStore``/``MemoryWriter`` contracts, which §4 forbids widening for
an observability concern. So the shared suites and the canonical fakes are
untouched, and what is pinned is the two concretes the composition root wires.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
import structlog
from pydantic import TypeAdapter

from ai_assistant.core.clock import ClockReadingError
from ai_assistant.core.correlation import correlated_operation
from ai_assistant.core.errors import (
    MemoryStoreError,
    TraceStoreError,
    UnresolvedEvidenceError,
)
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    BeliefBand,
    ConflictRelation,
    EpisodicMemory,
    Memory,
    MemoryDecisionKind,
    MemoryKind,
    MemoryOperationKind,
    MemoryRetirement,
    MemorySource,
    MemoryUpdateProposal,
    Placement,
    Provenance,
    RecordHome,
    TraceKind,
    TraceLabel,
    TraceOutcome,
    TraceRecordSet,
    TraceRef,
    Validity,
)
from ai_assistant.memory import DefaultMemoryPolicy, InMemoryMemoryStore, MemoryIngestor, traces
from ai_assistant.memory.ingest import _WRITE_DISPOSITIONS
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.testing import FakeMemoryPolicy, FakeTraceSink
from ai_assistant.testing.memories import (
    derived_from,
    memory,
    memory_in_band,
    remembered_support,
    said_support,
)
from ai_assistant.testing.scores import OWNERS_SAY, message_score

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from pathlib import Path

    from ai_assistant.core.protocols import Embedder, MemoryPolicy, MemoryStore, TraceSink
    from ai_assistant.core.types import Embedding, EvaluationTrace, MemoryRecord

_NOW = datetime(2026, 6, 1, tzinfo=UTC)
_WHEN = datetime(2026, 1, 1, tzinfo=UTC)

#: The type a seam label and a metric key both are, so the constants can be
#: checked against ``core``'s own validator rather than against this module's copy.
_LABEL: TypeAdapter[str] = TypeAdapter(TraceLabel)


def _fixed_now() -> datetime:
    return _NOW


def _only(sink: FakeTraceSink, kind: TraceKind) -> EvaluationTrace:
    """The one trace of ``kind`` the sink holds — §5's one-crossing rule, as a test."""
    of_kind = [trace for trace in sink.recorded if trace.kind is kind]
    assert len(of_kind) == 1, f"expected exactly one {kind} trace, got {len(of_kind)}"
    return of_kind[0]


@pytest.fixture
def sink() -> FakeTraceSink:
    """The sink an emitter's test is handed: append only, read back by the test."""
    return FakeTraceSink()


# --- the relevance read -------------------------------------------------------


class _BrokenEmbedder:
    """An embedder that will not answer, so the read faults before it counts anything."""

    @property
    def model_id(self) -> str:
        """The model this would have used, had it worked."""
        return "broken"

    @property
    def dimensions(self) -> int:
        """The width the store records in its meta row."""
        return 64

    async def embed(self, texts: Sequence[str]) -> list[Embedding]:
        """Raise instead of embedding.

        Args:
            texts: Ignored.

        Raises:
            RuntimeError: Always.
        """
        msg = "provider outage"
        raise RuntimeError(msg)


class _RaisingSink:
    """The sink §7 says cannot exist, which is why §5 says what to do about it."""

    async def emit(self, trace: EvaluationTrace) -> None:
        """Raise instead of appending.

        Args:
            trace: The trace that is lost.

        Raises:
            TraceStoreError: Always.
        """
        msg = "the store is unavailable"
        raise TraceStoreError(msg)


@pytest.fixture
def make_store(tmp_path: Path, sink: FakeTraceSink) -> Iterator[Callable[..., SqliteMemoryStore]]:
    """Build stores over one sink, closed on teardown so temp files release cleanly."""
    created: list[SqliteMemoryStore] = []

    def _make(
        *, embedder: Embedder | None = None, sink_override: TraceSink | None = None
    ) -> SqliteMemoryStore:
        store = SqliteMemoryStore(
            path=tmp_path / "memory.db",
            embedder=embedder if embedder is not None else HashingEmbedder(dimensions=64),
            traces_sink=sink_override if sink_override is not None else sink,
            now=_fixed_now,
        )
        created.append(store)
        return store

    yield _make
    for store in created:
        store.close()


def _semantic(
    record_id: str,
    content: str,
    *,
    expires_at: datetime | None = None,
    validity: Validity | None = None,
    band: BeliefBand = BeliefBand.DERIVED,
) -> MemoryRecord:
    """A searchable memory carrying whichever read-time axis a case is about."""
    return memory_in_band(
        record_id,
        content,
        band,
        expires_at=expires_at,
        validity=validity if validity is not None else Validity(),
    )


def _episode(record_id: str, content: str) -> EpisodicMemory:
    """An episode: since ADR-0328 the one other kind the store holds (§2:1)."""
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content=content,
        occurred_at=_WHEN,
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.6, last_updated=_WHEN),
    )


async def test_a_completed_read_carries_every_count_section_8_names(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """ADR-0119 §8's retrieval clause, over a read that reached all of it.

    One record of each shape an eligibility predicate rejects. **Every one of the
    four counts is zero, and every one of the four keys is present** — which is
    ADR-0128 §3's first clause exactly: since §1 the predicates bind before the
    ranking cut, so none of these rows is ever a candidate and there is nothing for
    the read to drop. The candidate count says the same thing from the other side:
    three records were stored and one was a candidate.

    **The keys stay because #829's window depends on them.** ADR-0120 §7's
    population is defined as the traces carrying these keys, so dropping the three
    that went to zero would split every trace before this change from every trace
    after it — and the before/after would be unreadable at the moment it matters.
    Held at zero, the same population spans the intervention and the counters going
    to zero on a date *is* the observation.
    """
    store = make_store()
    await store.add(_semantic("live", "the weekly planning meeting"))
    await store.add(
        _semantic("expired", "the weekly planning meeting", expires_at=_NOW - timedelta(days=1))
    )
    await store.add(
        _semantic(
            "closed",
            "the weekly planning meeting",
            validity=Validity(valid_until=_NOW - timedelta(days=1)),
        )
    )

    found = (await store.search("weekly planning meeting", limit=5)).records

    assert [record.id for record in found] == ["live"]
    trace = _only(sink, TraceKind.RETRIEVAL)
    assert trace.seam == traces.SEAM_SEARCH
    assert trace.outcome is TraceOutcome.OK
    assert trace.fault_class is None
    assert trace.metrics[traces.LIMIT] == 5
    assert trace.metrics[traces.CANDIDATES] == 1, "an ineligible row was never a candidate"
    assert trace.metrics[traces.RETURNED] == 1
    assert trace.metrics[traces.EXCLUDED_RETENTION] == 0
    assert trace.metrics[traces.EXCLUDED_WINDOW] == 0
    assert trace.metrics[traces.EXCLUDED_KIND] == 0
    assert trace.metrics[traces.EXCLUDED_BAND] == 0
    assert trace.records[TraceRecordSet.RETURNED].ids == ("live",)
    assert trace.records[TraceRecordSet.RETURNED].total == 1


@pytest.mark.parametrize(
    ("limit", "kinds"),
    [
        pytest.param(5, None, id="short-result"),
        pytest.param(1, None, id="full-page"),
        pytest.param(5, [MemoryKind.MEMORY], id="kind-filtered"),
    ],
)
async def test_the_counts_still_satisfy_the_offline_partition_rule(
    make_store: Callable[..., SqliteMemoryStore],
    sink: FakeTraceSink,
    limit: int,
    kinds: list[MemoryKind] | None,
) -> None:
    """ADR-0120 §2's joint condition, which #829's window is read through.

    §2 rules the eight counts jointly rather than individually, and the offline
    reader drops any trace that fails it out of §7's population. Its partition
    equality — ``returned + the four exclusions == candidates`` — is asserted only
    where ``returned < limit``, because a read that filled its page describes the
    prefix it examined rather than a partition.

    ADR-0128 §1 changes both sides of that equality at once: the exclusions go to
    zero and ``candidates`` stops counting rows the read was about to drop. This
    pins that they still agree, because if they did not, every trace after this
    change would leave §7's population as *counter-inconsistent* — the before/after
    #829 exists to read would compare a full population against an empty one, and
    the reason would be invisible in the report. The rule is restated here rather
    than imported: ``evaluation`` is a subsystem no other may reach into, and one
    line of arithmetic is cheaper to duplicate than a seam is to open.
    """
    store = make_store()
    await store.add(_semantic("live", "the weekly planning meeting"))
    await store.add(
        _semantic(
            "closed",
            "the weekly planning meeting",
            validity=Validity(valid_until=_NOW - timedelta(days=1)),
        )
    )
    await store.add(_episode("pref", "the weekly planning meeting"))

    await store.search("weekly planning meeting", limit=limit, kinds=kinds)

    metrics = _only(sink, TraceKind.RETRIEVAL).metrics
    assert metrics[traces.LIMIT] > 0
    assert metrics[traces.FETCH_K] > 0
    assert metrics[traces.RETURNED] <= metrics[traces.CANDIDATES] <= metrics[traces.FETCH_K]
    if metrics[traces.RETURNED] < metrics[traces.LIMIT]:
        exclusions = sum(
            metrics[key]
            for key in (
                traces.EXCLUDED_KIND,
                traces.EXCLUDED_RETENTION,
                traces.EXCLUDED_WINDOW,
                traces.EXCLUDED_BAND,
            )
        )
        assert metrics[traces.RETURNED] + exclusions == metrics[traces.CANDIDATES]


async def test_the_kind_predicate_also_keeps_its_key_at_a_structural_zero(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """The third of §8's countable predicates, isolated so it cannot borrow a total.

    It used to be the one count this fixture could make non-zero. ADR-0128 §1 binds
    ``kinds`` before the cut like the rest, so the episode below is not a
    candidate the read rejected — it is a row the read never fetched.
    """
    store = make_store()
    await store.add(_semantic("fact", "the weekly planning meeting"))
    await store.add(_episode("pref", "the weekly planning meeting"))

    await store.search("weekly planning meeting", limit=5, kinds=[MemoryKind.MEMORY])

    trace = _only(sink, TraceKind.RETRIEVAL)
    assert trace.metrics[traces.CANDIDATES] == 1, "the out-of-kind row was never a candidate"
    assert trace.metrics[traces.EXCLUDED_KIND] == 0
    assert trace.metrics[traces.EXCLUDED_RETENTION] == 0
    assert trace.metrics[traces.EXCLUDED_WINDOW] == 0
    assert trace.metrics[traces.EXCLUDED_BAND] == 0


async def test_a_band_scoped_read_reports_a_structurally_zero_band_exclusion(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """§8's fourth predicate, and the reason its count is zero rather than large.

    ADR-0113 §2 bound the band *before* the ranking cut three ADRs before ADR-0128
    §1 joined the other three to it, so the out-of-band record below never becomes a
    candidate — which the candidate count says outright — and the read has none to
    drop. The zero is therefore a true statement about the set the same trace
    reports, and not a count of what the band kept out of the store's answer; that
    population is filtered inside the KNN and could only be counted by a second
    vector search.

    ``bands`` beside it is what carries the information the zero cannot: whether a
    band predicate was bound at all.
    """
    store = make_store()
    await store.add(_semantic("inferred", "the weekly planning meeting"))
    await store.add(_semantic("asserted", "the weekly planning meeting", band=BeliefBand.ASSERTED))

    found = (
        await store.search("weekly planning meeting", limit=5, bands=[BeliefBand.ASSERTED])
    ).records

    assert [record.id for record in found] == ["asserted"]
    trace = _only(sink, TraceKind.RETRIEVAL)
    assert trace.metrics[traces.BANDS] == 1
    assert trace.metrics[traces.CANDIDATES] == 1, "an out-of-band row was never a candidate"
    assert trace.metrics[traces.EXCLUDED_BAND] == 0


async def test_the_trace_reports_the_band_selection_the_search_actually_used(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """ADR-0065 §3's input clause, extended to the *record* of the read.

    The shared suite already pins that ``search`` answers from the ``bands`` it was
    handed rather than a later version (``memory_store_contract.py``'s
    ``test_search_observes_its_bands_filter_before_its_first_await``). Nothing
    pinned the same of the trace, and the trace is the easier one to get wrong:
    computing its band figure is a second read of the caller's sequence, and moving
    that read past the embedder's ``await`` would make the record describe a
    selection the search never applied — the observation the instrument exists to
    make, made of something that never happened.

    The mutation is delivered from *inside* the read rather than from another task,
    so the case is deterministic and needs no scheduling: the embedder is the first
    ``await``, and it empties the caller's list on its way through. It therefore
    pins the position of the derivation rather than any race — no ``await``
    separates the two reads today, so on one event loop they cannot diverge, and
    this is the guard against an edit that changes that.
    """
    bands = [BeliefBand.ASSERTED]

    class _MutatingEmbedder:
        """Embeds, and clears the caller's band list while it is at it."""

        def __init__(self, inner: HashingEmbedder) -> None:
            self._inner = inner
            self.armed = False

        @property
        def model_id(self) -> str:
            """The wrapped embedder's model."""
            return self._inner.model_id

        @property
        def dimensions(self) -> int:
            """The wrapped embedder's width."""
            return self._inner.dimensions

        async def embed(self, texts: Sequence[str]) -> list[Embedding]:
            """Empty the caller's list once armed, then embed normally.

            Args:
                texts: What to embed.

            Returns:
                The wrapped embedder's vectors.
            """
            if self.armed:
                bands.clear()
            return await self._inner.embed(texts)

    embedder = _MutatingEmbedder(HashingEmbedder(dimensions=64))
    store = make_store(embedder=embedder)
    await store.add(_semantic("inferred", "the weekly planning meeting"))
    await store.add(_semantic("asserted", "the weekly planning meeting", band=BeliefBand.ASSERTED))
    # Armed after the seeding writes, so the mutation lands inside the read this
    # case is about rather than being spent on a precondition.
    embedder.armed = True

    found = (await store.search("weekly planning meeting", limit=5, bands=bands)).records

    assert [record.id for record in found] == ["asserted"], "the pre-mutation selection"
    assert _only(sink, TraceKind.RETRIEVAL).metrics[traces.BANDS] == 1, (
        "the trace must report the selection the read used, not a later one"
    )


async def test_an_unscoped_read_reports_no_band_restriction(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """``bands=None`` restricted nothing, so there is no restriction to report.

    The exclusion count still appears, because the read still reached a candidate
    set — which is what decides whether the four counts are written at all, and is
    now the only thing that does (ADR-0128 §3).
    """
    store = make_store()
    await store.add(_semantic("live", "the weekly planning meeting"))

    await store.search("weekly planning meeting", limit=5)

    trace = _only(sink, TraceKind.RETRIEVAL)
    assert traces.BANDS not in trace.metrics
    assert trace.metrics[traces.EXCLUDED_BAND] == 0


async def test_a_short_circuited_read_still_traces_and_counts_no_candidates(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """A read that answered without fetching: returned is observed, the rest is not.

    "Zero records came back" is a real observation and the key carries it; the
    candidate and exclusion counts are absent because nothing was fetched to
    count. The empty ``RecordIdSet`` under ``RETURNED`` is §3's other half — "a key
    present with an empty ``RecordIdSet`` means it was observed and it was empty".
    """
    store = make_store()
    await store.add(_semantic("live", "the weekly planning meeting"))

    assert (await store.search("   ", limit=5)).records == ()

    trace = _only(sink, TraceKind.RETRIEVAL)
    assert trace.outcome is TraceOutcome.OK
    assert trace.metrics[traces.LIMIT] == 5
    assert trace.metrics[traces.RETURNED] == 0
    assert traces.CANDIDATES not in trace.metrics
    # All four exclusion counts stand or fall together with the candidate set they
    # decompose, which is what keeps their structural zeros from meaning "no
    # candidate set existed" (ADR-0119 §3, ADR-0128 §3).
    for key in (
        traces.EXCLUDED_KIND,
        traces.EXCLUDED_RETENTION,
        traces.EXCLUDED_WINDOW,
        traces.EXCLUDED_BAND,
    ):
        assert key not in trace.metrics
    assert trace.records[TraceRecordSet.RETURNED].ids == ()
    assert trace.records[TraceRecordSet.RETURNED].total == 0


async def test_a_faulting_read_traces_its_limit_and_nothing_it_never_reached(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """§8's fault-path paragraph, in full.

    "A ``search`` whose query embedding raises never computes a candidate set…
    Under §3's observation rule the metric keys are simply **absent**, and so are
    the ``TraceRecordSet`` keys nothing was observed under." What survives is the
    envelope the read did reach: its limit, its elapsed time, its ``FAULT``
    outcome and its fault class.
    """
    store = make_store(embedder=_BrokenEmbedder())

    with pytest.raises(MemoryStoreError):
        await store.search("weekly planning meeting", limit=7)

    trace = _only(sink, TraceKind.RETRIEVAL)
    assert trace.outcome is TraceOutcome.FAULT
    assert trace.fault_class == "MemoryStoreError"
    assert trace.metrics == {traces.LIMIT: 7}
    assert trace.records == {}
    assert trace.elapsed is not None, "the read ran, so its duration was observed"


async def test_a_read_serving_an_operation_carries_that_operations_correlation(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """ADR-0119 §4, read off the ambient carrier and never off a signature.

    The identifier is not on ``MemoryStore.search`` and may not be (§4's third
    clause), so the join is bought by reading the carrier ``core/correlation.py``
    holds — the one the engine boundary opens.
    """
    store = make_store()
    await store.add(_semantic("live", "the weekly planning meeting"))

    with correlated_operation() as correlation:
        await store.search("weekly planning meeting")

    assert _only(sink, TraceKind.RETRIEVAL).refs[TraceRef.CORRELATION] == correlation


async def test_a_read_outside_an_operation_omits_the_reference_rather_than_inventing_one(
    make_store: Callable[..., SqliteMemoryStore], sink: FakeTraceSink
) -> None:
    """``None`` is the honest answer outside an operation, and absence records it."""
    store = make_store()
    await store.add(_semantic("live", "the weekly planning meeting"))

    await store.search("weekly planning meeting")

    assert TraceRef.CORRELATION not in _only(sink, TraceKind.RETRIEVAL).refs


async def test_a_sink_that_raises_costs_the_trace_and_never_the_read(
    make_store: Callable[..., SqliteMemoryStore],
) -> None:
    """ADR-0119 §5: subordination, and the log record that keeps the loss loud.

    A trace one tier further from the user's answer than an episode cannot fail a
    read when ADR-0074 already ruled that losing an *episode* does not fail a turn.
    Silence is refused separately, because "a measure over a stream with dropped
    rows reports a smaller numerator and does not know it".

    A *raising* sink rather than :meth:`FakeTraceSink.fail_append`, deliberately:
    the fake swallows and logs on its own account (§7 says a conforming sink
    cannot raise), so scripting it would exercise the fake's guard and never the
    emitter's. §5 says what to do if one raises anyway, and this is that path.
    """
    store = make_store(sink_override=_RaisingSink())
    await store.add(_semantic("live", "the weekly planning meeting"))

    with structlog.testing.capture_logs() as captured:
        found = (await store.search("weekly planning meeting")).records

    assert [record.id for record in found] == ["live"]
    assert [record["event"] for record in captured] == [traces.TRACE_NOT_RECORDED]
    (record,) = captured
    assert record["kind"] == "retrieval"
    assert record["seam"] == traces.SEAM_SEARCH
    assert record["error_class"] == "TraceStoreError"


async def test_a_clock_that_will_not_read_costs_the_trace_and_never_the_read(
    tmp_path: Path, sink: FakeTraceSink
) -> None:
    """A mis-wired clock is an instrument fault, and §5 subordinates every one.

    The store's *expiry* comparison depends on its clock and translates a bad
    reading into a ``MemoryStoreError`` (ADR-0026 §4); the trace's instant does
    not, so its absence costs a record and nothing else. The two are separate
    seams for a stronger reason than this case — see ``traces_now`` — and that
    separation is what lets this one break the emitter's clock alone.
    """

    def broken() -> datetime:
        msg = "the reading is naive"
        raise ClockReadingError(msg)

    store = SqliteMemoryStore(
        path=tmp_path / "memory.db",
        embedder=HashingEmbedder(dimensions=64),
        traces_sink=sink,
        traces_now=broken,
        now=_fixed_now,
    )
    try:
        with structlog.testing.capture_logs() as captured:
            assert (await store.search("   ")).records == ()
    finally:
        store.close()

    assert sink.recorded == ()
    assert [record["event"] for record in captured] == [traces.TRACE_NOT_RECORDED]


# --- the write path -----------------------------------------------------------


def _proposal(record: Memory) -> MemoryUpdateProposal:
    return MemoryUpdateProposal(proposed=record, rationale="a producer proposed it")


#: The episode every memory on the write path rests on (ADR-0328 §4:7).
_EPISODE = "episode-1"


async def _store() -> InMemoryMemoryStore:
    """A store holding the episode every memory below rests on."""
    store = InMemoryMemoryStore(now=_fixed_now)
    await store.add(_episode(_EPISODE, "the exchange the memories rest on"))
    return store


def _preference(record_id: str, content: str) -> Memory:
    """An inference, resting on a derived stand-in of its own."""
    return memory(record_id, content, *derived_from(_EPISODE, key=record_id))


def _asserted(record_id: str, content: str) -> Memory:
    """A user's own belief, which ``DefaultMemoryPolicy`` accepts on its own say-so."""
    return memory(record_id, content, said_support(_EPISODE))


def _writer(
    store: MemoryStore, sink: TraceSink, *, policy: MemoryPolicy | None = None
) -> MemoryIngestor:
    return MemoryIngestor(
        store=store,
        policy=policy if policy is not None else DefaultMemoryPolicy(),
        traces_sink=sink,
        now=_fixed_now,
    )


async def test_an_accepted_write_counts_every_kind_and_files_the_id_as_written(
    sink: FakeTraceSink,
) -> None:
    """ADR-0119 §8's write clause on the simplest ruling there is.

    Every ``MemoryDecisionKind`` gets a key, five of them zero. That is §3's
    observation rule read straight: a completed ingest **observed** every kind,
    and an absent key would claim it observed none of them.
    """
    store = await _store()
    writer = _writer(store, sink)

    result = await writer.ingest(_proposal(_asserted("new", "the office is on the third floor")))

    assert result.decision.kind is MemoryDecisionKind.ACCEPT
    trace = _only(sink, TraceKind.MEMORY_WRITE)
    assert trace.seam == traces.SEAM_INGEST
    assert trace.outcome is TraceOutcome.OK
    assert trace.metrics[traces.PROPOSALS] == 1
    assert trace.metrics["decisions_accept"] == 1
    assert trace.metrics["decisions_reject"] == 0
    assert trace.records[TraceRecordSet.WRITTEN].ids == ("new",)
    assert trace.records[TraceRecordSet.REINFORCED].ids == ()
    assert trace.records[TraceRecordSet.SUPERSEDED].ids == ()
    assert TraceRecordSet.RETIRED not in trace.records, "no reconciliation ran, so none was seen"


async def test_a_reinforcement_is_filed_apart_from_a_write(sink: FakeTraceSink) -> None:
    """The distinction §8 buys the per-disposition keys for.

    "So a correction measure can tell a retired id from a reinforced one without
    re-deriving it" — which a flat sequence of ids could not express at all.
    """
    store = await _store()
    await store.add(_preference("standing", "the office is on the third floor"))
    writer = _writer(store, sink, policy=FakeMemoryPolicy(MemoryDecisionKind.REINFORCE))

    await writer.ingest(_proposal(_preference("fresh", "the office is on the third floor")))

    trace = _only(sink, TraceKind.MEMORY_WRITE)
    assert trace.metrics["decisions_reinforce"] == 1
    assert trace.records[TraceRecordSet.REINFORCED].ids == ("standing",)
    assert trace.records[TraceRecordSet.WRITTEN].ids == ()


async def test_a_supersede_files_the_correction_written_and_the_target_superseded(
    sink: FakeTraceSink,
) -> None:
    """The ids a correction rate is made of, on the two sides of the correction.

    A ``SUPERSEDE``'s live id is a **written** record — ADR-0045 §4 installs the
    correction fresh at a minted id — and what it displaced is the retirement set,
    which is not just the ruling's ``target_id`` (ADR-0050 §1, ADR-0336 §5).
    Reporting only the named one would under-count exactly the event this trace
    exists to record. The ruling is injected: ``DefaultMemoryPolicy`` supersedes only
    a member the writer labels a contradiction (ADR-0336 §3(b)), and this case is
    about what the trace files, not about how the label was reached.
    """
    store = await _store()
    await store.add(_preference("stale", "the office is on the third floor"))
    writer = _writer(store, sink, policy=FakeMemoryPolicy(MemoryDecisionKind.SUPERSEDE))

    result = await writer.ingest(
        _proposal(_asserted("correction", "the office is on the fifth floor"))
    )

    assert result.decision.kind is MemoryDecisionKind.SUPERSEDE
    trace = _only(sink, TraceKind.MEMORY_WRITE)
    assert trace.metrics["decisions_supersede"] == 1
    assert trace.records[TraceRecordSet.SUPERSEDED].ids == ("stale",)
    assert trace.records[TraceRecordSet.WRITTEN].ids == (result.record_id,)


async def test_a_retiring_proposal_files_the_memory_it_retired_as_superseded(
    sink: FakeTraceSink,
) -> None:
    """ADR-0329 §12:4: the retired memory is filed beside the one written.

    A correction measure tells a retired id from a reinforced one by this set (ADR-0119
    §8), and a retirement a proposal carries closes a memory's window as a supersession
    does, so it is filed there.
    """
    store = await _store()
    await store.add(_preference("stale", "the office is on the third floor"))
    stale = await store.get("stale")
    assert isinstance(stale, Memory)
    correction = _asserted("correction", "the office is on the fifth floor")
    writer = _writer(store, sink, policy=FakeMemoryPolicy(MemoryDecisionKind.ACCEPT))

    result = await writer.ingest(
        _proposal(correction).model_copy(
            update={
                "retiring": MemoryRetirement(
                    memory=stale,
                    kind=MemoryOperationKind.END,
                    cites=correction.supports[0].points_at,
                )
            }
        )
    )

    trace = _only(sink, TraceKind.MEMORY_WRITE)
    assert trace.records[TraceRecordSet.WRITTEN].ids == (result.record_id,)
    assert trace.records[TraceRecordSet.SUPERSEDED].ids == ("stale",)


async def test_an_inadmissible_proposal_traces_as_a_refusal_and_not_a_fault(
    sink: FakeTraceSink,
) -> None:
    """§3's discriminator, by the exception's class and never its message.

    ADR-0328 §4:7 refuses a proposal whose support points at no held episode, and
    that is an answer rather than a malfunction — the same reading ADR-0111 §9
    binds the scheduler's log record to, "so the two records about one event cannot
    disagree".
    """
    store = await _store()
    writer = _writer(store, sink)
    unwarranted = memory(
        "derived", "a conclusion drawn from nothing", remembered_support("missing")
    )

    with pytest.raises(UnresolvedEvidenceError):
        await writer.ingest(_proposal(unwarranted))

    trace = _only(sink, TraceKind.MEMORY_WRITE)
    assert trace.outcome is TraceOutcome.REFUSED
    assert trace.fault_class == "UnresolvedEvidenceError"
    assert trace.metrics == {traces.PROPOSALS: 1}, "no ruling was reached, so no kind was observed"
    assert trace.records == {}


async def test_a_write_serving_an_operation_carries_that_operations_correlation(
    sink: FakeTraceSink,
) -> None:
    """§4's join reaches the write path through the same ambient carrier."""
    store = await _store()
    writer = _writer(store, sink)

    with correlated_operation() as correlation:
        await writer.ingest(_proposal(_asserted("new", "the office is on the third floor")))

    assert _only(sink, TraceKind.MEMORY_WRITE).refs[TraceRef.CORRELATION] == correlation


async def test_a_sink_that_raises_costs_the_trace_and_never_the_write() -> None:
    """§5 again, on the seam where raising instead would be most tempting.

    The write already landed when the append fails, so propagating would tell the
    caller its write failed when it did not — the inversion §5 forbids, arriving
    through the instrument.
    """
    store = await _store()
    writer = _writer(store, _RaisingSink())

    with structlog.testing.capture_logs() as captured:
        result = await writer.ingest(
            _proposal(_asserted("new", "the office is on the third floor"))
        )

    assert result.record_id == "new"
    assert await store.get("new") is not None
    (record,) = captured
    assert record["event"] == traces.TRACE_NOT_RECORDED
    assert record["kind"] == "memory_write"
    assert record["seam"] == traces.SEAM_INGEST


# --- the tables these emitters read the enums through -------------------------


def test_every_decision_kind_has_a_literal_metric_key() -> None:
    """§2's second clause needs a literal per kind, and §3 needs one for every kind.

    Totality is asserted rather than constructed, because the construction that
    would guarantee it — ``f"decisions_{kind.value}"`` — is the runtime-composed
    key §2 keeps out. A member added later fails here instead of losing its count.
    """
    assert set(traces.DECISION_METRICS) == set(MemoryDecisionKind)
    assert len(set(traces.DECISION_METRICS.values())) == len(MemoryDecisionKind)


def test_every_decision_kind_has_a_declared_disposition() -> None:
    """A ruling with no entry would drop its ids silently, which §8 cannot allow."""
    assert set(_WRITE_DISPOSITIONS) == set(MemoryDecisionKind)


def test_every_conflict_relation_has_a_literal_model_metric_key() -> None:
    """ADR-0164 §3's totality, asserted the way ``DECISION_METRICS``' is.

    A fourth relation is possible in a later ADR; it should break a test rather
    than vanish, and the construction that would guarantee totality —
    ``f"relations_model_{relation.value}"`` — is the runtime-composed key ADR-0119
    §2 keeps out. There is deliberately **no** certain-rung counterpart per member:
    ADR-0159 §3 admits exactly ``RESTATES`` from that rung, so a
    ``relations_certain_adds`` would be zero by construction.
    """
    assert set(traces.RELATION_METRICS) == set(ConflictRelation)
    assert len(set(traces.RELATION_METRICS.values())) == len(ConflictRelation)


def test_the_reconciliation_roster_is_the_ten_keys_and_no_others() -> None:
    """ADR-0164 §3 names ten, and the emitter seeds every crossing from this roster.

    A key on the roster the emitter never fills would be a zero nobody observed; a
    key it fills that is off the roster would be absent on the crossings where it
    reached no count, which is the substitution §3 forbids. Both failures are one
    list drifting from the section that names it, so the list is counted here.
    """
    assert len(traces.RECONCILIATION_METRICS) == 10
    assert len(set(traces.RECONCILIATION_METRICS)) == 10
    assert set(traces.RELATION_METRICS.values()) <= set(traces.RECONCILIATION_METRICS)
    assert not set(traces.RECONCILIATION_METRICS) & set(traces.DECISION_METRICS.values())


@pytest.mark.parametrize(
    "label",
    [
        traces.SEAM_SEARCH,
        traces.SEAM_INGEST,
        *traces.DECISION_METRICS.values(),
        traces.LIMIT,
        traces.FETCH_K,
        traces.CANDIDATES,
        traces.RETURNED,
        traces.EXCLUDED_KIND,
        traces.EXCLUDED_RETENTION,
        traces.EXCLUDED_WINDOW,
        traces.EXCLUDED_BAND,
        traces.BANDS,
        traces.PROPOSALS,
        *traces.RECONCILIATION_METRICS,
    ],
)
def test_every_literal_this_module_writes_is_a_trace_label(label: str) -> None:
    """Each constant goes through ``core``'s own validator, not this module's copy.

    ``memory/traces.py`` duplicates ``core/types.py``'s label pattern for its log
    record, and a constant the type would refuse reaches the emitter as a *lost
    trace* under §5 rather than as a loud failure. Both directions are checked, so
    the duplicate cannot drift into accepting something the type does not.
    """
    assert _LABEL.validate_python(label) == label
    assert re.fullmatch(traces._SEAM_LABEL, label) is not None
