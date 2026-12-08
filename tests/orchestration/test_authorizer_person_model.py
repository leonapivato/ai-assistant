"""Authorizing the person model's calls: each needs the person's yes (ADR-0338 §8:5).

``set_profile``, ``pin`` and ``unpin`` each have one kind whose default row starts at
confirmed (ADR-0415 §5:1, ADR-0418 §3's table), in place of the register's rule (§6:20):
the owner at normal falls short of it, so each needs their yes, with the policy's recorded
allow as the deciding decision (ADR-0321 §4:17). A deny still refuses one, and under a
ticket each runs as any approved call does, checked for its tapper at confirmed (ADR-0361
§5:4, ADR-0418 §10:2).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Final

import pytest
import test_authorizer as plain
import test_authorizer_approvals as cards
from sight_support import SIGHT

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ApprovalGiver,
    ApprovalTap,
    CheckedFor,
    PermissionOutcome,
    RequestedCall,
    RiskLevel,
    Sureness,
    TapOnCard,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.authorizer import CallToAuthorize, Verdict
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.person_calls import PIN, SET_PROFILE, UNPIN
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import FakeActionPolicy, FakePermissionTableStore

#: Each call, with arguments it is proposed with.
_CALLS: list[tuple[str, dict[str, Any]]] = [
    ("set_profile_field", {"field": "address", "value": "Robin"}),
    ("pin_memory", {"memory": "m:diet"}),
    ("unpin_memory", {"memory": "m:diet"}),
]

_OWNER: Final = CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),))

#: The owner's tap at normal, on the hub's page.
_OWNERS_TAP: Final = ApprovalTap(
    who=ApprovalGiver.USER_TAP_ON_HUB_PANEL,
    at=cards._AT,
    speaker=OWNER_PERSON_ID,
    sureness=Sureness.NORMAL,
)


async def _tables() -> FakePermissionTableStore:
    store = FakePermissionTableStore(now=plain._now)
    await store.write_starting_tables(starting_tables((SET_PROFILE, PIN, UNPIN)))
    return store


@pytest.mark.parametrize(("name", "arguments"), _CALLS, ids=[name for name, _ in _CALLS])
async def test_each_call_needs_the_persons_yes(name: str, arguments: dict[str, Any]) -> None:
    """§8:5: the policy allows, and the call still needs you, falling short of its kind's
    confirmed row; nothing runs."""
    hub = plain._Hub(SET_PROFILE, PIN, UNPIN, tables=await _tables())

    decided = await hub.authorize(
        replace(
            plain._round(plain._call("c1", name, **arguments)),
            check_for=_OWNER,
            person=OWNER_PERSON_ID,
        )
    )

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH)
    assert decided.allowed == ()
    # ADR-0321 §4:17: the policy's recorded allow is the deciding decision.
    deciding = await plain._recorded(hub.trail, verdict.decision_id)
    assert deciding.ruling.outcome is PermissionOutcome.ALLOW


async def test_a_deny_still_refuses_one() -> None:
    """ADR-0306 §4:1: the policy is asked, as for every call."""
    hub = plain._Hub(SET_PROFILE, PIN, UNPIN, policy=FakeActionPolicy(deny_at=RiskLevel.LOW))

    decided = await hub.authorize(plain._round(plain._call("c1", "pin_memory", memory="m:diet")))

    assert decided.verdicts[0].verdict is Verdict.NOT_DONE


async def test_where_none_is_offered_a_call_names_no_tool_and_is_not_done() -> None:
    """§11:2: with no store wired no declaration is advertised, so selection finds none."""
    hub = plain._Hub()

    decided = await hub.authorize(plain._round(plain._call("c1", "pin_memory", memory="m:diet")))

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.reason == "no tool satisfies this capability"


async def test_under_a_ticket_a_pin_runs_as_any_approved_call() -> None:
    """§8:5, ADR-0361 §5:4: the ticket's checks hold, its tapper at confirmed meets the
    pin's confirmed row, and an effect is claimed."""
    hub = cards._Hub(tools=(PIN,), policy=FakeActionPolicy(), tables=await _tables())
    request = await cards._approved(
        hub.plans, call=RequestedCall(tool=PIN, values={"memory": "m:diet"}), tap=_OWNERS_TAP
    )

    decided = await hub.stage.authorize(
        cards._ticket_round(hub, request, tickets=frozenset({str(request.id)})), sight=SIGHT
    )

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED, verdict.reason
    (allowed,) = decided.allowed
    decision = allowed.call.decision
    assert decision.approval is not None
    assert isinstance(decision.approval.how, TapOnCard)
    assert decision.approved_part is None
    assert decision.effect is not None
    assert decision.ruling.outcome is PermissionOutcome.ALLOW


async def test_without_the_ticket_the_same_pin_needs_you_again() -> None:
    hub = cards._Hub(tools=(PIN,), tables=await _tables())
    await cards._approved(
        hub.plans, call=RequestedCall(tool=PIN, values={"memory": "m:diet"}), tap=_OWNERS_TAP
    )

    decided = await hub.authorize(
        CallToAuthorize(plain._call("c1", "pin_memory", memory="m:diet")),
        person=OWNER_PERSON_ID,
        check_for=_OWNER,
    )

    assert decided.verdicts[0].verdict is Verdict.NEEDS_YOU
    assert decided.allowed == ()
