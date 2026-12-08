"""Shared conformance suite for the PlanStore Protocol (ADR-0014).

Every ``PlanStore`` implementation must pass this suite (CONTRIBUTING, "Protocol
conformance suites"). A concrete test subclasses :class:`PlanStoreContract` and
overrides the ``store`` fixture.

This suite matters more than most: `InMemoryPlanStore`, `SqlitePlanStore` and
`FakePlanStore` re-implement the stop record (ADR-0297 §1) and acting's effect
records (ADR-0306 §6) independently — the fake cannot import the subsystem it stands
in for — so this is what stops them drifting. It asserts only behaviour the
*contract* guarantees, never how a given store keys its ids.

It pins the members the phases use, and the observer's three over its observation
records (ADR-0329 §16:9). The members ADR-0309 §5 retired have left the Protocol and
every store, so nothing here pins them.

Named ``*_contract`` (not ``test_*``) so pytest collects it only via a
``Test``-prefixed subclass, never the abstract base directly.
"""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any, Final, Protocol, cast

import pytest
import structlog

from ai_assistant.core.errors import ClaimStopped, PlanningError
from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    PLACED_CAPABILITY,
    UNKNOWN,
    ActivationEffect,
    ActivationEffectClaim,
    ApprovalCard,
    ApprovalGiver,
    ApprovalOutcomePush,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalStepAnswer,
    ApprovalTap,
    ApprovalWriteAnswer,
    CapabilityEffect,
    ChannelIdentity,
    CostBasis,
    DueAfterTasks,
    DueAt,
    DueNow,
    DueOnRule,
    EvidenceItemPart,
    FindingOutcome,
    FindingUnwritten,
    FramedMemory,
    Idempotency,
    InputPart,
    MemoryDecisionKind,
    MemoryOperationKind,
    ObservationAttempt,
    ObservationAttemptEnd,
    ObservationFinding,
    ObservationRecord,
    ObservationState,
    ObservationWrite,
    ObserverCall,
    ObserverStep,
    OccurrencePush,
    OccurrenceState,
    PeopleSet,
    Placement,
    PlacementSetter,
    PlanExport,
    QuestionPart,
    RecordHome,
    RequestedCall,
    Reversibility,
    RiskLevel,
    RuleDay,
    RulePush,
    Say,
    ScheduledTask,
    ScheduledTaskAuthor,
    ScheduledTaskWrite,
    Score,
    Sight,
    SightMode,
    Speaker,
    Stamp,
    Sureness,
    TaskRefusal,
    TaskRuleKind,
    TaskSpawn,
    TaskWriteAnswer,
    TicketClaim,
    TicketState,
    ToolCost,
    ToolDefinition,
    ToolOutcome,
    Viewers,
    converted_score,
    derived_level,
    derived_reach,
    derived_say,
    holders_of,
    narrowed_to_the_meet,
    privacy_of,
    rule_score,
    scores_together,
    with_hubs_stamp,
)
from ai_assistant.testing import OWNERS_SCORE, with_phase_declaration
from ai_assistant.testing.cancellation import settle
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import (
    NO_ONES_STAMPS,
    OWNERS_SAY,
    OWNERS_STAMPS,
    STRANGERS_STAMPS,
    home_stamps,
    placed_home_stamps,
)
from sight_equivalence import OWN_ACTIVATION, SIGHTS, ReadCall, assert_answers_alike

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine
    from contextlib import AbstractAsyncContextManager

    from ai_assistant.core.protocols import PlanStore
    from ai_assistant.testing.cancellation import SuspendedMidWrite

_WHEN = datetime(2026, 1, 1, tzinfo=UTC)

#: More ids than one SQLite statement can bind (``SQLITE_MAX_VARIABLE_NUMBER`` is 32766
#: on every SQLite since 3.32), so a read naming this many must be read in parts
#: (issue #3296).
_PAST_SQLITES_BOUND = 33_000


#: What a failure of the cancellation case below means, in one place: every
#: assertion in it is the same invariant seen from a different side.
_RELEASED_EARLY = (
    "the cancelled call released its resource while its own work was still "
    "running, so a second caller reached it concurrently"
)


#: What a record the owner's own act writes carries in this suite: the owner's say, lowering
#: nothing, at the owner's people (ADR-0417 §9's conversion).
_OWNERS_AT_NORMAL: Final = converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE)


def _effect(
    effect_id: str,
    *,
    activation: str = "act-1",
    capability: str = "book_stay",
    values: str = "a" * 64,
) -> ActivationEffect:
    """A call's effect record as acting claims it (ADR-0306 §6), with no outcome."""
    return ActivationEffect(
        id=effect_id,
        activation_id=activation,
        round="r1",
        capability=capability,
        values_digest=values,
        decision_id=f"d-{effect_id}",
        claimed_at=_WHEN,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )


def _spending(
    effect_id: str,
    *,
    activation: str = "act-2",
    part: QuestionPart | None = None,
    capability: str = "book_stay",
    values: str = "a" * 64,
) -> ActivationEffect:
    """A call that runs under an approval, claimed with its part key (ADR-0321 §4:9).

    It is made in the yes's activation, ``act-2`` by default, and spends part 1 of the
    question round ``q-round`` asked unless another part is named.
    """
    return _effect(
        effect_id, activation=activation, capability=capability, values=values
    ).model_copy(update={"part": part or QuestionPart(round="q-round", part=1)})


def _message(effect_id: str, *, activation: str = "act-1") -> ActivationEffect:
    """A message's effect record as claimed, with no outcome and no position."""
    return ActivationEffect(
        id=effect_id,
        activation_id=activation,
        round="r1",
        place="c-1",
        claimed_at=_WHEN,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )


def _line(
    effect_id: str,
    *,
    activation: str = "act-1",
    place: str = "telegram:line",
    text: str | None = "",
) -> ActivationEffect:
    """A message into a line's chat as claimed, carrying its words (ADR-0420 §6:12).

    ``text`` left at its default carries words naming the record; ``None`` carries none.
    """
    return _message(effect_id, activation=activation).model_copy(
        update={"place": place, "text": f"The words of {effect_id}." if text == "" else text}
    )


