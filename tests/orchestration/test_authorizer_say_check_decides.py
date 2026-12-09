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

import contextlib
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from say_support import (
    _ANYONE,
    _APPROVALS,
    _BOOK,
    _BOOK_KIND,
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
    _STARTING,
    _TASK_WITH_A_STRANGER,
    _UNIDENTIFIED,
    _calls,
    _messages,
    _read,
)
from sight_support import SIGHT, holder
from structlog.testing import capture_logs
from test_authorizer import _AT, _DIAGNOSED, _call, _diagnosed_clock, _episode, _Ids, _now, _round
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
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    AuthorityCheck,
    CallKind,
    CheckedFor,
    CheckOutcomeKind,
    CheckVerdict,
    DiagnosticKind,
    DiagnosticSource,
    EgressBinding,
    PeopleSet,
    PermissionOutcome,
    PermissionRuling,
    PlanningRound,
    ProposedCall,
    RecordHome,
    Say,
    StartingTable,
    Sureness,
    Unknown,
    Viewers,
    VoiceOutcome,
    converted_score,
    reach_score,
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
from ai_assistant.orchestration.say_check import SayCheckMode, WouldCarry
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.permissions.policy import ThresholdActionPolicy
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeAuditTrail,
    FakeDiagnosticSink,
    FakeEgressBinder,
    FakeMemoryStore,
    FakePermissionTableStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.parties import tap_read_as
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps
from ai_assistant.tools.send_email import EMAIL
from ai_assistant.tools.web_search import ORIGIN_ARGUMENT, QUERY_ARGUMENT, WEB_SEARCH

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ai_assistant.core.protocols import ActionPolicy
    from ai_assistant.core.types import ActionRequest, RequestedCall

pytestmark = pytest.mark.anyio

_NOT_SURE_ENOUGH: Final = authorizer._NOT_SURE_ENOUGH
_ASK_BOOK: Final[dict[str, Any]] = {"tool": "book", "arguments": {"q": "a table"}}
_OWNER_AT_WEAK: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK)
_OWNER_AT_NORMAL_RUN: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)

