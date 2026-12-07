"""An in-memory :class:`~ai_assistant.core.protocols.MemoryStore`.

This is the first, dependency-free implementation of the memory contract. It
keeps records in a process-local dict and scores retrieval by naive lexical
overlap — it is **not persistent and not semantic**. Its purpose is to satisfy
the ``MemoryStore`` contract so downstream subsystems (planning, orchestration)
can be developed and tested against a real store without standing up a database.

It implements the full contract, including the data-rights operations
(``delete``/``clear``/``export``/``purge_expired``) and read-time retention
(expired records are hidden from ``get``/``search``) per ADR-0007. Semantic
retrieval and persistence live in ``SqliteMemoryStore`` (ADR-0002/0006).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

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
    ProcessingStatus,
    RecordChunk,
    SightMode,
    home_may_be_written,
    names_person,
    people_set_may_be_written,
    record_band,
    record_people_sets,
    record_transaction_time,
    said_may_be_written,
)
from ai_assistant.memory._channel_reads import channel_of, check_channel_page
from ai_assistant.memory._episode_guard import (
    is_open,
    refuse_episode_change,
    refuse_said_change,
)
from ai_assistant.memory._home_guard import (
    episode_address,
    named_records,
    refuse_crossing_names,
    refuse_home_change,
    refuse_unresolved_names,
)
from ai_assistant.memory._sight import count_records, made_by
from ai_assistant.memory._walk import (
    check_walk_limit,
    check_walk_name,
    mint_position,
    read_position,
    resume_key,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.types import (
        BeliefBand,
        MemoryRecord,
        MemoryWrite,
        RecordHome,
        Sight,
        WalkPosition,
    )

#: One past the largest value ``list_beliefs`` accepts for ``limit``/``offset``:
#: the signed 64-bit ceiling a SQLite bind parameter tops out at (ADR-0073 §2).
_PAGE_BOUND = 2**63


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

    Duplicated across the two stores and the canonical fake rather than shared,
    exactly as ``AuditTrail.recent``'s check is: ``ai_assistant.testing`` may not
    import a subsystem (golden rule 1), and ADR-0073 adds nothing to ``core``.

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
    halves run in opposite directions and ``datetime`` has no negation — the idiom
    ``FakeAuditTrail._ordered`` already uses for the same shape.
    """
    by_id = sorted(records, key=lambda record: record.id)
    return sorted(by_id, key=record_transaction_time, reverse=True)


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


def _relevance(query_terms: set[str], content: str) -> float:
    """Score a record's content against query terms by fractional term overlap.

    Args:
        query_terms: Lower-cased, whitespace-split query terms (non-empty).
        content: The record's content.

    Returns:
        The fraction of query terms that appear as substrings of ``content``,
        in ``[0.0, 1.0]``.
    """
    content_lower = content.lower()
    hits = sum(1 for term in query_terms if term in content_lower)
    return hits / len(query_terms)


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


@dataclass(slots=True)
class _Issued:
    """The store's two never-reissued counters, held apart so a bound store shares them.

    A store bound to a sight is a copy of the store sharing every piece of its state by
    reference (:meth:`InMemoryMemoryStore.bound`); a counter held as a plain ``int`` on
    the store would be copied by value and issue the same key or revision twice.
    """

    keys: int = 0
    revisions: int = 0


