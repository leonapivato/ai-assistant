"""The shapes widened to carry what a block's people are read from (ADR-0394 §2:1).

A candidate story's short view carries its summary version's score; another work's
in-progress entry its inputs' labels and its episode's score; a line's message the people
its window read it from. None of it changes what any of them renders.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import AT, OWNER_ONLY, activation, episode, failing, memory_of
from telegram_support import CHAT, REFERENCE, text
from test_matters import _running
from test_telegram_reader import _Line, _line_episode
from understanding_support import OWNERS_SIGHT, bound_stores

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationEffect,
    ChannelIdentity,
    JoinedInput,
    MessageAuthor,
    PeopleSet,
    RecordedInputMessage,
    RecordHome,
    StoryActor,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    ToolOutcome,
    converted_score,
    said_score,
    scores_together,
)
from ai_assistant.orchestration.channel_kinds import place_of
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.matters import entry_of
from ai_assistant.orchestration.said import Recorded
from ai_assistant.orchestration.story_links import StoryCandidates
from ai_assistant.orchestration.telegram import line_channel
from ai_assistant.orchestration.understanding import LineMessage, WrittenBy
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeMemoryStore,
    FakePlanStore,
    FakeStoryStore,
)
from ai_assistant.testing.scores import placed_home_stamps, rescored, with_its_parts

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

pytestmark = pytest.mark.anyio

BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()


# --- a candidate's summary version's score -----------------------------------------------


def _stories() -> FakeStoryStore:
    ids = iter(range(1, 100))
    return FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids)}")


async def _summarised(stories: FakeStoryStore) -> str:
    outcome = await stories.create(
        (activation("a-1"),),
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert outcome.story_id is not None
    trip = outcome.story_id
    for version in (1, 2):
        state = await stories.current_summary(trip)
        assert state is not None
        written = await stories.write_summary(
            trip,
            StorySummaryDraft(
                lines=(StorySummaryLine(text=f"A trip, version {version}."),),
                outside=False,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            as_of=state.as_of,
        )
        assert written.refusal is None
    await stories.append_note(
        trip,
        "pending",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-1",
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    return trip


def _candidates(stories: FakeStoryStore, memory: FakeMemoryStore) -> StoryCandidates:
    return StoryCandidates(
        stores=bound_stores(memory, stories), limit=5, lines=3, notes=2, episodes=2
    )


async def test_a_short_view_carries_the_score_of_the_version_that_wrote_its_summary() -> None:
    stories = _stories()
    await _summarised(stories)
    memory = await memory_of(episode("a-1"))

    candidates = await _candidates(stories, memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (view,) = candidates.views
    assert view.summary_score is not None
    assert view.summary_score.people == OWNER


async def test_a_version_log_that_cannot_be_read_scores_it_no_one_and_shows_the_same() -> None:
    stories = _stories()
    await _summarised(stories)
    memory = await memory_of(episode("a-1"))
    shown = await _candidates(stories, memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED
    )

    unread = await _candidates(failing(stories, "summary_versions"), memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (view,) = unread.views
    assert view.summary_score == Recorded.unread()
    (before,) = shown.views
    assert view.lines == before.lines
    assert view.notes == before.notes
    assert view.episodes == before.episodes
    assert not unread.unreadable


async def test_the_score_is_the_version_s_that_wrote_the_summary_of_many() -> None:
    """One read of that version alone, however many versions the log holds."""
    stories = _stories()
    trip = await _summarised(stories)
    for version in range(3, 8):
        state = await stories.current_summary(trip)
        assert state is not None
        await stories.write_summary(
            trip,
            StorySummaryDraft(
                lines=(StorySummaryLine(text=f"A trip, version {version}."),),
                outside=False,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            as_of=state.as_of,
        )
    asked: list[tuple[int | None, int]] = []
    read = stories.summary_versions

    async def counted(story_id: str, *, cursor: int | None = None, limit: int = 1) -> object:
        asked.append((cursor, limit))
        return await read(story_id, cursor=cursor, limit=limit)

    stories.summary_versions = counted  # type: ignore[method-assign,assignment]  # count this store's reads
    memory = await memory_of(episode("a-1"))
    candidates = await _candidates(stories, memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED
    )
    (view,) = candidates.views
    assert view.summary_version is not None
    assert view.summary_score is not None
    assert view.summary_score.people == OWNER
    assert asked == [(view.summary_version - 1, 1)]


async def test_a_story_with_no_summary_carries_no_summary_score() -> None:
    stories = _stories()
    await stories.create(
        (activation("a-1"),),
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    memory = await memory_of(episode("a-1"))
    candidates = await _candidates(stories, memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED
    )
    (view,) = candidates.views
    assert view.summary_score is None


# --- another work's entry ---------------------------------------------------------------


def test_an_entry_carries_its_work_s_labels_and_its_episode_s_score() -> None:
    state = _running("c-1", "5d1f0c2e-8a3b-4c7d-9e6f-1a2b3c4d5e6f", order=1)
    state.trigger = state.trigger.model_copy(
        update={"score": said_score(state.trigger.say, state.trigger.level, (ANYONE,))}
    )
    state.take_inputs(
        (
            JoinedInput(
                joined_at=AT,
                channel=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
                messages=(
                    RecordedInputMessage(
                        text="and Saturday?",
                        sent_at=AT,
                        score=said_score(OWNERS_SAY, LOWERS_NOTHING, (OWNER,)),
                    ),
                ),
                score=said_score(OWNERS_SAY, LOWERS_NOTHING, (OWNER,)),
            ),
        ),
        merged=(),
    )

    entry = entry_of(state)

    assert entry is not None
    assert entry.labels == (ANYONE, OWNER)
    assert entry.score == OWNER
    # ADR-0417 §6:2 (the final round's architecture 3): the text an entry shows of the work
    # is its inputs', so it carries their scores taken together.
    (joined,) = state.joined
    assert entry.input_score == scores_together(state.trigger.score, joined.score)


# --- a line's message ------------------------------------------------------------------


async def test_a_line_s_messages_carry_the_people_they_were_read_from() -> None:
    """A user's message, the label its input recorded; the assistant's, its own record's
    score (ADR-0420 §6:12, ``test_a_line_is_read_on_its_own_score_not_its_episodes``); a
    message the input quotes, none, as the input's."""
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    labelled = _line_episode(
        "act-a",
        (
            RecordedInputMessage(
                text="Book Friday?",
                sent_at=AT,
                position=20,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        rounds=(("round:1", "Shall I book Friday?"),),
        channel=channel,
    )
    processing = labelled.processing_record
    assert processing is not None
    await memory.add(
        with_its_parts(
            labelled.model_copy(
                update={
                    "score": rescored(labelled, placement=OWNER_ONLY).score,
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
                    ),
                }
            )
        )
    )

    plans = FakePlanStore(now=lambda: AT)
    sent = ActivationEffect(
        id="effect:act-a:21",
        activation_id="act-a",
        round="round:1",
        place=place_of(channel),
        claimed_at=AT,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        text="Shall I book Friday?",
    )
    await plans.claim_activation_effect(sent, match=None)
    await plans.finish_activation_effect(sent.id, ToolOutcome.SUCCEEDED, position=21)
    assert sent.placement.reach == OWNER

    line = _Line(memory=memory, plans=plans)
    line.fake.hold(text(30, "yes", message_id=30))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    window = line.windows[0]
    messages = [one for one in window.messages if isinstance(one, LineMessage)]
    assert [
        (one.position, one.author, None if one.people is None else one.people.people)
        for one in messages
    ] == [
        (20, MessageAuthor.USER, ANYONE),
        (21, MessageAuthor.ASSISTANT, OWNER),
    ]
    inputs = [one for one in window.input_messages if isinstance(one, LineMessage)]
    assert [one.people for one in inputs] == [None]


async def test_a_user_s_message_whose_input_recorded_no_label_takes_its_derived_label() -> None:
    """ADR-0431 §3:1, §3:2: an input's label is the one reach its score derives, anyone
    where it was recorded with none, so its message takes that, not its episode's score."""
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    unlabelled = _line_episode(
        "act-a",
        (
            RecordedInputMessage(
                text="Book Friday?",
                sent_at=AT,
                position=20,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        channel=channel,
    )
    await memory.add(rescored(unlabelled, placement=OWNER_ONLY))

    async def written(
        place: str, activations: Sequence[str], positions: Sequence[int] | None
    ) -> Mapping[int, WrittenBy]:
        return {}

    line = _Line(memory=memory, written=written)
    line.fake.hold(text(30, "yes", message_id=30))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    shown = line.windows[0].messages
    assert [
        None if one.people is None else one.people.people
        for one in shown
        if isinstance(one, LineMessage)
    ] == [ANYONE]


async def test_a_stalled_version_log_read_scores_it_no_one_within_its_allowance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counting never holds the pass up (§6:2): the view is shown as before, in time."""
    import asyncio  # noqa: PLC0415 — one case's clock

    from ai_assistant.orchestration import read_allowance  # noqa: PLC0415 — one case's allowance

    monkeypatch.setattr(read_allowance, "READ_ALLOWANCE", 0.05)
    stories = _stories()
    await _summarised(stories)
    memory = await memory_of(episode("a-1"))
    shown = await _candidates(stories, memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED
    )

    async def stalled(*_args: object, **_kwargs: object) -> Any:
        await asyncio.sleep(60)

    stories.summary_versions = stalled  # type: ignore[method-assign]  # a log that never answers
    loop = asyncio.get_running_loop()
    began = loop.time()
    candidates = await _candidates(stories, memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED
    )

    assert loop.time() - began < 5
    (view,) = candidates.views
    (before,) = shown.views
    assert view.summary_score == Recorded.unread()
    assert (view.lines, view.notes, view.episodes) == (before.lines, before.notes, before.episodes)


async def test_with_too_little_of_the_pass_left_no_score_is_read() -> None:
    """§6:2: under the floor no counting read begins, and the view is shown as before."""
    import asyncio  # noqa: PLC0415 — one case's clock

    stories = _stories()
    await _summarised(stories)
    memory = await memory_of(episode("a-1"))
    asked: list[object] = []
    read = stories.summary_versions

    async def counted(*args: Any, **kwargs: Any) -> Any:
        asked.append(args)
        return await read(*args, **kwargs)

    stories.summary_versions = counted  # type: ignore[method-assign]  # count this store's reads
    loop = asyncio.get_running_loop()
    candidates = await _candidates(stories, memory).assemble(
        (episode("a-1"),), sight=OWNERS_SIGHT, audience=BOUNDED, deadline=loop.time() + 0.1
    )

    (view,) = candidates.views
    assert view.summary_score == Recorded.unread()
    assert view.lines
    assert asked == []


async def test_planning_s_short_views_read_no_score() -> None:
    """Planning's blocks are a later build's: its short views read no version log."""
    stories = _stories()
    trip = await _summarised(stories)
    memory = await memory_of(episode("a-1"))
    asked: list[object] = []
    read = stories.summary_versions

    async def counted(*args: Any, **kwargs: Any) -> Any:
        asked.append(args)
        return await read(*args, **kwargs)

    stories.summary_versions = counted  # type: ignore[method-assign]  # count this store's reads
    from ai_assistant.orchestration.story_privacy import SummaryVisibility  # noqa: PLC0415

    (view,) = await _candidates(stories, memory).short_views(
        (trip,),
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        visibility=SummaryVisibility(owner_records=True),
    )
    assert view.lines
    assert view.summary_score is None
    assert asked == []