#: The tables a hub here starts with: the say check's, and a search with a cost entered,
#: so its table is anyone (ADR-0418 §3:15).
_HUBS_STARTING: Final = (
    *_STARTING,
    StartingTable(
        kind=CallKind(capability="search_web", name="any"),
        default_threshold=Sureness.WEAK,
        unknown_may=True,
        audience=Viewers.no_one(),
    ),
)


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
        tables: bool = True,
        send_check: SendCheckMode = SendCheckMode.COUNT,
        diagnostics: FakeDiagnosticSink | None = None,
    ) -> None:
        self.tables = FakePermissionTableStore(now=_now)
        binder: FakeEgressBinder | None = None
        if bound:
            binder = FakeEgressBinder()
            binder.register_egress(EMAIL, reference="conn-a", identity="me@example.invalid")
            binder.register_egress(WEB_SEARCH, reference="conn-s", identity="search")
        self.memory = FakeMemoryStore(now=_now)
        self.plans = FakePlanStore()
        self.trail = FakeAuditTrail(now=_now, tables=self.tables)
        self.stage = AuthorizingStage(
            stores=holder(stories=FakeStoryStore(now=_now), memory=self.memory, plans=self.plans),
            registry=FakeToolRegistry((_LOOKUP, _BOOK, EMAIL, WEB_SEARCH, REQUEST_APPROVAL)),
            policy=_Allowing() if policy is None else policy,
            trail=self.trail,
            binder=binder,
            tables=self.tables if tables else None,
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
        await self.tables.write_starting_tables(_HUBS_STARTING)
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)

    async def own_row(self, kind: CallKind, at: Sureness) -> str:
        """The owner's own row on ``kind`` at ``at``; its identifier."""
        await self.tables.write_starting_tables(_HUBS_STARTING)
        added = await self.tables.add_row(kind, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
        (row,) = added.made
        if row.threshold is at:
            return row.id
        changed = await self.tables.set_threshold(kind, OWNER_PERSON_ID, at, by=OWNER_PERSON_ID)
        (made,) = changed.made
        return made.id

    async def no_rows(self, kind: CallKind) -> None:
        """Take every row of ``kind`` away, so nobody may make its calls (ADR-0415 §3:5)."""
        await self.tables.write_starting_tables(_HUBS_STARTING)
        await self.tables.set_default_rows(kind, None, unknown_may=False, by=OWNER_PERSON_ID)


def _said(decided: RoundAuthorization) -> list[tuple[str, Verdict, str | None]]:
    return [(one.call_id, one.verdict, one.reason) for one in decided.verdicts]


#: ADR-0418 §6's note: each voice outcome as the built outcome it reads as of rows.
_BUILT_AS: Final = {
    VoiceOutcome.ALLOWED_ON_NO_ROW: CheckOutcomeKind.ALLOWED_ON_NO_LINE,
    VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW: CheckOutcomeKind.ALLOWED_ON_MADE_GRANT,
    VoiceOutcome.SHORT_BY_SURENESS: CheckOutcomeKind.NEEDS_YES_SHORTFALL,
    VoiceOutcome.SHORT_BY_SPEAKER: CheckOutcomeKind.NOT_DONE_NO_GRANT,
}


def _runs(check: AuthorityCheck | None) -> list[tuple[CheckedFor, CheckOutcomeKind]]:
    """Each voice ADR-0418 §6's check recorded, read as the run of the built check it
    replaces: a person at their sureness, Unknown as anyone, and each outcome as ADR-0379
    §3:1's it reads as (§6's note). The voices are in the requesters' one order."""
    assert check is not None
    return [
        (
            CheckedFor.anyone()
            if isinstance(one.speaker, Unknown) or one.sureness is None
            else CheckedFor.for_person(one.speaker, one.sureness),
            _BUILT_AS[one.outcome],
        )
        for one in check.voices
    ]


def _events(logs: Sequence[Mapping[str, Any]]) -> list[str]:
    return [
        str(one["event"])
        for one in logs
        if one["event"] in {"say_check_counted", "stand_in_counted"}
    ]


def _search() -> ProposedCall:
    return _call(
        "c1", "search_web", **{ORIGIN_ARGUMENT: "https://search.example", QUERY_ARGUMENT: "trains"}
    )


# --- §2's table, row by row ------------------------------------------------------------------


_AS_TODAY: Final = (
    pytest.param(
        _calls("lookup", "send_email", "book", **_OWNER_AT_NORMAL, say_check=_OWN_WORDS),
        id="calls",
    ),
    pytest.param(_asking(_ASK_EMAIL, **_OWNER_AT_NORMAL, say_check=_OWN_WORDS), id="ask"),
    pytest.param(_messages(place=_CHAT, **_OWNER_AT_NORMAL, say_check=_OWN_WORDS), id="reply"),
    pytest.param(
        _messages(place=_LINE, **_OWNER_AT_NORMAL, say_check=_OWN_WORDS),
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
            await hub.own_row(_BOOK_KIND, Sureness.WEAK)
    decided = await deciding.authorize(given)
    before = await counting.authorize(given)
    assert decided.verdicts == before.verdicts
    assert decided.allowed == before.allowed
    assert decided.message == before.message
    assert decided.call_messages == before.call_messages
    assert await deciding.trail.export() == await counting.trail.export()


async def test_after_a_search_a_look_up_runs_and_an_email_takes_the_first_card() -> None:
    """Row 2 (OUT-02, OUT-03): checked for the owner at weak, the level of the work's
    context, whatever sureness the round's built subject says."""
    given = _calls("lookup", "send_email", **_OWNER_AT_NORMAL, say_check=_SEARCHED)
    decided = await _Hub().authorize(given)
    assert _said(decided) == [
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
    ]
    lookup, email = decided.verdicts
    assert _runs(lookup.authority) == [(_OWNER_AT_WEAK, CheckOutcomeKind.ALLOWED_ON_NO_LINE)]
    assert _runs(email.authority) == [(_OWNER_AT_WEAK, CheckOutcomeKind.NEEDS_YES_SHORTFALL)]


async def test_a_forward_looks_up_and_takes_the_first_card_for_a_write() -> None:
    """ADR-0407 §15's forward in the owner's chat: the owner at normal and anyone at none.
    A look-up runs for both; a booking only the owner's grant covers falls short for anyone's
    voice alone, and one first card asks the owner (§3:4), where built the check ran for no
    one."""
    hub = _Hub()
    await hub.own_row(_BOOK_KIND, Sureness.WEAK)
    decided = await hub.authorize(_calls("lookup", "book", **_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
    ]
    lookup, book = decided.verdicts
    assert _runs(lookup.authority) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_NO_LINE),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]
    assert _runs(book.authority) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_MADE_GRANT),
        (CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT),
    ]


