"""ADR-0300 §6 and ADR-0304 §4: understanding's candidate stories and the story-links stage.

The candidates (§6:1-§6:4) and the stage (§6:12-§6:13) over the canonical fakes, apart
from any engine; what a pass records is in ``test_engine_story_links.py``, and what the
prompt renders in ``test_understanding_stories.py``.
"""

from __future__ import annotations

import asyncio
import itertools
from datetime import timedelta
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import (
    AT,
    OWNER_ONLY,
    activation,
    address,
    episode,
    failing,
    memory_of,
    story,
)
from understanding_support import OWNERS_SIGHT, bound_stores

from ai_assistant.core.errors import MemoryStoreError, StoryStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    Placement,
    RecordHome,
    Say,
    StageOutcome,
    StoryActor,
    StoryChange,
    StoryNoteAuthor,
    StoryRefusalReason,
    StorySummaryDraft,
    StorySummaryLine,
    StorySummaryVersionName,
    Sureness,
    converted_score,
)
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply, UnboundedAudienceSupply
from ai_assistant.orchestration.story_links import StoryCandidates, StoryLinksStage
from ai_assistant.orchestration.story_privacy import SummaryVisibility
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE, FakeMemoryStore, FakeStoryStore
from ai_assistant.testing.scores import placed_home_stamps, rescored

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ai_assistant.core.protocols import StoryStore
    from ai_assistant.core.types import MemoryRecord, StoryHeader, StoryMember, StoryViewPage

BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
UNBOUNDED: Final = UnboundedAudienceSupply(speakable_attested_sources=frozenset())

#: A stranger's say at none: what a work holding no person's voice writes under.
STRANGERS_SAID: Final = (Say.a_stranger(), Sureness.NONE)


def _stories() -> FakeStoryStore:
    ids = count(1)
    return FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids)}")


def _stage(stories: StoryStore, memory: FakeMemoryStore | None = None) -> StoryLinksStage:
    """The stage over ``stories``, and a memory store holding no episode unless given."""
    return StoryLinksStage(stores=bound_stores(memory or FakeMemoryStore(now=lambda: AT), stories))


async def _story(stories: FakeStoryStore, *members: StoryMember) -> str:
    outcome = await stories.create(
        members,
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert outcome.story_id is not None
    return outcome.story_id


def _candidates(  # noqa: PLR0913 — the two stores and §6's four numbers
    stories: FakeStoryStore,
    memory: FakeMemoryStore,
    *,
    limit: int = 5,
    lines: int = 3,
    notes: int = 2,
    episodes: int = 2,
) -> StoryCandidates:
    return StoryCandidates(
        stores=bound_stores(memory, stories),
        limit=limit,
        lines=lines,
        notes=notes,
        episodes=episodes,
    )


# --- the candidates: which stories, in which order (§6:1) --------------------------


async def test_the_window_s_stories_are_candidates_in_the_window_s_order_each_once() -> None:
    stories = _stories()
    first = await _story(stories, activation("a-1"))
    second = await _story(stories, activation("a-2"))
    third = await _story(stories, activation("a-2"), activation("a-1"))
    window = (episode("a-1"), episode("a-2"))
    memory = await memory_of(*window)

    candidates = await _candidates(stories, memory).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    # a-1's stories come first, newest first as the store returns them, then a-2's
    # that are not already candidates.
    assert [view.story_id for view in candidates.views] == [third, first, second]
    assert not candidates.unreadable


async def test_the_candidates_stop_at_the_limit() -> None:
    stories = _stories()
    for index in range(4):
        await _story(stories, activation(f"a-{index}"))
    window = tuple(episode(f"a-{index}") for index in range(4))
    memory = await memory_of(*window)

    candidates = await _candidates(stories, memory, limit=2).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    assert len(candidates.views) == 2


async def test_recall_s_stories_join_after_the_window_s_and_are_not_repeated() -> None:
    stories = _stories()
    windowed = await _story(stories, activation("a-1"))
    recalled = await _story(stories, activation("a-9"))
    window = (episode("a-1"),)
    memory = await memory_of(*window)

    candidates = await _candidates(stories, memory).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED, recalled=(windowed, recalled)
    )

    assert [view.story_id for view in candidates.views] == [windowed, recalled]


