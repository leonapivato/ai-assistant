"""ADR-0131 §4's ordering and refusals on the engine's own delivery surface.

What is here is the half the transport cannot decide: the closed budget range and
both of its ends, the ordering that puts validation before every effect, the
refusal when no outbox is composed, and the reconciliation that runs at
:meth:`~ai_assistant.orchestration.Engine.start` rather than at the first poll.
The connection rules are ``tests/wire/test_server_delivery.py``'s, and the
outbox's own transitions are tested where each implementation lives.

The engine is built from the same canonical fakes ``test_engine.py``'s harness
uses, so nothing here imports a subsystem (CLAUDE.md golden rule 1).
"""

from __future__ import annotations

import asyncio
import inspect
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from test_engine import (
    AT,
    Harness,
    _connection_operations,
    _grant_operations,
)

from ai_assistant.core.errors import (
    ConfigurationError,
    NotificationBudgetError,
    NotificationOutboxError,
)
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ClassReach,
    DataTier,
    NotificationCandidate,
    NotificationEnqueue,
    NotificationPreferences,
    NotificationReach,
    RecordHome,
)
from ai_assistant.orchestration.engine import _DEFAULT_MAX_NOTIFICATION_BUDGET, Engine
from ai_assistant.orchestration.payloads import DEFAULT_MAX_PAYLOAD_BYTES
from ai_assistant.orchestration.speech import DEFAULT_MAX_SPOKEN_AUDIO_BYTES
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeAssistantEngine,
    FakeNotificationOutbox,
    FakeNotificationPolicy,
    FakeNotificationStore,
)

if TYPE_CHECKING:
    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import (
        NotificationPolicy,
        NotificationStore,
        SpeechSynthesizer,
        SpeechTranscriber,
    )
    from ai_assistant.core.types import NotificationDelivery
    from ai_assistant.orchestration.delivery import DeliveryOutbox

NOW = datetime(2026, 8, 11, 12, 0, tzinfo=UTC)


def _records() -> FakeNotificationStore:
    """A record store on the fixed clock every case here asserts against.

    **Not the wall clock, and that is a correctness property rather than a style.**
    ADR-0130 §5 admits a candidate only while it is still perishable, so a store left
    on the real clock rules a ``NOW + 2 hours`` expiry to ``DROP``/``EXPIRED`` from
    two hours after ``NOW`` onwards — a suite that passes when it is written and
    fails later against a wall clock nobody touched.
    """
    return FakeNotificationStore(now=lambda: NOW)


async def _held(store: FakeNotificationStore, key: str = "k1") -> str:
    """A held record the store holds as the owner's, never offered: its id.

    A disposal reaches the outbox only for a record the owner's sight sees, which a
    record the store holds as the owner's is (ADR-0385 §5:2, §5:3).
    """
    ruled = await store.admit(
        _candidate(key).model_copy(update={"expires_at": NOW + timedelta(hours=2)}),
        home=RecordHome.owners(),
        policy=FakeNotificationPolicy(),
        placement=OWNERS_SCORE,
    )
    assert ruled.notification_id is not None
    return ruled.notification_id


def _candidate(key: str = "k1") -> NotificationCandidate:
    """One candidate, with everything a case is not about held constant."""
    return NotificationCandidate(
        candidate_key=key,
        producer="a-producer",
        notification_class="calendar",
        summary="something the user did not ask for",
        noticed_at=NOW,
        confidence=0.5,
        sensitivity=DataTier.PERSONAL,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )


def _wired(  # noqa: PLR0913 — one parameter per knob a case here varies, which is the point
    harness: Harness,
    outbox: DeliveryOutbox | None = None,
    *,
    now: Clock | None = None,
    notifications: NotificationStore | None = None,
    notification_policy: NotificationPolicy | None = None,
    transcriber: SpeechTranscriber | None = None,
    synthesizer: SpeechSynthesizer | None = None,
    max_notification_budget: timedelta = _DEFAULT_MAX_NOTIFICATION_BUDGET,
    max_payload_bytes: int = DEFAULT_MAX_PAYLOAD_BYTES,
    max_spoken_audio_bytes: int = DEFAULT_MAX_SPOKEN_AUDIO_BYTES,
) -> Engine:
    """A façade over ``harness``'s durable state, holding a delivery outbox.

    **Every knob is declared and nothing is forwarded as ``**kwargs``**, which is
    what keeps this construction site type-checked (#1531). A helper that splatted
    a mapping into ``Engine(...)`` gave mypy a mapping that *might* supply any
    named argument, so ``call-arg`` was never reported here — and ``Engine`` is the
    façade a new collaborator is injected into by ADR-0042 §2, so this was the one
    construction site in the repository where adding a required one type-checked
    clean and arrived as a wall of failures from a file that looks unrelated. The
    cost of declaring them is that a knob a case wants must be added here first;
    that is the whole benefit, stated as a cost.

    ``now`` is the **engine's** clock. It is a knob because ADR-0135 §2 measures a
    poll's remaining wait as elapsed time against the engine's own reading — so a
    case about a budget that has run out has to be able to move it, and a fixed
    clock makes the elapsed time zero however long the poll really waited. Defaults
    to the fixed :data:`AT` every other case here is written against.

    The remaining knobs default to whatever ``Engine`` itself defaults them to, so
    a case that does not name one is wired exactly as it was before it was declared.
    """
    return Engine(
        chat_reader=False,
        notifications=notifications,
        notification_policy=notification_policy,
        transcriber=transcriber,
        synthesizer=synthesizer,
        max_notification_budget=max_notification_budget,
        max_payload_bytes=max_payload_bytes,
        max_spoken_audio_bytes=max_spoken_audio_bytes,
        grant_operations=_grant_operations(),
        connection_operations=_connection_operations(),
        plans=harness.plans,
        trail=harness.trail,
        spend=harness.trail,
        reads=harness.reads,
        memory=harness.memory,
        traces=harness.traces,
        trace_sink=harness.trace_sink,
        trace_retention=harness.trace_retention,
        conversations=harness.conversations,
        notification_outbox=outbox,
        now=(lambda: AT) if now is None else now,
    )


