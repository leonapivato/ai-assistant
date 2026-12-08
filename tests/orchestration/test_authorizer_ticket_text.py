"""Authorizing a ticket's text (ADR-0408 §5:1-§5:7).

A ``run_approved`` whose ticket holds a ``send_text`` reaches authorizing as a ``text``
call naming its ticket, its words and place the request's, as the phases filled them in.
It is sent only where ADR-0361 §5:3's checks hold against the request as the plan store
holds it, where it is that request's text into that request's place, where that place
still stands (admitted for that text alone, whatever list the work keeps), where the check
allows it for its tapper alone, at ``confirmed`` with the tap at normal or above (ADR-0418
§10:2), sorted into its kind by its place, the owner's alone here, so ``to_household``
(§4:8), and past the mark as a ticket's call is. No policy rules it.
No model can ask for such a ticket yet (lane C), so each case writes one into the store.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import SIGHT, holder
from tables_support import open_tables
from voices_support import handed, owners, unknowns

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    AuthorityCheck,
    CallKind,
    CheckVerdict,
    PeopleSet,
    PlanningRound,
    ProposedCall,
    RecordHome,
    RequestedCall,
    Speaker,
    Sureness,
    TicketClaim,
    TicketState,
    converted_score,
    reach_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.authorizer import (
    AuthorizingStage,
    RoundMessage,
    RoundToAuthorize,
    WorkingRecord,
)
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import (
    OWNERS_MARK,
    OWNERS_SCORE,
    FakeActionPolicy,
    FakeAuditTrail,
    FakeMemoryStore,
    FakePermissionTableStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.parties import tap_read_as
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

if TYPE_CHECKING:
    from ai_assistant.orchestration.authorizer import MessageVerdict, RoundAuthorization

_AT: Final = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
_DAY: Final = timedelta(hours=24)
_LINE: Final = "telegram:line"
_REQUEST: Final = "approval:1"
_WORDS: Final = "Running late, <exact>back by six</exact>."
#: The words as the wording step renders them, which the phases fill in (§5:1).
_SENT: Final = "Running late, back by six."


class _Ids:
    def __init__(self, prefix: str) -> None:
        self._prefix = prefix
        self._next = 0

    def __call__(self) -> str:
        self._next += 1
        return f"{self._prefix}:{self._next}"


class _Hub:
    """The stage over fakes, at ``at``, its table store ``tables`` or none, its send check."""

    def __init__(
        self,
        *,
        tables: FakePermissionTableStore | None = None,
        send_check: SendCheckMode = SendCheckMode.COUNT,
    ) -> None:
        self.at = _AT
        self.plans = FakePlanStore()
        self.policy = FakeActionPolicy()
        self.tables = tables
        self.stage = AuthorizingStage(
            stores=holder(
                stories=FakeStoryStore(now=lambda: self.at),
                memory=FakeMemoryStore(now=lambda: self.at),
                plans=self.plans,
            ),
            registry=FakeToolRegistry(()),
            policy=self.policy,
            trail=FakeAuditTrail(now=lambda: self.at),
            # Tables open to anyone where a case names none (``tables_support``): from lane
            # Q2c a stage with none leaves every call not done.
            tables=tables if tables is not None else open_tables(),
            now=lambda: self.at,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
            send_check=send_check,
        )

    async def run(self, given: RoundToAuthorize) -> RoundAuthorization:
        if self.tables is not None:
            await self.tables.write_starting_tables(starting_tables((TEXT_CALL,)))
        return await self.stage.authorize(given, sight=SIGHT)


def _tap(
    level: Sureness | None = Sureness.NORMAL, person: str | None = OWNER_PERSON_ID
) -> ApprovalTap:
    return tap_read_as(ApprovalGiver.USER_TAP_ON_HUB_PANEL, _AT, person=person, level=level)


async def _ticket(
    plans: FakePlanStore,
    *,
    tap: ApprovalTap | None = None,
    state: ApprovalRequestState = ApprovalRequestState.APPROVED,
    place: str = _LINE,
) -> ApprovalRequest:
    """A request for a text, written and answered: built in the store, as no model can ask
    for one until lane C (ADR-0408 §9:2)."""
    request = ApprovalRequest(
        id=_REQUEST,
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-asker",
        round="round:ask",
        call=RequestedCall(
            tool=TEXT_CALL, values={"connection": "L3", "words": _WORDS}, place=place
        ),
        why="You asked me to text you.",
        written_at=_AT,
        expires_at=_AT + _DAY,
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
    await plans.write_approval_request(request, effect, match=None)
    step = await plans.answer_approval_request(request.id, state, tap or _tap())
    return step.request


def _round(
    *messages: RoundMessage,
    tickets: frozenset[str] = frozenset({_REQUEST}),
    ticket_places: tuple[str, ...] = (_LINE,),
    **given: Any,
) -> RoundToAuthorize:
    """The approval's work's round running the ticket, its text the one ``messages`` name."""
    calls = tuple(
        ProposedCall(
            call_id=str(one.call_id),
            name="run_approved" if one.ticket is not None else "send_text",
            arguments={},
        )
        for one in messages
    )
    held: dict[str, Any] = {
        "input_place": "approvals:approvals",
        "person": OWNER_PERSON_ID,
        # The owner's work at normal where a case names no voices (ADR-0441 §4:1).
        **owners(Sureness.NORMAL),
        **handed(given),
    }
    return RoundToAuthorize(
        activation_id="act-holder",
        round=PlanningRound(id="round:1", recorded_at=_AT, calls=calls, score=reach_score(None)),
        working=WorkingRecord(),
        call_messages=messages,
        tickets=tickets,
        ticket_places=ticket_places,
        **held,
    )


def _text(text: str = _SENT, place: str | None = _LINE, *, call_id: str = "run-1") -> RoundMessage:
    """The ticket's text as the phases fill it in from its request (§5:1)."""
    return RoundMessage(text, place, call_id, audience=PeopleSet.owner(), ticket=_REQUEST)


