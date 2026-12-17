"""A window message's link to an episode the work's sight leaves out (ADR-0420 §6:6).

Pre-review A-B3. From PI-b3b a work's sight carries a ``covers`` bound made from its starting
privacy, so a store bound to it returns only records whose privacy covers it (ADR-0449 §4:1,
ADR-0420 §6:3), and ADR-0420 §6:6 has it give "no count, no label and no name of a record left
out". A held message of a place window links to the episode of the activation that took it in
or wrote it, which planning names by its ``E`` label (ADR-0303 §7:1, §5:6). The line's window
already links a hub's line "only where the sight returns that activation's episode" (ADR-0420
§6:12); the coordinator's ruling for every route: the link is kept only where the pass holds
the episode, so a held message whose episode the bound memory store leaves out is shown with
no link and no label. Pinned here: the hub chat's window (``ChatReader``, by the bookkeeping and
by the effect records) and an approval's context item (``Engine._approval_context``, checked in
the approve's work by ``Engine._approval_link``). Planning's ``_Request._item`` renders the link
it is handed and is not changed.

Each case was driven on this branch only; ``main`` is read, never run.
"""

from __future__ import annotations

import asyncio
from typing import Final

import pytest
from exchange_support import section, tags
from phases_support import (
    chat_turn,
    open_conversation,
    phases_harness,
    replying,
    said,
    until,
)
from sight_support import sight_of
from story_support import episode
from test_chat_reader import _SETTLE, _WRITER_A, _WRITER_B, _seeded, _Writers
from test_engine import AT
from test_phases_approvals import _ask, _frozen, _held, _Planner, _tap, _until_requests
from test_phases_approvals import _harness as _approvals_harness

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    EpisodicMemory,
    MemoryWrite,
    PlanningExchange,
    RecordHome,
    RoundResponse,
    Viewers,
    privacy_of,
    scores_together,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.chat import ChatInput, ChatReader
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeConversationStore,
    FakeMemoryStore,
    FakePlaceSettingsStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.scores import placed_home_stamps

pytestmark = pytest.mark.anyio

ANYONE: Final = Viewers.anyone()
OWNER_ALONE: Final = Viewers.named((OWNER_PERSON_ID,))
#: The earlier turn, whose episode a case restamps at the owner alone.
EARLIER: Final = "Book the canoe for Saturday."
#: The turn whose planning is read.
LATER: Final = "And the paddles?"
#: The heading of the place window in planning's briefing.
WINDOW: Final = "## Stimulus origin knowledge"


async def _at_the_owner_alone(memory: FakeMemoryStore, address: str) -> None:
    """Restamp the episode at ``address`` at the owner alone, as a later narrowing leaves it."""
    stored = await memory.get(address)
    assert isinstance(stored, EpisodicMemory)
    # A stamp at the owner alone taken in beside those it holds narrows its privacy.
    owners = placed_home_stamps(RecordHome.owners(), OWNERS_SCORE)
    narrowed = stored.model_copy(update={"score": scores_together(stored.score, owners)})
    await memory.write_atomic([MemoryWrite(record=narrowed)])


def _window_links(planning: FakeToolCallingCompleter, words: str) -> list[dict[str, str | None]]:
    """The place window's message tags of each planning round of the work ``words`` started."""
    found: list[dict[str, str | None]] = []
    for call in planning.calls:
        briefing = call.exchange.briefing
        if words not in section(briefing, "# The stimulus"):
            continue
        for one in tags(section(briefing, WINDOW), "message"):
            found.append({"text": one.text, "episode": one.get("episode")})
    return found


@pytest.mark.parametrize("left_out", [True, False], ids=["left-out", "held"])
async def test_a_b3_the_hub_chat_links_a_message_only_where_its_episode_is_held(
    *, left_out: bool
) -> None:
    """ADR-0420 §6:6, the hub chat's route (``ChatReader._links``, ``_held_links``). The
    narrowing is ADR-0461's row T7 (in draft).

    The chat set to anyone, a turn there, its episode at the owner alone (restamped so, as a
    later narrowing leaves it). The next turn's work, its ``covers`` bound anyone, is shown
    the earlier message, held at anyone, and its memory store bound to its sight leaves the
    earlier episode out. ``main`` (read): the reader linked each message to the activation
    that took it in or wrote it by the bookkeeping and the effect record alone, so planning
    named the episode by its label while the keeping held the episode itself back. From
    PI-b3b the reader keeps a link only where the memory store bound to the work's sight
    returns its episode: the message is shown with no ``episode`` label. In the owner's own
    chat, where the sight holds the episode, the link stays as on ``main``."""
    memory = FakeMemoryStore(now=lambda: AT)
    settings = FakePlaceSettingsStore()
    planning = replying()
    harness = phases_harness(planning, memory=memory, place_settings=settings)
    conversation = await open_conversation(harness)
    if left_out:
        await settings.set_starting_viewers(f"conversation:{conversation}", ANYONE)
    _, earlier = await chat_turn(harness, EARLIER, conversation=conversation)
    if left_out:
        await _at_the_owner_alone(memory, earlier.id)
    stored = await memory.get(earlier.id)
    assert stored is not None
    assert privacy_of(stored.score) == OWNER_ALONE, "the premise: the episode's privacy"

    await chat_turn(harness, LATER, conversation=conversation, message_id="m-2")

    shown = [one for one in _window_links(planning, LATER) if one["text"] == EARLIER]
    assert shown, "the premise: the earlier message is held and shown"
    labels = {one["episode"] for one in shown}
    if left_out:
        assert labels == {None}
    else:
        assert None not in labels