async def test_a_forward_asks_the_first_card_for_an_email() -> None:
    """ADR-0407 §15: a send is a person's (§8:3, §8:4); the owner at normal falls short of
    the email's confirmed row, anyone's voice reads no row, Unknown may not (ADR-0418
    §10:2), and one first card asks the owner."""
    decided = await _Hub().authorize(_calls("send_email", **_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    (email,) = decided.verdicts
    assert _runs(email.authority) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.NEEDS_YES_SHORTFALL),
        (CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT),
    ]


async def test_a_forwards_call_its_author_holds_no_grant_for_is_not_done() -> None:
    """§2:5's first limb: no grant for the owner, whose authority it carries, asks no one."""
    decided = await _Hub().authorize(_calls("book", **_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._NOT_GRANTED)]


async def test_an_unidentified_senders_work_looks_up_and_asks_no_one_for_a_send() -> None:
    """Row 4, ADR-0407 §15's unknown sender: a member of anyone alone, read as Unknown. A
    look-up runs, Unknown may; a send is not done, Unknown reading no row on it (ADR-0418
    §10:2)."""
    given = _calls("lookup", "send_email", **_ANYONE, person=None, say_check=_UNIDENTIFIED)
    decided = await _Hub().authorize(given)
    assert _said(decided) == [
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NOT_DONE, authorizer._NOT_GRANTED),
    ]
    lookup, email = decided.verdicts
    assert _runs(lookup.authority) == [(CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE)]
    assert _runs(email.authority) == [(CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT)]
    built = (await _Hub(deciding=False).authorize(given)).verdicts
    assert [one.authority for one in decided.verdicts] == [one.authority for one in built]


async def test_a_task_whose_say_holds_a_stranger_asks_its_author_on_the_first_card() -> None:
    """Row 5: its author at its level, and anyone at none (ADR-0407 §3:3); the booking only
    the owner's grant covers falls short for the stranger, so its author is asked."""
    hub = _Hub()
    await hub.own_row(_BOOK_KIND, Sureness.WEAK)
    given = _calls("book", **_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)
    decided = await hub.authorize(given)
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    (verdict,) = decided.verdicts
    owner = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)
    assert _runs(verdict.authority) == [
        (owner, CheckOutcomeKind.ALLOWED_ON_MADE_GRANT),
        (CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT),
    ]


# --- §2:5's limbs, in order, and §2:6 ---------------------------------------------------------


async def test_a_kind_with_no_rows_refuses_before_any_card() -> None:
    """§2:5's first limb before the first card: no row for the owner, whose authority the
    work carries, and a forward's look-up would otherwise take one (ADR-0415 §3:5)."""
    hub = _Hub()
    await hub.no_rows(CallKind(capability="lookup", name="any"))
    decided = await hub.authorize(_calls("lookup", **_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._NOT_GRANTED)]


async def test_a_ruling_names_the_row_the_one_run_rests_on_and_anyones_names_none() -> None:
    """§2:6 as ADR-0406 §4:3 amends it, read of rows (ADR-0418 §6:14): run for the owner
    alone, the ruling rests on their own row; and, from lane Q2c, with a stranger's voice
    beside, both allowed, on the same row (ADR-0418 §6:14)."""
    hub = _Hub()
    made = await hub.own_row(_BOOK_KIND, Sureness.WEAK)
    alone = await hub.authorize(_calls("book", **_NO_ONE, say_check=_SEARCHED))
    assert [one.call.request.rests_on for one in alone.allowed] == [made]
    await hub.tables.set_default_rows(
        _BOOK_KIND, Sureness.WEAK, unknown_may=True, by=OWNER_PERSON_ID
    )
    both = await hub.authorize(_calls("book", **_NO_ONE, say_check=_TASK_WITH_A_STRANGER))
    assert _said(both) == [("c1", Verdict.ALLOWED, None)]
    # ADR-0418 §6:14: a several-voice work rests on the earliest made speaker's row any of
    # its voices is allowed on, the owner's; on ``main`` it named what the run for anyone's
    # voice rested on, none (ADR-0441 §12's bullet on ``rests_on``: no verdict moves).
    assert [one.call.request.rests_on for one in both.allowed] == [made]


