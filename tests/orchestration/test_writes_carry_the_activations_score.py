"""Every write a work makes carries the activation's score beside the build's (ADR-0438 §3).

For the length of the build: a record a work writes at a site ADR-0438 §9's table gives to
§3 carries the activation's score as it stands at the write, every person's stamp held as
Unknown while the work stands at none (§3:3), taken together with the score the build gives
it (§3:2), and no other stamp (§3:1). Its derived say, level, home and placement are the
build's in every case §2:5 and §2:6 name (§3:5), save ADR-0438 §8's rows, each asserted
here by name. A confirmed call's writes carry the work's voices beside its tapper's (§4:1); a
ticket's text keeps its score as built (§4:2); the tidy-up's summary takes the asking work's
score in (§6:1). The episode, the runs and ADR-0433's later writes stay as built (§5, §7:1).
"""

from __future__ import annotations

import contextlib
import inspect
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

import pytest
from chat_surface_contract import _LAPTOP, _PHONE, _answered, chat_identities
from exchange_support import says
from sight_support import holder
from story_support import activation as story_activation
from story_support import episode as story_episode
from story_support import memory_of as story_memory_of
from task_support import activation, spawn_effect
from test_approval_calls import _DAY, _asker
from test_approval_calls import _call as _approval_call
from test_approval_calls import _effect as _approval_effect
from test_engine import Harness
from test_engine_phases import (
    _BOOK,
    _SAID,
    _conversation,
    _phases,
    _say,
    _searching_harness,
    _settled,
    _story_harness,
)
from test_engine_phases import _call as _engine_call
from test_engine_phases import _messages as _engine_messages
from test_person_block import _World as _PersonWorld
from test_person_calls import _request as _person_request
from test_person_calls import _Requests
from test_person_calls import _ticketed as _person_ticketed
from test_story_calls import _call as _story_call
from test_story_calls import _calls as _story_calls
from test_story_calls import _notes, _stores, _story
from test_story_tidy_up import _OWNERS_SIGHT as _TIDY_SIGHT
from test_story_tidy_up import _reply as _tidy_reply_text
from test_story_tidy_up import _tidy_up, _trip
from test_task_manager import _spawned_task, _spawner, _ticket, _under, _World
from test_written_at_the_works_privacy import _Transcript
from understanding_support import OWNERS_SIGHT, bound_stores, understanding_stage

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    HUB_STAMP,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationUnderstanding,
    ApprovalGiver,
    ApprovalTap,
    ChannelIdentity,
    ChannelInput,
    InputSender,
    JoinedInput,
    MessageAuthor,
    MessageReceipt,
    NewConversation,
    NewMessage,
    PeopleSet,
    Placement,
    RecordedInputMessage,
    RecordedMessageScore,
    RecordHome,
    RoundResponse,
    Say,
    Score,
    SendOutcome,
    Stamp,
    StoryNote,
    StoryNoteAuthor,
    Sureness,
    TextChannelPayload,
    ToolCall,
    ToolOutcome,
    ToolResult,
    TranscriptMessage,
    UnderstandingProducer,
    UserMessage,
    Viewers,
    WholeTextReply,
    converted_score,
    derived_home,
    derived_level,
    derived_placement,
    derived_say,
    holders_of,
    reach_score,
    said_score,
    score_of,
    with_hubs_stamp,
)
from ai_assistant.orchestration import activation_writer
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    admit_channel,
    running_run_score,
)
from ai_assistant.orchestration.approval_calls import ApprovalCalls, asking
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.conversations import WIDEST_STAMPS, fitted_message
from ai_assistant.orchestration.cut import (
    BlockKind,
    BlockList,
    BuiltFrom,
    Findings,
    HeldSource,
    TakenCut,
    handed_digest,
    handed_round,
    handed_understanding,
)
from ai_assistant.orchestration.person_calls import SET_PROFILE, PersonModelCalls
from ai_assistant.orchestration.phase_path import (
    Fitted,
    _ConversationWriter,
    _running_carried,
    _running_scores,
)
from ai_assistant.orchestration.said import NOTHING, UNRULED, Recorded, Said
from ai_assistant.orchestration.story_calls import (
    GROUP_STORY,
    LINK_STORY,
    NOTE_ARGUMENT,
    NOTE_STORY,
    NOTES_ARGUMENT,
    START_STORY,
    STORIES_ARGUMENT,
    STORY_ARGUMENT,
    StoryCalls,
    tidy_up_asked_by,
)
from ai_assistant.orchestration.story_links import StoryLinksStage
from ai_assistant.orchestration.task_scheduler import SPAWN, spawning
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import (
    OWNERS_SAY,
    FakeModelProvider,
    FakePlanStore,
    FakeStoryStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.parties import OWNER_READ

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

pytestmark = pytest.mark.anyio

AT: Final = datetime(2026, 12, 8, 9, tzinfo=UTC)
WORK_ID: Final = "3f1d1c62-4c2b-4f7e-9d5a-6a1f5a0b2c10"
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
NO_ONE: Final = PeopleSet.no_one()
BOTH: Final = Say.owner_with_a_stranger()
STRANGERS: Final = Say.a_stranger()
OWNERS_HOME: Final = RecordHome.owners()
_OWNER_ALONE: Final = Viewers.named((OWNER_PERSON_ID,))
#: The owner's words a work was shown, stored with a stamp no conversion of the work's
#: say makes: the owner for anyone, beside the hub's (a record hub code wrote).
SHOWN_SCORE: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL),
    HUB_STAMP,
)
#: A sender no link identifies (ADR-0368 §6's second row).
UNIDENTIFIED: Final = InputSender(speaker=UNKNOWN)
#: The owner by a link lowered to weak.
OWNER_WEAK: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)


