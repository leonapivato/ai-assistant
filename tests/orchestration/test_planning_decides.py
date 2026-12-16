"""Planning's rendering where the mode decides: only blocks not below the cut (ADR-0394 §2:3).

Each block is decided before it renders: one kept back is left out, with nothing said of it
and no label taken, save a summary, which is withheld as ADR-0304 §4:2 renders one. A work's
own input and what a fetch returned are never kept back by the cut (§2:4). What is handed
over and counted is what was rendered (§3:1).

From PI-b3b the people limb keeps back only the kinds no bound store returns, and a record a
bound store returns is shown below the cut's people (ADR-0449 §5:2): the voices' limb, which
still keeps every kind, carries each mechanism here, through a stranger's words of the
owner's people (:data:`STRANGERS`).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from said_support import built, scored
from structlog.testing import capture_logs
from test_planning import _call, _episode, _inputs, _stage, _understanding

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNKNOWN,
    LabelKind,
    Memory,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    RoundResponse,
    Score,
    Stamp,
    StoryHeader,
    StoryNote,
    StoryNoteAuthor,
    StorySummary,
    StorySummaryLine,
    StorySummaryState,
    Sureness,
    Viewers,
    converted_score,
)
from ai_assistant.orchestration.cut import RUN_DECIDED, Block, BlockKind, BuiltFrom, Keeping
from ai_assistant.orchestration.planning import (
    CallOutcome,
    CallOutcomeKind,
    PlaceAuthor,
    PlaceItem,
    PlaceWindow,
    PlanningStories,
    PlanningStory,
)
from ai_assistant.orchestration.said import UNRULED, Recorded, Said
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import (
    OWNERS_STAMPS,
    STRANGERS_STAMPS,
    placed_home_stamps,
    rescored,
)

if TYPE_CHECKING:
    from collections.abc import Callable, MutableMapping

    from ai_assistant.core.types import EpisodicMemory
    from ai_assistant.orchestration.planning import PlannedRound, PlanningInputs

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
AT: Final = datetime(2026, 10, 11, 12, 0, tzinfo=UTC)
NO_ONES: Final = Placement(reach=NO_ONE, set_by=PlacementSetter.OWNER_ACT, set_at=AT)


def _no_ones[R: EpisodicMemory | Memory](record: R) -> R:
    """``record`` below every cut: ADR-0417 §9's note converts a person's reach of no one
    to that person alone, so a record of no one is stamped :data:`NO_ONES_STAMPS`."""
    copied: object = record.model_copy(update={"score": NO_ONES_STAMPS})
    return copied  # type: ignore[return-value]  # a copy of ``record``, of its own type


#: A score whose privacy is no one (ADR-0417 §4:9): Unknown's stamp, viewers naming no one.
#: A person's reach of no one converts to that person alone (§9's note), so a profile's
#: part below every cut is stamped so in place of :data:`NO_ONES`.
NO_ONES_STAMPS: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.named(())))


#: The owner's people in a stranger's words: never below the owner's cut on the people limb,
#: and below the owner's say on the voices' limb.
STRANGERS: Final = Recorded(people=OWNER, said=UNRULED)


def _strangers[R: EpisodicMemory | Memory | StoryNote](record: R) -> R:
    """``record`` of the owner's people in a stranger's words (:data:`STRANGERS_STAMPS`)."""
    copied: object = record.model_copy(update={"score": STRANGERS_STAMPS})
    return copied  # type: ignore[return-value]  # a copy of ``record``, of its own type


def _deciding(cut: PeopleSet = OWNER, **fields: Any) -> PlanningInputs:
    """A round's inputs where the mode decides, against ``cut``."""
    return _inputs(keeping=Keeping(bound=cut, against="cut"), **fields)


def _voiced(cut: PeopleSet = OWNER, **fields: Any) -> PlanningInputs:
    """A round's inputs where the mode and the voices' ground decide, against ``cut`` and the
    owner's say at normal (ADR-0398 §4:6, ADR-0409 §2:5), the keeping PI-b3b keeps over every
    kind (ADR-0449 §5:2)."""
    said = Said(say=OWNERS_SAY, level=Sureness.NORMAL)
    return _inputs(keeping=Keeping(bound=cut, against="cut", said=said), **fields)


