"""The outside-content stand-in's two rules, counted before the check's switch retires them.

ADR-0398 §6:4 and §6:5, as code the authorizer runs beside the two rules while they decide
as built (§6:2). The stand-in is two rules (§2:3): the authorizer's hold on a call that
leaves the hub in an activation that has read outside content, which reaches only a call no
binding carries the fact on; and ADR-0181 §5:2's lineage floor, which the policy rules on a
call whose binding carries it. No call is held by both: the hold reads ``not carried``, the
floor ``carried``, and the policy's confirm returns before the hold is reached.

- **Which held it** (:class:`HeldBy`). The floor holds a call where its request's binding
  carries ``planned_with_external_content`` and the recorded ruling's outcome is
  ``CONFIRM``: under ADR-0181 §5:2 no ruling on such a request allows it save on a
  configured provider's route, and no reason text is read.
- **What the check would have done** (:class:`WouldHave`), from ADR-0397's worked-out
  outcome for the same call, as C2a's count works it out (:mod:`.say_check`), and never
  worked out a second time: run, the first card, not done, or not worked out where the
  count worked nothing out.
- **Whether another check already needs a yes** (:class:`AlsoAsks`), as codes carried as
  values. For the floor, whether the policy still asks on another ground is asked of the
  policy once more, over a copy of the request with the fact cleared, recorded nowhere,
  and given no time: it starts eagerly as a task of its own, what it answers before it
  first waits is read, and one that would wait is cancelled and left to unwind as a task,
  never awaited by the round. One that would wait, or fails, reads
  :attr:`AlsoAsks.POLICY_UNKNOWN`, never a guess.
- **The event** (:func:`hold_counted`), in codes and levels alone, to the hub's log alone
  (§6:5, ADR-0383 §11:3). A fault in it is logged and changes nothing.
"""

from __future__ import annotations

import asyncio
import inspect
from enum import StrEnum
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.types import ActionRequest, PermissionOutcome, PermissionRuling
from ai_assistant.orchestration.say_check import WorkedOutcome

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ai_assistant.core.protocols import ActionPolicy
    from ai_assistant.core.types import Sight
    from ai_assistant.orchestration.say_check import SayCheckFacts, WorkedOut

__all__ = [
    "STAND_IN_COUNTED",
    "AlsoAsks",
    "HeldBy",
    "WouldHave",
    "asks_without_the_floor",
    "hold_counted",
]

_log = structlog.get_logger(__name__)

#: The second asks given up while they still ran, each held until it has unwound: the loop
#: keeps only a weak reference to a task.
_GIVEN_UP: set[asyncio.Task[PermissionRuling]] = set()

#: §6:4's one event, for each call either rule of the stand-in holds.
STAND_IN_COUNTED: Final = "stand_in_counted"


class HeldBy(StrEnum):
    """Which of the stand-in's two rules held a call (ADR-0398 §2:3, §6:4)."""

    STAND_IN = "stand_in"
    """The authorizer's hold, ``_STAND_IN``: a call that leaves the hub, no binding carrying
    the fact, in an activation that has read outside content (ADR-0306 §4:4)."""
    LINEAGE_FLOOR = "lineage_floor"
    """ADR-0181 §5:2's floor: the policy confirms a call whose binding carries
    ``planned_with_external_content``."""


class WouldHave(StrEnum):
    """What ADR-0397's check would have done of the call, in §6:4's three words."""

    RUN = "run"
    """Allowed for everyone it runs for; a second card is a yes another check needs."""
    FIRST_CARD = "first_card"
    """The first card, on the level, on another in the say, or on both."""
    NOT_DONE = "not_done"
    """Not done, someone to ask or no one."""
    NOT_WORKED_OUT = "not_worked_out"
    """The count worked nothing out for the call: the call a ``request_approval`` asks
    about, a round handed nothing the count reads, a second card whose holder the built
    check did not read, or a fault in working it out."""

    @classmethod
    def of(cls, worked: WorkedOut | None) -> WouldHave:
        """The word for a worked-out outcome, or for none."""
        if worked is None:
            return cls.NOT_WORKED_OUT
        outcome = worked.outcome
        if outcome in {WorkedOutcome.ALLOWED, WorkedOutcome.SECOND_CARD}:
            return cls.RUN
        if outcome in {WorkedOutcome.NOT_DONE, WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK}:
            return cls.NOT_DONE
        return cls.FIRST_CARD


