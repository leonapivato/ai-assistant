"""The engine takes a work's cut through the holder it reads every store through (ADR-0394 §4)."""

from __future__ import annotations

import asyncio
from typing import Any, Final

import pytest
from sight_support import OWNERS_DEFAULT_CHAT
from story_support import AT, OWNER_ONLY, activation, episode, story
from test_engine import Harness

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationUnderstanding,
    ChannelInput,
    NewConversation,
    PeopleSet,
    RecordHome,
    StoryActor,
    TextChannelPayload,
    UnderstandingProducer,
    WholeTextReply,
    converted_score,
    reach_score,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.testing import OWNERS_SCORE, FakeStoryStore
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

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
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert created.story_id is not None
    await harness.memory.add(episode("a-1", placement=OWNER_ONLY))
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_READ,),
        labels=(PeopleSet.anyone(),),
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )
    version = ActivationUnderstanding(
        version=1,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="hello",
        story_links=(story(created.story_id),),
        score=reach_score(None),
    )

    await engine._counted_run(state, version, (), deadline=asyncio.get_running_loop().time() + 30)

    assert state.taken_cut is not None
    # ADR-0412 §3:3: the link is read for its say and level alone; the cut is the floor.
    assert (state.cut, state.taken_cut.unread, len(state.taken_cut.linked)) == (
        PeopleSet.anyone(),
        0,
        1,
    )


async def test_a_stalled_story_read_leaves_the_pass_its_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The cut's reads stop within their allowance, and the stages after run as they would."""
    from ai_assistant.orchestration import read_allowance  # noqa: PLC0415 — one case's allowance

    monkeypatch.setattr(read_allowance, "READ_ALLOWANCE", 0.05)
    harness = Harness()
    engine = harness.engine
    held = engine._stores._stories
    assert isinstance(held, FakeStoryStore)
    created = await held.create(
        (activation("a-1"),),
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert created.story_id is not None

    async def stalled(*_args: object, **_kwargs: object) -> Any:
        await asyncio.sleep(60)

    held.view = stalled  # type: ignore[method-assign]  # a store that never answers
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_READ,),
        labels=(PeopleSet.anyone(),),
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )
    version = ActivationUnderstanding(
        version=1,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="hello",
        story_links=(story(created.story_id),),
        score=reach_score(None),
    )
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 30

    await engine._counted_run(state, version, (), deadline=deadline)

    assert deadline - loop.time() > 25, "the pass keeps its time"
    assert state.taken_cut is not None
    assert (state.cut, state.taken_cut.unread) == (PeopleSet.anyone(), 1)


async def test_an_approval_s_context_item_carries_its_request_s_mark() -> None:
    """ADR-0394 §2:1: an approval's outcome's people are the mark its request records."""
    from datetime import timedelta  # noqa: PLC0415 — one case's instants

    from ai_assistant.core.types import (  # noqa: PLC0415 — one case's request
        ApprovalRequest,
        ApprovalRequestState,
        RequestedCall,
    )
    from ai_assistant.testing import OWNERS_MARK  # noqa: PLC0415
    from ai_assistant.testing.searching import (  # noqa: PLC0415
        DEFAULT_SEARCH_ORIGIN,
        FAKE_WEB_SEARCH,
    )

    request = ApprovalRequest(
        id="approval:1",
        addressees=("person:owner",),
        activation_id="act-asking",
        round="round:asking",
        call=RequestedCall(
            tool=FAKE_WEB_SEARCH,
            values={"origin": DEFAULT_SEARCH_ORIGIN, "query": "hotels in rome"},
        ),
        why="You asked for it.",
        written_at=AT,
        expires_at=AT + timedelta(days=1),
        state=ApprovalRequestState.PENDING,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    harness = Harness()

    brings = await harness.engine._approval_context(request)

    assert brings.context.people is not None
    assert brings.context.people.people == OWNERS_MARK
