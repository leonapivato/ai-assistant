"""The check of a send, in the authorizer, in both modes (ADR-0396 §4, §5:3, §9).

Over the stage and the canonical fakes. **Counting** (§9:2), as the composition root builds
it: every call runs, asks or is refused as it does today, every card goes where it goes
today, and each send the check would not have passed writes one ``send_check_counted``
event, in codes alone (§9:3); a call under a ticket writes none. **Deciding** (§9:4): each
outcome of §4, with its reason, and the card held off the line (§5:3).

Every work here is the owner's and carries no mark, so the check reads the home's people of
the records it writes (§4:2, ADR-0393 §4:4): the owner. An email is beyond that mark, and
already needs the owner's yes, falling short of its kind's confirmed row (§4's closing
note; ADR-0415 §5:1, ADR-0418 §10:2), each round checked for the owner at normal; a text
into the owner's chat is inside it, a chat set to anyone included, since a message's
audience is its place's kind's and never its start level (§3:1).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import SIGHT, holder
from structlog.testing import capture_logs
from tables_support import open_tables
from test_authorizer import _AT, _call, _episode, _Ids, _now, _round, _tool
from voices_support import handed as handed_voices
from voices_support import owners

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallKind,
    PeopleSet,
    PermissionOutcome,
    PermissionRuling,
    PlanningRound,
    ProposedCall,
    RecordHome,
    StartingTable,
    Sureness,
    Viewers,
    converted_score,
    reach_score,
)
from ai_assistant.orchestration import authorizer, place_acts
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.authorizer import (
    AuthorizingStage,
    CallToAuthorize,
    RoundAuthorization,
    RoundMessage,
    RoundToAuthorize,
    Verdict,
    WorkingRecord,
)
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.send_check import SEND_CHECK_COUNTED, SendCheckMode
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeAuditTrail,
    FakeEgressBinder,
    FakeMemoryStore,
    FakePermissionTableStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps
from ai_assistant.tools.send_email import EMAIL, FROM_THE_PERSONS_ACCOUNT

if TYPE_CHECKING:
    from collections.abc import Mapping, MutableMapping, Sequence

    from ai_assistant.core.protocols import ActionPolicy
    from ai_assistant.core.types import ActionRequest, PermissionDecision, RequestedCall

_OWNER: Final = PeopleSet.owner()
_ANYONE: Final = PeopleSet.anyone()
_ADDRESS: Final = "anna@example.invalid"
_WORDS: Final = "One o'clock at the usual place?"
_ACCOUNT: Final = "account:conn-a"
_CHAT: Final = "conversation:c1"
_OPEN: Final = "event:open-board"
_LOOKUP: Final = _tool("lookup", kinds=("any",))
_EMAIL_KIND: Final = CallKind(capability="send_email", name="any")


class _Allowing:
    """A policy that allows every call, so only the rules after it ask or refuse."""

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        del request
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")

    async def resolve(self, confirmed: PermissionDecision, *, approved: bool) -> PermissionRuling:
        del confirmed, approved
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")


class _Denying(_Allowing):
    async def decide(self, request: ActionRequest) -> PermissionRuling:
        del request
        return PermissionRuling(outcome=PermissionOutcome.DENY, reason="no")


class _Hub:
    """The stage in ``mode``, with the owner's email account bound, over fakes."""

    def __init__(
        self,
        mode: SendCheckMode,
        *,
        policy: ActionPolicy | None = None,
        email_row: Sureness = Sureness.CONFIRMED,
        checked: bool = True,
    ) -> None:
        self.tables = FakePermissionTableStore(now=_now)
        self._starting = (
            *starting_tables((TEXT_CALL,)),
            StartingTable(
                kind=_EMAIL_KIND,
                default_threshold=email_row,
                unknown_may=False,
                audience=Viewers.no_one(),
            ),
            StartingTable(
                kind=CallKind(capability="lookup", name="any"),
                default_threshold=Sureness.WEAK,
                unknown_may=True,
                audience=Viewers.no_one(),
            ),
        )
        self.binder = FakeEgressBinder()
        self.binder.register_egress(EMAIL, reference="conn-a", identity="me@example.invalid")
        self.memory = FakeMemoryStore(now=_now)
        self.plans = FakePlanStore()
        self.stage = AuthorizingStage(
            stores=holder(stories=FakeStoryStore(now=_now), memory=self.memory, plans=self.plans),
            registry=FakeToolRegistry((EMAIL, REQUEST_APPROVAL, _LOOKUP)),
            policy=_Allowing() if policy is None else policy,
            trail=FakeAuditTrail(now=_now),
            binder=self.binder,
            # ``checked`` off, tables open to anyone (``tables_support``), so the case tests
            # the check of a send alone: from lane Q2c a stage with none leaves every call
            # not done (ADR-0441 §8:1).
            tables=self.tables if checked else open_tables(EMAIL, _LOOKUP),
            now=_now,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
            send_check=mode,
        )

    async def authorize(self, given: RoundToAuthorize) -> RoundAuthorization:
        # A kind's table is written once (ADR-0418 §3:2), so a second write changes nothing.
        await self.tables.write_starting_tables(self._starting)
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)