# --- the work, as the engine admits one in the build's modes ----------------------------------


def _work(
    *senders: ReadSender,
    labels: tuple[PeopleSet, ...] = (OWNER,),
    message_scores: tuple[RecordedMessageScore, ...] = (),
    records_mark: bool = True,
) -> ActivationState:
    """A hub chat message admitted as production admits it: the mark recorded, the check
    deciding (``app/composition.py``'s modes)."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="a request")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=senders or (OWNER_READ,),
        labels=labels,
        message_scores=message_scores,
        check_decides=True,
        records_mark=records_mark,
    )


@contextlib.contextmanager
def _running(state: ActivationState) -> Iterator[ActivationState]:
    """Run inside ``state``'s work, as acting runs a call inside it."""
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        yield state
    finally:
        CURRENT_ACTIVATION.reset(token)


def _shown_message() -> TranscriptMessage:
    return TranscriptMessage(
        conversation_id="c-1",
        position=1,
        written_at=AT,
        author=MessageAuthor.USER,
        text="Find a campsite.",
        device_id="phone",
        message_id="m-1",
        score=SHOWN_SCORE,
    )


def _handed(state: ActivationState, stage: str, run: str, *sources: HeldSource) -> None:
    """A run of ``stage`` handed ``sources``, each a block of its own, as each stage keeps them."""
    held = BlockList()
    for index, one in enumerate(sources):
        held.add(f"record-{index}", BlockKind.MEMORY, one)
    blocks = held.blocks
    if stage == "understanding":
        handed_understanding(state, int(run), blocks)
    elif stage == "planning":
        handed_round(state, run, blocks)
    else:
        handed_digest(state, run, blocks)


def _version(version: int, *, relayed: bool = False) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="a meaning",
        relayed=relayed,
        score=reach_score(None),
    )


def _joined(say: Say, level: Sureness, *, sender: InputSender | None = None) -> JoinedInput:
    """An input joining the work, its one message's voice ``say`` at ``level``, from
    ``sender``: a sender no link identifies brings the work's level to none at its join."""
    return JoinedInput(
        joined_at=AT,
        channel=CHAT,
        messages=(
            RecordedInputMessage(
                text="and this", sent_at=AT, sender=sender, score=said_score(say, level)
            ),
        ),
        score=said_score(say, level),
    )


def _tap(level: Sureness) -> ApprovalTap:
    return ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, person=OWNER_PERSON_ID, level=level
    )


# --- the cases §2:5, §2:6 and §11 name --------------------------------------------------------


def _shown_a_stored_record() -> ActivationState:
    state = _work()
    _handed(state, "understanding", "1", _shown_message())
    return state


def _at_none() -> ActivationState:
    """An unidentified sender's work, at none from its start, shown the owner's words."""
    state = _work(ReadSender(UNIDENTIFIED))
    _handed(state, "understanding", "1", _shown_message())
    assert state.said_now()[1] is Sureness.NONE, "the premise: the work stands at none"
    return state


def _tap_outcome(level: Sureness) -> ActivationState:
    """A tap's outcome's work, as ``Engine._admit_approval`` admits it: its input carries
    the request's voice with its tapper's, at the level the tap came by (``tap_said``)."""
    return admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        said=(OWNERS_SAY, level),
        tap=_tap(level),
        labels=(OWNER,),
        check_decides=True,
        records_mark=True,
    )


def _tap_at_none() -> ActivationState:
    """A tap's outcome's work whose tap came at none, shown the owner's words."""
    state = _tap_outcome(Sureness.NONE)
    _handed(state, "understanding", "1", _shown_message())
    assert state.said_now()[1] is Sureness.NONE, "the premise: a tap at none"
    return state


def _relayed() -> ActivationState:
    state = _shown_a_stored_record()
    state.understood(_version(1, relayed=True), limit=4)
    assert state.said_now()[0] == BOTH, "the premise: the relay mark's stranger"
    return state


def _sureness_below_its_messages() -> ActivationState:
    """The owner's message stamped at normal, the work's sureness weak: a level no stamp holds."""
    message = Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER_ALONE, sureness=Sureness.NORMAL)
    )
    state = _work(OWNER_WEAK, message_scores=(RecordedMessageScore(position=0, score=message),))
    _handed(state, "understanding", "1", _shown_message())
    assert state.said_now() == (OWNERS_SAY, Sureness.WEAK), "the premise: weak, by no stamp"
    assert derived_level(state.activation_score) is Sureness.NORMAL
    return state


_DIGESTS_READ: Final = Recorded(people=OWNER, said=UNRULED)


def _digest_before_its_findings() -> ActivationState:
    """A digest read a page only the owner may see: the mark met it, the fold did not."""
    state = _work(labels=(ANYONE,))
    _handed(state, "understanding", "1", _shown_message())
    _handed(state, "digesting", "result:1", _DIGESTS_READ)
    assert state.mark == OWNER, "the premise: the mark met the digest's run"
    return state


