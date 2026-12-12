"""ADR-0438 §7:3: what understanding's lowering changes in each record a work writes.

A lowering is a kept step of the activation's score (ADR-0418 §8:3), so every write that
carries the score carries its stamps (ADR-0438 §7:2): §9's table names each such site. For
each, against the same work marked ``none``:

* **``weak``**: its stored score gains (r, anyone, ``weak``) for each person or entity
  requester, and no other stamp; its derived say is unchanged and its derived level is no
  higher than ``weak`` (the owner's work, at normal, writes at weak).
* **``unknown``**: its stored score gains (Unknown, anyone), and no other stamp; its derived
  say gains a stranger and its derived level is unchanged (normal, a person speaking).
* **Each**: its derived home and placement are unchanged, the stamps' viewers being anyone
  (ADR-0418 §8's note: authority lowers, privacy does not move).

The records whose score the lowering does not reach stay as built, each by its own clause:
a ticket's text (ADR-0438 §4:2), a run's score, an understanding version's own included
(§5:1), the episode (§7:1, its writer reading no activation score) and a later write to a
stored story (§7:1).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from sight_support import holder
from story_support import activation as story_activation
from story_support import episode as story_episode
from story_support import memory_of as story_memory_of
from task_support import activation, spawn_effect
from test_approval_calls import _DAY, _asker
from test_approval_calls import _call as _approval_call
from test_approval_calls import _effect as _approval_effect
from test_person_block import _World as _PersonWorld
from test_person_calls import _request as _person_request
from test_person_calls import _Requests
from test_person_calls import _ticketed as _person_ticketed
from test_story_calls import _call as _story_call
from test_story_calls import _calls as _story_calls
from test_story_calls import _notes, _stores, _story
from test_task_manager import _spawned_task, _spawner, _World
from test_the_lowering import _added, _expected, _version
from test_writes_carry_the_activations_score import (
    ANYONE,
    AT,
    OWNERS_HOME,
    _delivered,
    _handed,
    _running,
    _shown_a_stored_record,
    _tap,
    _tidied,
)
from understanding_support import OWNERS_SIGHT, bound_stores

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    RequesterDoubt,
    Score,
    Sureness,
    ToolOutcome,
    ToolResult,
)
from ai_assistant.orchestration.approval_calls import ApprovalCalls, asking
from ai_assistant.orchestration.person_calls import SET_PROFILE, PersonModelCalls
from ai_assistant.orchestration.phase_path import Fitted, _running_scores
from ai_assistant.orchestration.said import UNRULED, Recorded
from ai_assistant.orchestration.story_calls import (
    GROUP_STORY,
    LINK_STORY,
    NOTE_ARGUMENT,
    NOTE_STORY,
    NOTES_ARGUMENT,
    START_STORY,
    STORIES_ARGUMENT,
    STORY_ARGUMENT,
)
from ai_assistant.orchestration.story_links import StoryLinksStage
from ai_assistant.orchestration.task_scheduler import SPAWN, spawning
from ai_assistant.testing import OWNERS_SAY, FakePlanStore, FakeStoryStore

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

_DOUBTS: Final = list(RequesterDoubt)
_IDS: Final = [one.value for one in RequesterDoubt]


def _work(doubt: RequesterDoubt) -> ActivationState:
    """The owner's work shown a stored record, its understanding marking ``doubt``."""
    state = _shown_a_stored_record()
    state.understood(_version(1, doubt), limit=4)
    return state


# --- each site §9 gives to §3 -----------------------------------------------------------------


async def _a_calls_effect(state: ActivationState) -> Score:
    """``_running_scores``: the score acting claims a call's effect record by."""
    with _running(state):
        scores = _running_scores()
        assert scores is not None
        call = _story_call(NOTE_STORY, {STORY_ARGUMENT: "story:1", NOTE_ARGUMENT: "Pack."})
        return scores(call, OWNERS_HOME, AT)


async def _the_works_message(state: ActivationState) -> Score:
    """``_ConversationWriter.deliver``: the work's own message in its place."""
    return await _delivered(state, Fitted(text="", audience=ANYONE))


async def _couldnt_finish(state: ActivationState) -> Score:
    return await _delivered(state, Fitted(text="", shipped=True, audience=ANYONE))


