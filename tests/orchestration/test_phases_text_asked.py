"""A text that needs a yes is asked on a card, end to end on the engine (ADR-0408 §2 to §4).

The person's work texts the line's chat; the text needs the owner's yes, so it runs nothing
and comes back needing the person (§2:1); the work asks for it with ``request_approval``
(§2:2), whose request records the place its ``L`` label named (§3:1) and whose card, on the
hub page as on the line, names that place by its kind and shows the text the send will
carry (§4). A yes lets the approval's work send that very text, once, into that place
(lane B, §5); a no sends nothing.

Each case wires the check over the starting rows, ``send_text``'s ``to_self`` and
``to_household`` kinds set at normal as a command would set them, the owner linked at
normal, and hands the asking work's rounds to authorizing read at weak, below them: so the
text needs the owner's yes, while the tap, at normal, is the yes it needs, its ticket's text
checked for its tapper at confirmed (ADR-0418 §10:2).
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from exchange_support import section, tags
from phases_support import owners_things, phases_harness, until
from tables_support import BOOK_STARTS, started_tables
from test_engine import AT
from test_phases_approvals import (
    _ask,
    _authorizing,
    _frozen,
    _harness,
    _held,
    _Planner,
    _Policy,
    _requests,
    _results,
    _seams,
    _start,
    _tap,
    _until_requests,
)
from test_phases_check import _linked
from test_phases_ticket_text import _LINE, _Approval, _approvals_end, _Line
from voices_support import owners

from ai_assistant.core.types import (
    ApprovalRequestState,
    CallKind,
    ProposedCall,
    RequestedCall,
    RoundResponse,
    StartingTable,
    Sureness,
    TicketState,
    Viewers,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.call_kinds import BROKEN_CALL
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.task_manager import PlaceLists
from ai_assistant.testing import FakePlanStore, FakeThingRecordStore

if TYPE_CHECKING:
    from test_engine import Harness

    from ai_assistant.core.types import PlanningExchange, Sight
    from ai_assistant.orchestration.authorizer import (
        AuthorizingStage,
        RoundAuthorization,
        RoundToAuthorize,
    )

_WORDS: Final = "Running late, <exact>back by six</exact>."
#: What the send carries, and so what the card shows (§4:2, §4:3).
_SENT: Final = "Running late, back by six."
_WHY: Final = "You asked me to text you on Telegram."
#: The owner, as the asking work's rounds are handed to authorizing: below the bar.
_AT_WEAK: Final = owners(Sureness.WEAK)

#: ``send_text``'s kinds into a person's own place and a household's, at normal, Unknown
#: may not, as a command would set them (ADR-0418 §9).
_TEXTS_AT_NORMAL: Final = tuple(
    StartingTable(
        kind=CallKind(capability="send_text", name=name),
        default_threshold=Sureness.NORMAL,
        unknown_may=False,
        audience=Viewers.no_one(),
    )
    for name in ("to_self", "to_household")
)


def _short(plans: FakePlanStore) -> type[AuthorizingStage]:
    """Authorizing as the approvals' cases wire it, the asking work read at weak."""
    build = _authorizing(plans)

    def short(**seams: Any) -> AuthorizingStage:
        stage = build(**seams)
        authorize = stage.authorize

        async def at_weak(given: RoundToAuthorize, *, sight: Sight) -> RoundAuthorization:
            if given.asked_from is None:
                # Not an approval's work: the person's own, read below the rows.
                given = replace(given, **_AT_WEAK)
            return await authorize(given, sight=sight)

        stage.authorize = at_weak  # type: ignore[method-assign]
        return stage

    return cast("type[AuthorizingStage]", short)


def _label(exchange: PlanningExchange, kind: str) -> str:
    """The ``L`` label of the first connection of ``kind`` its Connections section shows."""
    return next(
        str(one.get("label"))
        for one in tags(section(exchange.briefing, "## Connections"), "connection")
        if kind in (one.text or "")
    )


class _Texting:
    """The person's work: it texts, and where the text comes back needing approval, asks
    for it with the same arguments, as its result says to (§2:1)."""

    def __init__(self, *, kind: str = "Telegram", asked_words: str = _WORDS) -> None:
        self.kind = kind
        self.asked_words = asked_words
        self.results: list[list[dict[str, Any]]] = []

    async def __call__(self, exchange: PlanningExchange) -> RoundResponse:
        self.results.append(_results(exchange))
        label = _label(exchange, self.kind)
        if not exchange.steps:
            text = ProposedCall(
                call_id="t1", name="send_text", arguments={"connection": label, "words": _WORDS}
            )
            return RoundResponse(calls=(text,))
        if len(exchange.steps) > 1:
            return RoundResponse()
        asked = {"connection": label, "words": self.asked_words}
        ask = ProposedCall(
            call_id="ask-1",
            name="request_approval",
            arguments={"call": {"tool": "send_text", "arguments": asked}, "why": _WHY},
        )
        return RoundResponse(calls=(ask,))