def _digest_after_its_findings() -> ActivationState:
    state = _digest_before_its_findings()
    _handed(state, "planning", "round:2", Findings(BuiltFrom((_DIGESTS_READ,))))
    assert state.said_now()[0] == BOTH, "the premise: the findings' anyone's voice"
    return state


def _re_run() -> ActivationState:
    """The first pass shown a page, then the re-run, its second pass shown the owner's words."""
    state = _work()
    page = Recorded(people=ANYONE, said=UNRULED)
    _handed(state, "understanding", "1", page)
    state.understood(_version(1), limit=4)
    held = BlockList()
    held.add("page", BlockKind.MEMORY, page)
    state.take_cut(TakenCut(people=OWNER, links=0, unread=0, first_pass=held.blocks))
    state.rerun_begins()
    _handed(state, "understanding", "2", _shown_message())
    assert UNKNOWN not in holders_of(state.activation_score), "the premise: counted afresh"
    return state


def _converted_blocks() -> ActivationState:
    """Blocks rendered from derived values: a record as read, a value code sets, findings."""
    state = _work()
    _handed(
        state,
        "planning",
        "round:1",
        Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK)),
        Recorded(people=OWNER, said=NOTHING),
        BuiltFrom((Recorded(people=ANYONE, said=Said(say=OWNERS_SAY, level=Sureness.NORMAL)),)),
    )
    return state


def _join_at_none() -> ActivationState:
    state = _shown_a_stored_record()
    state.take_inputs((_joined(STRANGERS, Sureness.NONE, sender=UNIDENTIFIED),), merged=())
    assert state.said_now()[1] is Sureness.NONE, "the premise: the join left it at none"
    return state


_CASES: Final[dict[str, Callable[[], ActivationState]]] = {
    "shown-a-stored-record": _shown_a_stored_record,
    "a-work-at-none": _at_none,
    "a-tap-at-none": _tap_at_none,
    "a-relay-mark": _relayed,
    "a-sureness-below-its-messages": _sureness_below_its_messages,
    "a-digests-run-before-its-findings": _digest_before_its_findings,
    "a-digests-run-after-its-findings": _digest_after_its_findings,
    "a-re-run": _re_run,
    "blocks-converted-from-derived-values": _converted_blocks,
    "a-join-at-none": _join_at_none,
}

#: The placements §9's table names, as each write reads its state's: the mark at a claim, at
#: a home's write, and a message's.
_PLACEMENTS: Final[dict[str, Callable[[ActivationState], Placement]]] = {
    "the-mark-at": lambda state: state.score_at(OWNERS_HOME, AT),
    "the-mark-for-a-person": lambda state: state.score_for(RecordHome.person(OWNER_PERSON_ID)),
    "a-messages": lambda state: state.sent_score(OWNERS_HOME, ANYONE),
}


def _derived(score: Score) -> tuple[object, ...]:
    return derived_say(score), derived_level(score), derived_home(score), derived_placement(score)


def _persons(score: Score) -> set[str]:
    return {one for one in holders_of(score) if isinstance(one, str) and one.startswith("person:")}


# --- §3:1, §3:5: every stamp, and the build's derived values --------------------------------


@pytest.mark.parametrize("case", list(_CASES), ids=list(_CASES))
@pytest.mark.parametrize("placed", list(_PLACEMENTS), ids=list(_PLACEMENTS))
@pytest.mark.parametrize("hubs", [False, True], ids=["no-hub-stamp", "the-hubs-stamp"])
def test_a_write_holds_every_stamp_of_the_activations_score_and_derives_the_builds(
    case: str, placed: str, *, hubs: bool
) -> None:
    """§3:1, §3:3, §3:5: for each case §2:5, §2:6 and §11 name, at each placement §9 names."""
    state = _CASES[case]()
    placement = _PLACEMENTS[placed](state)
    as_built = converted_score(*state.said_now(), placement)
    written = state.written_now().at(placement)
    if hubs:
        as_built, written = with_hubs_stamp(as_built), with_hubs_stamp(written)

    assert set(state.carried_score().stamps) <= set(written.stamps)
    assert set(as_built.stamps) <= set(written.stamps)
    assert set(written.stamps) == {*state.carried_score().stamps, *as_built.stamps}, "no other"
    assert _derived(written) == _derived(as_built)


@pytest.mark.parametrize("case", list(_CASES), ids=list(_CASES))
def test_the_score_a_write_takes_in_is_the_activations_whole_or_re_held_at_none(case: str) -> None:
    """§3:1, §3:3: the activation's score whole where the work stands above none; at none,
    every person's stamp held as Unknown at its own viewers, and every other stamp kept."""
    state = _CASES[case]()
    score = state.activation_score
    carried = state.carried_score()
    if state.said_now()[1] is not Sureness.NONE:
        assert carried == score
        return
    assert _persons(carried) == set()
    persons = [one for one in score.stamps if one.speaker == OWNER_PERSON_ID]
    assert persons, "the premise: the work was shown the owner"
    for one in persons:
        assert Stamp(speaker=UNKNOWN, viewers=one.viewers) in carried.stamps
    others = [one for one in score.stamps if one.speaker != OWNER_PERSON_ID]
    assert set(others) <= set(carried.stamps)