async def _planned(given: PlanningInputs) -> tuple[PlannedRound, str, list[tuple[Block, ...]]]:
    """The round, the briefing it was asked with, and what it handed over."""
    handed: list[tuple[Block, ...]] = []
    stage, completer, _ = _stage()
    planned = await stage.plan(replace(given, handed=lambda _run, blocks: handed.append(blocks)))
    return planned, completer.last_call.exchange.briefing, handed


def _note(note_id: int, placement: Placement, text: str) -> StoryNote:
    return StoryNote(
        note_id=note_id,
        text=text,
        author=StoryNoteAuthor.PLANNING,
        written_during="a-0",
        outside=False,
        written_at=AT,
        # ADR-0417 §9's note: a person's reach of no one converts to that person alone, so
        # a note below every cut is stamped so in place of :data:`NO_ONES`.
        score=NO_ONES_STAMPS
        if placement.reach == NO_ONE
        else converted_score(OWNERS_SAY, LOWERS_NOTHING, placement),
    )


def _story(**fields: Any) -> PlanningStory:
    values: dict[str, Any] = {
        "story_id": "story:1",
        "tidied_at": AT,
        "changes": 3,
        "written": True,
        "lines": (StorySummaryLine(text="A camping trip."),),
        "notes": (_note(1, OWNERS_SCORE, "bring the tent"),),
        "summary_version": 1,
        "summary_score": OWNER,
        "header_score": OWNER,
    }
    values.update(fields)
    return PlanningStory(**values)


def _owners(record: EpisodicMemory) -> EpisodicMemory:
    return rescored(record, placement=OWNERS_SCORE)


def _shown(planned: PlannedRound) -> Any:
    """What the round's rendering recorded as shown, which the news compares against."""
    assert planned.work is not None
    return planned.work.shown


def _labels(planned: PlannedRound, kind: LabelKind) -> list[str]:
    return [one.id for one in planned.labels if one.kind is kind]


# --- what is kept, and what is handed over ---------------------------------------------


async def test_a_window_item_kept_back_is_left_out_and_the_rest_shown() -> None:
    """One below the cut's say is left out (ADR-0398 §4:6); one below its people alone is
    shown (ADR-0449 §5:2). On ``main`` the floor keeping's people limb kept it back."""
    place = PlaceWindow(
        takes_message=True,
        items=(
            PlaceItem(
                author=PlaceAuthor.USER, text="the owner's words", at=AT, people=scored(OWNER)
            ),
            PlaceItem(author=PlaceAuthor.ASSISTANT, text="a secret reply", at=AT, people=STRANGERS),
            PlaceItem(
                author=PlaceAuthor.ASSISTANT, text="no one's reply", at=AT, people=scored(NO_ONE)
            ),
            PlaceItem(
                author=PlaceAuthor.USER, text="now", at=AT, is_input=True, people=scored(OWNER)
            ),
        ),
    )
    planned, briefing, handed = await _planned(_voiced(place=place))

    assert "the owner's words" in briefing
    assert "a secret reply" not in briefing
    assert "no one's reply" in briefing, "below the cut's people alone"
    assert handed == [planned.blocks], "what is handed over is what was rendered"
    assert NO_ONE in [one.people for one in planned.blocks]
    assert planned.blocks[0].kind is BlockKind.INPUT, "the work's own input, always kept"


async def test_a_memory_kept_back_takes_no_label_and_is_not_shown() -> None:
    """One below the cut's say takes no label (ADR-0398 §4:6); one below its people alone is
    shown and labelled (ADR-0449 §5:2). On ``main`` the floor keeping's people limb kept it
    back."""
    kept = memory("m-1", "Eats no meat.", placement=OWNERS_SCORE)
    window = _owners(_episode("activation:a-1"))
    planned, briefing, _ = await _planned(
        _voiced(
            episodes=(window,),
            recalled=(kept, _strangers(memory("m-2", "The door code is 4512."))),
            understanding=_understanding(),
        )
    )

    assert "Eats no meat." in briefing
    assert "4512" not in briefing
    assert _labels(planned, LabelKind.MEMORY) == ["m-1"], "a kept-back record takes no label"
    assert (BlockKind.EPISODE, OWNER) in [(one.kind, one.people) for one in planned.blocks]

    below = _no_ones(memory("m-3", "The gate code is 7788."))
    planned, briefing, _ = await _planned(
        _deciding(recalled=(kept, below), understanding=_understanding())
    )
    assert "7788" in briefing
    assert _labels(planned, LabelKind.MEMORY) == ["m-1", "m-3"]


