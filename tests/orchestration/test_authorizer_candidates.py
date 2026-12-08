"""Authorizing a ``remember`` that records a candidate (ADR-0329 §5:2-§5:4, §5:6).

No ``MemoryPolicy``, which the stage no longer holds. *Confirm* is no rule that asks
(ADR-0418 §6:20): a call setting it is sorted into ``remember_fact``'s ``with_confirm`` kind,
whose rows start at confirmed (ADR-0415 §5:3, §4:6), so the owner at normal falls short of
them and is asked; under a ticket the call runs as any approved call does (ADR-0361 §5:4,
§5:10). ADR-0328
§13's interim, under which remembering passed ``MemoryPolicy`` here, is retired with the
composition root's switch.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Final

import test_authorizer as plain
import test_authorizer_approvals as cards
from sight_support import SIGHT

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ApprovalGiver,
    ApprovalTap,
    CallCheck,
    CallCheckKind,
    CheckedFor,
    CheckOutcome,
    CheckOutcomeKind,
    CheckRun,
    PermissionOutcome,
    RequestedCall,
    RiskLevel,
    Sureness,
    TapOnCard,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.authorizer import CallToAuthorize, RoundToAuthorize, Verdict
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.remembering import (
    EPISODE_ARGUMENT,
    OUTSIDE_CONTENT_ARGUMENT,
    REMEMBER_CANDIDATE,
)
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import FakeActionPolicy, FakePermissionTableStore

_NORMAL: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)

#: The owner's tap at normal, on the hub's page.
_OWNERS_TAP: Final = ApprovalTap(
    who=ApprovalGiver.USER_TAP_ON_HUB_PANEL,
    at=cards._AT,
    speaker=OWNER_PERSON_ID,
    sureness=Sureness.NORMAL,
)


def _candidate(**fields: Any) -> dict[str, Any]:
    return {"fact": "likes window seats", "why": "travel", "rests_on_this_stimulus": True, **fields}


def _hub(**knobs: Any) -> plain._Hub:
    return plain._Hub(REMEMBER_CANDIDATE, **knobs)


async def _tables() -> FakePermissionTableStore:
    """``remember_fact``'s two kinds' starting tables (ADR-0418 §3's table)."""
    store = FakePermissionTableStore(now=plain._now)
    await store.write_starting_tables(starting_tables((REMEMBER_CANDIDATE,)))
    return store


def _owners(given: RoundToAuthorize) -> RoundToAuthorize:
    """``given`` in the owner's work, checked for them at normal."""
    return replace(given, check_for=CheckSubject(runs=(_NORMAL,)), person=OWNER_PERSON_ID)


async def test_a_candidate_is_filled_by_the_hub() -> None:
    """§3:4: the hub fills the episode and the mark; §5:6: no MemoryPolicy rules on it."""
    hub = _hub()

    decided = await hub.authorize(plain._round(plain._call("c1", "remember_fact", **_candidate())))

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED
    assert verdict.effect_id == "effect:1"
    (allowed,) = decided.allowed
    assert dict(allowed.call.request.parameters) == {
        **_candidate(),
        EPISODE_ARGUMENT: plain._EPISODE,
        OUTSIDE_CONTENT_ARGUMENT: False,
    }


async def test_a_candidate_with_confirm_set_is_its_own_kind_and_needs_you() -> None:
    """ADR-0418 §4:6, §6:20: ``with_confirm``, whose default row is confirmed, so the owner
    at normal falls short of it and is asked; the policy's allow does not let it run."""
    hub = _hub(tables=await _tables())

    decided = await hub.authorize(
        _owners(plain._round(plain._call("c1", "remember_fact", **_candidate(confirm=True))))
    )

    (verdict,) = decided.verdicts
    shortfall = CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.CONFIRMED)
    assert verdict.check == CallCheck(
        kind=CallCheckKind.CHECKED, runs=(CheckRun(checked_for=_NORMAL, outcome=shortfall),)
    )
    assert (verdict.verdict, verdict.reason) == (Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH)
    assert decided.allowed == ()


async def test_a_candidate_with_confirm_unset_runs() -> None:
    """``without_confirm``, whose default row is weak: the owner at normal meets it."""
    hub = _hub(tables=await _tables())

    decided = await hub.authorize(
        _owners(plain._round(plain._call("c1", "remember_fact", **_candidate(confirm=False))))
    )

    assert decided.verdicts[0].verdict is Verdict.ALLOWED


async def test_a_deny_still_refuses_a_candidate() -> None:
    """The policy is asked first, as for every call (ADR-0306 §4:1)."""
    hub = _hub(policy=FakeActionPolicy(deny_at=RiskLevel.LOW))

    decided = await hub.authorize(
        plain._round(plain._call("c1", "remember_fact", **_candidate(confirm=True)))
    )

    assert decided.verdicts[0].verdict is Verdict.NOT_DONE


async def test_a_candidate_resting_on_nothing_is_not_done() -> None:
    """§3:1: what it rests on is one or more of its parts."""
    hub = _hub()

    decided = await hub.authorize(
        plain._round(plain._call("c1", "remember_fact", fact="likes window seats", why="travel")),
    )

    assert decided.verdicts[0].verdict is Verdict.NOT_DONE
    assert decided.allowed == ()


# --- under a ticket (§5:3, ADR-0361 §5:10) ----------------------------------------------


def _requested_candidate(**fields: Any) -> RequestedCall:
    return RequestedCall(
        tool=REMEMBER_CANDIDATE,
        values={
            **_candidate(confirm=True, **fields),
            EPISODE_ARGUMENT: f"activation:{cards._ASKER}",
            OUTSIDE_CONTENT_ARGUMENT: False,
        },
    )


async def test_a_confirmed_candidate_runs_under_the_ticket() -> None:
    """§5:3: the ticket answers the shortfall: checked for its tapper at confirmed, it meets
    ``with_confirm``'s confirmed row (ADR-0418 §10:2), and the policy's allow decides,
    recorded naming the tap's approval, with an effect record claimed, which the candidate
    is joined to (§3:3)."""
    hub = cards._Hub(tools=(REMEMBER_CANDIDATE,), policy=FakeActionPolicy(), tables=await _tables())
    requested = _requested_candidate()
    request = await cards._approved(hub.plans, call=requested, tap=_OWNERS_TAP)

    decided = await hub.stage.authorize(
        cards._ticket_round(hub, request, tickets=frozenset({str(request.id)})), sight=SIGHT
    )

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED, verdict.reason
    (allowed,) = decided.allowed
    assert dict(allowed.call.request.parameters) == dict(requested.values)
    decision = allowed.call.decision
    assert decision.approval is not None
    assert isinstance(decision.approval.how, TapOnCard)
    assert decision.effect is not None
    assert decision.ruling.outcome is PermissionOutcome.ALLOW


async def test_without_the_ticket_the_same_candidate_needs_you_again() -> None:
    """§5:4, ADR-0361 §5:9: a deny or an expiry records nothing, and no ticket runs it."""
    hub = cards._Hub(tools=(REMEMBER_CANDIDATE,), tables=await _tables())
    requested = _requested_candidate()
    await cards._approved(hub.plans, call=requested)

    decided = await hub.authorize(
        CallToAuthorize(plain._call("c1", "remember_fact", **_candidate(confirm=True))),
        person=OWNER_PERSON_ID,
        check_for=CheckSubject(runs=(_NORMAL,)),
    )

    assert decided.verdicts[0].verdict is not Verdict.ALLOWED
    assert decided.allowed == ()
