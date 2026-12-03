"""ADR-0397's check deciding, behind its mode, set on the stage by hand (§7:6).

Each hub here builds the stage counting and sets the mode on it by hand, as it was built
before the switch lifted the construction's refusal of the deciding mode. Over the stage and
the canonical fakes: every row of §2's table; each limb of §2:5 and their order; the first
card joined with the mark's yes and with ADR-0021 §5's floor (§3:5); the second card on the
first's ticket (ADR-0392 §2:5); the reply line (§6:3, §6:4, §6:6) and a round's own message
never asked (§3:6); the call a ``request_approval`` asks about and its own check, at the
level of the work's context; a round handed nothing it reads, failing closed; every path a
call that leaves the hub takes, checked at the level of its work's context, with the
stand-in's hold gone (ADR-0398 §2:2, §2:3); no count written (ADR-0397 §7:3, ADR-0398 §6:4);
and the owner's own words, nothing outside, decided exactly as today.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import SIGHT, holder
from structlog.testing import capture_logs
from test_authorizer import _AT, _DIAGNOSED, _call, _diagnosed_clock, _episode, _Ids, _now, _round
from test_authorizer_say_check import (
    _ANYONE,
    _APPROVALS,
    _BOOK,
    _CHAT,
    _FORWARD,
    _LINE,
    _LOOKUP,
    _NO_AUTHORITY,
    _NO_ONE,
    _OWN_WORDS,
    _OWNER_AT_NORMAL,
    _SCHEDULE,
    _SEARCHED,
    _TASK_WITH_A_STRANGER,
    _UNIDENTIFIED,
    _calls,
    _Holders,
    _messages,
)
from test_authorizer_send_check import (
    _ASK_EMAIL,
    _ASK_LOOKUP,
    _Allowing,
    _asking,
    _email_values,
    _sends,
)

from ai_assistant.core.diagnostics import diagnosed_activation
from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallCheck,
    CallCheckKind,
    CheckedFor,
    CheckOutcomeKind,
    DiagnosticKind,
    DiagnosticSource,
    EgressBinding,
    GrantHow,
    LineParts,
    PermissionLineKind,
    PermissionOutcome,
    PermissionRuling,
    PlanningRound,
    ProposedCall,
    RecordHome,
    Sureness,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL, AskedFrom
from ai_assistant.orchestration.authorizer import (
    AuthorizingStage,
    CallToAuthorize,
    RoundAuthorization,
    RoundToAuthorize,
    Verdict,
    WorkingRecord,
)
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.say_check import SAY_CHECK_COUNTED, SayCheckMode
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.orchestration.stand_in_count import STAND_IN_COUNTED
from ai_assistant.permissions.policy import ThresholdActionPolicy
from ai_assistant.testing import (
    OWNERS_MARK,
    OWNERS_SCORE,
    FakeAuditTrail,
    FakeDiagnosticSink,
    FakeEgressBinder,
    FakeMemoryStore,
    FakePermissionLineStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.scores import OWNERS_SAY
from ai_assistant.tools.send_email import EMAIL
from ai_assistant.tools.web_search import ORIGIN_ARGUMENT, QUERY_ARGUMENT, WEB_SEARCH

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ai_assistant.core.protocols import ActionPolicy
    from ai_assistant.core.types import ActionRequest, RequestedCall
    from ai_assistant.orchestration.say_check import SayCheckFacts

pytestmark = pytest.mark.anyio

_NOT_SURE_ENOUGH: Final = authorizer._NOT_SURE_ENOUGH
_ASK_BOOK: Final[dict[str, Any]] = {"tool": "book", "arguments": {"q": "a table"}}
_OWNER_AT_WEAK: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK)
_OWNER_AT_NORMAL_RUN: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)


class _Hub:
    """The stage over fakes, built counting and set deciding by hand where ``deciding``.

    The owner's email account is bound where ``bound``, and so is a search; with no binder,
    no call's binding carries what the activation read, as on the stand-in's hold's path.
    """

    def __init__(  # noqa: PLR0913 — each seam a case varies
        self,
        *,
        deciding: bool = True,
        policy: ActionPolicy | None = None,
        bound: bool = True,
        lines: bool = True,
        things: Any = None,
        send_check: SendCheckMode = SendCheckMode.COUNT,
        diagnostics: FakeDiagnosticSink | None = None,
    ) -> None:
        self.lines = FakePermissionLineStore(now=_now)
        binder: FakeEgressBinder | None = None
        if bound:
            binder = FakeEgressBinder()
            binder.register_egress(EMAIL, reference="conn-a", identity="me@example.invalid")
            binder.register_egress(WEB_SEARCH, reference="conn-s", identity="search")
        self.memory = FakeMemoryStore(now=_now)
        self.plans = FakePlanStore()
        self.trail = FakeAuditTrail(now=_now, lines=self.lines)
        self.stage = AuthorizingStage(
            stores=holder(stories=FakeStoryStore(now=_now), memory=self.memory, plans=self.plans),
            registry=FakeToolRegistry((_LOOKUP, _BOOK, EMAIL, WEB_SEARCH, REQUEST_APPROVAL)),
            policy=_Allowing() if policy is None else policy,
            trail=self.trail,
            binder=binder,
            lines=self.lines if lines else None,
            things=things,
            now=_now,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
            diagnostics=diagnostics,
            send_check=send_check,
            say_check=SayCheckMode.COUNT,
        )
        if deciding:
            # The construction refuses the deciding mode until the switch: set by hand.
            self.stage._say_check = SayCheckMode.DECIDE

    async def authorize(self, given: RoundToAuthorize) -> RoundAuthorization:
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)

    async def grant(
        self,
        action: str,
        bar: Sureness,
        *,
        how: GrantHow = GrantHow.ALLOWED,
        who: str = OWNER_PERSON_ID,
        thing: str | None = None,
    ) -> str:
        made = await self.lines.record_making(
            LineParts(
                kind=PermissionLineKind.GRANT, who=who, action=action, how=how, bar=bar, thing=thing
            ),
            by=OWNER_PERSON_ID,
        )
        return str(made.line.id)

    async def limit(self, action: str, *, who: str = OWNER_PERSON_ID) -> None:
        await self.lines.record_making(
            LineParts(kind=PermissionLineKind.LIMIT, who=who, action=action), by=OWNER_PERSON_ID
        )


def _said(decided: RoundAuthorization) -> list[tuple[str, Verdict, str | None]]:
    return [(one.call_id, one.verdict, one.reason) for one in decided.verdicts]


def _runs(check: CallCheck | None) -> list[tuple[CheckedFor, CheckOutcomeKind]]:
    assert check is not None
    assert check.kind is CallCheckKind.CHECKED
    return [(one.checked_for, one.outcome.kind) for one in check.runs]


def _events(logs: Sequence[Mapping[str, Any]]) -> list[str]:
    return [
        str(one["event"]) for one in logs if one["event"] in {SAY_CHECK_COUNTED, STAND_IN_COUNTED}
    ]


def _search() -> ProposedCall:
    return _call(
        "c1", "search_web", **{ORIGIN_ARGUMENT: "https://search.example", QUERY_ARGUMENT: "trains"}
    )


# --- §2's table, row by row ------------------------------------------------------------------


_AS_TODAY: Final = (
    pytest.param(
        _calls("lookup", "send_email", "book", check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS),
        id="calls",
    ),
    pytest.param(_asking(_ASK_EMAIL, check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS), id="ask"),
    pytest.param(
        _messages(place=_CHAT, check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS), id="reply"
    ),
    pytest.param(
        _messages(place=_LINE, check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS),
        id="text_elsewhere",
    ),
)


@pytest.mark.parametrize("given", _AS_TODAY)
@pytest.mark.parametrize("with_grant", [False, True])
@pytest.mark.parametrize("live", [False, True])
async def test_the_owners_own_words_nothing_outside_are_decided_exactly_as_today(
    given: RoundToAuthorize, with_grant: bool, live: bool
) -> None:
    """Row 1, #3798's "nothing changes": the check runs for the owner at their sureness, as
    today; every verdict, call handed on, message and ruling recorded is alike, over a
    policy that allows all or the built threshold policy with the check of a send deciding,
    as the live hub has them. A reply's check is now recorded as run, in place of kept
    outside it (§6:4)."""

    def make(*, deciding: bool) -> _Hub:
        if not live:
            return _Hub(deciding=deciding)
        return _Hub(
            deciding=deciding, policy=ThresholdActionPolicy(), send_check=SendCheckMode.DECIDE
        )

    deciding, counting = make(deciding=True), make(deciding=False)
    for hub in (deciding, counting):
        if with_grant:
            await hub.grant("book", Sureness.WEAK)
    decided = await deciding.authorize(given)
    before = await counting.authorize(given)
    assert decided.verdicts == before.verdicts
    assert decided.allowed == before.allowed
    assert decided.message == before.message
    assert [replace(one, check=None) for one in decided.call_messages] == [
        replace(one, check=None) for one in before.call_messages
    ]
    assert await deciding.trail.export() == await counting.trail.export()


async def test_after_a_search_a_look_up_runs_and_an_email_takes_the_first_card() -> None:
    """Row 2 (OUT-02, OUT-03): checked for the owner at weak, the level of the work's
    context, whatever sureness the round's built subject says."""
    given = _calls("lookup", "send_email", check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    decided = await _Hub().authorize(given)
    assert _said(decided) == [
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
    ]
    lookup, email = decided.verdicts
    assert _runs(lookup.check) == [(_OWNER_AT_WEAK, CheckOutcomeKind.ALLOWED_ON_NO_LINE)]
    assert _runs(email.check) == [(_OWNER_AT_WEAK, CheckOutcomeKind.NEEDS_YES_SHORTFALL)]


async def test_a_forward_looks_up_and_takes_the_first_card_for_a_write() -> None:
    """ADR-0407 §15's forward in the owner's chat: the owner at normal and anyone at none.
    A look-up runs for both; a booking only the owner's grant covers falls short for anyone's
    voice alone, and one first card asks the owner (§3:4), where built the check ran for no
    one."""
    hub = _Hub()
    await hub.grant("book", Sureness.WEAK)
    decided = await hub.authorize(_calls("lookup", "book", check_for=_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
    ]
    lookup, book = decided.verdicts
    assert _runs(lookup.check) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_NO_LINE),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]
    assert _runs(book.check) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_MADE_GRANT),
        (CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT),
    ]