async def _reader_links(memory: FakeMemoryStore) -> dict[int, str]:
    """The links of ``test_chat_reader``'s default conversation's window, read through
    ``memory``: A took in 1 and wrote 2 and 3; B took in 4 and wrote 5; 6 waits."""
    store = FakeConversationStore(now=lambda: AT)
    conversation = await _seeded(store)
    taken: list[ChatInput] = []
    tasks: list[asyncio.Future[None]] = []

    async def activate(one: ChatInput) -> bool:
        taken.append(await reader.windowed(one, sight=sight_of(at=AT)))
        return False

    reader = ChatReader(
        conversations=store,
        activate=activate,
        spawn=lambda work: tasks.append(asyncio.ensure_future(work)),
        closing=lambda: False,
        mint=lambda: "00000000-0000-4000-8000-00000000000c",
        window_size=3,
        stores=BoundStores(
            memory=memory,
            stories=FakeStoryStore(now=lambda: AT),
            conversations=store,
            plans=FakePlanStore(now=lambda: AT),
        ),
        written=_Writers({2: _WRITER_A, 3: _WRITER_A, 5: _WRITER_B}),
    )
    reader.notice(conversation)
    await asyncio.wait_for(asyncio.gather(*tasks), _SETTLE)
    (one,) = taken
    assert one.window is not None
    assert [message.position for message in one.window.messages] == [3, 4, 5]
    return dict(one.window.links)


async def test_a_b3_the_reader_keeps_a_bookkeeping_or_effect_link_only_to_a_held_episode() -> None:
    """ADR-0420 §6:6, the hub chat's route at the reader (``ChatReader._window``,
    ``_held_links``); the narrowing is ADR-0461's row T7 (in draft). A's episode is held and
    B's is not returned by the memory store bound to the work's sight (here, never written).
    ``main`` (read): the window linked 3 to A by the effect record, 4 to B by the bookkeeping
    and 5 to B by the effect record, as ``test_chat_reader`` pins with both held. From PI-b3b
    only 3 is linked, by either route; and a memory store that cannot be read links nothing,
    the turn still read."""
    memory = FakeMemoryStore(now=lambda: AT)
    await memory.add(episode(_WRITER_A))

    assert await _reader_links(memory) == {3: _WRITER_A}
    assert await _reader_links(FakeMemoryStore(now=lambda: AT, failure="down")) == {}


async def _asks(exchange: PlanningExchange) -> RoundResponse:
    """The person's work asks for a yes in its first round, and ends."""
    return RoundResponse(calls=(_ask(),)) if not exchange.steps else RoundResponse()


@pytest.mark.parametrize("left_out", [True, False], ids=["left-out", "held"])
async def test_a_b3_an_approvals_context_links_its_asking_episode_only_where_it_is_held(
    *, left_out: bool
) -> None:
    """ADR-0420 §6:6, the approvals' route (``Engine._approval_context``, ``_approval_link``).
    The narrowing is ADR-0461's row T7 (in draft).

    The chat set to anyone and the mark kept, so the request is scored at anyone and the
    approve's work's ``covers`` bound is anyone (ADR-0449 §3:1, §4:1). The asking work's
    episode, frozen, is restamped at the owner alone before the tap. ``main`` (read):
    ``_approval_context`` read the asking episode unbound and linked the context item to
    it, so the approve's planning named it by its label while the episode window, read
    through the work's sight, left the episode out. From PI-b3b the link is kept only where
    the memory store bound to the approve's work's sight returns the asking episode: the
    request is shown, with no ``episode`` label. Not restamped, the episode is held and the
    request names it by the label its short view is shown under, as on ``main``."""
    planner = _Planner(_asks)
    settings = FakePlaceSettingsStore()
    harness = _approvals_harness(planner, place_settings=settings)
    harness.engine._records_mark = True
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await settings.set_starting_viewers(f"conversation:{conversation}", ANYONE)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (request,) = await _until_requests(harness, 1)
        assert privacy_of(request.score) == ANYONE, "the premise: the approve's covers bound"
        asking = await _frozen(harness, str(request.activation_id))
        if left_out:
            await _at_the_owner_alone(harness.memory, asking.id)
        await _tap(harness, request)

        async def pushed() -> bool:
            return (await _held(harness, str(request.id))).pushed_to is not None

        await until(pushed, what="the outcome to be pushed")
        approval_id = (await _held(harness, str(request.id))).pushed_to
        assert approval_id is not None
        await _frozen(harness, approval_id)
    finally:
        await harness.engine.aclose()

    briefing = planner.approval[0].briefing
    (context,) = tags(briefing, "message")
    assert context.text is not None
    assert "You asked me to book the table." in context.text, "the premise: the request"
    shown = [one.get("label") for one in tags(briefing, "episode")]
    if left_out:
        assert context.get("episode") is None
        assert shown == []
    else:
        assert context.get("episode") is not None
        assert shown == [context.get("episode")]
