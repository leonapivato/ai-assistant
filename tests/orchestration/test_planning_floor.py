"""What a work with no sender fetches, kept back below its floor (ADR-0394 §2:4).

Where the mode decides, a fetched record below a work with no sender's floor is left out of
what the fetch shows, record by record, before it renders and before a label is minted; a
result left out whole is shown in its existing empty form, or, where it has none, as
ADR-0353 §8:2 has a section withholding emptied. A work with a sender is never bounded so.

From PI-b3b the fetch floor stays over the kinds no bound store returns, a call's result and
another work's entry among them, and a ``task`` block's live part alone (ADR-0449 §5:1,
ADR-0457 §7:4); a fetched record a bound store returns is shown below it (ADR-0449 §5:2).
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
    Sureness,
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
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.task_scheduler import StillLive, TaskListing
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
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


async def test_a_memory_search_shows_a_memory_below_the_floor() -> None:
    """ADR-0449 §5:2: a memory is a bound store's, held to the work's ``covers`` bound by
    that store. On ``main`` the fetch floor kept it back and minted it no label."""
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415

    records = (
        memory("m-1", "Eats no meat.", placement=OWNERS_SCORE),
        _no_ones(memory("m-2", "The door code is 4512.")),
    )
    text, planned = await _report("search_memories", records=records)
    assert "Eats no meat." in text
    assert "4512" in text
    assert _labels(planned, LabelKind.MEMORY) == ["m-1", "m-2"]


async def test_a_work_with_a_sender_is_never_bounded_by_its_floor() -> None:
    records = (_no_ones(memory("m-2", "The door code is 4512.")),)
    text, _ = await _report("search_memories", keeping=SENDER, records=records)
    assert "4512" in text


async def test_a_listing_whose_live_part_is_below_the_floor_is_the_empty_listing() -> None:
    """Left out whole, by its live part's people alone (ADR-0457 §7:4): a listing whose
    other records are below the floor is shown (ADR-0449 §5:2), which on ``main`` the
    fetch floor kept back whole."""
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
    kept, _ = await _report(
        "list_tasks", tasks=listing, tasks_from=built(NO_ONE), tasks_live_from=built(OWNER)
    )
    left, _ = await _report(
        "list_tasks", tasks=listing, tasks_from=built(OWNER), tasks_live_from=built(NO_ONE)
    )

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
    """Decided by its live part's people alone (ADR-0457 §7:4); its other records, below the
    floor in both, keep nothing back (ADR-0449 §5:2), as on ``main`` they kept it back."""
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415

    peer = PeerShown(
        activation_id="a-peer",
        ended=True,
        stopped=True,
        built_from=built(OWNER),
        set_up=StillLive(tasks=(_task("feed the cat"),)),
    )
    text, planned = await _report(
        "stop_work", peer=peer, tasks_from=built(NO_ONE), tasks_live_from=built(people)
    )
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


async def test_an_episode_search_shows_its_episodes_and_matters_below_the_floor() -> None:
    """ADR-0449 §5:2: an episode and a matter's own record are a bound store's. On ``main``
    the fetch floor kept each back, and the page said nothing of more."""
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
    assert "A surprise." in text
    assert _labels(planned, LabelKind.STORY) == ["story:1", "story:2"]
    assert "activation:a-2" in _labels(planned, LabelKind.EPISODE)
    assert '"more"' in text


async def test_a_look_up_s_matter_whose_summary_is_below_the_floor_is_shown() -> None:
    """ADR-0449 §5:2: a summary is a bound store's. On ``main`` the fetch floor withheld it."""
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
    assert "A secret trip." in text
    assert "withheld" not in text


async def test_an_older_history_page_shows_what_is_below_the_floor() -> None:
    """ADR-0449 §5:2: a message is a bound store's. On ``main`` the fetch floor kept it back,
    and the page said nothing of more."""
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
    assert "a secret" in text
    assert '"more"' in text


async def test_an_episode_read_below_the_floor_shows_it() -> None:
    """ADR-0449 §5:2: an episode is a bound store's. On ``main`` the fetch floor kept it back,
    and the read showed that nothing is shown."""
    from ai_assistant.core.episode_encoding import project_episode  # noqa: PLC0415
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415

    record = _no_ones(episode("a-1"))
    read = EpisodeRead(
        episode_id=record.id,
        record=record,
        projection=project_episode(record, excerpt_chars=200, owner_records=True),
    )
    text, planned = await _report("read_episode", full=read)
    assert NOTHING_SHOWN not in text
    assert "Riverside has space." in text
    assert record.id in _labels(planned, LabelKind.EPISODE)