async def _an_approval_request(state: ActivationState) -> Score:
    plans = FakePlanStore()
    runner = ApprovalCalls(stores=holder(plans=plans), expiry=_DAY, now=lambda: AT)
    with _running(state), asking(_asker()):
        answer = await runner.run_claiming(
            _approval_call(), _approval_effect(), match=None, deliberate_repeat=False
        )
    assert isinstance(answer, ToolResult), answer
    (request,) = (await plans.export()).approval_requests
    return request.score


async def _a_spawned_task(state: ActivationState) -> Score:
    world = _World()
    spawner = _spawner(activation())
    call = _story_call(SPAWN, {"instruction": "check back", "delay_minutes": 30})
    with _running(state), spawning(spawner):
        spawned = await world.calls.run_claiming(
            call, spawn_effect(spawner.activation_id), match=None, deliberate_repeat=False
        )
    return (await _spawned_task(world, spawned)).score


async def _a_story_note(state: ActivationState) -> Score:
    stories, memory = await _stores()
    trip = await _story(stories)
    with _running(state):
        await _story_calls(stories=stories, memory=memory).run(
            _story_call(NOTE_STORY, {STORY_ARGUMENT: trip, NOTE_ARGUMENT: "Pack."})
        )
    (note,) = await _notes(stories, trip)
    assert isinstance(note.score, Score)
    return note.score


async def _a_started_storys_first_note(state: ActivationState) -> Score:
    stories, memory = await _stores()
    with _running(state):
        started = await _story_calls(stories=stories, memory=memory).run(
            _story_call(START_STORY, {NOTES_ARGUMENT: ["A trip."]})
        )
    assert started.outcome is ToolOutcome.SUCCEEDED, started
    (one,) = (await stories.export()).stories
    (note,) = one.notes
    return note.score


async def _a_grouping_storys_note(state: ActivationState) -> Score:
    stories, memory = await _stores()
    trip = await _story(stories)
    with _running(state):
        grouped = await _story_calls(stories=stories, memory=memory).run(
            _story_call(GROUP_STORY, {STORIES_ARGUMENT: [trip], NOTES_ARGUMENT: ["Both."]})
        )
    assert grouped.outcome is ToolOutcome.SUCCEEDED, grouped
    (one,) = [s for s in (await stories.export()).stories if s.story.story_id != trip]
    (note,) = one.notes
    return note.score


async def _a_profile_field_a_ticket_sets(state: ActivationState) -> Score:
    """``PersonModelCalls._ticketed``: the work's voices beside its tapper's (§4:1)."""
    world = _PersonWorld()
    request = _person_request(SET_PROFILE, field="address", value="Robin")
    state.hold_taps(((str(request.id), _tap(Sureness.NORMAL)),))
    with _running(state):
        answer = await PersonModelCalls(blocks=world.blocks, requests=_Requests(request)).run(
            _person_ticketed(request)
        )
    assert isinstance(answer, ToolResult), answer
    model = await world.people.read(OWNER_PERSON_ID)
    assert model is not None
    (change,) = model.changes
    return change.score


async def _a_tidy_ups_summary(state: ActivationState) -> Score:
    """§6:1: the asking work's carried score taken in."""
    return await _tidied(state.carried_score)


#: Each record §9 gives to §3 whose score is the activation's score with the build's, and
#: no other stamp: the lowering's stamps exactly are added.
_REACHED: Final[dict[str, Callable[[ActivationState], Awaitable[Score]]]] = {
    "a-calls-effect": _a_calls_effect,
    "the-works-message": _the_works_message,
    "couldnt-finish": _couldnt_finish,
    "an-approval-request": _an_approval_request,
    "a-spawned-task": _a_spawned_task,
    "a-story-note": _a_story_note,
    "a-started-storys-first-note": _a_started_storys_first_note,
    "a-grouping-storys-note": _a_grouping_storys_note,
    "a-profile-field-a-ticket-sets": _a_profile_field_a_ticket_sets,
}


