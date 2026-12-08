"""The acting stage: a round's allowed calls run, claimed and recorded (ADR-0306 §5).

One orchestration-local phase module, of the kind
:class:`~ai_assistant.orchestration.recall.RecallStage` is (ADR-0309 §2:2). It holds the
holder that binds stores for a pass (:class:`~ai_assistant.orchestration.bound_stores.BoundStores`),
an injected ``ToolInvoker``, a seam onto the assistant's own records, and the
composition root's call deadline, and it is **not a Protocol**. It calls no
model and decides nothing about whether a call should run: authorizing has done that,
and acting is handed only the calls it allowed.

**In parallel, with no model** (§5:1). Every call of the round starts at once, and each
comes back done, not done with its reason, or unknown.

**Claimed before it runs** (§5:2 to §5:4). A call to a capability whose effect is the
world, and a call to one that is not safe to repeat, gets an effect record. Acting
claims it through :meth:`~ai_assistant.core.protocols.PlanStore.claim_activation_effect`
before the call runs, and the store decides the stop, the duplicate backstop and the
write in one indivisible step. ``match`` is supplied here and never read from a story
by the store (§6:3): for a call that is not safe to repeat, the round's activation and
the activations of the episodes in its stories as they stood when the round was
authorized; for every other claim, ``None``. A stopped activation's claim raises
``ClaimStopped`` and the call is not done; an ``already_done`` answer refuses it the
same way, and nothing runs.

**A call that runs under an approval spends it** (ADR-0321 §4:10, ADR-0361 §5:5). Acting
knows one by its decision's ``approval``. It gets an effect record whatever its
capability, and under a ticket the record names the request, so the claim spends the
ticket in the same indivisible step: one already spent comes back refused, and the call
is not done, with the reason, and never run. A call whose approval was given to another
activation is not done either, before anything is claimed: only the work holding the
approval's input uses its ticket (ADR-0361 §5:6). A deliberate repeat under an approval
is claimed with both marks, which is how the store admits ADR-0321 §6:2's retry.

**A call that comes back needing you** (ADR-0321 §5:5, #2845). A runner on the
own-records seam may answer :class:`~ai_assistant.orchestration.remembering.NeedsYou`:
nothing was written, and what the call would write needs the user's yes first. Acting
finishes its record not done, with a code-owned reason, and reports it as
``needs_you``, carrying the assertions its question will show it replacing
(:attr:`ActedCall.replaces`). No runner answers it since ``remember``'s write-time ask
retired with ADR-0328 §13's interim (#3407).

**A call refused on the assistant's own records, with its reason** (ADR-0338 §8:7). A
runner may answer :class:`~ai_assistant.orchestration.person_calls.NotDone`: it wrote
nothing, and planning is owed why. Acting finishes its record not done and reports it
not done with that reason, which is the runner's code-owned words.

**Two routes to run** (§3:3, §5:7). A call whose effect is the assistant's own records
runs directly against the store it reaches, through :class:`OwnRecordsCalls`, and is
awaited to its end: no deadline and no cancellation cuts it short. Every other call goes
through ``ToolInvoker``, whose invocation ledger claim and completion are its attempt
(ADR-0192 §3); where the call also has an effect record, that record was claimed before
the invocation and names the deciding decision, which names it.

**Finished as it happens** (§5:5). The outcome the call ended with is written onto its
record: ``succeeded`` is done, ``failed`` not done with a code-owned reason, and
``indeterminate`` unknown. **An unknown outcome is never retried, done another way, or
reported as done** (§5:13); nothing here retries anything. A call cancelled mid-flight
leaves its record unfinished: acting cannot read what the invocation ledger recorded,
and an unfinished record is never resolved by guessing (§5:6).

**Where a result goes** (§5:14 to §5:15). Acting mints an id for every result a done
call brings, which the result's R label names (ADR-0307 §5:1, ADR-0308 §6:1). A result
declared to carry no outside text goes to planning whole. A result that may carry
outside text and came back through ``ToolInvoker`` is one record whose writer is not
known, so it goes to a digest: acting holds it in its part of the working episode,
:class:`~ai_assistant.orchestration.held_results.HeldResults`, as it arrived and under
its id, as soon as it records it, and the :class:`ActedCall` carries the id and never
the content (ADR-0308 §6:1, §6:3, §6:5).

**A result of the assistant's own records** (ADR-0306 §5:14, §5:16, ADR-0308 §6:2). A
runner on the own-records seam that reads records whose sources differ, such as a memory
search, answers :class:`HeldByIds`: what goes to planning, and the ids of the records
whose stored source is outside, which acting holds by id under the result's id for a
digest to fetch (ADR-0282 §2:3-§2:4). Any other result of the assistant's own records
that may carry outside text is held whole as it arrived and routed to a digest, the
conservative direction.

**The follow-up** (ADR-0308 §6:6-§6:7). Its runner answers :class:`NamedResult`, the
result the call names. Acting looks it up in the held results and offers that result, as
held, to a digest again under the follow-up's own decision, so the digest answers the
follow-up's *looking for*. It mints no result and holds nothing again, and the outcome
carries the named result's id. A follow-up naming a result with nothing held is not
done, with the reason.

**Every record it claims carries its work's home** (ADR-0383 §4:1, ADR-0386 §5:1): the
home whom the work is for gives, which the caller hands :meth:`ActingStage.act` and no
model sets (§4:6). A home no write may carry, a work's for a person the hub knows but
does not admit, is refused by every member that would claim it before anything is
written (ADR-0386 §6), so acting claims nothing for it: the call is not done, with the
reason a refusal before the call carries, and never run (ADR-0383 §2:3).

**It logs stage and code-owned reason only**, never arguments or results (ADR-0275 §8).
"""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Protocol, cast, runtime_checkable
from uuid import uuid4

import structlog
from pydantic import ValidationError

from ai_assistant.core.clock import checked_clock
from ai_assistant.core.errors import (
    AuditError,
    ClaimStopped,
    SpendError,
    ToolBindingError,
)
from ai_assistant.core.types import (
    ActivationEffect,
    ActivationEffectClaim,
    CapabilityEffect,
    CapabilityResult,
    EgressBinding,
    Memory,
    RecordHome,
    TapOnCard,
    TicketClaim,
    ToolCall,
    ToolFailure,
    ToolFailureKind,
    ToolOutcome,
    ToolResult,
    canonical_json_bytes,
    home_may_be_written,
    score_may_be_stored,
)
from ai_assistant.orchestration.activation_cleanup import drain_registered
from ai_assistant.orchestration.held_results import HeldResult
from ai_assistant.orchestration.person_calls import NotDone
from ai_assistant.orchestration.remembering import NeedsYou

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping, Sequence

    from ai_assistant.core.protocols import PlanStore, ToolInvoker
    from ai_assistant.core.types import (
        FrozenJson,
        FrozenJsonValue,
        Score,
        Sight,
        ToolDefinition,
    )
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.held_results import HeldResults

