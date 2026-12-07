"""What a work with no sender fetches, kept back below its floor (ADR-0394 §2:4).

Where the mode decides, a fetched record below a work with no sender's floor is left out of
what the fetch shows, record by record, before it renders and before a label is minted; a
result left out whole is shown in its existing empty form, or, where it has none, as
ADR-0353 §8:2 has a section withholding emptied. A work with a sender is never bounded so.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from said_support import built, scored
from story_support import OWNER_ONLY, episode
from structlog.testing import capture_logs
from test_planning import _call, _inputs, _stage

from ai_assistant.core.types import (
    EpisodicMemory,
    Memory,
    PeopleSet,
    Placement,
    PlacementSetter,
    RoundResponse,
    StorySummaryLine,
)
from ai_assistant.orchestration.cut import RUN_DECIDED, Keeping
from ai_assistant.orchestration.planning import (
    CallOutcome,
    CallOutcomeKind,
    EpisodeRead,
    EpisodesFound,
    EpisodeShown,
    MatterShown,
    OlderHistory,
    PeerShown,
    PlaceAuthor,
    PlaceItem,
    PlanningStory,
)
from ai_assistant.orchestration.task_scheduler import StillLive, TaskListing
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import NO_ONES_STAMPS, OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.orchestration.planning import PlannedRound

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
NO_ONES: Final = Placement(
    reach=NO_ONE, set_by=PlacementSetter.OWNER_ACT, set_at=OWNERS_SCORE.set_at
)


def _no_ones[R: EpisodicMemory | Memory](record: R) -> R:
    """``record`` below every cut: ADR-0417 §9's note converts a person's reach of no one
    to that person alone, so a record of no one is stamped :data:`NO_ONES_STAMPS`."""
    copied: object = record.model_copy(update={"score": NO_ONES_STAMPS})
    return copied  # type: ignore[return-value]  # a copy of ``record``, of its own type


#: A work with no sender, its cut and its floor the owner's.
NO_SENDER: Final = Keeping(bound=OWNER, against="cut", fetch_floor=OWNER)
#: A work with a sender: what a fetch returns is bounded by nothing.
SENDER: Final = Keeping(bound=OWNER, against="cut")
#: ADR-0353 §8:2's note, the form a result left out whole takes where it has no empty one.
NOTHING_SHOWN: Final = "Nothing is shown"


async def _report(
    capability: str,
    *,
    keeping: Keeping | None = NO_SENDER,
    briefing: dict[str, Any] | None = None,
    **outcome: Any,
) -> tuple[str, PlannedRound]:
    """The result text of a round's one call, done as ``outcome`` says, and the round."""
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", capability),)), RoundResponse(text="done")
    )
    given = _inputs(keeping=keeping, **(briefing or {}))
    planned = await stage.plan(given)
    fields: dict[str, Any] = {"kind": CallOutcomeKind.DONE, "result_id": "result:1"}
    fields.update(outcome)
    second = await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            outcomes=(CallOutcome(round_id=planned.round.id, call_id="c1", **fields),),
        )
    )
    (result,) = completer.last_call.exchange.steps[-1].report.results
    return result.text, second


def _labels(planned: PlannedRound, kind: Any) -> list[str]:
    return [one.id for one in planned.labels if one.kind is kind]


# --- each result renderer -----------------------------------------------------------------


async def test_a_memory_search_keeps_what_is_not_below_the_floor() -> None:
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415

    records = (
        memory("m-1", "Eats no meat.", placement=OWNERS_SCORE),
        _no_ones(memory("m-2", "The door code is 4512.")),
    )
    text, planned = await _report("search_memories", records=records)
    assert "Eats no meat." in text
    assert "4512" not in text
    assert _labels(planned, LabelKind.MEMORY) == ["m-1"]

    text, _ = await _report("search_memories", records=records[1:])
    assert '"remembered": "none"' in text, "left out whole: the existing empty form"


async def test_a_work_with_a_sender_is_never_bounded_by_its_floor() -> None:
    records = (_no_ones(memory("m-2", "The door code is 4512.")),)
    text, _ = await _report("search_memories", keeping=SENDER, records=records)
    assert "4512" in text


