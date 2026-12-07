"""The engine performing ADR-0217 §7's ``unguard`` against a real store.

What is only true of a **whole act over a store**, and so cannot be pinned in the
shared ``AssistantEngineContract``: the conditional write §7 gates the act on, the
window it closes, the bound on the retry, the read discipline, and the lifting of a
``PROPOSED`` placement, which the shared suite cannot reach because no call on the
promoted surface writes one. ``guard``, the narrowing act beside it, retired with
ADR-0414 §5:7, and ``unguard`` stands as built (§17:2).

**The cases here are written against the implementations that would pass a weaker
suite.** An act that read, decided and wrote *unconditionally* passes every arm of the
shared suite — every one of them runs against a store nobody else is writing to — and
loses exactly what §7 gates the acts for: "a derivation landing between an act's read
and its write, overwritten by a stale ``unguard``, is exactly the laundering §3's
precedence refuses whenever it can see it". An act that retried without a bound passes
the interleaving case and never returns against a writer in a tight loop. And an act
that decided over a *rendered* placement rather than over the stored one passes both,
until the derivation lands between the render and the answer.

**For the length of the build** (ADR-0431 §4:1) a placement is derived from its record's
score, so no stored record holds ``PROPOSED`` or ``OWNER_ACT`` and ``unguard`` writes
nothing: the cases that held its conditional write, the retry and its bound, and a
record destroyed or recreated inside the window, left with the write. What stays pins
that the act writes nothing, a racing derivation included.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from test_engine import AT, Harness

from ai_assistant.core.types import (
    Memory,
    MemoryWrite,
    MemoryWriteMode,
    PeopleSet,
    Placement,
    PlacementSetter,
    Validity,
)
from ai_assistant.testing import FakeMemoryStore
from ai_assistant.testing.memories import memory, said_support

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from ai_assistant.core.types import MemoryRecord

#: The record every case here acts on.
_RECORD = "rec-placement"
_CONTENT = "the user's consultant said the merger is off"

#: The placement a derivation writes, and the one §3's closing clause protects. It
#: carries an instant because §1 admits an untimed ``DERIVED`` placement for §9's
#: decode alone, and a producer that narrowed stamps one.
_DERIVED = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=AT)

#: ``_DERIVED`` as a stored record derives it: ADR-0417 §9's note, a placement's instant
#: does not come back through the conversion.
_DERIVED_STORED = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)

#: A model's proposal, which the shared suite cannot reach: no call on the promoted
#: surface writes one, so the only way to hold the act to §3's "may widen one whose
#: setter is ``PROPOSED``" is to seed the store a real producer would have written to.
_PROPOSED = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.PROPOSED, set_at=AT)


def _record(placement: Placement) -> Memory:
    """One stored memory carrying ``placement``."""
    return memory(
        _RECORD,
        _CONTENT,
        said_support(when=AT, added_at=AT),
        validity=Validity(),
        placement=placement,
    )


async def _seed(store: FakeMemoryStore, placement: Placement) -> None:
    """Put the record into ``store`` carrying ``placement``."""
    await store.write_atomic(
        [MemoryWrite(record=_record(placement), mode=MemoryWriteMode.INSERT_IF_ABSENT)]
    )


async def _standing(store: FakeMemoryStore) -> Placement:
    """The placement the store now holds for the record."""
    held = await store.get(_RECORD)
    assert held is not None
    return held.placement


class _RacingStore(FakeMemoryStore):
    """A store in which another writer lands **after** each of the act's reads.

    The window ADR-0046 §5 named and ADR-0219 §2 closed, made reachable rather than
    argued about: the interleaving is arranged at the one instant that matters, which
    is *between the act's read and the act's write*. Overriding ``get`` puts it exactly
    there and nowhere else — a case that wrote the derivation before calling the act
    would be testing the ordinary refusal, which the shared suite already covers, and
    one that wrote it afterwards would be testing nothing at all.

    ``races`` bounds how many reads are followed by an interleaved write, which is what
    separates the two cases this file needs: **one** lets the act's second attempt
    succeed on the value it re-read, and an unbounded count exhausts §7's two attempts.
    """

    def __init__(self, *, lands: Placement, races: int) -> None:
        """Create a store that writes ``lands`` after the first ``races`` reads."""
        super().__init__(now=lambda: AT)
        self._lands = lands
        self._races = races
        # Held in a list, so the bound copy the act reads through (ADR-0385 §3:1) counts
        # into the store the case holds.
        self._raced: list[int] = [0]

    @property
    def raced(self) -> int:
        """How many interleaved writes actually happened.

        Read by a case as a **negative control**: an act that never re-read would leave
        this at one.
        """
        return self._raced[0]

    async def get(self, record_id: str) -> MemoryRecord | None:
        """Read as the fake does, then let the other writer land.

        ``super().get`` is awaited to completion first, so the interleaved write is
        made outside the modelled resource this store holds for a read — the racing
        writer is a *second* caller, and one that could only write while the reader
        held the lock would be a writer no deployment has.
        """
        found = await super().get(record_id)
        if found is not None and self.raced < self._races:
            self._raced[0] += 1
            await self.write_atomic(
                [
                    MemoryWrite(
                        record=_record(self._lands),
                        mode=MemoryWriteMode.UPSERT,
                    )
                ]
            )
        return found


async def _engine(store: FakeMemoryStore) -> AsyncIterator[Harness]:
    """A wired engine over ``store``, started and closed."""
    harness = Harness(memory=store, now=lambda: AT)
    await harness.engine.start()
    try:
        yield harness
    finally:
        await harness.engine.aclose()


@pytest.fixture
async def plain() -> AsyncIterator[tuple[Harness, FakeMemoryStore]]:
    """An engine over an ordinary store nobody else is writing to."""
    store = FakeMemoryStore(now=lambda: AT)
    async for harness in _engine(store):
        yield harness, store


# --- what the act writes, read at the store ------------------------------------


async def test_an_unguard_leaves_a_model_s_proposal_as_its_score_derives_it(
    plain: tuple[Harness, FakeMemoryStore],
) -> None:
    """ADR-0431 §4:1: a proposal seeded narrower than anyone is read as its score derives
    it, setter ``DERIVED``, so ``unguard`` widens nothing, writes nothing and answers that
    placement unchanged.
    """
    harness, store = plain
    await _seed(store, _PROPOSED)
    before = await store.get(_RECORD)
    assert before is not None

    answered = await harness.engine.unguard(_RECORD)

    assert answered == _DERIVED_STORED
    after = await store.get(_RECORD)
    assert after is not None
    assert after.placement == _DERIVED_STORED
    assert after.revision == before.revision


async def test_an_unguard_on_the_default_placement_writes_nothing_and_keeps_the_revision(
    plain: tuple[Harness, FakeMemoryStore],
) -> None:
    """ADR-0431 §4:1: on a record at anyone the act would change neither the reach nor a
    setter a score can hold, so it writes nothing and answers the standing placement,
    ``Placement()``, with no setter and no instant; ADR-0219 §1's revision, stamped fresh
    on every write, is the store saying none landed.
    """
    harness, store = plain
    await _seed(store, Placement())
    before = await store.get(_RECORD)
    assert before is not None

    released = await harness.engine.unguard(_RECORD)

    after = await store.get(_RECORD)
    assert after is not None
    assert released == Placement()
    assert after.placement == Placement()
    assert after.revision == before.revision


async def test_an_act_that_writes_nothing_leaves_the_stored_revision_alone(
    plain: tuple[Harness, FakeMemoryStore],
) -> None:
    """§7's "neither does an act whose whole effect would be to rewrite a placement it
    does not change", read at the store rather than at the return value.

    The shared suite pins that a second ``unguard`` *returns* the first's value; only the
    store can say whether anything was written. An implementation that rewrote the
    identical placement would return the right value and still stamp a fresh
    ``revision`` (ADR-0219 §1) — which is not cosmetic: it would invalidate a
    conditional write another caller had computed against the record, turning an act
    that did nothing into an act that makes someone else's act fail.
    """
    harness, store = plain
    await _seed(store, Placement())
    await harness.engine.unguard(_RECORD)
    settled = await store.get(_RECORD)
    assert settled is not None

    again = await harness.engine.unguard(_RECORD)

    after = await store.get(_RECORD)
    assert after is not None
    assert after.revision == settled.revision
    assert again == settled.placement


# --- §7's window, where the act writes nothing (ADR-0431 §4:1) ---------------


async def test_a_derivation_landing_after_the_read_is_left_standing() -> None:
    """ADR-0431 §4:1, against §7's disclosure: with a derivation landing between the act's
    read and where its write was, the act on the default placement writes nothing, so the
    derivation stands and nothing writes reach ``ANYONE`` over it; the act answers the
    placement it read.
    """
    store = _RacingStore(lands=_DERIVED, races=1)
    async for harness in _engine(store):
        await _seed(store, Placement())

        answered = await harness.engine.unguard(_RECORD)

        assert store.raced == 1
        assert answered == Placement()
        assert await _standing(store) == _DERIVED_STORED


# --- §7's read discipline ----------------------------------------------------


async def test_an_act_follows_the_stored_placement_and_not_a_rendered_one(
    plain: tuple[Harness, FakeMemoryStore],
) -> None:
    """§10's read-discipline arm, and §7's "each act decides §3's precedence over the
    record it read in the call that writes it, never over one read earlier".

    The sequence is the one a surface actually produces: a listing shows the record
    carrying a ``PROPOSED`` placement, the owner is offered an ``unguard`` against that,
    the derivation lands while they are reading, and the act is then performed. It
    leaves ``DERIVED`` and writes nothing. ``AssistantEngine.forget`` carries the same
    ruling for its own window over the same store, and ADR-0197 §7's confirmation is
    not a writer's lock — this ADR does not make it one.
    """
    harness, store = plain
    await _seed(store, _PROPOSED)
    rendered = await _standing(store)
    # ADR-0417 §9's note: a PROPOSED setter comes back DERIVED.
    assert rendered.set_by is PlacementSetter.DERIVED

    # The derivation lands between the render and the answer.
    await store.write_atomic([MemoryWrite(record=_record(_DERIVED), mode=MemoryWriteMode.UPSERT)])

    answered = await harness.engine.unguard(_RECORD)

    assert answered == _DERIVED_STORED
    assert await _standing(store) == _DERIVED_STORED


async def test_an_act_on_a_record_the_store_no_longer_holds_answers_none(
    plain: tuple[Harness, FakeMemoryStore],
) -> None:
    """The same window, one step further: the record is **gone** by the time of the act.

    ``None`` and not an error, on ``forget``'s own reading of the case, and not a
    ``MemoryStoreStaleError`` either: nothing was attempted, because the act's own read
    found nothing to decide over. ADR-0219 §3 makes a deleted row a *stale* conditional
    write for a caller that computed one, and this shows the act never gets that far.
    """
    harness, store = plain
    await _seed(store, Placement())
    assert await store.delete(_RECORD) is True

    assert await harness.engine.unguard(_RECORD) is None
