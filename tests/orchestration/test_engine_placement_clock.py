"""ADR-0217 §7's ``unguard`` against a clock that will not read (issue #1862).

``Engine._placed_at`` reads the injected clock for a placement act's ``set_at`` and
translates a non-conforming reading into ``MemoryStoreError`` — deliberately *not*
``Engine._now``'s ``TraceStoreError``, because §7 declares an **exhaustive** two
errors for ``unguard`` and a third arriving there would falsify that list. ``guard``,
the narrowing act beside it, retired with ADR-0414 §5:7. ADR-0026 §4 is the ground:
"each subsystem translates at its own boundary", and the reading takes "the error of
the stage that read the clock" — this reading exists only to stamp a placement being
written to memory, so it is the write's own error.

**Why here rather than in ``tests/test_clock_seams.py``.** That module drives the
engine's clock seam through ``purge_expired``, the retention sweep, and pins its
error as ``TraceStoreError`` — one label, one error, and its table asserts the
labels are unique. This is the *second* reading of the same engine clock, with a
different translation, and only an act can reach it.

**Why here rather than in ``test_engine_placement_acts.py``.** That module's whole
subject is what an act does over a store nobody has broken; every case there runs
on a valid fixed clock, which is exactly the gap this file fills.

Separate from the shared ``AssistantEngineContract`` for the reason the sibling
module is: ``FakeAssistantEngine.placement_clock`` is an unguarded attribute with
no ``checked_clock`` around it and no translation to mirror (ADR-0026 §7 covers the
fakes, and this one has no clock *seam* — it has a stamp factory a case moves), so
there is nothing on the fake for a shared arm to assert against.

**For the length of the build** (ADR-0431 §4:1) ``unguard`` writes nothing, so no act
reaches ``_placed_at``: the translation's own arms, a failed stamp and its retry, left
with the write, and what stays pins that no reading is taken at all.
"""

from __future__ import annotations

from datetime import UTC, datetime, tzinfo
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

#: The record every case here acts on.
_RECORD = "rec-placement-clock"
_CONTENT = "the user's consultant said the merger is off"


class _Indeterminate(tzinfo):
    """A ``tzinfo`` that is *set* and answers no offset (ADR-0026 §2's step 2).

    Not the same fault as a naive reading and not caught by the same test: the
    value carries a zone, so an implementation checking ``tzinfo is None`` would
    accept it and hand ``astimezone`` a value it would then read as host-local.
    """

    def utcoffset(self, dt: datetime | None) -> None:
        """No determinate offset, which is what the guard rejects."""
        return

    def tzname(self, dt: datetime | None) -> None:
        """Unnamed, as a zone with no offset must be."""
        return

    def dst(self, dt: datetime | None) -> None:
        """No DST rule either."""
        return


#: The three shapes ``_placed_at``'s ``Raises`` enumerates — "naive, indeterminate,
#: or outside the localizable range" — each a genuine ``datetime``, so what refuses
#: them is the guard rather than the annotation. A fourth shape, a reading that is
#: not a ``datetime`` at all, is ``core``'s own step 1 and is pinned in
#: ``tests/core/test_clock.py``; reaching it from here would take a cast whose only
#: effect is to lie to the type checker about the seam's declared contract.
_NON_CONFORMING: tuple[tuple[str, datetime], ...] = (
    ("naive", datetime(2026, 7, 21, 12)),  # noqa: DTZ001 — the naive reading is the subject
    ("indeterminate", datetime(2026, 7, 21, 12, tzinfo=_Indeterminate())),
    ("outside the localizable range", datetime.max.replace(tzinfo=UTC)),
)

#: The act §7 left standing: ``guard`` retired with ADR-0414 §5:7 and ``unguard`` stays
#: (§17:2). Kept as a parametrization so each case names the act it drives.
_ACTS = ("unguard",)


class _WaveringClock:
    """A clock that reads conformingly until a case breaks it, and can be mended.

    ``checked_clock`` is explicit that it validates "per reading, not once at
    construction", on the ground that "a fixture that is aware on its first reading
    and naive on its third is an ordinary test double" — this is that double. It
    matters here rather than being a convenience: an engine wired to a clock that was
    broken from the first reading could not be *started* under this harness, and a
    case that could not seed a live record could not show the stored placement
    surviving the act.
    """

    def __init__(self) -> None:
        """Create a clock reading :data:`AT`, failing nothing."""
        self.reading: datetime = AT
        #: An exception the clock raises **on its own account**, which ADR-0026 §2
        #: keeps outside the guard: "an exception raised by the clock callable itself
        #: propagates unwrapped".
        self.failure: BaseException | None = None

    def __call__(self) -> datetime:
        """The current reading, or the current failure."""
        if self.failure is not None:
            raise self.failure
        return self.reading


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