async def test_a_strangers_work_is_checked_for_anyone_alone_the_owners_row_binding_not() -> None:
    """ADR-0406 §4:1, §5:1, §7's third row, through the stage: a work carrying an
    unidentified sender's authority and no person's, the owner's words in its voices, is
    checked for Unknown's voice and, from lane Q2c, the owner's voice its score holds too
    (ADR-0418 §6:2): on ``main`` it was checked once, for anyone at none (ADR-0406 §4:1). A
    call whose kind lets Unknown, and the owner at normal, is allowed on no row; one whose
    owner's own row asks ``confirmed`` now falls short for the owner's voice and, no person
    requester being there to ask, is refused (ADR-0441 §12's row on a work Unknown alone
    requests whose score holds a person's stamp below that person's row: only lowers; on
    ``main`` allowed). A call only the owner's own row lets is not done, and no one is
    asked. §12's fifth row names an informational event's work; it is read as covering any
    work Unknown alone requests whose score holds a person's stamp below a row that person
    has, as this one, the coordinator's ruling accepting the reading: the same clause,
    ADR-0418 §6:2, decides both, and it only lowers."""
    keeping_the_owners = _read(
        say=Say.owner_with_a_stranger(),
        level=Sureness.NORMAL,
        carries=WouldCarry(unidentified=True),
        sureness=Sureness.NONE,
    )
    hub = _Hub()
    await hub.own_row(_BOOK_KIND, Sureness.CONFIRMED)
    await hub.tables.set_default_rows(
        _BOOK_KIND, Sureness.WEAK, unknown_may=True, by=OWNER_PERSON_ID
    )
    owners = _Hub()
    await owners.own_row(_BOOK_KIND, Sureness.WEAK)

    decided = await hub.authorize(
        _calls("book", "lookup", **_ANYONE, person=None, say_check=keeping_the_owners)
    )
    refused = await owners.authorize(
        _calls("book", **_ANYONE, person=None, say_check=keeping_the_owners)
    )

    assert _said(decided) == [
        ("c1", Verdict.NOT_DONE, authorizer._NO_ONE_ASKED),
        ("c2", Verdict.ALLOWED, None),
    ]
    booking, lookup = decided.verdicts
    assert _runs(booking.authority) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.NEEDS_YES_SHORTFALL),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]
    assert _runs(lookup.authority) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_NO_LINE),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]
    assert [one.call.request.rests_on for one in decided.allowed] == [None]
    assert _said(refused) == [("c1", Verdict.NOT_DONE, authorizer._NOT_GRANTED)]
    ((refusal,),) = [[one.authority for one in refused.verdicts]]
    assert _runs(refusal) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_MADE_GRANT),
        (CheckedFor.anyone(), CheckOutcomeKind.NOT_DONE_NO_GRANT),
    ]


# --- the first card joined with the mark's yes and the floor (§3:5) ----------------------------


async def test_a_first_card_that_also_needs_the_marks_yes_is_one_request() -> None:
    """§3:5, ADR-0396 §4:4: the email comes back once under the check's reason; asked, its
    one card asks for the mark's yes too and is posted on the line."""
    hub = _Hub(send_check=SendCheckMode.DECIDE)
    decided = await hub.authorize(_calls("send_email", **_NO_ONE, say_check=_SEARCHED))
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    asked = await hub.authorize(_asking(_ASK_EMAIL, **_NO_ONE, say_check=_SEARCHED))
    assert _said(asked) == [("ask-1", Verdict.ALLOWED, None)]
    (request,) = asked.allowed
    assert request.requested is not None
    assert request.off_the_line is False