def _email_values(**arguments: Any) -> dict[str, Any]:
    return {
        "from": FROM_THE_PERSONS_ACCOUNT,
        "to": [_ADDRESS],
        "subject": "Lunch",
        "words": _WORDS,
        **arguments,
    }


def _sends(given: RoundToAuthorize, **facts: Any) -> RoundToAuthorize:
    """``given`` as the phases hand it: the owner's work, its records the owner's, and its
    account known to reach named addresses."""
    handed: dict[str, Any] = {
        **owners(Sureness.NORMAL),
        "person": OWNER_PERSON_ID,
        "writes_for": _OWNER,
        "reaching_named": frozenset({_ACCOUNT}),
        "card_line": _OWNER,
    }
    return replace(given, **handed_voices({**handed, **facts}))


def _email(**facts: Any) -> RoundToAuthorize:
    return _sends(_round(_call("c1", "send_email", **_email_values())), **facts)


def _messages(
    place: str, audience: PeopleSet | None, *, own: bool = False, **facts: Any
) -> RoundToAuthorize:
    """A ``send_text`` into ``place``, its audience as handed in, and the round's own message
    into it too where ``own``."""
    text = ProposedCall(call_id="t1", name="send_text", arguments={"words": _WORDS})
    return _sends(
        RoundToAuthorize(
            activation_id="act-1",
            round=PlanningRound(
                id="round:1", recorded_at=_AT, calls=(text,), score=reach_score(None)
            ),
            working=WorkingRecord(),
            input_place=place,
            message=RoundMessage(_WORDS, place, audience=audience) if own else None,
            call_messages=(RoundMessage(_WORDS, place, "t1", audience=audience),),
        ),
        **facts,
    )


def _asking(call: Mapping[str, Any], **facts: Any) -> RoundToAuthorize:
    asking = ProposedCall(
        call_id="ask-1", name="request_approval", arguments={"call": dict(call), "why": "Asked."}
    )
    return _sends(_round(asking), **facts)


_ASK_EMAIL: Final = {"tool": "send_email", "arguments": _email_values()}
_ASK_LOOKUP: Final = {"tool": "lookup", "arguments": {"q": "trains to Lyon"}}


def _counted(logs: Sequence[MutableMapping[str, Any]]) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == SEND_CHECK_COUNTED]


def _event(send: str, tool: str | None, outcome: str, *, another: bool) -> dict[str, Any]:
    return {
        "event": SEND_CHECK_COUNTED,
        "log_level": "info",
        "stage": "authorizing",
        "send": send,
        "tool": tool,
        "outcome": outcome,
        "another_needs_yes": another,
    }


