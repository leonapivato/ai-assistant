"""A canonical in-memory :class:`~ai_assistant.core.protocols.MemoryStore` fake.

The shared test double for the ``MemoryStore`` contract, so a subsystem that
depends on memory (planning, orchestration, ...) can test against a real,
contract-correct store *without importing the memory subsystem's internals*
(CLAUDE.md golden rule 1). It is deliberately minimal — a dict with naive lexical
retrieval — and lives in ``ai_assistant.testing`` so it is importable from any
test while staying out of production code paths (``lint-imports`` forbids
production modules from importing it).

It honours the full contract, including read-time retention: a record past its
``expires_at`` is hidden from ``get``/``search`` (ADR-0007). It is intentionally
neither persistent nor semantic; for those, use ``SqliteMemoryStore``. Its
retrieval rules are not part of the contract — only the behaviour asserted by the
shared ``MemoryStore`` conformance suite is.

Its reads *and* its writes go through a
:class:`~ai_assistant.testing.cancellation.SuspendableResource` so it is a real
subject for the cancellation clause ``core.protocols`` states (ADR-0060), rather
than an implementation the obligation cannot reach. A dict needs no serialising,
so this buys the fake nothing on its own — what it buys is that the shared suite's
cancellation case runs against the canonical fake and not only against the
``sqlite3`` stores that already got the invariant right once. The reads are in
because ``SqliteMemoryStore`` serialises them through the same connection lock its
writes take, so every one of them is its own place the resource can be handed over
early (#397); modelling only the writes would have left that half of the matrix
proved by a single implementation.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.episode_encoding import (
    check_detail,
    check_list,
    detail_of,
    encode_cursor,
    episode_extends,
    position_of,
    summary_of,
)
from ai_assistant.core.errors import (
    MemoryStoreConflictError,
    MemoryStoreError,
    MemoryStoreStaleError,
)
from ai_assistant.core.types import (
    ChannelEpisode,
    ChannelEpisodeId,
    ChannelEpisodePage,
    ChannelIdentity,
    EpisodeChunk,
    EpisodeCursor,
    EpisodePage,
    EpisodicMemory,
    Memory,
    MemoryKind,
    MemorySearchResult,
    MemoryWriteMode,
    NonBlankEncodableText,
    ProcessingStatus,
    RecordChunk,
    SightMode,
    WalkPosition,
    home_may_be_written,
    names_person,
    people_set_may_be_written,
    record_band,
    record_people_sets,
    record_transaction_time,
    said_kept,
    said_may_be_written,
)
from ai_assistant.testing._home_guard import (
    episode_address,
    named_records,
    refuse_crossing_names,
    refuse_home_change,
    refuse_unresolved_names,
)
from ai_assistant.testing._sight import count_records, made_by
from ai_assistant.testing.cancellation import SuspendableResource

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.types import (
        BeliefBand,
        MemoryRecord,
        MemoryWrite,
        RecordHome,
        Sight,
    )
    from ai_assistant.testing.cancellation import LoopSuspension, ResourceLog

#: One past the largest value ``list_beliefs`` accepts for ``limit``/``offset``
#: (ADR-0073 §2). The fake enforces the real stores' range: a fake looser than the
#: contract would certify consumers a real store rejects (ADR-0026 §7).
_PAGE_BOUND = 2**63


def _refuse_home(record: MemoryRecord) -> None:
    """Refuse a write of ``record`` whose home or people no write may carry.

    Its home by ADR-0383 §2:3 and §4:7, and every people set it carries, its score
    and an episode's inputs' labels, floor and mark, by ADR-0393 §2:3.

    Raises:
        MemoryStoreError: If :func:`~ai_assistant.core.types.home_may_be_written` does
            not allow the record's home, or
            :func:`~ai_assistant.core.types.people_set_may_be_written` one of its sets.
    """
    # Its scores are judged first, so a score no write may store, one naming two persons
    # among them, is refused as such before anything reads a value derived from it
    # (ADR-0417 §10:1): its home is not derived from such a score (§9's note).
    if not said_may_be_written(record):
        msg = "a record carries a say or a level no write may carry (ADR-0395 §2:5, §3:3)"
        raise MemoryStoreError(msg)
    if not home_may_be_written(record.home):
        msg = f"a {record.home.kind} home is one no write may carry (ADR-0383 §2:3)"
        raise MemoryStoreError(msg)
    if not all(people_set_may_be_written(one) for one in record_people_sets(record)):
        msg = "a record names a set of people no write may carry (ADR-0393 §2:3)"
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

    Duplicated from the two stores rather than shared: ``ai_assistant.testing`` may
    not import a subsystem (golden rule 1), and ADR-0073 adds nothing to ``core``.

    Raises:
        ValueError: If either value is negative or beyond the signed 64-bit range.
    """
    for name, value in (("limit", limit), ("offset", offset)):
        if not 0 <= value < _PAGE_BOUND:
            msg = f"{name} must be in [0, 2**63), got {value}"
            raise ValueError(msg)


# --- the channel reads' checks (ADR-0283 §3) ---------------------------------
# Duplicated from ``ai_assistant.memory._channel_reads`` for ``_check_page_bounds``'s
# reason: ``ai_assistant.testing`` may not import a subsystem (golden rule 1). The
# shared suite runs the same cases against all three stores.

#: The largest page either channel read serves (ADR-0283 §3:2).
_MAX_CHANNEL_PAGE: Final = 1000


def _check_channel_page(after: object, limit: object) -> None:
    """Refuse a channel read's ``after`` or ``limit`` before any I/O (ADR-0283 §3:2).

    Raises:
        ValueError: ``limit`` is not a strict integer in ``[1, 1000]``, or ``after``
            is neither ``None`` nor a strict positive integer.
    """
    if type(limit) is not int or not 1 <= limit <= _MAX_CHANNEL_PAGE:
        msg = f"a channel read's limit must be a strict integer in [1, {_MAX_CHANNEL_PAGE}]"
        raise ValueError(msg)
    if after is not None and (type(after) is not int or after < 1):
        msg = "a channel read's after must be None or a strict positive integer"
        raise ValueError(msg)


def _channel_of(record: MemoryRecord) -> ChannelIdentity | None:
    """The channel ``record`` is on — its processing record's ``trigger.channel``."""
    if not isinstance(record, EpisodicMemory) or record.processing_record is None:
        return None
    return record.processing_record.trigger.channel


def _is_open(record: MemoryRecord) -> bool:
    """Whether ``record`` is an open episode: its processing record is open (ADR-0286 §1)."""
    return (
        isinstance(record, EpisodicMemory)
        and record.processing_record is not None
        and record.processing_record.is_open
    )


# --- the walk surface's checks and its opaque token (ADR-0114) ---------------
# Duplicated from ``ai_assistant.memory._walk`` for ``_check_page_bounds``'s
# reason and no other: ``ai_assistant.testing`` may not import a subsystem
# (golden rule 1). A fake looser than the contract would certify consumers a real
# store rejects (ADR-0026 §7), so these enforce exactly the real stores' rules,
# and the shared suite runs the same cases against all three.