__all__ = [
    "REFUSED_BEFORE_IT_RAN",
    "TICKET_CLAIM_TEXT",
    "ActedCall",
    "ActedOutcome",
    "ActedRound",
    "ActingStage",
    "AuthorizedCall",
    "AuthorizedRound",
    "HeldByIds",
    "NamedResult",
    "OwnRecordsAnswer",
    "OwnRecordsByCapability",
    "OwnRecordsCalls",
    "ResultRoute",
    "gets_effect_record",
    "values_digest",
]

_log = structlog.get_logger(__name__)

#: The invocation seam's refusals before the callable is reached (ADR-0029 §2,
#: ADR-0192 §1, ADR-0194 §4): a spend refused, or a ledger claim refused or spent. Each
#: stopped the call before its tool ran, so planning is shown it refused (ADR-0364 §6:2).
_REFUSED_BEFORE_THE_CALL: Final = (SpendError, AuditError)


class ActedOutcome(StrEnum):
    """What came of one call, as planning reads it (ADR-0306 §5:1)."""

    DONE = "done"
    NOT_DONE = "not_done"
    UNKNOWN = "unknown"
    NEEDS_YOU = "needs_you"
    """Nothing ran or was written, and the call needs the user's yes (ADR-0321 §5:5)."""


class ResultRoute(StrEnum):
    """Where a done call's result goes (ADR-0306 §5:14)."""

    PLANNING = "planning"
    """Declared to carry no outside text: planning reads it whole."""

    DIGEST = "digest"
    """May carry text someone other than the user or the assistant wrote."""


#: Each ``ToolOutcome`` as an outcome planning reads (ADR-0306 §6's table).
_OUTCOMES: Final = {
    ToolOutcome.SUCCEEDED: ActedOutcome.DONE,
    ToolOutcome.FAILED: ActedOutcome.NOT_DONE,
    ToolOutcome.INDETERMINATE: ActedOutcome.UNKNOWN,
}

_STOPPED: Final = "the activation was stopped before this call was claimed"
_NOTHING_HELD: Final = "nothing is held under the result it names in this activation"
_ALREADY_DONE: Final = "already done: an equal call was made in this matter"
_ALREADY_USED: Final = "already used: the yes that approved this call has let it run once"
_ANOTHER_ACTIVATIONS: Final = (
    "not run: the yes that approved this call was given to another activation"
)
#: ADR-0361 §5:3-§5:5: what the claim under a ticket answered, where it wrote nothing; a
#: spawn's write under a ticket answers its refusals in these words too (ADR-0362 §3:1).
TICKET_CLAIM_TEXT: Final = {
    TicketClaim.NOT_GRANTED: "not run: no ticket was granted for this call",
    TicketClaim.USED: "not run: the ticket is used, and it runs its call once",
    TicketClaim.VOID: "not run: the ticket is void",
    TicketClaim.EXPIRED: "not run: the ticket has expired; running the call takes a new request",
    TicketClaim.ALREADY_DONE: _ALREADY_DONE,
}

_REFUSED: Final = "refused before the call was made"
#: ADR-0364 §6:2, §12:2 and ADR-0357 §5:6: a binding refused at the tool's seam, which
#: holds the tool's own checks when called, such as a forecast's both or neither. The
#: tool's own checks are its own, so the call is not done, not refused.
_NOT_TAKEN: Final = "not done: its tool would not take the call as made, so nothing was done"
#: ADR-0364 §6:2: what acting answered where a call was stopped before its tool ran, by
#: the repeat backstop, a ticket's claim or the invocation seam's own refusals, which
#: planning is shown as refused.
REFUSED_BEFORE_IT_RAN: Final = frozenset(
    {_ALREADY_DONE, _ALREADY_USED, _ANOTHER_ACTIVATIONS, _REFUSED, *TICKET_CLAIM_TEXT.values()}
)
_NEEDS_YOU: Final = "needs you: nothing was written, and this needs your yes first"


def gets_effect_record(tool: ToolDefinition) -> bool:
    """Whether a call under ``tool`` gets an effect record (ADR-0306 §5:3).

    A call in the world, and a call to a capability that is not safe to repeat. A
    message gets one too, but is not a tool call. A call that runs under an approval
    gets one whatever its capability (ADR-0321 §4:10), which :class:`AuthorizedCall`
    reads off its decision.

    Args:
        tool: The declaration the call was ruled on.

    Returns:
        Whether acting claims the call before it runs.
    """
    return tool.effect is CapabilityEffect.WORLD or not tool.safe_to_repeat


def values_digest(call: ToolCall) -> str:
    """The digest of a call's values the duplicate backstop compares (ADR-0306 §5).

    Taken over the call's arguments without those its declaration names in
    ``system_supplied`` (§2:10), and, for a call that leaves the hub, its binding's
    account, transport endpoint and canonical destination set (§5:12), in the one
    canonical JSON form :func:`~ai_assistant.core.types.canonical_json_bytes` renders.
    The *looking for* argument and the *deliberate repeat* mark are removed before the
    call reaches acting, so neither is in it.

    Args:
        call: The authorized call, as it will be invoked.

    Returns:
        A lowercase SHA-256 hex digest.
    """
    tool = call.request.tool
    excluded = set(tool.system_supplied)
    arguments = {
        key: value for key, value in call.request.parameters.items() if key not in excluded
    }
    binding = call.request.egress_binding
    bound: dict[str, object] | None = None
    if isinstance(binding, EgressBinding):
        bound = {
            "account": binding.account.model_dump(mode="json"),
            "transport_endpoint": binding.transport_endpoint,
            "canonical_destination_set": [
                member.model_dump(mode="json") for member in binding.canonical_destination_set
            ],
        }
    document = cast("FrozenJson", {"arguments": arguments, "binding": bound})
    return hashlib.sha256(canonical_json_bytes(document)).hexdigest()


@dataclass(frozen=True, slots=True)
class HeldByIds:
    """A done read of the assistant's own records, routed record by record (ADR-0306 §5:16).

    What a runner on the own-records seam answers for a capability whose result may carry
    outside text, such as a memory search, where it reads each record's stored source.

    Attributes:
        output: What goes to planning: the records whose source is not outside, as the
            runner gives them, JSON ``null`` included.
        outside: The ids of the records whose source is outside, in the order read.
            Acting holds them by id, never their contents, and a digest fetches them
            (ADR-0308 §6:2, ADR-0282 §2:3-§2:4).
        scores: The score each record that goes to planning had when the runner read it,
            by its id, in the order read, which a call's entry keeps beside the id where
            no round fetches the record (ADR-0417 §6:2, §4:14).
    """

    output: FrozenJsonValue
    outside: tuple[str, ...] = ()
    scores: tuple[tuple[str, Score], ...] = ()


