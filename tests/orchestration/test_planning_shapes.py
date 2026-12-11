"""The shapes planning is shown, carrying what each block's people are read from (ADR-0394 §2:1).

The phases' glue fills each as it reads the records: a window item's score, a story's
summary version's score and what its standing is built from, another work's view's inputs'
labels and scores, a suggestion's score. None of it changes what planning renders.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Final

import pytest
from said_support import built, people_in, scored
from story_support import AT, OWNER_ONLY, episode, memory_of
from test_person_block import BOUNDED as PERSON_BOUNDED
from test_person_block import _field
from test_person_block import _World as _People
from test_phase_path_stories import _BOUNDED, _World
from understanding_support import OWNERS_SIGHT

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelIdentity,
    MessageAuthor,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProfileField,
    SupportOrigin,
    TranscriptMessage,
    converted_score,
    said_score,
    scores_together,
)
from ai_assistant.orchestration.cut import BuiltFrom, people_of
from ai_assistant.orchestration.phase_path import place_window
from ai_assistant.orchestration.said import Recorded
from ai_assistant.orchestration.understanding import LineMessage, TranscriptWindow
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE, FakeMemoryStore
from ai_assistant.testing.scores import NO_ONES_STAMPS, OWNERS_STAMPS, with_its_parts

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
NO_ONE: Final = PeopleSet.no_one()
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
NO_ONES: Final = Placement(reach=NO_ONE, set_by=PlacementSetter.OWNER_ACT, set_at=AT)


def _transcript(position: int, placement: Placement) -> TranscriptMessage:
    return TranscriptMessage(
        conversation_id="c-1",
        position=position,
        written_at=AT - timedelta(minutes=5),
        author=MessageAuthor.USER,
        text="Find a campsite.",
        device_id="phone",
        message_id=f"m-{position}",
        score=(
            # ADR-0417 §9: a reach of no one converts to its speaker alone, so a message
            # nobody sees is Unknown's stamp with no viewers.
            NO_ONES_STAMPS
            if not placement.reach.is_anyone and not placement.reach.people
            else converted_score(OWNERS_SAY, LOWERS_NOTHING, placement)
        ),
    )


def test_a_window_item_carries_its_message_s_people() -> None:
    window = TranscriptWindow(
        conversation=CHAT,
        messages=(
            _transcript(1, NO_ONES),
            LineMessage(
                position=2,
                written_at=AT,
                author=MessageAuthor.USER,
                text="hi",
                people=scored(OWNER),
            ),
            LineMessage(position=3, written_at=AT, author=MessageAuthor.USER, text="quoted"),
        ),
        input_messages=(_transcript(4, OWNERS_SCORE),),
    )
    items = place_window(window).items
    assert [
        (one.text, one.is_input, None if one.people is None else one.people.people) for one in items
    ] == [
        ("Find a campsite.", False, NO_ONE),
        ("hi", False, OWNER),
        ("quoted", False, None),
        ("Find a campsite.", True, OWNER),
    ]


async def test_a_story_read_for_planning_carries_its_summary_s_score_and_standing_s() -> None:
    memory = await memory_of(episode("a-1", placement=OWNER_ONLY))
    world = _World(memory)
    trip = await world.story("a-1", "now")
    await world.tidied(trip, "A camping trip.")

    read = await world.reads.read(
        "now",
        sight=OWNERS_SIGHT,
        understanding=None,
        audience=_BOUNDED,
        owner_records=True,
        deadline=None,
    )

    (story,) = read.stories
    assert story.summary_score is not None
    assert story.summary_score.people == OWNER
    assert story.standing_from is not None
    assert people_of(story.standing_from) == OWNER


async def test_a_story_view_for_a_look_up_carries_its_scores_too() -> None:
    """A story read's view is a fetch's, counted as one (ADR-0394 §2:4): its summary's
    score and its standing's are read as a briefing's are."""
    world = _World(FakeMemoryStore(now=lambda: AT))
    trip = await world.story("a-1")
    await world.tidied(trip, "A camping trip.")

    view = await world.reads.view(trip, sight=OWNERS_SIGHT, audience=_BOUNDED, owner_records=True)

    assert view is not None
    assert view.summary_score is not None
    assert view.summary_score.people == OWNER
    assert view.standing_from is not None


async def test_a_peer_read_carries_what_its_view_is_built_from() -> None:
    from test_matters import _matters, _running  # noqa: PLC0415 — the running-work harness

    state = _running("c-1", "5d1f0c2e-8a3b-4c7d-9e6f-1a2b3c4d5e6f", order=1)
    matters = _matters([state])
    held = state.capture
    assert held is not None
    assert held.written is not None
    processing = held.written.processing_record
    assert processing is not None
    labelled = with_its_parts(
        held.written.model_copy(
            update={
                "processing_record": processing.model_copy(
                    update={
                        "trigger": processing.trigger.model_copy(
                            update={
                                "score": said_score(
                                    processing.trigger.say, processing.trigger.level, (ANYONE,)
                                )
                            }
                        )
                    }
                )
            }
        )
    )
    await matters._stores.memory(OWNERS_SIGHT).add(labelled)

    read = await matters.peer_read(
        state.activation_id or "", owner_records=True, sight=OWNERS_SIGHT
    )

    assert read is not None
    assert people_of(BuiltFrom(read[1])) == OWNER
    assert ANYONE in people_in(read[1])


async def test_a_suggestion_carries_its_record_s_score() -> None:
    people = _People()
    await people.people.record_suggestion(
        OWNER_PERSON_ID,
        _field(ProfileField.ADDRESS, "Robin", SupportOrigin.USER_MESSAGE),
        score=OWNERS_STAMPS,
    )
    block = await people.blocks.assemble(OWNER_PERSON_ID, supply=PERSON_BOUNDED, sight=OWNERS_SIGHT)
    assert block is not None
    assert [None if one.score is None else one.score.people for one in block.suggestions] == [OWNER]


def test_a_built_from_s_people_are_the_meet_of_its_parts() -> None:
    assert people_of(BuiltFrom()) == ANYONE
    assert people_of(built(ANYONE, OWNER)) == OWNER
    assert people_of(built(OWNER, NO_ONE)) == NO_ONE


async def test_every_score_a_story_read_takes_shares_one_allowance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0394 §6:2: however many summaries planning reads, the count's reads stop once."""
    import asyncio  # noqa: PLC0415 — one case's clock
    from typing import Any  # noqa: PLC0415

    from ai_assistant.orchestration import read_allowance  # noqa: PLC0415

    monkeypatch.setattr(read_allowance, "READ_ALLOWANCE", 0.2)
    world = _World(FakeMemoryStore(now=lambda: AT))
    for _ in range(4):
        story = await world.story("now")
        await world.tidied(story, "A camping trip.")

    async def stalled(*_args: object, **_kwargs: object) -> Any:
        await asyncio.sleep(60)

    world.stories.summary_versions = stalled  # type: ignore[method-assign]  # never answers
    loop = asyncio.get_running_loop()
    began = loop.time()
    read = await world.reads.read(
        "now",
        sight=OWNERS_SIGHT,
        understanding=None,
        audience=_BOUNDED,
        owner_records=True,
        deadline=began + 600,
    )

    assert loop.time() - began < 0.6
    assert len(read.stories) == 4
    assert {one.summary_score for one in read.stories} == {Recorded.unread()}