async def test_recall_whose_every_record_is_kept_back_says_nothing_of_it() -> None:
    left = _strangers(memory("m-2", "The door code is 4512."))
    _, briefing, _ = await _planned(_voiced(recalled=(left,)))

    assert "4512" not in briefing
    assert "already shown above" not in briefing


async def test_a_cut_of_no_one_keeps_everything_back_from_nothing() -> None:
    """The coordinator's ruling: an unreadable cut stays no one's, and nothing is below it."""
    left = _no_ones(memory("m-2", "The door code is 4512."))
    given = _inputs(recalled=(left,), stories=PlanningStories(stories=(_story(),)))

    _, counting, _ = await _planned(given)
    _, deciding, _ = await _planned(
        replace(given, keeping=Keeping(bound=PeopleSet.no_one(), against="cut"))
    )

    assert deciding == counting
    assert "4512" in deciding


async def test_the_counting_mode_hands_planning_no_keeping_and_renders_everything() -> None:
    from test_cut import _work  # noqa: PLC0415

    from ai_assistant.orchestration.cut import CutMode, keeping  # noqa: PLC0415
    from ai_assistant.orchestration.say_check import SayCheckMode  # noqa: PLC0415

    assert keeping(_work(OWNER), CutMode.COUNT, say_check=SayCheckMode.COUNT) is None
    left = _no_ones(memory("m-2", "The door code is 4512."))
    _, plain, _ = await _planned(_inputs(recalled=(left,)))
    assert "4512" in plain


async def _decided(given: PlanningInputs) -> MutableMapping[str, Any]:
    """The one deciding event a round over ``given`` writes."""
    with capture_logs() as logs:
        await _planned(given)
    (event,) = [one for one in logs if one["event"] == RUN_DECIDED]
    return event


async def test_the_deciding_mode_logs_what_its_cut_kept_back_by_kind_alone() -> None:
    """Counted by kind, its content never logged; a memory below the cut's people alone is
    counted by no limb (ADR-0457 §2's note on the deciding mode's event). On ``main`` the
    floor keeping's people limb kept it back and counted it."""
    event = await _decided(_voiced(recalled=(_strangers(memory("m-2", "The door code is 4512.")),)))
    assert event["stage"] == "planning"
    assert dict(event["kept_back"])["memory"] == 1
    assert sum(count for _, count in event["kept_back"]) == 1
    assert "4512" not in repr(event)

    event = await _decided(_deciding(recalled=(_no_ones(memory("m-3", "The gate code.")),)))
    assert dict(event["kept_back"])["memory"] == 0


async def test_the_counting_mode_logs_no_decision() -> None:
    with capture_logs() as logs:
        await _planned(_inputs())
    assert [one for one in logs if one["event"] == RUN_DECIDED] == []


# --- a matter (the coordinator's rulings (a) to (d)) ----------------------------------


async def test_a_summary_kept_back_is_withheld_beside_the_notes_kept() -> None:
    """Ruling (a): through ADR-0304 §4:2's withheld path; (b): no count of changes. Kept
    back below the cut's say; below its people alone it is shown (ADR-0449 §5:2). On
    ``main`` the floor keeping's people limb withheld it."""
    story = _story(summary_score=STRANGERS)
    planned, briefing, _ = await _planned(_voiced(stories=PlanningStories(stories=(story,))))

    assert 'withheld="yes"' in briefing
    assert "A camping trip." not in briefing
    assert "bring the tent" in briefing, "a note kept is shown"
    assert "changes_since" not in briefing
    assert _shown(planned).matters["story:1"].summary == ()

    below = _story(summary_score=scored(NO_ONE))
    _, briefing, _ = await _planned(_deciding(stories=PlanningStories(stories=(below,))))
    assert "A camping trip." in briefing
    assert 'withheld="yes"' not in briefing
    assert 'changes_since="3"' in briefing


