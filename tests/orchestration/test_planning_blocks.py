"""Each block a planning round renders, recorded where it renders it (ADR-0394 §2:1, §6:3).

A round's blocks are what its rendering added: the briefing's on a work's first round, and
on a later round what its report adds, a call's result left to a later build. Recording
them changes nothing rendered.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from said_support import built, scored
from test_planning import _call, _episode, _inputs, _stage, _understanding

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    ChannelIdentity,
    Memory,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    RequestedCall,
    RoundResponse,
    StoryNote,
    StoryNoteAuthor,
    StoryStanding,
    StorySummaryLine,
    SuggestionKind,
    TicketState,
    converted_score,
)
from ai_assistant.orchestration import planning
from ai_assistant.orchestration.approvals import Ticket
from ai_assistant.orchestration.cut import Block, BlockKind
from ai_assistant.orchestration.matters import InProgressEntry
from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock, ShownSuggestion
from ai_assistant.orchestration.planning import (
    CallOutcome,
    CallOutcomeKind,
    OfferShown,
    PeerShown,
    PlaceAuthor,
    PlaceItem,
    PlaceWindow,
    PlanningStories,
    PlanningStory,
    RunningShown,
)
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import NO_ONES_STAMPS, OWNERS_STAMPS, placed_home_stamps, rescored

if TYPE_CHECKING:
    from ai_assistant.core.types import EpisodicMemory
    from ai_assistant.orchestration.planning import PlanningInputs

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
AT: Final = datetime(2026, 10, 11, 12, 0, tzinfo=UTC)
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
NO_ONES: Final = Placement(reach=NO_ONE, set_by=PlacementSetter.OWNER_ACT, set_at=AT)


def _no_ones[R: EpisodicMemory | Memory](record: R) -> R:
    """``record`` below every cut: ADR-0417 §9's note converts a person's reach of no one
    to that person alone, so a record of no one is stamped :data:`NO_ONES_STAMPS`."""
    copied: object = record.model_copy(update={"score": NO_ONES_STAMPS})
    return copied  # type: ignore[return-value]  # a copy of ``record``, of its own type


def _owners(record: EpisodicMemory) -> EpisodicMemory:
    return rescored(record, placement=OWNERS_SCORE)


async def _blocks(given: PlanningInputs) -> tuple[Block, ...]:
    stage, _, _ = _stage()
    planned = await stage.plan(given)
    return planned.blocks


def _kinds(blocks: tuple[Block, ...]) -> list[tuple[BlockKind, PeopleSet]]:
    return [(one.kind, one.people) for one in blocks]


# --- the briefing --------------------------------------------------------------------


async def test_the_work_s_own_input_is_a_block_never_below_its_cut() -> None:
    blocks = await _blocks(_inputs())
    assert _kinds(blocks)[0] == (BlockKind.INPUT, ANYONE)


async def test_a_window_item_is_a_block_of_its_people_and_an_input_item_is_the_input() -> None:
    place = PlaceWindow(
        takes_message=True,
        items=(
            PlaceItem(author=PlaceAuthor.USER, text="earlier", at=AT, people=scored(OWNER)),
            PlaceItem(author=PlaceAuthor.ASSISTANT, text="a reply", at=AT, people=scored(ANYONE)),
            PlaceItem(author=PlaceAuthor.OTHER, text="quoted", at=AT),
            PlaceItem(
                author=PlaceAuthor.USER, text="now", at=AT, is_input=True, people=scored(OWNER)
            ),
        ),
    )
    blocks = await _blocks(_inputs(place=place))
    messages = [people for kind, people in _kinds(blocks) if kind is BlockKind.MESSAGE]
    assert messages == [OWNER, ANYONE]


async def test_each_episode_and_memory_shown_is_a_block_of_its_score() -> None:
    window = _owners(_episode("activation:a-1"))
    fact = _no_ones(memory("m-1", "Eats no meat."))
    blocks = await _blocks(
        _inputs(episodes=(window,), recalled=(window, fact), understanding=_understanding())
    )
    kinds = _kinds(blocks)
    assert (BlockKind.EPISODE, OWNER) in kinds
    assert (BlockKind.MEMORY, NO_ONE) in kinds
    assert [kind for kind, _ in kinds].count(BlockKind.EPISODE) == 1


async def test_the_person_block_s_profile_pins_and_suggestions_are_blocks() -> None:
    pinned = memory("m-pin", "Eats no meat.", placement=OWNERS_SCORE)
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(name="Robin", score=OWNERS_STAMPS),
        kept=(KeptInMind(memory=pinned, pinned=True),),
        suggestions=(
            ShownSuggestion(
                kind=SuggestionKind.FIELD,
                recorded_at=AT,
                field=None,
                value="Rob",
                score=scored(NO_ONE),
            ),
        ),
    )
    kinds = _kinds(await _blocks(_inputs(person=person)))
    assert (BlockKind.PROFILE, OWNER) in kinds
    assert (BlockKind.MEMORY, OWNER) in kinds
    assert (BlockKind.SUGGESTION, NO_ONE) in kinds


async def test_the_place_s_person_s_profile_is_a_block_where_their_name_is_read() -> None:
    profile = profile_of(name="Robin", score=OWNERS_STAMPS)
    kinds = _kinds(
        await _blocks(_inputs(person_id=None, place_name="Robin", place_profile=profile))
    )
    assert (BlockKind.PROFILE, OWNER) in kinds


async def test_other_works_entries_offers_and_finished_work_are_their_built_from() -> None:
    running = InProgressEntry(
        activation_id="a-run",
        channel=CHAT,
        input="book Riverside",
        acted=False,
        parties=None,
        labels=(ANYONE,),
        score=OWNER,
    )
    offer = OfferShown(
        activation_id="a-offer", input="and Saturday", meaning="m", built_from=built(NO_ONE)
    )
    waiting = RunningShown(
        activation_id="a-wait",
        place=CHAT,
        input=None,
        acted=False,
        parties=None,
        built_from=built(ANYONE, OWNER),
    )
    peer = PeerShown(activation_id="a-peer", ended=True, built_from=built(ANYONE))
    blocks = await _blocks(
        _inputs(running=(running,), offers=(offer,), waiting=(waiting,), earlier_work=(peer,))
    )
    works = [people for kind, people in _kinds(blocks) if kind is BlockKind.WORK]
    assert works == [OWNER, NO_ONE, OWNER, ANYONE]


async def test_a_shape_the_phases_did_not_read_is_no_one_s() -> None:
    """Never wider for what was not read."""
    peer = PeerShown(activation_id="a-peer", ended=True)
    works = [
        people
        for kind, people in _kinds(await _blocks(_inputs(earlier_work=(peer,))))
        if kind is BlockKind.WORK
    ]
    assert works == [NO_ONE]


def _story(**fields: Any) -> PlanningStory:
    values: dict[str, Any] = {
        "story_id": "story:1",
        "tidied_at": AT,
        "changes": 1,
        "written": True,
        "lines": (StorySummaryLine(text="A camping trip."),),
        "notes": (
            StoryNote(
                note_id=1,
                text="a note",
                author=StoryNoteAuthor.PLANNING,
                written_during="a-1",
                outside=False,
                written_at=AT,
                # ADR-0417 §9's note: a person's reach of no one comes back that person.
                score=NO_ONES_STAMPS,
            ),
        ),
        "summary_version": 1,
        "summary_score": OWNER,
    }
    values.update(fields)
    return PlanningStory(**values)


async def test_a_matter_s_summary_notes_and_standing_are_each_a_block() -> None:
    from ai_assistant.core.types import StoryHeader  # noqa: PLC0415 — one case's header

    header = StoryHeader(
        story_id="story:1",
        created_at=AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    story = _story(standing=StoryStanding(story=header), standing_from=built(ANYONE))
    kinds = _kinds(await _blocks(_inputs(stories=PlanningStories(stories=(story,)))))
    assert (BlockKind.SUMMARY, OWNER) in kinds
    assert (BlockKind.NOTE, NO_ONE) in kinds
    assert (BlockKind.STANDING, ANYONE) in kinds


async def test_a_withheld_or_unwritten_summary_is_no_block_and_an_unread_score_no_one_s() -> None:
    withheld = _story(withheld=True, lines=())
    kinds = _kinds(await _blocks(_inputs(stories=PlanningStories(stories=(withheld,)))))
    assert BlockKind.SUMMARY not in [kind for kind, _ in kinds]
    unread = _story(summary_score=None)
    kinds = _kinds(await _blocks(_inputs(stories=PlanningStories(stories=(unread,)))))
    assert (BlockKind.SUMMARY, NO_ONE) in kinds


async def test_a_ticket_is_a_block_of_its_request_s_mark() -> None:
    from ai_assistant.testing.searching import (  # noqa: PLC0415 — one case's tool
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
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    kinds = _kinds(await _blocks(_inputs(tickets=(Ticket(request=request),), approvals=True)))
    assert (BlockKind.TICKET, OWNER) in kinds


async def test_recording_the_blocks_changes_nothing_rendered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counting changes nothing a stage puts in front of a model (§6:2)."""
    given = _inputs(
        episodes=(_owners(_episode("activation:a-1")),),
        recalled=(memory("m-1", "Eats no meat.", placement=OWNERS_SCORE),),
        stories=PlanningStories(stories=(_story(),)),
        understanding=_understanding(),
    )
    stage, completer, _ = _stage()
    await stage.plan(given)
    recorded = completer.last_call.exchange.briefing

    # Keeps every block, as the counting mode does, and records none.
    monkeypatch.setattr(planning._Request, "_hold", lambda *_args, **_kwargs: True)
    stage, completer, _ = _stage()
    planned = await stage.plan(given)

    assert completer.last_call.exchange.briefing == recorded
    assert planned.blocks == ()


