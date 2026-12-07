"""The canonical action-policy fake passes the shared conformance suite.

This is what lets other subsystems trust ``ai_assistant.testing.FakeActionPolicy``
as a stand-in for the permission gate: it is held to the same contract a real
policy is, floors included.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from action_policy_contract import ActionPolicyContract
from permission_builders import action, decision, tool

from ai_assistant.core.types import (
    DataTier,
    PermissionOutcome,
    Reversibility,
    RiskLevel,
    ToolDefinition,
)
from ai_assistant.testing import FakeActionPolicy

if TYPE_CHECKING:
    from ai_assistant.core.protocols import ActionPolicy


class TestFakeActionPolicyContract(ActionPolicyContract):
    """Runs FakeActionPolicy through the shared ActionPolicy conformance suite."""

    @pytest.fixture
    def policy(self) -> ActionPolicy:
        return FakeActionPolicy()


class TestConfiguredFakeActionPolicyContract(ActionPolicyContract):
    """The knobs cannot configure the fake out of conformance.

    A fake that could be set up to violate its own contract would be a trap for
    every consumer that reached for it, so the thresholds are run through the
    suite with its one knob set — here, refusing from high risk.
    """

    @pytest.fixture
    def policy(self) -> ActionPolicy:
        return FakeActionPolicy(deny_at=RiskLevel.HIGH)


async def test_a_harmless_tool_is_allowed_outright() -> None:
    """Beyond the contract: the default thresholds do reach ALLOW.

    Worth pinning because every floor in the suite is a *negative* — a policy
    that returned ``CONFIRM`` for everything would pass all of them while being
    useless as a stand-in for a gate consumers need to see open.
    """
    ruled = await FakeActionPolicy().decide(action(tool=tool(risk_level=RiskLevel.LOW)))

    assert ruled.outcome is PermissionOutcome.ALLOW


@pytest.mark.parametrize(
    "declared",
    [
        tool(risk_level=RiskLevel.HIGH),
        tool(reversibility=Reversibility.IRREVERSIBLE),
        tool(discloses=(DataTier.OPERATIONAL,)),
    ],
    ids=["risky", "irreversible", "disclosing"],
)
async def test_it_never_asks_and_denies_from_its_knob(declared: ToolDefinition) -> None:
    """ADR-0418 §6:17: no ``CONFIRM``; ``deny_at`` is a knob for the Protocol's ``DENY``."""
    assert (await FakeActionPolicy().decide(action(tool=declared))).outcome is (
        PermissionOutcome.ALLOW
    )
    refused = await FakeActionPolicy(deny_at=RiskLevel.LOW).decide(action(tool=declared))
    assert refused.outcome is PermissionOutcome.DENY


async def test_the_fake_records_what_it_was_asked() -> None:
    """Beyond the contract: the fake exists to let callers assert the gate was consulted."""
    policy = FakeActionPolicy()
    request = action()
    confirmed = decision("d-1")

    await policy.decide(request)
    await policy.resolve(confirmed, approved=False)

    assert policy.requests == [request]
    assert policy.resolutions == [(confirmed, False)]