def _decided_alike(one: RoundAuthorization, other: RoundAuthorization) -> None:
    """The same verdicts, reasons and calls handed on, whatever ids were minted."""
    assert [(v.call_id, v.verdict, v.reason) for v in one.verdicts] == [
        (v.call_id, v.verdict, v.reason) for v in other.verdicts
    ]
    assert [(m.call_id, m.allowed, m.reason) for m in one.call_messages] == [
        (m.call_id, m.allowed, m.reason) for m in other.call_messages
    ]
    assert (one.message is None) == (other.message is None)
    if one.message is not None and other.message is not None:
        assert (one.message.allowed, one.message.reason) == (
            other.message.allowed,
            other.message.reason,
        )
    assert [(a.call.request.tool.id, a.off_the_line) for a in one.allowed] == [
        (a.call.request.tool.id, a.off_the_line) for a in other.allowed
    ]


def _unhanded(given: RoundToAuthorize) -> RoundToAuthorize:
    """``given`` without a fact the check of a send reads: the round as handed before it."""
    return replace(
        given,
        mark=None,
        writes_for=None,
        reaching_named=None,
        card_line=None,
        message=None if given.message is None else replace(given.message, audience=None),
        call_messages=tuple(replace(one, audience=None) for one in given.call_messages),
    )


# --- counting: nothing changes, and a send the check would not pass is counted -----------


@pytest.mark.parametrize(
    "given",
    [
        pytest.param(_email(), id="an-email"),
        pytest.param(_email(mark=PeopleSet.no_one()), id="an-email-for-outside-the-mark"),
        pytest.param(_email(person=None), id="an-email-in-no-persons-work"),
        pytest.param(_messages(_OPEN, _ANYONE, own=True), id="texts-beyond-the-mark"),
        pytest.param(_asking(_ASK_LOOKUP, card_line=_ANYONE), id="a-card-off-the-line"),
        pytest.param(
            _asking(_ASK_LOOKUP, mark=PeopleSet.no_one()), id="a-card-beyond-on-the-panel"
        ),
        pytest.param(
            _asking(_ASK_EMAIL, mark=PeopleSet.no_one()), id="asking-for-outside-the-mark"
        ),
    ],
)
async def test_counting_decides_every_send_as_a_round_handed_no_send_facts(
    given: RoundToAuthorize,
) -> None:
    """§9:2: while it counts, every send runs or asks as it does today: the same verdicts,
    reasons and calls handed on as the same round handed none of what the check reads."""
    counting = await _Hub(SendCheckMode.COUNT).authorize(given)
    before = await _Hub(SendCheckMode.COUNT).authorize(_unhanded(given))

    _decided_alike(counting, before)
    assert all(not one.off_the_line for one in counting.allowed)


async def test_counting_an_email_asks_as_today_and_writes_one_event() -> None:
    """§9:2, §4's note: an email is beyond a mark that is not anyone, and its rule already
    needs the owner's yes, so it is counted as such and asks as it did."""
    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT).authorize(_email())

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NEEDS_YOU
    assert verdict.reason == authorizer._NOT_SURE_ENOUGH
    assert decided.allowed == ()
    assert _counted(logs) == [_event("email", "send_email", "beyond_the_mark", another=True)]


async def test_the_event_carries_no_text_no_address_and_no_identifier() -> None:
    """§9:3: codes alone; nothing of the call's words, its recipients, its account, its
    place, its activation, its round or its decision reaches the event."""
    with capture_logs() as logs:
        await _Hub(SendCheckMode.COUNT).authorize(_email())
        await _Hub(SendCheckMode.COUNT).authorize(_messages(_OPEN, _ANYONE, own=True))

    events = _counted(logs)
    assert len(events) == 3
    held = " ".join(str(value) for one in events for value in one.values())
    for forbidden in (
        _ADDRESS,
        _WORDS,
        "Lunch",
        "conn-a",
        _ACCOUNT,
        _OPEN,
        "act-1",
        "round:1",
        "decision",
        "effect",
        OWNER_PERSON_ID,
    ):
        assert forbidden not in held, forbidden
    assert all(
        set(one) == {"event", "log_level", "stage", "send", "tool", "outcome", "another_needs_yes"}
        for one in events
    )