class AlsoAsks(StrEnum):
    """Another check that already needs a yes of the call, as §6:4's last field codes it.

    Closed, **added to and never renamed**. The order is the event's.
    """

    CHECK = "check"
    """The built check needs a yes of it (ADR-0379 §3:3)."""
    SECOND_CARD = "second_card"
    """ADR-0397's check would ask its second card: a grant that asks applies (§2:5)."""
    POLICY = "policy"
    """The policy asks on a ground other than the floor's: ADR-0021 §5's floors, a
    threshold (the floor's held call alone; a call the stand-in holds the policy allowed)."""
    POLICY_UNKNOWN = "policy_unknown"
    """Whether the policy asks on another ground could not be told at once."""
    MARK = "mark"
    """The check of a send has it beyond the work's mark (ADR-0396 §4:4)."""
    RULE = "rule"
    """A rule needs approval of its every call (ADR-0364 §7:5): an email, a person model's
    call."""


def _without_the_fact(request: ActionRequest) -> ActionRequest:
    """A revalidated copy of ``request`` whose binding does not carry the fact."""
    dumped = request.model_dump()
    binding = dumped.get("egress_binding")
    if isinstance(binding, dict):
        binding["planned_with_external_content"] = False
    return ActionRequest.model_validate(dumped)


def _unwound(task: asyncio.Task[PermissionRuling]) -> None:
    """Let go of a given-up ask once it has unwound, its fault read so none is reported."""
    _GIVEN_UP.discard(task)
    if not task.cancelled():
        task.exception()


def asks_without_the_floor(policy: ActionPolicy, request: ActionRequest) -> bool | None:
    """Whether ``policy`` asks of ``request`` on a ground other than the lineage floor.

    The policy is asked again over a copy of the request with the fact cleared, which no
    trail, record or state sees. It is given no time: the ask starts eagerly as a task of
    its own, so an ``ActionPolicy`` that awaits nothing (ADR-0065) answers before this
    returns; one that would wait is cancelled there and left to unwind as a task, through
    its own cleanup and never awaited here, so it can neither stall nor delay the round.

    Args:
        policy: The policy the call was ruled by.
        request: The call's request as it was ruled on.

    Returns:
        ``True`` where the copy's ruling is not an allow, ``False`` where it is, and
        ``None`` where it could not be told at once: the policy would wait, or raised.
    """
    try:
        loop = asyncio.get_running_loop()
        pending = policy.decide(_without_the_fact(request))
    except Exception:  # a fault in the ask is no answer, never a guess
        return None
    try:
        task = loop.create_task(pending, eager_start=True)
    except Exception:  # an ask no task can run is no answer either
        if inspect.iscoroutine(pending):
            pending.close()
        return None
    if not task.done():
        # It would wait: cancelled, and left to unwind on its own (ADR-0398 §6:2).
        _GIVEN_UP.add(task)
        task.add_done_callback(_unwound)
        task.cancel()
        return None
    if task.cancelled() or task.exception() is not None:
        return None
    return task.result().outcome is not PermissionOutcome.ALLOW


def _level_code(facts: SayCheckFacts | None) -> str:
    """The level of the work's context, by level, or ``unset`` with nothing to read."""
    return "unset" if facts is None else facts.context_level.value


def hold_counted(  # noqa: PLR0913 — §6:4's fields, each its own keyword
    held: HeldBy,
    *,
    tool: str,
    worked: WorkedOut | None,
    facts: SayCheckFacts | None,
    sight: Sight | None,
    also: Iterable[AlsoAsks],
) -> None:
    """Write §6:4's one event for a call ``held`` holds, in codes and levels alone (§6:5).

    The level of the work's context is under a key the hub log's own ``level`` leaves
    alone; what else asks is a list of values under a key the redaction leaves alone. No
    text, no person's words and no identifier, and to the hub's log alone.

    Args:
        held: Which of the two rules held it.
        tool: The call's capability, a declared name.
        worked: ADR-0397's worked-out outcome for the call, or ``None`` where none was.
        facts: What the round's count read, or ``None`` where it was handed nothing.
        sight: The work's sight, whose kind and bounds are coded, or ``None`` likewise.
        also: Each other check that already needs a yes of it.
    """
    needed = set(also)
    if worked is not None and worked.outcome is WorkedOutcome.SECOND_CARD:
        needed.add(AlsoAsks.SECOND_CARD)
    _log.info(
        STAND_IN_COUNTED,
        stage="authorizing",
        reader="unset" if sight is None else sight.reader.value,
        bounds=[] if sight is None else list(sight.codes),
        tool=tool,
        held_by=held.value,
        context_level=_level_code(facts),
        would_have=WouldHave.of(worked).value,
        also_needs_yes=[one.value for one in AlsoAsks if one in needed],
    )