class RecordingOutbox:
    """A :class:`DeliveryOutbox` that records the order it was driven in.

    The subject of the ordering cases, because ADR-0131 §4's rule is about *which
    call happened first* rather than about either call's answer — an assertion on
    the outcome would pass whichever way round they ran.
    """

    def __init__(self) -> None:
        """Start with nothing to give and nothing recorded."""
        self.calls: list[str] = []
        self.waited: list[timedelta] = []
        self.reconciled = 0
        self.recovered = 0
        self.withdrew = True
        self.withdrawal_fails = False

    async def offer(self, candidate: NotificationCandidate) -> NotificationEnqueue:
        """Record that a candidate was handed off (ADR-0131 §3b)."""
        self.calls.append(f"offer:{candidate.candidate_key}")
        return NotificationEnqueue.ENQUEUED

    async def claim(self) -> NotificationDelivery | None:
        """Answer that nothing is available."""
        self.calls.append("claim")
        return None

    async def acknowledge(self, delivery_id: str) -> None:
        """Record that an acknowledgement reached the outbox."""
        self.calls.append(f"acknowledge:{delivery_id}")

    async def recover_leases(self) -> None:
        """Record that the inherited leases were voided (ADR-0131 §3).

        **It suspends**, for :class:`FakeNotificationOutbox`'s reason: a real
        recovery reaches a store and yields, and a guard that is only correct while
        nothing interleaves is not a guard. Without the yield the concurrency case
        below would pass against an unlocked check-and-set.
        """
        await asyncio.sleep(0)
        self.calls.append("recover_leases")
        self.recovered += 1

    async def reconcile(self) -> None:
        """Record that the startup repair ran."""
        self.calls.append("reconcile")
        self.reconciled += 1

    async def withdraw(self, record_id: str) -> bool:
        """Record that a withdrawal reached the outbox (ADR-0131 §3a)."""
        self.calls.append(f"withdraw:{record_id}")
        if self.withdrawal_fails:
            msg = "the outbox could not begin the withdrawal"
            raise NotificationOutboxError(msg)
        return self.withdrew

    async def wait_for_arrival(
        self,
        timeout: timedelta,  # noqa: ASYNC109 — the caller's own poll budget (ADR-0029 §4)
    ) -> bool:
        """Report the timeout, so a budget costs a case nothing to exercise.

        Returning ``False`` is the conforming spelling of "the wait ran out", and
        it is what a caller ends its poll on — a fake that reported an arrival it
        had not waited for would spin the caller instead.
        """
        self.waited.append(timeout)
        self.calls.append("wait")
        return False


def test_the_wiring_helper_declares_every_knob_it_forwards() -> None:
    """#1531: ``_wired`` takes no ``**kwargs``, so ``Engine(...)`` stays checked here.

    A guard on the *shape* of the helper rather than on any behaviour, because the
    property it protects is invisible to the suite: mypy cannot prove a named
    argument is absent from a splatted mapping, so a ``**kwargs`` reinstated here
    would silence ``call-arg`` at the one construction site where a new required
    ``Engine`` collaborator (ADR-0042 §2) would otherwise be reported. The gate
    would stay green and the change would arrive as failures in this file.

    Verified directly at the time of writing: with ``reads=harness.reads`` deleted
    from the call, ``mypy`` reports ``Missing named argument "reads" for "Engine"``
    where before it answered ``Success: no issues found in 1 source file``.
    """
    relayed = [
        name
        for name, parameter in inspect.signature(_wired).parameters.items()
        if parameter.kind is inspect.Parameter.VAR_KEYWORD
    ]

    assert relayed == []


class TestTheBudgetRange:
    """ADR-0131 §4: honoured over the closed range from zero to the ceiling."""

    @pytest.mark.parametrize("budget", [timedelta(seconds=-1), timedelta(days=-1)])
    async def test_a_negative_budget_is_refused(self, budget: timedelta) -> None:
        """§4: ``timedelta`` admits negatives and nothing else would refuse one.

        "One implementation would return an empty result while another handed it to
        a timeout primitive and raised something undeclared — no common conforming
        behaviour", which is the fifteenth round's finding.
        """
        engine = FakeAssistantEngine()

        with pytest.raises(NotificationBudgetError):
            await engine.next_notification(budget=budget)

    async def test_a_budget_above_the_ceiling_is_refused_not_clamped(self) -> None:
        """§4: "The hub does not silently clamp it in either direction."

        Clamping is accepting-and-ignoring in a second costume: a client whose
        ninety-minute budget were honoured as ninety seconds has been told, by
        acceptance, that its budget was accepted.
        """
        engine = FakeAssistantEngine()

        with pytest.raises(NotificationBudgetError):
            await engine.next_notification(budget=timedelta(hours=2))

    async def test_zero_is_an_immediate_poll_and_not_an_error(self) -> None:
        """§4: "the one out-of-range value that means something".

        "A device that has just been opened by the owner wants to know what is
        waiting *now*", and refusing zero would push every client into faking it
        with a one-second budget — the same behaviour with worse latency and an
        arbitrary constant in it.
        """
        engine = FakeAssistantEngine()

        assert await engine.next_notification(budget=timedelta(0)) is None

    async def test_the_ceiling_itself_is_inside_the_range(self) -> None:
        """§4: the range is *closed*, so the ceiling is honoured rather than refused."""
        engine = FakeAssistantEngine()

        assert await engine.next_notification(budget=engine.max_notification_budget) is None

    async def test_the_concrete_engine_refuses_the_same_range(self) -> None:
        """The refusal is the *engine's* and not the fake's, so both are held to it."""
        engine = _wired(Harness(), FakeNotificationOutbox())

        with pytest.raises(NotificationBudgetError, match="ADR-0131 §4"):
            await engine.next_notification(budget=timedelta(seconds=-1))

    async def test_a_non_positive_ceiling_is_refused_at_construction(self) -> None:
        """§5a: "'off' is not an available value" for any of the five figures."""
        with pytest.raises(ConfigurationError, match="max_notification_budget"):
            _wired(Harness(), FakeNotificationOutbox(), max_notification_budget=timedelta(0))