@pytest.mark.parametrize("own", [False, True], ids=["a-text-call", "and-the-rounds-message"])
async def test_counting_writes_nothing_for_a_text_into_the_owners_chat(own: bool) -> None:
    """§4's note: every place that takes a text has the owner alone as its audience, a chat
    set to anyone included, since its audience is its kind's (ADR-0393 §3:2); so no text is
    beyond its mark."""
    audience = place_acts.audience_of(_CHAT)
    assert audience == _OWNER

    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT).authorize(_messages(_CHAT, audience, own=own))

    assert all(one.allowed for one in decided.call_messages)
    assert decided.message is None or decided.message.allowed
    assert _counted(logs) == []


async def test_counting_a_text_beyond_the_mark_sends_it_and_counts_each() -> None:
    """§9:2: a text call and the round's own message beyond the mark are still sent, and
    each writes one event, the round's message under no tool, as it is no call."""
    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT).authorize(_messages(_OPEN, _ANYONE, own=True))

    (text,) = decided.call_messages
    assert text.allowed
    assert decided.message is not None
    assert decided.message.allowed
    assert _counted(logs) == [
        _event("round_message", None, "beyond_the_mark", another=False),
        _event("text_call", "send_text", "beyond_the_mark", another=False),
    ]


async def test_an_audience_not_read_is_anyone() -> None:
    """Failing closed: a message handed in with no audience is read as reaching anyone."""
    with capture_logs() as logs:
        await _Hub(SendCheckMode.COUNT).authorize(_messages(_CHAT, None))

    assert _counted(logs) == [_event("text_call", "send_text", "beyond_the_mark", another=False)]


async def test_counting_a_card_off_the_line_posts_it_as_today() -> None:
    """§5:3, §9:2: a card not asking for the mark's yes, which the line's chat would show
    beyond the mark, is still posted, and counted."""
    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT).authorize(_asking(_ASK_LOOKUP, card_line=_ANYONE))

    (asked,) = decided.allowed
    assert asked.requested is not None
    assert not asked.off_the_line
    assert _counted(logs) == [_event("card", "request_approval", "off_the_line", another=False)]


async def test_a_card_asking_for_the_marks_yes_is_never_counted() -> None:
    """§5:3: a card asking about an email beyond the mark passes, wherever it is posted."""
    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT).authorize(_asking(_ASK_EMAIL, card_line=_ANYONE))

    (asked,) = decided.allowed
    assert not asked.off_the_line
    assert _counted(logs) == []


async def test_a_send_another_check_leaves_not_done_is_never_reached() -> None:
    """§4:1: it reaches only a send no other check leaves not done: a denied email."""
    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT, policy=_Denying()).authorize(_email())

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.reason == authorizer._DENIED
    assert _counted(logs) == []


# --- deciding: each outcome of §4 ------------------------------------------------------------


async def test_deciding_an_email_another_check_asks_about_comes_back_once_under_it() -> None:
    """§4:4: where another check also needs a yes, the call comes back once, under the
    reason of the first check that needs it; so the switch asks no one anything new."""
    counting = await _Hub(SendCheckMode.COUNT).authorize(_email())
    deciding = await _Hub(SendCheckMode.DECIDE).authorize(_email())

    _decided_alike(deciding, counting)
    (verdict,) = deciding.verdicts
    assert verdict.verdict is Verdict.NEEDS_YOU
    assert verdict.reason == authorizer._NOT_SURE_ENOUGH