@pytest.fixture
async def wavering() -> AsyncIterator[tuple[Harness, FakeMemoryStore, _WaveringClock]]:
    """An engine whose own clock a case can break, over a store that is not broken.

    Every collaborator gets its own conforming clock — ``Harness`` defaults each fake
    to a fixed one and passes only this to the engine — so the reading under test is
    the engine's and never one borrowed from a stage it drives. The clock is mended
    before the engine is closed, because a shutdown is not the subject and an
    unreadable clock during the drain would be a second fault in the same case.
    """
    store = FakeMemoryStore(now=lambda: AT)
    clock = _WaveringClock()
    harness = Harness(memory=store, now=clock)
    await harness.engine.start()
    try:
        yield harness, store, clock
    finally:
        clock.reading = AT
        clock.failure = None
        await harness.engine.aclose()


# --- for the length of the build no act reaches the stamp (ADR-0431 §4:1) ----


@pytest.mark.parametrize("act", _ACTS)
@pytest.mark.parametrize(
    "reading",
    [reading for _, reading in _NON_CONFORMING],
    ids=[name for name, _ in _NON_CONFORMING],
)
async def test_an_act_on_the_default_placement_writes_nothing_and_never_reads_the_clock(
    wavering: tuple[Harness, FakeMemoryStore, _WaveringClock],
    reading: datetime,
    act: str,
) -> None:
    """ADR-0431 §4:1: for the length of the build ``unguard`` on a record at anyone
    would change neither the reach nor a setter a score can hold, so it writes nothing
    and answers the standing placement; it never reaches the stamp, so a non-conforming
    reading is never read and raises nothing, and the revision does not move.
    """
    harness, store, clock = wavering
    await _seed(store, Placement())
    before = await store.get(_RECORD)
    assert before is not None

    clock.reading = reading
    answered = await getattr(harness.engine, act)(_RECORD)

    assert answered == Placement()
    after = await store.get(_RECORD)
    assert after is not None
    assert after.placement == Placement()
    assert after.revision == before.revision


@pytest.mark.parametrize("act", _ACTS)
async def test_a_clock_failing_on_its_own_account_is_never_invoked_by_an_act_that_writes_nothing(
    wavering: tuple[Harness, FakeMemoryStore, _WaveringClock],
    act: str,
) -> None:
    """ADR-0431 §4:1: an act on the default placement writes nothing, so a clock that
    fails on its own account is never invoked and its failure never reaches the caller.
    """
    harness, store, clock = wavering
    await _seed(store, Placement())

    clock.failure = ValueError("the clock provider is down")
    answered = await getattr(harness.engine, act)(_RECORD)

    assert answered == Placement()
    held = await store.get(_RECORD)
    assert held is not None
    assert held.placement == Placement()


# --- the stamp is reached only where §7 says the act writes ------------------


@pytest.mark.parametrize("act", _ACTS)
async def test_an_act_that_writes_nothing_never_reads_the_clock_at_all(
    wavering: tuple[Harness, FakeMemoryStore, _WaveringClock],
    act: str,
) -> None:
    """What makes "raised before writing" a statement about §3 rather than luck.

    A ``DERIVED`` placement is §3's closing clause: the act does not lift it, answers
    with the placement the record already carries, and writes nothing. So it does not
    stamp — and an implementation that read the clock before deciding, or that
    stamped a placement it was about to discard, would turn a refusal the owner is
    entitled to into an error, on a record it was never going to touch.
    """
    harness, store, clock = wavering
    derived = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=AT)
    await _seed(store, derived)

    clock.reading = _NON_CONFORMING[0][1]
    answered = await getattr(harness.engine, act)(_RECORD)

    # ADR-0417 §9's note: the stored placement's instant does not come back.
    stored = derived.model_copy(update={"set_at": None})
    assert answered == stored
    held = await store.get(_RECORD)
    assert held is not None
    assert held.placement == stored