async def test_the_place_window_s_stories_come_first_then_the_window_s_then_recall_s() -> None:
    """ADR-0303 §7:9: the place window's linked activations' stories, newest item first."""
    stories = _stories()
    windowed = await _story(stories, activation("a-1"))
    older = await _story(stories, activation("p-1"))
    newer = await _story(stories, activation("p-2"), activation("a-1"))
    recalled = await _story(stories, activation("a-9"))
    window = (episode("a-1"),)
    memory = await memory_of(*window)

    candidates = await _candidates(stories, memory).assemble(
        window,
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        recalled=(recalled, older),
        place=("p-2", "p-1"),
    )

    assert [view.story_id for view in candidates.views] == [newer, older, windowed, recalled]


async def test_the_place_window_s_stories_stop_at_the_limit_too() -> None:
    stories = _stories()
    first = await _story(stories, activation("p-1"))
    second = await _story(stories, activation("p-2"))
    await _story(stories, activation("a-1"))
    window = (episode("a-1"),)
    memory = await memory_of(*window)

    candidates = await _candidates(stories, memory, limit=2).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED, place=("p-1", "p-2")
    )

    assert [view.story_id for view in candidates.views] == [first, second]


async def test_a_running_activation_s_stories_are_candidates() -> None:
    """ADR-0303 §7:7: an activation still running, whose episode is open, may be linked."""
    stories = _stories()
    running = await _story(stories, activation("p-1"))
    memory = await memory_of(episode("p-1", open_=True))

    candidates = await _candidates(stories, memory).assemble(
        (), sight=OWNERS_SIGHT, audience=BOUNDED, place=("p-1",)
    )

    assert [view.story_id for view in candidates.views] == [running]


async def test_an_episode_recording_no_activation_belongs_to_no_story() -> None:
    stories = _stories()
    await _story(stories, activation("a-1"))
    legacy = episode("a-1").model_copy(update={"processing_record": None})
    memory = await memory_of(legacy)

    candidates = await _candidates(stories, memory).assemble(
        (legacy,), sight=OWNERS_SIGHT, audience=BOUNDED
    )

    assert candidates.views == ()


# --- the short view (§6:2, §6:3) ----------------------------------------------------


