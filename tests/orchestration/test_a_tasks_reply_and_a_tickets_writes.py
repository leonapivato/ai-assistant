"""A task's message into its places is a reply; a ticket's call writes under its tapper's voice.

ADR-0407 §8:5: in a task's work, a message into a place on its place list (ADR-0350 §6:7) is
a reply under the reply line of that place's kind, the mark still checking it; every other
call of the work keeps its bar (§8:3), a place off the list is still not written into
(ADR-0350 §6:8), and a ticket's text gains nothing from it (ADR-0408 §5:5). Over the
authorizer with the check deciding, and end to end over the engine and the Task Scheduler.

ADR-0407 §10:2: what a call run under a ticket contributes, a task it sets, a note, a profile
field, a narrowed memory's say, carries its tapper's voice alone, at the strength the tap
came by, never the work's with anyone's voice in it; where it folds a stored record, taken
with what the record carries. Over each runner inside a work holding the owner and anyone's
voice, and end to end from a tap on a request a work holding anyone's voice wrote.
"""

from __future__ import annotations

import contextlib
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import open_conversation, phases_harness, until, written
from sight_support import holder, in_a_work
from task_support import AT, activation, seams, spawn_effect
from test_authorizer_say_check import (
    _CHAT,
    _OWNER_AT_NORMAL,
    _SCHEDULE,
    _TASK_WITH_A_STRANGER,
    _calls,
    _messages,
)
from test_authorizer_say_check_decides import _Hub, _runs, _said
from test_authorizer_ticket_text import _Hub as _TicketHub
from test_authorizer_ticket_text import _round as _ticket_round
from test_authorizer_ticket_text import _tap as _ticket_tap
from test_authorizer_ticket_text import _text as _ticket_text
from test_authorizer_ticket_text import _ticket as _text_ticket
from test_findings_voices_cases import PAGE, _shown_findings
from test_phases_approvals import (
    _LATER,
    _asking,
    _frozen,
    _harness,
    _held,
    _Planner,
    _run_each_ticket,
    _start,
    _until_requests,
    _until_used,
)
from test_phases_approvals import _People as _ApprovalsPeople
from test_phases_task_scheduler import (
    _request,
    _silent,
    _started_by_a_task,
    _texting,
    _until_scheduled,
)
from test_story_calls import _call as _story_call
from test_story_calls import _calls as _story_calls
from test_story_calls import _notes, _stores, _story
from test_task_manager import _call as _task_call
from test_task_manager import _spawned_task, _spawner, _ticket, _under, _World

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ApprovalGiver,
    ApprovalRequestState,
    ApprovalTap,
    ChannelIdentity,
    ChannelInput,
    CheckedFor,
    CheckOutcomeKind,
    DueNow,
    Memory,
    MessageAuthor,
    PeopleSet,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    ProfileField,
    RoundResponse,
    Say,
    ScheduledTaskAuthor,
    Sureness,
    TaskSpawn,
    TextChannelPayload,
    TicketState,
    ToolCall,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.authorizer import RoundMessage, Verdict
