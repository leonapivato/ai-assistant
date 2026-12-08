"""The outside-content stand-in's two rules, counted beside the authorizer (ADR-0398 §6:4).

Over the stage and the canonical fakes, counting: each call the stand-in's hold holds, or
whose recorded ruling the lineage floor confirms, writes one ``stand_in_counted`` event, in
codes and levels alone (§6:4, §6:5), with ADR-0397's worked-out outcome for the same call;
and every verdict, call handed on and ruling recorded is what it is with the count off
(§6:2). The floor holds a bound call, so it is the rule the live hub's calls meet; the
hold, a call no binding carries the fact on, is met on a stage with no binder.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import anyio
import anyio.lowlevel
import pytest
import structlog
from sight_support import SIGHT, holder
from structlog.testing import LogCapture, capture_logs
from test_authorizer import _AT, _call, _episode, _Ids, _now, _round, _tool
from test_authorizer_say_check import _STARTING
from test_authorizer_send_check import _ASK_EMAIL, _Allowing, _asking, _email_values, _sends

from ai_assistant.core.config import Settings
from ai_assistant.core.logging import REDACTED, configure_logging
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallKind,
    CheckedFor,
    PermissionOutcome,
    PermissionRuling,
    PlanningRound,
    ProposedCall,
    RecordHome,
    StartingTable,
    Sureness,
    converted_score,
    reach_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.authorizer import (
    AuthorizingStage,
    CallToAuthorize,
    RoundAuthorization,
    RoundToAuthorize,
    Verdict,
    WorkingRecord,
)
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.say_check import (
    SayCheckFacts,
    WorkedOut,
    WorkedOutcome,
    WouldCarry,
)
from ai_assistant.orchestration.stand_in_count import (
    STAND_IN_COUNTED,
    AlsoAsks,
    HeldBy,
    WouldHave,
    asks_without_the_floor,
    hold_counted,
)
from ai_assistant.permissions.policy import ThresholdActionPolicy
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
from ai_assistant.tools.send_email import EMAIL
from ai_assistant.tools.web_search import ORIGIN_ARGUMENT, QUERY_ARGUMENT, WEB_SEARCH

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

    from ai_assistant.core.protocols import ActionPolicy
    from ai_assistant.core.types import ActionRequest, RequestedCall

pytestmark = pytest.mark.anyio

_APPROVALS: Final = "approvals:approvals"
_LOOKUP: Final = _tool("lookup", kinds=("any",))

#: The say check's tables, and a search with a cost entered, whose table is anyone
#: (ADR-0418 §3:15).
_HUBS_STARTING: Final = (
    *_STARTING,
    StartingTable(
        kind=CallKind(capability="search_web", name="any"),
        default_threshold=Sureness.WEAK,
        unknown_may=True,
    ),
)

_OWNER_AT_WEAK: Final = CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK),))
_OWNER_AT_NORMAL: Final = CheckSubject(
    runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),)
)

#: After a web search: the owner's say, the work's level of context weak (ADR-0395 §3).
_SEARCHED: Final = SayCheckFacts(
    say=OWNERS_SAY,
    level=Sureness.WEAK,
    sureness=Sureness.NORMAL,
    carries=WouldCarry(persons=(OWNER_PERSON_ID,)),
    tables=(),
)


def _search() -> ProposedCall:
    return _call(
        "c1", "search_web", **{ORIGIN_ARGUMENT: "https://search.example", QUERY_ARGUMENT: "trains"}
    )


def _email() -> ProposedCall:
    return _call("c1", "send_email", **_email_values())


def _outside(*calls: ProposedCall, **facts: Any) -> RoundToAuthorize:
    """A round of ``calls`` in an activation that has read outside content: its own round's
    notes are marked (ADR-0306 §4:5)."""
    return _sends(_round(*calls, notes_marked=True), **facts)


class _Hub:
    """The stage, counting, over fakes: ``bound`` binds the email and the search to the
    owner's accounts, so each carries the fact on its binding; unbound, none does."""

    def __init__(self, policy: ActionPolicy, *, bound: bool) -> None:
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
            registry=FakeToolRegistry((_LOOKUP, EMAIL, WEB_SEARCH, REQUEST_APPROVAL)),
            policy=policy,
            trail=self.trail,
            binder=binder,
            tables=self.tables,
            now=_now,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
        )

    async def authorize(self, given: RoundToAuthorize) -> RoundAuthorization:
        await self.tables.write_starting_tables(_HUBS_STARTING)
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)


