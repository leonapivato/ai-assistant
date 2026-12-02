"""The registry's contents, and the default-registry factory (ADR-0048 §3).

One local read-only tool, the one *configured* egress integration, and the
factory that binds them into the canonical one-object registry+invoker
(:class:`~ai_assistant.tools.registry.InMemoryToolRegistry`). Registration is
internal to this subsystem (ADR-0016 §5, ADR-0029 §1, ADR-0152 §10); the
composition root calls :func:`build_default_registry` and injects the single
returned object as both the selecting ``ToolRegistry`` and the acting
``ToolInvoker`` (ADR-0029 §8).

**This is the one production module that names a transport**, and that is a
property rather than a coincidence. ADR-0017 §3's condition 5 and issue #83's
third bullet both turn on there being exactly one place a client is constructed —
"if each integration builds its own client, this is unenforceable by
construction" — and :func:`build_send_email_integration` is it. Nothing else
under ``src/ai_assistant`` names
:class:`~ai_assistant.tools.egress.SmtpEgressTransport`, the tool that sends
through it holds a one-method Protocol instead
(:class:`~ai_assistant.tools.send_email.BoundTransport`), and
``tests/tools/test_egress_seam.py`` holds the tree to both.

**The local tool transmits nothing.** ``current_time`` is read-only —
non-``side_effecting``, non-disclosing, ``NATURAL`` idempotency, ``FREE`` cost —
which keeps it clear of the idempotency-window machinery ADR-0029 §5 reserves for
``KEYED`` writes and of the spend policy a paid tool would need. It is the whole
of the local set: ADR-0208 §1 removed ``recall_memory``, because the turn's supply
is retrieved at one site and a tool reading the same store band-blind added a
confirmation and a payload nothing renders.

**The egress tool is present only where a deployment configured one, and both
halves of that come from one value.** ADR-0148 §6 binds a registered tool to at
most one connected account, so ``email`` is registerable only *against* an
account: an unconfigured deployment gets no ``email`` in the registry **and**
no entry in the binding seam's registration table. Deriving both from one
:class:`EgressIntegration` is what makes the half-state — a tool selection can
reach and the seam then refuses under ADR-0152 §8, on every call, forever —
unreachable rather than merely unlikely.

Each tool's declared ``parameters_schema`` is **carried, not enforced** at
selection (ADR-0016 §7 defers that), so each callable validates its own inputs
and raises on a bad argument — which the seam classifies ``INTERNAL`` (ADR-0029
§3). No message raised here interpolates a parameter value, so nothing untrusted
reaches the Tier 2 failure text or a log.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from ai_assistant.core.clock import checked_clock
from ai_assistant.core.types import (
    CapabilityEffect,
    CapabilityResult,
    CostBasis,
    DefaultGrant,
    GrantHow,
    Idempotency,
    Reversibility,
    RiskLevel,
    Sureness,
    ToolCost,
    ToolDefinition,
)
from ai_assistant.tools.booking import (
    BOOKING_ACT,
    BOOKING_AVAILABILITY,
    BookingCatalogue,
    BoundConnection,
    SimulatedAvailabilityRead,
    SimulatedBookingAct,
    SqliteBookingStore,
)
from ai_assistant.tools.declared_cost import checked_per_call_cost
from ai_assistant.tools.egress import (
    HttpsEgressTransport,
    HttpsExchange,
    SmtpEgressTransport,
    parse_https_origin,
    parse_smtp_endpoint,
)
from ai_assistant.tools.egress_binder import EgressRegistration, RegistrationTable
from ai_assistant.tools.forecast import FORECAST_READ, FORECAST_READ_ID, ForecastEgress
from ai_assistant.tools.registry import InMemoryToolRegistry
from ai_assistant.tools.send_email import EMAIL, SendEmail
from ai_assistant.tools.web_search import (
    WEB_SEARCH,
    WEB_SEARCH_ID,
    WebSearchEgress,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from datetime import date
    from decimal import Decimal
    from pathlib import Path

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import (
        InvocationLedger,
        OutboundTransport,
        Secrets,
        SpendGate,
    )
    from ai_assistant.core.types import FrozenJson
    from ai_assistant.tools.egress_binder import ConnectionRecords
    from ai_assistant.tools.invocation import BoundImplementation, EgressToolImplementation


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _reject_unknown(
    parameters: Mapping[str, FrozenJson], allowed: Collection[str], tool_id: str
) -> None:
    """Refuse a parameter key the tool's schema does not declare.

    Each tool advertises ``additionalProperties: false``, and ``parameters_schema``
    is carried but not enforced at selection (ADR-0016 §7), so the callable makes
    its own behaviour match its own declaration: an unexpected argument is a bad
    argument, refused loudly (the seam classifies it ``INTERNAL``, ADR-0029 §3)
    rather than silently ignored, which would surface a planner↔tool mismatch
    (#296) instead of hiding it.

    **The message names the offending *keys*, never their values** — a value is
    untrusted input that could carry Tier 1 data, and only the key set (which the
    author declared) is safe to render.

    Raises:
        ValueError: If any key is outside ``allowed``.
    """
    unexpected = sorted(set(parameters) - set(allowed))
    if unexpected:
        msg = f"{tool_id} was given unexpected argument(s): {', '.join(unexpected)}"
        raise ValueError(msg)


# --- current_time: a pure-compute tool, zero injected subsystems --------

CURRENT_TIME = ToolDefinition(
    id="current_time",
    capability="report_current_time",
    description="Report the current date and time in UTC.",
    risk_level=RiskLevel.LOW,
    reversibility=Reversibility.REVERSIBLE,
    side_effecting=False,
    reads=(),
    writes=(),
    discloses=(),
    cost=ToolCost(basis=CostBasis.FREE),
    idempotency=Idempotency.NATURAL,
    effect=CapabilityEffect.NONE,
    leaves_hub=False,
    result=CapabilityResult.NO_OUTSIDE_TEXT,
    outcome_can_be_unknown=False,
    safe_to_repeat=True,
    # Anyone's voice may, with no card (ADR-0407 §8:2).
    default_grant=DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.NONE),
    parameters_schema={"type": "object", "properties": {}, "additionalProperties": False},
)
"""Declaration for :class:`CurrentTime` (ADR-0048 §2).

``LOW`` risk and read-only: reading a clock touches no stored data and reveals
nothing sensitive, so every floor in ADR-0021 §5 is clear of it and the default
policy allows it outright — the tool that closes the pipeline end-to-end with no
confirmation.
"""


class CurrentTime:
    """Report the current UTC instant (ADR-0048 §1).

    Structurally a :class:`~ai_assistant.tools.invocation.ToolImplementation`.
    The clock is injectable so a test is deterministic; it defaults to
    ``datetime.now(UTC)``, so the tool needs no wiring of its own.
    """

    def __init__(self, *, now: Clock = _utcnow) -> None:
        """Bind the clock this tool reads, guarded like every injected-clock seam.

        Wrapped in :func:`~ai_assistant.core.clock.checked_clock` (ADR-0026 §2),
        so a reading is converted to canonical UTC and a non-conforming one — a
        naive datetime, a non-``datetime`` — raises ``ClockReadingError`` rather
        than letting a tool advertised as returning UTC emit a naive or
        wrong-zone timestamp. The guard is per-reading, so it holds for a clock
        that drifts, not only at construction.
        """
        self._now = checked_clock(now, owner="CurrentTime")

    async def __call__(
        self,
        parameters: Mapping[str, FrozenJson],
        *,
        idempotency_key: str | None,  # noqa: ARG002 — NATURAL, so the key is always None
    ) -> FrozenJson:
        """Return the current UTC time as an ISO-8601 string under ``utc``.

        Raises:
            ValueError: If any argument is given — the tool takes none, and its
                schema declares ``additionalProperties: false`` (ADR-0048 §2).
            ClockReadingError: If the injected clock's reading is not a conforming
                UTC instant; the seam classifies it ``INTERNAL`` (ADR-0029 §3).
        """
        _reject_unknown(parameters, (), CURRENT_TIME.id)
        return {"utc": self._now().isoformat()}


# --- the configured egress integration ----------------------------------


@dataclass(frozen=True, slots=True)
class EgressIntegration:
    """One configured egress tool: its declaration, its callable, its registration.

    The three travel together because they are one decision. ADR-0148 §6 binds a
    registered tool to at most one connected account; a declaration in the registry
    with no matching :class:`~ai_assistant.tools.egress_binder.EgressRegistration`
    is a tool the binding seam refuses on every call (ADR-0152 §8), and a
    registration with no declaration in the registry names a tool nothing can
    invoke. Neither half is useful alone and either alone is a bug, so this type
    makes them un-separable by the composition root that wires them.

    **How a tool comes to be registered against a connected account is
    `tools/`-internal and contracted nowhere** (ADR-0152 §10). This value is that
    registration act's whole result, and the two functions below are the whole of
    the act.

    Attributes:
        definition: The tool's declaration, as the registry will hold it.
        implementation: The callable bound to it — an
            :class:`~ai_assistant.tools.invocation.EgressToolImplementation`,
            because a transport may re-derive nothing the ruling fixed (ADR-0148
            §4) and so has to be handed the binding.
        registration: The connected account and the endpoint, as the binding seam
            and the transport both read them. The **same object** the transport
            holds, so the reference the transport compares a binding against and
            the reference the seam reads a record by cannot come apart.
    """

    definition: ToolDefinition
    implementation: EgressToolImplementation
    registration: EgressRegistration


def build_send_email_integration(
    *,
    connection: str,
    endpoint: str,
    records: ConnectionRecords,
    secrets: Secrets,
    transport: OutboundTransport,
) -> EgressIntegration:
    """Register ``email`` against one connected account (ADR-0148 §6, ADR-0152 §10).

    **The one place in production a transport is constructed.** Issue #83's third
    bullet asks whether "the client is constructed centrally at the seam so the
    policy cannot be bypassed per integration", and this function is the answer for
    the whole tree: the transport is built here, handed to the tool as a
    :class:`~ai_assistant.tools.send_email.BoundTransport`, and reachable from
    nowhere else.

    **The endpoint is parsed here and then never used parsed.** Parsing is a
    fail-fast on the operator's configuration — a deployment naming a scheme this
    seam does not pin should not start and then fail at a send. What the transport
    compares per call is the binding's endpoint against this registration's *as
    text, before parsing* (ADR-0154's condition 5), so two spellings of one host
    stay two endpoints; the parse here changes nothing about that comparison and
    only decides whether the text is one this seam will ever open.

    **The fail-fast is exactly as strong as that grammar, which is weaker than it
    reads.** ``parse_smtp_endpoint`` checks the scheme, refuses a path, query,
    fragment or userinfo, and reads a port — but it does not validate the authority
    at all, so a doubled port or a non-hostname survives it (**#1158**, the second
    of the three defects ADR-0154 §6 records for that function; **#1147** is the
    first). Such an endpoint therefore *does* start a deployment and fails at the
    connection attempt, after a credential read. Neither is a route to an
    unintended host — the endpoint is what the operator configured and the
    transport pins the text against itself — and both are named here rather than
    left for a reader to infer a guarantee this function does not make.

    Args:
        connection: The connection reference this tool is registered against — a
            reference the provisioner already minted (ADR-0151 §3). Selecting among
            existing references is not minting one, proposing one or predicting
            one, which is what that clause governs.
        endpoint: The submission endpoint the tool is configured to use, in one of
            the two schemes :mod:`ai_assistant.tools.egress` pins.
        records: The connection store, read once per call by the seam and twice
            around the credential read by the transport (ADR-0148 §6). The **same**
            store object the provisioner writes, so a provisioning act cannot
            commit a revision this path could not yet see.
        secrets: The ``INTEGRATION``-scoped reading face (ADR-0125 §8). Never a
            ``SecretStore``: a transport handed a writing face could delete the
            credential it reads.
        transport: The injected capability of reaching the world (ADR-0191 §1),
            **required**. It used to be an optional keyword whose absence left the
            transport's own default — so a deployment that passed nothing reached
            the world through a default argument, which is the state ADR-0191 §3
            calls "an ambient capability wearing an injection's clothes". The one
            place that constructs the real implementation is
            ``app/composition.py`` (§3); a test hands
            :class:`~ai_assistant.testing.FakeOutboundTransport` by that same
            route, and there is no other route.

    Returns:
        The declaration, the callable and the registration as one value.

    Raises:
        TransportPinError: If ``endpoint`` is not a form this seam pins — an
            unknown scheme, a missing host, an unusable port. The same class the
            transport raises for the same fact, so a deployment reads one error
            for one mistake whether it is caught at startup or at a send.
    """
    # Fail-fast only; the parsed value is deliberately discarded. See above.
    parse_smtp_endpoint(endpoint)
    registration = EgressRegistration(
        tool_id=EMAIL.id, reference=connection, transport_endpoint=endpoint
    )
    return EgressIntegration(
        definition=EMAIL,
        implementation=SendEmail(
            SmtpEgressTransport(
                registration=registration,
                records=records,
                secrets=secrets,
                transport=transport,
            )
        ),
        registration=registration,
    )


# --- the configured search integration (ADR-0231 §5, §17) ---------------


@dataclass(frozen=True, slots=True)
class WebSearchIntegration:
    """One configured search integration: its searcher and its registration.

    The two travel together because they are one decision, exactly as
    :class:`EgressIntegration`'s three do — and with **one member fewer, which is the
    whole of ADR-0231 §5's design**. There is no ``definition`` here to put in a
    registry: the search integration is "registered at the egress seam against a
    connected account, and in no ``ToolRegistry``", so a composition root that wired
    this value could not accidentally advertise a capability for it. What the binding
    seam needs is the registration; what the turn needs is the searcher; and nothing
    needs a registry entry.

    Attributes:
        searcher: The ``WebSearcher`` a servicer drives. It carries the declaration by
            value and compares against it on every call (ADR-0029 §2, ADR-0231 §6).
        registration: The connected account and the origin, as the binding seam reads
            them. The **same object** the transport inside ``searcher`` holds, so the
            origin a ruled call is pinned against and the reference a record is read by
            cannot come apart.
    """

    searcher: WebSearchEgress
    registration: EgressRegistration


def build_web_search_integration(  # noqa: PLR0913 — one parameter per injected seam ADR-0231 §5, §6 and §15 name, plus the account's two configured facts, the three bounds §5 adds and ADR-0236 §1's per-call figure; each is one thing a deployment supplies on its own
    *,
    connection: str,
    origin: str,
    records: ConnectionRecords,
    secrets: Secrets,
    transport: OutboundTransport,
    ledger: InvocationLedger,
    gate: SpendGate,
    max_results: int,
    max_result_chars: int,
    max_response_bytes: int,
    cost_per_call: Decimal | None = None,
    cost_currency: str | None = None,
) -> WebSearchIntegration:
    """Register the web search against one connected account (ADR-0231 §5, §17).

    **The one place in production a searcher is constructed**, and the only site under
    ``src/ai_assistant`` — the answer for this integration to the question issue #83
    asks of the mail one: the exchange is built here, handed to the searcher's
    transport, and reachable from nowhere else.

    **The origin is parsed here and then never used parsed.** Parsing is a fail-fast on
    the operator's configuration — a deployment naming an origin ADR-0231 §8 will not
    canonicalise should not start and then fail at a search. What the transport
    compares per call is the ruled call's origin against this registration's *as text,
    before parsing* (ADR-0154's condition 5), so two spellings of one host stay two
    origins; the parse here changes nothing about that comparison and only decides
    whether the text is one this seam will ever open. Unlike ``email``'s, this
    fail-fast is exactly as strong as it reads: ADR-0231 §8's grammar validates the
    authority, so #1147's and #1158's escapes have no counterpart here.

    **Nothing is registered in a ``ToolRegistry``, and there is no parameter through
    which it could be** (§5). This function returns no ``definition`` and
    :func:`build_default_registry` takes no search argument, so "the declaration is
    absent from ``capabilities()`` and ``all_tools()``" is a property of the two
    signatures rather than of a line somebody remembered not to write.

    Args:
        connection: The connection reference the search is registered against — a
            reference the provisioner already minted (ADR-0151 §3). Selecting among
            existing references is not minting one, proposing one or predicting one,
            which is what that clause governs.
        origin: The one origin the connected account names, as
            ``https://host[:port]`` (ADR-0231 §5, §8). The transport pins every call to
            exactly this text and opens a channel to no other.
        records: The connection store, read once per call by the binding seam and twice
            around the credential read by the transport (ADR-0148 §6). The **same**
            store object the provisioner writes, so a provisioning act cannot commit a
            revision this path could not yet see.
        secrets: The ``INTEGRATION``-scoped reading face (ADR-0125 §8). Never a
            ``SecretStore``: a transport handed the writing face could delete the
            credential it reads.
        transport: The injected capability of reaching the world (ADR-0191 §1),
            **required**. The one place that constructs the real implementation is
            ``app/composition.py``; a test hands
            :class:`~ai_assistant.testing.FakeOutboundTransport` by that same route,
            and there is no other route.
        ledger: The ``InvocationLedger`` the searcher claims and completes through
            (ADR-0192 §1, §3) — the same object the composition root wires as
            ``AuditTrail`` and ``InvocationCompleter``.
        gate: The ``SpendGate`` every search is admitted by, before the claim
            (ADR-0194 §3) — the same object again, because all four read the same rows
            and two holders keyed by them could disagree about a total (ADR-0194 §5).
        max_results: ``Settings.search_max_results``.
        max_result_chars: ``Settings.search_max_result_chars``.
        max_response_bytes: ``Settings.search_max_response_bytes``.
        cost_per_call: ``Settings.web_search_cost_per_call`` — what one search costs
            this deployment, as the operator's own figure (ADR-0236 §1). Passed
            through from the composition root unchanged; **this function is the only
            place in production where it becomes a ``ToolCost``**, and it becomes one
            on a declaration built per registration rather than by editing
            :data:`~ai_assistant.tools.web_search.WEB_SEARCH`.
        cost_currency: ``Settings.web_search_cost_currency`` — the ISO-4217 code that
            figure is denominated in (ADR-0236 §1). Set with ``cost_per_call`` or not
            at all; with neither, the registered declaration keeps ``WEB_SEARCH``'s
            own ``UNKNOWN`` cost, which is the state ADR-0236 §4 governs.

    Returns:
        The searcher and the registration as one value.

    Raises:
        TransportPinError: If ``origin`` is not a form this seam pins. The same class
            the transport raises for the same fact, so a deployment reads one error for
            one mistake whether it is caught at startup or at a search.
        ValueError: If a bound is outside ADR-0231 §5's stated domain for it, or if
            the declared cost is outside ADR-0236 §2's — half a pair, a non-finite,
            negative or uncountable amount, or a malformed currency code.
            ``Settings`` refuses each at load; this states the same rules at the one
            place a searcher can be built without going through it.
    """
    # Fail-fast only; the parsed value is deliberately discarded. See above.
    parse_https_origin(origin)
    # **The per-registration declaration ADR-0236 §1 requires, and never a mutation
    # of the module constant.** A permission decision is recorded against the
    # definition that was in force (ADR-0016 §1's ``frozen=True`` argument), so a
    # shared constant whose ``cost`` was rewritten at start-up would be the back door
    # that clause names. Where the pair is unset the constant itself is registered,
    # because ADR-0236 §4's state is exactly what it already declares — and building
    # an equal copy of it would make ``WEB_SEARCH`` no longer the object a reader can
    # compare against.
    cost = checked_per_call_cost(cost_per_call, cost_currency)
    declaration = WEB_SEARCH if cost is None else WEB_SEARCH.model_copy(update={"cost": cost})
    registration = EgressRegistration(
        tool_id=WEB_SEARCH_ID, reference=connection, transport_endpoint=origin
    )
    return WebSearchIntegration(
        searcher=WebSearchEgress(
            transport=HttpsEgressTransport(
                registration=registration,
                records=records,
                secrets=secrets,
                exchange=HttpsExchange(transport=transport, max_response_bytes=max_response_bytes),
            ),
            ledger=ledger,
            gate=gate,
            max_results=max_results,
            max_result_chars=max_result_chars,
            declaration=declaration,
        ),
        registration=registration,
    )


# --- the configured forecast integration (ADR-0260 §6, §12) -------------


@dataclass(frozen=True, slots=True)
class ForecastIntegration:
    """One configured forecast integration: its forecaster and its registration.

    :class:`WebSearchIntegration`'s shape one kind along, and with the same member
    missing for the same reason. There is no ``definition`` here to put in a registry:
    ADR-0260 §1 registers the forecast integration "at the egress seam against the
    configured connection and in **no** ``ToolRegistry``", so a composition root that
    wired this value could not accidentally advertise a capability for it. What the
    binding seam needs is the registration; what the turn needs is the forecaster; and
    nothing needs a registry entry.

    Attributes:
        forecaster: The ``Forecaster`` the weather pull drives (ADR-0324 §5:4). It
            carries the declaration by value and compares against it on every call
            (ADR-0029 §2, ADR-0260 §6), and claims and completes each call's
            ``InvocationLedger`` row (ADR-0324 §5:8).
        registration: The configured connection and the origin, as the binding seam
            reads them. The **same object** the transport inside ``forecaster`` holds,
            so the origin a ruled call is pinned against and the reference a record is
            read by cannot come apart.
    """

    forecaster: ForecastEgress
    registration: EgressRegistration


def build_forecast_integration(  # noqa: PLR0913 — one parameter per injected seam ADR-0260 §6 and ADR-0324 §5:8 name, plus the account's two configured facts, the place §3 makes the forecaster's own, the three bounds §11 adds and its per-call figure; each is one thing a deployment supplies on its own
    *,
    connection: str,
    origin: str,
    latitude: float,
    longitude: float,
    records: ConnectionRecords,
    transport: OutboundTransport,
    ledger: InvocationLedger,
    max_days: int,
    max_day_chars: int,
    max_response_bytes: int,
    cost_per_call: Decimal | None = None,
    cost_currency: str | None = None,
) -> ForecastIntegration:
    """Register the forecast read against one configured provider (ADR-0260 §6, §12).

    **The one place in production a forecaster is constructed**, and the only site
    under ``src/ai_assistant`` — :func:`build_web_search_integration`'s answer one kind
    along: the exchange is built here, handed to the forecaster's transport, and
    reachable from nowhere else.

    **The origin is parsed here and then never used parsed.** Parsing is a fail-fast on
    the operator's configuration — a deployment naming an origin this seam will not
    canonicalise should not start and then fail at a read. What the transport compares
    per call is the ruled call's origin against this registration's *as text, before
    parsing* (ADR-0154's condition 5), so two spellings of one host stay two origins.

    **A ledger is taken and no spend gate** (ADR-0324 §5:8): the weather pull's attempt
    and outcomes are its ``InvocationLedger`` claim and completion, as the searcher's
    are, so the forecaster is handed the ledger and claims through it. ADR-0260 §6 names
    no admission and ADR-0324 §5:8 names only the ledger, so no gate is taken. What the
    configured cost pair reaches is the **declaration**, which is what ADR-0236 §4's
    unknown-cost floor reads at the ruling.

    **Keyless, and this is where that is fixed** (ADR-0344 §2:3; ADR-0325 §2:1, §2:2).
    The forecast's provider is Open-Meteo, which takes no credential, so this function
    takes no ``Secrets`` face and constructs its
    :class:`~ai_assistant.tools.egress.HttpsEgressTransport` with none. That transport
    reads the connection record once, reads no credential, and refuses a record that
    names a slot. The shape is this code's: no record, binding, ``Settings`` value or
    remote answer chooses it.

    **Nothing is registered in a ``ToolRegistry``, and there is no parameter through
    which it could be** (ADR-0260 §1). This function returns no ``definition`` and
    :func:`build_default_registry` takes no forecast argument, so "the declaration is
    absent from ``capabilities()`` and ``all_tools()``" is a property of the two
    signatures rather than of a line somebody remembered not to write.

    Args:
        connection: The connection reference the forecast read is registered against —
            a reference the provisioner already minted (ADR-0151 §3). The owner made
            it by ADR-0325's keyless act, supplying an identity alone (ADR-0344 §3:2);
            its record names no credential slot, and one that does is refused at the
            read.
        origin: The one origin the configured provider names, as ``https://host[:port]``
            (ADR-0260 §6). The transport pins every call to exactly this text and opens
            a channel to no other.
        latitude: ``Settings.forecast_latitude`` — the place this deployment reads its
            forecast for (ADR-0260 §3, §11).
        longitude: ``Settings.forecast_longitude``, likewise.
        records: The connection store, read once per call by the binding seam and once
            by the keyless transport, as the last read before the first byte is
            transmitted (ADR-0325 §2:5). The **same** store object the provisioner
            writes, so a provisioning act cannot commit a revision this path could not
            yet see.
        transport: The injected capability of reaching the world (ADR-0191 §1),
            **required**. The one place that constructs the real implementation is
            ``app/composition.py``; a test hands
            :class:`~ai_assistant.testing.FakeOutboundTransport` by that same route,
            and there is no other route.
        ledger: The ``InvocationLedger`` the forecaster claims and completes each
            read through (ADR-0324 §5:8, ADR-0192 §1, §3).
        max_days: ``Settings.forecast_max_days``.
        max_day_chars: ``Settings.forecast_max_day_chars``.
        max_response_bytes: ``Settings.forecast_max_response_bytes``.
        cost_per_call: ``Settings.forecast_cost_per_call`` — what one forecast read
            costs this deployment, as the operator's own figure (ADR-0236 §1, ADR-0260
            §11). Passed through from the composition root unchanged; **this function
            is the only place in production where it becomes a ``ToolCost``**, and it
            becomes one on a declaration built per registration rather than by editing
            :data:`~ai_assistant.tools.forecast.FORECAST_READ`.
        cost_currency: ``Settings.forecast_cost_currency`` — the ISO-4217 code that
            figure is denominated in. Set with ``cost_per_call`` or not at all; with
            neither, the registered declaration keeps ``FORECAST_READ``'s own
            ``UNKNOWN`` cost, which is the state ADR-0236 §4 governs.

    Returns:
        The forecaster and the registration as one value.

    Raises:
        TransportPinError: If ``origin`` is not a form this seam pins. The same class
            the transport raises for the same fact, so a deployment reads one error for
            one mistake whether it is caught at startup or at a read.
        ValueError: If a bound or a coordinate is outside ADR-0260 §11's stated domain
            for it, or if the declared cost is outside ADR-0236 §2's — half a pair, a
            non-finite, negative or uncountable amount, or a malformed currency code.
            ``Settings`` refuses each at load; this states the same rules at the one
            place a forecaster can be built without going through it.
    """
    # Fail-fast only; the parsed value is deliberately discarded. See above.
    parse_https_origin(origin)
    # **The per-registration declaration ADR-0236 §1 requires, and never a mutation of
    # the module constant.** A permission decision is recorded against the definition
    # that was in force (ADR-0016 §1's `frozen=True` argument), so a shared constant
    # whose `cost` was rewritten at start-up would be the back door that clause names.
    cost = checked_per_call_cost(cost_per_call, cost_currency)
    declaration = FORECAST_READ if cost is None else FORECAST_READ.model_copy(update={"cost": cost})
    registration = EgressRegistration(
        tool_id=FORECAST_READ_ID, reference=connection, transport_endpoint=origin
    )
    return ForecastIntegration(
        forecaster=ForecastEgress(
            transport=HttpsEgressTransport(
                registration=registration,
                records=records,
                # Keyless (ADR-0344 §2:3): no `Secrets` face, so no credential is read
                # and a record naming a slot is refused (ADR-0325 §2:1, §2:3).
                secrets=None,
                exchange=HttpsExchange(transport=transport, max_response_bytes=max_response_bytes),
            ),
            ledger=ledger,
            latitude=latitude,
            longitude=longitude,
            max_days=max_days,
            max_day_chars=max_day_chars,
            declaration=declaration,
        ),
        registration=registration,
    )


# --- the configured simulated booking integration (ADR-0273 §1, §10) ---


@dataclass(frozen=True, slots=True)
class SimulatedBookingIntegration:
    """One configured simulated booking provider: its two tools and its durable state.

    :class:`EgressIntegration` **twice over**, and the plural is the whole of ADR-0273
    §1: the provider registers *"exactly two ``ToolDefinition``s — an **availability
    read** and a **booking act** — and nothing else"*, and both go *"in the
    ``ToolRegistry`` as well as the seam's registration table, which is the email
    integration's shape and deliberately not the forecast read's"*. Here the planner
    naming the capability **is** the requirement: M33 is the planner proposing a
    booking, the user confirming it and the driver dispatching it, and a capability no
    planner can name has no walkthrough at all.

    The three travel together for :class:`EgressIntegration`'s reason, one integration
    on: a declaration in the registry with no matching registration is a tool the
    binding seam refuses on every call, and a registration with no declaration names a
    tool nothing can invoke.

    Attributes:
        availability: The read, its callable and its registration.
        booking: The act, its callable and its registration.
        store: The durable state both halves of §2 live in. Held here so the
            composition root can register its ``close`` in the ordered shutdown path
            (ADR-0042 §2), and for no other reason — nothing else reads it.
    """

    availability: EgressIntegration
    booking: EgressIntegration
    store: SqliteBookingStore


def build_simulated_booking_integration(  # noqa: PLR0913 — one parameter per injected seam and per configured fact ADR-0273 §1 and §5 name; each is one thing a deployment supplies on its own
    *,
    connection: str,
    endpoint: str,
    records: ConnectionRecords,
    secrets: Secrets,
    store_path: Path | str,
    available_from: date | str,
    available_to: date | str,
    price_amount: Decimal | int | str,
    price_currency: str,
    charge_amount: Decimal | int | str,
    charge_currency: str,
    retained_records: int,
    indeterminate_date: date | str | None = None,
) -> SimulatedBookingIntegration:
    """Register the simulated booking provider against one connection (ADR-0273 §1).

    **The one place in production this provider is constructed**, and the only site
    under ``src/ai_assistant`` — :func:`build_forecast_integration`'s shape, which is
    what §1 requires: *"a reference integration built by a single factory in
    ``tools/builtin.py``, in ``build_forecast_integration``'s shape, and wired from
    ``app/composition.py`` alone"*.

    **No transport is taken and there is no parameter through which one could be**
    (§3). The provider opens no socket, resolves no name and performs no HTTP exchange,
    so the injection route by which the real and the fake transport both reach
    production code does not reach it at all — a property of this signature rather
    than of a line somebody remembered not to write.

    **The endpoint is parsed here and then never used parsed**, exactly as the mail,
    search and forecast factories parse theirs: a fail-fast on the operator's
    configuration. What the four conditions compare per call is the ruled call's origin
    against this registration's *as text, before parsing* (ADR-0154's condition 5), so
    two spellings of one host stay two origins.

    **It registers only against a connection the user provisioned** by ADR-0149 §4's
    explicit act, supplying an identity and a credential the simulated provider
    **accepts and does not use** (§1, ADR-0260 §12). **No connection, credential,
    identity, reference or endpoint is fabricated, defaulted or inferred to make
    registration succeed**: this function is handed a reference and an endpoint, and a
    deployment that named neither reaches it not at all.

    **The two registrations name one reference and one endpoint and two tool ids.**
    ``RegistrationTable`` refuses two registrations for one *id*, which is ADR-0148
    §6's one-account clause and is untouched here: one account, two tools bound to it.

    Args:
        connection: The connection reference both tools are registered against — a
            reference the provisioner already minted (ADR-0151 §3).
        endpoint: The one HTTPS origin the connected account names, as
            ``https://host[:port]``. Nothing is transmitted to it (§3); it is what the
            binding is pinned to and what the four conditions compare.
        records: The connection store, read once per call by the binding seam and twice
            around the credential read by :class:`~ai_assistant.tools.booking
            .BoundConnection` (ADR-0148 §6). The **same** store object the provisioner
            writes.
        secrets: The ``INTEGRATION``-scoped reading face (ADR-0125 §8).
        store_path: Where the provider's durable state lives — under the deployment's
            data directory (§2), so ``ai-assistant-purge`` destroys it with every other
            store.
        available_from: The first day the provider has a stay for (§5).
        available_to: The last.
        price_amount: The whole price the availability read quotes (ADR-0267 §3).
        price_currency: Its ISO-4217 code (ADR-0267 §1).
        charge_amount: The whole amount a booking charges (ADR-0271 §2). **Not required
            to equal ``price_amount``**: §5's disagreeing-charge configuration is the
            case ADR-0271 §3 wrote a finding for.
        charge_currency: Its ISO-4217 code, independently configurable.
        retained_records: §2's record bound, an integer ``n >= 1`` (§5).
        indeterminate_date: The one day whose booking commits and then reports that it
            may have committed, so §4's ``INDETERMINATE`` outcome is producible by a
            production component.

    Returns:
        The two integrations and the store as one value.

    Raises:
        TransportPinError: If ``endpoint`` is not a form this seam pins. The same class
            the other factories raise for the same fact.
        BookingConfigurationError: If any configured amount, currency, day or bound is
            outside ADR-0273 §5's domain for it. ``Settings`` refuses each at load;
            this states the same rules at the one place a provider can be built without
            going through it.
        BookingStoreError: If the store cannot be opened or initialised.
    """
    # Fail-fast only; the parsed value is deliberately discarded. See above.
    parse_https_origin(endpoint)
    catalogue = BookingCatalogue.checked(
        available_from=available_from,
        available_to=available_to,
        price_amount=price_amount,
        price_currency=price_currency,
        charge_amount=charge_amount,
        charge_currency=charge_currency,
        retained_records=retained_records,
        indeterminate_date=indeterminate_date,
    )
    store = SqliteBookingStore(path=store_path, retained=catalogue.retained_records)
    read_registration = EgressRegistration(
        tool_id=BOOKING_AVAILABILITY.id, reference=connection, transport_endpoint=endpoint
    )
    act_registration = EgressRegistration(
        tool_id=BOOKING_ACT.id, reference=connection, transport_endpoint=endpoint
    )
    return SimulatedBookingIntegration(
        availability=EgressIntegration(
            definition=BOOKING_AVAILABILITY,
            implementation=SimulatedAvailabilityRead(
                connection=BoundConnection(
                    registration=read_registration, records=records, secrets=secrets
                ),
                catalogue=catalogue,
            ),
            registration=read_registration,
        ),
        booking=EgressIntegration(
            definition=BOOKING_ACT,
            implementation=SimulatedBookingAct(
                connection=BoundConnection(
                    registration=act_registration, records=records, secrets=secrets
                ),
                catalogue=catalogue,
                store=store,
            ),
            registration=act_registration,
        ),
        store=store,
    )


def egress_registrations(
    integration: EgressIntegration | None,
    search: WebSearchIntegration | None = None,
    forecast: ForecastIntegration | None = None,
    booking: SimulatedBookingIntegration | None = None,
) -> RegistrationTable:
    """Return the binding seam's registration table for what is configured.

    The seam's half of the same fact :func:`build_default_registry` uses for the
    registry's half, so a composition root cannot wire one without the other. An
    absent integration yields an **empty** table, which is not an inert value: it
    is what makes ADR-0152 §8's mis-registration refusal reachable, so a tool
    declaring either §3 keyword while bound to no connected account is refused
    rather than quietly answered "not an egress call".

    **The search's and the forecast read's registrations go in this same table and in
    no registry** (ADR-0231 §5, ADR-0260 §1), which is what makes ``EgressBinder.bind``
    able to derive a binding for either: ``EgressBindingSeam._registered`` performs the
    registry-original comparison "only where the registry holds a definition for the
    id", and then
    returns the **egress** registration. So the two halves of what "registered" has
    meant since leg 12 come apart exactly here, and this function is where the half
    this kind needs is supplied.

    Args:
        integration: The configured mail integration, or ``None`` where a deployment
            configured none.
        search: The configured search integration, or ``None`` likewise.
        booking: The configured simulated booking provider, or ``None`` likewise
            (ADR-0273 §1). It contributes **two** registrations rather than one, which
            is the only respect in which it differs here: §1 registers exactly two
            declarations, both at this seam and both in the registry.
        forecast: The configured forecast integration, or ``None`` likewise
            (ADR-0260 §6). Separate parameters and not one sequence, because these are
            independent configuration facts: a deployment may configure any of them,
            all of them or none, and a caller passing a list could pass two of one
            kind, which :meth:`RegistrationTable.register` would then refuse at startup
            rather than at the type.

    Returns:
        A table holding the registration of each configured integration, or an empty
        one.
    """
    configured = (
        registration
        for registration in (
            None if integration is None else integration.registration,
            None if search is None else search.registration,
            None if forecast is None else forecast.registration,
            None if booking is None else booking.availability.registration,
            None if booking is None else booking.booking.registration,
        )
        if registration is not None
    )
    return RegistrationTable(configured)


# --- the factory --------------------------------------------------------


def build_default_registry(
    *,
    now: Clock = _utcnow,
    egress: EgressIntegration | None = None,
    booking: SimulatedBookingIntegration | None = None,
    ledger: InvocationLedger,
    gate: SpendGate,
) -> InMemoryToolRegistry:
    """Return the populated one-object registry+invoker the composition root wires (ADR-0048 §3).

    One factory returns the canonical
    :class:`~ai_assistant.tools.registry.InMemoryToolRegistry` — both
    ``ToolRegistry`` and ``ToolInvoker`` over one id→``(definition, callable)``
    map (ADR-0029 §1). The composition root injects the single returned object as
    both the selecting ``registry`` and the acting ``invoker`` (ADR-0029 §8), so
    the id selection reports and the id ``invoke`` acts on cannot come apart.

    Which tools exist, and each ``(definition, callable)`` binding, stays inside
    `tools/` (ADR-0016 §5): the caller supplies only the injected dependencies a
    tool needs and takes back a ready registry.

    Args:
        now: Clock ``current_time`` reads; defaults to ``datetime.now(UTC)``.
            Injectable so a test is deterministic.
        ledger: The ``InvocationLedger`` the returned invoker claims and
            completes through (ADR-0192 §1, §3), passed straight to
            :class:`~ai_assistant.tools.registry.InMemoryToolRegistry` — required
            there and so required here, because the consume is unconditional. The
            composition root supplies the one object it also wires as
            ``AuditTrail`` and ``InvocationCompleter`` (ADR-0192 §9).
        gate: The ``SpendGate`` the returned invoker admits through, before the
            claim (ADR-0194 §3), passed straight to ``InMemoryToolRegistry`` —
            required there and so required here, because the admission is
            unconditional. The composition root supplies the **same** object it
            wires as ``AuditTrail``, ``InvocationCompleter`` and ``SpendLedger``:
            all four read the same rows, and two holders keyed by them could
            disagree about a total (ADR-0194 §5).
        booking: The configured simulated booking provider, or ``None`` where a
            deployment configured none (ADR-0273 §1). **Both** of its declarations are
            registered here as well as at the egress seam, which is the email
            integration's shape and deliberately **not** the forecast read's: ADR-0260
            §1 keeps the forecast read out of every registry because *"a registry entry
            would put its capability in front of the planner"*, and **here the opposite
            is the requirement** — M33 is the planner proposing a booking. A lane that
            reads ADR-0260 §1 as a rule about egress integrations in general has read a
            clause written about a read that no user asks for.
        egress: The one configured egress integration, or ``None`` where a
            deployment configured none. **Conditional contents, and ADR-0048 §3
            permits them**: it fixes that "which tools exist, and the
            ``(definition, callable)`` binding of each, stays inside `tools/`" and
            that "the composition root supplies only the injected dependencies a
            tool needs", which is exactly what this parameter is — the dependency
            ``email`` needs is a connected account, and a deployment that has
            not named one has not supplied it. Registering the tool anyway would
            put a declaration in front of the selection stage that the binding seam
            refuses on every call (ADR-0152 §8): a capable-looking tool that can
            never succeed, which ADR-0144 §4's preference sequence would still rank
            and offer.

    Returns:
        A registry holding ``current_time``, and ``email`` where one is
        configured — ready to select from and invoke. **No memory tool is among
        them** (ADR-0208 §1), and no lane re-binds one under any id without an ADR
        deciding the question ADR-0208 leaves to #1732.
    """
    tools: list[tuple[ToolDefinition, BoundImplementation]] = [
        (CURRENT_TIME, CurrentTime(now=now)),
    ]
    if egress is not None:
        tools.append((egress.definition, egress.implementation))
    if booking is not None:
        tools.append((booking.availability.definition, booking.availability.implementation))
        tools.append((booking.booking.definition, booking.booking.implementation))
    return InMemoryToolRegistry(tools, ledger=ledger, gate=gate)


__all__ = [
    "CURRENT_TIME",
    "CurrentTime",
    "EgressIntegration",
    "ForecastIntegration",
    "SimulatedBookingIntegration",
    "WebSearchIntegration",
    "build_default_registry",
    "build_forecast_integration",
    "build_send_email_integration",
    "build_simulated_booking_integration",
    "build_web_search_integration",
    "egress_registrations",
]