@dataclass(frozen=True, slots=True)
class NamedResult:
    """A follow-up's answer: the held result it names (ADR-0308 §6:6-§6:7).

    Attributes:
        result_id: The id of the result the call names, as acting minted it.
    """

    result_id: str


@dataclass(frozen=True, slots=True)
class Unwritten:
    """A claiming runner's refusal: nothing was written, its effect record included.

    What :class:`ClaimingOwnRecordsCalls` answers where the store refused the call in the
    step that would have claimed it (ADR-0350 §3:3, §4:5): no record exists to finish,
    and the call is not done with the reason.

    Attributes:
        reason: Why, in code-owned words.
    """

    reason: str


#: What a runner on the own-records seam answers: the store's answer as a result; for a
#: read routed record by record or a follow-up, what acting holds or offers again;
#: where nothing was written because it needs the user's yes first, :class:`NeedsYou`;
#: or, where nothing was written and planning is owed why, :class:`NotDone`.
type OwnRecordsAnswer = ToolResult | HeldByIds | NamedResult | NeedsYou | NotDone

#: What a claiming runner answers: as :data:`OwnRecordsAnswer`, the claim's own answer
#: where its backstop or its spend refused it, or :class:`Unwritten`.
type ClaimingAnswer = OwnRecordsAnswer | ActivationEffectClaim | Unwritten


@runtime_checkable
class ClaimingOwnRecordsCalls(Protocol):
    """An own-records runner whose write claims the call's effect record in its own step.

    ADR-0350 §3:3: a spawn's write is one plan-store step that writes the task and claims
    the spawn's effect record together, so acting does not claim it first. Acting hands
    the runner the record it would have claimed and the backstop's match, and finishes
    the record from the runner's answer, as it finishes any claimed call's. A record
    carrying a ticket is handed on the same way, and the write spends the ticket in that
    step (ADR-0362 §3:1, §3:3): acting refuses no ticket for it.
    """

    async def run_claiming(
        self,
        call: ToolCall,
        effect: ActivationEffect,
        *,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool,
    ) -> ClaimingAnswer:
        """Run ``call``, claiming ``effect`` in the write's own step.

        Raises:
            ClaimStopped: If the store holds a stop record for the calling activation.
        """
        ...


class OwnRecordsCalls(Protocol):
    """The seam onto the assistant's own records, for a call acting runs directly.

    ADR-0306 §3:3: a call whose effect is the assistant's own records, and a read of
    them, runs against the store it reaches (ADR-0292 §12:1, §12:3), not through
    ``ToolInvoker``. Orchestration-local: the composition root wires the capabilities
    behind it once they exist; none does yet.
    """

    async def run(self, call: ToolCall) -> OwnRecordsAnswer:
        """Run ``call`` against the store it reaches and say what that store answered.

        Args:
            call: The authorized call.

        Returns:
            The store's answer as a result: ``succeeded`` with what it returned, or
            ``failed`` with why. Never ``indeterminate``, since a call to the
            assistant's own records is awaited to its end. A done read routed record by
            record answers :class:`HeldByIds`, and a follow-up :class:`NamedResult`.
        """
        ...


class OwnRecordsByCapability:
    """The own-records seam, filled: each capability's runner, by capability name.

    ADR-0306 §3:3. Structurally :class:`OwnRecordsCalls`. The composition root hands
    it one runner per capability whose effect is the assistant's own records, such as
    :class:`~ai_assistant.orchestration.story_calls.StoryCalls`, and acting hands
    every such call to it. A call to a capability it holds no runner for is not done,
    and nothing runs.
    """

    def __init__(self, runners: Mapping[str, OwnRecordsCalls]) -> None:
        """Hold a snapshot of ``runners``, so a caller's later change reaches nothing.

        Args:
            runners: The runner for each capability, by the capability's name.
        """
        self._runners: dict[str, OwnRecordsCalls] = dict(runners)

    async def run(self, call: ToolCall) -> OwnRecordsAnswer:
        """Run ``call`` through its capability's runner, or say none holds it.

        Args:
            call: The authorized call.

        Returns:
            The runner's answer, or ``failed`` where no runner is held for the
            call's capability.
        """
        runner = self._runners.get(str(call.request.tool.capability))
        if runner is None:
            _log.info("acting_call_not_done", stage="acting", reason="no_own_records_runner")
            return ToolResult(
                outcome=ToolOutcome.FAILED,
                failure=ToolFailure(
                    kind=ToolFailureKind.INVALID_REQUEST,
                    message="no runner is held for this capability on the assistant's records",
                ),
            )
        return await runner.run(call)

    def claiming(self, capability: str) -> ClaimingOwnRecordsCalls | None:
        """The runner of ``capability`` where it claims its own effect record, or ``None``."""
        runner: object = self._runners.get(capability)
        return runner if isinstance(runner, ClaimingOwnRecordsCalls) else None


def _claiming(seam: object, capability: str) -> ClaimingOwnRecordsCalls | None:
    """The claiming runner a seam holds for ``capability``, where it holds one."""
    if isinstance(seam, OwnRecordsByCapability | _Beside):
        return seam.claiming(capability)
    return None


class _Beside:
    """Further own-records runners, by capability, beside the seam a stage was built with.

    Structurally :class:`OwnRecordsCalls`: a call to one of its capabilities reaches that
    runner, and any other the seam beside it.
    """

    def __init__(self, runners: Mapping[str, OwnRecordsCalls], beside: OwnRecordsCalls) -> None:
        self._runners: dict[str, OwnRecordsCalls] = dict(runners)
        self._beside = beside

    def _runner(self, call: ToolCall) -> OwnRecordsCalls:
        return self._runners.get(str(call.request.tool.capability), self._beside)

    async def run(self, call: ToolCall) -> OwnRecordsAnswer:
        return await self._runner(call).run(call)

    def claiming(self, capability: str) -> ClaimingOwnRecordsCalls | None:
        """The claiming runner of ``capability``, here or in the seam beside."""
        runner: object = self._runners.get(capability)
        if runner is not None:
            return runner if isinstance(runner, ClaimingOwnRecordsCalls) else None
        return _claiming(self._beside, capability)