def test_a_write_at_none_holds_no_person_the_build_does_not() -> None:
    """§3:3: the owner's words a work at none was shown raise no write's level or home."""
    state = _at_none()
    written = state.written_now().at(state.score_at(OWNERS_HOME, AT))
    assert derived_level(written) is Sureness.NONE
    assert derived_home(written) == RecordHome.shared()
    assert OWNER_PERSON_ID not in holders_of(written)


# --- §4:1, and §8's first three rows: a ticketed write ----------------------------------------


async def _ticketed_call(world: _World, level: Sureness) -> tuple[ToolCall, str]:
    request = await _ticket(world, SPAWN, level=level)
    call = _under(request, SPAWN, {"instruction": "check back", "delay_minutes": 30})
    return call, str(request.id)


async def test_row_1_a_ticketed_write_whose_tap_stood_above_none_takes_the_works_voices() -> None:
    """§8's first row, §4:1: the work's say and level, the tapper's voice with its request's
    and every block taken in, at the lowest of their levels; placement and home as built."""
    world = _World()
    call, request = await _ticketed_call(world, Sureness.WEAK)
    state = _work()
    _handed(state, "planning", "round:1", Recorded(people=ANYONE, said=UNRULED))
    state.hold_taps(((request, _tap(Sureness.WEAK)),))
    placement = state.score_at(OWNERS_HOME, AT)
    as_built = converted_score(*state.call_said(call), placement)
    written = state.call_written(call).at(placement)

    assert (derived_say(as_built), derived_level(as_built)) == (OWNERS_SAY, Sureness.WEAK)
    assert (derived_say(written), derived_level(written)) == (BOTH, Sureness.WEAK)
    assert derived_home(written) == derived_home(as_built) == OWNERS_HOME
    assert derived_placement(written) == derived_placement(as_built)
    assert set(state.activation_score.stamps) <= set(written.stamps)


async def test_row_2_a_ticketed_write_at_none_after_a_join_keeps_the_builds_home_and_level() -> (
    None
):
    """§8's second row, §11: the tapper at the tap's strength with a stranger beside: the
    say gains a stranger, the level and the home stay the build's."""
    world = _World()
    call, request = await _ticketed_call(world, Sureness.WEAK)
    state = _shown_a_stored_record()
    state.take_inputs((_joined(STRANGERS, Sureness.NONE, sender=UNIDENTIFIED),), merged=())
    assert state.said_now()[1] is Sureness.NONE, "the premise: a join left it at none"
    state.hold_taps(((request, _tap(Sureness.WEAK)),))
    placement = state.score_at(OWNERS_HOME, AT)
    as_built = converted_score(*state.call_said(call), placement)
    written = state.call_written(call).at(placement)

    assert derived_say(as_built) == OWNERS_SAY
    assert derived_say(written) == BOTH
    assert derived_level(written) == derived_level(as_built) == Sureness.WEAK
    assert derived_home(written) == derived_home(as_built) == OWNERS_HOME
    assert derived_placement(written) == derived_placement(as_built)


async def test_row_3_a_ticketed_write_at_a_tap_at_none_is_a_stranger_at_none_as_built() -> None:
    """§8's third row, §3:3: a stranger at none, the same as built."""
    world = _World()
    call, request = await _ticketed_call(world, Sureness.NONE)
    state = _tap_at_none()
    state.hold_taps(((request, _tap(Sureness.NONE)),))
    placement = state.score_at(OWNERS_HOME, AT)
    as_built = converted_score(*state.call_said(call), placement)
    written = state.call_written(call).at(placement)

    assert (derived_say(as_built), derived_level(as_built)) == (STRANGERS, Sureness.NONE)
    assert _derived(written) == _derived(as_built)


async def test_a_call_under_no_ticket_holds_nothing_beside_the_works_own() -> None:
    world = _World()
    call, _ = await _ticketed_call(world, Sureness.NORMAL)
    state = _shown_a_stored_record()
    assert state.call_written(call).beside is None, "its tap not held: the work's own"
    plain = call.model_copy(
        update={"decision": call.decision.model_copy(update={"approval": None})}
    )
    assert state.call_written(plain) == state.written_now()


# --- §8's other rows ----------------------------------------------------------------------------


#: A stored note no person may see: the hub's hold alone, for the hub (ADR-0417 §4:3).
_NO_ONES_NOTE: Final = StoryNote(
    note_id=1,
    text="a note",
    author=StoryNoteAuthor.PLANNING,
    written_during="a-1",
    outside=False,
    written_at=AT,
    score=Score.of(
        Stamp(
            speaker=HUB_ENTITY_ID,
            viewers=Viewers.named((HUB_ENTITY_ID,)),
            sureness=Sureness.NORMAL,
        )
    ),
)


def test_row_4_a_record_whose_privacy_names_no_person_narrows_the_write_to_no_one() -> None:
    """§8's fourth row: the build names the owner alone with the mark no one (ADR-0417 §9's
    reach of no one coming back the person alone); the record's hold of the hub's is
    carried in, and the write is seen by no one."""
    state = _work()
    _handed(state, "planning", "round:1", _NO_ONES_NOTE)
    assert state.mark == NO_ONE, "the premise: the mark no one"
    placement = state.score_at(OWNERS_HOME, AT)
    as_built = converted_score(*state.said_now(), placement)
    written = state.written_now().at(placement)

    assert derived_placement(as_built).reach == OWNER
    assert derived_placement(written).reach == NO_ONE
    assert derived_say(written) == derived_say(as_built)
    assert derived_level(written) == derived_level(as_built)
    assert derived_home(written) == derived_home(as_built)