async def test_deciding_a_send_beyond_the_mark_alone_needs_the_persons_yes() -> None:
    """§4:4: a send beyond the mark that nothing else asks about, its kind's row lowered to
    normal, needs the yes of whom its work is for, and runs nothing."""
    allowed = await _Hub(SendCheckMode.COUNT, email_row=Sureness.NORMAL).authorize(_email())
    deciding = await _Hub(SendCheckMode.DECIDE, email_row=Sureness.NORMAL).authorize(_email())

    assert [one.verdict for one in allowed.verdicts] == [Verdict.ALLOWED]
    (verdict,) = deciding.verdicts
    assert (verdict.verdict, verdict.reason) == (Verdict.NEEDS_YOU, authorizer._BEYOND_THE_MARK)
    assert verdict.decision_id is not None
    assert deciding.allowed == ()


@pytest.mark.parametrize(
    ("facts", "reason"),
    [
        pytest.param(
            {"mark": PeopleSet.no_one()}, authorizer._FOR_OUTSIDE_THE_MARK, id="for-outside"
        ),
        pytest.param({"person": None}, authorizer._NO_PERSONS_SEND, id="no-persons-work"),
    ],
)
async def test_deciding_a_send_beyond_the_mark_no_one_can_pass_is_not_done(
    facts: dict[str, Any], reason: str
) -> None:
    """§4:5: whom the work is for not in its mark, or a work that is no person's: not done,
    saying why, and no one is asked. Its kind's row is lowered to normal, so no earlier
    check refuses it first."""
    decided = await _Hub(SendCheckMode.DECIDE, email_row=Sureness.NORMAL).authorize(_email(**facts))

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (Verdict.NOT_DONE, reason)
    assert decided.allowed == ()


async def test_deciding_a_send_inside_the_mark_passes() -> None:
    """§4:3: an email in a work whose mark is anyone passes the mark; its rule still asks."""
    decided = await _Hub(SendCheckMode.DECIDE).authorize(_email(mark=_ANYONE))

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NEEDS_YOU
    assert verdict.reason == authorizer._NOT_SURE_ENOUGH


async def test_the_mark_handed_in_is_read_before_the_homes_people() -> None:
    """§4:2: the mark the work carries, where one is handed in; the home's people only where
    the work carries none."""
    decided = await _Hub(SendCheckMode.DECIDE).authorize(
        _email(mark=PeopleSet.no_one(), writes_for=_ANYONE)
    )

    (verdict,) = decided.verdicts
    assert verdict.reason == authorizer._FOR_OUTSIDE_THE_MARK


@pytest.mark.parametrize(
    ("facts", "reason", "text_reason"),
    [
        pytest.param(
            {},
            authorizer._MESSAGE_BEYOND_THE_MARK,
            authorizer._BEYOND_THE_MARK,
            id="beyond-the-mark",
        ),
        pytest.param(
            {"mark": PeopleSet.no_one()},
            authorizer._MESSAGE_FOR_OUTSIDE_THE_MARK,
            authorizer._MESSAGE_FOR_OUTSIDE_THE_MARK,
            id="for-outside",
        ),
        pytest.param(
            {"person": None},
            authorizer._MESSAGE_NO_PERSONS,
            authorizer._MESSAGE_NO_PERSONS,
            id="no-persons-work",
        ),
    ],
)
async def test_deciding_a_text_beyond_the_mark_is_not_sent(
    facts: dict[str, Any], reason: str, text_reason: str
) -> None:
    """§4:5, §4:8: the round's own message beyond the mark is not sent, the reason saying
    why, never asked about; a text call beyond it needs the person's yes as a call does
    (ADR-0408 §2:1), and one whose work's person is outside it, or in a work that is no
    person's, is not sent."""
    decided = await _Hub(SendCheckMode.DECIDE).authorize(
        _messages(_OPEN, _ANYONE, own=True, card_places=frozenset({_OPEN}), **facts)
    )

    (text,) = decided.call_messages
    assert (text.allowed, text.reason, text.effect_id) == (False, text_reason, None)
    assert text.needs_you is (text_reason == authorizer._BEYOND_THE_MARK)
    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (False, reason)