from ai_assistant.orchestration.narrowing import KEEP_PRIVATE, MEMORY_ARGUMENT, KeepPrivateCalls
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.orchestration.story_calls import NOTE_ARGUMENT, NOTE_STORY, STORY_ARGUMENT
from ai_assistant.orchestration.task_scheduler import SCHEDULE, SPAWN, spawning
from ai_assistant.testing import (
    OWNERS_MARK,
    OWNERS_SCORE,
    FakePermissionLineStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.memories import memory

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from datetime import datetime

    from test_engine import Harness

    from ai_assistant.core.types import (
        ApprovalRequest,
        FrozenJson,
        OfferedTool,
        PlanningExchange,
    )
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

#: The line's chat, as a place names it.
_LINE: Final = "telegram:line"

OWNER: Final = Say.owner()
BOTH: Final = Say.owner_with_a_stranger()
#: Another person's chat a task suggests: a conversation of the hub's whose audience is
#: someone the work's mark does not hold.
_THEIRS: Final = "conversation:c-theirs"
_SOMEONE_ELSE: Final = PeopleSet.named(people=("person:someone-else",))
#: Each mode a build runs the check in: counting, as built, and deciding, as the switch's
#: (§16:1 switches §10:2 with the check).
_MODES: Final = pytest.mark.parametrize("decides", [False, True], ids=["counting", "deciding"])
#: Each strength a tap may come by, and what the record then carries.
_TAPS: Final = pytest.mark.parametrize(
    "level", [Sureness.NORMAL, Sureness.WEAK], ids=["tapped-at-normal", "tapped-at-weak"]
)


def _a_tasks(given: Any, *places: str, **facts: Any) -> Any:
    """``given`` as a task's work's round: its input on the schedule, its place list
    ``places`` (its line's chat by default), each a reply's (§8:5)."""
    listed = places or (_LINE,)
    return replace(
        given,
        input_place=_SCHEDULE,
        input_places=(_SCHEDULE,),
        places=listed,
        task_places=listed,
        **facts,
    )


# --- §8:5: a task's report into a place on its list is a reply ----------------------------


async def test_a_tasks_report_after_a_search_into_its_lines_chat_is_sent_with_no_card() -> None:
    """§15's row: the task's work holds the owner and anyone's voice after its search; its
    report into the line's chat, on its list, is a reply under the line's reply line at
    none, sent with no card and no request, the round's own message and a ``send_text``
    alike."""
    given = _messages(place=_LINE, check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)

    decided = await _Hub().authorize(_a_tasks(given))

    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (True, None)
    (text,) = decided.call_messages
    assert (text.allowed, text.reason, text.needs_you) == (True, None, False)
    assert dict(_runs(text.check))[CheckedFor.anyone()] is CheckOutcomeKind.ALLOWED_ON_NO_LINE


async def test_the_same_list_in_an_approvals_work_makes_no_reply() -> None:
    """§8:5 is a task's work's alone: the same place on an approval's work's list, which is
    no place its inputs came from, is no reply, so the text needs the person and the
    round's own message, never asked about, is not sent (ADR-0408 §2:1, ADR-0397 §3:6)."""
    given = _messages(place=_LINE, check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)

    decided = await _Hub().authorize(
        replace(_a_tasks(given), task_places=(), card_places=frozenset({_LINE}))
    )

    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (
        False,
        authorizer._MESSAGE_NOT_ASKED,
    )
    (text,) = decided.call_messages
    assert (text.allowed, text.needs_you) == (False, True)


async def test_the_mark_still_checks_a_tasks_reply() -> None:
    """§8:5, ADR-0370 §5:1: the reply line covers the check alone; with the check of a send
    deciding, a report into a place whose audience is beyond the work's mark is not sent."""
    given = _messages(place=_LINE, check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)
    wide = replace(
        given,
        message=RoundMessage("On my way.", _LINE, audience=PeopleSet.anyone()),
        call_messages=(RoundMessage("On my way.", _LINE, "t1", audience=PeopleSet.anyone()),),
    )

    decided = await _Hub(send_check=SendCheckMode.DECIDE).authorize(_a_tasks(wide))

    assert decided.message is not None
    assert not decided.message.allowed
    (text,) = decided.call_messages
    assert not text.allowed
    assert dict(_runs(text.check))[CheckedFor.anyone()] is CheckOutcomeKind.ALLOWED_ON_NO_LINE


async def test_a_tasks_text_into_another_persons_chat_it_suggests_is_a_reply_the_mark_holds() -> (
    None
):
    """§15's row for a suggested place that is another person's chat: a reply at the hub
    chat's reply bar, none, so the check allows it for anyone's voice; the mark then meets
    the place's audience, someone the work's mark does not hold, and it is not sent."""
    given = _messages(place=_THEIRS, check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)
    theirs = replace(
        given,
        message=RoundMessage("On my way.", _THEIRS, audience=_SOMEONE_ELSE),
        call_messages=(RoundMessage("On my way.", _THEIRS, "t1", audience=_SOMEONE_ELSE),),
    )

    counted = await _Hub().authorize(_a_tasks(theirs, _LINE, _THEIRS))
    decided = await _Hub(send_check=SendCheckMode.DECIDE).authorize(
        _a_tasks(theirs, _LINE, _THEIRS)
    )

    (allowed,) = counted.call_messages
    assert (allowed.allowed, allowed.reason) == (True, None), "a reply, the mark only counting"
    assert dict(_runs(allowed.check))[CheckedFor.anyone()] is (CheckOutcomeKind.ALLOWED_ON_NO_LINE)
    (held,) = decided.call_messages
    # Beyond the mark, it needs the person's yes (ADR-0396 §4:4), and a card cannot name
    # another of the hub chat's conversations (ADR-0408 §3:7): not sent, saying why.
    assert (held.allowed, held.reason) == (False, authorizer._TEXT_NOT_ASKED_THERE)
    assert decided.message is not None
    assert not decided.message.allowed


async def test_every_other_call_of_a_tasks_work_keeps_its_bar() -> None:
    """§8:3, §8:5: a look-up runs; a booking and an email take the first card."""
    hub = _Hub()
    await hub.grant("book", Sureness.NORMAL)
    given = _calls(
        "lookup",
        "book",
        "send_email",
        check_for=_OWNER_AT_NORMAL,
        say_check=_TASK_WITH_A_STRANGER,
    )

    decided = await hub.authorize(_a_tasks(given))

    assert _said(decided) == [
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH),
        ("c3", Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH),
    ]