async def test_no_score_read_begins_once_the_allowance_has_passed() -> None:
    """A store that absorbs cancellation would run a begun read whole, so none is begun."""
    import asyncio  # noqa: PLC0415 — one case's clock
    from typing import Any  # noqa: PLC0415

    from ai_assistant.orchestration.story_links import summary_score  # noqa: PLC0415

    world = _World(FakeMemoryStore(now=lambda: AT))
    story = await world.story("a-1")
    await world.tidied(story, "A camping trip.")
    asked: list[object] = []
    read = world.stories.summary_versions

    async def counted(*args: Any, **kwargs: Any) -> Any:
        asked.append(args)
        return await read(*args, **kwargs)

    world.stories.summary_versions = counted  # type: ignore[method-assign]  # count its reads
    past = asyncio.get_running_loop().time() - 1

    score = await summary_score(world.stories.bound(OWNERS_SIGHT), story, 1, until=past)

    assert score == Recorded.unread()
    assert asked == []


async def test_a_standing_is_built_from_its_story_s_and_each_related_story_s_header() -> None:
    """ADR-0394 §2:1: its relations and member counts are read from those headers.

    Each related story the read holds: a parent story whose privacy is no one, which names
    neither the owner nor anyone, the owner's sight does not hold from ADR-0420's PI-a
    (ADR-0442 §14's row A4), so its header is no part of the standing, where on ``main``
    the owner's sight held it by its derived home and the standing took in its no one.
    """
    from story_support import story as story_member  # noqa: PLC0415

    from ai_assistant.core.types import StoryActor  # noqa: PLC0415

    memory = await memory_of(episode("a-1"))
    world = _World(memory)
    trip = await world.story("a-1", "now")
    parent = await world.stories.create(
        [story_member(trip)],
        actor=StoryActor.OWNER,
        # ADR-0417 §9's note: a person's reach of no one comes back that person alone, so
        # the owner's story below every cut takes a stamp whose viewers name no one too.
        score=scores_together(OWNERS_STAMPS, NO_ONES_STAMPS),
    )
    assert parent.story_id is not None

    read = await world.reads.read(
        "now", sight=OWNERS_SIGHT, understanding=None, audience=_BOUNDED, owner_records=True
    )

    standing = next(one for one in read.stories if one.story_id == trip)
    assert standing.standing_from is not None
    assert NO_ONE not in standing.standing_from.people
    assert people_of(standing.standing_from) == PeopleSet.owner()