#: The validator :data:`NonBlankEncodableText` applies, run explicitly on entry:
#: these aliases are pydantic ``Annotated`` validators and Python runs nothing for
#: an ordinary method call (ADR-0114 §5).
_WALK_NAME: Final = TypeAdapter[str](NonBlankEncodableText)


def _check_walk_name(walk: str) -> None:
    r"""Refuse a walk name that is empty, whitespace-only or unencodable.

    Never normalised: two names differing only in case or spacing are two walks
    (ADR-0114 §5). Checked here rather than left to the annotation because
    ``walk_records("\ud800", …)`` is an ordinary Python call, and a fake that
    accepted one would certify a consumer SQLite refuses at bind time.

    Raises:
        ValueError: If ``walk`` is not non-blank encodable text.
    """
    try:
        _WALK_NAME.validate_python(walk)
    except ValidationError as exc:
        msg = f"walk name must be non-blank encodable text, got {walk!r}"
        raise ValueError(msg) from exc


def _check_walk_limit(limit: int) -> None:
    """Refuse a chunk limit that is not exactly an ``int`` in ``[1, 2**63)``.

    ``bool`` is refused with the rest and is the case that matters most: it is an
    ``int`` subclass, so ``True`` satisfies every range comparison and would
    quietly become a one-record chunk. Zero is refused rather than answering with
    an empty page as ``list_beliefs`` does, because a chunk that examines nothing
    carries no position and an absent position *means the walk is exhausted*
    (ADR-0114 §6).

    Raises:
        ValueError: If ``limit`` is not exactly an ``int``, or is out of range.
    """
    if type(limit) is not int:
        msg = f"limit must be exactly an int, got {type(limit).__name__}: {limit!r}"
        raise ValueError(msg)
    if not 1 <= limit < _PAGE_BOUND:
        msg = f"limit must be in [1, 2**63), got {limit}"
        raise ValueError(msg)


def _resume_key(recorded: str | None, *, walk: str, issued_through: int) -> int | None:
    """Read a recorded position back, restarting the walk on anything unusable.

    Absent, unreadable, malformed, bound to another walk, or above every key this
    store has ever issued all mean the same thing: discard and restart from the
    first record, never raise (ADR-0114 §4, ADR-0111 §7).

    ``None`` is "no recorded position" and **no integer stands in for it**: ADR-0114
    §4 refuses a sentinel because a legacy ``rowid`` can be negative, so a walk that
    began at ``0`` would silently skip every record at or below it. What is stored
    is the token rather than the bare key, so a value this build refuses once it
    refuses for good — a raw number would be ignored while it sat above the
    high-water mark and become authoritative once inserts raised that mark past it.
    """
    if recorded is None:
        return None
    try:
        key = _read_position(walk, WalkPosition(token=recorded))
    except ValueError:
        return None
    return None if key > issued_through else key


def _mint_position(walk: str, key: int) -> WalkPosition:
    """Encode ``key`` as a position bound to ``walk``.

    JSON rather than a delimiter join, so a walk name containing the delimiter
    cannot make one walk's position parse as another's.
    """
    return WalkPosition(token=json.dumps({"w": walk, "k": key}, ensure_ascii=False))


def _read_position(walk: str, position: object) -> int:
    """Decode ``position``'s order key, refusing anything not this walk's.

    Validates the argument before reading any field:
    ``WalkPosition.model_construct(token=…)`` builds an instance without running
    the model's validator, so a malformed token — or none at all — reaches here
    with the declared type satisfied, and reading ``position.token`` first would
    raise ``AttributeError``, which ADR-0114 §6a makes a breach rather than a
    variant. General over malformation and stopping exactly there: a well-formed
    token naming the right walk that no chunk read issued stays undetected by
    design (ADR-0114 §2).

    Raises:
        ValueError: If ``position`` is not a
            :class:`~ai_assistant.core.types.WalkPosition`, carries no usable
            token, or is bound to a different walk.
    """
    if not isinstance(position, WalkPosition):
        msg = f"position must be a WalkPosition, got {type(position).__name__}"
        raise ValueError(msg)
    token = getattr(position, "token", None)
    if not isinstance(token, str):
        msg = "position carries no token"
        raise ValueError(msg)
    try:
        decoded = json.loads(token)
    except ValueError as exc:
        msg = f"position token is malformed: {token!r}"
        raise ValueError(msg) from exc
    if not isinstance(decoded, dict) or type(decoded.get("k")) is not int:
        msg = f"position token is malformed: {token!r}"
        raise ValueError(msg)
    issued_for = decoded.get("w")
    if issued_for != walk:
        msg = f"position was issued for walk {issued_for!r}, not {walk!r}"
        raise ValueError(msg)
    return int(decoded["k"])


def _selects_nothing(*axes: frozenset[object] | None) -> bool:
    """Whether any applied sequence axis is **empty**, and so selects nothing.

    ADR-0113 §3's convention: ``None`` means the axis is not applied and an empty
    sequence selects nothing. Answered here rather than by an empty ``in`` test per axis so that
    every axis gets the same answer — leaving it to be inherited is how one
    implementation comes to read ``()`` as "no filter", the opposite outcome.

    A read this returns ``True`` for matches nothing **by construction**, so its
    result is empty and ``capped`` is ``False`` and never ``True`` (ADR-0128 §2).

    Args:
        axes: The materialised axes, ``None`` where the axis is not applied.

    Returns:
        Whether at least one applied axis is empty.
    """
    return any(axis is not None and not axis for axis in axes)


def _newest_revision_first(records: list[MemoryRecord]) -> list[MemoryRecord]:
    """ADR-0073 §2's total order: transaction time descending, ``id`` ascending.

    Two passes over a stable sort rather than one composite key, because the two
    halves run in opposite directions and ``datetime`` has no negation.
    """
    by_id = sorted(records, key=lambda record: record.id)
    return sorted(by_id, key=record_transaction_time, reverse=True)


@dataclass(slots=True)
class _Issued:
    """The fake's two never-reissued counters, held apart so a bound fake shares them.

    A fake bound to a sight is a copy sharing every piece of its state by reference
    (:meth:`FakeMemoryStore.bound`); a counter held as a plain ``int`` would be copied
    by value and issue one key or revision twice.
    """

    keys: int = 0
    revisions: int = 0