async def test_a_place_off_a_tasks_list_is_still_not_written_into() -> None:
    """ADR-0350 §6:8: the reply admits no place; a message off the list is refused."""
    given = _messages(place=_CHAT, check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)

    decided = await _Hub().authorize(_a_tasks(given, _LINE))

    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (False, authorizer._OFF_THE_LIST)


async def test_a_tickets_text_into_a_place_on_a_tasks_list_gains_nothing_from_the_reply() -> None:
    """ADR-0408 §5:5: in a task's work holding a ticket whose text goes into the line's chat,
    on its list, the ticket's text is checked for its tapper alone with no reply line, so a
    tap whose level was not recorded falls short and it is not sent; a direct text of the
    same round into the same place is a reply and is sent."""
    hub = _TicketHub(lines=FakePermissionLineStore(now=lambda: AT))
    hub.stage._say_check = SayCheckMode.DECIDE
    await _text_ticket(hub.plans, tap=_ticket_tap(None))
    direct = RoundMessage("On my way.", _LINE, "t-2")

    decided = await hub.run(
        _ticket_round(
            _ticket_text(),
            direct,
            input_place=_SCHEDULE,
            input_places=(_SCHEDULE,),
            places=(_LINE,),
            task_places=(_LINE,),
            check_for=_OWNER_AT_NORMAL,
            say_check=_TASK_WITH_A_STRANGER,
        )
    )

    ticketed, plain = decided.call_messages
    assert (ticketed.allowed, ticketed.reason) == (False, authorizer._TAPPED_SHORT)
    assert ticketed.check is not None
    (run,) = ticketed.check.runs
    assert run.checked_for == CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NONE)
    assert run.outcome.kind is CheckOutcomeKind.NEEDS_YES_SHORTFALL
    assert (plain.allowed, plain.reason) == (True, None)
    (held,) = await hub.plans.approval_requests(["approval:1"])
    assert held.ticket is TicketState.HELD, "nothing spent"