class _FloorAlone(_Allowing):
    """A policy whose one ground is the lineage floor (ADR-0181 §5:2).

    No conforming policy asks from ADR-0418's lane R (§6:17), the shipped one included; the
    stage still reads a ``CONFIRM`` it is handed, and this one hands it, so the floor's count
    is still reached.
    """

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        binding = request.egress_binding
        if binding is not None and binding.planned_with_external_content:
            return PermissionRuling(outcome=PermissionOutcome.CONFIRM, reason="the floor")
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")


def _bound(policy: ActionPolicy | None = None) -> _Hub:
    return _Hub(ThresholdActionPolicy() if policy is None else policy, bound=True)


def _unbound() -> _Hub:
    return _Hub(_Allowing(), bound=False)


def _off(hub: _Hub, monkeypatch: pytest.MonkeyPatch) -> _Hub:
    """``hub`` with the stand-in's count off."""

    def nothing(*args: object, **kwargs: object) -> None:
        del args, kwargs

    monkeypatch.setattr(hub.stage, "_hold_counted", nothing)
    return hub


def _counted(logs: Sequence[MutableMapping[str, Any]]) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == STAND_IN_COUNTED]


def _event(
    tool: str, held: str, would: str, *also: str, facts: SayCheckFacts | None = _SEARCHED
) -> dict[str, Any]:
    return {
        "event": STAND_IN_COUNTED,
        "log_level": "info",
        "stage": "authorizing",
        "reader": "unset" if facts is None else SIGHT.reader.value,
        "bounds": [] if facts is None else list(SIGHT.codes),
        "tool": tool,
        "held_by": held,
        "context_level": "unset" if facts is None else facts.context_level.value,
        "would_have": would,
        "also_needs_yes": list(also),
    }


async def _as_built(
    given: RoundToAuthorize,
    make: Any,
    monkeypatch: pytest.MonkeyPatch,
    *,
    plain: _Hub | None = None,
) -> tuple[RoundAuthorization, list[MutableMapping[str, Any]]]:
    """``given`` decided counting, and with the count off: alike, every verdict, call handed
    on, message and ruling recorded (§6:2). The decision and the events counting wrote."""
    counting = make()
    off = _off(make() if plain is None else plain, monkeypatch)
    with capture_logs() as logs:
        decided = await counting.authorize(given)
    assert decided == await off.authorize(given)
    assert await counting.trail.export() == await off.trail.export()
    return decided, _counted(logs)


# --- the stand-in's hold, on a stage with no binder ----------------------------------------


async def test_a_search_after_a_search_held_by_the_hold_would_have_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§6's evidence: the card the switch takes away. Its default grant's bar is weak, the
    work's level of context weak, so the check would run it."""
    given = _outside(_search(), check_for=_OWNER_AT_WEAK, say_check=_SEARCHED)
    decided, events = await _as_built(given, _unbound, monkeypatch)
    assert [one.verdict for one in decided.verdicts] == [Verdict.NEEDS_YOU]
    assert events == [_event("search_web", "stand_in", "run")]