def _hub(
    line: _Line,
    person: _Texting,
    approval: _Approval,
    *,
    things: FakeThingRecordStore | None = None,
) -> Harness:
    plans = FakePlanStore(now=lambda: AT)
    harness = phases_harness(
        _Planner(person, approval),
        approvals=_seams(),
        plans=plans,
        telegram=line.seams,
        identities=_linked(),
        things=owners_things(_LINE) if things is None else things,
        phases={
            "policy": _Policy(),
            "round_limit": 8,
            "authorizing": _short(plans),
            "tables": started_tables(extra=(BOOK_STARTS, *_TEXTS_AT_NORMAL)),
        },
    )
    harness.engine._line_connected = line.is_connected  # type: ignore[method-assign]  # the case's switch
    return harness


async def _asked(person: _Texting) -> None:
    """The person's work run to its third round: its text back, then its asking's result."""

    async def read() -> bool:
        return len(person.results) >= 3

    await until(read, what="the person's work to read what came of asking")


async def test_a_text_that_needs_a_yes_is_asked_and_a_yes_sends_the_cards_text_once() -> None:
    """§2:1, §2:2, §3:1, §4, §5: the text comes back needing the person and sends nothing;
    asked for, its request records the line's chat and keeps the ``L`` label; its card names
    the place "Telegram" and shows the text as sent; a yes sends that text, once."""
    line = _Line()
    person = _Texting()
    harness = _hub(line, person, _Approval())
    await harness.engine.start()
    try:
        await _start(harness, "text me that I'm running late")
        await _asked(person)
        (request,) = await _until_requests(harness, 1)
        before = line.sent()
        (card,) = (await harness.engine.approvals()).pending
        await _frozen(harness, str(request.activation_id))
        await _tap(harness, request)
        await _approvals_end(harness, request)
        held = await _held(harness, str(request.id))
    finally:
        await harness.engine.aclose()

    (came_back,) = person.results[1]
    assert came_back["outcome"] == "refused"
    assert "request_approval" in came_back["because"]
    (asked,) = person.results[2]
    assert asked["outcome"] == "done"
    assert request.call == RequestedCall(
        tool=TEXT_CALL,
        values={"connection": request.call.values["connection"], "words": _WORDS},
        place=_LINE,
    )
    assert before == [], "nothing is sent before the yes"
    assert card.text.splitlines()[:6] == [
        "Approval needed:",
        f'send_text — connection: "Telegram"; words: {json.dumps(_SENT)}',
        "",
        f"Why: {_WHY}",
        "Asked in the hub chat.",
        f"Expires {request.expires_at:%Y-%m-%d %H:%M} UTC.",
    ]
    assert line.sent() == [_SENT], "the card's text, character for character, once"
    assert held.ticket is TicketState.USED


async def test_a_no_sends_nothing() -> None:
    """§8: a no grants no ticket, so the text is never sent."""
    line = _Line()
    person = _Texting()
    harness = _hub(line, person, _Approval())
    await harness.engine.start()
    try:
        await _start(harness, "text me that I'm running late")
        await _asked(person)
        (request,) = await _until_requests(harness, 1)
        await _frozen(harness, str(request.activation_id))
        await _tap(harness, request, ApprovalRequestState.DENIED)
        await _approvals_end(harness, request)
    finally:
        await harness.engine.aclose()

    assert line.sent() == []


async def test_a_text_into_the_hub_chat_is_not_asked() -> None:
    """§3:6, §3:7: the hub chat's conversations are many places of one connection, so a
    text into one is never asked on a card: no request is written, saying why."""
    line = _Line()
    person = _Texting(kind="a conversation in the system's own chat")
    harness = _hub(line, person, _Approval())
    await harness.engine.start()
    try:
        await _start(harness, "say it here")
        await _asked(person)
        requests = await _requests(harness)
    finally:
        await harness.engine.aclose()

    (asked,) = person.results[2]
    assert asked["outcome"] == "refused"
    assert "cannot be asked about on a card" in asked["because"]
    assert requests == ()


