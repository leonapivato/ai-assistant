"""The model's one seam onto a score: ``keep_private`` (ADR-0393 §4:7, §4:8).

A model of a work narrows a score through one built-in call planning is offered, naming
one block it was shown by its label, which narrows that block's score, setter
``PROPOSED``, to the home's people (§4:7, ADR-0372 §3:6, §3:7). Code refuses it, writing
nothing, where the block is of another home than the one its work's records land in, its
label was not shown, or the narrowing would leave the score where it is or widen it; and
nothing a model, an instruction or an input says widens a score (§4:8, ADR-0372 §3:8).

**Three parts, one module**, as :mod:`~ai_assistant.orchestration.person_calls` is: the
declaration (:data:`KEEP_PRIVATE`), which of its arguments name a block by its label
(:data:`KEEP_PRIVATE_LABEL_ARGUMENTS`, ADR-0307 §5:2), and the runner,
:class:`KeepPrivateCalls`, which acting reaches through its own-records seam and never
through ``ToolInvoker`` (ADR-0306 §3:3). It is an **inside action** (ADR-0292 §12:1): its
effect is the assistant's own records, it never leaves the hub, its outcome is never
unknown, its result carries no outside text, and it is safe to repeat, a second call
changing nothing.

**Allowed by its default grant at a bar of none** (§4:7, ADR-0390 §4:2): narrowing is free,
so anyone's work at any level may make it, and no rule asks for approval of it.

**The block is a memory, named by its ``M`` label.** The call's one argument decides
which record it narrows, and nothing else decides anything: the people it narrows to are
the memory's home's people, the setter ``PROPOSED`` and the instant the work's clock, each
code's. Planning maps the label to the memory's id before authorizing and refuses whole,
naming nothing, a label it was never shown (ADR-0307 §5:3), or one naming any other kind
of thing. A memory is the one kind of block planning is shown by a label whose record
carries a score that a store member can narrow alone; every other kind is left to a later
decision and refused by that check.

**What it writes.** The memory's score met with its home's people, setter ``PROPOSED``,
at the work's clock, by :meth:`~ai_assistant.core.types.Placement.folded_with` (§4:5): the
meet, never a replacement, so the score it writes lies inside the one it read. That meet
is ADR-0217 §3's, under which a proposal never overwrites a setter of ``OWNER_ACT`` or
``DERIVED`` (§3:4, §3:14, §3:15), so a score a person set by their own act, or one a
write's rule derived, is left as it is. Written as the owner's ``guard`` writes a memory's
score, through the memory store bound to the work's sight, conditioned on the revision it
read, and decided once again on a fresh read where another write landed between. A memory
names and is named along no score (ADR-0392 §7:1), so nothing else narrows with it: what
the observer's proposal writes on a memory is its own score alone, too (ADR-0217 §4).

**Not done, with the reason.** A memory of another home than the work's (§4:8), one
already as private as this can make it, or narrower, which a narrowing would leave where
it is or widen (§4:8), and one whose score a person set by their own act, each come back
:class:`~ai_assistant.orchestration.person_calls.NotDone` and write nothing; so does one
no longer held, and a store that could not be read or written.

**It logs stage and code-owned reason only**, never a memory's words (ADR-0275 §8).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import MemoryStoreError, MemoryStoreStaleError
from ai_assistant.core.types import (
    CapabilityEffect,
    CapabilityResult,
    CostBasis,
    DataTier,
    DefaultGrant,
    GrantHow,
    Idempotency,
    LabelKind,
    Memory,
    MemoryWrite,
    MemoryWriteMode,
    Placement,
    PlacementSetter,
    Reversibility,
    RiskLevel,
    Sureness,
    ToolCost,
    ToolDefinition,
    ToolOutcome,
    ToolResult,
    home_people,
    said_folded,
)
from ai_assistant.orchestration.activation_state import active_state, work_sight
from ai_assistant.orchestration.person_calls import NotDone

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import MemoryStore
    from ai_assistant.core.types import ToolCall
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores

__all__ = [
    "KEEP_PRIVATE",
    "KEEP_PRIVATE_CAPABILITY",
    "KEEP_PRIVATE_LABEL_ARGUMENTS",
    "MEMORY_ARGUMENT",
    "KeepPrivateCalls",
]

_log = structlog.get_logger(__name__)

#: The capability, and its one declaration's id.
KEEP_PRIVATE_CAPABILITY: Final = "keep_private"

#: The one argument: the memory, by its ``M`` label.
MEMORY_ARGUMENT: Final = "memory"

KEEP_PRIVATE: Final = ToolDefinition(
    id=KEEP_PRIVATE_CAPABILITY,
    capability=KEEP_PRIVATE_CAPABILITY,
    description=(
        "Keep one memory private: from now on it is shown or said only where no one but the "
        "people it belongs to can see or hear it.\n"
        "\n"
        "Keep one private at your own judgement, or when the person this work is for asks. It "
        "only ever makes a memory more private.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused\n"
        "result: with done, kept private"
    ),
    risk_level=RiskLevel.LOW,
    # A person can widen it again (ADR-0390 §4:3); the model cannot, so no phrase of
    # undoing fits, which is what ``RECOVERABLE`` says (ADR-0364 §7:3).
    reversibility=Reversibility.RECOVERABLE,
    side_effecting=True,
    reads=(DataTier.PERSONAL,),
    writes=(DataTier.PERSONAL,),
    discloses=(),
    cost=ToolCost(basis=CostBasis.FREE),
    # A second call on the same memory changes nothing (§4:8).
    idempotency=Idempotency.NATURAL,
    effect=CapabilityEffect.OWN_RECORDS,
    leaves_hub=False,
    result=CapabilityResult.NO_OUTSIDE_TEXT,
    outcome_can_be_unknown=False,
    safe_to_repeat=True,
    # ADR-0393 §4:7, ADR-0390 §4:2: narrowing is free.
    default_grant=DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.NONE),
    parameters_schema={
        "type": "object",
        "properties": {
            MEMORY_ARGUMENT: {
                "type": "string",
                "minLength": 1,
                "description": "The memory to keep private, by its M label.",
            }
        },
        "required": [MEMORY_ARGUMENT],
        "additionalProperties": False,
    },
)
"""``keep_private``: one memory, named by its ``M`` label (ADR-0393 §4:7)."""

#: Which of the call's arguments name a block by label (ADR-0307 §5:2): planning maps it
#: to the memory's id, and refuses whole a call naming a label it was never shown (§5:3).
KEEP_PRIVATE_LABEL_ARGUMENTS: Final[Mapping[str, Mapping[str, LabelKind]]] = {
    KEEP_PRIVATE_CAPABILITY: {MEMORY_ARGUMENT: LabelKind.MEMORY}
}

#: The code-owned reasons a call is not done for (ADR-0393 §4:8), each logged by a word.
_NO_WORK: Final = "it runs only inside a work"
_MALFORMED: Final = "the call's arguments are malformed"
_NOT_HELD: Final = "that memory is no longer held"
_OTHER_HOME: Final = (
    "it is kept for other people than this work's records are, so this work cannot change "
    "who may see it"
)
_ALREADY_PRIVATE: Final = "it is already private"
_PERSONS_CHOICE: Final = "a person chose who may see it, and only a person changes that"
_STORE_FAULT: Final = "the memory could not be read or written"

#: What a done call returns.
_KEPT_PRIVATE: Final = "kept private"


def _not_done(reason: str, word: str) -> NotDone:
    _log.info("keep_private_not_done", stage="acting", reason=word)
    return NotDone(reason=reason)


class KeepPrivateCalls:
    """Run a ``keep_private`` call, the model's narrowing of a memory's score (§4:7).

    Structurally acting's ``OwnRecordsCalls``: acting awaits it to its end, and it
    answers ``succeeded`` where it narrowed the score and :class:`NotDone` with the
    reason where it wrote nothing: never ``indeterminate``.
    """

    def __init__(self, *, stores: BoundStores, now: Clock) -> None:
        """Wire the runner to the memory store it narrows through.

        Args:
            stores: The holder giving the memory store, bound to the calling work's sight
                (ADR-0383 §7:7).
            now: The clock a narrowing is stamped by where the work carries none of its
                own; the work's clock otherwise. Either is read through
                :func:`~ai_assistant.core.clock.checked_clock` (ADR-0026 §2).
        """
        self._stores = stores
        self._now = checked_clock(now, owner="KeepPrivateCalls")

    async def run(self, call: ToolCall) -> ToolResult | NotDone:
        """Narrow the named memory's score to its home's people, or say why not.

        Args:
            call: The authorized call, its label already mapped to the memory's id.

        Returns:
            ``succeeded`` with what it did, or :class:`NotDone` with the reason, where
            nothing was written.
        """
        state = active_state()
        if state is None or state.sight is None:
            return _not_done(_NO_WORK, "no_work")
        memory_id = call.request.parameters.get(MEMORY_ARGUMENT)
        if not isinstance(memory_id, str) or not memory_id.strip():
            return _not_done(_MALFORMED, "malformed")
        # ADR-0383 §7:7: read and written through the store bound to the work's sight, so
        # a memory it does not see is one the store does not hold.
        memory = self._stores.memory(work_sight())
        try:
            try:
                return await self._narrowed(memory, memory_id, state, call)
            except MemoryStoreStaleError:
                # Another write landed between the read and the write, and nothing was
                # written: the decision is made again on what the memory now carries.
                return await self._narrowed(memory, memory_id, state, call)
        except MemoryStoreError:
            _log.warning("keep_private_not_done", stage="acting", reason="store_fault")
            return NotDone(reason=_STORE_FAULT)
        except ClockReadingError:
            # ADR-0026 §4: a reading no score can carry is translated here, before any
            # write, so nothing is written for it.
            _log.warning("keep_private_not_done", stage="acting", reason="clock")
            return NotDone(reason=_STORE_FAULT)

    async def _narrowed(
        self, memory: Bound[MemoryStore], memory_id: str, state: ActivationState, call: ToolCall
    ) -> ToolResult | NotDone:
        """Read the memory, decide §4:8's refusals on what it carries, and write once.

        The write folds what the call contributes into what the record carries
        (``ActivationState.call_said``): the work's own, or under a ticket its tapper's
        voice alone (ADR-0407 §10:2).
        """
        record = await memory.get(memory_id)
        if not isinstance(record, Memory):
            return _not_done(_NOT_HELD, "not_held")
        # §4:8: a block of a home other than the one its work's records land in.
        if record.home != state.home:
            return _not_done(_OTHER_HOME, "another_home")
        held = record.placement
        clock = (
            self._now
            if state.clock is None
            else checked_clock(state.clock, owner="KeepPrivateCalls")
        )
        proposed = Placement(
            reach=home_people(record.home), set_by=PlacementSetter.PROPOSED, set_at=clock()
        )
        # §4:5: the meet with what it held, never a replacement; ADR-0217 §3's, which keeps
        # a person's act and a derivation from being overwritten by a proposal.
        narrowed = held.folded_with(proposed)
        if narrowed.reach == held.reach and narrowed.set_by is held.set_by:
            # §4:8: the narrowing would leave the score where it is, or widen it; an
            # instant alone is no narrowing, so none is written for one.
            if held.reach.is_anyone:
                return _not_done(_PERSONS_CHOICE, "a_persons_choice")
            return _not_done(_ALREADY_PRIVATE, "already_private")
        say, level = said_folded(record, *state.call_said(call))
        await memory.write_atomic(
            [
                MemoryWrite(
                    # ADR-0395 §3:5: a work's write that changes a record folds the
                    # work's say and level into the record's, so none falls out or rises.
                    record=record.model_copy(
                        update={"placement": narrowed, "say": say, "level": level}
                    ),
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=record.revision,
                )
            ]
        )
        _log.info("keep_private_done", stage="acting")
        return ToolResult(outcome=ToolOutcome.SUCCEEDED, output=_KEPT_PRIVATE)