def _observation(
    episode: str = "activation:act-1",
    *,
    calls: tuple[datetime, ...] = (_WHEN,),
    state: ObservationState = ObservationState.PROCESSED,
) -> ObservationRecord:
    """An observation record as the observer writes one (ADR-0329 §16:1).

    One attempt, which made a scout call and a commit call per later instant in
    ``calls``, and two findings: one written, creating a memory and adding a support,
    and one that wrote nothing. A waiting record's second finding has no outcome yet.
    """
    first, *rest = calls or (_WHEN,)
    made = tuple(
        ObserverCall(step=ObserverStep.SCOUT if index == 0 else ObserverStep.COMMIT, at=at)
        for index, at in enumerate(calls)
    )
    done = state is not ObservationState.WAITING
    return ObservationRecord(
        episode=episode,
        state=state,
        attempts=(
            ObservationAttempt(
                started_at=min((first, *rest)),
                calls=made,
                end=ObservationAttemptEnd.FINISHED if done else ObservationAttemptEnd.FAILED,
            ),
        ),
        next_attempt_at=None if done else _WHEN + timedelta(minutes=5),
        findings=(
            ObservationFinding(
                id="f1",
                episode=episode,
                claim="The user's sister is called Ada.",
                rests_on=(InputPart(episode=episode, message=0),),
                candidate="effect-remember",
                outcome=FindingOutcome(
                    at=_WHEN,
                    ruling=MemoryDecisionKind.ACCEPT,
                    writes=(
                        ObservationWrite(
                            memory="memory-ada",
                            operations=(
                                MemoryOperationKind.CREATE,
                                MemoryOperationKind.ADD_SUPPORT,
                            ),
                        ),
                    ),
                ),
                score=OWNERS_STAMPS,
            ),
            ObservationFinding(
                id="f2",
                episode=episode,
                claim="The report said the flight is delayed.",
                rests_on=(EvidenceItemPart(episode=episode, digest=0, item=1),),
                outcome=(
                    FindingOutcome(at=_WHEN, unwritten=FindingUnwritten.NOT_KEPT) if done else None
                ),
                score=OWNERS_STAMPS,
            ),
        ),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


#: The owner's sights, one for each domain an owner's act may name and one for none
#: (ADR-0385 §3:3), by name.
_OWNERS_ACTS: Final[dict[str, Sight]] = {
    "from-none": Sight.of_owners_act(None),
    "from-the-owners-domain": Sight.of_owners_act(RecordHome.owners()),
    "from-the-shared-things": Sight.of_owners_act(RecordHome.shared()),
}


def _stamped_round_validation(sureness: object) -> Score:
    """The owner's score, its one stamp's sureness ``sureness`` past the stamp's validation."""
    stamp = Stamp.model_construct(
        speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=sureness
    )
    return Score.model_construct(stamps=(stamp,))


class _CancellationOp(Protocol):
    """One locked ``PlanStore`` operation the ADR-0060 case drives (#370, #397).

    Each :attr:`name` selects a distinct ``async with self._lock:
    _run_to_completion(...)`` site; the suite runs the same
    cancelled-first / concurrent-second scenario against every one, so a
    regression reintroduced at any single site is caught rather than only at
    one. :meth:`first` and :meth:`second` act on *independent* subjects, so the
    concurrent second succeeds whatever the cancelled first's indeterminate effect
    turns out to be — which matters most for ``claim_activation_effect``, whose
    one indivisible step would otherwise couple them.

    **Reads are operations too** (#397). ADR-0060 §3 binds any method that acquires
    the resource, and every locked read here holds the connection lock around its
    own worker-thread SQL — so a regression replacing one read's
    ``_run_to_completion`` with a bare ``to_thread`` would hand the connection to a
    concurrent caller while that read's worker still used it, and every write case
    would still pass.
    """

    name: str

    async def prepare(self, store: PlanStore) -> None:
        """Establish anything the operation needs before it can run."""
        ...

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The call the case suspends inside the resource and then cancels."""
        ...

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The concurrent call barred from the resource until the first is done."""
        ...

    async def verify(self, store: PlanStore) -> None:
        """Assert the resource survived: the second call is whole and reads work."""
        ...


class _ClearOp:
    """The ``clear`` write."""

    name = "clear"

    async def prepare(self, store: PlanStore) -> None:
        """A stop record and an effect record to remove, so ``clear`` does real work."""
        await store.record_stop("act-A")
        await store.claim_activation_effect(_effect("eB", activation="act-B"), match=None)

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Clear the store — the call that is cancelled."""
        return store.clear()

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Clear again concurrently."""
        return store.clear()

    async def verify(self, store: PlanStore) -> None:
        """The store is empty and still serves reads."""
        exported = await store.export()
        assert exported.stopped_activations == ()
        assert exported.activation_effects == ()


class _ReadOp:
    """A locked ``PlanStore`` read, driven against a store seeded the same way (#397).

    The two calls are the *same* read against independent subjects, because what
    distinguishes a read op is its lock site and both calls have to enter it.
    Nothing is asserted about the cancelled read's answer — it has none, its task
    was cancelled — so :meth:`verify` pins the state the second call had to see,
    re-read once the scenario is over.
    """

    name = ""

    async def prepare(self, store: PlanStore) -> None:
        """Seed two activations' effect records and a stop for the reads to answer from."""
        await store.claim_activation_effect(_effect("eA", activation="act-1"), match=None)
        await store.claim_activation_effect(_effect("eB", activation="act-2"), match=None)
        await store.record_stop("act-3")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The read the case suspends inside the resource and then cancels."""
        raise NotImplementedError

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The concurrent read barred from the resource until the first is done."""
        raise NotImplementedError

    async def verify(self, store: PlanStore) -> None:
        """A read cancelled mid-flight leaves the store whole and still readable."""
        read = await store.activation_effects(["act-1", "act-2"])
        assert [one.id for one in read] == ["eA", "eB"]
        assert (await store.export()).stopped_activations == ("act-3",)


class _PartEffectsOp(_ReadOp):
    """``part_effects`` — the read by question part, its own lock site (ADR-0321 §4:9)."""

    name = "part_effects"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read by part — the call that is cancelled."""
        return store.part_effects([QuestionPart(round="q-round", part=1)])

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read by part again concurrently."""
        return store.part_effects([QuestionPart(round="q-round", part=1)])


class _PlaceMessagesOp(_ReadOp):
    """``place_messages`` — the read of a place's messages, its own lock site (§6:12)."""

    name = "place_messages"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read a place's messages — the call that is cancelled."""
        return store.place_messages("c-1", limit=5)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read them again concurrently."""
        return store.place_messages("c-1", limit=5)


class _ExportOp(_ReadOp):
    """``export`` — the whole-store read, its own lock site."""

    name = "export"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Export everything — the call that is cancelled."""
        return store.export()

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Export again concurrently."""
        return store.export()


class _RecordStopOp:
    """The ``record_stop`` write (ADR-0297 §1), naming two independent activations."""

    name = "record_stop"

    async def prepare(self, store: PlanStore) -> None:
        """Nothing: a stop record names no row the store must already hold."""

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Stop activation A — the call that is cancelled."""
        return store.record_stop("act-A")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Stop activation B concurrently."""
        return store.record_stop("act-B")

    async def verify(self, store: PlanStore) -> None:
        """Activation B's record is held; the store still serves reads."""
        assert "act-B" in (await store.export()).stopped_activations


class _ClaimActivationEffectOp:
    """The ``claim_activation_effect`` write (ADR-0306 §6:2), on two activations.

    Its stop, backstop and write are one indivisible step, so a release before its own
    work finished would let a second claim decide against a record not yet written.
    """

    name = "claim_activation_effect"

    async def prepare(self, store: PlanStore) -> None:
        """Nothing: a claim names no row the store must already hold."""

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Claim activation A's effect — the call that is cancelled."""
        return store.claim_activation_effect(_effect("eA", activation="act-A"), match=None)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Claim activation B's effect concurrently."""
        return store.claim_activation_effect(_effect("eB", activation="act-B"), match=None)

    async def verify(self, store: PlanStore) -> None:
        """Activation B's record landed whole; the store still serves reads."""
        assert [one.id for one in await store.activation_effects(["act-B"])] == ["eB"]


class _FinishActivationEffectOp:
    """The ``finish_activation_effect`` write (ADR-0306 §6:4), on two records."""

    name = "finish_activation_effect"

    async def prepare(self, store: PlanStore) -> None:
        """Two claimed records to finish."""
        await store.claim_activation_effect(_effect("eA", activation="act-A"), match=None)
        await store.claim_activation_effect(_effect("eB", activation="act-B"), match=None)

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Finish record A — the call that is cancelled."""
        return store.finish_activation_effect("eA", ToolOutcome.SUCCEEDED)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Finish record B concurrently."""
        return store.finish_activation_effect("eB", ToolOutcome.FAILED)

    async def verify(self, store: PlanStore) -> None:
        """Record B carries its outcome; the store still serves reads."""
        (held,) = await store.activation_effects(["act-B"])
        assert held.outcome is ToolOutcome.FAILED


class _WriteObservationOp:
    """The ``write_observation`` write (ADR-0329 §16:9), on two episodes."""

    name = "write_observation"

    async def prepare(self, store: PlanStore) -> None:
        """Nothing: a first write names no record the store must already hold."""

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Write episode A's record — the call that is cancelled."""
        return store.write_observation(_observation("episode-A"), expected_revision=0)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Write episode B's record concurrently."""
        return store.write_observation(_observation("episode-B"), expected_revision=0)

    async def verify(self, store: PlanStore) -> None:
        """Episode B's record landed whole; the store still serves reads."""
        (held,) = await store.observations(["episode-B"])
        assert held.findings == _observation("episode-B").findings


class _ObservationReadOp(_ReadOp):
    """A read of the observation records, seeded with one beside the effect records."""

    async def prepare(self, store: PlanStore) -> None:
        """The effect records and stop the other reads see, and one observation record."""
        await super().prepare(store)
        await store.write_observation(_observation("episode-A"), expected_revision=0)

    async def verify(self, store: PlanStore) -> None:
        """The observation record is still whole, and so is the rest."""
        await super().verify(store)
        assert [one.episode for one in await store.observations(["episode-A"])] == ["episode-A"]


class _ObservationsOp(_ObservationReadOp):
    """``observations`` — the read by episode id, its own lock site (ADR-0329 §16:9)."""

    name = "observations"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read the record — the call that is cancelled."""
        return store.observations(["episode-A"])

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read it again concurrently."""
        return store.observations(["episode-A"])


class _ObserverCallsSinceOp(_ObservationReadOp):
    """``observer_calls_since`` — the budget's count, its own lock site (ADR-0329 §16:9)."""

    name = "observer_calls_since"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Count the calls — the call that is cancelled."""
        return store.observer_calls_since(_WHEN)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Count them again concurrently."""
        return store.observer_calls_since(_WHEN)


class _ActivationEffectsOp(_ReadOp):
    """``activation_effects`` — a read of acting's records, its own lock site."""

    name = "activation_effects"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read the records — the call that is cancelled."""
        return store.activation_effects(["act-1"])

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read them again concurrently."""
        return store.activation_effects(["act-1"])


# --- the Task Scheduler's scheduled tasks (ADR-0350 §12:3) ---------------------------

#: The person the scheduled tasks below are for, and another.
_PERSON = "person:owner"
_OTHER = "person:guest"

#: Where the tasks below were set: a conversation, and the line's chat.
_HUB_CHAT = ChannelIdentity(channel_type="conversation", instance_id="c-1")
_LINE = ChannelIdentity(channel_type="telegram", instance_id="line")

#: The limits the cases below write under, §12:5's defaults.
_CHAIN_LIMIT = 10
_PENDING_LIMIT = 50


def _spawn(  # noqa: PLR0913 — every part a case below varies
    task_id: str,
    *,
    person: str = _PERSON,
    when: DueNow | DueAt | DueAfterTasks | DueOnRule | None = None,
    places: tuple[ChannelIdentity, ...] = (),
    replaces: str | None = None,
    outside: bool = False,
    author: ScheduledTaskAuthor = ScheduledTaskAuthor.ASSISTANT,
    first_due_at: datetime | None = None,
    level: Sureness | None = None,
    connection: str | None = None,
    score: Score | None = None,
) -> TaskSpawn:
    """A spawn as the actuator states it (ADR-0350 §3:6), due now unless told otherwise.

    A rule's spawn carries the instant of its first occurrence, as its caller computed
    it (ADR-0340 §9:1). Who set it is its requesters (ADR-0418 §5:7, §5:8): the person it
    is for where its author is the person, or where it is for someone other than the
    owner, whom a task is for being derived from its requesters; Unknown, the assistant
    as its author, otherwise. Its setting level is read from its score, which holds the
    owner at normal unless ``level`` says otherwise; ``connection`` is where it was set
    (§6:4).
    """
    persons = author is ScheduledTaskAuthor.PERSON or person != OWNER_PERSON_ID
    if score is None:
        score = (
            _OWNERS_AT_NORMAL if level is None else converted_score(OWNERS_SAY, level, OWNERS_SCORE)
        )
    return TaskSpawn(
        id=task_id,
        requesters=(person,) if persons else (UNKNOWN,),
        setting_connection=connection,
        when=when or DueNow(),
        places=places,
        instruction=f"do the step {task_id}",
        set_in=_HUB_CHAT,
        set_at=_WHEN,
        outside_content=outside,
        replaces=replaces,
        first_due_at=first_due_at,
        score=score,
    )


#: A daily rule at 07:00 in the person's zone, and the instants a caller computed for
#: its occurrences: the store computes none (ADR-0340 §9:5), so a case hands them in.
_DAILY = DueOnRule(repeats=TaskRuleKind.DAILY, time_of_day=time(7, 0))
_DAY = timedelta(days=1)
_FIRST = _WHEN + timedelta(hours=7)


def _due(day: int) -> datetime:
    """The instant a daily rule's occurrence falls due on day ``day``, from the first."""
    return _FIRST + day * _DAY


async def _rule_written(store: PlanStore, task_id: str, **write: Any) -> ScheduledTask:
    """Write a task the person set on a daily rule, first due at :data:`_FIRST`."""
    return await _written(
        store,
        task_id,
        when=write.pop("when", _DAILY),
        author=ScheduledTaskAuthor.PERSON,
        first_due_at=write.pop("first_due_at", _FIRST),
        **write,
    )


def _spawn_effect(effect_id: str, *, activation: str = "act-1") -> ActivationEffect:
    """A spawn's effect record, a call to the spawn capability claimed with no outcome."""
    return _effect(
        effect_id,
        activation=activation,
        capability="spawn",
        values=hashlib.sha256(effect_id.encode()).hexdigest(),
    )


async def _write(  # noqa: PLR0913 — every part a case below varies
    store: PlanStore,
    task_id: str,
    *,
    spawner: str = "act-1",
    chain_limit: int = _CHAIN_LIMIT,
    pending_limit: int = _PENDING_LIMIT,
    replace_any: bool = False,
    **spawn: Any,
) -> ScheduledTaskWrite:
    """Write one task spawned by ``spawner``, its effect record named after the task."""
    return await store.write_scheduled_task(
        _spawn(task_id, **spawn),
        _spawn_effect(f"spawn-{task_id}", activation=spawner),
        match=None,
        replace_any=replace_any,
        chain_limit=chain_limit,
        pending_limit=pending_limit,
    )


async def _written(store: PlanStore, task_id: str, **write: Any) -> ScheduledTask:
    """Write one task and return it as written, failing on any other answer."""
    answer = await _write(store, task_id, **write)
    assert answer.answer is TaskWriteAnswer.WRITTEN, answer
    assert answer.task is not None
    return answer.task


async def _held(store: PlanStore, task_id: str) -> ScheduledTask:
    """The task the store holds under ``task_id``."""
    (task,) = await store.scheduled_tasks([task_id])
    return task


async def _state(store: PlanStore, task_id: str) -> OccurrenceState:
    """The state of the one occurrence of the task held under ``task_id``."""
    (occurrence,) = (await _held(store, task_id)).occurrences
    return occurrence.state


async def _step(store: PlanStore, task_id: str, activation: str) -> ScheduledTask:
    """Push a task's occurrence to ``activation``, failing unless it is pushed."""
    assert await store.mark_occurrence_pushed(task_id, 1, activation) is OccurrencePush.PUSHED
    return await _held(store, task_id)


class _ScheduleOp:
    """A locked Task Scheduler operation (ADR-0350 §12:3), driven as every other is.

    Seeded with two tasks due now, ``tA`` and ``tB``, each spawned by its own
    activation, and ``tB``'s occurrence pushed to ``act-B``, so the cancelled call and
    the concurrent one act on independent subjects whatever the first's effect.
    """

    name = ""

    async def prepare(self, store: PlanStore) -> None:
        """Two tasks, one pushed, for the operation to act on."""
        await _written(store, "tA", spawner="act-spawner-A")
        await _written(store, "tB", spawner="act-spawner-B")
        await _step(store, "tB", "act-B")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The call the case suspends inside the resource and then cancels."""
        raise NotImplementedError

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The concurrent call barred from the resource until the first is done."""
        raise NotImplementedError

    async def verify(self, store: PlanStore) -> None:
        """Both tasks are still held whole, and the store still serves reads."""
        assert [one.id for one in await store.scheduled_tasks(["tA", "tB"])] == ["tA", "tB"]


class _WriteScheduledTaskOp(_ScheduleOp):
    """``write_scheduled_task``: the spawn's one step (§3:3)."""

    name = "write_scheduled_task"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Write task C — the call that is cancelled."""
        return _write(store, "tC", spawner="act-spawner-C")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Write task D concurrently."""
        return _write(store, "tD", spawner="act-spawner-D")

    async def verify(self, store: PlanStore) -> None:
        """Task D landed whole with its effect record."""
        await super().verify(store)
        assert [one.id for one in await store.scheduled_tasks(["tD"])] == ["tD"]
        assert [one.id for one in await store.activation_effects(["act-spawner-D"])] == ["spawn-tD"]


class _CancelScheduledTaskOp(_ScheduleOp):
    """``cancel_scheduled_task`` (§9:5)."""

    name = "cancel_scheduled_task"

    async def prepare(self, store: PlanStore) -> None:
        """A third pending task beside the two."""
        await super().prepare(store)
        await _written(store, "tC", spawner="act-spawner-C")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Cancel task A — the call that is cancelled."""
        return store.cancel_scheduled_task("tA")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Cancel task C concurrently."""
        return store.cancel_scheduled_task("tC")

    async def verify(self, store: PlanStore) -> None:
        """Task C is cancelled."""
        await super().verify(store)
        assert await _state(store, "tC") is OccurrenceState.CANCELLED


class _MarkOccurrencePushedOp(_ScheduleOp):
    """``mark_occurrence_pushed`` (§7:5)."""

    name = "mark_occurrence_pushed"

    async def prepare(self, store: PlanStore) -> None:
        """A third pending task beside the two."""
        await super().prepare(store)
        await _written(store, "tC", spawner="act-spawner-C")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Push task A — the call that is cancelled."""
        return store.mark_occurrence_pushed("tA", 1, "act-A")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Push task C concurrently."""
        return store.mark_occurrence_pushed("tC", 1, "act-C")

    async def verify(self, store: PlanStore) -> None:
        """Task C is pushed."""
        await super().verify(store)
        assert await _state(store, "tC") is OccurrenceState.PUSHED


class _SettleOccurrenceOp(_ScheduleOp):
    """``settle_occurrence`` (§7:6, §8)."""

    name = "settle_occurrence"

    async def prepare(self, store: PlanStore) -> None:
        """Task A pushed too, so both have an occurrence to settle."""
        await super().prepare(store)
        await _step(store, "tA", "act-A")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Settle task A's occurrence — the call that is cancelled."""
        return store.settle_occurrence("act-A", OccurrenceState.DONE)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Settle task B's concurrently."""
        return store.settle_occurrence("act-B", OccurrenceState.COULDNT_FINISH)

    async def verify(self, store: PlanStore) -> None:
        """Task B's occurrence ended as it was settled."""
        await super().verify(store)
        assert await _state(store, "tB") is OccurrenceState.COULDNT_FINISH


class _StopPushedActivationOp(_ScheduleOp):
    """``stop_pushed_activation`` (§9:10)."""

    name = "stop_pushed_activation"

    async def prepare(self, store: PlanStore) -> None:
        """Task A pushed too, so both name a pushed activation."""
        await super().prepare(store)
        await _step(store, "tA", "act-A")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Stop act-A — the call that is cancelled."""
        return store.stop_pushed_activation("act-A")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Stop act-B concurrently."""
        return store.stop_pushed_activation("act-B")

    async def verify(self, store: PlanStore) -> None:
        """act-B carries its stop record."""
        await super().verify(store)
        assert await store.stopped_activations(["act-B"]) == ("act-B",)


class _ConfirmMessageEffectOp(_ScheduleOp):
    """``confirm_message_effect`` (§8:11)."""

    name = "confirm_message_effect"

    async def prepare(self, store: PlanStore) -> None:
        """Two messages claimed with no outcome, beside the tasks."""
        await super().prepare(store)
        await store.claim_activation_effect(_message("mA", activation="act-A"), match=None)
        await store.claim_activation_effect(_message("mB", activation="act-B"), match=None)

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Confirm message A — the call that is cancelled."""
        return store.confirm_message_effect("mA", delivered=True, position=3)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Confirm message B absent concurrently."""
        return store.confirm_message_effect("mB", delivered=False)

    async def verify(self, store: PlanStore) -> None:
        """Message B is settled not done."""
        await super().verify(store)
        (held,) = await store.activation_effects(["act-B"])
        assert held.outcome is ToolOutcome.FAILED


class _RemoveScheduledTaskOp(_ScheduleOp):
    """``remove_scheduled_task`` (§7:8)."""

    name = "remove_scheduled_task"

    async def prepare(self, store: PlanStore) -> None:
        """Two ended tasks to remove, beside the two."""
        await super().prepare(store)
        for one in ("tC", "tD"):
            await _written(store, one, spawner=f"act-spawner-{one}")
            await store.cancel_scheduled_task(one)

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Remove task C — the call that is cancelled."""
        return store.remove_scheduled_task("tC")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Remove task D concurrently."""
        return store.remove_scheduled_task("tD")

    async def verify(self, store: PlanStore) -> None:
        """Task D is gone, and the two are held."""
        await super().verify(store)
        assert await store.scheduled_tasks(["tD"]) == ()


class _ScheduleReadOp(_ScheduleOp):
    """A read of the schedule: the same read against the seeded store, twice."""

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The read."""
        raise NotImplementedError

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The read — the call that is cancelled."""
        return self.read(store)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The read again, concurrently."""
        return self.read(store)


class _ScheduledTasksOp(_ScheduleReadOp):
    """``scheduled_tasks``."""

    name = "scheduled_tasks"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read the two by id."""
        return store.scheduled_tasks(["tA", "tB"])


class _PersonScheduledTasksOp(_ScheduleReadOp):
    """``person_scheduled_tasks``."""

    name = "person_scheduled_tasks"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read the person's pending tasks."""
        return store.person_scheduled_tasks(_PERSON, [OccurrenceState.PENDING])


class _SpawnedTasksOp(_ScheduleReadOp):
    """``spawned_tasks``."""

    name = "spawned_tasks"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read what act-spawner-A spawned."""
        return store.spawned_tasks(["act-spawner-A"])


class _ScheduledLineageOp(_ScheduleReadOp):
    """``scheduled_lineage``."""

    name = "scheduled_lineage"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read act-B's lineage."""
        return store.scheduled_lineage("act-B")


class _LiveBelowOp(_ScheduleReadOp):
    """``live_below``."""

    name = "live_below"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read whether anything below task B is live."""
        return store.live_below("tB")


class _DueOccurrencesOp(_ScheduleReadOp):
    """``due_occurrences``."""

    name = "due_occurrences"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read what is due."""
        return store.due_occurrences(_WHEN)


class _StoppedActivationsOp(_ScheduleReadOp):
    """``stopped_activations``."""

    name = "stopped_activations"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read the stop records of two activations."""
        return store.stopped_activations(["act-A", "act-B"])


# --- the Approvals channel's requests (ADR-0361 §8:2) ------------------------------------

#: The 24 hours a request waits on its person (ADR-0361 §3:5), the composition root's
#: constant, which the suite hands in as a caller does.
_DAY_LONG = timedelta(hours=24)
_EXPIRY = _WHEN + _DAY_LONG
_TAP_AT = _WHEN + timedelta(hours=1)


def _stay_tool() -> ToolDefinition:
    """A booking, not safe to repeat, that leaves no binding to compute."""
    return ToolDefinition(
        **with_phase_declaration(  # type: ignore[arg-type]  # heterogeneous test kwargs
            {
                "id": "stays",
                "capability": "book_stay",
                "description": "Book a stay.",
                "risk_level": RiskLevel.HIGH,
                "reversibility": Reversibility.IRREVERSIBLE,
                "side_effecting": True,
                "reads": (),
                "writes": (),
                "discloses": (),
                "cost": ToolCost(basis=CostBasis.FREE),
                "idempotency": Idempotency.NONE,
                "parameters_schema": {
                    "type": "object",
                    "properties": {"hotel": {"type": "string"}},
                    "required": ["hotel"],
                },
            }
        )
    )


def _request(  # noqa: PLR0913 — every part a case below varies
    request_id: str,
    *,
    person: str = _PERSON,
    activation: str = "act-ask",
    hotel: str = "the Ritz",
    written_at: datetime = _WHEN,
    score: Score = _OWNERS_AT_NORMAL,
) -> ApprovalRequest:
    """A request as ``request_approval`` writes it: pending, its expiry 24 hours on."""
    return ApprovalRequest(
        id=request_id,
        addressees=(person,),
        activation_id=activation,
        round="r1",
        call=RequestedCall(tool=_stay_tool(), values={"hotel": hotel}),
        why="You asked me to book the stay for the trip.",
        written_at=written_at,
        expires_at=written_at + _DAY_LONG,
        score=score,
    )


def _asking(request: ApprovalRequest, *, effect_id: str | None = None) -> ActivationEffect:
    """``request_approval``'s effect record, naming the request it writes (§2:9)."""
    return _effect(
        effect_id or f"ask-{request.id}",
        activation=request.activation_id,
        capability="request_approval",
        values=hashlib.sha256(request.id.encode()).hexdigest(),
    ).model_copy(update={"request": request.id})


async def _asked(store: PlanStore, request: ApprovalRequest) -> ApprovalRequest:
    """Write ``request`` with its effect record, failing on any answer but written."""
    written = await store.write_approval_request(request, _asking(request), match=None)
    assert written.answer is ApprovalWriteAnswer.WRITTEN, written
    assert written.request is not None
    return written.request


def _card(minted: str | None = None, position: int | None = None) -> ApprovalCard:
    """A card posted into the line's chat, with the token minted for it, or none (§4:4)."""
    return ApprovalCard(place=_LINE, position=position, token=minted)


def _tap(at: datetime = _TAP_AT) -> ApprovalTap:
    return ApprovalTap(who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD, at=at, speaker=UNKNOWN)


async def _approved(store: PlanStore, request_id: str) -> ApprovalRequest:
    """Write a request of its own call and approve it by a tap, so it holds a ticket."""
    await _asked(store, _request(request_id, hotel=f"the hotel of {request_id}"))
    step = await store.answer_approval_request(request_id, ApprovalRequestState.APPROVED, _tap())
    assert step.answer is ApprovalStepAnswer.CHANGED, step
    return step.request


def _spending_ticket(
    effect_id: str,
    request_id: str,
    *,
    activation: str = "act-approval",
    at: datetime = _TAP_AT,
) -> ActivationEffect:
    """The ticket's call, claimed under it in the approval's activation (§5:4-§5:5)."""
    return _effect(effect_id, activation=activation).model_copy(
        update={"ticket": request_id, "claimed_at": at}
    )


async def _request_held(store: PlanStore, request_id: str) -> ApprovalRequest:
    (held,) = await store.approval_requests([request_id])
    return held


def _spawn_tool() -> ToolDefinition:
    """The Task Scheduler's spawn, as a ticket's call holds it (ADR-0362 §3:1)."""
    return ToolDefinition(
        **with_phase_declaration(  # type: ignore[arg-type]  # heterogeneous test kwargs
            {
                "id": "tasks",
                "capability": "spawn",
                "description": "Set a task to run later.",
                "risk_level": RiskLevel.HIGH,
                "reversibility": Reversibility.REVERSIBLE,
                "side_effecting": True,
                "reads": (),
                "writes": (),
                "discloses": (),
                "cost": ToolCost(basis=CostBasis.FREE),
                "idempotency": Idempotency.NONE,
                "parameters_schema": {
                    "type": "object",
                    "properties": {"instruction": {"type": "string"}},
                    "required": ["instruction"],
                },
            }
        )
    )


def _memory_tool(capability: str) -> ToolDefinition:
    """A ``pin`` or an ``unpin``, naming one memory by its id (ADR-0338 §8:3)."""
    return ToolDefinition(
        **with_phase_declaration(  # type: ignore[arg-type]  # heterogeneous test kwargs
            {
                "id": capability,
                "capability": capability,
                "description": f"The {capability} call.",
                "risk_level": RiskLevel.LOW,
                "reversibility": Reversibility.RECOVERABLE,
                # As ADR-0338 §8:4 declares it: the assistant's own records, safe to repeat.
                "side_effecting": True,
                "effect": CapabilityEffect.OWN_RECORDS,
                "leaves_hub": False,
                "outcome_can_be_unknown": False,
                "safe_to_repeat": True,
                "reads": (),
                "writes": (),
                "discloses": (),
                "cost": ToolCost(basis=CostBasis.FREE),
                "idempotency": Idempotency.NATURAL,
                "parameters_schema": {
                    "type": "object",
                    "properties": {"memory": {"type": "string"}},
                    "required": ["memory"],
                },
            }
        )
    )


def _worded_request(
    request_id: str, capability: str, memory: str, *, wording: str | None
) -> ApprovalRequest:
    """A request for a ``pin`` or an ``unpin``, with the wording its round recorded (§8:6)."""
    call = RequestedCall(tool=_memory_tool(capability), values={"memory": memory}, wording=wording)
    return _request(request_id).model_copy(update={"call": call})


async def _spawn_approved(store: PlanStore, request_id: str) -> ApprovalRequest:
    """Write a request whose call is a spawn and approve it by a tap, holding its ticket."""
    request = _request(request_id).model_copy(
        update={
            "call": RequestedCall(tool=_spawn_tool(), values={"instruction": f"do {request_id}"})
        }
    )
    await _asked(store, request)
    step = await store.answer_approval_request(request_id, ApprovalRequestState.APPROVED, _tap())
    assert step.answer is ApprovalStepAnswer.CHANGED, step
    return step.request


def _ticketed_spawn_effect(
    effect_id: str,
    request_id: str,
    *,
    activation: str = "act-approval",
    at: datetime = _TAP_AT,
) -> ActivationEffect:
    """A spawn's effect record, run under the ticket of ``request_id`` (ADR-0362 §3:1)."""
    return _spawn_effect(effect_id, activation=activation).model_copy(
        update={"ticket": request_id, "claimed_at": at}
    )


#: The place a requested text goes into, as its request records it (ADR-0408 §3:1).
_TEXT_PLACE: Final = "telegram:line"


def _text_tool() -> ToolDefinition:
    """``send_text``, as a request for a text holds it (ADR-0408 §2:1)."""
    return ToolDefinition(
        **with_phase_declaration(  # type: ignore[arg-type]  # heterogeneous test kwargs
            {
                "id": "messages",
                "capability": PLACED_CAPABILITY,
                "description": "Send a text into a chat.",
                "risk_level": RiskLevel.MEDIUM,
                "reversibility": Reversibility.IRREVERSIBLE,
                "side_effecting": True,
                "reads": (),
                "writes": (),
                "discloses": (),
                "cost": ToolCost(basis=CostBasis.FREE),
                "idempotency": Idempotency.NONE,
                "parameters_schema": {
                    "type": "object",
                    "properties": {
                        "connection": {"type": "string", "pattern": "^L[1-9][0-9]*$"},
                        "words": {"type": "string"},
                    },
                    "required": ["connection", "words"],
                },
            }
        )
    )


def _text_request(
    request_id: str, *, place: str | None = _TEXT_PLACE, words: str = "Running late."
) -> ApprovalRequest:
    """A request for a text, recording the place it goes into (ADR-0408 §3:1)."""
    call = RequestedCall(
        tool=_text_tool(), values={"connection": "L1", "words": words}, place=place
    )
    return _request(request_id).model_copy(update={"call": call})


async def _text_approved(
    store: PlanStore, request_id: str, *, place: str = _TEXT_PLACE
) -> ApprovalRequest:
    """Write a request for a text and approve it by a tap, so it holds a ticket."""
    await _asked(store, _text_request(request_id, place=place, words=f"The text of {request_id}."))
    step = await store.answer_approval_request(request_id, ApprovalRequestState.APPROVED, _tap())
    assert step.answer is ApprovalStepAnswer.CHANGED, step
    return step.request


def _ticket_message(
    effect_id: str,
    request_id: str,
    *,
    activation: str = "act-approval",
    place: str = _TEXT_PLACE,
    at: datetime = _TAP_AT,
) -> ActivationEffect:
    """The ticket's text, claimed as a message of the approval's work (ADR-0408 §5:1)."""
    return _message(effect_id, activation=activation).model_copy(
        update={"ticket": request_id, "place": place, "claimed_at": at}
    )


async def _write_under(  # noqa: PLR0913 — every part a case below varies
    store: PlanStore,
    task_id: str,
    effect: ActivationEffect,
    *,
    match: tuple[str, ...] | None = None,
    deliberate_repeat: bool = False,
    pending_limit: int = _PENDING_LIMIT,
    **spawn: Any,
) -> ScheduledTaskWrite:
    """Write one task under the ticket ``effect`` carries."""
    return await store.write_scheduled_task(
        _spawn(task_id, **spawn),
        effect,
        match=match,
        deliberate_repeat=deliberate_repeat,
        chain_limit=_CHAIN_LIMIT,
        pending_limit=pending_limit,
    )


class _ApprovalsOp:
    """A locked Approvals operation (ADR-0361 §8:2), driven as every other is.

    Seeded with two pending requests, ``qA`` and ``qB``, and two approved, ``qC`` and
    ``qD``, each holding its ticket, so the cancelled call and the concurrent one act on
    independent subjects whatever the first's effect.
    """

    name = ""

    async def prepare(self, store: PlanStore) -> None:
        """Two pending requests and two approved ones."""
        await _asked(store, _request("qA", hotel="A"))
        await _asked(store, _request("qB", hotel="B"))
        await _approved(store, "qC")
        await store.record_approval_card("qC", _card("tok-C", 1))
        await _approved(store, "qD")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The call the case suspends inside the resource and then cancels."""
        raise NotImplementedError

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The concurrent call barred from the resource until the first is done."""
        raise NotImplementedError

    async def verify(self, store: PlanStore) -> None:
        """All four requests are still held whole, and the store still serves reads."""
        held = await store.approval_requests(["qA", "qB", "qC", "qD"])
        assert [one.id for one in held] == ["qA", "qB", "qC", "qD"]


class _ApprovalsReadOp(_ApprovalsOp):
    """A read of the requests: the same read against the seeded store, twice."""

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The read."""
        raise NotImplementedError

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The read — the call that is cancelled."""
        return self.read(store)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """The read again, concurrently."""
        return self.read(store)


class _WriteApprovalRequestOp(_ApprovalsOp):
    """``write_approval_request``: the request's one step (§2:8-§2:9)."""

    name = "write_approval_request"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Write request E — the call that is cancelled."""
        return _asked(store, _request("qE", hotel="E"))

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Write request F concurrently."""
        return _asked(store, _request("qF", hotel="F"))

    async def verify(self, store: PlanStore) -> None:
        """Request F landed whole with its effect record."""
        await super().verify(store)
        assert [one.id for one in await store.approval_requests(["qF"])] == ["qF"]


class _RecordApprovalCardOp(_ApprovalsOp):
    """``record_approval_card`` (§4:3)."""

    name = "record_approval_card"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Record A's card — the call that is cancelled."""
        return store.record_approval_card("qA", _card("tok-A"))

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Record B's card concurrently."""
        return store.record_approval_card("qB", _card("tok-B"))

    async def verify(self, store: PlanStore) -> None:
        """B's card is recorded."""
        await super().verify(store)
        assert (await _request_held(store, "qB")).cards == (_card("tok-B"),)


class _AnswerApprovalRequestOp(_ApprovalsOp):
    """``answer_approval_request`` (§4:9)."""

    name = "answer_approval_request"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Approve A — the call that is cancelled."""
        return store.answer_approval_request("qA", ApprovalRequestState.APPROVED, _tap())

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Deny B concurrently."""
        return store.answer_approval_request("qB", ApprovalRequestState.DENIED, _tap())

    async def verify(self, store: PlanStore) -> None:
        """B is denied."""
        await super().verify(store)
        assert (await _request_held(store, "qB")).state is ApprovalRequestState.DENIED


class _ExpireApprovalRequestOp(_ApprovalsOp):
    """``expire_approval_request`` (§3:5)."""

    name = "expire_approval_request"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Expire A — the call that is cancelled."""
        return store.expire_approval_request("qA", _EXPIRY)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Expire B concurrently."""
        return store.expire_approval_request("qB", _EXPIRY)

    async def verify(self, store: PlanStore) -> None:
        """B has expired."""
        await super().verify(store)
        assert (await _request_held(store, "qB")).state is ApprovalRequestState.EXPIRED


class _VoidApprovalTicketOp(_ApprovalsOp):
    """``void_approval_ticket`` (§5:7)."""

    name = "void_approval_ticket"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Void C's ticket — the call that is cancelled."""
        return store.void_approval_ticket("qC")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Void D's ticket concurrently."""
        return store.void_approval_ticket("qD")

    async def verify(self, store: PlanStore) -> None:
        """D's ticket is void."""
        await super().verify(store)
        assert (await _request_held(store, "qD")).ticket is TicketState.VOID


class _MarkApprovalOutcomePushedOp(_ApprovalsOp):
    """``mark_approval_outcome_pushed`` (§3:4)."""

    name = "mark_approval_outcome_pushed"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Push C's outcome — the call that is cancelled."""
        return store.mark_approval_outcome_pushed("qC", "act-push-C")

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Push D's outcome concurrently."""
        return store.mark_approval_outcome_pushed("qD", "act-push-D")

    async def verify(self, store: PlanStore) -> None:
        """D's outcome is marked pushed."""
        await super().verify(store)
        assert (await _request_held(store, "qD")).pushed_to == "act-push-D"


class _ClaimTicketCallOp(_ApprovalsOp):
    """``claim_ticket_call``: the spend's one step (§5:5)."""

    name = "claim_ticket_call"

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Claim under C's ticket — the call that is cancelled."""
        return store.claim_ticket_call(_spending_ticket("e-C", "qC"), match=None)

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Claim under D's ticket concurrently."""
        return store.claim_ticket_call(_spending_ticket("e-D", "qD"), match=None)

    async def verify(self, store: PlanStore) -> None:
        """D's ticket is used by its call."""
        await super().verify(store)
        held = await _request_held(store, "qD")
        assert (held.ticket, held.spent_by) == (TicketState.USED, "e-D")


class _ClaimTicketMessageOp(_ApprovalsOp):
    """``claim_ticket_message``: a text's spend, its one step (ADR-0408 §6:2)."""

    name = "claim_ticket_message"

    async def prepare(self, store: PlanStore) -> None:
        """The seeded requests, and two requests for a text, each approved."""
        await super().prepare(store)
        await _text_approved(store, "qT1")
        await _text_approved(store, "qT2")

    def first(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Claim T1's text — the call that is cancelled."""
        return store.claim_ticket_message(_ticket_message("m-T1", "qT1"))

    def second(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Claim T2's text concurrently."""
        return store.claim_ticket_message(_ticket_message("m-T2", "qT2"))

    async def verify(self, store: PlanStore) -> None:
        """T2's ticket is used by its message."""
        await super().verify(store)
        held = await _request_held(store, "qT2")
        assert (held.ticket, held.spent_by) == (TicketState.USED, "m-T2")


class _ApprovalRequestsOp(_ApprovalsReadOp):
    """``approval_requests``."""

    name = "approval_requests"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read two by id."""
        return store.approval_requests(["qA", "qB"])


class _PersonApprovalRequestsOp(_ApprovalsReadOp):
    """``person_approval_requests``."""

    name = "person_approval_requests"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read the person's pending requests."""
        return store.person_approval_requests(_PERSON, [ApprovalRequestState.PENDING])


class _ApprovalRequestByTokenOp(_ApprovalsReadOp):
    """``approval_request_by_token``."""

    name = "approval_request_by_token"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read C by its card's token."""
        return store.approval_request_by_token("tok-C")


class _DueApprovalOutcomesOp(_ApprovalsReadOp):
    """``due_approval_outcomes``."""

    name = "due_approval_outcomes"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read what is due an hour on."""
        return store.due_approval_outcomes(_TAP_AT)


class _PushedApprovalOutcomesOp(_ApprovalsReadOp):
    """``pushed_approval_outcomes``."""

    name = "pushed_approval_outcomes"

    def read(self, store: PlanStore) -> Coroutine[Any, Any, object]:
        """Read the outcomes marked pushed."""
        return store.pushed_approval_outcomes()


#: Every locked ``PlanStore`` operation ADR-0060's case is run against: each is a
#: distinct lock site with its own ``_run_to_completion`` call. The writes came
#: first (#370); the reads are the same invariant on the other half of the surface
#: (#397), since ADR-0060 §3 binds any method that acquires the resource rather
#: than any method that mutates.
_CANCELLATION_OPS: tuple[Callable[[], _CancellationOp], ...] = (
    _ClearOp,
    _ExportOp,
    # ADR-0297 §1's member is one more lock site: the write a claim is decided against.
    _RecordStopOp,
    # ADR-0306 §6's three members: two writes, one of them the indivisible claim, and a
    # read that acquires the resource like every other.
    _ClaimActivationEffectOp,
    _FinishActivationEffectOp,
    _ActivationEffectsOp,
    # ADR-0321 §4:9's read by question part: one more read that acquires the resource.
    _PartEffectsOp,
    # ADR-0420 §6:12's read of a place's messages: one more read that acquires the resource.
    _PlaceMessagesOp,
    # ADR-0329 §16:9's three members: the conditional write, and two reads.
    _WriteObservationOp,
    _ObservationsOp,
    _ObserverCallsSinceOp,
    # ADR-0350 §12:3's fourteen members, each its own lock site: seven writes and
    # seven reads (ADR-0352 §6:1 removed the eighth write, ``record_cascade``).
    _WriteScheduledTaskOp,
    _CancelScheduledTaskOp,
    _MarkOccurrencePushedOp,
    _SettleOccurrenceOp,
    _StopPushedActivationOp,
    _ConfirmMessageEffectOp,
    _RemoveScheduledTaskOp,
    _ScheduledTasksOp,
    _PersonScheduledTasksOp,
    _SpawnedTasksOp,
    _ScheduledLineageOp,
    _LiveBelowOp,
    _DueOccurrencesOp,
    _StoppedActivationsOp,
    # ADR-0361 §8:2's twelve members, each its own lock site: seven writes and five reads,
    # and ADR-0408 §6:2's thirteenth, one more write.
    _WriteApprovalRequestOp,
    _RecordApprovalCardOp,
    _AnswerApprovalRequestOp,
    _ExpireApprovalRequestOp,
    _VoidApprovalTicketOp,
    _MarkApprovalOutcomePushedOp,
    _ClaimTicketCallOp,
    _ClaimTicketMessageOp,
    _ApprovalRequestsOp,
    _PersonApprovalRequestsOp,
    _ApprovalRequestByTokenOp,
    _DueApprovalOutcomesOp,
    _PushedApprovalOutcomesOp,
)


#: A score of no one, set by derivation (ADR-0393 §2:1): a set a write may carry.
_NO_ONE: Final = Placement(reach=PeopleSet.no_one(), set_by=PlacementSetter.DERIVED, set_at=_WHEN)

#: Sets no write of this milestone may carry (ADR-0393 §2:3): another person, a group.
_UNWRITABLE: Final = (
    PeopleSet.named(people=("person:guest",)),
    PeopleSet.named(groups=("group:household",)),
)


_SAM: Final = "person:sam"

#: Scores no write may carry (ADR-0417 §10:2): another person speaking. Another person
#: among the viewers is admitted from ADR-0429's lane PN (its §5:1).
_REFUSED_SCORES: Final = (
    Score.of(Stamp(speaker=_SAM, viewers=Viewers.named((_SAM,)), sureness=Sureness.NORMAL)),
    Score.model_construct(stamps=(OWNERS_STAMPS.stamps[0], OWNERS_STAMPS.stamps[0])),
)
_REFUSED_IDS: Final = ["another-person-speaks", "a-stamp-twice"]

#: Scores a write may carry, each a case below writes and reads back (ADR-0417 §6).
_WRITABLE_SCORES: Final[dict[str, Score]] = {
    "the-owners": OWNERS_STAMPS,
    "a-strangers": STRANGERS_STAMPS,
    "no-ones": NO_ONES_STAMPS,
    "the-owners-for-anyone": converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement()),
    "the-owner-with-a-stranger-at-weak-for-no-one": converted_score(
        Say.owner_with_a_stranger(), Sureness.WEAK, _NO_ONE
    ),
    "the-hubs-with-the-owners": with_hubs_stamp(OWNERS_STAMPS),
}

#: Unknown's stamp at anyone, and at one entity other than the hub alone (ADR-0417 §3:1):
#: a public stranger's task, and one seen by that entity alone, for a replace's narrowing.
_VIEWING_ENTITY: Final = "entity:" + "f" * 32
_ANYONES_UNKNOWN: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
_ENTITYS_UNKNOWN: Final = Score.of(
    Stamp(speaker=UNKNOWN, viewers=Viewers.named((_VIEWING_ENTITY,)))
)


#: Whom a say no write may carry names: a person other than the owner (ADR-0395 §2:5).
_BOB_SAYS: Final = "person:bob"


class PlanStoreContract:
    """Behaviour every ``PlanStore`` implementation must exhibit."""

    @pytest.fixture
    def store(self) -> PlanStore:
        """Return an empty store under test."""
        raise NotImplementedError

    # --- ADR-0297: the stop record and the claim it refuses ---------------

    async def test_a_claim_committed_before_the_stop_record_stands(self, store: PlanStore) -> None:
        """§1: the stop writes its record and nothing else, so a claim it follows stands.

        The stop is decided at the claim (ADR-0306 §6:2), so a record claimed before it
        keeps its place, and that record's own finish after the stop writes the outcome.
        """
        await store.claim_activation_effect(_effect("e1"), match=None)

        await store.record_stop("act-1")

        await store.finish_activation_effect("e1", ToolOutcome.SUCCEEDED)
        (held,) = await store.activation_effects(["act-1"])
        assert held.outcome is ToolOutcome.SUCCEEDED

    @pytest.mark.parametrize("stop_first", [True, False])
    async def test_exactly_one_of_landed_and_refused_holds_for_one_claim_and_one_stop(
        self, store: PlanStore, stop_first: bool
    ) -> None:
        """§2: "there is no third case", over both orderings of the pair.

        For one claim and one stop of its activation, exactly one of {the claim landed,
        the claim was refused} holds, and which is decided by which the store took first.
        The claim is ADR-0306 §6:2's, whose one indivisible step decides the stop first.
        """
        landed = refused = False
        if stop_first:
            await store.record_stop("act-1")
        try:
            await store.claim_activation_effect(_effect("e1"), match=None)
            landed = True
        except ClaimStopped:
            refused = True
        if not stop_first:
            await store.record_stop("act-1")

        assert landed is not refused
        assert refused is stop_first
        held = [one.id for one in await store.activation_effects(["act-1"])]
        assert held == ([] if stop_first else ["e1"])

    async def test_record_stop_is_idempotent(self, store: PlanStore) -> None:
        """§1: a second record of one activation writes nothing and raises nothing."""
        await store.record_stop("act-1")
        await store.record_stop("act-1")  # raises nothing

        assert (await store.export()).stopped_activations == ("act-1",)
        with pytest.raises(ClaimStopped):
            await store.claim_activation_effect(_effect("e1"), match=None)

    async def test_record_stop_refuses_no_activation_it_does_not_know(
        self, store: PlanStore
    ) -> None:
        """§1: "it refuses no activation id, since the store knows nothing of which
        activations ran" — so an id no claim has named is recorded like any other.
        """
        await store.record_stop("never-ran")

        assert (await store.export()).stopped_activations == ("never-ran",)

    async def test_the_export_carries_the_stop_records_and_clear_erases_them(
        self, store: PlanStore
    ) -> None:
        """§1: ``stopped_activations`` carries every record once; ``clear`` erases them.

        Erased with the store's other rows and counted among them, so a claim naming
        a formerly stopped activation lands after the ``clear``: the record is gone,
        not merely hidden from the document.
        """
        await store.record_stop("act-2")
        await store.record_stop("act-1")

        export = await store.export()
        assert export.schema_version == 39
        # ADR-0309 §5: the old path's sections left the document.
        assert set(export.model_dump()) == {
            "schema_version",
            "exported_at",
            "stopped_activations",
            "activation_effects",
            "observations",
            # ADR-0350 §12:3: the Task Scheduler's tasks; ADR-0352 §6:3 removed
            # ``cascades``.
            "scheduled_tasks",
            # ADR-0361 §8:2: the Approvals channel's requests.
            "approval_requests",
        }
        assert sorted(export.stopped_activations) == ["act-1", "act-2"]
        assert type(export).model_validate_json(export.model_dump_json()) == export

        assert await store.clear() == 2
        assert (await store.export()).stopped_activations == ()

        assert await store.claim_activation_effect(_effect("e1"), match=None) is (
            ActivationEffectClaim.CLAIMED
        )

    async def test_record_stop_refuses_a_value_that_is_no_identifier(
        self, store: PlanStore
    ) -> None:
        """A blank id names no activation a claim could carry, and is refused as input.

        The refusal is ``planning``'s own error, and it writes nothing.
        """
        with pytest.raises(PlanningError):
            await store.record_stop("   ")

        assert (await store.export()).stopped_activations == ()

    # --- ADR-0306 §6: acting's effect records ---------------------------------

    async def test_a_claim_writes_the_record_with_no_outcome(self, store: PlanStore) -> None:
        """§6:2: an unmatched claim writes the record and answers ``claimed``."""
        record = _effect("e1")

        assert await store.claim_activation_effect(record, match=None) is (
            ActivationEffectClaim.CLAIMED
        )

        assert await store.activation_effects(["act-1"]) == (record,)
        assert (await store.export()).activation_effects == (record,)

    async def test_a_claim_carrying_an_outcome_is_refused(self, store: PlanStore) -> None:
        """§5:4: a record is claimed before it runs, so it carries no outcome yet."""
        finished = _effect("e1").model_copy(update={"outcome": ToolOutcome.SUCCEEDED})

        with pytest.raises(PlanningError):
            await store.claim_activation_effect(finished, match=None)

        assert await store.activation_effects(["act-1"]) == ()

    async def test_a_stopped_activation_claims_nothing(self, store: PlanStore) -> None:
        """§6:2: a stop record refuses the claim with ``ClaimStopped``, writing nothing."""
        await store.record_stop("act-1")

        with pytest.raises(ClaimStopped):
            await store.claim_activation_effect(_effect("e1"), match=("act-1",))

        assert await store.activation_effects(["act-1"]) == ()

    @pytest.mark.parametrize(
        "match",
        [("\ud800",), ("act-1", "act-\udfff")],
        ids=["lone-surrogate", "after-a-valid-id"],
    )
    async def test_a_match_naming_an_id_with_no_utf8_encoding_is_refused(
        self, store: PlanStore, match: tuple[str, ...]
    ) -> None:
        """An id no store could hold is refused as a ``PlanningError``, writing nothing.

        A record's activation is an identifier, so the id names nothing; but a SQLite
        store cannot bind it, and its driver's ``UnicodeEncodeError`` would otherwise
        escape as something other than the error the Protocol raises (issue #3288).
        Every store refuses it alike, before the claim's write.
        """
        with pytest.raises(PlanningError, match="index"):
            await store.claim_activation_effect(_effect("e1"), match=match)

        assert await store.activation_effects(["act-1"]) == ()

    async def test_a_stop_of_another_activation_refuses_nothing(self, store: PlanStore) -> None:
        """The stop is decided for the record's own activation alone."""
        await store.record_stop("act-2")

        assert await store.claim_activation_effect(_effect("e1"), match=None) is (
            ActivationEffectClaim.CLAIMED
        )

    async def test_a_claim_of_a_held_id_is_refused(self, store: PlanStore) -> None:
        """§6:2: an id the store already holds is refused with ``PlanningError``."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        with pytest.raises(PlanningError):
            await store.claim_activation_effect(_effect("e1", values="b" * 64), match=None)

        assert [one.values_digest for one in await store.activation_effects(["act-1"])] == [
            "a" * 64
        ]

    async def test_no_match_claims_an_equal_call_again(self, store: PlanStore) -> None:
        """§6:3: a claim with ``match`` of ``None`` is never refused as already done."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        assert await store.claim_activation_effect(_effect("e2"), match=None) is (
            ActivationEffectClaim.CLAIMED
        )

    @pytest.mark.parametrize(
        ("outcome", "deliberate", "expected"),
        [
            (None, False, ActivationEffectClaim.ALREADY_DONE),
            (None, True, ActivationEffectClaim.ALREADY_DONE),
            (ToolOutcome.INDETERMINATE, False, ActivationEffectClaim.ALREADY_DONE),
            (ToolOutcome.INDETERMINATE, True, ActivationEffectClaim.ALREADY_DONE),
            (ToolOutcome.SUCCEEDED, False, ActivationEffectClaim.ALREADY_DONE),
            (ToolOutcome.SUCCEEDED, True, ActivationEffectClaim.CLAIMED),
            (ToolOutcome.FAILED, False, ActivationEffectClaim.CLAIMED),
            (ToolOutcome.FAILED, True, ActivationEffectClaim.CLAIMED),
        ],
        ids=[
            "unwritten",
            "unwritten-deliberate",
            "unknown",
            "unknown-deliberate",
            "done",
            "done-deliberate",
            "not-done",
            "not-done-deliberate",
        ],
    )
    async def test_the_backstop_reads_the_matching_effects_outcome(
        self,
        store: PlanStore,
        outcome: ToolOutcome | None,
        deliberate: bool,
        expected: ActivationEffectClaim,
    ) -> None:
        """§5:9, §5:11, §6:2: unknown and unwritten count as done; not done does not.

        A deliberate repeat passes a matching effect only where it is done.
        """
        await store.claim_activation_effect(_effect("e1"), match=None)
        if outcome is not None:
            await store.finish_activation_effect("e1", outcome)

        answer = await store.claim_activation_effect(
            _effect("e2", activation="act-2"),
            match=("act-2", "act-1"),
            deliberate_repeat=deliberate,
        )

        assert answer is expected
        written = [one.id for one in await store.activation_effects(["act-2"])]
        assert written == (["e2"] if expected is ActivationEffectClaim.CLAIMED else [])

    async def test_already_done_writes_nothing(self, store: PlanStore) -> None:
        """§6:2: ``already_done`` writes nothing, so the export holds the first alone."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        await store.claim_activation_effect(_effect("e2"), match=("act-1",))

        assert [one.id for one in (await store.export()).activation_effects] == ["e1"]

    async def test_the_backstop_matches_however_many_activations_it_names(
        self, store: PlanStore
    ) -> None:
        """§5:9: a match naming more activations than SQLite binds is read whole (#3296).

        The matching record names the match's last activation, so a store that read only
        a part of the match would claim the call again.
        """
        match = tuple(f"act-{index}" for index in range(_PAST_SQLITES_BOUND))
        await store.claim_activation_effect(_effect("e1", activation=match[-1]), match=None)

        answer = await store.claim_activation_effect(
            _effect("e2", activation=match[0]), match=match
        )

        assert answer is ActivationEffectClaim.ALREADY_DONE
        assert await store.activation_effects([match[0]]) == ()

    async def test_the_backstop_matches_only_the_named_activations(self, store: PlanStore) -> None:
        """§5:9: an activation outside ``match`` is not matched against."""
        await store.claim_activation_effect(_effect("e1", activation="act-9"), match=None)

        assert await store.claim_activation_effect(_effect("e2"), match=("act-1",)) is (
            ActivationEffectClaim.CLAIMED
        )

    @pytest.mark.parametrize(
        "other",
        [
            {"capability": "send_email"},
            {"values": "c" * 64},
        ],
        ids=["another-capability", "other-values"],
    )
    async def test_the_backstop_matches_capability_and_values_together(
        self, store: PlanStore, other: dict[str, str]
    ) -> None:
        """§6:2: a match carries the same capability *and* the same values digest."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        answer = await store.claim_activation_effect(_effect("e2", **other), match=("act-1",))

        assert answer is ActivationEffectClaim.CLAIMED

    async def test_a_message_is_never_matched(self, store: PlanStore) -> None:
        """Only a call matches a call: a message carries no capability or values."""
        await store.claim_activation_effect(_message("m1"), match=None)

        assert await store.claim_activation_effect(_message("m2"), match=("act-1",)) is (
            ActivationEffectClaim.CLAIMED
        )

    async def test_two_equal_claims_at_once_admit_one(self, store: PlanStore) -> None:
        """§5 and §6:2: the claim is one indivisible step, so concurrent equal calls
        in one round are one claimed and one already done."""
        answers = await asyncio.gather(
            store.claim_activation_effect(_effect("e1"), match=("act-1",)),
            store.claim_activation_effect(_effect("e2"), match=("act-1",)),
        )

        assert sorted(answers) == sorted(
            [ActivationEffectClaim.CLAIMED, ActivationEffectClaim.ALREADY_DONE]
        )
        assert len(await store.activation_effects(["act-1"])) == 1

    # --- ADR-0321 §4:9, §6:2: the spend, its read and the retry's admission ---------

    @pytest.mark.parametrize(
        "outcome",
        [None, ToolOutcome.SUCCEEDED, ToolOutcome.FAILED, ToolOutcome.INDETERMINATE],
        ids=["unwritten", "done", "not-done", "unknown"],
    )
    async def test_a_part_already_carried_is_already_used_whatever_its_outcome(
        self, store: PlanStore, outcome: ToolOutcome | None
    ) -> None:
        """§4:9: where a record carries the part key, the claim answers and writes nothing.

        Two yeses to one part cannot both run, so the key is spent by the first claim
        whatever came of it: a part is answered once.
        """
        await store.claim_activation_effect(_spending("e1"), match=None)
        if outcome is not None:
            await store.finish_activation_effect("e1", outcome)

        answer = await store.claim_activation_effect(
            _spending("e2", activation="act-3", values="b" * 64), match=None
        )

        assert answer is ActivationEffectClaim.ALREADY_USED
        assert await store.activation_effects(["act-3"]) == ()
        assert [one.id for one in (await store.export()).activation_effects] == ["e1"]

    async def test_the_spend_reads_every_activation_and_ignores_match(
        self, store: PlanStore
    ) -> None:
        """§4:9: the key is spent across activations; ``match`` narrows only the backstop."""
        await store.claim_activation_effect(_spending("e1", activation="act-9"), match=None)

        answer = await store.claim_activation_effect(
            _spending("e2", activation="act-2"), match=("act-2",)
        )

        assert answer is ActivationEffectClaim.ALREADY_USED

    async def test_another_part_of_the_same_question_is_not_spent(self, store: PlanStore) -> None:
        """§4:9: the key is the round *and* the part; each part is spent on its own."""
        await store.claim_activation_effect(_spending("e1"), match=None)

        for effect in (
            _spending("e2", part=QuestionPart(round="q-round", part=2), values="b" * 64),
            _spending("e3", part=QuestionPart(round="q-other", part=1), values="c" * 64),
        ):
            assert await store.claim_activation_effect(effect, match=None) is (
                ActivationEffectClaim.CLAIMED
            )

    async def test_a_call_with_no_part_spends_nothing(self, store: PlanStore) -> None:
        """§4:9: only a call under an approval carries a key, so no other claim spends one."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        assert await store.claim_activation_effect(_spending("e2"), match=None) is (
            ActivationEffectClaim.CLAIMED
        )

    async def test_two_yeses_to_one_part_at_once_admit_one(self, store: PlanStore) -> None:
        """§4:9: the spend is decided in the claim's one indivisible step."""
        answers = await asyncio.gather(
            store.claim_activation_effect(_spending("e1", activation="act-2"), match=None),
            store.claim_activation_effect(_spending("e2", activation="act-3"), match=None),
        )

        assert sorted(answers) == sorted(
            [ActivationEffectClaim.CLAIMED, ActivationEffectClaim.ALREADY_USED]
        )
        assert len(await store.part_effects([QuestionPart(round="q-round", part=1)])) == 1

    @pytest.mark.parametrize(
        ("outcome", "deliberate", "under_approval", "expected"),
        [
            (None, True, True, ActivationEffectClaim.CLAIMED),
            (ToolOutcome.INDETERMINATE, True, True, ActivationEffectClaim.CLAIMED),
            (ToolOutcome.SUCCEEDED, True, True, ActivationEffectClaim.CLAIMED),
            (None, False, True, ActivationEffectClaim.ALREADY_DONE),
            (ToolOutcome.INDETERMINATE, False, True, ActivationEffectClaim.ALREADY_DONE),
            (ToolOutcome.SUCCEEDED, False, True, ActivationEffectClaim.ALREADY_DONE),
            (None, True, False, ActivationEffectClaim.ALREADY_DONE),
            (ToolOutcome.INDETERMINATE, True, False, ActivationEffectClaim.ALREADY_DONE),
        ],
        ids=[
            "unwritten-deliberate-approved",
            "unknown-deliberate-approved",
            "done-deliberate-approved",
            "unwritten-approved-not-deliberate",
            "unknown-approved-not-deliberate",
            "done-approved-not-deliberate",
            "unwritten-deliberate-not-approved",
            "unknown-deliberate-not-approved",
        ],
    )
    async def test_a_deliberate_repeat_under_an_approval_passes_an_unknown_outcome(
        self,
        store: PlanStore,
        outcome: ToolOutcome | None,
        deliberate: bool,
        under_approval: bool,
        expected: ActivationEffectClaim,
    ) -> None:
        """§6:2: the claim of a deliberate repeat that runs under an approval passes a
        matching effect whose outcome is unknown or not yet written; every other claim
        matches as ADR-0306 §5:9-§5:11 decide."""
        await store.claim_activation_effect(_effect("e1"), match=None)
        if outcome is not None:
            await store.finish_activation_effect("e1", outcome)
        retry = _spending("e2") if under_approval else _effect("e2", activation="act-2")

        answer = await store.claim_activation_effect(
            retry, match=("act-2", "act-1"), deliberate_repeat=deliberate
        )

        assert answer is expected

    async def test_the_records_are_read_by_part_across_activations_in_claim_order(
        self, store: PlanStore
    ) -> None:
        """§4:4, §4:11: whether a part's key is carried, read across every activation."""
        first = QuestionPart(round="q-round", part=1)
        second = QuestionPart(round="q-round", part=2)
        other = QuestionPart(round="q-other", part=1)
        await store.claim_activation_effect(
            _spending("e2", activation="act-7", part=second), match=None
        )
        await store.claim_activation_effect(_effect("e0"), match=None)
        await store.claim_activation_effect(_message("m0"), match=None)
        await store.claim_activation_effect(
            _spending("e1", activation="act-8", part=first, values="b" * 64), match=None
        )
        await store.claim_activation_effect(
            _spending("e3", part=other, values="c" * 64), match=None
        )
        await store.finish_activation_effect("e1", ToolOutcome.INDETERMINATE)

        read = await store.part_effects([first, second])

        assert [one.id for one in read] == ["e2", "e1"]
        assert read[1].outcome is ToolOutcome.INDETERMINATE
        assert read[1].part == first
        assert await store.part_effects([]) == ()
        assert await store.part_effects([QuestionPart(round="q-none", part=1)]) == ()
        assert [one.id for one in await store.part_effects((first, first))] == ["e1"]

    async def test_the_read_by_part_answers_however_many_parts_it_names(
        self, store: PlanStore
    ) -> None:
        """§4:9: a read naming more parts than SQLite binds is answered whole (#3301).

        In claim order across the whole read, whatever the parts' places in it: the
        first record claimed spends the last part named, the second the first, and the
        fourth one from the middle, while the third spends a part the read does not name.
        """
        named = [QuestionPart(round="q-round", part=one) for one in range(1, _PAST_SQLITES_BOUND)]
        await store.claim_activation_effect(
            _spending("e1", activation="act-1", part=named[-1]), match=None
        )
        await store.claim_activation_effect(
            _spending("e2", activation="act-2", part=named[0]), match=None
        )
        await store.claim_activation_effect(
            _spending("e3", activation="act-3", part=QuestionPart(round="q-other", part=1)),
            match=None,
        )
        await store.claim_activation_effect(
            _spending("e4", activation="act-4", part=named[len(named) // 2]), match=None
        )

        read = await store.part_effects(named)

        assert [one.id for one in read] == ["e1", "e2", "e4"]

    @pytest.mark.parametrize(
        "given",
        [
            pytest.param("q-round", id="a-bare-string"),
            pytest.param([("q-round", 1)], id="a-tuple-not-a-part"),
            pytest.param([{"round": "q-round", "part": 1}], id="a-mapping-not-a-part"),
        ],
    )
    async def test_the_read_by_part_takes_question_parts_alone(
        self, store: PlanStore, given: object
    ) -> None:
        """A read handed anything but ``QuestionPart`` values is refused, not guessed at."""
        with pytest.raises(PlanningError):
            await store.part_effects(given)  # type: ignore[arg-type]  # refused input

    async def test_the_export_carries_the_part_a_record_spent(self, store: PlanStore) -> None:
        """§4:9: the part key is a field of the record, so the export carries it."""
        await store.claim_activation_effect(_spending("e1"), match=None)

        (exported,) = (await store.export()).activation_effects

        assert exported.part == QuestionPart(round="q-round", part=1)

    # --- a place's messages (ADR-0420 §6:12) ---------------------------------------

    async def test_a_places_newest_messages_done_are_read_in_position_order(
        self, store: PlanStore
    ) -> None:
        """§6:12: the newest messages done into one place, at most the limit, oldest first.

        Newest by position, not by claim: a message claimed later but sent earlier is
        older. A call, a message not done, unknown or not yet finished, and one into another
        place are none; a message holding no words is returned as any is.
        """
        for effect_id, place, text in (
            ("m-a", "telegram:line", "first"),
            ("m-b", "telegram:line", "third"),
            ("m-c", "telegram:line", "second"),
            ("m-d", "telegram:line", None),
            ("m-elsewhere", "c-1", "elsewhere"),
            ("m-failed", "telegram:line", "failed"),
            ("m-unknown", "telegram:line", "unknown"),
            ("m-pending", "telegram:line", "pending"),
        ):
            await store.claim_activation_effect(
                _line(effect_id, place=place, text=text), match=None
            )
        await store.claim_activation_effect(_effect("e-call"), match=None)
        for effect_id, position in (("m-a", 10), ("m-b", 30), ("m-c", 20), ("m-d", 40)):
            await store.finish_activation_effect(
                effect_id, ToolOutcome.SUCCEEDED, position=position
            )
        await store.finish_activation_effect("m-elsewhere", ToolOutcome.SUCCEEDED, position=50)
        await store.finish_activation_effect("m-failed", ToolOutcome.FAILED, reason="no")
        await store.finish_activation_effect("m-unknown", ToolOutcome.INDETERMINATE)
        await store.finish_activation_effect("e-call", ToolOutcome.SUCCEEDED)

        every = await store.place_messages("telegram:line", limit=10)
        newest = await store.place_messages("telegram:line", limit=2)

        assert [(one.id, one.position, one.text) for one in every] == [
            ("m-a", 10, "first"),
            ("m-c", 20, "second"),
            ("m-b", 30, "third"),
            ("m-d", 40, None),
        ]
        assert [one.id for one in newest] == ["m-b", "m-d"]
        assert [one.id for one in await store.place_messages("c-1", limit=1)] == ["m-elsewhere"]
        assert await store.place_messages("telegram:nowhere", limit=5) == ()

    async def test_a_place_s_messages_are_ordered_by_position_however_large(
        self, store: PlanStore
    ) -> None:
        """§6:12: a position has no upper bound, so a store orders and returns positions
        past a signed 64-bit integer as it does any other (review of PR #4104)."""
        positions = (5, 2**63, 10**30, 2**64, 2**63 - 1)
        for index, position in enumerate(positions):
            effect_id = f"m-{index}"
            await store.claim_activation_effect(_line(effect_id), match=None)
            await store.finish_activation_effect(
                effect_id, ToolOutcome.SUCCEEDED, position=position
            )

        every = await store.place_messages("telegram:line", limit=10)
        newest = await store.place_messages("telegram:line", limit=2)

        assert [one.position for one in every] == sorted(positions)
        assert [one.position for one in newest] == [2**64, 10**30]

    async def test_a_messages_words_are_kept_from_its_claim_through_its_finish(
        self, store: PlanStore
    ) -> None:
        """§6:12: the words the sending code set on the record it claimed are held whole,
        read back by every read and carried by the export."""
        await store.claim_activation_effect(_line("m-1", text="Saturday is free too."), match=None)
        await store.finish_activation_effect("m-1", ToolOutcome.SUCCEEDED, position=21)

        (read,) = await store.activation_effects(["act-1"])
        (placed,) = await store.place_messages("telegram:line", limit=1)
        exported = await store.export()

        assert read.text == placed.text == "Saturday is free too."
        assert [one.text for one in exported.activation_effects] == ["Saturday is free too."]

    async def test_a_tickets_text_keeps_its_words(self, store: PlanStore) -> None:
        """§6:12: a ticket's text, claimed with its spend, holds the words it sends too."""
        await _text_approved(store, "q1")
        claimed = await store.claim_ticket_message(
            _ticket_message("m1", "q1").model_copy(update={"text": "The text of q1."})
        )
        assert claimed is TicketClaim.CLAIMED
        await store.finish_activation_effect("m1", ToolOutcome.SUCCEEDED, position=7)

        (placed,) = await store.place_messages(_TEXT_PLACE, limit=3)

        assert (placed.id, placed.text, placed.ticket) == ("m1", "The text of q1.", "q1")

    @pytest.mark.parametrize("limit", [0, -1, True, 1.0, "3", None])
    async def test_place_messages_refuses_a_limit_that_is_no_positive_integer(
        self, store: PlanStore, limit: object
    ) -> None:
        with pytest.raises(PlanningError):
            await store.place_messages("telegram:line", limit=limit)  # type: ignore[arg-type]  # refused input

    @pytest.mark.parametrize("place", [None, 7, b"telegram:line", "telegram:\ud800"])
    async def test_place_messages_refuses_a_place_that_is_no_encodable_string(
        self, store: PlanStore, place: object
    ) -> None:
        with pytest.raises(PlanningError):
            await store.place_messages(place, limit=1)  # type: ignore[arg-type]  # refused input

    async def test_a_bound_stores_place_messages_neither_return_nor_count_what_it_does_not_hold(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """ADR-0383 §7:2, §8:2: bound, the read answers as though the store held only what
        its sight sees, the sight applied before the limit: a newer message it does not
        hold is not returned, not counted against the limit and named nowhere, so the
        newest it holds are returned in its place."""
        store = sight_store_factory(SightMode.WITHHOLD)
        for effect, position in (
            (_line("m-owners-old", activation="act-o"), 10),
            (_line("m-owners", activation="act-o"), 20),
            (_shared(_line("m-shared-newer", activation="act-s")), 30),
            (_shared(_line("m-shared-newest", activation="act-s")), 40),
        ):
            await store.claim_activation_effect(effect, match=None)
            await store.finish_activation_effect(
                effect.id, ToolOutcome.SUCCEEDED, position=position
            )
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])

        held = await bound.place_messages("telegram:line", limit=2)

        assert [one.id for one in held] == ["m-owners-old", "m-owners"]
        assert [one.id for one in await store.place_messages("telegram:line", limit=2)] == [
            "m-shared-newer",
            "m-shared-newest",
        ]

    async def test_a_finish_writes_the_outcome_once(self, store: PlanStore) -> None:
        """§6:4: the outcome and the reason where not done are written once."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        await store.finish_activation_effect("e1", ToolOutcome.FAILED, reason="refused")

        (held,) = await store.activation_effects(["act-1"])
        assert (held.outcome, held.reason) == (ToolOutcome.FAILED, "refused")
        with pytest.raises(PlanningError):
            await store.finish_activation_effect("e1", ToolOutcome.SUCCEEDED)
        assert (await store.activation_effects(["act-1"])) == (held,)

    async def test_a_finish_of_an_unheld_record_is_refused(self, store: PlanStore) -> None:
        """§6:4: a record the store does not hold is refused, writing nothing."""
        with pytest.raises(PlanningError):
            await store.finish_activation_effect("e1", ToolOutcome.SUCCEEDED)

        assert (await store.export()).activation_effects == ()

    @pytest.mark.parametrize(
        "effect_id", ["", "   ", "\ud800"], ids=["empty", "whitespace", "lone-surrogate"]
    )
    async def test_a_finish_refuses_an_effect_id_that_is_no_identifier(
        self, store: PlanStore, effect_id: str
    ) -> None:
        """§6:4: a value that is not an identifier names no record, and is refused as input.

        The Protocol's ``Raises:`` names this refusal (issue #3373). The refusal is
        ``planning``'s own error, and it writes nothing: the record already claimed
        stays claimed and unfinished.
        """
        record = _effect("e1")
        await store.claim_activation_effect(record, match=None)

        with pytest.raises(PlanningError):
            await store.finish_activation_effect(effect_id, ToolOutcome.SUCCEEDED)

        assert (await store.export()).activation_effects == (record,)

    @pytest.mark.parametrize(
        "outcome", [ToolOutcome.SUCCEEDED, ToolOutcome.INDETERMINATE], ids=["done", "unknown"]
    )
    async def test_a_reason_rides_only_on_not_done(
        self, store: PlanStore, outcome: ToolOutcome
    ) -> None:
        """§6:4: a reason on an outcome other than not done is refused, writing nothing."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        with pytest.raises(PlanningError):
            await store.finish_activation_effect("e1", outcome, reason="because")

        (held,) = await store.activation_effects(["act-1"])
        assert held.outcome is None

    @pytest.mark.parametrize(
        "reason", ["", "   ", "\ud800"], ids=["empty", "whitespace", "lone-surrogate"]
    )
    async def test_a_reason_that_is_blank_or_unencodable_is_refused(
        self, store: PlanStore, reason: str
    ) -> None:
        """§6:4: a blank reason, or one with no UTF-8 encoding, is refused, writing nothing.

        The Protocol's ``Raises:`` names this refusal, and a record's reason is
        ``NonBlankEncodableText``, so no store may write such a reason through
        (issue #3326). The record stays claimed and unfinished, so a finish with a
        reason it can hold still lands afterwards.
        """
        record = _effect("e1")
        await store.claim_activation_effect(record, match=None)

        with pytest.raises(PlanningError):
            await store.finish_activation_effect("e1", ToolOutcome.FAILED, reason=reason)

        assert await store.activation_effects(["act-1"]) == (record,)
        await store.finish_activation_effect("e1", ToolOutcome.FAILED, reason="refused")
        (held,) = await store.activation_effects(["act-1"])
        assert (held.outcome, held.reason) == (ToolOutcome.FAILED, "refused")

    async def test_a_position_rides_only_on_a_message_done(self, store: PlanStore) -> None:
        """§6:4: a position on a call, or on a message not done, is refused."""
        await store.claim_activation_effect(_effect("e1"), match=None)
        await store.claim_activation_effect(_message("m1"), match=None)

        with pytest.raises(PlanningError):
            await store.finish_activation_effect("e1", ToolOutcome.SUCCEEDED, position=3)
        with pytest.raises(PlanningError):
            await store.finish_activation_effect("m1", ToolOutcome.FAILED, position=3)
        assert all(one.outcome is None for one in await store.activation_effects(["act-1"]))

        await store.finish_activation_effect("m1", ToolOutcome.SUCCEEDED, position=3)

        message = (await store.activation_effects(["act-1"]))[1]
        assert (message.outcome, message.position) == (ToolOutcome.SUCCEEDED, 3)

    async def test_the_records_are_read_by_activation_in_claim_order(
        self, store: PlanStore
    ) -> None:
        """§6:5: the named activations' records, finished or not, in claim order."""
        await store.claim_activation_effect(_effect("e3", activation="act-2"), match=None)
        await store.claim_activation_effect(_effect("e1"), match=None)
        await store.claim_activation_effect(_effect("e2", activation="act-3"), match=None)
        await store.finish_activation_effect("e1", ToolOutcome.SUCCEEDED)

        read = await store.activation_effects(["act-1", "act-2"])

        assert [one.id for one in read] == ["e3", "e1"]
        assert read[1].outcome is ToolOutcome.SUCCEEDED
        assert await store.activation_effects([]) == ()
        assert await store.activation_effects(["act-unknown"]) == ()

    async def test_a_bare_string_is_not_a_sequence_of_activations(self, store: PlanStore) -> None:
        """A single id passed unwrapped would read each of its characters; refused."""
        with pytest.raises(PlanningError):
            await store.activation_effects("act-1")

    async def test_the_read_by_activation_takes_strings_alone(self, store: PlanStore) -> None:
        """A read naming anything but a string is refused, not matched against nothing."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        with pytest.raises(PlanningError):
            await store.activation_effects(["act-1", 1])  # type: ignore[list-item]  # the refusal under test

    @pytest.mark.parametrize(
        "activations",
        [
            lambda: 5,
            lambda: (one for one in ["act-1"]),
            lambda: iter(["act-1"]),
            lambda: {"act-1"},
            lambda: {"act-1": None},
            lambda: b"act-1",
        ],
        ids=["not-iterable", "generator", "iterator", "set", "mapping", "bytes"],
    )
    async def test_the_read_by_activation_takes_a_sequence_of_activations(
        self, store: PlanStore, activations: Callable[[], object]
    ) -> None:
        """Anything but a sequence of ids is refused as a ``PlanningError`` (issue #3295).

        A value that is not iterable would otherwise escape as ``TypeError``, and a
        one-shot iterable would be exhausted by the check and then read nothing, so the
        store would answer ``()`` whatever it holds. A record is held here so that an
        empty answer could not pass for a refusal.
        """
        await store.claim_activation_effect(_effect("e1"), match=None)

        with pytest.raises(PlanningError):
            await store.activation_effects(activations())  # type: ignore[arg-type]  # the refusal under test

    async def test_the_read_by_activation_answers_however_many_it_names(
        self, store: PlanStore
    ) -> None:
        """A read naming more activations than SQLite binds is answered whole (#3296).

        In claim order across the whole read, whatever the ids' places in it: the
        first record claimed names the last activation, and the second the first.
        """
        named = [f"act-{index}" for index in range(_PAST_SQLITES_BOUND)]
        await store.claim_activation_effect(_effect("e1", activation=named[-1]), match=None)
        await store.claim_activation_effect(_effect("e2", activation=named[0]), match=None)
        await store.claim_activation_effect(_effect("e3", activation="act-unnamed"), match=None)
        await store.claim_activation_effect(
            _effect("e4", activation=named[len(named) // 2]), match=None
        )

        read = await store.activation_effects(named)

        assert [one.id for one in read] == ["e1", "e2", "e4"]

    @pytest.mark.parametrize(
        "activations",
        [["\ud800"], ["act-1", "act-\udfff"]],
        ids=["lone-surrogate", "after-a-valid-id"],
    )
    async def test_the_read_by_activation_refuses_an_id_with_no_utf8_encoding(
        self, store: PlanStore, activations: list[str]
    ) -> None:
        """An id no store could hold is refused as a ``PlanningError`` (issue #3291).

        A record's activation is an identifier, so the id names nothing; but a SQLite
        store cannot bind it, and its driver's ``UnicodeEncodeError`` would otherwise
        escape as something other than the error the Protocol raises. Every store
        refuses it alike, whatever it holds.
        """
        await store.claim_activation_effect(_effect("e1"), match=None)

        with pytest.raises(PlanningError, match="index"):
            await store.activation_effects(activations)

    async def test_the_export_carries_the_records_and_clear_erases_them(
        self, store: PlanStore
    ) -> None:
        """§6's ``PlanExport.activation_effects``; ``clear`` erases them with the rest."""
        await store.claim_activation_effect(_effect("e1"), match=None)
        await store.claim_activation_effect(_message("m1"), match=None)
        await store.finish_activation_effect("e1", ToolOutcome.SUCCEEDED)

        export = await store.export()
        assert export.schema_version == 39
        assert [one.id for one in export.activation_effects] == ["e1", "m1"]
        assert type(export).model_validate_json(export.model_dump_json()) == export

        assert await store.clear() == 2
        assert (await store.export()).activation_effects == ()

    async def test_an_exported_record_cannot_edit_stored_state(self, store: PlanStore) -> None:
        """An export is a snapshot: a record edited in it reaches nothing stored."""
        await store.claim_activation_effect(_effect("e1"), match=None)

        export = await store.export()
        export.activation_effects[0].__dict__["capability"] = "tampered"

        assert (await store.activation_effects(["act-1"]))[0].capability == "book_stay"
        assert (await store.export()).activation_effects[0].capability == "book_stay"

    # --- ADR-0329 §16: the observation record ------------------------------

    async def test_a_first_write_stores_the_record_whole_at_a_fresh_revision(
        self, store: PlanStore
    ) -> None:
        """§16:9: the record is written whole, and the store stamps its revision."""
        record = _observation().model_copy(update={"revision": 999})

        stored = await store.write_observation(record, expected_revision=0)

        assert stored.revision > 0
        assert stored.revision != 999, "a submitted revision is discarded"
        assert stored == record.model_copy(update={"revision": stored.revision})
        assert await store.observations([record.episode]) == (stored,)

    async def test_a_store_holding_none_reads_no_record(self, store: PlanStore) -> None:
        """An episode never attempted has no record, and the read says so by omission."""
        assert await store.observations(["activation:never"]) == ()
        assert await store.observations([]) == ()

    async def test_a_write_under_the_held_revision_replaces_the_record(
        self, store: PlanStore
    ) -> None:
        """The writer's expectation met: the new record lands at a new revision."""
        waiting = await store.write_observation(
            _observation(state=ObservationState.WAITING), expected_revision=0
        )

        processed = await store.write_observation(
            _observation(), expected_revision=waiting.revision
        )

        assert processed.revision not in {0, waiting.revision}
        assert processed.state is ObservationState.PROCESSED
        assert await store.observations([processed.episode]) == (processed,)

    @pytest.mark.parametrize(
        "expectation",
        ["none-where-one-is-held", "a-stale-revision", "one-where-none-is-held"],
    )
    async def test_a_write_whose_expectation_does_not_hold_writes_nothing(
        self, store: PlanStore, expectation: str
    ) -> None:
        """§16:6's backstop: a writer that read another state lands nothing."""
        held = await store.write_observation(
            _observation(state=ObservationState.WAITING), expected_revision=0
        )
        episode, expected = {
            "none-where-one-is-held": (held.episode, 0),
            "a-stale-revision": (held.episode, held.revision + 1),
            "one-where-none-is-held": ("activation:other", held.revision),
        }[expectation]

        with pytest.raises(PlanningError):
            await store.write_observation(_observation(episode), expected_revision=expected)

        assert await store.observations([held.episode, "activation:other"]) == (held,)

    async def test_two_writes_on_one_expectation_admit_one(self, store: PlanStore) -> None:
        """Two writers that read one state: exactly one lands, the other is refused."""
        held = await store.write_observation(
            _observation(state=ObservationState.WAITING), expected_revision=0
        )

        results = await asyncio.gather(
            store.write_observation(_observation(), expected_revision=held.revision),
            store.write_observation(
                _observation(state=ObservationState.STUCK), expected_revision=held.revision
            ),
            return_exceptions=True,
        )

        landed = [one for one in results if isinstance(one, ObservationRecord)]
        refused = [one for one in results if isinstance(one, PlanningError)]
        assert len(landed) == 1
        assert len(refused) == 1
        assert await store.observations([held.episode]) == (landed[0],)

    async def test_no_revision_is_issued_twice_across_a_clear(self, store: PlanStore) -> None:
        """A clear erases the records and keeps the issuer, so a stale read stays stale."""
        before = await store.write_observation(_observation(), expected_revision=0)
        await store.clear()

        after = await store.write_observation(_observation(), expected_revision=0)

        assert after.revision != before.revision
        with pytest.raises(PlanningError):
            await store.write_observation(_observation(), expected_revision=before.revision)

    async def test_revisions_differ_across_episodes(self, store: PlanStore) -> None:
        """The issuer is the store's, not a per-episode count."""
        one = await store.write_observation(_observation("activation:a"), expected_revision=0)
        two = await store.write_observation(_observation("activation:b"), expected_revision=0)

        assert one.revision != two.revision

    async def test_the_read_answers_in_the_order_named_each_once(self, store: PlanStore) -> None:
        """Records come back in the order their episodes are named, and a repeat once."""
        a = await store.write_observation(_observation("activation:a"), expected_revision=0)
        b = await store.write_observation(_observation("activation:b"), expected_revision=0)

        read = await store.observations(
            ["activation:b", "activation:none", "activation:a", "activation:b"]
        )

        assert read == (b, a)

    async def test_the_read_answers_however_many_episodes_it_names(self, store: PlanStore) -> None:
        """The observer may ask after every due episode at once: no count is refused."""
        held = await store.write_observation(_observation("activation:2999"), expected_revision=0)
        named = [f"activation:{index}" for index in range(3000)]

        assert await store.observations(named) == (held,)

    @pytest.mark.parametrize(
        "episodes", ["activation:a", [1], b"activation:a"], ids=["str", "not-str", "bytes"]
    )
    async def test_the_read_takes_a_sequence_of_episode_ids(
        self, store: PlanStore, episodes: object
    ) -> None:
        """A bare string is not a sequence of episode ids, and nor is anything else."""
        with pytest.raises(PlanningError):
            await store.observations(episodes)  # type: ignore[arg-type]  # the refusal under test

    @pytest.mark.parametrize(
        "episodes",
        [["\ud800"], ["activation:a", "activation:\udfff"]],
        ids=["lone-surrogate", "after-a-valid-id"],
    )
    async def test_the_read_refuses_an_episode_id_with_no_utf8_encoding(
        self, store: PlanStore, episodes: list[str]
    ) -> None:
        """An id no store could hold is refused as a ``PlanningError`` (issue #3191).

        A record's episode is encodable text, so the id names nothing; but a SQLite
        store cannot bind it, and its driver's ``UnicodeEncodeError`` would otherwise
        escape as something other than the error the Protocol raises. Every store
        refuses it alike, whatever it holds.
        """
        await store.write_observation(_observation("activation:a"), expected_revision=0)

        with pytest.raises(PlanningError, match="index"):
            await store.observations(episodes)

    @pytest.mark.parametrize(
        "record",
        [
            "not a record",
            ObservationRecord.model_construct(episode="", state=ObservationState.PROCESSED),
        ],
        ids=["not-a-record", "unvalidated"],
    )
    async def test_a_write_of_no_valid_record_is_refused(
        self, store: PlanStore, record: object
    ) -> None:
        """The record is validated, not trusted, and nothing is written."""
        with pytest.raises(PlanningError):
            await store.write_observation(record, expected_revision=0)  # type: ignore[arg-type]  # the refusal under test

        assert (await store.export()).observations == ()

    @pytest.mark.parametrize("expected", [-1, True, "0", None])
    async def test_a_write_takes_a_revision_as_its_expectation(
        self, store: PlanStore, expected: object
    ) -> None:
        """``expected_revision`` is 0 or an issued revision, and nothing else."""
        with pytest.raises(PlanningError):
            await store.write_observation(_observation(), expected_revision=expected)  # type: ignore[arg-type]  # the refusal under test

        assert (await store.export()).observations == ()

    async def test_the_budget_counts_every_call_at_or_after_the_instant(
        self, store: PlanStore
    ) -> None:
        """§16:9: the calls each attempt made, across records, from ``since`` inclusive."""
        later = _WHEN + timedelta(hours=1)
        await store.write_observation(
            _observation("activation:a", calls=(_WHEN, later)), expected_revision=0
        )
        await store.write_observation(
            _observation(
                "activation:b",
                calls=(later, later + timedelta(seconds=1)),
                state=ObservationState.WAITING,
            ),
            expected_revision=0,
        )
        await store.write_observation(
            ObservationRecord(
                episode="activation:c",
                state=ObservationState.SKIPPED,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            expected_revision=0,
        )

        assert await store.observer_calls_since(_WHEN) == 4
        assert await store.observer_calls_since(later) == 3
        assert await store.observer_calls_since(later + timedelta(microseconds=1)) == 1
        assert await store.observer_calls_since(later + timedelta(days=1)) == 0

    async def test_a_rewritten_record_counts_only_the_calls_it_now_holds(
        self, store: PlanStore
    ) -> None:
        """The count reads the records as they stand, not every write ever made."""
        held = await store.write_observation(
            _observation(calls=(_WHEN, _WHEN + timedelta(hours=2))), expected_revision=0
        )
        await store.write_observation(_observation(calls=(_WHEN,)), expected_revision=held.revision)

        assert await store.observer_calls_since(_WHEN + timedelta(hours=1)) == 0
        assert await store.observer_calls_since(_WHEN) == 1

    @pytest.mark.parametrize(
        "since",
        [_WHEN.replace(tzinfo=None), "2026-01-01T00:00:00Z", None],
        ids=["naive", "text", "none"],
    )
    async def test_the_budget_counts_from_an_aware_instant(
        self, store: PlanStore, since: object
    ) -> None:
        """A naive instant names no moment, so the count refuses it."""
        with pytest.raises(PlanningError):
            await store.observer_calls_since(since)  # type: ignore[arg-type]  # the refusal under test

    async def test_the_export_carries_the_observations_and_clear_erases_them(
        self, store: PlanStore
    ) -> None:
        """§16:9: the export carries every record by episode id; clear erases and counts them."""
        b = await store.write_observation(_observation("activation:b"), expected_revision=0)
        a = await store.write_observation(_observation("activation:a"), expected_revision=0)
        await store.record_stop("act-stopped")

        export = await store.export()
        assert export.schema_version == 39
        assert export.observations == (a, b)
        assert type(export).model_validate_json(export.model_dump_json()) == export

        assert await store.clear() == 3
        assert (await store.export()).observations == ()
        assert await store.observations(["activation:a", "activation:b"]) == ()
        assert await store.observer_calls_since(_WHEN) == 0

    async def test_a_findings_carry_between_attempts_is_stored_and_read_back_whole(
        self, store: PlanStore
    ) -> None:
        """§12:6, §16:4: a pending finding's supply and partial writes survive the store.

        What the observer needs to commit a finding in a later attempt — the placement
        meet of what it was supplied and what a failed commit wrote — is on the record,
        so a store that kept the record whole keeps them for a process that never saw
        the earlier attempt, and the export carries them (ADR-0004 §6).
        """
        narrowed = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_WHEN)
        base = _observation(state=ObservationState.WAITING)
        first, pending = base.findings
        carried = pending.model_copy(
            update={
                "score": rule_score(narrowed),
                "written": (
                    ObservationWrite(
                        memory="memory-partial",
                        operations=(
                            MemoryOperationKind.CREATE,
                            MemoryOperationKind.RAISE_QUESTION,
                        ),
                    ),
                ),
            }
        )
        record = ObservationRecord.model_validate(
            {
                **base.model_dump(),
                "findings": (first.model_copy(update={"score": rule_score(narrowed)}), carried),
            }
        )

        stored = await store.write_observation(record, expected_revision=0)

        (read,) = await store.observations([record.episode])
        assert read == stored == record.model_copy(update={"revision": stored.revision})
        assert read.findings[1].score == rule_score(narrowed)
        assert read.findings[1].written == carried.written
        export = await store.export()
        assert export.observations == (stored,)
        assert type(export).model_validate_json(export.model_dump_json()) == export

    async def test_a_finding_with_no_carry_reads_back_with_none(self, store: PlanStore) -> None:
        """A finding written with no partial writes reads back with none, its score kept."""
        stored = await store.write_observation(
            _observation(state=ObservationState.WAITING), expected_revision=0
        )

        (read,) = await store.observations([stored.episode])
        assert [one.score for one in read.findings] == [one.score for one in stored.findings]
        assert [one.written for one in read.findings] == [(), ()]

    async def test_a_record_read_or_returned_cannot_edit_stored_state(
        self, store: PlanStore
    ) -> None:
        """Every record handed out is a snapshot, the write's own answer included."""
        stored = await store.write_observation(_observation(), expected_revision=0)
        stored.__dict__["state"] = ObservationState.STUCK
        (read,) = await store.observations([stored.episode])
        read.__dict__["state"] = ObservationState.STUCK
        (await store.export()).observations[0].__dict__["state"] = ObservationState.STUCK

        (again,) = await store.observations([stored.episode])
        assert again.state is ObservationState.PROCESSED

    async def test_a_record_handed_in_cannot_edit_what_was_written(self, store: PlanStore) -> None:
        """The store writes its own copy of the record it was handed."""
        record = _observation()
        stored = await store.write_observation(record, expected_revision=0)
        record.__dict__["state"] = ObservationState.STUCK

        assert (await store.observations([stored.episode]))[0].state is ObservationState.PROCESSED

    # --- ADR-0350: the Task Scheduler's scheduled tasks --------------------

    async def test_a_spawn_writes_its_task_and_claims_its_effect_in_one_step(
        self, store: PlanStore
    ) -> None:
        """§3:3: the task and the spawn's effect record, written together.

        The store authors the parent, the chain length and the one pending occurrence,
        due at the instant it was set for a task due now (§5:1, §9:7).
        """
        task = await _written(store, "t1", spawner="act-1", places=(_LINE,))

        assert task.parent == "act-1"
        assert task.chain_length == 1
        assert task.places == (_LINE,)
        (occurrence,) = task.occurrences
        assert occurrence.state is OccurrenceState.PENDING
        assert occurrence.due_at == _WHEN
        assert occurrence.pushes == 0
        assert await _held(store, "t1") == task
        (effect,) = await store.activation_effects(["act-1"])
        assert effect.id == "spawn-t1"
        assert effect.outcome is None

    async def test_a_task_due_at_an_instant_falls_due_at_it(self, store: PlanStore) -> None:
        """§5:1-§5:2: the instant is stored as given, in UTC."""
        at = _WHEN + timedelta(hours=8)

        task = await _written(store, "t1", when=DueAt(at=at))

        assert task.occurrences[0].due_at == at

    async def test_a_stopped_spawner_writes_neither_the_task_nor_its_effect(
        self, store: PlanStore
    ) -> None:
        """§3:3: the store refuses a stopped activation's spawn, writing nothing."""
        await store.record_stop("act-1")

        with pytest.raises(ClaimStopped):
            await _write(store, "t1", spawner="act-1")

        assert await store.scheduled_tasks(["t1"]) == ()
        assert await store.activation_effects(["act-1"]) == ()

    async def test_the_backstop_refuses_the_same_spawn_twice_and_writes_nothing(
        self, store: PlanStore
    ) -> None:
        """§4:3, ADR-0306 §5:9: a spawn is not safe to repeat, so the backstop matches it."""
        effect = _spawn_effect("spawn-first")
        await store.write_scheduled_task(
            _spawn("t1"), effect, match=None, chain_limit=_CHAIN_LIMIT, pending_limit=_PENDING_LIMIT
        )
        repeat = effect.model_copy(update={"id": "spawn-again"})

        answer = await store.write_scheduled_task(
            _spawn("t2"),
            repeat,
            match=("act-1",),
            chain_limit=_CHAIN_LIMIT,
            pending_limit=_PENDING_LIMIT,
        )

        assert answer.answer is TaskWriteAnswer.ALREADY_DONE
        assert answer.task is None
        assert await store.scheduled_tasks(["t2"]) == ()
        assert [one.id for one in await store.activation_effects(["act-1"])] == ["spawn-first"]

    async def test_a_held_task_id_is_refused(self, store: PlanStore) -> None:
        """A task id names one task, so a second write under it is refused whole.

        The second write carries an effect id of its own and other content, so it is the
        task id that refuses it, and the task held is the first one, unchanged.
        """
        first = await _written(store, "t1")
        again = _spawn("t1", places=(_LINE,)).model_copy(update={"instruction": "another step"})

        with pytest.raises(PlanningError):
            await store.write_scheduled_task(
                again,
                _spawn_effect("spawn-other", activation="act-2"),
                match=None,
                chain_limit=_CHAIN_LIMIT,
                pending_limit=_PENDING_LIMIT,
            )

        assert await _held(store, "t1") == first
        assert await store.activation_effects(["act-2"]) == ()

    async def test_a_spawns_effect_is_a_call(self, store: PlanStore) -> None:
        """§4:1: a spawn is a call to a capability, so a message's record is refused."""
        with pytest.raises(PlanningError):
            await store.write_scheduled_task(
                _spawn("t1"),
                _message("m1"),
                match=None,
                chain_limit=_CHAIN_LIMIT,
                pending_limit=_PENDING_LIMIT,
            )

        assert await store.scheduled_tasks(["t1"]) == ()

    @pytest.mark.parametrize("limit", [0, -1, True, 1.5])
    async def test_a_limit_is_a_positive_integer(self, store: PlanStore, limit: Any) -> None:
        """§12:5's limits are at least one, so a write naming another is refused whole."""
        with pytest.raises(PlanningError):
            await _write(store, "t1", chain_limit=limit)
        with pytest.raises(PlanningError):
            await _write(store, "t1", pending_limit=limit)

        assert await store.scheduled_tasks(["t1"]) == ()

    async def test_the_chain_length_counts_the_steps_and_the_limit_refuses_writing_nothing(
        self, store: PlanStore
    ) -> None:
        """§9:7, §9:9: one where the parent is no task's, one more than its task's otherwise."""
        await _written(store, "t1", spawner="act-0")
        await _step(store, "t1", "act-1")
        second = await _written(store, "t2", spawner="act-1", chain_limit=2)
        await _step(store, "t2", "act-2")

        refused = await _write(store, "t3", spawner="act-2", chain_limit=2)

        assert second.chain_length == 2
        assert refused.answer is TaskWriteAnswer.REFUSED
        assert refused.reason is TaskRefusal.CHAIN_LIMIT
        assert await store.scheduled_tasks(["t3"]) == ()
        assert await store.activation_effects(["act-2"]) == ()

    async def test_the_pending_limit_counts_the_persons_pending_occurrences(
        self, store: PlanStore
    ) -> None:
        """§9:8: a spawn past the person's pending limit is refused; another person's is not."""
        await _written(store, "t1", pending_limit=2)
        await _written(store, "t2", pending_limit=2, spawner="act-2")

        refused = await _write(store, "t3", pending_limit=2, spawner="act-3")
        other = await _write(store, "t4", pending_limit=2, spawner="act-4", person=_OTHER)

        assert refused.reason is TaskRefusal.PENDING_LIMIT
        assert await store.activation_effects(["act-3"]) == ()
        assert other.answer is TaskWriteAnswer.WRITTEN

    async def test_two_spawns_of_one_round_cannot_pass_the_pending_limit_together(
        self, store: PlanStore
    ) -> None:
        """§9:9: the limits are checked in the step that writes, so one of two at once lands."""
        answers = await asyncio.gather(
            _write(store, "t1", pending_limit=1, spawner="act-1"),
            _write(store, "t2", pending_limit=1, spawner="act-2"),
        )

        assert sorted(one.answer for one in answers) == [
            TaskWriteAnswer.REFUSED,
            TaskWriteAnswer.WRITTEN,
        ]
        exported = await store.export()
        assert len(exported.scheduled_tasks) == 1
        assert len(exported.activation_effects) == 1

    async def test_a_replace_cancels_the_replaced_and_takes_its_parent_places_and_chain(
        self, store: PlanStore
    ) -> None:
        """§9:4: one step cancels the replaced task's pending occurrences and writes the new.

        The new task takes the replaced one's parent and suggested places in place of
        its own, and so its chain length, whoever replaces it.
        """
        await _written(store, "t0", spawner="act-0")
        await _step(store, "t0", "act-1")
        await _written(store, "t1", spawner="act-1", places=(_LINE,))

        replacement = await _written(
            store,
            "t2",
            spawner="act-9",
            replace_any=True,
            replaces="t1",
            places=(_HUB_CHAT,),
            when=DueAt(at=_WHEN + timedelta(hours=1)),
        )

        assert await _state(store, "t1") is OccurrenceState.CANCELLED
        assert replacement.parent == "act-1"
        assert replacement.places == (_LINE,)
        assert replacement.chain_length == 2
        assert [one.id for one in await store.activation_effects(["act-9"])] == ["spawn-t2"]

    async def test_a_task_records_who_set_it_as_its_spawn_states(self, store: PlanStore) -> None:
        """ADR-0368 §6:1, §6:3, §6:4: written as given, read back and exported whole."""
        written = await _written(
            store,
            "t1",
            author=ScheduledTaskAuthor.PERSON,
            level=Sureness.WEAK,
            connection="telegram:line",
        )
        assistants = await _written(store, "t2")

        assert (written.author_person, written.setting_level, written.setting_connection) == (
            _PERSON,
            Sureness.WEAK,
            "telegram:line",
        )
        assert (
            assistants.author_person,
            assistants.setting_level,
            assistants.setting_connection,
        ) == (None, Sureness.NONE, None)
        assert await store.scheduled_tasks(["t1", "t2"]) == (written, assistants)
        assert (await store.export()).scheduled_tasks == (written, assistants)

    async def test_a_replace_records_who_set_the_replacement_not_the_replaced(
        self, store: PlanStore
    ) -> None:
        """§9:4 takes the replaced task's parent, places and chain alone (ADR-0368 §6:1).

        The work that set the new task is the one that replaced it, so the new task
        records its author's person, level and connection, as it records its author.
        """
        await _written(
            store,
            "t1",
            author=ScheduledTaskAuthor.PERSON,
            level=Sureness.STRONG,
            connection=OWN_CHAT_CONNECTION,
        )

        replacement = await _written(store, "t2", spawner="act-9", replace_any=True, replaces="t1")

        assert replacement.author is ScheduledTaskAuthor.ASSISTANT
        assert (
            replacement.author_person,
            replacement.setting_level,
            replacement.setting_connection,
        ) == (None, Sureness.NONE, None)

    async def test_a_replace_counts_the_pending_limit_after_its_cancel(
        self, store: PlanStore
    ) -> None:
        """§9:4: the pending count is taken after the cancel, so a replace at the limit lands."""
        await _written(store, "t1", pending_limit=1)

        answer = await _write(store, "t2", pending_limit=1, replaces="t1")

        assert answer.answer is TaskWriteAnswer.WRITTEN

    @pytest.mark.parametrize(
        ("setup", "replaces", "reason"),
        [
            ("none", "t-unknown", TaskRefusal.UNKNOWN_TASK),
            ("other", "t1", TaskRefusal.ANOTHER_PERSONS),
            ("not-its", "t1", TaskRefusal.NOT_ITS_SPAWN),
            ("ended", "t1", TaskRefusal.NOTHING_PENDING),
        ],
    )
    async def test_a_replace_the_rules_do_not_allow_is_refused_writing_nothing(
        self, store: PlanStore, setup: str, replaces: str, reason: TaskRefusal
    ) -> None:
        """§4:4, §9:4: an unknown task, another person's, one not its own, or one ended."""
        if setup == "other":
            await _written(store, "t1", person=_OTHER)
        elif setup == "not-its":
            await _written(store, "t1", spawner="act-0")
        elif setup == "ended":
            await _written(store, "t1")
            await store.cancel_scheduled_task("t1")

        answer = await _write(store, "t2", replaces=replaces)

        assert answer.answer is TaskWriteAnswer.REFUSED
        assert answer.reason is reason
        assert await store.scheduled_tasks(["t2"]) == ()
        assert "spawn-t2" not in [one.id for one in await store.activation_effects(["act-1"])]

    async def test_a_replace_never_moves_a_task_past_its_wait(self, store: PlanStore) -> None:
        """§9:4, §5:4: a task waiting on tasks not all ended is replaced only with a wait on them.

        A replace due now, or waiting on fewer of them, is refused and writes nothing: the
        waiting task is still pending, and neither the replacement nor its claim is held.
        """
        await _written(store, "tA")
        await _written(store, "tB")
        await _written(store, "tW", when=DueAfterTasks(tasks=("tA", "tB")))
        before = await _held(store, "tW")

        sooner = await _write(store, "t1", replaces="tW")
        fewer = await _write(store, "t2", replaces="tW", when=DueAfterTasks(tasks=("tA",)))

        for refused in (sooner, fewer):
            assert refused.answer is TaskWriteAnswer.REFUSED
            assert refused.reason is TaskRefusal.INVALID_WAIT
        assert await _held(store, "tW") == before
        assert await store.scheduled_tasks(["t1", "t2"]) == ()
        effects = [one.id for one in await store.activation_effects(["act-1"])]
        assert "spawn-t1" not in effects
        assert "spawn-t2" not in effects

    async def test_a_replace_keeps_or_widens_the_wait_and_is_free_once_it_has_ended(
        self, store: PlanStore
    ) -> None:
        """§9:4: a wait on each unended task passes; once they have all ended, any when does."""
        await _written(store, "tA")
        await _written(store, "tB")
        await _written(store, "tW", when=DueAfterTasks(tasks=("tA", "tB")))
        await store.cancel_scheduled_task("tB")

        kept = await _write(store, "t1", replaces="tW", when=DueAfterTasks(tasks=("tA", "tB")))
        await store.cancel_scheduled_task("tA")
        later = await _write(store, "t2", replaces="t1", when=DueAt(at=_WHEN + timedelta(hours=9)))

        assert kept.answer is TaskWriteAnswer.WRITTEN
        assert later.answer is TaskWriteAnswer.WRITTEN

    async def test_a_wait_names_tasks_held_for_the_same_person(self, store: PlanStore) -> None:
        """§5:4: a wait on a task not held, or on another person's, is refused."""
        await _written(store, "t1", person=_OTHER)

        unknown = await _write(store, "t2", when=DueAfterTasks(tasks=("t-unknown",)))
        others = await _write(store, "t3", when=DueAfterTasks(tasks=("t1",)))

        assert unknown.reason is TaskRefusal.INVALID_WAIT
        assert others.reason is TaskRefusal.INVALID_WAIT

    async def test_a_task_waiting_on_named_tasks_falls_due_when_the_last_of_them_ends(
        self, store: PlanStore
    ) -> None:
        """§5:4: due at the instant the last ends, however each ends; until then, not due."""
        await _written(store, "t1")
        await _written(store, "t2")
        waiting = await _written(store, "t3", when=DueAfterTasks(tasks=("t1", "t2")))
        await _step(store, "t1", "act-a")
        await store.settle_occurrence("act-a", OccurrenceState.DONE)
        half = await _held(store, "t3")

        await store.cancel_scheduled_task("t2")

        assert waiting.occurrences[0].due_at is None
        assert half.occurrences[0].due_at is None
        ended = (await _held(store, "t2")).ended_at
        assert ended is not None
        assert (await _held(store, "t3")).occurrences[0].due_at == ended
        due = await store.due_occurrences(ended)
        assert "t3" in [one.task.id for one in due.due]

    async def test_a_wait_on_tasks_already_ended_is_due_at_once(self, store: PlanStore) -> None:
        """§5:4: at once where every task it names has ended when it is written."""
        await _written(store, "t1")
        await store.cancel_scheduled_task("t1")

        waiting = await _written(store, "t2", when=DueAfterTasks(tasks=("t1",)))

        assert waiting.occurrences[0].due_at == (await _held(store, "t1")).ended_at

    async def test_a_cancel_ends_every_pending_occurrence_and_stops_nothing(
        self, store: PlanStore
    ) -> None:
        """§9:5: pending occurrences end cancelled; a pushed one is left to run."""
        await _written(store, "t1")
        await _written(store, "t2")
        await _step(store, "t2", "act-2")

        cancelled = await store.cancel_scheduled_task("t1")
        running = await store.cancel_scheduled_task("t2")

        assert cancelled.task is not None
        assert cancelled.task.occurrences[0].state is OccurrenceState.CANCELLED
        assert cancelled.task.ended_at is not None
        assert running.reason is TaskRefusal.NOTHING_PENDING
        assert await _state(store, "t2") is OccurrenceState.PUSHED

    async def test_a_cancel_the_rules_do_not_allow_is_refused_writing_nothing(
        self, store: PlanStore
    ) -> None:
        """§4:4: another person's task, one the asker did not spawn, and an unknown one."""
        await _written(store, "t1", spawner="act-0")

        others = await store.cancel_scheduled_task("t1", person=_OTHER)
        not_its = await store.cancel_scheduled_task("t1", spawned_by="act-1")
        unknown = await store.cancel_scheduled_task("t-unknown")
        its_own = await store.cancel_scheduled_task("t1", person=_PERSON, spawned_by="act-0")

        assert others.reason is TaskRefusal.ANOTHER_PERSONS
        assert not_its.reason is TaskRefusal.NOT_ITS_SPAWN
        assert unknown.reason is TaskRefusal.UNKNOWN_TASK
        assert its_own.task is not None

    async def test_the_tasks_are_read_by_id_by_person_and_state_and_by_parent(
        self, store: PlanStore
    ) -> None:
        """§12:3's three reads, each in its order."""
        await _written(store, "t1", spawner="act-1")
        await _written(store, "t2", spawner="act-2")
        await _written(store, "t3", spawner="act-1", person=_OTHER)
        await store.cancel_scheduled_task("t2")

        by_id = await store.scheduled_tasks(["t3", "t-unknown", "t1", "t3"])
        pending = await store.person_scheduled_tasks(_PERSON, [OccurrenceState.PENDING])
        ended = await store.person_scheduled_tasks(
            _PERSON, [OccurrenceState.CANCELLED, OccurrenceState.DONE]
        )
        spawned = await store.spawned_tasks(["act-1", "act-unknown"])

        assert [one.id for one in by_id] == ["t3", "t1"]
        assert [one.id for one in pending] == ["t1"]
        assert [one.id for one in ended] == ["t2"]
        assert [one.id for one in spawned] == ["t1", "t3"]

    @pytest.mark.parametrize("ids", ["t1", ("t1",), [b"t1"], ["\ud800"]])
    async def test_a_read_by_ids_takes_a_sequence_of_encodable_strings(
        self, store: PlanStore, ids: Any
    ) -> None:
        """A bare string, a tuple of bytes and an id with no UTF-8 encoding are refused."""
        if ids == ("t1",):
            assert await store.scheduled_tasks(ids) == ()
            return
        with pytest.raises(PlanningError):
            await store.scheduled_tasks(ids)
        with pytest.raises(PlanningError):
            await store.spawned_tasks(ids)
        with pytest.raises(PlanningError):
            await store.stopped_activations(ids)

    async def test_the_lineage_runs_from_the_start_to_the_task_pushed_to_an_activation(
        self, store: PlanStore
    ) -> None:
        """§6:5: each ancestor step in order, then the current; none where none was pushed."""
        await _written(store, "t1", spawner="act-0")
        await _step(store, "t1", "act-1")
        await _written(store, "t2", spawner="act-1")
        await _step(store, "t2", "act-2")
        await store.settle_occurrence("act-1", OccurrenceState.DONE)
        await _written(store, "t3", spawner="act-2")
        await _step(store, "t3", "act-3")

        assert [one.id for one in await store.scheduled_lineage("act-3")] == ["t1", "t2", "t3"]
        assert [one.id for one in await store.scheduled_lineage("act-1")] == ["t1"]
        assert await store.scheduled_lineage("act-0") == ()

    async def test_live_below_reads_the_tasks_spawned_below_and_theirs(
        self, store: PlanStore
    ) -> None:
        """§7:8, §9:6: a grandchild pending is live below, through a child that has ended."""
        await _written(store, "t1", spawner="act-0")
        await _step(store, "t1", "act-1")
        await _written(store, "t2", spawner="act-1")
        await _step(store, "t2", "act-2")
        await _written(store, "t3", spawner="act-2")
        await store.settle_occurrence("act-2", OccurrenceState.DONE)

        assert await store.live_below("t1")
        assert not await store.live_below("t3")
        await store.cancel_scheduled_task("t3")
        assert not await store.live_below("t1")
        assert not await store.live_below("t-unknown")

    async def test_the_occurrences_due_are_each_their_own_and_the_next_is_named(
        self, store: PlanStore
    ) -> None:
        """§7:2-§7:4: every pending occurrence due at or before the instant, and the next."""
        later = _WHEN + timedelta(hours=1)
        await _written(store, "t1", when=DueAt(at=_WHEN))
        await _written(store, "t2", when=DueAt(at=_WHEN))
        await _written(store, "t3", when=DueAt(at=later))
        await _written(store, "t4", when=DueAt(at=_WHEN - timedelta(minutes=1)))
        await _step(store, "t4", "act-4")

        due = await store.due_occurrences(_WHEN)

        assert [(one.task.id, one.number) for one in due.due] == [("t1", 1), ("t2", 1)]
        assert due.next_due_at == later
        assert (await store.due_occurrences(later)).next_due_at is None

    async def test_the_due_read_compares_aware_instants(self, store: PlanStore) -> None:
        """§7:3: a naive instant is refused, never read as some zone's wall clock."""
        with pytest.raises(PlanningError):
            await store.due_occurrences(datetime(2026, 1, 1))  # noqa: DTZ001 — the naive instant refused

    async def test_a_push_marks_its_activation_once_and_whichever_lands_first_wins(
        self, store: PlanStore
    ) -> None:
        """§7:5: refused where no longer pending, so a cancel and a push never both land."""
        await _written(store, "t1")
        await _written(store, "t2")

        pushed = await store.mark_occurrence_pushed("t1", 1, "act-1")
        again = await store.mark_occurrence_pushed("t1", 1, "act-1b")
        late_cancel = await store.cancel_scheduled_task("t1")
        await store.cancel_scheduled_task("t2")
        late_push = await store.mark_occurrence_pushed("t2", 1, "act-2")
        unknown = await store.mark_occurrence_pushed("t-unknown", 1, "act-3")

        assert pushed is OccurrencePush.PUSHED
        (occurrence,) = (await _held(store, "t1")).occurrences
        assert occurrence.pushed_to == "act-1"
        assert occurrence.pushes == 1
        assert again is OccurrencePush.NOT_PENDING
        assert late_cancel.reason is TaskRefusal.NOTHING_PENDING
        assert late_push is OccurrencePush.NOT_PENDING
        assert unknown is OccurrencePush.NOT_PENDING

    async def test_a_cancel_and_a_push_at_once_admit_one(self, store: PlanStore) -> None:
        """§7:5: between a cancel and a push, whichever lands first in the store wins."""
        await _written(store, "t1")

        pushed, cancelled = await asyncio.gather(
            store.mark_occurrence_pushed("t1", 1, "act-1"), store.cancel_scheduled_task("t1")
        )

        assert (pushed is OccurrencePush.PUSHED) != (cancelled.task is not None)

    async def test_a_push_refuses_an_activation_already_pushed_and_an_unheld_occurrence(
        self, store: PlanStore
    ) -> None:
        """§7:5: an activation is pushed to once, and a task holds the occurrences it holds."""
        await _written(store, "t1")
        await _written(store, "t2")
        await _step(store, "t1", "act-1")

        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed("t2", 1, "act-1")
        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed("t2", 2, "act-2")
        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed("t2", 0, "act-2")

    async def test_a_push_below_a_stopped_activation_is_pushed(self, store: PlanStore) -> None:
        """ADR-0352 §2:3, §7:9: nothing in a task's lineage refuses its push.

        A stop record on the task's parent, and on the parent of the task above it,
        leaves the push as it is: what a stopped activation set up falls due as its when
        gives (§2:4).
        """
        await _written(store, "t1", spawner="act-0")
        await _step(store, "t1", "act-1")
        await _written(store, "t2", spawner="act-1")
        await store.settle_occurrence("act-1", OccurrenceState.STOPPED)
        await store.record_stop("act-0")
        await store.record_stop("act-1")

        assert await store.mark_occurrence_pushed("t2", 1, "act-2") is OccurrencePush.PUSHED
        assert await _state(store, "t2") is OccurrenceState.PUSHED
        assert await store.stopped_activations(["act-2"]) == ()

    @pytest.mark.parametrize(
        "outcome",
        [
            OccurrenceState.DONE,
            OccurrenceState.COULDNT_FINISH,
            OccurrenceState.STOPPED,
            OccurrenceState.INTERRUPTED,
        ],
    )
    async def test_a_settle_writes_the_outcome_with_when_it_ended(
        self, store: PlanStore, outcome: OccurrenceState
    ) -> None:
        """§7:6: the occurrence takes its outcome from how its activation ended."""
        await _written(store, "t1")
        await _step(store, "t1", "act-1")

        task = await store.settle_occurrence("act-1", outcome)

        (occurrence,) = task.occurrences
        assert occurrence.state is outcome
        assert occurrence.ended_at is not None
        assert occurrence.activations == ("act-1",)
        with pytest.raises(PlanningError):
            await store.settle_occurrence("act-1", OccurrenceState.DONE)

    async def test_a_push_again_counts_its_pushes_and_a_second_try_is_never_tried_again(
        self, store: PlanStore
    ) -> None:
        """§8:5-§8:6: pushed again it is pending; a second try is pushed once more at most."""
        await _written(store, "t1")
        await _step(store, "t1", "act-1")

        again = await store.settle_occurrence("act-1", OccurrenceState.PENDING)
        await _step(store, "t1", "act-2")
        second = await store.settle_occurrence("act-2", OccurrenceState.PENDING, second_try=True)
        retried = await _step(store, "t1", "act-3")

        assert again.occurrences[0].state is OccurrenceState.PENDING
        assert not again.occurrences[0].second_try
        assert second.occurrences[0].second_try
        assert retried.occurrences[0].activations == ("act-1", "act-2", "act-3")
        assert retried.occurrences[0].pushes == 3
        with pytest.raises(PlanningError):
            await store.settle_occurrence("act-3", OccurrenceState.PENDING)
        assert await _state(store, "t1") is OccurrenceState.PUSHED

    async def test_a_stopped_activations_occurrence_is_never_pushed_again(
        self, store: PlanStore
    ) -> None:
        """§8:1: where the store holds a stop record for it, nothing pushes it again."""
        await _written(store, "t1")
        await _step(store, "t1", "act-1")
        await store.record_stop("act-1")

        with pytest.raises(PlanningError):
            await store.settle_occurrence("act-1", OccurrenceState.PENDING)

        stopped = await store.settle_occurrence("act-1", OccurrenceState.STOPPED)
        assert stopped.occurrences[0].state is OccurrenceState.STOPPED

    async def test_a_settle_refuses_what_no_occurrence_pushed_and_no_outcome_names(
        self, store: PlanStore
    ) -> None:
        """§7:6: only a pushed occurrence settles, to an outcome or to pending alone."""
        await _written(store, "t1")
        await _step(store, "t1", "act-1")

        with pytest.raises(PlanningError):
            await store.settle_occurrence("act-unknown", OccurrenceState.DONE)
        with pytest.raises(PlanningError):
            await store.settle_occurrence("act-1", OccurrenceState.CANCELLED)
        with pytest.raises(PlanningError):
            await store.settle_occurrence("act-1", OccurrenceState.DONE, second_try=True)
        assert await _state(store, "t1") is OccurrenceState.PUSHED

    async def test_a_stop_of_a_pushed_id_writes_its_stop_record_and_no_other(
        self, store: PlanStore
    ) -> None:
        """§9:10: a pushed id's stop record is written, and an id never pushed gets none."""
        await _written(store, "t1")
        await _step(store, "t1", "act-1")

        assert await store.stop_pushed_activation("act-1")
        assert not await store.stop_pushed_activation("act-never")
        assert await store.stopped_activations(["act-never", "act-1", "act-1"]) == ("act-1",)
        with pytest.raises(ClaimStopped):
            await store.claim_activation_effect(_message("m1", activation="act-1"), match=None)

    async def test_a_confirmation_settles_a_messages_unknown_outcome_once(
        self, store: PlanStore
    ) -> None:
        """§8:11: done with its position, or not done, and nothing written is changed."""
        for one in ("m1", "m2", "m3"):
            await store.claim_activation_effect(_message(one), match=None)
        await store.finish_activation_effect("m2", ToolOutcome.INDETERMINATE)
        await store.finish_activation_effect("m3", ToolOutcome.SUCCEEDED, position=4)

        await store.confirm_message_effect("m1", delivered=True, position=7)
        await store.confirm_message_effect("m2", delivered=False)

        held = {one.id: one for one in await store.activation_effects(["act-1"])}
        assert (held["m1"].outcome, held["m1"].position) == (ToolOutcome.SUCCEEDED, 7)
        assert (held["m2"].outcome, held["m2"].position) == (ToolOutcome.FAILED, None)
        for settled in ("m1", "m2", "m3"):
            with pytest.raises(PlanningError):
                await store.confirm_message_effect(settled, delivered=True, position=1)

    async def test_a_confirmation_is_a_messages_and_carries_its_position_when_delivered(
        self, store: PlanStore
    ) -> None:
        """§8:11: a call is refused, and a position rides on a message delivered alone."""
        await store.claim_activation_effect(_effect("e1"), match=None)
        await store.claim_activation_effect(_message("m1"), match=None)

        with pytest.raises(PlanningError):
            await store.confirm_message_effect("e1", delivered=False)
        with pytest.raises(PlanningError):
            await store.confirm_message_effect("m1", delivered=True)
        with pytest.raises(PlanningError):
            await store.confirm_message_effect("m1", delivered=False, position=2)
        with pytest.raises(PlanningError):
            await store.confirm_message_effect("m-unknown", delivered=False)
        (held,) = [one for one in await store.activation_effects(["act-1"]) if one.id == "m1"]
        assert held.outcome is None

    async def test_a_task_is_removed_once_nothing_of_it_or_below_it_is_live(
        self, store: PlanStore
    ) -> None:
        """§7:8: kept while pending, pushed, live below, or waited on; removed after."""
        await _written(store, "t1", spawner="act-0")
        assert not await store.remove_scheduled_task("t1")
        await _step(store, "t1", "act-1")
        assert not await store.remove_scheduled_task("t1")
        await _written(store, "t2", spawner="act-1")
        await store.settle_occurrence("act-1", OccurrenceState.DONE)
        assert not await store.remove_scheduled_task("t1")
        await _written(store, "t3", spawner="act-x", when=DueAfterTasks(tasks=("t2",)))
        await store.cancel_scheduled_task("t2")
        assert not await store.remove_scheduled_task("t2")

        await store.cancel_scheduled_task("t3")

        assert await store.remove_scheduled_task("t1")
        assert await store.remove_scheduled_task("t3")
        assert await store.remove_scheduled_task("t2")
        assert not await store.remove_scheduled_task("t2")
        assert (await store.export()).scheduled_tasks == ()

    async def test_the_export_carries_the_schedule_and_clear_erases_it(
        self, store: PlanStore
    ) -> None:
        """§12:3: every task in the order written, and clear erases them, each counted.

        Two tasks and their two spawns' effect records are four; no cascade record is
        held to count (ADR-0352 §6:3).
        """
        await _written(store, "t2")
        await _written(store, "t1", spawner="act-2")

        exported = await store.export()
        removed = await store.clear()

        assert exported.schema_version == 39
        assert [one.id for one in exported.scheduled_tasks] == ["t2", "t1"]
        assert removed == 4
        cleared = await store.export()
        assert cleared.scheduled_tasks == ()

    async def test_a_task_read_or_returned_cannot_edit_stored_state(self, store: PlanStore) -> None:
        """A returned task is a detached snapshot, as every record here is."""
        task = await _written(store, "t1")
        task.__dict__["instruction"] = "something else"
        (read,) = await store.scheduled_tasks(["t1"])
        read.__dict__["requesters"] = (_OTHER,)

        assert (await _held(store, "t1")).instruction == "do the step t1"
        assert (await _held(store, "t1")).person == _PERSON

    # --- ADR-0340: a rule ---------------------------------------------------

    async def test_a_rules_first_occurrence_is_written_with_the_task_and_its_effect(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4:5, §9:3: at the instant its spawn carries, in the write's one step.

        The store computes no instant (§9:5): the occurrence falls due where the caller
        said, and the rule is stored whole.
        """
        rule = DueOnRule(
            repeats=TaskRuleKind.WEEKLY,
            days=(RuleDay.TUESDAY, RuleDay.THURSDAY),
            time_of_day=time(9, 30),
            zone="America/New_York",
            from_date=date(2026, 1, 5),
            until_date=date(2026, 3, 31),
        )
        task = await _rule_written(store, "t1", when=rule, first_due_at=_due(5), places=(_LINE,))

        assert task.when == rule
        assert task.author is ScheduledTaskAuthor.PERSON
        (occurrence,) = task.occurrences
        assert (occurrence.number, occurrence.state) == (1, OccurrenceState.PENDING)
        assert occurrence.due_at == _due(5)
        assert await _held(store, "t1") == task
        (effect,) = await store.activation_effects(["act-1"])
        assert (effect.id, effect.outcome) == ("spawn-t1", None)
        assert (await store.due_occurrences(_WHEN)).next_due_at == _due(5)

    async def test_a_stopped_spawner_writes_no_rule_and_no_first_occurrence(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §9:3, ADR-0350 §3:3: the first occurrence is the write's, so a refusal is."""
        await store.record_stop("act-1")

        with pytest.raises(ClaimStopped):
            await _rule_written(store, "t1")

        assert await store.scheduled_tasks(["t1"]) == ()
        assert await store.activation_effects(["act-1"]) == ()

    @pytest.mark.parametrize(
        ("when", "first"),
        [(_DAILY, None), (DueNow(), _FIRST), (DueAt(at=_FIRST), _FIRST)],
        ids=["a-rule-with-no-first-instant", "now-with-one", "an-instant-with-one"],
    )
    async def test_a_spawn_whose_first_instant_does_not_fit_its_when_is_the_callers_error(
        self, store: PlanStore, when: Any, first: datetime | None
    ) -> None:
        """ADR-0340 §9:3: refused as a ``PlanningError``, no ``TaskRefusal``, writing nothing.

        The spawn's own validation refuses it, so a caller can build one only past it.
        """
        spawn = TaskSpawn.model_construct(
            **{
                **_spawn("t1", author=ScheduledTaskAuthor.PERSON).__dict__,
                "when": when,
                "first_due_at": first,
            }
        )

        with pytest.raises(PlanningError):
            await store.write_scheduled_task(
                spawn,
                _spawn_effect("spawn-t1"),
                match=None,
                chain_limit=_CHAIN_LIMIT,
                pending_limit=_PENDING_LIMIT,
            )

        assert await store.scheduled_tasks(["t1"]) == ()
        assert await store.activation_effects(["act-1"]) == ()

    async def test_a_rule_on_a_task_the_assistant_sets_is_refused_as_not_done(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4:1, §9:2: only a task the person set holds a rule; nothing is written.

        The spawning activation's input did not carry the person's authority, so the
        task's author would be the assistant.
        """
        answer = await _write(store, "t1", when=_DAILY, first_due_at=_FIRST)

        assert answer.answer is TaskWriteAnswer.REFUSED
        assert answer.reason is TaskRefusal.ASSISTANTS_RULE
        assert await store.scheduled_tasks(["t1"]) == ()
        assert await store.activation_effects(["act-1"]) == ()

    async def test_a_wait_never_names_a_task_with_a_rule(self, store: PlanStore) -> None:
        """ADR-0350 §5:4: a wait names one-off tasks alone, and a rule's is not one."""
        await _rule_written(store, "t-rule")
        await _written(store, "t-once")

        refused = await _write(store, "t1", when=DueAfterTasks(tasks=("t-once", "t-rule")))

        assert refused.reason is TaskRefusal.INVALID_WAIT
        assert await store.scheduled_tasks(["t1"]) == ()

    async def test_a_rules_first_push_writes_its_successor_in_the_same_step(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4:6: no instant before the rule ends at which it has nothing pending.

        Each first push writes the next occurrence pending, at the instant the caller
        gave; an outcome writes none; and the push of the occurrence that falls on the
        until writes none, so the rule ends and the task is then removed (§4:7, ADR-0350
        §7:8).
        """
        task = await _rule_written(store, "t1", spawner="act-0")
        assert task.pending

        answer = await store.mark_occurrence_pushed(
            "t1", 1, "act-1", rule=RulePush(successor=_due(1))
        )

        assert answer is OccurrencePush.PUSHED
        held = await _held(store, "t1")
        assert [(one.number, one.state, one.due_at) for one in held.occurrences] == [
            (1, OccurrenceState.PUSHED, _FIRST),
            (2, OccurrenceState.PENDING, _due(1)),
        ]
        assert held.occurrences[0].pushed_to == "act-1"
        assert (await store.due_occurrences(_FIRST)).next_due_at == _due(1)
        settled = await store.settle_occurrence("act-1", OccurrenceState.DONE)
        assert len(settled.occurrences) == 2
        assert settled.pending

        await store.mark_occurrence_pushed("t1", 2, "act-2", rule=RulePush(successor=_due(2)))
        assert (await _held(store, "t1")).pending
        await store.mark_occurrence_pushed("t1", 3, "act-3", rule=RulePush(successor=None))
        last = await _held(store, "t1")
        assert [one.number for one in last.occurrences] == [1, 2, 3]
        assert not last.pending
        assert not await store.remove_scheduled_task("t1")
        await store.settle_occurrence("act-2", OccurrenceState.DONE)
        await store.settle_occurrence("act-3", OccurrenceState.COULDNT_FINISH)

        ended = await _held(store, "t1")
        assert len(ended.occurrences) == 3
        assert ended.ended
        assert await store.remove_scheduled_task("t1")

    async def test_a_missed_rule_records_what_it_skipped_and_pushes_the_latest(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4:8: missed for three days, one late occurrence is pushed, two skipped.

        The pending occurrence keeps its instant and ends skipped; the one between ends
        skipped at the instant the sensor gave; the latest is pushed; and its successor
        is written pending, all in the one step. Numbers run on and are never reused
        (§4:10).
        """
        await _rule_written(store, "t1")

        answer = await store.mark_occurrence_pushed(
            "t1",
            1,
            "act-late",
            rule=RulePush(skipped=(_due(1),), latest=_due(2), successor=_due(3)),
        )

        assert answer is OccurrencePush.PUSHED
        held = await _held(store, "t1")
        assert [(one.number, one.state, one.due_at) for one in held.occurrences] == [
            (1, OccurrenceState.SKIPPED, _FIRST),
            (2, OccurrenceState.SKIPPED, _due(1)),
            (3, OccurrenceState.PUSHED, _due(2)),
            (4, OccurrenceState.PENDING, _due(3)),
        ]
        assert held.occurrences[2].activations == ("act-late",)
        assert all(one.ended_at is not None for one in held.occurrences[:2])
        assert all(not one.activations for one in held.occurrences[:2])
        assert (await store.scheduled_lineage("act-late"))[-1] == held

    async def test_a_missed_rule_whose_latest_is_its_last_writes_no_successor(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4:7-§4:8: where the successor would fall after its until, none is written."""
        await _rule_written(store, "t1")

        await store.mark_occurrence_pushed(
            "t1", 1, "act-late", rule=RulePush(latest=_due(1), successor=None)
        )

        held = await _held(store, "t1")
        assert [one.state for one in held.occurrences] == [
            OccurrenceState.SKIPPED,
            OccurrenceState.PUSHED,
        ]
        assert not held.pending

    async def test_a_push_again_writes_no_next_occurrence_and_the_successor_is_pushed_beside(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4:6, §4:8, §9:3: pushed again after a restart, an occurrence is itself.

        Its pushes and its second try are kept, it takes no rule's instants, and the
        successor its first push wrote stays pending, whose own first push writes the
        next. While it waits to be pushed again the rule counts two pending (§4:4's
        note on ADR-0350 §9:8).
        """
        await _rule_written(store, "t1")
        await store.mark_occurrence_pushed("t1", 1, "act-1", rule=RulePush(successor=_due(1)))
        again = await store.settle_occurrence("act-1", OccurrenceState.PENDING, second_try=True)

        assert [one.state for one in again.occurrences] == [OccurrenceState.PENDING] * 2
        assert len(again.occurrences) == 2
        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed("t1", 1, "act-1b", rule=RulePush(successor=_due(2)))
        assert await store.mark_occurrence_pushed("t1", 1, "act-1b") is OccurrencePush.PUSHED
        await store.mark_occurrence_pushed("t1", 2, "act-2", rule=RulePush(successor=_due(2)))

        held = await _held(store, "t1")
        assert [(one.number, one.state) for one in held.occurrences] == [
            (1, OccurrenceState.PUSHED),
            (2, OccurrenceState.PUSHED),
            (3, OccurrenceState.PENDING),
        ]
        assert held.occurrences[0].activations == ("act-1", "act-1b")
        assert held.occurrences[0].second_try

    async def test_a_rules_first_push_states_its_instants_and_no_other_push_does(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §9:3: each mismatch is the caller's error, and nothing is written.

        A rule's occurrence never pushed takes its successor's instant, or none where
        the rule has ended; a task with no rule takes none; and the instants given fall
        after the pending one's.
        """
        await _rule_written(store, "t-rule")
        await _written(store, "t-once")
        before = await store.export()

        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed("t-rule", 1, "act-1")
        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed(
                "t-once", 1, "act-2", rule=RulePush(successor=_due(1))
            )
        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed(
                "t-rule", 1, "act-3", rule=RulePush(successor=_FIRST)
            )
        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed(
                "t-rule", 1, "act-4", rule=RulePush(latest=_FIRST, successor=_due(1))
            )
        with pytest.raises(PlanningError):
            await store.mark_occurrence_pushed(
                "t-rule",
                1,
                "act-5",
                rule={"successor": _due(1)},  # type: ignore[arg-type]  # the store's own check
            )

        after = await store.export()
        assert after.scheduled_tasks == before.scheduled_tasks

    async def test_a_cancel_while_a_rules_occurrence_runs_cancels_the_next_and_ends_it(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4:7, §9:3: the pending one ends cancelled and nothing is computed after.

        The running occurrence runs on, and its outcome writes no next one.
        """
        await _rule_written(store, "t1")
        await store.mark_occurrence_pushed("t1", 1, "act-1", rule=RulePush(successor=_due(1)))

        cancelled = await store.cancel_scheduled_task("t1", person=_PERSON)

        assert cancelled.task is not None
        assert [one.state for one in cancelled.task.occurrences] == [
            OccurrenceState.PUSHED,
            OccurrenceState.CANCELLED,
        ]
        assert await store.mark_occurrence_pushed("t1", 2, "act-2") is OccurrencePush.NOT_PENDING
        settled = await store.settle_occurrence("act-1", OccurrenceState.DONE)
        assert len(settled.occurrences) == 2
        assert settled.ended
        assert (await store.cancel_scheduled_task("t1")).reason is TaskRefusal.NOTHING_PENDING

    async def test_a_stop_above_a_rule_leaves_its_first_push_and_successor(
        self, store: PlanStore
    ) -> None:
        """ADR-0352 §2:5: no stop ends a rule; its first push writes what it always writes."""
        await _rule_written(store, "t1", spawner="act-0")
        await store.record_stop("act-0")

        answer = await store.mark_occurrence_pushed(
            "t1", 1, "act-1", rule=RulePush(skipped=(_due(1),), latest=_due(2), successor=_due(3))
        )

        assert answer is OccurrencePush.PUSHED
        assert [one.state for one in (await _held(store, "t1")).occurrences] == [
            OccurrenceState.SKIPPED,
            OccurrenceState.SKIPPED,
            OccurrenceState.PUSHED,
            OccurrenceState.PENDING,
        ]

    async def test_a_stop_above_a_rule_leaves_its_push_again_and_successor(
        self, store: PlanStore
    ) -> None:
        """ADR-0352 §2:4-§2:5: after a restart, what is below a stop is pushed again as any is.

        An occurrence pushed again after a restart is pending beside its successor; a
        stop record on the rule's parent refuses neither, so the push again lands and
        the successor stays pending.
        """
        await _rule_written(store, "t1", spawner="act-0")
        await store.mark_occurrence_pushed("t1", 1, "act-1", rule=RulePush(successor=_due(1)))
        await store.settle_occurrence("act-1", OccurrenceState.PENDING)
        await store.record_stop("act-0")

        answer = await store.mark_occurrence_pushed("t1", 1, "act-1b")

        assert answer is OccurrencePush.PUSHED
        held = await _held(store, "t1")
        assert [one.state for one in held.occurrences] == [
            OccurrenceState.PUSHED,
            OccurrenceState.PENDING,
        ]
        assert held.pending

    async def test_a_skip_while_a_rules_occurrence_runs_replaces_it(self, store: PlanStore) -> None:
        """ADR-0340 §5:1, §4:6: the pending next is there for a replace to reach.

        The replace, the same rule from the day after the skipped occurrence's, cancels
        the old task's pending one and writes the new one with its first occurrence, in
        one step, taking the old task's parent and places (ADR-0350 §9:4). The from is
        the caller's to compute, as the first instant is.
        """
        await _rule_written(store, "t1", spawner="act-0", places=(_LINE,))
        await store.mark_occurrence_pushed("t1", 1, "act-1", rule=RulePush(successor=_due(1)))
        skip = _DAILY.model_copy(update={"from_date": date(2026, 1, 3)})

        replaced = await _rule_written(
            store,
            "t2",
            spawner="act-chat",
            when=skip,
            first_due_at=_due(2),
            replaces="t1",
            replace_any=True,
        )

        old = await _held(store, "t1")
        assert [one.state for one in old.occurrences] == [
            OccurrenceState.PUSHED,
            OccurrenceState.CANCELLED,
        ]
        assert replaced.when == skip
        assert (replaced.parent, replaced.places) == ("act-0", (_LINE,))
        (first,) = replaced.occurrences
        assert (first.state, first.due_at) == (OccurrenceState.PENDING, _due(2))

    async def test_a_rule_counts_its_pending_occurrences_toward_the_limit(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §4's note on ADR-0350 §9:8: one pending, or two while one is pushed again."""
        await _rule_written(store, "t1")
        await store.mark_occurrence_pushed("t1", 1, "act-1", rule=RulePush(successor=_due(1)))
        assert (await _write(store, "t2", pending_limit=2)).answer is TaskWriteAnswer.WRITTEN
        await store.settle_occurrence("act-1", OccurrenceState.PENDING)

        refused = await _write(store, "t3", pending_limit=3)

        assert refused.reason is TaskRefusal.PENDING_LIMIT

    async def test_the_export_carries_a_rule_whole_and_clear_erases_it(
        self, store: PlanStore
    ) -> None:
        """ADR-0340 §9:3: every occurrence, in order, at ``schema_version`` 28 (ADR-0338 §8:6)."""
        await _rule_written(store, "t1")
        await store.mark_occurrence_pushed(
            "t1", 1, "act-1", rule=RulePush(skipped=(_due(1),), latest=_due(2), successor=_due(3))
        )
        held = await _held(store, "t1")

        exported = await store.export()
        await store.clear()

        assert exported.schema_version == 39
        assert exported.scheduled_tasks == (held,)
        assert len(exported.scheduled_tasks[0].occurrences) == 4
        assert (await store.export()).scheduled_tasks == ()

    # --- ADR-0361 §8:2: the Approvals channel's requests ----------------------

    async def test_a_request_is_written_with_its_effect_record_in_one_step(
        self, store: PlanStore
    ) -> None:
        """§2:6, §2:9: the request as written, pending, and its effect naming it."""
        request = _request("q1")

        written = await store.write_approval_request(request, _asking(request), match=None)

        assert written.answer is ApprovalWriteAnswer.WRITTEN
        assert written.request == request
        assert await store.approval_requests(["q1", "q-unheld"]) == (request,)
        (effect,) = await store.activation_effects(["act-ask"])
        assert (effect.id, effect.request, effect.outcome) == ("ask-q1", "q1", None)

    async def test_a_second_identical_pending_request_is_refused_and_writes_nothing(
        self, store: PlanStore
    ) -> None:
        """§2:8: the same capability, values and binding for the same person, still pending.

        The answer carries the request already waiting, which says since when, and
        neither the second request nor its effect record is written: in another
        activation, and in the same one.
        """
        first = await _asked(store, _request("q1"))

        for again, effect_id in (
            (_request("q2", activation="act-other"), "e2"),
            (
                _request("q3"),
                "e3",
            ),
        ):
            answer = await store.write_approval_request(
                again, _asking(again, effect_id=effect_id), match=("act-ask", "act-other")
            )
            assert answer.answer is ApprovalWriteAnswer.ALREADY_WAITING
            assert answer.request == first
        assert [one.id for one in (await store.export()).approval_requests] == ["q1"]
        assert [one.id for one in await store.activation_effects(["act-ask", "act-other"])] == [
            "ask-q1"
        ]

    async def test_the_duplicate_check_tells_apart_what_the_digest_tells_apart(
        self, store: PlanStore
    ) -> None:
        """§2:8: same values means the same canonical JSON, so ``true`` is not ``1``.

        Nested too: two calls whose values a parameters digest separates are two calls,
        each written.
        """
        tool = _stay_tool().model_copy(update={"parameters_schema": {"type": "object"}})
        for request_id, values in (
            ("q-true", {"hotel": True}),
            ("q-one", {"hotel": 1}),
            ("q-nested-true", {"hotel": {"late": True}}),
            ("q-nested-one", {"hotel": {"late": 1}}),
        ):
            request = _request(request_id).model_copy(
                update={"call": RequestedCall(tool=tool, values=values)}
            )
            await _asked(store, request)

        assert len((await store.export()).approval_requests) == 4

    async def test_a_rejected_request_says_nothing_of_its_call_arguments(
        self, store: PlanStore
    ) -> None:
        """ADR-0145 §8: the store's refusal renders no argument key or value.

        A request whose call was changed past its frozen guard is revalidated and
        refused, and nothing of what it carried reaches the message or its chain.
        """
        request = _request("q1")
        object.__setattr__(request.call, "values", {"PRIVATE_KEY": float("nan")})

        with pytest.raises(PlanningError) as refused:
            await store.write_approval_request(request, _asking(request), match=None)

        chain: BaseException | None = refused.value
        while chain is not None:
            assert "PRIVATE_KEY" not in str(chain)
            chain = chain.__cause__ or chain.__context__
        assert (await store.export()).approval_requests == ()

    async def test_the_duplicate_check_reads_only_a_waiting_request_for_the_same_person(
        self, store: PlanStore
    ) -> None:
        """§2:8: another person's, another call's, an answered one, or an expired one waits not."""
        await _asked(store, _request("q1"))
        await _asked(store, _request("q2", person="person:other"))
        await _asked(store, _request("q3", hotel="the Savoy"))
        await store.answer_approval_request("q3", ApprovalRequestState.DENIED, _tap())
        await _asked(store, _request("q4", hotel="the Savoy"))
        # A request written once q1's expiry has come does not wait behind it.
        await _asked(store, _request("q5", written_at=_EXPIRY))

        assert len((await store.export()).approval_requests) == 5

    async def test_a_request_of_a_stopped_activation_is_refused_with_its_claim(
        self, store: PlanStore
    ) -> None:
        """§2:9, ADR-0297 §2: the claim's stop refuses the write, which writes nothing."""
        await store.record_stop("act-ask")
        request = _request("q1")

        with pytest.raises(ClaimStopped):
            await store.write_approval_request(request, _asking(request), match=None)
        assert (await store.export()).approval_requests == ()

    async def test_the_backstop_refuses_request_approval_called_again_where_it_was_done(
        self, store: PlanStore
    ) -> None:
        """§2:9, ADR-0306 §5:9: not safe to repeat, so matched where nothing waits."""
        first = _request("q1")
        await store.write_approval_request(first, _asking(first), match=None)
        await store.finish_activation_effect("ask-q1", ToolOutcome.SUCCEEDED)
        await store.answer_approval_request("q1", ApprovalRequestState.DENIED, _tap())
        again = _request("q2")
        effect = _asking(again).model_copy(update={"values_digest": _asking(first).values_digest})

        answer = await store.write_approval_request(again, effect, match=("act-ask",))

        assert (answer.answer, answer.request) == (ApprovalWriteAnswer.ALREADY_DONE, None)
        assert [one.id for one in (await store.export()).approval_requests] == ["q1"]

    @pytest.mark.parametrize(
        "case",
        ["held-request-id", "held-effect-id", "names-another-request", "not-fresh"],
    )
    async def test_a_malformed_request_write_is_refused_and_writes_nothing(
        self, store: PlanStore, case: str
    ) -> None:
        """§2:9: an id held, an effect not naming its request, or a request not pending."""
        await _asked(store, _request("q1"))
        request = _request("q2", hotel="the Savoy")
        effect = _asking(request)
        if case == "held-request-id":
            request = _request("q1", hotel="the Savoy")
            effect = _asking(request, effect_id="e-new")
        elif case == "held-effect-id":
            effect = effect.model_copy(update={"id": "ask-q1"})
        elif case == "names-another-request":
            effect = effect.model_copy(update={"request": "q1"})
        else:
            request = request.model_copy(update={"pushed_to": "act-x"})

        with pytest.raises(PlanningError):
            await store.write_approval_request(request, effect, match=None)
        assert [one.id for one in (await store.export()).approval_requests] == ["q1"]

    @pytest.mark.parametrize("key", ["ticket", "request"])
    async def test_an_ordinary_claim_carrying_a_ticket_or_a_request_is_refused(
        self, store: PlanStore, key: str
    ) -> None:
        """§2:9, §5:5: those keys are written only with the step they belong to."""
        with pytest.raises(PlanningError):
            await store.claim_activation_effect(
                _effect("e1").model_copy(update={key: "q1"}), match=None
            )
        assert await store.activation_effects(["act-1"]) == ()

    async def test_a_persons_requests_are_read_by_state_in_the_order_written(
        self, store: PlanStore
    ) -> None:
        """§4:6: the panel reads the pending ones, and the answered ones with their state."""
        await _asked(store, _request("q1"))
        await _asked(store, _request("q2", hotel="the Savoy"))
        await _asked(store, _request("q3", person="person:other"))
        await store.answer_approval_request("q1", ApprovalRequestState.APPROVED, _tap())

        pending = await store.person_approval_requests(_PERSON, [ApprovalRequestState.PENDING])
        every = await store.person_approval_requests(_PERSON, list(ApprovalRequestState))

        assert [one.id for one in pending] == ["q2"]
        assert [(one.id, one.state) for one in every] == [
            ("q1", ApprovalRequestState.APPROVED),
            ("q2", ApprovalRequestState.PENDING),
        ]

    async def test_a_card_is_recorded_with_its_token_and_found_by_it(
        self, store: PlanStore
    ) -> None:
        """§4:3, §4:10: where the card went, and the opaque token that finds its request."""
        await _asked(store, _request("q1"))
        card = _card("tok-1", 42)
        bare = _card(None, 43)

        await store.record_approval_card("q1", card)
        written = await store.record_approval_card("q1", bare)

        assert written.cards == (card, bare)
        assert await store.approval_request_by_token("tok-1") == written
        assert await store.approval_request_by_token("tok-unminted") is None

    async def test_a_token_is_carried_by_one_card_alone(self, store: PlanStore) -> None:
        """§4:10: a second card carrying a held token is refused, and nothing is written."""
        await _asked(store, _request("q1"))
        await _asked(store, _request("q2", hotel="the Savoy"))
        await store.record_approval_card("q1", _card("tok-1"))

        with pytest.raises(PlanningError):
            await store.record_approval_card("q2", _card("tok-1"))
        with pytest.raises(PlanningError):
            await store.record_approval_card("q-unheld", _card())
        assert (await _request_held(store, "q2")).cards == ()

    async def test_a_card_is_recorded_on_a_request_already_answered(self, store: PlanStore) -> None:
        """§4:3: a tap on the panel may land before the card's post returns."""
        await _asked(store, _request("q1"))
        await store.answer_approval_request("q1", ApprovalRequestState.DENIED, _tap())

        written = await store.record_approval_card("q1", _card("t"))

        assert written.state is ApprovalRequestState.DENIED
        assert len(written.cards) == 1

    async def test_a_yes_grants_a_held_ticket_and_a_deny_none(self, store: PlanStore) -> None:
        """§4:9, §5:1, §5:9: the tap, who and when, and the ticket only on a yes."""
        await _asked(store, _request("q1"))
        await _asked(store, _request("q2", hotel="the Savoy"))
        panel = ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=_TAP_AT, speaker=UNKNOWN)

        yes = await store.answer_approval_request("q1", ApprovalRequestState.APPROVED, _tap())
        no = await store.answer_approval_request("q2", ApprovalRequestState.DENIED, panel)

        assert (yes.answer, no.answer) == (ApprovalStepAnswer.CHANGED, ApprovalStepAnswer.CHANGED)
        assert (yes.request.ticket, yes.request.answer) == (TicketState.HELD, _tap())
        assert (no.request.state, no.request.ticket) == (ApprovalRequestState.DENIED, None)
        assert await store.approval_requests(["q1", "q2"]) == (yes.request, no.request)

    @pytest.mark.parametrize(
        ("speaker", "sureness"),
        [
            (_PERSON, Sureness.NORMAL),
            (_PERSON, Sureness.WEAK),
            (_OTHER, Sureness.NORMAL),
            ("entity:courier", Sureness.WEAK),
            (UNKNOWN, None),
        ],
        ids=["identified", "weak", "another-person", "an-entity", "unknown"],
    )
    async def test_a_tap_keeps_who_tapped_and_how_sure_through_every_read(
        self, store: PlanStore, speaker: Speaker, sureness: Sureness | None
    ) -> None:
        """ADR-0418 §7:2: the answer holds the speaker and the sureness the surface read,
        as given, through the read by id, by token, by person, and the export."""
        await _asked(store, _request("q1"))
        await store.record_approval_card("q1", _card("tok-1"))
        tap = ApprovalTap(
            who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD,
            at=_TAP_AT,
            speaker=speaker,
            sureness=sureness,
        )

        step = await store.answer_approval_request("q1", ApprovalRequestState.APPROVED, tap)

        assert step.request.answer == tap
        assert (await _request_held(store, "q1")).answer == tap
        by_token = await store.approval_request_by_token("tok-1")
        assert by_token is not None
        assert by_token.answer == tap
        (listed,) = await store.person_approval_requests(_PERSON, list(ApprovalRequestState))
        assert listed.answer == tap
        (exported,) = (await store.export()).approval_requests
        assert exported.answer == tap

    async def test_two_taps_racing_the_first_wins(self, store: PlanStore) -> None:
        """§4:9: the step refuses where the request is no longer pending.

        Whichever lands first is the answer, and the other is told the request's state
        and writes nothing.
        """
        await _asked(store, _request("q1"))

        steps = await asyncio.gather(
            store.answer_approval_request("q1", ApprovalRequestState.APPROVED, _tap()),
            store.answer_approval_request(
                "q1",
                ApprovalRequestState.DENIED,
                ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=_TAP_AT, speaker=UNKNOWN),
            ),
        )

        answers = sorted(one.answer for one in steps)
        assert answers == sorted([ApprovalStepAnswer.CHANGED, ApprovalStepAnswer.NOT_PENDING])
        (won,) = [one for one in steps if one.answer is ApprovalStepAnswer.CHANGED]
        (lost,) = [one for one in steps if one.answer is ApprovalStepAnswer.NOT_PENDING]
        assert lost.request == won.request == await _request_held(store, "q1")

    async def test_a_tap_at_or_after_the_expiry_changes_nothing(self, store: PlanStore) -> None:
        """§3:5: a request not answered within 24 hours of its write ends expired."""
        await _asked(store, _request("q1"))

        step = await store.answer_approval_request(
            "q1", ApprovalRequestState.APPROVED, _tap(_EXPIRY)
        )

        assert step.answer is ApprovalStepAnswer.PAST_EXPIRY
        assert (await _request_held(store, "q1")).state is ApprovalRequestState.PENDING

    async def test_a_tap_that_is_no_answer_is_refused(self, store: PlanStore) -> None:
        """§4:9: a tap approves or denies, and only a request held is tapped."""
        await _asked(store, _request("q1"))

        with pytest.raises(PlanningError):
            await store.answer_approval_request("q1", ApprovalRequestState.EXPIRED, _tap())
        with pytest.raises(PlanningError):
            await store.answer_approval_request("q-unheld", ApprovalRequestState.APPROVED, _tap())
        assert (await _request_held(store, "q1")).state is ApprovalRequestState.PENDING

    async def test_an_expiry_ends_a_pending_request_and_voids_a_held_ticket(
        self, store: PlanStore
    ) -> None:
        """§3:5, §5:7: a request expires, and its ticket expires with it."""
        await _asked(store, _request("q1"))
        await _approved(store, "q2")
        await _asked(store, _request("q3", hotel="the Savoy"))
        await store.answer_approval_request("q3", ApprovalRequestState.DENIED, _tap())

        expired = await store.expire_approval_request("q1", _EXPIRY)
        lapsed = await store.expire_approval_request("q2", _EXPIRY)
        denied = await store.expire_approval_request("q3", _EXPIRY)

        assert (expired.answer, expired.request.state) == (
            ApprovalStepAnswer.CHANGED,
            ApprovalRequestState.EXPIRED,
        )
        assert (lapsed.answer, lapsed.request.ticket) == (
            ApprovalStepAnswer.CHANGED,
            TicketState.VOID,
        )
        assert denied.answer is ApprovalStepAnswer.NOT_PENDING

    async def test_nothing_expires_before_its_expiry(self, store: PlanStore) -> None:
        """§3:5: the caller's instant is at or after the expiry, or the call is wrong."""
        await _asked(store, _request("q1"))

        with pytest.raises(PlanningError):
            await store.expire_approval_request("q1", _EXPIRY - timedelta(microseconds=1))
        assert (await _request_held(store, "q1")).state is ApprovalRequestState.PENDING

    async def test_a_held_ticket_is_made_void_once(self, store: PlanStore) -> None:
        """§5:7: the work holding the input ended without running it."""
        await _approved(store, "q1")
        await _asked(store, _request("q2", hotel="the Savoy"))

        voided = await store.void_approval_ticket("q1")
        again = await store.void_approval_ticket("q1")
        unapproved = await store.void_approval_ticket("q2")

        assert (voided.answer, voided.request.ticket) == (
            ApprovalStepAnswer.CHANGED,
            TicketState.VOID,
        )
        assert again.answer is ApprovalStepAnswer.NO_HELD_TICKET
        assert unapproved.answer is ApprovalStepAnswer.NO_HELD_TICKET

    async def test_the_sensor_reads_the_outcomes_due_what_expires_and_the_next_expiry(
        self, store: PlanStore
    ) -> None:
        """§3:4-§3:5: answered or expired and not pushed; pending or held past expiry."""
        await _asked(store, _request("q-pending"))
        await _approved(store, "q-held")
        await _asked(store, _request("q-later", hotel="the Savoy", written_at=_TAP_AT))
        await _asked(store, _request("q-denied", hotel="Claridge's"))
        await store.answer_approval_request("q-denied", ApprovalRequestState.DENIED, _tap())

        before = await store.due_approval_outcomes(_TAP_AT)
        at_expiry = await store.due_approval_outcomes(_EXPIRY)

        assert [one.id for one in before.outcomes] == ["q-held", "q-denied"]
        assert before.expiring == ()
        assert before.next_expiry_at == _EXPIRY
        assert [one.id for one in at_expiry.expiring] == ["q-pending", "q-held"]
        assert at_expiry.next_expiry_at == _TAP_AT + _DAY_LONG

    async def test_an_outcome_is_marked_pushed_once_naming_its_activation(
        self, store: PlanStore
    ) -> None:
        """§3:4: the step refuses where the outcome is already marked, or not yet one.

        The outcome marked pushed leaves the due outcomes, and is found among those
        pushed, naming its activation, so a restart can push it again where that
        activation was never admitted (§3:7).
        """
        await _approved(store, "q1")
        await _asked(store, _request("q2", hotel="the Savoy"))

        first = await store.mark_approval_outcome_pushed("q1", "act-approval")
        again = await store.mark_approval_outcome_pushed("q1", "act-approval-2")
        pending = await store.mark_approval_outcome_pushed("q2", "act-approval-3")

        assert (first, again, pending) == (
            ApprovalOutcomePush.PUSHED,
            ApprovalOutcomePush.NOT_DUE,
            ApprovalOutcomePush.NOT_DUE,
        )
        assert (await store.due_approval_outcomes(_TAP_AT)).outcomes == ()
        (pushed,) = await store.pushed_approval_outcomes()
        assert (pushed.id, pushed.pushed_to) == ("q1", "act-approval")

    async def test_an_expiry_is_an_outcome_pushed_as_a_yes_or_a_deny_is(
        self, store: PlanStore
    ) -> None:
        """§3:7: a request that ended expired starts its activation too.

        It is due once expired, leaves the due outcomes once marked pushed, and is then
        found among the outcomes pushed.
        """
        await _asked(store, _request("q1"))
        await store.expire_approval_request("q1", _EXPIRY)

        due = await store.due_approval_outcomes(_EXPIRY)
        pushed = await store.mark_approval_outcome_pushed("q1", "act-expiry")

        assert [one.id for one in due.outcomes] == ["q1"]
        assert due.expiring == ()
        assert pushed is ApprovalOutcomePush.PUSHED
        assert (await store.due_approval_outcomes(_EXPIRY)).outcomes == ()
        (found,) = await store.pushed_approval_outcomes()
        assert (found.state, found.pushed_to) == (ApprovalRequestState.EXPIRED, "act-expiry")

    async def test_one_activation_is_pushed_one_outcome(self, store: PlanStore) -> None:
        """§3:4, §3:7: an activation id names one approval's input."""
        await _approved(store, "q1")
        await _asked(store, _request("q2", hotel="the Savoy"))
        await store.answer_approval_request("q2", ApprovalRequestState.DENIED, _tap())
        await store.mark_approval_outcome_pushed("q1", "act-approval")

        with pytest.raises(PlanningError):
            await store.mark_approval_outcome_pushed("q2", "act-approval")
        assert (await _request_held(store, "q2")).pushed_to is None

    async def test_a_call_under_a_ticket_is_claimed_once_and_spends_it(
        self, store: PlanStore
    ) -> None:
        """§5:5: the claim writes the record carrying the key and marks the ticket used.

        A second claim under the one ticket is refused and writes nothing, whatever
        activation makes it.
        """
        await _approved(store, "q1")

        claimed = await store.claim_ticket_call(_spending_ticket("e1", "q1"), match=None)
        again = await store.claim_ticket_call(
            _spending_ticket("e2", "q1", activation="act-ask"), match=None
        )

        assert (claimed, again) == (TicketClaim.CLAIMED, TicketClaim.USED)
        held = await _request_held(store, "q1")
        assert (held.ticket, held.spent_by) == (TicketState.USED, "e1")
        (effect,) = await store.activation_effects(["act-approval"])
        assert (effect.id, effect.ticket) == ("e1", "q1")
        assert [one.id for one in await store.activation_effects(["act-ask"])] == ["ask-q1"]

    async def test_two_claims_racing_under_one_ticket_land_once(self, store: PlanStore) -> None:
        """§5:5: the spend and the claim are one step, so the second finds it spent."""
        await _approved(store, "q1")

        answers = await asyncio.gather(
            store.claim_ticket_call(_spending_ticket("e1", "q1"), match=None),
            store.claim_ticket_call(_spending_ticket("e2", "q1"), match=None),
        )

        assert sorted(answers) == sorted([TicketClaim.CLAIMED, TicketClaim.USED])
        assert len(await store.activation_effects(["act-approval"])) == 1

    async def test_a_ticket_is_refused_once_void_or_expired(self, store: PlanStore) -> None:
        """§5:3, §5:7: void by the work ending, or past its request's expiry."""
        await _approved(store, "q-void")
        await store.void_approval_ticket("q-void")
        await _approved(store, "q-late")
        await _approved(store, "q-lapsed")
        await store.expire_approval_request("q-lapsed", _EXPIRY)

        void = await store.claim_ticket_call(_spending_ticket("e1", "q-void"), match=None)
        late = await store.claim_ticket_call(
            _spending_ticket("e2", "q-late", at=_EXPIRY), match=None
        )
        lapsed = await store.claim_ticket_call(_spending_ticket("e3", "q-lapsed"), match=None)

        assert (void, late, lapsed) == (TicketClaim.VOID, TicketClaim.EXPIRED, TicketClaim.VOID)
        assert await store.activation_effects(["act-approval"]) == ()
        assert (await _request_held(store, "q-late")).ticket is TicketState.HELD

    async def test_no_ticket_is_claimed_where_none_was_granted(self, store: PlanStore) -> None:
        """§5:9: a deny, an expiry, a pending request and an unknown one grant none."""
        await _asked(store, _request("q-denied"))
        await store.answer_approval_request("q-denied", ApprovalRequestState.DENIED, _tap())
        await _asked(store, _request("q-pending", hotel="the Savoy"))

        answers = [
            await store.claim_ticket_call(_spending_ticket(f"e-{one}", one), match=None)
            for one in ("q-denied", "q-pending", "q-unheld")
        ]

        assert answers == [TicketClaim.NOT_GRANTED] * 3
        assert await store.activation_effects(["act-approval"]) == ()

    async def test_a_ticket_runs_the_call_it_holds_and_no_other(self, store: PlanStore) -> None:
        """§5:2, §5:4: the record claimed under it is a call to the ticket's capability."""
        await _approved(store, "q1")
        other = _spending_ticket("e1", "q1").model_copy(update={"capability": "send_email"})

        with pytest.raises(PlanningError):
            await store.claim_ticket_call(other, match=None)
        with pytest.raises(PlanningError):
            await store.claim_ticket_call(_effect("e2", activation="act-approval"), match=None)
        assert (await _request_held(store, "q1")).ticket is TicketState.HELD

    async def test_a_stopped_activation_claims_nothing_under_a_ticket(
        self, store: PlanStore
    ) -> None:
        """ADR-0297 §2: the stop refuses the claim, and the ticket stays held."""
        await _approved(store, "q1")
        await store.record_stop("act-approval")

        with pytest.raises(ClaimStopped):
            await store.claim_ticket_call(_spending_ticket("e1", "q1"), match=None)
        assert (await _request_held(store, "q1")).ticket is TicketState.HELD

    async def test_the_backstop_reads_a_call_under_a_ticket_as_under_an_approval(
        self, store: PlanStore
    ) -> None:
        """ADR-0321 §6:2, §5:4: a deliberate repeat passes a matching unknown outcome."""
        await store.claim_activation_effect(_effect("e0", activation="act-approval"), match=None)
        await _approved(store, "q1")
        await _approved(store, "q2")

        repeated = await store.claim_ticket_call(
            _spending_ticket("e1", "q1"), match=("act-approval",), deliberate_repeat=True
        )
        refused = await store.claim_ticket_call(
            _spending_ticket("e2", "q2"), match=("act-approval",)
        )

        assert (repeated, refused) == (TicketClaim.CLAIMED, TicketClaim.ALREADY_DONE)
        assert (await _request_held(store, "q2")).ticket is TicketState.HELD

    # --- a text under a ticket (ADR-0408 §3:3, §3:4, §6) ---------------------------

    async def test_a_message_under_a_ticket_is_claimed_once_and_spends_it(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §6:2: the message's record, carrying the key and no outcome or position,
        and the ticket used by it, in one step; a second claim under it is refused."""
        await _text_approved(store, "q1")

        claimed = await store.claim_ticket_message(_ticket_message("m1", "q1"))
        again = await store.claim_ticket_message(_ticket_message("m2", "q1", activation="act-ask"))

        assert (claimed, again) == (TicketClaim.CLAIMED, TicketClaim.USED)
        held = await _request_held(store, "q1")
        assert (held.ticket, held.spent_by) == (TicketState.USED, "m1")
        (record,) = await store.activation_effects(["act-approval"])
        assert record == _ticket_message("m1", "q1")
        assert (record.is_call, record.outcome, record.position) == (False, None, None)
        assert [one.id for one in await store.activation_effects(["act-ask"])] == ["ask-q1"]

    async def test_a_message_claimed_under_a_ticket_is_finished_as_every_message_is(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §5:8, ADR-0306 §6:4: its outcome and its position, written once."""
        await _text_approved(store, "q1")
        await store.claim_ticket_message(_ticket_message("m1", "q1"))

        await store.finish_activation_effect("m1", ToolOutcome.SUCCEEDED, position=12)

        (record,) = await store.activation_effects(["act-approval"])
        assert (record.outcome, record.position, record.ticket) == (
            ToolOutcome.SUCCEEDED,
            12,
            "q1",
        )
        assert record in (await store.export()).activation_effects

    async def test_two_messages_racing_under_one_ticket_land_once(self, store: PlanStore) -> None:
        """ADR-0408 §6:2: the spend and the claim are one step, so the second finds it spent."""
        await _text_approved(store, "q1")

        answers = await asyncio.gather(
            store.claim_ticket_message(_ticket_message("m1", "q1")),
            store.claim_ticket_message(_ticket_message("m2", "q1")),
        )

        assert sorted(answers) == sorted([TicketClaim.CLAIMED, TicketClaim.USED])
        assert len(await store.activation_effects(["act-approval"])) == 1

    async def test_a_text_and_a_call_spend_one_ticket_once_between_them(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §6:2: the ticket's key is one, whichever member spent it."""
        await _text_approved(store, "q1")
        await _approved(store, "q2")

        spent = await store.claim_ticket_message(_ticket_message("m1", "q1"))
        by_a_call = await store.claim_ticket_call(_spending_ticket("e1", "q1"), match=None)
        call_first = await store.claim_ticket_call(_spending_ticket("e2", "q2"), match=None)
        by_a_message = await store.claim_ticket_message(_ticket_message("m2", "q2"))

        assert (spent, by_a_call) == (TicketClaim.CLAIMED, TicketClaim.USED)
        assert (call_first, by_a_message) == (TicketClaim.CLAIMED, TicketClaim.USED)
        assert [one.id for one in await store.activation_effects(["act-approval"])] == [
            "m1",
            "e2",
        ]

    async def test_a_texts_ticket_is_refused_once_void_or_expired(self, store: PlanStore) -> None:
        """ADR-0408 §6:2, ADR-0361 §5:3, §5:7: void by the work ending, or past its expiry."""
        await _text_approved(store, "q-void")
        await store.void_approval_ticket("q-void")
        await _text_approved(store, "q-late")
        await _text_approved(store, "q-lapsed")
        await store.expire_approval_request("q-lapsed", _EXPIRY)

        void = await store.claim_ticket_message(_ticket_message("m1", "q-void"))
        late = await store.claim_ticket_message(_ticket_message("m2", "q-late", at=_EXPIRY))
        lapsed = await store.claim_ticket_message(_ticket_message("m3", "q-lapsed"))

        assert (void, late, lapsed) == (TicketClaim.VOID, TicketClaim.EXPIRED, TicketClaim.VOID)
        assert await store.activation_effects(["act-approval"]) == ()
        assert (await _request_held(store, "q-late")).ticket is TicketState.HELD

    async def test_no_text_is_claimed_where_no_ticket_was_granted(self, store: PlanStore) -> None:
        """ADR-0408 §6:2, ADR-0361 §5:9: a deny, a pending request and an unknown one."""
        await _asked(store, _text_request("q-denied"))
        await store.answer_approval_request("q-denied", ApprovalRequestState.DENIED, _tap())
        await _asked(store, _text_request("q-pending", words="Back by six."))

        answers = [
            await store.claim_ticket_message(_ticket_message(f"m-{one}", one))
            for one in ("q-denied", "q-pending", "q-unheld")
        ]

        assert answers == [TicketClaim.NOT_GRANTED] * 3
        assert await store.activation_effects(["act-approval"]) == ()

    @pytest.mark.parametrize(
        "refused",
        [
            pytest.param(lambda: _spending_ticket("e1", "q1"), id="a-call"),
            pytest.param(lambda: _message("m1", activation="act-approval"), id="no-ticket"),
            pytest.param(
                lambda: _ticket_message("m1", "q1").model_copy(
                    update={"outcome": ToolOutcome.SUCCEEDED, "position": 3}
                ),
                id="an-outcome-and-a-position",
            ),
            pytest.param(
                lambda: _ticket_message("m1", "q1").model_copy(
                    update={"outcome": ToolOutcome.FAILED, "reason": "it was not sent"}
                ),
                id="a-reason",
            ),
            pytest.param(
                lambda: _ticket_message("m1", "q1").model_copy(
                    update={"score": _REFUSED_SCORES[0]}
                ),
                id="another-person-speaks",
            ),
            pytest.param(lambda: _ticket_message("m1", "q-stay"), id="a-ticket-holding-no-text"),
            pytest.param(
                lambda: _ticket_message("m1", "q1", place="telegram:another"), id="another-place"
            ),
        ],
    )
    async def test_a_claim_that_is_not_the_tickets_text_is_refused_writing_nothing(
        self, store: PlanStore, refused: Callable[[], ActivationEffect]
    ) -> None:
        """ADR-0408 §6:4: ``PlanningError``, no record written and the ticket still held."""
        await _text_approved(store, "q1")
        await _approved(store, "q-stay")
        before = await store.export()

        with pytest.raises(PlanningError) as raised:
            await store.claim_ticket_message(refused())

        assert not isinstance(raised.value, ClaimStopped)
        after = await store.export()
        assert after.model_copy(update={"exported_at": before.exported_at}) == before

    async def test_a_message_under_a_ticket_whose_id_is_held_is_refused(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §6:4: a held id, as :meth:`claim_activation_effect` decides it."""
        await _text_approved(store, "q1")
        await store.claim_activation_effect(_message("m1", activation="act-other"), match=None)

        with pytest.raises(PlanningError):
            await store.claim_ticket_message(_ticket_message("m1", "q1"))

        assert (await _request_held(store, "q1")).ticket is TicketState.HELD

    async def test_a_stopped_activation_claims_no_text_under_a_ticket(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §6:2, ADR-0297 §2: the stop comes first, and the ticket stays held."""
        await _text_approved(store, "q1")
        await store.record_stop("act-approval")

        with pytest.raises(ClaimStopped):
            await store.claim_ticket_message(_ticket_message("m1", "q1"))
        assert (await _request_held(store, "q1")).ticket is TicketState.HELD

    async def test_a_message_under_a_ticket_runs_no_backstop(self, store: PlanStore) -> None:
        """ADR-0408 §6:3: a message carries nothing the backstop compares, so a message of
        the same work into the same place, done or not yet finished, refuses nothing."""
        await _text_approved(store, "q1")
        await store.claim_activation_effect(
            _message("m0", activation="act-approval").model_copy(update={"place": _TEXT_PLACE}),
            match=None,
        )
        await store.claim_activation_effect(
            _effect("e0", activation="act-approval", capability=PLACED_CAPABILITY), match=None
        )

        assert await store.claim_ticket_message(_ticket_message("m1", "q1")) is (
            TicketClaim.CLAIMED
        )

    async def test_the_other_claims_keep_refusing_a_message_carrying_a_ticket(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §6:5: neither ``claim_activation_effect`` nor ``claim_ticket_call``
        claims a message carrying a ticket; nothing is written and the ticket stays held."""
        await _text_approved(store, "q1")

        with pytest.raises(PlanningError):
            await store.claim_activation_effect(_ticket_message("m1", "q1"), match=None)
        with pytest.raises(PlanningError):
            await store.claim_ticket_call(_ticket_message("m2", "q1"), match=None)

        assert await store.activation_effects(["act-approval"]) == ()
        assert (await _request_held(store, "q1")).ticket is TicketState.HELD

    async def test_a_requested_text_is_written_with_its_place_and_read_back(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §3:1, §6:7: the place rides with the request, through every read."""
        await _asked(store, _text_request("q1"))
        await store.record_approval_card("q1", _card("tok-1"))

        (held,) = await store.approval_requests(["q1"])
        (pending,) = await store.person_approval_requests(_PERSON, [ApprovalRequestState.PENDING])

        assert held.call.place == _TEXT_PLACE
        assert held == pending == await store.approval_request_by_token("tok-1")
        assert (await store.export()).approval_requests == (held,)

    async def test_a_requested_text_recording_no_place_is_not_written(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §3:3: a requested ``send_text`` carries its place; refused, writing
        nothing."""
        request = _text_request("q1", place=None)

        with pytest.raises(PlanningError):
            await store.write_approval_request(request, _asking(request), match=None)

        assert (await store.export()).approval_requests == ()
        assert await store.activation_effects(["act-ask"]) == ()

    async def test_two_requested_texts_are_the_same_only_into_the_same_place(
        self, store: PlanStore
    ) -> None:
        """ADR-0408 §3:4, ADR-0361 §2:8: the duplicate check compares the place too."""
        await _asked(store, _text_request("q1"))
        elsewhere = _text_request("q2", place="telegram:another")
        again = _text_request("q3")

        other_place = await store.write_approval_request(elsewhere, _asking(elsewhere), match=None)
        same_place = await store.write_approval_request(again, _asking(again), match=None)

        assert other_place.answer is ApprovalWriteAnswer.WRITTEN
        assert (same_place.answer, same_place.request) == (
            ApprovalWriteAnswer.ALREADY_WAITING,
            await _request_held(store, "q1"),
        )

    # --- a spawn under a ticket (ADR-0362 §3:1-§3:2) -------------------------------

    async def test_a_spawn_under_a_ticket_writes_its_task_and_spends_it_in_one_step(
        self, store: PlanStore
    ) -> None:
        """ADR-0362 §3:1: the task, its record carrying the key, and the ticket used by it."""
        await _spawn_approved(store, "q1")

        written = await _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q1"))

        assert written.answer is TaskWriteAnswer.WRITTEN, written
        assert written.task is not None
        assert written.task.parent == "act-approval"
        assert written.task.chain_length == 1
        assert await _held(store, "t1") == written.task
        (effect,) = await store.activation_effects(["act-approval"])
        assert (effect.id, effect.ticket, effect.outcome) == ("spawn-t1", "q1", None)
        held = await _request_held(store, "q1")
        assert (held.ticket, held.spent_by) == (TicketState.USED, "spawn-t1")

    async def test_a_second_run_of_a_spawns_ticket_is_refused_and_writes_nothing(
        self, store: PlanStore
    ) -> None:
        """ADR-0361 §5:5: the ticket runs its call once, by a spawn or by a claim."""
        await _spawn_approved(store, "q1")
        await _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q1"))

        again = await _write_under(
            store, "t2", _ticketed_spawn_effect("spawn-t2", "q1", activation="act-ask")
        )
        claimed = await store.claim_ticket_call(
            _ticketed_spawn_effect("spawn-t3", "q1"), match=None
        )

        assert again == ScheduledTaskWrite(
            answer=TaskWriteAnswer.TICKET_REFUSED, ticket=TicketClaim.USED
        )
        assert claimed is TicketClaim.USED
        assert await store.scheduled_tasks(["t2"]) == ()
        assert [one.id for one in await store.activation_effects(["act-approval"])] == ["spawn-t1"]
        assert [one.id for one in await store.activation_effects(["act-ask"])] == ["ask-q1"]
        assert (await _request_held(store, "q1")).spent_by == "spawn-t1"

    async def test_a_spawn_under_a_ticket_a_claim_spent_is_refused(self, store: PlanStore) -> None:
        """ADR-0361 §5:5: a key a record already carries refuses the spawn's write too."""
        await _spawn_approved(store, "q1")
        assert (
            await store.claim_ticket_call(_ticketed_spawn_effect("e1", "q1"), match=None)
            is TicketClaim.CLAIMED
        )

        refused = await _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q1"))

        assert refused.ticket is TicketClaim.USED
        assert await store.scheduled_tasks(["t1"]) == ()

    async def test_a_spawn_under_a_void_or_expired_ticket_writes_nothing(
        self, store: PlanStore
    ) -> None:
        """ADR-0361 §5:3, §5:7: void by the work ending, or past its request's expiry."""
        await _spawn_approved(store, "q-void")
        await store.void_approval_ticket("q-void")
        await _spawn_approved(store, "q-late")

        void = await _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q-void"))
        late = await _write_under(
            store, "t2", _ticketed_spawn_effect("spawn-t2", "q-late", at=_EXPIRY)
        )

        assert (void.answer, void.ticket) == (TaskWriteAnswer.TICKET_REFUSED, TicketClaim.VOID)
        assert (late.answer, late.ticket) == (
            TaskWriteAnswer.TICKET_REFUSED,
            TicketClaim.EXPIRED,
        )
        assert await store.scheduled_tasks(["t1", "t2"]) == ()
        assert await store.activation_effects(["act-approval"]) == ()
        assert (await _request_held(store, "q-late")).ticket is TicketState.HELD

    async def test_a_spawn_under_no_granted_ticket_writes_nothing(self, store: PlanStore) -> None:
        """ADR-0361 §5:9: a deny, a pending request and an unknown one grant none."""
        await _asked(store, _request("q-denied"))
        await store.answer_approval_request("q-denied", ApprovalRequestState.DENIED, _tap())
        await _asked(store, _request("q-pending", hotel="the Savoy"))

        answers = [
            await _write_under(store, f"t-{one}", _ticketed_spawn_effect(f"e-{one}", one))
            for one in ("q-denied", "q-pending", "q-unheld")
        ]

        assert [one.ticket for one in answers] == [TicketClaim.NOT_GRANTED] * 3
        assert (await store.export()).scheduled_tasks == ()
        assert await store.activation_effects(["act-approval"]) == ()

    async def test_a_spawn_refused_by_the_pending_limit_leaves_its_ticket_held(
        self, store: PlanStore
    ) -> None:
        """ADR-0362 §3:2: the limit holds in the same step, and a refusal spends nothing.

        Once the person's pending task is cancelled, the same ticket runs.
        """
        await _written(store, "t0", pending_limit=1)
        await _spawn_approved(store, "q1")

        refused = await _write_under(
            store, "t1", _ticketed_spawn_effect("spawn-t1", "q1"), pending_limit=1
        )

        assert (refused.answer, refused.reason) == (
            TaskWriteAnswer.REFUSED,
            TaskRefusal.PENDING_LIMIT,
        )
        assert await store.scheduled_tasks(["t1"]) == ()
        assert await store.activation_effects(["act-approval"]) == ()
        held = await _request_held(store, "q1")
        assert (held.ticket, held.spent_by) == (TicketState.HELD, None)

        await store.cancel_scheduled_task("t0")
        ran = await _write_under(
            store, "t1", _ticketed_spawn_effect("spawn-t1-again", "q1"), pending_limit=1
        )

        assert ran.answer is TaskWriteAnswer.WRITTEN
        assert (await _request_held(store, "q1")).spent_by == "spawn-t1-again"

    @pytest.mark.parametrize(
        ("spawn", "reason"),
        [
            ({"replaces": "t-unheld"}, TaskRefusal.UNKNOWN_TASK),
            ({"when": DueAfterTasks(tasks=("t-unheld",))}, TaskRefusal.INVALID_WAIT),
            ({"when": _DAILY, "first_due_at": _FIRST}, TaskRefusal.ASSISTANTS_RULE),
        ],
        ids=["replace", "wait", "rule"],
    )
    async def test_every_other_check_of_the_spawn_holds_under_a_ticket(
        self, store: PlanStore, spawn: dict[str, Any], reason: TaskRefusal
    ) -> None:
        """ADR-0362 §3:2: the replace, the wait and the rule's author, each spending nothing."""
        await _spawn_approved(store, "q1")

        refused = await _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q1"), **spawn)

        assert refused.reason is reason
        assert await store.scheduled_tasks(["t1"]) == ()
        assert (await _request_held(store, "q1")).ticket is TicketState.HELD

    async def test_the_backstop_reads_a_spawn_under_a_ticket_as_under_an_approval(
        self, store: PlanStore
    ) -> None:
        """ADR-0362 §3:1, ADR-0321 §6:2: a deliberate repeat passes an unknown outcome."""
        first = _spawn_effect("spawn-t0", activation="act-approval")
        await store.write_scheduled_task(
            _spawn("t0"), first, match=None, chain_limit=_CHAIN_LIMIT, pending_limit=_PENDING_LIMIT
        )
        await _spawn_approved(store, "q1")
        await _spawn_approved(store, "q2")
        same = {"values_digest": first.values_digest}

        refused = await _write_under(
            store,
            "t1",
            _ticketed_spawn_effect("spawn-t1", "q1").model_copy(update=same),
            match=("act-approval",),
        )
        repeated = await _write_under(
            store,
            "t2",
            _ticketed_spawn_effect("spawn-t2", "q2").model_copy(update=same),
            match=("act-approval",),
            deliberate_repeat=True,
        )

        assert refused == ScheduledTaskWrite(answer=TaskWriteAnswer.ALREADY_DONE)
        assert (await _request_held(store, "q1")).ticket is TicketState.HELD
        assert repeated.answer is TaskWriteAnswer.WRITTEN
        assert (await _request_held(store, "q2")).ticket is TicketState.USED

    async def test_two_spawns_racing_under_one_ticket_land_once(self, store: PlanStore) -> None:
        """ADR-0362 §3:1: the spend and the write are one step, so the second finds it used."""
        await _spawn_approved(store, "q1")

        answers = await asyncio.gather(
            _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q1")),
            _write_under(store, "t2", _ticketed_spawn_effect("spawn-t2", "q1")),
        )

        assert sorted(one.answer for one in answers) == sorted(
            [TaskWriteAnswer.WRITTEN, TaskWriteAnswer.TICKET_REFUSED]
        )
        assert len((await store.export()).scheduled_tasks) == 1
        assert len(await store.activation_effects(["act-approval"])) == 1

    async def test_a_stopped_activation_spawns_nothing_under_a_ticket(
        self, store: PlanStore
    ) -> None:
        """ADR-0297 §2: the stop refuses the spawn, and the ticket stays held."""
        await _spawn_approved(store, "q1")
        await store.record_stop("act-approval")

        with pytest.raises(ClaimStopped):
            await _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q1"))
        assert await store.scheduled_tasks(["t1"]) == ()
        assert (await _request_held(store, "q1")).ticket is TicketState.HELD

    async def test_a_spawn_runs_only_a_ticket_holding_a_spawn(self, store: PlanStore) -> None:
        """ADR-0361 §5:4: the record written under a ticket is a call to its capability."""
        await _approved(store, "q-stay")

        with pytest.raises(PlanningError):
            await _write_under(store, "t1", _ticketed_spawn_effect("spawn-t1", "q-stay"))
        assert await store.scheduled_tasks(["t1"]) == ()
        assert (await _request_held(store, "q-stay")).ticket is TicketState.HELD

    async def test_a_spawns_record_carrying_a_request_is_refused(self, store: PlanStore) -> None:
        """ADR-0361 §2:9: ``request_approval``'s record is written with its request alone."""
        with pytest.raises(PlanningError):
            await _write_under(
                store, "t1", _spawn_effect("spawn-t1").model_copy(update={"request": "q1"})
            )
        assert await store.scheduled_tasks(["t1"]) == ()
        assert await store.activation_effects(["act-1"]) == ()

    async def test_the_export_carries_the_requests_and_clear_erases_them(
        self, store: PlanStore
    ) -> None:
        """§8:2, ADR-0292 §3:11: in the order written, each counted once by clear."""
        await _asked(store, _request("q1"))
        await _approved(store, "q2")
        held = await store.approval_requests(["q1", "q2"])

        exported = await store.export()
        removed = await store.clear()

        assert exported.schema_version == 39
        assert exported.approval_requests == held
        # Two requests and their two effect records.
        assert removed == 4
        assert (await store.export()).approval_requests == ()
        assert await store.approval_request_by_token("tok") is None

    async def test_a_pins_request_keeps_its_recorded_wording_through_every_step(
        self, store: PlanStore
    ) -> None:
        """ADR-0338 §8:6, ADR-0361 §2:11: the wording is held as written, never re-read.

        A pin's request is written with the wording the asking round read, and every read
        of it returns that wording: by id, by person, by its card's token, after the tap,
        after its ticket is spent, and in the export, which ``clear`` then erases. An
        unpin's request with no wording, as one written before it was recorded, reads
        back with none.
        """
        pin = _worded_request("q-pin", "pin", "m:diet", wording="Robin is vegetarian.")
        unpin = _worded_request("q-unpin", "unpin", "m:sister", wording=None)
        written = await _asked(store, pin)
        await _asked(store, unpin)
        await store.record_approval_card("q-pin", _card("tok-pin", position=7))
        by_token = await store.approval_request_by_token("tok-pin")
        await store.answer_approval_request("q-pin", ApprovalRequestState.APPROVED, _tap())
        claimed = await store.claim_ticket_call(
            _spending_ticket("e-pin", "q-pin").model_copy(update={"capability": "pin"}),
            match=None,
        )
        (spent,) = await store.approval_requests(["q-pin"])
        by_person = await store.person_approval_requests(
            _PERSON, [ApprovalRequestState.APPROVED, ApprovalRequestState.PENDING]
        )
        exported = await store.export()

        assert claimed is TicketClaim.CLAIMED
        assert written.call.wording == "Robin is vegetarian."
        assert by_token is not None
        assert by_token.call.wording == "Robin is vegetarian."
        assert (spent.ticket, spent.call) == (TicketState.USED, pin.call)
        assert [(one.id, one.call.wording) for one in by_person] == [
            ("q-pin", "Robin is vegetarian."),
            ("q-unpin", None),
        ]
        assert exported.approval_requests == by_person
        assert "wording" not in exported.approval_requests[1].call.model_dump(mode="json")
        await store.clear()
        assert (await store.export()).approval_requests == ()

    async def test_a_pin_waiting_with_one_wording_is_the_same_call_with_another(
        self, store: PlanStore
    ) -> None:
        """§2:8: sameness is capability, values and binding, so the wording is no part.

        A second request for the same pin, its memory's wording read anew, writes nothing
        and finds the one waiting, which keeps the wording it was written with.
        """
        first = await _asked(
            store, _worded_request("q1", "pin", "m:diet", wording="Robin is vegetarian.")
        )
        again = _worded_request("q2", "pin", "m:diet", wording="Robin eats no meat.")

        answer = await store.write_approval_request(again, _asking(again), match=None)

        assert answer.answer is ApprovalWriteAnswer.ALREADY_WAITING
        assert answer.request == first
        (held,) = (await store.export()).approval_requests
        assert held.call.wording == "Robin is vegetarian."

    # --- ADR-0383 §3, ADR-0386 §5-§6: each effect's and observation's home ---------

    async def test_an_effect_keeps_the_home_it_was_claimed_with_on_every_read(
        self, store: PlanStore
    ) -> None:
        """ADR-0386 §5:1: given back by every read, and kept by a finish and a confirmation.

        A call claimed in the shared things, a message in the owner's domain and a call
        spending a part in the shared things each read back with the home they were
        claimed with, from the read by activation, the read by part and the export; and a
        finish and a place's confirmation change no home (ADR-0383 §4:6).
        """
        shared = RecordHome.shared()
        await store.claim_activation_effect(
            _effect("e1").model_copy(update={"score": home_stamps(shared)}), match=None
        )
        await store.claim_activation_effect(_message("m1"), match=None)
        spent = _spending("e2").model_copy(update={"score": home_stamps(shared)})
        await store.claim_activation_effect(spent, match=None)
        await store.finish_activation_effect("e1", ToolOutcome.SUCCEEDED)
        await store.confirm_message_effect("m1", delivered=True, position=4)

        by_activation = await store.activation_effects(["act-1", "act-2"])
        by_part = await store.part_effects([QuestionPart(round="q-round", part=1)])
        exported = await store.export()

        homes = {one.id: one.home for one in by_activation}
        assert homes == {"e1": shared, "m1": RecordHome.owners(), "e2": shared}
        assert [(one.id, one.home) for one in by_part] == [("e2", shared)]
        assert {one.id: one.home for one in exported.activation_effects} == homes

    async def test_a_spawns_and_a_requests_and_a_tickets_effect_keep_their_homes(
        self, store: PlanStore
    ) -> None:
        """ADR-0386 §5:1: the record each of the three other writing members takes whole."""
        shared = RecordHome.shared()
        written = await store.write_scheduled_task(
            _spawn("t1"),
            _spawn_effect("e-spawn").model_copy(update={"score": home_stamps(shared)}),
            match=None,
            chain_limit=_CHAIN_LIMIT,
            pending_limit=_PENDING_LIMIT,
        )
        assert written.answer is TaskWriteAnswer.WRITTEN, written
        request = _request("q1")
        asked = await store.write_approval_request(
            request, _asking(request).model_copy(update={"score": home_stamps(shared)}), match=None
        )
        assert asked.answer is ApprovalWriteAnswer.WRITTEN, asked
        await _approved(store, "q2")
        claimed = await store.claim_ticket_call(
            _spending_ticket("e-ticket", "q2").model_copy(update={"score": home_stamps(shared)}),
            match=None,
        )
        assert claimed is TicketClaim.CLAIMED

        homes = {one.id: one.home for one in (await store.export()).activation_effects}

        assert homes == {
            "e-spawn": shared,
            "ask-q1": shared,
            "ask-q2": RecordHome.owners(),
            "e-ticket": shared,
        }

    async def test_an_observation_keeps_the_home_it_was_written_with(
        self, store: PlanStore
    ) -> None:
        """ADR-0386 §5:2: given back by the read, the write's answer and the export."""
        shared = RecordHome.shared()
        first = await store.write_observation(
            _observation(state=ObservationState.WAITING).model_copy(
                update={"score": home_stamps(shared)}
            ),
            expected_revision=0,
        )
        again = await store.write_observation(
            _observation().model_copy(update={"score": home_stamps(shared)}),
            expected_revision=first.revision,
        )
        other = await store.write_observation(_observation("activation:act-2"), expected_revision=0)

        read = await store.observations(["activation:act-1", "activation:act-2"])

        assert (first.home, again.home, other.home) == (shared, shared, RecordHome.owners())
        assert [(one.episode, one.home) for one in read] == [
            ("activation:act-1", shared),
            ("activation:act-2", RecordHome.owners()),
        ]
        assert (await store.export()).observations == read

    @pytest.mark.parametrize("score", _REFUSED_SCORES, ids=_REFUSED_IDS)
    async def test_every_member_that_writes_an_effect_refuses_a_score_no_write_may_carry(
        self, store: PlanStore, score: Score
    ) -> None:
        """ADR-0417 §10:2, ADR-0386 §6: ``PlanningError``, and nothing written.

        Each of the four members that write an effect record refuses it, as a claim of
        a held id is refused (ADR-0306 §6:2): no effect, task or request is written, and
        the ticket a refused call would spend stays held.
        """
        await _approved(store, "q-held")
        before = await store.export()
        request = _request("q-new")

        with pytest.raises(PlanningError):
            await store.claim_activation_effect(
                _effect("e1").model_copy(update={"score": score}), match=None
            )
        with pytest.raises(PlanningError):
            await store.write_scheduled_task(
                _spawn("t1"),
                _spawn_effect("e-spawn").model_copy(update={"score": score}),
                match=None,
                chain_limit=_CHAIN_LIMIT,
                pending_limit=_PENDING_LIMIT,
            )
        with pytest.raises(PlanningError):
            await store.write_approval_request(
                request, _asking(request).model_copy(update={"score": score}), match=None
            )
        with pytest.raises(PlanningError):
            await store.claim_ticket_call(
                _spending_ticket("e-ticket", "q-held").model_copy(update={"score": score}),
                match=None,
            )

        after = await store.export()
        assert after.model_copy(update={"exported_at": before.exported_at}) == before
        assert (await _request_held(store, "q-held")).ticket is TicketState.HELD

    async def test_a_score_no_write_may_carry_is_refused_before_the_stop_is_read(
        self, store: PlanStore
    ) -> None:
        """ADR-0417 §10:2, ADR-0386 §6: the refusal comes first, before the stop is read."""
        await store.record_stop("act-1")

        with pytest.raises(PlanningError) as refused:
            await store.claim_activation_effect(
                _effect("e1").model_copy(update={"score": _REFUSED_SCORES[0]}),
                match=None,
            )

        assert not isinstance(refused.value, ClaimStopped)
        assert await store.activation_effects(["act-1"]) == ()

    @pytest.mark.parametrize(
        ("first", "then"),
        [
            (RecordHome.owners(), RecordHome.shared()),
            (RecordHome.shared(), RecordHome.owners()),
        ],
        ids=["the-owners-to-the-shared-things", "the-shared-things-to-the-owners"],
    )
    async def test_write_observation_refuses_to_change_a_held_records_home(
        self, store: PlanStore, first: RecordHome, then: RecordHome
    ) -> None:
        """ADR-0383 §4:6: no write changes a record's home, so a rewrite naming another,
        even one a write may carry, is refused with nothing written and no revision spent."""
        held = await store.write_observation(
            _observation(state=ObservationState.WAITING).model_copy(
                update={"score": home_stamps(first)}
            ),
            expected_revision=0,
        )

        with pytest.raises(PlanningError):
            await store.write_observation(
                _observation().model_copy(update={"score": home_stamps(then)}),
                expected_revision=held.revision,
            )
        again = await store.write_observation(_observation("activation:act-2"), expected_revision=0)

        assert await store.observations(["activation:act-1"]) == (held,)
        assert again.revision == held.revision + 1
        kept = await store.write_observation(
            _observation().model_copy(update={"score": home_stamps(first)}),
            expected_revision=held.revision,
        )
        assert kept.home == first

    @pytest.mark.parametrize("score", _REFUSED_SCORES, ids=_REFUSED_IDS)
    async def test_write_observation_refuses_a_score_no_write_may_carry(
        self, store: PlanStore, score: Score
    ) -> None:
        """ADR-0417 §10:2, ADR-0386 §6: ``PlanningError``, and nothing written."""
        with pytest.raises(PlanningError):
            await store.write_observation(
                _observation().model_copy(update={"score": score}), expected_revision=0
            )
        held = await store.write_observation(_observation("activation:act-2"), expected_revision=0)

        assert await store.observations(["activation:act-1"]) == ()
        assert (await store.export()).observations == (held,)
        assert await store.observer_calls_since(_WHEN) == held.call_count()

    # --- cancellation (ADR-0060) -------------------------------------------

    #: Whether this implementation acquires nothing whose safety outlives the
    #: coroutine — no connection, lock, spawned task, file handle or transaction
    #: that a ``CancelledError`` could unwind past. ``core.protocols``' clause is
    #: then vacuously satisfied and there is nothing for the case below to
    #: observe. Left ``False``, the suite requires the implementation to prove the
    #: invariant by overriding :meth:`store_suspended_mid_write` — so a new
    #: durable backend that reintroduces ADR-0054's bug fails here rather than
    #: passing a suite that never looked. Opting out is a visible declaration in
    #: the subclass.
    acquires_no_shared_resource: bool = False

    def store_suspended_mid_write(
        self,
    ) -> AbstractAsyncContextManager[SuspendedMidWrite[PlanStore]]:
        """Supply a store whose named locked operation can be stopped *inside* its resource.

        Override unless :attr:`acquires_no_shared_resource` is set. The suite
        cancels the call while it is suspended and then watches what a second
        caller can reach, which is the only way to tell the fixed code from the
        broken code: pre-ADR-0054 the store raised ``CancelledError`` correctly
        and released the connection anyway, so a case that asserts only
        propagation certifies the bug (ADR-0060 §3).

        The returned :class:`SuspendedMidWrite` carries the store, its
        :class:`ResourceLog`, and an ``arm(operation)`` lever the case calls —
        *after* its preconditions — to hold the next entry into that operation
        (#370, #397). Every distinct ``async with self._lock`` site is a separate
        place the same regression can reappear — the locked *reads* included, since
        ADR-0060 §3 binds any method that acquires the resource — so the case is run
        against each; ``arm``
        is where the implementation says how it stops a given one — a worker
        thread parked mid-SQL, a fake's single modelled resource. Returned as a
        context manager so the subject is disposed of the way that implementation
        needs.

        The :class:`ResourceLog` records each call's time *inside* the resource,
        and the case reads it once the scenario is over. It is not redundant with
        the blocked-caller check below: that one is decisive only where queueing
        is loop-bound (a fake on an ``asyncio.Lock``), while a store whose work
        runs on an executor can leave a second call pending for reasons that have
        nothing to do with the resource. The log settles that case directly.
        """
        raise NotImplementedError

    @pytest.mark.parametrize("make_op", _CANCELLATION_OPS, ids=lambda op: op().name)
    async def test_a_cancelled_operation_holds_its_resource_until_the_work_finishes(
        self, make_op: Callable[[], _CancellationOp]
    ) -> None:
        """``core.protocols``' cancellation clause, on every locked operation (ADR-0060).

        A cancelled call must not hand the resource to the next caller while the
        work it started is still using it. The second call is what makes this a
        test of the invariant rather than of propagation: a single cancelled call
        in isolation looks identical either way. Run once per locked operation, so
        a regression reintroduced at any one lock site — not just the first —
        is caught.

        **Named for an operation, not a write.** ADR-0060 §3 binds any method that
        acquires the resource; the writes were covered first (#370) and the locked
        reads are the same invariant on the other half of the surface (#397). A read
        that released the connection under cancellation while its worker still held
        it is the identical ADR-0054 hazard, and no write case can see it.

        The first call's *effect* is deliberately not asserted here (the op's
        ``verify`` pins only what a caller may rely on). The clause's third
        paragraph makes it indeterminate to the caller — under ADR-0054's shield a
        cancelled write that reached ``COMMIT`` is durably written — so the two
        calls are independent subjects and what is pinned is that the second is
        whole and the store still serves reads.
        """
        if self.acquires_no_shared_resource:
            pytest.skip("implementation acquires nothing whose safety outlives the coroutine")

        op = make_op()
        async with self.store_suspended_mid_write() as harness:
            store = harness.store
            await op.prepare(store)
            # Arm *after* the preconditions, so a fake arming its one resource
            # suspends the operation under test rather than a setup write.
            suspended = harness.arm(op.name)
            visited_before = harness.log.visits

            first = asyncio.ensure_future(op.first(store))
            second: asyncio.Task[object] | None = None
            try:
                await suspended.reached()
                first.cancel()
                await settle()

                second = asyncio.ensure_future(op.second(store))
                await settle()
                assert not second.done(), _RELEASED_EARLY

                # Again, because deferring one cancellation is not the contract:
                # a second delivered while the deferred wait runs must not escape
                # and unwind out of the resource either (ADR-0054's helper loops
                # on `while not done.is_set()` for exactly this).
                first.cancel()
                await settle()
                assert not second.done(), _RELEASED_EARLY
            finally:
                suspended.release()

            with pytest.raises(asyncio.CancelledError):
                await first
            assert second is not None
            await second

            # Decisive where the blocked-caller check above is not: the two calls
            # were never inside the resource at the same time. A delta, because a
            # fake's preconditions pass through the same logged resource.
            assert not harness.log.overlapped, _RELEASED_EARLY
            assert harness.log.visits - visited_before == 2, (
                "both calls should have reached the resource by now"
            )

            await op.verify(store)

    # --- a store bound to a sight (ADR-0383 §7, §8, §9:3, §11) ---------------------

    @pytest.fixture
    def sight_store_factory(self) -> Callable[[SightMode], PlanStore]:
        """Override in a subclass: a fresh, empty store in a mode, on a fixed clock.

        Each call is a new store of its own; two stores given one history hold the same
        records, revisions and orders. Its bindings withhold or count as the mode says
        (ADR-0383 §7:10).
        """
        raise NotImplementedError

    @pytest.fixture
    def remove_records(self) -> Callable[[PlanStore, PlanRemoval], None]:
        """Override in a subclass: remove records whole from a store the factory built.

        **A test-only door**, which the Protocol has none of: the effect records,
        observation records, tasks and requests named go, and every stop record with
        them, since no sight holds one (ADR-0383 §3:3); nothing else moves, the revision
        issuer and every order the rest carry included, so the store left is *the same
        store holding only* the rest (§9:3).
        """
        raise NotImplementedError

    @pytest.mark.parametrize("sight_name", list(SIGHTS))
    async def test_a_bound_store_answers_as_the_same_store_holding_only_what_its_sight_sees(
        self,
        sight_store_factory: Callable[[SightMode], PlanStore],
        remove_records: Callable[[PlanStore, PlanRemoval], None],
        sight_name: str,
    ) -> None:
        """§9:3's shared obligation, for every read member but the store-wide count.

        Two stores take one history, which holds an effect and an approval request of
        the sight's own activation in a home the sight does not see (§7:4); from the
        second every record the sight does not see is removed, and every stop record
        (§3:3). The first, bound to the sight and withholding, answers every call in the
        battery as the second does: the same records in the same order, lineages, what
        is below, what is due and when next, the export, and "not found".
        ``observer_calls_since`` counts writes, not records, and answers alike bound or
        not (§8:5): its own case is below.
        """
        sight = SIGHTS[sight_name]
        bound_store = sight_store_factory(SightMode.WITHHOLD)
        holding_only = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(bound_store)
        await _sight_history(holding_only)
        remove_records(holding_only, _not_seen(await holding_only.export(), sight))
        await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())

    async def test_the_sights_hold_what_six_and_seven_four_say(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """The obligation above has something to bite on: each sight's held records.

        A work's sight also holds its own activation's effect records and the approval
        requests it asked, whatever their homes (§7:4), and no task it spawned; a task's
        and a request's home is its person's domain (§3); no sight holds a stop record
        (§3:3).
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(store)
        whole = await store.export()
        assert whole.stopped_activations
        effects = _by_home(
            whole.activation_effects, lambda one: one.home, lambda one: one.activation_id
        )
        observed = _by_home(whole.observations, lambda one: one.home, lambda _one: None)
        tasks = _by_home(
            whole.scheduled_tasks, lambda one: RecordHome.person(one.person), lambda _one: None
        )
        requests = _by_home(
            whole.approval_requests,
            lambda one: RecordHome.person(one.person),
            lambda one: one.activation_id,
        )
        # §7:4 is reached: an own effect in the owner's domain, and an own request in
        # a domain no sight here sees.
        assert {"e-own-owner", "ask-r-bob-own"} <= effects.own
        assert "r-bob-own" in requests.own
        assert "r-bob-own" not in requests.owners
        assert tasks.other
        assert requests.other

        expected = {
            "owners-work": (
                effects.owners | effects.shared,
                observed.owners | observed.shared,
                tasks.owners,
                requests.owners | requests.own,
            ),
            "unidentified-senders-work": (effects.own, set(), set(), requests.own),
            "work-for-no-one": (
                effects.shared | effects.own,
                observed.shared,
                set(),
                requests.own,
            ),
            "producer-with-no-facts": (set(), set(), set(), set()),
            "run-over-the-shared-things": (effects.shared, observed.shared, set(), set()),
            "run-over-the-owners-domain": (
                effects.owners,
                observed.owners,
                tasks.owners,
                requests.owners,
            ),
        }
        for name, sight in SIGHTS.items():
            held = await store.bound(sight).export()
            assert held.stopped_activations == (), name
            assert (
                {one.id for one in held.activation_effects},
                {one.episode for one in held.observations},
                {one.id for one in held.scheduled_tasks},
                {one.id for one in held.approval_requests},
            ) == expected[name], name
            assert await store.bound(sight).stopped_activations(["act-stopped", "act-b"]) == ()

    async def test_a_record_scored_anyone_in_another_home_is_not_seen_by_a_no_one_bound(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """ADR-0393 §6:3: a plan store's record is seen by its home alone, whatever its score.

        An effect of the owner's, scored anyone and not the sight's own activation's, is
        withheld from a work for no one, which sees the shared things by home; the unbound
        store holds it with that score.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        effect = _effect("e-anyone", activation="act-o").model_copy(
            update={"score": placed_home_stamps(RecordHome.owners(), Placement())}
        )
        assert await store.claim_activation_effect(effect, match=None) is (
            ActivationEffectClaim.CLAIMED
        )
        [held] = (await store.export()).activation_effects
        assert held.placement.reach.is_anyone
        bound = await store.bound(SIGHTS["work-for-no-one"]).export()
        assert bound.activation_effects == ()

    async def test_a_work_with_no_facts_holds_its_own_records_and_nothing_else(
        self,
        sight_store_factory: Callable[[SightMode], PlanStore],
        remove_records: Callable[[PlanStore, PlanRemoval], None],
    ) -> None:
        """ADR-0388 §5:1, §5:3: a work's sight of an anyone bound alone and its activation.

        Withholding, it holds its own activation's effect records and the approval
        requests it asked, whatever their homes, and nothing else: no observation, no
        task and no stop record, as an unidentified sender's work holds (ADR-0383 §7:4);
        and it answers every call in the battery as the same store holding only those
        (§9:3).
        """
        sight = Sight.of_work(None, (), activation=OWN_ACTIVATION)
        bound_store = sight_store_factory(SightMode.WITHHOLD)
        holding_only = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(bound_store)
        await _sight_history(holding_only)
        whole = await bound_store.export()
        effects = _by_home(
            whole.activation_effects, lambda one: one.home, lambda one: one.activation_id
        )
        requests = _by_home(
            whole.approval_requests,
            lambda one: RecordHome.person(one.person),
            lambda one: one.activation_id,
        )
        assert effects.own
        assert requests.own
        held = await bound_store.bound(sight).export()
        assert held.stopped_activations == ()
        assert {one.id for one in held.activation_effects} == effects.own
        assert {one.id for one in held.approval_requests} == requests.own
        assert held.observations == ()
        assert held.scheduled_tasks == ()
        assert held == await bound_store.bound(SIGHTS["unidentified-senders-work"]).export()
        remove_records(holding_only, _not_seen(await holding_only.export(), sight))
        await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())

    async def test_a_write_naming_a_record_a_bound_store_does_not_hold_is_as_for_one_never_written(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§7:5, §8:2, §4:8: each answers as for a record never written, writing nothing.

        Bound to the shared things, which hold no task and no request, a write naming the
        owner's effect, observation, task or request, or a ticket of the owner's, is
        refused as one naming a record never written, and the store is as it was.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(store)
        bound = store.bound(SIGHTS["run-over-the-shared-things"])
        before = await store.export()

        with pytest.raises(PlanningError):
            await bound.finish_activation_effect("e-part-owner", ToolOutcome.SUCCEEDED)
        with pytest.raises(PlanningError):
            await bound.confirm_message_effect("m-own", delivered=False)
        with pytest.raises(PlanningError):
            await bound.write_observation(_observation("activation:act-o"), expected_revision=0)
        with pytest.raises(PlanningError):
            await bound.write_observation(
                _observation("activation:act-o"),
                expected_revision=_observation_revision(before, "activation:act-o"),
            )
        cancelled = await bound.cancel_scheduled_task("t-owner-2")
        assert cancelled.reason is TaskRefusal.UNKNOWN_TASK
        assert await bound.mark_occurrence_pushed("t-owner-2", 1, "act-new") is (
            OccurrencePush.NOT_PENDING
        )
        assert await bound.remove_scheduled_task("t-owner-1") is False
        with pytest.raises(PlanningError):
            await bound.settle_occurrence("act-t3", OccurrenceState.DONE)
        assert await bound.stop_pushed_activation("act-t3") is False
        replaced = await _write(bound, "t-replacing", spawner="act-o", replaces="t-owner-2")
        assert replaced.reason is TaskRefusal.UNKNOWN_TASK
        waiting = await _write(
            bound, "t-waiting", spawner="act-o", when=DueAfterTasks(tasks=("t-owner-2",))
        )
        assert waiting.reason is TaskRefusal.INVALID_WAIT
        for step in (
            bound.record_approval_card("r-owner", _card("tok-new")),
            bound.answer_approval_request("r-owner-own", ApprovalRequestState.DENIED, _tap()),
            bound.expire_approval_request("r-owner-own", _EXPIRY),
            bound.void_approval_ticket("r-owner"),
            bound.mark_approval_outcome_pushed("r-owner", "act-new"),
        ):
            with pytest.raises(PlanningError):
                await step
        assert await bound.claim_ticket_call(
            _spending_ticket("e-ticket", "r-owner"), match=None
        ) is (TicketClaim.NOT_GRANTED)

        assert await store.export() == before
        assert await store.stopped_activations(["act-t3"]) == ()

    async def test_a_bound_store_claims_a_text_under_a_ticket_as_it_claims_a_call(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """ADR-0408 §6:6, ADR-0383 §7:4, §7:11: as ``claim_ticket_call`` is answered.

        A binding that holds no request answers ``not_granted`` and writes nothing; the
        stop and a held id are read over every record, whatever the binding holds; and a
        work's binding claims under the ticket of a request it asked, the record it
        writes held by its own activation, whatever its home.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(store)
        await _asked(
            store, _text_request("r-text-owner").model_copy(update={"activation_id": "act-o"})
        )
        await store.answer_approval_request("r-text-owner", ApprovalRequestState.APPROVED, _tap())
        await _asked(
            store,
            _text_request("r-text-own", words="From the work.").model_copy(
                update={"activation_id": OWN_ACTIVATION}
            ),
        )
        await store.answer_approval_request("r-text-own", ApprovalRequestState.APPROVED, _tap())
        shared = store.bound(SIGHTS["run-over-the-shared-things"])
        nothing = store.bound(SIGHTS["producer-with-no-facts"])
        own = store.bound(SIGHTS["unidentified-senders-work"])
        before = await store.export()

        assert await shared.claim_ticket_message(
            _ticket_message("m-unheld", "r-text-owner", activation="act-x")
        ) is (TicketClaim.NOT_GRANTED)
        with pytest.raises(ClaimStopped):
            await nothing.claim_ticket_message(
                _ticket_message("m-stopped", "r-text-own", activation="act-stopped")
            )
        with pytest.raises(PlanningError):
            await nothing.claim_ticket_message(
                _ticket_message("e-owner", "r-text-own", activation="act-x")
            )
        assert await store.export() == before

        claimed = await own.claim_ticket_message(
            _ticket_message("m-own-text", "r-text-own", activation=OWN_ACTIVATION)
        )

        assert claimed is TicketClaim.CLAIMED
        assert "m-own-text" in {one.id for one in await own.activation_effects([OWN_ACTIVATION])}
        held = await _request_held(store, "r-text-own")
        assert (held.ticket, held.spent_by) == (TicketState.USED, "m-own-text")

    async def test_a_writes_own_checks_read_every_record_the_store_holds(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§7:11: the stop, an id or a key already taken, and a revision, over every record.

        Through a binding that holds none of the records each check finds, the check
        answers as the unbound store's does: a stop record refuses a claim, an id taken
        refuses a write, a spent part and a carried token, an occupied push and a held
        observation refuse theirs. None of these is a record the binding gives back.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(store)
        nothing = store.bound(SIGHTS["producer-with-no-facts"])
        owners = store.bound(SIGHTS["run-over-the-owners-domain"])
        own = store.bound(SIGHTS["unidentified-senders-work"])
        before = await store.export()

        with pytest.raises(ClaimStopped):
            await nothing.claim_activation_effect(
                _effect("e-after-stop", activation="act-stopped"), match=None
            )
        with pytest.raises(PlanningError):
            await nothing.claim_activation_effect(_effect("e-owner", activation="x"), match=None)
        assert await nothing.claim_activation_effect(
            _spending("e-spends-again", activation="x", part=QuestionPart(round="q", part=1)),
            match=None,
        ) is (ActivationEffectClaim.ALREADY_USED)
        with pytest.raises(PlanningError):
            await _write(nothing, "t-bob-1", spawner="x")
        with pytest.raises(PlanningError):
            await nothing.write_approval_request(
                _request("r-bob", activation="x", hotel="anywhere"),
                _asking(_request("r-bob", activation="x"), effect_id="ask-again"),
                match=None,
            )
        with pytest.raises(PlanningError):
            await nothing.write_observation(_observation("activation:act-s"), expected_revision=0)
        with pytest.raises(PlanningError):
            await own.record_approval_card("r-owner-own", _card("tok-bob"))
        with pytest.raises(PlanningError):
            await owners.mark_occurrence_pushed("t-owner-2", 1, "act-tb")
        with pytest.raises(PlanningError):
            await owners.mark_approval_outcome_pushed("r-owner", "act-push")

        assert await store.export() == before

    async def test_a_write_through_a_binding_mints_in_its_own_home_and_reads_through_both(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§4, §7:1, §7:5: a binding is over the store's own records, not a copy.

        A write through a binding carries its own home whether or not the sight sees it;
        the binding then holds it only where the sight does. A write through the unbound
        store after binding is read through the binding, and the revision a binding's
        write is stamped with is the store's next (§8:5).
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        shared = store.bound(SIGHTS["run-over-the-shared-things"])
        assert (
            await shared.claim_activation_effect(_effect("e-minted", activation="a"), match=None)
            is ActivationEffectClaim.CLAIMED
        )
        assert await shared.activation_effects(["a"]) == ()
        assert [one.id for one in await store.activation_effects(["a"])] == ["e-minted"]
        first = await store.write_observation(
            _observation("activation:o").model_copy(
                update={"score": home_stamps(RecordHome.shared())}
            ),
            expected_revision=0,
        )
        assert await shared.observations(["activation:o"]) == (first,)
        second = await shared.write_observation(
            _observation("activation:p").model_copy(
                update={"score": home_stamps(RecordHome.shared())}
            ),
            expected_revision=0,
        )
        assert second.revision > first.revision
        assert await store.observations(["activation:p"]) == (second,)

    async def test_a_bound_stores_clear_and_export_reach_only_what_it_holds(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§7:2, §3:3: ``clear`` removes and counts the records it holds, and no stop record.

        The rest stand, the stop records among them, and the revision issuer is kept.
        """
        store = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(store)
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        held = await bound.export()
        before = await store.export()
        removed = await bound.clear()
        assert removed == (
            len(held.activation_effects)
            + len(held.observations)
            + len(held.scheduled_tasks)
            + len(held.approval_requests)
        )
        after = await store.export()
        assert after.stopped_activations == before.stopped_activations
        assert {one.id for one in after.activation_effects} == {
            one.id for one in before.activation_effects
        } - {one.id for one in held.activation_effects}
        assert {one.id for one in after.scheduled_tasks} == {"t-bob-1", "t-bob-2"}
        assert {one.id for one in after.approval_requests} == {"r-bob", "r-bob-own"}
        assert await bound.export() == held.model_copy(
            update={
                "activation_effects": (),
                "observations": (),
                "scheduled_tasks": (),
                "approval_requests": (),
            }
        )

    async def test_the_observers_count_of_calls_answers_alike_bound_or_not(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§8:5: ``observer_calls_since`` counts writes store-wide, whatever the sight."""
        store = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(store)
        since = _WHEN - timedelta(days=1)
        everything = await store.observer_calls_since(since)
        assert everything > 0
        for name, sight in SIGHTS.items():
            assert await store.bound(sight).observer_calls_since(since) == everything, name

    async def test_a_store_bound_in_the_counting_mode_answers_as_unbound_and_counts(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§7:10, §11:1 to §11:3: counting changes no answer and writes one event a read.

        Every call in the battery answers through a counting binding as the unbound store
        does, the stop records included, and no write is refused for the sight. A read's
        event carries the store, the member, how many records it gave back, how many the
        sight would have withheld by reason, a stop record as one with no home, and the
        reader and bounds as codes, and nothing else: no id, no text.
        """
        store = sight_store_factory(SightMode.COUNT)
        await _sight_history(store)
        sight = SIGHTS["unidentified-senders-work"]
        await assert_answers_alike(store.bound(sight), store, _sight_battery())
        with structlog.testing.capture_logs() as events:
            stopped = await store.bound(sight).stopped_activations(["act-stopped", "act-b", "x"])
            tasks = await store.bound(sight).scheduled_tasks(_TASK_IDS)
        assert stopped == ("act-stopped", "act-b")
        counted = [event for event in events if event["event"] == "sight_counted"]
        assert counted == [
            {
                "event": "sight_counted",
                "log_level": "info",
                "store": "plans",
                "member": "stopped_activations",
                "given": 2,
                "other_home": 0,
                "no_home": 2,
                "sees_nothing": 0,
                "reader": "work",
                "bounds": ["anyone", "person_owner"],
            },
            {
                "event": "sight_counted",
                "log_level": "info",
                "store": "plans",
                "member": "scheduled_tasks",
                "given": len(tasks),
                "other_home": sum(one.person == _BOB for one in tasks),
                "no_home": 0,
                "sees_nothing": sum(one.person == OWNER_PERSON_ID for one in tasks),
                "reader": "work",
                "bounds": ["anyone", "person_owner"],
            },
        ]
        bound = store.bound(SIGHTS["producer-with-no-facts"])
        await bound.finish_activation_effect("e-part-owner", ToolOutcome.SUCCEEDED)
        assert (await bound.cancel_scheduled_task("t-owner-2")).task is not None

    async def test_every_read_member_writes_one_count_event_when_counting(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§11:1: one event for each read, named by its member; the writes write none.

        The owner's domain's run withholds bob's tasks and requests, as another home, and
        the stop records, as records with no home; the count of the observer's calls
        counts no record.
        """
        store = sight_store_factory(SightMode.COUNT)
        await _sight_history(store)
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        everything = await store.export()
        bobs = sum(one.person == _BOB for one in everything.scheduled_tasks) + sum(
            one.person == _BOB for one in everything.approval_requests
        )
        reads: list[tuple[str, Callable[[PlanStore], Awaitable[object]]]] = [
            ("activation_effects", _on("activation_effects", ["act-o", "x"])),
            ("activation_effects", _on("activation_effects", [])),
            ("part_effects", _on("part_effects", [QuestionPart(round="q", part=1)])),
            ("place_messages", _place_messages(_TEXT_PLACE, 10)),
            ("observations", _on("observations", ["activation:act-o"])),
            ("observer_calls_since", _on("observer_calls_since", _WHEN)),
            ("scheduled_tasks", _on("scheduled_tasks", _TASK_IDS)),
            ("person_scheduled_tasks", _on("person_scheduled_tasks", _BOB, list(OccurrenceState))),
            ("spawned_tasks", _on("spawned_tasks", ["act-tb"])),
            ("scheduled_lineage", _on("scheduled_lineage", "act-tb")),
            ("live_below", _on("live_below", "t-bob-1")),
            ("due_occurrences", _on("due_occurrences", _WHEN + timedelta(days=10))),
            ("stopped_activations", _on("stopped_activations", ["act-stopped"])),
            ("approval_requests", _on("approval_requests", _REQUEST_IDS)),
            (
                "person_approval_requests",
                _on("person_approval_requests", _BOB, list(ApprovalRequestState)),
            ),
            ("approval_request_by_token", _on("approval_request_by_token", "tok-bob")),
            ("due_approval_outcomes", _on("due_approval_outcomes", _EXPIRY + _DAY)),
            ("pushed_approval_outcomes", _on("pushed_approval_outcomes")),
            ("export", _on("export")),
        ]
        withheld = 0
        for member, call in reads:
            with structlog.testing.capture_logs() as events:
                await call(bound)
            counted = [event for event in events if event["event"] == "sight_counted"]
            assert [event["member"] for event in counted] == [member], member
            assert counted[0]["bounds"] == ["domain", "person_owner"]
            withheld += counted[0]["other_home"] + counted[0]["no_home"]
        assert withheld > bobs
        with structlog.testing.capture_logs() as events:
            await bound.record_stop("act-later")
            await bound.finish_activation_effect("e-part-owner", ToolOutcome.SUCCEEDED)
            await bound.cancel_scheduled_task("t-owner-2")
            await bound.void_approval_ticket("r-owner")
        assert not [event for event in events if event["event"] == "sight_counted"]

    async def test_a_store_bound_twice_is_bound_to_the_meet_of_the_two_sights(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """§6:6, §7:1: binding again never widens; two sights that do not meet are refused."""
        store = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(store)
        owners = SIGHTS["owners-work"]
        narrowed = store.bound(owners).bound(SIGHTS["unidentified-senders-work"])
        alone = store.bound(SIGHTS["unidentified-senders-work"])
        assert await narrowed.export() == await alone.export()
        with pytest.raises(ValueError, match="meet"):
            store.bound(owners).bound(SIGHTS["run-over-the-shared-things"])

    # --- a store bound to the owner's sight (ADR-0385 §3:3 to §3:5) ----------------

    @pytest.mark.parametrize("mode", list(SightMode))
    @pytest.mark.parametrize("act", list(_OWNERS_ACTS))
    async def test_the_owners_sight_is_withheld_for_in_either_mode_and_counts_nothing(
        self,
        sight_store_factory: Callable[[SightMode], PlanStore],
        remove_records: Callable[[PlanStore, PlanRemoval], None],
        act: str,
        mode: SightMode,
    ) -> None:
        """ADR-0385 §3:5: bound to the owner's sight, a store withholds in either mode.

        §9:3's obligation, with the bound store built in ``mode``: it answers every call
        in the battery as the same store holding only what the owner's sight sees, in
        the counting build too, and writes no ``sight_counted`` event (ADR-0383 §11:1).
        """
        sight = _OWNERS_ACTS[act]
        bound_store = sight_store_factory(mode)
        holding_only = sight_store_factory(SightMode.WITHHOLD)
        await _sight_history(bound_store)
        await _sight_history(holding_only)
        remove_records(holding_only, _not_seen(await holding_only.export(), sight))
        with structlog.testing.capture_logs() as events:
            await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())
        assert not [event for event in events if event["event"] == "sight_counted"]

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_holds_the_domain_it_names_and_from_none_both(
        self, sight_store_factory: Callable[[SightMode], PlanStore], mode: SightMode
    ) -> None:
        """ADR-0385 §3:3, §3:4: from none both homes; from a domain that domain alone.

        The owner's act carries no activation, so nothing is its own (ADR-0383 §7:4):
        the effect and the request of the activation the work sights call their own are
        held by their homes alone, and another person's task and request by none. No
        stop record is held (ADR-0383 §3:3).
        """
        store = sight_store_factory(mode)
        await _sight_history(store)
        whole = await store.export()
        effects = _by_home(
            whole.activation_effects, lambda one: one.home, lambda one: one.activation_id
        )
        observed = _by_home(whole.observations, lambda one: one.home, lambda _one: None)
        tasks = _by_home(
            whole.scheduled_tasks, lambda one: RecordHome.person(one.person), lambda _one: None
        )
        requests = _by_home(
            whole.approval_requests,
            lambda one: RecordHome.person(one.person),
            lambda one: one.activation_id,
        )
        assert "r-bob-own" in requests.own
        assert tasks.other
        expected = {
            "from-none": (
                effects.owners | effects.shared,
                observed.owners | observed.shared,
                tasks.owners,
                requests.owners,
            ),
            "from-the-owners-domain": (
                effects.owners,
                observed.owners,
                tasks.owners,
                requests.owners,
            ),
            "from-the-shared-things": (effects.shared, observed.shared, set(), set()),
        }
        for name, sight in _OWNERS_ACTS.items():
            held = await store.bound(sight).export()
            assert held.stopped_activations == (), name
            assert (
                {one.id for one in held.activation_effects},
                {one.episode for one in held.observations},
                {one.id for one in held.scheduled_tasks},
                {one.id for one in held.approval_requests},
            ) == expected[name], name

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_refuses_a_write_naming_a_record_it_does_not_see(
        self, sight_store_factory: Callable[[SightMode], PlanStore], mode: SightMode
    ) -> None:
        """ADR-0383 §7:5, §8:2 for the owner's sight, in either mode.

        From the shared things, a write naming the owner's effect, task or request is
        refused as one naming a record never written; from none, so is one naming
        another person's task. Nothing is written.
        """
        store = sight_store_factory(mode)
        await _sight_history(store)
        before = await store.export()
        shared = store.bound(_OWNERS_ACTS["from-the-shared-things"])
        with pytest.raises(PlanningError):
            await shared.finish_activation_effect("e-part-owner", ToolOutcome.SUCCEEDED)
        cancelled = await shared.cancel_scheduled_task("t-owner-2")
        assert cancelled.reason is TaskRefusal.UNKNOWN_TASK
        assert await shared.remove_scheduled_task("t-owner-1") is False
        with pytest.raises(PlanningError):
            await shared.void_approval_ticket("r-owner")
        others = await store.bound(_OWNERS_ACTS["from-none"]).cancel_scheduled_task("t-bob-1")
        assert others.reason is TaskRefusal.UNKNOWN_TASK
        assert await store.export() == before

    async def test_a_counting_store_bound_to_a_runs_sight_still_counts(
        self, sight_store_factory: Callable[[SightMode], PlanStore]
    ) -> None:
        """ADR-0383 §7:10, §11:1 stand for every other reader of a store built to count.

        Bound to the owner's sight, the store withholds and counts nothing; the same
        store bound to a run's sight answers as unbound and counts, as before.
        """
        store = sight_store_factory(SightMode.COUNT)
        await _sight_history(store)
        with structlog.testing.capture_logs() as events:
            withheld = await store.bound(_OWNERS_ACTS["from-the-shared-things"]).scheduled_tasks(
                ["t-owner-1"]
            )
            counted_read = await store.bound(SIGHTS["run-over-the-shared-things"]).scheduled_tasks(
                ["t-owner-1"]
            )
        counted = [event for event in events if event["event"] == "sight_counted"]
        assert withheld == ()
        assert counted_read
        assert [(event["member"], event["reader"]) for event in counted] == [
            ("scheduled_tasks", "run")
        ]

    # --- ADR-0417 §6, §9: each record's score; a task's and a request's mark derived from it

    @pytest.mark.parametrize("score", list(_WRITABLE_SCORES.values()), ids=list(_WRITABLE_SCORES))
    async def test_a_score_round_trips_on_every_record(
        self, store: PlanStore, score: Score
    ) -> None:
        """ADR-0417 §6: an effect, an observation record and its findings, a task and a request
        each keep the score they are written with, on every read and in the export; a task's
        and a request's mark, say and level are derived from it (§9:2)."""
        effect = _effect("e-scored", activation="act-scored").model_copy(update={"score": score})
        base = _observation("activation:scored", state=ObservationState.WAITING)
        first, pending = base.findings
        observation = base.model_copy(
            update={
                "score": score,
                "findings": (first, pending.model_copy(update={"score": score})),
            }
        )
        await store.claim_activation_effect(effect, match=None)
        await store.write_observation(observation, expected_revision=0)
        task = await _written(store, "t-scored", score=score)
        request = await _asked(store, _request("q-scored", score=score))

        (held_effect,) = await store.activation_effects(["act-scored"])
        (held_observation,) = await store.observations(["activation:scored"])
        (held_task,) = await store.scheduled_tasks(["t-scored"])
        (held_request,) = await store.approval_requests(["q-scored"])
        assert held_effect.score == score
        assert held_observation.score == score
        assert [one.score for one in held_observation.findings] == [OWNERS_STAMPS, score]
        for held in (task, held_task, request, held_request):
            assert held.score == score
            assert held.mark == derived_reach(score)
            assert (held.say, held.level) == (derived_say(score), derived_level(score))
        export = await store.export()
        assert type(export).model_validate_json(export.model_dump_json()) == export
        assert [one.score for one in export.scheduled_tasks] == [score]
        assert [one.score for one in export.approval_requests] == [score]

    @pytest.mark.parametrize("score", _REFUSED_SCORES, ids=_REFUSED_IDS)
    @pytest.mark.parametrize(
        "write",
        [
            "an-effect",
            "an-observation",
            "a-findings-score",
            "a-spawn",
            "a-spawns-effect",
            "a-request",
            "a-requests-effect",
            "a-tickets-call",
        ],
    )
    async def test_a_score_no_write_may_carry_is_refused_before_anything_is_written(
        self, store: PlanStore, score: Score, write: str
    ) -> None:
        """ADR-0417 §10:2: every member that mints a record refuses a score naming any person
        but the owner, as a speaker or a viewer, with ``PlanningError``, writing nothing."""
        await _approved(store, "q-held")
        before = await store.export()
        base = _observation("activation:refused", state=ObservationState.WAITING)
        first, pending = base.findings
        writes: dict[str, Callable[[], Awaitable[object]]] = {
            "an-effect": lambda: store.claim_activation_effect(
                _effect("e-refused").model_copy(update={"score": score}), match=None
            ),
            "an-observation": lambda: store.write_observation(
                base.model_copy(update={"score": score}), expected_revision=0
            ),
            "a-findings-score": lambda: store.write_observation(
                base.model_copy(
                    update={"findings": (first, pending.model_copy(update={"score": score}))}
                ),
                expected_revision=0,
            ),
            "a-spawn": lambda: _write(store, "t-refused", score=score),
            "a-spawns-effect": lambda: store.write_scheduled_task(
                _spawn("t-refused"),
                _spawn_effect("spawn-refused").model_copy(update={"score": score}),
                match=None,
                chain_limit=_CHAIN_LIMIT,
                pending_limit=_PENDING_LIMIT,
            ),
            "a-request": lambda: store.write_approval_request(
                _request("q-refused", score=score), _asking(_request("q-refused")), match=None
            ),
            "a-requests-effect": lambda: store.write_approval_request(
                _request("q-refused"),
                _asking(_request("q-refused")).model_copy(update={"score": score}),
                match=None,
            ),
            "a-tickets-call": lambda: store.claim_ticket_call(
                _spending_ticket("e-ticket", "q-held").model_copy(update={"score": score}),
                match=None,
            ),
        }

        with pytest.raises(PlanningError):
            await writes[write]()

        assert await store.export() == before

    @pytest.mark.parametrize(
        "say",
        [Say(people=(_BOB_SAYS,)), Say(people=(_BOB_SAYS,), stranger=True)],
        ids=["another-person", "another-person-with-a-stranger"],
    )
    async def test_a_framed_memorys_say_no_write_may_carry_is_refused(
        self, store: PlanStore, say: Say
    ) -> None:
        """ADR-0395 §2:5: a framed memory keeps its say and level until the memory store's
        step (ADR-0417 §8:2), so a write of an observation framing one naming any person but
        the owner is refused with ``PlanningError``, writing nothing."""
        before = await store.export()
        base = _observation("activation:refused", state=ObservationState.WAITING)
        first, pending = base.findings
        framed = FramedMemory(
            memory=memory("observed:refused", "Ada.", say=say, level=LOWERS_NOTHING)
        )

        with pytest.raises(PlanningError):
            await store.write_observation(
                base.model_copy(
                    update={"findings": (first, pending.model_copy(update={"framed": (framed,)}))}
                ),
                expected_revision=0,
            )

        assert await store.export() == before

    @pytest.mark.parametrize(
        "change",
        [
            {"score": OWNERS_SCORE},
            {"score": OWNERS_STAMPS.model_dump(mode="json")},
            {"score": OWNERS_STAMPS.model_dump_json()},
            {"score": None},
        ],
        ids=["a-placement", "a-score-as-a-mapping", "a-score-as-text", "no-score"],
    )
    @pytest.mark.parametrize(
        "write", ["a-spawn", "a-request", "an-observation", "a-finding", "an-effect"]
    )
    async def test_a_score_built_round_validation_is_refused_as_it_was_handed(
        self, store: PlanStore, change: dict[str, object], write: str
    ) -> None:
        """ADR-0417 §10:1: a score is judged on the caller's own stored field, before any
        revalidation could read a mapping or text spelling one as the score it spells, so a
        record built round validation is refused, writing nothing, never coerced and
        stored."""
        before = await store.export()
        base = _observation("activation:refused", state=ObservationState.WAITING)
        first, pending = base.findings
        writes: dict[str, Callable[[], Awaitable[object]]] = {
            "a-spawn": lambda: store.write_scheduled_task(
                _spawn("t-refused").model_copy(update=change),
                _spawn_effect("spawn-t-refused"),
                match=None,
                chain_limit=_CHAIN_LIMIT,
                pending_limit=_PENDING_LIMIT,
            ),
            "a-request": lambda: store.write_approval_request(
                _request("q-refused").model_copy(update=change),
                _asking(_request("q-refused")),
                match=None,
            ),
            "an-observation": lambda: store.write_observation(
                base.model_copy(update=change), expected_revision=0
            ),
            "a-finding": lambda: store.write_observation(
                base.model_copy(update={"findings": (first, pending.model_copy(update=change))}),
                expected_revision=0,
            ),
            "an-effect": lambda: store.claim_activation_effect(
                _effect("e-refused").model_copy(update=change), match=None
            ),
        }

        with pytest.raises(PlanningError):
            await writes[write]()

        assert await store.export() == before

    @pytest.mark.parametrize(
        "change",
        [
            {"score": _stamped_round_validation("weak")},
            {"score": _stamped_round_validation("lowers_nothing")},
            {"score": {"stamps": [{"speaker": OWNER_PERSON_ID, "viewers": {"kind": "anyone"}}]}},
            {"score": "adds_no_one"},
        ],
        ids=[
            "a-level-spelled",
            "lowers-nothing-spelled",
            "a-say-as-a-mapping",
            "adds-no-one-spelled",
        ],
    )
    async def test_a_framed_memorys_say_built_round_validation_is_refused_as_it_was_handed(
        self, store: PlanStore, change: dict[str, object]
    ) -> None:
        """ADR-0395 §2:5: a framed memory's say and level are judged on its own stored fields,
        so one built round validation is refused, writing nothing, never coerced and
        stored. From ADR-0417's format step the memory stores its score and derives its say
        and level (§9:1, §9:2), so the field built round validation is the score."""
        before = await store.export()
        base = _observation("activation:refused", state=ObservationState.WAITING)
        first, pending = base.findings
        framed = FramedMemory(
            memory=memory("observed:refused", "Ada.", say=OWNERS_SAY, level=LOWERS_NOTHING)
        )
        bent = framed.model_copy(update={"memory": framed.memory.model_copy(update=change)})

        with pytest.raises(PlanningError):
            await store.write_observation(
                base.model_copy(
                    update={"findings": (first, pending.model_copy(update={"framed": (bent,)}))}
                ),
                expected_revision=0,
            )

        assert await store.export() == before

    @pytest.mark.parametrize(
        "write",
        [
            "findings-none",
            "a-finding-none",
            "framed-none",
            "a-framed-none",
            "an-observation-with-no-episode",
            "a-spawn-with-no-id",
            "a-request-with-no-id",
        ],
    )
    async def test_a_record_in_no_shape_a_record_has_is_refused_as_planning_error(
        self, store: PlanStore, write: str
    ) -> None:
        """§2:5's judgment walks what its caller handed before revalidation, so a record
        built round validation in no shape a record has is refused with ``PlanningError``,
        writing nothing, never an error of another kind."""
        before = await store.export()
        base = _observation("activation:refused", state=ObservationState.WAITING)
        first, pending = base.findings

        def without(model: Any, name: str) -> Any:
            fields = {key: value for key, value in model.__dict__.items() if key != name}
            return type(model).model_construct(**fields)

        writes: dict[str, Callable[[], Awaitable[object]]] = {
            "findings-none": lambda: store.write_observation(
                base.model_copy(update={"findings": None}), expected_revision=0
            ),
            "a-finding-none": lambda: store.write_observation(
                base.model_copy(update={"findings": (None,)}), expected_revision=0
            ),
            "framed-none": lambda: store.write_observation(
                base.model_copy(
                    update={"findings": (first, pending.model_copy(update={"framed": None}))}
                ),
                expected_revision=0,
            ),
            "a-framed-none": lambda: store.write_observation(
                base.model_copy(
                    update={"findings": (first, pending.model_copy(update={"framed": (None,)}))}
                ),
                expected_revision=0,
            ),
            "an-observation-with-no-episode": lambda: store.write_observation(
                without(base, "episode"), expected_revision=0
            ),
            "a-spawn-with-no-id": lambda: store.write_scheduled_task(
                without(_spawn("t-refused"), "id"),
                _spawn_effect("spawn-t-refused"),
                match=None,
                chain_limit=_CHAIN_LIMIT,
                pending_limit=_PENDING_LIMIT,
            ),
            "a-request-with-no-id": lambda: store.write_approval_request(
                without(_request("q-refused"), "id"), _asking(_request("q-refused")), match=None
            ),
        }

        with pytest.raises(PlanningError):
            await writes[write]()

        assert await store.export() == before

    async def test_no_later_write_changes_a_tasks_or_a_requests_score(
        self, store: PlanStore
    ) -> None:
        """ADR-0393 §4:2, §5:5, ADR-0417 §6: fixed once written, so the mark, say and level
        derived from it are too, through a push, an outcome, a rule's next occurrence, a
        cancel, a card, an answer, a ticket's spend, an outcome's push and an expiry."""
        score = _WRITABLE_SCORES["the-owner-with-a-stranger-at-weak-for-no-one"]
        await _written(store, "t-once", score=score)
        await _rule_written(store, "t-rule", score=score)
        await _written(store, "t-cancelled", score=score)
        await _step(store, "t-once", "act-once")
        await store.settle_occurrence("act-once", OccurrenceState.DONE)
        rule = RulePush(successor=_due(1))
        assert await store.mark_occurrence_pushed("t-rule", 1, "act-rule", rule=rule) is (
            OccurrencePush.PUSHED
        )
        await store.cancel_scheduled_task("t-cancelled")
        await _asked(store, _request("q-1", score=score))
        await _asked(store, _request("q-2", hotel="the Plaza", score=score))
        await store.record_approval_card("q-1", _card("tok-1", position=5))
        await store.answer_approval_request("q-1", ApprovalRequestState.APPROVED, _tap())
        await store.claim_ticket_call(_spending_ticket("e-spent", "q-1"), match=None)
        await store.mark_approval_outcome_pushed("q-1", "act-outcome")
        await store.expire_approval_request("q-2", _EXPIRY)

        tasks = await store.scheduled_tasks(["t-once", "t-rule", "t-cancelled"])
        requests = await store.approval_requests(["q-1", "q-2"])
        assert len(tasks) == 3
        assert [one.state for one in requests] == [
            ApprovalRequestState.APPROVED,
            ApprovalRequestState.EXPIRED,
        ]
        assert {one.score for one in (*tasks, *requests)} == {score}

    @pytest.mark.parametrize(
        ("stored", "written"),
        [
            pytest.param(
                "the-owners",
                "the-owner-with-a-stranger-at-weak-for-no-one",
                id="a-stranger-a-lower-level-and-no-one-taken-in",
            ),
            pytest.param("the-owners", "the-owners", id="the-owners-again"),
            pytest.param("no-ones", "a-strangers", id="no-ones-is-never-widened"),
            pytest.param("a-strangers", "no-ones", id="a-strangers-is-narrowed"),
            pytest.param("the-owners-for-anyone", "the-owners", id="anyones-is-narrowed"),
        ],
    )
    async def test_a_record_written_again_takes_the_two_scores_together(
        self, store: PlanStore, stored: str, written: str
    ) -> None:
        """ADR-0417 §4:5, ADR-0393 §4:5: an observation record written again keeps the score
        it had taken together with the one it is given, so no write widens its privacy nor
        takes out a speaker; what is stored is what every read gives back. A first write
        has nothing to take together, and keeps the score it is given."""
        first = await store.write_observation(
            _observation("activation:again").model_copy(update={"score": _WRITABLE_SCORES[stored]}),
            expected_revision=0,
        )
        assert first.score == _WRITABLE_SCORES[stored]
        again = await store.write_observation(
            first.model_copy(update={"score": _WRITABLE_SCORES[written]}),
            expected_revision=first.revision,
        )

        together = scores_together(_WRITABLE_SCORES[stored], _WRITABLE_SCORES[written])
        assert again.score == together
        (held,) = await store.observations(["activation:again"])
        assert held.score == together
        if "no-ones" in (stored, written):
            assert held.placement.reach == PeopleSet.no_one()
        assert held.home == first.home

    @pytest.mark.parametrize(
        ("spawn", "replaced", "privacy", "mark"),
        [
            pytest.param(
                _WRITABLE_SCORES["the-owners"],
                _WRITABLE_SCORES["no-ones"],
                # ADR-0436 §2: the owner alone
                # speaks in the spawn, so §4:3 keeps the owner among the narrowing stamp's
                # viewers, and the hub's stamp is added at no one's viewers (``entity:hub``):
                # the meet, no one, is reached, as the tree ``14a5cad43`` held it.
                Viewers.no_one(),
                PeopleSet.no_one(),
                id="the-owners-replacing-no-ones-with-the-hub",
            ),
            pytest.param(
                _WRITABLE_SCORES["the-owners-for-anyone"],
                _WRITABLE_SCORES["the-owners"],
                Viewers.named((OWNER_PERSON_ID,)),
                PeopleSet.owner(),
                id="anyones-replacing-the-owners",
            ),
            pytest.param(
                _WRITABLE_SCORES["the-owners"],
                _WRITABLE_SCORES["the-owners-for-anyone"],
                Viewers.named((OWNER_PERSON_ID,)),
                PeopleSet.owner(),
                id="the-owners-replacing-anyones",
            ),
            pytest.param(
                _WRITABLE_SCORES["the-hubs-with-the-owners"],
                _WRITABLE_SCORES["no-ones"],
                Viewers.no_one(),
                PeopleSet.no_one(),
                id="the-hubs-with-the-owners-replacing-no-ones",
            ),
            pytest.param(
                _ANYONES_UNKNOWN,
                _WRITABLE_SCORES["no-ones"],
                Viewers.no_one(),
                PeopleSet.no_one(),
                id="a-public-strangers-replacing-no-ones",
            ),
            pytest.param(
                _ANYONES_UNKNOWN,
                _ENTITYS_UNKNOWN,
                Viewers.named((_VIEWING_ENTITY,)),
                PeopleSet.no_one(),
                id="a-public-strangers-replacing-an-entitys-alone",
            ),
        ],
    )
    async def test_a_replace_narrows_exactly_to_the_meet_its_say_the_spawns(
        self, store: PlanStore, spawn: Score, replaced: Score, privacy: Viewers, mark: PeopleSet
    ) -> None:
        """ADR-0393 §4:3, ADR-0417 §6's plans row: a replace takes the replaced task's places,
        so its task's score is the spawn's narrowed exactly to the meet with the replaced
        one's privacy (ADR-0436 §2,
        :func:`~ai_assistant.core.types.narrowed_to_the_meet`): every stamp of the spawn
        kept and a stamp under each of its speakers, so its say and level stay the spawn's
        alone (ADR-0395 §4:1); where the spawn's one speaker is a person §4:3 keeps among
        that stamp's viewers, one stamp of the hub at the replaced task's privacy as well,
        so the privacy is the meet in every case, no one and an entity alone included; and
        its mark, derived from the score (§9:2), is the meet of the two privacies, where the
        built one was the spawn's alone (the PR's reading 44). Its voices are the spawn's,
        the hub aside."""
        await _written(store, "t-old", score=replaced)

        new = await _written(store, "t-new", replaces="t-old", score=spawn)

        assert set(spawn.stamps) <= set(new.score.stamps)
        assert holders_of(new.score) - {HUB_ENTITY_ID} == holders_of(spawn) - {HUB_ENTITY_ID}
        assert new.score == narrowed_to_the_meet(spawn, privacy_of(replaced))
        assert privacy_of(new.score) == privacy
        assert (new.say, new.level) == (derived_say(spawn), derived_level(spawn))
        assert new.mark == mark
        (held_old,) = await store.scheduled_tasks(["t-old"])
        assert held_old.score == replaced


#: A person whose domain no sight :data:`SIGHTS` holds sees: whom a task or a request
#: of another home is for. No write refuses one, since a task's and a request's home is
#: the person it names (ADR-0383 §3, §5:2).
_BOB = "person:bob"

_TASK_IDS = ["t-owner-1", "t-owner-2", "t-bob-1", "t-owner-3", "t-bob-2", "t-owner-wait", "t-x"]
_REQUEST_IDS = ["r-owner", "r-bob", "r-bob-own", "r-owner-own", "r-x"]


@dataclass(frozen=True)
class PlanRemoval:
    """The records a test-only removal takes out of a store, by id; every stop record too.

    Attributes:
        effects: Effect records, by id.
        observations: Observation records, by episode.
        tasks: Scheduled tasks, by id.
        requests: Approval requests, by id.
    """

    effects: tuple[str, ...] = ()
    observations: tuple[str, ...] = ()
    tasks: tuple[str, ...] = ()
    requests: tuple[str, ...] = ()


@dataclass
class _Homed:
    """A kind of record's ids, by the home each is in, and those made by the own activation."""

    owners: set[str] = field(default_factory=set)
    shared: set[str] = field(default_factory=set)
    other: set[str] = field(default_factory=set)
    own: set[str] = field(default_factory=set)


def _by_home[R](
    records: tuple[R, ...],
    home_of: Callable[[R], RecordHome],
    made_by: Callable[[R], str | None],
) -> _Homed:
    """Sort records' ids by home, named here by hand rather than by the sight's predicate."""
    homed = _Homed()
    for record in records:
        key = getattr(record, "id", None) or cast("ObservationRecord", record).episode
        home = home_of(record)
        if home == RecordHome.owners():
            homed.owners.add(key)
        elif home == RecordHome.shared():
            homed.shared.add(key)
        else:
            homed.other.add(key)
        if made_by(record) == OWN_ACTIVATION:
            homed.own.add(key)
    return homed


def _not_seen(document: PlanExport, sight: Sight) -> PlanRemoval:
    """What ``sight`` does not see of ``document``, by the one predicate (§7:3, §7:4)."""
    return PlanRemoval(
        effects=tuple(
            one.id
            for one in document.activation_effects
            if not sight.sees(one.home, made_by=one.activation_id)
        ),
        observations=tuple(
            one.episode for one in document.observations if not sight.sees(one.home)
        ),
        tasks=tuple(
            one.id
            for one in document.scheduled_tasks
            if not sight.sees(RecordHome.person(one.person))
        ),
        requests=tuple(
            one.id
            for one in document.approval_requests
            if not sight.sees(RecordHome.person(one.person), made_by=one.activation_id)
        ),
    )


def _observation_revision(document: PlanExport, episode: str) -> int:
    (held,) = (one for one in document.observations if one.episode == episode)
    return held.revision


def _shared[E: (ActivationEffect, ObservationRecord)](record: E) -> E:
    """``record`` landed in the hub's shared things."""
    return record.model_copy(update={"score": home_stamps(RecordHome.shared())})


async def _sight_history(store: PlanStore) -> None:
    """Write one history of every kind of record, of every home, by the unbound doors.

    Effects of the owner's domain and of the shared things, two of each claimed by the
    sight's own activation (:data:`OWN_ACTIVATION`), two spending question parts, and
    messages; observation records of both, one written twice; tasks of the owner's and
    of :data:`_BOB`'s, pushed, spawned below one another across the two, one waiting on
    another and one spawned by the own activation; requests of both, one approved and
    carded, one denied and its outcome pushed, two asked by the own activation; and two
    stop records.
    """
    for effect in (
        _effect("e-owner", activation="act-o"),
        _shared(_effect("e-shared", activation="act-s", values="b" * 64)),
        _effect("e-own-owner", activation=OWN_ACTIVATION, values="c" * 64),
        _shared(_effect("e-own-shared", activation=OWN_ACTIVATION, values="d" * 64)),
        _spending("e-part-owner", activation="act-o", part=QuestionPart(round="q", part=1)),
        _shared(
            _spending(
                "e-part-shared",
                activation="act-s",
                part=QuestionPart(round="q", part=2),
                values="f" * 64,
            )
        ),
        _shared(_message("m-shared", activation="act-s")),
        _message("m-own", activation=OWN_ACTIVATION),
    ):
        claimed = await store.claim_activation_effect(effect, match=None)
        assert claimed is ActivationEffectClaim.CLAIMED, effect.id
    await store.finish_activation_effect("e-owner", ToolOutcome.SUCCEEDED)
    await store.finish_activation_effect("e-shared", ToolOutcome.FAILED, reason="it was full")
    await store.finish_activation_effect("e-own-owner", ToolOutcome.INDETERMINATE)
    # ADR-0420 §6:12: lines in one place of every home, done at rising positions, one holding
    # no words and one not done, for ``place_messages`` to read through each sight.
    for effect, done in (
        (_line("m-line-old", activation="act-o", text=None), 28),
        (_line("m-line-owner", activation="act-o"), 30),
        (_shared(_line("m-line-shared", activation="act-s")), 31),
        (_shared(_line("m-line-own-shared", activation=OWN_ACTIVATION)), 32),
        (_line("m-line-own-owner", activation=OWN_ACTIVATION), 33),
        (_line("m-line-failed", activation="act-o"), None),
    ):
        claimed = await store.claim_activation_effect(effect, match=None)
        assert claimed is ActivationEffectClaim.CLAIMED, effect.id
        if done is None:
            await store.finish_activation_effect(effect.id, ToolOutcome.FAILED, reason="not sent")
        else:
            await store.finish_activation_effect(effect.id, ToolOutcome.SUCCEEDED, position=done)

    owners = await store.write_observation(_observation("activation:act-o"), expected_revision=0)
    await store.write_observation(_shared(_observation("activation:act-s")), expected_revision=0)
    await store.write_observation(
        _observation("activation:act-o", calls=(_WHEN, _WHEN + timedelta(minutes=1))),
        expected_revision=owners.revision,
    )

    await _written(store, "t-owner-1", spawner="act-o", when=DueAt(at=_WHEN))
    await _step(store, "t-owner-1", "act-t1")
    await _written(store, "t-owner-2", spawner="act-t1", when=DueAt(at=_WHEN + 3 * _DAY))
    await _written(store, "t-bob-1", spawner="act-b", person=_BOB, when=DueAt(at=_WHEN))
    await _step(store, "t-bob-1", "act-tb")
    await _written(store, "t-owner-3", spawner="act-tb", when=DueAt(at=_WHEN))
    await _step(store, "t-owner-3", "act-t3")
    await _written(store, "t-bob-2", spawner=OWN_ACTIVATION, person=_BOB)
    await _written(store, "t-owner-wait", spawner="act-o", when=DueAfterTasks(tasks=("t-owner-1",)))
    await store.settle_occurrence("act-t1", OccurrenceState.DONE)

    await _asked(store, _request("r-owner", activation="act-o", hotel="the Ritz"))
    await store.answer_approval_request("r-owner", ApprovalRequestState.APPROVED, _tap())
    await store.record_approval_card("r-owner", _card("tok-owner"))
    await _asked(store, _request("r-bob", person=_BOB, activation="act-b", hotel="the Savoy"))
    await store.record_approval_card("r-bob", _card("tok-bob"))
    await _asked(
        store, _request("r-bob-own", person=_BOB, activation=OWN_ACTIVATION, hotel="the Plaza")
    )
    await store.answer_approval_request("r-bob-own", ApprovalRequestState.DENIED, _tap())
    pushed = await store.mark_approval_outcome_pushed("r-bob-own", "act-push")
    assert pushed is ApprovalOutcomePush.PUSHED
    await _asked(store, _request("r-owner-own", activation=OWN_ACTIVATION, hotel="the Ivy"))

    await store.record_stop("act-stopped")
    await store.record_stop("act-b")


def _on(member: str, *args: Any) -> Callable[[PlanStore], Awaitable[object]]:
    """A call of ``member`` with these arguments, made on whichever store it is given."""

    def call(store: PlanStore) -> Awaitable[object]:
        return cast("Awaitable[object]", getattr(store, member)(*args))

    return call


def _place_messages(place: str, limit: int) -> Callable[[PlanStore], Awaitable[object]]:
    """A call of ``place_messages``, which takes its limit by keyword (ADR-0420 §6:12)."""

    def call(store: PlanStore) -> Awaitable[object]:
        return store.place_messages(place, limit=limit)

    return call


def _sight_battery() -> list[ReadCall[PlanStore]]:
    """Every read member but the store-wide count, with arguments reaching each answer."""
    activations = ["act-o", "act-s", OWN_ACTIVATION, "act-t1", "act-tb", "act-t3", "act-b", "x"]
    parts = [QuestionPart(round="q", part=1), QuestionPart(round="q", part=2)]
    episodes = ["activation:act-o", "activation:act-s", "activation:x"]
    persons = [OWNER_PERSON_ID, _BOB, "person:nobody"]
    calls: list[ReadCall[PlanStore]] = [
        ReadCall("activation_effects(all)", _on("activation_effects", activations)),
        ReadCall("part_effects(all)", _on("part_effects", parts)),
        ReadCall("observations(all)", _on("observations", episodes)),
        ReadCall("scheduled_tasks(all)", _on("scheduled_tasks", _TASK_IDS)),
        ReadCall("approval_requests(all)", _on("approval_requests", _REQUEST_IDS)),
        ReadCall("stopped_activations", _on("stopped_activations", ["act-stopped", "act-b"])),
        ReadCall("pushed_approval_outcomes()", _on("pushed_approval_outcomes")),
        ReadCall("export()", _on("export")),
    ]
    for one in activations:
        calls += [
            ReadCall(f"activation_effects([{one}])", _on("activation_effects", [one])),
            ReadCall(f"spawned_tasks([{one}])", _on("spawned_tasks", [one])),
            ReadCall(f"scheduled_lineage({one})", _on("scheduled_lineage", one)),
        ]
    calls += [ReadCall(f"part_effects([{one}])", _on("part_effects", [one])) for one in parts]
    calls += [
        ReadCall(f"place_messages({place}, {limit})", _place_messages(place, limit))
        for place in (_TEXT_PLACE, "c-1", "telegram:other")
        for limit in (1, 2, 3, 10)
    ]
    calls += [ReadCall(f"observations([{one}])", _on("observations", [one])) for one in episodes]
    for one in _TASK_IDS:
        calls += [
            ReadCall(f"scheduled_tasks([{one}])", _on("scheduled_tasks", [one])),
            ReadCall(f"live_below({one})", _on("live_below", one)),
        ]
    for whom in persons:
        calls += [
            ReadCall(
                f"person_scheduled_tasks({whom})",
                _on("person_scheduled_tasks", whom, list(OccurrenceState)),
            ),
            ReadCall(
                f"person_scheduled_tasks({whom}, pending)",
                _on("person_scheduled_tasks", whom, [OccurrenceState.PENDING]),
            ),
            ReadCall(
                f"person_approval_requests({whom})",
                _on("person_approval_requests", whom, list(ApprovalRequestState)),
            ),
        ]
    for at in (_WHEN - _DAY, _WHEN, _WHEN + _DAY, _WHEN + 10 * _DAY):
        calls += [
            ReadCall(f"due_occurrences({at})", _on("due_occurrences", at)),
            ReadCall(f"due_approval_outcomes({at})", _on("due_approval_outcomes", at)),
        ]
    calls += [
        ReadCall(f"approval_requests([{one}])", _on("approval_requests", [one]))
        for one in _REQUEST_IDS
    ]
    calls += [
        ReadCall(f"approval_request_by_token({token})", _on("approval_request_by_token", token))
        for token in ("tok-owner", "tok-bob", "tok-x")
    ]
    return calls