async def test_a_note_kept_back_is_left_out_silently_and_the_count_omitted() -> None:
    """Kept back below the cut's say; below its people alone it is shown, and the count
    with it (ADR-0449 §5:2). On ``main`` the floor keeping's people limb kept it back."""
    tent = _note(1, OWNERS_SCORE, "bring the tent")
    story = _story(notes=(tent, _strangers(_note(2, OWNERS_SCORE, "a gift"))))
    planned, briefing, _ = await _planned(_voiced(stories=PlanningStories(stories=(story,))))

    assert "A camping trip." in briefing
    assert "a gift" not in briefing
    assert "changes_since" not in briefing
    assert _labels(planned, LabelKind.NOTE) == ["1"]
    assert _shown(planned).matters["story:1"].notes == frozenset({1}), "ruling (d)"

    below = _story(notes=(tent, _note(2, NO_ONES, "a gift")))
    planned, briefing, _ = await _planned(_deciding(stories=PlanningStories(stories=(below,))))
    assert "a gift" in briefing
    assert 'changes_since="3"' in briefing
    assert _labels(planned, LabelKind.NOTE) == ["1", "2"]


async def test_a_matter_kept_whole_shows_its_count_of_changes() -> None:
    _, briefing, _ = await _planned(_deciding(stories=PlanningStories(stories=(_story(),))))
    assert 'changes_since="3"' in briefing


async def test_a_matter_whose_own_record_is_below_the_cut_is_shown() -> None:
    """ADR-0449 §5:2: its own record is a bound store's, and its score, a people set alone,
    is below no say, so no limb that stays keeps it back. On ``main`` the floor keeping's
    people limb kept the matter back whole."""
    story = _story(header_score=NO_ONE)
    planned, briefing, _ = await _planned(_voiced(stories=PlanningStories(stories=(story,))))

    assert "A camping trip." in briefing
    assert "bring the tent" in briefing
    assert _labels(planned, LabelKind.STORY) == ["story:1"]
    assert set(_shown(planned).matters) == {"story:1"}


async def test_a_matter_s_news_counts_only_the_notes_the_cut_keeps() -> None:
    """Ruling (b): "it gained N notes" over the kept notes alone: two below the cut's say are
    not counted. Two below its people alone are (ADR-0449 §5:2); on ``main`` the floor
    keeping's people limb left them out of the count."""
    voiced = await _notes_news(_voiced, _strangers(_note(3, OWNERS_SCORE, "a gift")))
    assert "it gained a note" in voiced
    assert "gained 3 notes" not in voiced

    assert "it gained 3 notes" in await _notes_news(_deciding, _note(3, NO_ONES, "a gift"))


async def _notes_news(deciding: Callable[..., PlanningInputs], left: StoryNote) -> str:
    """The news of a matter that gained a note of the owner's, ``left``, and its copy as
    note 4, on the round after its briefing, the inputs built by ``deciding``."""
    story = _story(notes=())
    given = deciding(stories=PlanningStories(stories=(story,)))
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", "list_tasks"),)), RoundResponse(text="done")
    )
    planned = await stage.plan(given)
    now = StorySummaryState(
        story=StoryHeader(
            story_id="story:1",
            created_at=AT - timedelta(days=3),
            merged_into=None,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        ),
        summary=StorySummary(
            version=1,
            lines=(StorySummaryLine(text="A camping trip."),),
            written_at=AT,
            outside=False,
        ),
        pending_notes=(
            _note(2, OWNERS_SCORE, "pack food"),
            left,
            left.model_copy(update={"note_id": 4, "text": "a second gift"}),
        ),
        pending_episodes=(),
        as_of=3,
    )
    await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            outcomes=(
                CallOutcome(round_id=planned.round.id, call_id="c1", kind=CallOutcomeKind.DONE),
            ),
            owner_records=True,
            matters_now={"story:1": now},
            matters_now_scores={"story:1": scored(OWNER)},
        )
    )
    return completer.last_call.exchange.steps[-1].report.news


# --- what is never kept back by the cut -----------------------------------------------


