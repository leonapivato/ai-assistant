"""A persistent :class:`~ai_assistant.core.protocols.MemoryStore` on SQLite.

Local-first storage (ADR-0002) with semantic retrieval via ``sqlite-vec`` and an
injected :class:`~ai_assistant.core.protocols.Embedder` (ADR-0006). Records are
stored as JSON alongside their embedding; ``add`` embeds the record's content and
``search`` embeds the query and ranks by vector distance.

The database file is created with owner-only permissions (ADR-0004), and the
embedding model/dimension are recorded so opening the store with a different
embedder fails loudly rather than returning meaningless similarities.

Every mutation — the schema setup included — runs inside one ``BEGIN IMMEDIATE``
transaction, which is what makes each read-then-write sequence here atomic
against a second *process* on the same file and not merely against another
coroutine on this loop. This is the discipline the other four SQLite stores
already keep, and ADR-0083 §12 rules its adoption here **consistency work rather
than a defect fix**: under the hub's exclusivity there is one writing process, so
worth doing so seven stores read the same way, not worth blocking the hub on. The
section also names the one condition that makes it urgent again — exclusivity
being relaxed — which is the case ``tests/memory/test_sqlite_store.py``'s forked
cases construct deliberately. Journal mode is untouched: ADR-0083 §12 defers WAL
with reasons and says it still owes its own ADR if taken (#505).
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import sqlite_vec
from pydantic import ConfigDict, TypeAdapter, ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.episode_encoding import (
    check_detail,
    check_list,
    detail_of,
    encode_cursor,
    position_of,
    summary_of,
)
from ai_assistant.core.errors import (
    EmbeddingDeadlineExpiredError,
    IncompatibleStateError,
    MemoryStoreConflictError,
    MemoryStoreEmbeddingExpiredError,
    MemoryStoreError,
    MemoryStoreStaleError,
    UnresolvedEvidenceError,
)
from ai_assistant.core.types import (
    ChannelEpisode,
    ChannelEpisodeId,
    ChannelEpisodePage,
    ChannelIdentity,
    Embedding,
    EpisodeChunk,
    EpisodeCursor,
    EpisodePage,
    EpisodicMemory,
    Memory,
    MemoryKind,
    MemoryRecord,
    MemorySearchResult,
    MemoryWriteMode,
    ProcessingStatus,
    RecordChunk,
    RecordHome,
    SightMode,
    TraceKind,
    TraceRecordSet,
    home_may_be_written,
    people_set_may_be_written,
    record_band,
    record_people_sets,
    record_transaction_time,
    said_may_be_written,
)
from ai_assistant.memory import traces
from ai_assistant.memory._calls_upgrade import called_episode
from ai_assistant.memory._channel_reads import (
    MAX_EPISODE_NUMBER,
    channel_of,
    check_channel_page,
)
from ai_assistant.memory._continuing_upgrade import continuing_episode
from ai_assistant.memory._episode_format import (
    CALLED_RECORD_FORMAT,
    CAME_THROUGH_RECORD_FORMAT,
    CHECKED_RECORD_FORMAT,
    CONTINUING_RECORD_FORMAT,
    EPISODE_RECORD_FORMAT,
    FACTS_RECORD_FORMAT,
    HOME_COLUMNS_RECORD_FORMAT,
    HOME_RECORD_FORMAT,
    JOINED_RECORD_FORMAT,
    MEMORIES_RECORD_FORMAT,
    MEMORY_RECORD_FORMAT,
    MEMORY_RECORD_FORMATS,
    PARTIES_RECORD_FORMAT,
    PINNED_RECORD_FORMAT,
    PLACED_RECORD_FORMAT,
    SAID_RECORD_FORMAT,
    SCHEDULED_RECORD_FORMAT,
    SCORED_RECORD_FORMAT,
    SHOWED_RECORD_FORMAT,
    SHOWN_RECORD_FORMAT,
    TAKEN_OVER_RECORD_FORMAT,
    UNDERSTOOD_RECORD_FORMAT,
    UNREAD_RECORD_FORMAT,
    VOICES_RECORD_FORMAT,
    inspect_existing,
    stored_format,
)
from ai_assistant.memory._episode_guard import (
    is_open,
    refuse_episode_change,
    refuse_said_change,
)
from ai_assistant.memory._facts_upgrade import facts_episode
from ai_assistant.memory._home_guard import (
    episode_address,
    named_records,
    refuse_crossing_names,
    refuse_home_change,
    refuse_unresolved_names,
)
from ai_assistant.memory._legacy import LEGACY_KINDS, memory_from_legacy
from ai_assistant.memory._parties_upgrade import parties_episode
from ai_assistant.memory._placed_upgrade import placed_memory
from ai_assistant.memory._says_upgrade import (
    SaidCounts,
    log_said,
    provisional_said,
    said_levels,
    with_levels,
)
from ai_assistant.memory._scores_upgrade import scored_record
from ai_assistant.memory._sight import (
    count_given,
    count_records,
    home_columns,
    home_from_columns,
    made_by,
    made_by_id,
    seen_sql,
)
from ai_assistant.memory._transactions import transaction
from ai_assistant.memory._understanding_upgrade import understood_episode
from ai_assistant.memory._voices_upgrade import (
    VoicesCounts,
    homes_said,
    log_voices,
    record_voices,
    refold_inputs,
    said_json,
)
from ai_assistant.memory._walk import (
    check_walk_limit,
    check_walk_name,
    mint_position,
    read_position,
    resume_key,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
    from collections.abc import Set as AbstractSet
    from contextlib import AbstractContextManager

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import Embedder, TraceSink
    from ai_assistant.core.types import (
        BeliefBand,
        MemoryWrite,
        Sight,
        WalkPosition,
    )

#: Decodes a stored record. It hides its input in errors: an episode's rounds keep the
#: user's arguments (ADR-0321 §2:8), and pydantic renders an error by the configuration
#: of what validated it at the top, never a nested model's, so the message
#: :meth:`SqliteMemoryStore._decode` raises would otherwise carry them (ADR-0145 §8).
_ADAPTER: TypeAdapter[MemoryRecord] = TypeAdapter(
    MemoryRecord, config=ConfigDict(hide_input_in_errors=True)
)
# **There is no candidate over-fetch, because there is nothing left to over-fetch
# for.** ``search`` used to multiply ``limit`` by 8 to leave room for rows a
# post-KNN pass would drop for kind, expiry or validity window; ADR-0128 §1 binds
# every one of those before the cut, so each candidate the KNN returns is a record
# the caller can be served and a margin would buy candidates nothing can spend.
#
# Removing the multiple is **not** a headroom change and ADR-0112 §7's gate is not
# engaged: §7's second clause gates a change buying a *larger* candidate budget,
# and this buys none (ADR-0128 §1's fourth clause, which says so in terms). What
# may not come back is the post-cut eligibility pass itself, on that ground or any
# other.
#
# The KNN ``k`` in ``search``'s query is capped by sqlite-vec itself: a ``k`` above
# this raises ``sqlite3.OperationalError("k value in knn query too large ... the
# limit is 4096")`` instead of running (observed on sqlite-vec 0.1.9). So the
# caller's ``limit`` is clamped to it, turning an opaque crash into a served
# result. The clamp is semantically safe — a KNN can return no more rows than
# exist — but it is no longer *free*: it is now this store's whole candidate
# ceiling, and **the only thing ``capped`` reports** (ADR-0128 §2). A caller asking
# for more than this many records gets at most this many and is told so, where
# before the same arithmetic silently shortened an over-fetch (issue #115). It
# subsumes the wider signed-64-bit bind range the crash was first theorised
# against, and its value stays coupled to the pinned dependency (#411 part 2).
_VEC_KNN_MAX_K = 4096
#: Rows one pass of a column backfill reads and rewrites (:meth:`_backfill_valid_from`).
#: Large enough that a migration is a handful of statements per thousand records,
#: small enough that a store of any size is never materialised at once.
_BACKFILL_CHUNK = 500

#: The owner's domain as a stored record carries it, which ADR-0383 §5:1's upgrade writes
#: into every record from before it.
_OWNERS_HOME: Final = RecordHome.owners().model_dump_json()

_OWNER_ONLY = 0o600
#: The sidecars SQLite may keep beside a database file. Each holds the same pages
#: the database does, so ADR-0004 §4 reaches them too. SQLite copies the database
#: file's mode onto a sidecar **it creates**, which is what makes restricting the
#: file before the first statement sufficient for those — but that inheritance does
#: not reach one that is *already there*: a ``-journal`` left behind by a crash, or
#: a ``-wal``/``-shm`` from a process that put this file into WAL mode, keeps its
#: own mode across a reopen and then takes Tier 1 pages (#490).
_SIDECARS = ("-journal", "-wal", "-shm")
#: One past the largest value ``list_beliefs`` accepts for ``limit``/``offset``:
#: the signed 64-bit ceiling a SQLite bind parameter tops out at (ADR-0073 §2).
_PAGE_BOUND = 2**63
#: The read-time liveness predicate over the lifecycle and window columns, as
#: ``get`` applies it — expiry and both window ends — taking ``now`` three times.
_LIVE: Final = (
    "(expires_at IS NULL OR expires_at > ?) "
    "AND (valid_from IS NULL OR valid_from <= ?) "
    "AND (valid_until IS NULL OR valid_until > ?)"
)


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes (ADR-0054).

    The store serialises one ``sqlite3`` connection behind an :class:`asyncio.Lock`
    and runs the SQL in a worker thread. A thread cannot be interrupted, so if the
    awaiting coroutine were simply cancelled the enclosing ``async with self._lock``
    would unwind and release the lock **while the worker was still using the
    connection** — letting a second caller use the same connection concurrently,
    which SQLite refuses.

    The worker records its own outcome and sets a :class:`threading.Event` when it
    physically returns. This coroutine waits on *that* signal — not on the
    cancellable state of any task — so the lock is held for the whole life of the
    worker even if the awaiting task, or a blanket :func:`asyncio.all_tasks`
    cancellation, is cancelled. Nothing here is an :class:`asyncio.Task`: the work
    runs on an executor future and the fallback wait is another, so a task sweep
    finds nothing to cancel out from under the running thread. An absorbed
    cancellation takes precedence over the worker's own result or failure and is
    re-raised once the thread has finished: the caller's task still cancels; what
    is prevented is connection reuse, not the cancellation itself.

    Every failure the worker sees is relayed, ``BaseException`` included. A
    narrower ``except Exception`` catches nothing when ``fn`` raises outside it, so
    both lists stay empty while ``finally: done.set()`` still fires — and the
    caller is then answered out of an empty ``outcome``, an ``IndexError`` standing
    in for the cause rather than chained to it (#680). Which of the two waits below
    runs decides whether the caller sees that or the real failure, which is why it
    presented as an intermittent fault rather than a reproducible one.

    **The completion wait is submitted at most once** (#697). Absorbing a
    cancellation hands the loop a blocking ``done.wait`` job on the default
    executor; a copy that submits a fresh one per cancellation leaves every earlier
    one running, because nothing can interrupt a thread parked in ``Event.wait``
    before the worker sets it. Repeated cancellation of one blocked call then
    occupies the whole pool, which turns one stalled store operation into a process
    that cannot run any thread work at all. Reusing the future costs a local and
    bounds the helper at two executor jobs however many cancellations arrive.
    """
    done = threading.Event()
    outcome: list[T] = []
    failure: list[BaseException] = []

    def worker() -> None:
        try:
            outcome.append(fn(*args))
        except BaseException as exc:  # relayed to the caller once the thread has finished
            failure.append(exc)
        finally:
            done.set()

    loop = asyncio.get_running_loop()
    pending: asyncio.Future[Any] = loop.run_in_executor(None, worker)
    waiting: asyncio.Future[Any] | None = None
    cancellation: asyncio.CancelledError | None = None
    while not done.is_set():
        try:
            await asyncio.shield(pending)
        except asyncio.CancelledError as exc:
            # Absorb the cancellation and keep waiting on the worker's physical
            # completion signal, so the lock outlives the still-running thread.
            # The signal is one job, reused: see the docstring.
            cancellation = exc
            if waiting is None:
                waiting = loop.run_in_executor(None, done.wait)
            pending = waiting
    if cancellation is not None:
        raise cancellation
    if failure:
        raise failure[0]
    return outcome[0]


def _refuse_home(record: MemoryRecord) -> None:
    """Refuse a write of ``record`` whose home no write may carry (ADR-0383 §2:3, §4:7).

    Raised before anything is embedded or written, so a refused write leaves nothing.

    Raises:
        MemoryStoreError: If :func:`~ai_assistant.core.types.home_may_be_written` does
            not allow the record's home.
    """
    if not home_may_be_written(record.home):
        msg = f"a {record.home.kind} home is one no write may carry (ADR-0383 §2:3)"
        raise MemoryStoreError(msg)


def _refuse_people(record: MemoryRecord) -> None:
    """Refuse a write of ``record`` carrying a set no write may carry (ADR-0393 §2:3).

    Every set it carries (:func:`~ai_assistant.core.types.record_people_sets`), its
    score and an episode's inputs' labels, floor and mark, is judged by
    :func:`~ai_assistant.core.types.people_set_may_be_written` before anything is
    embedded or written, so a refused write leaves nothing.

    Raises:
        MemoryStoreError: If any of them names a set no write may carry.
    """
    if not all(people_set_may_be_written(one) for one in record_people_sets(record)):
        msg = "a record names a set of people no write may carry (ADR-0393 §2:3)"
        raise MemoryStoreError(msg)
    if not said_may_be_written(record):
        msg = "a record carries a say or a level no write may carry (ADR-0395 §2:5, §3:3)"
        raise MemoryStoreError(msg)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _never_stored(record_id: str, expected: int | None) -> str:
    """The refusal of a conditional write naming no stored record (ADR-0219 §3).

    One message for both causes: a record never written, and one a store bound to a
    sight does not hold, which ADR-0383 §8:2 has answered exactly as the first.
    """
    return f"cannot write {record_id!r} at revision {expected}: no record is stored under that id"


def _check_page_bounds(limit: int, offset: int) -> None:
    """Refuse a paging argument outside ``[0, 2**63)`` (ADR-0073 §2).

    The check this backend most needs and the reason the contract states it: a
    negative bound would reach SQLite, which reads ``LIMIT -1`` as *no limit at
    all*, and an over-wide one raises ``OverflowError`` out of the driver — neither
    a ``MemoryStoreError`` nor anything the seam documents.

    Duplicated in :mod:`ai_assistant.memory.store` and the canonical fake rather
    than shared, exactly as ``AuditTrail.recent``'s check is: ``ai_assistant.testing``
    may not import a subsystem (golden rule 1), and ADR-0073 adds nothing to ``core``.

    Raises:
        ValueError: If either value is negative or beyond the signed 64-bit range.
    """
    for name, value in (("limit", limit), ("offset", offset)):
        if not 0 <= value < _PAGE_BOUND:
            msg = f"{name} must be in [0, 2**63), got {value}"
            raise ValueError(msg)


def _newest_revision_first(records: list[MemoryRecord]) -> list[MemoryRecord]:
    """ADR-0073 §2's total order: transaction time descending, ``id`` ascending.

    Two passes over a stable sort rather than one composite key, because the two
    halves run in opposite directions and ``datetime`` has no negation.
    """
    by_id = sorted(records, key=lambda record: record.id)
    return sorted(by_id, key=record_transaction_time, reverse=True)


def _band_values(bands: Sequence[BeliefBand]) -> frozenset[str]:
    """The stored ``band`` column values ``bands`` selects.

    ``search``'s band restriction runs in SQL against the ``band`` column, which every
    write fills from :func:`~ai_assistant.core.types.record_band` (ADR-0328 §7:11's
    derivation, rewritten on every write of the row). A memory's band is computed
    from its supports and no field of its blob holds it, so the restriction cannot
    read the blob as it once read ``provenance.source``.

    The caller's ``Sequence`` is consumed here, on ``search``'s first executed line,
    which is also ADR-0065 §3's discharge for this parameter. Duplicates in it are
    set semantics and change nothing.

    Returns:
        The selected bands' values, empty when ``bands`` is empty — the selection
        that selects nothing.
    """
    return frozenset(str(band) for band in bands)


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _stored_revision(revision: object) -> int:
    """A stored ``revision`` column as read, refusing one that is not an integer.

    ``records`` is not a ``STRICT`` table, so a damaged file can hold a ``TEXT`` or a
    ``REAL`` in the ``INTEGER`` revision column. ``int()`` would raise ``ValueError``
    on the first, which no transaction translates, and silently truncate the second
    into a stamp the store never issued. Either is a corrupt record, which every
    read reports as ``MemoryStoreError`` (ADR-0342 §2:5, ADR-0086 §6), and so does a
    conditional write that compares against it. A ``bool`` is no stamp either, so
    the test is on the exact type.

    Raises:
        MemoryStoreError: If the stored revision is not an integer.
    """
    if type(revision) is not int:
        msg = f"stored memory could not be decoded: its revision is {revision!r}"
        raise MemoryStoreError(msg)
    return revision


def _stored_row(row: Sequence[object]) -> tuple[str, int]:
    """A ``(data, revision)`` row as read, through :func:`_stored_revision`.

    Raises:
        MemoryStoreError: If the stored revision is not an integer.
    """
    return str(row[0]), _stored_revision(row[1])


def _to_micros(instant: datetime) -> int:
    """Exact integer microsecond UTC epoch for an aware datetime (issue #289).

    Lifecycle deadlines are stored and compared as integer microsecond epochs
    rather than ``REAL`` POSIX seconds. ``datetime.timestamp()`` returns an
    IEEE-754 double whose 53-bit mantissa cannot resolve microseconds near the
    far end of the datetime range: approaching year 9999 its ulp is tens of
    microseconds, so two instants ~1 µs apart collapse to one float and a
    ``deadline > now`` pre-filter can hide a record that must stay live. The
    ``timedelta`` here is exact integer arithmetic (days/seconds/microseconds
    are ints), so no precision is lost at any point in the localizable range.
    """
    delta = instant - _EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds


#: One element of a batch, ready to write: the snapshotted record, its mode, the
#: revision an ``IF_UNCHANGED`` element was computed against (``None`` in every
#: other mode, which :class:`~ai_assistant.core.types.MemoryWrite`'s validator
#: guarantees), the vector embedded for it before the lock was taken, and one vector
#: per label it carries (ADR-0345 §7:4).
type _PreparedWrite = tuple[
    MemoryRecord, MemoryWriteMode, int | None, Embedding | None, tuple[Embedding, ...]
]

#: ``search``'s person filter (ADR-0345 §9:6), one predicate per field a memory names
#: people in, ``subjects`` first: each is true of a row whose stored record names the
#: bound name there, exactly as carried (§9:3).
_NAMED_IN: Final[tuple[str, ...]] = (
    "EXISTS (SELECT 1 FROM json_each(data, '$.subjects') WHERE value = ?)",
    "EXISTS (SELECT 1 FROM json_each(data, '$.involved') WHERE value = ?)",
)


def _selects_nothing(*axes: frozenset[object] | None) -> bool:
    """Whether any applied sequence axis is **empty**, and so selects nothing.

    ADR-0113 §3's convention. A read this returns ``True`` for matches nothing by
    construction, so its result is
    empty and its ``capped`` is ``False`` and never ``True`` (ADR-0128 §2) — and it
    is taken before the embedder is paid for a query whose answer is already known.
    """
    return any(axis is not None and not axis for axis in axes)


@dataclass(frozen=True, slots=True)
class _Retrieved:
    """One relevance read's records together with what only the read can count.

    The public :meth:`SqliteMemoryStore.search` turns this into a
    :class:`~ai_assistant.core.types.MemorySearchResult`; it exists so the counts
    ADR-0119 §8 requires travel out of the read without widening the
    ``MemoryStore`` contract, which §4 forbids in terms.

    Attributes:
        records: What the read returned, in relevance order.
        capped: Whether ``_VEC_KNN_MAX_K`` bound the read short of ``limit``
            (ADR-0128 §2). Decided inside the read, because only there are the
            candidate count and the ceiling both in scope.
        observed: The counts, already keyed by ``memory.traces``' literal metric
            keys. Empty where the read short-circuited before fetching anything —
            an absent key is §3's "not observed", which is what that is.
    """

    records: list[MemoryRecord]
    capped: bool
    observed: Mapping[str, int]


def _retrieval_reading(retrieved: _Retrieved) -> traces.Reading:
    """Read one completed relevance read into its trace (ADR-0119 §8).

    ``returned`` and the returned ids are observed on **every** completed read,
    including one that short-circuited: "zero records came back" is a real
    observation, and §3 distinguishes it from the unobserved counts around it by
    the key being present with the value it has.

    Args:
        retrieved: What the read produced.

    Returns:
        The reading the emitter turns into a trace.
    """
    return traces.Reading(
        metrics={**retrieved.observed, traces.RETURNED: len(retrieved.records)},
        records={TraceRecordSet.RETURNED: [record.id for record in retrieved.records]},
    )