class TestValidationPrecedesEveryEffect:
    """§4: "a refused request retires nothing, leases nothing and mints nothing"."""

    async def test_a_refused_budget_does_not_apply_the_acknowledgement(self) -> None:
        """§4, the nineteenth round's finding.

        "A device holding delivery ``D`` can send
        ``next_notification(acknowledging=D, budget=timedelta(seconds=-1))``.
        Without an ordering rule, one implementation acknowledges and then refuses —
        reporting a failed request while having permanently retired ``D``, so the
        device's retry with a valid budget finds the notification gone." Two
        conforming hubs, one lost notification.
        """
        outbox = FakeNotificationOutbox()
        await outbox.offer(_candidate())
        held = await outbox.claim()
        assert held is not None
        engine = _wired(Harness(), outbox)

        with pytest.raises(NotificationBudgetError):
            await engine.next_notification(
                acknowledging=held.delivery_id, budget=timedelta(seconds=-1)
            )

        # Still the entry's current outstanding delivery, so the device's retry
        # with a valid budget still retires it.
        await outbox.acknowledge(held.delivery_id)
        assert await outbox.claim() is None

    async def test_a_blank_acknowledgement_is_refused(self) -> None:
        """A malformed argument "of any kind, not only an out-of-range duration"."""
        engine = _wired(Harness(), FakeNotificationOutbox())

        with pytest.raises(ValueError, match="acknowledging"):
            await engine.next_notification(acknowledging="   ", budget=timedelta(0))


class TestThePollLoop:
    """The acknowledge-then-select order, and what the budget buys."""

    async def test_the_acknowledgement_precedes_the_selection(self) -> None:
        """§4: "**validate, then acknowledge, then select**"."""
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox)

        await engine.next_notification(acknowledging="1.abc", budget=timedelta(0))

        assert outbox.calls[:2] == ["acknowledge:1.abc", "claim"]

    async def test_a_zero_budget_reads_once_and_never_waits(self) -> None:
        """§4: an immediate poll is "the same request with the waiting removed"."""
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox)

        await engine.next_notification(budget=timedelta(0))

        assert outbox.calls == ["claim"]

    async def test_an_available_entry_answers_without_waiting(self) -> None:
        """A poll with something waiting returns at once, whatever its budget."""
        outbox = FakeNotificationOutbox()
        await outbox.offer(_candidate())
        engine = _wired(Harness(), outbox)

        delivery = await engine.next_notification(budget=timedelta(seconds=30))

        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_a_leased_entry_is_not_handed_to_a_second_poll(self) -> None:
        """§3, through the engine: the lease is what makes "one at a time" true."""
        outbox = FakeNotificationOutbox()
        await outbox.offer(_candidate())
        engine = _wired(Harness(), outbox)

        first = await engine.next_notification(budget=timedelta(0))
        second = await engine.next_notification(budget=timedelta(0))

        assert first is not None
        assert second is None


class TestTheStartupReconciliation:
    """§3b: "running to completion before it serves any poll"."""

    async def test_start_runs_the_reconciliation(self) -> None:
        """The hub calls ``start`` at step 4 and accepts at step 6, so "before any
        poll" is a fact about the listener rather than a promise a constructor
        makes."""
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox)

        await engine.start()

        assert outbox.reconciled == 1

    async def test_start_without_an_outbox_is_unchanged(self) -> None:
        """The CLI's in-process engine serves no poll, so it has nothing to repair."""
        engine = _wired(Harness())

        await engine.start()  # must not raise

    async def test_start_recovers_the_inherited_leases_before_it_reconciles(self) -> None:
        """§3's voiding is the engine's step, and it precedes the repair.

        Before the reconciliation because an entry whose inherited lease is still
        standing is not available, so a repair running first would read the outbox in
        a state the recovery is about to change.
        """
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox)

        await engine.start()

        assert outbox.calls == ["recover_leases", "reconcile"]

    async def test_a_second_start_recovers_no_lease_a_second_time(self) -> None:
        """§3 authorises voiding for a *restart*, and a second ``start`` is not one.

        "An entry still leased at startup is one whose holder is definitionally gone"
        is true of a lease the previous process granted and false of one this process
        granted a moment ago. ``start`` promises it is safe to call more than once, so
        an unguarded recovery would take a live lease and put one entry in two
        devices' hands. The repair itself stays repeatable.
        """
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox)

        await engine.start()
        await engine.start()

        assert outbox.recovered == 1
        assert outbox.reconciled == 2

    async def test_two_overlapping_starts_recover_once_between_them(self) -> None:
        """A bare flag is not a guard across an ``await`` (round 10).

        Both calls read the flag as ``False``; the first recovers and returns, a poll
        leases an entry, and the second resumes its already-started recovery and
        voids that live lease — one entry claimable by a second device, reached
        *through* the guard meant to prevent it. ``start`` is public and documents
        only that it is safe to call more than once, so nothing in this class
        excludes the overlap; the hub's step 4/step 6 ordering is a fact about
        ``service/hub.py`` and not a property callers of this method inherit.
        """
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox)

        await asyncio.gather(engine.start(), engine.start())

        assert outbox.recovered == 1