async def test_a_fetched_record_below_the_cut_is_shown() -> None:
    """ADR-0394 §2:4: nothing is left out of what a fetch returns for being below the cut."""
    given = _deciding()
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", "search_memories"),)), RoundResponse(text="done")
    )
    planned = await stage.plan(given)
    found = _no_ones(memory("m-9", "The door code is 4512."))
    second = await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            outcomes=(
                CallOutcome(
                    round_id=planned.round.id,
                    call_id="c1",
                    kind=CallOutcomeKind.DONE,
                    result_id="result:1",
                    records=(found,),
                ),
            ),
        )
    )

    results = completer.last_call.exchange.steps[-1].report.results
    assert "4512" in results[0].text
    assert (BlockKind.MEMORY, NO_ONE, True) in [
        (one.kind, one.people, one.fetched) for one in second.blocks
    ]


# --- each other kind of block -----------------------------------------------------------


async def test_other_works_below_the_cut_are_not_shown_nor_seen() -> None:
    from ai_assistant.core.types import ChannelIdentity  # noqa: PLC0415
    from ai_assistant.orchestration.matters import InProgressEntry  # noqa: PLC0415
    from ai_assistant.orchestration.planning import (  # noqa: PLC0415
        OfferShown,
        PeerShown,
        RunningShown,
    )

    chat = ChannelIdentity(channel_type="conversation", instance_id="c-1")
    running = InProgressEntry(
        activation_id="a-run",
        channel=chat,
        input="book Riverside",
        acted=False,
        parties=None,
        labels=(ANYONE,),
        score=OWNER,
    )
    hidden = InProgressEntry(
        activation_id="a-hidden",
        channel=chat,
        input="a surprise party",
        acted=False,
        parties=None,
        labels=(ANYONE,),
        score=NO_ONE,
    )
    offer = OfferShown(
        activation_id="a-offer", input="and Saturday", meaning="m", built_from=built(NO_ONE)
    )
    waiting = RunningShown(
        activation_id="a-wait",
        place=chat,
        input=None,
        acted=False,
        parties=None,
        built_from=built(ANYONE, OWNER),
    )
    peer = PeerShown(activation_id="a-peer", ended=True, built_from=built(NO_ONE))
    planned, briefing, _ = await _planned(
        _deciding(
            running=(running, hidden),
            offers=(offer,),
            waiting=(waiting,),
            earlier_work=(peer,),
        )
    )

    assert "book Riverside" in briefing
    assert "a surprise party" not in briefing
    assert "and Saturday" not in briefing
    works = [one.people for one in planned.blocks if one.kind is BlockKind.WORK]
    assert works == [OWNER, OWNER]
    assert _shown(planned).running == frozenset({"a-run", "a-wait"})
    assert _shown(planned).offers == frozenset()


async def test_a_profile_and_a_suggestion_kept_back_are_not_read() -> None:
    """Kept back below the cut's say; below its people alone each is read (ADR-0449 §5:2).
    On ``main`` the floor keeping's people limb kept each back."""
    from ai_assistant.core.types import OWNER_PERSON_ID, SuggestionKind  # noqa: PLC0415
    from ai_assistant.orchestration.person_block import (  # noqa: PLC0415
        KeptInMind,
        PersonBlock,
        ShownSuggestion,
    )

    def person(left: Memory, suggested: Recorded, profile: Score = OWNERS_STAMPS) -> PersonBlock:
        return PersonBlock(
            person_id=OWNER_PERSON_ID,
            profile=profile_of(name="Robin", score=profile),
            kept=(
                KeptInMind(
                    memory=memory("m-pin", "Eats no meat.", placement=OWNERS_SCORE), pinned=True
                ),
                KeptInMind(memory=left, pinned=True),
            ),
            suggestions=(
                ShownSuggestion(
                    kind=SuggestionKind.FIELD,
                    recorded_at=AT,
                    field=None,
                    value="Rob the Builder",
                    score=suggested,
                ),
            ),
        )

    voiced = person(_strangers(memory("m-gone", "A secret.")), STRANGERS)
    planned, briefing, _ = await _planned(_voiced(person=voiced))
    assert "Robin" in briefing
    assert "Eats no meat." in briefing
    assert "A secret." not in briefing
    assert "Rob the Builder" not in briefing
    assert "A suggestion the system noticed" not in briefing
    assert _shown(planned).kept == frozenset({"m-pin"})

    hidden = replace(voiced, profile=profile_of(name="Robin", score=STRANGERS_STAMPS))
    _, briefing, _ = await _planned(_voiced(person=hidden))
    assert "Robin" not in briefing, "a name is read from the profile its block keeps"

    below = person(_no_ones(memory("m-gone", "A secret.")), scored(NO_ONE), NO_ONES_STAMPS)
    planned, briefing, _ = await _planned(_deciding(person=below))
    assert "Robin" in briefing
    assert "A secret." in briefing
    assert "A suggestion the system noticed" in briefing, "its field unnamed, its value too"
    assert _shown(planned).kept == frozenset({"m-pin", "m-gone"})


