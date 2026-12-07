"""The default action policy, against its shared conformance suite and beyond it.

From ADR-0418's lane R the default policy's table holds no rule (§6:17, §6:19; ADR-0423
§4:1): the disclosure floor, the unknown-cost floor and the two confirm thresholds fire
on no request, each a kind's starting row now, and the two refusal settings are retired.
So it allows every request it is asked about, naming the row the request rests on, and
never asks. ``resolve`` still answers a ``CONFIRM`` the audit trail holds (§6:18), and
route (c), kept as built, is reached by no request (§6's table).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from action_policy_contract import ActionPolicyContract
from permission_builders import action, decision, ruling, tool
from recipient_builders import (
    FORECAST_ACCOUNT,
    FORECAST_CANONICAL,
    FORECAST_TOOL,
    SEARCH_ACCOUNT,
    SEARCH_CANONICAL,
    SEARCH_TOOL,
    forecast_binding,
    forecast_member,
    request,
    search_binding,
    search_member,
)

from ai_assistant.core.types import (
    ActionRequest,
    CostBasis,
    DataTier,
    PermissionOutcome,
    Reversibility,
    RiskLevel,
    ToolCost,
    ToolDefinition,
)
from ai_assistant.permissions import (
    ConfiguredForecastDestination,
    ConfiguredSearchDestination,
    ThresholdActionPolicy,
)

if TYPE_CHECKING:
    from ai_assistant.core.protocols import ActionPolicy


def _at_both() -> ThresholdActionPolicy:
    """The policy as the composition root builds it, configured for both providers."""
    return ThresholdActionPolicy(
        configured_search=ConfiguredSearchDestination(
            reference=SEARCH_ACCOUNT.reference,
            destinations=frozenset({search_member(SEARCH_CANONICAL)}),
        ),
        configured_forecast=ConfiguredForecastDestination(
            reference=FORECAST_ACCOUNT.reference,
            destinations=frozenset({forecast_member(FORECAST_CANONICAL)}),
        ),
    )


class TestThresholdActionPolicyContract(ActionPolicyContract):
    """Runs the default policy through the shared ActionPolicy conformance suite."""

    @pytest.fixture
    def policy(self) -> ActionPolicy:
        return ThresholdActionPolicy()


class TestConfiguredThresholdActionPolicyContract(ActionPolicyContract):
    """Configured for both providers, as the composition root builds it, it conforms too."""

    @pytest.fixture
    def policy(self) -> ActionPolicy:
        return _at_both()


#: A declaration each retired rule would once have asked or refused on.
_ONCE_ASKED: tuple[ToolDefinition, ...] = (
    tool(discloses=(DataTier.PERSONAL,)),
    tool(cost=ToolCost(basis=CostBasis.UNKNOWN)),
    tool(risk_level=RiskLevel.CRITICAL),
    tool(reversibility=Reversibility.IRREVERSIBLE),
    tool(
        risk_level=RiskLevel.CRITICAL,
        reversibility=Reversibility.IRREVERSIBLE,
        discloses=(DataTier.SECRET,),
        cost=ToolCost(basis=CostBasis.UNKNOWN),
    ),
)


async def test_a_harmless_tool_is_allowed_outright() -> None:
    ruled = await ThresholdActionPolicy().decide(action())

    assert ruled.outcome is PermissionOutcome.ALLOW
    assert ruled.authorised_by is None


@pytest.mark.parametrize("declared", _ONCE_ASKED)
async def test_no_rule_asks_or_refuses(declared: ToolDefinition) -> None:
    """ADR-0418 §6:17, §6:19, ADR-0423 §4:1: the floors and the thresholds fire on no
    request, and nothing refuses: the kind's rows ask, read by the check first."""
    for policy in (ThresholdActionPolicy(), _at_both()):
        ruled = await policy.decide(action(tool=declared))

        assert ruled.outcome is PermissionOutcome.ALLOW
        assert ruled.authorised_by is None