async def test_a_forward_asks_the_first_card_for_an_email() -> None:
    """ADR-0407 §15: a send is a person's (§8:3, §8:4); anyone at none falls short of the
    email's bar of normal, and the owner is asked, at normal."""
    decided = await _Hub().authorize(_calls("send_email", check_for=_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    (email,) = decided.verdicts
    assert _runs(email.check) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_NO_LINE),
        (CheckedFor.anyone(), CheckOutcomeKind.NEEDS_YES_SHORTFALL),
    ]


async def test_a_forwards_call_its_author_holds_no_grant_for_is_not_done() -> None:
    """§2:5's first limb: no grant for the owner, whose authority it carries, asks no one."""
    decided = await _Hub().authorize(_calls("book", check_for=_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._NOT_GRANTED)]


async def test_an_unidentified_senders_work_looks_up_and_asks_no_one_for_a_send() -> None:
    """Row 4, ADR-0407 §15's unknown sender: a member of anyone alone, at none. A look-up
    runs (§8:2); a send is not done, no one asked (ADR-0368 §7:4)."""
    given = _calls("lookup", "send_email", check_for=_ANYONE, person=None, say_check=_UNIDENTIFIED)
    decided = await _Hub().authorize(given)
    assert _said(decided) == [
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NOT_DONE, authorizer._NO_ONE_ASKED),
    ]
    lookup, email = decided.verdicts
    assert _runs(lookup.check) == [(CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE)]
    assert _runs(email.check) == [(CheckedFor.anyone(), CheckOutcomeKind.NEEDS_YES_SHORTFALL)]
    built = (await _Hub(deciding=False).authorize(given)).verdicts
    assert [one.check for one in decided.verdicts] == [one.check for one in built]