class TestABudgetTheClockCannotAddIsHonoured:
    """ADR-0135 §1: an accepted duration is taken "at its whole configured length".

    The hub "does not cut the waiting short because of the span's size, or because
    some quantity derived from it cannot be represented", and neither clamps nor
    refuses on that ground — §1 names both failures, and this branch shipped each of
    them in turn before the ADR was written.
    """

    async def test_a_maximal_ceiling_polled_at_its_own_ceiling_is_answered(self) -> None:
        """§5a bounds the budget below and not above, so this budget is in range.

        ADR-0135 §1: neither a raw ``OverflowError`` nor a refusal is available here —
        "representability is the implementation's problem and is never part of the
        answer the caller or the operator gets".

        **An entry is waiting, deliberately.** Honouring a budget of ``timedelta.max``
        against an *empty* outbox means parking for the rest of representable time,
        which is the correct reading of it rather than something a case can await —
        the assertion available is that the poll reaches its answer at all.
        """
        outbox = FakeNotificationOutbox(now=lambda: NOW)
        await outbox.offer(_candidate())
        engine = _wired(Harness(), outbox, max_notification_budget=timedelta.max)

        delivery = await engine.next_notification(budget=timedelta.max)

        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_a_maximal_budget_still_applies_its_acknowledgement(self) -> None:
        """The acknowledgement lands, where a refusal would have discarded it.

        A second entry is waiting so the maximal budget is answered at once rather
        than parked — the poll under test is the one that both retires and selects.
        """
        outbox = FakeNotificationOutbox(now=lambda: NOW)
        await outbox.offer(_candidate())
        await outbox.offer(_candidate("k2"))
        held = await outbox.claim()
        assert held is not None
        engine = _wired(Harness(), outbox, max_notification_budget=timedelta.max)

        delivery = await engine.next_notification(
            acknowledging=held.delivery_id, budget=timedelta.max
        )

        assert delivery is not None
        assert delivery.notification.candidate_key == "k2"
        # The first entry was retired by the acknowledgement, so its key is free.
        assert await outbox.offer(_candidate()) is NotificationEnqueue.ENQUEUED

    async def test_the_whole_configured_budget_reaches_the_wait(self) -> None:
        """ADR-0135 §2: the remaining wait is "its ``budget`` less the time elapsed
        since that poll began", so the whole span reaches the wait.

        The waiting itself is not observable — a maximal budget parks for the rest of
        representable time — but the span the poll *asks* for is, and that is where a
        clamp would show. On this engine's fixed clock no time elapses, so what the
        wait is handed is the configured budget exactly.
        """
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox, max_notification_budget=timedelta.max)

        assert await engine.next_notification(budget=timedelta.max) is None

        assert outbox.waited == [timedelta.max]

    async def test_an_out_of_range_budget_is_still_refused(self) -> None:
        """The discriminating half: §4's own refusal is untouched."""
        engine = _wired(Harness(), FakeNotificationOutbox(), max_notification_budget=timedelta(60))

        with pytest.raises(NotificationBudgetError):
            await engine.next_notification(budget=timedelta(61))

    async def test_the_fakes_lease_is_honoured_the_same_way(self) -> None:
        """Parity: the canonical fake carries a maximal lease rather than refusing."""
        outbox = FakeNotificationOutbox(now=lambda: NOW, lease=timedelta.max)
        await outbox.offer(_candidate())

        assert await outbox.claim() is not None
        assert await outbox.claim() is None


class _ParkingWaitOutbox(FakeNotificationOutbox):
    """The canonical outbox, signalling when a poll parks in its wait and what ends it.

    ``next_notification`` spends nearly all of a poll's life inside
    ``wait_for_arrival``, and that is the state ADR-0131 §2a's "close detected
    before that step runs" describes. A case aiming a cancel at it has to know the
    poll got there — a sleep only makes it likely — and has to know the cancel
    reached *inside* the park rather than merely ending the awaiting task, which is
    precisely what an unconditional shield would leave true.

    So both edges are signalled: ``wait_entered`` on the way in, ``wait_cancelled``
    where the wait unwinds cancelled. Everything else is the canonical fake's, so
    the entry the case goes on to assert about is held by a contract-correct outbox
    rather than by a stub.
    """

    def __init__(self) -> None:
        """An empty outbox on the fixed clock, with nobody parked and nothing cancelled."""
        super().__init__(now=lambda: NOW)
        self.wait_entered = asyncio.Event()
        self.wait_cancelled = asyncio.Event()

    async def wait_for_arrival(
        self,
        timeout: timedelta,  # noqa: ASYNC109 — the caller's own poll budget (ADR-0029 §4)
    ) -> bool:
        """Park as the canonical fake does, announcing the entry and any cancellation."""
        self.wait_entered.set()
        try:
            return await super().wait_for_arrival(timeout)
        except asyncio.CancelledError:
            self.wait_cancelled.set()
            raise


class _ParkingClaimOutbox(RecordingOutbox):
    """An outbox whose ``claim`` parks, so a case can cancel *inside* the one step.

    ADR-0131 §2a makes selection, minting and leasing indivisible, and the only way
    to show a shield actually holds is to cancel while the step is running.
    """

    def __init__(self) -> None:
        """Start with nobody claiming and nobody acknowledging."""
        super().__init__()
        self.claim_entered = asyncio.Event()
        self.release_claim = asyncio.Event()
        self.claim_completed = False
        self.ack_entered = asyncio.Event()
        self.release_ack = asyncio.Event()
        self.ack_completed = False

    async def claim(self) -> NotificationDelivery | None:
        """Park mid-step, then finish — recording that it was allowed to."""
        self.claim_entered.set()
        await self.release_claim.wait()
        self.claim_completed = True
        return None

    async def acknowledge(self, delivery_id: str) -> None:
        """Park mid-retirement, so a cancel can be aimed inside it."""
        self.ack_entered.set()
        await self.release_ack.wait()
        self.ack_completed = True
        self.calls.append(f"acknowledge:{delivery_id}")