async def test_a_first_card_on_an_email_is_ruled_allowed_by_the_shipped_policy() -> None:
    """ADR-0418 §6:17, §6:19: the disclosure floor fires on no request, so the shipped policy
    allows the email and the check's shortfall alone asks; one request carries it."""
    hub = _Hub(policy=ThresholdActionPolicy())
    decided = await hub.authorize(_calls("send_email", **_NO_ONE, say_check=_SEARCHED))
    assert _said(decided) == [("c1", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)]
    (decision,) = await hub.trail.export()
    assert decision.ruling.outcome is PermissionOutcome.ALLOW
    asked = await hub.authorize(_asking(_ASK_EMAIL, **_NO_ONE, say_check=_SEARCHED))
    assert [one.requested is not None for one in asked.allowed] == [True]


# --- a ticket's call, and the second card on the first's ticket --------------------------------


async def _ticketed(
    hub: _Hub,
    ask: Mapping[str, Any],
    *,
    tapped_at: Sureness,
    facts: dict[str, Any],
    asker: _Hub | None = None,
) -> RoundToAuthorize:
    """A request asked in a searched work, by ``asker`` where one is named, its card tapped
    by the owner at ``tapped_at``, and the approval's round running its ticket on ``hub``,
    in a work reading ``facts``."""
    asking_hub = hub if asker is None else asker
    asked = await asking_hub.authorize(_asking(ask, **_NO_ONE, say_check=_SEARCHED))
    (asking,) = asked.allowed
    requested: RequestedCall | None = asking.requested
    assert requested is not None
    request = ApprovalRequest(
        id="approval:1",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-asker",
        round="round:ask",
        call=requested,
        why="You asked me to book.",
        written_at=_AT,
        expires_at=_AT.replace(year=_AT.year + 1),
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
    tap = tap_read_as(
        ApprovalGiver.USER_TAP_ON_HUB_PANEL, _AT, person=OWNER_PERSON_ID, level=tapped_at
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
                score=reach_score(None),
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
            **facts,
        )
    )


async def test_a_ticket_tapped_below_normal_runs_on_its_confirmer_at_confirmed() -> None:
    """ADR-0418 §6:9, §7:4: a ticket's call is checked for its confirmer at ``confirmed``,
    whatever row its call meets; the tap's own sureness is §7:3's, read where the answer
    lands, and no surface settles a request on a tap below normal (ADR-0441 §12's bullet on
    a ticket's call). On ``main`` the built condition beside the check left a stored weak
    tap's call not done; such a tap reaches no ticket."""
    hub = _Hub()
    await hub.own_row(_BOOK_KIND, Sureness.WEAK)
    given = await _ticketed(hub, _ASK_BOOK, tapped_at=Sureness.WEAK, facts=_OWN_WORDS)
    decided = await hub.authorize(given)
    assert _said(decided) == [("run-1", Verdict.ALLOWED, None)]


# --- replies, and the round's own message (§6, §3:6) -------------------------------------------


@pytest.mark.parametrize("handed", ["input_place", "taken_places", "input_places"])
async def test_a_reply_is_a_reply_into_each_place_its_inputs_came_from_as_handed(
    handed: str,
) -> None:
    """§6:3: each place the built exemption kept a ``text`` outside the check for is a
    reply's, whichever field hands it in, alone."""
    given = _messages(place=_CHAT, input_place=_LINE, **_NO_ONE, say_check=_FORWARD)
    fields: dict[str, Any] = {"input_place": None, "taken_places": (), "input_places": ()}
    fields[handed] = _CHAT if handed == "input_place" else (_CHAT,)
    decided = await _Hub().authorize(replace(given, **fields))
    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (True, None)


async def test_a_forwards_reply_is_checked_under_the_reply_line_and_sent() -> None:
    """§6:3, §6:4: no message stays outside the check; the chat's reply line, at none,
    covers the owner and a stranger alike."""
    decided = await _Hub().authorize(_messages(place=_CHAT, **_NO_ONE, say_check=_FORWARD))
    assert decided.message is not None
    assert decided.message.allowed
    (text,) = decided.call_messages
    assert text.allowed
    assert _runs(text.authority) == [
        (_OWNER_AT_NORMAL_RUN, CheckOutcomeKind.ALLOWED_ON_NO_LINE),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]