class SqliteMemoryStore:
    """A persistent, semantically-searchable ``MemoryStore``.

    **A store bound to a sight** (ADR-0383 §7) is a copy of this one sharing its
    connection, lock, embedder and trace emitter by reference, with the sight set.
    Withholding, every read adds the sight's own expression (:func:`seen_sql`) to the
    statement that selects its rows, before any ``ORDER BY``, ``LIMIT``, ``COUNT``
    or KNN cut, and every write refuses inside its transaction to change a row the
    sight does not see. Counting, every statement is the unbound one, and each read
    logs what the sight would have withheld of the rows it gave back.

    **Each row's home is also kept in two columns**, ``home_kind`` and ``home_id``,
    beside the record that carries it, and the sight's expression compares those, so
    no statement decodes a row to apply a sight (#3732). :meth:`_persist_record`, the
    one body every door that stores a record writes through, writes them in the same
    statement as the record, from that record's own ``home``; the upgrade to
    :data:`HOME_COLUMNS_RECORD_FORMAT` filled them for every row stored before, from the
    record as :meth:`_decode` reads it, and left them empty on a row it could not read
    a home from (ADR-0383 §5:3). Nothing else writes them, and no write changes a
    stored record's home (§4:6), so on every row this store wrote the columns and the
    decoded record name one home, and the statement answers as the predicate over the
    decoded record does (§7:3).

    **A row altered outside the store** may hold a record whose home its columns do
    not name. No read is ever wider for it: a row whose columns name no home is held by
    no bound store, and a withholding read that decodes a record its sight does not see
    refuses with ``MemoryStoreError``, as a row that does not decode is refused, rather
    than give it back (:meth:`_decoded_at`). Counting classifies each record a read
    gave back by its decoded home, and :meth:`channel_episode_ids`, which decodes
    nothing, by the columns.
    """

    def __init__(  # noqa: PLR0913 — each is a construction-fixed seam
        self,
        *,
        path: Path | str,
        embedder: Embedder,
        traces_sink: TraceSink,
        traces_now: Clock = _utcnow,
        now: Clock = _utcnow,
        sight_mode: SightMode = SightMode.COUNT,
    ) -> None:
        """Open (or create) the store at ``path``.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
            embedder: The embedder used for all records; a store is bound to one
                embedding model for its lifetime.
            traces_sink: Where this store's ``RETRIEVAL`` traces are appended
                (ADR-0119 §8). **Required with no default**, which §7 states as a
                clause of its own: "every emitting site takes a ``TraceSink`` as a
                required constructor argument with no default. A composition that
                omits it does not type-check." An optional sink defaults to
                unwired, an unwired emitter produces no traces, "and no traces is
                indistinguishable from no events".

                A :class:`~ai_assistant.core.protocols.TraceSink` and never a
                ``TraceStore``: §7 gives an emitter the append and withholds the
                walk, and this annotation is the whole of the narrowing.
            traces_now: Clock the ``RETRIEVAL`` trace's ``occurred_at`` is stamped
                from. **A seam of its own rather than a second reader of ``now``**,
                because sharing one made the instrument change the work: this
                store's contract is that a search judges every candidate against
                **one** clock reading, and an emitter reading first turned the
                read's own reading into the *second* — so an advancing clock
                retired records that a search without a trace would have returned
                (``memory_store_contract.py``'s
                ``test_search_judges_every_record_against_one_clock_reading``
                caught exactly that). ADR-0119 §5 rules that no retrieval "changes
                its result because a trace"; two clocks is how that holds rather
                than how it is promised. Defaults to the wall clock, so a test that
                freezes ``now`` for the expiry axis does not thereby freeze the
                instant a trace records.
            now: Clock used to decide whether a record has expired; injectable
                for deterministic tests. Defaults to UTC wall-clock. Guarded by
                :func:`~ai_assistant.core.clock.checked_clock`: this seam never
                reaches a `core` field validator — the reading becomes an integer
                microsecond epoch (issue #289) — so the producer is the only place
                a naive or indeterminate reading can be caught (ADR-0026 §7).
            sight_mode: Whether a store bound to a sight withholds or only counts
                (ADR-0383 §7:10), fixed here for every binding of this store. The
                composition root sets it; nothing at run time reads or changes it.

        Raises:
            IncompatibleStateError: If the store was previously built with a
                different embedding model or dimension. A **deployment** fault
                rather than a store fault (ADR-0083 §6): every stored vector is in
                a foreign space, so serving would be silently wrong, and no
                restart clears it until a human re-embeds or reconfigures.
            MemoryStoreError: If the database cannot be opened or its schema
                cannot be created — the faults that may clear on their own.
        """
        self._embedder = embedder
        self._clock = checked_clock(now, owner="SqliteMemoryStore")
        self._sight_mode = sight_mode
        self._sight: Sight | None = None
        # §3 puts the stamp on the emitter rather than on the trace store, so the
        # instant means the read and not the append. Its own clock, for the reason
        # ``traces_now`` documents.
        self._traces = traces.MemoryTraces(
            kind=TraceKind.RETRIEVAL,
            sink=traces_sink,
            now=traces_now,
            owner="SqliteMemoryStore retrieval traces",
        )
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    def _setup(self) -> sqlite3.Connection:
        inspect_existing(self._path, accepted=MEMORY_RECORD_FORMATS)
        try:
            # `isolation_level=None` puts the driver in autocommit mode, so every
            # transaction below is an explicit `BEGIN ... COMMIT` this module
            # controls. The implicit transactions the driver would otherwise open
            # are *deferred*, upgrading to a write lock only at the first write —
            # which leaves every read-then-write sequence here (`_persist_record`'s
            # rowid lookup, `_delete_sync`'s, `_clear_sync`'s count) open to
            # exactly the cross-process interleaving `BEGIN IMMEDIATE` forbids.
            # The two sibling stores in this package connect the same way.
            conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # e.g. the parent directory does not exist — no connection to close.
            # ``ValueError`` is named because a path carrying an embedded NUL
            # raises it out of the driver rather than a ``sqlite3.Error``, and a
            # bad path is this layer's fault to report rather than a raw builtin
            # escaping past the ``MemoryStoreError`` boundary this constructor
            # documents (#1933; the grant store's own clause names it too).
            msg = f"failed to open memory store at {self._path!r}: {exc}"
            raise MemoryStoreError(msg) from exc
        try:
            conn.enable_load_extension(True)
            sqlite_vec.load(conn)
            conn.enable_load_extension(False)
            # Serialize format inspection with initialization by other openers.
            # BEGIN acquires the lock without modifying database pages. Refuse
            # old state before chmod or schema writes, then restrict permissions
            # before the first write creates a rollback journal (ADR-0004).
            conn.execute("BEGIN IMMEDIATE")
            existing_format = stored_format(conn, allow_empty=True, accepted=MEMORY_RECORD_FORMATS)
            self._restrict_permissions()
            if existing_format is None:
                conn.execute("CREATE TABLE episode_record_format(version INTEGER NOT NULL)")
                conn.execute(
                    "INSERT INTO episode_record_format VALUES (?)", (MEMORY_RECORD_FORMAT,)
                )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            conn.execute(
                # ``AUTOINCREMENT`` rather than a bare ``INTEGER PRIMARY KEY``,
                # which is the difference between a *unique* key and a
                # never-reissued one (ADR-0114 §1). SQLite's ordinary rowid
                # algorithm issues one more than the largest rowid **currently in
                # use**, so deleting the highest row releases its number to the
                # next insert — and a walk that has already passed that number
                # never returns the new record, reports success, and leaves nothing
                # downstream aware the record existed. ``AUTOINCREMENT`` keeps a
                # high-water mark in ``sqlite_sequence`` and never reissues, which
                # is that clause exactly.
                #
                # The same never-reissued ``rowid`` is an episode's **number**
                # (ADR-0283 §1): one counter shared by every record, issued on
                # insertion, kept by an upsert, never reissued. ``channel_type`` and
                # ``channel_instance`` are the episode's channel, written with the
                # record (``NULL`` for a record on no channel) and indexed below with
                # the number, so no channel read reaches into the blob.
                #
                # ``is_open`` is whether the row is an open episode (ADR-0286 §12:4),
                # ``1`` or ``0``, written with every write of the record and indexed
                # below, so the reads that pass over an open episode, the walk that
                # stops at one and ``open_episodes`` decode no blob to find it.
                #
                # ``home_kind`` and ``home_id`` are the record's home (ADR-0383 §2:2),
                # written with every write of the record from its own ``home``, so a
                # bound store's sight is a comparison of columns and decodes no blob
                # (§7:3). ``NULL`` in both is a row with no home (§5:3).
                "CREATE TABLE IF NOT EXISTS records("
                "rowid INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, "
                "kind TEXT NOT NULL, data TEXT NOT NULL, "
                "expires_at INTEGER, valid_until INTEGER, valid_from INTEGER, "
                "about_person TEXT, revision INTEGER NOT NULL DEFAULT 0, occurred_at INTEGER, "
                "channel_type TEXT, channel_instance TEXT, is_open INTEGER NOT NULL DEFAULT 0, "
                "band TEXT, home_kind TEXT, home_id TEXT)"
            )
            self._init_revision_issuer(conn)
            conn.execute(
                # A table of its own rather than a row in ``meta``: ``meta`` is
                # verified as an *exact* key set by the re-embedding migration
                # (``_verify`` in ``memory/reembed.py``), so a cursor parked there
                # would fail a build-and-swap that is otherwise none of its
                # business. Keeping them apart also gives ``clear`` its ADR-0114 §4
                # discard as a single statement.
                "CREATE TABLE IF NOT EXISTS walk_positions("
                "walk TEXT PRIMARY KEY, position TEXT NOT NULL)"
            )
            self._migrate_records(conn)
            self._migrate_walk_key(conn)
            self._upgrade(conn, existing_format)
            self._index_channels(conn)
            self._verify_or_init_meta(conn)
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS vec_records "
                f"USING vec0(embedding float[{self._embedder.dimensions}] distance_metric=cosine)"
            )
            self._create_label_tables(conn)
            conn.execute("COMMIT")
        except MemoryStoreError, IncompatibleStateError:
            # Never leak the connection when opening fails; closing it also discards
            # the uncommitted `BEGIN IMMEDIATE` above, so a refused open leaves no
            # half-built schema behind. `IncompatibleStateError`
            # is listed alongside rather than covered by it: ADR-0083 §6 puts it
            # *outside* the store-error family on purpose, so it would otherwise
            # fall past every handler here and leave this connection open.
            conn.close()
            raise
        except (sqlite3.Error, OSError) as exc:
            conn.close()
            msg = f"failed to open memory store at {self._path!r}: {exc}"
            raise MemoryStoreError(msg) from exc
        return conn

    def _upgrade(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Apply, in order, each upgrade from the file's label (ADR-0326 §4:5).

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``. :meth:`_write_homes` comes
        first, so every upgrade that decodes a stored record reads it with the home this
        build requires, :meth:`_write_scores` next, so it reads it with the score, and
        :meth:`_write_says` next, so it reads it with the say and the level; each step
        after them carries a file one label on.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        self._write_homes(conn, found)
        self._write_scores(conn, found)
        self._write_says(conn, found)
        self._upgrade_to_memories(conn, found)
        self._upgrade_to_joined(conn, found)
        self._upgrade_to_pinned(conn, found)
        self._upgrade_to_placed(conn, found)
        self._upgrade_to_scheduled(conn, found)
        self._upgrade_to_continuing(conn, found)
        self._upgrade_to_taken_over(conn, found)
        self._upgrade_to_parties(conn, found)
        self._upgrade_to_understood(conn, found)
        self._upgrade_to_called(conn, found)
        self._upgrade_to_showed(conn, found)
        self._upgrade_to_facts(conn, found)
        self._upgrade_to_unread(conn, found)
        self._upgrade_to_checked(conn, found)
        self._upgrade_to_came_through(conn, found)
        self._upgrade_to_home(conn, found)
        self._upgrade_to_home_columns(conn, found)
        self._upgrade_to_scored(conn, found)
        self._upgrade_to_shown(conn, found)
        self._upgrade_to_said(conn, found)
        self._upgrade_to_voices(conn, found)
        self._upgrade_to_bar(conn, found)

    def _create_label_tables(self, conn: sqlite3.Connection) -> None:
        """Create the tables a memory's labels are embedded into (ADR-0345 §7:4).

        The store embeds each label as it embeds a memory's wording: one row per label
        in ``situation_labels``, keyed to the record's ``rowid`` as ``vec_records`` is,
        and its vector in ``vec_situation_labels`` at that row's key, in the embedding
        space of every wording. A label search is a later decision's (§7:9), so nothing
        reads them yet; every write of a memory replaces its rows, and every removal of
        the record removes them. Not ``record_labels``: a store written while ADR-0237's
        retired label index was kept may still hold a table of that name.
        """
        conn.execute(
            "CREATE TABLE IF NOT EXISTS situation_labels("
            "label_rowid INTEGER PRIMARY KEY AUTOINCREMENT, "
            "record_rowid INTEGER NOT NULL, text TEXT NOT NULL)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS situation_labels_by_record "
            "ON situation_labels(record_rowid)"
        )
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS vec_situation_labels "
            f"USING vec0(embedding float[{self._embedder.dimensions}] distance_metric=cosine)"
        )

    @staticmethod
    def _drop_labels(conn: sqlite3.Connection, rowids: Sequence[int]) -> None:
        """Remove the label rows and vectors of the records at ``rowids`` (ADR-0345 §7:4)."""
        for rowid in rowids:
            conn.execute(
                "DELETE FROM vec_situation_labels WHERE rowid IN "
                "(SELECT label_rowid FROM situation_labels WHERE record_rowid = ?)",
                (rowid,),
            )
            conn.execute("DELETE FROM situation_labels WHERE record_rowid = ?", (rowid,))

    @staticmethod
    def _init_revision_issuer(conn: sqlite3.Connection) -> None:
        """Create the revision issuer and seed it, inside the caller's transaction.

        ADR-0219 §1's never-reissued stamp needs a *persisted* issuer: "for the life
        of that store" is scoped by durability, so this one survives a close, a
        process restart and a crash. It survives them by being a row rather than a
        field — the counter is advanced inside the very transaction that writes the
        row it stamped, so a crash either commits both or neither, and an
        implementation flushing an in-memory counter on ``close`` would reissue
        after a kill.

        **A table of its own rather than a row in** ``meta``, for the reason
        ``walk_positions`` is one: ``meta`` is verified as an *exact* key set by the
        re-embedding migration (``_verify`` in ``memory/reembed.py``), so a counter
        parked there would fail a build-and-swap that is otherwise none of its
        business.

        **Not reconstructed from the rows present**, which §1 forbids by name: a
        store that recomputed ``max(revision)`` on open would reissue the stamp of
        the row it had just deleted — the one value no surviving row records.
        ``sqlite_sequence`` is exactly this shape for the walk key and this is the
        same shape for the same reason; it is a separate counter because ``rowid`` is
        per-*record* and survives an upsert, while a stamp is per-*write* and must
        not.
        """
        conn.execute(
            "CREATE TABLE IF NOT EXISTS revision_issuer("
            "singleton INTEGER PRIMARY KEY CHECK (singleton = 0), issued INTEGER NOT NULL)"
        )
        # Seeded at zero, which is the one value §1 reserves and no row may carry:
        # the first stamp this store issues is 1.
        conn.execute("INSERT OR IGNORE INTO revision_issuer(singleton, issued) VALUES (0, 0)")

    @staticmethod
    def _issue_revision(conn: sqlite3.Connection, count: int = 1) -> int:
        """Take ``count`` stamps from the issuer, returning the last one.

        Advanced inside the caller's transaction, so the stamps and the rows they
        are written onto commit together (ADR-0219 §1). The values handed out are
        the ``count`` integers ending at the return value; a single write takes one
        and the migration's backfill takes a page at a time.

        Read back with a second statement rather than ``RETURNING``, which keeps the
        floor at the SQLite this project already requires rather than raising it for
        one clause.
        """
        conn.execute("UPDATE revision_issuer SET issued = issued + ? WHERE singleton = 0", (count,))
        (issued,) = conn.execute(
            "SELECT issued FROM revision_issuer WHERE singleton = 0"
        ).fetchone()
        return int(issued)

    def _migrate_records(self, conn: sqlite3.Connection) -> None:
        """Bring the lifecycle columns to epochs, and add the subject and window columns.

        Three migrations, applied in that order because the first rebuilds the
        table the others would otherwise alter.

        **The open-window column** (ADR-0128 §1, mechanism left to this lane by §6)
        is a nullable ``valid_from INTEGER`` holding the exact microsecond epoch of
        each record's ``validity.valid_from``, so ``search`` can bind that end of
        the window *before* its ranking cut. It is the one eligibility axis with no
        column of its own: ADR-0045 §9 left the rare end in the JSON blob because
        the post-cut pass could afford to decode it, and §1 removes that pass.
        Comparing it as stored is not an option — pydantic emits ISO text of
        **variable precision** (``...T00:00:00Z`` for a whole second and
        ``...T00:00:00.123456Z`` otherwise) and ``'.' < 'Z'``, so a SQL text
        comparison orders a sub-second instant *before* a whole-second one at the
        same second and would hide a record that is live or admit one that is not.
        The column makes every predicate in the pre-filter exact integer
        arithmetic, beside the two lifecycle columns doing the same job.

        Unlike ``about_person`` it is **backfilled from each blob** rather than left
        ``NULL``, and the difference is not cosmetic: ``NULL`` reads as *open*, so
        an un-backfilled column would make every not-yet-live record eligible on a
        migrated store — a record ADR-0045 §6 requires the read path to hide. The
        backfill is chunked by ``rowid`` and each chunk is fetched whole before any
        ``UPDATE`` runs, so no read cursor is open over ``records`` while it is
        being written and a large store is still not materialised at once.

        **The subject column** (ADR-0100 §8) is a nullable ``about_person TEXT``
        added to an existing table and backfilled ``NULL`` — which is what
        ``ALTER TABLE ... ADD COLUMN`` does with no default, and it is the right
        value rather than a placeholder: a record written before the field existed
        states no subject, and ADR-0100 §8 forbids inferring one for it from
        content, from ``participants`` or from a model. No re-derivation, no
        behaviour change; ADR-0045 §9's shape.

        **The blob stays the truth and the column is a derived index**, exactly as
        ``expires_at`` and ``valid_until`` are: every read decodes the record from
        ``data``, so nothing here can disagree with what was stored. Nothing
        queries the column yet — ADR-0101 is the ADR that gives it a predicate, and
        ADR-0100 §2 placed the field on the envelope partly so that predicate
        lands on a column beside the two that already filter reads rather than
        reaching through a nested object into JSON.

        Every legacy table shape is handled by one rebuild: a pre-ADR-0007 table
        (neither column), a post-ADR-0007 table (``expires_at REAL`` only), and
        the current-but-``REAL`` table (both columns ``REAL``) all become a table
        whose lifecycle columns are ``INTEGER`` microsecond epochs. All three are
        backfilled from each record's *exact* ISO instant in its JSON blob
        (ADR-0045 §9), so a value a prior ``REAL`` column had already rounded is
        restored to full precision, and a pre-column table does not resurrect an
        already-expired memory as ``NULL`` (no deadline).

        The rebuild is required rather than an in-place ``ALTER``: SQLite has no
        ``ALTER COLUMN TYPE``, and ``REAL`` affinity would silently re-float any
        integer written to a legacy column, so the *affinity* itself must change.
        We recreate the table and copy the rows rather than ``DROP COLUMN`` (which
        needs SQLite 3.35+); the copy carries each original ``rowid`` forward
        explicitly, so the ``vec_records`` join by rowid stays intact.

        It runs in an **explicit** transaction — its caller's. SQLite auto-commits
        a bare DDL statement when no transaction is open (issue #289 review), so
        without one a failure during the row copy would leave the schema already
        swapped and the values un-backfilled — permanently, since a later open
        would see ``INTEGER`` columns and skip migration, resurrecting expired
        rows. Inside the transaction every statement — the DDL included — rolls
        back together on any failure, and a crash mid-rebuild is covered too: the
        uncommitted transaction is discarded by SQLite on the next open.

        The transaction is :meth:`_setup`'s ``BEGIN IMMEDIATE`` rather than one
        opened here, which is what puts the ``PRAGMA table_info`` read below
        *inside* it. Opened here, the shape check would run outside the write lock
        and two processes upgrading one legacy file could both read the
        pre-migration columns and both rebuild (#526). It also means this method
        must not begin or commit anything of its own: nesting a ``BEGIN`` inside
        the open one raises, and committing here would publish a half-built schema.
        """
        info = {row[1]: str(row[2]).upper() for row in conn.execute("PRAGMA table_info(records)")}
        if info.get("expires_at") == "INTEGER" and info.get("valid_until") == "INTEGER":
            if "about_person" not in info:
                # The epoch schema is already current, so only the subject column
                # is outstanding. An in-place ``ADD COLUMN`` is enough here where
                # the epoch migration needed a rebuild: this adds a column rather
                # than changing an existing column's affinity, and the value every
                # existing row takes is the one ``ADD COLUMN`` supplies.
                conn.execute("ALTER TABLE records ADD COLUMN about_person TEXT")
            if "valid_from" not in info:
                conn.execute("ALTER TABLE records ADD COLUMN valid_from INTEGER")
                self._backfill_valid_from(conn)
            if "occurred_at" not in info:
                # Episode inspection orders and pages by this instant (ADR-0237
                # §1's window axis, which it was added for, retired with
                # ``search``'s structured axes), and it lives in the blob as ISO
                # text of *variable precision* — the same reason ``valid_from``
                # became a column. Backfilled rather than left ``NULL`` because
                # ``NULL`` is read as *no instant*, which is correct for every kind
                # but the episodic one and wrong for every episode already stored:
                # an un-backfilled column would sort every captured episode last
                # and drop it from every later page, silently.
                conn.execute("ALTER TABLE records ADD COLUMN occurred_at INTEGER")
                self._backfill_occurred_at(conn)
            if "revision" not in info:
                # ``NOT NULL DEFAULT 0`` so the migrated shape is byte for byte the
                # created one, and because ``ADD COLUMN`` demands a non-null default
                # for a ``NOT NULL`` column. The ``0`` every existing row takes is
                # the state ADR-0219 §1 *forbids* a stored row to be in, which is
                # why the backfill below is not optional and why both run inside
                # :meth:`_setup`'s one transaction: a half-backfilled column would
                # leave rows at the reserved value.
                conn.execute("ALTER TABLE records ADD COLUMN revision INTEGER NOT NULL DEFAULT 0")
                self._backfill_revisions(conn)
            return
        conn.execute(
            # Carries ``AUTOINCREMENT`` so a store on the legacy epoch schema pays
            # for one rebuild rather than two: :meth:`_migrate_walk_key` finds the
            # key already adopted and returns.
            "CREATE TABLE records_migrated("
            "rowid INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, "
            "kind TEXT NOT NULL, data TEXT NOT NULL, "
            "expires_at INTEGER, valid_until INTEGER, valid_from INTEGER, "
            "about_person TEXT, revision INTEGER NOT NULL DEFAULT 0, occurred_at INTEGER)"
        )
        # Stream the source rows through a dedicated read cursor rather than
        # ``fetchall()``, so migrating a large legacy store does not
        # materialise the whole ``records`` table in memory at once. Reads
        # come from ``records`` and writes go to ``records_migrated`` — a
        # different table — so the scan cursor stays valid across the inserts.
        read = conn.execute("SELECT rowid, id, kind, data FROM records")
        for rowid, id_, kind, data in read:
            expires = self._micros_from_json(data, "expires_at")
            valid_until = self._micros_from_json(data, "valid_until", nested="validity")
            # Recovered from the blob like the two beside it, and for the reason
            # this migration recovers them at all: an un-backfilled ``valid_from``
            # is ``NULL``, which reads as an *open* window, so a not-yet-live
            # record would become eligible for every pre-filtered read.
            valid_from = self._micros_from_json(data, "valid_from", nested="validity")
            # Recovered from the blob, for the reason the two beside it are: an
            # un-backfilled ``occurred_at`` is ``NULL``, ``NULL`` is read as *no
            # instant*, and every already-stored episode would then fall out of
            # episode inspection's order and paging.
            occurred_at = self._micros_from_json(data, "occurred_at")
            # ``about_person`` is left NULL rather than read out of ``data``: a
            # table this old predates the field, so its blobs carry no subject to
            # recover, and ADR-0100 §8 forbids deriving one from anything else.
            conn.execute(
                "INSERT INTO records_migrated"
                "(rowid, id, kind, data, expires_at, valid_until, valid_from, occurred_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (rowid, id_, kind, data, expires, valid_until, valid_from, occurred_at),
            )
        conn.execute("DROP TABLE records")
        conn.execute("ALTER TABLE records_migrated RENAME TO records")
        # Every copied row landed on the column's ``0`` default — the value ADR-0219
        # §1 reserves for a record no store has stored — so the rebuild owes the
        # same backfill the in-place ``ADD COLUMN`` above owes, in this same
        # transaction.
        self._backfill_revisions(conn)

    def _backfill_revisions(self, conn: sqlite3.Connection) -> None:
        """Issue a stamp for every row still at the reserved ``0`` (ADR-0219 §10).

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, like every other migration
        here, so the column, the stamps and the advanced issuer commit together or
        not at all. A half-backfilled column would leave some rows at ``0``, which
        is the state §1 forbids: ``0`` is reserved for a record no store has stored,
        so a row carrying it would match a caller-constructed default expectation —
        the fail-open case §2 closes twice, reintroduced by the migration.

        **The stamps are issued, never derived from** ``rowid``. A ``rowid`` is a
        signed 64-bit integer a legacy table can hold *negative* — this store carries
        a case planting exactly that
        (``test_a_walk_yields_a_legacy_record_whose_rowid_is_below_zero``), because
        ``rowid`` was only issued by ``AUTOINCREMENT`` from ADR-0114 onwards — so a
        rowid-derived stamp would breach both ``ge=0`` and §1's positivity on rows
        the store is obliged to keep. Issuing also leaves the issuer standing above
        every value handed out, which is what makes the *next* write after a reopen
        take a stamp the backfill never issued.

        **Chunked, each page read whole before anything is written**, and the first
        page takes no bound at all — :meth:`_backfill_valid_from`'s shape, for the
        reason stated there: there is no sentinel below every possible ``rowid`` to
        seed with, and a skipped row would keep the reserved value.
        """
        chunk = conn.execute(
            "SELECT rowid FROM records ORDER BY rowid LIMIT ?", (_BACKFILL_CHUNK,)
        ).fetchall()
        while chunk:
            # One advance of the issuer per page rather than per row: the page's
            # stamps are the ``len(chunk)`` integers ending at ``last``, every one of
            # them a value this store has never issued.
            last = self._issue_revision(conn, len(chunk))
            first = last - len(chunk) + 1
            for offset, (rowid,) in enumerate(chunk):
                conn.execute(
                    "UPDATE records SET revision = ? WHERE rowid = ?", (first + offset, rowid)
                )
            chunk = conn.execute(
                "SELECT rowid FROM records WHERE rowid > ? ORDER BY rowid LIMIT ?",
                (chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()

    def _backfill_valid_from(self, conn: sqlite3.Connection) -> None:
        """Fill a freshly-added ``valid_from`` column from each record's blob.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, like every other
        migration here, so the ``ADD COLUMN`` and the values it needs commit
        together or not at all — a half-backfilled column would leave every
        unvisited row reading as an open window, which is the state ADR-0045 §6
        forbids the read path to be in.

        **Chunked, and each chunk is read whole before anything is written.** The
        sibling rebuilds stream a cursor because their reads and writes are on
        different tables; here both are ``records``, and SQLite leaves the
        behaviour of a scan undefined when the table under it is modified. Paging
        by ``rowid`` keeps the memory bound of a streamed read without opening a
        cursor across an ``UPDATE``.

        **The first page is unbounded, and that is not a stylistic choice.** A
        ``rowid`` is a signed 64-bit integer and a legacy table can hold a
        *negative* one — this store has a case that plants exactly that
        (``test_a_walk_yields_a_legacy_record_whose_rowid_is_below_zero``), because
        ``rowid`` was only issued by ``AUTOINCREMENT`` from ADR-0114 onwards.
        Seeding the cursor at ``0`` and paging on ``rowid > ?`` would skip every row
        at or below it, which is the failure ADR-0114 §4 names for the walk's own
        cursor — ``0`` "silently skips every row at or below it". It is worse here
        than there: a skipped row keeps ``valid_from = NULL``, ``NULL`` is an *open*
        window, and ``search`` binds that column before its ranking cut, so the
        skipped record is not merely missed but **returned**. There is no sentinel
        below every possible ``rowid`` to seed with, so the first page takes no
        bound at all and the cursor starts from what it actually found.
        """
        chunk = conn.execute(
            "SELECT rowid, data FROM records ORDER BY rowid LIMIT ?", (_BACKFILL_CHUNK,)
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                conn.execute(
                    "UPDATE records SET valid_from = ? WHERE rowid = ?",
                    (self._micros_from_json(data, "valid_from", nested="validity"), rowid),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE rowid > ? ORDER BY rowid LIMIT ?",
                (chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()

    def _backfill_occurred_at(self, conn: sqlite3.Connection) -> None:
        """Fill a freshly-added ``occurred_at`` column from each record's blob.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, like every other
        migration here, so the ``ADD COLUMN`` and the values it needs commit
        together or not at all — a half-backfilled column leaves every unvisited
        episode reading as *no instant*, which episode inspection's order and
        paging would then misplace.

        **Chunked, each chunk read whole before anything is written, and the first
        page unbounded**, for :meth:`_backfill_valid_from`'s reasons exactly: reads
        and writes are on one table so a cursor may not straddle them, and a legacy
        ``rowid`` can be negative, so seeding the cursor at ``0`` would skip every
        row at or below it.

        A record of a kind carrying no ``occurred_at`` takes ``NULL``, which is the
        right value rather than a placeholder: only :class:`EpisodicMemory` carries
        the field, and ADR-0237 §6 rules that a record carrying no value on an axis
        is reached by no filter on it.
        """
        chunk = conn.execute(
            "SELECT rowid, data FROM records ORDER BY rowid LIMIT ?", (_BACKFILL_CHUNK,)
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                conn.execute(
                    "UPDATE records SET occurred_at = ? WHERE rowid = ?",
                    (self._micros_from_json(data, "occurred_at"), rowid),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE rowid > ? ORDER BY rowid LIMIT ?",
                (chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()

    def _migrate_walk_key(self, conn: sqlite3.Connection) -> None:
        """Adopt the never-reissued walk key over an existing table (ADR-0114 §1).

        A one-time rebuild, and the largest piece of work ADR-0114 creates. It is
        bounded: it changes how **new** positions are issued, not what any existing
        row's position is, and every current ``rowid`` stays exactly where it is so
        the ``vec_records`` join — by ``rowid``, with no foreign key — keeps
        working. A deployment that has never run a scheduled walk loses nothing by
        it, which is every deployment on the schema this replaces.

        **Seeding the high-water mark is the ordinary thing rather than a
        contrivance**: copying the rows with their original ``rowid``s is itself
        what sets ``sqlite_sequence`` to ``max(rowid)``, because that is what
        adopting ``AUTOINCREMENT`` over an existing table does. So the first key
        issued afterwards is greater than every key *present* at that moment, which
        is precisely the guarantee ADR-0114 §1's third clause states — and no more.
        A number some long-deleted row once held may be issued again, and that is
        sound rather than merely tolerated: no walk position exists before the walk
        surface does, so no cursor has ever named that range. A legacy database
        holding only ``rowid`` 1 is indistinguishable from one that held 2 and
        deleted it — neither ``records`` nor ``meta`` retains a deleted maximum and
        there is no ``sqlite_sequence`` to consult — so seeding above the largest
        value the store *ever* held is not a thing any implementation could do.

        Detected from the table's own DDL rather than from a schema-version row,
        because this store has never carried one: :meth:`_migrate_records`
        shape-sniffs through ``PRAGMA table_info`` for the same reason, and
        ``AUTOINCREMENT`` is not a column attribute ``table_info`` reports.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, like its sibling and for
        its reasons: the DDL and the row copy roll back together on any failure, a
        crash mid-rebuild is discarded on the next open, and the shape check itself
        sits inside the write lock so two processes upgrading one file cannot both
        decide to rebuild.
        """
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'records'"
        ).fetchone()
        if row is None or "AUTOINCREMENT" in str(row[0]).upper():
            return
        conn.execute(
            "CREATE TABLE records_walkable("
            "rowid INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, "
            "kind TEXT NOT NULL, data TEXT NOT NULL, "
            "expires_at INTEGER, valid_until INTEGER, valid_from INTEGER, "
            "about_person TEXT, revision INTEGER NOT NULL DEFAULT 0, occurred_at INTEGER)"
        )
        # Streamed through a dedicated read cursor rather than ``fetchall()``, as
        # the sibling rebuild is, so migrating a large store does not materialise
        # ``records`` whole. Reads and writes are on different tables, so the scan
        # cursor stays valid across the inserts.
        #
        # ``revision`` is carried across explicitly rather than re-backfilled:
        # :meth:`_migrate_records` runs first and leaves every row stamped on every
        # path, so re-issuing here would burn a second stamp per row for nothing and
        # — worse — would make a rebuild look like a write to a caller holding a
        # revision it read before the upgrade (ADR-0219 §1).
        read = conn.execute(
            "SELECT rowid, id, kind, data, expires_at, valid_until, valid_from, about_person, "
            "revision, occurred_at FROM records"
        )
        for source in read:
            conn.execute(
                "INSERT INTO records_walkable"
                "(rowid, id, kind, data, expires_at, valid_until, valid_from, about_person, "
                "revision, occurred_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                source,
            )
        conn.execute("DROP TABLE records")
        conn.execute("ALTER TABLE records_walkable RENAME TO records")

    def _upgrade_to_memories(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at the previous label into the memory record (ADR-0328 §16).

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after the column migrations
        and before any read or write is admitted, and either completes or leaves the
        file as it found it (ADR-0326 §4:3): every statement below rolls back with the
        transaction on any failure, the label included.

        - **The band column** is added where the file lacks it, and filled for every
          row from :func:`~ai_assistant.core.types.record_band` — ADR-0328 §7:11's
          derivation, which every later write rewrites.
        - **Each semantic, preference or procedural record becomes a memory at the
          same id**, by §16's table (:func:`~ai_assistant.memory._legacy.memory_from_legacy`):
          no model, and nothing dropped (§16:1, ADR-0326 §4:4). Its ``revision`` is
          carried rather than reissued, as :meth:`_migrate_walk_key` carries it: the
          upgrade is no caller's write. Its vector is kept: it embeds the record's
          ``content``, which is the wording except where a preference's context or a
          procedural record's steps were appended.
        - **No episode is rewritten** (§16:7), a recall item naming ``semantic``
          included; only its band column is filled.
        - **The label advances** to :data:`MEMORIES_RECORD_FORMAT` (§16:8), from which
          :meth:`_upgrade_to_joined` takes it on (ADR-0326 §4:5).

        A fresh store, written at the new label from its first open, has nothing to
        upgrade, and neither has a file already at it.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store.

        Raises:
            MemoryStoreError: If a stored record cannot be upgraded. Nothing is
                written, and the file is left as it was found.
        """
        columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(records)")}
        if "band" not in columns:
            conn.execute("ALTER TABLE records ADD COLUMN band TEXT")
        if found != EPISODE_RECORD_FORMAT:
            return
        now = self._now()
        chunk = conn.execute(
            "SELECT rowid, kind, data FROM records ORDER BY rowid LIMIT ?", (_BACKFILL_CHUNK,)
        ).fetchall()
        while chunk:
            for rowid, kind, data in chunk:
                self._upgrade_row(conn, int(rowid), str(kind), str(data), now)
            chunk = conn.execute(
                "SELECT rowid, kind, data FROM records WHERE rowid > ? ORDER BY rowid LIMIT ?",
                (chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()
        conn.execute("UPDATE episode_record_format SET version = ?", (MEMORIES_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_joined(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0332 §7:8's, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_memories` has carried a file at 12 to 13, so the upgrades
        chain (ADR-0326 §4:5), and it completes or rolls back with the transaction
        (§4:3).

        **The label alone advances.** A record written at 13 validates unchanged under
        this build: ``joined`` and ``continues`` default to empty, and no record names a
        stage or a rule that did not exist. Nothing is rewritten, so nothing can be
        dropped (§4:4). What the label buys is §5:3's refusal: an older build, which
        reads 12 and 13, refuses a file whose records may carry what it would misread.
        The label is :data:`JOINED_RECORD_FORMAT`, from which :meth:`_upgrade_to_pinned`
        takes it on.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which needs no upgrade, or a file already past this one.
        """
        if found is None or found >= JOINED_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (JOINED_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_pinned(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0338 §4:4's, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_joined` has carried a file at 13 to 14, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone advances.** A record written at 14 validates unchanged under
        this build: no stored support names the ``pin`` part or the ``pinned`` origin,
        which only this build admits, and every value one names keeps its meaning, its
        standing and its band, so no ``band`` column moves. Nothing is rewritten, so
        nothing can be dropped (§4:4). What the label buys is §5:3's refusal: an older
        build, which reads 12 to 14, refuses a file whose memories may carry a pinned
        support it would not read.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= PINNED_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (PINNED_RECORD_FORMAT,))

    def _upgrade_to_placed(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0345 §13's, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_pinned` has carried a file to 15, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **Every memory is rewritten** by
        :func:`~ai_assistant.memory._placed_upgrade.placed_memory`, with no model and
        nothing dropped (§13:1): each support gains its holder from the record it
        points at as this file holds it, or from its origin alone where that episode is
        gone (§13:2); ``about_person`` becomes ``subjects``; each topic becomes a label
        added by ``migration`` (§10:2). Its ``revision`` and its vector are kept: the
        upgrade is no caller's write, and its wording is unchanged. **A carried label is
        not embedded here**, as ADR-0328 §16's upgrade embedded nothing: the store embeds
        a memory's labels as it embeds its wording, at a write, and the next write of
        the memory embeds them. No episode is rewritten.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.

        Raises:
            MemoryStoreError: If a stored memory cannot be upgraded. Nothing is
                written, and the file is left as it was found.
        """
        if found is None or found >= PLACED_RECORD_FORMAT:
            return
        now = self._now()

        def episode(episode_id: str) -> EpisodicMemory | None:
            held = conn.execute(
                "SELECT data FROM records WHERE id = ? AND kind = ?",
                (episode_id, MemoryKind.EPISODIC.value),
            ).fetchone()
            if held is None:
                return None
            # The episode is read before ADR-0349 §10:6's upgrade, later in the chain,
            # has carried its ``continues``: carried here first, so this build reads it.
            decoded = self._decode_carried(str(held[0]))
            return decoded if isinstance(decoded, EpisodicMemory) else None

        chunk = conn.execute(
            "SELECT rowid, data FROM records WHERE kind = ? ORDER BY rowid LIMIT ?",
            (MemoryKind.MEMORY.value, _BACKFILL_CHUNK),
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                try:
                    memory = placed_memory(json.loads(data), episode=episode, now=now)
                except (ValueError, TypeError, KeyError) as exc:
                    msg = f"a memory stored before ADR-0345 could not be upgraded: {exc}"
                    raise MemoryStoreError(msg) from exc
                conn.execute(
                    "UPDATE records SET data = ?, band = ? WHERE rowid = ?",
                    (
                        memory.model_dump_json(exclude={"revision"}),
                        str(record_band(memory)),
                        int(rowid),
                    ),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE kind = ? AND rowid > ? "
                "ORDER BY rowid LIMIT ?",
                (MemoryKind.MEMORY.value, chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()
        conn.execute("UPDATE episode_record_format SET version = ?", (PLACED_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_scheduled(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0350's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_placed` has carried a file to 16, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone advances** (#3429). A record written at 16 validates
        unchanged under this build: ``PlanningRound.place`` defaults to ``None``, which
        is what every round a build at 16 wrote holds or omits (§12:8), and no stored
        episode names ``InputOrigin.assistant``, which only this build admits (§12:7).
        Nothing is rewritten, so nothing can be dropped (§4:4). What the label buys is
        §5:3's refusal: an older build, which reads 12 to 16, refuses a file whose
        episodes may carry a place or an origin it would not read, rather than failing
        on the read.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= SCHEDULED_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (SCHEDULED_RECORD_FORMAT,))

    def _upgrade_to_continuing(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0349 §10:6's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_scheduled` has carried a file to 17, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **Each episode whose understandings record ``continues`` is rewritten** by
        :func:`~ai_assistant.memory._continuing_upgrade.continuing_episode`: one naming
        an activation becomes a one-element sequence, and one naming none an empty one
        (§10:6). The rewritten record is decoded whole before it is written, so nothing
        is dropped or cut (§4:4), and it is written as the store writes every record.
        An earlier upgrade that reads an episode before this one has run reads it through
        :meth:`_decode_carried`, carried the same way, so the chain holds (§4:5).
        Its ``revision`` and its vector are kept: the upgrade is no caller's write, and
        an episode's search text, which its vector embeds, does not move. An episode
        that records no ``continues``, as one written before ADR-0332, and every
        memory, are not rewritten.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.

        Raises:
            MemoryStoreError: If a stored episode cannot be upgraded. Nothing is
                written, and the file is left as it was found.
        """
        if found is None or found >= CONTINUING_RECORD_FORMAT:
            return
        chunk = conn.execute(
            "SELECT rowid, data FROM records WHERE kind = ? ORDER BY rowid LIMIT ?",
            (MemoryKind.EPISODIC.value, _BACKFILL_CHUNK),
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                try:
                    stored = json.loads(data)
                except ValueError as exc:
                    msg = f"an episode stored before ADR-0349 could not be upgraded: {exc}"
                    raise MemoryStoreError(msg) from exc
                if not isinstance(stored, dict) or not continuing_episode(stored):
                    continue
                # ADR-0351 §9's and ADR-0353 §9:6's upgrades, later in the chain, carry
                # the trigger's parties and the versions' form, which this build reads:
                # carried here first, so the record decodes, and those upgrades find it
                # already carried (each is idempotent).
                self._carry_parties(stored)
                understood_episode(stored)
                called_episode(stored)
                episode = self._decode(json.dumps(stored))
                conn.execute(
                    "UPDATE records SET data = ? WHERE rowid = ?",
                    (episode.model_dump_json(exclude={"revision"}), int(rowid)),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE kind = ? AND rowid > ? "
                "ORDER BY rowid LIMIT ?",
                (MemoryKind.EPISODIC.value, chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()
        conn.execute("UPDATE episode_record_format SET version = ?", (CONTINUING_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_taken_over(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0352 §6:5's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_continuing` has carried a file to 18, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone advances.** A record written at 18 validates unchanged under
        this build: ``EpisodeProcessingRecord.taken_over_by`` defaults to ``None``, which
        is what every record a build at 18 wrote omits, since no build before ADR-0352
        recorded who took a matter (§5:2). Nothing is rewritten, so nothing can be
        dropped (§4:4). What the label buys is §5:3's refusal: an older build, which
        reads 12 to 18, refuses a file whose episodes carry a field it would not read,
        rather than failing on the read.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= TAKEN_OVER_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (TAKEN_OVER_RECORD_FORMAT,))

    def _upgrade_to_parties(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0351 §9's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_taken_over` has carried a file to 19, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **Every stored episode with a processing record is rewritten** by
        :func:`~ai_assistant.memory._parties_upgrade.parties_episode`, with no model and
        nothing dropped (ADR-0351 §9:1): its trigger's stored ``origin`` gives way to
        the parties its kind declares, applied to the record as stored (§9:2), and each
        message it or a join on it records gains its party; a record the rule does not
        cover gets ``None`` parties, and each of its messages ``None`` (§9:3). The
        rewritten record is decoded whole before it is written, so nothing is dropped
        or cut (ADR-0326 §4:4), and it is written as the store writes every record. Its
        ``revision`` and its vector are kept: the upgrade is no caller's write, and an
        episode's search text, which its vector embeds, does not move, since what the
        parties give every stored record is the origin it was recorded under. **No
        support is rewritten** (ADR-0351 §9:4), and no understanding version or joined
        input gains a relay mark (§9:6). An earlier upgrade that reads an episode before
        this one has run reads it through :meth:`_decode_carried`, carried the same way.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.

        Raises:
            MemoryStoreError: If a stored episode cannot be upgraded. Nothing is
                written, and the file is left as it was found.
        """
        if found is None or found >= PARTIES_RECORD_FORMAT:
            return
        chunk = conn.execute(
            "SELECT rowid, data FROM records WHERE kind = ? ORDER BY rowid LIMIT ?",
            (MemoryKind.EPISODIC.value, _BACKFILL_CHUNK),
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                try:
                    stored = json.loads(data)
                except ValueError as exc:
                    msg = f"an episode stored before ADR-0351 could not be upgraded: {exc}"
                    raise MemoryStoreError(msg) from exc
                if not isinstance(stored, dict) or not self._carry_parties(stored):
                    continue
                # ADR-0353 §9:6's upgrade, next in the chain, carries the versions' form,
                # and ADR-0356 §13:5's the record's version, which this build reads:
                # carried here first, as above.
                understood_episode(stored)
                called_episode(stored)
                episode = self._decode(json.dumps(stored))
                conn.execute(
                    "UPDATE records SET data = ? WHERE rowid = ?",
                    (episode.model_dump_json(exclude={"revision"}), int(rowid)),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE kind = ? AND rowid > ? "
                "ORDER BY rowid LIMIT ?",
                (MemoryKind.EPISODIC.value, chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()
        conn.execute("UPDATE episode_record_format SET version = ?", (PARTIES_RECORD_FORMAT,))

    def _upgrade_to_understood(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0353 §9's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_parties` has carried a file to 20, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **Every stored episode whose understanding versions hold a retired field is
        rewritten** by :func:`~ai_assistant.memory._understanding_upgrade.understood_episode`,
        with no model (ADR-0353 §9:6): each version loses its ground, references,
        relationships, unresolved matters and answer pointers, by the owner's ruling
        under ADR-0326 §4:4, and keeps what it drew on, its references' and
        relationships' referents joining its ``meaning_referents``. Nothing else of the
        episode moves, and no record is dropped. The rewritten record is decoded whole
        before it is written, and written as the store writes every record. Its
        ``revision`` and its vector are kept: the upgrade is no caller's write, and an
        episode's vector embeds its ``content``, which does not move. An open episode is
        rewritten as a frozen one is. Every memory is left alone. An earlier upgrade
        that reads an episode before this one has run reads it through
        :meth:`_decode_carried`, carried the same way.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.

        Raises:
            MemoryStoreError: If a stored episode cannot be upgraded. Nothing is
                written, and the file is left as it was found.
        """
        if found is None or found >= UNDERSTOOD_RECORD_FORMAT:
            return
        chunk = conn.execute(
            "SELECT rowid, data FROM records WHERE kind = ? ORDER BY rowid LIMIT ?",
            (MemoryKind.EPISODIC.value, _BACKFILL_CHUNK),
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                try:
                    stored = json.loads(data)
                except ValueError as exc:
                    msg = f"an episode stored before ADR-0353 could not be upgraded: {exc}"
                    raise MemoryStoreError(msg) from exc
                if not isinstance(stored, dict) or not understood_episode(stored):
                    continue
                # ADR-0356 §13:5's upgrade, next in the chain, carries the record's
                # version, which this build reads: carried here first, as above.
                called_episode(stored)
                episode = self._decode(json.dumps(stored))
                conn.execute(
                    "UPDATE records SET data = ? WHERE rowid = ?",
                    (episode.model_dump_json(exclude={"revision"}), int(rowid)),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE kind = ? AND rowid > ? "
                "ORDER BY rowid LIMIT ?",
                (MemoryKind.EPISODIC.value, chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()
        conn.execute("UPDATE episode_record_format SET version = ?", (UNDERSTOOD_RECORD_FORMAT,))

    def _upgrade_to_called(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0356 §13's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_understood` has carried a file to 21, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **Every stored episode with a processing record is rewritten** by
        :func:`~ai_assistant.memory._calls_upgrade.called_episode`, with no model: its
        record is carried to ``schema_version`` 12, every stored field whole, with
        ``call_records`` empty, since no build before ADR-0356 recorded what came of a
        call (§13:5). The rewritten record is decoded whole before it is written, and
        written as the store writes every record. Its ``revision`` and its vector are
        kept: the upgrade is no caller's write, and an episode's vector embeds its
        ``content``, which does not move. An open episode is rewritten as a frozen one
        is. No memory is rewritten: ``SupportPart`` gains ``message_call``, which no
        stored support names, and the label is what makes an older build refuse a file
        whose memories may name it (ADR-0326 §5:3). An earlier upgrade that reads an
        episode before this one has run reads it through :meth:`_decode_carried`,
        carried the same way.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.

        Raises:
            MemoryStoreError: If a stored episode cannot be upgraded. Nothing is
                written, and the file is left as it was found.
        """
        if found is None or found >= CALLED_RECORD_FORMAT:
            return
        chunk = conn.execute(
            "SELECT rowid, data FROM records WHERE kind = ? ORDER BY rowid LIMIT ?",
            (MemoryKind.EPISODIC.value, _BACKFILL_CHUNK),
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                try:
                    stored = json.loads(data)
                except ValueError as exc:
                    msg = f"an episode stored before ADR-0356 could not be upgraded: {exc}"
                    raise MemoryStoreError(msg) from exc
                if not isinstance(stored, dict) or not called_episode(stored):
                    continue
                episode = self._decode(json.dumps(stored))
                conn.execute(
                    "UPDATE records SET data = ? WHERE rowid = ?",
                    (episode.model_dump_json(exclude={"revision"}), int(rowid)),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE kind = ? AND rowid > ? "
                "ORDER BY rowid LIMIT ?",
                (MemoryKind.EPISODIC.value, chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()
        conn.execute("UPDATE episode_record_format SET version = ?", (CALLED_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_showed(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0358 §11's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_called` has carried a file to 22, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone advances.** A record written at 22 validates unchanged under
        this build (§11:6): ``RecordedCall.showed`` defaults to ``None``, which is what
        every entry a build at 22 wrote omits, since no build before ADR-0358 kept what a
        call showed. Nothing is rewritten, so nothing can be dropped (§4:4). What the
        label buys is §5:3's refusal: an older build, which reads 12 to 22, refuses a
        file whose episodes carry a field it would not read, rather than failing on the
        read.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= SHOWED_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (SHOWED_RECORD_FORMAT,))

    def _upgrade_to_facts(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0368 §2's episode record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_showed` has carried a file to 23, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **Every stored episode with a processing record is rewritten** by
        :func:`~ai_assistant.memory._facts_upgrade.facts_episode`, with no model: its
        trigger and each of its messages, and each joined input's messages, gain who sent
        them, and the record and each joined input gain the three facts, each as the
        channel-type rule of its day said of it (ADR-0368 §2), so a work stored before
        reads whole once that rule is gone. Nothing is dropped (§4:4). The rewritten
        record is decoded whole before it is written, and written as the store writes
        every record. Its ``revision`` and its vector are kept: the upgrade is no caller's
        write, and an episode's vector embeds its ``content``, which does not move. An
        open episode is rewritten as a frozen one is, and every memory is left alone.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.

        Raises:
            MemoryStoreError: If a stored episode cannot be upgraded. Nothing is
                written, and the file is left as it was found.
        """
        if found is None or found >= FACTS_RECORD_FORMAT:
            return
        chunk = conn.execute(
            "SELECT rowid, data FROM records WHERE kind = ? ORDER BY rowid LIMIT ?",
            (MemoryKind.EPISODIC.value, _BACKFILL_CHUNK),
        ).fetchall()
        while chunk:
            for rowid, data in chunk:
                try:
                    stored = json.loads(data)
                    carried = isinstance(stored, dict) and facts_episode(stored)
                except ValueError as exc:
                    msg = f"an episode stored before ADR-0368 could not be upgraded: {exc}"
                    raise MemoryStoreError(msg) from exc
                if not carried:
                    continue
                episode = self._decode(json.dumps(stored))
                conn.execute(
                    "UPDATE records SET data = ? WHERE rowid = ?",
                    (episode.model_dump_json(exclude={"revision"}), int(rowid)),
                )
            chunk = conn.execute(
                "SELECT rowid, data FROM records WHERE kind = ? AND rowid > ? "
                "ORDER BY rowid LIMIT ?",
                (MemoryKind.EPISODIC.value, chunk[-1][0], _BACKFILL_CHUNK),
            ).fetchall()
        conn.execute("UPDATE episode_record_format SET version = ?", (FACTS_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_unread(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0374 §5:1's record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_facts` has carried a file to 24, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone moves.** Each stored sender gains ``links_unread``, which reads
        ``False`` where it is absent: a sender recorded before the field existed reads as
        one whose links were read, since nothing read a sender then and the log is the
        only record of a fault from that time (ADR-0374 §7). So every record a file at 24
        holds validates unchanged, and none is rewritten (§4:4).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= UNREAD_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (UNREAD_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_checked(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0379 §3:2's record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_unread` has carried a file to 25, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone moves.** Each stored call's entry gains ``check``, which reads
        ``None`` where it is absent: an entry recorded before the check was built reads
        as one the check never reached, which it was. So every record a file at 25 holds
        validates unchanged, and none is rewritten (§4:4).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= CHECKED_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (CHECKED_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_came_through(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0378 §7:1's record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_checked` has carried a file to 26, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone moves.** Each recorded message gains ``device_id`` and
        ``came_through``, and each trigger ``message_devices``, which read as absent and
        empty: a message recorded before them records neither of its devices, which
        reads as its having come through the device it is written from (ADR-0378 §8:2).
        So every record a file at 26 holds validates unchanged, and none is rewritten
        (§4:4).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= CAME_THROUGH_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (CAME_THROUGH_RECORD_FORMAT,))

    @staticmethod
    def _write_homes(conn: sqlite3.Connection, found: int | None) -> None:
        """Write the owner's domain into every stored record: ADR-0383 §5:1's upgrade.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE`` for a file at a label before
        :data:`HOME_RECORD_FORMAT`, and completes or rolls back with the transaction
        (ADR-0326 §4:3). **Every stored record takes the owner's domain**, an episode and
        a memory alike, open or frozen, whatever an episode's facts say of whom its work
        was for (ADR-0383 §5:1): nothing asks the owner anything. The home is set inside
        the record's stored JSON, as ``home.kind`` and ``home.id`` (§2:2), and nothing
        else in the row moves: not a byte of the rest of the record, its ``revision``,
        its columns or its vector, since the upgrade is no caller's write and a vector
        embeds ``content``, which does not move. Nothing is dropped (§4:4). A record of
        a kind ADR-0328 §16 upgrades is left as it is here: that upgrade makes it a memory
        in the owner's domain (:func:`~ai_assistant.memory._legacy.memory_from_legacy`),
        and its legacy support carries the record exactly as it was stored.

        **It runs first, ahead of every earlier upgrade in the chain**, and
        :meth:`_upgrade_to_home` moves the label last (ADR-0326 §4:5). This build's
        episode and memory each require a home (ADR-0383 §5:4), so an earlier upgrade
        that decodes a stored record, or rewrites one whole, reads it with the home it
        will hold once the chain has run, and carries it.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= HOME_RECORD_FORMAT:
            return
        conn.execute(
            "UPDATE records SET data = json_set(data, '$.home', json(?)) WHERE kind IN (?, ?)",
            (_OWNERS_HOME, MemoryKind.EPISODIC.value, MemoryKind.MEMORY.value),
        )

    @staticmethod
    def _upgrade_to_home(conn: sqlite3.Connection, found: int | None) -> None:
        """Move a file's label to ADR-0383 §5:1's record, once the chain has run.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_came_through` has carried a file to 27, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).
        :meth:`_write_homes` wrote every record's home at the head of the chain, so
        **the label alone moves** here, to :data:`HOME_RECORD_FORMAT`, from which
        :meth:`_upgrade_to_home_columns` carries it on.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= HOME_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (HOME_RECORD_FORMAT,))

    @classmethod
    def _write_scores(cls, conn: sqlite3.Connection, found: int | None) -> None:
        """Write each stored record's score and inputs' labels: ADR-0393 §4:6's upgrade.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE`` for a file at a label before
        :data:`SCORED_RECORD_FORMAT`, after :meth:`_write_homes`, and completes or rolls
        back with the transaction (ADR-0326 §4:3). **Every episode and memory takes its
        home's people as its score**, with the setter and instant it had where its reach
        was ``owner`` and set by derivation with no instant otherwise, so none is
        anyone's; every episode's inputs take the home's people as their label and its
        processing record as its floor, and no mark is written (§4:6, §5, §8:1;
        :func:`~ai_assistant.memory._scores_upgrade.scored_record`). Nothing else in the
        row moves: its ``revision``, its columns and its vector stay, since the upgrade
        is no caller's write and a vector embeds ``content``. Nothing is dropped (§4:4).
        A row whose bytes are not UTF-8 or not a JSON object, or whose home cannot be
        read, is left as it is: the decoder refuses it as before, and no sight sees it
        (ADR-0383 §5:3). A record of a kind ADR-0328 §16 upgrades is scored by that
        upgrade (:func:`~ai_assistant.memory._legacy.memory_from_legacy`).

        **It runs ahead of every earlier upgrade in the chain**, as :meth:`_write_homes`
        does, and :meth:`_upgrade_to_scored` moves the label last (ADR-0326 §4:5): this
        build's records require a score that is a people set, so an earlier upgrade
        that decodes a stored record reads it with the score it will hold.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= SCORED_RECORD_FORMAT:
            return
        factory = conn.text_factory
        conn.text_factory = bytes
        try:
            query = (
                "SELECT rowid, data FROM records WHERE kind IN (?, ?) {after}ORDER BY rowid LIMIT ?"
            )
            kinds = (MemoryKind.EPISODIC.value, MemoryKind.MEMORY.value)
            rows = conn.execute(query.format(after=""), (*kinds, _BACKFILL_CHUNK)).fetchall()
            while rows:
                written = [
                    (scored, rowid)
                    for rowid, data in rows
                    if (scored := cls._scored_payload(data)) is not None
                ]
                conn.executemany("UPDATE records SET data = ? WHERE rowid = ?", written)
                rows = conn.execute(
                    query.format(after="AND rowid > ? "),
                    (*kinds, int(rows[-1][0]), _BACKFILL_CHUNK),
                ).fetchall()
        finally:
            conn.text_factory = factory

    @staticmethod
    def _scored_payload(data: object) -> str | None:
        """One stored payload with ADR-0393 §4:6's score written, or ``None`` to leave it."""
        try:
            text = data.decode("utf-8") if isinstance(data, bytes) else str(data)
            record = json.loads(text)
        except UnicodeDecodeError, ValueError:
            return None
        if not isinstance(record, dict) or not scored_record(record):
            return None
        written = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        try:
            written.encode("utf-8")
        except UnicodeEncodeError:
            # A lone surrogate its JSON escaped: kept escaped, so the value is carried
            # whole and the decoder refuses it as before, rather than the open failing.
            return json.dumps(record, separators=(",", ":"))
        return written

    @staticmethod
    def _upgrade_to_scored(conn: sqlite3.Connection, found: int | None) -> None:
        """Move a file's label to ADR-0393 §8:1's record, once the chain has run.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_home_columns` has carried a file to 29, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).
        :meth:`_write_scores` wrote every record's score at the head of the chain, so
        **the label alone moves** here.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= SCORED_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (SCORED_RECORD_FORMAT,))

    @staticmethod
    def _upgrade_to_shown(conn: sqlite3.Connection, found: int | None) -> None:
        """Upgrade a file at an earlier label to ADR-0394 §3:2's and §4:6's record, in place.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, after
        :meth:`_upgrade_to_scored` has carried a file to 30, so the upgrades chain
        (ADR-0326 §4:5), and it completes or rolls back with the transaction (§4:3).

        **The label alone moves.** Each understanding version, planning round and digest
        gains ``shown``, and the processing record ``rerun``, which read as unset: a run
        recorded before them records no shown, and a work recorded before them did not
        re-run, which is what each holds until a build writes it (ADR-0394 §3:3, §4:6).
        So every record a file at 30 holds validates unchanged, and none is rewritten
        (§4:4).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= SHOWN_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (SHOWN_RECORD_FORMAT,))

    @classmethod
    def _write_says(cls, conn: sqlite3.Connection, found: int | None) -> None:
        """Write the first step of ADR-0395 §4:5's upgrade into every stored record.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE`` for a file at a label before
        :data:`SAID_RECORD_FORMAT`, after :meth:`_write_scores` and ahead of every
        earlier upgrade in the chain, so one that decodes a stored record reads it with
        the say and level this build requires: every episode and memory, and every input
        and message an episode holds, takes its home's people's say and lowers nothing
        (:func:`~ai_assistant.memory._says_upgrade.provisional_said`).
        :meth:`_upgrade_to_said` then gives weak where §3's last row does, in the same
        transaction. Nothing else in the row moves, and a row this cannot read is left
        as it is for the decoder to refuse.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= SAID_RECORD_FORMAT:
            return
        cls._rewrite_rows(conn, provisional_said)

    @classmethod
    def _rewrite_rows(
        cls, conn: sqlite3.Connection, rewrite: Callable[[dict[str, Any]], bool]
    ) -> None:
        """Rewrite each stored episode and memory ``rewrite`` changes, a page at a time."""
        factory = conn.text_factory
        conn.text_factory = bytes
        try:
            query = (
                "SELECT rowid, data FROM records WHERE kind IN (?, ?) {after}ORDER BY rowid LIMIT ?"
            )
            kinds = (MemoryKind.EPISODIC.value, MemoryKind.MEMORY.value)
            rows = conn.execute(query.format(after=""), (*kinds, _BACKFILL_CHUNK)).fetchall()
            while rows:
                written = [
                    (payload, rowid)
                    for rowid, data in rows
                    if (payload := cls._rewritten_payload(data, rewrite)) is not None
                ]
                conn.executemany("UPDATE records SET data = ? WHERE rowid = ?", written)
                rows = conn.execute(
                    query.format(after="AND rowid > ? "),
                    (*kinds, int(rows[-1][0]), _BACKFILL_CHUNK),
                ).fetchall()
        finally:
            conn.text_factory = factory

    @staticmethod
    def _rewritten_payload(data: object, rewrite: Callable[[dict[str, Any]], bool]) -> str | None:
        """One stored payload as ``rewrite`` leaves it, or ``None`` to leave it as stored."""
        try:
            text = data.decode("utf-8") if isinstance(data, bytes) else str(data)
            record = json.loads(text)
        except UnicodeDecodeError, ValueError:
            return None
        if not isinstance(record, dict) or not rewrite(record):
            return None
        written = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        try:
            written.encode("utf-8")
        except UnicodeEncodeError:
            # A lone surrogate its JSON escaped: kept escaped, as the score's upgrade does.
            return json.dumps(record, separators=(",", ":"))
        return written

    def _upgrade_to_said(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Give weak where §3's last row does, and move the label to ADR-0395 §4's record.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, last in the chain, so every row
        it reads is one the chain has carried to this build's record (ADR-0326 §4:5),
        :meth:`_write_says` having written its say and lowers nothing; it completes or
        rolls back with the transaction (§4:3). Each episode and memory is decoded and
        its level, and each of its inputs' and messages', becomes weak where it is
        marked as resting on outside content, is an outside episode, or, for an input,
        is outside by its parties (:func:`~ai_assistant.memory._says_upgrade.said_levels`);
        only those fields move. A row the decoder refuses is left as it is, for every
        later read to refuse as before. One log event gives the counts (§6:3).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= SAID_RECORD_FORMAT:
            return
        counts = SaidCounts()

        def leveled(stored: dict[str, Any]) -> bool:
            try:
                record = self._decode(json.dumps(stored))
            except MemoryStoreError:
                return False
            levels = said_levels(record)
            counts.counted(levels, episode=isinstance(record, EpisodicMemory))
            with_levels(stored, levels)
            return True

        self._rewrite_rows(conn, leveled)
        conn.execute("UPDATE episode_record_format SET version = ?", (SAID_RECORD_FORMAT,))
        log_said(counts)

    def _upgrade_to_voices(self, conn: sqlite3.Connection, found: int | None) -> None:
        """Give every record the voices ADR-0409 §5 names, and move the label to 33.

        ADR-0401 §3:1's one step for this store, under ADR-0407 §11's rule as ADR-0409 §5
        replaces its §11:2 and §11:3, in place at the same label (ADR-0409 §6:1). Runs
        inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, last in the chain, after
        :meth:`_upgrade_to_said` has carried a file to 32, so every row it reads is one the
        chain has carried to this build's record (ADR-0326 §4:5), and it completes or rolls
        back with the transaction (§4:3). For each episode and memory, on the row as stored
        (:mod:`~ai_assistant.memory._voices_upgrade`):

        - **each message and each input are given their voices first**, on the stored JSON
          and before the record is decoded (ADR-0409 §5:2, §5:3,
          :func:`~ai_assistant.memory._voices_upgrade.refold_inputs`): a message naming a
          person is that person at normal, and one whose words no person was established
          for anyone's at none (:func:`~ai_assistant.memory._voices_upgrade.message_voices`);
          an input that records messages is folded again from them, and one that records
          none names its people at normal, a source's report anyone's. A build before this
          one stored a person's message beside a forward at ``none``, which the input's
          validator now refuses, so decoding first would leave the row unreadable;
        - the record is then decoded, and its own say and level become its home's people's
          at normal (ADR-0407 §11:1), an episode's taken together with its trigger's and
          each joined input's, and with anyone's voice where it marks an input relayed
          (ADR-0409 §5:4, :func:`~ai_assistant.memory._voices_upgrade.record_voices`).

        So no row leaves it naming a person below normal or at strong (ADR-0409 §5:1).
        **Only those fields move**, and only on a row whose say or level they change: no
        other member of a message, no mark, revision or other column. A row whose inputs or
        messages do not read, and one the decoder refuses once they are given theirs, are
        left exactly as they are, for every later read to refuse as before; a record whose
        home gives no say a write may carry, which no build writes, keeps its own say and
        level, its inputs given theirs. One log event gives the counts (ADR-0407 §11:4), by
        kind: ``episode``, ``statement``, ``input`` and ``input_part``, a message.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= VOICES_RECORD_FORMAT:
            return
        counts = VoicesCounts()

        def voiced(stored: dict[str, Any]) -> bool:
            folded = refold_inputs(stored)
            if folded is None:
                return False
            try:
                record = self._decode(json.dumps(stored))
            except MemoryStoreError:
                return False
            refolded = False
            for one_before, one_after in folded.inputs:
                refolded |= counts.count("input", before=one_before, after=one_after)
            for one_before, one_after in folded.messages:
                refolded |= counts.count("input_part", before=one_before, after=one_after)
            home = homes_said(record.home)
            before = (record.say, record.level)
            after = before if home is None else record_voices(record, home)
            kind = "episode" if isinstance(record, EpisodicMemory) else "statement"
            changed = counts.count(kind, before=before, after=after)
            if changed:
                stored["say"], stored["level"] = said_json(after)
            return changed or refolded

        self._rewrite_rows(conn, voiced)
        conn.execute("UPDATE episode_record_format SET version = ?", (VOICES_RECORD_FORMAT,))
        log_voices(counts, store="memory")

    @staticmethod
    def _upgrade_to_bar(conn: sqlite3.Connection, found: int | None) -> None:
        """Move the label to :data:`MEMORY_RECORD_FORMAT`, for ADR-0418 §10:2's bar.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE`` for a file at a label before
        :data:`MEMORY_RECORD_FORMAT`, after :meth:`_upgrade_to_voices` has carried a file
        to 33, so the upgrades chain (ADR-0326 §4:5), and it completes or rolls back with
        the transaction (§4:3).

        **The label alone moves.** ``CheckOutcome.bar`` admits ``confirmed`` from here, and
        every outcome a file at 33 holds carries a bar it already held, so every record
        validates unchanged, and none is rewritten (§4:4, ADR-0418 §10's note).

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= MEMORY_RECORD_FORMAT:
            return
        conn.execute("UPDATE episode_record_format SET version = ?", (MEMORY_RECORD_FORMAT,))

    @classmethod
    def _upgrade_to_home_columns(cls, conn: sqlite3.Connection, found: int | None) -> None:
        """Add and fill each row's home columns: the upgrade to :data:`HOME_COLUMNS_RECORD_FORMAT`.

        Runs inside :meth:`_setup`'s ``BEGIN IMMEDIATE``, last in the chain, so every
        row it reads is one the chain has carried to this build's record (ADR-0326
        §4:5), and it completes or rolls back with the transaction (§4:3). It adds
        ``home_kind`` and ``home_id`` and fills them from each row by
        :meth:`_fill_home_columns`; **nothing else in any row moves**, not a byte of
        its record, its ``revision``, its other columns or its vector, and no row is
        dropped (§4:4). A row whose home cannot be read is kept, with no home in its
        columns, which withholds it from every sight (ADR-0383 §5:3); the upgrade does
        not fail on it. Then the label moves.

        Args:
            conn: The connection, inside :meth:`_setup`'s transaction.
            found: The label the file held when it was opened; ``None`` for a fresh
                store, which is already written at the new label.
        """
        if found is None or found >= HOME_COLUMNS_RECORD_FORMAT:
            return
        columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(records)")}
        for column in ("home_kind", "home_id"):
            if column not in columns:
                conn.execute(f"ALTER TABLE records ADD COLUMN {column} TEXT")
        cls._fill_home_columns(conn)
        conn.execute("UPDATE episode_record_format SET version = ?", (HOME_COLUMNS_RECORD_FORMAT,))

    @classmethod
    def _fill_home_columns(cls, conn: sqlite3.Connection) -> None:
        """Set every row's home columns from its record, as :meth:`_decode` reads it.

        The upgrade's one body, inside the caller's transaction. Each row is read as
        bytes, so a payload that is not text the driver reads, the database's own text
        encoding whatever it is (SQLite hands the bytes over as UTF-8), is a row read
        here and not an error raised out of the open. A row whose bytes are not UTF-8,
        or that :meth:`_decode` refuses, is the home of no one (ADR-0383 §5:3): its
        columns are set to ``NULL``. Every other row's columns name the home its
        decoded record carries. Read a page of rows at a time in ``rowid`` order, so a
        large store is never held in memory whole; the first page has no lower bound,
        as :meth:`_backfill_valid_from`'s has not, so a row at a ``rowid`` of zero or
        below is filled too.
        """
        factory = conn.text_factory
        conn.text_factory = bytes
        try:
            rows = conn.execute(
                "SELECT rowid, data FROM records ORDER BY rowid LIMIT ?", (_BACKFILL_CHUNK,)
            ).fetchall()
            while rows:
                conn.executemany(
                    "UPDATE records SET home_kind = ?, home_id = ? WHERE rowid = ?",
                    [(*cls._stored_home_columns(data), rowid) for rowid, data in rows],
                )
                rows = conn.execute(
                    "SELECT rowid, data FROM records WHERE rowid > ? ORDER BY rowid LIMIT ?",
                    (int(rows[-1][0]), _BACKFILL_CHUNK),
                ).fetchall()
        finally:
            conn.text_factory = factory

    @classmethod
    def _stored_home_columns(cls, data: object) -> tuple[str | None, str | None]:
        """The home columns of one stored payload, read as bytes; both ``NULL`` for none."""
        try:
            text = data.decode("utf-8") if isinstance(data, bytes) else str(data)
            return home_columns(cls._decode(text).home)
        except UnicodeDecodeError, MemoryStoreError:
            return None, None

    @staticmethod
    def _carry_parties(stored: dict[str, Any]) -> bool:
        """ADR-0351 §9's carry of one stored record, its failure the store's own error.

        Every upgrade in the chain that carries a record's parties carries it through
        here, so a record the carry cannot read is refused as a ``MemoryStoreError``,
        which :meth:`_setup` closes and rolls back on (ADR-0326 §4:3), never as a raw
        exception that would leave its transaction open.

        Raises:
            MemoryStoreError: If the carry fails on the record.
        """
        try:
            return parties_episode(stored)
        except (ValueError, TypeError, KeyError) as exc:
            msg = f"an episode stored before ADR-0351 could not be upgraded: {exc}"
            raise MemoryStoreError(msg) from exc

    def _upgrade_row(
        self, conn: sqlite3.Connection, rowid: int, kind: str, data: str, now: datetime
    ) -> None:
        """Upgrade one stored row in place (ADR-0328 §16), inside the caller's transaction.

        Raises:
            MemoryStoreError: If the row cannot be read or upgraded.
        """
        if kind not in LEGACY_KINDS:
            conn.execute(
                "UPDATE records SET band = ? WHERE rowid = ?",
                (str(record_band(self._decode_carried(data))), rowid),
            )
            return

        def occurred_at(episode_id: str) -> datetime | None:
            found = conn.execute(
                "SELECT occurred_at FROM records WHERE id = ? AND kind = ?",
                (episode_id, MemoryKind.EPISODIC.value),
            ).fetchone()
            if found is None or found[0] is None:
                return None
            return _EPOCH + timedelta(microseconds=int(found[0]))

        try:
            memory = memory_from_legacy(json.loads(data), occurred_at=occurred_at, now=now)
        except (ValueError, TypeError, KeyError) as exc:
            msg = f"a record stored before ADR-0328 could not be upgraded: {exc}"
            raise MemoryStoreError(msg) from exc
        conn.execute(
            "UPDATE records SET kind = ?, data = ?, band = ? WHERE rowid = ?",
            (
                memory.kind,
                memory.model_dump_json(exclude={"revision"}),
                str(record_band(memory)),
                rowid,
            ),
        )

    @staticmethod
    def _index_channels(conn: sqlite3.Connection) -> None:
        """Create the indexes ADR-0283's and ADR-0286's reads are served from, in ``_setup``.

        ``records_by_channel`` orders a channel's rows by number, so
        :meth:`channel_episodes` and :meth:`channel_episode_ids` read one index range
        in number order rather than scanning the table (§1). The parks index ADR-0283
        §3:3 added left with ``links.parks`` (ADR-0318 §4:2, §8).
        """
        conn.execute(
            "CREATE INDEX IF NOT EXISTS records_by_channel "
            "ON records(channel_type, channel_instance, rowid)"
        )
        # ADR-0286 §12:4: whether an episode is open is an indexed column. Keyed with
        # the number, so the walk's lowest open episode and ``open_episodes``' page
        # are one index range in number order.
        conn.execute("CREATE INDEX IF NOT EXISTS records_by_open ON records(is_open, rowid)")

    def _micros_from_json(self, data: str, key: str, *, nested: str | None = None) -> int | None:
        """Read a stored ISO instant from a record's JSON, as a µs epoch or None.

        Reads ``data[key]`` at the top level, or ``data[nested][key]`` when
        ``nested`` is given (the validity window lives under ``"validity"``). A
        missing container, a missing key, or a ``null`` value all read as
        ``None`` — an absent window end is *open*, exactly as an absent
        ``expires_at`` is *no deadline*. The instant is converted with
        :func:`_to_micros`, so the read-back is exact even at the range extremes
        (issue #289).
        """
        try:
            payload = json.loads(data)
            if nested is not None:
                payload = payload.get(nested) or {}
            raw = payload.get(key)
            if raw is None:
                return None
            instant = datetime.fromisoformat(raw)
        except (ValueError, TypeError, AttributeError) as exc:
            msg = f"failed to read {key!r} from a stored record: {exc}"
            raise MemoryStoreError(msg) from exc
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=UTC)
        return _to_micros(instant)

    def _verify_or_init_meta(self, conn: sqlite3.Connection) -> None:
        want = {
            "embedding_model": self._embedder.model_id,
            "dimensions": str(self._embedder.dimensions),
        }
        existing = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        if not existing:
            conn.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", list(want.items()))
            return
        for key, value in want.items():
            if existing.get(key) != value:
                # ADR-0083 §6. The refusal is right and is kept exactly as it was —
                # every stored vector is in a different space, so `search` would rank
                # on nonsense and report nothing wrong. Only its **class** changes,
                # and only because a resident process has to tell "this deployment
                # cannot serve this store" from "this disk is broken" without
                # matching on this message string. What is detected, and when, is
                # unchanged, so ADR-0024 §2 stays true and no migration contract is
                # created here.
                msg = (
                    f"store was built with {key}={existing.get(key)!r}, "
                    f"but this embedder has {value!r}; re-embedding is required"
                )
                raise IncompatibleStateError(
                    msg,
                    expected=f"{key}={value!r}",
                    found=f"{key}={existing.get(key)!r}",
                    operator_action=(
                        f"re-embed the store at {self._path} against this embedder, or "
                        f"configure the embedder it was built with"
                    ),
                )

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case rather than a fault — :data:`_SIDECARS`
        names every file SQLite *may* keep, and a cleanly closed database has none of
        them — so absence is tolerated one name at a time. Nothing else is: a sidecar
        this process cannot restrict is a Tier 1 file it is about to write through, so
        that failure propagates and the open fails.

        A *symlink* under a sidecar's name is skipped rather than followed. ``chmod``
        follows links, and ``os.chmod(follow_symlinks=False)`` is unsupported on
        Linux, so restricting one would silently narrow a file that holds none of
        this store's data and that this store has no business modifying.

        Skipping it strands no page anywhere this method could not reach, because
        SQLite does not follow such a link either (verified against 3.53.1, and
        asserted in the conversation store's tests): a symlinked ``-journal`` is not
        a hot journal, so SQLite unlinks *the link* at the first statement and writes
        a real file in its place — which inherits the ``0600`` set just above — and a
        symlinked ``-wal`` on a WAL-mode database is refused outright rather than
        written through. What is left is a check-then-chmod race, and winning it
        needs write access to the database's own directory, which is already past
        ADR-0004 §4 by routes this method could never close.

        A no-op in memory, where there is no file to restrict.
        """
        if self._path == ":memory:":
            return
        database = Path(self._path)
        database.chmod(_OWNER_ONLY)
        for suffix in _SIDECARS:
            sidecar = database.with_name(database.name + suffix)
            if sidecar.is_symlink():
                continue
            with contextlib.suppress(FileNotFoundError):
                sidecar.chmod(_OWNER_ONLY)

    def _transaction(
        self, what: str, *, immediate: bool = True
    ) -> AbstractContextManager[sqlite3.Connection]:
        """Run the block inside one transaction, translating backend failures.

        ``IMMEDIATE`` takes the write lock up front, so a read-then-write mutation
        cannot interleave with another writer's — which is how this store's rowid
        lookups hold **across processes** and not merely across coroutines on one
        loop. That matters more here than the wrong return value it also prevents:
        ``records`` and ``vec_records`` are joined by ``rowid`` with no foreign key
        (``vec_records`` is a ``vec0`` virtual table, so SQLite cannot enforce
        one), and a deletion landing between :meth:`_persist_record`'s ``SELECT``
        and its vector write leaves an **orphan vector row** that ``search``'s KNN
        matches and then fails to join (#526). ``immediate=False`` is the read
        form: a deferred transaction, so several ``SELECT``s in one block see one
        consistent snapshot rather than two states either side of a racing write.

        Anything other than a backend failure propagates unchanged, after the
        transaction is rolled back — which is how :meth:`write_atomic` refuses an
        ``INSERT_IF_ABSENT`` collision as ``MemoryStoreConflictError`` without
        leaving any element of the batch behind.

        Raises:
            MemoryStoreError: If the backend fails at any point.
        """
        return transaction(self._conn, what, error=MemoryStoreError, immediate=immediate)

    async def _embed_one(self, text: str) -> Embedding:
        """Embed a single text, mapping any embedder misbehaviour to our error.

        The embedder is an injected contract, so a provider fault, a wrong batch
        cardinality, or a wrong-sized vector must surface as ``MemoryStoreError``
        rather than an arbitrary exception leaking through the store's boundary.

        **An expiry is translated distinguishably** (ADR-0118 §5's second clause):
        the bounded embedder's ``EmbeddingDeadlineExpiredError`` becomes
        ``MemoryStoreEmbeddingExpiredError`` — still a ``MemoryStoreError``, so
        every caller that catches the family is unaffected — with the original kept
        as the cause. Flattening it into the class a broken disk raises would kill
        the discriminator one frame above where it was raised, and leave a caller
        matching on message text to tell "the embedding backend has stopped
        returning" from "this disk is broken".
        """
        try:
            vectors = await self._embedder.embed([text])
            if len(vectors) != 1:
                msg = f"embedder returned {len(vectors)} vectors for a single text"
                raise MemoryStoreError(msg)
            vector = vectors[0]
            if len(vector) != self._embedder.dimensions:
                msg = (
                    f"embedder returned a {len(vector)}-dim vector, "
                    f"expected {self._embedder.dimensions}"
                )
                raise MemoryStoreError(msg)
        except MemoryStoreError:
            raise
        except EmbeddingDeadlineExpiredError as exc:
            # Ahead of the general arm below, which would otherwise absorb it.
            msg = f"embedding outlived its deadline: {exc}"
            raise MemoryStoreEmbeddingExpiredError(msg) from exc
        except Exception as exc:  # any fault or malformed result from the embedder
            # Also catches a malformed result container/element (e.g. ``None`` or
            # a non-sized vector), whose ``len()`` raises ``TypeError`` here.
            msg = f"embedder failed: {exc}"
            raise MemoryStoreError(msg) from exc
        return vector

    async def _embed_labels(self, record: MemoryRecord) -> tuple[Embedding, ...]:
        """Embed a memory's labels, each as its wording is embedded (ADR-0345 §7:4).

        One vector per label, in the label's order; none for a record carrying none.

        Raises:
            MemoryStoreError: As :meth:`_embed_one` does, for any label.
        """
        if not isinstance(record, Memory):
            return ()
        return tuple([await self._embed_one(label.text) for label in record.labels])

    def bound(self, sight: Sight) -> SqliteMemoryStore:
        """This store, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing this store's connection, lock, embedder and trace
        emitter by reference, with the sight set: the meet of the one it was already
        bound to, where it was (§6:6). It opens nothing, and closing either closes both.

        The mode it answers in is :meth:`~ai_assistant.core.types.Sight.answered_in`'s:
        withholding for the owner's sight whatever mode this store was built in, with no
        count event (ADR-0385 §3:5), and the mode it was built in for every other.

        Raises:
            ValueError: If this store is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        view._sight_mode = view._sight.answered_in(self._sight_mode)
        return view

    def _seen(self) -> tuple[str, list[object]] | None:
        """The sight's SQL condition where this store withholds by one; else ``None``.

        Unbound, and bound in the counting mode, no row is held back, so no statement
        gains a condition (ADR-0383 §7:10, §11:1).
        """
        if self._sight is None or self._sight_mode is SightMode.COUNT:
            return None
        return seen_sql(self._sight)

    def _counting(self) -> Sight | None:
        """The sight to count a read by, where this store is bound and only counts."""
        return self._sight if self._sight_mode is SightMode.COUNT else None

    def _counted(self, member: str, records: Iterable[MemoryRecord]) -> None:
        """Write §11:1's count of one read, where this store is bound and only counts."""
        sight = self._counting()
        if sight is not None:
            count_records(sight, member, records)

    def _refuse_unheld(
        self,
        conn: sqlite3.Connection,
        record_id: str,
        mode: MemoryWriteMode,
        expected: int | None = None,
    ) -> None:
        """Refuse a write that would change a stored row this store does not hold.

        ADR-0383 §7:5, as a write to one the store does not hold, read inside the
        write's transaction: an ``IF_UNCHANGED`` with the refusal a row never written
        gets, and an upsert as an id already taken. An ``INSERT_IF_ABSENT``'s collision
        is a write's own check, decided over every row (§7:11).

        Raises:
            MemoryStoreStaleError: An ``IF_UNCHANGED`` names a row not held.
            MemoryStoreConflictError: An upsert names a row not held.
        """
        seen = self._seen()
        if seen is None or mode is MemoryWriteMode.INSERT_IF_ABSENT:
            return
        where, params = seen
        unheld = conn.execute(
            f"SELECT 1 FROM records WHERE id = ? AND NOT {where}",  # noqa: S608 — module text; values bound
            [record_id, *params],
        ).fetchone()
        if unheld is None:
            return
        if mode is MemoryWriteMode.IF_UNCHANGED:
            raise MemoryStoreStaleError(_never_stored(record_id, expected))
        msg = f"cannot write {record_id!r}: the id names a record this store does not hold"
        raise MemoryStoreConflictError(msg)

    async def add(self, record: MemoryRecord) -> str:
        """Embed the record's content and persist it, returning its id.

        Snapshots the record *before the first await* (issue #286). ``add`` awaits
        the embedder between reading the record and serialising it, and
        ``MemoryBase`` models are mutable, so a caller aliasing the submitted
        record and mutating it across that await could otherwise persist JSON for
        the *new* state alongside a vector computed from the *old* one — a torn
        write a later search matches on an unrelated vector. The stored id, JSON,
        and vector are all derived from this one immutable snapshot, matching the
        shape :meth:`write_atomic` already uses for its batch (ADR-0056).

        Raises:
            MemoryStoreEmbeddingExpiredError: If the embedding outlived its
                deadline (ADR-0118 §5). Nothing is written — the embedding is
                awaited before the lock — but the work is not known to have
                stopped (§7).
            MemoryStoreError: If the embedder fails or returns a wrong-sized
                vector, if ``record.id`` names a stored record of a different
                ``kind`` (ADR-0108 §4, refused in :meth:`_persist_record`), if the
                record carries a home no write may carry (ADR-0383 §2:3, §4:7; refused
                before anything is embedded or written), or the write fails (the
                write is transactional — a failure leaves the store unchanged).
            CrossHomeWriteError: If ``record.id`` names a stored record of another home
                (ADR-0383 §4:6), or the record names a record of another home this store
                holds, as a lineage or an evidence pointer (§4:7). Refused in the write's
                transaction, so nothing is written.
            MemoryStoreConflictError: Bound and withholding, ``record.id`` names a
                stored record this store does not hold (ADR-0383 §7:5).
            UnresolvedEvidenceError: Bound and withholding, the record adds a name that
                resolves to no record this store holds (ADR-0388 §2:1). Nothing is written.
        """
        snapshot = record.model_copy(deep=True)
        _refuse_home(snapshot)
        _refuse_people(snapshot)
        # The store embeds no open episode (ADR-0286 §12:5); the write that freezes it
        # embeds its content.
        vector = None if is_open(snapshot) else await self._embed_one(snapshot.content)
        labels = await self._embed_labels(snapshot)
        async with self._lock:
            await _run_to_completion(self._add_sync, snapshot, vector, labels)
        return snapshot.id

    def _add_sync(
        self, record: MemoryRecord, vector: Embedding | None, labels: Sequence[Embedding]
    ) -> None:
        # The transaction rolls the partial multi-table write back on any failure,
        # so a later commit cannot persist an inconsistent record/vector pair.
        with self._transaction(f"store memory {record.id!r}") as conn:
            self._refuse_unheld(conn, record.id, MemoryWriteMode.UPSERT)
            unresolved = self._unresolved(conn, [record])
            self._persist_record(record, vector, labels)
            self._refuse_crossing_names(conn, [record])
            if unresolved is not None:
                raise unresolved

    def _persist_record(
        self, record: MemoryRecord, vector: Embedding | None, labels: Sequence[Embedding] = ()
    ) -> None:
        """Write one record and its vector into the *open* transaction, no commit.

        Shared by :meth:`add` and :meth:`write_atomic`: an overwrite rewrites every
        column and replaces the vector row; a new id inserts both. The caller owns
        the surrounding transaction — the commit and any rollback — so this is
        equally one standalone write or one element of an atomic batch (ADR-0046
        §4). Raises the underlying :class:`sqlite3.Error` unwrapped, for the caller
        to translate.

        Both callers open that transaction with :meth:`_transaction`, so the write
        lock is already held when the ``SELECT`` below runs and the rowid it reads
        cannot be deleted out from under the vector write that follows (#526).

        **The stamp is taken here** (ADR-0219 §1), for the same reason the
        cross-kind refusal is: this is the shared body of both upsert-capable doors,
        so one line covers ``add`` and every ``write_atomic`` mode rather than three
        implementers each remembering. It is taken from the persisted issuer inside
        the caller's transaction, so the row and the counter that stamped it commit
        together, and a submitted ``revision`` is discarded rather than persisted.

        **The cross-kind refusal lives here** (ADR-0108 §4), which is why it costs
        nothing and why it cannot be reached around. The ``SELECT`` this method
        already runs to choose insert-versus-update reads one more column, so no
        statement is added; and because this is the *shared* body of ``add`` and
        ``write_atomic``, one refusal covers both upsert-capable doors rather than
        two implementers each remembering. In ``INSERT_IF_ABSENT`` mode
        :meth:`_write_atomic_sync` has already refused any collision before this
        runs, so the two rules never interact. The caller's transaction rolls the
        refusal back, so nothing this method touched is committed.

        **An open episode is written with no vector** (ADR-0286 §12:5): ``vector`` is
        ``None`` exactly for one, any vector the row held is removed, and the write
        that freezes it embeds its content. ``search`` joins ``vec_records``, so an
        open episode is unreachable by the KNN as well as excluded by the
        ``is_open`` predicate the restriction carries.

        **The episode guard is judged here too** (ADR-0286 §12:2-§12:4), off the
        stored row this method already reads, through the helper the in-memory store
        shares, so the two cannot disagree about what extends an open episode.

        Raises:
            MemoryStoreError: ``record.id`` names a stored record of a different
                ``kind``. Deliberately *not* :class:`MemoryStoreConflictError`,
                whose remedy is "re-mint and retry": this is a producer fault a
                retry does not answer (ADR-0108 §4, on ADR-0081 §3's reasoning).
                Or the write changes a stored episode's processing record or
                response other than by extending an open one, or changes or drops
                its channel (ADR-0286 §12), or an open episode arrives with a
                vector or a frozen record without one.
        """
        conn = self._conn
        open_episode = is_open(record)
        if open_episode != (vector is None):
            msg = "an open episode is written with no vector, and every other record with one"
            raise MemoryStoreError(msg)
        # ``revision`` is excluded from the payload rather than written into it
        # (ADR-0219 §1): the stamp is a property of the row this store holds, not of
        # the bytes a producer wrote, so it lives in a column beside the blob. That
        # is what keeps an ``UPSERT`` — a full replacement of every column — from
        # carrying a *submitted* stamp in as part of the payload it replaces, and it
        # is what makes the migration mechanical, since no stored blob is rewritten.
        data = record.model_dump_json(exclude={"revision"})
        expires = _to_micros(record.expires_at) if record.expires_at is not None else None
        valid_until = (
            _to_micros(record.validity.valid_until)
            if record.validity.valid_until is not None
            else None
        )
        # Both window ends are columns now, not just the hot one: ``search`` binds
        # them before its ranking cut (ADR-0128 §1) and cannot reach into the blob
        # to do it. The blob is still the truth — every read decodes from ``data``
        # — and this is a derived index exactly as ``expires_at`` is.
        valid_from = (
            _to_micros(record.validity.valid_from)
            if record.validity.valid_from is not None
            else None
        )
        # Episode inspection orders and pages by the instant and cannot reach into
        # the blob to do it, so it is a column beside the three already there
        # (added for ADR-0237 §1's window axis, since retired). ``NULL`` on every
        # kind but the episodic one, which is the right value: only an episode
        # carries an ``occurred_at``.
        occurred_at = _to_micros(record.occurred_at) if isinstance(record, EpisodicMemory) else None
        # ADR-0283 §1's channel columns, from the same record the blob is. An upsert
        # rewrites them with every other column, and never to a different value once
        # written: the guard below refuses a write that would change or drop a stored
        # record's channel, and admits one that gives a channel to an episode stored
        # on none — the first write carrying it writes the columns (ADR-0286 §12:4).
        # The number is the ``rowid``, which the update branch keeps.
        channel = channel_of(record)
        channel_type = None if channel is None else channel.channel_type
        channel_instance = None if channel is None else channel.instance_id
        # ADR-0328 §7:11: a store may persist a value §7 computes, as a derivation it
        # rewrites on every write of the row and reads to compute nothing else.
        # ``search`` binds the band before its cut and cannot compute a memory's band
        # in SQL, so the band is that derivation.
        band = str(record_band(record))
        # ADR-0100 §8's subject column, an episode's alone: a memory carries no
        # ``about_person`` (ADR-0345 §9:1), and its people are read off the record.
        subject = record.about_person if isinstance(record, EpisodicMemory) else None
        # ADR-0383 §7:3: the record's home in two columns, from the record this
        # statement writes, so the sight's expression compares columns and decodes no
        # row. Written on both branches with every other column; an upsert never moves
        # them, since :func:`refuse_home_change` below refuses a write that would
        # change a stored record's home (§4:6).
        home_kind, home_id = home_columns(record.home)
        row = conn.execute(
            "SELECT rowid, kind, data FROM records WHERE id = ?", (record.id,)
        ).fetchone()
        if row is not None and row[1] != record.kind:
            msg = (
                f"cannot write {record.id!r} as a {record.kind} record: "
                f"a {row[1]} record is already stored under that id"
            )
            raise MemoryStoreError(msg)
        if row is not None:
            stored = self._decode(str(row[2]))
            refuse_episode_change(stored, record)
            refuse_said_change(stored, record)
            refuse_home_change(stored, record)
        # One stamp per write that stores a row, taken from the issuer inside the
        # caller's transaction (ADR-0219 §1). Taken on both branches and after the
        # cross-kind refusal, so a refused write burns nothing and an upsert takes a
        # value the store has never issued rather than resuming a per-id count.
        revision = self._issue_revision(conn)
        if row is None:
            cursor = conn.execute(
                "INSERT INTO records"
                "(id, kind, data, expires_at, valid_until, valid_from, about_person, revision, "
                "occurred_at, channel_type, channel_instance, is_open, band, home_kind, home_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    record.id,
                    record.kind,
                    data,
                    expires,
                    valid_until,
                    valid_from,
                    subject,
                    revision,
                    occurred_at,
                    channel_type,
                    channel_instance,
                    int(open_episode),
                    band,
                    home_kind,
                    home_id,
                ),
            )
            rowid = cursor.lastrowid
        else:
            rowid = row[0]
            conn.execute(
                "UPDATE records SET kind = ?, data = ?, expires_at = ?, valid_until = ?, "
                "valid_from = ?, about_person = ?, revision = ?, occurred_at = ?, "
                "channel_type = ?, channel_instance = ?, is_open = ?, band = ?, home_kind = ?, "
                "home_id = ? WHERE rowid = ?",
                (
                    record.kind,
                    data,
                    expires,
                    valid_until,
                    valid_from,
                    subject,
                    revision,
                    occurred_at,
                    channel_type,
                    channel_instance,
                    int(open_episode),
                    band,
                    home_kind,
                    home_id,
                    rowid,
                ),
            )
            conn.execute("DELETE FROM vec_records WHERE rowid = ?", (rowid,))
        if rowid is None:  # pragma: no cover — sqlite3 sets lastrowid on every INSERT
            # Narrowed rather than assumed: ``lastrowid`` is typed ``int | None``,
            # and the vector keyed on it would otherwise be written at ``NULL`` and
            # reachable by nothing.
            msg = f"sqlite reported no rowid for the write of {record.id!r}"
            raise MemoryStoreError(msg)
        if vector is not None:
            conn.execute(
                "INSERT INTO vec_records(rowid, embedding) VALUES (?, ?)",
                (rowid, sqlite_vec.serialize_float32(list(vector))),
            )
        self._persist_labels(conn, rowid, record, labels)

    @classmethod
    def _persist_labels(
        cls,
        conn: sqlite3.Connection,
        rowid: int,
        record: MemoryRecord,
        labels: Sequence[Embedding],
    ) -> None:
        """Replace a record's label rows with one per label it carries (ADR-0345 §7:4).

        Raises:
            MemoryStoreError: If the vectors handed in are not one per label.
        """
        carried = record.labels if isinstance(record, Memory) else ()
        if len(carried) != len(labels):
            msg = "a memory's labels are written with one vector each (ADR-0345 §7:4)"
            raise MemoryStoreError(msg)
        cls._drop_labels(conn, (rowid,))
        for label, embedding in zip(carried, labels, strict=True):
            cursor = conn.execute(
                "INSERT INTO situation_labels(record_rowid, text) VALUES (?, ?)",
                (rowid, label.text),
            )
            conn.execute(
                "INSERT INTO vec_situation_labels(rowid, embedding) VALUES (?, ?)",
                (cursor.lastrowid, sqlite_vec.serialize_float32(list(embedding))),
            )

    async def write_atomic(self, writes: Sequence[MemoryWrite]) -> Sequence[str]:
        """Apply every write in one SQLite transaction — all commit, or none do.

        The whole batch runs inside one transaction: a failure part-way (a
        conflict, or a backend error) rolls the transaction back, so nothing is
        committed — and a crash before ``COMMIT`` leaves nothing on disk, which is
        the durability guarantee (ADR-0046 §4) supersession needs so a window-close
        can never survive without its paired insert (ADR-0045 §8).

        Embedding happens before the lock (like :meth:`add`); the transaction is
        held only for the writes themselves.

        **An ``IF_UNCHANGED`` element's comparison and write are one indivisible
        step** (ADR-0219 §3). The stored revision is read and the row rewritten
        inside the same ``BEGIN IMMEDIATE`` the batch already takes, which holds the
        write lock against another *process* for the whole of it — so the window this
        mode closes is not reopened one layer down, and #248's cross-process residual
        closes rather than merely narrowing.

        Raises:
            MemoryStoreConflictError: an ``INSERT_IF_ABSENT`` element's id names a
                stored record — physical presence, so an expired or window-closed
                row still collides (ADR-0046 §3). Nothing is written.
            MemoryStoreStaleError: an ``IF_UNCHANGED`` element's id names a stored
                row at a different ``revision``, or names no stored row at all
                (ADR-0219 §3). Nothing is written.
            MemoryStoreEmbeddingExpiredError: an element's embedding outlived its
                deadline (ADR-0118 §5). Every embedding is awaited before the lock,
                so nothing is written and no later element is embedded.
            MemoryStoreError: an ``UPSERT`` or ``IF_UNCHANGED`` element's id names a
                stored record of a different ``kind`` (ADR-0108 §4 and ADR-0219 §4,
                refused in :meth:`_persist_record`), the batch names the same id
                twice (ADR-0046 §3), an element's record carries a home no write may
                carry (ADR-0383 §2:3, §4:7), or any backend failure (with the
                ``sqlite3`` cause retained). Nothing is written.
            CrossHomeWriteError: an ``UPSERT`` or ``IF_UNCHANGED`` element's id names a
                stored record of another home (ADR-0383 §4:6), or the records the batch
                would leave name a record of another home this store holds, as a lineage
                or an evidence pointer, the batch's own records included (§4:7). Nothing
                is written.

        Bound and withholding, an ``UPSERT`` or ``IF_UNCHANGED`` element naming a stored
        record this store does not hold is refused as a write to one it does not hold
        (ADR-0383 §7:5): ``MemoryStoreConflictError`` and ``MemoryStoreStaleError``.
        A record the batch would leave adding a name that resolves neither to a record of
        the batch nor to one this store holds is refused with ``UnresolvedEvidenceError``
        (ADR-0388 §2:1).
        """
        # Snapshot every record *before the first await*, so a caller aliasing a
        # submitted record and mutating it across the embedding awaits cannot
        # change the id the duplicate-id check validated, desync content from the
        # embedding computed for it, or otherwise alter the committed write-set
        # (ADR-0046 §3). Everything downstream reads only the immutable snapshot.
        # ``MemoryWrite`` is frozen, so the mode and the expectation are already
        # immutable and are carried across unchanged.
        snapshot = [
            (write.record.model_copy(deep=True), write.mode, write.expected_revision)
            for write in writes
        ]
        ids = [record.id for record, _, _ in snapshot]
        if len(set(ids)) != len(ids):
            msg = "an atomic batch may not write the same id twice"
            raise MemoryStoreError(msg)
        if not snapshot:
            return []
        for record, _, _ in snapshot:
            _refuse_home(record)
            _refuse_people(record)
        prepared: list[_PreparedWrite] = []
        for record, mode, expected in snapshot:
            # No embedding for an open episode (ADR-0286 §12:5).
            vector = None if is_open(record) else await self._embed_one(record.content)
            prepared.append((record, mode, expected, vector, await self._embed_labels(record)))
        async with self._lock:
            await _run_to_completion(self._write_atomic_sync, prepared)
        return ids

    def _write_atomic_sync(self, prepared: Sequence[_PreparedWrite]) -> None:
        try:
            with self._transaction("commit an atomic memory batch") as conn:
                # ADR-0388 §2, judged over the rows as they stand before the batch writes,
                # and raised after every other check, as the in-memory store raises it.
                unresolved = self._unresolved(conn, [record for record, *_ in prepared])
                for record, mode, expected, vector, labels in prepared:
                    if mode is MemoryWriteMode.INSERT_IF_ABSENT:
                        row = conn.execute(
                            "SELECT rowid FROM records WHERE id = ?", (record.id,)
                        ).fetchone()
                        if row is not None:
                            msg = (
                                f"cannot insert {record.id!r}: "
                                f"a record with that id is already stored"
                            )
                            raise MemoryStoreConflictError(msg)
                    self._refuse_unheld(conn, record.id, mode, expected)
                    if mode is MemoryWriteMode.IF_UNCHANGED:
                        self._refuse_stale(conn, record.id, expected)
                    self._persist_record(record, vector, labels)
                # ADR-0383 §4:7, judged once the whole batch is in place, so a name of a
                # record the batch itself writes is judged by the home it writes there.
                self._refuse_crossing_names(conn, [record for record, *_ in prepared])
                if unresolved is not None:
                    raise unresolved
        except MemoryStoreError:
            # `MemoryStoreStaleError` arrives through this arm too, as the
            # `MemoryStoreError` it is (ADR-0219 §3): the transaction has rolled
            # back, so one stale element committed nothing of the whole batch —
            # ADR-0046 §4's all-or-nothing kept whole rather than qualified.
            #
            # Already rolled back by the transaction, which propagates anything
            # that is not a backend failure unchanged. The in-scope collision is
            # *this*: the presence check above raises MemoryStoreConflictError
            # deterministically for a single writer (§4), and it is already the
            # seam's error (ADR-0028 §5). A raced cross-process INSERT that hit the
            # records.id UNIQUE constraint instead is §5's out-of-scope
            # concurrency, which ADR-0046 §4 does *not* require reclassifying as a
            # conflict; the transaction reports it as a plain MemoryStoreError, so
            # only a verified stored-id collision — never another integrity failure
            # (a NOT NULL or vec constraint) — is reported as recoverable. The
            # presence check now runs under the write lock, so that raced INSERT is
            # itself no longer reachable from a second process (#526).
            #
            # `_persist_record`'s cross-kind refusal (ADR-0108 §4) also arrives
            # here, as a plain MemoryStoreError and deliberately not as a conflict:
            # its remedy is not "re-mint and retry" but "the caller asked to
            # overwrite something that is not the kind of thing it thought". This
            # arm's job is unchanged either way — the transaction has rolled back,
            # so nothing in the batch was committed.
            raise
        except Exception as exc:
            # Any *other* mid-transaction failure — notably a malformed vector that
            # makes serialization raise after an earlier element was already
            # written — has been rolled back by the transaction but propagates
            # unchanged, and only MemoryStoreError may cross the seam (ADR-0028
            # §5). Without this arm a non-SQLite exception would escape the seam
            # raw.
            msg = f"failed to commit an atomic memory batch: {exc}"
            raise MemoryStoreError(msg) from exc

    def _refuse_crossing_names(
        self, conn: sqlite3.Connection, records: Sequence[MemoryRecord]
    ) -> None:
        """Refuse records that name a stored record of another home (ADR-0383 §4:7).

        Run inside the write's own transaction, after its records are written and before
        it commits, so the homes read are those the write would leave, the batch's own
        included, and a refusal rolls the whole write back. Each named record's home is
        read from its stored JSON, chunked to the connection's bound-parameter limit.
        Bound and withholding, only rows this store holds are read, and a record the
        write itself writes is judged by the home it writes (ADR-0388 §2:3).

        Raises:
            CrossHomeWriteError: A record names a record of another home.
            MemoryStoreError: A named record's stored home cannot be read: a corrupt
                row, as :meth:`_decode` reports one.
        """
        names = sorted(set().union(*(named_records(record) for record in records)))
        homes: dict[str, RecordHome] = {}
        for record_id, home in self._named_rows(conn, names, "json_extract(data, '$.home')"):
            try:
                homes[record_id] = RecordHome.model_validate_json(str(home))
            except ValidationError as exc:
                msg = f"the home stored for {record_id!r} could not be read: {exc}"
                raise MemoryStoreError(msg) from exc
        homes.update({record.id: record.home for record in records})
        refuse_crossing_names(records, homes.get)

    def _named_rows(
        self, conn: sqlite3.Connection, ids: Sequence[str], column: str
    ) -> Iterator[tuple[str, object]]:
        """Each row at one of ``ids`` this store holds, as its id and ``column``.

        Every row, unbound and bound in the counting mode; bound and withholding, the rows
        its sight sees (ADR-0383 §7:3). Chunked to the connection's bound-parameter limit,
        less the sight's own parameters. ``column`` is module text, never a value.
        """
        seen = self._seen()
        where, params = ("1", []) if seen is None else seen
        chunk = max(conn.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER) - len(params), 1)
        for start in range(0, len(ids), chunk):
            part = list(ids[start : start + chunk])
            sql = (
                f"SELECT id, {column} FROM records "  # noqa: S608 — module text; values bound
                f"WHERE id IN ({', '.join('?' * len(part))}) AND {where}"
            )
            for record_id, value in conn.execute(sql, [*part, *params]):
                yield str(record_id), value

    def _unresolved(
        self, conn: sqlite3.Connection, records: Sequence[MemoryRecord]
    ) -> UnresolvedEvidenceError | None:
        """ADR-0388 §2's refusal of a write, read before the write's rows are written.

        Judged only where this store is bound and withholds; unbound, or bound in the
        counting mode, ``None`` (§1:2). A name resolves to a record the write writes or a
        row this store holds; one that does not is refused unless a row this store holds
        already carries it, the row stored under a written id read first, and only then
        any other (§2:2). Every name either resolves or not alike before and after the
        write, since no write changes a record's home (ADR-0383 §4:6), so reading before
        it is reading the state it would leave; the caller raises the refusal after the
        write's other checks, in the order the in-memory store makes them.

        Returns:
            The refusal, or ``None`` where every added name resolves.

        Raises:
            MemoryStoreError: A row read for a name does not decode.
        """
        sight = self._sight
        if sight is None or self._seen() is None:
            return None
        written = {record.id for record in records}
        names = sorted(set().union(*(named_records(record) for record in records)) - written)
        held = {record_id for record_id, _ in self._named_rows(conn, names, "1")}
        try:
            refuse_unresolved_names(
                records,
                resolves=lambda name: name in written or name in held,
                carried=lambda unresolved: self._carried(conn, written, unresolved),
                own_episode=None if sight.activation is None else episode_address(sight.activation),
            )
        except UnresolvedEvidenceError as exc:
            return exc
        return None

    def _carried(
        self, conn: sqlite3.Connection, written: AbstractSet[str], names: frozenset[str]
    ) -> frozenset[str]:
        """Of ``names``, those a row this store holds already carries (ADR-0388 §2:2).

        Asked only of names that resolve to nothing (§9), so no index of names is kept.
        First the rows stored under the ids the write writes, as they stand before it;
        then, for each name still not found, any other row this store holds whose stored
        text holds it, each decoded and judged by what it names. A name of an
        activation's episode is looked for by the activation's id, which is what a
        record naming it stores. Text of characters no JSON encoder must escape is found
        in a row as written, unless the row holds an escape; such a row, and any row for
        other text, is looked through among the JSON's decoded strings.

        Raises:
            MemoryStoreError: A row read does not decode.
        """
        found: set[str] = set()
        for _, data in self._named_rows(conn, sorted(written), "data"):
            found |= named_records(self._decode(str(data))) & names
        seen = self._seen()
        where, params = ("1", []) if seen is None else seen
        for name in sorted(names - found):
            # A name by an activation is stored as the activation's id alone, so the text
            # looked for is what the record stores; the decoded record then decides. A row
            # holding no escape at all holds the text as written wherever it holds it; a
            # row holding one, and any row where the text has a character an encoder must
            # escape, is looked through among its decoded strings.
            stored = name.removeprefix(episode_address(""))
            decoded = (
                "EXISTS (SELECT 1 FROM json_tree(records.data) AS node "
                "WHERE node.type = 'text' AND instr(node.atom, ?) > 0)"
            )
            plain = all(" " <= char <= "~" and char not in '"\\' for char in stored)
            text = f"(instr(data, ?) > 0 OR (instr(data, char(92)) > 0 AND {decoded}))"
            text, values = (text, [stored, stored]) if plain else (decoded, [stored])
            rows = conn.execute(
                f"SELECT data FROM records WHERE {text} AND {where}",  # noqa: S608 — module text; values bound
                [*values, *params],
            )
            if any(name in named_records(self._decode(str(data))) for (data,) in rows):
                found.add(name)
        return frozenset(found)

    @staticmethod
    def _refuse_stale(conn: sqlite3.Connection, record_id: str, expected: int | None) -> None:
        """Refuse a conditional write whose expectation the store does not meet.

        ADR-0219 §3, read inside the caller's ``BEGIN IMMEDIATE`` — which is what
        makes the comparison and the write that follows it one indivisible step
        against another process's writer as well as another coroutine's.

        The ``SELECT`` reads the stored row's ``revision`` with **no** lifecycle
        predicate: presence is *physical*, in ``INSERT_IF_ABSENT``'s sense, so an
        expired or window-closed row is present and its revision is the one compared
        (§4). That is what lets a window-close be conditional, which is the write
        ADR-0045 §4's applier makes onto a target it read.

        An absent id takes the same refusal and not a different one: a row deleted
        between the caller's read and its write is a lost update of the starkest
        kind, and a silent no-op would hand the caller the healthy result the race
        used to hand both writers.

        Raises:
            MemoryStoreStaleError: The id names no stored row, or names one at a
                different ``revision``. The caller's transaction rolls the refusal
                back, so nothing this batch touched is committed.
        """
        row = conn.execute("SELECT revision FROM records WHERE id = ?", (record_id,)).fetchone()
        if row is None:
            raise MemoryStoreStaleError(_never_stored(record_id, expected))
        stored = _stored_revision(row[0])
        if stored != expected:
            msg = (
                f"cannot write {record_id!r} at revision {expected}: "
                f"the stored record is at revision {stored}"
            )
            raise MemoryStoreStaleError(msg)

    def _now(self) -> datetime:
        """The guarded clock's reading, as `memory`'s own error (ADR-0026 §4).

        Read once per operation and reused for every comparison in it, so the
        record-column pre-filter (epoch) and the ``valid_from`` post-filter
        (datetime) judge every record against one consistent instant.

        Raises:
            MemoryStoreError: If the injected clock's reading is not a conforming
                one — naive, indeterminate, or outside the localizable range
                (ADR-0026 §4).
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise MemoryStoreError(str(exc)) from exc

    def _now_micros(self) -> int:
        """The guarded clock's reading as an integer microsecond UTC epoch.

        The guard is what makes this comparable with the ``expires_at`` and
        ``valid_until`` microsecond epochs stored on each record: an
        indeterminate reading would otherwise be localized to the *host* offset
        and silently shift every lifecycle decision. Microseconds (not
        :meth:`datetime.timestamp` floats) so the comparison stays exact at the
        range extremes (issue #289).

        Raises:
            MemoryStoreError: If the injected clock's reading is not a conforming
                one — naive, indeterminate, or outside the localizable range
                (ADR-0026 §4).
        """
        return _to_micros(self._now())

    @classmethod
    def _decode_carried(cls, data: str) -> MemoryRecord:
        """Decode a row an upgrade reads, its episode carried by every later upgrade.

        An upgrade earlier in the chain than ADR-0349 §10:6's may read a row that a build
        before it wrote, whose understandings hold ``continues`` as one id or ``null``,
        which this build's record refuses; and one earlier than ADR-0351 §9's, a row whose
        trigger holds an origin in place of its parties; and one earlier than ADR-0353
        §9:6's, a row whose versions hold the retired fields; and one earlier than ADR-0356
        §13:5's, a row whose processing record is at version 11. Carried as those upgrades
        carry it, the row decodes as it will once they have run, and every earlier upgrade
        reads what the chain then holds (ADR-0326 §4:5). Nothing is written here.

        Raises:
            MemoryStoreError: If the row is not JSON, or does not decode once carried.
        """
        try:
            stored = json.loads(data)
        except ValueError as exc:
            msg = f"stored memory could not be decoded: {exc}"
            raise MemoryStoreError(msg) from exc
        if isinstance(stored, dict) and (
            continuing_episode(stored)
            | cls._carry_parties(stored)
            | understood_episode(stored)
            | called_episode(stored)
        ):
            data = json.dumps(stored)
        return cls._decode(data)

    @staticmethod
    def _decode(data: str) -> MemoryRecord:
        """Decode a stored JSON record, surfacing corruption as ``MemoryStoreError``."""
        try:
            return _ADAPTER.validate_json(data)
        except ValidationError as exc:
            msg = f"stored memory could not be decoded: {exc}"
            raise MemoryStoreError(msg) from exc

    def _decoded_at(self, data: str, revision: int) -> MemoryRecord:
        """Decode a stored row and put its stored ``revision`` back on the record.

        The stamp is held in a column beside the payload rather than inside it
        (ADR-0219 §1), so every read that returns a record has to overlay it — and
        §1 requires *every* one of them to: ``get``, ``get_many``, ``search``,
        ``list_beliefs``, ``export`` and ``walk_records``. A read that decoded the
        blob alone would hand back the model's default ``0``, and a caller that read
        through that path would then meet ``MemoryStoreStaleError`` on a write that
        is not stale — which is why the conformance arm is parameterised over all
        six rather than taken on one.

        **Withholding, the record is held to the predicate too** (ADR-0383 §7:3). The
        statement chose the row by its home columns, which on every row this store
        wrote name the home the record carries; a row altered outside the store may
        hold a record of another home. Such a record is refused as a row that does not
        decode is, never given back (§5:3).

        Raises:
            MemoryStoreError: If the row does not decode, or, withholding, holds a
                record the sight does not see.
        """
        record = self._decode(data).model_copy(update={"revision": revision})
        sight = self._sight
        if (
            sight is not None
            and self._sight_mode is SightMode.WITHHOLD
            and not sight.sees(record.home, made_by=made_by(record))
        ):
            msg = "a stored record's home is not the one its row's home columns name"
            raise MemoryStoreError(msg)
        return record

    async def get(self, record_id: str) -> MemoryRecord | None:
        """Return the record with ``record_id``, or ``None`` if not readable.

        ``None`` when the record is absent, expired, or not live at now. The hot
        ends — ``expires_at`` and the window's ``valid_until`` — are filtered in
        SQL; the rarer ``valid_from`` (which no in-scope writer sets to the
        future) is checked on the decoded record, so both ends of the window are
        enforced (ADR-0045 §6, §9).

        The clock is read **inside** the lock, and that one reading drives both
        the SQL filter and ``live_at``: a reading taken before acquiring the lock
        could go stale while this call waits behind another and then return a
        record whose retention or validity deadline passed while it blocked.
        """
        async with self._lock:
            now = self._now()
            row = await _run_to_completion(self._get_sync, record_id, _to_micros(now))
        found = None if row is None else self._decoded_at(*row)
        if found is not None and not found.validity.live_at(now):
            found = None
        self._counted("get", () if found is None else (found,))
        return found

    def _get_sync(self, record_id: str, now: int) -> tuple[str, int] | None:
        where, params = self._seen() or ("1", [])
        row = self._conn.execute(
            "SELECT data, revision FROM records WHERE id = ? "  # noqa: S608 — module text; values bound
            "AND (expires_at IS NULL OR expires_at > ?) "
            f"AND (valid_until IS NULL OR valid_until > ?) AND {where}",
            (record_id, now, now, *params),
        ).fetchone()
        return None if row is None else _stored_row(row)

    async def get_many(self, record_ids: Sequence[str]) -> Mapping[str, MemoryRecord]:
        """Return the readable records among ``record_ids``, keyed by id (ADR-0086 §6).

        **One lock acquisition, one clock reading and one read transaction**, never
        a loop over :meth:`_get_sync`. That is this store's way of meeting the
        Protocol's snapshot guarantee rather than the guarantee itself — a loop of
        singles would satisfy a clock-consistency test and buy none of the thing
        this method exists for, since it would take the lock and hop a worker
        thread once per id.

        ``record_ids`` is deduplicated on the first executed line, before the
        lock, so the observation is taken ahead of the first ``await``
        (ADR-0065) and a duplicate costs nothing downstream. An empty argument is
        answered without a round trip.
        """
        wanted = tuple(dict.fromkeys(record_ids))
        if not wanted:
            self._counted("get_many", ())  # a read that answered, counted (§11:1)
            return {}
        async with self._lock:
            now = self._now()
            rows = await _run_to_completion(self._get_many_sync, wanted, _to_micros(now))
        # The `valid_from` end is checked on the decoded record, exactly as `get`
        # checks it, against the same single reading — so no two entries in one
        # result can disagree about when "now" was (ADR-0045 §6, §9).
        found = {
            record.id: record
            for record in (self._decoded_at(data, revision) for data, revision in rows)
            if record.validity.live_at(now)
        }
        self._counted("get_many", found.values())
        return found

    def _get_many_sync(self, record_ids: Sequence[str], now: int) -> list[tuple[str, int]]:
        """Read every named row, chunked to fit one statement, in one transaction.

        SQLite caps bound parameters per statement (``SQLITE_MAX_VARIABLE_NUMBER``
        — 32,766 on current builds, 999 on older ones), so an ``IN`` clause over an
        argument the contract refuses to cap has to be chunked. The chunks run
        **inside one deferred transaction**, and that is what makes the chunking
        invisible: the ``asyncio.Lock`` serialises coroutines on *this store
        instance* and does nothing about the file, so chunked without one this
        method would read ``a`` in chunk 1, let another process retire ``a`` and
        install ``b``, read ``b`` in chunk 2, and return a pair of values that never
        coexisted — the snapshot violated by the very mechanism introduced to keep
        the promise that this method never refuses on size (ADR-0086 §8).

        The limit is read from the connection rather than assumed, so a build with
        a lower cap chunks smaller instead of failing on "too many SQL variables",
        and a test can narrow it to exercise the boundary for real.

        Only the *placeholders* are interpolated; every value is bound, so the
        assembled text carries no caller data.
        """
        return self._rows_at_ids_sync(
            record_ids,
            "(expires_at IS NULL OR expires_at > ?) AND (valid_until IS NULL OR valid_until > ?)",
            (now, now),
            what="read memories in a batch",
        )

    def _rows_at_ids_sync(
        self,
        record_ids: Sequence[str],
        where: str,
        params: Sequence[object],
        *,
        what: str,
    ) -> list[tuple[str, int]]:
        """The rows at ``record_ids`` passing ``where``, chunked, in one read transaction.

        The batch reads' one mechanism: :meth:`_get_many_sync` and
        :meth:`_get_history_sync` differ only in the predicate. Each chunk's
        statement spends ``len(params)`` bound parameters on the predicate and the
        rest of the connection's limit on ids, so the chunk size is computed from
        the predicate rather than assumed. ``where`` is this module's own text,
        never a caller's.
        """
        # Withholding, the sight's condition joins the predicate (ADR-0383 §7:2).
        seen = self._seen()
        if seen is not None:
            where = f"{where} AND {seen[0]}"
            params = [*params, *seen[1]]
        room = self._conn.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER) - len(params)
        chunk = max(room, 1)
        base = f"SELECT data, revision FROM records WHERE {where}"  # noqa: S608 — only this module's own predicate is interpolated
        rows: list[tuple[str, int]] = []
        with self._transaction(what, immediate=False) as conn:
            for start in range(0, len(record_ids), chunk):
                ids = record_ids[start : start + chunk]
                sql = base + f" AND id IN ({', '.join('?' * len(ids))})"
                rows.extend(_stored_row(row) for row in conn.execute(sql, [*params, *ids]))
        return rows

    async def get_history(self, record_ids: Sequence[str]) -> Mapping[str, Memory]:
        """Return the memories held at ``record_ids``, whatever their status (ADR-0342 §2).

        :meth:`get_many`'s read with the expiry filter kept, the validity filter
        dropped and episodes left out — the same lock acquisition, clock reading and
        deferred read transaction, so one call is one snapshot of the clock and of
        the file (ADR-0342 §2:3). Exactly the rows :meth:`export` reads at those
        ids, decoded by the same path with the stored revision overlaid (ADR-0219
        §1), so this answers what ``export`` would carry at each id (ADR-0342 §3:1).

        An episode is left out on the **decoded** record rather than on the
        ``kind`` column, so the answer is what ``export`` would carry even for a
        row whose column and payload disagree. A row that cannot be decoded raises
        ``MemoryStoreError``, as every other read does (ADR-0342 §2:5).

        ``record_ids`` is deduplicated on the first executed line, before the lock
        (ADR-0065), and an empty argument is answered without a round trip.
        """
        wanted = tuple(dict.fromkeys(record_ids))
        if not wanted:
            self._counted("get_history", ())  # a read that answered, counted (§11:1)
            return {}
        async with self._lock:
            now = self._now_micros()
            rows = await _run_to_completion(self._get_history_sync, wanted, now)
        found = {
            record.id: record
            for record in (self._decoded_at(data, revision) for data, revision in rows)
            if isinstance(record, Memory)
        }
        self._counted("get_history", found.values())
        return found

    def _get_history_sync(self, record_ids: Sequence[str], now: int) -> list[tuple[str, int]]:
        """Read every named row not past its ``expires_at``, in one transaction.

        ``export``'s predicate over the named ids, through the chunked reader
        :meth:`_get_many_sync` uses, so a call larger than one statement holds is
        still one snapshot (ADR-0342 §2:3, ADR-0086 §8).
        """
        return self._rows_at_ids_sync(
            record_ids,
            "(expires_at IS NULL OR expires_at > ?)",
            (now,),
            what="read memories by id whatever their status",
        )

    async def search(  # noqa: PLR0913 — one argument per eligibility axis
        self,
        query: str,
        *,
        limit: int = 10,
        kinds: Sequence[MemoryKind] | None = None,
        bands: Sequence[BeliefBand] | None = None,
        person: str | None = None,
        as_subject: bool = False,
    ) -> MemorySearchResult:
        """Return the records most relevant to ``query`` by vector similarity.

        **Every eligibility predicate binds before the KNN cut** (ADR-0128 §1).
        ``kinds``, the retention deadline, both ends of the validity window and the
        band all become one ``rowid`` restriction carried into the KNN itself, so an
        ineligible row never enters the candidate set and never spends a candidate
        slot the cut is taken from. There is no post-KNN eligibility pass and no
        over-fetch: what the KNN returns is servable, and the cut is a prefix of it.

        **``capped`` reports one thing: whether ``_VEC_KNN_MAX_K`` bound the read.**
        That is this store's only candidate ceiling, so a short result is the whole
        eligible set unless the KNN returned exactly the ceiling — which it can only
        do for a ``limit`` above it (ADR-0128 §2).

        Args:
            query: The search text; whitespace-only queries match nothing.
            limit: Maximum number of records to return; ``<= 0`` matches nothing.
                A ``limit`` above ``_VEC_KNN_MAX_K`` is clamped, and a result it
                shortens is reported ``capped``.
            kinds: If given, restrict results to these memory kinds; applied
                *before* the vector search, like every other eligibility axis.
            bands: If given, restrict results to these belief bands; ``None`` is
                every band and ``()`` none, conjunctive with ``kinds``.
            person: If given, only memories naming it in ``subjects`` or
                ``involved`` (ADR-0345 §9:6), read from the stored record inside the
                restriction the KNN is bound by, so it binds before the cut.
            as_subject: With ``person``, read ``subjects`` alone.

        **One ``RETRIEVAL`` trace per call, emitted here because nowhere else can
        see the numbers** (ADR-0119 §8). The per-predicate exclusion counts exist
        only inside :meth:`_search_sync`, so a trace emitted one layer up "would
        satisfy the letter of 'we have retrieval telemetry' and be blind to the
        exact thing #824 watches for". The trace is subordinate to the read (§5):
        no failure to record one reaches this method's caller, and a fault path
        still emits, carrying the ``limit`` it was asked for and omitting the
        counts it never reached (§3's observation rule).

        Returns:
            A :class:`~ai_assistant.core.types.MemorySearchResult`: matching
            records, most relevant first, each carrying a ``score`` that is the
            cosine similarity to the query, in ``[0, 1]`` — ``0.0`` where that
            similarity is undefined because the stored vector has no direction,
            which is the floor every row no closer than orthogonal already takes
            (#2355); and ``capped``. Expired
            records, and records not live at now (a closed or not-yet-open
            validity window, both ends — ADR-0045 §6), are never returned.

        Raises:
            MemoryStoreEmbeddingExpiredError: If embedding the *query* outlived its
                deadline (ADR-0118 §5). This is the interactive read path, and
                ADR-0118 §8 names the trade in terms: a query whose embedding is
                pathologically slow now fails with a named class instead of never
                answering.
            MemoryStoreError: If the embedder fails or returns a wrong-sized
                query vector, or a stored record is corrupt.

        Note:
            ``kinds`` and ``bands`` are materialised on the coroutine's **first
            executed lines** and only the copies are read thereafter — ADR-0065
            §3's second discharge, as ``list_beliefs`` takes. ``kinds`` used to be
            materialised inside :meth:`_search_sync`, past the embedder's ``await``
            and the lock's, so a caller mutating the list it passed while the
            embedding was in flight was answered from the later version (#436).
            ``bands`` is snapshotted on that same first line, and **both** the
            band set the SQL wants and the count the trace records come off that
            one copy — two reads of the caller's sequence would let the search and
            its own trace disagree about what was asked for.
        """
        wanted = None if kinds is None else frozenset(str(kind) for kind in kinds)
        # **One read of the caller's sequence, and both derivations off the copy.**
        # ``_band_values(bands)`` followed by ``frozenset(bands)`` would be two reads
        # of a caller-owned mutable container. No ``await`` separates them, so on one
        # event loop they cannot disagree and ADR-0065 §3 is discharged either way;
        # what the snapshot buys is that the restriction the SQL applies and the
        # figure the trace reports are the *same value* rather than two reads that
        # happen to be adjacent — so no later edit between them can make the record
        # describe a selection the read never applied.
        selected = None if bands is None else tuple(bands)
        wanted_bands = None if selected is None else _band_values(selected)
        selected_bands = None if selected is None else len(frozenset(selected))
        # Observed before any work, so §8's "the trace still carries its ``limit``"
        # holds on the fault path too. ``_searched`` is *constructed* here and not
        # started; the materialisation above is still on this coroutine's first
        # executed lines, which is what ADR-0065 §3 asks for.
        entry: dict[str, int | float | bool] = {traces.LIMIT: limit}
        if selected_bands is not None:
            entry[traces.BANDS] = selected_bands
        retrieved = await self._traces.observing(
            traces.SEAM_SEARCH,
            self._searched(query, limit, wanted, wanted_bands, (person, as_subject)),
            _retrieval_reading,
            entry=entry,
        )
        found = MemorySearchResult(records=tuple(retrieved.records), capped=retrieved.capped)
        self._counted("search", found.records)
        return found

    async def _searched(
        self,
        query: str,
        limit: int,
        wanted: frozenset[str] | None,
        wanted_bands: frozenset[str] | None,
        named: tuple[str | None, bool] = (None, False),
    ) -> _Retrieved:
        """The read itself, returning its records **and** what only it can count.

        Split out of :meth:`search` so the whole read — the short circuits, the
        embedding, the filtered pass and the decode — sits inside the traced
        region. Decoding in particular: a corrupt row raises ``MemoryStoreError``
        there, and a decode left outside would have that read recorded as ``OK``.

        Args:
            query: The search text.
            limit: The caller's ceiling.
            wanted: The kind restriction, already materialised.
            wanted_bands: The band restriction as stored band values, already
                materialised; ``None`` for every band.
            named: The person filter and whether it reads ``subjects`` alone.

        Returns:
            The records, whether the ceiling bound them, and the counts ADR-0119 §8
            requires of the trace. A short circuit observes none of the counts,
            which is the honest answer: the read never fetched a candidate, and §3
            forbids a zero standing in. It reports ``capped=False`` — a read that
            matches nothing by construction is not a capped one (ADR-0128 §2).
        """
        if limit <= 0 or not query.strip():
            return _Retrieved(records=[], capped=False, observed={})
        # An empty ``bands`` selects nothing (ADR-0113 §3), taken before the embedder
        # is paid for a query whose result is already known.
        if _selects_nothing(wanted_bands):
            return _Retrieved(records=[], capped=False, observed={})
        vector = await self._embed_one(query)
        async with self._lock:
            rows, capped, observed = await _run_to_completion(
                self._search_sync,
                vector,
                limit,
                wanted,
                wanted_bands,
                self._now_micros(),
                named,
            )
        return _Retrieved(
            records=[
                self._decoded_at(data, revision).model_copy(update={"score": score})
                for data, revision, score in rows
            ],
            capped=capped,
            observed=observed,
        )

    def _search_sync(  # noqa: PLR0913 — one argument per eligibility axis
        self,
        vector: Embedding,
        limit: int,
        wanted: frozenset[str] | None,
        wanted_bands: frozenset[str] | None,
        now: int,
        named: tuple[str | None, bool] = (None, False),
    ) -> tuple[list[tuple[str, int, float]], bool, dict[str, int]]:
        """Run the KNN with every eligibility predicate bound into it.

        **One restriction carries all five axes** (ADR-0128 §1): ``kind``, the
        retention deadline, both ends of the validity window and the band. The
        pinned sqlite-vec binds ``v.rowid IN (SELECT ...)`` ahead of the cut — ``k``
        applies *after* the restriction, so asking for more candidates than the
        eligible set holds returns the eligible set rather than the nearest
        neighbours overall. There is no post-KNN pass left to write: what the KNN
        returns is exactly what the caller may be served, and ``limit`` takes a
        prefix of it.

        **Why that matters and is not a refactor.** A post-cut pass lets a nearer
        *ineligible* row spend a candidate slot, which is ADR-0072 §5's flood
        failure reached by a different axis — ADR-0113's spike returned zero of four
        live assertions at a 49x band skew, and #799 established the same threshold
        on the window axis. The window axis is the one the system manufactures for
        itself: every ``SUPERSEDE`` leaves a window-closed record beside the live
        one that replaced it (ADR-0045 §4/§6) and ADR-0110 §3 adds a second
        producer, both topically concentrated by construction, so the topic the user
        has corrected most is the topic whose retrieval failed first (#457).

        **Where each predicate reads from.** ``kind``, ``expires_at`` and both
        window ends are columns on ``records`` and are compared as exact integer
        microsecond epochs; the band is the ``band`` column every write fills from
        :func:`~ai_assistant.core.types.record_band` (ADR-0328 §7:11), since a
        memory's band is computed from its supports and no field of its blob holds it.
        ``valid_from`` **became** a column for this method (see
        :meth:`_migrate_records`): as ISO text of variable precision it cannot be
        compared correctly in SQL at all, and it is the only axis the old post-cut
        pass had to decode a blob to apply.

        **The band column removed the corrupt-store amplification** a band read over
        every row's JSON once carried: a malformed ``data`` blob now raises only when
        the corrupt row is among the KNN's hits, as an unfiltered search always did.

        **All four exclusion counts are structural zeros, written as literals**
        (ADR-0128 §3). Each predicate binds before the cut, so this method has no
        candidate to reject on any of them — the rows that would have been counted
        are never fetched. They are literals rather than counters that can only stay
        at zero, so nobody later "fixes" a dead increment back into a post-cut pass
        and reintroduces the failure. The keys stay because they must: ADR-0119 §8
        requires a count per read-time predicate, ADR-0120 §7's population is
        *defined* as the traces carrying them, and dropping three of them would put
        every trace before this change and every trace after it in different
        populations — making #829's before/after unreadable at exactly the moment it
        matters. Held at zero, the counters going to zero on a date **is** the
        observation. All four are still absent together on the fault and
        short-circuit paths, where no candidate set exists at all (§3's rule that an
        absent key means *not observed* and never zero).

        **``capped`` is the only thing left that can shorten a result** (ADR-0128
        §2). Every candidate is eligible, so a result short of ``limit`` means the
        KNN gave back everything it had — unless it gave back exactly ``fetch_k``,
        which it can only do when the ceiling clamped ``limit`` below what was
        asked. ``False`` is therefore the certification that the result is the whole
        eligible set, ``True`` the refusal to certify, and the boundary case where
        the eligible set exactly meets the ceiling is a permitted ``True``: the
        store cannot tell it apart from a truncation without fetching a row it
        deliberately did not.

        Returns:
            The surviving ``(data, revision, score)`` rows, whether the ceiling
            bound them, and the counts keyed by ``memory.traces``' literal metric
            keys. The revision comes off the joined ``records`` row rather than the
            blob, because ADR-0219 §1 keeps the stamp out of the payload and
            requires every read that returns a record to carry it.
        """
        # No over-fetch, only the clamp: sqlite-vec raises above ``_VEC_KNN_MAX_K``,
        # so an over-large ``limit`` serves a short result instead of crashing — and
        # that shortening is what ``capped`` reports.
        fetch_k = min(limit, _VEC_KNN_MAX_K)
        blob = sqlite_vec.serialize_float32(list(vector))
        # Only *placeholder counts* are interpolated; every value is bound, so the
        # assembled text carries no caller data — the same construction
        # ``_list_beliefs_sync`` uses, and the reason the S608 heuristic is
        # suppressed here rather than satisfied.
        # ``is_open = 0`` first: an open episode is never a candidate (ADR-0286 §6:1).
        # It carries no vector either, so the KNN could not reach it, but the
        # predicate is stated rather than left to follow from the write path.
        eligible = [
            "is_open = 0",
            "(expires_at IS NULL OR expires_at > ?)",
            "(valid_until IS NULL OR valid_until > ?)",
            "(valid_from IS NULL OR valid_from <= ?)",
        ]
        restriction: list[object] = [now, now, now]
        if wanted is not None:
            # Non-empty is not guaranteed here as it is for the band: ``kinds=()``
            # is a selection this store answers with an empty ``IN ()``, which SQL
            # evaluates false for every row — nothing selected, which is the
            # conjunctive reading ``bands=()`` gets by short circuit.
            eligible.append(f"kind IN ({', '.join('?' * len(wanted))})")
            restriction.extend(sorted(wanted))
        if wanted_bands is not None:
            # Non-empty: ``search`` short-circuits an empty band selection before
            # the embedder is paid for it.
            eligible.append(f"band IN ({', '.join('?' * len(wanted_bands))})")
            restriction.extend(sorted(wanted_bands))
        person, as_subject = named
        if person is not None:
            # ADR-0345 §9:6: a memory naming the person, compared exactly as carried
            # (§9:3), read off the stored record inside the restriction so it binds
            # before the cut like every other axis (ADR-0128 §1). An episode carries
            # neither field, so none passes.
            fields = _NAMED_IN[:1] if as_subject else _NAMED_IN
            eligible.append(f"({' OR '.join(fields)})")
            restriction.extend(person for _ in fields)
        seen = self._seen()
        if seen is not None:
            # Withholding, the sight is one more axis of the restriction the KNN is
            # bound by, so the candidates and ``capped`` are of seen rows alone
            # (ADR-0383 §7:2). Last, so the cheaper column predicates decide first.
            eligible.append(seen[0])
            restriction.extend(seen[1])
        sql = (
            "SELECT r.data, r.revision, v.distance FROM vec_records v "  # noqa: S608 — bound above
            "JOIN records r ON r.rowid = v.rowid "
            "WHERE v.embedding MATCH ? AND k = ? "
            f"AND v.rowid IN (SELECT rowid FROM records WHERE {' AND '.join(eligible)}) "
            # ``v.distance IS NULL`` first, because SQL orders ``NULL`` *before*
            # every value and a row whose distance is undefined would otherwise
            # lead a result documented as most relevant first — at the top of the
            # list, which is where a caller reads. See the score mapping below for
            # what makes a distance undefined.
            "ORDER BY v.distance IS NULL, v.distance"
        )
        # Wrapped as ``_list_beliefs_sync`` wraps its own, so a driver failure on the
        # restricted KNN surfaces as ``MemoryStoreError`` rather than as a raw
        # ``sqlite3.Error`` a caller degrading on the store's own error would miss.
        try:
            rows = self._conn.execute(sql, [blob, fetch_k, *restriction]).fetchall()
        except sqlite3.Error as exc:
            msg = f"failed to search: {exc}"
            raise MemoryStoreError(msg) from exc
        # vec0 uses cosine distance; similarity is 1 - distance, floored at 0. A
        # ``NULL`` distance is served at that same floor rather than arithmetic'd
        # (#2355): cosine divides by each vector's magnitude, so a stored vector of
        # zero magnitude — the embedding of text carrying no token, which
        # ``HashingEmbedder`` returns literally — makes the quotient ``0/0``.
        # sqlite-vec hands SQLite the ``NaN`` and SQLite, having no ``NaN``,
        # renders it ``NULL``. The similarity is *undefined*, not zero and not
        # infinite, and ``1.0 - None`` raised ``TypeError`` — outside
        # ``MemoryStoreError``, so outside what ``LoopEngine._retrieve`` and
        # ``_supplement`` caught, and it aborted a turn instead of degrading it.
        #
        # **The floor, and not a drop**, which is the disposition both review
        # rounds of this change argued over and the texts settle. ADR-0128 §1
        # rules that "what the KNN returns is servable, and the cut is a prefix of
        # it"; and withholding the row would make ``capped`` unrepresentable
        # rather than merely awkward — ADR-0128 §2's first clause has ``False`` on
        # a short result assert the store "holds **no** further record matching
        # the call's filters and passing its read-time eligibility axes", which a
        # withheld row contradicts, while its second clause has ``True`` mean the
        # store's candidate ceiling bound the read, which is not what happened.
        # Neither value would be true, and the empty case — every eligible row
        # unrankable — has no value at all, since the fourth clause ends "an empty
        # result is not a capped one". Serving the row keeps ``capped`` reporting
        # the one thing ADR-0128 §2 gives it to report.
        #
        # ``0.0`` is where this expression already puts every row no closer than
        # orthogonal, so an undefined similarity joins a populated class rather
        # than being given a value of its own, and no real distance is clamped.
        # The ordering above is what keeps it from outranking a scored row.
        #
        # **What this does not buy back is the candidate slot** (#2363). The row
        # held one of the KNN's ``k`` before any of this ran, so the ``k``-th best
        # match was never fetched and the page is that much poorer. ADR-0128 §2's
        # third clause is why that is a cost and not a broken promise — "a full
        # page never asserts that the store holds no more eligible records below
        # the cut" — and recovering the slot needs the second pass §4 declines to
        # pre-bless, or a write path that never indexes a directionless vector.
        #
        # A ``NaN`` also compares false against everything, so such a row is never
        # displaced from a KNN slot it holds and never displaces a scored one: the
        # row seen first keeps the slot. #2355 read the trigger as an eligible set
        # at or below ``k``, which is one sufficient condition rather than the
        # mechanism — a store of any size serves one written early enough.
        results = [
            (
                str(data),
                _stored_revision(revision),
                0.0 if distance is None else max(0.0, 1.0 - distance),
            )
            for data, revision, distance in rows[:limit]
        ]
        # The ceiling bound this read only if the KNN filled its whole budget *and*
        # still came up short of what the caller asked for — which requires
        # ``fetch_k < limit``, i.e. the clamp. Anywhere else a short result is the
        # exhausted eligible set and is certified as such.
        capped = len(rows) >= fetch_k and len(results) < limit
        return (
            results,
            capped,
            {
                traces.FETCH_K: fetch_k,
                traces.CANDIDATES: len(rows),
                traces.EXCLUDED_KIND: 0,
                traces.EXCLUDED_RETENTION: 0,
                traces.EXCLUDED_WINDOW: 0,
                traces.EXCLUDED_BAND: 0,
            },
        )

    async def episodes(
        self,
        *,
        channel: ChannelIdentity | None = None,
        status: ProcessingStatus | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> EpisodePage:
        """Inspect a bounded page of live episodes."""
        channel, status, after = check_list(channel, status, cursor, limit)
        async with self._lock:
            rows = await _run_to_completion(
                self._episodes_sync,
                channel,
                status,
                after,
                limit,
                self._now_micros(),
            )
        records: list[EpisodicMemory] = []
        for data, revision in rows:
            record = self._decoded_at(data, revision)
            if not isinstance(record, EpisodicMemory):
                msg = "episodic index contains a non-episodic record"
                raise MemoryStoreError(msg)
            records.append(record)
        page = records[:limit]
        self._counted("episodes", page)
        return EpisodePage(
            items=tuple(summary_of(record) for record in page),
            next_cursor=encode_cursor(
                EpisodeCursor(
                    after=position_of(page[-1]),
                    channel=channel,
                    status=status,
                )
            )
            if len(records) > limit
            else None,
        )

    def _episodes_sync(
        self,
        channel: ChannelIdentity | None,
        status: ProcessingStatus | None,
        after: EpisodeCursor | None,
        limit: int,
        now: int,
    ) -> list[tuple[str, int]]:
        eligible = [
            "kind = 'episodic'",
            "(expires_at IS NULL OR expires_at > ?)",
            "(valid_from IS NULL OR valid_from <= ?)",
            "(valid_until IS NULL OR valid_until > ?)",
        ]
        params: list[object] = [now, now, now]
        if channel is not None:
            eligible.extend(
                [
                    "json_extract(data, '$.processing_record.trigger.channel.channel_type') = ?",
                    "json_extract(data, '$.processing_record.trigger.channel.instance_id') = ?",
                ]
            )
            params.extend([channel.channel_type, channel.instance_id])
        if status is not None:
            eligible.append("json_extract(data, '$.processing_record.status') = ?")
            params.append(str(status))
        if after is not None:
            eligible.append("(occurred_at, id) < (?, ?)")
            params.extend([_to_micros(after.after.occurred_at), after.after.episode_id])
        seen = self._seen()
        if seen is not None:
            eligible.append(seen[0])
            params.extend(seen[1])
        params.append(limit + 1)
        sql = (
            f"SELECT data, revision FROM records WHERE {' AND '.join(eligible)} "  # noqa: S608 — bound values
            "ORDER BY occurred_at DESC, id COLLATE BINARY DESC LIMIT ?"
        )
        try:
            return [_stored_row(row) for row in self._conn.execute(sql, params)]
        except sqlite3.Error as exc:
            msg = "failed to inspect episodes"
            raise MemoryStoreError(msg) from exc

    async def episode_chunk(
        self,
        episode_id: str,
        *,
        version: str | None = None,
        offset: int = 0,
        max_bytes: int = 65536,
    ) -> EpisodeChunk | None:
        """Reread a live episode and return digest-bound canonical detail bytes."""
        check_detail(episode_id, version, offset, max_bytes)
        # Read as `get` reads it, under the sight this store is bound to, and counted
        # once, as this member (ADR-0383 §11:1).
        reader = self if self._counting() is None else self._sightless()
        record = await reader.get(episode_id)
        if not isinstance(record, EpisodicMemory):
            self._counted("episode_chunk", ())
            return None
        chunk = detail_of(record, version=version, offset=offset, max_bytes=max_bytes)
        self._counted("episode_chunk", (record,))
        return chunk

    def _sightless(self) -> SqliteMemoryStore:
        """This store with no sight: the unbound reads a counting store answers by."""
        view = copy.copy(self)
        view._sight = None
        return view

    async def channel_episodes(
        self,
        channel: ChannelIdentity,
        *,
        after: int | None = None,
        limit: int,
    ) -> ChannelEpisodePage:
        """Read a channel's live episodes in number order (ADR-0283 §3:1, §3:2).

        One lock acquisition, one clock reading and one deferred read transaction
        for the page and its ``total``, so the two answer from one state of the
        store. The channel and the number are columns with an index of their own
        (§1). Every live frozen episode on the channel is read and counted (ADR-0284
        §6:1), and no open one (ADR-0286 §6:1).

        Raises:
            ValueError: An argument outside the bounds the Protocol states, refused
                before the lock is taken.
            MemoryStoreError: If the store cannot be read, or a stored record is
                corrupt.
        """
        check_channel_page(after, limit)
        async with self._lock:
            rows, total = await _run_to_completion(
                self._channel_episodes_sync,
                channel,
                after,
                limit,
                self._now_micros(),
            )
        entries: list[ChannelEpisode] = []
        for number, data, revision in rows:
            record = self._decoded_at(data, revision)
            if not isinstance(record, EpisodicMemory):
                msg = "a channel index row holds a non-episodic record"
                raise MemoryStoreError(msg)
            entries.append(
                ChannelEpisode(number=number, record=record.model_copy(update={"score": None}))
            )
        self._counted("channel_episodes", (entry.record for entry in entries))
        return ChannelEpisodePage(entries=tuple(entries), total=total)

    def _channel_episodes_sync(
        self,
        channel: ChannelIdentity,
        after: int | None,
        limit: int,
        now: int,
    ) -> tuple[list[tuple[int, str, int]], int]:
        # An open episode is neither read nor counted (ADR-0286 §6:1).
        where = (
            "channel_type = ? AND channel_instance = ? AND kind = 'episodic' AND is_open = 0 "
            f"AND {_LIVE}"
        )
        params: list[object] = [channel.channel_type, channel.instance_id, now, now, now]
        seen = self._seen()
        if seen is not None:
            # Before the count and the page, so ``total`` counts seen episodes alone
            # (ADR-0383 §8:1).
            where = f"{where} AND {seen[0]}"
            params.extend(seen[1])
        count_sql = f"SELECT COUNT(*) FROM records WHERE {where}"  # noqa: S608 — module literals; every value is bound
        if after is None:
            # The newest ``limit``, read from the top of the range and put back in
            # ascending order.
            page_sql = (
                f"SELECT rowid, data, revision FROM records WHERE {where} "  # noqa: S608 — as above
                "ORDER BY rowid DESC LIMIT ?"
            )
            page_params = [*params, limit]
        else:
            # A number above any a store can issue matches nothing, which is the
            # answer for it; clamping keeps the bind in SQLite's range.
            page_sql = (
                f"SELECT rowid, data, revision FROM records WHERE {where} AND rowid > ? "  # noqa: S608 — as above
                "ORDER BY rowid LIMIT ?"
            )
            page_params = [*params, min(after, MAX_EPISODE_NUMBER), limit]
        with self._transaction("read a channel's episodes", immediate=False) as conn:
            (total,) = conn.execute(count_sql, params).fetchone()
            rows = [
                (int(row[0]), str(row[1]), _stored_revision(row[2]))
                for row in conn.execute(page_sql, page_params)
            ]
        if after is None:
            rows.reverse()
        return rows, int(total)

    async def channel_episode_ids(
        self,
        channel: ChannelIdentity,
        *,
        after: int | None = None,
        limit: int,
    ) -> tuple[ChannelEpisodeId, ...]:
        """Enumerate every episode held on ``channel``, whatever its liveness (§3:5).

        Reads the channel index alone — no lifecycle, window or eligibility
        predicate and no blob — so it returns exactly what the table holds.

        Raises:
            ValueError: An argument outside the bounds the Protocol states, refused
                before the lock is taken.
            MemoryStoreError: If the store cannot be read.
        """
        check_channel_page(after, limit)
        async with self._lock:
            rows = await _run_to_completion(self._channel_episode_ids_sync, channel, after, limit)
        sight = self._counting()
        if sight is not None:
            count_given(
                sight,
                "channel_episode_ids",
                (
                    (home_from_columns(home_kind, home_id), made_by_id(kind, rid))
                    for _, rid, kind, home_kind, home_id in rows
                ),
            )
        return tuple(ChannelEpisodeId(number=number, episode_id=rid) for number, rid, *_ in rows)

    def _channel_episode_ids_sync(
        self, channel: ChannelIdentity, after: int | None, limit: int
    ) -> list[tuple[int, str, str, object, object]]:
        """The page's rows: number and id, and their kind and home columns.

        Read off the row's columns alone, never its record, so a counting store
        classifies each by the home its columns name (ADR-0383 §11:1).
        """
        sql = (
            "SELECT rowid, id, kind, home_kind, home_id FROM records "
            "WHERE channel_type = ? AND channel_instance = ?"
        )
        params: list[object] = [channel.channel_type, channel.instance_id]
        if after is not None:
            sql += " AND rowid > ?"
            params.append(min(after, MAX_EPISODE_NUMBER))
        seen = self._seen()
        if seen is not None:
            sql += f" AND {seen[0]}"
            params.extend(seen[1])
        sql += " ORDER BY rowid LIMIT ?"
        params.append(limit)
        try:
            return [
                (int(row[0]), str(row[1]), str(row[2]), row[3], row[4])
                for row in self._conn.execute(sql, params)
            ]
        except sqlite3.Error as exc:
            msg = "failed to enumerate a channel's episodes"
            raise MemoryStoreError(msg) from exc

    async def open_episodes(
        self,
        *,
        after: int | None = None,
        limit: int,
    ) -> tuple[ChannelEpisode, ...]:
        """Enumerate every open episode held, whatever its liveness (ADR-0286 §12:1).

        Served from the ``records_by_open`` index — no lifecycle, window or channel
        predicate — so it returns every open episode the table holds.

        Raises:
            ValueError: An argument outside the bounds the Protocol states, refused
                before the lock is taken.
            MemoryStoreError: If the store cannot be read, or a stored record is
                corrupt.
        """
        check_channel_page(after, limit)
        async with self._lock:
            rows = await _run_to_completion(self._open_episodes_sync, after, limit)
        entries: list[ChannelEpisode] = []
        for number, data, revision in rows:
            record = self._decoded_at(data, revision)
            if not isinstance(record, EpisodicMemory) or not is_open(record):
                msg = "the open index holds a record that is not an open episode"
                raise MemoryStoreError(msg)
            entries.append(
                ChannelEpisode(number=number, record=record.model_copy(update={"score": None}))
            )
        self._counted("open_episodes", (entry.record for entry in entries))
        return tuple(entries)

    def _open_episodes_sync(self, after: int | None, limit: int) -> list[tuple[int, str, int]]:
        sql = "SELECT rowid, data, revision FROM records WHERE is_open = 1"
        params: list[object] = []
        if after is not None:
            sql += " AND rowid > ?"
            params.append(min(after, MAX_EPISODE_NUMBER))
        seen = self._seen()
        if seen is not None:
            sql += f" AND {seen[0]}"
            params.extend(seen[1])
        sql += " ORDER BY rowid LIMIT ?"
        params.append(limit)
        try:
            return [
                (int(row[0]), str(row[1]), _stored_revision(row[2]))
                for row in self._conn.execute(sql, params)
            ]
        except sqlite3.Error as exc:
            msg = "failed to enumerate the open episodes"
            raise MemoryStoreError(msg) from exc

    async def list_beliefs(
        self,
        *,
        bands: Sequence[BeliefBand] | None = None,
        kinds: Sequence[MemoryKind] | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[MemoryRecord]:
        """Enumerate live beliefs, newest revision first (ADR-0073 §1).

        **Nothing is applied after the cut.** ADR-0073 §2 binds this read more
        strictly than ``search``: there, a row dropped after the ranking cut costs a
        result the method never owed, but on a paged enumeration it drops a row no
        later page returns. So both filters and both read-time axes are applied to
        the whole candidate set, the set is ordered, and only then is
        ``[offset : offset + limit]`` taken.

        **Where each predicate runs, and why it is not all SQL.** The two lifecycle
        columns are exact integer microsecond epochs, so ``expires_at`` and
        ``valid_until`` are pre-filtered in SQL, as is ``kind`` from its own column.
        The band, the ``valid_from`` end of the window, and the sort key live only
        inside each record's JSON blob, and their stored form is **ISO text of
        variable precision** — pydantic emits ``...T00:00:00Z`` for a whole second
        and ``...T00:00:00.123456Z`` otherwise, and ``'.' < 'Z'``, so a SQL
        ``ORDER BY json_extract(...)`` or a text comparison would order a
        sub-second-precision instant *before* a whole-second one at the same second.
        Those three are therefore decided on the decoded record, where the instants
        are real ``datetime``s — still before the cut, which is what the contract
        requires. Pushing them into SQL soundly would mean new indexed columns and a
        migration, which this read does not need at a personal store's scale
        (tracked as a follow-up).

        The clock is read **inside** the lock and that one reading drives both the
        SQL pre-filter and every ``live_at`` check, so one page is judged against
        one instant — a reading taken before the lock could go stale while this call
        queued behind another (matching :meth:`get`).

        Both ``Sequence`` filters are materialised on the coroutine's **first
        executed line**, before the lock await, and only the copies are read
        thereafter: ADR-0065 §3's second discharge, required of this method by
        ADR-0073 §8. :meth:`search` now does the same; it used to materialise
        ``kinds`` only after two suspension points, which is what #436 fixed, and
        both discharges are proved by ``MemoryStoreContract`` rather than left to
        review.

        Args:
            bands: Belief bands to include; ``None`` is every band, ``()`` none.
            kinds: Kinds to include; ``None`` is the memory kind alone, so episodes
                are excluded by default (ADR-0328 §11:2), and ``()`` is none.
            limit: Page size; ``0`` returns an empty page.
            offset: How many ordered, filtered records to skip.

        Returns:
            The page, each record a detached snapshot with ``score`` cleared.

        Raises:
            ValueError: If ``limit`` or ``offset`` is outside ``[0, 2**63)``.
            MemoryStoreError: If the store cannot be read, a stored record is
                corrupt, or the injected clock's reading is not conforming.
        """
        wanted_bands = None if bands is None else frozenset(bands)
        wanted_kinds = frozenset(
            str(kind) for kind in ((MemoryKind.MEMORY,) if kinds is None else kinds)
        )
        _check_page_bounds(limit, offset)
        selects_nothing = (wanted_bands is not None and not wanted_bands) or not wanted_kinds
        if limit == 0 or selects_nothing:
            self._counted("list_beliefs", ())  # a read that answered, counted (§11:1)
            return []

        async with self._lock:
            now = self._now()
            rows = await _run_to_completion(self._list_beliefs_sync, wanted_kinds, _to_micros(now))
        matched = [
            record
            for record in (self._decoded_at(data, revision) for data, revision in rows)
            if record.validity.live_at(now)
            and (wanted_bands is None or record_band(record) in wanted_bands)
        ]
        page = _newest_revision_first(matched)[offset : offset + limit]
        self._counted("list_beliefs", page)
        # Cleared, not merely absent: a record re-added after a search carries that
        # query's relevance, and nothing was ranked here (ADR-0073 §2).
        return [record.model_copy(update={"score": None}) for record in page]

    def _list_beliefs_sync(self, kinds: frozenset[str], now: int) -> list[tuple[str, int]]:
        """Read every candidate row for one page: the column predicates, unpaged.

        ``kinds`` is non-empty — the caller short-circuits an empty filter — so the
        ``IN`` list always has at least one placeholder. Only the *placeholders* are
        interpolated; every value is bound, so the assembled text carries no caller
        data.
        """
        sql = (
            "SELECT data, revision FROM records "  # noqa: S608 — placeholders only, bound below
            "WHERE (expires_at IS NULL OR expires_at > ?) "
            "AND (valid_until IS NULL OR valid_until > ?) "
            f"AND kind IN ({', '.join('?' * len(kinds))})"
        )
        params: list[object] = [now, now, *sorted(kinds)]
        seen = self._seen()
        if seen is not None:
            sql += f" AND {seen[0]}"
            params.extend(seen[1])
        try:
            rows = self._conn.execute(sql, params).fetchall()
        except sqlite3.Error as exc:
            msg = f"failed to list beliefs: {exc}"
            raise MemoryStoreError(msg) from exc
        return [_stored_row(row) for row in rows]

    async def walk_records(self, walk: str, *, limit: int) -> RecordChunk:
        """Read the next chunk of ``walk`` without changing anything (ADR-0114 §1).

        Raises:
            ValueError: ``walk`` is not non-blank encodable text, or ``limit`` is
                not exactly an ``int`` in ``[1, 2**63)``.
            MemoryStoreError: The store cannot be read, a stored record is corrupt,
                or the injected clock's reading is not a conforming one.
        """
        check_walk_name(walk)
        check_walk_limit(limit)
        async with self._lock:
            # Read inside the lock, so the one reading that judges this chunk cannot
            # go stale while the call queues behind another (matching `get`).
            now = self._now()
            rows = await _run_to_completion(self._walk_records_sync, walk, limit)
        eligible = [
            record
            for record in (self._decoded_at(data, revision) for _, data, revision in rows)
            # Both axes on one reading of the clock: retention (ADR-0007) and the
            # validity window at both ends (ADR-0045 §6) — the same predicate `get`
            # and `search` apply, so the walk cannot hand a producer content those
            # reads would hide.
            if (record.expires_at is None or record.expires_at > now)
            and record.validity.live_at(now)
        ]
        # Bound to the last record **examined**, which is why the position is
        # taken from `rows` rather than from `eligible`: a chunk over a wholly
        # ineligible stretch must still advance, or the walk stalls there for good.
        position = mint_position(walk, rows[-1][0]) if rows else None
        self._counted("walk_records", eligible)
        return RecordChunk(records=tuple(eligible), position=position)

    def _walk_records_sync(self, walk: str, limit: int) -> list[tuple[int, str, int]]:
        """Take the next ``limit`` rows in rowid order, filtering nothing.

        Deliberately applies **no** lifecycle predicate in SQL. The contract bounds
        this read by records *examined*, and a query that filtered here would take
        ``limit`` *eligible* rows instead — an unbounded scan over a long expired or
        window-closed run, which is the hazard ADR-0111 §4's per-chunk deadline
        exists to close. The decode-side filter above is therefore the whole of the
        eligibility test, and it costs a decode per examined row, which is the same
        trade ``list_beliefs`` already takes at a personal store's scale.

        A deferred transaction: the cursor read and the row read see one snapshot,
        and nothing here writes — two consecutive chunk reads with no intervening
        advance return the same records.
        """
        with self._transaction("read a memory walk chunk", immediate=False) as conn:
            row = conn.execute(
                "SELECT position FROM walk_positions WHERE walk = ?", (walk,)
            ).fetchone()
            after = resume_key(
                None if row is None else str(row[0]),
                walk=walk,
                issued_through=self._issued_through(conn),
            )
            # No lower bound at all where the walk has no position, rather than a
            # bound of zero: `rowid` is an explicit `INTEGER PRIMARY KEY`, so a
            # legacy row can sit below zero and `rowid > 0` would silently skip it
            # while reporting exhaustion — the sentinel ADR-0114 §4 refuses by name.
            # The walk examines nothing at or past the lowest-keyed open episode the
            # table holds, an expired one included (ADR-0286 §6:2): read in the same
            # snapshot as the rows, so a chunk whose next record is that episode
            # examines nothing and carries no position.
            # Withholding, both read only the rows the sight sees: the walk examines
            # those alone, and waits at the oldest open episode among them (ADR-0383
            # §7:2).
            seen = self._seen()
            held, held_params = ("1", []) if seen is None else seen
            (stop,) = conn.execute(
                f"SELECT MIN(rowid) FROM records WHERE is_open = 1 AND {held}",  # noqa: S608 — module text; values bound
                held_params,
            ).fetchone()
            bounds: list[str] = [] if seen is None else [held]
            params: list[object] = list(held_params)
            if after is not None:
                bounds.append("rowid > ?")
                params.append(after)
            if stop is not None:
                bounds.append("rowid < ?")
                params.append(int(stop))
            sql = "SELECT rowid, data, revision FROM records"
            if bounds:
                sql += " WHERE " + " AND ".join(bounds)
            sql += " ORDER BY rowid LIMIT ?"
            params.append(limit)
            return [
                (int(rowid), str(data), _stored_revision(revision))
                for rowid, data, revision in conn.execute(sql, params)
            ]

    @staticmethod
    def _issued_through(conn: sqlite3.Connection) -> int:
        """The largest ``rowid`` this table has ever issued (ADR-0114 §1).

        ``AUTOINCREMENT``'s own high-water mark, which is exactly the property §1
        states: every key issued exceeds every key already issued, and the mark is
        what makes that true across a delete of the top row and across a ``clear``.
        Read from ``sqlite_sequence`` rather than from ``max(rowid)``, because those
        two disagree in precisely the case a cursor depends on — walk to the end,
        delete the top records, and ``max(rowid)`` falls below a position that is
        still perfectly good.

        ``0`` where the table has issued nothing: ``sqlite_sequence`` carries no row
        for a table until its first insert, and a store that has issued no key can
        support no recorded position.
        """
        row = conn.execute("SELECT seq FROM sqlite_sequence WHERE name = 'records'").fetchone()
        return 0 if row is None else int(row[0])

    async def advance_walk(self, walk: str, *, position: WalkPosition) -> None:
        """Record how far ``walk`` has reached (ADR-0114 §3).

        Raises:
            ValueError: ``walk`` is not non-blank encodable text, or ``position``
                is malformed or was issued for a different walk. Every recorded
                position — this walk's and every sibling's — is left as it was,
                because both checks run before any statement.
            MemoryStoreError: The store cannot be written.
        """
        check_walk_name(walk)
        key = read_position(walk, position)
        async with self._lock:
            await _run_to_completion(self._advance_walk_sync, walk, key)

    def _advance_walk_sync(self, walk: str, key: int) -> None:
        """Record ``key`` unless the walk already stands at or beyond it.

        ``IMMEDIATE``, so the read of the current position and the write that
        depends on it cannot interleave with another writer's across processes —
        the same read-then-write hazard every other mutation here takes the write
        lock for.
        """
        with self._transaction(f"advance the memory walk {walk!r}") as conn:
            row = conn.execute(
                "SELECT position FROM walk_positions WHERE walk = ?", (walk,)
            ).fetchone()
            # Never backwards, and not an error: a walk is at-least-once, so a
            # resumed run can legitimately hold a stale position. Repeated work is
            # the cost; records skipped forever would be the alternative.
            current = resume_key(
                None if row is None else str(row[0]),
                walk=walk,
                issued_through=self._issued_through(conn),
            )
            if current is not None and key <= current:
                return
            conn.execute(
                "INSERT INTO walk_positions(walk, position) VALUES (?, ?) "
                "ON CONFLICT(walk) DO UPDATE SET position = excluded.position",
                # The token rather than the bare key, so a value this build refuses
                # stays refused: a raw number would be ignored while it sat above the
                # high-water mark and become authoritative once inserts raised that
                # mark past it, skipping everything beneath with no advance in between.
                (walk, mint_position(walk, key).token),
            )

    async def delete(self, record_id: str) -> bool:
        """Delete one record, returning whether it existed."""
        async with self._lock:
            return await _run_to_completion(self._delete_sync, record_id)

    def _delete_sync(self, record_id: str) -> bool:
        # The early return leaves the (empty) transaction to the context manager's
        # ``COMMIT`` rather than to nothing at all: an open transaction abandoned on
        # the shared connection poisons the next ``BEGIN`` for every later caller.
        where, params = self._seen() or ("1", [])
        with self._transaction(f"delete memory {record_id!r}") as conn:
            # Withholding, a row the sight does not see is one this store does not hold,
            # and its delete answers ``False`` (ADR-0383 §7:5, §8:2).
            row = conn.execute(
                f"SELECT rowid FROM records WHERE id = ? AND {where}",  # noqa: S608 — module text; values bound
                (record_id, *params),
            ).fetchone()
            if row is None:
                return False
            rowid = row[0]
            conn.execute("DELETE FROM vec_records WHERE rowid = ?", (rowid,))
            self._drop_labels(conn, (rowid,))
            conn.execute("DELETE FROM records WHERE rowid = ?", (rowid,))
        return True

    async def clear(self) -> int:
        """Delete every record in this store, returning the number removed.

        Every recorded walk position goes with the records, in the same
        transaction (ADR-0114 §4).
        """
        async with self._lock:
            return await _run_to_completion(self._clear_sync)

    def _clear_sync(self) -> int:
        # The count is read under the write lock, so the number returned is the
        # number this call actually removed rather than one another process
        # changed between the count and the deletion (#526).
        seen = self._seen()
        if seen is not None:
            return self._clear_held_sync(*seen)
        with self._transaction("clear the memory store") as conn:
            (count,) = conn.execute("SELECT COUNT(*) FROM records").fetchone()
            conn.execute("DELETE FROM vec_records")
            conn.execute("DELETE FROM vec_situation_labels")
            conn.execute("DELETE FROM situation_labels")
            conn.execute("DELETE FROM records")
            # Discarded with the records rather than left to be detected later: a
            # position naming rows this call removed is exactly the cursor-disagrees
            # -with-store state ADR-0111 §7 has to handle, and not creating it is
            # better than handling it.
            conn.execute("DELETE FROM walk_positions")
            # `DELETE FROM records` does **not** clear `sqlite_sequence` — SQLite's
            # truncate optimisation leaves the high-water mark standing — and that
            # is load-bearing rather than incidental (ADR-0114 §4). A walker holding
            # a chunk's position across this call will advance to a position just
            # discarded, and nothing compares against it because the walk now has
            # none; that is harmless only because every record added afterwards is
            # issued a key above it. Were the sequence reset, that stale position
            # would sit *above* live records no walk would ever read again.
        return int(count)

    def _clear_held_sync(self, where: str, params: Sequence[object]) -> int:
        """Clear only the rows a withholding bound store holds (ADR-0383 §7:2).

        The rows its sight sees go, with their vectors and labels, and every walk
        position goes as an unbound ``clear`` discards them (ADR-0114 §4): positions are
        the store's, not a sight's. ``sqlite_sequence`` stands, as it always does.
        """
        with self._transaction("clear the memory store's held records") as conn:
            rowids = [
                int(row[0])
                for row in conn.execute(
                    f"SELECT rowid FROM records WHERE {where}",  # noqa: S608 — module text; values bound
                    list(params),
                )
            ]
            conn.executemany("DELETE FROM vec_records WHERE rowid = ?", [(r,) for r in rowids])
            self._drop_labels(conn, rowids)
            conn.executemany("DELETE FROM records WHERE rowid = ?", [(r,) for r in rowids])
            conn.execute("DELETE FROM walk_positions")
        return len(rowids)

    async def export(self) -> list[MemoryRecord]:
        """Return a snapshot of every retained (non-expired) record.

        Includes records whose validity window is closed — a superseded belief is
        data the store still holds, so a data-rights export keeps it (ADR-0045 §6,
        amending ADR-0007 §3); only *expired* records are excluded.

        Raises:
            MemoryStoreError: If the store cannot be read or a stored record is
                corrupt.
        """
        async with self._lock:
            rows = await _run_to_completion(self._export_sync, self._now_micros())
        found = [self._decoded_at(data, revision) for data, revision in rows]
        self._counted("export", found)
        return found

    def _export_sync(self, now: int) -> list[tuple[str, int]]:
        where, params = self._seen() or ("1", [])
        try:
            rows = self._conn.execute(
                "SELECT data, revision FROM records "  # noqa: S608 — module text; values bound
                f"WHERE (expires_at IS NULL OR expires_at > ?) AND {where} ORDER BY rowid",
                (now, *params),
            ).fetchall()
        except sqlite3.Error as exc:
            msg = f"failed to export memories: {exc}"
            raise MemoryStoreError(msg) from exc
        return [_stored_row(row) for row in rows]

    async def purge_expired(self) -> int:
        """Physically remove expired records, returning the number removed."""
        async with self._lock:
            return await _run_to_completion(self._purge_expired_sync, self._now_micros())

    def _purge_expired_sync(self, now: int) -> int:
        where, params = self._seen() or ("1", [])
        with self._transaction("purge expired memories") as conn:
            rowids = [
                row[0]
                for row in conn.execute(
                    "SELECT rowid FROM records "  # noqa: S608 — module text; values bound
                    f"WHERE expires_at IS NOT NULL AND expires_at <= ? AND {where}",
                    (now, *params),
                )
            ]
            if not rowids:
                # As in `_delete_sync`: the early return commits the empty
                # transaction rather than abandoning it on the shared connection.
                return 0
            conn.executemany("DELETE FROM vec_records WHERE rowid = ?", [(r,) for r in rowids])
            self._drop_labels(conn, rowids)
            conn.executemany("DELETE FROM records WHERE rowid = ?", [(r,) for r in rowids])
        return len(rowids)

    def close(self) -> None:
        """Close the underlying database connection."""
        self._conn.close()
