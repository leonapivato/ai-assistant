"""Asking for a text on a card, in the authorizer (ADR-0408 §2, §3; its lane C).

A ``request_approval`` whose call is a ``send_text`` reaches authorizing with the text as the
phases read it in the asking work (:class:`AskedText`): its ``L`` label resolved to the place
it names, and its words as the send will carry them. It is ruled as a direct ``send_text``
into that place would be (§3:2): left not done, no request is written; needing a yes or
allowed, a request is written recording the place (§3:1), but only where that place is one a
card can name apart from every other (§3:6, §3:7). A direct ``send_text`` that needs a yes
comes back needing the person, as any call does (§2:1), and one whose very text a request
already asks about waits on that card (§3:4, ADR-0361 §2:8).

Over the stage and the canonical fakes, counting as the composition root builds it, the
owner's work read at a level the case names. Each place here is the owner's alone, so a text
into one that is no reply is ``send_text``'s ``to_household`` kind (ADR-0418 §4:8), whose
table here holds a default row at normal: below it a text needs a yes.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import SIGHT, holder
from test_authorizer import _AT, _episode, _Ids, _now

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalRequest,
    CallKind,
    CheckedFor,
    PeopleSet,
    PermissionOutcome,
    PermissionRuling,
    PlanningRound,
    ProposedCall,
    RecordHome,
    RequestedCall,
    StartingTable,
    Sureness,
    converted_score,
    reach_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.approvals import ALREADY_ON_A_CARD, REQUEST_APPROVAL
from ai_assistant.orchestration.authorizer import (
    AskedText,
    AuthorizingStage,
    CallToAuthorize,
    RoundAuthorization,
    RoundMessage,
    RoundToAuthorize,
    Verdict,
    WorkingRecord,
)
from ai_assistant.orchestration.call_kinds import BROKEN_CALL
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeAuditTrail,
    FakeMemoryStore,
    FakePermissionTableStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

if TYPE_CHECKING:
    from ai_assistant.core.types import ActionRequest, PermissionDecision

_INPUT: Final = "conversation:asking"
_LINE: Final = "telegram:line"
_OTHER_LINE: Final = "telegram:other"
_CHAT: Final = "conversation:another"
_LABEL: Final = "L3"
_WORDS: Final = "Running late, <exact>back by six</exact>."
#: The words as the send will carry them, which the phases read (ADR-0408 §4:2).
_SENT: Final = "Running late, back by six."

#: The owner, read at each level a case needs: below ``to_household``'s row of normal, and at.
_AT_WEAK: Final = CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK),))
_AT_NORMAL: Final = CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),))


class _Allowing:
    """A policy that allows every call: no policy rules a text, so none should be asked."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        self.asked.append(str(request.tool.capability))
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")

    async def resolve(self, confirmed: PermissionDecision, *, approved: bool) -> PermissionRuling:
        del confirmed, approved
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")


_TO_HOUSEHOLD: Final = CallKind(capability="send_text", name="to_household")

#: ``send_text``'s kinds' tables here: a text to the household at normal, and every other as
#: the starting values give it.
_STARTING: Final = (
    StartingTable(kind=_TO_HOUSEHOLD, default_threshold=Sureness.NORMAL, unknown_may=False),
    *(one for one in starting_tables((TEXT_CALL,)) if one.kind != _TO_HOUSEHOLD),
)


class _Hub:
    """The stage counting, ``request_approval`` registered, with a table store, over fakes."""

    def __init__(self, *, send_check: SendCheckMode = SendCheckMode.COUNT) -> None:
        self.tables = FakePermissionTableStore(now=_now)
        self.memory = FakeMemoryStore(now=_now)
        self.plans = FakePlanStore()
        self.policy = _Allowing()
        self.stage = AuthorizingStage(
            stores=holder(stories=FakeStoryStore(now=_now), memory=self.memory, plans=self.plans),
            registry=FakeToolRegistry((REQUEST_APPROVAL,)),
            policy=self.policy,
            trail=FakeAuditTrail(now=_now),
            tables=self.tables,
            now=_now,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
            send_check=send_check,
        )

    async def authorize(self, given: RoundToAuthorize) -> RoundAuthorization:
        await self.tables.write_starting_tables(_STARTING)
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)