async def test_a_task_whose_say_holds_a_stranger_asks_its_author_on_the_first_card() -> None:
    """Row 5: its author at its level, and anyone at none (ADR-0407 §3:3); the booking only
    the owner's grant covers falls short for the stranger, so its author is asked."""
    hub = _Hub()
    await hub.grant("book", Sureness.WEAK)
    given = _calls("book", check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)
    decided = await hub.authorize(given)
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    (verdict,) = decided.verdicts
    owner = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)
    assert _runs(verdict.check) == [
        (owner, CheckOutcomeKind.ALLOWED_ON_MADE_GRANT),
        (CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT),
    ]


# --- §2:5's limbs, in order, and §2:6 ---------------------------------------------------------


async def test_a_limit_for_whose_authority_it_carries_refuses_before_any_card() -> None:
    """§2:5's first limb before the first card: a forward's look-up would take one."""
    hub = _Hub()
    await hub.limit("lookup")
    decided = await hub.authorize(_calls("lookup", check_for=_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._LIMITED)]


async def test_a_limit_comes_before_no_grant_in_the_reason() -> None:
    """A limit for anyone and no grant for the owner: the limit is said."""
    hub = _Hub()
    await hub.limit("book", who=ANYONE_GROUP_ID)
    decided = await hub.authorize(_calls("book", check_for=_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._LIMITED)]


async def test_the_first_card_comes_before_the_second() -> None:
    """ADR-0392 §2:5: the owner's grant asks at weak; at none it falls short, so the first
    card asks; at weak it applies, so the second card asks the owner, whose call has no
    thing (ADR-0381 §6:2)."""
    hub = _Hub()
    await hub.grant("book", Sureness.WEAK, how=GrantHow.WITH_APPROVAL)
    forward = await hub.authorize(_calls("book", check_for=_NO_ONE, say_check=_FORWARD))
    assert _said(forward) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    searched = await hub.authorize(_calls("book", check_for=_NO_ONE, say_check=_SEARCHED))
    assert _said(searched) == [("c1", Verdict.NEEDS_YOU, authorizer._THEIR_YES)]


@pytest.mark.parametrize(
    ("held", "expected"),
    [
        ("owner", (Verdict.NEEDS_YOU, authorizer._THEIR_YES)),
        ("none", (Verdict.NOT_DONE, authorizer._NO_ONES_THING)),
    ],
)
async def test_the_second_card_asks_whoever_the_things_record_names(
    held: str, expected: tuple[Verdict, str]
) -> None:
    """§3:7, ADR-0381 §5:2, §6:1: as the built holder path has it."""
    hub = _Hub(things=_Holders(held))
    await hub.grant("send_email", Sureness.WEAK, how=GrantHow.WITH_APPROVAL, thing="account:conn-a")
    decided = await hub.authorize(_calls("send_email", check_for=_NO_ONE, say_check=_SEARCHED))
    ((_, verdict, reason),) = _said(decided)
    assert (verdict, reason) == expected