class InMemoryMemoryStore:
    """A non-persistent ``MemoryStore`` backed by a dict, for dev and tests.

    Structurally implements
    :class:`~ai_assistant.core.protocols.MemoryStore`. Records are stored by
    their id; adding a record whose id already exists overwrites it.

    **A store bound to a sight** (ADR-0383 §7) is a copy of this one sharing its
    records, keys, counters and walk positions by reference, with the sight set:
    every member reads the same state, and each read and write consults
    :meth:`_holds` and :meth:`_refuse_unheld`, which answer for the unbound store as
    they always did.
    """

    def __init__(self, *, now: Clock = _utcnow, sight_mode: SightMode = SightMode.COUNT) -> None:
        """Create an empty store.

        Args:
            now: Clock used to decide whether a record has expired; injectable
                for deterministic tests. Defaults to UTC wall-clock. Guarded by
                :func:`~ai_assistant.core.clock.checked_clock`, so a naive or
                indeterminate reading is a ``MemoryStoreError`` rather than a
                fabricated UTC instant the expiry comparison then trusts
                (ADR-0026 §2).
            sight_mode: Whether a store bound to a sight withholds or only counts
                (ADR-0383 §7:10), fixed here for every binding of this store.
        """
        self._records: dict[str, MemoryRecord] = {}
        self._clock = checked_clock(now, owner="InMemoryMemoryStore")
        self._sight_mode = sight_mode
        self._sight: Sight | None = None
        # The walk's order key, issued once per stored record and never reissued
        # (ADR-0114 §1). A dict preserves insertion order and re-assigning an
        # existing key keeps its original position, which is the upsert behaviour
        # the persistent store's `rowid` already has — but insertion order is not a
        # *key*, and a position has to name one. `_issued.keys` only ever rises:
        # `delete`, `purge_expired` and `clear` drop entries from `_keys` and none
        # of them touches it, so a number a removed record held is never handed to
        # a later one and a walk that has passed it cannot skip that record.
        #
        # `_issued.revisions` is the concurrency token's issuer (ADR-0219 §1).
        # Never-reissued within the store, which for a non-durable one is the life of
        # this object: `delete`, `purge_expired` and `clear` all drop records and none
        # of them touches it, so a stamp a destroyed row held is never handed to a
        # later one and an `IF_UNCHANGED` held across a delete-and-recreate is refused.
        # Counting is the *mechanism*; §1 forbids any caller reading the order or the
        # difference.
        self._keys: dict[str, int] = {}
        self._issued = _Issued()
        # Walk positions are recorded as text, as the persistent store records them,
        # so "a position this build cannot use" is the same shape in both and
        # ADR-0114 §4's discard-and-restart is one behaviour rather than two.
        self._walks: dict[str, str] = {}

    def _now_utc(self) -> datetime:
        """The guarded clock's reading, as `memory`'s own error (ADR-0026 §4).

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

        Both read-time filters at once: not expired (ADR-0007) and live at now —
        the validity window's ``live_at`` predicate, both ends (ADR-0045 §6).
        ``now`` is captured **once per read operation** and passed in, so every
        record in one ``search`` is judged against a single instant (matching the
        persistent store, which reads its clock once). ``export`` deliberately
        does not use this: it keeps window-closed records.
        """
        return not self._is_expired(record, now) and record.validity.live_at(now)

    def bound(self, sight: Sight) -> InMemoryMemoryStore:
        """This store, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing every piece of this store's state by reference — the
        records, their keys, the two counters and the walk positions — with the sight
        set: the meet of the one it was already bound to, where it was (§6:6).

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

    def _holds(self, record: MemoryRecord) -> bool:
        """Whether this store, as bound, holds ``record`` (ADR-0383 §7:2 to §7:4).

        Every record, unbound or bound in the counting mode; otherwise the records its
        sight sees, by the one predicate (§7:3), its activation's episode included.
        """
        if self._sight is None or self._sight_mode is SightMode.COUNT:
            return True
        return self._sight.sees(record.home, made_by=made_by(record))

    def _counted(self, member: str, records: Iterable[MemoryRecord]) -> None:
        """Write §11:1's count of one read, where this store is bound and only counts."""
        if self._sight is not None and self._sight_mode is SightMode.COUNT:
            count_records(self._sight, member, records)

    def _refuse_unresolved(self, records: Sequence[MemoryRecord]) -> None:
        """Refuse a write adding a name that resolves to no record this store holds.

        ADR-0388 §2:1 to §2:3 and §2:5, judged only where this store is bound and
        withholds, over the state before the write: a name resolves to a record the write
        itself writes or to one this store holds, and a name a held record already
        carries is not judged again. Unbound, or bound in the counting mode, nothing is
        judged here (§1:2).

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
        """Of ``names``, those a record this store holds already carries (ADR-0388 §2:2)."""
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
        """Refuse a write that would change a stored record this store does not hold.

        ADR-0383 §7:5, as a write to one the store does not hold: an ``IF_UNCHANGED``
        with the refusal a record never written gets, and an upsert as an id already
        taken. An ``INSERT_IF_ABSENT`` is not judged here: its collision is a write's own
        check, decided over every record the store holds (§7:11).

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
        """Persist a record and return its id.

        Args:
            record: The record to store. Its ``id`` is used as the key; storing
                a record with an existing id overwrites the previous one.

        Returns:
            The stored record's id.

        Raises:
            CrossHomeWriteError: ``record.id`` names a stored record of another home
                (ADR-0383 §4:6), or the record names a record of another home this store
                holds, as a lineage or an evidence pointer (§4:7). Nothing is written.
            MemoryStoreError: ``record.id`` names a stored record of a different
                ``kind`` (ADR-0108 §4), or the record carries a home no write may
                carry (ADR-0383 §2:3, §4:7). Nothing is written.
            MemoryStoreConflictError: Bound and withholding, ``record.id`` names a
                stored record this store does not hold (ADR-0383 §7:5).
            UnresolvedEvidenceError: Bound and withholding, the record adds a name that
                resolves to no record this store holds (ADR-0388 §2:1). Nothing is written.
        """
        _refuse_home(record)
        self._refuse_unheld(record.id, MemoryWriteMode.UPSERT)
        self._refuse_cross_kind(record)
        refuse_crossing_names([record], self._home_after({record.id: record}))
        self._refuse_unresolved([record])
        # Deep copy so a caller mutating the record (including nested fields like
        # validity, which drives read filtering) after add cannot reach stored
        # state — matching FakeMemoryStore and the serialised persistent store.
        self._records[record.id] = self._stamped(record)
        self._issue_key(record.id)
        return record.id

    def _stamped(self, record: MemoryRecord) -> MemoryRecord:
        """The detached copy to store, carrying a freshly issued ``revision``.

        ADR-0219 §1's assignment rule, applied on every door that stores a row: the
        submitted ``revision`` is discarded rather than persisted, and the value
        written is one this store has never issued and will never issue again —
        whatever id it is stored at and whatever was stored there before. That is
        what makes a delete-and-recreate a *changed* record rather than a resumed
        per-id count, which is the ABA hole §1 closes by name.
        """
        self._issued.revisions += 1
        return record.model_copy(deep=True, update={"revision": self._issued.revisions})

    def _issue_key(self, record_id: str) -> None:
        """Give a newly stored record its walk position, or leave an upsert's alone.

        An upsert keeps the key it already holds, which is what the persistent
        store's ``rowid`` does on the same path — so a record revised in place stays
        where it is in the walk and is not revisited by a cursor that has passed it.
        That is ADR-0111 §2's named limit, and the two stores agree about it rather
        than one of them quietly re-queueing the record.
        """
        if record_id not in self._keys:
            self._issued.keys += 1
            self._keys[record_id] = self._issued.keys

    def _refuse_cross_kind(self, record: MemoryRecord) -> None:
        """Refuse an upsert landing on a stored record of a different kind.

        ADR-0108 §4's backstop, applied on **both** upsert-capable doors, so a
        caller that wrongly claims an upsert still cannot vaporise a belief with an
        episode. Presence is physical, matching ``INSERT_IF_ABSENT``: an expired or
        window-closed record still occupies its id and still collides.

        A plain ``MemoryStoreError``, deliberately not ``MemoryStoreConflictError``
        whose documented remedy is "re-mint and retry" — a retry does not answer a
        caller that asked to overwrite something of a kind it did not expect
        (ADR-0108 §4, on ADR-0081 §3's reasoning).

        The episode guard rides the same check (ADR-0286 §12:2-§12:4), shared with
        the persistent store through ``_episode_guard``, and so does the home guard
        (ADR-0383 §4:6), through ``_home_guard``.

        Raises:
            MemoryStoreError: ``record.id`` names a stored record of a different
                ``kind``, the write changes a stored episode's processing record or
                response other than by extending an open one, or it changes or drops
                the channel the stored episode is on (ADR-0283 §1, ADR-0286 §12).
            CrossHomeWriteError: ``record.id`` names a stored record of another home.
        """
        stored = self._records.get(record.id)
        if stored is None:
            return
        refuse_episode_change(stored, record)
        refuse_said_change(stored, record)
        if stored.kind != record.kind:
            msg = (
                f"cannot write {record.id!r} as a {record.kind} record: "
                f"a {stored.kind} record is already stored under that id"
            )
            raise MemoryStoreError(msg)
        refuse_home_change(stored, record)

    def _home_after(
        self, written: Mapping[str, MemoryRecord]
    ) -> Callable[[str], RecordHome | None]:
        """The home each id would hold once ``written`` is stored (ADR-0383 §4:7).

        From ``written`` where it writes the id, and otherwise from the records stored,
        whatever their expiry or window: a retained record is held, and a name of it is
        judged like any other. Bound and withholding, only from the records this store
        holds (ADR-0388 §2:3): a name of a record it does not hold resolves to none.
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

        A ``dict`` has no transaction, so atomicity is *emulated*: the whole batch
        is validated up front (no repeated id, no ``INSERT_IF_ABSENT`` collision,
        no cross-kind ``UPSERT``) and every mutation is staged, then applied only
        once every check has passed — so a mid-batch failure mutates nothing
        (ADR-0046 §4, in-call all-or-nothing). This is the whole guarantee a
        non-durable store owes; crash atomicity is vacuous for it.

        An ``IF_UNCHANGED`` element is validated in that same up-front pass and
        against that same pre-batch state (ADR-0219 §3): the comparison and the
        write are indivisible here for free, since nothing can interleave with a
        synchronous body on one event loop.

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

        Bound and withholding, an ``UPSERT`` or ``IF_UNCHANGED`` element naming a stored
        record this store does not hold is refused as a write to one it does not hold
        (ADR-0383 §7:5): ``MemoryStoreConflictError`` and ``MemoryStoreStaleError``.
        A record the batch would leave adding a name that resolves neither to a record of
        the batch nor to one this store holds is refused with ``UnresolvedEvidenceError``
        (ADR-0388 §2:1).
        """
        self._reject_repeated_ids(writes)
        for write in writes:
            _refuse_home(write.record)
        # Stage first: validate every element against the *pre-batch* state, then
        # apply. No element's check may observe an earlier element's staged write
        # (the repeated-id rejection above makes that case unreachable anyway).
        staged: list[MemoryRecord] = []
        for write in writes:
            if write.mode is MemoryWriteMode.INSERT_IF_ABSENT and write.record.id in self._records:
                msg = f"cannot insert {write.record.id!r}: a record with that id is already stored"
                raise MemoryStoreConflictError(msg)
            self._refuse_unheld(write.record.id, write.mode, write.expected_revision)
            if write.mode is MemoryWriteMode.IF_UNCHANGED:
                self._refuse_stale(write)
            # An INSERT_IF_ABSENT element never reaches here with a collision of
            # any kind, so this only ever judges an UPSERT or an IF_UNCHANGED — the
            # doors ADR-0108 §4 and ADR-0219 §4 close, and the one `add` shares.
            self._refuse_cross_kind(write.record)
            # Deep copy so a caller mutating the record after the call cannot reach
            # stored state, matching ``add``; and stamped, since every element that
            # stores a row takes a fresh revision (ADR-0219 §1).
            staged.append(self._stamped(write.record))
        refuse_crossing_names(staged, self._home_after({record.id: record for record in staged}))
        self._refuse_unresolved(staged)
        for record in staged:
            self._records[record.id] = record
            self._issue_key(record.id)
        return [record.id for record in staged]

    def _refuse_stale(self, write: MemoryWrite) -> None:
        """Refuse a conditional write whose expectation the store does not meet.

        ADR-0219 §3, on the pre-batch state. Presence is *physical*, matching every
        other door here: an expired or window-closed row is present and its revision
        is the one compared, which is what lets a window-close be conditional (§4).
        An absent id is the same refusal and not a different one — a row deleted
        between the caller's read and its write is a lost update of the starkest
        kind, and a silent no-op would hand the caller the healthy result the race
        used to hand both writers.

        Raises:
            MemoryStoreStaleError: The id names no stored row, or names one at a
                different ``revision``.
        """
        stored = self._records.get(write.record.id)
        if stored is None:
            raise MemoryStoreStaleError(_never_stored(write.record.id, write.expected_revision))
        if stored.revision != write.expected_revision:
            msg = (
                f"cannot write {write.record.id!r} at revision "
                f"{write.expected_revision}: the stored record is at "
                f"revision {stored.revision}"
            )
            raise MemoryStoreStaleError(msg)

    @staticmethod
    def _reject_repeated_ids(writes: Sequence[MemoryWrite]) -> None:
        """Refuse a batch that writes the same id twice (ADR-0046 §3).

        A property of the batch, checked before anything is written: two writes to
        one id is the case a sequential SQLite apply and a stage-then-swap fake
        would resolve differently, so it is forbidden rather than defined.
        """
        ids = [write.record.id for write in writes]
        if len(set(ids)) != len(ids):
            msg = "an atomic batch may not write the same id twice"
            raise MemoryStoreError(msg)

    async def get(self, record_id: str) -> MemoryRecord | None:
        """Return the record with ``record_id``, or ``None`` if not readable.

        ``None`` when the record is absent, expired, or not live at now — a closed
        or not-yet-open validity window, both ends (ADR-0045 §6).
        """
        record = self._live(record_id)
        self._counted("get", () if record is None else (record,))
        return record

    def _live(self, record_id: str) -> MemoryRecord | None:
        """The live record this store holds at ``record_id``, a detached copy; else ``None``."""
        record = self._records.get(record_id)
        if (
            record is None
            or not self._is_readable(record, self._now_utc())
            or not self._holds(record)
        ):
            return None
        # Deep copy so callers cannot mutate stored state — including nested fields
        # like validity — matching the persistent store.
        return record.model_copy(deep=True)

    async def get_many(self, record_ids: Sequence[str]) -> Mapping[str, MemoryRecord]:
        """Return the readable records among ``record_ids``, keyed by id (ADR-0086 §6).

        The snapshot is free here and is taken anyway: a dict lookup cannot
        interleave with a write on this loop, but the clock can be read more than
        once, so ``now`` is sampled **once** for the whole batch and every id is
        judged against it — the same reading :meth:`search` and
        :meth:`list_beliefs` take, and the reason a loop of :meth:`get` calls is
        not an implementation of this method.

        The argument is materialised on the first executed line, before anything
        else, so a caller mutating its own sequence cannot widen or narrow the
        answer (ADR-0065).
        """
        wanted = dict.fromkeys(record_ids)
        if not wanted:
            # Answered without reading the clock at all, matching the persistent
            # store's "no round trip": an empty argument must not be the one call
            # that surfaces a bad clock as ``MemoryStoreError``.
            self._counted("get_many", ())  # a read that answered, counted (§11:1)
            return {}
        now = self._now_utc()  # one reading for the whole batch, never one per id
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

        :meth:`export`'s predicate over the named ids — retained, not past
        ``expires_at`` — with episodes left out, so it answers what ``export``
        would carry at each id and ignores the validity window entirely (ADR-0342
        §3:1). ``now`` is sampled once for the batch, as :meth:`get_many` samples
        it, and the argument is materialised on the first executed line (ADR-0065).
        An empty argument is answered without reading the clock.
        """
        wanted = dict.fromkeys(record_ids)
        if not wanted:
            self._counted("get_history", ())  # a read that answered, counted (§11:1)
            return {}
        now = self._now_utc()  # one reading for the whole batch, never one per id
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
        """Return the records most relevant to ``query``, best first.

        Relevance is naive lexical overlap: the fraction of query terms that
        appear as substrings of a record's content. Records that match no query
        term, expired records, and records not live at now (a closed or
        not-yet-open validity window, both ends — ADR-0045 §6) are omitted. An
        empty or whitespace-only query matches nothing.

        **Every eligibility predicate binds before the cut** (ADR-0128 §1), which
        here is free rather than earned: this store scores every live record and
        truncates once at the end, so each predicate in the comprehension below is
        *already* upstream of the ``[:limit]`` and no candidate budget exists for an
        ineligible record to consume. It is written down anyway, because the reason
        it holds is a property of this implementation rather than of the contract —
        the SQL store pays for it (``SqliteMemoryStore._search_sync``), and a later
        revision that introduced a candidate cut here would owe it.

        **``capped`` is therefore always ``False``** (ADR-0128 §2). This store has
        no KNN and so no candidate ceiling: nothing but ``limit`` can shorten a
        result, so a short result is always the whole eligible set and always
        certifiable. ``True`` is not a state this implementation can reach, which is
        why the shared suite skips the two ceiling cases here rather than faking an
        input that cannot be constructed against it.

        Args:
            query: The search text.
            limit: Maximum number of records to return; ``<= 0`` matches nothing.
            kinds: If given, restrict results to these memory kinds.
            bands: If given, restrict results to these belief bands; ``None`` is
                every band and ``()`` none, conjunctive with ``kinds``.
            person: If given, only memories naming it in ``subjects`` or
                ``involved`` (ADR-0345 §9:6), as :func:`~ai_assistant.core.types.names_person`
                rules, conjunctive with the rest.
            as_subject: With ``person``, read ``subjects`` alone.

        Returns:
            A :class:`~ai_assistant.core.types.MemorySearchResult` holding the
            matching records, highest score first, each carrying its relevance
            ``score``, truncated to ``limit`` — and ``capped=False``.

        Note:
            Every ``Sequence`` filter is materialised on the coroutine's **first
            executed lines**, as in ``list_beliefs`` below and for the same reason:
            this method never suspends, so ADR-0065's clause is vacuous here, but
            the snapshot keeps the implementations one shape and keeps the
            discharge from resting on the absence of a suspension point a later
            revision could add (#436).
        """
        wanted = None if kinds is None else frozenset(str(kind) for kind in kinds)
        wanted_bands = None if bands is None else frozenset(bands)
        query_terms = {term for term in query.lower().split() if term}
        # An empty sequence on either axis selects nothing (ADR-0113 §3), which is
        # a read that matches nothing *by construction* and so is never a capped one
        # (ADR-0128 §2).
        if limit <= 0 or not query_terms or _selects_nothing(wanted, wanted_bands):
            self._counted("search", ())  # a read that answered, counted (§11:1)
            return MemorySearchResult(records=())

        now = self._now_utc()  # one reading for the whole search, not one per record
        scored = [
            record.model_copy(update={"relevance": score}, deep=True)
            for record in self._records.values()
            # An open episode never enters the ranking (ADR-0286 §6:1).
            if self._is_readable(record, now)
            and not is_open(record)
            and self._holds(record)
            and (wanted is None or record.kind in wanted)
            and (wanted_bands is None or record_band(record) in wanted_bands)
            and names_person(record, person, as_subject=as_subject)
            and (score := _relevance(query_terms, record.content)) > 0.0
        ]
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
        never reissued, which is ADR-0283 §1's counter exactly. ``_keys`` is in
        ascending key order, so the read is one pass with no sort.

        Raises:
            ValueError: An argument outside the bounds the Protocol states.
            MemoryStoreError: If the injected clock's reading is not a conforming one.
        """
        check_channel_page(after, limit)
        now = self._now_utc()  # one reading for the page and its total
        # An open episode is neither read nor counted, before the page is cut
        # (ADR-0286 §6:1).
        matching = [
            (key, record)
            for rid, key in self._keys.items()
            if channel_of(record := self._records[rid]) == channel
            and self._is_readable(record, now)
            and not is_open(record)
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
            ValueError: An argument outside the bounds the Protocol states.
        """
        check_channel_page(after, limit)
        held: list[ChannelEpisodeId] = []
        for rid, key in self._keys.items():
            if after is not None and key <= after:
                continue
            record = self._records[rid]
            if channel_of(record) == channel and self._holds(record):
                held.append(ChannelEpisodeId(number=key, episode_id=rid))
                if len(held) == limit:
                    break
        self._counted("channel_episode_ids", (self._records[one.episode_id] for one in held))
        return tuple(held)

    async def open_episodes(
        self,
        *,
        after: int | None = None,
        limit: int,
    ) -> tuple[ChannelEpisode, ...]:
        """Enumerate every open episode held, whatever its liveness (ADR-0286 §12:1).

        Raises:
            ValueError: An argument outside the bounds the Protocol states.
        """
        check_channel_page(after, limit)
        found: list[ChannelEpisode] = []
        for rid, key in self._keys.items():
            if after is not None and key <= after:
                continue
            record = self._records[rid]
            if isinstance(record, EpisodicMemory) and is_open(record) and self._holds(record):
                found.append(
                    ChannelEpisode(
                        number=key, record=record.model_copy(deep=True, update={"relevance": None})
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
        enough matching records exist. Both read-time axes are applied through the
        same ``_is_readable`` predicate ``get``/``search`` use, against one clock
        reading for the whole call, so this read cannot disagree with retrieval
        about what is live (ADR-0073 §2).

        Both ``Sequence`` filters are materialised on the coroutine's **first
        executed line** and only the copies are read thereafter, which is ADR-0065
        §3's second discharge. There is no ``await`` here at all, so the clause is
        already vacuous for this store — taking the snapshot anyway keeps the three
        implementations one shape, and keeps the discharge from depending on the
        absence of a suspension point a later revision could add.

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
            MemoryStoreError: If the injected clock's reading is not conforming.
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

        now = self._now_utc()  # one reading for the whole page, as ``search`` takes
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
        # ``score`` is cleared rather than left as stored: a record re-added after a
        # search carries that query's relevance, which means nothing here.
        return [record.model_copy(update={"relevance": None}, deep=True) for record in page]

    async def delete(self, record_id: str) -> bool:
        """Delete one record, returning whether it existed.

        Bound and withholding, a record this store does not hold is not deleted and
        answers ``False``, as one never written does (ADR-0383 §7:5, §8:2).
        """
        stored = self._records.get(record_id)
        if stored is None or not self._holds(stored):
            return False
        del self._records[record_id]
        self._keys.pop(record_id, None)
        return True

    async def clear(self) -> int:
        """Delete every record, returning the number removed.

        Discards every recorded walk position in the same operation (ADR-0114 §4),
        and deliberately does **not** reset ``_sequence``: a walker can be holding
        a chunk's position across this call and will then advance to a position
        discarded here, which is harmless only because every record added
        afterwards is issued a key above it. Resetting would leave that stale
        position sitting above live records no walk would read again.

        It does not reset the revision issuer either, and that one is a contract
        obligation rather than a local invariant (ADR-0219 §1): ``clear`` destroys
        records and never the issuer, because an issuer reset by it would reissue
        every stamp it had already handed out — the ABA hole the never-reissued
        clause closes, arriving through a different door.
        """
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
        """
        now = self._now_utc()
        found = [
            record.model_copy(deep=True)
            for record in self._records.values()
            if not self._is_expired(record, now) and self._holds(record)
        ]
        self._counted("export", found)
        return found

    async def purge_expired(self) -> int:
        """Physically remove expired records, returning the number removed."""
        now = self._now_utc()
        expired = [
            rid
            for rid, record in self._records.items()
            if self._is_expired(record, now) and self._holds(record)
        ]
        for rid in expired:
            del self._records[rid]
            self._keys.pop(rid, None)
        return len(expired)

    async def walk_records(self, walk: str, *, limit: int) -> RecordChunk:
        """Read the next chunk of ``walk`` without changing anything (ADR-0114 §1).

        Raises:
            ValueError: ``walk`` is not non-blank encodable text, or ``limit`` is
                not exactly an ``int`` in ``[1, 2**63)``.
            MemoryStoreError: The injected clock's reading is not a conforming one.
        """
        check_walk_name(walk)
        check_walk_limit(limit)
        # Read once per chunk, so one chunk is judged against one reading of the
        # clock — matching every other read here and the persistent store.
        now = self._now_utc()
        after = resume_key(self._walks.get(walk), walk=walk, issued_through=self._issued.keys)
        # `limit` bounds records *examined*, not records returned: a scan that ran
        # on until it had `limit` eligible records would be unbounded over a long
        # ineligible run, which is the hazard ADR-0111 §4 forbids.
        #
        # Stops at `limit` rather than materialising and sorting the whole unwalked
        # tail, so the work does not grow with what is left to walk. `_keys` is
        # already in ascending key order and stays that way: `_issue_key` only ever
        # appends a fresh, larger key, an upsert leaves an existing entry where it
        # is, and a delete removes one without disturbing the rest. Skipping the
        # walked prefix is still linear in what has been walked, which is the trade
        # a dict makes and the reason the persistent store keeps this an indexed
        # `rowid > ? ORDER BY rowid LIMIT ?` instead.
        #
        # The walk examines nothing at or past the lowest-keyed open episode this
        # store holds, an expired one included (ADR-0286 §6:2), so a chunk whose next
        # record is that episode examines nothing and carries no position — the walk
        # waits there, rather than passing a record it could never come back for.
        #
        # Bound and withholding, the walk examines only records this store holds, and
        # waits at the oldest open episode among them (ADR-0383 §7:2).
        held = [(rid, key) for rid, key in self._keys.items() if self._holds(self._records[rid])]
        stop = min((key for rid, key in held if is_open(self._records[rid])), default=None)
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
        self._counted("walk_records", eligible)
        # Absent exactly when nothing was examined — never merely when nothing was
        # eligible, which is how a walk crosses a dead range instead of stalling on
        # it forever.
        position = mint_position(walk, examined[-1][0]) if examined else None
        return RecordChunk(records=tuple(eligible), position=position)

    async def advance_walk(self, walk: str, *, position: WalkPosition) -> None:
        """Record how far ``walk`` has reached (ADR-0114 §3).

        Raises:
            ValueError: ``walk`` is not non-blank encodable text, or ``position``
                is malformed or was issued for a different walk. Every recorded
                position — this walk's and every sibling's — is left exactly as it
                was.
        """
        check_walk_name(walk)
        key = read_position(walk, position)
        # Never backwards. An advance at or behind the recorded position is a no-op
        # rather than an error: a walk is at-least-once, so a resumed run can hold a
        # stale position legitimately, and the worst outcome under this rule is
        # repeated work rather than records skipped forever.
        current = resume_key(self._walks.get(walk), walk=walk, issued_through=self._issued.keys)
        if current is None or key > current:
            self._walks[walk] = mint_position(walk, key).token