def _asking(
    place: str = _LINE, *, call_id: str = "ask-1", words: str = _WORDS, sent: str = _SENT
) -> tuple[CallToAuthorize, ProposedCall]:
    """A ``request_approval`` for a text into ``place``, as planning hands it on, and the
    text as the phases read it in the asking work."""
    proposed = ProposedCall(
        call_id=call_id,
        name="request_approval",
        arguments={
            "call": {"tool": "send_text", "arguments": {"connection": _LABEL, "words": words}},
            "why": "You asked me to text you.",
        },
    )
    asked = AskedText(message=RoundMessage(sent, place, call_id, audience=PeopleSet.owner()))
    return CallToAuthorize(call=proposed, asked_text=asked), proposed


def _texting(place: str = _LINE, *, call_id: str = "t1") -> tuple[RoundMessage, ProposedCall]:
    """A direct ``send_text`` into ``place``, as the message the phases hand on."""
    proposed = ProposedCall(
        call_id=call_id,
        name="send_text",
        arguments={"connection": _LABEL, "words": _WORDS},
    )
    return RoundMessage(_SENT, place, call_id, audience=PeopleSet.owner()), proposed


def _round(
    calls: tuple[CallToAuthorize, ...] = (),
    texts: tuple[RoundMessage, ...] = (),
    proposed: tuple[ProposedCall, ...] = (),
    **facts: Any,
) -> RoundToAuthorize:
    """The owner's round, asked in the hub chat, the line's chat the one card place."""
    handed: dict[str, Any] = {
        "person": OWNER_PERSON_ID,
        "check_for": _AT_WEAK,
        "writes_for": PeopleSet.owner(),
        "card_line": PeopleSet.owner(),
        "card_places": frozenset({_LINE}),
        "shown_places": (_LINE, _OTHER_LINE, _CHAT),
    }
    return RoundToAuthorize(
        activation_id="act-1",
        round=PlanningRound(id="round:1", recorded_at=_AT, calls=proposed, score=reach_score(None)),
        working=WorkingRecord(),
        calls=calls,
        call_messages=texts,
        input_place=_INPUT,
        input_places=(_INPUT,),
        **{**handed, **facts},
    )


def _asked_round(*asking: tuple[CallToAuthorize, ProposedCall], **facts: Any) -> RoundToAuthorize:
    return _round(
        tuple(one for one, _ in asking), proposed=tuple(one for _, one in asking), **facts
    )


# --- §3:1, §3:2: the request records the place, ruled as a direct text would be ----------------


@pytest.mark.parametrize("subject", [_AT_WEAK, _AT_NORMAL], ids=["needs-a-yes", "allowed"])
async def test_a_request_for_a_text_records_its_place_and_keeps_its_label(
    subject: CheckSubject,
) -> None:
    """§3:1, §3:5: written whether the text needs a yes or is allowed (ADR-0361 §2:3), its
    call recording the place code resolved, the ``L`` label kept in its values as planning
    sent it. No policy rules the text, and ``request_approval`` rests on its ruling."""
    hub = _Hub()

    decided = await hub.authorize(_asked_round(_asking(), check_for=subject))

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED
    (allowed,) = decided.allowed
    assert allowed.requested == RequestedCall(
        tool=TEXT_CALL, values={"connection": _LABEL, "words": _WORDS}, place=_LINE
    )
    assert hub.policy.asked == []


async def test_a_broken_text_asked_about_comes_back_as_the_direct_text_does() -> None:
    """ADR-0423 §3:2: a text whose place's audience was not looked up is a broken call,
    asked about or sent directly: not asked about, and not done as a call its tool's own
    checks stop, so planning sees it not done rather than refused."""
    hub = _Hub()
    await hub.tables.write_starting_tables(_STARTING)
    call, proposed = _asking()
    assert call.asked_text is not None
    assert call.asked_text.message is not None
    unlooked = replace(
        call, asked_text=AskedText(message=replace(call.asked_text.message, audience=None))
    )

    decided = await hub.authorize(_round((unlooked,), proposed=(proposed,)))

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason, verdict.tool_check) == (
        Verdict.NOT_DONE,
        authorizer._not_asked(BROKEN_CALL),
        True,
    )
    assert decided.allowed == ()


