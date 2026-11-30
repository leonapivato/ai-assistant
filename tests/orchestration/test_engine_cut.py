"""The engine takes a work's cut through the holder it reads every store through (ADR-0394 §4)."""

from __future__ import annotations

import asyncio
from typing import Final

import pytest
from story_support import AT, OWNER_ONLY, activation, episode, story
from test_engine import Harness

from ai_assistant.core.types import (
    ActivationUnderstanding,
    ChannelInput,
    NewConversation,
    PeopleSet,
    RecordHome,
    StoryActor,
    TextChannelPayload,
    UnderstandingProducer,
    WholeTextReply,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.testing import OWNERS_SCORE, FakeStoryStore
from ai_assistant.testing.parties import OWNER_SENDER

pytestmark = pytest.mark.anyio

WORK_ID: Final = "3f2b8c1d-6e4a-4b5c-8d7e-9f0a1b2c3d4e"


async def test_a_story_store_handed_in_the_holder_alone_is_read_for_the_cut() -> None:
    """A story store wired only in the holder the engine is handed is read, as wired."""
    harness = Harness()
    engine = harness.engine
    held = engine._stores._stories
    assert isinstance(held, FakeStoryStore)
    created = await held.create(
        (activation("a-1"),),
        home=RecordHome.owners(),
        actor=StoryActor.OWNER,
        placement=OWNERS_SCORE,
    )
    assert created.story_id is not None
    await harness.memory.add(episode("a-1", placement=OWNER_ONLY))
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_SENDER,),
        labels=(PeopleSet.anyone(),),
    )
    version = ActivationUnderstanding(
        version=1,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="hello",
        story_links=(story(created.story_id),),
    )

    await engine._counted_run(state, version, (), deadline=asyncio.get_running_loop().time() + 30)

    assert state.taken_cut is not None
    assert (state.cut, state.taken_cut.unread) == (PeopleSet.owner(), 0)