def test_row_6_a_work_whose_mark_is_not_recorded_meets_its_homes_people_with_its_privacy() -> None:
    """§8's last row: the home's people, met with the activation's privacy (a build only a
    test makes): the owner's work shown a record no person may see."""
    state = _work(records_mark=False)
    _handed(state, "planning", "round:1", _NO_ONES_NOTE)
    assert state.mark is not None
    placement = state.score_at(OWNERS_HOME, AT)
    as_built = converted_score(*state.said_now(), placement)
    written = state.written_now().at(placement)

    assert derived_placement(as_built).reach == OWNER, "the home's people"
    assert derived_placement(written).reach == NO_ONE, "met with the activation's privacy"
    assert derived_say(written) == derived_say(as_built)
    assert derived_level(written) == derived_level(as_built)
    assert derived_home(written) == derived_home(as_built) == OWNERS_HOME


# --- each site §9 gives to §3 takes the rule --------------------------------------------------


def test_a_calls_effect_record_takes_the_activations_score_and_the_hubs() -> None:
    """§9's first row: ``_running_scores``, the scoring acting claims a call's record by."""
    state = _shown_a_stored_record()
    with _running(state):
        scores = _running_scores()
        assert scores is not None
        call = _story_call(NOTE_STORY, {STORY_ARGUMENT: "story:1", NOTE_ARGUMENT: "Pack."})
        claimed = scores(call, OWNERS_HOME, AT)
    assert claimed == with_hubs_stamp(state.written_now().at(state.score_at(OWNERS_HOME, AT)))
    assert set(SHOWN_SCORE.stamps) <= set(claimed.stamps)


async def _delivered(state: ActivationState, fitted: Fitted) -> Score:
    transcript = _Transcript()
    place = _ConversationWriter(writer=transcript, conversation_id="conv-1")
    with _running(state):
        await place.deliver(replace(place.fitted("the reply"), **_fields(fitted)), effect_id="e-1")
    (message,) = transcript.held
    return message.score


def _fields(fitted: Fitted) -> dict[str, Any]:
    return {
        "shipped": fitted.shipped,
        "said": fitted.said,
        "on_a_yes": fitted.on_a_yes,
        "audience": fitted.audience,
    }


async def test_the_works_own_message_takes_the_activations_score() -> None:
    """§9's third row: no hub's stamp, the mark (``sent_score``)."""
    state = _shown_a_stored_record()
    score = await _delivered(state, Fitted(text="", audience=ANYONE))
    placement = state.sent_score(OWNERS_HOME, ANYONE)
    assert score == state.written_now().at(placement)
    assert set(SHOWN_SCORE.stamps) <= set(score.stamps)
    assert _derived(score) == _derived(converted_score(*state.said_now(), placement))


async def test_the_couldnt_finish_message_takes_the_activations_score_and_the_hubs() -> None:
    """§9's fourth row: the same, and the hub's stamp."""
    state = _shown_a_stored_record()
    score = await _delivered(state, Fitted(text="", shipped=True, audience=ANYONE))
    placement = state.sent_score(OWNERS_HOME, ANYONE)
    assert score == with_hubs_stamp(state.written_now().at(placement))


async def test_a_tickets_text_keeps_its_score_as_built() -> None:
    """§4:2, §9's fifth row: its tapper's voice alone at the place's audience, until PO."""
    state = _shown_a_stored_record()
    tapper = (OWNERS_SAY, Sureness.WEAK)
    score = await _delivered(state, Fitted(text="", said=tapper, on_a_yes=True, audience=ANYONE))
    placement = state.sent_score(OWNERS_HOME, ANYONE, on_a_yes=True)
    assert score == converted_score(*tapper, placement)
    assert not set(SHOWN_SCORE.stamps) & set(score.stamps), "none of the activation's"


async def test_a_spawns_task_takes_the_activations_score() -> None:
    """§9's seventh row: the setting work's mark at the spawn."""
    world = _World()
    spawner = _spawner(activation())
    state = _shown_a_stored_record()
    call = _story_call(SPAWN, {"instruction": "check back", "delay_minutes": 30})
    with _running(state), spawning(spawner):
        spawned = await world.calls.run_claiming(
            call, spawn_effect(spawner.activation_id), match=None, deliberate_repeat=False
        )
    task = await _spawned_task(world, spawned)
    assert set(SHOWN_SCORE.stamps) <= set(task.score.stamps)
    as_built = converted_score(
        *state.said_now(), state.score_at(RecordHome.person(OWNER_PERSON_ID), AT)
    )
    assert _derived(task.score) == _derived(as_built)


async def test_a_ticketed_spawns_task_takes_the_works_voices_beside_its_tapper() -> None:
    """§4:1 through ``_call_said``: the build's tapper's voice kept beside the work's."""
    world = _World()
    call, request = await _ticketed_call(world, Sureness.WEAK)
    spawner = _spawner(activation())
    effect = spawn_effect(spawner.activation_id).model_copy(update={"ticket": request})
    state = _shown_a_stored_record()
    state.hold_taps(((request, _tap(Sureness.WEAK)),))
    with _running(state), spawning(spawner):
        spawned = await world.calls.run_claiming(call, effect, match=None, deliberate_repeat=False)
    task = await _spawned_task(world, spawned)
    assert set(SHOWN_SCORE.stamps) <= set(task.score.stamps)
    assert (task.say, task.level) == (OWNERS_SAY, Sureness.WEAK)
    assert derived_home(task.score) == OWNERS_HOME