async def test_a_reply_kind_with_no_rows_stops_a_reply_and_the_rounds_own_message() -> None:
    """§6:3, ADR-0418 §4:8: a reply is ``send_text``'s ``reply`` kind; with no rows, nobody
    may make it (ADR-0415 §3:5)."""
    hub = _Hub()
    await hub.no_rows(CallKind(capability="send_text", name="reply"))
    given = _messages(place=_CHAT, **_OWNER_AT_NORMAL, say_check=_OWN_WORDS)
    decided = await hub.authorize(given)
    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (False, authorizer._NOT_GRANTED)
    assert decided.message.authority is None
    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (False, authorizer._NOT_GRANTED)


async def test_a_message_that_needs_a_yes_is_not_sent_saying_why() -> None:
    """§3:6: into the line's chat, no input's place, its audience anyone, so ``to_contact``
    (ADR-0418 §4:8), where a forward's stranger reads no row: the round's own message is
    never asked about; a ``send_text`` needs the person, as any call does, to be asked on a
    card (ADR-0408 §2:1)."""
    given = _messages(place=_LINE, **_NO_ONE, say_check=_FORWARD, audience=PeopleSet.anyone())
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
        **_NO_ONE,
        asked_from=AskedFrom(places=(_CHAT,), read=True),
        say_check=_NO_AUTHORITY,
    )
    # An approval's work keeps a place list (ADR-0361 §6:7), which the asking place is on.
    decided = await _Hub().authorize(replace(given, places=(_CHAT,)))
    assert decided.message is not None
    assert decided.message.allowed
    (text,) = decided.call_messages
    assert text.allowed
    assert _runs(text.authority) == [(CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE)]


async def test_a_message_of_a_work_with_no_authority_that_is_no_reply_is_not_sent() -> None:
    """§6:5, ADR-0368 §7:5: a work carrying no one's authority, Unknown its requester from
    lane Q2c (ADR-0418 §10's note), its voice reading no row on the kind, holds no grant.
    On ``main`` it was checked for no one; with Unknown's row standing on the kind the check
    now passes it (ADR-0441 §12's row on Unknown requesters, test-only), so Unknown's row is
    taken off here."""
    hub = _Hub()
    await hub.tables.write_starting_tables(_HUBS_STARTING)
    for name in ("to_household", "to_contact", "to_place"):
        with contextlib.suppress(Exception):
            await hub.tables.set_default_rows(
                CallKind(capability="send_text", name=name),
                Sureness.NORMAL,
                unknown_may=False,
                by=OWNER_PERSON_ID,
            )
    given = _messages(place=_CHAT, input_place=_SCHEDULE, **_NO_ONE, say_check=_NO_AUTHORITY)
    decided = await hub.authorize(replace(given, shown_places=(_CHAT,)))
    assert decided.message is not None
    assert (decided.message.allowed, decided.message.reason) == (False, authorizer._NOT_GRANTED)
    (text,) = decided.call_messages
    assert (text.allowed, text.reason) == (False, authorizer._NOT_GRANTED)


async def test_where_the_request_was_asked_could_not_be_read_says_so() -> None:
    """ADR-0382 §4:4: no place is a reply, so a text the list allows is not done, saying
    why, as built, where Unknown, the requester of a work carrying no one's authority,
    reads no row on its kind (Unknown's row taken off here)."""
    hub = _Hub()
    await hub.tables.write_starting_tables(_HUBS_STARTING)
    for name in ("to_household", "to_contact", "to_place"):
        with contextlib.suppress(Exception):
            await hub.tables.set_default_rows(
                CallKind(capability="send_text", name=name),
                Sureness.NORMAL,
                unknown_may=False,
                by=OWNER_PERSON_ID,
            )
    given = _messages(
        place=_CHAT,
        input_place=_APPROVALS,
        own=False,
        **_NO_ONE,
        asked_from=AskedFrom(places=(), read=False),
        say_check=_NO_AUTHORITY,
    )
    decided = await hub.authorize(replace(given, places=(_CHAT,)))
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
    decided = await _Hub().authorize(_asking(ask, **_OWNER_AT_NORMAL, say_check=_SEARCHED))
    if asked:
        assert _said(decided) == [("ask-1", Verdict.ALLOWED, None)]
        assert [one.requested is not None for one in decided.allowed] == [True]
    else:
        assert _said(decided) == [
            ("ask-1", Verdict.NOT_DONE, authorizer._not_asked(authorizer._NOT_GRANTED))
        ]
        assert decided.allowed == ()