# --- a later round -----------------------------------------------------------------


async def test_a_later_round_s_blocks_are_what_its_report_adds_a_result_s_as_fetched() -> None:
    """Each later round only what its report adds (reading 6); what a call's result shows is
    what a fetch returned (§2:4), recorded as fetched."""
    first = RoundResponse(calls=(_call("c1", "list_tasks"),))
    stage, completer, _ = _stage(first, RoundResponse(text="done"))
    given = _inputs()
    planned = await stage.plan(given)
    found = _no_ones(memory("m-found", "Riverside has space."))
    item = PlaceItem(author=PlaceAuthor.USER, text="and then?", at=AT, people=scored(OWNER))
    later = replace(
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
        place=replace(given.place, items=(*given.place.items, item)),
    )

    second = await stage.plan(later)

    (result,) = completer.last_call.exchange.steps[-1].report.results
    assert "Riverside has space." in result.text, "the found memory is rendered in the result"
    assert [(one.kind, one.people, one.fetched) for one in second.blocks] == [
        (BlockKind.MEMORY, NO_ONE, True),
        (BlockKind.MESSAGE, OWNER, False),
    ]


async def test_two_suggestions_noticed_at_one_instant_are_two_blocks() -> None:
    pin = memory("m-pin", "Eats no meat.", placement=OWNERS_SCORE)
    other = memory("m-other", "Has a sister.", placement=OWNERS_SCORE)
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(score=OWNERS_STAMPS),
        suggestions=(
            ShownSuggestion(
                kind=SuggestionKind.PIN, recorded_at=AT, memory=pin, score=scored(ANYONE), id="s-1"
            ),
            ShownSuggestion(
                kind=SuggestionKind.PIN, recorded_at=AT, memory=other, score=scored(OWNER), id="s-2"
            ),
        ),
    )
    kinds = _kinds(await _blocks(_inputs(person=person)))
    suggestions = [people for kind, people in kinds if kind is BlockKind.SUGGESTION]
    assert suggestions == [ANYONE, OWNER]


async def test_a_merged_story_s_standing_is_a_block_of_its_header() -> None:
    from ai_assistant.core.types import StoryHeader  # noqa: PLC0415 — one case's header

    header = StoryHeader(
        story_id="story:1",
        created_at=AT,
        merged_into="story:2",
        score=placed_home_stamps(RecordHome.owners(), NO_ONES),
    )
    story = _story(standing=StoryStanding(story=header), standing_from=built(NO_ONE))
    kinds = _kinds(await _blocks(_inputs(stories=PlanningStories(stories=(story,)))))
    assert (BlockKind.STANDING, NO_ONE) in kinds