async def test_a_story_a_call_starts_its_note_and_a_grouping_story_take_the_activations_score() -> (
    None
):
    """§9's rows for ``StoryCalls._start``, ``_note`` and ``_group``."""
    stories, memory = await _stores()
    trip = await _story(stories)
    state = _shown_a_stored_record()
    calls = _story_calls(stories=stories, memory=memory)
    with _running(state):
        await calls.run(_story_call(NOTE_STORY, {STORY_ARGUMENT: trip, NOTE_ARGUMENT: "Pack."}))
        started = await calls.run(
            _story_call(START_STORY, {NOTES_ARGUMENT: ["A trip."]}, decision="decision:2")
        )
        grouped = await calls.run(
            _story_call(
                GROUP_STORY,
                {STORIES_ARGUMENT: [trip], NOTES_ARGUMENT: ["Both trips."]},
                decision="decision:3",
            )
        )
    assert started.outcome is ToolOutcome.SUCCEEDED, started
    assert grouped.outcome is ToolOutcome.SUCCEEDED, grouped
    expected = state.written_now().at(state.score_for(OWNERS_HOME))
    (note,) = await _notes(stories, trip)
    assert note.score == expected
    new = [one for one in (await stories.export()).stories if one.story.story_id != trip]
    assert len(new) == 2, "the started story and the grouping story"
    for one in new:
        # The header as the store holds it, its members' scores met in as built (ADR-0433).
        assert set(expected.stamps) <= set(one.story.score.stamps)
        assert [part.score for part in one.notes] == [expected]


def test_a_writes_rule_reads_the_say_and_the_score_at_one_moment() -> None:
    """§3:1: the activation's score as it stands at the write, read with the work's say."""
    state = _shown_a_stored_record()
    before = state.written_now()
    _handed(state, "planning", "round:2", Recorded(people=ANYONE, said=UNRULED))
    after = state.written_now()
    assert UNKNOWN not in holders_of(before.carried)
    assert UNKNOWN in holders_of(after.carried)
    assert before.said == (OWNERS_SAY, Sureness.NORMAL)
    assert after.said == (BOTH, Sureness.NORMAL)


async def test_an_approval_request_takes_the_asking_activations_score() -> None:
    """§9's sixth row: the asking work's mark at the write, its derived mark the build's."""
    plans = FakePlanStore()
    runner = ApprovalCalls(stores=holder(plans=plans), expiry=_DAY, now=lambda: AT)
    state = _shown_a_stored_record()
    with _running(state), asking(_asker()):
        answer = await runner.run_claiming(
            _approval_call(), _approval_effect(), match=None, deliberate_repeat=False
        )
    assert isinstance(answer, ToolResult), answer
    (request,) = (await plans.export()).approval_requests
    placement = state.score_at(RecordHome.person(OWNER_PERSON_ID), AT)
    assert request.score == state.written_now().at(placement)
    as_built = converted_score(*state.said_now(), placement)
    assert _derived(request.score) == _derived(as_built)
    assert request.mark == derived_placement(as_built).reach


async def test_a_profile_field_a_ticket_sets_takes_the_works_voices_beside_its_tapper() -> None:
    """§9's ``PersonModelCalls._ticketed`` row, §4:1 through ``_work_said``."""
    world = _PersonWorld()
    request = _person_request(SET_PROFILE, field="address", value="Robin")
    state = _shown_a_stored_record()
    _handed(state, "planning", "round:1", Recorded(people=ANYONE, said=UNRULED))
    state.hold_taps(((str(request.id), _tap(Sureness.WEAK)),))
    call = _person_ticketed(request)
    with _running(state):
        expected = state.call_written(call).at(state.score_for(RecordHome.person(OWNER_PERSON_ID)))
        answer = await PersonModelCalls(blocks=world.blocks, requests=_Requests(request)).run(call)
    assert isinstance(answer, ToolResult), answer
    model = await world.people.read(OWNER_PERSON_ID)
    assert model is not None
    (change,) = model.changes
    assert change.score == expected
    assert (change.say, change.level) == (BOTH, Sureness.WEAK), "§8's first row"


async def test_a_story_the_links_stage_starts_takes_the_activations_score() -> None:
    """§9's ``StoryLinksStage.record`` row: the carried score beside the work's say."""
    stories = FakeStoryStore(now=lambda: AT)
    memory = await story_memory_of(story_episode("a-1"))
    state = _shown_a_stored_record()
    placement = state.score_for(OWNERS_HOME)
    decision = await StoryLinksStage(stores=bound_stores(memory, stories)).record(
        [story_activation("a-1")],
        sight=OWNERS_SIGHT,
        home=OWNERS_HOME,
        activation_id="now",
        placement=placement,
        said=state.said_now(),
        carried=state.carried_score(),
    )
    assert decision.started is not None
    header = await stories.header(decision.started)
    assert header is not None
    expected = state.written_now().at(placement)
    assert set(expected.stamps) <= set(header.score.stamps)
    assert header.home == derived_home(converted_score(*state.said_now(), placement))