async def test_the_place_s_person_is_named_only_where_their_profile_is_kept() -> None:

    # A person's reach of no one converts to that person alone (ADR-0417 §9's note), so the
    # profile below the cut is stamped with Unknown's voice, viewers naming no one.
    profile = profile_of(name="Robin", score=NO_ONES_STAMPS)
    _, briefing, _ = await _planned(
        _deciding(person_id=None, place_name="Robin", place_profile=profile)
    )
    assert "Robin" not in briefing


async def test_an_episode_and_a_standing_kept_back_are_left_out() -> None:
    """Kept back below the cut's say; below its people alone each is shown (ADR-0449 §5:2).
    On ``main`` the floor keeping's people limb kept each back."""
    from ai_assistant.core.types import StoryStanding  # noqa: PLC0415

    header = StoryHeader(
        story_id="story:1",
        created_at=AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )

    async def planned_with(
        hidden: EpisodicMemory, standing_from: BuiltFrom, deciding: Callable[..., PlanningInputs]
    ) -> tuple[PlannedRound, str]:
        story = _story(
            standing=StoryStanding(story=header), standing_from=standing_from, latest=(hidden,)
        )
        planned, briefing, _ = await _planned(
            deciding(episodes=(hidden,), stories=PlanningStories(stories=(story,)))
        )
        return planned, briefing

    planned, briefing = await planned_with(
        _strangers(_episode("activation:a-2")), BuiltFrom((STRANGERS,)), _voiced
    )
    assert "What was done in" not in briefing
    assert _labels(planned, LabelKind.EPISODE) == []
    assert "changes_since" not in briefing
    kinds = [one.kind for one in planned.blocks]
    assert BlockKind.STANDING not in kinds
    assert BlockKind.EPISODE not in kinds

    planned, briefing = await planned_with(
        _no_ones(_episode("activation:a-2")), built(NO_ONE), _deciding
    )
    assert "What was done in" in briefing
    assert _labels(planned, LabelKind.EPISODE) == ["activation:a-2"]
    kinds = [one.kind for one in planned.blocks]
    assert BlockKind.STANDING in kinds
    assert BlockKind.EPISODE in kinds


async def test_a_ticket_below_the_cut_is_shown_under_its_heading() -> None:
    """ADR-0449 §5:2: a ticket is a bound store's record, and it adds no one and lowers
    nothing, so no limb that stays keeps it back. On ``main`` the floor keeping's people
    limb kept it back, and its heading with it."""
    from ai_assistant.core.types import (  # noqa: PLC0415
        ApprovalGiver,
        ApprovalRequest,
        ApprovalRequestState,
        ApprovalTap,
        RequestedCall,
        TicketState,
    )
    from ai_assistant.orchestration.approvals import Ticket  # noqa: PLC0415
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
        state=ApprovalRequestState.APPROVED,
        answer=ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
        ticket=TicketState.HELD,
        # ADR-0417 §9: a person's reach of no one converts to that person alone, so a
        # request below every cut is stamped for no one.
        score=NO_ONES_STAMPS,
    )
    planned, briefing, _ = await _planned(
        _voiced(tickets=(Ticket(request=request),), approvals=True)
    )
    assert "Tickets you hold" in briefing
    assert _labels(planned, LabelKind.APPROVED_ACTION) == ["approval:1"]
    assert BlockKind.TICKET in [one.kind for one in planned.blocks]


# --- review round 1 -----------------------------------------------------------------------