async def test_a_story_read_below_the_floor_shows_it() -> None:
    """ADR-0449 §5:2: a matter's own record and its summary are a bound store's. On ``main``
    the fetch floor kept the one back, the read showing that nothing is shown, and withheld
    the other."""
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
    assert "A secret trip." in text
    assert NOTHING_SHOWN not in text

    kept, _ = await _report(
        "read_matter", story=replace(story, header_score=OWNER, summary_score=scored(NO_ONE))
    )
    assert "A secret trip." in kept
    assert 'withheld=\\"yes\\"' not in kept


async def test_a_raw_result_below_the_floor_shows_nothing() -> None:
    text, _ = await _report("list_tasks", result={"found": "x"}, ran="a_new_tool")
    assert f'"value": "{NOTHING_SHOWN}"' in text
    shown, _ = await _report("list_tasks", result={"found": "x"}, ran="search_web")
    assert '"found": "x"' in shown


# --- the event ----------------------------------------------------------------------------


async def _decided(capability: str, **outcome: Any) -> tuple[dict[str, int], dict[str, int]]:
    """What the round after a call kept back against its floor, and against its cut."""
    with capture_logs() as logs:
        await _report(capability, **outcome)
    events = [one for one in logs if one["event"] == RUN_DECIDED]
    assert "4512" not in repr(events)
    floor = [one for one in events if one.get("against") == "floor"]
    cut = [one for one in events if one.get("against") == "cut"]
    return dict(floor[-1]["kept_back"]), dict(cut[-1]["kept_back"])


async def test_what_the_floor_kept_back_is_its_own_event_against_the_floor() -> None:
    """A raw result no ruling places is no one's, below the floor (ADR-0449 §5:1). A memory
    below it is counted by no limb (ADR-0449 §5:2; ADR-0457 §2's note on the deciding
    mode's event): on ``main`` the fetch floor kept it back and counted it."""
    floor, cut = await _decided("list_tasks", result={"found": "4512"}, ran="a_new_tool")
    assert floor["result"] == 1
    assert cut["result"] == 0

    records = (_no_ones(memory("m-2", "The door code is 4512.")),)
    floor, cut = await _decided("search_memories", records=records)
    assert floor["memory"] == 0
    assert cut["memory"] == 0


async def test_a_work_with_a_sender_writes_no_floor_event() -> None:
    with capture_logs() as logs:
        await _report("search_memories", keeping=SENDER, records=())
    events = [one for one in logs if one["event"] == RUN_DECIDED]
    assert all(one.get("against") == "cut" for one in events)


# --- planning's short views (point 4) ---------------------------------------------------


async def test_a_short_view_whose_score_was_not_read_is_withheld_where_the_mode_decides() -> None:
    """Fail closed: a summary score not read is a stranger's at none (ADR-0395 §5:3), below
    the cut's say. Read as no one's, it is below the cut's people alone, which keep a
    summary back no longer (ADR-0449 §5:2): on ``main`` the people limb withheld it."""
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

    voiced = Keeping(bound=OWNER, against="cut", said=Said(say=OWNERS_SAY, level=Sureness.NORMAL))
    for keeping, score, shown in (
        (voiced, None, False),
        (voiced, OWNER, True),
        (SENDER, None, True),
    ):
        stage, completer, _ = _stage()
        await stage.plan(_inputs(keeping=keeping, stories=PlanningStories(cited=(view(score),))))
        assert ("A dinner." in completer.last_call.exchange.briefing) is shown


# --- a view the phases read for a fetch -----------------------------------------------------


# --- review round 1 -----------------------------------------------------------------------


async def test_a_labelled_matter_whose_own_record_falls_below_the_floor_is_shown() -> None:
    """ADR-0449 §5:2: a matter's own record is a bound store's. On ``main`` the fetch floor
    kept it back, and the episode named no matter."""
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
    assert "S1" in text.split("in_matters", 1)[1]


async def test_an_older_history_paged_from_the_kept_says_more_follow() -> None:
    """The look-up cut its pages from the episodes kept: its word that more follow
    stands, whatever it left out (ADR-0358 §6:6)."""
    history = OlderHistory(
        readable=True,
        episodes=(episode("a-1", placement=OWNER_ONLY), episode("a-2", placement=OWNER_ONLY)),
        more=True,
    )
    text, _ = await _report("read_origin_history", history=history)
    assert '"more"' in text