async def test_a_second_card_in_a_work_no_person_holds_asks_no_one() -> None:
    """§3:1, ADR-0368 §7:4: the work is no person's."""
    hub = _Hub()
    await hub.grant("book", Sureness.WEAK, how=GrantHow.WITH_APPROVAL)
    given = _calls("book", check_for=_NO_ONE, person=None, say_check=_SEARCHED)
    decided = await hub.authorize(given)
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._NO_ONE_ASKED)]


async def test_a_ruling_names_the_grant_anyones_run_rests_on_or_the_one_runs() -> None:
    """§2:6 as ADR-0406 §4:3 amends it: run for the owner alone, the ruling rests on their
    grant; run for the owner and a stranger, both allowed, it names the grant the run for
    anyone's voice rested on, the grant to anyone, so ADR-0021 §5's floor is met by it.
    Built, it named none."""
    hub = _Hub()
    made = await hub.grant("book", Sureness.WEAK)
    # Anyone's voice is checked at none (ADR-0407 §3:3): only a grant to anyone at none
    # covers it.
    anyones = await hub.grant("book", Sureness.NONE, who=ANYONE_GROUP_ID)
    alone = await hub.authorize(_calls("book", check_for=_NO_ONE, say_check=_SEARCHED))
    ((call,),) = [[one.call.request.rests_on for one in alone.allowed]]
    assert call == made
    both = await hub.authorize(_calls("book", check_for=_NO_ONE, say_check=_TASK_WITH_A_STRANGER))
    assert _said(both) == [("c1", Verdict.ALLOWED, None)]
    assert [one.call.request.rests_on for one in both.allowed] == [anyones]


async def test_a_strangers_work_is_checked_for_anyone_alone_the_owners_limit_binding_not() -> None:
    """ADR-0406 §4:1, §4:3, §5:1, §7's third row, through the stage: a work carrying an
    unidentified sender's authority and no person's, the owner's words in its voices, is
    checked once, for anyone at none. A call a made grant to anyone allows is allowed, the
    request carrying that grant, and a limit naming the owner does not bind it; a call only
    the owner's own grant covers is not done, and no one is asked."""
    keeping_the_owners = replace(_UNIDENTIFIED, say=_FORWARD.say, level=Sureness.NORMAL)
    hub = _Hub()
    anyones = await hub.grant("book", Sureness.NONE, who=ANYONE_GROUP_ID)
    await hub.limit("book")
    owners = _Hub()
    await owners.grant("book", Sureness.WEAK)

    decided = await hub.authorize(
        _calls("book", "lookup", check_for=_ANYONE, person=None, say_check=keeping_the_owners)
    )
    refused = await owners.authorize(
        _calls("book", check_for=_ANYONE, person=None, say_check=keeping_the_owners)
    )

    assert _said(decided) == [("c1", Verdict.ALLOWED, None), ("c2", Verdict.ALLOWED, None)]
    booking, lookup = decided.verdicts
    assert _runs(booking.check) == [(CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_MADE_GRANT)]
    assert _runs(lookup.check) == [(CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE)]
    assert [one.call.request.rests_on for one in decided.allowed] == [anyones, None]
    assert _said(refused) == [("c1", Verdict.NOT_DONE, authorizer._NOT_GRANTED)]
    ((refusal,),) = [[one.check for one in refused.verdicts]]
    assert _runs(refusal) == [(CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT)]


# --- the first card joined with the mark's yes and the floor (§3:5) ----------------------------


async def test_a_first_card_that_also_needs_the_marks_yes_is_one_request() -> None:
    """§3:5, ADR-0396 §4:4: the email comes back once under the check's reason; asked, its
    one card asks for the mark's yes too and is posted on the line."""
    hub = _Hub(send_check=SendCheckMode.DECIDE)
    decided = await hub.authorize(_calls("send_email", check_for=_NO_ONE, say_check=_SEARCHED))
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    asked = await hub.authorize(_asking(_ASK_EMAIL, check_for=_NO_ONE, say_check=_SEARCHED))
    assert _said(asked) == [("ask-1", Verdict.ALLOWED, None)]
    (request,) = asked.allowed
    assert request.requested is not None
    assert request.off_the_line is False


async def test_a_first_card_and_the_disclosure_floor_on_one_email_are_one_card() -> None:
    """§3's note: the shortfall and ADR-0021 §5's floor ride one request; the check's reason
    is the one said, and the policy's confirm is recorded on the one ruling."""
    hub = _Hub(policy=ThresholdActionPolicy())
    decided = await hub.authorize(_calls("send_email", check_for=_NO_ONE, say_check=_SEARCHED))
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    (decision,) = await hub.trail.export()
    assert decision.ruling.outcome is PermissionOutcome.CONFIRM
    asked = await hub.authorize(_asking(_ASK_EMAIL, check_for=_NO_ONE, say_check=_SEARCHED))
    assert [one.requested is not None for one in asked.allowed] == [True]


# --- a ticket's call, and the second card on the first's ticket --------------------------------