def _person(profile_score: Score) -> Any:
    from ai_assistant.core.types import OWNER_PERSON_ID  # noqa: PLC0415
    from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock  # noqa: PLC0415

    return PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(
            name="Robin",
            time_zone="Asia/Tokyo",
            score=profile_score,
        ),
        kept=(
            KeptInMind(
                memory=memory("m-pin", "Eats no meat.", placement=OWNERS_SCORE), pinned=True
            ),
        ),
    )


async def test_a_profile_kept_back_lends_the_round_no_time_zone() -> None:
    """Kept back below the cut's say; below its people alone it lends its zone (ADR-0449
    §5:2). On ``main`` the floor keeping's people limb kept it back."""
    _, kept, _ = await _planned(_voiced(person=_person(OWNERS_STAMPS)))
    planned, hidden, _ = await _planned(_voiced(person=_person(STRANGERS_STAMPS)))

    assert "Asia/Tokyo" in kept
    assert "Asia/Tokyo" not in hidden
    assert "Eats no meat." in hidden, "a pinned memory is decided by its own score"
    assert _shown(planned).kept == frozenset({"m-pin"})
    assert _shown(planned).profile == ()

    _, below, _ = await _planned(_deciding(person=_person(NO_ONES_STAMPS)))
    assert "Asia/Tokyo" in below


async def test_an_offer_below_the_cut_is_never_seen_nor_said_to_close() -> None:
    from ai_assistant.core.types import ChannelIdentity  # noqa: PLC0415
    from ai_assistant.orchestration.matters import InProgressEntry  # noqa: PLC0415
    from ai_assistant.orchestration.planning import OfferShown  # noqa: PLC0415

    running = InProgressEntry(
        activation_id="a-run",
        channel=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
        input="book Riverside",
        acted=False,
        parties=None,
        labels=(ANYONE,),
        score=OWNER,
    )
    offer = OfferShown(
        activation_id="a-run", input="and Saturday", meaning="m", built_from=built(NO_ONE)
    )
    given = _deciding(running=(running,), offers=(offer,))
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", "list_tasks"),)), RoundResponse(text="done")
    )
    planned = await stage.plan(given)
    assert "and Saturday" not in completer.last_call.exchange.briefing
    assert _shown(planned).offers == frozenset()

    await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            offers=(),
            outcomes=(
                CallOutcome(round_id=planned.round.id, call_id="c1", kind=CallOutcomeKind.DONE),
            ),
        )
    )
    assert "no longer open" not in completer.last_call.exchange.steps[-1].report.news


async def test_a_short_view_records_only_the_notes_it_keeps() -> None:
    """One below the cut's say is not recorded; one below its people alone is (ADR-0449
    §5:2). On ``main`` the floor keeping's people limb kept it back."""
    voiced = await _short_view_notes(_voiced, _strangers(_note(2, OWNERS_SCORE, "a gift")))
    assert voiced == frozenset({1})
    assert await _short_view_notes(_deciding, _note(2, NO_ONES, "a gift")) == frozenset({1, 2})


async def _short_view_notes(deciding: Callable[..., PlanningInputs], left: StoryNote) -> Any:
    """The notes a cited short view's matter records as seen, ``left`` among those now held."""
    from ai_assistant.orchestration.story_links import ShortView  # noqa: PLC0415

    view = ShortView(
        story_id="story:2",
        lines=(StorySummaryLine(text="A dinner."),),
        notes=(_note(1, OWNERS_SCORE, "book a table"),),
        episodes=(),
        written=True,
        summary_version=1,
        summary_score=scored(OWNER),
        header_score=OWNER,
        story_score=OWNERS_STAMPS,
    )
    now = StorySummaryState(
        story=StoryHeader(
            story_id="story:2",
            created_at=AT,
            merged_into=None,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        ),
        summary=None,
        pending_notes=(_note(1, OWNERS_SCORE, "book a table"), left),
        pending_episodes=(),
        as_of=3,
    )
    planned, briefing, _ = await _planned(
        deciding(stories=PlanningStories(cited=(view,)), matters_now={"story:2": now})
    )
    assert "book a table" in briefing
    return _shown(planned).matters["story:2"].notes