class TestACancelledPollHonoursSection2a:
    """§2a: a close before the selection takes no entry; during or after, the lease stands.

    These drive the **production** ``Engine.next_notification``, because that is
    where the property lives: the wire cancels its dispatch task, and a dispatch task
    is a coroutine awaiting this method, so ``task.cancel()`` here is exactly what a
    disconnect does. ``tests/wire``'s ``_PollingEngine`` overrides the method with a
    directly awaitable park, so it can only show the wire *issues* the cancel — never
    that the engine honours it.
    """

    async def test_a_cancel_while_parked_leaves_the_notification_for_the_next_poll(
        self,
    ) -> None:
        """§2a: "A close detected before that step runs cancels the poll and takes no entry."

        The failure this guards is the one an unconditional shield produced: the poll
        outlived its connection, so a notification arriving afterwards was claimed and
        leased for a device that had already gone, and the owner's next poll found
        nothing. The entry has to survive the dead poll.

        **Both halves are signalled rather than timed**, which is what keeps it a
        guard on other hardware. It reached the park on ``await asyncio.sleep(0.05)``
        and gave a surviving poll another ``0.05`` to take the entry, and neither
        number is a fact about anything: on a loaded loop the cancel could land
        before ``wait_for_arrival`` was ever entered, and the case then passed
        because nothing parked rather than because the cancellation was honoured. It
        could not fail loudly; it would just stop discriminating.

        So the park is awaited on the double's own ``wait_entered``, and the cancel
        is then proven to have landed *in* it on ``wait_cancelled`` — the assertion
        that actually separates this from an unconditional shield, under which
        ``await poll`` raises just the same while the poll's own wait runs on. That
        proof is also what retires the second sleep: it said "no poll survived" by
        giving one time to act, where the cancelled wait says the poll is unwinding,
        so the ``claim`` below asserts against a settled outbox rather than a
        hopefully-quiet one. The two bounds left are failure bounds — reached only
        when the property is already broken — and are the ones the sibling cases use.
        """
        outbox = _ParkingWaitOutbox()
        engine = _wired(Harness(), outbox)
        poll = asyncio.ensure_future(engine.next_notification(budget=timedelta(seconds=30)))
        await asyncio.wait_for(outbox.wait_entered.wait(), 2)

        poll.cancel()
        with pytest.raises(asyncio.CancelledError):
            await poll
        # The cancel reached *inside* the park rather than only ending the awaiting
        # task, which is the whole property: an unconditionally shielded poll would
        # raise here too, having left its own wait running.
        await asyncio.wait_for(outbox.wait_cancelled.wait(), 2)

        # The notification arrives *after* the disconnect, which is the reviewer's
        # own scenario: a shielded poll would still be parked to receive it.
        await outbox.offer(_candidate())

        delivery = await outbox.claim()
        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_a_cancel_inside_the_claim_still_completes_the_step(self) -> None:
        """§2a: selection, mint and lease "are one indivisible step".

        The other half, and the reason the poll is not simply left cancellable
        throughout: a cancel landing *inside* the step would tear it. §2a prices that
        deliberately — a close during or after the selection leaves the lease
        standing and the entry returns when it expires, "the cost the lease exists to
        carry".
        """
        outbox = _ParkingClaimOutbox()
        engine = _wired(Harness(), outbox)
        poll = asyncio.ensure_future(engine.next_notification(budget=timedelta(seconds=30)))
        await asyncio.wait_for(outbox.claim_entered.wait(), 2)

        poll.cancel()
        outbox.release_claim.set()
        with pytest.raises(asyncio.CancelledError):
            await poll
        await asyncio.sleep(0.05)

        assert outbox.claim_completed is True

    async def test_a_cancel_before_the_acknowledgement_does_not_half_retire(self) -> None:
        """The acknowledgement is mutating and pre-selection, so it takes the same shield.

        A cancel arriving mid-retirement would leave the entry dismissed in one store
        and standing in the other, which is the tear §3b's ordering exists to prevent.
        So the cancel is aimed *inside* the acknowledgement here — asserting only that
        it ran before the claim would pass whether or not it was shielded, since
        nothing cancels in that gap.
        """
        outbox = _ParkingClaimOutbox()
        engine = _wired(Harness(), outbox)
        poll = asyncio.ensure_future(
            engine.next_notification(acknowledging="d-1", budget=timedelta(seconds=30))
        )
        await asyncio.wait_for(outbox.ack_entered.wait(), 2)

        poll.cancel()
        outbox.release_ack.set()
        outbox.release_claim.set()
        with pytest.raises(asyncio.CancelledError):
            await poll
        await asyncio.sleep(0.05)

        assert outbox.ack_completed is True


class _Advancing:
    """A clock a case moves, so a lease can expire while a poll is parked."""

    def __init__(self, at: datetime = NOW) -> None:
        """Start at ``at``."""
        self._at = at

    def __call__(self) -> datetime:
        """The current reading."""
        return self._at

    def advance(self, by: timedelta) -> None:
        """Move it forward."""
        self._at += by