async def _ticketed(
    hub: _Hub,
    ask: Mapping[str, Any],
    *,
    tapped_at: Sureness,
    facts: SayCheckFacts,
    asker: _Hub | None = None,
) -> RoundToAuthorize:
    """A request asked in a searched work, by ``asker`` where one is named, its card tapped
    by the owner at ``tapped_at``, and the approval's round running its ticket on ``hub``,
    in a work reading ``facts``."""
    asking_hub = hub if asker is None else asker
    asked = await asking_hub.authorize(_asking(ask, check_for=_NO_ONE, say_check=_SEARCHED))
    (asking,) = asked.allowed
    requested: RequestedCall | None = asking.requested
    assert requested is not None
    request = ApprovalRequest(
        placement=OWNERS_SCORE,
        mark=OWNERS_MARK,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
        id="approval:1",
        person=OWNER_PERSON_ID,
        activation_id="act-asker",
        round="round:ask",
        call=requested,
        why="You asked me to book.",
        written_at=_AT,
        expires_at=_AT.replace(year=_AT.year + 1),
    )
    effect = ActivationEffect(
        placement=OWNERS_SCORE,
        home=RecordHome.owners(),
        id="effect:ask",
        activation_id="act-asker",
        round="round:ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:ask",
        claimed_at=_AT,
        request=request.id,
    )
    await hub.plans.write_approval_request(request, effect, match=None)
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=_AT, person=OWNER_PERSON_ID, level=tapped_at
    )
    await hub.plans.answer_approval_request(request.id, ApprovalRequestState.APPROVED, tap)
    return _sends(
        RoundToAuthorize(
            activation_id="act-1",
            round=PlanningRound(
                id="round:1",
                recorded_at=_AT,
                calls=(ProposedCall(call_id="run-1", name="run_approved", arguments={}),),
                notes="kept",
                notes_marked=True,
            ),
            working=WorkingRecord(),
            calls=(
                CallToAuthorize(
                    ProposedCall(call_id="run-1", name=str(ask["tool"]), arguments={}),
                    ticket=str(request.id),
                ),
            ),
            input_place=_APPROVALS,
            tickets=frozenset({str(request.id)}),
            check_for=_NO_ONE,
            say_check=facts,
        )
    )


async def test_the_second_card_comes_on_the_first_cards_ticket() -> None:
    """ADR-0392 §2:5, §3:7: in a searched work the owner's grant that asks, at normal, falls
    short, so the request is the first card; the owner's tap at normal is the yes the
    grant that asks needs, so its ticket's call runs, checked for the tapper alone at the
    tap's level, whatever the approval's work reads (§2:1)."""
    hub = _Hub()
    await hub.grant("book", Sureness.NORMAL, how=GrantHow.WITH_APPROVAL)
    given = await _ticketed(hub, _ASK_BOOK, tapped_at=Sureness.NORMAL, facts=_FORWARD)
    decided = await hub.authorize(given)
    assert _said(decided) == [("run-1", Verdict.ALLOWED, None)]
    (verdict,) = decided.verdicts
    tapper = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)
    assert _runs(verdict.check) == [(tapper, CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL)]


async def test_a_ticket_tapped_below_its_bar_is_not_done_as_built() -> None:
    """ADR-0367 §5:4: a tap given less surely than the grant's bar answers nothing."""
    hub = _Hub()
    await hub.grant("book", Sureness.NORMAL)
    given = await _ticketed(hub, _ASK_BOOK, tapped_at=Sureness.WEAK, facts=_OWN_WORDS)
    decided = await hub.authorize(given)
    assert _said(decided) == [("run-1", Verdict.NOT_DONE, authorizer._TAPPED_SHORT)]


# --- replies, and the round's own message (§6, §3:6) -------------------------------------------


@pytest.mark.parametrize("handed", ["input_place", "taken_places", "input_places"])
async def test_a_reply_is_a_reply_into_each_place_its_inputs_came_from_as_handed(
    handed: str,
) -> None:
    """§6:3: each place the built exemption kept a ``text`` outside the check for is a
    reply's, whichever field hands it in, alone."""
    given = _messages(place=_CHAT, input_place=_LINE, check_for=_NO_ONE, say_check=_FORWARD)
    fields: dict[str, Any] = {"input_place": None, "taken_places": (), "input_places": ()}
    fields[handed] = _CHAT if handed == "input_place" else (_CHAT,)
    decided = await _Hub().authorize(replace(given, **fields))
    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (True, None)


async def test_a_forwards_reply_is_checked_under_the_reply_line_and_sent() -> None:
    """§6:3, §6:4: no message stays outside the check; the chat's reply line, at none,
    covers the owner and a stranger alike."""
    decided = await _Hub().authorize(_messages(place=_CHAT, check_for=_NO_ONE, say_check=_FORWARD))
    assert decided.message is not None
    assert decided.message.allowed
    (text,) = decided.call_messages
    assert text.allowed
    assert _runs(text.check) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_NO_LINE),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]


