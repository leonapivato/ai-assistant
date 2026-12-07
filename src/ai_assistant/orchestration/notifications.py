"""The notification write path: rule through the store, then hand off (ADR-0130 §3).

ADR-0130 §3's seam, concrete at last. Until a producer existed there was nothing
to hold it — ``app/composition.py`` said so in as many words — and the seam
therefore lived only as a Protocol and a canonical fake. ADR-0132's producer was
the first holder, and this module is what it held.

**Nothing holds it while ADR-0416 stands.** The upcoming-event producer and the
engine's reconsideration, the two ruling paths named below, are removed (ADR-0416
§3:1, §5:1), so no notification is ruled and the store receives nothing new. The
stage, the pick and the handoff stay as ADR-0130 §3 and ADR-0131 §3b build them, for
the producer a later decision returns (§5:2).

**Two clauses meet here and neither is this module's own.** ADR-0130 §3 requires
that the duplicate lookup, the cap check, the budget read, the ruling and the
write are **one atomic act in the store**, so this stage's job is to hold the
policy and hand it to the store — never to sequence those steps itself. A writer
that read the state, ruled, and then wrote would satisfy every word of §3 except
the one that matters. And ADR-0131 §3b makes the **live handoff the primary
path**: "When a ``NotificationWriter`` call returns an actionable ``INTERRUPT``
disposition, the same call path calls ``NotificationOutbox.offer`` with that
candidate before it returns to the producer." That call path is this one, and
#964 is the record of it having had nowhere to land until now.

**The handoff is spelled once and was used twice** (:func:`hand_off`). The engine's
reconsideration path ruled a held record to ``INTERRUPT`` through the same store
and owed the same handoff — §3b: "It is also the reconsideration path's answer
without a second clause… so the same handoff runs" — and two copies of a
four-line rule are two places for it to drift.

**Each ruling is handed the policy of its person's zone** (ADR-0338 §3:6, as §13 reads
it over ADR-0130 §6:4): quiet windows are read in the zone of the person a notification
is for, and in ``Settings.timezone`` where theirs is empty. A policy's zone stays a
construction-time property of the instance, as ``NotificationPolicy`` requires, so what
varies is *which* instance a ruling is handed: :class:`RulingPolicy` reads the zone just
before each ruling and picks the hub's policy or one built for that zone. Both ruling
paths, this stage's and the engine's reconsideration, pick through it, each reading the
zone through the person-model store bound to its run's sight
(:meth:`RulingPolicy.pick_through`, ADR-0384 §7:1, ADR-0388 §7:1). It holds no store.

**The upcoming-event producer's reads and writes are a run's** (ADR-0388 §7:1). For each
offer, code takes the run of the domain its source's home is in (ADR-0383 §4:3),
:func:`~ai_assistant.orchestration.upkeep.upkeep_run`, where every run's sight is made
(ADR-0388 §9): in this milestone the owner's. The zone is read through the person-model
store, and the ruling written through the notification store, each bound to that sight by
the holder (:class:`~ai_assistant.orchestration.bound_stores.BoundStores`), so the cap and
the duplicate lookup are figures of every notification of the home the record lands in,
and of no other (§7:2, §6:1). Where the stores only count, each read answers as the
unbound store's and writes its count event, its reader ``run`` (ADR-0383 §11:1). It is
still no upkeep job, and what it reads to find what is coming is its source (§7:1).

Nothing concrete is imported: the store, the policy and the outbox all arrive by
injection and are seen only through their Protocols (CLAUDE.md golden rule 1).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

import structlog

from ai_assistant.core.errors import NotificationStoreError, PersonModelStoreError
from ai_assistant.core.protocols import NotificationPolicy
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    NotificationDispositionKind,
    Placement,
    home_score,
    rule_score,
)
from ai_assistant.orchestration.person_block import person_zone
from ai_assistant.orchestration.upkeep import upkeep_run
from ai_assistant.orchestration.work_facts import source_home

if TYPE_CHECKING:
    from ai_assistant.core.protocols import NotificationOutbox, PersonModelStore
    from ai_assistant.core.types import NotificationCandidate, NotificationDisposition
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores

_log = structlog.get_logger(__name__)

#: Builds the policy whose quiet windows are read in one zone: the composition root's,
#: over the concrete policy it holds (ADR-0338 §3:6).
type PolicyForZone = Callable[[ZoneInfo], NotificationPolicy]


class RulingPolicy:
    """The policy one ruling is handed, in its person's zone (ADR-0338 §3:6).

    **Whose notification it is.** A candidate names no person, and the person-model store
    holds one, the owner (§2:1), so every notification is the owner's: a producer notices
    for the user, from a source the owner connected (§2:2's third limb). A second person's
    notifications wait on the members decision (#691), which is where a candidate would
    gain whose it is.

    **Read just before each ruling, never cached**, so a zone the person changes governs
    the next ruling with no restart. A record already held keeps the ``reconsider_at`` its
    ruling computed in the zone then set, and is re-ruled in the new one when it falls due:
    no setting write re-rules on a zone (ADR-0130 §6:7 names three standing settings, and
    a profile field is none of them).

    **A store fault rules nothing.** Where the person-model store cannot be read,
    :meth:`pick_through` raises and the caller hands no policy to the notification store, so no
    record is written or changed and no unit of budget is spent. It raises the
    ``NotificationStoreError`` every ruling path already declares, chained to the
    person-model store's fault, so ``NotificationWriter``'s failure surface is unchanged:
    the ruling's standing state could not be read, and nothing was ruled. That is the one reading
    that cannot move the person's night: the hub's zone would put their quiet window at
    the wrong hours wherever the two differ, and a guess at their zone is no better. The
    held record stays due and the next reconsideration run tries it again, which ADR-0130
    §5 rules is no fault; a fresh candidate is offered again on the producer's next pass,
    which §8 rules is the normal case.

    **Inert unwired.** With no person-model store, or no factory, every ruling is handed
    the hub's policy, exactly as before the person model.

    **Which store the zone is read through.** The one each ruling hands
    :meth:`pick_through`: the person-model store bound to the sight of the run the ruling
    is part of, the reconsideration's (ADR-0384 §7:1) or the upcoming-event producer's
    (ADR-0388 §7:1). It holds none of its own (ADR-0383 §9:1).
    """

    def __init__(
        self,
        *,
        default: NotificationPolicy,
        policy_for: PolicyForZone | None = None,
    ) -> None:
        """Wire the pick to the hub's policy and the factory.

        Args:
            default: The policy over ``Settings.timezone``, handed to every ruling whose
                person sets no zone, and to every ruling where the factory or the store a
                pick is handed is ``None``.
            policy_for: Builds the policy for a person's zone, or ``None``.
        """
        self._default = default
        self._policy_for = policy_for

    @property
    def default(self) -> NotificationPolicy:
        """The policy over ``Settings.timezone``."""
        return self._default

    async def pick_through(self, people: Bound[PersonModelStore] | None) -> NotificationPolicy:
        """The policy the next ruling is handed, as :meth:`pick_scored_through` picks it.

        Args:
            people: As :meth:`pick_scored_through` takes it.

        Returns:
            The policy.

        Raises:
            NotificationStoreError: As :meth:`pick_scored_through` raises it.
        """
        policy, _ = await self.pick_scored_through(people)
        return policy

    async def pick_scored_through(
        self, people: Bound[PersonModelStore] | None
    ) -> tuple[NotificationPolicy, Placement | None]:
        """The policy the next ruling is handed, the zone read through ``people``, and its score.

        The profile the zone is read from is a record the ruling is written from: what it
        rules, and when the record falls due, turn on it. So the record the ruling writes
        or changes takes the meet with that profile's score (ADR-0393 §4:3, §4:5), which
        this gives back beside the policy, from the one reading that gave the zone.

        Args:
            people: The person-model store the owner's zone is read through, the one
                bound to the ruling's run's sight (ADR-0384 §7:1, ADR-0388 §7:1); ``None``
                where the person model is off, where the hub's policy is handed.

        Returns:
            A policy built for the owner's zone where their profile sets one that
            resolves, and the hub's policy otherwise, or where nothing is wired; and the
            score of the profile read, or ``None`` where none was read.

        Raises:
            NotificationStoreError: If the person-model store cannot be read, chained to
                its ``PersonModelStoreError``. Nothing has been ruled, and the caller
                rules nothing.
        """
        if people is None or self._policy_for is None:
            return self._default, None
        try:
            model = await people.read(OWNER_PERSON_ID)
        except PersonModelStoreError as exc:
            _log.warning("notification_zone_unread", stage="notifications", reason="store_fault")
            msg = (
                "the zone the quiet windows are read in could not be read from the "
                "person-model store, so nothing was ruled (ADR-0338 §3:6)"
            )
            raise NotificationStoreError(msg) from exc
        profile = None if model is None else model.profile
        zone = person_zone(profile, stage="notifications")
        policy = self._default if zone is None else self._policy_for(zone)
        return policy, None if profile is None else profile.placement


async def hand_off(
    outbox: NotificationOutbox | None,
    ruling: NotificationDisposition,
    candidate: NotificationCandidate,
) -> None:
    """Give a freshly ruled ``INTERRUPT`` to the outbox, now (ADR-0131 §3b).

    **The live handoff is the primary path**, and §3b's startup reconciliation is
    a repair for a handoff that did not happen rather than the trigger a
    notification relies on: "a repair that is also the primary path is a design
    where the ordinary case waits on a restart". Without this call, a hub that
    committed a disposition and spent its budget would leave a device sitting on
    an outstanding long poll receiving nothing — which §3b found on its
    forty-ninth round and forbade.

    **A terminal refusal ends the record, and the outbox does that itself.**
    ``offer`` dismisses on ``TOO_LARGE`` and ``KEY_COLLISION`` (§3b), so no
    refusal leaves an actionable record with no entry and nothing further is owed
    here. The outcome is deliberately not read: acting on it here would be a
    second author of a rule the seam already keeps, sited where a partial copy
    could disagree with it.

    **A ``NotificationOutboxError`` propagates**, which is §3b's own answer: no
    custody transferred, the record stays actionable, and the next reconciliation
    offers it. The failure reaches the caller rather than being absorbed.

    Args:
        outbox: Where a ruled interruption goes, or ``None`` where the deployment
            composed none. **A deployment with no outbox hands off nothing**,
            which is the CLI's case: it serves no poll, so there is nowhere for a
            notification to go.
        ruling: What the store ruled. Anything but ``INTERRUPT`` is left alone —
            a ``DROP`` wrote no record and a ``HOLD`` is not contact.
        candidate: The candidate that was ruled, carried rather than looked up:
            this path already holds both halves, which is why §3b puts the handoff
            here and needs no scheduler to exist.

    Raises:
        NotificationOutboxError: If the enqueue could not commit.
    """
    if outbox is None:
        return
    if ruling.kind is not NotificationDispositionKind.INTERRUPT:
        return
    await outbox.offer(candidate)


class NotificationWriteStage:
    """ADR-0130 §3's one producer seam, over a store, a policy and an outbox.

    Deliberately thin, and the thinness is the contract's shape rather than a
    shortcut: §3 puts the whole ruling inside the store's critical section, so
    what this holds is the policy the store is handed per call, picked per call in
    the zone of the person the notification is for (:class:`RulingPolicy`). It adds
    exactly one thing of its own — ADR-0131 §3b's live handoff, on the way out.

    **It supplies the home the record it may write takes** (ADR-0386 §3:2): no work makes
    a notification, so each is one a producer makes from a source, whose home is that of
    whoever the source belongs to, by the one rule :func:`source_home` reads (ADR-0383
    §4:3). The candidate carries none.

    **It supplies the record's score beside its home** (ADR-0393 §4:2): the home's people
    (§4:3, §4:4), set by derivation at the instant the candidate was noticed, met with the
    score of the profile the ruling's zone was read from, where one was read.

    **It reads and writes by the run of that home's domain** (ADR-0388 §7:1; module
    docstring): it holds the composition root's holder and no store, and asks it for the
    notification store and the person-model store bound to the run's sight.
    """

    def __init__(
        self,
        *,
        stores: BoundStores,
        policy: NotificationPolicy,
        outbox: NotificationOutbox | None,
        policy_for: PolicyForZone | None = None,
        read_zone: bool = False,
    ) -> None:
        """Wire the seam to the holder it writes through, its policy and its outbox.

        Args:
            stores: The composition root's holder that binds stores for a pass (ADR-0383
                §9:1), over the notification store records live in and where §3's
                atomic act happens. That must be the store the façade's
                held-notification surface reads and the store the outbox dismisses
                through — a composition-root obligation no type can express (ADR-0028
                §4): wired to a second store, a ruled notification would be unreadable
                and undismissable through the surfaces the user actually has.
            policy: The deterministic ruling of ADR-0130 §4 and §5. Held here and
                handed to the store per call, never kept by the store: a
                composition that handed the store a policy to keep would be
                describing a different contract.
            outbox: ADR-0131 §3's delivery queue, or ``None`` where the deployment
                composed none. **Required with no default rather than defaulted to
                ``None``**, so a root that means "there is nowhere to deliver"
                says so: an omitted argument and a deliberate absence look
                identical afterwards, and the difference is whether §3b's primary
                path exists at all.
            policy_for: Builds the policy for a person's zone (ADR-0338 §3:6), or
                ``None``, where every ruling is handed ``policy``.
            read_zone: Whether the owner's zone is read before each ruling, through the
                person-model store the holder binds to the run's sight: true where the
                person model is on, which ``stores`` must then hold; false where it is
                off, where every ruling is handed ``policy``.
        """
        self._stores = stores
        self._policies = RulingPolicy(default=policy, policy_for=policy_for)
        self._outbox = outbox
        self._read_zone = read_zone

    async def offer(self, candidate: NotificationCandidate) -> NotificationDisposition:
        """Offer one candidate, hand off what it earned, and report the ruling.

        The order is forced and is not an implementation preference: ADR-0131 §3b
        requires the handoff on "the same call path" **before it returns to the
        producer**, so a producer that received an ``INTERRUPT`` has by then
        already had it enqueued, or has learnt that the enqueue failed.

        Args:
            candidate: What the producer noticed.

        Returns:
            The ruling, naming the condition that decided it and the record it
            produced where ADR-0130 §8 required one.

        Raises:
            ValueError: If the record's score is one no write may carry, or, where the
                store withholds, derives a home the run's sight does not see: a
                candidate of no voice but a stranger's, say, whose record would land in
                the shared things beside a run of the owner's domain. The store refuses
                it before its atomic act (ADR-0388 §6:2): nothing is ruled, written or
                handed off. Counting, the store answers as unbound (§1).
            NotificationStoreError: If the store cannot be read or written, or the
                owner's zone could not be read from the person-model store
                (:class:`RulingPolicy`). Nothing was ruled and nothing was handed
                off, so the person's night is never read in a zone that is not
                theirs, and the producer's next pass offers the candidate again.
            NotificationOutboxError: If the ruling was ``INTERRUPT`` and the
                enqueue could not commit. The record stays actionable and the next
                reconciliation offers it (ADR-0131 §3b).
        """
        home = source_home()
        # ADR-0388 §7:1: the run of the domain the source's home is in, its sight made
        # where every run's is, and both stores bound to it.
        run = upkeep_run(home)
        people = self._stores.people(run.sight) if self._read_zone else None
        policy, zone_score = await self._policies.pick_scored_through(people)
        store = self._stores.notifications(run.sight)
        # ADR-0393 §4:3, §4:4: a notification is brought in outside any work, so its record
        # is scored for its home's people, set by the write's rule at the one instant this
        # path holds, when its producer noticed it; met with the score of the profile its
        # ruling's zone was read from, where one was.
        # ADR-0417 §6, §9's conversion: what the rule gives is a placement alone, values
        # code sets, so it is the hub's stamp with that placement's people as its viewers,
        # taken together with the candidate's score by the store (``rule_score``).
        placement = home_score(home, at=candidate.noticed_at)
        if zone_score is not None:
            placement = Placement.narrowest_of((placement, zone_score))
        # ADR-0388 §6:2: the store bound to the run's sight and withholding makes the write
        # only where that sight sees the home the record lands in, the one its score
        # derives (ADR-0417 §9); counting, it answers as unbound (§1).
        ruling = await store.admit(candidate, score=rule_score(placement), policy=policy)
        await hand_off(self._outbox, ruling, candidate)
        return ruling


__all__ = [
    "NotificationWriteStage",
    "PolicyForZone",
    "RulingPolicy",
    "hand_off",
]