class TestAPollTerminatesAndWakesThroughTheEngine:
    """The poll loop driven through ``Engine.next_notification``, not around it.

    **This is the guard the branch was missing, and its absence is why three
    regressions in a row survived their own round.** The acknowledgement's ordering,
    the deleted §2a cases, and the lease-expiry wake's spin were each introduced by
    the fix for the finding before it, and each stayed green because the new cases
    drove the outbox seam directly while the defect lived in the *loop* around it.
    ``wait_for_arrival``'s contract only makes sense in terms of what the loop does
    with its answer, so that is where it is now held.
    """

    async def test_a_frozen_clock_behind_a_lease_still_ends_the_poll(self) -> None:
        """A poll that cannot be satisfied spends its budget and answers ``None``.

        The entry is leased and the outbox's clock never advances, so it never becomes
        claimable. The loop must still terminate: ``wait_for_arrival`` reporting an
        availability hint it cannot honour turns this into an unbounded spin, one
        iteration per lease horizon, and the outer ``wait_for`` is what makes that
        show up as a failure instead of a hung suite.
        """
        outbox = FakeNotificationOutbox(now=lambda: NOW, lease=timedelta(milliseconds=50))
        await outbox.offer(_candidate())
        assert await outbox.claim() is not None  # leased to a device that goes quiet
        engine = _wired(Harness(), outbox)

        answer = await asyncio.wait_for(
            engine.next_notification(budget=timedelta(milliseconds=200)), 3
        )

        assert answer is None

    async def test_a_lease_expiring_under_a_parked_poll_is_answered_promptly(self) -> None:
        """§1: the hub answers "the moment it has one", and an expiry is such a moment.

        The other half, and the one that keeps the termination fix from being bought
        by reverting the wake: the clock moves past the lease while the poll is parked,
        so the entry becomes claimable and the poll must answer well inside a budget
        far longer than the lease.
        """
        clock = _Advancing()
        outbox = FakeNotificationOutbox(now=clock, lease=timedelta(milliseconds=50))
        await outbox.offer(_candidate())
        assert await outbox.claim() is not None
        engine = _wired(Harness(), outbox)

        async def expire() -> None:
            await asyncio.sleep(0.02)
            clock.advance(timedelta(seconds=1))

        delivery, _ = await asyncio.gather(
            asyncio.wait_for(engine.next_notification(budget=timedelta(seconds=30)), 3),
            expire(),
        )

        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"

    async def test_a_departing_lease_does_not_consume_the_only_expiry_wake(self) -> None:
        """Two leases, and the earlier one belongs to an entry nobody can be given.

        A departing entry's lease expiring makes *nothing* available, so waking for it
        and then settling down for the rest of the budget loses the live entry behind
        it: the second lease expires with no event and the poll answers ``None``
        although the hub had a notification — §1's "the moment it has one" again. The
        horizon must skip a departing entry, and a wake that finds nothing must keep
        looking rather than give up for the remainder.
        """
        clock = _Advancing()
        outbox = FakeNotificationOutbox(now=clock, lease=timedelta(milliseconds=50))
        # A perishes at +40 ms, *before* its own lease runs out at +50 ms, so its
        # expiry frees nobody. B is leased later and runs to +80 ms.
        await outbox.offer(
            _candidate().model_copy(update={"expires_at": NOW + timedelta(milliseconds=40)})
        )
        await outbox.offer(_candidate("k2"))
        assert await outbox.claim() is not None  # A, leased at +0
        clock.advance(timedelta(milliseconds=30))
        assert await outbox.claim() is not None  # B, leased at +30
        clock.advance(timedelta(milliseconds=15))  # +45: A departing, both still leased
        assert await outbox.claim() is None  # and this clears the arrival event
        engine = _wired(Harness(), outbox)

        async def run_the_clock() -> None:
            # Roughly one-to-one with real time, so a horizon spent in real seconds
            # lands where the outbox's own clock says it should.
            for _ in range(200):
                await asyncio.sleep(0.005)
                clock.advance(timedelta(milliseconds=5))

        poll = asyncio.ensure_future(
            asyncio.wait_for(engine.next_notification(budget=timedelta(seconds=5)), 2)
        )
        ticking = asyncio.ensure_future(run_the_clock())
        delivery = await poll
        ticking.cancel()

        assert delivery is not None
        assert delivery.notification.candidate_key == "k2"

    async def test_an_arrival_under_a_parked_poll_is_answered_promptly(self) -> None:
        """The enqueue wake, held at the loop level too — the case that always worked."""
        outbox = FakeNotificationOutbox(now=lambda: NOW)
        engine = _wired(Harness(), outbox)

        async def enqueue() -> None:
            await asyncio.sleep(0.02)
            await outbox.offer(_candidate())

        delivery, _ = await asyncio.gather(
            asyncio.wait_for(engine.next_notification(budget=timedelta(seconds=30)), 3),
            enqueue(),
        )

        assert delivery is not None

    async def test_an_empty_outbox_spends_the_budget_and_answers_nothing(self) -> None:
        """The plainest termination: nothing leased, nothing arriving, budget spent."""
        outbox = FakeNotificationOutbox(now=lambda: NOW)
        engine = _wired(Harness(), outbox)

        answer = await asyncio.wait_for(
            engine.next_notification(budget=timedelta(milliseconds=100)), 3
        )

        assert answer is None


class TestAnUnwiredOutboxRefusesLegibly:
    """A deployment that composed none delivers nothing, and says so."""

    async def test_a_poll_with_no_outbox_is_a_configuration_error(self) -> None:
        """ "No outbox is composed" and "nothing is waiting" are different facts.

        The shape ``notifications`` already takes when no notification store is
        wired: an empty answer would tell a device the outbox is empty when in
        truth the hub cannot deliver at all.
        """
        engine = _wired(Harness())

        with pytest.raises(ConfigurationError, match="no notification outbox is wired"):
            await engine.next_notification(budget=timedelta(0))

    async def test_the_refusal_precedes_no_state_change(self) -> None:
        """The budget is still judged first, so the two refusals cannot disagree."""
        engine = _wired(Harness())

        with pytest.raises(NotificationBudgetError):
            await engine.next_notification(budget=timedelta(seconds=-1))