async def test_a_limit_on_text_stops_a_reply_and_the_rounds_own_message() -> None:
    """§6:3, ADR-0379 §2:2: a limit still covers a reply."""
    hub = _Hub()
    await hub.limit("send_text", who=ANYONE_GROUP_ID)
    given = _messages(place=_CHAT, check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS)
    decided = await hub.authorize(given)
    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (False, authorizer._LIMITED)
    assert decided.message.check is None
    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (False, authorizer._LIMITED)


async def test_a_message_that_needs_a_yes_is_not_sent_saying_why() -> None:
    """§3:6: into the line's chat, no input's place, a forward's work falls short: the
    round's own message is never asked about; a ``send_text`` needs the person, as any call
    does, to be asked on a card (ADR-0408 §2:1)."""
    given = _messages(place=_LINE, check_for=_NO_ONE, say_check=_FORWARD)
    decided = await _Hub().authorize(replace(given, card_places=frozenset({_LINE})))
    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (
        False,
        authorizer._MESSAGE_NOT_ASKED,
    )
    (text,) = decided.call_messages
    assert (text.allowed, text.needs_you, text.reason) == (
        False,
        True,
        authorizer._NOT_SURE_ENOUGH,
    )


async def test_an_approvals_message_where_the_request_was_asked_is_a_reply() -> None:
    """§6:6, §6:5: a reply in a work with no authority, checked for a member of anyone at
    none, which the chat's reply line covers."""
    given = _messages(
        place=_CHAT,
        input_place=_APPROVALS,
        check_for=_NO_ONE,
        asked_from=AskedFrom(places=(_CHAT,), read=True),
        say_check=_NO_AUTHORITY,
    )
    # An approval's work keeps a place list (ADR-0361 §6:7), which the asking place is on.
    decided = await _Hub().authorize(replace(given, places=(_CHAT,)))
    assert decided.message is not None
    assert decided.message.allowed
    (text,) = decided.call_messages
    assert text.allowed
    assert _runs(text.check) == [(CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE)]


async def test_a_message_of_a_work_with_no_authority_that_is_no_reply_is_not_sent() -> None:
    """§6:5, ADR-0368 §7:5: checked for no one, it holds no grant."""
    given = _messages(
        place=_CHAT, input_place=_SCHEDULE, check_for=_NO_ONE, say_check=_NO_AUTHORITY
    )
    decided = await _Hub().authorize(replace(given, shown_places=(_CHAT,)))
    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (False, authorizer._NOT_GRANTED)
    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (False, authorizer._NOT_GRANTED)


async def test_where_the_request_was_asked_could_not_be_read_says_so() -> None:
    """ADR-0382 §4:4: no place is a reply, so a text the list allows is not done, saying
    why, as built."""
    given = _messages(
        place=_CHAT,
        input_place=_APPROVALS,
        own=False,
        check_for=_NO_ONE,
        asked_from=AskedFrom(places=(), read=False),
        say_check=_NO_AUTHORITY,
    )
    decided = await _Hub().authorize(replace(given, places=(_CHAT,)))
    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (False, authorizer._ASKED_UNREAD)


# --- the call a request asks about, and its own check ------------------------------------------


@pytest.mark.parametrize(
    ("ask", "asked"),
    [
        pytest.param(_ASK_LOOKUP, True, id="allowed"),
        pytest.param(_ASK_EMAIL, True, id="carded"),
        pytest.param(_ASK_BOOK, False, id="not_done"),
    ],
)
async def test_the_call_a_request_asks_about_is_checked_at_the_level_of_context(
    ask: Mapping[str, Any], asked: bool
) -> None:
    """Point b: allowed or carded at weak, the request is written; not done, it is not."""
    decided = await _Hub().authorize(_asking(ask, check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED))
    if asked:
        assert _said(decided) == [("ask-1", Verdict.ALLOWED, None)]
        assert [one.requested is not None for one in decided.allowed] == [True]
    else:
        assert _said(decided) == [
            ("ask-1", Verdict.NOT_DONE, authorizer._not_asked(authorizer._NOT_GRANTED))
        ]
        assert decided.allowed == ()


async def test_request_approvals_own_check_runs_at_the_level_of_context() -> None:
    """§2:2 for ``request_approval``'s own check: a limit for the owner refuses it."""
    hub = _Hub()
    await hub.limit("request_approval")
    decided = await hub.authorize(_asking(_ASK_LOOKUP, check_for=_NO_ONE, say_check=_SEARCHED))
    assert _said(decided) == [("ask-1", Verdict.NOT_DONE, authorizer._LIMITED)]
    (verdict,) = decided.verdicts
    assert _runs(verdict.check) == [(_OWNER_AT_WEAK, CheckOutcomeKind.NOT_DONE_LIMIT)]


async def test_anyones_voice_may_ask_the_works_person_for_a_yes() -> None:
    """ADR-0407 §8:1, §8:2: ``request_approval``'s default grant is to anyone at none, so in
    a forward's work its own check allows it for the owner and for anyone, and the email it
    asks about, which anyone's voice falls short of, is asked: the request is written."""
    decided = await _Hub().authorize(_asking(_ASK_EMAIL, check_for=_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("ask-1", Verdict.ALLOWED, None)]
    (verdict,) = decided.verdicts
    assert _runs(verdict.check) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_NO_LINE),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]
    assert [one.requested is not None for one in decided.allowed] == [True]