@dataclass(frozen=True, slots=True)
class AuthorizedCall:
    """One call authorizing allowed, as acting takes it (ADR-0306 §4, §5).

    Attributes:
        call: The call as it will be invoked: its request, with the *looking for*
            argument and the *deliberate repeat* mark removed (§2:10), and the
            ``ALLOW`` decision that authorises it. The decision's ``effect`` names the
            record the call is claimed under, and is set exactly where the call gets
            one: where its capability's calls get one, and wherever the decision names
            an approval (ADR-0321 §4:10).
        deliberate_repeat: Whether planning marked the call a deliberate repeat.
        recorded: For a call under a ticket, its capability as the request records it,
            which its effect record is claimed under, so the store's check that the
            claim is the ticket's call holds for a request written under an old name
            (ADR-0364 §8:5-§8:6); every reader reads the name through the renames.

    Raises:
        ValueError: If the decision's ``effect`` is set on a call that gets no record
            or missing on one that does; or a call to a capability safe to repeat is
            marked a deliberate repeat, which §2:9 offers only where it is not.
    """

    call: ToolCall
    deliberate_repeat: bool = False
    recorded: str | None = None

    def __post_init__(self) -> None:
        """Check the call against its declaration and its approval."""
        tool = self.call.request.tool
        decision = self.call.decision
        gets_one = gets_effect_record(tool) or decision.approval is not None
        if gets_one != (decision.effect is not None):
            msg = (
                "a call's decision names an effect record exactly where the call gets "
                "one (ADR-0306 §5:3, §5:8, ADR-0321 §4:10)"
            )
            raise ValueError(msg)
        if self.deliberate_repeat and tool.safe_to_repeat:
            msg = "only a call to a capability not safe to repeat is a deliberate repeat"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class AuthorizedRound:
    """A round's allowed calls, as authorizing hands them to acting (ADR-0306 §5).

    The working-set type authorizing produces (ADR-0309 §3:1); defined here until
    authorizing is built.

    Attributes:
        activation_id: The activation the round belongs to.
        round_id: The planning round whose calls these are.
        calls: The calls authorizing allowed, in the round's order.
        story_activations: The activations of the episodes in this activation's
            stories, taken when the round was authorized (§5:10).
    """

    activation_id: str
    round_id: str
    calls: tuple[AuthorizedCall, ...]
    story_activations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Each call runs under its own decision, which names it (ADR-0306 §4)."""
        _distinct_decisions(self.calls)

    @property
    def match(self) -> tuple[str, ...]:
        """What a call not safe to repeat is matched against (ADR-0306 §5:9, §6:3).

        This activation's id and its stories' activations, each once. An activation
        in no story is matched against its own effects alone.
        """
        return tuple(dict.fromkeys((self.activation_id, *self.story_activations)))


@dataclass(frozen=True, slots=True)
class ActedCall:
    """What came of one call (ADR-0306 §5:1).

    Attributes:
        call: The call.
        outcome: Done, not done, unknown, or needs you.
        reason: Why it was not done, or why it needs you, in code-owned words; ``None``
            otherwise.
        output: What a done call returned for planning: its whole result, where it goes
            to planning whole, or what goes to planning of a read of the assistant's own
            records routed record by record (:class:`HeldByIds`); ``None`` otherwise.
            What goes to a digest is held instead, and never carried here (ADR-0308
            §6:5).
        route: Where a done call's result goes; ``None`` where there is none. A result
            a digest reads any part of is ``digest``.
        result_id: The id acting minted for a done call's result, which its R label
            names, or, for a follow-up, the id of the result it named; ``None`` where
            there is none.
        effect_id: The effect record the call was claimed under, where it was.
        replaces: For a call that needs you, the assertions its question shows it
            replacing, as stored (ADR-0321 §5:5); empty otherwise.
        scores: For a read of the assistant's own records routed record by record, the
            score each record going to planning had when it was read, by its id
            (:class:`HeldByIds`); empty otherwise.

    Raises:
        ValueError: If ``replaces`` names an assertion on a call that does not need
            you.
    """

    call: AuthorizedCall
    outcome: ActedOutcome
    reason: str | None = None
    output: FrozenJsonValue = None
    route: ResultRoute | None = None
    result_id: str | None = None
    effect_id: str | None = None
    replaces: tuple[Memory, ...] = ()
    scores: tuple[tuple[str, Score], ...] = ()

    def __post_init__(self) -> None:
        """Only a call that needs you shows what it replaces (ADR-0321 §5:5)."""
        if self.replaces and self.outcome is not ActedOutcome.NEEDS_YOU:
            msg = "only a call that needs you carries the assertions it would replace"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class ActedRound:
    """Acting's decision for one round: every call's outcome, in the round's order.

    Attributes:
        round_id: The planning round.
        calls: What came of each call.
        set_aside: The round was held back (ADR-0349 §7:14): acting's commitment step
            found an offer open to the activation that the round's planning was not
            shown, so none of its calls ran and its message was not written, by any
            path, and planning runs a round again. Each call is then not done, with the
            reason.
    """

    round_id: str
    calls: tuple[ActedCall, ...] = field(default=())
    set_aside: bool = False


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_result_id() -> str:
    return f"result:{uuid4().hex}"


class ActingStage:
    """Run a round's allowed calls, claiming and recording their effects (ADR-0306 §5)."""

    def __init__(  # noqa: PLR0913 — the three seams, the deadline, the clock and the id source
        self,
        *,
        stores: BoundStores,
        invoker: ToolInvoker,
        own_records: OwnRecordsCalls,
        timeout: timedelta,
        now: Callable[[], datetime] = _utcnow,
        new_result_id: Callable[[], str] = _new_result_id,
    ) -> None:
        """Wire the stage to its seams, and to the deadline the composition root sets.

        Args:
            stores: The holder that binds stores for a pass (ADR-0383 §9:1): the effect
                records are claimed and finished in the plan store it binds to the sight
                of the work whose round runs (§7:4, §7:5, §7:7).
            invoker: The invocation seam a call not on the assistant's own records
                goes through.
            own_records: The seam a call on the assistant's own records runs through.
            timeout: Each invoked call's deadline. A call on the assistant's own
                records has none (§3:3).
            now: The clock a record's ``claimed_at`` is read from.
            new_result_id: Mints a result's id (ADR-0308 §6:1).

        Raises:
            ValueError: If ``timeout`` is not positive.
        """
        if timeout <= timedelta(0):
            msg = "acting's call deadline must be positive (ADR-0029 §4)"
            raise ValueError(msg)
        self._stores = stores
        self._invoker = invoker
        self._own_records = own_records
        self._timeout = timeout
        self._now = checked_clock(now, owner="ActingStage")
        self._new_result_id = new_result_id

    @property
    def own_records(self) -> OwnRecordsCalls:
        """The own-records seam as it stands now, every runner it holds by capability."""
        return self._own_records

    def add_own_records(self, runners: Mapping[str, OwnRecordsCalls]) -> None:
        """Hold a runner for each further capability on the assistant's own records.

        For a capability the composition root's seam does not reach, wired once the store
        it writes is known: the person model's calls, attached where the engine is handed
        a person-model store (ADR-0338 §11:2). A call to one of ``runners``' capabilities
        goes to its runner, and every other call to the seam the stage was built with.

        Args:
            runners: The runner for each further capability, by the capability's name.

        Raises:
            ValueError: If ``runners`` is empty.
        """
        if not runners:
            msg = "acting is handed at least one further runner"
            raise ValueError(msg)
        self._own_records = _Beside(runners, self._own_records)

    async def act(  # noqa: PLR0913 — the round, the held results, the home, the sight, the hand-back and the scoring
        self,
        authorized: AuthorizedRound,
        *,
        held: HeldResults,
        home: RecordHome | None,
        sight: Sight | None,
        on_acted: Callable[[ActedCall], None] | None = None,
        scores: Callable[[ToolCall, RecordHome, datetime], Score] | None = None,
    ) -> ActedRound:
        """Run every call of ``authorized`` in parallel and say what came of each.

        Every call is let finish before this returns or raises, so a claimed call is
        never abandoned because a sibling failed.

        **Each call's outcome is handed back as it is known**, to ``on_acted``, once per
        call and before this returns or raises, independently of its siblings: where a
        sibling raised, or the round was cancelled, what came of each call that finished
        is not lost with the round (ADR-0356 §8:6). A call on the assistant's own
        records, awaited to its end whatever cancels the round (§3:3), is handed back
        from inside that wait, so its outcome survives the cancellation too.

        **Each call is revalidated and detached before the first ``await``**, and the
        claim, the invocation and the record all read that one snapshot. A caller's
        object can be rewritten past ``frozen=True`` while a claim is in flight, and a
        call claimed as one set of values and invoked as another would let the
        duplicate backstop check values that never ran (§5:9).

        Each result going to a digest is held in ``held`` as soon as its call is
        recorded, before the round's other calls have finished (ADR-0308 §4:2).

        Args:
            authorized: The round's allowed calls.
            held: The activation's held results, acting's part of its working
                episode.
            home: The home every effect record the round's calls are claimed under
                takes: the one whom the round's work is for gives (ADR-0383 §4:1), set
                by code and never by a model (§4:6). ``None`` where no work is running,
                which only a round none of whose calls gets a record may be run with.
            sight: The sight of the work whose round this is, which every effect record
                the round claims, spends a ticket by or finishes is written through,
                in the plan store bound to it (ADR-0383 §7:4, §7:5, §7:7); read by code,
                never made here (§9:2). ``None`` where no work is running, as for
                ``home``.
            on_acted: Handed each call's outcome as it is known, once per call. It is
                called synchronously and must not raise. ``None`` hands back nothing
                but the round.
            scores: The score an effect record a call of the round is claimed under
                carries, in a home at its claim's reading: the work's when the call is
                claimed and the hub's stamp (ADR-0417 §6's plans row). ``None`` where no
                work is running, as for ``home``: a record is claimed only under the
                scoring its round was handed, and no stamp is made from a home to carry
                it (ADR-0431 §2:2).

        Returns:
            Each call's outcome, in the round's order.

        Raises:
            ToolBindingError: If a call does not survive revalidation. Raised before
                anything is claimed or run.
            ValueError: If two calls run under one decision, so that a held result
                could not name its call. Raised before anything is claimed or run.
            Exception: Whatever a call's seam raised beyond the refusals handled here,
                alone where one call raised and as an ``ExceptionGroup`` where several
                did.
        """
        activation_id = str(authorized.activation_id)
        round_id = str(authorized.round_id)
        match = tuple(str(one) for one in authorized.match)
        snapshots = [_snapshot(one) for one in authorized.calls]
        _distinct_decisions(snapshots)
        plans = None if sight is None else self._stores.plans(sight)
        handed: set[str] = set()

        def hand_back(acted: ActedCall) -> None:
            # Once per call: a drained call is handed back inside its wait, and again
            # here when that wait returns.
            decision = acted.call.call.decision.id
            if on_acted is None or decision in handed:
                return
            handed.add(decision)
            on_acted(acted)

        async def each(one: AuthorizedCall) -> ActedCall:
            acted = await self._act(
                _Round(activation_id, round_id, match, held, home, plans, scores), one, hand_back
            )
            hand_back(acted)
            return acted

        answers = await asyncio.gather(*(each(one) for one in snapshots), return_exceptions=True)
        acted: list[ActedCall] = []
        errors: list[Exception] = []
        for answer in answers:
            if isinstance(answer, ActedCall):
                acted.append(answer)
            elif isinstance(answer, Exception):
                errors.append(answer)
            else:
                raise answer
        if len(errors) == 1:
            raise errors[0]
        if errors:
            msg = "acting: several calls raised"
            raise ExceptionGroup(msg, errors)
        return ActedRound(round_id=round_id, calls=tuple(acted))

    async def _act(  # noqa: C901, PLR0911, PLR0912 — each way a call ends before it runs, the two routes it runs by and a ticket's
        self,
        facts: _Round,
        one: AuthorizedCall,
        hand_back: Callable[[ActedCall], None],
    ) -> ActedCall:
        """Claim one detached call where it gets a record, run it, and finish the record.

        A call under an approval given to another activation is not done, and nothing is
        claimed or run: the yes's activation runs the calls it approved, and no other
        activation uses that approval (ADR-0321 §4:1). A call awaited to its end whatever
        cancels this task is handed back (``hand_back``) inside that wait, which a
        cancellation otherwise ends without its outcome.
        """
        activation_id, round_id, match = facts.activation_id, facts.round_id, facts.match
        held, home = facts.held, facts.home
        call = one.call
        tool = call.request.tool
        effect_id = call.decision.effect
        approval = call.decision.approval
        if approval is not None and approval.given.activation_id != activation_id:
            _log.info("acting_call_not_done", stage="acting", reason="another_activations_yes")
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=_ANOTHER_ACTIVATIONS)
        if effect_id is not None:
            if home is None:
                msg = "no work is running, so an effect record has no home to be claimed in"
                raise RuntimeError(msg)
            if facts.scores is None:
                # ADR-0417 §6's plans row, ADR-0431 §2:2: a record carries the work's score
                # when its call is claimed, and a round handed none claims no record, as a
                # round with no work running claims none: refused before anything is
                # claimed or run.
                msg = "the round was handed no scoring, so an effect record has no score"
                raise RuntimeError(msg)
            ticket = (
                approval.how.request
                if approval is not None and isinstance(approval.how, TapOnCard)
                else None
            )
            if not home_may_be_written(home):
                # ADR-0383 §2:3, ADR-0386 §6: every member that would claim it refuses
                # this home before anything is written, so it is known that nothing was
                # claimed or run: not done, never unknown.
                _log.info("acting_call_not_done", stage="acting", reason="home_refused")
                return ActedCall(one, ActedOutcome.NOT_DONE, reason=_REFUSED)
            claimed_at = self._now()
            record = ActivationEffect(
                id=effect_id,
                activation_id=activation_id,
                # ADR-0417 §6's plans row: the work's score when the call is claimed and
                # the hub's stamp, as the round was handed it; the home is derived from it.
                score=facts.score(call, home, claimed_at),
                round=round_id,
                capability=one.recorded if one.recorded is not None else tool.capability,
                values_digest=values_digest(call),
                decision_id=call.decision.id,
                claimed_at=claimed_at,
                part=call.decision.approved_part,
                ticket=ticket,
            )
            if not score_may_be_stored(record.score):
                # ADR-0417 §10:2: every member that would claim it refuses this score
                # before anything is written, as it refused the home it was claimed in.
                _log.info("acting_call_not_done", stage="acting", reason="home_refused")
                return ActedCall(one, ActedOutcome.NOT_DONE, reason=_REFUSED)
            plans = facts.bound_plans()
            # A record the call gets only because it runs under an approval (ADR-0321
            # §4:10), as a cancel's or a list pull's under a ticket does, is no write's own:
            # acting claims it, as it claims any call's (ADR-0362 §3:4).
            claiming = (
                _claiming(self._own_records, str(tool.capability))
                if tool.effect is CapabilityEffect.OWN_RECORDS and gets_effect_record(tool)
                else None
            )
            if claiming is not None:
                # ADR-0350 §3:3: the runner's write claims the record in its own step,
                # awaited to its end as every call on the assistant's own records is; under
                # a ticket, the record carries it, and that step spends it (ADR-0362 §3:1,
                # §3:3).
                work = asyncio.ensure_future(
                    _handed_back(
                        self._claimed_by_runner(
                            plans,
                            claiming,
                            one,
                            record,
                            None if tool.safe_to_repeat else match,
                            held,
                        ),
                        hand_back,
                    )
                )
                return await drain_registered(work, cancel_on_interrupt=False)
            if ticket is not None:
                # ADR-0361 §5:5: the ticket is spent in the step that claims its call.
                claimed = await self._ticket_claimed(plans, one, record, match)
                if claimed is not None:
                    return claimed
                if tool.effect is CapabilityEffect.OWN_RECORDS:
                    work = asyncio.ensure_future(
                        _handed_back(
                            self._on_own_records(plans, one, effect_id, round_id, held), hand_back
                        )
                    )
                    return await drain_registered(work, cancel_on_interrupt=False)
                return await self._through_invoker(plans, one, effect_id, round_id, held)
            try:
                answer = await plans.claim_activation_effect(
                    record,
                    match=None if tool.safe_to_repeat else match,
                    deliberate_repeat=one.deliberate_repeat,
                )
            except ClaimStopped:
                _log.info("acting_call_not_done", stage="acting", reason="stopped")
                return ActedCall(one, ActedOutcome.NOT_DONE, reason=_STOPPED)
            if answer is ActivationEffectClaim.ALREADY_USED:
                _log.info("acting_call_not_done", stage="acting", reason="already_used")
                return ActedCall(one, ActedOutcome.NOT_DONE, reason=_ALREADY_USED)
            if answer is ActivationEffectClaim.ALREADY_DONE:
                _log.info("acting_call_not_done", stage="acting", reason="already_done")
                return ActedCall(one, ActedOutcome.NOT_DONE, reason=_ALREADY_DONE)
        # A call with no effect record finishes none, so it needs no plan store.
        finish_in = None if effect_id is None else facts.bound_plans()
        if tool.effect is CapabilityEffect.OWN_RECORDS:
            # §3:3: awaited to its end, finish included, whatever cancels this task.
            work = asyncio.ensure_future(
                _handed_back(
                    self._on_own_records(finish_in, one, effect_id, round_id, held), hand_back
                )
            )
            return await drain_registered(work, cancel_on_interrupt=False)
        return await self._through_invoker(finish_in, one, effect_id, round_id, held)

    async def _ticket_claimed(
        self,
        plans: Bound[PlanStore],
        one: AuthorizedCall,
        record: ActivationEffect,
        match: tuple[str, ...],
    ) -> ActedCall | None:
        """Claim a ticket's call, spending the ticket, or say why it is not run (§5:5).

        ``None`` where the claim was written and the call runs.
        """
        tool = one.call.request.tool
        try:
            answer = await plans.claim_ticket_call(
                record,
                match=None if tool.safe_to_repeat else match,
                deliberate_repeat=one.deliberate_repeat,
            )
        except ClaimStopped:
            _log.info("acting_call_not_done", stage="acting", reason="stopped")
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=_STOPPED)
        if answer is TicketClaim.CLAIMED:
            return None
        _log.info("acting_call_not_done", stage="acting", reason=f"ticket_{answer.value}")
        return ActedCall(one, ActedOutcome.NOT_DONE, reason=TICKET_CLAIM_TEXT[answer])

    async def _claimed_by_runner(  # noqa: PLR0911, PLR0913 — each answer a claiming runner gives; the store, the runner, the call, its record, its match and the held results
        self,
        plans: Bound[PlanStore],
        runner: ClaimingOwnRecordsCalls,
        one: AuthorizedCall,
        record: ActivationEffect,
        match: tuple[str, ...] | None,
        held: HeldResults,
    ) -> ActedCall:
        """Run a call whose runner claims its record, then finish the record it wrote.

        A stopped activation's claim, the backstop's and the spend's answers and a store
        refusal each wrote nothing, so nothing is finished: the call is not done with
        the reason (ADR-0350 §3:3, §4:5).
        """
        try:
            answer = await runner.run_claiming(
                one.call, record, match=match, deliberate_repeat=one.deliberate_repeat
            )
        except ClaimStopped:
            _log.info("acting_call_not_done", stage="acting", reason="stopped")
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=_STOPPED)
        if answer is ActivationEffectClaim.ALREADY_USED:
            _log.info("acting_call_not_done", stage="acting", reason="already_used")
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=_ALREADY_USED)
        if answer is ActivationEffectClaim.ALREADY_DONE:
            _log.info("acting_call_not_done", stage="acting", reason="already_done")
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=_ALREADY_DONE)
        if isinstance(answer, Unwritten):
            _log.info("acting_call_not_done", stage="acting", reason="refused_unwritten")
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=answer.reason)
        if isinstance(answer, ActivationEffectClaim | NeedsYou | NamedResult | HeldByIds):
            # No claiming runner answers these: the record was written, so it is finished
            # not done, and nothing is reported as having happened.
            await plans.finish_activation_effect(record.id, ToolOutcome.FAILED, reason=_REFUSED)
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=_REFUSED, effect_id=record.id)
        if isinstance(answer, NotDone):
            return await self._refused(plans, one, answer, record.id)
        result = _detached_result(answer)
        await _finish(plans, record.id, result)
        return self._acted(one, result, record.id, record.round or "", held)

    async def _on_own_records(
        self,
        plans: Bound[PlanStore] | None,
        one: AuthorizedCall,
        effect_id: str | None,
        round_id: str,
        held: HeldResults,
    ) -> ActedCall:
        """Run a call against the assistant's own records, then finish its record.

        ``plans`` is ``None`` only for a call with no effect record, which finishes none.
        """
        answer = await self._own_records.run(one.call)
        if isinstance(answer, NeedsYou):
            return await self._needs_you(plans, one, answer, effect_id)
        if isinstance(answer, NotDone):
            return await self._refused(plans, one, answer, effect_id)
        if isinstance(answer, NamedResult):
            return await self._followed_up(plans, one, answer, effect_id, round_id, held)
        if isinstance(answer, HeldByIds):
            outside = tuple(str(one_id) for one_id in answer.outside)
            result = _detached_result(
                ToolResult(outcome=ToolOutcome.SUCCEEDED, output=answer.output)
            )
        else:
            outside = ()
            result = _detached_result(answer)
        if plans is not None and effect_id is not None:
            await _finish(plans, effect_id, result)
        if isinstance(answer, HeldByIds):
            acted = self._held_by_ids(one, result, outside, effect_id, round_id, held)
            # ADR-0417 §6:2: each record's score as read, kept beside its id.
            return replace(acted, scores=answer.scores) if acted.result_id is not None else acted
        return self._acted(one, result, effect_id, round_id, held)

    def _held_by_ids(  # noqa: PLR0913 — the call, what goes to planning, the ids held, and acting's three
        self,
        one: AuthorizedCall,
        result: ToolResult,
        outside: tuple[str, ...],
        effect_id: str | None,
        round_id: str,
        held: HeldResults,
    ) -> ActedCall:
        """A read of the assistant's own records, routed record by record (§5:14, §5:16).

        The result takes a minted id. What goes to planning is ``output``; the ids of the
        records whose source is outside are held under the result's id, for a digest to
        fetch, and never their contents (ADR-0308 §6:2). A capability not declared to
        carry outside text holds nothing: its result goes to planning whole, as any
        other result declared so does.
        """
        if one.call.request.tool.result is not CapabilityResult.MAY_CARRY_OUTSIDE_TEXT:
            return self._acted(one, result, effect_id, round_id, held)
        result_id = str(self._new_result_id())
        route = ResultRoute.PLANNING
        if outside:
            held.hold(
                HeldResult(
                    result_id=result_id,
                    round_id=round_id,
                    decision_id=one.call.decision.id,
                    content=None,
                    records=outside,
                )
            )
            route = ResultRoute.DIGEST
        return ActedCall(
            one,
            ActedOutcome.DONE,
            output=result.output,
            route=route,
            result_id=result_id,
            effect_id=effect_id,
        )

    async def _needs_you(
        self,
        plans: Bound[PlanStore] | None,
        one: AuthorizedCall,
        answer: NeedsYou,
        effect_id: str | None,
    ) -> ActedCall:
        """A call that wrote nothing because it needs the user's yes (ADR-0321 §5:5).

        Its record is finished not done, since nothing happened, and the call is
        reported as needing you, with the assertions its question will show replaced.
        """
        # Detached and revalidated, so planning never holds the runner's own objects.
        replaces = tuple(Memory.model_validate(record.model_dump()) for record in answer.replaces)
        _log.info("acting_call_needs_you", stage="acting", reason="needs_you")
        if plans is not None and effect_id is not None:
            await plans.finish_activation_effect(effect_id, ToolOutcome.FAILED, reason=_NEEDS_YOU)
        return ActedCall(
            one,
            ActedOutcome.NEEDS_YOU,
            reason=_NEEDS_YOU,
            effect_id=effect_id,
            replaces=replaces,
        )

    async def _refused(
        self,
        plans: Bound[PlanStore] | None,
        one: AuthorizedCall,
        answer: NotDone,
        effect_id: str | None,
    ) -> ActedCall:
        """A call its runner refused, writing nothing, with the reason (ADR-0338 §8:7).

        Its record is finished not done with that reason, and so is the call.
        """
        _log.info("acting_call_not_done", stage="acting", reason="refused_by_its_runner")
        if plans is not None and effect_id is not None:
            await plans.finish_activation_effect(
                effect_id, ToolOutcome.FAILED, reason=answer.reason
            )
        return ActedCall(one, ActedOutcome.NOT_DONE, reason=answer.reason, effect_id=effect_id)

    async def _followed_up(  # noqa: PLR0913 — the store, the call, what it names, its record, its round and the held results
        self,
        plans: Bound[PlanStore] | None,
        one: AuthorizedCall,
        named: NamedResult,
        effect_id: str | None,
        round_id: str,
        held: HeldResults,
    ) -> ActedCall:
        """A follow-up, run against the held results (ADR-0308 §6:6-§6:7).

        The result it names, as held, is offered to a digest again under this call's
        decision, which answers the follow-up's *looking for*. Nothing is minted or held
        again, and the outcome names that result. Naming a result with nothing held is
        not done, with the reason.
        """
        result_id = str(named.result_id)
        offered = held.offer_again(result_id, round_id=round_id, decision_id=one.call.decision.id)
        if offered is None:
            _log.info("acting_call_not_done", stage="acting", reason="nothing_held")
            if plans is not None and effect_id is not None:
                await plans.finish_activation_effect(
                    effect_id, ToolOutcome.FAILED, reason=_NOTHING_HELD
                )
            return ActedCall(one, ActedOutcome.NOT_DONE, reason=_NOTHING_HELD, effect_id=effect_id)
        if plans is not None and effect_id is not None:
            await plans.finish_activation_effect(effect_id, ToolOutcome.SUCCEEDED)
        return ActedCall(
            one,
            ActedOutcome.DONE,
            route=ResultRoute.DIGEST,
            result_id=result_id,
            effect_id=effect_id,
        )

    async def _not_run(
        self,
        plans: Bound[PlanStore] | None,
        one: AuthorizedCall,
        effect_id: str | None,
        reason: str,
    ) -> ActedCall:
        """A call the invocation seam stopped before its callable, finished not done."""
        if plans is not None and effect_id is not None:
            await plans.finish_activation_effect(effect_id, ToolOutcome.FAILED, reason=reason)
        return ActedCall(one, ActedOutcome.NOT_DONE, reason=reason, effect_id=effect_id)

    async def _through_invoker(
        self,
        plans: Bound[PlanStore] | None,
        one: AuthorizedCall,
        effect_id: str | None,
        round_id: str,
        held: HeldResults,
    ) -> ActedCall:
        """Send a call through ``ToolInvoker``, under its ledger claim (ADR-0306 §5:7).

        **A cancellation leaves the record unfinished.** The invocation seam may have
        completed its ledger row with any outcome before the cancellation reached
        this frame, and acting holds no read of that row, so it cannot know what the
        call did. Writing the declaration's ``interrupted_outcome`` would contradict
        a ``succeeded`` the ledger holds, and the finish is written once. An
        unfinished record is never resolved by guessing and counts as done for the
        backstop (§5:6, §5:11); its recovery is #2584's.
        """
        try:
            result = _detached_result(await self._invoker.invoke(one.call, timeout=self._timeout))
        except ToolBindingError:
            # A code-owned reason and never the exception's class name, which a
            # collaborator can make carry content (ADR-0004 §5, ADR-0192 §3).
            _log.info("acting_call_not_done", stage="acting", reason="not_taken")
            return await self._not_run(plans, one, effect_id, _NOT_TAKEN)
        except _REFUSED_BEFORE_THE_CALL:
            _log.info("acting_call_not_done", stage="acting", reason="refused_before_the_call")
            return await self._not_run(plans, one, effect_id, _REFUSED)
        if plans is not None and effect_id is not None:
            await _finish(plans, effect_id, result)
        return self._acted(one, result, effect_id, round_id, held)

    def _acted(
        self,
        one: AuthorizedCall,
        result: ToolResult,
        effect_id: str | None,
        round_id: str,
        held: HeldResults,
    ) -> ActedCall:
        """What came of a call that ran, routed by its declaration (§5:14 to §5:15).

        A done call's result takes a minted id. One going to a digest is held under it
        as it arrived, and the outcome carries the id alone (ADR-0308 §6:1, §6:5).
        """
        outcome = _OUTCOMES[result.outcome]
        if outcome is not ActedOutcome.DONE:
            return ActedCall(one, outcome, reason=_reason(result), effect_id=effect_id)
        declared = one.call.request.tool.result
        if declared is CapabilityResult.NONE:
            return ActedCall(one, outcome, effect_id=effect_id)
        result_id = str(self._new_result_id())
        if declared is CapabilityResult.NO_OUTSIDE_TEXT:
            return ActedCall(
                one,
                outcome,
                output=result.output,
                route=ResultRoute.PLANNING,
                result_id=result_id,
                effect_id=effect_id,
            )
        held.hold(
            HeldResult(
                result_id=result_id,
                round_id=round_id,
                decision_id=one.call.decision.id,
                content=result.output,
            )
        )
        return ActedCall(
            one, outcome, route=ResultRoute.DIGEST, result_id=result_id, effect_id=effect_id
        )