async def test_anyones_voice_may_ask_the_works_person_for_a_yes() -> None:
    """ADR-0407 §8:1, ADR-0418 §4:2: ``request_approval`` is never checked on its own
    kinds, so in a forward's work it is checked on none, and the email it asks about, which
    takes the first card, is asked: the request is written."""
    decided = await _Hub().authorize(_asking(_ASK_EMAIL, **_NO_ONE, say_check=_FORWARD))
    assert _said(decided) == [("ask-1", Verdict.ALLOWED, None)]
    (verdict,) = decided.verdicts
    assert verdict.authority is None
    assert [one.requested is not None for one in decided.allowed] == [True]


async def test_in_a_work_that_is_no_persons_request_approval_asks_no_one() -> None:
    """ADR-0407 §3:4, ADR-0368 §7:4: an unknown sender's work may make the call, but a send
    it asks about needs a card no one can be asked, so no request is written."""
    given = _asking(_ASK_EMAIL, **_ANYONE, person=None, say_check=_UNIDENTIFIED)
    decided = await _Hub().authorize(given)
    ((call, verdict, _),) = _said(decided)
    assert (call, verdict) == ("ask-1", Verdict.NOT_DONE)
    assert decided.allowed == ()


# --- a round that holds no say and level, and a stage with no line store -----------------------


async def test_a_round_handed_nothing_it_reads_fails_closed() -> None:
    """Point 5: every call not done, its check recorded as failed, and no message sent."""
    calls = _calls("lookup", "send_email", **_OWNER_AT_NORMAL, say_check=None)
    decided = await _Hub().authorize(calls)
    assert _said(decided) == [
        ("c1", Verdict.NOT_DONE, authorizer._CHECK_FAILED),
        ("c2", Verdict.NOT_DONE, authorizer._CHECK_FAILED),
    ]
    assert [one.authority for one in decided.verdicts] == [None, None]
    assert decided.allowed == ()
    messages = await _Hub().authorize(_messages(place=_CHAT, **_OWNER_AT_NORMAL, say_check=None))
    assert messages.message is not None
    assert (messages.message.allowed, messages.message.reason) == (False, authorizer._CHECK_FAILED)
    assert [(one.allowed, one.reason) for one in messages.call_messages] == [
        (False, authorizer._CHECK_FAILED)
    ]


async def test_a_stage_handed_no_table_store_fails_closed() -> None:
    """No table store is the check not having run: not done, never allowed (ADR-0441
    §8:1, the deciding limb, as ``main``'s deciding stage read it)."""
    decided = await _Hub(tables=False).authorize(
        _calls("lookup", **_OWNER_AT_NORMAL, say_check=_OWN_WORDS)
    )
    assert _said(decided) == [("c1", Verdict.NOT_DONE, authorizer._CHECK_UNREAD)]
    assert [one.authority for one in decided.verdicts] == [None]
    assert decided.allowed == ()


