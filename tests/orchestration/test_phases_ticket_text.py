"""A ticket's text runs, end to end on the engine (ADR-0408 §5, lane B of §9:1).

No model can ask for a text on a card until lane C (§9:2), so each case asks for a
booking, as a model can, and rewrites the request in the store as a ``send_text`` into the
line's chat before the owner taps it: a ticket for a text, built directly in the store.
The approval's own activation then runs it by ``run_approved``, and the phases take it out
of the round's calls as a ``send_text`` (§5:1), its words and place the request's.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

from exchange_support import section, tags, text_call
from phases_support import owners_things, until
from story_support import owners_work
from telegram_support import CASE_START_WAIT, CHAT, REFERENCE, YieldingTelegram
from test_engine import AT
from test_phases_approvals import (
    _ask,
    _frozen,
    _harness,
    _held,
    _Planner,
    _results,
    _run,
    _start,
    _tap,
    _ticket,
    _until_requests,
)

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ApprovalRequest,
    MessageReceipt,
    NewMessage,
    RequestedCall,
    RoundResponse,
    SendOutcome,
    Sureness,
    TicketClaim,
    TicketState,
    ToolOutcome,
    sender_said,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.phase_path import _ConversationWriter
from ai_assistant.orchestration.task_manager import PlaceLists
from ai_assistant.orchestration.telegram import TelegramLineSeams, line_channel
from ai_assistant.testing import (
    FakePlanStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
)

if TYPE_CHECKING:
    from test_engine import Harness

    from ai_assistant.core.types import ActivationEffect, PlanningExchange

#: The line's chat, as a place a request records (ADR-0408 §3:1).
_LINE: Final = f"telegram:{line_channel(REFERENCE, CHAT).instance_id}"
_WORDS: Final = "Running late, <exact>back by six</exact>."
_SENT: Final = "Running late, back by six."


class _Line:
    """The line's fakes, and whether its connection reads as connected now."""

    def __init__(self) -> None:
        self.fake = FakeTelegramBotClient(chat_id=CHAT, first_message_id=700)
        self.seams = TelegramLineSeams(
            client=YieldingTelegram(self.fake),
            intake=FakeTelegramIntakeRecord(),
            reference=REFERENCE,
            poll_wait=timedelta(seconds=1),
            poll_bound=timedelta(seconds=2),
            send_bound=timedelta(seconds=1),
            start_wait=CASE_START_WAIT,
        )
        self.connected = True

    async def is_connected(self) -> bool:
        return self.connected

    def sent(self) -> list[str]:
        return [body for _, body in self.fake.messages]


class _Approval:
    """The approval's work: it runs the ticket it holds ``runs`` times, then stops."""

    def __init__(self, runs: int = 1) -> None:
        self.runs = runs
        self.results: list[list[dict[str, Any]]] = []

    async def __call__(self, exchange: PlanningExchange) -> RoundResponse:
        self.results.append(_results(exchange))
        ticket = _ticket(exchange)
        if exchange.steps or ticket is None:
            return RoundResponse()
        return RoundResponse(
            calls=tuple(_run(ticket, call_id=f"run-{one}") for one in range(1, self.runs + 1))
        )


async def _asking(exchange: PlanningExchange) -> RoundResponse:
    return RoundResponse(calls=(_ask(),)) if not exchange.steps else RoundResponse()


def _hub(line: _Line, approval: _Approval, **stores: Any) -> Harness:
    # The line's connection recorded the owner's, as a hub's start records it, so whose own
    # its chat is reads from its record (ADR-0427 §3:2): from lane Q2c a text is sorted
    # before it is checked, and one into a place whose holder cannot be read is broken.
    stores.setdefault("things", owners_things(_LINE))
    harness = _harness(_Planner(_asking, approval), telegram=line.seams, **stores)
    # The harness provisions no account for the line, so whether it is connected is the
    # case's to say, as the hub reads it for a work's connections (ADR-0364 §3:2).
    harness.engine._line_connected = line.is_connected  # type: ignore[method-assign]  # the case's switch
    return harness