async def test_the_engine_hands_the_links_stage_the_works_carried_score(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The engine reads the carried score with the work's say, at one moment (§3:1)."""
    handed: list[tuple[object, object]] = []
    record = StoryLinksStage.record

    async def spying(self: StoryLinksStage, *args: Any, **kwargs: Any) -> Any:
        handed.append((kwargs.get("said"), kwargs.get("carried")))
        return await record(self, *args, **kwargs)

    monkeypatch.setattr(StoryLinksStage, "record", spying)
    completer = FakeToolCallingCompleter.scripted(RoundResponse(text="It is at Riverside."))
    harness, _, _ = await _story_harness(completer)
    conversation = await _conversation(harness)
    await _say(harness, conversation, "where is the trip?")
    episode = await _settled(harness, conversation, seeded=frozenset({"activation:past"}))

    assert episode.processing_record is not None
    (said, carried) = handed[0]
    assert isinstance(carried, Score)
    assert set(episode.processing_record.trigger.score.stamps) <= set(carried.stamps)
    assert said is not None


async def test_a_messages_effect_record_and_the_reply_carry_what_the_work_was_shown() -> None:
    """§9's second and third rows end to end: the work searches a memory stored with a
    stamp no conversion of its say makes; its reply and the reply's record carry it."""
    shown = _SAID.model_copy(update={"score": SHOWN_SCORE})
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(
            calls=(_engine_call("c1", "search_memories", query="dentist", looking_for="when"),)
        ),
        says("It is with Dr Rao.", text="Answering."),
        RoundResponse(),
    )
    harness = await _searching_harness(completer, shown)
    conversation = await _conversation(harness)

    await _say(harness, conversation, "when is the dentist?")
    frozen = await _settled(harness, conversation, seeded=frozenset({shown.id}))

    activation_id = frozen.id.removeprefix("activation:")
    effects = await harness.plans.activation_effects([activation_id])
    (message_effect,) = [one for one in effects if one.place is not None]
    replies = [
        one
        for one in await _engine_messages(harness, conversation)
        if one.author is MessageAuthor.ASSISTANT
    ]
    (reply,) = replies
    owner_for_anyone = SHOWN_SCORE.stamps[1]
    assert owner_for_anyone.speaker == OWNER_PERSON_ID
    assert owner_for_anyone in message_effect.score.stamps
    assert owner_for_anyone in reply.score.stamps
    assert HUB_STAMP in reply.score.stamps, "the memory's hold of the hub's"
    assert (derived_say(reply.score), derived_level(reply.score)) == (OWNERS_SAY, Sureness.NORMAL)
    assert reply.home == OWNERS_HOME


# --- §6:1 and §8's fifth row: the tidy-up's summary ---------------------------------------------


async def test_row_5_a_tidy_ups_summary_takes_the_activations_score_in() -> None:
    """§6:1, §8's fifth row: the say and level of what its run read, taken together with the
    activation's: its voices added, its level the lower, its placement met with its privacy."""
    carried = Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER_ALONE, sureness=Sureness.WEAK),
        Stamp(speaker=UNKNOWN, viewers=Viewers.no_one()),
    )
    built = await _tidied(None)
    written = await _tidied(lambda: carried)

    assert set(carried.stamps) <= set(written.stamps)
    assert set(built.stamps) <= set(written.stamps)
    assert derived_say(built) == OWNERS_SAY
    assert derived_say(written) == BOTH, "its voices added"
    assert derived_level(written) is Sureness.WEAK, "its level the lower"
    assert derived_placement(built).reach == OWNER
    assert derived_placement(written).reach == NO_ONE, "met with the activation's privacy"


async def _tidied(carried: Callable[[], Score] | None) -> Score:
    stories, memory, trip = await _trip()
    model = FakeModelProvider(_tidy_reply_text(["A camping trip to Riverside."]))
    outcome = await _tidy_up(model, stories, memory).run(
        trip, sight=_TIDY_SIGHT, tends=OWNERS_HOME, carried=carried
    )
    assert outcome.version is not None, outcome
    return outcome.version.score


def test_the_tidy_ups_task_reads_the_works_carried_score_beside_its_sight() -> None:
    """§6:1's glue: the phases carry the work's carried score into the task the tidy-ups run
    in (``_running_carried``), and the tidy-up call reads it there, or its own work's."""
    state = _shown_a_stored_record()
    with _running(state):
        carried = _running_carried()
        assert carried is not None
        assert carried() == state.carried_score()
        assert StoryCalls._asking_score() is not None
    assert _running_carried() is None
    assert StoryCalls._asking_score() is None, "no work, no score"
    sight = state.sight
    assert sight is not None
    with tidy_up_asked_by(sight, carried):
        assert StoryCalls._asking_score() is carried


# --- what stays as built (§5, §7:1) -----------------------------------------------------------


def test_a_runs_score_stays_its_works_say_and_level_at_its_shown() -> None:
    """§5:1, ADR-0436 §3:1: a round, a version and a digest's run keep ``run_score``, the
    work's say and level converted at the run's shown, no stamp of the activation's in it."""
    state = _shown_a_stored_record()
    with _running(state):
        digest = running_run_score(OWNER)
    assert digest == converted_score(*state.said_now(), score_of(OWNER, at=None))
    state.understood(_version(1), limit=4)
    (version,) = state.understanding
    assert version.score == state.run_score(state.run_blocks[0].shown)
    for one in (digest, version.score):
        assert HUB_STAMP not in one.stamps, "the shown record's hold of the hub's is not in it"