async def test_deciding_a_text_into_the_owners_chat_is_sent() -> None:
    """§4:3: inside the mark."""
    decided = await _Hub(SendCheckMode.DECIDE).authorize(
        _messages(_CHAT, place_acts.audience_of(_CHAT), own=True)
    )

    assert all(one.allowed for one in decided.call_messages)
    assert decided.message is not None
    assert decided.message.allowed


async def test_deciding_a_card_the_line_would_show_beyond_the_mark_is_held_off_it() -> None:
    """§5:3: the request is written, and its card waits on the panel alone."""
    decided = await _Hub(SendCheckMode.DECIDE).authorize(_asking(_ASK_LOOKUP, card_line=_ANYONE))

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED
    (asked,) = decided.allowed
    assert asked.requested is not None
    assert asked.off_the_line


async def test_deciding_a_card_the_panel_would_show_beyond_the_mark_is_not_asked() -> None:
    """§3:3, §5:3, §4:5: each surface a card is shown on is checked; where the panel would
    show it to a person outside the mark, no request is written, saying why."""
    decided = await _Hub(SendCheckMode.DECIDE).authorize(
        _asking(_ASK_LOOKUP, mark=PeopleSet.no_one())
    )

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.reason is not None
    assert authorizer._FOR_OUTSIDE_THE_MARK in verdict.reason
    assert "do not ask" in verdict.reason
    assert decided.allowed == ()


async def test_counting_a_card_the_panel_would_show_beyond_the_mark_writes_it_and_counts() -> None:
    """§9:2: the request is written as today, and its card counted."""
    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT).authorize(
            _asking(_ASK_LOOKUP, mark=PeopleSet.no_one())
        )

    (asked,) = decided.allowed
    assert asked.requested is not None
    assert not asked.off_the_line
    assert _counted(logs) == [
        _event("card", "request_approval", "for_outside_the_mark", another=False)
    ]


async def test_deciding_a_card_asking_for_the_marks_yes_is_posted() -> None:
    """§5:3: a card asking for the mark's yes passes; one inside the mark is posted too."""
    for given in (_asking(_ASK_EMAIL, card_line=_ANYONE), _asking(_ASK_LOOKUP)):
        decided = await _Hub(SendCheckMode.DECIDE).authorize(given)
        (asked,) = decided.allowed
        assert not asked.off_the_line


async def test_deciding_a_request_for_a_send_no_one_can_pass_is_not_written() -> None:
    """§4:1, §4:5: the call asked about is checked as a call made would be, so one no one
    can pass is not asked about, saying why."""
    decided = await _Hub(SendCheckMode.DECIDE).authorize(
        _asking(_ASK_EMAIL, mark=PeopleSet.no_one())
    )

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.reason is not None
    assert authorizer._FOR_OUTSIDE_THE_MARK in verdict.reason
    assert "do not ask" in verdict.reason
    assert decided.allowed == ()


async def test_counting_a_request_for_a_send_no_one_can_pass_writes_it_and_counts() -> None:
    """§9:2: the same request is written as today, and the call asked about is counted."""
    with capture_logs() as logs:
        decided = await _Hub(SendCheckMode.COUNT).authorize(
            _asking(_ASK_EMAIL, mark=PeopleSet.no_one())
        )

    (asked,) = decided.allowed
    assert asked.requested is not None
    assert _counted(logs) == [_event("email", "send_email", "for_outside_the_mark", another=True)]


# --- a ticket ------------------------------------------------------------------------------