def _confirmed(authority: AuthorityCheck | None) -> tuple[object, ...]:
    """A ticket's check as ``check_confirmed`` records it: its confirmer, no voice (§6:10)."""
    assert authority is not None
    assert authority.voices == ()
    return (authority.verdict, authority.confirmer, authority.rests_on)


def _one(decided: RoundAuthorization) -> MessageVerdict:
    (one,) = decided.call_messages
    return one


# --- §5:1, §5:6: sent under its ticket -------------------------------------------------


async def test_a_held_tickets_text_into_its_standing_place_is_sent_and_ruled_by_no_policy() -> None:
    """§5:1-§5:3, §5:6: allowed into the request's place, with the record it is claimed
    under; checked for its tapper; no call, no policy ruling and nothing spent here."""
    hub = _Hub(tables=FakePermissionTableStore(now=lambda: _AT))
    await _ticket(hub.plans)

    decided = await hub.run(_round(_text()))

    one = _one(decided)
    assert (one.allowed, one.place, one.call_id, one.reason) == (True, _LINE, "run-1", None)
    assert one.effect_id is not None
    assert _confirmed(one.authority) == (CheckVerdict.PASSES, OWNER_PERSON_ID, None)
    assert decided.verdicts == ()
    assert decided.allowed == ()
    assert hub.policy.requests == []
    (held,) = await hub.plans.approval_requests([_REQUEST])
    assert held.ticket is TicketState.HELD, "the claim spends it, in acting (§5:8)"


# --- §5:2: ADR-0361 §5:3's checks, else not sent and the ticket left as it was ----------


async def _used(plans: FakePlanStore) -> None:
    effect = ActivationEffect(
        id="effect:sent",
        activation_id="act-holder",
        round="round:0",
        place=_LINE,
        claimed_at=_AT,
        ticket=_REQUEST,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert await plans.claim_ticket_message(effect) is TicketClaim.CLAIMED


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("not held", authorizer._TICKET_NOT_HELD),
        ("denied", authorizer._TICKET_NOT_GRANTED),
        ("used", authorizer._TICKET_USED),
        ("void", authorizer._TICKET_VOID),
        ("expired", authorizer._TICKET_EXPIRED),
    ],
)
async def test_a_ticket_that_cannot_run_sends_nothing_saying_why(case: str, reason: str) -> None:
    """§5:2, ADR-0361 §5:3, §5:7: each fact read afresh from the store; nothing is spent."""
    hub = _Hub()
    state = ApprovalRequestState.DENIED if case == "denied" else ApprovalRequestState.APPROVED
    await _ticket(hub.plans, state=state)
    if case == "used":
        await _used(hub.plans)
    if case == "void":
        await hub.plans.void_approval_ticket(_REQUEST)
    if case == "expired":
        hub.at = _AT + _DAY
    tickets = frozenset() if case == "not held" else frozenset({_REQUEST})

    decided = await hub.run(_round(_text(), tickets=tickets))

    one = _one(decided)
    assert (one.allowed, one.reason, one.effect_id, one.authority) == (False, reason, None, None)
    (held,) = await hub.plans.approval_requests([_REQUEST])
    expected = {"used": TicketState.USED, "void": TicketState.VOID}.get(case)
    assert held.ticket is (expected or (None if case == "denied" else TicketState.HELD))