async def test_a_text_the_check_leaves_not_done_is_not_asked_about() -> None:
    """§3:2: a kind with no rows leaves a direct text of it not done, so no request is
    written, saying why (ADR-0415 §3:5)."""
    hub = _Hub()
    await hub.tables.write_starting_tables(_STARTING)
    await hub.tables.set_default_rows(_TO_HOUSEHOLD, None, unknown_may=False, by=OWNER_PERSON_ID)

    decided = await hub.authorize(_asked_round(_asking()))

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (
        Verdict.NOT_DONE,
        authorizer._not_asked(authorizer._NOT_GRANTED),
    )
    assert decided.allowed == ()


async def test_a_text_its_place_check_refuses_is_not_asked_about() -> None:
    """§3:2: a place the asking work may not send a text into is refused as a direct text
    there would be, and no request is written."""
    decided = await _Hub().authorize(_asked_round(_asking(), shown_places=()))

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (
        Verdict.NOT_DONE,
        authorizer._not_asked(authorizer._ELSEWHERE),
    )
    assert decided.allowed == ()


@pytest.mark.parametrize(
    ("asked", "tool_check"),
    [
        (
            AskedText(
                refused="the call to approve: an <exact> tag is never closed", tool_check=True
            ),
            True,
        ),
        (AskedText(refused="the call to approve: 'L9' names no connection you were shown"), False),
        (None, False),
    ],
    ids=["exact-part", "label", "unread"],
)
async def test_a_text_the_phases_could_not_read_writes_nothing(
    asked: AskedText | None, *, tool_check: bool
) -> None:
    """§3:2, ADR-0364 §9:8: words whose exact parts do not read come back not done, as the
    tool's own check; a label naming nothing comes back refused; nothing is written."""
    call, proposed = _asking()
    decided = await _Hub().authorize(
        _round((replace(call, asked_text=asked),), proposed=(proposed,))
    )

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.tool_check is tool_check
    assert verdict.reason == (authorizer._MALFORMED if asked is None else asked.refused)
    assert decided.allowed == ()


# --- §3:6, §3:7: only a place a card can name ------------------------------------------------


async def test_a_text_into_a_hub_chat_conversation_is_never_asked() -> None:
    """§3:7: the system's own chat is never the only place of its kind, so a request for a
    text into one of its conversations is not written, not done, saying why."""
    decided = await _Hub().authorize(_asked_round(_asking(_CHAT)))

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (
        Verdict.NOT_DONE,
        authorizer._REQUEST_NOT_ASKED_THERE,
    )
    assert decided.allowed == ()


async def test_a_direct_text_needing_a_yes_into_a_place_no_card_names_is_not_sent() -> None:
    """§2:1, §3:6: it would come back needing the person, but no request for it could be
    written, so it is not sent, saying why, as before this decision."""
    text, proposed = _texting(_CHAT)

    decided = await _Hub().authorize(_round(texts=(text,), proposed=(proposed,)))

    (verdict,) = decided.call_messages
    assert (verdict.allowed, verdict.needs_you, verdict.reason) == (
        False,
        False,
        authorizer._TEXT_NOT_ASKED_THERE,
    )


# --- §2:1: a direct text that needs a yes comes back needing the person -----------------------


async def test_a_direct_text_needing_a_yes_needs_the_person() -> None:
    """§2:1: it runs nothing and needs the person, under the reason a shortfall gives a call;
    the authorizer raises no card by itself (§2:3)."""
    text, proposed = _texting()

    decided = await _Hub().authorize(_round(texts=(text,), proposed=(proposed,)))

    (verdict,) = decided.call_messages
    assert (verdict.allowed, verdict.needs_you, verdict.reason, verdict.effect_id) == (
        False,
        True,
        authorizer._NOT_SURE_ENOUGH,
        None,
    )
    assert decided.allowed == ()


async def test_a_text_in_a_work_that_is_no_persons_asks_no_one() -> None:
    """§2:4: in a work that is no person's, no one is asked: a direct text needing a yes is
    not sent, and a request for one is not written."""
    text, texted = _texting()
    asking, asked = _asking()

    decided = await _Hub().authorize(
        _round((asking,), (text,), proposed=(asked, texted), person=None)
    )

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert decided.allowed == ()
    (message,) = decided.call_messages
    assert (message.allowed, message.needs_you, message.reason) == (
        False,
        False,
        authorizer._NO_ONE_ASKED,
    )


# --- §3:4, ADR-0361 §2:8: one text, one card ---------------------------------------------------