async def test_a_ticket_on_a_stage_handed_no_table_store_fails_closed() -> None:
    """A ticket's call is still checked, for its confirmer (ADR-0418 §6:9): with no table
    store the check has not run, so even a tap at normal runs nothing."""
    asker = _Hub()
    await asker.own_row(_BOOK_KIND, Sureness.NORMAL)
    hub = _Hub(tables=False)
    given = await _ticketed(
        hub, _ASK_BOOK, tapped_at=Sureness.NORMAL, facts=_OWN_WORDS, asker=asker
    )
    decided = await hub.authorize(given)
    assert _said(decided) == [("run-1", Verdict.NOT_DONE, authorizer._CHECK_UNREAD)]
    assert [one.authority for one in decided.verdicts] == [None]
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
                **_OWNER_AT_NORMAL,
                say_check=_SEARCHED,
            )
        )
        assert [(one.verdict, one.reason) for one in plain.verdicts] == [
            (Verdict.ALLOWED, None),
            (Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
        ]
        assert [_runs(one.authority)[0][0] for one in plain.verdicts] == [_OWNER_AT_WEAK] * 2

        # The call a request asks about: the owner's own row at normal falls short at weak.
        sink = FakeDiagnosticSink()
        hub = _Hub(bound=bound, diagnostics=sink)
        await hub.own_row(_BOOK_KIND, Sureness.NORMAL)
        ask = ProposedCall(
            call_id="ask-1", name="request_approval", arguments={"call": _ASK_BOOK, "why": "Asked."}
        )
        with diagnosed_activation(_DIAGNOSED, clock=_diagnosed_clock):
            asked = await hub.authorize(_outside(ask, **_OWNER_AT_NORMAL, say_check=_SEARCHED))
        assert _said(asked) == [("ask-1", Verdict.ALLOWED, None)]
        assert _asked_check(sink) == [CheckVerdict.ASKS.value]

        # A ticket's call: its confirmer at confirmed, whatever the work reads (ADR-0418
        # §6:9, §7:4).
        hub = _Hub(bound=bound)
        given = await _ticketed(
            hub,
            {"tool": "lookup", "arguments": {"q": "x"}},
            tapped_at=Sureness.NORMAL,
            facts=_FORWARD,
        )
        ticket = await hub.authorize(given)
        assert _said(ticket) == [("run-1", Verdict.ALLOWED, None)]
        made = ticket.verdicts[0].authority
        assert made is not None
        assert (made.confirmer, made.voices) == (OWNER_PERSON_ID, ())

        # A round with no say: not done, never run.
        none = await _Hub(bound=bound).authorize(
            _outside(_search(), **_OWNER_AT_NORMAL, say_check=None)
        )
        assert _said(none) == [("c1", Verdict.NOT_DONE, authorizer._CHECK_FAILED)]

        for decided in (plain, asked, ticket, none):
            assert decided.read_outside_content
            assert all(
                one.reason is None or "outside content" not in one.reason
                for one in decided.verdicts
            )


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

    A booking the owner holds a row for, bound, in a work that read outside content at weak: low
    risk, recoverable, disclosing nothing at a known cost, so the shipped policy's every
    other rule allows it, and its binding carries the fact (§2:5). The policy reads the
    fact no more and allows it. What holds it is the check for everyone in the say at the
    level of the work's context (ADR-0397 §2:1, §2:5): it runs where the row's threshold is
    the work's weak, and takes the check's first card where it is above it. Before the
    floor left, the policy asked of both.
    """
    hub = _Hub(policy=ThresholdActionPolicy())
    binder = hub.stage._binder
    assert isinstance(binder, FakeEgressBinder)
    binder.register_egress(_BOOK, reference="conn-b", identity="bookings")
    await hub.own_row(_BOOK_KIND, bar)

    decided = await hub.authorize(
        _outside(_call("c1", "book", q="a table"), **_OWNER_AT_NORMAL, say_check=_SEARCHED)
    )

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == said
    assert decided.read_outside_content
    recorded = await hub.trail.get(str(verdict.decision_id))
    assert recorded is not None
    assert isinstance(recorded.egress_binding, EgressBinding)
    assert recorded.egress_binding.planned_with_external_content is True
    assert recorded.ruling.outcome is PermissionOutcome.ALLOW


# --- the counts stop where the check decides ---------------------------------------------------


class _FloorAlone(_Allowing):
    """A policy whose one ground is the lineage floor (ADR-0181 §5:2)."""

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        binding = request.egress_binding
        if binding is not None and binding.planned_with_external_content:
            return PermissionRuling(outcome=PermissionOutcome.CONFIRM, reason="the floor")
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")


@pytest.mark.parametrize("bound", [False, True])
async def test_neither_mode_writes_either_count(bound: bool) -> None:
    """ADR-0397 §7:3, ADR-0398 §6:4: the counts left with the counting arm (ADR-0441 §8:1),
    so neither is written in either mode. On ``main`` the same rounds counting wrote both."""
    rounds = (
        _outside(_search(), **_OWNER_AT_NORMAL, say_check=_SEARCHED),
        _calls("lookup", **_NO_ONE, say_check=_FORWARD),
        _messages(place=_LINE, **_NO_ONE, say_check=_FORWARD),
    )
    for deciding in (False, True):
        hub = _Hub(deciding=deciding, bound=bound, policy=_FloorAlone())
        with capture_logs() as logs:
            for given in rounds:
                await hub.authorize(given)
        events = _events(logs)
        assert "say_check_counted" not in events
        assert "stand_in_counted" not in events