async def test_a_task_that_searched_reports_into_its_conversation_end_to_end() -> None:
    """§15's row, over the engine with the check deciding: a task whose instruction carries
    the owner and anyone's voice fires, and its report into the conversation its task
    suggests is written, with no card and no request."""
    offered: list[set[str]] = []
    report = _texting("three new listings")

    def task(request: Any) -> RoundResponse:
        return report(request)

    def respond(exchange: PlanningExchange, tools: Sequence[OfferedTool]) -> RoundResponse:
        request = _request(exchange)
        if not _started_by_a_task(request):
            return _silent(request)
        offered.append({str(one.name) for one in tools})
        return task(request)

    harness = phases_harness(
        FakeToolCallingCompleter(response=respond),
        task_scheduler=seams(),
        phases={"lines": FakePermissionLineStore()},
    )
    # The switch's build: the engine's mode, and its authorizer's, which no build constructs
    # deciding before the switch.
    harness.engine._say_check = SayCheckMode.DECIDE
    harness.engine._phases._authorizing._say_check = SayCheckMode.DECIDE  # type: ignore[union-attr]
    conversation = await open_conversation(harness)
    place = ChannelIdentity(channel_type="conversation", instance_id=conversation)
    written_task = await harness.plans.write_scheduled_task(
        TaskSpawn(
            placement=OWNERS_SCORE,
            mark=OWNERS_MARK,
            say=BOTH,
            level=Sureness.NORMAL,
            id="task:report",
            person=OWNER_PERSON_ID,
            author=ScheduledTaskAuthor.PERSON,
            author_person=OWNER_PERSON_ID,
            setting_level=Sureness.NORMAL,
            setting_connection=None,
            when=DueNow(),
            instruction="look up the listings and tell me",
            set_in=place,
            set_at=AT,
            places=(place,),
        ),
        spawn_effect(activation()),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert written_task.task is not None
    await harness.engine.start()
    try:
        (episode,) = await _until_scheduled(harness, 1)

        async def spoken() -> bool:
            return any(
                one.author is MessageAuthor.ASSISTANT and one.text == "three new listings"
                for one in await written(harness, conversation)
            )

        await until(spoken, what="the task's report")
        exported = await harness.plans.export()
    finally:
        await harness.engine.aclose()

    assert episode.processing_record is not None
    trigger = episode.processing_record.trigger
    assert (trigger.say, trigger.level) == (BOTH, Sureness.NORMAL)
    assert exported.approval_requests == (), "no card was asked"
    # It is offered ``send_text``: its offer is weighed for its ceiling, its author at the
    # task's setting level (ADR-0397 §5:1), and its places on the list under their reply
    # lines (§8:5).
    assert offered
    assert "send_text" in offered[0]


# --- §10:2: what a ticket's call contributes carries its tapper's voice alone ---------------


def _tap(level: Sureness, *, at: datetime = AT) -> ApprovalTap:
    return ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=at, person=OWNER_PERSON_ID, level=level
    )


@contextlib.contextmanager
def _after_a_search(
    *taps: tuple[str, ApprovalTap], decides: bool = True
) -> Iterator[ActivationState]:
    """Inside the owner's work holding anyone's voice after a search (§4:4), the taps of the
    tickets it holds kept as the round's tickets were read, the check's mode deciding where
    ``decides``, as the switch's build reads it (§16:1)."""
    with in_a_work(at=AT) as state:
        state.check_decides = decides
        _shown_findings(state, PAGE)
        assert state.said_now() == (BOTH, Sureness.NORMAL)
        state.hold_taps(taps)
        yield state


def _written(level: Sureness, *, decides: bool) -> tuple[Say, Sureness]:
    """What a ticket's call tapped at ``level`` writes: its tapper's voice alone once the
    check decides (§10:2, switched with it by §16:1); the work's own while it counts."""
    return (OWNER, level) if decides else (BOTH, Sureness.NORMAL)