async def _a_ticket_for_a_text(harness: Harness) -> ApprovalRequest:
    """The request asked, rewritten as a text into the line, and tapped (§3:1, §6:7)."""
    (request,) = await _until_requests(harness, 1)
    text = RequestedCall(tool=TEXT_CALL, values={"connection": "L1", "words": _WORDS}, place=_LINE)
    harness.plans._requests[str(request.id)] = request.model_copy(update={"call": text})
    await _frozen(harness, str(request.activation_id))
    await _tap(harness, request)
    return request


async def _approvals_end(harness: Harness, request: ApprovalRequest) -> str:
    async def pushed() -> bool:
        return (await _held(harness, str(request.id))).pushed_to is not None

    await until(pushed, what="the outcome to be pushed")
    approval = (await _held(harness, str(request.id))).pushed_to
    assert approval is not None
    await _frozen(harness, approval)
    return approval


async def _messages(harness: Harness, activation_id: str) -> list[ActivationEffect]:
    return [
        one
        for one in await harness.plans.activation_effects([activation_id])
        if not one.is_call and one.round is not None
    ]


async def test_a_tickets_text_is_sent_once_into_its_requests_place_spending_the_ticket() -> None:
    """§5:1, §5:8: its words as the request records them, into the line's chat, claimed by
    ``claim_ticket_message`` with the ticket's key and finished as a message is; a second
    run of the same ticket in the round answers that it is used."""
    line = _Line()
    approval = _Approval(runs=2)
    harness = _hub(line, approval)
    await harness.engine.start()
    try:
        await _start(harness, "text me when you're done")
        request = await _a_ticket_for_a_text(harness)
        activation = await _approvals_end(harness, request)
        held = await _held(harness, str(request.id))
        effects = await _messages(harness, activation)
    finally:
        await harness.engine.aclose()

    assert line.sent() == [_SENT], "sent once, its words as the request records them"
    assert held.ticket is TicketState.USED
    (effect,) = effects
    assert (effect.place, effect.ticket, effect.outcome) == (
        _LINE,
        request.id,
        ToolOutcome.SUCCEEDED,
    )
    first, second = approval.results[1]
    assert first["outcome"] == "done"
    assert second["outcome"] == "refused"
    assert "the ticket is used" in second["because"]


async def test_a_tickets_text_into_a_disconnected_place_is_not_sent_and_leaves_it_held() -> None:
    """§5:3: the place is read again as it stands when the ticket runs; the line
    disconnected since the yes, nothing is sent, saying why, and the ticket is unused."""
    line = _Line()
    approval = _Approval()
    harness = _hub(line, approval)
    await harness.engine.start()
    try:
        await _start(harness, "text me when you're done")
        line.connected = False
        request = await _a_ticket_for_a_text(harness)
        await _approvals_end(harness, request)
        held = await _held(harness, str(request.id))
    finally:
        await harness.engine.aclose()

    assert line.sent() == []
    (result,) = approval.results[1]
    assert result["outcome"] == "refused"
    assert "disconnected" in result["because"]
    assert held.ticket is not TicketState.USED, "nothing spent; void once its work ended"


class _AlsoTexting(_Approval):
    """The approval's work: it runs the ticket, and texts the line itself beside it."""

    async def __call__(self, exchange: PlanningExchange) -> RoundResponse:
        self.results.append(_results(exchange))
        ticket = _ticket(exchange)
        if exchange.steps or ticket is None:
            return RoundResponse()
        (label,) = [
            str(one.get("label"))
            for one in tags(section(exchange.briefing, "## Connections"), "connection")
            if "Telegram" in (one.text or "")
        ]
        own = text_call("And a word of my own.", call_id="own-1", connection=label)
        return RoundResponse(calls=(_run(ticket), own))