async def test_a_direct_text_a_request_of_its_round_asks_about_waits_on_that_card() -> None:
    """ADR-0361 §2:8 as for any call: allowed now, it would run again on the ticket a tap
    grants, so it is held back as already asked."""
    asking, asked = _asking()
    text, texted = _texting()

    decided = await _Hub().authorize(
        _round((asking,), (text,), proposed=(asked, texted), check_for=_AT_NORMAL)
    )

    assert [one.requested is not None for one in decided.allowed] == [True]
    (message,) = decided.call_messages
    assert (message.allowed, message.needs_you, message.reason) == (
        False,
        True,
        ALREADY_ON_A_CARD,
    )


async def _pending(plans: FakePlanStore, place: str) -> None:
    """A request for the same words, pending, asked by another work under another label."""
    request = ApprovalRequest(
        id="approval:1",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-0",
        round="round:0",
        call=RequestedCall(
            tool=TEXT_CALL, values={"connection": "L1", "words": _WORDS}, place=place
        ),
        why="Asked before.",
        written_at=_AT,
        expires_at=_AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    effect = ActivationEffect(
        id="effect:asked",
        activation_id="act-0",
        round="round:0",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:asked",
        claimed_at=_AT,
        request=request.id,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await plans.write_approval_request(request, effect, match=None)


@pytest.mark.parametrize(
    ("pending", "waits"),
    [(_LINE, True), (_OTHER_LINE, False)],
    ids=["same-place", "another-place"],
)
async def test_a_direct_text_a_pending_request_asks_about_waits_on_its_card(
    pending: str, *, waits: bool
) -> None:
    """§3:4: the same words into the same place wait on the pending card, whatever label
    named it; into another place they are another call, and are sent."""
    hub = _Hub()
    await _pending(hub.plans, pending)
    text, texted = _texting()

    decided = await hub.authorize(_round(texts=(text,), proposed=(texted,), check_for=_AT_NORMAL))

    (message,) = decided.call_messages
    assert message.allowed is not waits
    assert message.reason == (ALREADY_ON_A_CARD if waits else None)


async def test_two_requests_for_one_text_into_two_places_are_two_requests() -> None:
    """§3:4: two requested calls are the same only where their places are the same too."""
    hub = _Hub()

    decided = await hub.authorize(
        _asked_round(
            _asking(_LINE, call_id="ask-1"),
            _asking(_OTHER_LINE, call_id="ask-2"),
            card_places=frozenset({_LINE, _OTHER_LINE}),
        )
    )

    first, second = (one.requested for one in decided.allowed)
    assert first is not None
    assert second is not None
    assert (first.place, second.place) == (_LINE, _OTHER_LINE)
    assert not first.same_call(second)


# --- ADR-0396 §4:4, §4:8, §5:3: the mark, deciding ---------------------------------------------


async def test_deciding_a_text_beyond_the_mark_is_asked_on_a_card_asking_the_marks_yes() -> None:
    """§4:8, ADR-0408 §2:1: a text beyond the mark needs the person's yes as a call does;
    a request for it is written, its card asking the mark's yes too, so on the line."""
    hub = _Hub(send_check=SendCheckMode.DECIDE)
    call, proposed = _asking()
    assert call.asked_text is not None
    assert call.asked_text.message is not None
    beyond = replace(
        call,
        asked_text=AskedText(message=replace(call.asked_text.message, audience=PeopleSet.anyone())),
    )
    text, texted = _texting(_OTHER_LINE)

    decided = await hub.authorize(
        _round(
            (beyond,),
            (replace(text, audience=PeopleSet.anyone()),),
            proposed=(proposed, texted),
            check_for=_AT_NORMAL,
            card_places=frozenset({_LINE, _OTHER_LINE}),
            card_line=PeopleSet.anyone(),
        )
    )

    (asked,) = decided.allowed
    assert asked.requested is not None
    assert not asked.off_the_line
    (message,) = decided.call_messages
    assert (message.allowed, message.needs_you, message.reason) == (
        False,
        True,
        authorizer._BEYOND_THE_MARK,
    )


async def test_deciding_a_text_for_a_person_outside_the_mark_is_not_asked_about() -> None:
    """ADR-0396 §4:5: whom the work is for is not in its mark, so no one is asked."""
    hub = _Hub(send_check=SendCheckMode.DECIDE)

    decided = await hub.authorize(
        _asked_round(_asking(), check_for=_AT_NORMAL, mark=PeopleSet.no_one())
    )

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert decided.allowed == ()