@dataclass(frozen=True, slots=True)
class _Round:
    """The facts every call of one round is run under, read once as the round starts.

    ``plans`` is the plan store bound to the sight of the work whose round this is
    (ADR-0383 §7:7), or ``None`` where no work is running, which only a round none of
    whose calls gets a record may be run with, as ``home`` and ``scores`` are.
    """

    activation_id: str
    round_id: str
    match: tuple[str, ...]
    held: HeldResults
    home: RecordHome | None
    plans: Bound[PlanStore] | None
    scores: Callable[[ToolCall, RecordHome, datetime], Score] | None = None

    def score(self, call: ToolCall, home: RecordHome, at: datetime) -> Score:
        """The score an effect record ``call`` is claimed under in ``home`` at ``at`` carries.

        The work's when the call is claimed and the hub's stamp (ADR-0417 §6's plans row),
        as the round was handed it; never made from the home (ADR-0431 §2:2).

        Raises:
            RuntimeError: If the round was handed no scoring, so a record has no score to
                be claimed under.
        """
        if self.scores is None:
            msg = "the round was handed no scoring, so an effect record has no score"
            raise RuntimeError(msg)
        return self.scores(call, home, at)

    def bound_plans(self) -> Bound[PlanStore]:
        """The plan store a record is claimed, spent and finished in, bound to the sight.

        Raises:
            RuntimeError: If no work is running, so a record has no sight to be read
                and written by (ADR-0383 §7:7).
        """
        if self.plans is None:
            msg = "no work is running, so an effect record has no sight to be claimed by"
            raise RuntimeError(msg)
        return self.plans