@pytest.mark.parametrize("site", list(_REACHED), ids=list(_REACHED))
@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
async def test_a_write_takes_exactly_the_lowerings_stamps(site: str, doubt: RequesterDoubt) -> None:
    """§7:3, §3:1: the stored score gains the lowering's stamps, and no other; its derived
    say and level change as the module says, its home and placement not at all."""
    plain = await _REACHED[site](_work(RequesterDoubt.NONE))
    lowered = await _REACHED[site](_work(doubt))
    assert set(lowered.stamps) == set(plain.stamps) | _added(_shown_a_stored_record, doubt)
    _expected(doubt, plain, lowered)


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
async def test_a_tidy_ups_summary_takes_the_lowering_in(doubt: RequesterDoubt) -> None:
    """§6:1: the summary takes the asking work's carried score in, the lowering's stamps
    with it; its say and level are what its run read's taken with them."""
    plain = await _a_tidy_ups_summary(_work(RequesterDoubt.NONE))
    lowered = await _a_tidy_ups_summary(_work(doubt))
    assert _added(_shown_a_stored_record, doubt) <= set(lowered.stamps)
    assert set(plain.stamps) <= set(lowered.stamps)
    _expected(doubt, plain, lowered)


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
async def test_a_story_the_links_stage_starts_takes_the_lowering_in(doubt: RequesterDoubt) -> None:
    """§9's ``StoryLinksStage.record`` row: the carried score beside the work's say; the
    header takes its members' scores in too, as built (ADR-0433)."""
    scores: list[Score] = []
    for one in (RequesterDoubt.NONE, doubt):
        state = _work(one)
        stories = FakeStoryStore(now=lambda: AT)
        memory = await story_memory_of(story_episode("a-1"))
        decision = await StoryLinksStage(stores=bound_stores(memory, stories)).record(
            [story_activation("a-1")],
            sight=OWNERS_SIGHT,
            home=OWNERS_HOME,
            activation_id="now",
            placement=state.score_for(OWNERS_HOME),
            said=state.said_now(),
            carried=state.carried_score(),
            senders=(),
            requesters=(),
            facts_recorded=True,
        )
        assert decision.started is not None
        header = await stories.header(decision.started)
        assert header is not None
        scores.append(header.score)
    plain, lowered = scores
    assert set(lowered.stamps) == set(plain.stamps) | _added(_shown_a_stored_record, doubt)
    _expected(doubt, plain, lowered)


# --- what the lowering does not reach -----------------------------------------------------


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
async def test_a_tickets_text_keeps_its_score_as_built(doubt: RequesterDoubt) -> None:
    """ADR-0438 §4:2: its tapper's voice alone at the place's audience, until PO."""
    tapper = (OWNERS_SAY, Sureness.WEAK)
    fitted = Fitted(text="", said=tapper, on_a_yes=True, audience=ANYONE)
    plain = await _delivered(_work(RequesterDoubt.NONE), fitted)
    assert await _delivered(_work(doubt), fitted) == plain


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
def test_a_runs_score_an_understanding_versions_included_stays_as_built(
    doubt: RequesterDoubt,
) -> None:
    """ADR-0438 §5:1: a run keeps its work's say and level at its shown, which the lowering
    does not move; the version that records the doubt is scored so too."""
    plain, lowered = _work(RequesterDoubt.NONE), _work(doubt)
    (was,), (now,) = plain.understanding, lowered.understanding
    assert now.score == was.score
    assert now.unsure_of_requester is doubt
    _handed(plain, "planning", "round:2", Recorded(people=ANYONE, said=UNRULED))
    _handed(lowered, "planning", "round:2", Recorded(people=ANYONE, said=UNRULED))
    shown = plain.run_blocks[-1].shown
    assert lowered.run_score(shown) == plain.run_score(shown)


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
async def test_a_later_write_to_a_stored_story_stays_as_built(doubt: RequesterDoubt) -> None:
    """ADR-0438 §7:1, ADR-0433 §2: a link to a stored story takes the rule's score."""
    headers: list[Score] = []
    for one in (RequesterDoubt.NONE, doubt):
        stories, memory = await _stores()
        trip = await _story(stories)
        with _running(_work(one)):
            await _story_calls(stories=stories, memory=memory).run(
                _story_call(LINK_STORY, {STORY_ARGUMENT: trip})
            )
        header = await stories.header(trip)
        assert header is not None
        headers.append(header.score)
    assert headers[1] == headers[0]