async def test_a_listing_below_the_floor_is_left_out_whole_as_the_empty_listing() -> None:
    from ai_assistant.orchestration.task_scheduler import TaskEntry  # noqa: PLC0415

    task = TaskEntry(
        task_id="task:1",
        state="scheduled",
        falls_due="soon",
        instruction="water the plants",
        outside=False,
        places=(),
        parent="",
        parent_text="",
        author="",
    )
    listing = TaskListing(listed=True, scheduled=(task,))
    kept, _ = await _report("list_tasks", tasks=listing, tasks_from=built(OWNER))
    left, _ = await _report("list_tasks", tasks=listing, tasks_from=built(NO_ONE))

    assert "T1" in kept
    assert "T1" not in left
    assert '"scheduled": "none"' in left
    assert '"running": "none"' in left


def _task(instruction: str) -> Any:
    from ai_assistant.orchestration.task_scheduler import TaskEntry  # noqa: PLC0415

    return TaskEntry(
        task_id="task:left",
        state="scheduled",
        falls_due="soon",
        instruction=instruction,
        outside=False,
        places=(),
        parent="",
        parent_text="",
        author="",
    )


@pytest.mark.parametrize(("people", "shown"), [(OWNER, True), (NO_ONE, False)])
async def test_a_stop_s_set_up_below_the_floor_is_nothing_set_up(
    people: PeopleSet, shown: bool
) -> None:
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415

    peer = PeerShown(
        activation_id="a-peer",
        ended=True,
        stopped=True,
        built_from=built(OWNER),
        set_up=StillLive(tasks=(_task("feed the cat"),)),
    )
    text, planned = await _report("stop_work", peer=peer, tasks_from=built(people))
    assert ("feed the cat" in text) is shown
    assert ("task:left" in _labels(planned, LabelKind.SCHEDULED_TASK)) is shown
    assert ("nothing it set up is still live" in text) is not shown


@pytest.mark.parametrize(("people", "shown"), [(OWNER, True), (NO_ONE, False)])
async def test_a_peer_below_the_floor_is_shown_unread_with_the_call_s_own_outcome(
    people: PeopleSet, shown: bool
) -> None:
    from test_planning_matters import _view  # noqa: PLC0415

    peer = PeerShown(
        activation_id="a-peer",
        ended=True,
        stopped=True,
        view=_view(meaning="the surprise party", notes=()),
        built_from=built(people),
    )
    text, _ = await _report("stop_work", peer=peer)
    assert ("the surprise party" in text) is shown
    assert ("search flats" in text) is shown
    assert ("could not be read" in text) is not shown
    assert "stopped_by_this_call" in text


async def test_an_episode_search_keeps_its_episodes_and_matters_above_the_floor() -> None:
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415

    found = EpisodesFound(
        page=1,
        more=True,
        episodes=(
            EpisodeShown(
                record=episode("a-1", placement=OWNER_ONLY),
                matters=(
                    MatterShown(
                        story_id="story:1",
                        summary_version=1,
                        first_line="A camping trip.",
                        summary_score=scored(OWNER),
                        header_score=OWNER,
                    ),
                    MatterShown(
                        story_id="story:2",
                        summary_version=1,
                        first_line="A surprise.",
                        summary_score=scored(OWNER),
                        header_score=NO_ONE,
                    ),
                ),
            ),
            EpisodeShown(record=_no_ones(episode("a-2"))),
        ),
    )
    text, planned = await _report("search_episodes", episodes=found)
    assert "A camping trip." in text
    assert "A surprise." not in text
    assert _labels(planned, LabelKind.STORY) == ["story:1"]
    assert "activation:a-2" not in _labels(planned, LabelKind.EPISODE)
    assert '"more"' not in text, "a page that kept something back says nothing of more"


async def test_a_look_up_s_matter_whose_summary_is_below_the_floor_is_withheld() -> None:
    found = EpisodesFound(
        page=1,
        episodes=(
            EpisodeShown(
                record=episode("a-1", placement=OWNER_ONLY),
                matters=(
                    MatterShown(
                        story_id="story:1",
                        summary_version=1,
                        first_line="A secret trip.",
                        summary_score=scored(NO_ONE),
                        header_score=OWNER,
                    ),
                ),
            ),
        ),
    )
    text, _ = await _report("search_episodes", episodes=found)
    assert "A secret trip." not in text
    assert "withheld" in text


