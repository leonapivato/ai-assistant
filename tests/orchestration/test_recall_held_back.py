"""What a bounded recall held back is said beside what it kept (ADR-0353 §8:2, ADR-0394 §4:5).

A find a bounded run's keeping holds back takes its slot and is not kept, so no reader of
what recall returns is handed it; :attr:`Recalled.held_back` says which kinds were, so a
section reading recall's decision says only what stays true. Only a find that would
otherwise have been kept counts; with no keeping, nothing is ever held back.

A memory and an episode are kinds a bound store returns, so the floor keeping's people limb
no longer holds one back (ADR-0449 §5:2, ADR-0457 §2:1): the cases below hold a find back on
the voices' limb (:data:`VOICES`), which still keeps every kind.
"""

from __future__ import annotations

import math
from typing import Final

import pytest
from test_recall import AT, BOUNDED, CUE, _episode, _fact, _provenance, _stage, _store
from understanding_support import OWNERS_SIGHT

from ai_assistant.core.types import (
    BeliefBand,
    EpisodicMemory,
    Memory,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecallOutcome,
    RecordHome,
    Say,
    Sureness,
)
from ai_assistant.orchestration.cut import BlockKind, Keeping
from ai_assistant.orchestration.said import Said
from ai_assistant.testing.memories import memory_in_band
from ai_assistant.testing.scores import OWNERS_SAY, message_score, with_its_parts

pytestmark = pytest.mark.anyio

#: A cut of anyone, as a work in a chat set to anyone takes: the owner's finds are below.
CUT: Final = Keeping(bound=PeopleSet.anyone(), against="cut")
OWNERS: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.OWNER_ACT, set_at=AT)
#: The same cut with the voices' ground deciding at the owner at normal: what the owner
#: says at weak is below it (ADR-0409 §2:1, §2:5).
VOICES: Final = Keeping(
    bound=PeopleSet.anyone(), against="cut", said=Said(say=Say.owner(), level=Sureness.NORMAL)
)


def _weak_fact(
    memory_id: str,
    content: str = "The dentist appointment is on Friday.",
    *,
    band: BeliefBand = BeliefBand.ASSERTED,
) -> Memory:
    """Anyone's memory in ``band``, said by the owner at weak."""
    return memory_in_band(memory_id, content, band, placement=Placement(), level=Sureness.WEAK)


def _weak_episode(episode_id: str) -> EpisodicMemory:
    """Anyone's episode, said by the owner at weak."""
    return with_its_parts(
        EpisodicMemory(
            score=message_score(
                home=RecordHome.owners(),
                placement=Placement(),
                say=OWNERS_SAY,
                level=Sureness.WEAK,
            ),
            id=episode_id,
            content="The dentist appointment was booked.",
            occurred_at=AT,
            provenance=_provenance(MemorySource.OBSERVED),
        )
    )


async def test_a_held_back_memory_and_episode_are_said_beside_what_is_kept() -> None:
    stage = _stage(
        await _store(
            _fact("m-plain"),
            _weak_fact("m-weak", "The dentist appointment is about Ada."),
            _weak_episode("e-weak"),
        ),
        limit=5,
    )

    recalled = await stage.recall(
        CUE, sight=OWNERS_SIGHT, audience=BOUNDED, deadline=math.inf, keeping=VOICES
    )

    assert [item.id for item in recalled.result.items] == ["m-plain"]
    assert recalled.held_back == {BlockKind.MEMORY, BlockKind.EPISODE}


async def test_the_cut_holds_back_no_memory_or_episode_below_it() -> None:
    """ADR-0449 §5:2, ADR-0457 §2:1: the people limb is removed over a memory and an
    episode, kinds a bound store returns, so the owner's are kept and none is said to be
    held back. On ``main`` the floor keeping's people limb held both back."""
    stage = _stage(
        await _store(
            _fact("m-plain"),
            _fact("m-secret", "The dentist appointment is about Ada.", placement=OWNERS),
            _episode("e-secret", placement=OWNERS),
        ),
        limit=5,
    )

    recalled = await stage.recall(
        CUE, sight=OWNERS_SIGHT, audience=BOUNDED, deadline=math.inf, keeping=CUT
    )

    assert sorted(item.id for item in recalled.result.items) == [
        "e-secret",
        "m-plain",
        "m-secret",
    ]
    assert recalled.held_back == frozenset()


async def test_a_recall_whose_every_find_was_held_back_found_nothing_and_says_so() -> None:
    stage = _stage(await _store(_weak_fact("m-weak")))

    recalled = await stage.recall(
        CUE, sight=OWNERS_SIGHT, audience=BOUNDED, deadline=math.inf, keeping=VOICES
    )

    assert recalled.result.outcome is RecallOutcome.NOTHING_FOUND
    assert recalled.held_back == {BlockKind.MEMORY}


@pytest.mark.parametrize("keeping", [None, CUT], ids=["no-keeping", "nothing-below"])
async def test_nothing_is_held_back_where_nothing_is_below(keeping: Keeping | None) -> None:
    """With no keeping, while the mode counts, a find of anyone's is kept as it is today;
    so too under a keeping nothing it found is below."""
    records = [_fact("m-plain")]
    if keeping is None:
        records.append(_fact("m-secret", "The dentist appointment is Ada's.", placement=OWNERS))
    stage = _stage(await _store(*records))

    recalled = await stage.recall(
        CUE, sight=OWNERS_SIGHT, audience=BOUNDED, deadline=math.inf, keeping=keeping
    )

    assert len(recalled.result.items) == len(records)
    assert recalled.held_back == frozenset()


@pytest.mark.parametrize(
    ("cap", "held_back"), [(1, frozenset()), (2, frozenset({BlockKind.MEMORY}))]
)
async def test_a_find_the_cap_left_out_anyway_is_not_said_to_be_held_back(
    cap: int, held_back: frozenset[BlockKind]
) -> None:
    """Only a find that would otherwise have been kept: one past the second run's cap
    would not have been, so nothing is held back; within it, it is."""
    stage = _stage(
        await _store(
            _fact("m-plain"),
            _weak_fact("m-weak", "The dentist appointment is Ada's.", band=BeliefBand.DERIVED),
        ),
        limit=5,
    )

    recalled = await stage.recall_again(
        CUE,
        (),
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        deadline=math.inf,
        passed_over=frozenset(),
        cap=cap,
        keeping=VOICES,
    )

    assert [item.id for item in recalled.result.items] == ["m-plain"]
    assert recalled.held_back == held_back