class TestThePollTerminates:
    """The wait's timeout is what ends a poll, not the clock alone."""

    async def test_an_empty_poll_with_a_budget_ends_on_the_waits_timeout(self) -> None:
        """A wait that ran out ends the poll rather than sending it round again.

        **Trusting the clock alone is what made this a spin.** The engine's
        deadline is read from an injected clock, and the tree's dominant test idiom
        freezes one — so a loop that re-read, found nothing and asked to wait again
        would never reach its deadline at all. The timeout is the one answer a wait
        can be trusted for, so it is what ends the poll.
        """
        outbox = RecordingOutbox()
        engine = _wired(Harness(), outbox)

        assert await engine.next_notification(budget=timedelta(seconds=30)) is None

        assert outbox.calls == ["claim", "wait"]

    async def test_an_empty_poll_against_the_canonical_fake_ends(self) -> None:
        """The same, through the fake a consumer actually holds.

        Bounded by the budget rather than by the clock, so it terminates on a
        frozen one — which is what a canonical fake owes its consumers.
        """
        engine = _wired(Harness(), FakeNotificationOutbox(now=lambda: NOW))

        assert await engine.next_notification(budget=timedelta(milliseconds=20)) is None

    async def test_an_arrival_between_the_claim_and_the_wait_is_not_lost(self) -> None:
        """The wake is armed by the claim that found nothing, not by the wait.

        An arrival landing between a poll's empty ``claim`` and its call to
        ``wait_for_arrival`` used to be erased: the event was already set, the wait
        cleared it, and the poll slept out its whole budget with an entry available
        the whole time — answering ``None`` while the hub had something, which is
        the one thing ADR-0131 §1 says a poll must not do.
        """
        outbox = FakeNotificationOutbox(now=lambda: NOW)
        engine = _wired(Harness(), outbox)
        # The claim that finds nothing is what arms the wake, so an offer taken
        # before any wait begins is still visible to the next one.
        assert await outbox.claim() is None
        await outbox.offer(_candidate())

        delivery = await engine.next_notification(budget=timedelta(seconds=5))

        assert delivery is not None

    async def test_an_arrival_during_the_wait_is_delivered(self) -> None:
        """The discriminating half: a wake sends the poll back for the re-read.

        A loop that ended on *every* wait would answer nothing to a notification
        that arrived one millisecond into a five-minute budget.
        """
        import asyncio  # noqa: PLC0415 — the scheduling is the subject

        outbox = FakeNotificationOutbox(now=lambda: NOW)
        engine = _wired(Harness(), outbox)

        async def enqueue() -> None:
            await asyncio.sleep(0.01)
            await outbox.offer(_candidate())

        delivery, _ = await asyncio.gather(
            engine.next_notification(budget=timedelta(seconds=5)), enqueue()
        )

        assert delivery is not None
        assert delivery.notification.candidate_key == "k1"


class TestForgettingWithdrawsBeforeItDeletes:
    """ADR-0131 §3a: the delete right reaches the outbox, and the order is forced."""

    async def test_forget_notification_withdraws_the_entry_first(self) -> None:
        """§3a: "No lane may delete a record whose entry it has not already
        withdrawn."

        Deleting first would leave an entry whose record is gone — not departing,
        not expired, undetectably stale — and the next poll would deliver a
        notification about something the user had deleted.
        """
        outbox = RecordingOutbox()
        harness = Harness()
        store = _records()
        held = await _held(store)
        engine = _wired(
            harness, outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        await engine.forget_notification(held)

        assert outbox.calls == [f"withdraw:{held}"]

    async def test_a_forgotten_notification_is_no_longer_delivered(self) -> None:
        """The end-to-end property, through a real outbox rather than a recorder.

        This is the case the ordering exists for: an entry already enqueued for an
        `INTERRUPT` record, deleted by the user, and then not delivered.
        """
        store = _records()
        await store.set_preferences(
            NotificationPreferences(
                reaches=(
                    ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),
                )
            )
        )
        subject = _candidate()
        ruled = await store.admit(
            subject.model_copy(update={"expires_at": NOW + timedelta(hours=2)}),
            home=RecordHome.owners(),
            policy=FakeNotificationPolicy(),
            placement=OWNERS_SCORE,
        )
        assert ruled.notification_id is not None
        outbox = FakeNotificationOutbox(records=store, now=lambda: NOW)
        await outbox.offer(subject.model_copy(update={"expires_at": NOW + timedelta(hours=2)}))
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        assert await engine.forget_notification(ruled.notification_id) is True

        assert await engine.next_notification(budget=timedelta(0)) is None

    async def test_dismiss_notification_withdraws_the_entry(self) -> None:
        """ADR-0131 §3: the owner's dismissal reaches the outbox, and must.

        §3 makes an entry departing when its record "has ceased to be actionable",
        and names the two causes the seam can decide locally — it gave the entry up,
        or the candidate expired. An owner's dismissal is neither, which is why §3
        rules that route "arrives as §3a's withdrawal — **the disposing act calls
        the seam** rather than the seam polling for it".
        """
        store = _records()
        await store.set_preferences(
            NotificationPreferences(
                reaches=(
                    ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),
                )
            )
        )
        subject = _candidate().model_copy(update={"expires_at": NOW + timedelta(hours=2)})
        ruled = await store.admit(
            subject,
            home=RecordHome.owners(),
            policy=FakeNotificationPolicy(),
            placement=OWNERS_SCORE,
        )
        assert ruled.notification_id is not None
        outbox = FakeNotificationOutbox(records=store, now=lambda: NOW)
        await outbox.offer(subject)
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        assert await engine.dismiss_notification(ruled.notification_id) is True

        assert await engine.next_notification(budget=timedelta(0)) is None

    async def test_dismissing_without_an_outbox_still_dismisses(self) -> None:
        """The CLI's engine serves no poll, so it has no entry to withdraw."""
        store = _records()
        engine = _wired(
            Harness(), None, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        assert await engine.dismiss_notification("nothing") is False

    async def test_forgetting_without_an_outbox_still_deletes(self) -> None:
        """The CLI's engine serves no poll, so it has no entry to withdraw."""
        store = _records()
        engine = _wired(
            Harness(), None, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        assert await engine.forget_notification("nothing") is False


class TestReconsiderationHandsOffAtOnce:
    """ADR-0131 §3b: the live handoff is the primary path, on this path too."""

    async def test_a_reconsidered_interrupt_reaches_the_outbox(self) -> None:
        """§3b names this call site: "It is also the reconsideration path's answer
        without a second clause."

        Without it the notification the user's own setting change made actionable
        waits for a restart — which is exactly what §3b forbids reconciliation from
        being, "a repair that is also the primary path being a design where the
        ordinary case waits on a restart".
        """
        store = _records()
        subject = _candidate().model_copy(update={"expires_at": NOW + timedelta(hours=2)})
        ruled = await store.admit(
            subject,
            home=RecordHome.owners(),
            policy=FakeNotificationPolicy(),
            placement=OWNERS_SCORE,
        )
        assert ruled.kind is not None
        outbox = RecordingOutbox()
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )
        # Raising the class is the act that makes the held record due and
        # re-rules it to INTERRUPT.
        await engine.set_notification_preferences(
            NotificationPreferences(
                reaches=(
                    ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),
                )
            )
        )

        assert await engine.reconsider_notifications() >= 1

        assert f"offer:{subject.candidate_key}" in outbox.calls

    async def test_a_reconsideration_that_still_holds_offers_nothing(self) -> None:
        """The discriminating half: only an ``INTERRUPT`` is handed off.

        A record re-ruled and still held has earned no contact, and offering it
        would put a notification in the outbox that ADR-0130 §5 never ruled
        deliverable.
        """
        store = _records()
        subject = _candidate().model_copy(update={"expires_at": NOW + timedelta(hours=2)})
        await store.admit(
            subject,
            home=RecordHome.owners(),
            policy=FakeNotificationPolicy(),
            placement=OWNERS_SCORE,
        )
        outbox = RecordingOutbox()
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        await engine.reconsider_notifications()

        assert not [call for call in outbox.calls if call.startswith("offer:")]