@_MODES
@_TAPS
async def test_a_reminder_set_on_a_card_after_a_search_carries_the_owner_alone(
    level: Sureness, *, decides: bool
) -> None:
    """§15's row: the work that runs it holds anyone's voice; the task its ticket's spawn
    sets carries the owner alone at the tap's strength, no stranger, so when it fires its
    work holds the owner alone and sheds nothing. While the check counts, as built."""
    world = _World()
    request = await _ticket(world, SPAWN, level=level)
    spawner = _spawner(activation(), authority=None, level=Sureness.NORMAL)
    call = _under(request, SPAWN, {"instruction": "check back", "delay_minutes": 30})
    effect = spawn_effect(spawner.activation_id).model_copy(update={"ticket": request.id})
    with _after_a_search((str(request.id), _tap(level)), decides=decides), spawning(spawner):
        spawned = await world.calls.run_claiming(call, effect, match=None, deliberate_repeat=False)

    task = await _spawned_task(world, spawned)
    assert (task.say, task.level) == _written(level, decides=decides)
    (held,) = await world.plans.approval_requests([request.id])
    assert held.ticket is TicketState.USED, "set once"
    if not decides:
        return
    fires = admit_channel(
        ChannelInput(target=SCHEDULE, payload=TextChannelPayload(text=task.instruction)),
        None,
        clock=lambda: AT,
        id_factory=activation,
        task=task,
        said=(task.say, task.level),
        check_decides=True,
    )
    assert fires.said_now() == (OWNER, level)
    assert not fires.rerun_owed


async def test_a_spawn_of_the_works_own_after_a_search_carries_the_works_voices() -> None:
    """§4:5: a call under no ticket writes the work's voices, anyone's among them."""
    world = _World()
    spawner = _spawner(activation())
    with _after_a_search(), spawning(spawner):
        spawned = await world.calls.run_claiming(
            _task_call(SPAWN, {"instruction": "check back", "delay_minutes": 30}),
            spawn_effect(spawner.activation_id),
            match=None,
            deliberate_repeat=False,
        )

    task = await _spawned_task(world, spawned)
    assert (task.say, task.level) == (BOTH, Sureness.NORMAL)


def _ticketed(call: ToolCall, request: ApprovalRequest) -> ToolCall:
    """``call`` as authorizing allows it under ``request``'s ticket (ADR-0361 §5:4)."""
    approval = _under(request, SPAWN, {"instruction": "check back"}).decision.approval
    decision = PermissionDecision.from_request(
        call.request,
        PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed"),
        id=call.decision.id,
        decided_at=AT,
        effect=call.decision.effect or f"effect:{call.decision.id}",
        approval=approval,
    )
    return ToolCall(request=call.request, decision=decision)


@_MODES
@_TAPS
async def test_a_note_written_under_a_ticket_carries_its_tapper_alone(
    level: Sureness, *, decides: bool
) -> None:
    """§10:2: a story note a ticket's call writes carries the owner at the tap's strength."""
    world = _World()
    request = await _ticket(world, SPAWN)
    stories, memory_store = await _stores()
    trip = await _story(stories)
    plain = _story_call(NOTE_STORY, {STORY_ARGUMENT: trip, NOTE_ARGUMENT: "Next: the dog."})
    with _after_a_search((str(request.id), _tap(level)), decides=decides):
        await _story_calls(stories=stories, memory=memory_store).run(_ticketed(plain, request))

    (note,) = await _notes(stories, trip)
    assert (note.say, note.level) == _written(level, decides=decides)


async def test_a_ticket_whose_tap_is_not_held_falls_back_to_the_works_voices() -> None:
    """Never fewer voices than the work holds: a ticket's call whose tap the round did not
    read, which authorizing never lets reach acting, writes the work's own."""
    world = _World()
    request = await _ticket(world, SPAWN)
    stories, memory_store = await _stores()
    trip = await _story(stories)
    plain = _story_call(NOTE_STORY, {STORY_ARGUMENT: trip, NOTE_ARGUMENT: "Next: the dog."})
    with _after_a_search():
        await _story_calls(stories=stories, memory=memory_store).run(_ticketed(plain, request))

    (note,) = await _notes(stories, trip)
    assert (note.say, note.level) == (BOTH, Sureness.NORMAL)