async def _finish(plans: Bound[PlanStore], effect_id: str, result: ToolResult) -> None:
    """Write the outcome the call ended with onto its record (ADR-0306 §5:5)."""
    await plans.finish_activation_effect(effect_id, result.outcome, reason=_reason(result))


async def _handed_back(
    work: Coroutine[object, object, ActedCall], hand_back: Callable[[ActedCall], None]
) -> ActedCall:
    """Run ``work`` and hand back what came of it, before anything awaiting it resumes."""
    acted = await work
    hand_back(acted)
    return acted


def _distinct_decisions(calls: Sequence[AuthorizedCall]) -> None:
    """Refuse a round in which two calls run under one decision.

    Raises:
        ValueError: If two calls share a decision id.
    """
    ids = [one.call.decision.id for one in calls]
    if len(set(ids)) != len(ids):
        msg = "each call of a round runs under its own decision, which names it"
        raise ValueError(msg)


def _snapshot(one: AuthorizedCall) -> AuthorizedCall:
    """Revalidate and detach one call, as the old path's executor did before its claim.

    Rebuilt through validation, so nothing the caller still holds reaches what is
    claimed or invoked, and the call's own checks run again on the copy.

    Raises:
        ToolBindingError: If the call does not survive revalidation.
    """
    try:
        call = ToolCall.model_validate(one.call.model_dump())
        return AuthorizedCall(
            call,
            deliberate_repeat=bool(one.deliberate_repeat),
            recorded=None if one.recorded is None else str(one.recorded),
        )
    except (ValidationError, ValueError) as exc:
        msg = "the call did not survive revalidation, so it is not the call that was authorised"
        raise ToolBindingError(msg) from exc


def _detached_result(result: ToolResult) -> ToolResult:
    """The seam's result, revalidated and detached before it is recorded or routed."""
    return ToolResult.model_validate(result.model_dump())


def _reason(result: ToolResult) -> str | None:
    """A code-owned reason for a call not done, or ``None`` for any other outcome.

    The failure's kind and never its message: the message is the integration's
    operator-facing text (ADR-0029 §3), and planning reads this.
    """
    if result.outcome is not ToolOutcome.FAILED:
        return None
    if result.failure is None:
        return "the call failed"
    return f"the call failed ({result.failure.kind.value})"