async def _ticketed(hub: _Hub, tapper: str = OWNER_PERSON_ID) -> RoundToAuthorize:
    """An email the owner asked about, answered by ``tapper``, run under its ticket."""
    asked = await hub.authorize(_asking(_ASK_EMAIL))
    (asking,) = asked.allowed
    requested: RequestedCall | None = asking.requested
    assert requested is not None
    request = ApprovalRequest(
        id="approval:1",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-asker",
        round="round:ask",
        call=requested,
        why="You asked me to write to Anna.",
        written_at=_AT,
        expires_at=_AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    effect = ActivationEffect(
        id="effect:ask",
        activation_id="act-asker",
        round="round:ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:ask",
        claimed_at=_AT,
        request=request.id,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await hub.plans.write_approval_request(request, effect, match=None)
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=_AT, speaker=tapper, sureness=Sureness.NORMAL
    )
    await hub.plans.answer_approval_request(request.id, ApprovalRequestState.APPROVED, tap)
    running = CallToAuthorize(
        ProposedCall(call_id="run-1", name="send_email", arguments={}), ticket=str(request.id)
    )
    return _sends(
        RoundToAuthorize(
            activation_id="act-1",
            round=PlanningRound(
                id="round:1",
                recorded_at=_AT,
                calls=(ProposedCall(call_id="run-1", name="run_approved", arguments={}),),
                score=reach_score(None),
            ),
            working=WorkingRecord(),
            calls=(running,),
            input_place="approvals:approvals",
            tickets=frozenset({str(request.id)}),
        )
    )


@pytest.mark.parametrize("mode", list(SendCheckMode))
async def test_a_call_under_a_ticket_its_person_answered_passes_and_writes_no_count(
    mode: SendCheckMode,
) -> None:
    """§4:7, §9:3: a ticket passes the mark where its request was answered by its person,
    whatever it was asked for, and a call under a ticket writes no count."""
    hub = _Hub(mode)
    given = await _ticketed(hub)

    with capture_logs() as logs:
        decided = await hub.authorize(given)

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED
    (allowed,) = decided.allowed
    assert allowed.call.request.tool.capability == "send_email"
    assert _counted(logs) == []


async def test_deciding_a_ticket_someone_else_answered_is_checked_as_any_call() -> None:
    """§4:7: only its person's answer passes the mark; counting, it writes no count. A
    person the hub does not admit reads no row (ADR-0418 §10:2), so the stage here checks
    nothing but the mark."""
    deciding = _Hub(SendCheckMode.DECIDE, checked=False)
    decided = await deciding.authorize(await _ticketed(deciding, tapper="person:someone"))
    counting = _Hub(SendCheckMode.COUNT, checked=False)
    given = await _ticketed(counting, tapper="person:someone")
    with capture_logs() as logs:
        counted = await counting.authorize(given)

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (Verdict.NEEDS_YOU, authorizer._BEYOND_THE_MARK)
    assert decided.allowed == ()
    assert [one.verdict for one in counted.verdicts] == [Verdict.ALLOWED]
    assert _counted(logs) == []


# --- the wording -----------------------------------------------------------------------------


_WORDING: Final = (
    authorizer._BEYOND_THE_MARK,
    authorizer._FOR_OUTSIDE_THE_MARK,
    authorizer._NO_PERSONS_SEND,
    authorizer._MESSAGE_BEYOND_THE_MARK,
    authorizer._MESSAGE_FOR_OUTSIDE_THE_MARK,
    authorizer._MESSAGE_NO_PERSONS,
)


def test_no_reason_names_a_line_a_bar_a_mark_or_an_audience() -> None:
    """ADR-0367 §3:7 as the check's reasons have it, and the next prompt review's words
    (ADR-0396 §12): each says who may see what the work has seen, naming no mechanism."""
    for reason in _WORDING:
        words = reason.lower()
        for name in ("line", "mark", "audience", "score", "anyone"):
            assert name not in words, (name, reason)
        assert all(level.value not in words.split() for level in Sureness), reason
