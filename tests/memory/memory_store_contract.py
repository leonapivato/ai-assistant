"""Shared conformance suite for the MemoryStore Protocol.

Every ``MemoryStore`` implementation must pass this suite (CONTRIBUTING,
"Protocol conformance suites"). A concrete test subclasses
:class:`MemoryStoreContract` and overrides the ``store`` fixture; the suite
asserts only behaviour *universal* to the contract — not the retrieval rules of
any one implementation (lexical vs. semantic), which stay in the per-implementation
test modules.

Expiry cases use a deadline far in the past, so they hold under any store clock
(wall-clock or injected) without the suite having to dictate one.

Named ``*_contract`` (not ``test_*``) so pytest collects it only via a
``Test``-prefixed subclass, never the abstract base directly.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Literal, Protocol

import pytest
import structlog
from pydantic import ValidationError

from ai_assistant.core.errors import (
    CrossHomeWriteError,
    MemoryStoreConflictError,
    MemoryStoreError,
    MemoryStoreStaleError,
    StaleEpisodeReadError,
    UnresolvedEvidenceError,
)
from ai_assistant.core.protocols import MemoryStore
from ai_assistant.core.types import LOWERS_NOTHING
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.cancellation import held_at_its_first_await, settle
from ai_assistant.testing.memories import (
    HELD_EPISODE,
    confirmed_support,
    memory,
    remembered_support,
    said_support,
    sourced_support,
)
from ai_assistant.testing.scores import OWNERS_SAY
from sight_equivalence import OWN_ACTIVATION, SIGHTS, ReadCall, assert_answers_alike

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Sequence
    from contextlib import AbstractAsyncContextManager

    from ai_assistant.testing.cancellation import SuspendedCall, SuspendedMidWrite

    StoreFactory = Callable[[Callable[[], datetime]], MemoryStore]
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationDigest,
    ActivationRecall,
    ActivationRerun,
    ActivationUnderstanding,
    Attestation,
    BeliefBand,
    CallOutcomeKind,
    CallShowed,
    Capture,
    ChannelContext,
    ChannelIdentity,
    ConfirmationPart,
    ControllerRule,
    ControllerStage,
    DeliveryStatus,
    DigestOutcome,
    EpisodeProcessingRecord,
    EpisodicMemory,
    EvidenceItem,
    JoinedInput,
    LabelKind,
    LevelField,
    Memory,
    MemoryKind,
    MemoryMark,
    MemoryOperation,
    MemoryOperationKind,
    MemoryRecord,
    MemorySource,
    MemoryStatus,
    MemorySupport,
    MemoryWrite,
    MemoryWriteMode,
    MemoryWriterName,
    Modality,
    NewConversation,
    PeopleSet,
    Placement,
    PlacementSetter,
    PlanningLabel,
    PlanningRound,
    ProcessingReason,
    ProcessingStatus,
    ProposedCall,
    Provenance,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordedCall,
    RecordedChannelTrigger,
    RecordedDelivery,
    RecordedInputMessage,
    RecordedMessageScore,
    RecordedTextInput,
    RecordHome,
    RecordHomeKind,
    Say,
    Score,
    ShownRecord,
    ShownRecordKind,
    ShownText,
    Sight,
    SightMode,
    SituationLabel,
    StageEntry,
    StageOutcome,
    Stamp,
    StoryMember,
    StoryMemberKind,
    SupportHolder,
    Sureness,
    TrackRecordEntry,
    UnclearPoint,
    UnderstandingOmission,
    UnderstandingProducer,
    UnderstandingReferent,
    Validity,
    Viewers,
    WalkPosition,
    WholeTextReply,
    band_of,
    converted_score,
    derived_level,
    episode_taken_with_its_parts,
    reach_score,
    record_transaction_time,
    said_score,
    scores_together,
)
from ai_assistant.testing.parties import (
    OWNERS_WORDS,
    UNIDENTIFIED_WORDS,
)
from ai_assistant.testing.scores import (
    NO_ONES_STAMPS,
    OWNERS_STAMPS,
    message_score,
    recall_as_recorded,
    rescored,
)

# Far in the past: expired (or window-closed) under any clock at or after 2000 —
# every real wall-clock and the fixed test clocks the subclasses inject.
_LONG_AGO = datetime(2000, 1, 1, tzinfo=UTC)
# Far in the future: a ``valid_from`` here is not yet open under any such clock.
_FAR_FUTURE = datetime(2999, 1, 1, tzinfo=UTC)
# The instant every shipped store fixture's injected clock returns; the ``now``
# fixture below exposes it so window *boundary* cases can be built relative to it.
_STORE_NOW = datetime(2026, 6, 1, tzinfo=UTC)
_ONE_HOUR = timedelta(hours=1)
_ONE_MINUTE = timedelta(minutes=1)
#: The transaction stamp every fixture record carries unless a case varies it —
#: comfortably before ``_STORE_NOW``, so nothing is accidentally not-yet-live.
_REVISED = datetime(2026, 1, 1, tzinfo=UTC)
#: The word every episode fixture's ``content`` carries, so ``search`` reaches all
#: of them.
_ANY = "coffee"


def _shared[R: EpisodicMemory | Memory](record: R) -> R:
    """``record`` as a record of the shared things (ADR-0383 §2:1), its score so derived.

    The shared things derive from a score the owner does not speak in (ADR-0417 §9's
    derivations), so the copy's say is a stranger's at ``none`` (§9's note).
    """
    return rescored(record, home=RecordHome.shared())


def _viewed_by(reach: PeopleSet) -> Score:
    """The owner's score at normal, its viewers naming the owner and what ``reach`` names.

    A score no write may carry (ADR-0417 §10) where ``reach`` names a group: a group among
    a stamp's viewers is held by a stamp built round its validation (§3:7). Another person
    among them is a score a write may carry from ADR-0429's lane PN (its §5:1).
    """
    viewers = Viewers.named((OWNER_PERSON_ID, *reach.people, *reach.groups))
    stamp = Stamp.model_construct(
        speaker=OWNER_PERSON_ID, viewers=viewers, sureness=Sureness.NORMAL
    )
    return Score.model_construct(stamps=(stamp,))


def _holding(home: RecordHome) -> dict[str, object]:
    """A copy's update giving a record a score that stands for ``home``, no write's.

    No score derives a group's domain or another person's while one person is admitted
    (ADR-0417 §9's derivations): another person's domain is that person's own stamp,
    which §10:2 refuses, and a group's is the owner's stamp naming the group among its
    viewers, which only a stamp built round its validation holds (§3:7).
    """
    assert home.id is not None
    if home.kind is RecordHomeKind.GROUP:
        return {"score": _viewed_by(PeopleSet.named(groups=(home.id,)))}
    stamp = Stamp(speaker=home.id, viewers=Viewers.named((home.id,)), sureness=Sureness.NORMAL)
    return {"score": Score.of(stamp)}


#: The owner's sights, one for each domain an owner's act may name and one for none
#: (ADR-0385 §3:3), by name.
_OWNERS_ACTS: Final[dict[str, Sight]] = {
    "from-none": Sight.of_owners_act(None),
    "from-the-owners-domain": Sight.of_owners_act(RecordHome.owners()),
    "from-the-shared-things": Sight.of_owners_act(RecordHome.shared()),
}

#: When an episode fixture occurred unless a case varies it — comfortably before
#: ``_STORE_NOW``, so nothing is accidentally unreadable.
_OCCURRED = datetime(2026, 3, 15, tzinfo=UTC)
#: A write stamp *later* than ``_REVISED``, so a record carrying it is the newest
#: write among the fixture records.
_RESTAMPED = datetime(2026, 5, 1, tzinfo=UTC)
#: When the narrowing a placement records was made (ADR-0217 §1). Every derivation
#: this system performs writes one, so the round-trip arm pins one too.
_NARROWED_AT = datetime(2026, 2, 1, tzinfo=UTC)
#: ``list_beliefs``'s default page size (ADR-0073 §2), and the number of extra
#: records the default-limit case seeds beyond it so the default is really tested.
_DEFAULT_PAGE = 50
_MORE_THAN_A_PAGE = 55

#: What a failure of the cancellation case below means, in one place: every
#: assertion in it is the same invariant seen from a different side.
_RELEASED_EARLY = (
    "the cancelled call released its resource while its own work was still "
    "running, so a second caller reached it concurrently"
)


def _unstamped(record: MemoryRecord) -> MemoryRecord:
    """``record`` with its store-authored ``revision`` back at the default.

    Every case here that compares a record the store *returned* against one the case
    *constructed* has to strip this one field, and it is the field being right that
    makes them differ: ADR-0219 §1 makes ``revision`` store-authored, so a stored row
    never equals its own input. Stripping it keeps those cases asserting what they
    were written to assert — that the *whole* record round-trips, not merely its id —
    while the stamp is asserted by the arms that exist for it, never by an equality
    that would pass just as well if the store had returned the default.
    """
    return record.model_copy(update={"revision": 0})


def _integers_in(message: str) -> set[int]:
    """Every run of digits in ``message``, as the numbers it names.

    The message arms below assert that a refusal *names* a revision, and a naive
    ``str(revision) in message`` would pass on a coincidence of digits — a store
    whose stamps are ``1`` and ``11`` names one whenever it names the other. Reading
    the numbers out instead pins the fact rather than the substring, and leaves the
    wording entirely free: ADR-0219 §3 states what a refusal must *say*, not how.
    """
    return {int(run) for run in re.findall(r"\d+", message)}


def _unstamped_or_none(record: MemoryRecord | None) -> MemoryRecord | None:
    """:func:`_unstamped`, for a read whose answer may legitimately be ``None``.

    Separate rather than a permissive ``None``-tolerant :func:`_unstamped`, so a case
    comparing a read against a constructed record still *fails* on a missing row
    instead of quietly comparing ``None`` with ``None`` somewhere else.
    """
    return None if record is None else _unstamped(record)


async def _read_one(store: MemoryStore, read: str, record_id: str) -> MemoryRecord | None:
    """``record_id`` as one *named* record-returning read hands it back, or ``None``.

    Dispatched by name rather than by a lambda per case so the parameter ids in the
    report are the six read names ADR-0219 §1 enumerates, and the history read ADR-0342
    §2:2 adds beside them, and so a read added later fails here by name instead of
    being silently unasserted.
    """
    if read == "get":
        return await store.get(record_id)
    if read == "get_many":
        return (await store.get_many([record_id])).get(record_id)
    if read == "get_history":
        return (await store.get_history([record_id])).get(record_id)
    if read == "search":
        found: Sequence[MemoryRecord] = (await store.search("distinctive", limit=10)).records
    elif read == "list_beliefs":
        found = await store.list_beliefs()
    elif read == "export":
        found = await store.export()
    elif read == "walk_records":
        found = (await store.walk_records("revision-arm", limit=10)).records
    else:  # pragma: no cover — a name the parametrisation does not produce
        raise AssertionError(read)
    return next((record for record in found if record.id == record_id), None)


def _provenance(
    *,
    source: MemorySource = MemorySource.OBSERVED,
    last_updated: datetime = _REVISED,
) -> Provenance:
    """Provenance for a fixture record, in whichever band ``source`` places it.

    Confidence follows the source rather than being a parameter: ``USER_ASSERTED``
    provenance is unconstructable below 1.0 (``_user_asserted_is_certain``), and
    every other source in these cases wants a sub-1.0 figure. The attestation
    follows the *band* for the same reason (ADR-0092 §1): the ``ATTESTED`` band is
    unconstructable without one, and keying on the band rather than on ``EXTERNAL``
    covers a ``MemorySource`` added into it later without an edit here. No
    obligation in this suite reads it — a store keeps what it is given — so one
    value serves every case.
    """
    certain = source is MemorySource.USER_ASSERTED
    return Provenance(
        source=source,
        confidence=1.0 if certain else 0.6,
        last_updated=last_updated,
        attestation=(
            Attestation(reported_by="source-instance", reported_at=_REVISED)
            if band_of(source) is BeliefBand.ATTESTED
            else None
        ),
    )


def _support(source: MemorySource, last_updated: datetime) -> MemorySupport:
    """The one support a fixture memory rests on, in the band ``source`` names (ADR-0328 §12).

    Dated and added at ``last_updated``, so the memory's transaction time — its create's
    instant — is ``last_updated`` (§7:8).
    """
    match band_of(source):
        case BeliefBand.ASSERTED:
            return said_support(when=last_updated, added_at=last_updated)
        case BeliefBand.ATTESTED:
            return sourced_support(
                Attestation(reported_by="source-instance", reported_at=_REVISED),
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
    last_updated: datetime = _REVISED,
    subjects: tuple[str, ...] | None = None,
    involved: tuple[str, ...] | None = None,
) -> MemoryRecord:
    """A memory in the band ``source`` names, resting on one support (ADR-0328 §3)."""
    return memory(
        record_id,
        content,
        _support(source, last_updated),
        expires_at=expires_at,
        validity=validity or Validity(),
        subjects=subjects,
        involved=involved,
    )


def _episode(
    record_id: str,
    content: str = _ANY,
    *,
    occurred_at: datetime = _OCCURRED,
    last_updated: datetime = _REVISED,
    source: MemorySource = MemorySource.OBSERVED,
) -> MemoryRecord:
    """An episode at ``occurred_at``, carrying no participant, topic or subject."""
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content=content,
        provenance=_provenance(source=source, last_updated=last_updated),
        occurred_at=occurred_at,
    )


def _preference(
    record_id: str,
    content: str,
    *,
    source: MemorySource = MemorySource.OBSERVED,
    last_updated: datetime = _REVISED,
) -> MemoryRecord:
    """A second memory, standing for what was a preference record (ADR-0328 §2:3)."""
    return memory(record_id, content, _support(source, last_updated))


#: The status each retiring operation a fixture uses leaves (ADR-0328 §5:7).
_RETIRED_AS: dict[MemoryOperationKind, MemoryStatus] = {
    MemoryOperationKind.END: MemoryStatus.ENDED,
    MemoryOperationKind.MARK_WRONG: MemoryStatus.WRONG,
}


def _retired(
    record_id: str,
    content: str,
    retired_by: MemoryOperationKind,
    *,
    successor: str | None = None,
    expires_at: datetime | None = None,
) -> Memory:
    """A memory an end or a mark wrong retired long ago, naming ``successor`` if given.

    Built whole rather than through a writer, because a store keeps what it is given
    (ADR-0328 §11:1): created and retired in 2000, so its window closed before any
    clock a binding injects and it is never live at the store's now (§3:4, §5:10).
    """
    support = _support(MemorySource.OBSERVED, _LONG_AGO)
    closed = _LONG_AGO + _ONE_HOUR
    create = MemoryOperation(
        kind=MemoryOperationKind.CREATE,
        cites=support.points_at,
        at=support.added_at,
        by=support.added_by,
    )
    retire = MemoryOperation(
        kind=retired_by,
        cites=support.points_at,
        at=closed,
        by=support.added_by,
        successor=successor,
    )
    return memory(
        record_id,
        content,
        support,
        operations=(create, retire),
        status=_RETIRED_AS[retired_by],
        validity=Validity(valid_until=closed),
        expires_at=expires_at,
    )


def _episodic(record_id: str, content: str) -> EpisodicMemory:
    """An episode carrying neither of ADR-0221's fields unless a case states one.

    Typed as :class:`EpisodicMemory` rather than as ``MemoryRecord`` because the one
    case using it reads ``disposition`` and ``capture`` off what came back, and those
    are on this kind alone: ``capture`` is on :class:`EpisodicMemory` and not on
    ``MemoryBase`` (ADR-0221 §5).
    """
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content=content,
        provenance=_provenance(),
        occurred_at=_REVISED,
    )


#: Positions no chunk read could have issued, each reaching a different line of a
#: careless implementation (ADR-0114 §8). ``model_construct`` bypasses the model's
#: validator — that is what it is for — so each arrives with the declared type
#: satisfied, exactly as a real caller's mistake would; building them through
#: validation would test pydantic rather than the store. The list is exemplary and
#: the obligation is the general rule: a variant not named here is still refused.
#: ``S106`` reads ``token=`` as a credential; a walk position is an opaque cursor
#: into a row order, and ADR-0114 §2 declines to authenticate it at all.
_MALFORMED_POSITIONS: tuple[object, ...] = (
    WalkPosition.model_construct(token=""),
    WalkPosition.model_construct(token="   "),  # noqa: S106 — a row position, not a secret
    WalkPosition.model_construct(token="\ud800"),  # noqa: S106 — a row position, not a secret
    WalkPosition.model_construct(),
    "not-a-position",
    None,
)
_MALFORMED_POSITION_IDS = ("empty", "blank", "surrogate", "no-token", "wrong-type", "none")

#: A well-formed position for the cases where the *name* is what is under test, so
#: the refusal they assert cannot be the position's. Same ``S106`` note as above.
_ANY_POSITION = WalkPosition(token="anything")  # noqa: S106 — a row position, not a secret

#: How far past a store's issued keys :meth:`record_walk_position_beyond_the_store`
#: plants a position, and therefore how many records the revalidation case has to
#: add before the high-water mark would have caught up with it.
_BEYOND_MARGIN = 20

#: An upper bound on chunk reads in a walk loop, so a store that fails to advance
#: fails an assertion rather than hanging the suite. Every walk case below holds
#: fewer than a dozen records, so reaching this bound is a defect by construction.
_WALK_ROUNDS = 50


async def _seed_past(store: MemoryStore, ceiling: int) -> None:
    """Seed one more eligible, matching record than ``ceiling``.

    Through ``write_atomic`` rather than a loop of ``add`` calls: a store whose
    ceiling is the interesting number has a ceiling in the thousands, and one
    transaction seeds it in a fraction of the time as many. It is contract API
    either way, so the fixture reaches past nothing.
    """
    await store.write_atomic(
        [
            MemoryWrite(record=_semantic(f"seed-{index}", "coffee"), mode=MemoryWriteMode.UPSERT)
            for index in range(ceiling + 1)
        ]
    )


async def _walk_to_exhaustion(store: MemoryStore, walk: str, *, limit: int) -> list[str]:
    """Walk ``walk`` to its end, advancing on each chunk, collecting ids in order.

    Advances **after** reading, which is the ordering ADR-0114 §3 obliges of every
    caller and the whole reason the read and the advance are two operations.
    """
    seen: list[str] = []
    for _ in range(_WALK_ROUNDS):
        chunk = await store.walk_records(walk, limit=limit)
        if chunk.position is None:
            return seen
        seen.extend(record.id for record in chunk.records)
        await store.advance_walk(walk, position=chunk.position)
    msg = f"walk {walk!r} did not exhaust in {_WALK_ROUNDS} chunks — the cursor is not advancing"
    raise AssertionError(msg)


#: What a failure of either input-observation case below means, in one place
#: (ADR-0065): the call read the caller's argument more than once and the reads
#: disagreed, so one result now describes two versions of one input.
_TORN_INPUT = (
    "the write derived its outcome from more than one observation of its input: a "
    "caller's mid-flight mutation reached part of what was committed and not the "
    "rest, so no single version of the argument describes the result"
)
_LATE_FILTER = (
    "the read answered from a version of its filter that did not exist when the "
    "work began: a caller's mid-flight mutation widened the result, so the filter "
    "was observed after the first await rather than before it (ADR-0065 §1)"
)


async def _score_for(store: MemoryStore, query: str, record_id: str) -> float:
    """How relevant ``store`` finds ``record_id`` to ``query``; ``0.0`` if unmatched."""
    for record in (await store.search(query)).records:
        if record.id == record_id:
            return record.relevance or 0.0
    return 0.0


async def _assert_indexed_from_the_content_it_carries(
    store: MemoryStore, record_id: str, *, rejected_content: str
) -> None:
    """Assert the stored record's retrieval entry was built from its own content.

    The half of ADR-0065's obligation the record itself cannot show. A torn write
    persists one version of the content and indexes another — the ADR-0056 tear
    (#286), where the row's JSON and the vector beside it described two different
    records — and asking whether the row comes *back* hides that completely: a
    vector store applies no similarity floor, so it returns its rows for any
    query at all.

    So this asks the only question the index answers: is the record more relevant
    to the content it carries than to ``rejected_content`` — the version of that
    content the store did **not** keep? A store that indexed what it persisted
    says yes. One that embedded the version it discarded says no, because the
    vector it is holding is the rejected text's.

    Deliberately **one record against two queries**, never two records against
    one. Comparing the subject with an identically-worded second record would
    assume the store scores equal strings equally — which a store weighting
    recency, or an embedder that is not bit-deterministic, may conformingly not
    do, and neither :meth:`~ai_assistant.core.protocols.MemoryStore.search` nor
    any ADR promises it. Holding the record fixed cancels every per-record signal
    of that kind and leaves only the thing under test. The one premise left is
    that a record is more relevant to its own words than to words it does not
    carry, which the suite already relies on in
    ``test_search_finds_a_matching_record``.
    """
    stored = await store.get(record_id)
    assert stored is not None
    assert stored.content != rejected_content, "the two versions must be distinguishable"
    carried = await _score_for(store, stored.content, record_id)
    rejected = await _score_for(store, rejected_content, record_id)
    assert carried >= rejected, (
        f"{record_id!r} carries {stored.content!r} but the store finds it more relevant "
        f"to {rejected_content!r} ({rejected} > {carried}) — it was indexed from the "
        f"version of the record it did not store. {_TORN_INPUT}"
    )


#: What a torn atomic batch looks like after the fact: some of its rows landed and
#: some did not, which ``write_atomic`` forbids however its caller was cancelled.
_TORN_ATOMIC = "the atomic batch committed some rows and not others"


class _CancellationOp(Protocol):
    """One locked ``MemoryStore`` operation the ADR-0060 case drives (#370, #397).

    Each :attr:`name` selects a distinct ``async with self._lock:
    _run_to_completion(...)`` site; the suite runs the same
    cancelled-first / concurrent-second scenario against every one, so a
    regression reintroduced at any single site is caught rather than only at
    ``add``. :meth:`first` and :meth:`second` are two *independent* subjects, so
    the concurrent second succeeds whatever the cancelled first's indeterminate
    effect turns out to be.

    **Reads are operations too** (#397). ADR-0060 §3 binds any method that
    acquires the resource, and every locked read here holds the connection lock
    around its own worker-thread SQL — so a regression replacing one read's
    ``_run_to_completion`` with a bare ``to_thread`` would release the connection
    to a concurrent caller while that read's worker still used it, and every write
    case would still pass.
    """

    name: str

    async def prepare(self, store: MemoryStore) -> None:
        """Establish anything the operation needs before it can run."""
        ...

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """The call the case suspends inside the resource and then cancels."""
        ...

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """The concurrent call barred from the resource until the first is done."""
        ...

    async def verify(self, store: MemoryStore) -> None:
        """Assert the resource survived: the second call is whole and reads work."""
        ...


class _AddOp:
    """The single-row ``add`` path — ADR-0060's original subject."""

    name = "add"

    async def prepare(self, store: MemoryStore) -> None:
        """No preconditions."""

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Add the record whose write is cancelled."""
        return store.add(_semantic("cancel-1", "alpha"))

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Add an independent record concurrently."""
        return store.add(_semantic("cancel-2", "bravo"))

    async def verify(self, store: MemoryStore) -> None:
        """The second record is durable; the first is absent-or-whole; reads work."""
        assert await store.get("cancel-2") is not None
        cancelled = await store.get("cancel-1")
        assert cancelled is None or cancelled.content == "alpha"
        assert {record.id for record in await store.export()} >= {"cancel-2"}


class _WriteAtomicOp:
    """The multi-row ``write_atomic`` transaction (#370, priority 1).

    Two rows per call, so a torn intermediate state is reachable that ``add``'s
    single row cannot produce: the case pins that the concurrent batch commits
    whole and the cancelled batch is all-or-nothing.
    """

    name = "write_atomic"

    async def prepare(self, store: MemoryStore) -> None:
        """No preconditions."""

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Commit a two-row batch whose write is cancelled."""
        return store.write_atomic(
            [
                MemoryWrite(record=_semantic("wa-1a", "alpha one")),
                MemoryWrite(record=_semantic("wa-1b", "alpha two")),
            ]
        )

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Commit an independent two-row batch concurrently."""
        return store.write_atomic(
            [
                MemoryWrite(record=_semantic("wa-2a", "bravo one")),
                MemoryWrite(record=_semantic("wa-2b", "bravo two")),
            ]
        )

    async def verify(self, store: MemoryStore) -> None:
        """The second batch is whole and correct; the cancelled batch is all-or-nothing.

        Each present row is compared to the record it was *given*, not merely by
        id: a torn write that kept the id but committed the wrong row — the
        ADR-0056 shape — would slip past an id-only check.
        """
        by_id = {record.id: record for record in await store.export()}
        assert _unstamped_or_none(by_id.get("wa-2a")) == _semantic("wa-2a", "bravo one")
        assert _unstamped_or_none(by_id.get("wa-2b")) == _semantic("wa-2b", "bravo two")
        cancelled = {"wa-1a", "wa-1b"} & by_id.keys()
        assert cancelled in ({"wa-1a", "wa-1b"}, set()), _TORN_ATOMIC
        for record_id, content in (("wa-1a", "alpha one"), ("wa-1b", "alpha two")):
            if record_id in by_id:
                assert _unstamped(by_id[record_id]) == _semantic(record_id, content), _TORN_ATOMIC


class _DeleteOp:
    """The ``delete`` path, on two independent pre-seeded records."""

    name = "delete"

    async def prepare(self, store: MemoryStore) -> None:
        """Seed the two records the calls delete."""
        await store.add(_semantic("del-a", "alpha"))
        await store.add(_semantic("del-b", "bravo"))

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Delete record A — the call that is cancelled."""
        return store.delete("del-a")

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Delete record B concurrently."""
        return store.delete("del-b")

    async def verify(self, store: MemoryStore) -> None:
        """Record B is gone; the store still serves reads."""
        assert await store.get("del-b") is None


class _ClearOp:
    """The ``clear`` path, with a seeded record so it does real connection work."""

    name = "clear"

    async def prepare(self, store: MemoryStore) -> None:
        """A record for ``clear`` to remove."""
        await store.add(_semantic("seed", "alpha"))

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Clear the store — the call that is cancelled."""
        return store.clear()

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Clear again concurrently."""
        return store.clear()

    async def verify(self, store: MemoryStore) -> None:
        """The store is empty and still serves reads."""
        assert not await store.export()


class _PurgeExpiredOp:
    """The ``purge_expired`` sweep, its own locked write distinct from ``clear``."""

    name = "purge_expired"

    async def prepare(self, store: MemoryStore) -> None:
        """Seed an expired record for the sweep to remove, and a live one to keep."""
        await store.add(_semantic("expired", "alpha", expires_at=_LONG_AGO))
        await store.add(_semantic("live", "bravo"))

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Sweep expired records — the call that is cancelled."""
        return store.purge_expired()

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Sweep again concurrently."""
        return store.purge_expired()

    async def verify(self, store: MemoryStore) -> None:
        """The live record survives; the store still serves reads."""
        assert await store.get("live") is not None


class _ReadOp:
    """A locked ``MemoryStore`` read, driven against a store seeded the same way (#397).

    The two calls are the *same* read of independent records rather than two
    different ones, because what distinguishes a read op is its lock site and both
    calls have to enter it. Nothing is asserted about the cancelled read's answer —
    it has none, its task was cancelled — so :meth:`verify` pins the state the
    second call had to see, re-read after the scenario.
    """

    name = ""

    async def prepare(self, store: MemoryStore) -> None:
        """Seed the two records every read op below answers from."""
        await store.add(_semantic("read-a", "alpha alpha alpha"))
        await store.add(_preference("read-b", "bravo bravo bravo"))

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """The read the case suspends inside the resource and then cancels."""
        raise NotImplementedError

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """The concurrent read barred from the resource until the first is done."""
        raise NotImplementedError

    async def verify(self, store: MemoryStore) -> None:
        """A read cancelled mid-flight leaves the store whole and still readable."""
        assert _unstamped_or_none(await store.get("read-a")) == _semantic(
            "read-a", "alpha alpha alpha"
        )
        assert {record.id for record in await store.export()} == {"read-a", "read-b"}


class _GetOp(_ReadOp):
    """``get`` — one row by id, under the connection lock (``sqlite_store.py:641``)."""

    name = "get"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read record A — the call that is cancelled."""
        return store.get("read-a")

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read record B concurrently."""
        return store.get("read-b")


class _GetHistoryOp(_ReadOp):
    """``get_history`` — a batch by id under the connection lock (ADR-0342 §2:3)."""

    name = "get_history"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read record A whatever its status — the call that is cancelled."""
        return store.get_history(["read-a"])

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read record B concurrently."""
        return store.get_history(["read-b"])


class _EpisodesOp(_ReadOp):
    """Episode listing holds the same resource until its cancelled read settles."""

    name = "episodes"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Start the listing that will be cancelled."""
        return store.episodes()

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Start another listing while the first still holds the resource."""
        return store.episodes()


class _EpisodeChunkOp(_ReadOp):
    """Detail uses an ordinary live read, including its cancellation discipline."""

    name = "episode_chunk"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read A and cancel while its resource is held."""
        return store.episode_chunk("read-a")

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read B while A still holds the resource."""
        return store.episode_chunk("read-b")


class _SearchOp(_ReadOp):
    """``search`` — retrieval under the same lock, after the embedding await."""

    name = "search"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Search for A's words — the call that is cancelled."""
        return store.search("alpha")

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Search for B's words concurrently."""
        return store.search("bravo")


class _ListBeliefsOp(_ReadOp):
    """``list_beliefs`` — ADR-0073's enumeration, its own lock site.

    Not in #397's enumeration, which predates it: the method landed with ADR-0073
    and holds the connection lock across its own ``_run_to_completion`` like every
    other read, so leaving it out would preserve exactly the gap the issue is
    about.
    """

    name = "list_beliefs"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Enumerate the memories — the call that is cancelled."""
        return store.list_beliefs(kinds=[MemoryKind.MEMORY])

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Enumerate the episodes concurrently."""
        return store.list_beliefs(kinds=[MemoryKind.EPISODIC])


class _ExportOp(_ReadOp):
    """``export`` — the whole-store read, its own lock site."""

    name = "export"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Export everything — the call that is cancelled."""
        return store.export()

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Export again concurrently."""
        return store.export()


class _WalkRecordsOp(_ReadOp):
    """``walk_records`` — ADR-0114's chunk read, its own lock site.

    In for :class:`_ListBeliefsOp`'s reason one contract on: the method holds the
    connection lock across its own ``_run_to_completion`` like every other read, so
    leaving it out would preserve exactly the gap #397 is about at the newest read
    on the surface.
    """

    name = "walk_records"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read one walk's chunk — the call that is cancelled."""
        return store.walk_records("cancel-a", limit=5)

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read a second, independent walk's chunk concurrently."""
        return store.walk_records("cancel-b", limit=5)


class _AdvanceWalkOp:
    """``advance_walk`` — the cursor write, its own lock site.

    A write rather than a read, so it takes the write shape: two *independent*
    walks, so the concurrent second succeeds whatever the cancelled first's
    indeterminate effect turns out to be.
    """

    name = "advance_walk"

    def __init__(self) -> None:
        """Hold the two positions :meth:`prepare` mints, one per walk."""
        self._positions: dict[str, WalkPosition] = {}

    async def prepare(self, store: MemoryStore) -> None:
        """Seed a record and mint each walk its own position.

        Both are minted here rather than inside :meth:`second`, so each of the two
        calls the case drives enters the resource exactly **once** — the count the
        scenario asserts, and the reason this op cannot read its own position on
        the way past.
        """
        await store.add(_semantic("cancel-walk", "alpha"))
        for walk in ("cancel-a", "cancel-b"):
            chunk = await store.walk_records(walk, limit=5)
            assert chunk.position is not None
            self._positions[walk] = chunk.position

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Advance walk A — the call that is cancelled."""
        return store.advance_walk("cancel-a", position=self._positions["cancel-a"])

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Advance walk B concurrently, from a position of its own."""
        return store.advance_walk("cancel-b", position=self._positions["cancel-b"])

    async def verify(self, store: MemoryStore) -> None:
        """The store survived: the record is intact and walk B advanced whole."""
        assert await store.get("cancel-walk") is not None
        assert (await store.walk_records("cancel-b", limit=5)).position is None


class _ChannelEpisodesOp(_ReadOp):
    """``channel_episodes`` — ADR-0283 §3:1's read, its own lock site."""

    name = "channel_episodes"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read channel A — the call that is cancelled."""
        return store.channel_episodes(_CHANNEL_A, limit=5)

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Read channel B concurrently."""
        return store.channel_episodes(_CHANNEL_B, limit=5)


class _ChannelEpisodeIdsOp(_ReadOp):
    """``channel_episode_ids`` — ADR-0283 §3:5's enumeration, its own lock site."""

    name = "channel_episode_ids"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Enumerate channel A — the call that is cancelled."""
        return store.channel_episode_ids(_CHANNEL_A, limit=5)

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Enumerate channel B concurrently."""
        return store.channel_episode_ids(_CHANNEL_B, limit=5)


class _OpenEpisodesOp(_ReadOp):
    """``open_episodes`` — ADR-0286 §12:1's enumeration, its own lock site."""

    name = "open_episodes"

    def first(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Enumerate from the start — the call that is cancelled."""
        return store.open_episodes(limit=5)

    def second(self, store: MemoryStore) -> Coroutine[Any, Any, object]:
        """Enumerate above the first number concurrently."""
        return store.open_episodes(after=1, limit=5)


#: Every locked ``MemoryStore`` operation ADR-0060's case is run against: each is a
#: distinct ``async with self._lock`` site with its own ``_run_to_completion``. The
#: writes came first (#370); the reads are the same invariant on the other half of
#: the surface (#397), and ADR-0060 §3 binds "any method that acquires the
#: resource" rather than any method that mutates.
_CANCELLATION_OPS: tuple[Callable[[], _CancellationOp], ...] = (
    _AddOp,
    _WriteAtomicOp,
    _DeleteOp,
    _ClearOp,
    _PurgeExpiredOp,
    _GetOp,
    _GetHistoryOp,
    _EpisodesOp,
    _EpisodeChunkOp,
    _SearchOp,
    _ListBeliefsOp,
    _ExportOp,
    _WalkRecordsOp,
    _AdvanceWalkOp,
    _ChannelEpisodesOp,
    _ChannelEpisodeIdsOp,
    _OpenEpisodesOp,
)


def _with_its_parts(episode: EpisodicMemory) -> EpisodicMemory:
    """``episode`` with every part's score taken into its own, as its writer takes them in.

    ADR-0417 §4:13, §6:2 (the coordinator's ruling A3 on PR #4021): an episode's score holds
    every stamp of each part of its processing record, and no store writes one that does
    not (:func:`~ai_assistant.core.types.said_may_be_written`). A part whose score no
    score may hold, as a case of refusal builds one, leaves the episode as built, for the
    store to refuse.
    """
    record = episode.processing_record
    if record is None:
        return episode
    try:
        score = episode_taken_with_its_parts(
            episode.score,
            record,
            at_none=derived_level(episode.score) is Sureness.NONE,
            **recall_as_recorded(record),
        )
    except TypeError, ValueError:
        return episode
    return episode.model_copy(update={"score": score})


def _activation_episode(record_id: str, *, completed: bool = True) -> EpisodicMemory:
    channel = ChannelIdentity(channel_type="informational_event", instance_id="source")
    return _with_its_parts(_activation_episode_alone(record_id, channel, completed=completed))


def _activation_episode_alone(
    record_id: str, channel: ChannelIdentity, *, completed: bool
) -> EpisodicMemory:
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content=_ANY,
        provenance=_provenance(),
        occurred_at=_OCCURRED,
        processing_record=EpisodeProcessingRecord(
            requesters=(UNKNOWN,),
            activation_id="activation",
            started_at=_STORE_NOW,
            ended_at=_OCCURRED,
            trigger=RecordedChannelTrigger(
                target=channel,
                channel=channel,
                payload=RecordedTextInput(text="exact input"),
                context=ChannelContext(),
                reply=None,
                parties=UNIDENTIFIED_WORDS,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
            status=ProcessingStatus.COMPLETED if completed else ProcessingStatus.FAILED,
            reason=ProcessingReason.RETURNED if completed else ProcessingReason.PROCESSING_FAILED,
            understanding_omitted=UnderstandingOmission.NOT_REACHED,
            stages=ended_pass(_OCCURRED),
        ),
    )


#: The channels ADR-0283's cases read. Two instances of one type, so a store that
#: matched on the type alone, or on the instance alone, reads the wrong episodes.
_CHANNEL_A = ChannelIdentity(channel_type="informational_event", instance_id="a")
_CHANNEL_B = ChannelIdentity(channel_type="informational_event", instance_id="b")
#: The same instance under another type, carried by a resume trigger, which admits
#: any channel.
_CONVERSATION_A = ChannelIdentity(channel_type="conversation", instance_id="a")


def _on_channel(
    record_id: str,
    *,
    channel: ChannelIdentity | None = _CHANNEL_A,
    completed: bool = True,
    expires_at: datetime | None = None,
    validity: Validity | None = None,
) -> EpisodicMemory:
    """An activation episode on ``channel``, as ADR-0283 §3 reads one.

    The channel trigger targets ``channel`` and names it, or, for ``None`` (an
    episode on no channel), targets a new conversation and names none.
    """
    base = _activation_episode(record_id, completed=completed)
    assert base.processing_record is not None
    record = base.processing_record
    trigger = record.trigger.model_copy(
        update={"target": channel or NewConversation(), "channel": channel}
    )
    record = record.model_copy(update={"trigger": trigger})
    return base.model_copy(
        update={
            "processing_record": record,
            "expires_at": expires_at,
            "validity": validity or Validity(),
        }
    )


async def _numbers(store: MemoryStore, channel: ChannelIdentity) -> dict[str, int]:
    """Every episode ``store`` holds on ``channel``, id to number, in number order."""
    held = await store.channel_episode_ids(channel, limit=1000)
    return {entry.episode_id: entry.number for entry in held}


#: The placement an open episode carries until it freezes (ADR-0286 §1): reach
#: ``OWNER``, set by derivation, stamped with the admission write's reading.
_ADMITTED_PLACEMENT = Placement(
    reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_OCCURRED
)
#: A second conversation, so a case can move an episode from one to another.
_CONVERSATION_B = ChannelIdentity(channel_type="conversation", instance_id="b")


def _open_episode(
    record_id: str,
    *,
    channel: ChannelIdentity | None = _CHANNEL_A,
    expires_at: datetime | None = None,
    validity: Validity | None = None,
    last_updated: datetime = _REVISED,
) -> EpisodicMemory:
    """An open activation episode, as the admission write stores one (ADR-0286 §1, §2).

    Its processing record carries no end entry and no end fields, its ``content`` is
    empty and it is placed owner-only by derivation. The trigger is conversational,
    so its channel may be absent until a later write carries it (§2). Its score holds its
    parts' (ADR-0417 §4:13, :func:`_with_its_parts`).
    """
    return _with_its_parts(
        _open_episode_alone(
            record_id,
            channel=channel,
            expires_at=expires_at,
            validity=validity,
            last_updated=last_updated,
        )
    )


def _open_episode_alone(
    record_id: str,
    *,
    channel: ChannelIdentity | None,
    expires_at: datetime | None,
    validity: Validity | None,
    last_updated: datetime,
) -> EpisodicMemory:
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(),
            placement=_ADMITTED_PLACEMENT,
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        ),
        id=record_id,
        content="",
        provenance=_provenance(last_updated=last_updated),
        occurred_at=_OCCURRED,
        expires_at=expires_at,
        validity=validity or Validity(),
        processing_record=EpisodeProcessingRecord(
            requesters=(UNKNOWN,),
            activation_id="activation",
            started_at=_OCCURRED,
            trigger=RecordedChannelTrigger(
                target=NewConversation(),
                channel=channel,
                payload=RecordedTextInput(text="exact input"),
                context=ChannelContext(),
                reply=WholeTextReply(),
                parties=OWNERS_WORDS,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
    )


def _stage_entry(at: datetime) -> StageEntry:
    """One ended stage, the entry an append adds (ADR-0286 §3)."""
    return StageEntry(
        stage=ControllerStage.PLANNING,
        due=ControllerRule.ROUND_DUE,
        started_at=at,
        ended_at=at,
        outcome=StageOutcome.DONE,
    )


def _revised(
    episode: EpisodicMemory,
    *,
    processing: dict[str, object],
    placement: Placement | None = None,
    **fields: object,
) -> EpisodicMemory:
    """``episode`` with ``processing``'s fields on its processing record, validated.

    Built through the models' validators rather than ``model_copy``, so a fixture
    cannot be a state no writer could store. A ``placement`` given is the revision's
    score's (ADR-0417 §9:2), the say and level as the episode derives them.
    """
    record = episode.processing_record
    assert record is not None
    revised = EpisodeProcessingRecord.model_validate({**dict(record), **processing})
    written = EpisodicMemory.model_validate(
        {**dict(episode), "processing_record": revised, "revision": 0, **fields}
    )
    if placement is None:
        return _with_its_parts(written)
    return rescored(written, placement=placement)


def _run_score(shown: PeopleSet | Score | None) -> Score:
    """A run's score: ``shown`` where it is one, and the score its reach converts to else."""
    return shown if isinstance(shown, Score) else reach_score(shown)


def _with_runs(
    episode: EpisodicMemory, *, shown: dict[str, PeopleSet | Score], rerun: bool = False
) -> EpisodicMemory:
    """``episode`` holding one understanding version, round and digest (ADR-0394 §3:2).

    Each carries the shown ``shown`` gives its kind of run, ``understanding``, ``round`` or
    ``digest``, and none where it gives none; with ``rerun``, the record also holds a
    re-run of that one version (§4:6).
    """
    recall = ActivationRecall(
        outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
    )
    processing: dict[str, object] = {
        "understanding": (
            ActivationUnderstanding(
                version=1,
                recorded_at=_OCCURRED,
                producer=UnderstandingProducer.INTERPRETATION,
                meaning="book the dentist",
                score=_run_score(shown.get("understanding")),
            ),
        ),
        "rounds": (
            PlanningRound(
                id="r1",
                recorded_at=_OCCURRED,
                notes="looking",
                score=_run_score(shown.get("round")),
            ),
        ),
        "digests": (
            ActivationDigest(
                question="What is free?",
                outcome=DigestOutcome.ANSWERED,
                recorded_at=_OCCURRED,
                score=_run_score(shown.get("digest")),
            ),
        ),
        "recall": recall,
    }
    if rerun:
        processing["rerun"] = ActivationRerun(recall=recall, replaced=1)
    return _revised(episode, processing=processing)


def _appended(episode: EpisodicMemory, at: datetime) -> EpisodicMemory:
    """``episode`` extended by one stage entry (ADR-0286 §3)."""
    record = episode.processing_record
    assert record is not None
    return _revised(episode, processing={"stages": (*record.stages, _stage_entry(at))})


def _frozen(episode: EpisodicMemory, *, content: str = _ANY) -> EpisodicMemory:
    """``episode`` frozen by its end entry, as the freezing write stores it (§4)."""
    record = episode.processing_record
    assert record is not None
    return _revised(
        episode,
        processing={
            "status": ProcessingStatus.COMPLETED,
            "reason": ProcessingReason.RETURNED,
            "ended_at": _OCCURRED,
            "understanding_omitted": UnderstandingOmission.NOT_REACHED,
            "stages": (*record.stages, *ended_pass(_OCCURRED)),
        },
        content=content,
        placement=Placement(),
    )


async def _replace(
    store: MemoryStore, record: MemoryRecord, door: str, *, companion: bool = False
) -> None:
    """Write ``record`` over the row stored at its id, through ``door``.

    ``companion`` puts an unrelated insert ahead of it in the same batch, so a case
    can assert that a refused write committed nothing of its batch.
    """
    if door == "add":
        assert not companion
        await store.add(record)
        return
    head = [MemoryWrite(record=_semantic("companion", "alpha"))] if companion else []
    if door == "upsert":
        write = MemoryWrite(record=record, mode=MemoryWriteMode.UPSERT)
    else:
        stored = await store.get(record.id)
        assert stored is not None
        write = MemoryWrite(
            record=record, mode=MemoryWriteMode.IF_UNCHANGED, expected_revision=stored.revision
        )
    await store.write_atomic([*head, write])


async def _written(
    store: MemoryStore, record: MemoryRecord, door: str, *, companion: bool = False
) -> None:
    """Write ``record`` as a new record through ``door``: ``add`` or a batch mode.

    ``companion`` puts an unrelated insert ahead of it in the same batch, so a case can
    assert that a refused write committed nothing of its batch.
    """
    if door == "add":
        assert not companion
        await store.add(record)
        return
    head = [MemoryWrite(record=_semantic("companion", "alpha"))] if companion else []
    await store.write_atomic([*head, MemoryWrite(record=record, mode=MemoryWriteMode(door))])


#: Two episodes of the two homes a write may carry, for the cases of ADR-0383 §4:7: one
#: of the owner's domain, as every fixture here, and one of the shared things.
_OURS: Final = "activation:act-ours"
_THEIRS: Final = "activation:act-theirs"


async def _two_homes(store: MemoryStore) -> None:
    """Store :data:`_OURS`, the owner's, and :data:`_THEIRS`, the shared things'."""
    await store.add(_episode(_OURS, "distinctive, ours"))
    await store.add(_shared(_episode(_THEIRS, "distinctive, theirs")))


def _naming_episode(pointer: str, episode: str) -> Memory:
    """An owner's memory naming ``episode`` as an evidence pointer of kind ``pointer``.

    ADR-0328 §4's support, §8's track-record entry and ADR-0345 §7:1's situation label.
    Every other pointer it carries is to :data:`_OURS`.
    """
    match pointer:
        case "support":
            return memory("m", "distinctive, naming", said_support(episode))
        case "track_record":
            entry = TrackRecordEntry(
                episode=episode,
                relied_at=_REVISED,
                held_up=True,
                recorded_at=_REVISED,
                recorded_by=MemoryWriterName.OBSERVER,
            )
            return memory("m", "distinctive, naming", said_support(_OURS), track_record=(entry,))
        case "confirmation":
            # ADR-0328 §4:5: the yes is in ``_OURS``; the question it approved is in the
            # asking activation's episode, ``episode``.
            asking = episode.removeprefix("activation:")
            support = confirmed_support(_OURS, asking_activation=asking)
            return memory("m", "distinctive, naming", support)
        case "label":
            label = SituationLabel(
                text="when booking a table",
                added_at=_REVISED,
                added_by=MemoryWriterName.OBSERVER,
                episode=episode,
            )
            return memory("m", "distinctive, naming", said_support(_OURS), labels=(label,))
        case _:  # pragma: no cover - a name the parametrisation does not produce
            raise AssertionError(pointer)


def _naming_memory(lineage: str, named: str) -> Memory:
    """An owner's memory naming ``named`` as its lineage (ADR-0328 §5:6).

    ``successor``: retired by an end naming ``named`` as its successor; ``replaces``:
    created replacing ``named``.
    """
    if lineage == "successor":
        return _retired("m", "distinctive, retired", MemoryOperationKind.END, successor=named)
    base = memory("m", "distinctive, replacing", said_support(_OURS))
    create = base.operations[0].model_copy(update={"replaces": (named,)})
    return base.model_copy(update={"operations": (create,)})


# --- ADR-0388 §2's cases: a name a write adds --------------------------------------

#: A run over the owner's domain: it holds :data:`_OURS` and not :data:`_THEIRS`, and
#: carries no activation, so no episode it writes is a work's own (ADR-0388 §2:5).
_OWNERS_RUN: Final = Sight.of_run(RecordHome.owners())
#: An episode written and then deleted, or never written: a name nothing resolves.
_GONE: Final = "activation:act-gone"
_ALSO_GONE: Final = "activation:act-also-gone"


async def _named_homes(store: MemoryStore) -> None:
    """:func:`_two_homes`, and the owner's episode the fixture memories' supports name."""
    await _two_homes(store)
    await store.add(_episode(HELD_EPISODE, "distinctive, held"))


def _ran_in(episode: str) -> Memory:
    """An owner's memory on a request's confirmation whose ticket ran in ``episode``."""
    support = confirmed_support(_OURS, asking_activation=_OURS.removeprefix("activation:"))
    part = ConfirmationPart(
        episode=_OURS,
        asking_activation=_OURS.removeprefix("activation:"),
        request="request-1",
        ran_in=episode.removeprefix("activation:"),
    )
    return memory("m", "distinctive, naming", support.model_copy(update={"points_at": part}))


def _joined_from(episode: str) -> EpisodicMemory:
    """An episode, not a work's own, holding an input taken over from ``episode``'s work."""
    merged = _activation_episode("activation:merged")
    assert merged.processing_record is not None
    joined = JoinedInput(
        joined_at=_OCCURRED,
        channel=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
        messages=(
            RecordedInputMessage(
                text="and for four",
                sent_at=_OCCURRED,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        taken_over_from=episode.removeprefix("activation:"),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    record = merged.processing_record.model_copy(update={"joined": (joined,)})
    return merged.model_copy(update={"processing_record": record})


#: Each name ADR-0388 §2 lists, as a new record adding it: the name kind, and the record
#: naming a given id as that name, every other name it carries resolving.
_ADDED_NAMES: Final[dict[str, Callable[[str], MemoryRecord]]] = {
    "support": lambda name: _naming_episode("support", name),
    "confirmation": lambda name: _naming_episode("confirmation", name),
    "ran_in": _ran_in,
    "track_record": lambda name: _naming_episode("track_record", name),
    "label": lambda name: _naming_episode("label", name),
    "successor": lambda name: _naming_memory("successor", name),
    "replaces": lambda name: _naming_memory("replaces", name),
    "joined": _joined_from,
}


def _taken_over(opened: EpisodicMemory, lineage: str, episode: str) -> EpisodicMemory:
    """``opened`` revised to name ``episode``'s work as its takeover lineage (ADR-0388 §2:5).

    ``taker``: the revision freezing it as stopped, taken over by that work (ADR-0352
    §5:2); ``joined``: extended by an input taken over from it (ADR-0349 §7:7).
    """
    activation = episode.removeprefix("activation:")
    if lineage == "taker":
        return _revised(
            opened,
            processing={
                "status": ProcessingStatus.INTERRUPTED,
                "reason": ProcessingReason.STOPPED,
                "ended_at": _OCCURRED,
                "understanding_omitted": UnderstandingOmission.NOT_REACHED,
                "stages": ended_pass(_OCCURRED, ControllerRule.STOPPED),
                "taken_over_by": activation,
            },
            content=_ANY,
            placement=Placement(),
        )
    joined = JoinedInput(
        joined_at=_OCCURRED,
        channel=_CONVERSATION_A,
        messages=(
            RecordedInputMessage(
                text="and for four",
                sent_at=_OCCURRED,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        taken_over_from=activation,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    return _revised(opened, processing={"joined": (joined,)})


async def _outcome(store: MemoryStore, record: MemoryRecord) -> str:
    """What ``store.add(record)`` answers, as text; a record written is deleted again."""
    try:
        await store.add(record)
    except MemoryStoreError as exc:
        return f"{type(exc).__name__}: {exc} {getattr(exc, 'unresolved_ids', ())}"
    assert await store.delete(record.id) is True
    return "written"


class MemoryStoreContract:
    """The behavioural contract every ``MemoryStore`` implementation must satisfy."""

    @pytest.fixture
    def store(self) -> MemoryStore:
        """Override in a subclass to supply the implementation under test."""
        raise NotImplementedError

    @pytest.fixture
    def now(self) -> datetime:
        """The instant the store-under-test's injected clock returns.

        Every shipped ``MemoryStore`` subclass injects a clock fixed at
        :data:`_STORE_NOW`, so the validity-window boundary cases below (a
        ``valid_from``/``valid_until`` exactly *at* now) can be built relative to
        it. A subclass whose ``store`` fixture uses a different clock overrides
        this fixture to match.
        """
        return _STORE_NOW

    @pytest.fixture
    def store_factory(self) -> StoreFactory:
        """Override in a subclass to build a store under test with a given clock.

        Used by the read-consistency case that needs an *advancing* clock — one
        returning a later instant on each call — which the fixed ``store`` fixture
        cannot express.
        """
        raise NotImplementedError

    @pytest.fixture
    def sight_store_factory(self) -> Callable[[SightMode], MemoryStore]:
        """Override in a subclass to build a fresh, empty store under test in a mode.

        Each call is a new store of its own, on the fixed clock the ``store`` fixture
        uses, whose bindings withhold or count as the mode says (ADR-0383 §7:10). The
        cases of ADR-0383 §7, §8, §9:3 and §11 build the two stores they compare with
        it.
        """
        raise NotImplementedError

    # --- a store bound to a sight (ADR-0383 §7, §8, §9:3, §11) ---------------------

    @pytest.mark.parametrize("sight_name", list(SIGHTS))
    async def test_a_bound_store_answers_as_the_same_store_holding_only_what_its_sight_sees(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], sight_name: str
    ) -> None:
        """§9:3's shared obligation, for every read member (§7:2, §8:1, §8:2).

        Two stores take one history; from the second every record the sight does not see
        is deleted, which leaves every number, revision and key the rest carry as they
        are (§8:5). The first, bound to the sight and withholding, answers every call in
        the battery as the second does: the same records in the same order, totals,
        pages and whether more follow, walks, and "not found" for a record it does not
        hold. The sight's own activation's open episode is held (§7:4).
        """
        sight = SIGHTS[sight_name]
        bound_store = sight_store_factory(SightMode.WITHHOLD)
        holding_only = sight_store_factory(SightMode.WITHHOLD)
        history = _sight_history()
        for store in (bound_store, holding_only):
            for record in history:
                await store.add(record)
        for record in history:
            if not sight.sees(record.home, made_by=_made_by(record)):
                assert await holding_only.delete(record.id) is True
        await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())

    async def test_the_sights_withhold_what_they_do_not_see(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """The obligation above has something to bite on: each sight's held set.

        The owner's work holds every record; one for no one, the shared things alone;
        an unidentified sender's, its own episode alone; a producer with no facts,
        nothing (§6, §7:4, §5:3). Exported, so the expired records drop out as they do
        unbound.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        for record in _sight_history():
            await store.add(record)
        held = {
            name: {r.id for r in await store.bound(sight).export()}
            for name, sight in SIGHTS.items()
        }
        everything = {r.id for r in await store.export()}
        shared = {r.id for r in await store.export() if r.home == RecordHome.shared()}
        assert held["owners-work"] == everything
        assert held["run-over-the-owners-domain"] == everything - shared
        assert held["run-over-the-shared-things"] == shared
        assert held["work-for-no-one"] == shared | {_OWN_EPISODE}
        assert held["unidentified-senders-work"] == {_OWN_EPISODE}
        assert held["producer-with-no-facts"] == set()

    async def test_a_record_scored_anyone_in_another_home_is_not_seen_by_a_no_one_bound(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """ADR-0393 §6:3: an episode and a memory are seen by their home alone.

        A frozen episode of the owner's and a memory of the owner's, each scored anyone
        and neither the sight's own activation's, are withheld from a work for no one,
        which sees the shared things by home: by id, in the export and in the channel's
        episodes. The unbound store holds both with that score.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        episode = rescored(_on_channel("activation:ep-anyone"), placement=Placement())
        memory = rescored(_semantic("m-anyone", "coffee anyone"), placement=Placement())
        for record in (episode, memory):
            await store.add(record)
        held = await store.get_many([episode.id, memory.id])
        assert all(one.placement.reach.is_anyone for one in held.values())
        assert set(held) == {episode.id, memory.id}
        bound = store.bound(SIGHTS["work-for-no-one"])
        assert await bound.get_many([episode.id, memory.id]) == {}
        assert await bound.get(episode.id) is None
        assert await bound.export() == []

    async def test_a_work_with_no_facts_holds_its_own_episode_and_nothing_else(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """ADR-0388 §5:1, §5:3: a work's sight of an anyone bound alone and its activation.

        Withholding, it holds its own activation's episode and no other record, as an
        unidentified sender's work does, and answers every call in the battery as the
        same store holding only that episode (ADR-0383 §9:3); the producer's sight of the
        same episode holds nothing (§6:7).
        """
        sight = Sight.of_work(None, (), activation=OWN_ACTIVATION)
        bound_store = sight_store_factory(SightMode.WITHHOLD)
        holding_only = sight_store_factory(SightMode.WITHHOLD)
        history = _sight_history()
        for store in (bound_store, holding_only):
            for record in history:
                await store.add(record)
        held = {r.id for r in await bound_store.bound(sight).export()}
        assert held == {_OWN_EPISODE}
        unidentified = SIGHTS["unidentified-senders-work"]
        assert held == {r.id for r in await bound_store.bound(unidentified).export()}
        assert await bound_store.bound(SIGHTS["producer-with-no-facts"]).export() == []
        for record in history:
            if not sight.sees(record.home, made_by=_made_by(record)):
                assert await holding_only.delete(record.id) is True
        await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())

    async def test_a_bound_store_refuses_a_write_to_a_record_it_does_not_hold(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§7:5 and §7:11: a write changing a record the sight does not see is refused.

        An upsert by either door is refused as an id already taken, and a conditional
        write as one to a record never written; an ``INSERT_IF_ABSENT`` collides with it
        as with any stored id, a write's own check; a delete answers ``False``. Nothing
        is written, and the record stands unbound. A write of a record it holds, and of
        a new one, lands.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        for record in _sight_history():
            await store.add(record)
        bound = store.bound(SIGHTS["run-over-the-shared-things"])
        unheld = await store.get("m-owner-1")
        assert unheld is not None
        with pytest.raises(MemoryStoreConflictError):
            await bound.add(unheld)
        with pytest.raises(MemoryStoreConflictError):
            await bound.write_atomic([MemoryWrite(record=unheld, mode=MemoryWriteMode.UPSERT)])
        with pytest.raises(MemoryStoreConflictError):
            await bound.write_atomic(
                [MemoryWrite(record=unheld, mode=MemoryWriteMode.INSERT_IF_ABSENT)]
            )
        with pytest.raises(MemoryStoreStaleError):
            await bound.write_atomic(
                [
                    MemoryWrite(
                        record=unheld,
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=unheld.revision,
                    )
                ]
            )
        assert await bound.delete("m-owner-1") is False
        assert await store.get("m-owner-1") == unheld
        held = await store.get("m-shared-1")
        assert held is not None
        await bound.write_atomic(
            [
                MemoryWrite(
                    record=held, mode=MemoryWriteMode.IF_UNCHANGED, expected_revision=held.revision
                )
            ]
        )
        await bound.add(_shared(_semantic("m-new-shared", "coffee new")))
        assert await bound.get("m-new-shared") is not None
        assert await bound.delete("m-shared-1") is True

    async def test_a_conditional_write_to_a_record_not_held_is_refused_as_one_never_written(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§7:5, §8:2: the refusal is the one a record never written gets, message and all.

        An ``IF_UNCHANGED`` naming a record the sight does not see raises the same error,
        with the same message, as the same write to a store from which that record was
        deleted, so nothing in the refusal tells the two apart.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        holding_only = sight_store_factory(SightMode.WITHHOLD)
        for one in (store, holding_only):
            for record in _sight_history():
                await one.add(record)
        unheld = await store.get("m-owner-1")
        assert unheld is not None
        assert await holding_only.delete("m-owner-1") is True
        write = MemoryWrite(
            record=unheld, mode=MemoryWriteMode.IF_UNCHANGED, expected_revision=unheld.revision
        )

        with pytest.raises(MemoryStoreStaleError) as withheld:
            await store.bound(SIGHTS["run-over-the-shared-things"]).write_atomic([write])
        with pytest.raises(MemoryStoreStaleError) as never_written:
            await holding_only.write_atomic([write])

        assert str(withheld.value) == str(never_written.value)

    async def test_a_bound_stores_clear_and_purge_reach_only_what_it_holds(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§7:2: ``purge_expired`` and ``clear`` act and count as on the held records alone."""
        store = sight_store_factory(SightMode.WITHHOLD)
        history = _sight_history()
        for record in history:
            await store.add(record)
        bound = store.bound(SIGHTS["run-over-the-shared-things"])
        assert await bound.purge_expired() == 1
        assert {r.id for r in await store.export()} == {
            r.id for r in history if r.expires_at is None
        }
        shared_left = [
            r.id for r in history if r.home == RecordHome.shared() and r.expires_at is None
        ]
        assert await bound.clear() == len(shared_left)
        assert await store.get_many(shared_left) == {}
        assert await store.get("m-owner-1") is not None
        assert await store.purge_expired() == 1

    async def test_a_store_bound_in_the_counting_mode_answers_as_unbound_and_counts(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§7:10, §11:1 to §11:3: counting changes no answer and writes one event a read.

        Every call in the battery answers through a counting binding exactly as the
        unbound store does. Each read member writes one ``sight_counted`` event carrying
        the store, the member, how many records it gave back, how many the sight would
        have withheld by reason, and the reader and bounds as codes, and nothing else:
        no id and no text.
        """
        store, twin = sight_store_factory(SightMode.COUNT), sight_store_factory(SightMode.COUNT)
        for one in (store, twin):
            for record in _sight_history():
                await one.add(record)
        sight = SIGHTS["unidentified-senders-work"]
        # Against a twin of one history, since a walk advances the store it walks.
        await assert_answers_alike(store.bound(sight), twin, _sight_battery())
        with structlog.testing.capture_logs() as events:
            found = await store.bound(sight).get_many(["m-owner-1", "m-shared-1", _OWN_EPISODE])
        counted = [event for event in events if event["event"] == "sight_counted"]
        assert set(found) == {"m-owner-1", "m-shared-1", _OWN_EPISODE}
        assert counted == [
            {
                "event": "sight_counted",
                "log_level": "info",
                "store": "memory",
                "member": "get_many",
                "given": 3,
                "other_home": 0,
                "no_home": 0,
                "sees_nothing": 2,
                "reader": "work",
                "bounds": ["anyone", "person_owner"],
            }
        ]

    async def test_every_read_member_writes_one_count_event_when_counting(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§11:1: one event for each read, named by its member; the writes write none."""
        store = sight_store_factory(SightMode.COUNT)
        for record in _sight_history():
            await store.add(record)
        bound = store.bound(SIGHTS["owners-work"])
        for call in _one_call_per_member():
            with structlog.testing.capture_logs() as events:
                await call.call(bound)
            counted = [event for event in events if event["event"] == "sight_counted"]
            assert [event["member"] for event in counted] == [call.name], call.name
            assert counted[0]["other_home"] == counted[0]["no_home"] == 0
        with structlog.testing.capture_logs() as events:
            await bound.add(_semantic("m-later", "coffee later"))
            await bound.delete("m-later")
        assert not [event for event in events if event["event"] == "sight_counted"]

    async def test_a_read_answered_without_reaching_the_records_is_counted_too(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§11:1: one event for every read, those a store answers by construction included.

        An empty id list, a zero page, an axis selecting nothing and a query with no
        terms each answer without reaching a record; each still writes its event, of
        nothing given back.
        """
        store = sight_store_factory(SightMode.COUNT)
        bound = store.bound(SIGHTS["owners-work"])
        empty: list[ReadCall[MemoryStore]] = [
            ReadCall("get_many", _on("get_many", [])),
            ReadCall("get_history", _on("get_history", [])),
            ReadCall("list_beliefs", _on("list_beliefs", limit=0)),
            ReadCall("list_beliefs", _on("list_beliefs", kinds=[])),
            ReadCall("search", _on("search", "   ", limit=3)),
            ReadCall("search", _on("search", _ANY, limit=0)),
            ReadCall("search", _on("search", _ANY, bands=[])),
        ]
        for call in empty:
            with structlog.testing.capture_logs() as events:
                await call.call(bound)
            counted = [event for event in events if event["event"] == "sight_counted"]
            assert [(event["member"], event["given"]) for event in counted] == [(call.name, 0)]

    async def test_a_store_bound_twice_is_bound_to_the_meet_of_the_two_sights(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§6:6, §7:1: binding again never widens; two sights that do not meet are refused."""
        store = sight_store_factory(SightMode.WITHHOLD)
        for record in _sight_history():
            await store.add(record)
        owners = SIGHTS["owners-work"]
        twice = store.bound(owners).bound(SIGHTS["unidentified-senders-work"])
        assert {r.id for r in await twice.export()} == {_OWN_EPISODE}
        with pytest.raises(ValueError, match="meet"):
            store.bound(owners).bound(SIGHTS["run-over-the-shared-things"])

    async def test_a_bound_store_reads_what_the_unbound_store_writes_after_binding(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """§7:1: a binding is over the store's own records, not a copy of them."""
        store = sight_store_factory(SightMode.WITHHOLD)
        bound = store.bound(SIGHTS["owners-work"])
        await store.add(_semantic("later", "coffee later"))
        assert await bound.get("later") is not None
        assert await bound.delete("later") is True
        assert await store.get("later") is None

    # --- a store bound to the owner's sight (ADR-0385 §3:3 to §3:5) ----------------

    @pytest.mark.parametrize("mode", list(SightMode))
    @pytest.mark.parametrize("act", list(_OWNERS_ACTS))
    async def test_the_owners_sight_is_withheld_for_in_either_mode_and_counts_nothing(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], act: str, mode: SightMode
    ) -> None:
        """ADR-0385 §3:5: bound to the owner's sight, a store withholds in either mode.

        §9:3's obligation, with the bound store built in ``mode``: it answers every call
        in the battery as the same store holding only what the owner's sight sees, in
        the counting build too, and writes no ``sight_counted`` event (ADR-0383 §11:1).
        """
        sight = _OWNERS_ACTS[act]
        bound_store = sight_store_factory(mode)
        holding_only = sight_store_factory(SightMode.WITHHOLD)
        history = _sight_history()
        for store in (bound_store, holding_only):
            for record in history:
                await store.add(record)
        for record in history:
            if not sight.sees(record.home, made_by=_made_by(record)):
                assert await holding_only.delete(record.id) is True
        with structlog.testing.capture_logs() as events:
            await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())
        assert not [event for event in events if event["event"] == "sight_counted"]

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_holds_the_domain_it_names_and_from_none_both(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], mode: SightMode
    ) -> None:
        """ADR-0385 §3:3, §3:4: from none both homes; from a domain that domain alone.

        The owner's act carries no activation, so the episode of the activation the
        work sights call their own is held by its home alone (ADR-0383 §7:4).
        """
        store = sight_store_factory(mode)
        for record in _sight_history():
            await store.add(record)
        everything = {r.id for r in await store.export()}
        shared = {r.id for r in await store.export() if r.home == RecordHome.shared()}
        held = {
            name: {r.id for r in await store.bound(sight).export()}
            for name, sight in _OWNERS_ACTS.items()
        }
        assert shared
        assert _OWN_EPISODE in everything - shared
        assert held["from-none"] == everything
        assert held["from-the-owners-domain"] == everything - shared
        assert held["from-the-shared-things"] == shared

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_refuses_a_write_to_a_record_it_does_not_see(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], mode: SightMode
    ) -> None:
        """ADR-0383 §7:5, §8:2 for the owner's sight, in either mode.

        From the shared things, a write changing the owner's record is refused as one to
        a record the store does not hold, a conditional write as one never written, and
        a delete answers ``False``; from the owner's domain, alike for a shared record.
        Nothing is written.
        """
        store = sight_store_factory(mode)
        for record in _sight_history():
            await store.add(record)
        for act, unseen_id in (
            ("from-the-shared-things", "m-owner-1"),
            ("from-the-owners-domain", "m-shared-1"),
        ):
            bound = store.bound(_OWNERS_ACTS[act])
            unseen = await store.get(unseen_id)
            assert unseen is not None
            with pytest.raises(MemoryStoreConflictError):
                await bound.add(unseen)
            with pytest.raises(MemoryStoreStaleError):
                await bound.write_atomic(
                    [
                        MemoryWrite(
                            record=unseen,
                            mode=MemoryWriteMode.IF_UNCHANGED,
                            expected_revision=unseen.revision,
                        )
                    ]
                )
            assert await bound.delete(unseen_id) is False
            assert await bound.get(unseen_id) is None
            assert await store.get(unseen_id) == unseen

    async def test_a_counting_store_bound_to_a_works_sight_still_counts(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """ADR-0383 §7:10, §11:1 stand for every other reader of a store built to count.

        Bound to the owner's sight, the store withholds and counts nothing; the same
        store bound to a run's sight answers as unbound and counts, as before.
        """
        store = sight_store_factory(SightMode.COUNT)
        for record in _sight_history():
            await store.add(record)
        named = ["m-owner-1", "m-shared-1"]
        with structlog.testing.capture_logs() as events:
            owners = await store.bound(_OWNERS_ACTS["from-the-shared-things"]).get_many(named)
            runs = await store.bound(SIGHTS["run-over-the-shared-things"]).get_many(named)
        counted = [event for event in events if event["event"] == "sight_counted"]
        assert set(owners) == {"m-shared-1"}
        assert set(runs) == set(named)
        assert [(event["member"], event["reader"], event["other_home"]) for event in counted] == [
            ("get_many", "run", 1)
        ]

    async def test_episode_inspection_orders_exact_ids_and_binds_cursors(
        self, store: MemoryStore
    ) -> None:
        for record_id in ("", " a ", "z", "é"):
            await store.add(_episode(record_id))
        page = await store.episodes(limit=2)
        assert [item.position.episode_id for item in page.items] == ["é", "z"]
        assert all(not item.has_processing_record for item in page.items)
        assert page.next_cursor is not None
        with pytest.raises(ValueError, match="cursor"):
            await store.episodes(cursor=page.next_cursor, status=ProcessingStatus.FAILED)
        with pytest.raises(ValueError, match="cursor"):
            await store.episodes(cursor=page.next_cursor + "=")
        await store.delete("z")
        await store.add(_episode("new", occurred_at=_STORE_NOW))
        rest = await store.episodes(cursor=page.next_cursor, limit=2)
        assert [item.position.episode_id for item in rest.items] == [" a ", ""]
        assert rest.next_cursor is None

    async def test_every_episode_is_read_failed_and_outside_ones_included(
        self, store: MemoryStore
    ) -> None:
        """ADR-0284 §6:1-§6:2: the eligibility axis is gone, and no read filters on status.

        Fifteen failed outside episodes — every one of which the retired flag marked
        ineligible — sit beside a completed one, an episode with no processing record
        and a belief. Every read returns all of them that its axes select.
        """
        for i in range(15):
            await store.add(_activation_episode(f"failed-{i}", completed=False))
        await store.add(_activation_episode("completed"))
        await store.add(_episode("producer"))
        await store.add(_preference("belief", _ANY))
        failed = {f"failed-{i}" for i in range(15)}
        for kinds, expected in (
            (
                [MemoryKind.EPISODIC, MemoryKind.MEMORY],
                failed | {"completed", "producer", "belief"},
            ),
            ([MemoryKind.EPISODIC], failed | {"completed", "producer"}),
            ([MemoryKind.MEMORY], {"belief"}),
        ):
            result = await store.search(_ANY, limit=18, kinds=kinds)
            assert {record.id for record in result.records} == expected
        everything = await store.search(_ANY, limit=18)
        assert {record.id for record in everything.records} == failed | {
            "completed",
            "producer",
            "belief",
        }
        inspected = await store.episodes(status=ProcessingStatus.FAILED)
        assert len(inspected.items) == 15
        channel = ChannelIdentity(channel_type="informational_event", instance_id="source")
        assert len((await store.episodes(channel=channel)).items) == 16
        assert len((await store.episodes()).items) == 17

    async def test_episode_detail_reassembles_and_changes_invalidate_version(
        self, store: MemoryStore
    ) -> None:
        await store.add(_activation_episode("").model_copy(update={"content": 'café 🍵\\"'}))
        first = await store.episode_chunk("", max_bytes=17)
        assert first is not None
        chunks = [first.text]
        current = first
        while current.next_offset is not None:
            chunk = await store.episode_chunk(
                "", version=first.version, offset=current.next_offset, max_bytes=17
            )
            assert chunk is not None
            assert len(chunk.text.encode()) <= 17
            chunks.append(chunk.text)
            current = chunk
        encoded = "".join(chunks)
        assert encoded.isascii()
        assert hashlib.sha256(encoded.encode()).hexdigest() == first.version
        assert len(encoded) == first.total_bytes
        stored = await store.get("")
        assert stored is not None
        assert json.loads(encoded) == stored.model_dump(mode="json")
        final = await store.episode_chunk("", version=first.version, offset=first.total_bytes)
        assert final is not None
        assert final.text == ""
        assert final.next_offset is None
        await store.add(stored.model_copy(update={"topics": ("tea",)}))
        with pytest.raises(
            StaleEpisodeReadError, match=r"^episode changed during detail inspection$"
        ):
            await store.episode_chunk("", version=first.version)
        await store.delete("")
        assert await store.episode_chunk("", version=first.version) is None

    async def test_episode_inspection_respects_liveness_and_kind(self, store: MemoryStore) -> None:
        await store.add(_episode("expired").model_copy(update={"expires_at": _LONG_AGO}))
        await store.add(
            _episode("closed").model_copy(update={"validity": Validity(valid_until=_LONG_AGO)})
        )
        await store.add(
            _episode("future").model_copy(update={"validity": Validity(valid_from=_FAR_FUTURE)})
        )
        await store.add(_preference("belief", _ANY))
        assert (await store.episodes()).items == ()
        for record_id in ("expired", "closed", "future", "belief", "missing"):
            assert await store.episode_chunk(record_id) is None

    @pytest.mark.parametrize("limit", [0, 101, True, 1.0])
    async def test_episode_listing_refuses_invalid_limits(
        self, store: MemoryStore, limit: Any
    ) -> None:
        with pytest.raises(ValueError, match="episode limit"):
            await store.episodes(limit=limit)

    @pytest.mark.parametrize(
        "options",
        [
            {"offset": 1},
            {"offset": -1},
            {"offset": True},
            {"offset": 2**63},
            {"max_bytes": 0},
            {"max_bytes": 65537},
            {"max_bytes": 1.0},
            {"version": "A" * 64},
            {"version": "abc"},
        ],
    )
    async def test_episode_detail_refuses_invalid_arguments(
        self, store: MemoryStore, options: dict[str, Any]
    ) -> None:
        with pytest.raises(ValueError, match="episode"):
            await store.episode_chunk("missing", **options)

    @pytest.mark.parametrize("change", ["strip", "status", "response"])
    @pytest.mark.parametrize("method", ["add", "atomic"])
    async def test_recorded_processing_is_immutable_and_refusal_is_atomic(
        self, store: MemoryStore, change: str, method: str
    ) -> None:
        original = _activation_episode("captured").model_copy(update={"outcome": "original"})
        await store.add(original)
        record = original.processing_record
        assert record is not None
        update: dict[str, object] = (
            {"processing_record": None}
            if change == "strip"
            else (
                {
                    "processing_record": record.model_copy(
                        update={"status": ProcessingStatus.INTERRUPTED}
                    )
                }
                if change == "status"
                else {"outcome": "changed"}
            )
        )
        changed = original.model_copy(update=update)
        operation = (
            store.add(changed)
            if method == "add"
            else store.write_atomic(
                (MemoryWrite(record=_episode("companion")), MemoryWrite(record=changed))
            )
        )
        with pytest.raises(MemoryStoreError, match="immutable"):
            await operation
        assert await store.get("companion") is None
        stored = await store.get("captured")
        assert isinstance(stored, EpisodicMemory)
        assert stored.processing_record == original.processing_record
        assert stored.outcome == original.outcome

    def test_conforms_to_protocol(self, store: MemoryStore) -> None:
        assert isinstance(store, MemoryStore)

    async def test_add_returns_id_and_get_round_trips(self, store: MemoryStore) -> None:
        returned = await store.add(_preference("p1", "prefers concise replies"))

        assert returned == "p1"
        got = await store.get("p1")
        assert got is not None
        assert got.id == "p1"
        assert got.kind == "memory"  # the typed record survives the round trip

    async def test_get_missing_returns_none(self, store: MemoryStore) -> None:
        assert await store.get("nope") is None

    async def test_a_records_disclosure_stamp_survives_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        # ADR-0204 §9's first obligation, restated over the field ADR-0217 §1 moved
        # it to, on the contract rather than on one store. `MemoryBase.placement` is
        # what a supply site for a channel of unbounded audience reads to decide
        # whether a record reaches that channel's turn at all (ADR-0217 §2), and it
        # reads it off a record the store handed back. So an implementation that
        # dropped the field — a backend indexing the columns it knows and rebuilding
        # the rest, say — would answer "reach ANYONE" for a narrowed record on every
        # read after the first, and the whole ruling would hold only until the process
        # that wrote the record went away. Both values are pinned: one that returned
        # reach OWNER for everything would empty ADR-0199 §3's speakable set instead,
        # which fails milestone 19's exit test by the other route (ADR-0217 §6).
        #
        # The **setter and the instant** are pinned beside the reach, because they are
        # what a later act reads: an implementation that kept the reach and dropped
        # the setter would leave `unguard` unable to tell a derivation it may not lift
        # from a proposal it may (ADR-0217 §3, §7).
        narrowed = Placement(
            reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_NARROWED_AT
        )
        #
        # From ADR-0417's format step the record stores its score and derives its
        # placement, whose instant does not come back through the conversion (§9's
        # note): the score is pinned as written, and the reach and setter it derives.
        stamped = rescored(_preference("stamped", "prefers concise replies"), placement=narrowed)
        await store.add(stamped)
        await store.add(_preference("unstamped", "prefers a written summary"))

        got = await store.get("stamped")
        assert got is not None
        assert got.score == stamped.score
        assert got.placement == narrowed.model_copy(update={"set_at": None})
        plain = await store.get("unstamped")
        assert plain is not None
        assert plain.placement == Placement()

    async def test_a_memorys_labels_marks_people_and_holders_survive_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        """ADR-0345 §2, §7-§9, on the contract rather than on one store.

        What a memory records of whose belief it is, what it is for and whom it is
        about is read back as written by every read: a store that dropped a support's
        holder would make every memory nobody's, and one that dropped ``subjects``
        would leave the person filter reaching nothing. ``None`` and an empty set are
        both read back as given (§9:1): never determined is not determined to be none.
        """
        held = _support(MemorySource.USER_ASSERTED, _REVISED).model_copy(
            update={"holder": SupportHolder.person(OWNER_PERSON_ID)}
        )
        label = SituationLabel(
            text="when booking travel",
            added_at=_REVISED,
            added_by=MemoryWriterName.OBSERVER,
            episode="ep-suggesting",
        )
        written = memory(
            "described",
            "the user flies to Lisbon on the 5th",
            held,
            labels=(label,),
            marks=(MemoryMark.OCCASION,),
            subjects=(OWNER_PERSON_ID,),
            involved=(),
        )
        await store.add(written)
        await store.add(_preference("undescribed", "prefers a written summary"))

        for got in (
            await store.get("described"),
            (await store.get_many(["described"]))["described"],
            next(one for one in await store.export() if one.id == "described"),
        ):
            assert isinstance(got, Memory)
            assert got.labels == (label,)
            assert got.marks == (MemoryMark.OCCASION,)
            assert got.subjects == (OWNER_PERSON_ID,)
            assert got.involved == ()
            assert got.supports[0].holder == SupportHolder.person(OWNER_PERSON_ID)
        plain = await store.get("undescribed")
        assert isinstance(plain, Memory)
        assert (plain.labels, plain.marks, plain.subjects, plain.involved) == ((), (), None, None)

    async def test_the_person_filter_reads_subjects_and_involved_as_carried(
        self, store: MemoryStore
    ) -> None:
        """ADR-0345 §9:6: a memory naming the person, in ``subjects`` or ``involved``.

        With ``as_subject`` only ``subjects`` is read. A name is compared exactly as
        carried (§9:3): ``ana`` is not ``Ana``. An episode names nobody there and is
        never returned, and a memory that names no one never passes.
        """
        await store.add(_semantic("about-ana", "a fact about ana", subjects=("Ana",)))
        await store.add(_semantic("involving-ana", "a fact involving ana", involved=("Ana",)))
        await store.add(_semantic("about-tom", "a fact about tom ana", subjects=("Tom",)))
        await store.add(_semantic("about-nobody", "a fact ana", subjects=()))
        await store.add(_episode("an-episode", "an episode about ana"))

        either = await store.search("ana", limit=10, person="Ana")
        assert {one.id for one in either.records} == {"about-ana", "involving-ana"}
        subject = await store.search("ana", limit=10, person="Ana", as_subject=True)
        assert {one.id for one in subject.records} == {"about-ana"}
        assert not (await store.search("ana", limit=10, person="ana")).records

    async def test_the_person_filter_binds_before_the_cut(self, store: MemoryStore) -> None:
        """ADR-0345 §9:6, read under ADR-0128 §1: no memory failing it spends the budget.

        Many memories nearer the query than the one naming the person, none naming
        them, must not crowd it out of a one-record read.
        """
        for index in range(12):
            await store.add(_semantic(f"near-{index}", "flat lisbon tagus view"))
        await store.add(_semantic("named", "flat lisbon", subjects=("Ana",)))

        found = await store.search("flat lisbon tagus view", limit=1, person="Ana")

        assert [one.id for one in found.records] == ["named"]

    async def test_a_processing_records_understanding_survives_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        """ADR-0276 §7: the record carries its understanding as it carries every other field.

        Pinned in both states the exactly-one rule admits — a history of one version
        with the omission ``None``, and no history with an omission value — because an
        implementation that dropped either would not fail: the record's own validator
        would refuse the half it kept, so the loss would surface as a read error on a
        record that was written whole. The referent's ``id`` is pinned blank because
        §2 carries an episode address **exactly as stored**, and a store that
        normalised it would rewrite what the understanding pointed at.
        """
        understood = _activation_episode("understood")
        assert understood.processing_record is not None
        version = ActivationUnderstanding(
            version=1,
            recorded_at=_OCCURRED,
            producer=UnderstandingProducer.INTERPRETATION,
            meaning="the user asked for the exact input again",
            meaning_referents=(
                UnderstandingReferent(
                    kind="episode", id=" ", source="event", excerpt="exact", score=OWNERS_STAMPS
                ),
                # ADR-0353 §10:1: a running activation, by its episode id.
                UnderstandingReferent(
                    kind="running",
                    id="activation:act-r",
                    source="event",
                    excerpt="brief",
                    score=reach_score(None),
                ),
            ),
            # ADR-0353 §9:3: an unclear point, with its readings.
            unclear=(UnclearPoint(gap="which one", readings=("the first", "the second")),),
            grounding_dropped=1,
            score=reach_score(None),
        )
        record = understood.processing_record.model_copy(
            update={
                "understanding": (version,),
                "understanding_omitted": None,
                "understanding_elided": 2,
            }
        )
        await store.add(
            _with_its_parts(understood.model_copy(update={"processing_record": record}))
        )
        await store.add(_activation_episode("omitted"))

        got = await store.get("understood")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert got.processing_record.schema_version == 12
        assert got.processing_record.understanding == (version,)
        assert got.processing_record.understanding[0].meaning_referents[0].id == " "
        assert got.processing_record.understanding_omitted is None
        assert got.processing_record.understanding_elided == 2
        omitted = await store.get("omitted")
        assert isinstance(omitted, EpisodicMemory)
        assert omitted.processing_record is not None
        assert omitted.processing_record.understanding == ()
        assert omitted.processing_record.understanding_omitted is UnderstandingOmission.NOT_REACHED

    async def test_an_understandings_story_links_and_their_stage_survive_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        """ADR-0300 §12:1 under ADR-0280 §7:4: the shape the story links add, carried whole.

        The links are pinned in an order that is neither kind-sorted nor id-sorted,
        because §6:7 keeps proposal order, and beside a ``story_links`` entry due to
        ``story_links_unrecorded`` — the two enum members the change adds to the record.
        """
        linked = _activation_episode("linked")
        assert linked.processing_record is not None
        links = (
            StoryMember(kind=StoryMemberKind.STORY, id="story:b"),
            StoryMember(kind=StoryMemberKind.ACTIVATION, id="activation-a"),
            StoryMember(kind=StoryMemberKind.STORY, id="story:a"),
        )
        version = ActivationUnderstanding(
            version=1,
            recorded_at=_OCCURRED,
            producer=UnderstandingProducer.INTERPRETATION,
            meaning="the canoe is booked for the camping trip",
            story_links=links,
            score=reach_score(None),
        )
        entries = (
            StageEntry(
                stage=ControllerStage.STORY_LINKS,
                due=ControllerRule.STORY_LINKS_UNRECORDED,
                started_at=_STORE_NOW,
                ended_at=_OCCURRED,
                outcome=StageOutcome.FAILED,
            ),
            *ended_pass(_OCCURRED),
        )
        record = linked.processing_record.model_copy(
            update={"understanding": (version,), "understanding_omitted": None, "stages": entries}
        )
        await store.add(_with_its_parts(linked.model_copy(update={"processing_record": record})))

        got = await store.get("linked")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert got.processing_record.understanding[0].story_links == links
        assert got.processing_record.stages == entries

    async def test_what_an_understanding_continues_and_the_inputs_it_took_survive_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        """ADR-0349 §10:2, §10:7: the shapes one matter, one activation gives the record.

        An understanding version continuing two activations, in an order that is not
        sorted because the proposal's order is kept, beside one continuing none; and two
        inputs taken from one activation side by side, after one joined on the place, as
        an absorption appends every input the other held.
        """
        merged = _activation_episode("merged")
        assert merged.processing_record is not None
        place = ChannelIdentity(channel_type="conversation", instance_id="c-1")
        line = ChannelIdentity(channel_type="telegram", instance_id="line")
        versions = tuple(
            ActivationUnderstanding(
                version=number,
                recorded_at=_OCCURRED,
                producer=UnderstandingProducer.INTERPRETATION,
                meaning="make both bookings Sunday",
                continues=continues,
                score=reach_score(None),
            )
            for number, continues in ((1, ()), (2, ("act-web", "act-line")))
        )
        joined = tuple(
            JoinedInput(
                joined_at=_OCCURRED,
                channel=channel,
                messages=(
                    RecordedInputMessage(
                        text=text,
                        sent_at=_OCCURRED,
                        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                    ),
                ),
                taken_over_from=taken,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            )
            for channel, text, taken in (
                (place, "and for four", None),
                (place, "actually Sunday", "act-web"),
                (line, "at seven", "act-web"),
            )
        )
        record = merged.processing_record.model_copy(
            update={"understanding": versions, "understanding_omitted": None, "joined": joined}
        )
        await store.add(_with_its_parts(merged.model_copy(update={"processing_record": record})))

        got = await store.get("merged")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert [one.continues for one in got.processing_record.understanding] == [
            (),
            ("act-web", "act-line"),
        ]
        assert got.processing_record.joined == joined

    async def test_a_processing_records_stage_record_survives_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        """ADR-0280 §7: the record carries its stage record whole.

        Pinned on an activation whose entries end in exactly one ``end`` entry, with
        an elided count — because a store that dropped or reordered entries would not fail on
        write: the record's own validator would refuse what it read back, so the loss
        would surface as a read error on a record that was written whole.
        """
        channel = _activation_episode("channel")
        assert channel.processing_record is not None
        entries = (
            StageEntry(
                stage=ControllerStage.UNDERSTANDING,
                due=ControllerRule.NOT_UNDERSTOOD,
                started_at=_STORE_NOW,
                ended_at=_OCCURRED,
                outcome=StageOutcome.TIMED_OUT,
            ),
            *ended_pass(_OCCURRED, ControllerRule.STAGE_FAILED),
        )
        channel_record = channel.processing_record.model_copy(
            update={"stages": entries, "stages_elided": 2}
        )
        await store.add(channel.model_copy(update={"processing_record": channel_record}))

        got = await store.get("channel")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert (got.processing_record.stages, got.processing_record.stages_elided) == (entries, 2)

    async def test_a_processing_records_recall_result_survives_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        """ADR-0281 §6: the schema-4 record carries its recall result whole.

        The item's ``id`` is pinned with surrounding spaces because §6 carries a stored
        id **exactly as stored**, and its structured origin in full, because ADR-0189
        §1 has the projection shown to the owner carry it as the record held it.
        """
        channel = _activation_episode("recalled")
        assert channel.processing_record is not None
        recall = ActivationRecall(
            outcome=RecallOutcome.FOUND,
            cues=(RecallCue.ACTIVATION_INPUT,),
            items=(
                RecalledItem(
                    kind=MemoryKind.SEMANTIC,
                    id=" fact ",
                    excerpt="The campsite is booked.",
                    provenance=RecallProvenance.OUTSIDE,
                    standing=BeliefBand.ATTESTED,
                    rests_on_recorded_external_content=True,
                    attestation=Attestation(reported_by="calendar", reported_at=_OCCURRED),
                    found_by=(RecallCue.ACTIVATION_INPUT,),
                    score=OWNERS_STAMPS,
                ),
            ),
        )
        record = channel.processing_record.model_copy(update={"recall": recall})
        await store.add(_with_its_parts(channel.model_copy(update={"processing_record": record})))

        got = await store.get("recalled")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert got.processing_record.recall == recall
        assert got.processing_record.recall.items[0].id == " fact "

    async def test_a_recalled_episodes_stories_survive_the_round_trip(
        self, store: MemoryStore
    ) -> None:
        """ADR-0300 §12:1 under ADR-0280 §7:4: the shape ``RecalledItem.stories`` adds.

        The stories are pinned in an order that is not id-sorted, because §7:2 keeps the
        order the story store returned them in, and beside a semantic item carrying none.
        """
        channel = _activation_episode("recalled-stories")
        assert channel.processing_record is not None
        found_by = (RecallCue.ACTIVATION_INPUT,)
        recall = ActivationRecall(
            outcome=RecallOutcome.FOUND,
            cues=found_by,
            items=(
                RecalledItem(
                    kind=MemoryKind.EPISODIC,
                    id="activation:earlier",
                    excerpt="The canoe is booked for Sunday.",
                    provenance=RecallProvenance.USER,
                    standing=BeliefBand.DERIVED,
                    rests_on_recorded_external_content=False,
                    found_by=found_by,
                    score=OWNERS_STAMPS,
                    stories=("story:b", "story:a"),
                ),
                RecalledItem(
                    kind=MemoryKind.MEMORY,
                    id="fact",
                    excerpt="The campsite is booked.",
                    provenance=RecallProvenance.USER,
                    standing=BeliefBand.ASSERTED,
                    rests_on_recorded_external_content=False,
                    found_by=found_by,
                    score=OWNERS_STAMPS,
                ),
            ),
        )
        record = channel.processing_record.model_copy(update={"recall": recall})
        await store.add(_with_its_parts(channel.model_copy(update={"processing_record": record})))

        got = await store.get("recalled-stories")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert got.processing_record.recall == recall
        assert [item.stories for item in got.processing_record.recall.items] == [
            ("story:b", "story:a"),
            (),
        ]

    async def test_an_episodes_capture_survives_the_round_trip(self, store: MemoryStore) -> None:
        """ADR-0221 §12.5, on the contract rather than on one store.

        The suite's other two round-trip arms pin fields a *withholding* or a
        *deletion* reads; this pins one whose loss is silent in a different and
        worse way. ``capture`` is the one field on this record that is a fact about
        the world rather than about this system (§5): a store that dropped it would
        answer ``TEXT`` for a transcript, which is the value that says the material
        was *not* derived from speech. That is the wrong direction of the two,
        exactly as the disclosure stamp's is. (ADR-0221 §2's ``disposition`` was
        pinned here beside it until ADR-0284 §5:3 removed it from the episode.)

        It is pinned in both states — stated, and left at its default — for the
        reason the arms above pin both: an implementation that invented a value would
        be as wrong as one that dropped it, and only the second-state assertion
        catches it.
        """
        spoken = _episodic("spoken", "the user asked about the flights, aloud")
        await store.add(
            spoken.model_copy(
                update={
                    "capture": Capture(modality=Modality.SPEECH),
                    "outcome": "More records matched than I can show you here.",
                }
            )
        )
        await store.add(_episodic("legacy", "the user asked about the flights"))

        got = await store.get("spoken")
        assert isinstance(got, EpisodicMemory)
        assert got.capture == Capture(modality=Modality.SPEECH)
        assert got.outcome == "More records matched than I can show you here."
        plain = await store.get("legacy")
        assert isinstance(plain, EpisodicMemory)
        assert plain.capture == Capture()

    async def test_a_captured_reply_survives_the_round_trip_whole(self, store: MemoryStore) -> None:
        """ADR-0221 §11's test 1, on the contract rather than on one store.

        §1 gives ``outcome`` the composed reply and writes it **whole**: "No
        implementation, setting or later lane stores a prefix, a summary, an elision or
        any other lossy rendering of it there." Until that decision this field held one
        of sixteen constant phrases — short, single-line, and ASCII — so a backend that
        clipped at a length, collapsed newlines, or normalised whitespace could have
        conformed to every arm of this suite while corrupting every reply written after
        the flip.

        The value is therefore chosen to fail each of those separately: it is several
        hundred characters, it carries a blank line between paragraphs as well as a bare
        one inside a paragraph, and it ends on a character rather than on a boundary any
        truncator would pick. The assertion is byte equality, which is the only one a
        summariser and a clipper both fail.
        """
        reply = (
            "I would not book that flight, because the fare you quoted is a basic "
            "economy fare and your bag would cost more than the difference.\n"
            "\n"
            "Two things follow from that. The first is that the cheaper itinerary is "
            "only cheaper if you travel with a personal item alone, which you have not "
            "done on any of the last four trips.\n"
            "The second is that the return leg lands after the last train, so the "
            "saving is spent on the taxi and then some."
        )
        await store.add(
            _episodic("answered", "the user asked whether to book the flight").model_copy(
                update={"outcome": reply}
            )
        )

        got = await store.get("answered")
        assert isinstance(got, EpisodicMemory)
        assert got.outcome == reply

    async def test_add_overwrites_same_id_with_full_replacement(self, store: MemoryStore) -> None:
        # Upsert is a full replacement, not a merge: re-adding an id must leave no
        # trace of the previous record — not its content, not its subtype fields,
        # and not the columns a backend indexes *beside* the payload. Varying
        # `expires_at` and the validity window is what proves those columns are
        # rewritten and not merely the JSON blob: a store that rewrote only the
        # payload would keep the old retention deadline and closed window, and
        # `get` would then answer `None` for a record that is fully open.
        #
        # Same-kind, deliberately. The old form of this case proved the same thing
        # by re-adding at a *different* kind, which ADR-0108 §4 now refuses on every
        # upsert-capable door; the cross-kind collision has its own cases below.
        await store.add(
            _semantic(
                "1",
                "old semantic note",
                expires_at=_FAR_FUTURE,
                validity=Validity(valid_until=_FAR_FUTURE),
            )
        )
        replacement = _semantic("1", "new semantic note", last_updated=_LONG_AGO)
        await store.add(replacement)

        got = await store.get("1")
        assert got is not None
        # Every field but the store-authored stamp: ADR-0219 §1 puts `revision` on
        # the store rather than on the input, so a stored row never equals its input.
        assert _unstamped(got) == replacement
        assert got.expires_at is None  # the old deadline is gone, not merged
        assert got.validity.valid_until is None  # and so is the old window
        assert record_transaction_time(got) == _LONG_AGO

    async def test_add_at_a_different_kind_is_refused_and_changes_nothing(
        self, store: MemoryStore
    ) -> None:
        # ADR-0108 §4's backstop on `add`, the door whose default is the upsert. A
        # caller that means to install uses write_atomic/INSERT_IF_ABSENT (§1); this
        # is what catches the caller that wrongly reached for the upsert anyway, and
        # it is the one refusal that holds however wrong the declaration was.
        #
        # `MemoryStoreError` and not `MemoryStoreConflictError`: the latter's
        # documented remedy is "re-mint and retry", which does not answer a caller
        # that asked to overwrite something of a kind it did not expect.
        stored = _semantic("1", "the user drinks coffee")
        await store.add(stored)

        with pytest.raises(MemoryStoreError) as excinfo:
            await store.add(_episode("1", "prefers tea"))
        assert not isinstance(excinfo.value, MemoryStoreConflictError)

        assert _unstamped_or_none(await store.get("1")) == stored  # nothing was written

    async def test_add_at_a_different_kind_collides_on_physical_presence(
        self, store: MemoryStore
    ) -> None:
        # Presence is physical, in `INSERT_IF_ABSENT`'s sense (ADR-0046 §3, ADR-0108
        # §4): a record hidden from every read still occupies its id. A store that
        # judged this on read-visibility would let an unreadable-but-retained
        # record be silently replaced by one of another kind, which is the loss the
        # rule exists to prevent — and retained history is exactly what is least
        # recoverable.
        retired = _semantic("1", "coffee", validity=Validity(valid_until=_LONG_AGO))
        await store.add(retired)
        assert await store.get("1") is None  # invisible to reads, still stored

        with pytest.raises(MemoryStoreError) as excinfo:
            await store.add(_episode("1", "prefers tea"))
        assert not isinstance(excinfo.value, MemoryStoreConflictError)

        assert [_unstamped(r) for r in await store.export()] == [retired]  # unchanged

    async def test_upsert_at_a_different_kind_collides_on_physical_presence(
        self, store: MemoryStore
    ) -> None:
        # The same physical-presence rule on the *other* upsert-capable door. Its
        # own case rather than a parametrisation of the one above, because the two
        # doors reach the refusal by different routes and an implementation can get
        # one right and the other wrong — the divergence ADR-0046 §3 forbids,
        # arriving through a new rule.
        #
        # Window-closed, like the `add` case above and for the same reason
        # (ADR-0108 §5(a)): it is the only present-but-unreadable state `export`
        # still shows, so it is the only one that can witness "nothing is written"
        # alongside the refusal itself.
        retired = _semantic("1", "coffee", validity=Validity(valid_until=_LONG_AGO))
        await store.add(retired)
        assert await store.get("1") is None

        with pytest.raises(MemoryStoreError) as excinfo:
            await store.write_atomic(
                [MemoryWrite(record=_episode("1", "prefers tea"), mode=MemoryWriteMode.UPSERT)]
            )
        assert not isinstance(excinfo.value, MemoryStoreConflictError)

        assert [_unstamped(r) for r in await store.export()] == [retired]  # unchanged

    @pytest.mark.parametrize("through_batch", [False, True], ids=["add", "write_atomic"])
    async def test_an_expired_row_still_occupies_its_id_against_a_cross_kind_write(
        self, store: MemoryStore, through_batch: bool
    ) -> None:
        # The second invisibility axis. Expiry and a closed window hide a row from
        # reads for different reasons — retention (ADR-0007) and truth (ADR-0045 §6)
        # — and physical presence is meant to be blind to both, so both are
        # exercised on both doors.
        #
        # This case proves **occupancy only**, and deliberately does not stand in
        # for the two above: `export` drops an expired record entirely, so once the
        # write is refused there is no contract-visible way to look at the row at
        # all, and an implementation that damaged it and *then* raised would pass
        # here. That is precisely why ADR-0108 §5(a) names the window-closed record
        # for the nothing-was-written half rather than offering a choice.
        incoming = _episode("1", "prefers tea")
        await store.add(_semantic("1", "coffee", expires_at=_LONG_AGO))
        assert await store.get("1") is None
        write = (
            store.write_atomic([MemoryWrite(record=incoming, mode=MemoryWriteMode.UPSERT)])
            if through_batch
            else store.add(incoming)
        )

        with pytest.raises(MemoryStoreError) as excinfo:
            await write
        assert not isinstance(excinfo.value, MemoryStoreConflictError)

        # The refusal is itself the occupancy evidence: the store could only have
        # learned the stored kind by finding a row under that id, which is what a
        # read-visibility rule would have failed to do.

    async def test_search_finds_a_matching_record(self, store: MemoryStore) -> None:
        await store.add(_semantic("c", "the user likes coffee"))

        results = (await store.search("coffee")).records

        assert "c" in {r.id for r in results}

    async def test_search_filters_by_kind(self, store: MemoryStore) -> None:
        await store.add(_episode("e", "coffee episode"))
        await store.add(_semantic("p", "coffee memory"))

        results = (await store.search("coffee", kinds=[MemoryKind.MEMORY])).records

        assert [r.id for r in results] == ["p"]

    async def test_search_respects_limit(self, store: MemoryStore) -> None:
        for i in range(4):
            await store.add(_semantic(f"k{i}", "shared coffee keyword"))

        results = (await store.search("coffee", limit=2)).records

        assert len(results) <= 2

    async def test_a_record_the_ranking_cannot_score_is_answered_rather_than_raised(
        self, store: MemoryStore
    ) -> None:
        """A record offering the ranking nothing to match on does not break the read.

        Blank content is the one shape that means "nothing to rank this by" under
        every ranking a ``MemoryStore`` may use: a lexical store finds no term in
        it, and a vector store embeds it to a vector with no direction — under
        ``HashingEmbedder``, the literal zero vector, whose cosine distance is
        ``0/0``. sqlite-vec hands SQLite that ``NaN`` and SQLite renders it
        ``NULL``, which ``SqliteMemoryStore`` then subtracted from ``1.0``:
        ``TypeError``, not ``MemoryStoreError``, so not the class
        ``LoopEngine._retrieve`` and ``_supplement`` caught, and the turn aborted
        rather than degrading (#2355).

        What the contract can require of every implementation is only this: the
        read answers, the record that *does* match is in the answer, every score
        is a real number in ``[0, 1]``, and the order is by non-increasing score.
        **Whether the unscoreable record is itself returned is left open**, because
        the implementations legitimately differ: a lexical store admits a record
        only where a query term hits, while a vector store applies no similarity
        floor and serves every eligible row for any query at all (the reason
        ``_assert_indexed_from_the_content_it_carries`` cannot ask whether a row
        merely comes back). Pinning either answer here would make one of them
        non-conforming over a difference ADR-0128 decides nothing about.

        The eligible set is deliberately at the size the fault needs — two records
        against a ``limit`` of ten — because a vector store's KNN returns every
        eligible row when there is room for it.
        """
        await store.add(_semantic("blank", ""))
        await store.add(_semantic("match", "the user likes coffee"))

        found = await store.search("coffee", limit=10)

        assert "match" in {record.id for record in found.records}
        ranked = [record.relevance for record in found.records]
        assert all(score is not None for score in ranked)
        scores = [score for score in ranked if score is not None]
        assert all(0.0 <= score <= 1.0 for score in scores)
        assert scores == sorted(scores, reverse=True)

    async def test_empty_query_matches_nothing(self, store: MemoryStore) -> None:
        await store.add(_semantic("1", "some content"))

        assert (await store.search("   ")).records == ()

    async def test_non_positive_limit_matches_nothing(self, store: MemoryStore) -> None:
        await store.add(_semantic("1", "coffee"))

        assert (await store.search("coffee", limit=0)).records == ()
        assert (await store.search("coffee", limit=-1)).records == ()

    async def test_a_search_limit_wider_than_a_backing_store_can_bind_still_answers(
        self, store: MemoryStore
    ) -> None:
        """A ranking cut above any possible row count means "all of them", not an error.

        ``limit`` is a Python ``int`` and has no width, so ``2**63`` is a perfectly
        valid request. A backend that carries it into its query binds it as an
        integer parameter, and one that wide raises ``OverflowError`` out of the
        driver — neither ``ValueError`` nor ``MemoryStoreError``, so it leaves this
        seam's error boundary through a hole while every other clause here passes.

        **Clamped, where ``list_beliefs`` refuses — and this decides nothing, the
        ratified Protocol already did.** ``list_beliefs`` documents ``ValueError``
        outside ``[0, 2**63)`` and then names the exception in the same breath:
        that refusal "deliberately differs from ``search``, whose non-positive
        ``limit`` matches nothing: that limit is a ranking cut applied after a KNN
        and can neither invert into unboundedness nor reach a bind parameter".
        ``search``'s own ``Raises:`` documents no ``ValueError`` at all. So the
        contract as written already puts a wide positive ``limit`` on the served
        side of the line, and this pins that rather than adding to it.

        The clamp is where the mechanism catches up with the promise:
        ``SqliteMemoryStore._search_sync`` *does* carry ``limit`` into a bind
        parameter, as the KNN's ``k``, and clamps it to sqlite-vec's own ceiling —
        the lower of the two bounds, which subsumes the bind range (issue #115).
        Until now that was a property of one implementation and of nothing else
        (#679).
        """
        await store.add(_semantic("1", "coffee"))

        assert [record.id for record in (await store.search("coffee", limit=2**63)).records] == [
            "1"
        ]

    async def test_delete_removes_and_reports_existence(self, store: MemoryStore) -> None:
        await store.add(_semantic("1", "a fact"))

        assert await store.delete("1") is True
        assert await store.get("1") is None
        assert await store.delete("1") is False  # already gone

    async def test_clear_removes_all_and_returns_count(self, store: MemoryStore) -> None:
        await store.add(_semantic("1", "one"))
        await store.add(_semantic("2", "two"))

        assert await store.clear() == 2
        assert await store.get("1") is None
        assert await store.clear() == 0  # empty now

    async def test_export_returns_live_records_only(self, store: MemoryStore) -> None:
        await store.add(_semantic("live", "still valid"))
        await store.add(_semantic("dead", "gone", expires_at=_LONG_AGO))

        exported = await store.export()

        assert [r.id for r in exported] == ["live"]

    async def test_expired_records_are_hidden_from_get_and_search(self, store: MemoryStore) -> None:
        await store.add(_semantic("1", "coffee", expires_at=_LONG_AGO))

        assert await store.get("1") is None
        assert "1" not in {r.id for r in (await store.search("coffee")).records}

    async def test_purge_expired_removes_only_expired(self, store: MemoryStore) -> None:
        await store.add(_semantic("live", "keeps"))
        await store.add(_semantic("dead", "goes", expires_at=_LONG_AGO))

        assert await store.purge_expired() == 1
        assert await store.get("live") is not None
        assert await store.purge_expired() == 0  # nothing left

    # --- Validity window read obligations (ADR-0045 §6) -----------------------

    async def test_fully_open_window_is_live_everywhere(self, store: MemoryStore) -> None:
        # The default window (both ends None) preserves today's behaviour: the
        # record is returned by get, search, and export alike.
        await store.add(_semantic("open", "coffee", validity=Validity()))

        assert await store.get("open") is not None
        assert "open" in {r.id for r in (await store.search("coffee")).records}
        assert "open" in {r.id for r in await store.export()}

    async def test_window_closed_record_is_hidden_from_reads_but_kept_by_export(
        self, store: MemoryStore
    ) -> None:
        # A retired belief (closed valid_until) leaves the read path but is
        # retained: export is a data-rights obligation and must still return it.
        await store.add(_semantic("closed", "coffee", validity=Validity(valid_until=_LONG_AGO)))

        assert await store.get("closed") is None
        assert "closed" not in {r.id for r in (await store.search("coffee")).records}
        assert "closed" in {r.id for r in await store.export()}

    async def test_not_yet_valid_record_is_hidden_from_reads_but_kept_by_export(
        self, store: MemoryStore
    ) -> None:
        # The valid_from end is enforced too, not assumed away: a record that is
        # not yet live is off the read path, yet still retained for export.
        await store.add(_semantic("future", "coffee", validity=Validity(valid_from=_FAR_FUTURE)))

        assert await store.get("future") is None
        assert "future" not in {r.id for r in (await store.search("coffee")).records}
        assert "future" in {r.id for r in await store.export()}

    async def test_expired_wins_over_a_closed_window_in_export(self, store: MemoryStore) -> None:
        # The two axes are orthogonal but retention wins: a record that is both
        # window-closed *and* expired is excluded from export, not kept as history.
        # export keeps closed-window records only while they are still retained.
        await store.add(
            _semantic(
                "gone",
                "coffee",
                expires_at=_LONG_AGO,
                validity=Validity(valid_until=_LONG_AGO),
            )
        )

        assert await store.get("gone") is None
        assert "gone" not in {r.id for r in await store.export()}  # retention beats history

    async def test_valid_until_boundary_is_half_open(
        self, store: MemoryStore, now: datetime
    ) -> None:
        # [from, until): at valid_until the record is already retired; strictly
        # before it, it is still live. Both get and search agree.
        await store.add(_semantic("at_until", "coffee alpha", validity=Validity(valid_until=now)))
        await store.add(
            _semantic("before_until", "coffee beta", validity=Validity(valid_until=now + _ONE_HOUR))
        )

        assert await store.get("at_until") is None
        assert await store.get("before_until") is not None
        found = {r.id for r in (await store.search("coffee")).records}
        assert "at_until" not in found
        assert "before_until" in found

    async def test_valid_from_boundary_is_half_open(
        self, store: MemoryStore, now: datetime
    ) -> None:
        # [from, until), all three cases for the valid_from end: strictly before
        # now is already live, at now is live, strictly after now is not yet live.
        # Both get and search agree on each.
        await store.add(
            _semantic("before_from", "coffee beta", validity=Validity(valid_from=now - _ONE_HOUR))
        )
        await store.add(_semantic("at_from", "coffee gamma", validity=Validity(valid_from=now)))
        await store.add(
            _semantic("after_from", "coffee delta", validity=Validity(valid_from=now + _ONE_HOUR))
        )

        assert await store.get("before_from") is not None
        assert await store.get("at_from") is not None
        assert await store.get("after_from") is None
        found = {r.id for r in (await store.search("coffee")).records}
        assert "before_from" in found
        assert "at_from" in found
        assert "after_from" not in found

    async def test_stored_records_cannot_be_mutated_by_the_caller(self, store: MemoryStore) -> None:
        """Immutability subsumes post-call aliasing isolation (ADR-0068).

        The property the old aliasing case protected — a handed-out copy cannot
        reach stored state — is now guaranteed by the record graph being frozen:
        there is no mutation to isolate against, because none is representable.
        Both mutations below (the object the caller passed to ``add``, and one a
        read handed back) raise on a validly-constructed record, so the caller can
        neither retire nor revive a stored record by editing the nested
        ``Validity``.
        """
        original = _semantic("iso", "coffee", validity=Validity(valid_until=_FAR_FUTURE))
        await store.add(original)

        with pytest.raises(ValidationError):
            original.validity.valid_until = _LONG_AGO  # the caller's own object is frozen
        assert await store.get("iso") is not None  # stored copy is still live

        got = await store.get("iso")
        assert got is not None
        with pytest.raises(ValidationError):
            got.validity.valid_until = _LONG_AGO  # a returned object is frozen too
        assert await store.get("iso") is not None  # stored copy is still live

    async def test_search_judges_every_record_against_one_clock_reading(
        self, store_factory: StoreFactory
    ) -> None:
        # A single search must use one "now" for all candidates, not re-read an
        # advancing clock per record — otherwise a boundary record's fate depends
        # on iteration order, and implementations of the Protocol diverge.
        step = timedelta(hours=1)
        state = {"now": _STORE_NOW}

        def advancing() -> datetime:
            reading = state["now"]
            state["now"] = reading + step
            return reading

        store = store_factory(advancing)
        # All fall due after the first reading but before later ones, so a
        # per-record advancing clock would retire the later-iterated ones.
        deadline = _STORE_NOW + step // 2
        for i in range(3):
            await store.add(_semantic(f"c{i}", "coffee", validity=Validity(valid_until=deadline)))

        results = (await store.search("coffee")).records

        assert {r.id for r in results} == {"c0", "c1", "c2"}

    # --- the batch read: get_many (ADR-0086 §6) -------------------------------
    # One case per obligation. The suite asserts the **observable snapshot** and
    # stops there, deliberately: a conforming store may answer in one remote
    # request, one statement or one in-memory snapshot, so it has no per-chunk
    # boundary a portable test could inject a mutation at, and a case that raced a
    # writer against an in-flight call would be nondeterministic where it was not
    # simply testing SQLite. Demanding that boundary would also make one store's
    # chunking a universal obligation — the mechanism §6 says the contract is
    # explicitly *not*. ``SqliteMemoryStore``'s own suite carries the interleaving
    # case, where both the chunk boundary and the competing writer are controllable
    # and the result is deterministic (ADR-0086 §8).

    async def test_get_many_never_disagrees_with_get(self, store: MemoryStore) -> None:
        """The whole of §6's first obligation, over every read-time outcome.

        Asserted as an **equality against ``get``** rather than against a
        hand-written expectation, so the case cannot drift from the predicate it is
        about: whatever ``get`` decides for an id, ``get_many`` decides the same,
        and an id ``get`` answers ``None`` for is *omitted* rather than mapped to
        ``None``. All four outcomes a caller can reach are in the one call —
        readable, absent, expired, window-closed and not-yet-open — because a store
        that applied only some of its filters to the batch would pass a case that
        used one of them.
        """
        await store.add(_semantic("live", "alpha"))
        await store.add(_semantic("gone", "alpha", expires_at=_LONG_AGO))
        await store.add(_semantic("retired", "alpha", validity=Validity(valid_until=_LONG_AGO)))
        await store.add(_semantic("early", "alpha", validity=Validity(valid_from=_FAR_FUTURE)))
        asked = ["live", "gone", "retired", "early", "never-stored"]

        batch = await store.get_many(asked)

        singles = {}
        for record_id in asked:
            single = await store.get(record_id)
            if single is not None:
                singles[record_id] = single
        assert set(batch) == set(singles), (
            "get_many and get disagree about which ids are readable, so two reads of "
            "the same store answer differently about a record's liveness"
        )
        assert set(batch) == {"live"}, "the fixtures did not exercise every read-time outcome"
        assert batch["live"].id == "live"
        # An omission, never a `None` value: the mapping has no key at all for the
        # four ids `get` answered `None` for.
        assert all(value is not None for value in batch.values())

    async def test_get_many_of_nothing_is_an_empty_mapping(self, store: MemoryStore) -> None:
        """Asking for nothing is a question with an answer (§6).

        The same words ``list_beliefs``' ``limit=0`` and ``write_atomic``'s empty
        batch already use. Seeded first, so an implementation that ignored its
        argument and returned everything would fail rather than return ``{}`` for
        an empty store either way.
        """
        await store.add(_semantic("stored", "alpha"))

        assert await store.get_many([]) == {}

    async def test_get_many_collapses_duplicate_ids(self, store: MemoryStore) -> None:
        """A mapping, so duplicates collapse and never multiply the result (§6).

        The count is what carries this: a mapping cannot hold one key twice, so the
        assertion that would fail on a store returning a positional result is the
        one about *length* relative to the argument's.
        """
        await store.add(_semantic("dup", "alpha"))
        await store.add(_semantic("other", "alpha"))

        batch = await store.get_many(["dup", "dup", "other", "dup"])

        assert set(batch) == {"dup", "other"}
        assert len(batch) < len(["dup", "dup", "other", "dup"])

    async def test_get_many_returns_detached_snapshots(self, store: MemoryStore) -> None:
        """Records are detached snapshots, like every other ``MemoryStore`` read (§6).

        Frozen under ADR-0068, so the property is asserted the way
        ``test_stored_records_cannot_be_mutated_by_the_caller`` asserts it for
        ``get``: the returned object refuses mutation, and the stored record is
        unaffected either way.
        """
        await store.add(_semantic("snap", "alpha", validity=Validity(valid_until=_FAR_FUTURE)))

        batch = await store.get_many(["snap"])

        with pytest.raises(ValidationError):
            batch["snap"].validity.valid_until = _LONG_AGO
        assert await store.get("snap") is not None

    async def test_get_many_judges_every_id_against_one_clock_reading(
        self, store_factory: StoreFactory
    ) -> None:
        """§6's snapshot clause, on the axis a portable test can reach.

        The point of the batch: resolving *k* citations through *k* ``get``s judges
        them against *k* instants, so one can expire mid-resolution and a belief's
        rendered count disagree with its own tombstones. Every record here falls due
        after the first reading and before the second, so a store re-reading an
        advancing clock per id retires everything after the first and this fails —
        which is exactly the loop-of-singles implementation §6 forbids, seen from
        outside. The clause about the *stored state* is the other half of the same
        snapshot and is pinned where a chunk boundary exists to interleave at
        (``tests/memory/test_sqlite_store.py``, ADR-0086 §8).
        """
        step = timedelta(hours=1)
        state = {"now": _STORE_NOW}

        def advancing() -> datetime:
            reading = state["now"]
            state["now"] = reading + step
            return reading

        store = store_factory(advancing)
        deadline = _STORE_NOW + step // 2
        wanted = [f"b{i}" for i in range(3)]
        for record_id in wanted:
            await store.add(_semantic(record_id, "alpha", validity=Validity(valid_until=deadline)))

        batch = await store.get_many(wanted)

        assert set(batch) == set(wanted), (
            "the batch judged its ids against more than one instant, so two entries "
            "in one result disagree about when 'now' was"
        )

    # --- the history read: get_history (ADR-0342 §2-§4) ----------------------
    # One case per clause, as the batch read's are above. The **equality against
    # ``export``** is the case §3:1 turns on, written the way ``get_many``'s
    # equality against ``get`` is: over every row of §3's table in one call, so a
    # store applying only some of ``export``'s predicate to the batch fails it. The
    # snapshot is asserted on the clock axis alone, for the reason the batch read's
    # comment gives; ``SqliteMemoryStore``'s own suite carries the chunk boundary.

    async def test_get_history_returns_every_held_memory_whatever_its_status(
        self, store: MemoryStore
    ) -> None:
        """ADR-0342 §2:1 and §2:2: current, ended and wrong alike, each whole as stored.

        The window is varied as well as the status, because §3's first row returns a
        memory "its window open or closed": a current memory whose window has closed
        and one not yet open are both held, and both come back. Compared whole, so a
        store returning a projection, or dropping the operations log that carries
        the successor, fails rather than passing on the ids.
        """
        held_records = (
            _semantic("current", "held now"),
            _retired(
                "ended", "held until it was replaced", MemoryOperationKind.END, successor="current"
            ),
            _retired("wrong", "never true", MemoryOperationKind.MARK_WRONG),
            _semantic("closed", "its window closed", validity=Validity(valid_until=_LONG_AGO)),
            _semantic("early", "not yet open", validity=Validity(valid_from=_FAR_FUTURE)),
        )
        for record in held_records:
            await store.add(record)

        held = await store.get_history([record.id for record in held_records])

        assert {record_id: _unstamped(record) for record_id, record in held.items()} == {
            record.id: record for record in held_records
        }
        assert held["ended"].status is MemoryStatus.ENDED
        assert held["ended"].operations[-1].successor == "current"
        assert held["wrong"].status is MemoryStatus.WRONG
        assert all(record.revision > 0 for record in held.values())

    async def test_get_history_answers_what_export_carries_at_every_id(
        self, store: MemoryStore
    ) -> None:
        """ADR-0342 §3:1 and §3:2, over every row of §3's table in one call.

        Asserted as an **equality against ``export``**, so the case cannot drift
        from the predicate it is about: whatever ``export`` carries as a memory at an
        id, the history read returns, revision and all, and an id at which it
        carries none is *omitted* — never an error, never a ``None`` value. Expired
        (a retired memory among them, since retention wins over history), forgotten,
        an episode and an id never stored are all in the call beside the five held
        memories, because a store that left out only some of them would pass a case
        that used one.
        """
        await store.add(_semantic("current", "held now"))
        await store.add(_retired("ended", "held once", MemoryOperationKind.END))
        await store.add(_retired("wrong", "never true", MemoryOperationKind.MARK_WRONG))
        await store.add(_semantic("closed", "closed", validity=Validity(valid_until=_LONG_AGO)))
        await store.add(_semantic("early", "not yet", validity=Validity(valid_from=_FAR_FUTURE)))
        await store.add(_semantic("expired", "promised away", expires_at=_LONG_AGO))
        await store.add(
            _retired("ended-expired", "both", MemoryOperationKind.END, expires_at=_LONG_AGO)
        )
        await store.add(_semantic("forgotten", "erased"))
        assert await store.delete("forgotten") is True
        await store.add(_episode("episode"))
        asked = [
            "current",
            "ended",
            "wrong",
            "closed",
            "early",
            "expired",
            "ended-expired",
            "forgotten",
            "episode",
            "never-stored",
        ]

        held = await store.get_history(asked)

        exported = {
            record.id: record
            for record in await store.export()
            if record.id in asked and isinstance(record, Memory)
        }
        assert held == exported, (
            "the history read and export disagree about what the store holds at an id"
        )
        assert set(held) == {"current", "ended", "wrong", "closed", "early"}, (
            "the fixtures did not exercise every row of ADR-0342 §3's table"
        )
        assert all(value is not None for value in held.values())

    async def test_get_history_returns_the_record_get_returns(self, store: MemoryStore) -> None:
        """ADR-0342 §3:3: where ``get`` returns a memory, the history read returns it too.

        The same record, compared whole and stamp included, so a store answering the
        history read from a second copy of a row — or overlaying a different
        revision on one path — fails. The retired memory beside it is the case ``get``
        answers ``None`` for, so the clause is not satisfied by a read that agreed
        with ``get`` because it *was* ``get``.
        """
        await store.add(_semantic("current", "held now"))
        await store.add(_retired("ended", "held once", MemoryOperationKind.END))

        held = await store.get_history(["current", "ended"])

        assert held["current"] == await store.get("current")
        assert await store.get("ended") is None
        assert "ended" in held

    async def test_get_history_omits_an_episode_that_get_many_returns(
        self, store: MemoryStore
    ) -> None:
        """ADR-0342 §3's table: an episode is omitted, though the store holds it.

        ``get_many`` resolving the same id is what makes the omission the history
        read's own: the episode is live and held, and the batch read answers for it,
        so a history read that returned it was reading episodes rather than failing
        to find one.
        """
        await store.add(_episode("episode"))
        await store.add(_semantic("current", "held now"))

        assert set(await store.get_many(["episode", "current"])) == {"episode", "current"}
        assert set(await store.get_history(["episode", "current"])) == {"current"}

    async def test_get_history_of_nothing_is_an_empty_mapping(self, store: MemoryStore) -> None:
        """ADR-0342 §2:4: an empty sequence returns an empty mapping, as ``get_many``'s does.

        Seeded first, so an implementation that ignored its argument and returned
        every memory it holds would fail rather than return ``{}`` either way.
        """
        await store.add(_retired("ended", "held once", MemoryOperationKind.END))

        assert await store.get_history([]) == {}

    async def test_get_history_collapses_duplicate_ids(self, store: MemoryStore) -> None:
        """ADR-0342 §2:4: a mapping, so duplicates collapse and never multiply the result."""
        await store.add(_retired("dup", "held once", MemoryOperationKind.END))
        await store.add(_semantic("other", "held now"))

        held = await store.get_history(["dup", "dup", "other", "dup"])

        assert set(held) == {"dup", "other"}
        assert len(held) < len(["dup", "dup", "other", "dup"])

    async def test_get_history_returns_detached_snapshots(self, store: MemoryStore) -> None:
        """Records are detached snapshots, like every other ``MemoryStore`` read.

        Frozen under ADR-0068, so asserted as the batch read's case asserts it: the
        returned object refuses mutation, and the stored record is unaffected.
        """
        await store.add(_retired("snap", "held once", MemoryOperationKind.END))

        held = await store.get_history(["snap"])

        with pytest.raises(ValidationError):
            held["snap"].validity.valid_until = _FAR_FUTURE
        assert await store.get("snap") is None

    async def test_get_history_judges_every_id_against_one_clock_reading(
        self, store_factory: StoreFactory
    ) -> None:
        """ADR-0342 §2:3: one call is one snapshot, on the axis a portable test reaches.

        The history read's clock decides retention alone, so the deadline is an
        ``expires_at``: every record falls due after the first reading and before
        the second, and a store re-reading an advancing clock per id would omit
        every one after the first. Retired memories, so the window cannot be what
        keeps them in or out.
        """
        step = timedelta(hours=1)
        state = {"now": _STORE_NOW}

        def advancing() -> datetime:
            reading = state["now"]
            state["now"] = reading + step
            return reading

        store = store_factory(advancing)
        deadline = _STORE_NOW + step // 2
        wanted = [f"h{i}" for i in range(3)]
        for record_id in wanted:
            await store.add(
                _retired(record_id, "held once", MemoryOperationKind.END, expires_at=deadline)
            )

        held = await store.get_history(wanted)

        assert set(held) == set(wanted), (
            "the history read judged its ids against more than one instant, so two "
            "entries in one result disagree about when 'now' was"
        )

    async def test_get_history_follows_no_chain(self, store: MemoryStore) -> None:
        """ADR-0342 §4:2: the memory at each id given, and a successor only where asked.

        The retired memory names its successor, which is current and held, so a
        store that followed the link — to the chain's end or one hop — would add it
        to the answer.
        """
        await store.add(
            _retired("old", "held until replaced", MemoryOperationKind.END, successor="new")
        )
        await store.add(_semantic("new", "held now"))

        assert set(await store.get_history(["old"])) == {"old"}
        assert set(await store.get_history(["old", "new"])) == {"old", "new"}

    async def test_the_live_reads_stay_live_only_for_a_retired_memory(
        self, store: MemoryStore
    ) -> None:
        """ADR-0342 §4:3: ``get``, ``get_many``, ``search`` and ``list_beliefs`` stay live.

        An ended and a wrong memory, worded so ``search`` would reach them, are
        returned by the history read and by none of the four live reads. A store
        that answered the history read by widening a live read's predicate, rather
        than by a read of its own, would leak them here.
        """
        await store.add(_retired("ended", "distinctive coffee, ended", MemoryOperationKind.END))
        await store.add(
            _retired("wrong", "distinctive coffee, wrong", MemoryOperationKind.MARK_WRONG)
        )
        await store.add(_semantic("current", "distinctive coffee, current"))
        retired = {"ended", "wrong"}

        assert set(await store.get_history(["ended", "wrong"])) == retired
        assert await store.get("ended") is None
        assert await store.get("wrong") is None
        assert set(await store.get_many(["ended", "wrong", "current"])) == {"current"}
        found = {record.id for record in (await store.search("distinctive coffee")).records}
        assert found == {"current"}
        assert {record.id for record in await store.list_beliefs()} == {"current"}

    async def test_a_retired_memory_is_written_at_the_revision_the_history_read_returned(
        self, store: MemoryStore
    ) -> None:
        """ADR-0342 §2:2 and ADR-0328 §5:4: the read's revision is the stored one.

        The observer's pin pass adds a support to a retired memory conditionally on
        the revision the history read returned (ADR-0342 §5:6). So a conditional
        write carrying that revision lands, and the record the history read returns
        afterwards is the one written, under a new stamp.
        """
        await store.add(_retired("ended", "held once", MemoryOperationKind.END))
        read = (await store.get_history(["ended"]))["ended"]
        pinned = said_support("activation:pinned", when=_REVISED, added_at=_REVISED)
        confirm = MemoryOperation(
            kind=MemoryOperationKind.ADD_SUPPORT,
            cites=pinned.points_at,
            at=_REVISED,
            by=pinned.added_by,
        )
        dumped = read.model_dump()
        dumped["supports"] = [*dumped["supports"], pinned.model_dump()]
        dumped["operations"] = [*dumped["operations"], confirm.model_dump()]
        written = Memory.model_validate(dumped)

        await store.write_atomic(
            [
                MemoryWrite(
                    record=written,
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=read.revision,
                )
            ]
        )

        after = (await store.get_history(["ended"]))["ended"]
        assert after.revision != read.revision
        assert after.status is MemoryStatus.ENDED
        assert _unstamped(after) == _unstamped(written)

    async def corrupt_stored_record(self, store: MemoryStore, record_id: str) -> bool:
        """Make the record stored at ``record_id`` undecodable, where this store can.

        Overridden by a store that keeps records in an encoding a row can be corrupt
        in, which is the case ADR-0342 §2:5's second limb names. A store holding
        validated objects has no such state to reach, so the default declines and
        the case that takes this hook skips: it is an obligation the suite declares
        optional, never one a binding opts itself out of.

        Returns:
            Whether the record was corrupted.
        """
        del store, record_id
        return False

    @pytest.mark.optional_obligation
    async def test_get_history_reports_a_corrupt_record_as_a_store_error(
        self, store: MemoryStore
    ) -> None:
        """ADR-0342 §2:5: a corrupt stored record raises ``MemoryStoreError``.

        The corrupt record is a retired one, which no live read decodes — so this is
        the read that first meets it, and it must say so rather than omit it or leak
        the decoder's own exception.
        """
        await store.add(_retired("ended", "held once", MemoryOperationKind.END))
        await store.add(_semantic("sound", "held now"))
        if not await self.corrupt_stored_record(store, "ended"):
            pytest.skip("this store holds validated records, so none can be corrupt")

        with pytest.raises(MemoryStoreError):
            await store.get_history(["ended", "sound"])

    async def test_a_memory_over_any_label_bound_stays_readable(self, store: MemoryStore) -> None:
        """ADR-0345 §7:3's bounds are the writer's, never the store's or the type's.

        A memory carrying more labels than a composition root admits, or longer ones,
        written at a higher bound or imported, decodes and reads by every read: a store
        that refused it would refuse a record for a reason its owner cannot see.
        """
        labels = tuple(
            SituationLabel(
                text=f"label {index:03d} " + "x" * 120,
                added_at=_REVISED,
                added_by=MemoryWriterName.MIGRATION,
            )
            for index in range(40)
        )
        imported = _semantic("imported", "a belief carrying more labels than we would write")

        await store.add(imported.model_copy(update={"labels": labels}))

        got = await store.get("imported")
        assert isinstance(got, Memory)
        assert got.labels == labels
        assert set(await store.get_many(["imported"])) == {"imported"}
        assert set(await store.get_history(["imported"])) == {"imported"}
        assert "imported" in {record.id for record in await store.list_beliefs()}
        assert "imported" in {record.id for record in await store.export()}
        assert "imported" in {record.id for record in (await store.search("labels")).records}

    # --- every eligibility predicate binds before the cut (ADR-0128 §1) --------
    # ADR-0128 §5's first normative clause: one crowding case per predicate §1
    # moves, each seeding enough **nearer ineligible** records to exhaust any
    # plausible candidate budget and asserting that the eligible records come back
    # in full. The clause also names what a suite naturally writes instead — "a
    # case asserting only that no ineligible record is returned is satisfied by
    # returning nothing and does not test §1" — so every case here asserts the
    # eligible records *arrive*, and treats their absence as the failure.
    #
    # This is ADR-0113 §7's lesson generalised. The band case below was written in
    # the form that bites because a balanced fixture certifies a store that
    # implements nothing; the same is true of each axis §1 adds, and for the same
    # reason: with a handful of records per axis nothing floods, the candidate
    # budget is never exhausted, and a post-cut filter passes.

    @pytest.mark.parametrize(
        "ineligible",
        [
            pytest.param(
                lambda index: _episode(f"flood-{index}", "coffee"),
                id="kind",
            ),
            pytest.param(
                lambda index: _semantic(f"flood-{index}", "coffee", expires_at=_LONG_AGO),
                id="retention",
            ),
            pytest.param(
                lambda index: _semantic(
                    f"flood-{index}", "coffee", validity=Validity(valid_until=_LONG_AGO)
                ),
                id="window-closed",
            ),
            pytest.param(
                lambda index: _semantic(
                    f"flood-{index}", "coffee", validity=Validity(valid_from=_FAR_FUTURE)
                ),
                id="window-not-yet-open",
            ),
        ],
    )
    async def test_search_binds_every_eligibility_predicate_before_the_ranking_cut(
        self, store: MemoryStore, ineligible: Callable[[int], MemoryRecord]
    ) -> None:
        """ADR-0128 §1, once per axis it moves — the clause #457 is the report of.

        Forty nearer ineligible records and three eligible ones, at ``limit=2``. A
        store applying the predicate *after* its ranking cut spends its whole
        candidate budget on the flood and serves **none** of the three, while every
        one of them is live and matches the filter. That is the failure ADR-0113's
        spike measured on the band axis (zero of four assertions at a 49x skew) and
        #799 measured on the window axis as a threshold; §1's ground for moving all
        four is that the mechanism is identical.

        The arithmetic, stated because the fixture size is load-bearing: the flood
        is 40, an order of magnitude past ``limit``, which survives any candidate
        margin an implementation might keep without the suite reaching for a
        constant belonging to one of them.

        **The window axis is the one the system manufactures for itself**, which is
        why both its ends are here rather than only the hot one: every
        ``SUPERSEDE`` leaves a window-closed record beside the live record that
        replaced it (ADR-0045 §4/§6) and ADR-0110 §3 adds a second producer, both
        topically concentrated by construction — so the topic the user has
        corrected most is the topic whose retrieval fails first.
        """
        for index in range(40):
            await store.add(ineligible(index))
        for index in range(3):
            await store.add(_semantic(f"mine-{index}", "coffee please"))

        found = await store.search("coffee", limit=2, kinds=[MemoryKind.MEMORY])

        assert found.records, (
            "a search returned none of the eligible records while every one of them "
            "is live and matches the call's filters — the predicate bound after the "
            "ranking cut and the flood spent the candidate budget (ADR-0128 §1)"
        )
        assert len(found.records) == 2, "two eligible records were asked for and three exist"
        assert {record.id for record in found.records} <= {"mine-0", "mine-1", "mine-2"}

    async def test_a_window_boundary_holds_under_crowding(
        self, store: MemoryStore, now: datetime
    ) -> None:
        """ADR-0045 §6's boundaries, re-asserted through a fixture that crowds.

        ADR-0128 §5 requires exactly this: the boundary cases each window end
        already owes, but taken over a crowded candidate set rather than a balanced
        one. The balanced cases above prove the comparison is half-open; this one
        proves the comparison is *reached* — a store that binds the window after its
        cut answers both boundary questions correctly about records it never
        returns, and passes every balanced case while serving nothing here.

        All three boundary records sit behind forty nearer window-closed neighbours,
        which is the shape a well-corrected topic actually has.
        """
        for index in range(40):
            await store.add(
                _semantic(f"flood-{index}", "coffee", validity=Validity(valid_until=_LONG_AGO))
            )
        await store.add(_semantic("at_until", "coffee please", validity=Validity(valid_until=now)))
        await store.add(_semantic("at_from", "coffee please", validity=Validity(valid_from=now)))
        await store.add(
            _semantic(
                "after_from", "coffee please", validity=Validity(valid_from=now + _ONE_MINUTE)
            )
        )

        found = {record.id for record in (await store.search("coffee", limit=10)).records}

        assert "at_from" in found, "at valid_from the record is live, and crowding cannot hide it"
        assert "at_until" not in found  # [from, until): at valid_until it is retired
        assert "after_from" not in found  # and not yet open before valid_from

    # --- the under-service signal: search(...).capped (ADR-0128 §2) ------------
    # ADR-0128 §5's second normative clause. Two cases bind on **every**
    # implementation and two more only on one that has a candidate ceiling, where
    # the §5 clause is explicit that a store without one **skips** them rather than
    # faking an input it cannot construct. Those two carry
    # ``optional_obligation``, which is this corpus's own name for exactly that: an
    # obligation a conforming implementation may bow out of, declared by the suite
    # and never by the binding class, so a store cannot opt itself out of the pair.
    #
    # `capped` certifies in one direction: `False` is the claim that a short result
    # is the whole eligible set, `True` is the absence of any claim. So the cases
    # that matter are the ones where a wrong implementation would say `False` — and
    # the full-page pair is where an earlier draft of §2 was unsatisfiable, because
    # it read `capped` as a statement about how much of the store was examined
    # rather than as a warning attached to a short answer.

    @pytest.fixture
    def candidate_ceiling(self) -> int | None:
        """The store-under-test's own candidate ceiling, or ``None`` if it has none.

        A subclass whose implementation caps the candidates it considers — a KNN
        ``k``, a page the backend will not exceed — overrides this with that number,
        and the two ceiling cases below run against it. Left ``None``, they skip:
        ADR-0128 §5 requires that rather than a fake, because neither input is
        constructible against a store with no ceiling and a case that manufactured
        one would be testing the manufacture.

        ``InMemoryMemoryStore`` and ``FakeMemoryStore`` have no KNN and so no
        ceiling; ``SqliteMemoryStore`` has sqlite-vec's ``k`` cap.
        """
        return None

    async def test_capped_is_false_on_a_short_result_over_an_exhausted_eligible_set(
        self, store: MemoryStore
    ) -> None:
        """ADR-0128 §2's first clause: ``False`` on a short result is a certification.

        Two eligible records and a ``limit`` of ten. The result is short because the
        store holds nothing more, which is exactly the state ``capped=False``
        promises a caller may act on — and the state that, before this contract,
        was indistinguishable from a truncated read (#457).
        """
        await store.add(_semantic("1", "coffee alpha"))
        await store.add(_semantic("2", "coffee beta"))

        found = await store.search("coffee", limit=10)

        assert {record.id for record in found.records} == {"1", "2"}
        assert len(found.records) < 10  # short, which is what makes `capped` mean anything
        assert found.capped is False

    async def test_capped_is_false_on_an_ordinary_full_page(self, store: MemoryStore) -> None:
        """ADR-0128 §2's third clause: a full page is outside the question entirely.

        Four eligible records and a ``limit`` of two. The caller got what it asked
        for, so it is not being under-served and there is no warning to attach —
        and the page certifies **nothing** about what lies below the cut, which §1's
        second clause states in terms.
        """
        for index in range(4):
            await store.add(_semantic(f"k{index}", "coffee"))

        found = await store.search("coffee", limit=2)

        assert len(found.records) == 2
        assert found.capped is False

    @pytest.mark.optional_obligation
    async def test_capped_is_false_on_a_full_page_from_an_eligible_set_past_the_ceiling(
        self, store: MemoryStore, candidate_ceiling: int | None
    ) -> None:
        """ADR-0128 §2's third clause where it actually bites — the unsatisfiable case.

        An eligible set larger than the store's candidate ceiling, and a ``limit``
        exactly at that ceiling. The page comes back full **without** the store
        having considered every eligible record, and ``capped`` is ``False``.

        This is the case an earlier draft of §2 could not satisfy: it demanded
        ``False`` on every full page and, beside it, ``False`` only where the store
        "considered every record eligible under the call's filters", and no
        implementation could do both here. The correction is the substance of the
        field — ``capped`` is not a statement about how much of the store was
        examined, it is a statement about whether a **short** result may be trusted
        as complete. A store that conflated the two fails exactly here.
        """
        if candidate_ceiling is None:
            pytest.skip("this store has no candidate ceiling, so neither input is constructible")
        await _seed_past(store, candidate_ceiling)

        found = await store.search("coffee", limit=candidate_ceiling)

        assert len(found.records) == candidate_ceiling  # a full page
        assert found.capped is False

    @pytest.mark.optional_obligation
    async def test_capped_is_true_where_the_ceiling_bound_the_read(
        self, store: MemoryStore, candidate_ceiling: int | None
    ) -> None:
        """ADR-0128 §2's second and fourth clauses: the one state that reports ``True``.

        A ``limit`` above the store's candidate ceiling over an eligible set that
        also exceeds it. The result is short of ``limit`` and the store cannot
        certify it, because the rows it would have to reason about are rows it
        deliberately never fetched — so it reports ``True``, which is a refusal to
        certify and never a claim that more exists.
        """
        if candidate_ceiling is None:
            pytest.skip("this store has no candidate ceiling, so neither input is constructible")
        await _seed_past(store, candidate_ceiling)

        found = await store.search("coffee", limit=candidate_ceiling + 1)

        assert len(found.records) < candidate_ceiling + 1  # short of what was asked for
        assert found.capped is True

    async def test_a_result_matching_nothing_by_construction_is_not_capped(
        self, store: MemoryStore
    ) -> None:
        """ADR-0128 §2's fourth clause: an empty result is not a capped one.

        A blank query, a non-positive ``limit`` and a filter selecting nothing each
        match nothing *by construction* — no ceiling was reached and none could have
        been — so each reports ``False``. Asserted apart from the emptiness cases
        above because the failure it guards is a store reading "I returned less than
        was asked for" as the trigger, which would make ``capped`` fire on every
        refusal ``search`` already documents.
        """
        await store.add(_semantic("1", "coffee"))

        for result in (
            await store.search("   "),
            await store.search("coffee", limit=0),
            await store.search("coffee", bands=()),
        ):
            assert result.records == ()
            assert result.capped is False

    # --- band-scoped relevance read: search(bands=...) (ADR-0113) --------------
    # ADR-0113 §7 states what this half owes and warns which clauses a suite
    # naturally writes *instead*, each of which certifies a store that implements
    # nothing: a band case whose fixture is balanced, an empty-sequence case folded
    # into the ``None`` case, and a conjunction case whose two filters select the
    # same records. Each is written here in the form that bites.

    async def test_search_filters_by_band(self, store: MemoryStore) -> None:
        # ADR-0113 §1 and §3, the shape ``list_beliefs`` already has: ``None`` is
        # every band, an empty sequence selects nothing, and a band selects the
        # *whole* band — both sources of DERIVED together, because ADR-0072 §4
        # keeps them indistinguishable and the filter is keyed on the band.
        await store.add(_semantic("asserted", "coffee told", source=MemorySource.USER_ASSERTED))
        await store.add(_semantic("observed", "coffee watched", source=MemorySource.OBSERVED))
        await store.add(_semantic("inferred", "coffee reasoned", source=MemorySource.INFERRED))
        await store.add(_semantic("external", "coffee reported", source=MemorySource.EXTERNAL))
        every = {"asserted", "observed", "inferred", "external"}

        assert {r.id for r in (await store.search("coffee")).records} == every
        assert {r.id for r in (await store.search("coffee", bands=None)).records} == every
        derived = (await store.search("coffee", bands=[BeliefBand.DERIVED])).records
        assert {r.id for r in derived} == {"observed", "inferred"}
        pair = (
            await store.search("coffee", bands=[BeliefBand.ASSERTED, BeliefBand.ATTESTED])
        ).records
        assert {r.id for r in pair} == {"asserted", "external"}

    async def test_search_with_an_empty_band_sequence_selects_nothing(
        self, store: MemoryStore
    ) -> None:
        """``bands=()`` is *nothing*, never "no filter" (ADR-0113 §3).

        Asserted apart from the ``None`` case on ADR-0113 §7's instruction, because
        the failure it guards is an implementation reading an empty filter as an
        absent one — which produces the **opposite** outcome, every record instead
        of none, and which a case that only ever passes ``None`` and a populated
        sequence never asks about. The seeded record matches the query, so "nothing"
        here is the filter's doing and not the query's.
        """
        await store.add(_semantic("1", "coffee"))

        assert (await store.search("coffee", bands=[])).records == ()
        assert (await store.search("coffee", bands=())).records == ()
        assert {r.id for r in (await store.search("coffee", bands=None)).records} == {"1"}

    async def test_search_composes_bands_and_kinds_by_conjunction(self, store: MemoryStore) -> None:
        """A record is eligible when its band is selected *and* its kind is (§3).

        The full 2x2, so each filter has a record that passes it while failing the
        other — in **both** directions, which ADR-0113 §7 requires by name. A
        fixture whose two filters select the same records tests neither, and a store
        that unions the filters instead of intersecting them fails three of four.
        """
        await store.add(_episode("ae", "coffee told", source=MemorySource.USER_ASSERTED))
        await store.add(_semantic("am", "coffee memory told", source=MemorySource.USER_ASSERTED))
        await store.add(_episode("de", "coffee seen", source=MemorySource.OBSERVED))
        await store.add(_semantic("dm", "coffee memory inferred", source=MemorySource.INFERRED))

        found = (
            await store.search("coffee", bands=[BeliefBand.ASSERTED], kinds=[MemoryKind.MEMORY])
        ).records

        assert [r.id for r in found] == ["am"]

    async def test_search_binds_the_band_before_the_ranking_cut(self, store: MemoryStore) -> None:
        """ADR-0113 §2, the clause an implementation passes in name and fails in fact.

        **This is the case the decision actually rests on.** A balanced fixture
        proves nothing: with a handful of records per band, nothing floods, the
        candidate budget is never exhausted, and a post-cut band filter passes.
        What bites is the skew the accumulation arc produces by design — leg 3's
        observer and ADR-0106's consolidation are both machines for growing the
        derived band — so this seeds enough *nearer* out-of-band records to exhaust
        any plausible candidate budget and then asks for the small band.

        The arithmetic, stated because the fixture size is load-bearing rather than
        arbitrary: a post-cut filter at ``limit=2`` sees whatever candidate margin
        its store keeps, and every one of them here is a flood record. The flood is
        40 — an order of magnitude past the cut — so the margin survives a store
        that keeps one, without the suite reaching for a constant that belongs to
        one implementation. (``SqliteMemoryStore`` kept ``limit * 8`` when this was
        written and keeps none now, which is exactly the drift the fixture is sized
        against.)

        Note what is asserted and what deliberately is not. Asserting only that
        every returned record is in the selected band is **satisfied by returning
        nothing**, which is exactly what the broken implementation does; ADR-0113 §7
        names that as the clause a suite naturally writes. So this asserts the
        assertions *come back*. That the flood is absent is checked too, but it is
        the weaker half.
        """
        for i in range(40):
            await store.add(_semantic(f"flood-{i}", "coffee", source=MemorySource.INFERRED))
        for i in range(3):
            await store.add(
                _semantic(f"mine-{i}", "coffee please", source=MemorySource.USER_ASSERTED)
            )

        found = (await store.search("coffee", limit=2, bands=[BeliefBand.ASSERTED])).records

        assert found, (
            "a band-scoped search returned none of the user's own assertions while "
            "every one of them is live — the band was filtered after the ranking "
            "cut, which is ADR-0072 §5's flood failure (ADR-0113 §2)"
        )
        assert {r.id for r in found} <= {"mine-0", "mine-1", "mine-2"}

    async def test_a_short_band_scoped_result_is_not_padded_from_another_band(
        self, store: MemoryStore
    ) -> None:
        """ADR-0113 §5: every returned record's band is one the caller selected.

        The failure this guards is silent and worse than under-service. A store that
        tops a short in-band page up with the next-nearest neighbour of another band
        hands the consumer an inference in the slot precedence reserved for an
        assertion, and the consumer cannot detect it — the composed prompt would
        carry the record under the wrong band. A short result is the *correct*
        answer to a band with nothing more to give.

        The fixture makes padding tempting: three eligible records, a ``limit`` of
        ten, and forty nearer records of another band standing by to fill it.
        """
        for i in range(40):
            await store.add(_semantic(f"flood-{i}", "coffee", source=MemorySource.INFERRED))
        for i in range(3):
            await store.add(
                _semantic(f"mine-{i}", "coffee please", source=MemorySource.USER_ASSERTED)
            )

        found = (await store.search("coffee", limit=10, bands=[BeliefBand.ASSERTED])).records

        assert {r.id for r in found} == {"mine-0", "mine-1", "mine-2"}

    async def test_a_band_scoped_search_still_populates_score(self, store: MemoryStore) -> None:
        """``score`` is populated, because this *is* a retrieval (ADR-0113 §7).

        Worth its own case precisely because the two band-scoped reads now differ on
        exactly this field: ``list_beliefs`` **clears** ``score`` to ``None``
        (ADR-0073 §2) since it ranks nothing, and ``search`` populates it whether or
        not a band was selected. An implementation that grew ``bands`` by delegating
        to its enumeration would return the right records with the field wrong.
        """
        await store.add(_semantic("a", "coffee told", source=MemorySource.USER_ASSERTED))

        found = (await store.search("coffee", bands=[BeliefBand.ASSERTED])).records

        assert [r.id for r in found] == ["a"]
        assert all(record.relevance is not None for record in found)

    async def test_a_band_scoped_search_returns_detached_snapshots(
        self, store: MemoryStore
    ) -> None:
        # Detachment, as every ``MemoryStore`` read (ADR-0113 §7). Under ADR-0068
        # the record graph is frozen, so the mutations that would reach stored state
        # are unrepresentable rather than merely isolated — the same idiom the
        # ``list_beliefs`` case below uses, asserted here because a band-scoped read
        # is the one a store might have implemented by handing back its own objects.
        await store.add(
            _semantic("a", "coffee told", source=MemorySource.USER_ASSERTED, validity=Validity())
        )

        found = (await store.search("coffee", bands=[BeliefBand.ASSERTED])).records
        assert [record.id for record in found] == ["a"]
        with pytest.raises(ValidationError):
            found[0].validity.valid_until = _LONG_AGO  # would retire the stored belief
        held = found[0]
        assert isinstance(held, Memory)
        with pytest.raises(ValidationError):
            held.supports[0].note = "rewritten"  # nested model is frozen too

        again = (await store.search("coffee", bands=[BeliefBand.ASSERTED])).records
        assert [record.id for record in again] == ["a"]
        assert isinstance(again[0], Memory)
        assert again[0].supports[0].note == ""

    async def test_a_band_selected_with_a_blank_query_still_matches_nothing(
        self, store: MemoryStore
    ) -> None:
        """``bands`` does not turn ``search`` into an enumeration (ADR-0113 §3).

        ``search``'s other refusals are unchanged, and this is the one a band
        parameter invites a store to relax: an empty query with a band selected is
        still *nothing*, never "the whole band". Relaxing it would quietly give
        ``search`` a second personality — ``list_beliefs`` without the stable order
        or the paging — reachable by passing one argument and omitting another.
        """
        await store.add(_semantic("a", "coffee told", source=MemorySource.USER_ASSERTED))

        assert (await store.search("   ", bands=[BeliefBand.ASSERTED])).records == ()
        assert (await store.search("coffee", limit=0, bands=[BeliefBand.ASSERTED])).records == ()

    # --- band-scoped enumeration: list_beliefs (ADR-0073 §2) ------------------
    # One clause per obligation in ADR-0073 §2, as §8 requires. Two of them are
    # about the *arguments doing anything* and a suite of small explicit values
    # never reaches either: the offset case asserts returned **ids** (an
    # implementation ignoring offset serves a correct first page forever and
    # passes a length-only assertion), and the default-limit case seeds more than
    # a page (an implementation defaulting to 100, or to unbounded, satisfies
    # every explicit-limit case while breaking the bounded default).
    #
    # Its **input-observation** clause is not here but with the other three, under
    # "input observation (ADR-0065)" below, because what it asserts only makes sense
    # beside them. ADR-0073 §8 left this obligation stated and unproven — the
    # suspension hook named only writes, so no case could position a mutation inside
    # a read — and #436 closed it for both reads at once, which is the condition §8
    # set. No cancellation clause, though: ``_CANCELLATION_OPS`` is write-scoped and
    # the locked read paths are tracked separately (#397).

    async def test_list_beliefs_returns_live_beliefs(self, store: MemoryStore) -> None:
        # The baseline: an enumeration with no query, returning the memories held and
        # never an episode, which is not a belief (ADR-0328 §11:2, #3143).
        await store.add(_semantic("s", "a stored fact"))
        await store.add(_preference("p", "a stored preference"))
        await store.add(_episode("e", "an exchange that happened"))

        listed = await store.list_beliefs()

        assert {record.id for record in listed} == {"s", "p"}
        assert {record.kind for record in listed} == {"memory"}

    async def test_list_beliefs_honours_both_read_time_axes_on_both_ends(
        self, store: MemoryStore
    ) -> None:
        # ADR-0073 §2/§3: inspection reads live beliefs only, through the same
        # predicate get/search use — expired, retired, and not-yet-open alike are
        # out, so this read and retrieval cannot disagree.
        await store.add(_semantic("live", "held"))
        await store.add(_semantic("expired", "forgotten", expires_at=_LONG_AGO))
        await store.add(_semantic("retired", "was held", validity=Validity(valid_until=_LONG_AGO)))
        await store.add(_semantic("future", "not yet", validity=Validity(valid_from=_FAR_FUTURE)))

        assert [record.id for record in await store.list_beliefs()] == ["live"]
        # ...and the three hidden ones are still *retained*: this is a read filter,
        # never a deletion (the retired one is export's business, ADR-0073 §3).
        assert {record.id for record in await store.export()} >= {"retired", "future"}

    async def test_list_beliefs_window_boundaries_are_half_open(
        self, store: MemoryStore, now: datetime
    ) -> None:
        # [from, until), the same boundary get/search are held to: at valid_until
        # the belief is already retired; at valid_from it is already live.
        await store.add(_semantic("at_until", "x", validity=Validity(valid_until=now)))
        await store.add(_semantic("at_from", "y", validity=Validity(valid_from=now)))
        await store.add(
            _semantic("before_until", "z", validity=Validity(valid_until=now + _ONE_HOUR))
        )

        assert {record.id for record in await store.list_beliefs()} == {"at_from", "before_until"}

    async def test_list_beliefs_orders_by_last_updated_descending_then_id_ascending(
        self, store: MemoryStore
    ) -> None:
        # ADR-0073 §2's total order. Both halves are needed: without the time key
        # the newest revision does not lead, and without the id tie-break two
        # stores answer the same page differently while each believes it conforms.
        await store.add(_semantic("b", "tied, second by id", last_updated=_REVISED))
        await store.add(_semantic("a", "tied, first by id", last_updated=_REVISED))
        await store.add(_semantic("c", "newest revision", last_updated=_REVISED + _ONE_HOUR))

        assert [record.id for record in await store.list_beliefs()] == ["c", "a", "b"]

    async def test_list_beliefs_offset_selects_a_later_slice_of_the_same_order(
        self, store: MemoryStore
    ) -> None:
        # Asserting *ids*, not the page's length: an implementation that ignores
        # offset returns a full, correctly-ordered first page forever and passes a
        # length-only assertion for good, leaving nothing past it reachable.
        for i in range(5):
            await store.add(_semantic(f"r{i}", f"note {i}", last_updated=_REVISED - i * _ONE_HOUR))

        assert [r.id for r in await store.list_beliefs(limit=2)] == ["r0", "r1"]
        assert [r.id for r in await store.list_beliefs(limit=2, offset=2)] == ["r2", "r3"]
        assert [r.id for r in await store.list_beliefs(limit=2, offset=4)] == ["r4"]
        assert await store.list_beliefs(limit=2, offset=5) == []  # past the end

    async def test_list_beliefs_default_limit_is_a_bounded_page(self, store: MemoryStore) -> None:
        # Exercised with more than a page of matching records, deliberately: an
        # implementation defaulting to 100, or to unbounded, satisfies every
        # explicit-limit case on this list while breaking the guarantee that keeps
        # an unbounded read of a Tier 1 store from being what saying nothing gets.
        for i in range(_MORE_THAN_A_PAGE):
            await store.add(
                _semantic(f"r{i:03d}", f"note {i}", last_updated=_REVISED - i * _ONE_MINUTE)
            )

        listed = await store.list_beliefs()

        assert [r.id for r in listed] == [f"r{i:03d}" for i in range(_DEFAULT_PAGE)]

    async def test_list_beliefs_limit_zero_returns_an_empty_page(self, store: MemoryStore) -> None:
        # Asking for nothing is a question with an answer, not an error.
        await store.add(_semantic("1", "a stored fact"))

        assert await store.list_beliefs(limit=0) == []

    @pytest.mark.parametrize(
        ("limit", "offset", "rejected"),
        [
            pytest.param(-1, 0, "limit", id="negative-limit"),
            pytest.param(_DEFAULT_PAGE, -1, "offset", id="negative-offset"),
            pytest.param(2**63, 0, "limit", id="over-wide-limit"),
            pytest.param(_DEFAULT_PAGE, 2**63, "offset", id="over-wide-offset"),
        ],
    )
    async def test_list_beliefs_refuses_paging_outside_the_signed_64_bit_range(
        self, store: MemoryStore, limit: int, offset: int, rejected: str
    ) -> None:
        # Both ends, because both are places two backends silently disagree:
        # SQLite reads LIMIT -1 as *no limit at all*, and a value past the bind
        # range raises OverflowError out of the driver where an in-memory store
        # answers with an empty page (ADR-0073 §2). Refused, never clamped.
        #
        # The message must name the offending parameter. That is what separates
        # "the store refused this argument" from any other ValueError raised
        # somewhere inside the read — a decode failure would otherwise satisfy an
        # unqualified ``pytest.raises`` and certify a store that never checked.
        await store.add(_semantic("1", "a stored fact"))

        with pytest.raises(ValueError, match=rejected):
            await store.list_beliefs(limit=limit, offset=offset)

    async def test_list_beliefs_filters_by_band(self, store: MemoryStore) -> None:
        # None is every band; an empty sequence selects nothing; a band selects the
        # whole band, both sources of DERIVED together (ADR-0072 §4 keeps them
        # indistinguishable, which is why the filter is by band and not by source).
        await store.add(_semantic("asserted", "told", source=MemorySource.USER_ASSERTED))
        await store.add(_semantic("observed", "watched", source=MemorySource.OBSERVED))
        await store.add(_semantic("inferred", "reasoned", source=MemorySource.INFERRED))
        await store.add(_semantic("external", "reported", source=MemorySource.EXTERNAL))
        every = {"asserted", "observed", "inferred", "external"}

        assert {r.id for r in await store.list_beliefs()} == every
        assert {r.id for r in await store.list_beliefs(bands=None)} == every
        assert await store.list_beliefs(bands=[]) == []
        derived = await store.list_beliefs(bands=[BeliefBand.DERIVED])
        assert {r.id for r in derived} == {"observed", "inferred"}
        pair = await store.list_beliefs(bands=[BeliefBand.ASSERTED, BeliefBand.ATTESTED])
        assert {r.id for r in pair} == {"asserted", "external"}

    async def test_list_beliefs_filters_by_kind(self, store: MemoryStore) -> None:
        # The same convention, stated rather than inferred from ``search``: an
        # empty ``kinds`` selects nothing, never "no filter" (ADR-0073 §1).
        # ``None`` lists memories alone (ADR-0328 §11:2), and an episode is listed
        # only where a caller names the episodic kind.
        await store.add(_semantic("s", "a fact"))
        await store.add(_episode("e", "an exchange"))

        assert {r.id for r in await store.list_beliefs()} == {"s"}
        assert {r.id for r in await store.list_beliefs(kinds=None)} == {"s"}
        assert await store.list_beliefs(kinds=[]) == []
        assert [r.id for r in await store.list_beliefs(kinds=[MemoryKind.MEMORY])] == ["s"]
        assert [r.id for r in await store.list_beliefs(kinds=[MemoryKind.EPISODIC])] == ["e"]

    async def test_list_beliefs_composes_the_two_filters_by_conjunction(
        self, store: MemoryStore
    ) -> None:
        # A record is listed when its band is selected *and* its kind is — the full
        # 2x2, so a store that unions the filters fails on three of the four.
        await store.add(_episode("ae", "told", source=MemorySource.USER_ASSERTED))
        await store.add(_semantic("am", "memory told", source=MemorySource.USER_ASSERTED))
        await store.add(_episode("de", "seen", source=MemorySource.OBSERVED))
        await store.add(_semantic("dm", "memory inferred", source=MemorySource.INFERRED))

        listed = await store.list_beliefs(bands=[BeliefBand.ASSERTED], kinds=[MemoryKind.MEMORY])

        assert [r.id for r in listed] == ["am"]

    async def test_list_beliefs_page_is_full_under_the_filters(self, store: MemoryStore) -> None:
        # Filtering must happen before the cut: an implementation that takes the
        # first ``limit`` records and *then* drops the non-matching ones returns a
        # short page while matches it never looked at remain.
        for i in range(6):
            stamp = _REVISED - i * _ONE_HOUR
            if i % 2 == 0:  # the non-matching kind sorts ahead of each match
                await store.add(_episode(f"r{i}", f"note {i}", last_updated=stamp))
            else:
                await store.add(_semantic(f"r{i}", f"note {i}", last_updated=stamp))

        page = await store.list_beliefs(kinds=[MemoryKind.MEMORY], limit=2)

        assert [r.id for r in page] == ["r1", "r3"]

    async def test_list_beliefs_page_is_full_under_the_window_and_expiry_axes(
        self, store: MemoryStore
    ) -> None:
        # The case a suite naturally omits: the records sorting *ahead* of the cut
        # are unreadable (expired, retired, not yet open), so an implementation
        # applying them after LIMIT returns a short page — losing rows no later page
        # returns. ADR-0073 §2 has always bound this read that way and ADR-0128 §1
        # has since bound ``search`` the same, so the two reads no longer differ in
        # *when* they filter; the loss here is still the worse one, because a paged
        # enumeration drops a row no later page returns.
        newest = _REVISED
        await store.add(_semantic("x0", "expired", last_updated=newest, expires_at=_LONG_AGO))
        await store.add(
            _semantic(
                "x1",
                "retired",
                last_updated=newest - _ONE_HOUR,
                validity=Validity(valid_until=_LONG_AGO),
            )
        )
        await store.add(
            _semantic(
                "x2",
                "not yet",
                last_updated=newest - 2 * _ONE_HOUR,
                validity=Validity(valid_from=_FAR_FUTURE),
            )
        )
        for i in range(3):
            await store.add(
                _semantic(f"r{i}", f"live {i}", last_updated=newest - (3 + i) * _ONE_HOUR)
            )

        page = await store.list_beliefs(limit=2)

        assert [r.id for r in page] == ["r0", "r1"]

    async def test_list_beliefs_clears_a_score_the_stored_record_carries(
        self, store: MemoryStore
    ) -> None:
        # Seeded non-None on purpose: ``add`` takes any MemoryRecord, including one
        # ``search`` handed back with its relevance populated, so an enumerator
        # returning stored copies unchanged would surface a figure from some other
        # query. Asserting None over default-constructed records tests nothing.
        await store.add(_semantic("scored", "coffee"))
        ranked = [r for r in (await store.search("coffee")).records if r.id == "scored"]
        assert ranked
        assert ranked[0].relevance is not None  # the store populated one
        await store.add(ranked[0])  # re-add the *scored* copy

        listed = await store.list_beliefs()

        assert [r.id for r in listed] == ["scored"]
        assert listed[0].relevance is None

    async def test_list_beliefs_judges_every_record_against_one_clock_reading(
        self, store_factory: StoreFactory
    ) -> None:
        # One page, one "now" — the clause ``search`` already carries, which
        # matters more here: rows dropped mid-scan are also a *paging* fault, since
        # they shift every subsequent offset.
        step = _ONE_HOUR
        state = {"now": _STORE_NOW}

        def advancing() -> datetime:
            reading = state["now"]
            state["now"] = reading + step
            return reading

        store = store_factory(advancing)
        # All fall due after the first reading but before any later one, so a
        # per-record advancing clock would retire the later-iterated ones.
        deadline = _STORE_NOW + step // 2
        for i in range(3):
            await store.add(
                _semantic(f"c{i}", f"note {i}", validity=Validity(valid_until=deadline))
            )

        listed = await store.list_beliefs()

        assert {record.id for record in listed} == {"c0", "c1", "c2"}

    async def test_list_beliefs_returns_detached_snapshots(self, store: MemoryStore) -> None:
        # Like every other MemoryStore read: what comes back cannot reach stored
        # state. Under ADR-0068 the record graph is frozen, so the mutations that
        # would reach it are unrepresentable rather than merely isolated.
        await store.add(_semantic("iso", "coffee", validity=Validity(valid_until=_FAR_FUTURE)))

        listed = await store.list_beliefs()
        assert [record.id for record in listed] == ["iso"]
        with pytest.raises(ValidationError):
            listed[0].validity.valid_until = _LONG_AGO  # would retire the stored belief
        held = listed[0]
        assert isinstance(held, Memory)
        with pytest.raises(ValidationError):
            held.supports[0].note = "rewritten"  # nested model is frozen too

        again = await store.list_beliefs()
        assert [record.id for record in again] == ["iso"]
        assert isinstance(again[0], Memory)
        assert again[0].supports[0].note == ""

    # --- Atomic multi-write obligations (ADR-0046) ----------------------------

    async def test_write_atomic_commits_all_and_returns_ids_in_order(
        self, store: MemoryStore
    ) -> None:
        # An all-UPSERT batch persists every record; the returned ids are exactly
        # the writes' ids, in order (not sorted, not the store's own order).
        writes = [MemoryWrite(record=_semantic(f"w{i}", "coffee note")) for i in (2, 0, 1)]

        returned = await store.write_atomic(writes)

        assert list(returned) == ["w2", "w0", "w1"]
        for wid in ("w0", "w1", "w2"):
            assert await store.get(wid) is not None

    async def test_write_atomic_empty_batch_is_a_noop(self, store: MemoryStore) -> None:
        assert list(await store.write_atomic([])) == []

    async def test_write_atomic_upsert_overwrites_a_present_id(self, store: MemoryStore) -> None:
        # An UPSERT on an existing id overwrites it, exactly as a bare add upsert
        # does — and it is a full replacement, so the retention deadline and the
        # window the previous record carried are gone rather than merged.
        #
        # Same-kind, deliberately: ADR-0108 §4 refuses a cross-kind UPSERT on this
        # door too, which is the next case.
        await store.add(
            _semantic(
                "1",
                "old semantic note",
                expires_at=_FAR_FUTURE,
                validity=Validity(valid_until=_FAR_FUTURE),
            )
        )
        replacement = _semantic("1", "new semantic note", last_updated=_LONG_AGO)

        await store.write_atomic([MemoryWrite(record=replacement, mode=MemoryWriteMode.UPSERT)])

        got = await store.get("1")
        assert got is not None
        assert _unstamped(got) == replacement
        assert got.expires_at is None
        assert got.validity.valid_until is None

    async def test_write_atomic_upsert_at_a_different_kind_fails_the_whole_batch(
        self, store: MemoryStore
    ) -> None:
        # ADR-0108 §4 binds `write_atomic`'s UPSERT as well as `add`, because
        # `write_atomic` is a **second door** into the store: a rule stated only on
        # `add` would read as protection while leaving the door every ingestor write
        # now uses wide open. And the refusal is an element failure like any other,
        # so ADR-0046 §4's all-or-nothing rule carries it — the *other*, entirely
        # valid element of the batch is not committed either.
        stored = _semantic("collide", "the user drinks coffee")
        await store.add(stored)
        innocent = _semantic("fresh", "the user cycles to work")

        with pytest.raises(MemoryStoreError) as excinfo:
            await store.write_atomic(
                [
                    MemoryWrite(record=innocent, mode=MemoryWriteMode.INSERT_IF_ABSENT),
                    MemoryWrite(
                        record=_episode("collide", "prefers tea"),
                        mode=MemoryWriteMode.UPSERT,
                    ),
                ]
            )
        assert not isinstance(excinfo.value, MemoryStoreConflictError)

        assert _unstamped_or_none(await store.get("collide")) == stored
        assert await store.get("fresh") is None  # nothing in the batch landed

    async def test_write_atomic_insert_if_absent_at_a_different_kind_is_still_a_conflict(
        self, store: MemoryStore
    ) -> None:
        # The existing rule wins on this door, and keeps its narrower remedy.
        # INSERT_IF_ABSENT refuses *every* collision and refuses it earlier, so a
        # cross-kind one never reaches ADR-0108 §4's check: the caller minted a
        # colliding id and "re-mint and retry" is exactly the right advice, which is
        # what `MemoryStoreConflictError` means and `MemoryStoreError` does not.
        stored = _semantic("1", "the user drinks coffee")
        await store.add(stored)

        with pytest.raises(MemoryStoreConflictError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_episode("1", "prefers tea"),
                        mode=MemoryWriteMode.INSERT_IF_ABSENT,
                    )
                ]
            )

        assert _unstamped_or_none(await store.get("1")) == stored

    async def test_write_atomic_upsert_window_close_is_kept_by_export_not_get(
        self, store: MemoryStore, now: datetime
    ) -> None:
        # The SUPERSEDE batch's first element: an UPSERT whose replacement is
        # window-closed (valid_until = now). By ADR-0045 §6 that is asserted
        # through export (present) and get (None), not get returning it.
        await store.add(_semantic("t", "coffee target"))
        closed = _semantic("t", "coffee target", validity=Validity(valid_until=now))

        await store.write_atomic([MemoryWrite(record=closed, mode=MemoryWriteMode.UPSERT)])

        assert await store.get("t") is None
        assert "t" in {r.id for r in await store.export()}

    async def test_write_atomic_insert_if_absent_writes_a_new_id(self, store: MemoryStore) -> None:
        await store.write_atomic(
            [MemoryWrite(record=_semantic("p", "coffee"), mode=MemoryWriteMode.INSERT_IF_ABSENT)]
        )

        assert await store.get("p") is not None

    async def test_write_atomic_insert_if_absent_rejects_a_present_id(
        self, store: MemoryStore
    ) -> None:
        # A collision is rejected, not upserted: the stored record is untouched
        # and the colliding write is not applied (nothing from the batch commits).
        await store.add(_semantic("x", "original content"))
        collide = _episode("x", "would clobber")

        with pytest.raises(MemoryStoreConflictError):
            await store.write_atomic(
                [MemoryWrite(record=collide, mode=MemoryWriteMode.INSERT_IF_ABSENT)]
            )

        got = await store.get("x")
        assert got is not None
        assert got.kind == "memory"  # the original, not the rejected episode
        assert got.content == "original content"

    async def test_write_atomic_insert_if_absent_collides_on_a_window_closed_row(
        self, store: MemoryStore
    ) -> None:
        # "Absent" is physical presence, not read-visibility: a window-closed row
        # is off the read path yet still occupies its id, so an INSERT_IF_ABSENT
        # whose minted id equals it must fail rather than clobber retained history.
        await store.add(_semantic("retired", "coffee", validity=Validity(valid_until=_LONG_AGO)))
        assert await store.get("retired") is None  # invisible to reads...

        with pytest.raises(MemoryStoreConflictError):  # ...but still present
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("retired", "new"), mode=MemoryWriteMode.INSERT_IF_ABSENT
                    )
                ]
            )

        assert "retired" in {r.id for r in await store.export()}  # the old row survives

    async def test_write_atomic_insert_if_absent_collides_on_an_expired_row(
        self, store: MemoryStore
    ) -> None:
        # The same physical-presence rule for the other hidden-row axis: an
        # expired row still blocks an insert on its id.
        await store.add(_semantic("gone", "coffee", expires_at=_LONG_AGO))

        for _ in range(2):
            # Twice: a rejected batch must *retain* the colliding row, not delete
            # it. Both get and export hide an expired row, so one collision cannot
            # tell "rejected and kept" from "deleted then raised"; a second
            # collision on the same id proves the row survived the first.
            with pytest.raises(MemoryStoreConflictError):
                await store.write_atomic(
                    [
                        MemoryWrite(
                            record=_semantic("gone", "new"), mode=MemoryWriteMode.INSERT_IF_ABSENT
                        )
                    ]
                )

    async def test_write_atomic_supersede_shape_commits_both_atomically(
        self, store: MemoryStore, now: datetime
    ) -> None:
        # The canonical two-element batch: close the target's window (UPSERT) and
        # insert the correction at a fresh id (INSERT_IF_ABSENT). Both land.
        await store.add(_semantic("target", "coffee target"))
        t_closed = _semantic("target", "coffee target", validity=Validity(valid_until=now))
        correction = _semantic("correction", "coffee correction")

        returned = await store.write_atomic(
            [
                MemoryWrite(record=t_closed, mode=MemoryWriteMode.UPSERT),
                MemoryWrite(record=correction, mode=MemoryWriteMode.INSERT_IF_ABSENT),
            ]
        )

        assert list(returned) == ["target", "correction"]
        assert await store.get("target") is None  # retired
        assert await store.get("correction") is not None  # live replacement
        assert {r.id for r in await store.export()} == {"target", "correction"}  # both retained

    async def test_write_atomic_rolls_back_when_a_later_element_conflicts(
        self, store: MemoryStore
    ) -> None:
        # A valid element followed by a colliding one commits nothing: the valid
        # element's record must not appear (in-call all-or-nothing).
        await store.add(_semantic("present", "already here"))

        with pytest.raises(MemoryStoreConflictError):
            await store.write_atomic(
                [
                    MemoryWrite(record=_semantic("fresh", "would be written")),
                    MemoryWrite(
                        record=_semantic("present", "collides"),
                        mode=MemoryWriteMode.INSERT_IF_ABSENT,
                    ),
                ]
            )

        assert await store.get("fresh") is None  # the earlier element rolled back

    async def test_write_atomic_rolls_back_when_an_earlier_element_conflicts(
        self, store: MemoryStore
    ) -> None:
        # The conflict-first order: the later valid element must not commit either.
        await store.add(_semantic("present", "already here"))

        with pytest.raises(MemoryStoreConflictError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("present", "collides"),
                        mode=MemoryWriteMode.INSERT_IF_ABSENT,
                    ),
                    MemoryWrite(record=_semantic("fresh", "would be written")),
                ]
            )

        assert await store.get("fresh") is None

    async def test_write_atomic_rejects_a_repeated_id(self, store: MemoryStore) -> None:
        # Two writes to one id is forbidden as a malformed batch, and nothing is
        # written — a MemoryStoreError, not a conflict.
        with pytest.raises(MemoryStoreError):
            await store.write_atomic(
                [
                    MemoryWrite(record=_semantic("dup", "first")),
                    MemoryWrite(record=_semantic("dup", "second")),
                ]
            )

        assert await store.get("dup") is None

    # --- the conditional write and its token (ADR-0219 §7) --------------------

    async def test_a_stale_expectation_is_refused(self, store: MemoryStore) -> None:
        """ADR-0219 §7's first arm, and the whole point of the mode.

        Read a record, let a second write land at its id, then submit an
        ``IF_UNCHANGED`` element carrying the *first* read's revision. That is the
        lost update ``ingest``'s own docstring describes — "two ingests both snapshot
        the same target before either writes, and the second ``add`` silently
        discards the first" — arriving at the store rather than being resolved by it.
        """
        await store.add(_semantic("t", "the first version"))
        first = await store.get("t")
        assert first is not None
        await store.add(_semantic("t", "the second version"))

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "computed over the first version"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    )
                ]
            )

        survivor = await store.get("t")
        assert survivor is not None
        assert survivor.content == "the second version"  # the write that was not lost

    async def test_a_fresh_expectation_lands_and_moves_the_revision(
        self, store: MemoryStore
    ) -> None:
        # The other half: the mode is a *write*, not merely a refusal. The stamp the
        # read returned is the one the write is decided against, and the row comes
        # back at a different one — ADR-0219 §1's inequality, on this door.
        await store.add(_semantic("t", "the first version"))
        first = await store.get("t")
        assert first is not None

        await store.write_atomic(
            [
                MemoryWrite(
                    record=_semantic("t", "the second version"),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=first.revision,
                )
            ]
        )

        after = await store.get("t")
        assert after is not None
        assert after.content == "the second version"
        assert after.revision != first.revision

    async def test_a_stale_element_commits_nothing_of_its_batch(self, store: MemoryStore) -> None:
        # ADR-0046 §4's all-or-nothing kept whole rather than qualified (ADR-0219
        # §3): one stale element fails the *whole* batch, exactly as an
        # INSERT_IF_ABSENT collision does, so the otherwise-valid element beside it
        # is not written either and every read answers as if the batch had not run.
        await store.add(_semantic("t", "the first version"))
        first = await store.get("t")
        assert first is not None
        await store.add(_semantic("t", "the second version"))

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(record=_semantic("fresh", "would be written")),
                    MemoryWrite(
                        record=_semantic("t", "computed over the first version"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    ),
                ]
            )

        assert await store.get("fresh") is None
        survivor = await store.get("t")
        assert survivor is not None
        assert survivor.content == "the second version"

    async def test_an_absent_id_is_refused_as_stale(self, store: MemoryStore) -> None:
        # ADR-0219 §3: the absent id is the *same* failure and not a different one.
        # Answering it with a silent no-op, or with a None return, would hand the
        # caller the healthy result ADR-0046 §5 says the old race handed both.
        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("never-stored", "nothing to replace"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=1,
                    )
                ]
            )

        assert await store.get("never-stored") is None

    async def test_a_row_deleted_after_the_read_is_refused_as_stale(
        self, store: MemoryStore
    ) -> None:
        # The same refusal reached the way a caller actually reaches it: the record
        # was there when it was read and is gone by the time the write arrives.
        await store.add(_semantic("t", "the first version"))
        first = await store.get("t")
        assert first is not None
        assert await store.delete("t") is True

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "computed over a record that is gone"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    )
                ]
            )

        assert await store.get("t") is None  # not resurrected by the refusal

    async def test_a_deleted_and_recreated_id_is_refused_as_stale(self, store: MemoryStore) -> None:
        """ADR-0219 §1's ABA case, and why the stamp is not a per-id counter.

        ``delete`` is unconditional and ``add`` takes a **producer-owned** id, so a
        re-sync that deletes a record and stores a new one at the same id through an
        ordinary ``add`` is an entirely normal sequence. A per-id counter would
        restart across it and let a conditional write held over the gap land on the
        replacement it was never decided against. The recreation is made through
        ``add`` and not ``INSERT_IF_ABSENT`` deliberately: a bound that held only
        where every other writer opted into one mode is not a store guarantee (§7).
        """
        await store.add(_semantic("t", "the record the caller read"))
        first = await store.get("t")
        assert first is not None
        assert await store.delete("t") is True
        replacement = _semantic("t", "a different record at the same id")
        await store.add(replacement)

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "computed over the destroyed row"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    )
                ]
            )

        assert _unstamped_or_none(await store.get("t")) == replacement

    async def test_a_stale_refusal_names_the_id_the_expectation_and_the_revision_found(
        self, store: MemoryStore
    ) -> None:
        """ADR-0219 §3 makes the refusal's *message* normative, not only its class.

        "Its message names the record id, the expectation, and what the store found
        — the stored revision, or that the id named nothing." Every other arm here
        asserts the class, and a store raising ``MemoryStoreStaleError("stale")`` for
        both limbs passes all of them while telling an operator nothing about which
        write lost, what it expected, or what was there instead (#1835).

        The three facts are asserted and the wording is not: the id by name, and the
        two revisions read out of the message as *numbers* rather than as substrings,
        so a store whose stamps happen to be ``1`` and ``11`` cannot pass on a
        coincidence of digits. What this arm forbids is a message that omits the
        revision the store found — which is the half that separates this limb from
        the absent-row one below.
        """
        await store.add(_semantic("held-belief", "the first version"))
        first = await store.get("held-belief")
        assert first is not None
        await store.add(_semantic("held-belief", "the second version"))
        current = await store.get("held-belief")
        assert current is not None
        assert current.revision != first.revision

        with pytest.raises(MemoryStoreStaleError) as refusal:
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("held-belief", "computed over the first version"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    )
                ]
            )

        message = str(refusal.value)
        assert "held-belief" in message  # the record id
        named = _integers_in(message)
        assert first.revision in named  # the expectation the caller carried
        assert current.revision in named  # and what the store found in its place

    async def test_an_absent_rows_refusal_reports_absence_and_no_revision_found(
        self, store: MemoryStore
    ) -> None:
        """ADR-0219 §3's other limb, and the reason the message is normative at all.

        The absent id "is the same failure and not a different one", raised under one
        error — so the *message* is the only thing that tells an operator which of the
        two happened, and §3 requires it to: "the stored revision, **or** that the id
        named nothing".

        Asserted without pinning a word of it, and without pinning more than §3 says.
        The same store, the same id and the same expectation are driven through both
        limbs, and the two messages must differ — which no implementation can satisfy
        by writing one sentence for both. The absent one must name the id and the
        expectation, and must **not** name the revision the store would have found had
        the row still been there, since what it found is that the id named nothing.

        **Only that one revision is excluded, not every numeral.** §3 requires three
        facts and forbids no other word, so a conforming message is free to carry a
        number of its own — "found 0 stored records" is a compliant sentence — and an
        arm reading every digit as a purported stored revision would refuse it. What
        is excluded is the value that would be a false statement about what the store
        found, and ADR-0219 §1 keeps it clear of the plausible accidents: every issued
        revision is positive, so a count or an index in the wording cannot collide
        with it at zero.

        **That the message *says* the id named nothing is asserted per implementation
        and not here**, in each store's own module beside this suite's bindings. The
        assertions above are all satisfiable by a message reporting nothing about the
        missing row — "…at revision 1: stale request" carries the id, carries the
        expectation, names no revision and differs from the moved-row sentence — and
        that is the operator-facing failure §3's third fact exists to prevent, so it
        is genuinely owed. But §3 declares no vocabulary for it, and a *shared* suite
        that read for one would be an undeclared wording grammar binding every
        implementation, failing a conforming store whose spelling it had not
        anticipated. A store's own wording is a property of that store, so it is
        pinned where every other such property is:
        ``test_store.py``, ``test_fake_store.py`` and ``test_sqlite_store.py``, one
        arm each.
        """
        await store.add(_semantic("vanished", "the first version"))
        first = await store.get("vanished")
        assert first is not None
        await store.add(_semantic("vanished", "the second version"))
        current = await store.get("vanished")
        assert current is not None
        assert current.revision != first.revision

        stale_write = MemoryWrite(
            record=_semantic("vanished", "computed over the first version"),
            mode=MemoryWriteMode.IF_UNCHANGED,
            expected_revision=first.revision,
        )

        # Limb one: the row is there, at a revision that is not the expectation.
        with pytest.raises(MemoryStoreStaleError) as moved:
            await store.write_atomic([stale_write])

        # Limb two: the same id and the same expectation, with the row gone.
        assert await store.delete("vanished") is True
        with pytest.raises(MemoryStoreStaleError) as absent:
            await store.write_atomic([stale_write])

        gone = str(absent.value)
        named = _integers_in(gone)
        assert "vanished" in gone  # the record id
        assert first.revision in named  # the expectation the caller carried
        assert current.revision not in named  # ...and no revision it could not have found
        assert gone != str(moved.value)  # the two limbs are told apart

    async def test_if_unchanged_at_a_different_kind_is_refused_and_not_as_stale(
        self, store: MemoryStore
    ) -> None:
        """ADR-0108 §4's refusal at the door §4 did not enumerate (ADR-0219 §4).

        The expectation is the row's **current** revision, which is what makes the
        arm bite: an implementation that checked staleness alone would let this
        through on the one input that is not stale. And the error is the plain
        ``MemoryStoreError`` ADR-0108 §4 gives a cross-kind collision — not the stale
        error, whose remedy is "re-read and re-decide" and would send the caller
        round a loop that cannot succeed.
        """
        stored = _semantic("collide", "the user drinks coffee")
        await store.add(stored)
        current = await store.get("collide")
        assert current is not None

        with pytest.raises(MemoryStoreError) as excinfo:
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_episode("collide", "prefers tea"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=current.revision,
                    )
                ]
            )
        assert not isinstance(excinfo.value, MemoryStoreStaleError)
        assert not isinstance(excinfo.value, MemoryStoreConflictError)

        assert _unstamped_or_none(await store.get("collide")) == stored

    async def test_if_unchanged_lands_on_a_window_closed_row_at_its_revision(
        self, store: MemoryStore
    ) -> None:
        # Presence is *physical* at this door too (ADR-0219 §4): an expired or
        # window-closed row is present, so it satisfies IF_UNCHANGED's presence
        # requirement and its revision is the one compared. That is what lets a
        # window-close be conditional, which is the write ADR-0045 §4's applier
        # makes onto a target it read — and it is read through `export`, since
        # `get` hides the row the write is decided against.
        await store.add(_semantic("retired", "coffee", validity=Validity(valid_until=_LONG_AGO)))
        assert await store.get("retired") is None  # invisible to reads...
        closed = next(r for r in await store.export() if r.id == "retired")  # ...still present

        await store.write_atomic(
            [
                MemoryWrite(
                    record=_semantic(
                        "retired", "coffee, revised", validity=Validity(valid_until=_LONG_AGO)
                    ),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=closed.revision,
                )
            ]
        )

        rewritten = next(r for r in await store.export() if r.id == "retired")
        assert rewritten.content == "coffee, revised"
        assert rewritten.revision != closed.revision

    async def test_an_expired_row_is_present_for_a_conditional_write(
        self, store: MemoryStore
    ) -> None:
        # The other hidden-row axis. An expired row is hidden from `export` as well
        # as from `get`, so no read can hand a caller its revision and the "lands"
        # half of ADR-0219 §4's presence clause is unreachable through the contract
        # — the window-closed case above is where that half is asserted. What is
        # assertable here is the half that matters for a lost update: the row is
        # physically present, so a conditional write against its id is judged
        # against it and refused, rather than being treated as an insert onto an
        # empty id.
        await store.add(_semantic("gone", "coffee", expires_at=_LONG_AGO))
        await store.add(_semantic("probe", "a live record to read a revision from"))
        probe = await store.get("probe")
        assert probe is not None

        # Presence, established the way the suite already establishes it.
        with pytest.raises(MemoryStoreConflictError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("gone", "new"), mode=MemoryWriteMode.INSERT_IF_ABSENT
                    )
                ]
            )

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("gone", "new"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=probe.revision,
                    )
                ]
            )

        # Retained rather than deleted by the refusal: a second collision proves the
        # row survived the first, as the sibling expired-row case does.
        with pytest.raises(MemoryStoreConflictError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("gone", "new"), mode=MemoryWriteMode.INSERT_IF_ABSENT
                    )
                ]
            )

    async def test_a_repeated_id_is_refused_whatever_modes_its_elements_carry(
        self, store: MemoryStore
    ) -> None:
        # ADR-0046 §3's repeated-id rejection reaches IF_UNCHANGED elements too
        # (ADR-0219 §4), and it is taken *before* the transaction opens — so it is a
        # plain MemoryStoreError and not a stale refusal, even though the second
        # element's expectation could not possibly hold after the first landed.
        await store.add(_semantic("dup", "the first version"))
        first = await store.get("dup")
        assert first is not None

        with pytest.raises(MemoryStoreError) as excinfo:
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("dup", "second"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    ),
                    MemoryWrite(record=_semantic("dup", "third"), mode=MemoryWriteMode.UPSERT),
                ]
            )
        assert not isinstance(excinfo.value, MemoryStoreStaleError)

        unchanged = await store.get("dup")
        assert unchanged is not None
        assert unchanged.content == "the first version"

    async def test_the_revision_is_store_authored_and_a_submitted_one_is_discarded(
        self, store: MemoryStore
    ) -> None:
        # ADR-0219 §1: a submitted `revision` is never persisted. A store that kept
        # one would let a caller *choose* the token its own next conditional write
        # would be compared against, which is the guarantee inverted.
        claimed = _semantic("t", "coffee").model_copy(update={"revision": 999_999})
        await store.add(claimed)

        stored = await store.get("t")
        assert stored is not None
        assert stored.revision != 999_999
        assert stored.revision > 0

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "revised"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=999_999,
                    )
                ]
            )

    async def test_a_record_no_store_has_stored_carries_the_default(
        self, store: MemoryStore
    ) -> None:
        # ADR-0219 §1 reserves `0` so a caller-constructed default can never equal a
        # stored value — which is the second, independent closure of the fail-open
        # case §2's validator closes at construction.
        assert _semantic("unstored", "coffee").revision == 0
        await store.add(_semantic("t", "coffee"))
        stored = await store.get("t")
        assert stored is not None
        assert stored.revision != 0

    async def test_the_revision_moves_on_every_write_path(self, store: MemoryStore) -> None:
        # ADR-0219 §1's inequality asserted on each of the three doors rather than on
        # one: a store stamping only `write_atomic`, or only an insert, would pass an
        # arm taken at a single door while leaving a caller that wrote through
        # another comparing a token that never moves.
        await store.add(_semantic("t", "one"))
        first = await store.get("t")
        assert first is not None

        await store.add(_semantic("t", "two"))
        second = await store.get("t")
        assert second is not None
        assert second.revision != first.revision

        await store.write_atomic(
            [MemoryWrite(record=_semantic("t", "three"), mode=MemoryWriteMode.UPSERT)]
        )
        third = await store.get("t")
        assert third is not None
        assert third.revision not in {first.revision, second.revision}

        await store.write_atomic(
            [
                MemoryWrite(
                    record=_semantic("t", "four"),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=third.revision,
                )
            ]
        )
        fourth = await store.get("t")
        assert fourth is not None
        assert fourth.revision not in {first.revision, second.revision, third.revision}

    async def test_two_stored_rows_never_carry_one_revision(self, store: MemoryStore) -> None:
        """ADR-0219 §7's per-id-counter arm, owed because every other arm is at one id.

        A store issuing from a per-id count — the shape §1's assignment rule refuses
        in terms, "whatever id it is stored at" and "it is not a per-id count" —
        passes all of them while holding two rows at one stamp, and §1's operative
        property, that "two records carry equal revisions only where they are the
        same stored row", would then hold only *within* an id rather than within the
        store.
        """
        await store.add(_semantic("a", "the first record"))
        await store.add(_semantic("b", "the second record"))
        a = await store.get("a")
        b = await store.get("b")
        assert a is not None
        assert b is not None
        assert a.revision != b.revision

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("b", "written against the wrong row's stamp"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=a.revision,
                    )
                ]
            )

    @pytest.mark.parametrize(
        "read",
        ["get", "get_many", "get_history", "search", "list_beliefs", "export", "walk_records"],
    )
    async def test_every_record_returning_read_carries_the_stored_revision(
        self, store: MemoryStore, read: str
    ) -> None:
        """ADR-0219 §1's read clause, over each of its six reads and the history read.

        By name (§7). The history read is held to the clause because a caller writes
        a retired memory conditionally on the revision it returned (ADR-0342 §2:2).

        Parameterised because the failure it exists to catch is **per-path**: a store
        holding the revision outside the payload it decodes can overlay it correctly
        on one read and return the model default on the five that decode the payload
        directly, and a caller that read through ``search`` would then meet
        ``MemoryStoreStaleError`` on a write that is not stale. Each read is asserted
        twice over — the value matches ``get``'s, and a conditional write carrying
        *that* read's value lands — because a store returning a wrong-but-consistent
        stamp on every path would satisfy the first alone.
        """
        await store.add(_semantic("t", "distinctive coffee content"))
        await store.add(_semantic("t", "distinctive coffee content, rewritten"))
        canonical = await store.get("t")
        assert canonical is not None
        assert canonical.revision > 0

        found = await _read_one(store, read, "t")
        assert found is not None, f"{read} did not return the record"
        assert found.revision == canonical.revision, (
            f"{read} returned revision {found.revision}, where get returned "
            f"{canonical.revision} for the same row"
        )

        await store.write_atomic(
            [
                MemoryWrite(
                    record=_semantic("t", "revised against what that read returned"),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=found.revision,
                )
            ]
        )
        after = await store.get("t")
        assert after is not None
        assert after.content == "revised against what that read returned"

    @pytest.mark.parametrize(
        "read",
        ["get", "get_many", "get_history", "search", "list_beliefs", "export", "walk_records"],
    )
    async def test_every_record_returning_read_gives_back_the_stored_home(
        self, store: MemoryStore, read: str
    ) -> None:
        """ADR-0383 §2:2: the store keeps a record's home, kind and identifier both, and
        gives it back on every read that gives back the record, over the same reads as
        the revision's clause. The shared things are used, so a store that dropped the
        home and read back the owner's would fail."""
        await store.add(_shared(_semantic("t", "distinctive coffee content")))

        found = await _read_one(store, read, "t")

        assert found is not None, f"{read} did not return the record"
        assert found.home == RecordHome.shared(), read

    async def test_an_episode_keeps_its_home_across_its_writes(self, store: MemoryStore) -> None:
        """ADR-0383 §2:2, §4:6: an episode's home is kept as written, through a rewrite
        that leaves it as it was, and given back by the episode reads."""
        episode = _shared(_episode("e", "distinctive episode"))
        await store.add(episode)
        held = await store.get("e")
        assert held is not None
        await store.write_atomic(
            [
                MemoryWrite(
                    record=held.model_copy(update={"content": "distinctive, rewritten"}),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=held.revision,
                )
            ]
        )

        after = await store.get("e")
        assert after is not None
        assert after.home == RecordHome.shared()
        (exported,) = await store.export()
        assert exported.home == RecordHome.shared()

    @pytest.mark.parametrize(
        "home",
        [RecordHome.group("group:household"), RecordHome.person("person:sam")],
        ids=["group", "another-person"],
    )
    async def test_a_home_no_write_may_carry_is_refused_by_add(
        self, store: MemoryStore, home: RecordHome
    ) -> None:
        """ADR-0383 §2:3, §4:7: a group's domain or another person's is refused, with
        nothing written."""
        with pytest.raises(MemoryStoreError):
            await store.add(_semantic("t", "distinctive").model_copy(update=_holding(home)))

        assert await store.export() == []

    @pytest.mark.parametrize("mode", list(MemoryWriteMode))
    @pytest.mark.parametrize(
        "home",
        [RecordHome.group("group:household"), RecordHome.person("person:sam")],
        ids=["group", "another-person"],
    )
    async def test_a_home_no_write_may_carry_is_refused_by_a_batch(
        self, store: MemoryStore, home: RecordHome, mode: MemoryWriteMode
    ) -> None:
        """ADR-0383 §2:3, §4:7: one element carrying a home no write may carry fails the
        whole batch, whatever its mode, and nothing of it is written."""
        await store.add(_semantic("held", "distinctive, held"))
        held = await store.get("held")
        assert held is not None
        before = await store.export()
        refused = (
            held.model_copy(update={**_holding(home), "content": "distinctive, rewritten"})
            if mode is MemoryWriteMode.IF_UNCHANGED
            else _semantic("new", "distinctive, new").model_copy(update=_holding(home))
        )

        with pytest.raises(MemoryStoreError):
            await store.write_atomic(
                [
                    MemoryWrite(record=_semantic("other", "distinctive, other")),
                    MemoryWrite(
                        record=refused,
                        mode=mode,
                        expected_revision=(
                            held.revision if mode is MemoryWriteMode.IF_UNCHANGED else None
                        ),
                    ),
                ]
            )

        assert await store.export() == before

    # --- ADR-0393 §2:3, §4:2: every score is one a write may carry ---------------------

    @pytest.mark.parametrize(
        "reach",
        [PeopleSet.named(groups=("group:household",))],
        ids=["group"],
    )
    async def test_a_score_no_write_may_carry_is_refused_by_add(
        self, store: MemoryStore, reach: PeopleSet
    ) -> None:
        """ADR-0393 §2:3: a score naming a group is refused, with nothing written, an
        episode's and a memory's alike (another person: ADR-0429 §5:1 admits them)."""
        for record in (_semantic("t", "distinctive"), _episode("e", "distinctive episode")):
            with pytest.raises(MemoryStoreError):
                await store.add(record.model_copy(update={"score": _viewed_by(reach)}))

        assert await store.export() == []

    @pytest.mark.parametrize("mode", list(MemoryWriteMode))
    async def test_a_score_no_write_may_carry_is_refused_by_a_batch(
        self, store: MemoryStore, mode: MemoryWriteMode
    ) -> None:
        """ADR-0393 §2:3: one element whose score no write may carry fails the whole batch,
        whatever its mode, and nothing of it is written."""
        await store.add(_semantic("held", "distinctive, held"))
        held = await store.get("held")
        assert held is not None
        before = await store.export()
        score = _viewed_by(PeopleSet.named(groups=("group:household",)))
        refused = (
            held.model_copy(update={"score": score, "content": "distinctive, rewritten"})
            if mode is MemoryWriteMode.IF_UNCHANGED
            else _semantic("new", "distinctive, new").model_copy(update={"score": score})
        )

        with pytest.raises(MemoryStoreError):
            await store.write_atomic(
                [
                    MemoryWrite(record=_semantic("other", "distinctive, other")),
                    MemoryWrite(
                        record=refused,
                        mode=mode,
                        expected_revision=(
                            held.revision if mode is MemoryWriteMode.IF_UNCHANGED else None
                        ),
                    ),
                ]
            )

        assert await store.export() == before

    async def test_each_score_a_write_may_carry_is_written_and_read_back(
        self, store: MemoryStore
    ) -> None:
        """ADR-0393 §2:3, §4:1: anyone, the owner and no one, each kept as written.

        From ADR-0417's format step a record stores its score, so the score is what is
        kept as written, and the reach it derives is each of the three (§9's derivations).
        A person's reach of no one converts to that person alone (§9's note), so the record
        seen by no one is stamped by Unknown with viewers naming no one.
        """
        scores = {
            "anyone": converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement()),
            "owner": OWNERS_STAMPS,
            "no-one": NO_ONES_STAMPS,
        }
        for key, score in scores.items():
            record = _semantic(key, f"distinctive, {key}").model_copy(update={"score": score})
            await store.add(record)

        held = await store.export()
        assert {record.id: record.score for record in held} == scores
        assert {record.id: record.placement.reach for record in held} == {
            "anyone": PeopleSet.anyone(),
            "owner": PeopleSet.owner(),
            "no-one": PeopleSet.no_one(),
        }

    # --- ADR-0395 §2:5, §3:5, §4:1: every say and level is one a write may carry -------

    @pytest.mark.parametrize(
        "score",
        [
            Score.of(
                Stamp(
                    speaker="person:sam",
                    viewers=Viewers.named(("person:sam",)),
                    sureness=Sureness.NORMAL,
                )
            ),
            Score.of(
                Stamp(
                    speaker=OWNER_PERSON_ID,
                    viewers=Viewers.named((OWNER_PERSON_ID,)),
                    sureness=Sureness.WEAK,
                ),
                Stamp(
                    speaker="person:sam",
                    viewers=Viewers.named(("person:sam",)),
                    sureness=Sureness.WEAK,
                ),
            ),
            {"stamps": [{"speaker": OWNER_PERSON_ID, "viewers": {"kind": "anyone"}}]},
            Score.model_construct(
                stamps=(
                    Stamp.model_construct(
                        speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness="weak"
                    ),
                )
            ),
        ],
        ids=["another-person", "the-owner-and-another", "a-mapping", "text-for-a-level"],
    )
    async def test_a_say_or_a_level_no_write_may_carry_is_refused(
        self, store: MemoryStore, score: object
    ) -> None:
        """ADR-0395 §2:5: a say naming anyone but the owner, or a field built round its
        type's validation, is refused by ``add`` and by a batch, with nothing written, an
        episode's and a memory's alike.

        From ADR-0417's format step the say and the level are derived from the stored
        score (§9:2), so what is refused is a score whose speakers name another person
        (§10:2), or one built round its type's validation.
        """
        for record in (_semantic("t", "distinctive"), _episode("e", "distinctive episode")):
            refused = record.model_construct(**{**dict(record), "score": score})
            with pytest.raises(MemoryStoreError):
                await store.add(refused)
            with pytest.raises(MemoryStoreError):
                await store.write_atomic([MemoryWrite(record=refused)])

        assert await store.export() == []

    async def _refused_and_honest_written(
        self, store: MemoryStore, refused: EpisodicMemory, honest: EpisodicMemory
    ) -> None:
        """``refused`` is refused by ``add`` and by a batch with nothing written, and
        ``honest``, the record it was copied from, is written and read back whole."""
        with pytest.raises(MemoryStoreError):
            await store.add(refused)
        with pytest.raises(MemoryStoreError):
            await store.write_atomic([MemoryWrite(record=refused)])
        assert await store.export() == []

        await store.add(honest)
        held = await store.get(honest.id)
        assert isinstance(held, EpisodicMemory)
        assert held.processing_record == honest.processing_record

    @pytest.mark.parametrize("kind", ["episode", "memory", "story", "running"])
    async def test_a_referent_copied_round_its_required_score_is_refused(
        self, store: MemoryStore, kind: Literal["episode", "memory", "story", "running"]
    ) -> None:
        """ADR-0417 §6:2 (the last round's adversarial 2 on tree ``44ed76ddc7f4``): an
        episode holding a referent whose kind requires a score, copied to none round its
        validator, is refused at the store's boundary, by ``add`` and by a batch, and
        nothing is written; one its decoder could not read back."""
        understood = _activation_episode_alone(
            "e",
            ChannelIdentity(channel_type="informational_event", instance_id="source"),
            completed=True,
        )
        assert understood.processing_record is not None
        held = UnderstandingReferent(
            kind=kind, id="m1", source="event", excerpt="", score=OWNERS_STAMPS
        )
        version = ActivationUnderstanding(
            version=1,
            recorded_at=_OCCURRED,
            producer=UnderstandingProducer.INTERPRETATION,
            meaning="the user asked for the exact input again",
            meaning_referents=(held,),
            score=reach_score(None),
        )
        record = understood.processing_record.model_copy(
            update={"understanding": (version,), "understanding_omitted": None}
        )
        honest = _with_its_parts(understood.model_copy(update={"processing_record": record}))
        assert honest.processing_record is not None
        copied = version.model_copy(
            update={"meaning_referents": (held.model_copy(update={"score": None}),)}
        )
        refused = honest.model_copy(
            update={
                "processing_record": honest.processing_record.model_copy(
                    update={"understanding": (copied,)}
                )
            }
        )
        with pytest.raises(ValidationError):
            EpisodicMemory.model_validate_json(refused.model_dump_json())

        await self._refused_and_honest_written(store, refused, honest)

    @pytest.mark.parametrize(
        "copied", ["a-position-twice", "positions-out-of-order", "beside-recorded-messages"]
    )
    async def test_a_trigger_copied_round_its_message_scores_order_is_refused(
        self, store: MemoryStore, copied: str
    ) -> None:
        """ADR-0417 §6's row, §6:2 (the last round's adversarial 4 on tree
        ``44ed76ddc7f4``): an episode whose trigger's messages' scores are copied round
        ``_the_scores_are_one_per_message`` (a position twice, positions out of order,
        or scores beside messages it records), its score holding every stamp of them, is
        refused at the store's boundary, by ``add`` and by a batch, and nothing is
        written; one its decoder could not read back."""
        base = _activation_episode("e")
        assert base.processing_record is not None
        trigger = base.processing_record.trigger
        first = RecordedMessageScore(position=1, score=trigger.score)
        second = RecordedMessageScore(position=2, score=trigger.score)
        scored = RecordedChannelTrigger.model_validate(
            dict(trigger) | {"message_scores": (first, second)}
        )
        honest = base.model_copy(
            update={
                "processing_record": base.processing_record.model_copy(update={"trigger": scored})
            }
        )
        message = RecordedInputMessage(text="exact input", sent_at=_OCCURRED, score=trigger.score)
        update: dict[str, dict[str, object]] = {
            "a-position-twice": {"message_scores": (first, first)},
            "positions-out-of-order": {"message_scores": (second, first)},
            "beside-recorded-messages": {"messages": (message,)},
        }
        lying = scored.model_copy(update=update[copied])
        refused = honest.model_copy(
            update={
                "processing_record": base.processing_record.model_copy(update={"trigger": lying})
            }
        )
        with pytest.raises(ValidationError):
            EpisodicMemory.model_validate_json(refused.model_dump_json())

        await self._refused_and_honest_written(store, refused, honest)

    @pytest.mark.parametrize(
        ("held", "written"),
        [
            ((Say.owner_with_a_stranger(), Sureness.WEAK), (Say.owner(), Sureness.WEAK)),
            ((Say.owner(), Sureness.WEAK), (Say.owner(), Sureness.NORMAL)),
            ((Say.owner(), Sureness.WEAK), (Say.owner(), LOWERS_NOTHING)),
        ],
        ids=["takes-out-the-stranger", "raises-the-level", "drops-the-level"],
    )
    async def test_no_write_takes_anyone_out_of_a_say_or_raises_a_level(
        self,
        store: MemoryStore,
        held: tuple[Say, LevelField],
        written: tuple[Say, LevelField],
    ) -> None:
        """ADR-0395 §3:5: a write over a stored record that takes anyone out of its say or
        raises its level is refused, by ``add`` and by a batch, and the record stands."""
        stored = rescored(_semantic("t", "distinctive"), say=held[0], level=held[1])
        await store.add(stored)
        current = await store.get("t")
        assert current is not None
        before = await store.export()
        lowered = rescored(current, say=written[0], level=written[1])

        with pytest.raises(MemoryStoreError):
            await store.add(lowered)
        with pytest.raises(MemoryStoreError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=lowered,
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=current.revision,
                    )
                ]
            )

        assert await store.export() == before

    async def test_a_write_that_widens_a_say_and_lowers_a_level_is_kept(
        self, store: MemoryStore
    ) -> None:
        """ADR-0395 §3:5: a fold's result, the says taken together and the lower level.

        The fold takes the stored score and the write's own together (ADR-0437 §1:2,
        ADR-0417 §4:5), so no stored stamp is dropped (§1:3), and the whole score reads back.
        """
        await store.add(
            rescored(_semantic("t", "distinctive"), say=Say.owner(), level=Sureness.NORMAL)
        )
        current = await store.get("t")
        assert current is not None
        # A person at ``none`` comes back a stranger (ADR-0417 §9's note), so the lower
        # level the fold keeps is ``weak``.
        contribution = rescored(current, say=Say.owner_with_a_stranger(), level=Sureness.WEAK)
        folded = scores_together(current.score, contribution.score)
        assert set(current.score.stamps) < set(folded.stamps)
        await store.add(current.model_copy(update={"score": folded}))

        read = await store.get("t")
        assert read is not None
        assert read.score == folded
        assert (read.say, read.level) == (Say.owner_with_a_stranger(), Sureness.WEAK)

    @pytest.mark.parametrize("dropped", ["the-stranger-and-the-weak", "the-weak"])
    async def test_a_write_that_drops_a_stored_stamp_the_say_or_level_rests_on_is_refused(
        self, store: MemoryStore, dropped: str
    ) -> None:
        """ADR-0437 §1:3 under ADR-0395 §3:5: a replacement of a folded score that drops a
        stamp its say or level rests on, the stranger's or the owner's at ``weak``, takes
        someone out of its say or raises its level, so it is refused, by ``add`` and by a
        batch, and the record stands whole."""
        await store.add(
            rescored(_semantic("t", "distinctive"), say=Say.owner(), level=Sureness.NORMAL)
        )
        stored = await store.get("t")
        assert stored is not None
        contribution = rescored(stored, say=Say.owner_with_a_stranger(), level=Sureness.WEAK)
        await store.add(
            stored.model_copy(update={"score": scores_together(stored.score, contribution.score)})
        )
        current = await store.get("t")
        assert current is not None
        before = await store.export()
        # The fold's stamps less the owner's at ``weak``, which raises its level, and less
        # Unknown's too, which takes the stranger out of its say besides.
        dropping = Score(
            stamps=tuple(
                stamp
                for stamp in current.score.stamps
                if stamp.sureness is not Sureness.WEAK
                and (dropped == "the-weak" or stamp.speaker is not UNKNOWN)
            )
        )
        assert set(dropping.stamps) < set(current.score.stamps)
        replacing = current.model_copy(update={"score": dropping})

        with pytest.raises(MemoryStoreError):
            await store.add(replacing)
        with pytest.raises(MemoryStoreError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=replacing,
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=current.revision,
                    )
                ]
            )

        assert await store.export() == before

    # --- ADR-0394 §3:2, §4:6: each run's shown, and the re-run --------------------------

    @pytest.mark.parametrize("run", ["understanding", "round", "digest"])
    @pytest.mark.parametrize(
        "shown",
        [PeopleSet.named(groups=("group:household",))],
        ids=["group"],
    )
    async def test_a_shown_no_write_may_carry_is_refused(
        self, store: MemoryStore, run: str, shown: PeopleSet
    ) -> None:
        """ADR-0393 §2:3 over ADR-0394 §3:2: a run's shown naming a group is refused with
        nothing written, by ``add`` and by a batch, as a score is (another person: ADR-0429
        §5:1 admits them).

        From ADR-0417's format step a run stores its score and derives its shown (§9:2),
        so the run is scored with viewers naming them (:func:`_viewed_by`).
        """
        refused = _with_runs(_open_episode("e"), shown={run: _viewed_by(shown)})

        with pytest.raises(MemoryStoreError):
            await store.add(refused)
        with pytest.raises(MemoryStoreError):
            await store.write_atomic([MemoryWrite(record=refused)])

        assert await store.export() == []

    async def test_each_runs_shown_and_the_rerun_are_written_and_read_back(
        self, store: MemoryStore
    ) -> None:
        """ADR-0394 §3:2, §4:6: anyone, the owner and no one, each kept on its run as
        written, and the re-run kept beside the first pass's recall."""
        written = _with_runs(
            _open_episode("e"),
            shown={
                "understanding": PeopleSet.anyone(),
                "round": PeopleSet.owner(),
                "digest": PeopleSet.no_one(),
            },
            rerun=True,
        )

        await store.add(written)

        held = await store.get("e")
        assert isinstance(held, EpisodicMemory)
        assert held.processing_record == written.processing_record

    async def test_a_run_and_a_record_written_without_them_hold_none(
        self, store: MemoryStore
    ) -> None:
        """ADR-0394 §3:3, §4:6: absent by default, so a record no build fills reads back
        with every shown anyone, derived from its run's score (ADR-0417 §9:2), and no
        re-run."""
        await store.add(_with_runs(_open_episode("e"), shown={}))

        held = await store.get("e")
        assert isinstance(held, EpisodicMemory)
        processing = held.processing_record
        assert processing is not None
        assert [one.shown for one in processing.understanding] == [PeopleSet.anyone()]
        assert [one.shown for one in processing.rounds] == [PeopleSet.anyone()]
        assert [one.shown for one in processing.digests] == [PeopleSet.anyone()]
        assert processing.rerun is None

    async def test_the_shared_things_and_the_owners_domain_are_written(
        self, store: MemoryStore
    ) -> None:
        """ADR-0383 §2:3: the two homes a write may carry in this milestone."""
        await store.write_atomic(
            [
                MemoryWrite(record=_semantic("a", "distinctive, the owner's")),
                MemoryWrite(record=_shared(_semantic("b", "distinctive, shared"))),
            ]
        )

        held = {record.id: record.home for record in await store.export()}
        assert held == {"a": RecordHome.owners(), "b": RecordHome.shared()}

    # --- ADR-0383 §4:6, §4:7: a write stays in its home ---------------------------------

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    @pytest.mark.parametrize(
        ("kind", "held_home"),
        [("episode", "owners"), ("memory", "owners"), ("memory", "shared")],
    )
    async def test_a_write_changing_a_stored_records_home_is_refused(
        self, store: MemoryStore, kind: str, held_home: str, door: str
    ) -> None:
        """ADR-0383 §4:6: no write changes a record's home, on ``add`` and every batch
        mode that lands on a stored record, the batch refused whole and nothing written;
        the same write keeping the home lands.

        From ADR-0417's format step the home is derived from the score, the owner's
        domain where the owner speaks (§9's derivations), so a move out of it takes the
        owner out of the record's say and may be refused as that (ADR-0395 §3:5) before
        its home is judged: refused all the same, as a store error. Read on derived homes
        (ADR-0431 §2:4): an episode toward the shared things, and a memory either way. An
        episode toward the owner's domain is the one move accepted, the test below."""
        home = RecordHome.owners() if held_home == "owners" else RecordHome.shared()
        other = RecordHome.shared() if held_home == "owners" else RecordHome.owners()
        base = _episode("t") if kind == "episode" else _semantic("t", "distinctive, held")
        held = rescored(base, home=home)
        await store.add(held)
        before = await store.export()

        moved = rescored(held, home=other).model_copy(update={"content": "distinctive, moved"})
        refusal = CrossHomeWriteError if held_home == "shared" else MemoryStoreError
        with pytest.raises(refusal):
            await _replace(store, moved, door, companion=door != "add")
        assert await store.export() == before

        await _replace(store, held.model_copy(update={"content": "distinctive, kept"}), door)
        kept = await store.get("t")
        assert kept is not None
        assert (kept.home, kept.content) == (home, "distinctive, kept")

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_an_episodes_write_moving_it_from_the_shared_things_to_the_owners_lands(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0431 §2:3: the one move a derived home makes, for the length of the build.

        A later write of an episode whose score holds the owner's stamp, the stored one's
        not, is accepted on ``add`` and every batch mode that lands on a stored record,
        and the episode's derived home moves from the shared things to the owner's domain.
        """
        held = rescored(_episode("t"), home=RecordHome.shared())
        await store.add(held)
        assert held.home == RecordHome.shared()

        moved = scores_together(held.score, OWNERS_STAMPS)
        await _replace(
            store,
            held.model_copy(update={"score": moved, "content": "distinctive, moved"}),
            door,
        )

        landed = await store.get("t")
        assert landed is not None
        assert (landed.home, landed.content) == (RecordHome.owners(), "distinctive, moved")

    @pytest.mark.parametrize("door", ["add", "upsert", "insert_if_absent"])
    @pytest.mark.parametrize("pointer", ["support", "confirmation", "track_record", "label"])
    async def test_a_memory_whose_evidence_points_at_an_episode_of_another_home_is_refused(
        self, store: MemoryStore, pointer: str, door: str
    ) -> None:
        """ADR-0383 §4:7: a memory names no episode of another home this store holds, as
        a support, a track-record entry or a situation label; refused with nothing
        written, and the same memory naming an episode of its own home lands."""
        await _two_homes(store)
        before = await store.export()

        with pytest.raises(CrossHomeWriteError):
            await _written(store, _naming_episode(pointer, _THEIRS), door, companion=door != "add")
        assert await store.export() == before

        await _written(store, _naming_episode(pointer, _OURS), door)
        assert await store.get("m") is not None

    @pytest.mark.parametrize("door", ["add", "upsert", "insert_if_absent"])
    @pytest.mark.parametrize("lineage", ["successor", "replaces"])
    async def test_a_memory_whose_lineage_names_a_memory_of_another_home_is_refused(
        self, store: MemoryStore, lineage: str, door: str
    ) -> None:
        """ADR-0383 §4:7: a memory succeeded by, or replacing, a memory of another home is
        refused with nothing written; naming one of its own home lands."""
        await store.add(_semantic("ours", "distinctive, ours"))
        await store.add(_shared(_semantic("theirs", "distinctive, theirs")))
        before = await store.export()

        with pytest.raises(CrossHomeWriteError):
            await _written(store, _naming_memory(lineage, "theirs"), door, companion=door != "add")
        assert await store.export() == before

        await _written(store, _naming_memory(lineage, "ours"), door)
        assert {record.id for record in await store.export()} == {"m", "ours", "theirs"}

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_an_episode_taken_over_by_an_episode_of_another_home_is_refused(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0383 §4:7, ADR-0352 §5:2: the revision freezing a handed-over episode names
        its taker by activation, whose episode is ``activation:<id>`` (ADR-0283 §2); a
        taker of another home is refused with nothing written, one of its own lands."""
        await _two_homes(store)
        opened = _open_episode("episode", channel=_CONVERSATION_A)
        await store.add(opened)
        stopped = {
            "status": ProcessingStatus.INTERRUPTED,
            "reason": ProcessingReason.STOPPED,
            "ended_at": _OCCURRED,
            "understanding_omitted": UnderstandingOmission.NOT_REACHED,
            "stages": ended_pass(_OCCURRED, ControllerRule.STOPPED),
        }

        def frozen(taker: str) -> EpisodicMemory:
            return _revised(
                opened,
                processing={**stopped, "taken_over_by": taker},
                content=_ANY,
                placement=Placement(),
            )

        with pytest.raises(CrossHomeWriteError):
            await _replace(store, frozen("act-theirs"), door, companion=door != "add")
        assert await store.get("companion") is None
        assert _unstamped_or_none(await store.get("episode")) == opened

        await _replace(store, frozen("act-ours"), door)
        assert _unstamped_or_none(await store.get("episode")) == frozen("act-ours")

    @pytest.mark.parametrize("door", ["add", "upsert", "insert_if_absent"])
    async def test_an_episode_holding_an_input_taken_from_another_home_is_refused(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0383 §4:7, ADR-0349 §7:7: an input joined from another activation names
        it, and one taken from an activation of another home is refused with nothing
        written; one taken from its own home lands."""
        await _two_homes(store)
        merged = _activation_episode("merged")
        assert merged.processing_record is not None
        place = ChannelIdentity(channel_type="conversation", instance_id="c-1")

        def holding(taken: str) -> EpisodicMemory:
            joined = JoinedInput(
                joined_at=_OCCURRED,
                channel=place,
                messages=(
                    RecordedInputMessage(
                        text="and for four",
                        sent_at=_OCCURRED,
                        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                    ),
                ),
                taken_over_from=taken,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            )
            assert merged.processing_record is not None
            record = merged.processing_record.model_copy(update={"joined": (joined,)})
            return merged.model_copy(update={"processing_record": record})

        before = await store.export()
        with pytest.raises(CrossHomeWriteError):
            await _written(store, holding("act-theirs"), door, companion=door != "add")
        assert await store.export() == before

        await _written(store, holding("act-ours"), door)
        assert _unstamped_or_none(await store.get("merged")) == holding("act-ours")

    async def test_names_inside_one_batch_are_judged_by_the_homes_the_batch_writes(
        self, store: MemoryStore
    ) -> None:
        """ADR-0383 §4:7: a batch that would leave a record naming another of another home
        is refused whole, where both are in the batch; the same batch of one home lands."""
        episode = _episode("activation:act-new", "distinctive, new episode")
        naming = memory("m", "distinctive, naming", said_support("activation:act-new"))

        with pytest.raises(CrossHomeWriteError):
            await store.write_atomic(
                [
                    MemoryWrite(record=_shared(episode)),
                    MemoryWrite(record=naming),
                ]
            )
        assert await store.export() == []

        await store.write_atomic([MemoryWrite(record=episode), MemoryWrite(record=naming)])
        assert {record.id for record in await store.export()} == {"activation:act-new", "m"}

    async def test_a_name_of_a_record_this_store_does_not_hold_is_not_judged_by_home(
        self, store: MemoryStore
    ) -> None:
        """ADR-0383 §4:7 judges a name of a record the store holds; whether a support's
        episode is held is the writer's check (ADR-0328 §4:7), so the store writes it."""
        await store.add(_shared(memory("m", "distinctive, naming", said_support(_THEIRS))))

        assert await store.get("m") is not None

    # --- ADR-0388 §2: a withholding store judges a name a write adds ----------------

    @pytest.mark.parametrize("door", ["add", "insert_if_absent"])
    @pytest.mark.parametrize("pointer", list(_ADDED_NAMES))
    async def test_a_withheld_name_and_one_never_written_are_refused_alike(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], pointer: str, door: str
    ) -> None:
        """ADR-0388 §2:1, §2:3: one refusal for a name the sight does not see and one never written.

        Through a run over the owner's domain, which does not see the shared things, a
        write adding a name of an episode of the shared things is refused with
        ``UnresolvedEvidenceError`` naming it, by the same message as the same write to a
        store from which that episode was deleted, and never as a write across homes.
        Nothing is written in either. Unbound, the same write lands (ADR-0383 §4:8 stands
        for an unbound store's writes, #3727).
        """
        world, holding_only = (
            sight_store_factory(SightMode.WITHHOLD),
            sight_store_factory(SightMode.WITHHOLD),
        )
        for store in (world, holding_only):
            await _named_homes(store)
        assert await holding_only.delete(_THEIRS) is True
        befores = [await world.export(), await holding_only.export()]

        refusals: list[UnresolvedEvidenceError] = []
        for store in (world, holding_only):
            with pytest.raises(UnresolvedEvidenceError) as refused:
                await _written(store.bound(_OWNERS_RUN), _ADDED_NAMES[pointer](_THEIRS), door)
            refusals.append(refused.value)

        assert [await world.export(), await holding_only.export()] == befores
        assert type(refusals[0]) is type(refusals[1]) is UnresolvedEvidenceError
        assert str(refusals[0]) == str(refusals[1])
        assert list(refusals[0].unresolved_ids) == list(refusals[1].unresolved_ids) == [_THEIRS]
        await _written(holding_only, _ADDED_NAMES[pointer](_THEIRS), door)

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_a_name_the_record_already_carries_is_not_judged_again(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], door: str
    ) -> None:
        """ADR-0388 §2:2: a later write to a memory whose support's episode is gone lands.

        The memory rests on an episode since deleted; rewritten through a withholding
        bound store with a track-record entry added, the support's episode is a name the
        record stored under its id already carries, so it is not judged again. The
        entry's episode, which the store holds, resolves.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _named_homes(store)
        await store.add(_episode(_GONE, "distinctive, gone"))
        await store.add(memory("m", "distinctive, resting", said_support(_GONE)))
        assert await store.delete(_GONE) is True
        stored = await store.get("m")
        assert isinstance(stored, Memory)
        entry = TrackRecordEntry(
            episode=_OURS,
            relied_at=_REVISED,
            held_up=True,
            recorded_at=_REVISED,
            recorded_by=MemoryWriterName.OBSERVER,
        )
        later = stored.model_copy(update={"track_record": (entry,)})

        await _replace(store.bound(_OWNERS_RUN), later, door)

        written = await store.get("m")
        assert isinstance(written, Memory)
        assert [one.episode for one in written.track_record] == [_OURS]
        assert written.supports == stored.supports

    @pytest.mark.parametrize("asking", ["act-gone", 'act-"gonè"/'], ids=["plain", "escaped"])
    @pytest.mark.parametrize("door", ["add", "insert_if_absent"])
    async def test_a_dispute_copying_a_held_memorys_confirmation_whose_asking_episode_is_gone(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], door: str, asking: str
    ) -> None:
        """ADR-0388 §2:2 (ADR-0345 §3:5, §3:8): a support copied from a held memory lands.

        A held memory rests on a confirmation whose asking activation's episode has since
        been deleted. A new memory carrying the same confirmation, as a dispute copies
        one, adds no name: a record the store holds already carries it. The same
        confirmation on a new memory where no held record carries it is refused. An
        asking activation whose id a JSON encoder escapes is found alike.
        """
        gone = f"activation:{asking}"
        store = sight_store_factory(SightMode.WITHHOLD)
        await _named_homes(store)
        await store.add(_episode(gone, "distinctive, the question"))
        asked = confirmed_support(_OURS, asking_activation=asking)
        await store.add(memory("held", "distinctive, confirmed", asked))
        assert await store.delete(gone) is True
        bound = store.bound(_OWNERS_RUN)

        await _written(bound, memory("dispute", "distinctive, disputed", asked), door)

        assert await store.get("dispute") is not None
        assert await store.delete("held") is True
        assert await store.delete("dispute") is True
        with pytest.raises(UnresolvedEvidenceError) as refused:
            await _written(bound, memory("again", "distinctive, again", asked), door)
        assert list(refused.value.unresolved_ids) == [gone]
        assert await store.get("again") is None

    @pytest.mark.parametrize("door", ["add", "insert_if_absent"])
    @pytest.mark.parametrize("pointer", list(_ADDED_NAMES))
    async def test_a_name_held_of_another_home_is_refused_as_today(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], pointer: str, door: str
    ) -> None:
        """ADR-0388 §2:3: a name resolving to a held record of another home crosses homes.

        Through the owner's work, which sees both homes, the name of an episode of the
        shared things is refused with ``CrossHomeWriteError``, nothing written, as the
        unbound store refuses it.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _named_homes(store)
        before = await store.export()

        for one in (store.bound(SIGHTS["owners-work"]), store):
            with pytest.raises(CrossHomeWriteError):
                await _written(one, _ADDED_NAMES[pointer](_THEIRS), door)
        assert await store.export() == before

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    @pytest.mark.parametrize("lineage", ["taker", "joined"])
    async def test_a_takeover_lineage_naming_a_deleted_episode_is_written_the_capture_kept(
        self, sight_store_factory: Callable[[SightMode], MemoryStore], lineage: str, door: str
    ) -> None:
        """ADR-0388 §2:5: a work's capture writes its own episode's takeover lineage.

        Through the owner's work, the freezing write of its own episode naming, as the
        activation that took it over or one a joined input was taken from, an activation
        whose episode was deleted lands, the capture kept. The same lineage on an episode
        that is not the work's own is refused, and on its own episode a name resolving
        to a held episode of another home is still refused across homes.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _named_homes(store)
        await store.add(_episode(_GONE, "distinctive, the taker"))
        assert await store.delete(_GONE) is True
        bound = store.bound(SIGHTS["owners-work"])
        own = _open_episode(_OWN_EPISODE, channel=_CONVERSATION_A)
        other = _open_episode("activation:another-work", channel=_CONVERSATION_A)
        for opened in (own, other):
            await store.add(opened)

        await _replace(bound, _taken_over(own, lineage, _GONE), door)

        assert _unstamped_or_none(await store.get(_OWN_EPISODE)) == _taken_over(own, lineage, _GONE)
        # Another name, since the own episode now carries the first (§2:2).
        with pytest.raises(UnresolvedEvidenceError) as refused:
            await _replace(bound, _taken_over(other, lineage, _ALSO_GONE), door)
        assert list(refused.value.unresolved_ids) == [_ALSO_GONE]
        assert _unstamped_or_none(await store.get(other.id)) == other
        crossed = sight_store_factory(SightMode.WITHHOLD)
        await _named_homes(crossed)
        await crossed.add(own)
        with pytest.raises(CrossHomeWriteError):
            await _replace(
                crossed.bound(SIGHTS["owners-work"]), _taken_over(own, lineage, _THEIRS), door
            )
        assert _unstamped_or_none(await crossed.get(_OWN_EPISODE)) == own

    async def test_the_owners_sight_judges_a_name_a_write_adds_in_either_build(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """ADR-0385 §3:5 with ADR-0388 §2:1: bound to the owner's sight, a store built to
        count withholds, so a name of a record that sight does not see is refused as one
        never written; a name it sees lands, and the same store bound to a run counts, so
        there a name never written is not judged."""
        store = sight_store_factory(SightMode.COUNT)
        await _named_homes(store)
        owners = store.bound(_OWNERS_ACTS["from-the-owners-domain"])

        with pytest.raises(UnresolvedEvidenceError) as refused:
            await owners.add(_naming_episode("support", _THEIRS))
        assert list(refused.value.unresolved_ids) == [_THEIRS]
        assert await store.get("m") is None
        await owners.add(_naming_episode("support", _OURS))
        assert await store.get("m") is not None
        await store.bound(_OWNERS_RUN).add(
            memory("counted", "distinctive, counted", said_support(_GONE))
        )
        assert await store.get("counted") is not None

    async def test_a_counting_store_judges_no_name_a_write_adds(
        self, sight_store_factory: Callable[[SightMode], MemoryStore]
    ) -> None:
        """ADR-0388 §1:2: bound in the counting mode, each write answers as unbound.

        Every write the cases above make, through a store built to count and bound to the
        same sight, gives the same outcome, the same error and message where refused, and
        leaves the same records as the same write to an unbound twin; and no write writes
        a ``sight_counted`` event.
        """
        bound_store = sight_store_factory(SightMode.COUNT)
        twin = sight_store_factory(SightMode.COUNT)
        for one in (bound_store, twin):
            await _named_homes(one)
            await one.add(_open_episode(_OWN_EPISODE, channel=_CONVERSATION_A))
            await one.add(_open_episode("activation:another-work", channel=_CONVERSATION_A))
        own = _open_episode(_OWN_EPISODE, channel=_CONVERSATION_A)
        other = _open_episode("activation:another-work", channel=_CONVERSATION_A)
        writes: list[tuple[Sight, MemoryRecord]] = [
            *((_OWNERS_RUN, make(_THEIRS)) for make in _ADDED_NAMES.values()),
            *((_OWNERS_RUN, make(_GONE)) for make in _ADDED_NAMES.values()),
            *((SIGHTS["owners-work"], make(_THEIRS)) for make in _ADDED_NAMES.values()),
            (SIGHTS["owners-work"], _taken_over(own, "taker", _GONE)),
            (SIGHTS["owners-work"], _taken_over(other, "joined", _GONE)),
        ]

        with structlog.testing.capture_logs() as events:
            bound = [await _outcome(bound_store.bound(sight), record) for sight, record in writes]
        unbound = [await _outcome(twin, record) for _, record in writes]

        assert bound == unbound
        assert "written" in bound
        assert any(outcome.startswith("CrossHomeWriteError") for outcome in bound)
        assert not [event for event in events if event["event"] == "sight_counted"]
        assert await bound_store.export() == await twin.export()

    async def test_the_two_refusals_stay_distinguishable(self, store: MemoryStore) -> None:
        # ADR-0219 §3 and §7: an INSERT_IF_ABSENT collision and a stale IF_UNCHANGED
        # carry different remedies — "re-mint and retry" against "re-read and
        # re-decide" — so neither may be catchable as the other. A caller that
        # re-minted an id here would edit a record the producer made and report an id
        # nobody proposed; one that re-read on a collision would loop forever.
        await store.add(_semantic("t", "the first version"))
        first = await store.get("t")
        assert first is not None
        await store.add(_semantic("t", "the second version"))

        with pytest.raises(MemoryStoreConflictError) as collision:
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "would clobber"),
                        mode=MemoryWriteMode.INSERT_IF_ABSENT,
                    )
                ]
            )
        assert not isinstance(collision.value, MemoryStoreStaleError)

        with pytest.raises(MemoryStoreStaleError) as stale:
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "computed over the first version"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=first.revision,
                    )
                ]
            )
        assert not isinstance(stale.value, MemoryStoreConflictError)
        assert isinstance(stale.value, MemoryStoreError)  # ADR-0028 §5's seam is kept

    async def test_the_revision_issuer_survives_clear(self, store: MemoryStore) -> None:
        """ADR-0219 §1: ``clear`` destroys records and never the issuer.

        Asserted for every binding, durable or not, because the obligation is not a
        durability one: an issuer reset by ``clear`` reissues within one object's
        life. That is the ABA hole §1 closes, arriving through a different door.
        """
        await store.add(_semantic("t", "before the clear"))
        before = await store.get("t")
        assert before is not None
        assert await store.clear() == 1
        await store.add(_semantic("t", "after the clear"))

        with pytest.raises(MemoryStoreStaleError):
            await store.write_atomic(
                [
                    MemoryWrite(
                        record=_semantic("t", "computed over the cleared row"),
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=before.revision,
                    )
                ]
            )

        survivor = await store.get("t")
        assert survivor is not None
        assert survivor.content == "after the clear"

    # --- cancellation (ADR-0060) -------------------------------------------

    #: Whether this implementation acquires nothing whose safety outlives the
    #: coroutine — no connection, lock, spawned task, file handle or transaction
    #: that a ``CancelledError`` could unwind past. ``core.protocols``' clause is
    #: then vacuously satisfied and there is nothing for the case below to
    #: observe. Left ``False``, the suite requires the implementation to prove the
    #: invariant by overriding :meth:`store_suspended_mid_write` — so a new
    #: durable backend that reintroduces ADR-0054's bug fails here rather than
    #: passing a suite that never looked. Opting out is a visible declaration in
    #: the subclass.
    acquires_no_shared_resource: bool = False

    def store_suspended_mid_write(
        self,
    ) -> AbstractAsyncContextManager[SuspendedMidWrite[MemoryStore]]:
        """Supply a store whose named locked operation can be stopped *inside* its resource.

        Override unless :attr:`acquires_no_shared_resource` is set. The suite
        cancels the call while it is suspended and then watches what a second
        caller can reach, which is the only way to tell the fixed code from the
        broken code: pre-ADR-0054 the store raised ``CancelledError`` correctly
        and released the connection anyway, so a case that asserts only
        propagation certifies the bug (ADR-0060 §3).

        The returned :class:`SuspendedMidWrite` carries the store, its
        :class:`ResourceLog`, and an ``arm(operation)`` lever the case calls —
        *after* its preconditions — to hold the next entry into that operation
        (#370, #397). Every distinct ``async with self._lock`` site is a separate
        place the same regression can reappear — the locked *reads* included, since
        ADR-0060 §3 binds any method that acquires the resource — so the case is run
        against each; ``arm``
        is where the implementation says how it stops a given one — a worker
        thread parked mid-SQL, a fake's single modelled resource. Returned as a
        context manager so the subject is disposed of the way that implementation
        needs.

        The :class:`ResourceLog` records each call's time *inside* the resource,
        and the case reads it once the scenario is over. It is not redundant with
        the blocked-caller check below: that one is decisive only where queueing
        is loop-bound (a fake on an ``asyncio.Lock``), while a store whose work
        runs on an executor can leave a second call pending for reasons that have
        nothing to do with the resource. The log settles that case directly.
        """
        raise NotImplementedError

    @pytest.mark.optional_obligation
    @pytest.mark.parametrize("make_op", _CANCELLATION_OPS, ids=lambda op: op().name)
    async def test_a_cancelled_operation_holds_its_resource_until_the_work_finishes(
        self, make_op: Callable[[], _CancellationOp]
    ) -> None:
        """``core.protocols``' cancellation clause, on every locked operation (ADR-0060).

        A cancelled call must not hand the resource to the next caller while the
        work it started is still using it. The second call is what makes this a
        test of the invariant rather than of propagation: a single cancelled call
        in isolation looks identical either way. Run once per locked operation, so
        a regression reintroduced at any one lock site — not just ``add`` — is
        caught.

        **Named for an operation, not a write.** ADR-0060 §3 binds any method that
        acquires the resource; the writes were covered first (#370) and the locked
        reads are the same invariant on the other half of the surface (#397). A
        read that released the connection under cancellation while its worker still
        held it is the identical ADR-0054 hazard, and no write case can see it.

        The first call's *effect* is deliberately not asserted here (the op's
        ``verify`` pins only what a caller may rely on). The clause's third
        paragraph makes it indeterminate to the caller — under ADR-0054's shield a
        cancelled write that reached ``COMMIT`` is durably written — so the two
        calls are independent subjects and what is pinned is that the second is
        whole and the store still serves reads.
        """
        if self.acquires_no_shared_resource:
            pytest.skip("implementation acquires nothing whose safety outlives the coroutine")

        op = make_op()
        async with self.store_suspended_mid_write() as harness:
            store = harness.store
            await op.prepare(store)
            # Arm *after* the preconditions, so a fake arming its one resource
            # suspends the operation under test rather than a setup write.
            suspended = harness.arm(op.name)
            visited_before = harness.log.visits

            first = asyncio.ensure_future(op.first(store))
            second: asyncio.Task[object] | None = None
            try:
                await suspended.reached()
                first.cancel()
                await settle()

                second = asyncio.ensure_future(op.second(store))
                await settle()
                assert not second.done(), _RELEASED_EARLY

                # Again, because deferring one cancellation is not the contract:
                # a second delivered while the deferred wait runs must not escape
                # and unwind out of the resource either (ADR-0054's helper loops
                # on `while not done.is_set()` for exactly this).
                first.cancel()
                await settle()
                assert not second.done(), _RELEASED_EARLY
            finally:
                suspended.release()

            with pytest.raises(asyncio.CancelledError):
                await first
            assert second is not None
            await second

            # Decisive where the blocked-caller check above is not: the two calls
            # were never inside the resource at the same time. A delta, because a
            # fake's preconditions pass through the same logged resource.
            assert not harness.log.overlapped, _RELEASED_EARLY
            assert harness.log.visits - visited_before == 2, (
                "both calls should have reached the resource by now"
            )

            await op.verify(store)

    # --- input observation (ADR-0065) ---------------------------------------

    #: Whether this implementation performs no ``await`` between the coroutine's
    #: first executed line and the point its input is committed — no suspension
    #: window for a caller's mutation to land in. ``core.protocols``' input clause
    #: is then discharged by "do not suspend" and the two cases below reduce to a
    #: post-call assertion, correctly: a write with no window has none to tear in.
    #: Left ``False``, the suite requires the implementation to open that window by
    #: overriding :meth:`store_suspended_at_its_first_await` — so a backend that
    #: reintroduces the #286 tear fails here rather than passing a suite that never
    #: looked. Deliberately *not* the same declaration as
    #: :attr:`acquires_no_shared_resource`: the two clauses are different axes with
    #: different vacuity sets (ADR-0065 §"This is not ADR-0060's axis"), so a store
    #: may well be vacuous under one and live under the other.
    writes_without_suspending: bool = False

    #: The same declaration for the **read** side: whether ``search`` and
    #: ``list_beliefs`` perform no ``await`` between the coroutine's first executed
    #: line and the point their ``Sequence`` filters are read. A separate axis from
    #: :attr:`writes_without_suspending` because the two halves of a store diverge
    #: — the dict-backed implementations reach their filters with no ``await`` at
    #: all, while ``SqliteMemoryStore`` embeds the query and takes its lock first,
    #: which is exactly where #436 lived. Left ``False``, the suite requires the
    #: read window to be opened through the hook below.
    reads_without_suspending: bool = False

    def store_suspended_at_its_first_await(
        self,
    ) -> AbstractAsyncContextManager[tuple[MemoryStore, Callable[[str], SuspendedCall]]]:
        """Supply a store whose next call to a **named operation** stops at its first ``await``.

        Override unless both :attr:`writes_without_suspending` and
        :attr:`reads_without_suspending` are set. The suite runs any preconditions
        the operation needs, then calls the returned ``arm(operation)`` to get the
        :class:`SuspendedCall` lever back — after the preconditions, so a store
        arming its one collaborator suspends the operation under test rather than a
        setup write. The named call must suspend at its own first ``await`` and stay
        there until the case releases it; later calls run free, because the cases go
        on to read the store back.

        **Naming the operation is what makes the hook reach reads** (#436). It
        originally suspended "the next write", which no read-side case could
        position a mutation inside — so ADR-0073 §8 had to state the
        materialise-before-the-first-await discharge as an obligation while
        recording that the suite would not prove it. The operations the cases below
        arm are ``add``, ``write_atomic``, ``search``, ``list_beliefs``, ``get_many``
        and ``get_history``; which collaborator stops each one is the
        implementation's business, and for one store they are not all the same
        collaborator.

        **The position is part of the hook's contract, not the implementer's
        choice** (ADR-0065 §3). A hook fired at method *entry* would let the
        mutation land before the method had read anything, so the store would
        observe one coherent mutated version, the case would pass, and a tear at
        the real window would survive untested. The first ``await`` is exactly the
        boundary the clause draws: a conforming call has taken its one observation
        before that point and cannot be reached by the mutation, while a call that
        reads its argument afterwards answers from the later version. It is also
        well-defined for a *non*-conforming implementation, which matters — a
        conforming one has no later read to position a hook against.

        What to suspend on is implementation-specific — a store's injected
        collaborator, a fake's modelled resource — which is why this is a hook and
        not something the suite can build. It is a real, if small, obligation on
        anything handed to this suite, taken deliberately: ADR-0060 §3 settled the
        same trade for its own hook, and a test-only affordance on the production
        seam would buy observability by widening the contract every consumer
        depends on. Returned as a context manager so the subject is disposed of the
        way that implementation needs.
        """
        raise NotImplementedError

    @contextlib.asynccontextmanager
    async def _observation_subject(
        self, store: MemoryStore, *, vacuous: bool
    ) -> AsyncIterator[tuple[MemoryStore, Callable[[str], SuspendedCall] | None]]:
        """The store the four cases below drive, and the lever arming one of its calls.

        ``None`` for the lever where the implementation declares its axis
        non-suspending (:attr:`writes_without_suspending` for the two writes,
        :attr:`reads_without_suspending` for the two reads); the ``store`` fixture
        is then the subject, since there is no window to open and nothing to build.
        The caller arms *after* its own preconditions, which is why the lever is
        handed out rather than the gate.
        """
        if vacuous:
            yield store, None
            return
        async with self.store_suspended_at_its_first_await() as (subject, arm):
            yield subject, arm

    async def test_add_cannot_tear_on_a_mid_flight_mutation_of_its_record(
        self, store: MemoryStore
    ) -> None:
        """The ``add`` single-element tear is unrepresentable under ADR-0068.

        ADR-0065's input clause guarded ``add`` against the #286 tear, where the
        caller rewrote the record's id/content while the write was suspended and a
        backend that observed the record twice committed a mix of two versions.
        Freezing ``MemoryRecord`` makes that *stimulus* unrepresentable — the very
        point of ADR-0068: the mutation raises rather than tearing, so no backend
        can observe two versions of a single validly-constructed record. The clause
        survives only for the ``Sequence`` arguments (ADR-0068 §4), which
        :meth:`test_write_atomic_derives_everything_from_one_observation_of_its_batch`
        still exercises through the caller-owned, mutable list.
        """
        async with self._observation_subject(store, vacuous=self.writes_without_suspending) as (
            subject,
            arm,
        ):
            gate = None if arm is None else arm("add")
            record = _semantic("obs-add", "alpha alpha alpha")
            async with held_at_its_first_await(gate, subject.add(record)) as call:
                # The tear needed these two rewrites mid-flight; the frozen record
                # refuses both, so there is no second version to commit.
                with pytest.raises(ValidationError):
                    record.id = "obs-add-moved"
                with pytest.raises(ValidationError):
                    record.content = "bravo bravo bravo"
            returned = await call

            stored = await subject.get(returned)
            assert stored is not None, (
                f"add returned {returned!r}, which names no readable row. {_TORN_INPUT}"
            )
            assert _unstamped(stored) == record, _TORN_INPUT  # the one and only version
            assert {r.id for r in await subject.export()} == {returned}, _TORN_INPUT
            await _assert_indexed_from_the_content_it_carries(
                subject, returned, rejected_content="bravo bravo bravo"
            )

    async def test_write_atomic_derives_everything_from_one_observation_of_its_batch(
        self, store: MemoryStore
    ) -> None:
        """``core.protocols``' input clause, on ``write_atomic`` (ADR-0065, ADR-0068 §4).

        Not a rewording of the ``add`` case: freezing removes ``add``'s
        single-element tear, but this argument is a caller-owned ``Sequence``
        whose *container* is mutable whatever its (now-frozen) elements are — so
        the input clause survives here, exactly as ADR-0068 §4 states. The element
        rewrites the older form used (an id collision, a content edit) can no
        longer be made, but the caller can still grow the list while the write is
        suspended. The store must therefore rest its whole outcome on one
        observation of the batch: either it saw the two-element list, or it saw the
        three-element one, and what it commits matches what it returns — never a
        mix of the two observations.
        """
        async with self._observation_subject(store, vacuous=self.writes_without_suspending) as (
            subject,
            arm,
        ):
            gate = None if arm is None else arm("write_atomic")
            first = _semantic("obs-batch-1", "alpha alpha alpha")
            second = _semantic("obs-batch-2", "bravo bravo bravo")
            writes = [MemoryWrite(record=first), MemoryWrite(record=second)]
            before = {write.record.id for write in writes}
            third = MemoryWrite(record=_semantic("obs-batch-3", "delta delta delta"))
            async with held_at_its_first_await(gate, subject.write_atomic(writes)) as call:
                writes.append(third)  # grow the caller's own list while the write is held
                after = {write.record.id for write in writes}
            returned = set(await call)

            committed = {record.id for record in await subject.export()}
            # One observation: what was returned is exactly what was committed, and
            # both correspond to a single reading of the caller's list.
            assert returned == committed, _TORN_INPUT
            assert committed in (before, after), _TORN_INPUT

    # The read side of the same clause (#436). The two cases below assert a
    # *stronger* thing than the two above, and the difference is worth stating
    # because it is not obvious from the clause's wording.
    #
    # A write derives several things from its argument — what it returns, what it
    # persists, what it indexes — so "one observation" is checkable by comparing
    # them, and either version may be the one observed: the cases above accept
    # ``before`` or ``after`` and reject a mix. A read derives *one* answer from
    # *one* filter. There is nothing to compare it against, so an implementation
    # that took its only observation late would return the later version's answer
    # whole — coherent, and invisible to a mix-detecting case. That is why an
    # earlier revision of this file recorded that no read-side clause was
    # available "in a weaker form".
    #
    # What makes them checkable is the *position* the clause fixes rather than the
    # coherence it guarantees. ADR-0065 §1 offers three discharges — do not
    # suspend, do not read the argument after suspending, snapshot on the
    # coroutine's first executed line — and every one of them yields the answer for
    # the filter **as it stood when the work began**. ADR-0073 §8 already required
    # exactly that of ``list_beliefs``, naming ``SqliteMemoryStore.search``'s
    # materialisation "after two suspension points" as the practice that did not
    # supply it. So these cases assert the pre-mutation answer, which is what the
    # ratified position amounts to observationally, and a store that reads its
    # filter only after suspending fails them.

    async def test_search_observes_its_kinds_filter_before_its_first_await(
        self, store: MemoryStore
    ) -> None:
        """``core.protocols``' input clause, on ``search``'s ``kinds`` (ADR-0065, #436).

        ``kinds`` is a caller-owned ``Sequence`` — the weaker of the two shapes
        ADR-0065's Context names, a mutable container of immutable elements: a
        re-read cannot tear a single value but it can change *which* values the
        call sees. Growing the list while the call is suspended must not widen the
        answer, because a conforming ``search`` has observed the filter before it
        suspended.

        Both seeded records match the query, so the filter is the only thing
        deciding the result and a late read is the only way the second one can
        appear in it.
        """
        async with self._observation_subject(store, vacuous=self.reads_without_suspending) as (
            subject,
            arm,
        ):
            await subject.add(_semantic("obs-search-s", "gamma gamma gamma"))
            await subject.add(_episode("obs-search-p", "gamma gamma gamma"))
            kinds = [MemoryKind.MEMORY]
            # Armed after the seeding writes, so the collaborator that stops the
            # read is not spent on a precondition.
            gate = None if arm is None else arm("search")
            async with held_at_its_first_await(gate, subject.search("gamma", kinds=kinds)) as call:
                kinds.append(MemoryKind.EPISODIC)  # grow the caller's own list mid-flight
            found = {record.id for record in (await call).records}

            assert found == {"obs-search-s"}, _LATE_FILTER

    async def test_search_observes_its_bands_filter_before_its_first_await(
        self, store: MemoryStore
    ) -> None:
        """``core.protocols``' input clause, on ``search``'s ``bands`` (ADR-0113 §7).

        The same obligation as the ``kinds`` case above, on the parameter ADR-0113
        adds, and ADR-0113 §7 discharges it the same way: ``bands`` is materialised
        on the coroutine's **first executed line** alongside ``kinds``.

        It is asserted separately rather than folded into the ``kinds`` case because
        the two are materialised by different code — ``SqliteMemoryStore`` folds
        ``bands`` through a source mapping on its way to SQL while ``kinds`` becomes
        a plain ``frozenset`` — so a store can easily observe one early and the
        other late. Both seeded records match the query and pass the kind filter, so
        the band filter is the only thing deciding the result and a late read is the
        only way the second can appear in it.
        """
        async with self._observation_subject(store, vacuous=self.reads_without_suspending) as (
            subject,
            arm,
        ):
            await subject.add(_semantic("obs-band-d", "delta", source=MemorySource.INFERRED))
            await subject.add(_semantic("obs-band-a", "delta", source=MemorySource.EXTERNAL))
            bands = [BeliefBand.DERIVED]
            # Armed after the seeding writes, so the collaborator that stops the
            # read is not spent on a precondition.
            gate = None if arm is None else arm("search")
            async with held_at_its_first_await(gate, subject.search("delta", bands=bands)) as call:
                bands.append(BeliefBand.ATTESTED)  # grow the caller's own list mid-flight
            found = {record.id for record in (await call).records}

            assert found == {"obs-band-d"}, _LATE_FILTER

    async def test_list_beliefs_observes_its_filters_before_its_first_await(
        self, store: MemoryStore
    ) -> None:
        """``core.protocols``' input clause, on ``list_beliefs`` (ADR-0065, ADR-0073 §8).

        ADR-0073 §8 states the obligation — materialise ``bands`` **and** ``kinds``
        before the first ``await`` — and records that the suite of the day could not
        prove it, because the suspension hook named only writes. It can now, so both
        filters are exercised: the two extra records are excluded one by each, so a
        store that re-read either one after suspending returns a wider page.
        """
        async with self._observation_subject(store, vacuous=self.reads_without_suspending) as (
            subject,
            arm,
        ):
            await subject.add(_semantic("obs-list-kept", "epsilon"))
            # Excluded by ``kinds`` alone, and by ``bands`` alone, respectively.
            await subject.add(_episode("obs-list-kind", "epsilon"))
            await subject.add(_semantic("obs-list-band", "epsilon", source=MemorySource.EXTERNAL))
            bands = [BeliefBand.DERIVED]
            kinds = [MemoryKind.MEMORY]
            gate = None if arm is None else arm("list_beliefs")
            async with held_at_its_first_await(
                gate, subject.list_beliefs(bands=bands, kinds=kinds)
            ) as call:
                bands.append(BeliefBand.ATTESTED)
                kinds.append(MemoryKind.EPISODIC)
            listed = {record.id for record in await call}

            assert listed == {"obs-list-kept"}, _LATE_FILTER

    async def test_get_many_observes_its_record_ids_before_its_first_await(
        self, store: MemoryStore
    ) -> None:
        """``core.protocols``' input clause, on ``get_many``'s ``record_ids`` (ADR-0086 §8).

        A second ``Sequence`` argument on this Protocol, so it gets the case
        ``write_atomic``'s already has, or the clause is declared and unenforced.
        It needs its own: none of ``get_many``'s other obligations mutates the
        sequence mid-call, so an implementation that took its lock first and
        materialised the argument afterwards would satisfy every one of them — the
        snapshot, the agreement with ``get``, the collapsed duplicates — while
        answering a later version of the caller's input. Growing the caller's own
        list while the call is suspended must not widen the mapping.

        The second id is stored and readable, so the filter is the only thing
        keeping it out and a late read is the only way it can appear.
        """
        async with self._observation_subject(store, vacuous=self.reads_without_suspending) as (
            subject,
            arm,
        ):
            await subject.add(_semantic("obs-batch-asked", "zeta"))
            await subject.add(_semantic("obs-batch-added", "zeta"))
            record_ids = ["obs-batch-asked"]
            gate = None if arm is None else arm("get_many")
            async with held_at_its_first_await(gate, subject.get_many(record_ids)) as call:
                record_ids.append("obs-batch-added")  # grow the caller's own list mid-flight
            resolved = set(await call)

            assert resolved == {"obs-batch-asked"}, _LATE_FILTER

    async def test_get_history_observes_its_record_ids_before_its_first_await(
        self, store: MemoryStore
    ) -> None:
        """``core.protocols``' input clause, on ``get_history``'s ``record_ids`` (ADR-0065).

        The batch read's case, on the history read's own argument: none of its other
        obligations mutates the sequence mid-call, so an implementation that took its
        lock first and read the argument afterwards would satisfy all of them while
        answering a later version of the caller's input. The added id is a retired
        memory the history read would return, so a late read is the only way it can
        appear.
        """
        async with self._observation_subject(store, vacuous=self.reads_without_suspending) as (
            subject,
            arm,
        ):
            await subject.add(_retired("obs-history-asked", "eta", MemoryOperationKind.END))
            await subject.add(_retired("obs-history-added", "eta", MemoryOperationKind.END))
            record_ids = ["obs-history-asked"]
            gate = None if arm is None else arm("get_history")
            async with held_at_its_first_await(gate, subject.get_history(record_ids)) as call:
                record_ids.append("obs-history-added")  # grow the caller's own list mid-flight
            resolved = set(await call)

            assert resolved == {"obs-history-asked"}, _LATE_FILTER

    # --- the resumable walk (ADR-0114 §8) ------------------------------------
    # Each clause below names the case that can fail, because each has a wrong
    # implementation the neighbouring test waves through. A suite that only walks
    # a store nobody writes to passes an offset masquerading as a position, which
    # is the single defect ADR-0111 §2 spends its longest paragraph on; one that
    # never hands the store an unusable position passes an implementation that
    # raises, which under ADR-0111 §7 would take the hub down over scaffolding.

    async def record_unusable_walk_position(self, store: MemoryStore, walk: str) -> None:
        """Record a position this build cannot use, however this store records one.

        Overridden by every concrete subclass, because *how* a position is stored
        is each implementation's and the contract deliberately says nothing about
        it. The obligation the hook serves is universal — ADR-0114 §4 requires
        discard-and-restart rather than a raise — and it is unreachable from the
        outside, since every position the Protocol hands out is by construction a
        usable one.
        """
        raise NotImplementedError

    async def test_a_walk_with_no_recorded_position_starts_at_the_first_record(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §4: no recorded position means the walk has not started.

        Never a sentinel — there is no integer below the order's floor, and the
        obvious choice silently skips every record at or below it (ADR-0104 §2).
        """
        await store.add(_semantic("w-first", "alpha"))
        await store.add(_semantic("w-second", "bravo"))

        chunk = await store.walk_records("fresh", limit=10)

        assert [record.id for record in chunk.records] == ["w-first", "w-second"]

    async def test_reading_a_chunk_twice_without_advancing_returns_the_same_records(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §1: the chunk read writes nothing.

        Fails an implementation that advances as it reads — the convenient shape,
        and the one that puts the cursor permanently ahead of the caller's effects
        in the direction ADR-0111 §3 forbids.
        """
        await store.add(_semantic("w-a", "alpha"))
        await store.add(_semantic("w-b", "bravo"))

        first = await store.walk_records("twice", limit=1)
        second = await store.walk_records("twice", limit=1)

        assert [r.id for r in first.records] == [r.id for r in second.records] == ["w-a"]
        assert first.position == second.position

    async def test_advancing_moves_the_walk_to_the_following_records(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §1, §3: a walk resumes strictly after the recorded position."""
        for index in range(4):
            await store.add(_semantic(f"w-{index}", "alpha"))

        first = await store.walk_records("forward", limit=2)
        assert first.position is not None
        await store.advance_walk("forward", position=first.position)
        second = await store.walk_records("forward", limit=2)

        assert [r.id for r in first.records] == ["w-0", "w-1"]
        assert [r.id for r in second.records] == ["w-2", "w-3"]

    async def test_a_walk_reaches_every_record_exactly_once(self, store: MemoryStore) -> None:
        """ADR-0114 §1: the order is total, and no chunk repeats another's record."""
        expected = [f"w-{index:02d}" for index in range(7)]
        for record_id in expected:
            await store.add(_semantic(record_id, "alpha"))

        seen = await _walk_to_exhaustion(store, "once", limit=2)

        assert seen == expected

    async def test_advancing_to_a_position_at_or_behind_the_recorded_one_is_a_no_op(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §3: the cursor never moves backwards, and that is not an error.

        A walk is at-least-once, so a resumed run can legitimately hold a stale
        position. Under this clause the worst outcome is repeated work; without it
        the worst outcome is a walk rewound past records the *next* advance skips
        forever, and the two costs are not comparable.
        """
        for index in range(4):
            await store.add(_semantic(f"w-{index}", "alpha"))
        first = await store.walk_records("backwards", limit=1)
        assert first.position is not None
        await store.advance_walk("backwards", position=first.position)
        second = await store.walk_records("backwards", limit=1)
        assert second.position is not None
        await store.advance_walk("backwards", position=second.position)

        await store.advance_walk("backwards", position=first.position)  # behind
        await store.advance_walk("backwards", position=second.position)  # equal

        resumed = await store.walk_records("backwards", limit=1)
        assert [r.id for r in resumed.records] == ["w-2"]

    async def test_two_walk_names_hold_independent_positions(self, store: MemoryStore) -> None:
        """ADR-0114 §5: a position is per walk name, and names are never merged.

        Two names differing only in case are two walks: a store that quietly
        normalised them would merge two jobs' positions and skip records for one.
        """
        for index in range(3):
            await store.add(_semantic(f"w-{index}", "alpha"))
        chunk = await store.walk_records("Job", limit=2)
        assert chunk.position is not None
        await store.advance_walk("Job", position=chunk.position)

        advanced = await store.walk_records("Job", limit=3)
        untouched = await store.walk_records("job", limit=3)

        assert [r.id for r in advanced.records] == ["w-2"]
        assert [r.id for r in untouched.records] == ["w-0", "w-1", "w-2"]

    async def test_a_chunk_carries_no_position_exactly_when_it_examined_nothing(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §1: an absent position is the exhaustion signal, not an empty list."""
        empty = await store.walk_records("exhaustion", limit=5)
        assert empty.position is None
        assert empty.records == ()

        await store.add(_semantic("w-only", "alpha"))
        held = await store.walk_records("exhaustion", limit=5)
        assert held.position is not None
        await store.advance_walk("exhaustion", position=held.position)

        assert (await store.walk_records("exhaustion", limit=5)).position is None

    async def test_clear_leaves_no_walk_resumable(self, store: MemoryStore) -> None:
        """ADR-0114 §4: ``clear`` discards every recorded position with the records.

        Leaving them produces exactly the cursor-disagrees-with-store state
        ADR-0111 §7 has to detect, and not creating it beats detecting it.
        """
        for index in range(3):
            await store.add(_semantic(f"w-{index}", "alpha"))
        chunk = await store.walk_records("cleared", limit=2)
        assert chunk.position is not None
        await store.advance_walk("cleared", position=chunk.position)

        await store.clear()
        await store.add(_semantic("w-after", "alpha"))

        resumed = await store.walk_records("cleared", limit=5)
        assert [r.id for r in resumed.records] == ["w-after"]

    async def test_clear_does_not_reset_the_key_sequence(self, store: MemoryStore) -> None:
        """ADR-0114 §4, §8: a ``clear`` must not rewind the high-water mark.

        The half that makes an in-flight walk safe across a ``clear``. A walker
        holding a chunk's position when another caller empties the store will
        advance to a position ``clear`` already discarded, and nothing compares
        against it because the walk now has none — harmless *only* because every
        record added afterwards is issued a key above it. An implementation that
        reset its mark passes every other clause here and fails this one, leaving
        that stale position sitting above live records no walk would read again.
        """
        for index in range(3):
            await store.add(_semantic(f"w-{index}", "alpha"))
        held = await store.walk_records("survivor", limit=3)
        assert held.position is not None

        await store.clear()
        await store.add(_semantic("w-post-clear", "alpha"))
        await store.advance_walk("survivor", position=held.position)  # the stale advance

        resumed = await store.walk_records("survivor", limit=5)
        assert [r.id for r in resumed.records] == ["w-post-clear"]

    async def record_walk_position_beyond_the_store(self, store: MemoryStore, walk: str) -> None:
        """Record a well-formed position above every key this store has issued.

        A second hook beside :meth:`record_unusable_walk_position`, because the two
        are different failures and only one of them looks broken. A malformed
        position is obviously unusable; a *number* beyond the high-water mark is
        well-formed, parses, compares, and is unreachable forever — which is why it
        needs its own case and its own way in. Unreachable through the Protocol by
        construction: a position is only ever issued for a record that was examined.
        """
        raise NotImplementedError

    async def test_a_walk_restarts_rather_than_raising_on_a_position_beyond_the_store(
        self, store: MemoryStore
    ) -> None:
        """ADR-0111 §7: nothing may resume from a position the contents do not support.

        The dangerous half of ADR-0114 §4's discard rule, and the one a suite that
        only plants *malformed* text never reaches. A number above every key the
        store has ever issued names a range no record can ever occupy — §1's
        guarantee is that each new key exceeds every key already issued — so the
        walk answers "nothing left to examine" on every run while the store fills
        up behind it. That is the silent skip the whole contract exists to prevent,
        arriving through the cursor itself, and it reports success while it happens.

        Records added *after* the bad position is planted are the assertion that
        matters: a store that merely restarted once would pass a weaker check.
        """
        await store.add(_semantic("w-a", "alpha"))
        await store.add(_semantic("w-b", "bravo"))
        await self.record_walk_position_beyond_the_store(store, "beyond")

        first = await store.walk_records("beyond", limit=5)
        await store.add(_semantic("w-c", "charlie"))
        second = await store.walk_records("beyond", limit=5)

        assert [record.id for record in first.records] == ["w-a", "w-b"]
        assert [record.id for record in second.records] == ["w-a", "w-b", "w-c"]

    async def test_a_position_above_the_records_present_is_kept_not_discarded(
        self, store: MemoryStore
    ) -> None:
        """The other side of that rule, and the reason it is keyed on the high-water mark.

        Walking to the end and then deleting the top records leaves a position above
        everything the store now holds, and that position is **good**: ADR-0114 §2
        makes it a bound rather than a reference, and §1's never-reissued key is what
        puts the next record above it. An implementation that ceilinged on the keys
        *present* would pass the case above and rewind this walk, re-reading every
        surviving record — at-least-once, so not unsafe, but it would make a delete
        silently undo a walk's progress.
        """
        for index in range(3):
            await store.add(_semantic(f"w-{index}", "alpha"))
        assert await _walk_to_exhaustion(store, "kept", limit=5) == ["w-0", "w-1", "w-2"]
        assert await store.delete("w-2") is True
        assert await store.delete("w-1") is True

        await store.add(_semantic("w-new", "alpha"))

        resumed = await store.walk_records("kept", limit=5)
        assert [record.id for record in resumed.records] == ["w-new"]

    async def test_an_unsupported_position_stays_discarded_once_the_store_grows_past_it(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §4: *discarded*, not merely ignored while it happens to look wrong.

        The revalidation path, and the reason a bare number is the wrong thing to
        record. A value the store cannot use is refused today; if it survives in a
        form a later read might accept — a raw integer, say, judged only against a
        high-water mark that ordinary inserts keep raising — the very same value
        becomes authoritative later, and the walk reports exhaustion having skipped
        every record beneath it with **no advance having succeeded in between**. An
        implementation that only range-checks on read passes every neighbouring case
        and fails this one.
        """
        await store.add(_semantic("w-a", "alpha"))
        await self.record_unusable_walk_position(store, "revalidated")
        assert [r.id for r in (await store.walk_records("revalidated", limit=99)).records] == [
            "w-a"
        ]

        # Grow the store well past whatever the planted position named, without
        # ever advancing this walk.
        for index in range(_BEYOND_MARGIN + 5):
            await store.add(_semantic(f"w-grown-{index:05d}", "alpha"))

        resumed = await store.walk_records("revalidated", limit=99)

        assert resumed.records[0].id == "w-a", (
            "a position this build refused must stay refused: the walk restarts from "
            "the first record, not from a value that became plausible again"
        )

    async def test_the_chunk_read_stops_at_its_limit_rather_than_scanning_the_tail(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §1: the read's work is bounded by ``limit``, not by what remains.

        Asserted on the *position* rather than by timing, which is what makes it a
        contract case rather than a benchmark: a read that stopped after ``limit``
        records carries the position of the ``limit``-th, and one that walked further
        — to sort the tail, or to fill a chunk — would carry a later one. An
        implementation that materialises every unwalked record before slicing passes
        every other clause here and makes one chunk's cost a function of the whole
        store, which is the unbounded chunk ADR-0111 §4 forbids.
        """
        for index in range(20):
            await store.add(_semantic(f"w-{index:02d}", "alpha"))

        chunk = await store.walk_records("bounded-tail", limit=1)
        assert chunk.position is not None
        await store.advance_walk("bounded-tail", position=chunk.position)

        assert [record.id for record in chunk.records] == ["w-00"]
        # The position is the first record's, so the chunk was bounded there rather
        # than filled from a wider scan.
        assert [r.id for r in (await store.walk_records("bounded-tail", limit=1)).records] == [
            "w-01"
        ]

    async def test_a_walk_restarts_rather_than_raising_on_an_unusable_position(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §4, §8: an unusable cursor is discarded, never a state fault.

        Fails an implementation that treats one as a fault, which under ADR-0111
        §7 would take a resident process down over scaffolding — a cursor holds no
        evidence and answers no query, so discarding one returns nothing wrong to
        any client.
        """
        await store.add(_semantic("w-a", "alpha"))
        await store.add(_semantic("w-b", "bravo"))
        await self.record_unusable_walk_position(store, "damaged")

        chunk = await store.walk_records("damaged", limit=5)

        assert [r.id for r in chunk.records] == ["w-a", "w-b"]

    async def test_a_record_added_mid_walk_is_reached_without_shifting_the_position(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §8: fails an implementation that records an offset and calls it a position.

        An offset is a count into a result set, so a record inserted below it moves
        every later record's number — the defect ADR-0111 §2 spends its longest
        paragraph on, and one a suite that only walks a static store never sees.
        """
        await store.add(_semantic("w-0", "alpha"))
        await store.add(_semantic("w-1", "alpha"))
        chunk = await store.walk_records("growing", limit=2)
        assert chunk.position is not None
        await store.advance_walk("growing", position=chunk.position)

        await store.add(_semantic("w-2", "alpha"))

        assert [r.id for r in (await store.walk_records("growing", limit=5)).records] == ["w-2"]

    async def test_a_key_is_never_reissued_after_a_delete(self, store: MemoryStore) -> None:
        """ADR-0114 §1, §8: the sequence that breaks a merely-unique key.

        Walk to the end, delete the record holding the highest position, add
        another, and the walk must reach it. A bare SQLite ``rowid`` releases the
        deleted number to the next insert, so the new record is issued a position
        the walk has already passed, never returned, and never mentioned — the
        silent skip arriving through the one axis ADR-0111 §2 named as safe.
        """
        await store.add(_semantic("w-0", "alpha"))
        await store.add(_semantic("w-top", "alpha"))
        assert await _walk_to_exhaustion(store, "reissue", limit=5) == ["w-0", "w-top"]

        assert await store.delete("w-top") is True
        await store.add(_semantic("w-new", "alpha"))

        assert [r.id for r in (await store.walk_records("reissue", limit=5)).records] == ["w-new"]

    async def test_a_key_is_never_reissued_after_a_purge(self, store: MemoryStore) -> None:
        """ADR-0114 §8: the same sequence reached through ``purge_expired``.

        Run for its own door because ``purge_expired`` reclaims rows on a path
        ``delete`` does not, and a store that got one right can get the other
        wrong. Letting the newest expiring record be reclaimed is ordinary rather
        than exotic, which is why the clause names both.
        """
        await store.add(_semantic("w-0", "alpha"))
        await store.add(_semantic("w-top", "alpha", expires_at=_LONG_AGO))
        assert await _walk_to_exhaustion(store, "purged", limit=5) == ["w-0"]

        assert await store.purge_expired() == 1
        await store.add(_semantic("w-new", "alpha"))

        assert [r.id for r in (await store.walk_records("purged", limit=5)).records] == ["w-new"]

    async def test_the_walk_never_yields_an_expired_record(self, store: MemoryStore) -> None:
        """ADR-0114 §1: retention binds the walk exactly as it binds ``get``/``search``.

        Otherwise this is the one read in the store that breaches retention, and
        it hands expired content to a producer that writes a *new* durable belief
        from it (ADR-0045 §6).
        """
        await store.add(_semantic("w-gone", "alpha", expires_at=_LONG_AGO))
        await store.add(_semantic("w-live", "alpha"))

        chunk = await store.walk_records("retained", limit=5)

        assert [r.id for r in chunk.records] == ["w-live"]

    async def test_the_walk_never_yields_a_record_outside_its_validity_window(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §1: both ends of the window, as ``get`` and ``search`` enforce them.

        A window-closed record is a belief the user has already corrected; a
        not-yet-open one is not yet believed. Handing either to a consolidator
        resurrects retired content through the one door nobody was watching.
        """
        await store.add(_semantic("w-closed", "alpha", validity=Validity(valid_until=_LONG_AGO)))
        await store.add(_semantic("w-unopened", "alpha", validity=Validity(valid_from=_FAR_FUTURE)))
        await store.add(_semantic("w-live", "alpha"))

        chunk = await store.walk_records("windowed", limit=5)

        assert [r.id for r in chunk.records] == ["w-live"]

    async def test_a_wholly_ineligible_stretch_yields_a_chunk_that_still_carries_a_position(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §8: a dead range advances rather than stalling the walk for good.

        Fails an implementation that returns no position for a range holding
        nothing eligible: a caller reading that as exhaustion stops short forever,
        and one that re-read without advancing would rescan the range every run.
        """
        for index in range(3):
            await store.add(_semantic(f"w-dead-{index}", "alpha", expires_at=_LONG_AGO))
        await store.add(_semantic("w-live", "alpha"))

        dead = await store.walk_records("deadrange", limit=3)
        assert dead.records == ()
        assert dead.position is not None
        await store.advance_walk("deadrange", position=dead.position)

        beyond = await store.walk_records("deadrange", limit=3)
        assert [r.id for r in beyond.records] == ["w-live"]

    async def test_the_chunk_bound_counts_records_examined_not_records_returned(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §1, §8: the bound is on examination, which ADR-0111 §4 forces.

        An implementation that scanned on until it had ``limit`` *eligible*
        records passes every other clause here and has no bound at all: ``limit=1``
        over an all-ineligible tail scans to the end of the store, holding the
        serial loop for as long as that takes with no figure in ``Settings`` that
        would say so.
        """
        for index in range(5):
            await store.add(_semantic(f"w-dead-{index}", "alpha", expires_at=_LONG_AGO))
        await store.add(_semantic("w-live", "alpha"))

        chunks = 0
        seen: list[str] = []
        for _ in range(_WALK_ROUNDS):
            chunk = await store.walk_records("bounded", limit=2)
            if chunk.position is None:
                break
            chunks += 1
            seen.extend(record.id for record in chunk.records)
            await store.advance_walk("bounded", position=chunk.position)

        # Six records, two examined per chunk: three chunks, never one long scan.
        assert chunks == 3
        assert seen == ["w-live"]

    @pytest.mark.parametrize("walk", ["", "   ", "\ud800"], ids=["empty", "blank", "surrogate"])
    async def test_both_walk_operations_refuse_an_inadmissible_name(
        self, store: MemoryStore, walk: str
    ) -> None:
        """ADR-0114 §5, §6a: the same ``ValueError`` on every backend, from both doors.

        Called directly rather than through a validated model, which is how every
        caller reaches it: these aliases are pydantic validators and Python runs
        nothing for an ordinary method call, so the entry check is the whole of the
        enforcement. Without it SQLite raises out of its driver on a lone surrogate
        while an in-memory store accepts it happily.
        """
        with pytest.raises(ValueError, match="walk name"):
            await store.walk_records(walk, limit=5)
        with pytest.raises(ValueError, match="walk name"):
            await store.advance_walk(walk, position=_ANY_POSITION)

    @pytest.mark.parametrize(
        "limit",
        [-1, 0, 2**63, True, 1.5, "5", None],
        ids=["negative", "zero", "over-wide", "bool", "float", "str", "none"],
    )
    async def test_the_chunk_read_refuses_an_inadmissible_limit(
        self, store: MemoryStore, limit: object
    ) -> None:
        """ADR-0114 §6, §6a: exactly an ``int`` in ``[1, 2**63)``, refused not clamped.

        Run against a **non-empty, unexhausted** walk, because that is what makes
        the zero case able to fail: a chunk that examines nothing carries no
        position, and an absent position *means the walk is exhausted*, so a store
        that accepted ``limit=0`` would answer with the exact shape telling a
        caller its walk was finished having read nothing at all.

        ``True`` is the case that matters most and the one a reader would not think
        to write: ``bool`` is an ``int`` subclass, so it satisfies every range
        comparison and would quietly become a one-record chunk. ``-1`` is not
        symmetric with the over-wide end and only one of them looks dangerous —
        SQLite reads ``LIMIT -1`` as *no limit*, so a forwarded argument returns
        the whole store from inside a job whose entire purpose is to be bounded.
        """
        await store.add(_semantic("w-present", "alpha"))

        with pytest.raises(ValueError, match="limit"):
            await store.walk_records("bounds", limit=limit)  # type: ignore[arg-type] # the point

    async def test_the_advance_refuses_another_walks_position_and_changes_nothing(
        self, store: MemoryStore
    ) -> None:
        """ADR-0114 §2, §8: the cross-walk refusal, as *no observable change at all*.

        Run against a walk that **already holds a position**, and asserted on the
        next chunk rather than on the recorded position, because the two weaker
        forms each pass a real defect. Against a fresh ``B`` the case cannot fail
        at all — ``B`` has no position to lose. Asserting only that ``B`` resumes
        *after* its prior position passes an implementation that writes ``A``'s
        position and then raises, since a cursor dragged from 20 to 50 is still
        strictly after 20 while positions 21-50 are gone.
        """
        for index in range(6):
            await store.add(_semantic(f"w-{index}", "alpha"))
        far = await store.walk_records("A", limit=5)
        assert far.position is not None
        await store.advance_walk("A", position=far.position)
        near = await store.walk_records("B", limit=1)
        assert near.position is not None
        await store.advance_walk("B", position=near.position)
        kept = await store.walk_records("B", limit=2)

        with pytest.raises(ValueError, match="issued for walk"):
            await store.advance_walk("B", position=far.position)

        assert await store.walk_records("B", limit=2) == kept

    @pytest.mark.parametrize("position", _MALFORMED_POSITIONS, ids=_MALFORMED_POSITION_IDS)
    async def test_the_advance_refuses_an_invalid_position_and_disturbs_no_walk(
        self, store: MemoryStore, position: object
    ) -> None:
        """ADR-0114 §6a, §8: general over malformation, and every recorded position survives.

        ``model_construct`` bypasses the model's validator — that is what it is for
        — so each of these reaches the store with the declared type satisfied,
        exactly as a real caller's mistake would; building the position through
        validation would test pydantic rather than the store. Each shape reaches a
        different line of a careless implementation: reading ``position.token``
        before validating raises ``AttributeError``, and an ``isinstance``-then-read
        guard passes every case whose token merely has the wrong *value*. Those are
        breaches of §6a rather than variants of it, which is why the assertion is
        on ``ValueError`` and nothing wider.

        **A second, independently progressed walk is watched alongside**, because
        §6a says *every* recorded position survives a refusal and a test watching
        only the named walk passes an implementation that disturbs a sibling's.
        """
        for index in range(6):
            await store.add(_semantic(f"w-{index}", "alpha"))
        for name, size in (("named", 2), ("sibling", 3)):
            chunk = await store.walk_records(name, limit=size)
            assert chunk.position is not None
            await store.advance_walk(name, position=chunk.position)
        kept_named = await store.walk_records("named", limit=9)
        kept_sibling = await store.walk_records("sibling", limit=9)

        with pytest.raises(ValueError):  # noqa: PT011 — the class is the obligation
            await store.advance_walk("named", position=position)  # type: ignore[arg-type] # the point

        assert await store.walk_records("named", limit=9) == kept_named
        assert await store.walk_records("sibling", limit=9) == kept_sibling

    # --- ADR-0283 §1, §3: a channel's episodes, by number ---------------------

    async def test_episodes_are_numbered_by_one_counter_that_never_reissues(
        self, store: MemoryStore
    ) -> None:
        """§1: positive, increasing on insertion, kept by an upsert, released by nothing.

        A deletion, ``purge_expired`` and ``clear`` each remove the highest-numbered
        record before the next insertion, because that is the record whose number a
        store reusing "one more than the largest present" would hand out again. A
        deleted id written back is an insertion, so it takes a fresh number too.
        """
        await store.add(_on_channel("first"))
        await store.add(_semantic("between", "alpha"))
        await store.add(_on_channel("second"))
        await store.add(_on_channel("third"))
        numbers = await _numbers(store, _CHANNEL_A)
        assert list(numbers) == ["first", "second", "third"]
        assert numbers["first"] >= 1
        assert numbers["first"] < numbers["second"] < numbers["third"]

        await store.add(_on_channel("second").model_copy(update={"content": "revised"}))
        assert await _numbers(store, _CHANNEL_A) == numbers

        await store.delete("third")
        await store.add(_on_channel("fourth"))
        after_delete = await _numbers(store, _CHANNEL_A)
        assert list(after_delete) == ["first", "second", "fourth"]
        assert after_delete["fourth"] > numbers["third"]

        await store.delete("first")
        await store.add(_on_channel("first"))
        rewritten = await _numbers(store, _CHANNEL_A)
        assert list(rewritten) == ["second", "fourth", "first"]
        assert rewritten["first"] > after_delete["fourth"]

        await store.add(_on_channel("expired", expires_at=_LONG_AGO))
        expired = (await _numbers(store, _CHANNEL_A))["expired"]
        await store.purge_expired()
        await store.add(_on_channel("after-purge"))
        assert (await _numbers(store, _CHANNEL_A))["after-purge"] > expired

        top = max((await _numbers(store, _CHANNEL_A)).values())
        await store.clear()
        await store.add(_on_channel("after-clear"))
        assert (await _numbers(store, _CHANNEL_A))["after-clear"] > top

    async def test_channel_episodes_reads_the_newest_limit_in_number_order(
        self, store: MemoryStore
    ) -> None:
        """§3:1, §3:2: the tail mode, ascending, with ``total`` over the whole channel.

        The other channels' episodes are interleaved, so a page that took rows by
        number alone would carry them; an episode with no processing record and one
        whose resume trigger names no channel are on no channel at all.
        """
        for index in range(5):
            await store.add(_on_channel(f"a{index}"))
            await store.add(_on_channel(f"b{index}", channel=_CHANNEL_B))
        await store.add(_on_channel("same-instance-other-type", channel=_CONVERSATION_A))
        await store.add(_on_channel("no-channel", channel=None))
        await store.add(_episode("no-processing-record"))

        page = await store.channel_episodes(_CHANNEL_A, limit=3)

        assert [entry.record.id for entry in page.entries] == ["a2", "a3", "a4"]
        assert page.total == 5
        numbers = await _numbers(store, _CHANNEL_A)
        assert [entry.number for entry in page.entries] == [
            numbers["a2"],
            numbers["a3"],
            numbers["a4"],
        ]
        whole = await store.channel_episodes(_CHANNEL_A, limit=1000)
        assert [(entry.record.id, entry.number) for entry in whole.entries] == list(numbers.items())
        assert whole.total == 5
        other = await store.channel_episodes(_CONVERSATION_A, limit=10)
        assert [entry.record.id for entry in other.entries] == ["same-instance-other-type"]
        assert other.total == 1

    async def test_channel_episodes_reads_the_oldest_limit_above_after(
        self, store: MemoryStore
    ) -> None:
        """§3:1: the ``after`` mode, and ``total`` independent of it.

        ``after`` need not be a number on the channel — the observer's watermark is
        any number — and a number above every one issued answers an empty page.
        """
        for index in range(5):
            await store.add(_on_channel(f"a{index}"))
        await store.add(_on_channel("b", channel=_CHANNEL_B))
        await store.add(_on_channel("a5"))
        numbers = await _numbers(store, _CHANNEL_A)
        b_number = (await _numbers(store, _CHANNEL_B))["b"]

        page = await store.channel_episodes(_CHANNEL_A, after=numbers["a1"], limit=2)
        assert [entry.record.id for entry in page.entries] == ["a2", "a3"]
        assert page.total == 6
        page = await store.channel_episodes(_CHANNEL_A, after=b_number, limit=10)
        assert [entry.record.id for entry in page.entries] == ["a5"]
        assert page.total == 6
        for beyond in (numbers["a5"], 2**70):
            page = await store.channel_episodes(_CHANNEL_A, after=beyond, limit=10)
            assert page.entries == ()
            assert page.total == 6

    async def test_channel_episodes_reads_and_counts_every_live_episode(
        self, store: MemoryStore
    ) -> None:
        """ADR-0284 §6:1: no eligibility axis — ``total`` counts every live episode.

        The completed episode is the oldest, under four failed ones that the retired
        flag marked ineligible: each page is cut from all five, and ``total`` is five
        whatever the page.
        """
        await store.add(_on_channel("completed"))
        for index in range(4):
            await store.add(_on_channel(f"failed{index}", completed=False))
        numbers = await _numbers(store, _CHANNEL_A)

        page = await store.channel_episodes(_CHANNEL_A, limit=1)
        assert [entry.record.id for entry in page.entries] == ["failed3"]
        assert page.total == 5
        page = await store.channel_episodes(_CHANNEL_A, limit=5)
        assert [entry.record.id for entry in page.entries] == [
            "completed",
            *(f"failed{i}" for i in range(4)),
        ]
        assert page.total == 5
        page = await store.channel_episodes(_CHANNEL_A, after=numbers["completed"], limit=10)
        assert [entry.record.id for entry in page.entries] == [f"failed{i}" for i in range(4)]
        assert page.total == 5

    async def test_the_reads_take_no_eligibility_axis(self, store: MemoryStore) -> None:
        """ADR-0284 §6:1: ``search`` and ``channel_episodes`` lose the axis."""
        with pytest.raises(TypeError):
            await store.search(_ANY, episode_model_eligible=True)  # type: ignore[call-arg]
        with pytest.raises(TypeError):
            await store.channel_episodes(  # type: ignore[call-arg]
                _CHANNEL_A, limit=1, episode_model_eligible=True
            )

    async def test_liveness_bounds_channel_episodes_and_not_the_enumeration(
        self, store: MemoryStore
    ) -> None:
        """§3:1 reads live episodes; §3:5 enumerates every one the store holds.

        Expired-but-unpurged, window-closed and not-yet-valid episodes are off the
        history read and its ``total``, and all on the enumeration a deletion walks,
        with the failed one — which the history read includes too (ADR-0284 §6:1).
        """
        await store.add(_on_channel("live"))
        await store.add(_on_channel("expired", expires_at=_LONG_AGO))
        await store.add(_on_channel("closed", validity=Validity(valid_until=_LONG_AGO)))
        await store.add(_on_channel("future", validity=Validity(valid_from=_FAR_FUTURE)))
        await store.add(_on_channel("failed", completed=False))

        page = await store.channel_episodes(_CHANNEL_A, limit=10)
        assert [entry.record.id for entry in page.entries] == ["live", "failed"]
        assert page.total == 2
        held = await store.channel_episode_ids(_CHANNEL_A, limit=10)
        assert [entry.episode_id for entry in held] == [
            "live",
            "expired",
            "closed",
            "future",
            "failed",
        ]

    async def test_channel_episode_ids_pages_one_channel_in_number_order(
        self, store: MemoryStore
    ) -> None:
        """§3:5: the lowest ``limit`` above ``after``, from the start where it is ``None``.

        Paged until a read is empty, as §8's deletion walks it, it yields each of the
        channel's episodes once and nothing of another channel's.
        """
        for index in range(5):
            await store.add(_on_channel(f"a{index}"))
            await store.add(_on_channel(f"b{index}", channel=_CHANNEL_B))
        await store.add(_on_channel("other-type", channel=_CONVERSATION_A))

        walked: list[str] = []
        after: int | None = None
        while page := await store.channel_episode_ids(_CHANNEL_A, after=after, limit=2):
            assert len(page) <= 2
            assert [entry.number for entry in page] == sorted(entry.number for entry in page)
            walked.extend(entry.episode_id for entry in page)
            after = page[-1].number
        assert walked == [f"a{index}" for index in range(5)]
        other = await store.channel_episode_ids(_CHANNEL_B, limit=10)
        assert [entry.episode_id for entry in other] == [f"b{index}" for index in range(5)]
        unused = ChannelIdentity(channel_type="informational_event", instance_id="unused")
        assert await store.channel_episode_ids(unused, limit=10) == ()
        assert await store.channel_episode_ids(_CHANNEL_A, after=2**70, limit=10) == ()

    async def test_channel_episodes_returns_the_stored_record_unscored(
        self, store: MemoryStore
    ) -> None:
        """Each entry is the stored episode, stamped, with ``score`` cleared on the copy.

        Cleared because the read ranks nothing, as ``list_beliefs`` clears it; the
        stored record keeps what it was given.
        """
        stored = _on_channel("a").model_copy(update={"relevance": 0.5})
        await store.add(stored)

        (entry,) = (await store.channel_episodes(_CHANNEL_A, limit=1)).entries

        assert entry.record.revision > 0
        assert entry.record.relevance is None
        assert _unstamped(entry.record) == stored.model_copy(update={"relevance": None})
        kept = await store.get("a")
        assert kept is not None
        assert kept.relevance == 0.5

    @pytest.mark.parametrize("limit", [0, 1001, -1, True, 1.0, "1", None])
    async def test_channel_reads_refuse_a_limit_outside_their_bounds(
        self, store: MemoryStore, limit: Any
    ) -> None:
        """§3:2: ``limit`` is a strict integer in ``[1, 1000]`` — ``bool`` is not one.

        ``open_episodes`` is bounded and refused as the channel reads are (ADR-0286
        §12:1).
        """
        with pytest.raises(ValueError, match="limit"):
            await store.channel_episodes(_CHANNEL_A, limit=limit)
        with pytest.raises(ValueError, match="limit"):
            await store.channel_episode_ids(_CHANNEL_A, limit=limit)
        with pytest.raises(ValueError, match="limit"):
            await store.open_episodes(limit=limit)

    @pytest.mark.parametrize("after", [0, -1, True, False, 1.0, "1"])
    async def test_channel_reads_refuse_an_after_that_is_not_a_strict_positive_integer(
        self, store: MemoryStore, after: Any
    ) -> None:
        """§3:2: ``after`` is ``None`` or a strict positive integer (and ADR-0286 §12:1)."""
        with pytest.raises(ValueError, match="after"):
            await store.channel_episodes(_CHANNEL_A, after=after, limit=1)
        with pytest.raises(ValueError, match="after"):
            await store.channel_episode_ids(_CHANNEL_A, after=after, limit=1)
        with pytest.raises(ValueError, match="after"):
            await store.open_episodes(after=after, limit=1)

    async def test_channel_reads_accept_the_ends_of_their_bounds(self, store: MemoryStore) -> None:
        """``limit`` 1 and 1000, ``after`` 1 and far beyond any number, are all served."""
        await store.add(_on_channel("a"))
        await store.add(_open_episode("o", channel=None))
        for limit in (1, 1000):
            assert len((await store.channel_episodes(_CHANNEL_A, limit=limit)).entries) == 1
            assert len(await store.channel_episode_ids(_CHANNEL_A, limit=limit)) == 1
            assert len(await store.open_episodes(limit=limit)) == 1
        for after in (1, 2**63, 2**70):
            await store.channel_episodes(_CHANNEL_A, after=after, limit=1)
            await store.channel_episode_ids(_CHANNEL_A, after=after, limit=1)
            await store.open_episodes(after=after, limit=1)

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_a_written_channel_never_changes_and_a_missing_one_may_be_gained(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0286 §12:4 (ADR-0283 §1:3 as superseded): written once, by the first write.

        ``early`` is stored on no channel and gains one by a later write, keeping the
        number it was inserted at — which is how an episode inserted at admission
        learns the channel its activation resolves later. ``later``'s channel, once
        written, may be neither moved nor dropped by any replacing door, and a
        refused batch commits nothing.
        """
        await store.add(_episode("early"))
        await store.add(_on_channel("later"))
        number = (await store.channel_episode_ids(_CHANNEL_A, limit=10))[0].number

        # The stored processing record refuses these on that ground first, since a
        # written channel is part of it; the obligation is the refusal, not its
        # wording.
        for moved in (
            _on_channel("later", channel=_CHANNEL_B),
            _on_channel("later", channel=None),
        ):
            with pytest.raises(MemoryStoreError):
                await _replace(store, moved, door, companion=door != "add")

        assert await store.get("companion") is None
        assert await _numbers(store, _CHANNEL_A) == {"later": number}
        assert await store.channel_episode_ids(_CHANNEL_B, limit=10) == ()

        await _replace(store, _on_channel("early"), door)
        gained = await _numbers(store, _CHANNEL_A)
        assert list(gained) == ["early", "later"]
        assert gained["early"] < number

    # --- the open episode (ADR-0286 §6, §12, §15:2) ------------------------------

    async def test_the_reads_that_feed_a_model_never_return_an_open_episode(
        self, store: MemoryStore
    ) -> None:
        """§6:1: ``search`` and ``channel_episodes`` pass over an open episode.

        Three open episodes on the channel carry the newest numbers and the newest
        write stamp, so a store that cut a page before passing over them would fill a
        one-record page with one of them: the tail of ``channel_episodes``. None is
        returned and none is counted against a limit or in ``total``.
        """
        await store.add(_on_channel("frozen"))
        for index in range(3):
            await store.add(_open_episode(f"open{index}", last_updated=_RESTAMPED))
        frozen_number = (await _numbers(store, _CHANNEL_A))["frozen"]

        for limit in (1, 10):
            found = await store.search(_ANY, limit=limit)
            assert [record.id for record in found.records] == ["frozen"]
            page = await store.channel_episodes(_CHANNEL_A, limit=limit)
            assert [entry.record.id for entry in page.entries] == ["frozen"]
            assert page.total == 1
        above = await store.channel_episodes(_CHANNEL_A, after=frozen_number, limit=10)
        assert above.entries == ()
        assert above.total == 1

    async def test_the_other_reads_reach_an_open_episode(self, store: MemoryStore) -> None:
        """§6:5: inspection, enumeration, export and the deletions reach it as any other."""
        opened = _open_episode("open")
        await store.add(opened)

        assert _unstamped_or_none(await store.get("open")) == opened
        assert set(await store.get_many(["open"])) == {"open"}
        assert [item.position.episode_id for item in (await store.episodes()).items] == ["open"]
        assert await store.episode_chunk("open") is not None
        assert list(await _numbers(store, _CHANNEL_A)) == ["open"]
        assert [record.id for record in await store.export()] == ["open"]
        assert await store.delete("open")
        assert await store.open_episodes(limit=10) == ()

    async def test_the_walk_waits_at_an_open_episode_and_returns_it_once_frozen(
        self, store: MemoryStore
    ) -> None:
        """§6:2, §15:2: a chunk stops before the oldest open episode and resumes there.

        Where the open episode is the next record to examine the chunk examines
        nothing and carries no position — "nothing left to examine for now" — and the
        recorded position has not passed it, so once it is frozen the walk returns it
        and the records behind it.
        """
        await store.add(_on_channel("before"))
        await store.add(_open_episode("open"))
        await store.add(_on_channel("after"))

        chunk = await store.walk_records("walk", limit=10)
        assert [record.id for record in chunk.records] == ["before"]
        assert chunk.position is not None
        await store.advance_walk("walk", position=chunk.position)
        for _ in range(2):  # reading changes nothing: the walk stays held
            held = await store.walk_records("walk", limit=10)
            assert held.records == ()
            assert held.position is None

        stored = await store.get("open")
        assert isinstance(stored, EpisodicMemory)
        await _replace(store, _frozen(stored), "if_unchanged")

        resumed = await store.walk_records("walk", limit=10)
        assert [record.id for record in resumed.records] == ["open", "after"]
        assert resumed.position is not None
        assert await _walk_to_exhaustion(store, "fresh", limit=1) == ["before", "open", "after"]

    async def test_an_expired_open_episode_holds_the_walk_too(self, store: MemoryStore) -> None:
        """§6:2: the lowest-numbered open episode the store *holds*, expired or not.

        ``open_episodes`` reaches an expired one (§12:1) and a restart closes it (§7),
        so it holds the walk until then rather than being passed while open.
        """
        await store.add(_open_episode("expired-open", expires_at=_LONG_AGO))
        await store.add(_on_channel("after"))

        chunk = await store.walk_records("walk", limit=10)

        assert chunk.records == ()
        assert chunk.position is None

    async def test_open_episodes_enumerates_every_open_episode_held_in_number_order(
        self, store: MemoryStore
    ) -> None:
        """§12:1: every open episode held — on any channel or none, live or not — paged by number.

        Each entry carries its number and the record as stored, with its stored
        revision and ``score`` cleared; a frozen episode and a record of another
        kind are never entries.
        """
        seeded = {
            "on-a": _open_episode("on-a"),
            "on-none": _open_episode("on-none", channel=None),
            "expired": _open_episode("expired", expires_at=_LONG_AGO),
            "closed": _open_episode("closed", validity=Validity(valid_until=_LONG_AGO)),
            "future": _open_episode("future", validity=Validity(valid_from=_FAR_FUTURE)),
        }
        await store.add(_on_channel("frozen"))
        for record in seeded.values():
            await store.add(record.model_copy(update={"relevance": 0.5}))
            await store.add(_semantic(f"belief-{record.id}", "alpha"))

        everything = await store.open_episodes(limit=1000)

        assert [entry.record.id for entry in everything] == list(seeded)
        numbers = [entry.number for entry in everything]
        assert numbers == sorted(numbers)
        for entry in everything:
            assert entry.record.revision > 0
            assert entry.record.relevance is None
            assert _unstamped(entry.record) == seeded[entry.record.id]
        first = await store.open_episodes(limit=2)
        assert [entry.record.id for entry in first] == ["on-a", "on-none"]
        rest = await store.open_episodes(after=first[-1].number, limit=10)
        assert [entry.record.id for entry in rest] == ["expired", "closed", "future"]
        assert await store.open_episodes(after=numbers[-1], limit=10) == ()
        assert await store.open_episodes(after=2**70, limit=10) == ()

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_guard_admits_each_revision_that_extends_an_open_episode(
        self, store: MemoryStore, door: str
    ) -> None:
        """§3, §12:2, §15:2: the channel arrives, stages append, a response lands, it freezes.

        Every write is admitted through every replacing door, and the episode keeps
        the number admission gave it: the channel's first write files it there, and
        the freezing write takes it off ``open_episodes`` and onto the channel's read.
        """
        opened = _open_episode("episode", channel=None)
        await store.add(opened)
        (admitted,) = await store.open_episodes(limit=10)

        channelled = _revised(
            opened,
            processing={
                "trigger": opened.processing_record.trigger.model_copy(  # type: ignore[union-attr]
                    update={"channel": _CONVERSATION_A}
                )
            },
        )
        staged = _appended(channelled, _OCCURRED)
        answered = _revised(staged, processing={}, outcome="the reply")
        frozen = _frozen(answered)
        for revision in (channelled, staged, answered, frozen):
            await _replace(store, revision, door)
            assert _unstamped_or_none(await store.get("episode")) == revision

        assert await store.open_episodes(limit=10) == ()
        assert await _numbers(store, _CONVERSATION_A) == {"episode": admitted.number}
        page = await store.channel_episodes(_CONVERSATION_A, limit=10)
        assert [entry.record.id for entry in page.entries] == ["episode"]

    @pytest.mark.parametrize(
        "change",
        [
            "rewrite-an-entry",
            "drop-an-entry",
            "another-activation",
            "replace-a-response",
            "move-the-channel",
            "strip",
            "reopen-a-frozen-one",
            "extend-a-frozen-one",
        ],
    )
    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_guard_refuses_every_other_change_to_processing_or_response(
        self, store: MemoryStore, change: str, door: str
    ) -> None:
        """§12:2, §15:2: open or frozen, a change that is not an extension writes nothing.

        Each stored episode already carries one stage entry, a response and a
        channel, so every value the revision touches is one already recorded.
        """
        opened = _revised(
            _appended(_open_episode("episode", channel=_CONVERSATION_A), _OCCURRED),
            processing={},
            outcome="the reply",
        )
        stored_record = (
            _frozen(opened) if change in {"reopen-a-frozen-one", "extend-a-frozen-one"} else opened
        )
        await store.add(stored_record)
        record = opened.processing_record
        assert record is not None
        later = _OCCURRED + _ONE_MINUTE
        changed: MemoryRecord
        if change == "rewrite-an-entry":
            changed = _revised(opened, processing={"stages": (_stage_entry(later),)})
        elif change == "drop-an-entry":
            changed = _revised(opened, processing={"stages": ()})
        elif change == "another-activation":
            changed = _appended(_revised(opened, processing={"activation_id": "another"}), later)
        elif change == "replace-a-response":
            changed = _revised(opened, processing={}, outcome="another reply")
        elif change == "move-the-channel":
            trigger = record.trigger.model_copy(update={"channel": _CONVERSATION_B})
            changed = _appended(_revised(opened, processing={"trigger": trigger}), later)
        elif change == "strip":
            changed = opened.model_copy(update={"processing_record": None})
        elif change == "reopen-a-frozen-one":
            changed = opened
        else:
            changed = _frozen(_appended(opened, later))

        with pytest.raises(MemoryStoreError):
            await _replace(store, changed, door, companion=door != "add")

        assert await store.get("companion") is None
        assert _unstamped_or_none(await store.get("episode")) == stored_record

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_guard_refuses_a_revision_whose_bound_drops_a_relay_mark(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0351 §5:9: the relay mark holds for the activation, across what the bound
        elides: a revision whose latest version drops it writes nothing, and one whose
        latest keeps it is admitted."""

        def version(number: int, *, relayed: bool) -> ActivationUnderstanding:
            return ActivationUnderstanding(
                version=number,
                recorded_at=_OCCURRED,
                producer=UnderstandingProducer.INTERPRETATION,
                meaning="the user pasted an email about the booking",
                relayed=relayed,
                score=reach_score(None),
            )

        marked = _revised(
            _open_episode("episode", channel=_CONVERSATION_A),
            processing={"understanding": (version(1, relayed=False), version(2, relayed=True))},
        )
        await store.add(marked)

        dropped = _revised(
            marked,
            processing={
                "understanding": (version(1, relayed=False), version(3, relayed=False)),
                "understanding_elided": 1,
            },
        )
        with pytest.raises(MemoryStoreError):
            await _replace(store, dropped, door, companion=door != "add")
        assert await store.get("companion") is None
        assert _unstamped_or_none(await store.get("episode")) == marked
        # Nor a version reusing the elided one's number: the counts say it is appended.
        reused = _revised(
            marked,
            processing={
                "understanding": (version(1, relayed=False), version(2, relayed=False)),
                "understanding_elided": 1,
            },
        )
        with pytest.raises(MemoryStoreError):
            await _replace(store, reused, door, companion=door != "add")
        assert _unstamped_or_none(await store.get("episode")) == marked

        kept = _revised(
            marked,
            processing={
                "understanding": (version(1, relayed=False), version(3, relayed=True)),
                "understanding_elided": 1,
            },
        )
        await _replace(store, kept, door)
        assert _unstamped_or_none(await store.get("episode")) == kept

        # A later version marking it again does not mask one between that dropped it.
        thrice = _revised(
            _open_episode("episode-3", channel=_CONVERSATION_A),
            processing={
                "understanding": (
                    version(1, relayed=False),
                    version(2, relayed=True),
                    version(3, relayed=True),
                )
            },
        )
        await store.add(thrice)
        masked = _revised(
            thrice,
            processing={
                "understanding": (
                    version(1, relayed=False),
                    version(4, relayed=False),
                    version(5, relayed=True),
                ),
                "understanding_elided": 2,
            },
        )
        with pytest.raises(MemoryStoreError):
            await _replace(store, masked, door, companion=door != "add")
        assert _unstamped_or_none(await store.get("episode-3")) == thrice
        held = _revised(
            thrice,
            processing={
                "understanding": (
                    version(1, relayed=False),
                    version(4, relayed=True),
                    version(5, relayed=True),
                ),
                "understanding_elided": 2,
            },
        )
        await _replace(store, held, door)
        assert _unstamped_or_none(await store.get("episode-3")) == held

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_guard_admits_planning_rounds_and_labels_appended(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0307 §10: rounds and labels append to an open episode and read back whole.

        A recorded round is never edited: a revision rewriting one is refused, and the
        stored episode keeps the round as it was written.
        """
        opened = _open_episode("episode")
        await store.add(opened)
        first = PlanningRound(
            id="round:1",
            recorded_at=_OCCURRED,
            text="On it.",
            calls=(
                ProposedCall(
                    call_id="c1",
                    name="web_search",
                    arguments={"query": "q", "looking_for": "hours", "filters": {"days": [1, 2]}},
                ),
            ),
            notes="the user asked for tonight",
            notes_marked=True,
            score=reach_score(None),
        )
        second = PlanningRound(
            id="round:2", follows="round:1", recorded_at=_OCCURRED, score=reach_score(None)
        )
        label = PlanningLabel(label="R1", kind=LabelKind.RESULT, id="result:round:1:c1")
        once = _revised(opened, processing={"rounds": (first,)})
        twice = _revised(once, processing={"rounds": (first, second), "labels": (label,)})
        for revision in (once, twice):
            await _replace(store, revision, door)
            assert _unstamped_or_none(await store.get("episode")) == revision

        edited = first.model_copy(update={"text": "Done."})
        with pytest.raises(MemoryStoreError):
            await _replace(store, _revised(twice, processing={"rounds": (edited, second)}), door)
        assert _unstamped_or_none(await store.get("episode")) == twice

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_guard_admits_digests_appended(self, store: MemoryStore, door: str) -> None:
        """ADR-0308 §7: digests append to an open episode and read back whole.

        A recorded digest is never edited: a revision rewriting one is refused, and the
        stored episode keeps the digest as it was recorded.
        """
        opened = _open_episode("episode")
        await store.add(opened)
        answered = ActivationDigest(
            result="R1",
            question="when does the loop close",
            outcome=DigestOutcome.ANSWERED,
            evidence=(EvidenceItem(text="the lower loop closes on the 15th", source="R1"),),
            recorded_at=_OCCURRED,
            score=reach_score(None),
        )
        failed = ActivationDigest(
            result="R2",
            question="is it open on weekends",
            outcome=DigestOutcome.FAILED,
            recorded_at=_OCCURRED,
            score=reach_score(None),
        )
        label = PlanningLabel(label="R1", kind=LabelKind.RESULT, id="result:1")
        once = _revised(opened, processing={"digests": (answered,), "labels": (label,)})
        twice = _revised(once, processing={"digests": (answered, failed)})
        for revision in (once, twice):
            await _replace(store, revision, door)
            assert _unstamped_or_none(await store.get("episode")) == revision

        edited = answered.model_copy(update={"evidence": ()})
        with pytest.raises(MemoryStoreError):
            await _replace(store, _revised(twice, processing={"digests": (edited, failed)}), door)
        assert _unstamped_or_none(await store.get("episode")) == twice

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_guard_admits_the_second_recall_taking_its_value(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0308 §7: recall's second run takes its value once, beside the first's.

        A second-run decision once recorded is kept: a revision replacing it is refused,
        and the stored episode keeps the decision as it was recorded.
        """
        first = ActivationRecall(
            outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
        )
        second = ActivationRecall(
            outcome=RecallOutcome.NOTHING_FOUND,
            cues=(RecallCue.UNDERSTOOD_MEANING, RecallCue.UNDERSTOOD_PHRASE),
        )
        opened = _revised(_open_episode("episode"), processing={"recall": first})
        await store.add(opened)
        recorded = _revised(opened, processing={"recall_second_run": second})
        await _replace(store, recorded, door)
        assert _unstamped_or_none(await store.get("episode")) == recorded

        failed = second.model_copy(update={"outcome": RecallOutcome.FAILED})
        with pytest.raises(MemoryStoreError):
            await _replace(
                store, _revised(recorded, processing={"recall_second_run": failed}), door
            )
        assert _unstamped_or_none(await store.get("episode")) == recorded

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_freezing_revision_records_who_took_the_matter(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0352 §5:2, §6:5, §6:6: a handed-over activation's record names its taker.

        The revision that freezes an open episode ``stopped`` names the activation that
        absorbed it or took its input, and the frozen record reads back with it, by id
        and on its conversation's read. Once frozen it keeps that name: a revision
        naming another, or nobody, is refused and writes nothing.
        """
        opened = _open_episode("episode", channel=_CONVERSATION_A)
        await store.add(opened)
        stopped = {
            "status": ProcessingStatus.INTERRUPTED,
            "reason": ProcessingReason.STOPPED,
            "ended_at": _OCCURRED,
            "understanding_omitted": UnderstandingOmission.NOT_REACHED,
            "stages": ended_pass(_OCCURRED, ControllerRule.STOPPED),
        }
        frozen = _revised(
            opened,
            processing={**stopped, "taken_over_by": "act-taker"},
            content=_ANY,
            placement=Placement(),
        )

        await _replace(store, frozen, door)

        got = await store.get("episode")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert got.processing_record.taken_over_by == "act-taker"
        assert _unstamped_or_none(got) == frozen
        page = await store.channel_episodes(_CONVERSATION_A, limit=1)
        assert [entry.record for entry in page.entries] == [got]

        for other in ("act-other", None):
            renamed = _revised(frozen, processing={"taken_over_by": other})
            with pytest.raises(MemoryStoreError):
                await _replace(store, renamed, door, companion=door != "add")
            assert await store.get("companion") is None
            assert _unstamped_or_none(await store.get("episode")) == frozen

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_a_record_frozen_naming_nobody_never_gains_a_taker(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0352 §6:6: only the freezing revision sets it, as a restart's close sets none.

        An episode frozen ``stopped`` naming nobody, as a stop that was no hand-over, or a
        record written before the field, leaves it, and a later revision naming a taker
        is refused and writes nothing.
        """
        frozen = _revised(
            _open_episode("episode", channel=_CONVERSATION_A),
            processing={
                "status": ProcessingStatus.INTERRUPTED,
                "reason": ProcessingReason.STOPPED,
                "ended_at": _OCCURRED,
                "understanding_omitted": UnderstandingOmission.NOT_REACHED,
                "stages": ended_pass(_OCCURRED, ControllerRule.STOPPED),
            },
            content=_ANY,
            placement=Placement(),
        )
        await store.add(frozen)

        named = _revised(frozen, processing={"taken_over_by": "act-taker"})
        with pytest.raises(MemoryStoreError):
            await _replace(store, named, door, companion=door != "add")

        assert await store.get("companion") is None
        got = await store.get("episode")
        assert _unstamped_or_none(got) == frozen
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert got.processing_record.taken_over_by is None

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_an_open_episode_takes_each_calls_entry_appended_and_keeps_it(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0356 §8:2, §8:6, §13: each call's entry is appended, and read back as written.

        An open episode whose round proposed two calls is extended by one entry, then by
        the other, each read back whole; a revision that changes an earlier entry, or
        drops one, is refused and writes nothing.
        """
        opened = _open_episode("episode", channel=_CONVERSATION_A)
        await store.add(opened)
        planned = PlanningRound(
            id="round-1",
            recorded_at=_OCCURRED,
            calls=(
                ProposedCall(call_id="c1", name="search_memory", arguments={"query": "q"}),
                ProposedCall(call_id="c2", name="text", arguments={"words": "Booked."}),
            ),
            score=reach_score(None),
        )
        rounded = _revised(opened, processing={"rounds": (planned,)})
        await _replace(store, rounded, door)
        looked = RecordedCall(
            round="round-1",
            call_id="c1",
            capability="search_memory",
            effect=False,
            outcome=CallOutcomeKind.DONE,
            recorded_at=_OCCURRED,
        )
        sent = RecordedCall(
            round="round-1",
            call_id="c2",
            capability="text",
            effect=True,
            outcome=CallOutcomeKind.DONE,
            delivered=RecordedDelivery(
                words="Booked.", went=_CONVERSATION_A, status=DeliveryStatus.SENT
            ),
            recorded_at=_OCCURRED,
        )
        first = _revised(rounded, processing={"call_records": (looked,)})
        await _replace(store, first, door)
        both = _revised(first, processing={"call_records": (looked, sent)})
        await _replace(store, both, door)

        got = await store.get("episode")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert got.processing_record.call_records == (looked, sent)
        assert _unstamped_or_none(got) == both

        changed = looked.model_copy(update={"outcome": CallOutcomeKind.UNKNOWN})
        for revision in (
            _revised(both, processing={"call_records": (changed, sent)}),
            _revised(both, processing={"call_records": (looked,)}),
        ):
            with pytest.raises(MemoryStoreError):
                await _replace(store, revision, door, companion=door != "add")
            assert await store.get("companion") is None
            assert _unstamped_or_none(await store.get("episode")) == both

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_an_entry_keeps_what_its_call_showed_by_reference(
        self, store: MemoryStore, door: str
    ) -> None:
        """ADR-0358 §11:2-§11:4: an entry appended keeping what its call showed, each record
        by kind and id and a story by its summary version, with the bound's cut, reads back
        as written, beside an entry that keeps nothing; a revision that changes what an
        earlier entry showed is refused and writes nothing (ADR-0356 §8:6)."""
        opened = _open_episode("episode", channel=_CONVERSATION_A)
        await store.add(opened)
        planned = PlanningRound(
            id="round-1",
            recorded_at=_OCCURRED,
            calls=(
                ProposedCall(call_id="c1", name="search_memory", arguments={"query": "q"}),
                ProposedCall(call_id="c2", name="read_story", arguments={"story": "S1"}),
            ),
            score=reach_score(None),
        )
        rounded = _revised(opened, processing={"rounds": (planned,)})
        await _replace(store, rounded, door)
        showed = CallShowed(
            parts=(
                ShownText(text="Two records match:", score=reach_score(None)),
                ShownRecord(kind=ShownRecordKind.MEMORY, id=" fact ", score=reach_score(None)),
                ShownRecord(
                    kind=ShownRecordKind.EPISODE, id="activation:earlier", score=reach_score(None)
                ),
                ShownRecord(
                    kind=ShownRecordKind.STORY,
                    id="story-1",
                    summary_version=4,
                    score=reach_score(None),
                ),
            ),
            cut=True,
        )
        looked = RecordedCall(
            round="round-1",
            call_id="c1",
            capability="search_memory",
            effect=False,
            outcome=CallOutcomeKind.DONE,
            recorded_at=_OCCURRED,
            showed=showed,
        )
        read = RecordedCall(
            round="round-1",
            call_id="c2",
            capability="read_story",
            effect=False,
            outcome=CallOutcomeKind.DONE,
            recorded_at=_OCCURRED,
        )
        both = _revised(rounded, processing={"call_records": (looked, read)})
        await _replace(store, both, door)

        got = await store.get("episode")
        assert isinstance(got, EpisodicMemory)
        assert got.processing_record is not None
        assert [one.showed for one in got.processing_record.call_records] == [showed, None]
        assert _unstamped_or_none(got) == both

        changed = looked.model_copy(update={"showed": CallShowed()})
        with pytest.raises(MemoryStoreError):
            await _replace(
                store,
                _revised(both, processing={"call_records": (changed, read)}),
                door,
                companion=door != "add",
            )
        assert await store.get("companion") is None
        assert _unstamped_or_none(await store.get("episode")) == both

    @pytest.mark.parametrize("door", ["add", "upsert", "if_unchanged"])
    async def test_the_guard_admits_a_placement_only_change_to_a_frozen_episode(
        self, store: MemoryStore, door: str
    ) -> None:
        """§12:3, §15:2: the guard judges the processing record and response alone.

        The owner's placement act on a frozen episode, and a re-derived ``content``
        beside it, leave both as stored and are admitted.
        """
        frozen = _on_channel("episode").model_copy(update={"outcome": "the reply"})
        await store.add(frozen)
        placed = rescored(
            frozen,
            placement=Placement(
                reach=PeopleSet.owner(),
                set_by=PlacementSetter.OWNER_ACT,
                set_at=_NARROWED_AT,
            ),
        )
        await _replace(store, placed, door)
        assert _unstamped_or_none(await store.get("episode")) == placed
        rederived = placed.model_copy(update={"content": f"{_ANY} rederived"})
        await _replace(store, rederived, door)
        assert _unstamped_or_none(await store.get("episode")) == rederived


# --- the history and battery of ADR-0383 §9:3's cases ------------------------------

#: The episode of the sight's own activation in :data:`~sight_equivalence.SIGHTS`.
_OWN_EPISODE: Final = f"activation:{OWN_ACTIVATION}"


def _made_by(record: MemoryRecord) -> str | None:
    """The activation the store records as having made ``record`` (§7:4): an episode's."""
    if isinstance(record, EpisodicMemory) and record.id.startswith("activation:"):
        return record.id.removeprefix("activation:")
    return None


def _sight_history() -> list[MemoryRecord]:
    """Records of both homes, memories and episodes, live, expired and open.

    Interleaved, so a number, a key and a page boundary each fall between homes, and
    the sight's own activation's open episode stands late, so a walk examines records
    of both homes before it waits there.
    """
    return [
        _semantic("m-owner-1", "coffee alpha", subjects=("Leo",)),
        _shared(_semantic("m-shared-1", "coffee beta", subjects=("Leo",))),
        _on_channel("activation:ep-owner-1"),
        _shared(_on_channel("activation:ep-shared-1")),
        _semantic("m-owner-2", "coffee gamma", last_updated=_RESTAMPED),
        _on_channel("activation:ep-owner-2"),
        _shared(_on_channel("activation:ep-shared-2", channel=_CHANNEL_B)),
        _shared(_semantic("m-shared-expired", "coffee expired", expires_at=_LONG_AGO)),
        _semantic("m-owner-expired", "coffee expired", expires_at=_LONG_AGO),
        _open_episode(_OWN_EPISODE),
        _shared(_open_episode("activation:open-shared", channel=_CHANNEL_B)),
        _shared(_semantic("m-shared-2", "coffee delta")),
        _on_channel("activation:ep-owner-3"),
    ]


_NEVER_WRITTEN: Final = "never-written"


async def _whole_walk(store: MemoryStore, walk: str, limit: int) -> list[object]:
    """Every chunk of ``walk`` to its end, advancing after each, as a walker takes them."""
    chunks: list[object] = []
    for _ in range(_WALK_ROUNDS):
        chunk = await store.walk_records(walk, limit=limit)
        chunks.append(chunk)
        if chunk.position is None:
            return chunks
        await store.advance_walk(walk, position=chunk.position)
    msg = f"walk {walk!r} did not exhaust"
    raise AssertionError(msg)


async def _every_page(
    store: MemoryStore, channel: ChannelIdentity | None, limit: int
) -> list[object]:
    """Every page of ``episodes`` from the newest, following each next cursor."""
    pages: list[object] = []
    cursor: str | None = None
    for _ in range(_WALK_ROUNDS):
        page = await store.episodes(channel=channel, cursor=cursor, limit=limit)
        pages.append(page)
        if page.next_cursor is None:
            return pages
        cursor = page.next_cursor
    msg = "episodes did not run out of pages"
    raise AssertionError(msg)


def _on(
    member: str, /, *args: object, **kwargs: object
) -> Callable[[MemoryStore], Awaitable[object]]:
    """A call of ``member`` with these arguments, made on whichever store it is given."""

    async def call(store: MemoryStore) -> object:
        answer: object = await getattr(store, member)(*args, **kwargs)
        return answer

    return call


def _paging(channel: ChannelIdentity) -> Callable[[MemoryStore], Awaitable[object]]:
    """Every page of ``channel``'s episodes, one to a page."""
    return lambda store: _every_page(store, channel, 1)


def _walking(limit: int) -> Callable[[MemoryStore], Awaitable[object]]:
    """A whole walk in chunks of ``limit``, under a walk name of its own."""
    return lambda store: _whole_walk(store, f"walk-{limit}", limit)


def _sight_battery() -> list[ReadCall[MemoryStore]]:
    """Every read member, at the arguments that reach its totals, pages and "not found"."""
    ids = [record.id for record in _sight_history()] + [_NEVER_WRITTEN]
    episodes = [record.id for record in _sight_history() if isinstance(record, EpisodicMemory)]
    calls: list[ReadCall[MemoryStore]] = []
    for record_id in ids:
        calls.append(ReadCall(f"get({record_id})", _on("get", record_id)))
    for record_id in [*episodes, _NEVER_WRITTEN]:
        calls.append(ReadCall(f"episode_chunk({record_id})", _on("episode_chunk", record_id)))
    calls += [
        ReadCall("get_many(all)", lambda s: s.get_many(ids)),
        ReadCall("get_history(all)", lambda s: s.get_history(ids)),
        ReadCall("export()", lambda s: s.export()),
        ReadCall("open_episodes(limit=1)", lambda s: s.open_episodes(limit=1)),
        ReadCall("open_episodes(limit=10)", lambda s: s.open_episodes(limit=10)),
        ReadCall("list_beliefs()", lambda s: s.list_beliefs()),
        ReadCall("list_beliefs(limit=1, offset=1)", lambda s: s.list_beliefs(limit=1, offset=1)),
        ReadCall(
            "list_beliefs(both kinds, limit=3)",
            lambda s: s.list_beliefs(kinds=[MemoryKind.EPISODIC, MemoryKind.MEMORY], limit=3),
        ),
    ]
    for limit in (1, 2, 3, 10):
        calls.append(ReadCall(f"search(limit={limit})", _on("search", _ANY, limit=limit)))
    calls += [
        ReadCall(
            "search(episodes)",
            lambda s: s.search(_ANY, limit=2, kinds=[MemoryKind.EPISODIC]),
        ),
        ReadCall("search(person)", lambda s: s.search(_ANY, limit=1, person="Leo")),
    ]
    for channel in (_CHANNEL_A, _CHANNEL_B):
        for limit in (1, 2, 10):
            calls.append(
                ReadCall(
                    f"channel_episodes({channel.instance_id}, limit={limit})",
                    _on("channel_episodes", channel, limit=limit),
                )
            )
            calls.append(
                ReadCall(
                    f"channel_episode_ids({channel.instance_id}, limit={limit})",
                    _on("channel_episode_ids", channel, limit=limit),
                )
            )
        for after in (1, 3, 5):
            calls.append(
                ReadCall(
                    f"channel_episodes({channel.instance_id}, after={after})",
                    _on("channel_episodes", channel, after=after, limit=2),
                )
            )
            calls.append(
                ReadCall(
                    f"channel_episode_ids({channel.instance_id}, after={after})",
                    _on("channel_episode_ids", channel, after=after, limit=2),
                )
            )
        calls.append(
            ReadCall(
                f"episodes({channel.instance_id}) paged",
                _paging(channel),
            )
        )
    calls.append(ReadCall("episodes() paged by 2", lambda s: _every_page(s, None, 2)))
    for limit in (1, 2, 50):
        calls.append(ReadCall(f"walk(limit={limit})", _walking(limit)))
    return calls


def _one_call_per_member() -> list[ReadCall[MemoryStore]]:
    """One call of each read member, named by the member alone."""
    return [
        ReadCall("get", lambda s: s.get("m-owner-1")),
        ReadCall("get_many", lambda s: s.get_many(["m-owner-1"])),
        ReadCall("get_history", lambda s: s.get_history(["m-owner-1"])),
        ReadCall("search", lambda s: s.search(_ANY, limit=3)),
        ReadCall("episodes", lambda s: s.episodes(limit=3)),
        ReadCall("episode_chunk", lambda s: s.episode_chunk("activation:ep-owner-1")),
        ReadCall("channel_episodes", lambda s: s.channel_episodes(_CHANNEL_A, limit=3)),
        ReadCall("channel_episode_ids", lambda s: s.channel_episode_ids(_CHANNEL_A, limit=3)),
        ReadCall("open_episodes", lambda s: s.open_episodes(limit=3)),
        ReadCall("list_beliefs", lambda s: s.list_beliefs(limit=3)),
        ReadCall("walk_records", lambda s: s.walk_records("counted", limit=3)),
        ReadCall("export", lambda s: s.export()),
    ]