class TestADisposalWithdrawsBeforeItCommits:
    """ADR-0131 §3, §3a: the ordering, and what each failure leaves behind."""

    async def test_dismissal_withdraws_before_the_record_is_dismissed(self) -> None:
        """The withdrawal performs the dismissal, so nothing can land between them.

        Dismissing first and withdrawing afterwards committed the record's
        dismissal and only then reached the outbox — so a withdrawal that failed
        left a non-actionable record beside an unmarked, still selectable entry,
        and the next poll delivered a notification the owner had dismissed.
        """
        outbox = RecordingOutbox()
        store = _records()
        held = await _held(store)
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        assert await engine.dismiss_notification(held) is True

        assert outbox.calls == [f"withdraw:{held}"]

    async def test_a_failing_withdrawal_dismisses_nothing(self) -> None:
        """§3a: the record is not reported dismissed when the outbox refused.

        The engine declares ``NotificationOutboxError`` on this method for exactly
        this path (ADR-0085 §9), and the store is never asked — so a retry is safe
        and nothing is half-done.
        """
        outbox = RecordingOutbox()
        outbox.withdrawal_fails = True
        store = _records()
        held = await _held(store)
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        with pytest.raises(NotificationOutboxError):
            await engine.dismiss_notification(held)
        (record,) = await store.held(limit=1)
        assert record.dismissed_at is None

    async def test_a_record_with_no_entry_falls_through_to_the_store(self) -> None:
        """The ordinary case: never offered, so there is nothing to withdraw."""
        outbox = RecordingOutbox()
        outbox.withdrew = False
        store = _records()
        held = await _held(store)
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        assert await engine.dismiss_notification(held) is True

        assert outbox.calls == [f"withdraw:{held}"]

    async def test_an_id_the_store_does_not_hold_reaches_no_outbox(self) -> None:
        """ADR-0385 §5:2, §5:3: the outbox judges no home, so only a record the owner's
        sight sees is withdrawn; any other id is answered as one never written, and the
        outbox is not reached."""
        outbox = RecordingOutbox()
        store = _records()
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        assert await engine.dismiss_notification("never-written") is False
        assert await engine.forget_notification("never-written") is False

        assert outbox.calls == []

    async def test_a_failing_withdrawal_destroys_nothing(self) -> None:
        """§3a: "No lane may delete a record whose entry it has not already
        withdrawn." """
        outbox = RecordingOutbox()
        outbox.withdrawal_fails = True
        store = _records()
        held = await _held(store)
        engine = _wired(
            Harness(), outbox, notifications=store, notification_policy=FakeNotificationPolicy()
        )

        with pytest.raises(NotificationOutboxError):
            await engine.forget_notification(held)
        assert await store.get(held) is not None


class TestTheFakeEngineDisposesLikeTheRealOne:
    """The canonical fake may not deliver what it has dismissed or deleted."""

    async def test_the_fake_does_not_deliver_a_dismissed_notification(self) -> None:
        """A fake that updated only the record store would certify consumers
        against a contract the shipped engine does not have."""
        engine = FakeAssistantEngine()
        # **Real-clock-relative, because this engine's notification surface takes no
        # injected clock** (#970). A fixed ``NOW + 2 hours`` is a fuse: ADR-0130 §5
        # admits a candidate only while it is perishable, so the case passes when it
        # is written and rules ``DROP``/``EXPIRED`` two hours later, on a wall clock
        # nobody touched. Every other case here injects ``NOW`` instead.
        subject = _candidate().model_copy(
            update={"expires_at": datetime.now(UTC) + timedelta(hours=2)}
        )
        ruled = await engine.notification_store.admit(
            subject,
            home=RecordHome.owners(),
            policy=FakeNotificationPolicy(),
            placement=OWNERS_SCORE,
        )
        assert ruled.notification_id is not None
        await engine.notification_outbox.offer(subject)

        await engine.dismiss_notification(ruled.notification_id)

        assert await engine.next_notification(budget=timedelta(0)) is None

    async def test_the_fake_does_not_deliver_a_forgotten_notification(self) -> None:
        """The same for the delete right (ADR-0004 §6, ADR-0131 §3a)."""
        engine = FakeAssistantEngine()
        # **Real-clock-relative, because this engine's notification surface takes no
        # injected clock** (#970). A fixed ``NOW + 2 hours`` is a fuse: ADR-0130 §5
        # admits a candidate only while it is perishable, so the case passes when it
        # is written and rules ``DROP``/``EXPIRED`` two hours later, on a wall clock
        # nobody touched. Every other case here injects ``NOW`` instead.
        subject = _candidate().model_copy(
            update={"expires_at": datetime.now(UTC) + timedelta(hours=2)}
        )
        ruled = await engine.notification_store.admit(
            subject,
            home=RecordHome.owners(),
            policy=FakeNotificationPolicy(),
            placement=OWNERS_SCORE,
        )
        assert ruled.notification_id is not None
        await engine.notification_outbox.offer(subject)

        await engine.forget_notification(ruled.notification_id)

        assert await engine.next_notification(budget=timedelta(0)) is None