async def _summarised(
    stories: FakeStoryStore, story_id: str, *lines: str, outside: bool = False
) -> tuple[int, ...]:
    """Write one note per line and a summary of those lines, taking the notes in."""
    ids = []
    for text in lines:
        written = await stories.append_note(
            story_id,
            text,
            author=StoryNoteAuthor.PLANNING,
            written_during="a-1",
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        assert written.note is not None
        ids.append(written.note.note_id)
    state = await stories.current_summary(story_id)
    assert state is not None
    draft = StorySummaryDraft(
        lines=tuple(StorySummaryLine(text=text) for text in lines),
        took_in_notes=tuple(ids),
        outside=outside,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    written_summary = await stories.write_summary(story_id, draft, as_of=state.as_of)
    assert written_summary.refusal is None
    return tuple(ids)


async def test_a_short_view_is_the_first_lines_the_newest_notes_and_the_latest_episodes() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("a-2"), activation("a-3"))
    await _summarised(stories, trip, "A camping trip to Riverside.", "Leaning to Sunday.", "Canoe?")
    for text in ("first pending", "second pending", "third pending"):
        await stories.append_note(
            trip,
            text,
            author=StoryNoteAuthor.PLANNING,
            written_during="a-2",
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
    window = (episode("a-1"),)
    memory = await memory_of(episode("a-1"), episode("a-2"), episode("a-3"))

    candidates = await _candidates(stories, memory, lines=2).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (view,) = candidates.views
    assert [line.text for line in view.lines] == [
        "A camping trip to Riverside.",
        "Leaning to Sunday.",
    ]
    assert [note.text for note in view.notes] == ["third pending", "second pending"]
    assert [record.id for record in view.episodes] == [address("a-3"), address("a-2")]


async def test_short_views_reads_the_named_stories_in_order_once_each() -> None:
    """ADR-0307 §6:1: planning's short views are read as a candidate's are.

    A story the store does not hold is left out, and one named twice is read once.
    """
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    car = await _story(stories, activation("a-2"))
    await _summarised(stories, trip, "A camping trip.")
    await _summarised(stories, car)
    memory = await memory_of(episode("a-1"), episode("a-2"))

    views = await _candidates(stories, memory).short_views(
        [car, "story:gone", trip, car],
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        visibility=SummaryVisibility(owner_records=True),
    )

    assert [view.story_id for view in views] == [car, trip]
    assert [view.written for view in views] == [True, True]
    assert [[line.text for line in view.lines] for view in views] == [[], ["A camping trip."]]
    assert [[record.id for record in view.episodes] for view in views] == [
        [address("a-2")],
        [address("a-1")],
    ]


async def test_short_views_follow_the_visibility_they_are_given() -> None:
    """ADR-0304 §4, ADR-0305 §4: the summary withheld and the notes absent alike."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("a-2"))
    await _summarised(stories, trip, "A camping trip.")
    await stories.append_note(
        trip,
        "my own words",
        author=StoryNoteAuthor.OWNER,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    memory = await memory_of(episode("a-1"), episode("a-2", placement=OWNER_ONLY))

    (view,) = await _candidates(stories, memory).short_views(
        [trip],
        sight=OWNERS_SIGHT,
        audience=UNBOUNDED,
        visibility=SummaryVisibility(owner_records=False),
    )

    assert (view.lines, view.notes, view.withheld, view.notes_withheld) == ((), (), True, True)
    assert view.written
    assert [record.id for record in view.episodes] == [address("a-1")]


async def test_the_latest_episodes_are_the_latest_by_occurrence_not_by_link_order() -> None:
    """A merge appends the absorbed story's members (ADR-0289 §3), old or not."""
    stories = _stories()
    recent = await _story(stories, activation("r-1"), activation("r-2"))
    old = await _story(stories, activation("o-1"), activation("o-2"))
    await stories.merge(old, recent, actor=StoryActor.OWNER)
    earlier = AT - timedelta(days=30)
    memory = await memory_of(
        episode("r-1", at=AT - timedelta(hours=2)),
        episode("r-2", at=AT - timedelta(hours=1)),
        episode("o-1", at=earlier),
        episode("o-2", at=earlier + timedelta(hours=1)),
    )
    window = (episode("r-2", at=AT - timedelta(hours=1)),)

    (view,) = (
        await _candidates(stories, memory).assemble(window, sight=OWNERS_SIGHT, audience=BOUNDED)
    ).views

    assert [record.id for record in view.episodes] == [address("r-2"), address("r-1")]


async def test_a_member_relinked_while_the_members_are_read_is_shown_once() -> None:
    """A member unlinked and linked again between two pages comes back on the later one."""
    stories = _stories()
    members = [activation(f"a-{index:03}") for index in range(101)]
    trip = await _story(stories, *members)
    pages = stories.view
    calls = count()

    async def relinking(story_id: str, **kwargs: Any) -> StoryViewPage | None:
        page = await pages(story_id, **kwargs)
        if not next(calls):
            # After the first page: the newest episode's member moves to the end.
            await stories.unlink(trip, [members[0]], actor=StoryActor.OWNER)
            await stories.link(trip, [members[0]], actor=StoryActor.OWNER)
        return page

    stories.view = relinking  # type: ignore[method-assign]  # an interleaving point
    records = [
        episode(member.id, at=AT - timedelta(minutes=index)) for index, member in enumerate(members)
    ]
    window = (records[0],)
    memory = await memory_of(*records)

    (view,) = (
        await _candidates(stories, memory).assemble(window, sight=OWNERS_SIGHT, audience=BOUNDED)
    ).views

    assert [record.id for record in view.episodes] == [address("a-000"), address("a-001")]


async def test_a_story_with_no_summary_shows_its_pending_notes_and_episodes() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    await stories.append_note(
        trip,
        "check the dog policy",
        author=StoryNoteAuthor.OWNER,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    window = (episode("a-1"),)
    memory = await memory_of(*window)

    (view,) = (
        await _candidates(stories, memory).assemble(window, sight=OWNERS_SIGHT, audience=BOUNDED)
    ).views

    assert view.lines == ()
    assert [note.text for note in view.notes] == ["check the dog policy"]
    assert [record.id for record in view.episodes] == [address("a-1")]


async def test_an_open_episode_is_not_shown_and_a_note_fetches_nothing() -> None:
    """ADR-0303 §2:4: the activation a note was written during is read by no rule."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("a-2"), activation("a-3"))
    await stories.append_note(
        trip,
        "during the open one",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-2",
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    await stories.append_note(
        trip,
        "during an older one",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-3",
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    window = (episode("a-1"),)
    memory = await memory_of(
        episode("a-1"), episode("a-2", open_=True), episode("a-3", at=AT - timedelta(days=1))
    )

    candidates = await _candidates(stories, memory, episodes=1).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (view,) = candidates.views
    assert [note.text for note in view.notes] == ["during an older one", "during the open one"]
    assert [record.id for record in view.episodes] == [address("a-1")]
    # ADR-0282 §2:7-§2:8: only what was chosen, admitted, is fetched and recorded.
    assert (candidates.fetched, candidates.missing) == ((address("a-1"),), ())


# --- ADR-0304 §4's privacy minimum (ADR-0303 §3:9) -----------------------------------


async def test_an_unbounded_audience_is_shown_no_note_and_no_summary_and_is_told() -> None:
    """ADR-0303 §3:9 for a note, ADR-0304 §4:1-§4:2 for the summary: owner records."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("a-2"))
    await _summarised(stories, trip, "shared line", "another shared line", outside=True)
    await stories.append_note(
        trip,
        "my own words",
        author=StoryNoteAuthor.OWNER,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    window = (episode("a-1"),)
    memory = await memory_of(episode("a-1"), episode("a-2", placement=OWNER_ONLY))

    unbounded = await _candidates(stories, memory).assemble(
        window, sight=OWNERS_SIGHT, audience=UNBOUNDED
    )
    bounded = await _candidates(stories, memory).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (seen,) = unbounded.views
    assert (seen.lines, seen.outside, seen.notes, seen.withheld) == ((), False, (), True)
    # ADR-0305 §4: the view is to say nothing about its notes.
    assert seen.notes_withheld
    assert [record.id for record in seen.episodes] == [address("a-1")]
    # §6:3 with ADR-0282 §2:8: the refused episode is neither fetched nor recorded.
    assert address("a-2") not in (*unbounded.fetched, *unbounded.missing)
    (whole,) = bounded.views
    assert [line.text for line in whole.lines] == ["shared line", "another shared line"]
    assert whole.outside
    assert not whole.withheld
    assert [note.text for note in whole.notes] == ["my own words"]
    assert not whole.notes_withheld
    assert [record.id for record in whole.episodes] == [address("a-2"), address("a-1")]


@pytest.mark.parametrize(
    ("audience", "withheld"), [(UNBOUNDED, True), (BOUNDED, False)], ids=["unbounded", "bounded"]
)
async def test_a_story_with_no_note_is_withheld_its_notes_alike(
    audience: BoundedAudienceSupply | UnboundedAudienceSupply, *, withheld: bool
) -> None:
    """ADR-0305 §4: the pass decides it, never whether the story holds a note."""
    stories = _stories()
    await _story(stories, activation("a-1"))
    window = (episode("a-1"),)
    memory = await memory_of(*window)

    (seen,) = (
        await _candidates(stories, memory).assemble(window, sight=OWNERS_SIGHT, audience=audience)
    ).views

    assert seen.notes == ()
    assert seen.notes_withheld is withheld


async def _episodes_summary(
    stories: FakeStoryStore,
    story_id: str,
    *episodes: str,
    read: tuple[StorySummaryVersionName, ...] = (),
) -> int:
    """Write a summary taking in ``episodes`` and no note, recorded as having read ``read``."""
    state = await stories.current_summary(story_id)
    assert state is not None
    written = await stories.write_summary(
        story_id,
        StorySummaryDraft(
            lines=(StorySummaryLine(text="A camping trip to Riverside."),),
            took_in_episodes=episodes,
            read_pages=read,
            outside=False,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        ),
        as_of=state.as_of,
    )
    assert written.version is not None, written
    return written.version.version


async def test_an_unbounded_audience_is_told_a_summary_was_withheld_whatever_is_behind_it() -> None:
    """ADR-0304 §4:3: a summary every episode behind which it may see is withheld still."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    await _episodes_summary(stories, trip, "a-1")
    window = (episode("a-1"),)
    memory = await memory_of(*window)

    (seen,) = (
        await _candidates(stories, memory).assemble(window, sight=OWNERS_SIGHT, audience=UNBOUNDED)
    ).views

    assert (seen.lines, seen.outside, seen.withheld) == ((), False, True)


@pytest.mark.parametrize("held", ["open", "forgotten"])
async def test_a_summary_is_shown_whatever_a_version_took_in(held: str) -> None:
    """ADR-0304 §4:3, §5: no episode a version took in withholds it, forgotten or not.

    Taken in by an earlier version and by the current one: still open, which no model
    is shown (ADR-0286 §6), or no longer held at all.
    """
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("a-2"), activation("a-3"))
    await _episodes_summary(stories, trip, "a-2")
    await _episodes_summary(stories, trip, "a-1", "a-3")
    window = (episode("a-1"),)
    behind_it = {
        "open": (episode("a-2", open_=True), episode("a-3", open_=True)),
        "forgotten": (),
    }[held]
    memory = await memory_of(episode("a-1"), *behind_it)

    candidates = await _candidates(stories, memory).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (seen,) = candidates.views
    assert [line.text for line in seen.lines] == ["A camping trip to Riverside."]
    assert not seen.withheld
    # Nothing behind the summary is looked up for it, chosen or recorded (ADR-0282 §2:7).
    assert address("a-2") not in (*candidates.fetched, *candidates.missing)


async def test_a_summary_whose_episode_is_forgotten_between_the_reads_is_still_shown() -> None:
    """Chosen on the first read, gone on the second fetch: missing, and the summary stands."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    await _episodes_summary(stories, trip, "a-1")
    window = (episode("a-1"),)
    memory = await memory_of(*window)
    reading = memory.get_many
    reads = count()

    async def forgetting(record_ids: Sequence[str]) -> Mapping[str, MemoryRecord]:
        found = await reading(record_ids)
        if not next(reads):
            assert await memory.delete(address("a-1"))
        return found

    memory.get_many = forgetting  # type: ignore[method-assign]  # an interleaving point

    candidates = await _candidates(stories, memory).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (seen,) = candidates.views
    assert (seen.withheld, seen.episodes) == (False, ())
    assert [line.text for line in seen.lines] == ["A camping trip to Riverside."]
    assert (candidates.fetched, candidates.missing) == ((address("a-1"),), (address("a-1"),))


async def test_a_summary_recorded_as_having_read_another_s_is_shown_and_reads_no_log() -> None:
    """ADR-0304 §3:4: ``read_pages`` is history no rule reads, and no version log is read."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    other = await _story(stories, activation("b-1"))
    shown_for_a_flag = await _episodes_summary(stories, other, "b-1")
    await _episodes_summary(
        stories, trip, "a-1", read=(StorySummaryVersionName(story=other, version=shown_for_a_flag),)
    )
    window = (episode("a-1"),)
    # b-1 forgotten, and every version log unreadable: neither is asked about.
    memory = await memory_of(episode("a-1"))
    unreadable = failing(stories, "summary_versions")

    candidates = await _candidates(unreadable, memory, limit=1).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    (seen,) = candidates.views
    assert seen.story_id == trip
    assert not seen.withheld
    assert not candidates.unreadable


# --- a story store that cannot be read (§6:4) ----------------------------------------


@pytest.mark.parametrize("read", ["stories_of", "current_summary", "view"])
async def test_a_story_store_error_leaves_no_candidates_and_says_so(read: str) -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    # A summary, so every one of the three reads is made.
    await _summarised(stories, trip, "A camping trip.")
    window = (episode("a-1"),)
    memory = await memory_of(*window)
    stories = failing(stories, read)

    candidates = await _candidates(stories, memory).assemble(
        window, sight=OWNERS_SIGHT, audience=BOUNDED
    )

    assert (candidates.views, candidates.unreadable) == ((), True)


@pytest.mark.parametrize(
    ("limit", "notes", "episodes"), [(0, 2, 2), (5, 0, 2), (5, 3, 2), (5, 2, 3)]
)
def test_the_short_view_s_numbers_are_bounded(limit: int, notes: int, episodes: int) -> None:
    with pytest.raises(ValueError, match="ADR-0300"):
        StoryCandidates(
            stores=bound_stores(FakeMemoryStore(now=lambda: AT), _stories()),
            limit=limit,
            lines=3,
            notes=notes,
            episodes=episodes,
        )


# --- the story-links stage (§6:12, §6:13) --------------------------------------------


async def _view(stories: FakeStoryStore, story_id: str) -> StoryViewPage:
    view = await stories.view(story_id)
    assert view is not None
    return view


async def _lines_of(stories: FakeStoryStore, story_id: str) -> list[tuple[StoryChange, str | None]]:
    page = await stories.log(story_id)
    assert page is not None
    return [(line.change, None if line.member is None else line.member.id) for line in page.lines]


async def test_a_story_the_run_links_into_is_met_with_the_work_s_score() -> None:
    """ADR-0393 §4:4, §4:5: a story the work's link changes takes the meet of its score and
    the work's, though it was scored for anyone."""
    stories = _stories()
    created = await stories.create(
        [activation("a-1")],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), Placement()),
    )
    assert created.story_id is not None

    decision = await _stage(stories).record(
        [story(created.story_id)],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.linked == (created.story_id,)
    header = await stories.header(created.story_id)
    assert header is not None
    assert header.placement.reach == OWNERS_SCORE.reach  # ADR-0417 §9: no instant


async def test_a_story_link_links_the_activation_with_the_understanding_actor() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-1"))

    decision = await _stage(stories).record(
        [story(trip)],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert (decision.outcome, decision.linked, decision.started) == (
        StageOutcome.DONE,
        (trip,),
        None,
    )
    log = await stories.log(trip)
    assert log is not None
    added = log.lines[-1]
    assert (added.change, added.member, added.actor, added.trigger) == (
        StoryChange.ADDED,
        activation("now"),
        StoryActor.UNDERSTANDING,
        "now",
    )


async def test_a_link_to_a_merged_story_follows_it_to_where_it_went() -> None:
    stories = _stories()
    absorbed = await _story(stories, activation("a-1"))
    middle = await _story(stories, activation("a-2"))
    last = await _story(stories, activation("a-3"))
    await stories.merge(absorbed, middle, actor=StoryActor.OWNER)
    await stories.merge(middle, last, actor=StoryActor.OWNER)

    decision = await _stage(stories).record(
        [story(absorbed)],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.linked == (last,)
    assert (StoryChange.ADDED, "now") in await _lines_of(stories, last)


async def test_every_merge_is_followed_however_long_the_chain() -> None:
    stories = _stories()
    chain = [await _story(stories, activation(f"a-{index}")) for index in range(70)]
    for absorbed, into in itertools.pairwise(chain):
        await stories.merge(absorbed, into, actor=StoryActor.OWNER)

    decision = await _stage(stories).record(
        [story(chain[0])],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert (decision.linked, decision.refused) == ((chain[-1],), ())


async def test_two_activations_linking_one_unstoried_episode_start_one_story() -> None:
    """§6:12's read-then-create, run for two activations at once, starts one story."""
    stories = _stories()
    reads = stories.stories_of

    async def yielding(member: StoryMember) -> tuple[StoryHeader, ...]:
        # Read first, then hand the loop to the other activation: between this read
        # and this run's create, the other reads the same "no story". Without the
        # stage's serialization this starts two stories.
        found = await reads(member)
        await asyncio.sleep(0)
        return found

    stories.stories_of = yielding  # type: ignore[method-assign]  # an interleaving point
    stage = _stage(stories, await memory_of(episode("e-1")))

    first, second = await asyncio.gather(
        stage.record(
            [activation("e-1")],
            sight=OWNERS_SIGHT,
            home=RecordHome.owners(),
            activation_id="a",
            placement=OWNERS_SCORE,
            said=(OWNERS_SAY, Sureness.NORMAL),
            senders=(),
            requesters=(),
            facts_recorded=True,
        ),
        stage.record(
            [activation("e-1")],
            sight=OWNERS_SIGHT,
            home=RecordHome.owners(),
            activation_id="b",
            placement=OWNERS_SCORE,
            said=(OWNERS_SAY, Sureness.NORMAL),
            senders=(),
            requesters=(),
            facts_recorded=True,
        ),
    )

    assert first.started is not None
    assert (second.started, second.linked) == (None, (first.started,))
    assert [entry.member for entry in (await _view(stories, first.started)).entries] == [
        activation("e-1"),
        activation("a"),
        activation("b"),
    ]


async def test_an_earlier_episode_s_stories_take_the_activation() -> None:
    stories = _stories()
    first = await _story(stories, activation("a-1"))
    second = await _story(stories, activation("a-1"), activation("a-2"))

    decision = await _stage(stories).record(
        [activation("a-1"), story(first)],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.linked == (second, first)
    assert decision.started is None


async def test_earlier_episodes_in_no_story_start_one_story_with_the_activation() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-9"))
    memory = await memory_of(episode("a-1"), episode("a-2"))

    decision = await _stage(stories, memory).record(
        [activation("a-1"), story(trip), activation("a-2")],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.started is not None
    assert decision.linked == (trip,)
    view = await stories.view(decision.started)
    assert view is not None
    assert [entry.member for entry in view.entries] == [
        activation("a-1"),
        activation("a-2"),
        activation("now"),
    ]
    assert {entry.actor for entry in view.entries} == {StoryActor.UNDERSTANDING}


@pytest.mark.parametrize(
    "home", [RecordHome.owners(), RecordHome.shared()], ids=["owners", "no-one's-work"]
)
async def test_a_story_the_run_starts_takes_the_home_it_is_handed(home: RecordHome) -> None:
    """ADR-0383 §4:1, ADR-0386 §2:2: the home whom the activation's work is for gives."""
    stories = _stories()
    memory = await memory_of(rescored(episode("a-1"), home=home))

    # ADR-0417 §6's row, §9:2: the story carries the work's score, its home derived, so a
    # work of the shared things holds no owner's voice.
    said = (OWNERS_SAY, Sureness.NORMAL) if home == RecordHome.owners() else STRANGERS_SAID
    decision = await _stage(stories, memory).record(
        [activation("a-1")],
        sight=OWNERS_SIGHT,
        home=home,
        activation_id="now",
        placement=OWNERS_SCORE,
        said=said,
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.started is not None
    header = await stories.header(decision.started)
    assert header is not None
    assert header.home == home


async def test_no_links_write_nothing() -> None:
    stories = _stories()

    decision = await _stage(stories).record(
        (),
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert (decision.outcome, decision.linked, decision.started) == (StageOutcome.DONE, (), None)
    assert (await stories.stories()).stories == ()


async def test_a_refused_link_is_recorded_and_the_rest_goes_on() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-1"))

    decision = await _stage(stories).record(
        [story("story:missing"), story(trip)],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.DONE
    assert [refusal.reason for refusal in decision.refused] == [StoryRefusalReason.UNKNOWN_STORY]
    assert decision.linked == (trip,)


async def test_a_story_store_error_is_a_failed_decision_carrying_it() -> None:
    stories = _stories()
    created = await stories.create(
        [activation("a-1")],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert created.story_id is not None
    stories = failing(stories, "link")

    decision = await _stage(stories).record(
        [story(created.story_id)],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.FAILED
    assert isinstance(decision.error, StoryStoreError)


async def test_a_link_into_a_story_of_another_home_is_refused_and_the_rest_goes_on() -> None:
    """ADR-0383 §4:7: a work for no one's episode is the shared things'; an owner's story is
    not its home, whether named or reached through an earlier episode, and gets nothing."""
    stories = _stories()
    owners = await _story(stories, activation("a-1"))
    shared = await stories.create(
        [activation("a-2")],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.shared(), OWNERS_SCORE),
    )
    assert shared.story_id is not None

    decision = await _stage(stories).record(
        [story(owners), activation("a-1"), story(shared.story_id)],
        sight=OWNERS_SIGHT,
        home=RecordHome.shared(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.DONE
    assert [(one.reason, one.story_id) for one in decision.refused] == [
        (StoryRefusalReason.ANOTHER_HOME, owners),
        (StoryRefusalReason.ANOTHER_HOME, owners),
    ]
    assert decision.linked == (shared.story_id,)
    assert [entry.member for entry in (await _view(stories, owners)).entries] == [activation("a-1")]


async def test_a_link_to_a_merged_story_is_judged_where_it_went() -> None:
    """A merged story is followed through the store's refusal, and its target judged."""
    stories = _stories()
    absorbed = await _story(stories, activation("a-1"))
    into = await _story(stories, activation("a-2"))
    await stories.merge(absorbed, into, actor=StoryActor.OWNER)

    decision = await _stage(stories).record(
        [story(absorbed)],
        sight=OWNERS_SIGHT,
        home=RecordHome.shared(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert [(one.reason, one.story_id) for one in decision.refused] == [
        (StoryRefusalReason.ANOTHER_HOME, into)
    ]
    assert decision.linked == ()


async def test_a_start_holding_an_earlier_episode_of_another_home_starts_nothing() -> None:
    """ADR-0383 §4:7: the episodes a start holds are named by understanding's output, so
    one of another home than the activation's refuses the start, and nothing is written;
    the activation is still linked where the rest of its links go."""
    stories = _stories()
    trip = await _story(stories, activation("a-9"))
    memory = await memory_of(episode("a-1"), rescored(episode("s-1"), home=RecordHome.shared()))

    decision = await _stage(stories, memory).record(
        [activation("a-1"), activation("s-1"), story(trip)],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.DONE
    assert decision.started is None
    assert [(one.reason, one.story_id) for one in decision.refused] == [
        (StoryRefusalReason.ANOTHER_HOME, None)
    ]
    assert decision.linked == (trip,)
    assert [header.story_id for header in (await stories.stories()).stories] == [trip]


@pytest.mark.parametrize(
    ("earlier_home", "starts"),
    [(RecordHome.shared(), True), (RecordHome.owners(), False)],
    ids=["of-the-story-s-home", "of-the-work-s-home"],
)
async def test_a_start_judges_its_episodes_against_the_home_its_minting_score_derives(
    earlier_home: RecordHome, *, starts: bool
) -> None:
    """ADR-0383 §4:7: a story's members are of the story's home, not of the work's.

    A work whose say is a stranger's alone, at none from its start, mints a story whose
    score derives the shared things (ADR-0417 §9:2), as its own episode does: an earlier
    episode of the shared things starts it, one of the owner's domain is refused
    ``another_home`` before anything is written. (Its own episode of the owner's domain
    is :func:`test_a_start_judges_the_activation_s_own_episode_against_the_story_s_home`.)
    """
    stories = _stories()
    memory = await memory_of(rescored(episode("a-1"), home=earlier_home))

    decision = await _stage(stories, memory).record(
        [activation("a-1")],
        sight=OWNERS_SIGHT,
        home=RecordHome.shared(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(Say.a_stranger(), Sureness.NONE),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.DONE
    if starts:
        assert decision.started is not None
        assert decision.refused == ()
        header = await stories.header(decision.started)
        assert header is not None
        assert header.home == RecordHome.shared()
    else:
        assert decision.started is None
        assert [(one.reason, one.story_id) for one in decision.refused] == [
            (StoryRefusalReason.ANOTHER_HOME, None)
        ]
        assert (await stories.stories()).stories == ()


async def test_a_start_judges_the_activation_s_own_episode_against_the_story_s_home() -> None:
    """ADR-0383 §4:7, ADR-0431 §2:4 (the final round's architecture 4 and adversarial 3 on
    tree ``d8db10566bc8``): an owner's episode written before a join lowered its work to
    none keeps the owner's stamp and its home (ADR-0435 §3:2), while the story its work
    would now mint, a stranger's at none, derives the shared things. An earlier episode of
    the shared things passes, and the start is still refused ``another_home``: the story
    would name the activation's own episode, of another home. No story is written."""
    stories = _stories()
    memory = await memory_of(episode("now"), rescored(episode("s-1"), home=RecordHome.shared()))

    decision = await _stage(stories, memory).record(
        [activation("s-1")],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(Say.a_stranger(), Sureness.NONE),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.DONE
    assert decision.started is None
    assert [(one.reason, one.story_id) for one in decision.refused] == [
        (StoryRefusalReason.ANOTHER_HOME, None)
    ]
    assert (await stories.stories()).stories == ()


async def test_a_start_of_earlier_episodes_of_its_own_home_starts_as_before() -> None:
    stories = _stories()
    memory = await memory_of(episode("a-1"))

    decision = await _stage(stories, memory).record(
        [activation("a-1")],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.started is not None
    assert [entry.member for entry in (await _view(stories, decision.started)).entries] == [
        activation("a-1"),
        activation("now"),
    ]


async def test_a_start_holding_an_episode_with_no_record_is_refused_and_writes_nothing() -> None:
    """ADR-0383 §4:7, §4:8: the stage cannot judge the home of an episode it does not hold,
    so it writes none, refusing it as a story call refuses one (ADR-0289 §4); the work's
    own activation, whose episode it does not read, is not judged."""
    stories = _stories()
    memory = await memory_of(episode("a-1"))

    decision = await _stage(stories, memory).record(
        [activation("a-1"), activation("a-gone"), activation("now")],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.DONE
    assert decision.started is None
    assert [(one.reason, one.member) for one in decision.refused] == [
        (StoryRefusalReason.UNKNOWN_ACTIVATION, activation("a-gone"))
    ]
    assert (await stories.stories()).stories == ()


async def test_a_memory_store_error_is_a_failed_decision_carrying_it() -> None:
    stories = _stories()

    decision = await _stage(stories, FakeMemoryStore(now=lambda: AT, failure="down")).record(
        [activation("a-1")],
        sight=OWNERS_SIGHT,
        home=RecordHome.owners(),
        activation_id="now",
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, Sureness.NORMAL),
        senders=(),
        requesters=(),
        facts_recorded=True,
    )

    assert decision.outcome is StageOutcome.FAILED
    assert isinstance(decision.error, MemoryStoreError)
    assert (await stories.stories()).stories == ()