async def test_in_a_work_that_is_no_persons_request_approval_asks_no_one() -> None:
    """ADR-0407 §3:4, ADR-0368 §7:4: an unknown sender's work may make the call, but a send
    it asks about needs a card no one can be asked, so no request is written."""
    given = _asking(_ASK_EMAIL, check_for=_ANYONE, person=None, say_check=_UNIDENTIFIED)
    decided = await _Hub().authorize(given)
    ((call, verdict, _),) = _said(decided)
    assert (call, verdict) == ("ask-1", Verdict.NOT_DONE)
    assert decided.allowed == ()


# --- a round that holds no say and level, and a stage with no line store -----------------------


async def test_a_round_handed_nothing_it_reads_fails_closed() -> None:
    """Point 5: every call not done, its check recorded as failed, and no message sent."""
    calls = _calls("lookup", "send_email", check_for=_OWNER_AT_NORMAL, say_check=None)
    decided = await _Hub().authorize(calls)
    assert _said(decided) == [
        ("c1", Verdict.NOT_DONE, authorizer._CHECK_FAILED),
        ("c2", Verdict.NOT_DONE, authorizer._CHECK_FAILED),
    ]
    assert [one.check for one in decided.verdicts] == [CallCheck(kind=CallCheckKind.FAILED)] * 2
    assert decided.allowed == ()
    messages = await _Hub().authorize(
        _messages(place=_CHAT, check_for=_OWNER_AT_NORMAL, say_check=None)
    )
    assert messages.message is not None
    assert (messages.message.allowed, messages.message.reason) == (False, authorizer._CHECK_FAILED)
    assert [(one.allowed, one.reason) for one in messages.call_messages] == [
        (False, authorizer._CHECK_FAILED)
    ]


async def test_a_stage_handed_no_line_store_fails_closed() -> None:
    """Deciding, no line store is the check not having run: not done, never allowed."""
    decided = await _Hub(lines=False).authorize(
        _calls("lookup", check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS)
    )
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._CHECK_UNREAD)]


async def test_a_ticket_on_a_stage_handed_no_line_store_fails_closed() -> None:
    """A ticket's call is still checked for its tapper (§2:1): with no line store, deciding,
    the check has not run, so a tap below the grant's bar runs nothing either way."""
    asker = _Hub()
    await asker.grant("book", Sureness.NORMAL)
    hub = _Hub(lines=False)
    given = await _ticketed(hub, _ASK_BOOK, tapped_at=Sureness.WEAK, facts=_OWN_WORDS, asker=asker)
    decided = await hub.authorize(given)
    assert _said(decided) == [("run-1", Verdict.NOT_DONE, authorizer._CHECK_UNREAD)]
    assert [one.check for one in decided.verdicts] == [CallCheck(kind=CallCheckKind.LINES_UNREAD)]
    assert decided.allowed == ()


# --- every path a call that leaves the hub takes (ADR-0398 §2:2, §2:3) -------------------------


def _outside(*calls: ProposedCall, **facts: Any) -> RoundToAuthorize:
    """A round in an activation that has read outside content: its own notes are marked."""
    return _sends(_round(*calls, notes_marked=True), **facts)


def _asked_check(sink: FakeDiagnosticSink) -> list[str]:
    (entry,) = sink.of(DiagnosticSource.AUTHORIZING, DiagnosticKind.RETURNED)
    (call,) = entry.model_dump(mode="json")["body"]["calls"]
    return [one["verdict"] for one in call["checks"] if one["check"] == "asked_check"]