class FakeMemoryStore:
    """A non-persistent ``MemoryStore`` test double backed by a dict.

    Structurally implements
    :class:`~ai_assistant.core.protocols.MemoryStore`. Records are keyed by id;
    adding a record whose id already exists overwrites it. Beyond the contract it
    can be configured to fail its reads, so a consumer's retrieval-degradation path
    is testable without hand-rolling a raising subclass (issue #105); only the
    behaviour pinned by the shared ``MemoryStore`` conformance suite is part of the
    contract.

    **A fake bound to a sight** (ADR-0383 §7) is a copy of this one sharing its
    records, keys, counters, walk positions and modelled resource by reference, with
    the sight set, as the memory stores' are.
    """

    def __init__(
        self,
        *,
        now: Clock = _utcnow,
        failure: str | None = None,
        sight_mode: SightMode = SightMode.COUNT,
    ) -> None:
        """Create an empty store.

        Args:
            now: Clock used to decide whether a record has expired; injectable for
                deterministic tests. Defaults to the UTC wall clock. Guarded by
                :func:`~ai_assistant.core.clock.checked_clock`, exactly as the
                real stores are: a fake looser than the contract would certify
                consumers the real implementation rejects (ADR-0026 §7).
            failure: If given, every read that reaches the stored records raises
                ``MemoryStoreError`` with this message instead of answering. It lets
                a consumer exercise the retrieval-failure path ADR-0022 §3 documents
                — a turn that loses memory degrades and says so — against the shared
                fake rather than a bespoke raising subclass (issue #105).

                A message rather than an exception instance: an instance
                parameter would make it possible to configure the canonical fake
                to raise outside the contract, and one stored instance re-raised
                would accumulate a
                traceback across calls. Every call raises a fresh instance.

                **It models the backing being unavailable, so it bites exactly where
                the fake touches its records** — inside the modelled resource,
                *after* the argument checks and after any short-circuit that reads
                nothing (``search`` with an empty query or a non-positive ``limit``,
                ``get_many`` or ``get_history`` with no ids, ``list_beliefs`` with
                ``limit=0``). An
                argument the store would refuse anyway is the caller's mistake
                whether or not the backing answers, and a fake that failed a call the
                real store never makes would certify a consumer against fiction
                (ADR-0026 §7).

                **The writes and :meth:`export` are deliberately unaffected.** The
                writes because the parameter names a broken *retrieval* path, and a
                test still has to seed the store it is breaking. ``export`` because
                it is how a test reads the fake's state back: what a degradation path
                owes is that the consumer carried on *and wrote nothing*, and a
                failure that closed the inspection window would make the second half
                unprovable. It is ADR-0007's data-rights snapshot rather than a retrieval,
                which is the same distinction from the other side.
            sight_mode: Whether a fake bound to a sight withholds or only counts
                (ADR-0383 §7:10), fixed here for every binding of this fake.
        """
        self._records: dict[str, MemoryRecord] = {}
        self._clock = checked_clock(now, owner="FakeMemoryStore")
        self._sight_mode = sight_mode
        self._sight: Sight | None = None
        self._failure = failure
        self._resource = SuspendableResource()
        # The walk's never-reissued order key (ADR-0114 §1). `_issued.keys` only ever
        # rises: `delete`, `purge_expired` and `clear` drop entries from `_keys`
        # and none of them touches it, so a number a removed record held is never
        # handed to a later one and an exhausted walk cannot skip that record.
        # Positions are recorded as text, as the real stores record them, so "a
        # position this build cannot use" is one shape across all three.
        self._keys: dict[str, int] = {}
        self._issued = _Issued()
        # The concurrency token's issuer (ADR-0219 §1), on the same footing: it only
        # ever rises, no removal touches it, and `clear` explicitly leaves it — an
        # issuer reset by a bulk erase would reissue every stamp it had handed out,
        # which is the ABA hole the never-reissued clause closes. Counting is the
        # mechanism; §1 forbids any caller reading order or difference off it.
        self._walks: dict[str, str] = {}

    def suspend_next_operation(self) -> LoopSuspension:
        """Hold the next call that enters the modelled resource open inside it.

        The hook ``MemoryStoreContract``'s cancellation case takes (ADR-0060 §3),
        and its input-observation cases with it (ADR-0065 §3), since the fake
        enters the modelled resource at exactly the boundary both clauses turn on:
        every method takes its one observation of its arguments on its first
        executed lines and only then enters. Test-only, and not part of the
        ``MemoryStore`` contract: the Protocol deliberately grows no affordance for
        this, so the suite asks the *subject* it was handed rather than the seam
        every consumer depends on.

        Named for an *operation* rather than a write because the reads enter too
        (#397). It holds whichever call arrives next, so a suite arms it after its
        preconditions have run.

        Returns:
            The handle to wait on and release.
        """
        return self._resource.suspend_next()

    @property
    def resource_log(self) -> ResourceLog:
        """When each call was inside the modelled resource (ADR-0060's case reads it)."""
        return self._resource.log

    def _refuse_read(self) -> None:
        """Raise the configured retrieval failure, if one was configured.

        Called on the first line inside the modelled resource by every read that
        reaches the records, so a call against a broken backing is entered and
        *then* fails: it really did reach the store, and ``resource_log`` records
        that it did.

        Raises:
            MemoryStoreError: Carrying the ``failure`` message passed at
                construction, if one was given. A fresh instance per call.
        """
        if self._failure is not None:
            raise MemoryStoreError(self._failure)

    def _now_utc(self) -> datetime:
        """The guarded clock's reading, as the error the real store raises.

        ``MemoryStoreError``, not the raw ``ValueError`` ``core`` raises: a fake
        that leaked it would certify a consumer's error handling against
        behaviour it will never meet in production (ADR-0026 §4).

        Raises:
            MemoryStoreError: If the injected clock's reading is not a conforming
                one — naive, indeterminate, or outside the localizable range.
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise MemoryStoreError(str(exc)) from exc

    @staticmethod
    def _is_expired(record: MemoryRecord, now: datetime) -> bool:
        return record.expires_at is not None and record.expires_at <= now

    def _is_readable(self, record: MemoryRecord, now: datetime) -> bool:
        """Whether a record may be returned by ``get``/``search`` at ``now``.

        Both read-time filters: not expired (ADR-0007) and live at now — the
        validity window's ``live_at`` predicate, both ends (ADR-0045 §6). ``now``
        is captured **once per read operation** and passed in, so every record in
        one ``search`` is judged against a single instant, matching the persistent
        store. ``export`` deliberately does not use this: it keeps window-closed
        records.
        """
        return not self._is_expired(record, now) and record.validity.live_at(now)

    def bound(self, sight: Sight) -> FakeMemoryStore:
        """This fake, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing every piece of this fake's state by reference — the
        records, their keys, the two counters, the walk positions and the modelled
        resource — with the sight set: the meet of the one it was already bound to,
        where it was (§6:6).

        The mode it answers in is :meth:`~ai_assistant.core.types.Sight.answered_in`'s:
        withholding for the owner's sight whatever mode this store was built in, with no
        count event (ADR-0385 §3:5), and the mode it was built in for every other.

        Raises:
            ValueError: If this fake is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        view._sight_mode = view._sight.answered_in(self._sight_mode)
        return view

    def _holds(self, record: MemoryRecord) -> bool:
        """Whether this fake, as bound, holds ``record`` (ADR-0383 §7:2 to §7:4).

        Every record, unbound or bound in the counting mode; otherwise the records its
        sight sees, by the one predicate (§7:3), its activation's episode included.
        """
        if self._sight is None or self._sight_mode is SightMode.COUNT:
            return True
        return self._sight.sees(record.home, made_by=made_by(record))

    def _counted(self, member: str, records: Iterable[MemoryRecord]) -> None:
        """Write §11:1's count of one read, where this fake is bound and only counts."""
        if self._sight is not None and self._sight_mode is SightMode.COUNT:
            count_records(self._sight, member, records)

    def _refuse_unresolved(self, records: Sequence[MemoryRecord]) -> None:
        """Refuse a write adding a name that resolves to no record this fake holds.

        ADR-0388 §2:1 to §2:3 and §2:5, judged only where this fake is bound and
        withholds, over the state before the write, as the memory stores judge it. Unbound,
        or bound in the counting mode, nothing is judged here (§1:2).

        Raises:
            UnresolvedEvidenceError: A record adds a name that does not resolve.
        """
        sight = self._sight
        if sight is None or self._sight_mode is SightMode.COUNT:
            return
        written = {record.id for record in records}

        def resolves(name: str) -> bool:
            stored = self._records.get(name)
            return name in written or (stored is not None and self._holds(stored))

        refuse_unresolved_names(
            records,
            resolves=resolves,
            carried=self._carried,
            own_episode=None if sight.activation is None else episode_address(sight.activation),
        )

    def _carried(self, names: frozenset[str]) -> frozenset[str]:
        """Of ``names``, those a record this fake holds already carries (ADR-0388 §2:2)."""
        found: set[str] = set()
        for stored in self._records.values():
            if self._holds(stored):
                found |= named_records(stored) & names
                if len(found) == len(names):
                    break
        return frozenset(found)

    def _refuse_unheld(
        self, record_id: str, mode: MemoryWriteMode, expected: int | None = None
    ) -> None:
        """Refuse a write that would change a stored record this fake does not hold.

        ADR-0383 §7:5, as a write to one the fake does not hold: an ``IF_UNCHANGED``
        with the refusal a record never written gets, and an upsert as an id already
        taken. An ``INSERT_IF_ABSENT``'s collision is a write's own check (§7:11).

        Raises:
            MemoryStoreStaleError: An ``IF_UNCHANGED`` names a record not held.
            MemoryStoreConflictError: An upsert names a record not held.
        """
        stored = self._records.get(record_id)
        if stored is None or self._holds(stored) or mode is MemoryWriteMode.INSERT_IF_ABSENT:
            return
        if mode is MemoryWriteMode.IF_UNCHANGED:
            raise MemoryStoreStaleError(_never_stored(record_id, expected))
        msg = f"cannot write {record_id!r}: the id names a record this store does not hold"
        raise MemoryStoreConflictError(msg)

    async def add(self, record: MemoryRecord) -> str:
        """Persist ``record`` (overwriting any existing same id) and return its id.

        Stores a deep copy, so a caller mutating the record after ``add`` cannot
        reach into stored state — matching the isolation the persistent store gets
        for free by serialising to the database.

        The copy is taken on the coroutine's **first executed line**, before the
        first ``await``, and nothing downstream reads ``record`` again — the
        returned id included (``core.protocols``' input clause, ADR-0065). The
        copy was already here for post-call isolation; taking it before the
        resource is what closes the *mid-call* window too, so the id returned and
        the row it names can never come from two different versions of one record
        — the shape ``SqliteMemoryStore.add`` snapshots for (ADR-0056).

        **The cross-kind refusal is judged inside the resource**, from the snapshot
        (ADR-0108 §4). Reading stored state is what the persistent store does under
        its connection lock, so a fake judging it outside would certify a consumer
        against a check the production store cannot make there.

        **A home no write may carry is refused** (ADR-0383 §2:3, §4:7), from the
        snapshot and before anything is written, as the persistent store refuses it. So,
        inside the resource, is a write changing a stored record's home (§4:6), and a
        record naming a stored record of another home (§4:7).

        Raises:
            MemoryStoreError: ``record.id`` names a stored record of a different
                ``kind`` (ADR-0108 §4), or the record carries a home
                :func:`~ai_assistant.core.types.home_may_be_written` does not allow.
                Nothing is written.
            CrossHomeWriteError: ``record.id`` names a stored record of another home
                (ADR-0383 §4:6), or the record names a record of another home this store
                holds, as a lineage or an evidence pointer (§4:7). Nothing is written.
            UnresolvedEvidenceError: Bound and withholding, the record adds a name that
                resolves to no record this fake holds (ADR-0388 §2:1). Nothing is written.
        """
        snapshot = record.model_copy(deep=True)
        _refuse_home(snapshot)
        async with self._resource.held():
            self._refuse_unheld(snapshot.id, MemoryWriteMode.UPSERT)
            self._refuse_cross_kind(snapshot)
            refuse_crossing_names([snapshot], self._home_after({snapshot.id: snapshot}))
            self._refuse_unresolved([snapshot])
            self._records[snapshot.id] = self._stamped(snapshot)
            self._issue_key(snapshot.id)
        return snapshot.id

    def _stamped(self, snapshot: MemoryRecord) -> MemoryRecord:
        """The already-detached snapshot, carrying a freshly issued ``revision``.

        ADR-0219 §1's assignment rule on every door that stores a row: the submitted
        value is discarded rather than persisted, and the stamp written is one this
        store has never issued and will never issue again — whatever id it is stored
        at and whatever was stored there before. A fake that resumed a per-id count
        after a delete would certify a consumer against an ABA hole the shipped
        store does not have (ADR-0026 §7).
        """
        self._issued.revisions += 1
        return snapshot.model_copy(update={"revision": self._issued.revisions})

    def _refuse_cross_kind(self, record: MemoryRecord) -> None:
        """Refuse an upsert landing on a stored record of a different kind.

        ADR-0108 §4's backstop, on **both** upsert-capable doors — so a consumer
        certified against this fake meets the same refusal the shipped store makes,
        which is the whole reason the fake is canonical (ADR-0026 §4). Presence is
        physical, matching ``INSERT_IF_ABSENT``: an expired or window-closed record
        still occupies its id and still collides.

        A plain ``MemoryStoreError`` and deliberately not
        ``MemoryStoreConflictError``, whose documented remedy is "re-mint and
        retry" — which does not answer a caller that asked to overwrite something
        of a kind it did not expect (ADR-0108 §4, on ADR-0081 §3's reasoning).

        **The episode guard rides the same check** (ADR-0286 §12:2-§12:4): a write
        changing a stored episode's processing record or ``outcome`` is refused
        unless the stored record is open and ``episode_extends`` holds of the two, and
        a write changing or dropping a channel already written is refused, while one
        giving a channel to an episode stored on none is admitted.

        Raises:
            MemoryStoreError: ``record.id`` names a stored record of a different
                ``kind``, the write changes a stored episode's processing record or
                response other than by extending an open one, or it changes or drops
                the channel the stored episode is on (ADR-0283 §1, ADR-0286 §12).
            CrossHomeWriteError: ``record.id`` names a stored record of another home
                (ADR-0383 §4:6).
        """
        stored = self._records.get(record.id)
        if (
            isinstance(stored, EpisodicMemory)
            and stored.processing_record is not None
            and (
                not isinstance(record, EpisodicMemory)
                or record.processing_record != stored.processing_record
                or record.outcome != stored.outcome
            )
            and not (isinstance(record, EpisodicMemory) and episode_extends(stored, record))
        ):
            msg = "recorded processing and response are immutable unless extending an open episode"
            raise MemoryStoreError(msg)
        if stored is not None and not said_kept(stored, record):
            # ADR-0395 §3:5: no write takes anyone out of a say or raises a level.
            msg = "a write never takes anyone out of a record's say or raises its level"
            raise MemoryStoreError(msg)
        if stored is not None and stored.kind != record.kind:
            msg = (
                f"cannot write {record.id!r} as a {record.kind} record: "
                f"a {stored.kind} record is already stored under that id"
            )
            raise MemoryStoreError(msg)
        if stored is not None and _channel_of(stored) not in (None, _channel_of(record)):
            msg = "an episode's channel is immutable: once written, it never changes"
            raise MemoryStoreError(msg)
        if stored is not None:
            refuse_home_change(stored, record)

    def _home_after(
        self, written: Mapping[str, MemoryRecord]
    ) -> Callable[[str], RecordHome | None]:
        """The home each id would hold once ``written`` is stored (ADR-0383 §4:7).

        From ``written`` where it writes the id, and otherwise from the records stored,
        whatever their expiry or window, as the persistent store reads them. Bound and
        withholding, only from the records this fake holds (ADR-0388 §2:3).
        """

        def home_of(name: str) -> RecordHome | None:
            found = written.get(name)
            if found is None:
                found = self._records.get(name)
                if found is not None and not self._holds(found):
                    found = None
            return None if found is None else found.home

        return home_of

    async def write_atomic(self, writes: Sequence[MemoryWrite]) -> Sequence[str]:
        """Apply every write in one atomic unit — all commit, or none do.

        Emulates atomicity the same way the real in-memory store does, so the fake
        honours the contract the durable backend does: the batch is validated up
        front (no repeated id, no ``INSERT_IF_ABSENT`` collision, no cross-kind
        ``UPSERT``) and every mutation is staged, then applied only once every
        check has passed — a mid-batch failure mutates nothing (ADR-0046 §4).

        The whole batch — the caller's ``Sequence`` and each element's mutable
        record — is snapshotted on the **first executed line**, before the first
        ``await``, and every later step reads only that snapshot: the repeated-id
        check, the collision check, what is committed, and the ids returned
        (``core.protocols``' input clause, ADR-0065). A ``MemoryWrite`` being
        ``frozen`` is not a discharge — it holds a record that is not — and
        validating one observation while committing another is exactly how a
        batch passes its duplicate-id check and then writes an id twice
        (ADR-0046 §3). Mirrors ``SqliteMemoryStore.write_atomic``.

        An ``IF_UNCHANGED`` element is judged in that same validation pass, from the
        same snapshot and inside the resource (ADR-0219 §3): the comparison and the
        write are indivisible here because nothing can interleave with a synchronous
        body once the resource is held, which is the fake's counterpart of the
        durable store's ``BEGIN IMMEDIATE``.

        Raises:
            MemoryStoreConflictError: an ``INSERT_IF_ABSENT`` element's id names a
                stored record — physical presence, so an expired or window-closed
                row still collides (ADR-0046 §3). Nothing is written.
            MemoryStoreStaleError: an ``IF_UNCHANGED`` element's id names a stored
                row at a different ``revision``, or names no stored row at all
                (ADR-0219 §3). Nothing is written.
            MemoryStoreError: an ``UPSERT`` or ``IF_UNCHANGED`` element's id names a
                stored record of a different ``kind`` (ADR-0108 §4, ADR-0219 §4), the
                batch names the same id twice (ADR-0046 §3), or an element's record
                carries a home no write may carry (ADR-0383 §2:3, §4:7). Nothing is
                written.
            CrossHomeWriteError: an ``UPSERT`` or ``IF_UNCHANGED`` element's id names a
                stored record of another home (ADR-0383 §4:6), or the records the batch
                would leave name a record of another home this store holds, as a
                lineage or an evidence pointer, the batch's own records included (§4:7).
                Nothing is written.
            UnresolvedEvidenceError: Bound and withholding, a record the batch would
                leave adds a name that resolves neither to a record of the batch nor to
                one this fake holds (ADR-0388 §2:1). Nothing is written.
        """
        staged = [
            (write.record.model_copy(deep=True), write.mode, write.expected_revision)
            for write in writes
        ]
        ids = [record.id for record, _, _ in staged]
        if len(set(ids)) != len(ids):
            msg = "an atomic batch may not write the same id twice"
            raise MemoryStoreError(msg)
        for record, _, _ in staged:
            _refuse_home(record)
        async with self._resource.held():
            for record, mode, expected in staged:
                if mode is MemoryWriteMode.INSERT_IF_ABSENT and record.id in self._records:
                    msg = f"cannot insert {record.id!r}: a record with that id is already stored"
                    raise MemoryStoreConflictError(msg)
                self._refuse_unheld(record.id, mode, expected)
                if mode is MemoryWriteMode.IF_UNCHANGED:
                    self._refuse_stale(record.id, expected)
                # Only an UPSERT or an IF_UNCHANGED can reach a collision past the
                # check above, so this judges exactly the doors ADR-0108 §4 and
                # ADR-0219 §4 close. It runs in the validation pass, before anything
                # is committed, so the refusal mutates nothing.
                self._refuse_cross_kind(record)
            refuse_crossing_names(
                [record for record, _, _ in staged],
                self._home_after({record.id: record for record, _, _ in staged}),
            )
            self._refuse_unresolved([record for record, _, _ in staged])
            for record, _, _ in staged:
                self._records[record.id] = self._stamped(record)
                self._issue_key(record.id)
        return ids

    def _refuse_stale(self, record_id: str, expected: int | None) -> None:
        """Refuse a conditional write whose expectation this store does not meet.

        ADR-0219 §3, judged against the pre-batch state. Presence is *physical*, as
        at every other door: an expired or window-closed row is present and its
        revision is the one compared, which is what lets a window-close be
        conditional (§4). An absent id is the same refusal and not a different one —
        answering a deleted row with a silent no-op would hand the caller exactly the
        healthy result the lost-update race used to hand both writers.

        Raises:
            MemoryStoreStaleError: The id names no stored row, or names one at a
                different ``revision``.
        """
        stored = self._records.get(record_id)
        if stored is None:
            raise MemoryStoreStaleError(_never_stored(record_id, expected))
        if stored.revision != expected:
            msg = (
                f"cannot write {record_id!r} at revision {expected}: "
                f"the stored record is at revision {stored.revision}"
            )
            raise MemoryStoreStaleError(msg)

    def _issue_key(self, record_id: str) -> None:
        """Give a newly stored record its walk position, leaving an upsert's alone.

        An upsert keeps the key it already holds, which is what the persistent
        store's ``rowid`` does on the same path: a record revised in place stays
        where it is in the walk and is not revisited by a cursor that has passed
        it. That is ADR-0111 §2's named limit, and the three stores agree about it
        rather than one of them quietly re-queueing the record.
        """
        if record_id not in self._keys:
            self._issued.keys += 1
            self._keys[record_id] = self._issued.keys

    async def get(self, record_id: str) -> MemoryRecord | None:
        """Return the record with ``record_id``, or ``None`` if not readable.

        ``None`` when the record is absent, expired, or not live at now — a closed
        or not-yet-open validity window, both ends (ADR-0045 §6).

        Routed through the modelled resource like every other method: the
        ``sqlite3`` store answers this from under its connection lock, so it is one
        of the lock sites ADR-0060's clause binds (#397).

        Raises:
            MemoryStoreError: If the fake was constructed with a ``failure``, or the
                injected clock's reading is not a conforming one.
        """
        async with self._resource.held():
            record = self._live(record_id)
        self._counted("get", () if record is None else (record,))
        return record

    def _live(self, record_id: str) -> MemoryRecord | None:
        """The live record this fake holds at ``record_id``, a detached copy; else ``None``.

        Called inside the modelled resource.
        """
        self._refuse_read()
        record = self._records.get(record_id)
        if (
            record is None
            or not self._is_readable(record, self._now_utc())
            or not self._holds(record)
        ):
            return None
        # Deep copy so callers cannot mutate stored state — including nested fields
        # like provenance and validity — matching the persistent store (ADR-0007).
        return record.model_copy(deep=True)

    async def get_many(self, record_ids: Sequence[str]) -> Mapping[str, MemoryRecord]:
        """Return the readable records among ``record_ids``, keyed by id (ADR-0086 §6).

        One snapshot for the batch: ``record_ids`` is materialised on the first
        executed line — before the resource is entered, which is where ADR-0065
        puts the observation — and the clock is read **once**, so every id is
        judged against a single instant. A missing, expired or not-live id is an
        omission from the mapping, never an error and never a ``None`` value.

        Routed through the modelled resource like every other method, so the
        cancellation clause has a real subject here too (ADR-0060, #397).

        Raises:
            MemoryStoreError: If the fake was constructed with a ``failure``, or the
                injected clock's reading is not a conforming one. An empty
                ``record_ids`` is answered without reaching either.
        """
        wanted = dict.fromkeys(record_ids)
        if not wanted:
            # No round trip for an empty argument, so the fake reaches its modelled
            # resource exactly where the persistent store reaches its lock — a fake
            # that queued behind a held resource where the real store would not
            # would certify a consumer the real store never blocks (ADR-0026 §7).
            self._counted("get_many", ())  # a read that answered, counted (§11:1)
            return {}
        async with self._resource.held():
            self._refuse_read()
            now = self._now_utc()
            found = {
                record_id: record.model_copy(deep=True)
                for record_id in wanted
                if (record := self._records.get(record_id)) is not None
                and self._is_readable(record, now)
                and self._holds(record)
            }
        self._counted("get_many", found.values())
        return found

    async def get_history(self, record_ids: Sequence[str]) -> Mapping[str, Memory]:
        """Return the memories held at ``record_ids``, whatever their status (ADR-0342 §2).

        :meth:`export`'s predicate over the named ids — not past ``expires_at`` —
        with episodes left out, so it answers what ``export`` would carry at each id
        and never consults the validity window (ADR-0342 §3:1). One snapshot, as
        :meth:`get_many` takes it: ``record_ids`` is materialised on the first
        executed line, before the resource is entered (ADR-0065), and the clock is
        read once inside it.

        Unlike :meth:`export`, it is a read that reaches the stored records, so a
        configured ``failure`` bites here as it does in :meth:`get_many`.

        Raises:
            MemoryStoreError: If the fake was constructed with a ``failure``, or the
                injected clock's reading is not a conforming one. An empty
                ``record_ids`` is answered without reaching either.
        """
        wanted = dict.fromkeys(record_ids)
        if not wanted:
            # No round trip for an empty argument, matching the persistent store
            # and `get_many` (ADR-0026 §7).
            self._counted("get_history", ())  # a read that answered, counted (§11:1)
            return {}
        async with self._resource.held():
            self._refuse_read()
            now = self._now_utc()
            found = {
                record_id: record.model_copy(deep=True)
                for record_id in wanted
                if isinstance(record := self._records.get(record_id), Memory)
                and not self._is_expired(record, now)
                and self._holds(record)
            }
        self._counted("get_history", found.values())
        return found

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
        """Return live records matching ``query`` by lexical overlap, best first.

        Relevance is the fraction of query terms that appear as substrings of a
        record's content. Non-matching records, expired records, records not live
        at now (a closed or not-yet-open validity window, both ends — ADR-0045
        §6), an empty query, and a non-positive ``limit`` all yield nothing.

        **Every eligibility predicate binds before the cut** (ADR-0128 §1), which
        this store gets for free: it scores every live record and truncates once, at
        the end, so every predicate below is already upstream of the ``[:limit]``
        and there is no candidate budget an ineligible record could spend.
        ``SqliteMemoryStore`` is where the clause costs something, and the shared
        suite proves it of both.

        **``capped`` is always ``False``** (ADR-0128 §2). The fake has no KNN and so
        no candidate ceiling — nothing but ``limit`` can shorten a result, so every
        short result is the whole eligible set and is certified as such. That is not
        a simplification the fake takes: ``True`` is unreachable here because the
        input that produces it is unconstructable, which is why the shared suite
        **skips** the two ceiling cases against it rather than faking them. The case
        that bites lives in ``tests/memory/test_sqlite_store.py``.

        Every ``Sequence`` filter is materialised on the coroutine's **first
        executed lines**, as in ``list_beliefs`` below and for the same reason: it
        is the discharge ADR-0065 §3 names second — the caller's ``Sequence`` is
        observed once, before this method enters the modelled resource, and only
        the copy is read afterwards (#436). That ordering is
        what the suite's read-side input-observation cases turn on here, so the
        entry below must stay *after* every materialisation.

        Raises:
            MemoryStoreError: If the fake was constructed with a ``failure``, or the
                injected clock's reading is not a conforming one. A query with no
                terms, a non-positive ``limit``, or an axis selecting nothing is
                answered without reaching either.
        """
        wanted = None if kinds is None else frozenset(str(kind) for kind in kinds)
        wanted_bands = None if bands is None else frozenset(bands)
        query_terms = {term for term in query.lower().split() if term}
        if limit <= 0 or not query_terms or _selects_nothing(wanted, wanted_bands):
            self._counted("search", ())  # a read that answered, counted (§11:1)
            return MemorySearchResult(records=())
        async with self._resource.held():
            self._refuse_read()
            now = self._now_utc()  # one reading for the whole search, not one per record
            scored: list[MemoryRecord] = []
            for record in self._records.values():
                # An open episode never enters the ranking (ADR-0286 §6:1).
                if (
                    not self._is_readable(record, now)
                    or _is_open(record)
                    or not self._holds(record)
                    or (wanted is not None and record.kind not in wanted)
                ):
                    continue
                if wanted_bands is not None and record_band(record) not in wanted_bands:
                    continue
                if not names_person(record, person, as_subject=as_subject):
                    continue
                content = record.content.lower()
                hits = sum(1 for term in query_terms if term in content)
                if hits:
                    scored.append(
                        record.model_copy(update={"relevance": hits / len(query_terms)}, deep=True)
                    )
        scored.sort(key=lambda record: record.relevance or 0.0, reverse=True)
        found = MemorySearchResult(records=tuple(scored[:limit]))
        self._counted("search", found.records)
        return found

    async def episodes(
        self,
        *,
        channel: ChannelIdentity | None = None,
        status: ProcessingStatus | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> EpisodePage:
        """Inspect live episodes, newest capture first, using a filter-bound cursor."""
        channel, status, after = check_list(channel, status, cursor, limit)
        async with self._resource.held():
            self._refuse_read()
            now = self._now_utc()
            candidates = [
                record
                for record in self._records.values()
                if isinstance(record, EpisodicMemory)
                and self._is_readable(record, now)
                and self._holds(record)
            ]
        records = [
            record
            for record in candidates
            if (
                channel is None
                or (
                    record.processing_record is not None
                    and record.processing_record.trigger.channel == channel
                )
            )
            and (
                status is None
                or (
                    record.processing_record is not None
                    and record.processing_record.status == status
                )
            )
            and (
                after is None
                or (record.occurred_at, record.id)
                < (after.after.occurred_at, after.after.episode_id)
            )
        ]
        records.sort(key=lambda record: (record.occurred_at, record.id), reverse=True)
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
        async with self._resource.held():
            record = self._live(episode_id)
        if not isinstance(record, EpisodicMemory):
            self._counted("episode_chunk", ())
            return None
        chunk = detail_of(record, version=version, offset=offset, max_bytes=max_bytes)
        self._counted("episode_chunk", (record,))
        return chunk

    async def channel_episodes(
        self,
        channel: ChannelIdentity,
        *,
        after: int | None = None,
        limit: int,
    ) -> ChannelEpisodePage:
        """Read a channel's live episodes in number order (ADR-0283 §3:1, §3:2).

        The number is the record's walk key, issued once when it is inserted and
        never reissued — ADR-0283 §1's counter. Routed through the modelled
        resource, like every other read (#397).

        Raises:
            ValueError: An argument outside the bounds the Protocol states, checked
                before the resource is held.
            MemoryStoreError: The fake was constructed with a ``failure``, or the
                injected clock's reading is not a conforming one.
        """
        _check_channel_page(after, limit)
        async with self._resource.held():
            self._refuse_read()
            now = self._now_utc()  # one reading for the page and its total
            # An open episode is neither read nor counted, before the page is cut
            # (ADR-0286 §6:1).
            matching = [
                (key, record)
                for rid, key in self._keys.items()
                if _channel_of(record := self._records[rid]) == channel
                and self._is_readable(record, now)
                and not _is_open(record)
                and self._holds(record)
            ]
            page = (
                matching[-limit:]
                if after is None
                else [entry for entry in matching if entry[0] > after][:limit]
            )
            found = ChannelEpisodePage(
                entries=tuple(
                    ChannelEpisode(
                        number=key, record=record.model_copy(deep=True, update={"relevance": None})
                    )
                    for key, record in page
                    if isinstance(record, EpisodicMemory)
                ),
                total=len(matching),
            )
        self._counted("channel_episodes", (entry.record for entry in found.entries))
        return found

    async def channel_episode_ids(
        self,
        channel: ChannelIdentity,
        *,
        after: int | None = None,
        limit: int,
    ) -> tuple[ChannelEpisodeId, ...]:
        """Enumerate every episode held on ``channel``, whatever its liveness (§3:5).

        Raises:
            ValueError: An argument outside the bounds the Protocol states, checked
                before the resource is held.
            MemoryStoreError: The fake was constructed with a ``failure``.
        """
        _check_channel_page(after, limit)
        async with self._resource.held():
            self._refuse_read()
            held: list[ChannelEpisodeId] = []
            given: list[MemoryRecord] = []
            for rid, key in self._keys.items():
                if after is not None and key <= after:
                    continue
                record = self._records[rid]
                if _channel_of(record) == channel and self._holds(record):
                    held.append(ChannelEpisodeId(number=key, episode_id=rid))
                    given.append(record)
                    if len(held) == limit:
                        break
        self._counted("channel_episode_ids", given)
        return tuple(held)

    async def open_episodes(
        self,
        *,
        after: int | None = None,
        limit: int,
    ) -> tuple[ChannelEpisode, ...]:
        """Enumerate every open episode held, whatever its liveness (ADR-0286 §12:1).

        Raises:
            ValueError: An argument outside the bounds the Protocol states, checked
                before the resource is held.
            MemoryStoreError: The fake was constructed with a ``failure``.
        """
        _check_channel_page(after, limit)
        async with self._resource.held():
            self._refuse_read()
            found: list[ChannelEpisode] = []
            for rid, key in self._keys.items():
                if after is not None and key <= after:
                    continue
                record = self._records[rid]
                if isinstance(record, EpisodicMemory) and _is_open(record) and self._holds(record):
                    found.append(
                        ChannelEpisode(
                            number=key,
                            record=record.model_copy(deep=True, update={"relevance": None}),
                        )
                    )
                    if len(found) == limit:
                        break
        self._counted("open_episodes", (entry.record for entry in found))
        return tuple(found)

    async def list_beliefs(
        self,
        *,
        bands: Sequence[BeliefBand] | None = None,
        kinds: Sequence[MemoryKind] | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[MemoryRecord]:
        """Enumerate live beliefs, newest revision first (ADR-0073 §1).

        Filters, orders, then pages — in that order, so a page is full whenever
        enough matching records exist. Both read-time axes go through the same
        ``_is_readable`` predicate ``get``/``search`` use, against one clock reading
        for the whole page (ADR-0073 §2).

        Routed through the modelled
        :class:`~ai_assistant.testing.cancellation.SuspendableResource` like the
        fake's writes, because ``SqliteMemoryStore`` answers this from under its
        connection lock and that lock site is one more place the resource could be
        handed over early (#397). An earlier revision of this docstring recorded the
        opposite, on the premise that the shared suite's cancellation case was
        write-scoped; closing #397 removed that premise.

        Both ``Sequence`` filters are materialised on the coroutine's **first
        executed line**, before that entry, and only the copies are read thereafter
        — ADR-0065 §3's second discharge, and the shape ADR-0073 §8 requires of
        every implementation.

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
            MemoryStoreError: If the fake was constructed with a ``failure``, or the
                injected clock's reading is not conforming. A page that selects
                nothing is answered without reaching either.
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

        async with self._resource.held():
            self._refuse_read()
            now = self._now_utc()  # one reading for the whole page
            matched = [
                record
                for record in self._records.values()
                if self._is_readable(record, now)
                and (wanted_bands is None or record_band(record) in wanted_bands)
                and record.kind in wanted_kinds
                and self._holds(record)
            ]
        page = _newest_revision_first(matched)[offset : offset + limit]
        self._counted("list_beliefs", page)
        # Cleared, not merely absent: a record re-added after a search carries that
        # query's relevance, and nothing was ranked here (ADR-0073 §2).
        return [record.model_copy(update={"relevance": None}, deep=True) for record in page]

    async def walk_records(self, walk: str, *, limit: int) -> RecordChunk:
        """Read the next chunk of ``walk`` without changing anything (ADR-0114 §1).

        Routed through the modelled resource, like every other read (#397).

        Raises:
            ValueError: ``walk`` is not non-blank encodable text, or ``limit`` is
                not exactly an ``int`` in ``[1, 2**63)``. Both are checked on the
                coroutine's first executed line, before the resource is held, so a
                refused call takes nothing and changes nothing.
            MemoryStoreError: The fake was constructed with a ``failure``, or the
                injected clock's reading is not a conforming one.
        """
        _check_walk_name(walk)
        _check_walk_limit(limit)
        async with self._resource.held():
            self._refuse_read()
            now = self._now_utc()
            after = _resume_key(self._walks.get(walk), walk=walk, issued_through=self._issued.keys)
            # `limit` bounds records *examined*, not records returned: a scan that
            # ran on until it had `limit` eligible records would be unbounded over
            # a long ineligible run, which is the hazard ADR-0111 §4 forbids.
            # Stops at `limit` rather than sorting the whole unwalked tail, so the
            # work does not grow with what is left to walk. `_keys` is already in
            # ascending key order and stays that way: `_issue_key` only appends a
            # fresh, larger key, an upsert leaves an existing entry alone, and a
            # delete disturbs no other.
            # The walk examines nothing at or past the lowest-keyed open episode the
            # fake holds, an expired one included (ADR-0286 §6:2), so a chunk whose
            # next record is that episode examines nothing and carries no position.
            # Bound and withholding, the walk examines only records this fake holds,
            # and waits at the oldest open episode among them (ADR-0383 §7:2).
            held = [
                (rid, key) for rid, key in self._keys.items() if self._holds(self._records[rid])
            ]
            stop = min((key for rid, key in held if _is_open(self._records[rid])), default=None)
            examined: list[tuple[int, str]] = []
            for rid, key in held:
                if after is not None and key <= after:
                    continue
                if stop is not None and key >= stop:
                    break
                examined.append((key, rid))
                if len(examined) == limit:
                    break
            eligible = [
                self._records[rid].model_copy(deep=True)
                for _, rid in examined
                if self._is_readable(self._records[rid], now)
            ]
            # Absent exactly when nothing was examined — never merely when nothing
            # was eligible, which is how a walk crosses a dead range instead of
            # stalling on it for good.
            position = _mint_position(walk, examined[-1][0]) if examined else None
        self._counted("walk_records", eligible)
        return RecordChunk(records=tuple(eligible), position=position)

    async def advance_walk(self, walk: str, *, position: WalkPosition) -> None:
        """Record how far ``walk`` has reached (ADR-0114 §3).

        Raises:
            ValueError: ``walk`` is not non-blank encodable text, or ``position``
                is malformed or was issued for a different walk. Both are checked
                before the resource is held, so every recorded position — this
                walk's and every sibling's — is left exactly as it was.
        """
        _check_walk_name(walk)
        key = _read_position(walk, position)
        async with self._resource.held():
            # Never backwards, and not an error: a walk is at-least-once, so a
            # resumed run can legitimately hold a stale position. Repeated work is
            # the cost; records skipped forever would be the alternative.
            current = _resume_key(
                self._walks.get(walk), walk=walk, issued_through=self._issued.keys
            )
            if current is None or key > current:
                self._walks[walk] = _mint_position(walk, key).token

    async def delete(self, record_id: str) -> bool:
        """Delete one record, returning whether it existed.

        Bound and withholding, a record this fake does not hold is not deleted and
        answers ``False``, as one never written does (ADR-0383 §7:5, §8:2).
        """
        async with self._resource.held():
            stored = self._records.get(record_id)
            if stored is None or not self._holds(stored):
                return False
            del self._records[record_id]
            self._keys.pop(record_id, None)
            return True

    async def clear(self) -> int:
        """Delete every record, returning the number removed.

        Discards every recorded walk position in the same operation (ADR-0114 §4),
        and deliberately does **not** reset ``_issued.keys``: a walker can be holding
        a chunk's position across this call and will then advance to a position
        discarded here, which is harmless only because every record added
        afterwards is issued a key above it.

        It leaves the revision issuer standing too, and that one is a contract
        obligation rather than a local invariant (ADR-0219 §1): ``clear`` destroys
        records and never the issuer, because an issuer reset by a bulk erase would
        reissue every stamp it had already handed out.
        """
        async with self._resource.held():
            held = [rid for rid, record in self._records.items() if self._holds(record)]
            for rid in held:
                del self._records[rid]
                self._keys.pop(rid, None)
            self._walks.clear()
        return len(held)

    async def export(self) -> list[MemoryRecord]:
        """Return an independent snapshot of every retained (non-expired) record.

        Includes window-closed records: unlike ``get``/``search`` this does not
        filter on the validity window — a superseded belief is retained data a
        data-rights export must keep; only expired records are excluded (ADR-0045
        §6, amending ADR-0007 §3).

        Routed through the modelled resource, like every other read (#397).
        """
        async with self._resource.held():
            now = self._now_utc()
            found = [
                r.model_copy(deep=True)
                for r in self._records.values()
                if not self._is_expired(r, now) and self._holds(r)
            ]
        self._counted("export", found)
        return found

    async def purge_expired(self) -> int:
        """Physically remove expired records, returning the number removed."""
        now = self._now_utc()
        async with self._resource.held():
            expired = [
                rid
                for rid, record in self._records.items()
                if self._is_expired(record, now) and self._holds(record)
            ]
            for rid in expired:
                del self._records[rid]
                self._keys.pop(rid, None)
        return len(expired)