async def test_a_place_off_the_works_list_is_admitted_for_the_tickets_text_alone() -> None:
    """§5:3-§5:5: the approval's work keeps a place list without the line, so its own text
    into the line is refused as off the list, and the ticket's text still goes there."""
    line = _Line()
    approval = _AlsoTexting()
    harness = _hub(line, approval)
    # The approval's place list, as the Task Scheduler's wiring builds it, with no line on
    # it: only the asking work's conversation (ADR-0361 §6:7).
    harness.engine._place_lists = PlaceLists(
        conversations=harness.conversation_store,
        stores=BoundStores(memory=harness.memory, conversations=harness.conversation_store),
    )
    await harness.engine.start()
    try:
        await _start(harness, "text me when you're done")
        request = await _a_ticket_for_a_text(harness)
        await _approvals_end(harness, request)
    finally:
        await harness.engine.aclose()

    assert line.sent() == [_SENT]
    ticketed, own = approval.results[1]
    assert ticketed["outcome"] == "done"
    assert own["outcome"] == "refused"
    assert "goes only into" in own["because"]


class _StoppedOnceClaimed(FakePlanStore):
    """A plan store whose activation is stopped just after its text's claim is written."""

    def __init__(self) -> None:
        super().__init__(now=lambda: AT)
        self.answers: list[TicketClaim] = []

    async def claim_ticket_message(self, effect: ActivationEffect, /) -> TicketClaim:
        answer = await super().claim_ticket_message(effect)
        self.answers.append(answer)
        await self.record_stop(str(effect.activation_id))
        return answer


async def test_a_stop_between_its_claim_and_its_finish_still_finishes_its_record() -> None:
    """§5:8, ADR-0306 §6:4: the claim and the spend are one step; once claimed, the text
    is written and its record finished as every message's is, a stop notwithstanding."""
    line = _Line()
    plans = _StoppedOnceClaimed()
    harness = _hub(line, _Approval(), plans=plans)
    await harness.engine.start()
    try:
        await _start(harness, "text me when you're done")
        request = await _a_ticket_for_a_text(harness)
        activation = await _approvals_end(harness, request)
        held = await _held(harness, str(request.id))
        effects = await _messages(harness, activation)
    finally:
        await harness.engine.aclose()

    assert plans.answers == [TicketClaim.CLAIMED]
    assert line.sent() == [_SENT]
    assert held.ticket is TicketState.USED
    (effect,) = effects
    assert (effect.ticket, effect.outcome) == (request.id, ToolOutcome.SUCCEEDED)


# --- §5:8, ADR-0407 §10:2: what it contributes carries its tapper's voice alone ------------


@dataclass
class _Transcript:
    """The chat writer's fit and send, recording what the transcript holds."""

    held: list[NewMessage] = field(default_factory=list)

    def fitted(self, conversation_id: str, message: NewMessage) -> NewMessage:
        del conversation_id
        return message

    async def send(self, conversation_id: str, message: NewMessage) -> MessageReceipt | None:
        self.held.append(message)
        return MessageReceipt(
            conversation_id=conversation_id, outcome=SendOutcome.RECORDED, position=len(self.held)
        )


async def test_a_message_record_carries_its_tapper_s_voice_in_place_of_the_works() -> None:
    """ADR-0407 §10:2: a place that records a say writes a ticket's text with its tapper's
    voice alone, at the tap's strength; every other text the work's own, as before."""
    transcript = _Transcript()
    place = _ConversationWriter(writer=transcript, conversation_id="conv-1")
    # The owner's tap read at weak: their say at the tap's strength.
    tapper = sender_said(OWNER_PERSON_ID, Sureness.WEAK)
    with owners_work() as state:
        own = state.said_now()
        await place.deliver(place.fitted("the work's"), effect_id="effect-1")
        await place.deliver(
            replace(place.fitted("the ticket's"), said=tapper), effect_id="effect-2"
        )

    works, tickets = transcript.held
    assert (works.say, works.level) == own
    assert (tickets.say, tickets.level) == tapper
    assert tapper != own