@pytest.mark.parametrize(
    "message",
    [
        _text("Running late, back by seven."),
        _text(place="telegram:elsewhere"),
        _text("", None),
    ],
    ids=["other words", "another place", "nothing filled in"],
)
async def test_a_text_that_is_not_the_requests_is_not_sent(message: RoundMessage) -> None:
    """§5:1, ADR-0361 §5:2: the request's words into the request's place, or nothing."""
    hub = _Hub()
    await _ticket(hub.plans)

    decided = await hub.run(_round(message, ticket_places=(_LINE, "telegram:elsewhere")))

    one = _one(decided)
    assert (one.allowed, one.reason) == (False, authorizer._TICKET_NOT_THE_CALL)


async def test_a_request_for_a_call_that_is_not_a_text_runs_no_text() -> None:
    """§5:1: only a ``send_text`` request's ticket runs as a text."""
    hub = _Hub()
    request = await _ticket(hub.plans)
    booking = TEXT_CALL.model_copy(update={"id": "book", "capability": "book"})
    hub.plans._requests[_REQUEST] = request.model_copy(
        update={"call": RequestedCall(tool=booking, values={"words": _WORDS, "connection": "L3"})}
    )

    decided = await hub.run(_round(_text()))

    assert (_one(decided).allowed, _one(decided).reason) == (
        False,
        authorizer._TICKET_NOT_THE_CALL,
    )


# --- §5:3-§5:5: its place, as it stands, for that text alone ----------------------------


async def test_its_place_no_longer_standing_sends_nothing_and_leaves_the_ticket_held() -> None:
    """§5:3: gone, disconnected or no longer taking text, it is not sent, saying why."""
    hub = _Hub()
    await _ticket(hub.plans)

    decided = await hub.run(_round(_text(), ticket_places=()))

    one = _one(decided)
    assert (one.allowed, one.reason) == (False, authorizer._TICKET_PLACE_GONE)
    (held,) = await hub.plans.approval_requests([_REQUEST])
    assert held.ticket is TicketState.HELD


async def test_its_place_is_admitted_off_the_works_list_for_that_text_alone() -> None:
    """§5:3-§5:5: a work keeping a list that does not hold the request's place still sends
    the ticket's text there, and another text of the same round into it stays refused."""
    hub = _Hub()
    await _ticket(hub.plans)
    # Its audience looked up, so it is sorted into a kind and refused by its place: from
    # lane Q2c a text whose audience was not looked up is a broken call (ADR-0423 §3:2).
    other = RoundMessage(_SENT, _LINE, "t-2", audience=PeopleSet.owner())

    decided = await hub.run(
        _round(_text(), other, places=("conversation:listed",), input_place=None)
    )

    ticketed, plain = decided.call_messages
    assert (ticketed.allowed, ticketed.place) == (True, _LINE)
    assert (plain.allowed, plain.reason) == (False, authorizer._OFF_THE_LIST)


# --- §5:6, §5:7: the check for its tapper alone ------------------------------------------