@pytest.mark.parametrize(
    ("discloses", "said"),
    [
        ((DataTier.PERSONAL,), "may disclose personal data off-device"),
        ((), "discloses nothing off-device"),
    ],
    ids=["disclosing", "disclosing-nothing"],
)
async def test_the_reason_says_what_the_declaration_discloses(
    discloses: tuple[DataTier, ...], said: str
) -> None:
    """The allow's reason, stored in the decision, is true of the call: a call that may
    disclose is never said to disclose nothing."""
    ruled = await ThresholdActionPolicy().decide(action(tool=tool(discloses=discloses)))

    assert ruled.outcome is PermissionOutcome.ALLOW
    assert said in ruled.reason
    if discloses:
        assert "discloses nothing" not in ruled.reason


@pytest.mark.parametrize("declared", _ONCE_ASKED)
async def test_an_allow_names_the_row_the_request_rests_on(declared: ToolDefinition) -> None:
    """§6:15: the row the check's outcome names, and no other value."""
    ruled = await ThresholdActionPolicy().decide(
        action(tool=declared).model_copy(update={"rests_on": "row:the-owners-own"})
    )

    assert ruled.outcome is PermissionOutcome.ALLOW
    assert ruled.authorised_by == "row:the-owners-own"
    assert ruled.authorised_subject is None


@pytest.mark.parametrize(
    "configured",
    [
        request(search_binding(), tool=SEARCH_TOOL),
        request(search_binding(external=True), tool=SEARCH_TOOL),
        request(forecast_binding(), tool=FORECAST_TOOL),
    ],
    ids=["search", "search-over-outside-content", "forecast"],
)
async def test_route_c_is_reached_by_no_request(configured: ActionRequest) -> None:
    """§6's table: route (c) answered only a request the disclosure floor alone held, and
    that floor is in no table now, so a request at its configured provider is allowed as
    any is, naming no configuration."""
    ruled = await _at_both().decide(configured)

    assert ruled.outcome is PermissionOutcome.ALLOW
    assert ruled.authorised_by is None


async def test_an_approval_resolves_to_an_allow_that_cites_the_confirmation() -> None:
    """§6:18: a ``CONFIRM`` the trail holds is still answered."""
    confirmed = decision("d-confirm", request=action(tool=tool(discloses=(DataTier.PERSONAL,))))

    resolved = await ThresholdActionPolicy().resolve(confirmed, approved=True)

    assert resolved.outcome is PermissionOutcome.ALLOW
    assert resolved.authorised_by == "d-confirm"


async def test_a_refusal_is_honoured_even_where_the_rules_would_allow() -> None:
    """The prompt is not theatre: "no" wins over a policy that would have said yes."""
    resolved = await ThresholdActionPolicy().resolve(decision("d-confirm"), approved=False)

    assert resolved.outcome is PermissionOutcome.DENY
    assert resolved.authorised_by is None


async def test_resolving_something_never_shown_grants_nothing() -> None:
    """``resolve`` is not a second, unguarded route to ``ALLOW``."""
    never_asked = decision("d-1", ruled=ruling(PermissionOutcome.ALLOW))

    resolved = await ThresholdActionPolicy().resolve(never_asked, approved=True)

    assert resolved.outcome is PermissionOutcome.DENY
    assert resolved.authorised_by is None


@pytest.mark.parametrize("truthy", ["false", 1, object()], ids=["string", "int", "object"])
async def test_only_true_counts_as_consent(truthy: object) -> None:
    """An unparsed value handed on by an adapter must not read as an approval."""
    resolved = await ThresholdActionPolicy().resolve(
        decision("d-confirm"),
        approved=truthy,  # type: ignore[arg-type]  # a caller ignoring the annotation is the case
    )

    assert resolved.outcome is PermissionOutcome.DENY
    assert resolved.authorised_by is None


async def test_a_call_planned_over_outside_content_is_ruled_as_without_it() -> None:
    """ADR-0398 §2:4: no ruling reads ``planned_with_external_content``."""
    policy = ThresholdActionPolicy()

    marked = await policy.decide(request(search_binding(external=True), tool=SEARCH_TOOL))
    unmarked = await policy.decide(request(search_binding(external=False), tool=SEARCH_TOOL))

    assert marked == unmarked
