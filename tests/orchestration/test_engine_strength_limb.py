"""What a work is shown without asking is shed on the strength limb, through the engine.

ADR-0409 §3:1: the profile and the memories its kept-in-mind slot shows, a pinned memory
among them, are below a cut on the strength limb as any other block is, with no block
exempt and the first pass not narrowed. Driven where the cut's mode decides, a run after
the cut of the owner's own work at normal, the voices' ground deciding for it
(:attr:`~ai_assistant.orchestration.cut.TakenCut.grounds_decide`): a profile naming the owner
at weak is kept back, its block with it, and a pinned memory naming the owner at weak is
kept back beside one at normal, which is shown.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from story_support import AT
from test_engine_cut_filter import _deciding, _shown, _understood

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelInput,
    NewConversation,
    PeopleSet,
    Placement,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
    converted_score,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.cut import TakenCut
from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock
from ai_assistant.orchestration.said import Said
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from ai_assistant.core.types import LevelField, Memory, Sight
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
WORK_ID: Final = "0c4d6b1e-7f2a-4c3d-9e8f-1a2b3c4d5e6f"


def _work() -> ActivationState:
    """The owner's message in their own chat: the owner at normal, its cut taken whole."""
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_SENDER,),
        labels=(OWNER,),
    )
    state.take_cut(TakenCut(people=OWNER, links=0, unread=0, first_pass=(), grounds_decide=True))
    return state


async def _shown_after_the_cut(profile: LevelField, *pinned: Memory) -> str:
    """What an understanding run after the cut renders of the owner's person block."""
    block = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(name="Robin", score=converted_score(OWNERS_SAY, profile, Placement())),
        kept=tuple(KeptInMind(memory=one, pinned=True) for one in pinned),
    )
    harness, model = await _deciding(*pinned)

    class _Blocks:
        async def still_held(self, held: PersonBlock, *, sight: Sight) -> PersonBlock:
            del sight
            return held

    harness.engine._person_blocks = _Blocks()  # type: ignore[assignment]  # the one read a run makes
    state = _work()
    assert state.cut_said == Said(say=OWNERS_SAY, level=Sureness.NORMAL)
    state.person_block_assembled = True
    state.person_block = block
    await _understood(harness, state)
    return _shown(model).content


async def test_a_profile_naming_the_owner_at_weak_is_shed_from_a_work_at_normal() -> None:
    """ADR-0409 §3:1: a profile one field of which a weak link set counts at weak (ADR-0400
    §2:2) and is kept back from a run after the cut of a work at normal, its pinned memories
    with it; the same profile lowering nothing is shown."""
    kept = memory("m-1", "Eats no meat.", placement=OWNERS_SCORE)

    weak = await _shown_after_the_cut(Sureness.WEAK, kept)
    assert "Robin" not in weak
    assert "Eats no meat." not in weak

    owners = await _shown_after_the_cut(LOWERS_NOTHING, kept)
    assert "Robin" in owners
    assert "Eats no meat." in owners


async def test_a_pinned_memory_naming_the_owner_at_weak_is_shed_beside_one_at_normal() -> None:
    """ADR-0409 §3:1: a pinned memory written at weak is kept back as any block is; one the
    owner wrote at normal is shown."""
    weak = memory(
        "m-1", "Call me Robbie.", placement=OWNERS_SCORE, say=OWNERS_SAY, level=Sureness.WEAK
    )
    normal = memory(
        "m-2", "Eats no meat.", placement=OWNERS_SCORE, say=OWNERS_SAY, level=Sureness.NORMAL
    )

    shown = await _shown_after_the_cut(LOWERS_NOTHING, weak, normal)

    assert "Robbie" not in shown
    assert "Eats no meat." in shown