async def test_an_email_already_asked_by_the_check_is_not_held_by_the_hold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The email's row is confirmed (ADR-0415 §5:1), so the built check, for the owner at
    normal, already needs their yes, ahead of the hold, which holds nothing more."""
    given = _outside(_email(), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    decided, events = await _as_built(given, _unbound, monkeypatch)
    assert [one.verdict for one in decided.verdicts] == [Verdict.NEEDS_YOU]
    assert events == []


# --- the lineage floor, on the bound path the live hub takes --------------------------------


async def test_the_shipped_policy_holds_no_bound_call_on_the_floor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0398 §2:3, ADR-0418 §6:19: the shipped policy reads the fact no more and asks on
    no ground, so a bound search after a search runs and nothing is counted; a bound email
    is asked by the check alone, its row confirmed."""
    search = _outside(_search(), check_for=_OWNER_AT_WEAK, say_check=_SEARCHED)
    decided, events = await _as_built(search, _bound, monkeypatch)
    assert [one.verdict for one in decided.verdicts] == [Verdict.ALLOWED]
    assert events == []
    email = _outside(_email(), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    decided, events = await _as_built(email, _bound, monkeypatch)
    assert [one.verdict for one in decided.verdicts] == [Verdict.NEEDS_YOU]
    assert events == []


async def test_a_call_held_by_the_floor_alone_names_no_other_ground(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    given = _outside(_search(), check_for=_OWNER_AT_WEAK, say_check=_SEARCHED)
    _, events = await _as_built(given, lambda: _bound(_FloorAlone()), monkeypatch)
    assert events == [_event("search_web", "lineage_floor", "run")]


async def test_a_call_the_built_check_already_asks_of_says_so(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The built check falls short for the owner at weak, so it needs their yes before the
    policy's confirm is read; the floor's ruling carries the ground all the same."""
    given = _outside(_email(), check_for=_OWNER_AT_WEAK, say_check=_SEARCHED)
    _, events = await _as_built(given, lambda: _bound(_FloorAlone()), monkeypatch)
    assert events == [_event("send_email", "lineage_floor", "first_card", "check", "mark")]


async def test_a_bound_call_the_policy_allows_is_held_by_neither(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No call is held by both, nor a bound one by the hold: it reads ``not carried``."""
    given = _outside(_search(), check_for=_OWNER_AT_WEAK, say_check=_SEARCHED)
    decided, events = await _as_built(given, lambda: _bound(_Allowing()), monkeypatch)
    assert [one.verdict for one in decided.verdicts] == [Verdict.ALLOWED]
    assert events == []


# --- where neither rule holds, or nothing is worked out --------------------------------------


@pytest.mark.parametrize("bound", [True, False])
async def test_a_work_that_read_nothing_outside_writes_no_event(
    bound: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§6's evidence: no event from a work that read no outside content."""
    search = _search().model_copy(update={"call_id": "c2"})
    given = _sends(_round(_email(), search), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    _, events = await _as_built(given, _bound if bound else _unbound, monkeypatch)
    assert events == []


async def test_a_round_handed_nothing_to_read_counts_the_call_not_worked_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    given = _outside(_search(), check_for=_OWNER_AT_WEAK, say_check=None)
    _, events = await _as_built(given, lambda: _bound(_FloorAlone()), monkeypatch)
    assert events == [_event("search_web", "lineage_floor", "not_worked_out", facts=None)]


async def test_the_call_a_request_approval_asks_about_is_not_worked_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The floor holds the email asked about; C2a's count works nothing out for it, and the
    request is written whether or not the ruling needs the person."""
    asking = _asking(_ASK_EMAIL, check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    given = replace(
        asking, round=asking.round.model_copy(update={"notes": "seen", "notes_marked": True})
    )
    decided, events = await _as_built(given, lambda: _bound(_FloorAlone()), monkeypatch)
    assert [one.verdict for one in decided.verdicts] == [Verdict.ALLOWED]
    assert events == [_event("send_email", "lineage_floor", "not_worked_out", "check", "mark")]


async def test_a_call_under_a_ticket_writes_no_event() -> None:
    """The tap is the yes: the hold is lifted, and the floor's confirm resolved."""
    hub = _bound(_FloorAlone())
    asked = await hub.authorize(_asking(_ASK_EMAIL, check_for=_OWNER_AT_NORMAL))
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
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL,
        at=_AT,
        speaker=OWNER_PERSON_ID,
        sureness=Sureness.NORMAL,
    )
    await hub.plans.answer_approval_request(request.id, ApprovalRequestState.APPROVED, tap)
    given = _sends(
        RoundToAuthorize(
            activation_id="act-1",
            round=PlanningRound(
                id="round:1",
                recorded_at=_AT,
                calls=(ProposedCall(call_id="run-1", name="run_approved", arguments={}),),
                notes="seen",
                notes_marked=True,
                score=reach_score(None),
            ),
            working=WorkingRecord(),
            calls=(
                CallToAuthorize(
                    ProposedCall(call_id="run-1", name="send_email", arguments={}),
                    ticket=str(request.id),
                ),
            ),
            input_place=_APPROVALS,
            tickets=frozenset({str(request.id)}),
            check_for=_OWNER_AT_NORMAL,
            say_check=_SEARCHED,
        )
    )
    with capture_logs() as logs:
        decided = await hub.authorize(given)
    assert decided.read_outside_content is True
    assert [one.verdict for one in decided.verdicts] == [Verdict.ALLOWED]
    assert _counted(logs) == []


# --- a count that never reaches a verdict ----------------------------------------------------


class _SecondAsk(_FloorAlone):
    """The floor's policy, which on the count's second ask, the fact cleared, stalls or
    raises."""

    def __init__(self, how: str) -> None:
        super().__init__()
        self.how = how
        self.asked = 0

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        binding = request.egress_binding
        if binding is not None and not binding.planned_with_external_content:
            self.asked += 1
            if self.how == "stalls":
                await anyio.sleep_forever()
            msg = "the policy is gone"
            raise RuntimeError(msg)
        return await super().decide(request)


@pytest.mark.parametrize("how", ["stalls", "raises"])
async def test_a_second_ask_that_stalls_or_raises_changes_nothing(
    how: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A count may never stall or fail what the built path does: the second ask is given no
    time, and where it cannot answer the field reads unknown."""
    policies: list[_SecondAsk] = []

    def make() -> _Hub:
        policies.append(_SecondAsk(how))
        return _bound(policies[-1])

    given = _outside(_email(), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    with anyio.fail_after(5):
        _, events = await _as_built(given, make, monkeypatch, plain=_bound(_FloorAlone()))
    assert policies[0].asked == 1
    assert events == [
        _event("send_email", "lineage_floor", "first_card", "check", "policy_unknown", "mark")
    ]


class _Locking(_FloorAlone):
    """The floor's policy, ruling under a lock it holds across a wait, every ask alike."""

    def __init__(self) -> None:
        super().__init__()
        self.lock = anyio.Lock()

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        async with self.lock:
            await anyio.lowlevel.checkpoint()
            return await super().decide(request)


async def test_a_second_ask_given_up_lets_go_of_what_it_held(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A second ask that waits holding the policy's lock is cancelled and unwinds as a task
    of its own, through its own cleanup: the next round's asks take the lock as they would
    with the count off, and every round is decided alike."""
    counting, off = _bound(_Locking()), _off(_bound(_Locking()), monkeypatch)
    given = _outside(_email(), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    with anyio.fail_after(5), capture_logs() as logs:
        for _ in range(3):
            decided = await counting.authorize(given)
            assert decided == await off.authorize(given)
    assert await counting.trail.export() == await off.trail.export()
    assert _counted(logs) == 3 * [
        _event("send_email", "lineage_floor", "first_card", "check", "policy_unknown", "mark")
    ]


async def test_a_fault_in_the_count_is_logged_and_changes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RuntimeError

    monkeypatch.setattr(authorizer, "hold_counted", broken)
    given = _outside(_email(), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    counting, off = _bound(_FloorAlone()), _off(_bound(_FloorAlone()), monkeypatch)
    with capture_logs() as logs:
        decided = await counting.authorize(given)
    assert decided == await off.authorize(given)
    assert await counting.trail.export() == await off.trail.export()
    assert _counted(logs) == []
    assert any(one["event"] == "stand_in_count_unrun" for one in logs)


async def test_c2a_s_own_event_is_counted_beside_it_as_ever() -> None:
    """C2a's count writes its event only where the worked-out outcome differs, beside this
    one: for the email, the built check and the worked-out one both ask, its row confirmed,
    so it writes none."""
    hub = _bound(_FloorAlone())
    with capture_logs() as logs:
        await hub.authorize(_outside(_email(), check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED))
    assert [one["worked_out"] for one in logs if one["event"] == "say_check_counted"] == []


# --- the event's words -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("outcome", "word"),
    [
        (WorkedOutcome.ALLOWED, WouldHave.RUN),
        (WorkedOutcome.SECOND_CARD, WouldHave.RUN),
        (WorkedOutcome.FIRST_CARD_ON_THE_LEVEL, WouldHave.FIRST_CARD),
        (WorkedOutcome.FIRST_CARD_ON_ANOTHER, WouldHave.FIRST_CARD),
        (WorkedOutcome.FIRST_CARD_ON_BOTH, WouldHave.FIRST_CARD),
        (WorkedOutcome.NOT_DONE, WouldHave.NOT_DONE),
        (WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK, WouldHave.NOT_DONE),
    ],
)
def test_each_worked_out_outcome_has_its_word(outcome: WorkedOutcome, word: WouldHave) -> None:
    assert WouldHave.of(WorkedOut(outcome=outcome, runs=())) is word
    assert WouldHave.of(None) is WouldHave.NOT_WORKED_OUT


def test_a_second_card_is_among_what_else_asks() -> None:
    with capture_logs() as logs:
        hold_counted(
            HeldBy.STAND_IN,
            tool="book",
            worked=WorkedOut(outcome=WorkedOutcome.SECOND_CARD, runs=()),
            facts=_SEARCHED,
            sight=SIGHT,
            also={AlsoAsks.RULE},
        )
    assert _counted(logs) == [_event("book", "stand_in", "run", "second_card", "rule")]


class _Recording(_FloorAlone):
    """The floor alone, keeping each request it is asked to rule on."""

    def __init__(self) -> None:
        self.requests: list[ActionRequest] = []

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        self.requests.append(request)
        return await super().decide(request)


async def test_the_second_ask_reads_the_policy_without_the_fact() -> None:
    """Asked again over a copy with the fact cleared, the request ruled on left as it was."""
    policy = _Recording()
    await _bound(policy).authorize(
        _outside(_search(), check_for=_OWNER_AT_WEAK, say_check=_SEARCHED)
    )
    request = policy.requests[0]
    assert asks_without_the_floor(_FloorAlone(), request) is False
    # The shipped policy asks on no ground (ADR-0418 §6:19), the fact cleared or not.
    assert asks_without_the_floor(ThresholdActionPolicy(), request) is False
    assert request.egress_binding is not None
    assert request.egress_binding.planned_with_external_content is True
    assert len(policy.requests) == 2  # the built ask, and the count's own


def test_the_event_keeps_every_field_through_the_configured_chain() -> None:
    """The line a running hub writes, through the chain ``core.logging`` configures (#3865):
    ``level`` is the chain's, so the work's is ``context_level``, and nothing is masked."""
    configure_logging(Settings())
    chain = structlog.get_config()["processors"]
    captured = LogCapture()
    structlog.configure(processors=[*chain[:-1], captured])
    hold_counted(
        HeldBy.LINEAGE_FLOOR,
        tool="send_email",
        worked=WorkedOut(outcome=WorkedOutcome.FIRST_CARD_ON_THE_LEVEL, runs=()),
        facts=replace(_SEARCHED, level=Sureness.NONE),
        sight=SIGHT,
        also={AlsoAsks.POLICY, AlsoAsks.MARK},
    )
    (line,) = (one for one in captured.entries if one["event"] == STAND_IN_COUNTED)
    assert line["level"] == "info"
    assert line["context_level"] == "none"
    assert line["held_by"] == "lineage_floor"
    assert line["would_have"] == "first_card"
    assert line["also_needs_yes"] == ["policy", "mark"]
    assert line["tool"] == "send_email"
    assert REDACTED not in line.values()