async def test_an_older_history_page_keeps_what_is_not_below_the_floor() -> None:
    from datetime import UTC, datetime  # noqa: PLC0415

    at = datetime(2026, 10, 1, 9, 0, tzinfo=UTC)
    history = OlderHistory(
        readable=True,
        items=(
            PlaceItem(
                author=PlaceAuthor.USER, text="the owner's words", at=at, people=scored(OWNER)
            ),
            PlaceItem(author=PlaceAuthor.ASSISTANT, text="a secret", at=at, people=scored(NO_ONE)),
        ),
        more=True,
    )
    text, _ = await _report("read_origin_history", history=history)
    assert "the owner's words" in text
    assert "a secret" not in text
    assert '"more"' not in text


async def test_an_episode_read_below_the_floor_shows_nothing() -> None:
    from ai_assistant.core.episode_encoding import project_episode  # noqa: PLC0415
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415

    record = _no_ones(episode("a-1"))
    read = EpisodeRead(
        episode_id=record.id,
        record=record,
        projection=project_episode(record, excerpt_chars=200, owner_records=True),
    )
    text, planned = await _report("read_episode", full=read)
    assert f'"full_record": "{NOTHING_SHOWN}"' in text
    assert record.id in _labels(planned, LabelKind.EPISODE), "beside the label it was read by"


async def test_a_story_read_whose_own_record_is_below_the_floor_shows_nothing() -> None:
    from datetime import UTC, datetime  # noqa: PLC0415

    story = PlanningStory(
        story_id="story:1",
        tidied_at=datetime(2026, 10, 1, tzinfo=UTC),
        changes=1,
        written=True,
        lines=(StorySummaryLine(text="A secret trip."),),
        summary_version=1,
        summary_score=scored(OWNER),
        header_score=NO_ONE,
    )
    text, _ = await _report("read_matter", story=story)
    assert "A secret trip." not in text
    assert f'"value": "{NOTHING_SHOWN}"' in text

    kept, _ = await _report(
        "read_matter", story=replace(story, header_score=OWNER, summary_score=scored(NO_ONE))
    )
    assert "A secret trip." not in kept
    assert 'withheld=\\"yes\\"' in kept, "ruling (a): withheld, as ADR-0304 §4:2 renders one"


async def test_a_raw_result_below_the_floor_shows_nothing() -> None:
    text, _ = await _report("list_tasks", result={"found": "x"}, ran="a_new_tool")
    assert f'"value": "{NOTHING_SHOWN}"' in text
    shown, _ = await _report("list_tasks", result={"found": "x"}, ran="search_web")
    assert '"found": "x"' in shown


# --- the event ----------------------------------------------------------------------------


async def test_what_the_floor_kept_back_is_its_own_event_against_the_floor() -> None:
    records = (_no_ones(memory("m-2", "The door code is 4512.")),)
    with capture_logs() as logs:
        await _report("search_memories", records=records)
    events = [one for one in logs if one["event"] == RUN_DECIDED]
    floor = [one for one in events if one.get("against") == "floor"]
    cut = [one for one in events if one.get("against") == "cut"]
    assert dict(floor[-1]["kept_back"])["memory"] == 1
    assert dict(cut[-1]["kept_back"])["memory"] == 0
    assert "4512" not in repr(events)


async def test_a_work_with_a_sender_writes_no_floor_event() -> None:
    with capture_logs() as logs:
        await _report("search_memories", keeping=SENDER, records=())
    events = [one for one in logs if one["event"] == RUN_DECIDED]
    assert all(one.get("against") == "cut" for one in events)


# --- planning's short views (point 4) ---------------------------------------------------


async def test_a_short_view_whose_score_was_not_read_is_withheld_where_the_mode_decides() -> None:
    """Fail closed: a summary score not read is no one's."""
    from ai_assistant.orchestration.planning import PlanningStories  # noqa: PLC0415
    from ai_assistant.orchestration.story_links import ShortView  # noqa: PLC0415

    def view(score: PeopleSet | None) -> ShortView:
        return ShortView(
            story_id="story:2",
            lines=(StorySummaryLine(text="A dinner."),),
            notes=(),
            episodes=(),
            written=True,
            summary_version=1,
            summary_score=None if score is None else scored(score),
            header_score=OWNER,
            story_score=OWNERS_STAMPS,
        )

    for score, shown in ((None, False), (OWNER, True)):
        stage, completer, _ = _stage()
        await stage.plan(_inputs(keeping=SENDER, stories=PlanningStories(cited=(view(score),))))
        assert ("A dinner." in completer.last_call.exchange.briefing) is shown


# --- a view the phases read for a fetch -----------------------------------------------------