async def test_a_recalled_episode_kept_back_is_counted() -> None:
    """Below the cut's say; one below its people alone is counted by no limb (ADR-0457 §2's
    note on the deciding mode's event). On ``main`` the floor keeping's people limb counted
    it."""
    event = await _decided(_voiced(recalled=(_strangers(_episode("activation:a-7")),)))
    assert dict(event["kept_back"])["episode"] == 1

    event = await _decided(_deciding(recalled=(_no_ones(_episode("activation:a-7")),)))
    assert dict(event["kept_back"])["episode"] == 0


# --- review round 2 -----------------------------------------------------------------------


async def test_the_last_stimulus_line_is_left_out_where_the_cut_kept_it_back() -> None:
    """Read from the records kept alone; where the only one was kept back, the line,
    which would say the system holds none, is left out (ADR-0353 §8:2). Kept back below
    the cut's say; below its people alone it is shown, and named (ADR-0449 §5:2): on
    ``main`` the floor keeping's people limb kept it back."""
    earlier = AT - timedelta(hours=3)
    place = PlaceWindow(
        takes_message=True,
        items=(PlaceItem(author=PlaceAuthor.USER, text="a secret", at=earlier, people=STRANGERS),),
    )
    _, shown, _ = await _planned(_deciding(cut=ANYONE, place=place))
    _, hidden, _ = await _planned(_voiced(cut=OWNER, place=place))

    assert "last stimulus: the system holds none earlier" not in shown
    assert "last stimulus:" in shown
    assert "last stimulus" not in hidden


async def _second_round(given: PlanningInputs, **changes: Any) -> tuple[PlannedRound, str]:
    """The round after a first whose one call was done, the inputs changed as told."""
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", "list_tasks"),)), RoundResponse(text="done")
    )
    planned = await stage.plan(given)
    second = await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            outcomes=(
                CallOutcome(round_id=planned.round.id, call_id="c1", kind=CallOutcomeKind.DONE),
            ),
            **changes,
        )
    )
    return second, completer.last_call.exchange.steps[-1].report.news


async def test_a_matter_whose_own_record_falls_below_the_cut_has_its_news() -> None:
    """ADR-0449 §5:2: its own record is a bound store's, and its score, a people set alone,
    is below no say, so no limb that stays keeps it back. On ``main`` the floor keeping's
    people limb kept it back, and its news with it."""
    now = StorySummaryState(
        story=StoryHeader(
            story_id="story:1",
            created_at=AT,
            merged_into="story:9",
            # ADR-0417 §9's note: a person's reach of no one comes back that person alone.
            score=NO_ONES_STAMPS,
        ),
        summary=None,
        pending_notes=(),
        pending_episodes=(),
        as_of=3,
    )
    _, news = await _second_round(
        _voiced(stories=PlanningStories(stories=(_story(),))), matters_now={"story:1": now}
    )
    assert "it was merged into another matter" in news


def _running(activation_id: str, score: PeopleSet) -> Any:
    from ai_assistant.core.types import ChannelIdentity  # noqa: PLC0415
    from ai_assistant.orchestration.matters import InProgressEntry  # noqa: PLC0415

    return InProgressEntry(
        activation_id=activation_id,
        channel=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
        input="book Riverside",
        acted=False,
        parties=None,
        labels=(ANYONE,),
        score=score,
    )


async def test_a_hidden_offer_does_not_hide_the_work_that_makes_it_in_the_news() -> None:
    from ai_assistant.orchestration.planning import OfferShown  # noqa: PLC0415

    offer = OfferShown(
        activation_id="a-run", input="and Saturday", meaning="m", built_from=built(NO_ONE)
    )
    second, news = await _second_round(
        _deciding(), running=(_running("a-run", OWNER),), offers=(offer,)
    )
    assert "book Riverside" in news
    assert "and Saturday" not in news
    assert _shown(second).running == frozenset({"a-run"})


async def test_a_later_understanding_cites_a_work_its_report_shows() -> None:
    from ai_assistant.core.types import StoryMember, StoryMemberKind  # noqa: PLC0415

    understood = _understanding(
        version=2,
        story_links=(StoryMember(kind=StoryMemberKind.ACTIVATION, id="a-run"),),
    )
    _, news = await _second_round(
        _deciding(understanding=_understanding()),
        running=(_running("a-run", OWNER),),
        understanding=understood,
    )
    assert "- Belongs to: E" in news