def test_the_episodes_writer_reads_no_activation_score() -> None:
    """§7:1: every write of the episode is as built, its writer reading the fold alone."""
    source = inspect.getsource(activation_writer)
    for member in ("activation_score", "carried_score", "written_now", "call_written"):
        assert member not in source


async def test_a_later_write_to_a_stored_story_stays_as_built() -> None:
    """§7:1, ADR-0433 §2: a link to a stored story takes the rule's score, not the
    activation's."""
    stories, memory = await _stores()
    trip = await _story(stories)
    state = _shown_a_stored_record()
    with _running(state):
        await _story_calls(stories=stories, memory=memory).run(
            _story_call(LINK_STORY, {STORY_ARGUMENT: trip})
        )
    header = await stories.header(trip)
    assert header is not None
    assert not set(SHOWN_SCORE.stamps) - {HUB_STAMP} & set(header.score.stamps)


async def test_a_reply_at_none_holds_the_re_held_stamps_and_the_hubs_of_an_episode_it_saw() -> None:
    """§3:1, §3:3 on the engine's path, exactly (the coordinator's ruling on this lane's
    STOP): an unlinked device's work stands at none and is shown the owner's earlier
    episode; its reply holds that episode's owner stamps as Unknown at their viewers and the
    hub's stamp the episode carried, beside the build's, and no other. Its say, level and
    home are the build's: a stranger, none, the shared things. A work's own message holds
    the hub's stamp where something it saw held it; §9's "No" for that row is what the
    build's score adds."""
    completer = FakeToolCallingCompleter.scripted(
        says("Hi."), RoundResponse(), says("Hi."), RoundResponse()
    )
    harness = Harness(
        understanding=understanding_stage(),
        tools=(_BOOK,),
        phases=_phases(completer),
        identities=chat_identities(),
    )
    await harness.engine.set_my_devices([_PHONE, _LAPTOP])
    owners = (await harness.engine.start_conversation()).id
    await harness.engine.write_message(
        owners, message=UserMessage(device_id=_PHONE.device_id, message_id="m-1", text="hello")
    )
    earlier = await _settled(harness, owners)
    assert HUB_STAMP in earlier.score.stamps, "the premise: the episode holds the hub's stamp"
    assert OWNER_PERSON_ID in holders_of(earlier.score)

    unlinked = (await harness.engine.start_conversation()).id
    await harness.engine.write_message(
        unlinked, message=UserMessage(device_id=_LAPTOP.device_id, message_id="m-1", text="hello")
    )
    (_, reply) = await _answered(harness.engine, unlinked, 1)

    assert reply.author is MessageAuthor.ASSISTANT
    assert reply.score == Score.of(
        # The build's, and the input's own: Unknown for anyone and for the owner.
        Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()),
        Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE),
        # The episode's hold of the hub's, carried in (§3:1).
        HUB_STAMP,
    )
    assert (derived_say(reply.score), derived_level(reply.score)) == (STRANGERS, Sureness.NONE)
    assert reply.home == RecordHome.shared()


@dataclass
class _FittingTranscript:
    """The chat writer's fit and send as ``ChatWriter`` makes them: each cut to what one
    read returns at ``max_bytes`` (``fitted_message``), the send fitting again."""

    max_bytes: int
    held: list[NewMessage] = field(default_factory=list)

    def fitted(self, conversation_id: str, message: NewMessage) -> NewMessage:
        return fitted_message(conversation_id, message, max_bytes=self.max_bytes)

    async def send(self, conversation_id: str, message: NewMessage) -> MessageReceipt | None:
        self.held.append(self.fitted(conversation_id, message))
        return MessageReceipt(
            conversation_id=conversation_id, outcome=SendOutcome.RECORDED, position=len(self.held)
        )


async def test_a_reply_wider_than_the_widest_stamps_reports_exactly_what_was_written() -> None:
    """The first fit measures the widest score a build's message held before this lane;
    the activation's score can cost more, so the delivery fits again with the score it
    writes, and what it reports written is what the transcript holds (ADR-0284 §4:1)."""
    state = _work()
    for viewers in (Viewers.anyone(), _OWNER_ALONE):
        for sureness in (Sureness.WEAK, Sureness.NORMAL):
            spoken = Stamp(speaker=OWNER_PERSON_ID, viewers=viewers, sureness=sureness)
            _handed(state, "planning", f"round:{viewers.kind}-{sureness}", _scored(spoken))
        _handed(
            state,
            "planning",
            f"round:{viewers.kind}",
            _scored(Stamp(speaker=UNKNOWN, viewers=viewers)),
        )
    assert len(state.written_now().at(state.sent_score(OWNERS_HOME, ANYONE)).stamps) > len(
        WIDEST_STAMPS.stamps
    ), "the premise: a score wider than the widest the first fit measured"
    transcript = _FittingTranscript(max_bytes=2500)
    place = _ConversationWriter(writer=transcript, conversation_id="conv-1")
    first = replace(place.fitted("x" * 3000), audience=ANYONE)
    with _running(state):
        delivered = await place.deliver(first, effect_id="e-1")

    (stored,) = transcript.held
    assert len(stored.text) < len(first.text), "the premise: the score cut it further"
    assert delivered.written == stored.text
    assert stored.cut_off


def _scored(stamp: Stamp) -> TranscriptMessage:
    return _shown_message().model_copy(update={"score": Score.of(stamp)})