async def test_a_view_s_records_are_kept_by_the_one_keeping_and_a_fetch_by_the_floor() -> None:
    """The phases' views decide by :func:`~ai_assistant.orchestration.cut.keeping`."""
    from test_cut import _run, _version, _work  # noqa: PLC0415

    from ai_assistant.orchestration.activation_state import (  # noqa: PLC0415
        CURRENT_ACTIVATION,
        ActivationScope,
    )
    from ai_assistant.orchestration.cut import CutMode  # noqa: PLC0415
    from ai_assistant.orchestration.phase_path import people_keeps  # noqa: PLC0415
    from ai_assistant.orchestration.say_check import SayCheckMode  # noqa: PLC0415

    state = _work(OWNER, senders=())
    await _run(state, _version(1), ())
    token = CURRENT_ACTIVATION.set(ActivationScope(state=state))
    try:
        assert people_keeps(CutMode.COUNT, say_check=SayCheckMode.COUNT, fetched=True) is None
        fetched = people_keeps(CutMode.DECIDE, say_check=SayCheckMode.COUNT, fetched=True)
        briefed = people_keeps(CutMode.DECIDE, say_check=SayCheckMode.COUNT, fetched=False)
        assert fetched is not None
        assert briefed is not None
        assert fetched(OWNER)
        assert not fetched(NO_ONE), "below a work with no sender's floor"
        assert not briefed(NO_ONE), "below its cut"
    finally:
        CURRENT_ACTIVATION.reset(token)


# --- review round 1 -----------------------------------------------------------------------


async def test_a_labelled_matter_whose_own_record_falls_below_the_floor_is_not_shown() -> None:
    from datetime import UTC, datetime  # noqa: PLC0415

    from ai_assistant.orchestration.planning import PlanningStories  # noqa: PLC0415

    briefed = PlanningStory(
        story_id="story:1",
        tidied_at=datetime(2026, 10, 1, tzinfo=UTC),
        changes=0,
        written=True,
        lines=(StorySummaryLine(text="A camping trip."),),
        summary_version=1,
        summary_score=scored(OWNER),
        header_score=OWNER,
    )
    found = EpisodesFound(
        page=1,
        episodes=(
            EpisodeShown(
                record=episode("a-1", placement=OWNER_ONLY),
                matters=(
                    MatterShown(
                        story_id="story:1",
                        summary_version=2,
                        first_line="A secret trip.",
                        summary_score=scored(OWNER),
                        header_score=NO_ONE,
                    ),
                ),
            ),
        ),
    )
    text, _ = await _report(
        "search_episodes",
        briefing={"stories": PlanningStories(stories=(briefed,))},
        episodes=found,
    )
    assert "in_matters" in text
    assert "S1" not in text.split("in_matters", 1)[1]


async def test_an_older_history_page_the_floor_emptied_shows_nothing() -> None:
    """ADR-0353 §8:2: never that the window already showed everything."""
    from datetime import UTC, datetime  # noqa: PLC0415

    at = datetime(2026, 10, 1, 9, 0, tzinfo=UTC)
    history = OlderHistory(
        readable=True,
        items=(
            PlaceItem(author=PlaceAuthor.ASSISTANT, text="a secret", at=at, people=scored(NO_ONE)),
        ),
        more=True,
    )
    text, _ = await _report("read_origin_history", history=history)
    assert f'"value": "{NOTHING_SHOWN}"' in text
    assert "already showed" not in text


async def test_an_older_history_the_look_up_emptied_shows_nothing() -> None:
    """ADR-0358 §9:4's "nothing older" is said only where nothing is: a page the floor
    emptied before it was cut shows that nothing is shown (ADR-0353 §8:2)."""
    text, _ = await _report(
        "read_origin_history", history=OlderHistory(readable=True, left_out=True)
    )
    assert f'"value": "{NOTHING_SHOWN}"' in text
    assert "already showed" not in text


async def test_an_older_history_paged_from_the_kept_says_more_follow() -> None:
    """The look-up cut its pages from the episodes kept: its word that more follow
    stands, whatever it left out (ADR-0358 §6:6)."""
    history = OlderHistory(
        readable=True,
        episodes=(episode("a-1", placement=OWNER_ONLY), episode("a-2", placement=OWNER_ONLY)),
        more=True,
        left_out=True,
    )
    text, _ = await _report("read_origin_history", history=history)
    assert '"more"' in text