@pytest.mark.parametrize(
    ("level", "confirmer", "allowed", "reason"),
    [
        (Sureness.NORMAL, OWNER_PERSON_ID, True, None),
        # ADR-0418 §7:4, §6:9: checked for its confirmer at ``confirmed``, which meets every
        # row read; the tap's sureness is §7:3's to read where the answer lands, and no
        # surface settles a request on a tap below normal (ADR-0441 §12's bullet on a
        # ticket's call). On ``main`` the built check read a stored weak tap as short, not
        # sent; such a tap reaches no ticket.
        (Sureness.WEAK, OWNER_PERSON_ID, True, None),
        # ADR-0418 §7:5: a tap whose level was not recorded is Unknown's, whom
        # ``check_confirmed`` refuses (ADR-0441 §10:3): not sent.
        (None, UNKNOWN, False, authorizer._NOT_GRANTED),
    ],
    ids=["tapped-at-normal", "tapped-at-weak", "level-not-recorded"],
)
async def test_it_is_checked_for_its_confirmer_alone_whatever_the_work_carries(
    level: Sureness | None, confirmer: Speaker, allowed: bool, reason: str | None
) -> None:
    """§5:6-§5:7, ADR-0418 §6:9, §7:4: the work carries anyone's voice alone; the ticket's
    text is checked for its confirmer alone, at ``confirmed``, its outcome recording the
    confirmer and no voice (§6:10)."""
    hub = _Hub(tables=FakePermissionTableStore(now=lambda: _AT))
    await _ticket(hub.plans, tap=_tap(level))

    decided = await hub.run(_round(_text(), **unknowns()))

    one = _one(decided)
    assert (one.allowed, one.reason) == (allowed, reason)
    assert one.authority is not None
    assert one.authority.confirmer == confirmer


async def test_a_tap_at_normal_meets_a_row_at_confirmed_recorded_at_normal() -> None:
    """ADR-0418 §10:2, §6:9: the ticket's text is checked for its tapper at ``confirmed``,
    so a kind whose default row asks ``confirmed`` sends it on a tap at normal, its run
    recorded at the level the tap came by, never at ``confirmed``."""
    tables = FakePermissionTableStore(now=lambda: _AT)
    await tables.write_starting_tables(starting_tables((TEXT_CALL,)))
    await tables.set_default_rows(
        CallKind(capability="send_text", name="to_household"),
        Sureness.CONFIRMED,
        unknown_may=False,
        by=OWNER_PERSON_ID,
    )
    hub = _Hub(tables=tables)
    await _ticket(hub.plans, tap=_tap(Sureness.NORMAL))

    decided = await hub.run(_round(_text()))

    one = _one(decided)
    assert (one.allowed, one.reason) == (True, None)
    assert _confirmed(one.authority) == (CheckVerdict.PASSES, OWNER_PERSON_ID, None)


async def test_a_kind_with_no_rows_leaves_it_not_sent() -> None:
    """§5:6, ADR-0418 §6:9: a yes gives no more than the tapper holds: no row read, not
    sent."""
    tables = FakePermissionTableStore(now=lambda: _AT)
    await tables.write_starting_tables(starting_tables((TEXT_CALL,)))
    await tables.set_default_rows(
        CallKind(capability="send_text", name="to_household"),
        None,
        unknown_may=False,
        by=OWNER_PERSON_ID,
    )
    hub = _Hub(tables=tables)
    await _ticket(hub.plans)

    decided = await hub.run(_round(_text()))

    assert (_one(decided).allowed, _one(decided).reason) == (False, authorizer._NOT_GRANTED)


# --- §5:6: the mark, as every ticket's call meets it ------------------------------------


@pytest.mark.parametrize(
    ("mode", "tapper", "allowed", "reason"),
    [
        (SendCheckMode.DECIDE, OWNER_PERSON_ID, True, None),
        (SendCheckMode.DECIDE, "person:p-2", False, authorizer._BEYOND_THE_MARK),
        (SendCheckMode.COUNT, "person:p-2", True, None),
    ],
    ids=["its-persons-tap", "another-tap-deciding", "another-tap-counting"],
)
async def test_the_mark_passes_it_on_its_persons_tap_and_holds_it_otherwise(
    mode: SendCheckMode, tapper: str, allowed: bool, reason: str | None
) -> None:
    """§5:6, ADR-0396 §4:7: answered by its person, it passes the mark; a tap that is not
    theirs meets the mark as a ticket's call does, with the place's audience read then."""
    hub = _Hub(send_check=mode)
    await _ticket(hub.plans, tap=_tap(person=tapper))

    decided = await hub.run(_round(replace(_text(), audience=PeopleSet.anyone()), mark=OWNERS_MARK))

    assert (_one(decided).allowed, _one(decided).reason) == (allowed, reason)


def test_the_rounds_own_message_runs_no_ticket() -> None:
    """§5:1: a ticket's text is a call; the round's own message is none."""
    with pytest.raises(ValueError, match="no ticket"):
        _round(message=_text())
