"""A digest's shown, written by digesting from its own calls (ADR-0394 §3:2, §3:3).

Each digest's shown is the meet of the people of every block its own calls handed its
model, so two digests of one result run side by side each record their own, never one
the other's or nothing. It is written only once ADR-0393 §4:4 has ended for the running
work; while it holds, none is.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import in_a_work
from story_support import AT
from test_digesting import _DEADLINE, _QUESTION, _reply, _stage

from ai_assistant.core.types import Message, PeopleSet, Placement, Role
from ai_assistant.orchestration.digesting import ActivationLabels
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import Memory
    from ai_assistant.orchestration.digesting import DigestingStage

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()


class _Together:
    """A ``ModelProvider`` that answers no call until two calls are in, both handed."""

    def __init__(self) -> None:
        self._both = asyncio.Barrier(2)

    async def complete(self, messages: Sequence[Message], *, model: str | None = None) -> Message:
        del messages, model
        await self._both.wait()
        return Message(role=Role.ASSISTANT, content=_reply())


async def _digest(stage: DigestingStage, records: tuple[Memory, ...]) -> Any:
    async def fetch() -> tuple[Memory, ...]:
        return records

    return await stage.digest_records(
        fetch,
        result_id="result:1",
        question=_QUESTION,
        labels=ActivationLabels(),
        deadline=_DEADLINE,
    )


async def _side_by_side(*, recorded: bool) -> list[PeopleSet]:
    stage, recorder = _stage(_Together())
    owners = (memory("m-1", "Riverside has space.", placement=OWNERS_SCORE),)
    with in_a_work(at=AT) as state:
        state.records_mark = recorded
        async with asyncio.timeout(5):
            await asyncio.gather(_digest(stage, owners), _digest(stage, owners))
    return [digest.shown for digest, _ in recorder.recorded]


async def test_two_digests_of_one_result_side_by_side_each_record_their_own_shown() -> None:
    """Both models are handed the owner's record before either digest is recorded."""
    assert await _side_by_side(recorded=True) == [OWNER, OWNER]


async def test_while_section_4_4_holds_a_digest_records_no_shown() -> None:
    # ADR-0417 §9: no shown written is a shown of anyone, derived from the digest's score.
    assert await _side_by_side(recorded=False) == [ANYONE, ANYONE]


async def test_a_digest_handed_only_anyone_s_records_is_shown_anyone() -> None:
    stage, recorder = _stage(_Together())
    anyones = (memory("m-2", "Sunday is free.", placement=Placement()),)
    owners = (memory("m-1", "Riverside has space.", placement=OWNERS_SCORE),)
    with in_a_work(at=AT) as state:
        state.records_mark = True
        async with asyncio.timeout(5):
            await asyncio.gather(_digest(stage, anyones), _digest(stage, owners))

    # ADR-0417 §9: a run's shown is its score's reach, anyone included.
    assert sorted(str(digest.shown) for digest, _ in recorder.recorded) == sorted(
        [str(ANYONE), str(OWNER)]
    )