async def test_an_exact_part_that_does_not_read_is_not_done_and_writes_nothing() -> None:
    """§3:2, ADR-0364 §9:8: the requested words' exact parts are read as a direct text's
    are; an unclosed one comes back not done, and no request is written."""
    line = _Line()
    person = _Texting(asked_words="Running late, <exact>back by six.")
    harness = _hub(line, person, _Approval())
    await harness.engine.start()
    try:
        await _start(harness, "text me that I'm running late")
        await _asked(person)
        requests = await _requests(harness)
    finally:
        await harness.engine.aclose()

    (asked,) = person.results[2]
    assert asked["outcome"] == "not done"
    assert "never closed" in asked["because"]
    assert requests == ()


class _AsksOnceTheLineGoes:
    """An approval's work, which keeps a place list: it asks for a text into the line's
    chat, which disconnects while it plans, after its list was built."""

    def __init__(self, line: _Line) -> None:
        self.line = line
        self.results: list[list[dict[str, Any]]] = []

    async def __call__(self, exchange: PlanningExchange) -> RoundResponse:
        self.results.append(_results(exchange))
        if exchange.steps:
            return RoundResponse()
        asked = {"connection": _label(exchange, "Telegram"), "words": _WORDS}
        self.line.connected = False
        ask = ProposedCall(
            call_id="ask-text",
            name="request_approval",
            arguments={"call": {"tool": "send_text", "arguments": asked}, "why": _WHY},
        )
        return RoundResponse(calls=(ask,))


async def test_a_text_asked_into_a_place_gone_since_the_list_was_built_is_not_asked() -> None:
    """§3:2, ADR-0350 §6:7, #3448: a work that keeps a place list reads it again for the
    text a request asks about, as for a direct text; the line disconnected since its list
    was built, the text would not be sent, so no request is written."""

    async def booking(exchange: PlanningExchange) -> RoundResponse:
        return RoundResponse(calls=(_ask(),)) if not exchange.steps else RoundResponse()

    line = _Line()
    approval = _AsksOnceTheLineGoes(line)
    # The line's connection recorded the owner's (ADR-0427 §3:2): from lane Q2c a text is
    # sorted before its place is checked, and one whose holder cannot be read is broken.
    harness = _harness(
        _Planner(booking, approval), telegram=line.seams, things=owners_things(_LINE)
    )
    harness.engine._line_connected = line.is_connected  # type: ignore[method-assign]  # the case's switch
    harness.engine._place_lists = PlaceLists(
        conversations=harness.conversation_store,
        stores=BoundStores(memory=harness.memory, conversations=harness.conversation_store),
        line=line.seams.channel,
        line_connected=line.is_connected,
    )
    await harness.engine.start()
    try:
        await _start(harness)
        (request,) = await _until_requests(harness, 1)
        await _frozen(harness, str(request.activation_id))
        await _tap(harness, request)
        await _approvals_end(harness, request)
        requests = await _requests(harness)
    finally:
        await harness.engine.aclose()

    (asked,) = approval.results[1]
    assert asked["outcome"] == "refused"
    assert "gone since it was shown" in asked["because"]
    assert [one.id for one in requests] == [request.id], "no request for the text"


@pytest.mark.parametrize(
    "why", [pytest.param("missing", id="no-record"), pytest.param("failing", id="unreadable")]
)
async def test_a_text_into_a_chat_whose_holder_cannot_be_read_is_never_sent(why: str) -> None:
    """ADR-0427 §3:4 through the phases (the review's finding on tree ``259716040ea0``):
    the line's chat with no record of its connection, or a store of records that fails,
    makes the owner's text into it, no reply, a broken call: it runs nothing, nothing is
    asked on a card and nothing is sent, where read as no person's own the household's
    rows would have let it through."""
    line = _Line()
    person = _Texting()
    things = owners_things()  # the system's own chat alone: no record of the line's
    if why == "failing":
        things = owners_things(_LINE)
        things.fail_next()  # the first read, the text's holder as its round is authorized
    harness = _hub(line, person, _Approval(), things=things)
    await harness.engine.start()
    try:
        await _start(harness, "text me that I'm running late")
        await _asked(person)
        requests = await _requests(harness)
    finally:
        await harness.engine.aclose()

    (texted,) = person.results[1]
    assert texted["outcome"] == "refused"  # a broken call comes back as a refused call does
    assert BROKEN_CALL in texted["because"]
    assert line.sent() == []
    if why == "missing":
        # The request's asked text reads the same missing record: nothing to ask about.
        assert requests == ()