async def test_every_path_a_call_that_leaves_the_hub_takes_is_checked_at_its_level() -> None:
    """ADR-0398 §2:2: a plain call, the call a request asks about, a ticket's call and a
    round with no say, each in a work that read outside content, on the hold's path (no
    binder) and the floor's (bound): each checked at the level of its work's context, or
    for a ticket its tapper's at the tap's (ADR-0397 §2:1), or not done; the stand-in's
    hold is gone, so none comes back held for what the activation read (§2:3)."""
    for bound in (False, True):
        # A plain call: the search runs at weak; the email takes the first card at weak,
        # though the round's built subject says normal.
        hub = _Hub(bound=bound)
        plain = await hub.authorize(
            _outside(
                _search(),
                _call("c2", "send_email", **_email_values()),
                check_for=_OWNER_AT_NORMAL,
                say_check=_SEARCHED,
            )
        )
        assert [(one.verdict, one.reason) for one in plain.verdicts] == [
            (Verdict.ALLOWED, None),
            (Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
        ]
        assert [_runs(one.check)[0][0] for one in plain.verdicts] == [_OWNER_AT_WEAK] * 2

        # The call a request asks about: the owner's grant at normal falls short at weak.
        sink = FakeDiagnosticSink()
        hub = _Hub(bound=bound, diagnostics=sink)
        await hub.grant("book", Sureness.NORMAL)
        ask = ProposedCall(
            call_id="ask-1", name="request_approval", arguments={"call": _ASK_BOOK, "why": "Asked."}
        )
        with diagnosed_activation(_DIAGNOSED, clock=_diagnosed_clock):
            asked = await hub.authorize(
                _outside(ask, check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
            )
        assert _said(asked) == [("ask-1", Verdict.ALLOWED, None)]
        assert _asked_check(sink) == [CheckOutcomeKind.NEEDS_YES_SHORTFALL.value]

        # A ticket's call: its tapper at the tap's level, whatever the work reads.
        hub = _Hub(bound=bound)
        given = await _ticketed(
            hub,
            {"tool": "lookup", "arguments": {"q": "x"}},
            tapped_at=Sureness.WEAK,
            facts=_FORWARD,
        )
        ticket = await hub.authorize(given)
        assert _said(ticket) == [("run-1", Verdict.ALLOWED, None)]
        assert _runs(ticket.verdicts[0].check) == [
            (_OWNER_AT_WEAK, CheckOutcomeKind.ALLOWED_ON_NO_LINE)
        ]

        # A round with no say: not done, never run.
        none = await _Hub(bound=bound).authorize(
            _outside(_search(), check_for=_OWNER_AT_NORMAL, say_check=None)
        )
        assert _said(none) == [("c1", Verdict.NOT_DONE, authorizer._CHECK_FAILED)]

        for decided in (plain, asked, ticket, none):
            assert decided.read_outside_content
            assert all(one.reason != authorizer._STAND_IN for one in decided.verdicts)


@pytest.mark.parametrize(
    ("bar", "said"),
    [
        pytest.param(Sureness.WEAK, (Verdict.ALLOWED, None), id="the bar the work reaches"),
        pytest.param(Sureness.NORMAL, (Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH), id="a bar above it"),
    ],
)
async def test_a_bound_call_over_outside_content_is_held_by_the_check_and_not_the_floor(
    bar: Sureness, said: tuple[Verdict, str | None]
) -> None:
    """ADR-0398 §2:3, §2:4, with the shipped policy: the lineage floor has left it.

    A booking the owner granted, bound, in a work that read outside content at weak: low
    risk, recoverable, disclosing nothing at a known cost, so the shipped policy's every
    other rule allows it, and its binding carries the fact (§2:5). The policy reads the
    fact no more and allows it. What holds it is the check for everyone in the say at the
    level of the work's context (ADR-0397 §2:1, §2:5): it runs where the grant's bar is the
    work's weak, and takes the check's first card where the bar is above it. Before the
    floor left, the policy asked of both.
    """
    hub = _Hub(policy=ThresholdActionPolicy())
    binder = hub.stage._binder
    assert isinstance(binder, FakeEgressBinder)
    binder.register_egress(_BOOK, reference="conn-b", identity="bookings")
    await hub.grant("book", bar)

    decided = await hub.authorize(
        _outside(_call("c1", "book", q="a table"), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    )

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == said
    assert decided.read_outside_content
    recorded = await hub.trail.get(str(verdict.decision_id))
    assert recorded is not None
    assert isinstance(recorded.egress_binding, EgressBinding)
    assert recorded.egress_binding.planned_with_external_content is True
    assert recorded.ruling.outcome is PermissionOutcome.ALLOW


async def test_counting_the_same_round_the_hold_still_holds() -> None:
    """ADR-0398 §2:1, §6:2: nothing changes for a hub whose mode counts."""
    owner_at_weak = CheckSubject(runs=(_OWNER_AT_WEAK,))
    given = _outside(_search(), check_for=owner_at_weak, say_check=_SEARCHED)
    decided = await _Hub(deciding=False, bound=False).authorize(given)
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, authorizer._STAND_IN)]


# --- the counts stop where the check decides ---------------------------------------------------


class _FloorAlone(_Allowing):
    """A policy whose one ground is the lineage floor (ADR-0181 §5:2)."""

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        binding = request.egress_binding
        if binding is not None and binding.planned_with_external_content:
            return PermissionRuling(outcome=PermissionOutcome.CONFIRM, reason="the floor")
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")


@pytest.mark.parametrize("bound", [False, True])
async def test_deciding_writes_neither_count(bound: bool) -> None:
    """ADR-0397 §7:3, ADR-0398 §6:4: each count is written only while the mode counts; the
    same rounds counting write both."""
    rounds = (
        _outside(_search(), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED),
        _calls("lookup", check_for=_NO_ONE, say_check=_FORWARD),
        _messages(place=_LINE, check_for=_NO_ONE, say_check=_FORWARD),
    )
    for deciding, expected in ((False, True), (True, False)):
        hub = _Hub(deciding=deciding, bound=bound, policy=_FloorAlone())
        with capture_logs() as logs:
            for given in rounds:
                await hub.authorize(given)
        events = _events(logs)
        assert (SAY_CHECK_COUNTED in events) is expected
        assert (STAND_IN_COUNTED in events) is expected