@_MODES
async def test_a_memory_narrowed_under_a_ticket_folds_its_tapper_with_what_it_carries(
    *, decides: bool
) -> None:
    """§10:2's second sentence: a write that folds a stored record takes the tapper's voice
    with what the record carries (ADR-0395 §3:5), never the work's anyone's."""
    world = _World()
    request = await _ticket(world, SPAWN)
    store = (await _stores())[1]
    await store.add(memory("m:diet", "Eats no meat."))
    calls = KeepPrivateCalls(stores=holder(memory=store), now=lambda: AT)
    plain = _story_call(KEEP_PRIVATE, {MEMORY_ARGUMENT: "m:diet"})
    with _after_a_search((str(request.id), _tap(Sureness.WEAK)), decides=decides):
        await calls.run(_ticketed(plain, request))

    held = await store.get("m:diet")
    assert isinstance(held, Memory)
    assert (held.say, held.level) == _written(Sureness.WEAK, decides=decides)


# --- §10:2 end to end: a request a work holding anyone's voice wrote, then a tap --------------


def _deciding(harness: Harness, *, decides: bool) -> None:
    """The engine's check mode, as the switch's build reads it: its works' one reading."""
    if decides:
        harness.engine._say_check = SayCheckMode.DECIDE


async def _tapped_after_a_search(harness: Harness, level: Sureness) -> ApprovalRequest:
    """The owner's work asks; its request is as one written after a search, holding the
    owner and anyone's voice; once the work has ended, the owner taps it at ``level``."""
    (request,) = await _until_requests(harness, 1)
    await _frozen(harness, str(request.activation_id))
    harness.plans._requests[str(request.id)] = request.model_copy(
        update={"say": BOTH, "level": Sureness.NORMAL}
    )
    await harness.plans.answer_approval_request(
        str(request.id), ApprovalRequestState.APPROVED, _tap(level, at=request.written_at)
    )
    harness.engine.approvals_changed()
    return request


@_MODES
@_TAPS
async def test_a_reminder_tapped_after_a_search_is_set_once_under_the_owner_alone(
    level: Sureness, *, decides: bool
) -> None:
    """§15's rows for a reminder set after a search and a card tapped: the approval's work
    holds anyone's voice, from its request; the task its ticket sets carries the owner
    alone at the tap's strength, once."""

    async def person(exchange: Any) -> RoundResponse:
        if exchange.steps:
            return RoundResponse()
        ask = _asking("spawn_task", "ask-1", instruction="check the trains", delay_minutes=_LATER)
        return RoundResponse(calls=(ask,))

    harness = _harness(_Planner(person, _run_each_ticket), task_scheduler=seams())
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        await _start(harness, "find the trains, then remind me to check them")
        request = await _tapped_after_a_search(harness, level)
        (used,) = await _until_used(harness, [request])
        tasks = (await harness.plans.export()).scheduled_tasks
        approvals = await _frozen(harness, str(used.pushed_to))
    finally:
        await harness.engine.aclose()

    (task,) = tasks
    assert task.say == (OWNER if decides else BOTH)
    if decides:
        assert task.level is level
    assert approvals.say == BOTH, "the work's own voices hold anyone's, from its request"


@_MODES
@_TAPS
async def test_a_profile_field_set_on_a_card_after_a_search_carries_the_owner_alone(
    level: Sureness, *, decides: bool
) -> None:
    """§10:2, ADR-0400 §2: the field's change carries its tapper's voice alone, at the tap's
    strength, which the field then counts at."""
    people = _ApprovalsPeople()

    async def person(exchange: Any) -> RoundResponse:
        if exchange.steps:
            return RoundResponse()
        arguments: dict[str, FrozenJson] = {"field": "address", "value": "Leo"}
        return RoundResponse(calls=(_asking("set_profile_field", "ask-1", **arguments),))

    harness = _harness(_Planner(person, _run_each_ticket), **people.stores)
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        await _start(harness, "call me Leo")
        request = await _tapped_after_a_search(harness, level)
        await _until_used(harness, [request])
        model = await people.model()
    finally:
        await harness.engine.aclose()

    (change,) = [one for one in model.changes if one.field is ProfileField.ADDRESS]
    assert change.say == (OWNER if decides else BOTH)
    if decides:
        assert change.level is level
    assert (await _held(harness, str(request.id))).ticket is TicketState.USED
