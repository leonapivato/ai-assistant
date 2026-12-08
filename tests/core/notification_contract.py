"""Shared conformance suites for the three notification Protocols (ADR-0130 §9).

Every implementation of :class:`~ai_assistant.core.protocols.NotificationPolicy`,
:class:`~ai_assistant.core.protocols.NotificationWriter` and
:class:`~ai_assistant.core.protocols.NotificationStore` must pass its suite here
(``CONTRIBUTING.md`` -> "Protocol conformance suites"). A concrete test
subclasses the suite and supplies its fixtures.

**§9 enumerates what these must assert, and the list is normative there.** Every
clause of it is a way two implementations could answer the same call differently
while both looking correct, and several are guarantees some other section states
*unconditionally* — the cap refusing at its boundary, a key suppressing
duplicates for the whole time §8 says it does, a unit of budget being spent once.
None of those is expressible as a type, so this is where they live.

**ADR-0215 §7 adds to that list and takes two clauses out of it.** The duplicate
rule now reads the *suppressing* population rather than the actionable one, so
the obligation "a candidate re-offered after its predecessor was dismissed is not
a duplicate" is gone in its dismissed half — its *expired* half survives
untouched — and the purge obligation is re-asserted for every record that speaks
for nothing rather than for every record that ceased. What §7 asks of a store and
what it asks of the record itself are deliberately different: a backend could
satisfy every case here and still break §4, so the type's own predicates are
pinned beside this suite in ``test_notification_types.py``.

**They sit under ``tests/core/`` because these Protocols have no owning subsystem
package**, exactly as ``reader_contract.py`` and ``secret_contract.py`` do
(ADR-0093 §2, ADR-0125 §8). ``tests/conftest.py`` pins this directory onto
``sys.path`` so a narrowed run imports the same suite the gate does.

**Two things are deliberately *not* asserted here.** Cancellation (ADR-0060) and
input observation (ADR-0065) bind these seams through ``core/protocols.py``'s
module-wide clauses as they bind every other; §9's enumeration does not reach
them and the scaffolding they need
(:mod:`ai_assistant.testing.cancellation`) is a second subject the triad check
would have to be taught about. Issue filed rather than smuggled in.

**ADR-0386 §3 adds a record's home** (ADR-0383 §§3-4): the store writes the home its
admission is handed beside the candidate, every read gives it back and no later write
changes it, and a home ``home_may_be_written`` does not allow is a ``ValueError`` before
the atomic act, so the policy is not asked and no record and no unit of budget is
written (ADR-0386 §6:2). The writer supplies the home a producer's notification takes,
the owner's domain in this milestone (ADR-0383 §4:3).

Named ``*_contract`` (not ``test_*``) so pytest collects these only via a
``Test``-prefixed subclass, never the abstract bases directly.
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from datetime import UTC, datetime, time, timedelta
from typing import TYPE_CHECKING, Any, Final, Protocol, cast

import pytest
import structlog

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    DROP_CONDITIONS,
    HUB_ENTITY_ID,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ClassReach,
    DataTier,
    NotificationCandidate,
    NotificationCondition,
    NotificationDisposition,
    NotificationDispositionKind,
    NotificationPreferences,
    NotificationReach,
    PeopleSet,
    Placement,
    PlacementSetter,
    QuietWindow,
    RecordHome,
    Say,
    Score,
    Sight,
    SightMode,
    Stamp,
    Sureness,
    Viewers,
    converted_score,
    narrowed_to,
    privacy_of,
    rule_score,
    scores_together,
)
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_STAMPS
from sight_equivalence import SIGHTS, ReadCall, assert_answers_alike

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from ai_assistant.core.protocols import (
        NotificationPolicy,
        NotificationStore,
        NotificationWriter,
    )
    from ai_assistant.core.types import HeldNotification

#: The instant every case below is anchored on. Midday UTC, so a quiet window
#: placed on either side of it does not accidentally wrap a day boundary.
NOW = datetime(2026, 8, 11, 12, 0, tzinfo=UTC)

#: The class every candidate declares unless a case is about two of them.
CLASS = "calendar"

#: A second class, for the cases that must show a setting reaching one and not
#: the other.
OTHER_CLASS = "mail"


#: The three scores a write may carry (ADR-0393 §2:3): anyone, the owner, and no one.
ANYONE_SCORE: Final = Placement()
NO_ONES_SCORE: Final = Placement(
    reach=PeopleSet.no_one(),
    set_by=PlacementSetter.DERIVED,
    set_at=datetime(2026, 1, 2, 12, 0, tzinfo=UTC),
)
WRITABLE_SCORES: Final[dict[str, Placement]] = {
    "anyone": ANYONE_SCORE,
    "owner": OWNERS_SCORE,
    "no-one": NO_ONES_SCORE,
}


def candidate(  # noqa: PLR0913 — one keyword per field a case may vary, each defaulted
    *,
    key: str = "k1",
    notification_class: str = CLASS,
    expires_at: datetime | None = None,
    noticed_at: datetime = NOW,
    confidence: float = 0.5,
    sensitivity: DataTier = DataTier.PERSONAL,
    score: Score = OWNERS_STAMPS,
) -> NotificationCandidate:
    """One candidate, with everything a case is not about held constant.

    Args:
        key: The ``candidate_key`` §8 deduplicates on.
        notification_class: The class §6 tunes.
        expires_at: When the opportunity perishes, or ``None``.
        noticed_at: When the producer noticed it.
        confidence: How strongly the producer proposes it.
        sensitivity: The producer's chosen tier.
        score: What its producer read (ADR-0417 §6): the owner's, the owner its viewers,
            unless a case is about another.

    Returns:
        The candidate.
    """
    return NotificationCandidate(
        candidate_key=key,
        producer="a-producer",
        notification_class=notification_class,
        summary="something the user did not ask for",
        noticed_at=noticed_at,
        expires_at=expires_at,
        confidence=confidence,
        sensitivity=sensitivity,
        score=score,
    )


#: A candidate's score of the owner's voice at anyone, so the record's derived reach is the
#: rule's (ADR-0417 §9's derivations).
OWNERS_AT_ANYONE: Final = converted_score(OWNERS_SAY, LOWERS_NOTHING, ANYONE_SCORE)

#: A candidate's score of Unknown's voice, the owner its viewers: a calendar entry's, a
#: stranger's at none (ADR-0395 §3's producer row, converted). The owner does not speak in
#: it, so a record holding it derives the shared things as its home (§9's note).
A_STRANGERS_STAMPS: Final = converted_score(Say.a_stranger(), Sureness.NONE, OWNERS_SCORE)

#: A candidate's score of Unknown's voice, seen by anyone: the shared things', widest.
_STRANGERS_AT_ANYONE: Final = converted_score(Say.a_stranger(), Sureness.NONE, ANYONE_SCORE)

#: Each candidate score a case reads, by name: the owner's, a stranger's, both at weak, and
#: the hub's alone (ADR-0395 §2:4's writable says, converted).
CANDIDATE_SCORES: Final[dict[str, Score]] = {
    "the-owner-s": OWNERS_STAMPS,
    "a-stranger-s-at-none": A_STRANGERS_STAMPS,
    "both-at-weak": converted_score(Say.owner_with_a_stranger(), Sureness.WEAK, OWNERS_SCORE),
    "the-hub-s": converted_score(ADDS_NO_ONE, LOWERS_NOTHING, OWNERS_SCORE),
}

#: The candidate score that makes a record of each home (ADR-0417 §9's derivations).
HOME_STAMPS: Final[dict[RecordHome, Score]] = {
    RecordHome.owners(): OWNERS_STAMPS,
    RecordHome.shared(): A_STRANGERS_STAMPS,
}

_SAM: Final = "person:sam"

#: Scores no write may carry (ADR-0417 §10:2), and one that is no score at all.
REFUSED_SCORES: Final[dict[str, Score]] = {
    "another-person-speaks": Score.of(
        Stamp(speaker=_SAM, viewers=Viewers.named((_SAM,)), sureness=Sureness.NORMAL)
    ),
    "another-person-views": Score.of(
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=Viewers.named((OWNER_PERSON_ID, _SAM)),
            sureness=Sureness.NORMAL,
        )
    ),
    "a-stamp-twice": Score.model_construct(stamps=(HUB_STAMP, HUB_STAMP)),
    "not-a-score": cast("Score", OWNERS_SCORE),
}


def candidate_round_validation(score: Score) -> NotificationCandidate:
    """A candidate built round its validation, holding ``score`` as given."""
    built = candidate(key="k-refused")
    return NotificationCandidate.model_construct(**{**built.__dict__, "score": score})


def reaching(notification_class: str, reach: NotificationReach) -> NotificationPreferences:
    """Preferences that set one class's reach and default everything else.

    Args:
        notification_class: Whose reach to set.
        reach: The level to set it to.

    Returns:
        The preferences.
    """
    return NotificationPreferences(
        reaches=(ClassReach(notification_class=notification_class, reach=reach),)
    )


#: The owner's sights, one for each domain an owner's act may name and one for none
#: (ADR-0385 §3:3), by name.
_OWNERS_ACTS: Final[dict[str, Sight]] = {
    "from-none": Sight.of_owners_act(None),
    "from-the-owners-domain": Sight.of_owners_act(RecordHome.owners()),
    "from-the-shared-things": Sight.of_owners_act(RecordHome.shared()),
}


class MutableClock:
    """A clock a case moves, so a deadline can be crossed without waiting.

    A class rather than a closure because a suite has to *advance* it after
    handing it to a store, and a store reads its clock per operation.
    """

    def __init__(self, at: datetime = NOW) -> None:
        """Start the clock.

        Args:
            at: The first reading.
        """
        self.at = at

    def __call__(self) -> datetime:
        """Read the clock.

        Returns:
            The current reading, aware and UTC.
        """
        return self.at

    def advance(self, by: timedelta) -> datetime:
        """Move the clock forward.

        Args:
            by: How far.

        Returns:
            The new reading.
        """
        self.at += by
        return self.at


class StoreFactory(Protocol):
    """Builds a subject over the seams a case needs to control."""

    def __call__(
        self,
        *,
        now: Callable[[], datetime],
        retention: timedelta | None = ...,
        cap: int = ...,
    ) -> NotificationStore:
        """Build one store.

        Args:
            now: The clock it reads.
            retention: What it stamps onto each record at admission.
            cap: The most actionable records it holds.

        Returns:
            The store.
        """
        ...


# ---------------------------------------------------------------------------
# NotificationPolicy
# ---------------------------------------------------------------------------


async def _rule(  # noqa: PLR0913 — one parameter per input §5 weighs; a bundle would hide which case varies
    policy: NotificationPolicy,
    subject: NotificationCandidate,
    *,
    preferences: NotificationPreferences | None = None,
    now: datetime = NOW,
    duplicate: bool = False,
    at_cap: bool = False,
    budget_spent: int = 0,
    budget_frees_at: datetime | None = None,
) -> NotificationDisposition:
    """Ask a policy to rule, with everything a case is not about defaulted.

    Args:
        policy: The subject.
        subject: The candidate to rule on.
        preferences: The standing settings; the shipped defaults where absent.
        now: The ruling instant.
        duplicate: Whether an actionable record carries the key.
        at_cap: Whether the store is at its cap.
        budget_spent: Units spent inside the window.
        budget_frees_at: When the window next frees one.

    Returns:
        The disposition.
    """
    return await policy.rule(
        subject,
        notification_id="ntf-1",
        preferences=preferences or NotificationPreferences(),
        now=now,
        duplicate=duplicate,
        at_cap=at_cap,
        budget_spent=budget_spent,
        budget_frees_at=budget_frees_at,
    )


class NotificationPolicyContract(ABC):
    """What every ``NotificationPolicy`` implementation must do (ADR-0130 §4, §5)."""

    @pytest.fixture
    @abstractmethod
    def policy(self) -> NotificationPolicy:
        """The subject, reading quiet windows in UTC."""

    @pytest.fixture
    @abstractmethod
    def policy_in(self) -> Callable[[str], NotificationPolicy]:
        """Build the same implementation over a named IANA zone.

        A separate seam rather than an argument, because §6 makes the zone a
        property of the *deployment* — a caller free to vary it per call could
        move the user's night.
        """

    async def test_identical_inputs_yield_an_identical_disposition(
        self, policy: NotificationPolicy
    ) -> None:
        """§4's determinism, which is an obligation of the contract.

        The clause a signature cannot express: nothing outside the arguments and
        the implementation's own construction may reach the ruling, so asking
        twice must answer twice the same. An implementation reading its own clock
        for ``now``, or consulting a provider, fails here.
        """
        subject = candidate(expires_at=NOW + timedelta(hours=2))

        first = await _rule(policy, subject, preferences=reaching(CLASS, NotificationReach.HOLD))
        second = await _rule(policy, subject, preferences=reaching(CLASS, NotificationReach.HOLD))

        assert first == second

    @pytest.mark.parametrize(
        ("expired", "off", "duplicate", "at_cap", "expected"),
        [
            (True, True, True, True, NotificationCondition.EXPIRED),
            (False, True, True, True, NotificationCondition.REACH_OFF),
            (False, False, True, True, NotificationCondition.DUPLICATE),
            (False, False, False, True, NotificationCondition.AT_CAP),
        ],
        ids=["expired-wins", "off-wins", "duplicate-wins", "cap-alone"],
    )
    async def test_the_drop_ordering_selects_the_reason_it_names(  # noqa: PLR0913 — one parameter per condition the case makes true
        self,
        policy: NotificationPolicy,
        expired: bool,
        off: bool,
        duplicate: bool,
        at_cap: bool,
        expected: NotificationCondition,
    ) -> None:
        """§5's four conditions are evaluated **in the order it states**.

        Every case makes several of them true at once, which is the only way the
        order is observable: an implementation that checked the cap first would
        pass a suite that only ever made one condition true and would tell the
        user "you have too many notifications" about a candidate that had already
        perished.
        """
        subject = candidate(
            expires_at=NOW - timedelta(minutes=1) if expired else NOW + timedelta(hours=2),
            noticed_at=NOW - timedelta(hours=1),
        )
        reach = NotificationReach.OFF if off else NotificationReach.INTERRUPT

        ruling = await _rule(
            policy,
            subject,
            preferences=reaching(CLASS, reach),
            duplicate=duplicate,
            at_cap=at_cap,
        )

        assert ruling.kind is NotificationDispositionKind.DROP
        assert ruling.reason is expected
        assert expected in DROP_CONDITIONS

    async def test_a_candidate_satisfying_every_condition_interrupts(
        self, policy: NotificationPolicy
    ) -> None:
        """The conjunctive clause of §5, with all four conditions held.

        Perishable, a class at ``interrupt``, no quiet window, and budget to
        spend. This is the only path to an ``INTERRUPT``, and its rarity is the
        decision rather than a side effect.
        """
        ruling = await _rule(
            policy,
            candidate(expires_at=NOW + timedelta(hours=2)),
            preferences=reaching(CLASS, NotificationReach.INTERRUPT),
        )

        assert ruling.kind is NotificationDispositionKind.INTERRUPT
        assert ruling.failed == ()
        assert ruling.reconsider_at is None

    async def test_a_hold_names_the_first_failure_and_carries_the_whole_set(
        self, policy: NotificationPolicy
    ) -> None:
        """§5's whole-set clause, which §6's correctness rests on.

        A record whose *second* failure is the one a setting change removes is
        invisible to a rule that read the reason alone, and it is that record —
        held behind two things, freed by one act — that §6 argues at length.
        """
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
            interruption_budget=1,
        )

        ruling = await _rule(
            policy,
            candidate(expires_at=NOW + timedelta(hours=8)),
            preferences=preferences,
            budget_spent=1,
            budget_frees_at=NOW + timedelta(hours=4),
        )

        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.failed == (
            NotificationCondition.QUIET_WINDOW,
            NotificationCondition.BUDGET,
        )
        assert ruling.reason is NotificationCondition.QUIET_WINDOW

    async def test_a_candidate_with_no_expiry_is_held_for_the_expiry_condition(
        self, policy: NotificationPolicy
    ) -> None:
        """§5 names the expiry condition for a candidate declaring none.

        **Perishability is the whole of the escalation test.** Something that
        keeps is not an interruption, it is a message — so a producer that will
        not commit to an expiry is held however sure it is, and however high its
        class's reach.
        """
        ruling = await _rule(
            policy,
            candidate(expires_at=None),
            preferences=reaching(CLASS, NotificationReach.INTERRUPT),
        )

        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.reason is NotificationCondition.PERISHABLE
        assert ruling.reconsider_at is None

    async def test_a_hold_behind_the_reach_alone_carries_no_due_instant(
        self, policy: NotificationPolicy
    ) -> None:
        """Reach is not a condition time resolves (§5).

        Which is exactly why §6 has a setting write stamp a due instant onto such
        a record: it would otherwise sit until it expired, and the user who
        raised the class would never be interrupted about the thing they raised
        it for.
        """
        ruling = await _rule(
            policy,
            candidate(expires_at=NOW + timedelta(hours=2)),
            preferences=reaching(CLASS, NotificationReach.HOLD),
        )

        assert ruling.failed == (NotificationCondition.REACH_INTERRUPT,)
        assert ruling.reconsider_at is None

    async def test_the_due_instant_is_the_latest_of_what_it_waits_on(
        self, policy: NotificationPolicy
    ) -> None:
        """§5: the earliest instant at which **every** failing condition could hold.

        The maximum, not the minimum: a record waiting on both a window and a
        budget is not free when the first of them clears, and a store that woke
        it then would re-hold it and burn a run.
        """
        frees_at = NOW + timedelta(hours=4)
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
            interruption_budget=1,
        )

        ruling = await _rule(
            policy,
            candidate(expires_at=NOW + timedelta(hours=8)),
            preferences=preferences,
            budget_spent=1,
            budget_frees_at=frees_at,
        )

        assert ruling.reconsider_at == frees_at

    async def test_a_budget_that_time_will_not_free_yields_no_due_instant(
        self, policy: NotificationPolicy
    ) -> None:
        """A budget of zero is exhausted forever, and §5 spells that as ``None``.

        A due instant nothing can reach is worse than none: it schedules a run
        that must re-hold, on every tick, for as long as the record lives.
        """
        ruling = await _rule(
            policy,
            candidate(expires_at=NOW + timedelta(hours=2)),
            preferences=NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
                interruption_budget=0,
            ),
            budget_spent=0,
            budget_frees_at=None,
        )

        assert ruling.reason is NotificationCondition.BUDGET
        assert ruling.reconsider_at is None

    async def test_a_quiet_window_is_read_in_the_deployments_timezone(
        self, policy_in: Callable[[str], NotificationPolicy]
    ) -> None:
        """§6: quiet windows are read in ``Settings.timezone``, and no other.

        Midday UTC is 21:00 in Tokyo, so a window running 20:00 to 23:00 covers
        the one and not the other. The same instant and the same window ruling
        differently in two zones is the whole point of the clause, and an
        implementation comparing the window against a UTC wall clock passes
        every other case here.
        """
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(QuietWindow.between(time(20, 0), time(23, 0)),),
        )
        subject = candidate(expires_at=NOW + timedelta(hours=8))

        in_utc = await _rule(policy_in("UTC"), subject, preferences=preferences)
        in_tokyo = await _rule(policy_in("Asia/Tokyo"), subject, preferences=preferences)

        assert in_utc.kind is NotificationDispositionKind.INTERRUPT
        assert in_tokyo.kind is NotificationDispositionKind.HOLD
        assert in_tokyo.reason is NotificationCondition.QUIET_WINDOW

    async def test_a_window_ending_inside_a_dst_gap_wakes_late_and_never_early(
        self, policy_in: Callable[[str], NotificationPolicy]
    ) -> None:
        """The spring-forward case: the window ends when the clock passes it.

        In ``America/New_York`` on 2026-03-08 the clock jumps 02:00 to 03:00, so a
        window ending at 02:30 names a local time that never occurs. §5 asks for
        "the earliest instant at which every condition that failed could next
        hold", and that is the transition itself — 07:00Z. Naive construction
        gives 07:30Z instead, which is half an hour of quiet the user did not ask
        for, and §5's tolerance of a late *run* does not licence a late
        *computation*: a tick that slips is the scheduler's, a due instant that is
        wrong is the policy's.

        The exact instant is asserted rather than a tolerance, because a tolerance
        is what let the naive answer look acceptable. It is also the one instant
        that makes progress: 06:30Z, the other ``fold`` reading, is 01:30 local
        and still inside the window, so a record woken there would re-hold to the
        same instant forever.

        ADR-0093 §7b's ``fold=0`` rule covers the *ambiguous* instant the autumn
        transition leaves, which is the hazard that ADR names; this is the gap the
        same transition leaves in spring.
        """
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(QuietWindow.between(time(22, 0), time(2, 30)),),
        )
        inside = datetime(2026, 3, 8, 5, 0, tzinfo=UTC)  # 00:00 local, inside the window
        leaves_the_window = datetime(2026, 3, 8, 7, 0, tzinfo=UTC)  # 03:00 local, the transition

        ruling = await _rule(
            policy_in("America/New_York"),
            candidate(noticed_at=inside, expires_at=inside + timedelta(days=1)),
            preferences=preferences,
            now=inside,
        )

        assert ruling.reason is NotificationCondition.QUIET_WINDOW
        assert ruling.reconsider_at == leaves_the_window

    async def test_a_repeated_local_hour_yields_an_instant_still_ahead(
        self, policy_in: Callable[[str], NotificationPolicy]
    ) -> None:
        """The autumn fall-back, where the earlier reading of the endpoint is spent.

        In ``America/New_York`` on 2026-11-01 the clock falls back 02:00 to 01:00,
        so 01:35 happens twice. Ruling during the **second** one, the ``fold=0``
        reading of a window ending at 01:45 is 05:45Z — fifty minutes in the past.
        A due instant behind the ruling instant makes the record immediately due
        again, so a reconsideration re-rules it, recomputes the same past instant,
        and the maintenance drain runs forever: a whole assistant hung by a quiet
        window.

        The answer is 06:45Z, the second 01:45, which is what the clock will
        actually read next. Coverage stays a wall-clock question and is
        deliberately not fold-aware: a user who says "quiet from 01:30 to 01:45"
        is speaking about what their clock reads, and that night it reads it
        twice.
        """
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(QuietWindow.between(time(1, 30), time(1, 45)),),
        )
        second_pass = datetime(2026, 11, 1, 6, 35, tzinfo=UTC)  # the second 01:35 local

        ruling = await _rule(
            policy_in("America/New_York"),
            candidate(noticed_at=second_pass, expires_at=second_pass + timedelta(days=1)),
            preferences=preferences,
            now=second_pass,
        )

        assert ruling.reason is NotificationCondition.QUIET_WINDOW
        assert ruling.reconsider_at == datetime(2026, 11, 1, 6, 45, tzinfo=UTC)
        assert ruling.reconsider_at > second_pass

    async def test_every_endpoint_in_a_dst_gap_resolves_to_the_transition_exactly(
        self, policy_in: Callable[[str], NotificationPolicy]
    ) -> None:
        """The gap case at every endpoint, not the one an example picks.

        The two cases above assert a single endpoint each, and a single endpoint
        is where this clause was needed: 02:30 is the *coincidence*, because a
        one-hour bracket's first midpoint is the transition, so an implementation
        bisecting only to the second exits exact there and stops short everywhere
        else. The canonical fake did exactly that and passed the suite for a whole
        release, answering ``07:00:00.234375Z`` for a window ending at 02:01 and
        landing late at 56 of these 60 endpoints (#955).

        **Lateness here is not rounding.** §5 makes ``reconsider_at`` a floor —
        the instant *before* which a record may not be reconsidered, checked with
        ``reconsider_at <= moment`` — so a due instant a fraction of a second past
        the transition means a drain ticking exactly at the transition finds the
        record not due and leaves it a whole reconsideration interval. That is the
        ordinary path of a held record reaching the user, wrong for a reason no
        reading of the ADR would reveal.

        So the assertion is exact equality, swept over the whole gap: 02:00
        through 02:59 all name a local time 2026-03-08 never has in
        ``America/New_York``, and every one of them must answer 07:00:00Z, the
        transition itself. Sixty rulings, because the property is what holds two
        implementations of §5 to one boundary, and an example is what let them
        diverge.
        """
        inside = datetime(2026, 3, 8, 5, 0, tzinfo=UTC)  # 00:00 local, inside every window below
        transition = datetime(2026, 3, 8, 7, 0, tzinfo=UTC)  # 03:00 local, the clock's first pass
        policy = policy_in("America/New_York")

        for minute in range(2 * 60, 3 * 60):  # 02:00 .. 02:59, none of which occurs
            ends_at = time(minute // 60, minute % 60)
            ruling = await _rule(
                policy,
                candidate(noticed_at=inside, expires_at=inside + timedelta(days=1)),
                preferences=NotificationPreferences(
                    reaches=(
                        ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),
                    ),
                    quiet_windows=(QuietWindow.between(time(22, 0), ends_at),),
                ),
                now=inside,
            )

            assert ruling.reason is NotificationCondition.QUIET_WINDOW
            assert ruling.reconsider_at == transition, (
                f"a window ending at {ends_at} resolved to {ruling.reconsider_at}, "
                f"not the transition {transition}"
            )

    async def test_every_endpoint_in_a_repeated_hour_resolves_to_the_second_pass(
        self, policy_in: Callable[[str], NotificationPolicy]
    ) -> None:
        """The fall-back case at every endpoint the second pass has still to reach.

        The companion to the sweep above, and the other half of the same boundary:
        where spring deletes a local time, autumn serves it twice, and §5's "the
        earliest instant at which every condition that failed could next hold"
        has to pick between two real readings rather than construct a missing one.

        Ruling during the **second** 01:35 on 2026-11-01 in ``America/New_York``,
        every endpoint from 01:36 to 01:59 is still ahead exactly once — its
        ``fold=0`` reading is already spent — so each must answer that second
        reading, on the minute. An implementation that reached for a transition
        here, or that let a bisection's imprecision leak into a case that needs
        none, would answer near it rather than at it; exact equality is what
        separates the two.
        """
        second_pass = datetime(2026, 11, 1, 6, 35, tzinfo=UTC)  # the second 01:35 local, EST
        policy = policy_in("America/New_York")

        for minute in range(1 * 60 + 36, 2 * 60):  # 01:36 .. 01:59, each still ahead
            ends_at = time(minute // 60, minute % 60)
            ruling = await _rule(
                policy,
                candidate(noticed_at=second_pass, expires_at=second_pass + timedelta(days=1)),
                preferences=NotificationPreferences(
                    reaches=(
                        ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),
                    ),
                    quiet_windows=(QuietWindow.between(time(1, 30), ends_at),),
                ),
                now=second_pass,
            )
            expected = datetime(2026, 11, 1, 5, 0, tzinfo=UTC) + timedelta(minutes=minute)

            assert ruling.reason is NotificationCondition.QUIET_WINDOW
            assert ruling.reconsider_at == expected, (
                f"a window ending at {ends_at} resolved to {ruling.reconsider_at}, "
                f"not the second pass {expected}"
            )

    async def test_no_due_instant_is_ever_at_or_before_the_ruling(
        self, policy_in: Callable[[str], NotificationPolicy]
    ) -> None:
        """The property behind the case above, over every minute of both transitions.

        A due instant at or before the ruling instant is not merely wrong: it
        makes the record immediately due, so the maintenance drain re-rules it,
        gets the same answer, and never finishes. Swept over the spring gap and
        the autumn repeat rather than asserted at one instant, because both
        transitions have edges an example picks by luck.
        """
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(
                QuietWindow.between(time(1, 30), time(1, 45)),
                QuietWindow.between(time(22, 0), time(2, 30)),
            ),
        )
        policy = policy_in("America/New_York")

        for transition in (datetime(2026, 3, 8, tzinfo=UTC), datetime(2026, 11, 1, tzinfo=UTC)):
            for minutes in range(0, 12 * 60, 5):
                moment = transition + timedelta(minutes=minutes)
                ruling = await _rule(
                    policy,
                    candidate(noticed_at=moment, expires_at=moment + timedelta(days=7)),
                    preferences=preferences,
                    now=moment,
                )
                assert ruling.reconsider_at is None or ruling.reconsider_at > moment, (
                    f"a due instant at or before {moment} never drains"
                )

    async def test_quiet_covering_every_minute_yields_no_due_instant(
        self, policy: NotificationPolicy
    ) -> None:
        """§5: no instant is offered where time cannot lift the condition.

        Two windows meeting at noon and at midnight cover the whole day, which is
        a setting a user is entitled to hold — "do not interrupt me" is what the
        quiet windows are *for*, and §6 gives no separate spelling for it. Quiet
        then never ends, so there is no earliest instant at which the condition
        could next hold and the ``HOLD`` carries none.

        **A bounded future instant would be the wrong answer, not a conservative
        one.** It promises a re-ruling that can only re-hold, so the maintenance
        job spends a run on that record on every tick for as long as it lives.
        """
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(
                QuietWindow.between(time(0, 0), time(12, 0)),
                QuietWindow.between(time(12, 0), time(0, 0)),
            ),
        )

        ruling = await _rule(
            policy,
            candidate(expires_at=NOW + timedelta(days=1)),
            preferences=preferences,
        )

        assert ruling.reason is NotificationCondition.QUIET_WINDOW
        assert ruling.reconsider_at is None

    async def test_a_long_chain_of_adjacent_windows_reads_as_one_stretch(
        self, policy: NotificationPolicy
    ) -> None:
        """A candidate is not released at a seam, however many seams there are.

        Sixty adjacent ten-minute windows are one ten-hour quiet stretch, and an
        implementation that followed the chain only so far would wake a record
        inside it — early, on a tick that can only re-hold. The count is past any
        plausible fixed bound on purpose: this is a property of the *day*, which
        has a finite number of minutes, not of a budget someone chose.
        """
        windows = tuple(
            QuietWindow(start=start, end=start + 10) for start in range(11 * 60, 17 * 60, 10)
        )
        preferences = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=windows,
        )

        ruling = await _rule(
            policy,
            candidate(expires_at=NOW + timedelta(days=1)),
            preferences=preferences,
        )

        assert len(windows) == 36
        assert ruling.reason is NotificationCondition.QUIET_WINDOW
        assert ruling.reconsider_at == datetime(2026, 8, 11, 17, 0, tzinfo=UTC)

    async def test_a_producers_confidence_settles_nothing(self, policy: NotificationPolicy) -> None:
        """§4: the confidence is **evidence on the proposal**, not authority.

        No clause of §5 is satisfied by a producer asserting that it should be,
        and §11 forbids a numeric score substituting for the conditions. Two
        candidates differing only in confidence therefore rule identically.
        """
        preferences = reaching(CLASS, NotificationReach.INTERRUPT)

        unsure = await _rule(policy, candidate(confidence=0.01), preferences=preferences)
        certain = await _rule(policy, candidate(confidence=1.0), preferences=preferences)

        assert unsure == certain


# ---------------------------------------------------------------------------
# NotificationStore
# ---------------------------------------------------------------------------


class NotificationStoreContract(ABC):
    """What every ``NotificationStore`` implementation must do (ADR-0130 §3, §5 to §9)."""

    @pytest.fixture
    @abstractmethod
    def store(self) -> NotificationStore:
        """The subject at its ordinary tuning, on a clock nothing moves."""

    @pytest.fixture
    @abstractmethod
    def factory(self) -> StoreFactory:
        """Build subjects over an injected clock, retention and cap.

        A function rather than the class itself, deliberately: the class object
        *structurally satisfies* the Protocol, so handing it over would look to
        the Protocol-triad check like a second subject standing beside the fake.
        """

    @pytest.fixture
    @abstractmethod
    def policy(self) -> NotificationPolicy:
        """The ruling every case below asks the store to apply.

        Supplied by the binding rather than built here, because §3 puts the
        ruling *inside* the store's critical section: a suite that ruled for
        itself and handed the answer in would be testing a store the contract
        does not describe.
        """

    # --- §6: an empty store is a working policy ---------------------------

    async def test_an_empty_store_rules_every_class_at_the_default_reach(
        self, store: NotificationStore
    ) -> None:
        """§6: every standing setting has a shipped default.

        **This is what makes the tuning surface reachable on the first day**,
        from an empty store, with no history — which the ruling on #879 makes a
        precondition rather than a nicety, the experiential half of this leg's
        exit test being deferred until daily use resumes.
        """
        preferences = await store.preferences()

        assert preferences.reach_for("a-class-nobody-has-named") is NotificationReach.HOLD
        assert preferences.quiet_windows == ()
        assert preferences.interruption_budget == 3
        assert preferences.budget_window == timedelta(hours=24)

    async def test_the_cap_is_published_and_strictly_positive(
        self, store: NotificationStore
    ) -> None:
        """§7 fixes the cap as an integer in ``0 < value < 2**63``.

        Published because a conformance suite cannot test a boundary nobody
        stated, and because a cap of ``0`` is at capacity before its first
        admission — the class of value ADR-0022 §4a refuses at construction.
        """
        assert isinstance(store.cap, int)
        assert 0 < store.cap < 2**63

    # --- a record's score (ADR-0417 §6, §9; ADR-0393 §4:5) ------------------------

    async def _held_for_the_quiet_window(
        self, store: NotificationStore, policy: NotificationPolicy, score: Placement
    ) -> str:
        """A record held only for a quiet window ending at 13:00, its derived reach ``score``'s.

        Its candidate is the owner's, anyone its viewers, and the admission's rule gives
        ``score`` (:func:`~ai_assistant.core.types.rule_score`), so the record's derived
        placement is ``score``'s reach, as the built admission's was.
        """
        await store.set_preferences(
            NotificationPreferences(
                quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            )
        )
        ruling = await store.admit(
            candidate(expires_at=NOW + timedelta(days=1), score=OWNERS_AT_ANYONE),
            policy=policy,
            score=rule_score(score),
        )
        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.notification_id is not None
        return ruling.notification_id

    @pytest.mark.parametrize("given", list(CANDIDATE_SCORES), ids=list(CANDIDATE_SCORES))
    @pytest.mark.parametrize("rule", list(WRITABLE_SCORES), ids=list(WRITABLE_SCORES))
    async def test_an_admission_writes_its_candidate_s_score_with_the_rule_s_and_reads_give_it(
        self, factory: StoreFactory, policy: NotificationPolicy, given: str, rule: str
    ) -> None:
        """ADR-0417 §6: what its producer read, taken together with the rule's, from every read."""
        clock = MutableClock()
        store = factory(now=clock)
        await store.set_preferences(
            NotificationPreferences(
                quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            )
        )
        offered = candidate(expires_at=NOW + timedelta(days=1), score=CANDIDATE_SCORES[given])
        written = rule_score(WRITABLE_SCORES[rule])
        ruling = await store.admit(offered, policy=policy, score=written)
        assert ruling.notification_id is not None
        clock.advance(timedelta(hours=1))

        record = await store.get(ruling.notification_id)
        assert record is not None
        assert record.score == scores_together(CANDIDATE_SCORES[given], written)
        assert record.candidate == offered
        assert await store.held() == [record]
        assert await store.export() == [record]
        assert await store.due() == [record]

    @pytest.mark.parametrize("given", list(CANDIDATE_SCORES), ids=list(CANDIDATE_SCORES))
    async def test_a_record_s_built_fields_are_derived_from_its_score(
        self, store: NotificationStore, policy: NotificationPolicy, given: str
    ) -> None:
        """ADR-0417 §9:2: the home, the placement, the say and the level the built record held.

        The rule's hub stamp adds no speaker, so the say and the level are the candidate's
        (ADR-0395 §4:1), the placement the meet of the two (ADR-0393 §4:5), and the home
        the owner's where the owner speaks and the shared things otherwise (§9's note).
        """
        offered = candidate(score=CANDIDATE_SCORES[given])
        ruling = await store.admit(offered, policy=policy, score=rule_score(OWNERS_SCORE))
        assert ruling.notification_id is not None

        record = await store.get(ruling.notification_id)
        assert record is not None
        assert (record.say, record.level) == (offered.say, offered.level)
        assert record.placement.reach == PeopleSet.owner()
        owner_speaks = OWNER_PERSON_ID in {one.speaker for one in offered.score.stamps}
        assert record.home == (RecordHome.owners() if owner_speaks else RecordHome.shared())

    async def test_no_later_write_changes_a_records_home_say_or_level(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0383 §4:6, ADR-0395 §3:5: a ruling, a re-arming and a dismissal add no speaker."""
        clock = MutableClock()
        store = factory(now=clock)
        held = await self._held_for_the_quiet_window(store, policy, OWNERS_SCORE)
        before = await store.get(held)
        assert before is not None
        clock.advance(timedelta(hours=1))

        await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            ),
            score=rule_score(OWNERS_SCORE),
        )
        await store.reconsider(held, policy=policy, score=rule_score(OWNERS_SCORE))
        await store.dismiss(held, score=rule_score(OWNERS_SCORE))

        record = await store.get(held)
        assert record is not None
        assert record.dismissed_at is not None
        assert (record.home, record.say, record.level) == (before.home, before.say, before.level)

    @pytest.mark.parametrize("handed", ["narrower", "wider", "none"])
    async def test_a_reconsideration_narrows_the_record_to_its_score_s_privacy(
        self, factory: StoreFactory, policy: NotificationPolicy, handed: str
    ) -> None:
        """Ruling A8 (ADR-0433): the record re-ruled is narrowed to the privacy of the score
        handed, adding no speaker; a wider one and ``None`` leave it as it is."""
        clock = MutableClock()
        store = factory(now=clock)
        held = await self._held_for_the_quiet_window(store, policy, ANYONE_SCORE)
        before = await store.get(held)
        assert before is not None
        clock.advance(timedelta(hours=1))
        given = {"narrower": OWNERS_SCORE, "wider": ANYONE_SCORE, "none": None}[handed]
        written = None if given is None else rule_score(given)

        assert await store.reconsider(held, policy=policy, score=written) is not None

        record = await store.get(held)
        assert record is not None
        if handed == "narrower":
            assert written is not None
            assert record.score == narrowed_to(before.score, privacy_of(written))
            assert privacy_of(record.score) == Viewers.named((HUB_ENTITY_ID, OWNER_PERSON_ID))
        else:
            assert record.score == before.score
        assert record.home == before.home
        expected = PeopleSet.owner() if handed == "narrower" else PeopleSet.anyone()
        assert record.placement.reach == expected

    async def test_a_reconsideration_never_widens_a_score(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0417 §4:5: anyone handed to a no-one record leaves it no one's."""
        clock = MutableClock()
        store = factory(now=clock)
        held = await self._held_for_the_quiet_window(store, policy, NO_ONES_SCORE)
        clock.advance(timedelta(hours=1))

        await store.reconsider(held, policy=policy, score=rule_score(ANYONE_SCORE))

        record = await store.get(held)
        assert record is not None
        assert record.placement.reach == PeopleSet.no_one()

    @pytest.mark.parametrize("handed", ["narrower", "wider", "none"])
    async def test_a_dismissal_narrows_the_record_to_its_score_s_privacy(
        self, factory: StoreFactory, policy: NotificationPolicy, handed: str
    ) -> None:
        """Ruling A8 (ADR-0433): the record dismissed is narrowed to the privacy of the score
        handed, adding no speaker. A wider one leaves its privacy as it was and still adds
        the stamp under each speaker ADR-0433 §2:1 adds (the review's architecture 10 on
        tree ``15fa636afaf0``); ``None`` leaves it as it is."""
        store = factory(now=MutableClock())
        held = await self._held_for_the_quiet_window(store, policy, OWNERS_SCORE)
        before = await store.get(held)
        assert before is not None
        given = {"narrower": NO_ONES_SCORE, "wider": ANYONE_SCORE, "none": None}[handed]
        written = None if given is None else rule_score(given)

        assert await store.dismiss(held, score=written)

        record = await store.get(held)
        assert record is not None
        if handed == "narrower":
            assert written is not None
            assert record.score == narrowed_to(before.score, privacy_of(written))
            assert privacy_of(record.score) == Viewers.named((HUB_ENTITY_ID,))
        elif handed == "wider":
            assert written is not None
            assert record.score == narrowed_to(before.score, privacy_of(written))
            assert record.score != before.score
            assert privacy_of(record.score) == privacy_of(before.score)
        else:
            assert record.score == before.score
        assert record.home == before.home
        expected = PeopleSet.no_one() if handed == "narrower" else PeopleSet.owner()
        assert record.placement.reach == expected

    async def test_a_dismissal_that_dismisses_nothing_moves_no_score(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """A record already not actionable is left as it is, its score included."""
        store = factory(now=MutableClock())
        held = await self._held_for_the_quiet_window(store, policy, OWNERS_SCORE)
        assert await store.dismiss(held)
        before = await store.get(held)

        assert not await store.dismiss(held, score=rule_score(NO_ONES_SCORE))

        assert await store.get(held) == before

    async def test_a_settings_write_narrows_each_record_it_re_arms(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """Ruling A8: a re-armed record is narrowed to the privacy of the score handed,
        adding no speaker; one it does not reach is left as it is."""
        clock = MutableClock()
        store = factory(now=clock)
        held = await self._held_for_the_quiet_window(store, policy, ANYONE_SCORE)
        before = await store.get(held)
        assert before is not None
        clock.advance(timedelta(hours=2))
        interrupting = await store.admit(
            candidate(key="k2", expires_at=NOW + timedelta(days=1), score=OWNERS_AT_ANYONE),
            policy=policy,
            score=rule_score(ANYONE_SCORE),
        )
        assert interrupting.kind is NotificationDispositionKind.INTERRUPT
        assert interrupting.notification_id is not None

        touched = await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            ),
            score=rule_score(OWNERS_SCORE),
        )

        assert touched == 1
        rearmed = await store.get(held)
        untouched = await store.get(interrupting.notification_id)
        assert rearmed is not None
        assert untouched is not None
        assert rearmed.score == narrowed_to(before.score, privacy_of(rule_score(OWNERS_SCORE)))
        assert privacy_of(rearmed.score) == Viewers.named((HUB_ENTITY_ID, OWNER_PERSON_ID))
        assert rearmed.home == before.home
        assert rearmed.placement.reach == PeopleSet.owner()
        assert untouched.placement.reach == PeopleSet.anyone()

    @pytest.mark.parametrize("write", ["dismiss", "reconsider", "re-arm"])
    async def test_the_owner_s_stamps_narrow_a_shared_record_and_move_no_home(
        self, factory: StoreFactory, policy: NotificationPolicy, write: str
    ) -> None:
        """Ruling A8 (ADR-0433), ADR-0431 §2:3: a record admitted with Unknown's voice and
        the hub's admission stamp, both seen by anyone, is the shared things'; a dismissal,
        a reconsideration or a re-arming handed the owner's stamps narrows its privacy to the
        owner and adds no speaker, so it stays the shared things'."""
        clock = MutableClock()
        store = factory(now=clock)
        await store.set_preferences(
            NotificationPreferences(
                quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            )
        )
        ruling = await store.admit(
            candidate(expires_at=NOW + timedelta(days=1), score=_STRANGERS_AT_ANYONE),
            policy=policy,
            score=rule_score(ANYONE_SCORE),
        )
        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.notification_id is not None
        held = ruling.notification_id
        before = await store.get(held)
        assert before is not None
        assert before.home == RecordHome.shared()
        assert privacy_of(before.score) == Viewers.anyone()

        if write == "dismiss":
            assert await store.dismiss(held, score=OWNERS_STAMPS)
        elif write == "reconsider":
            clock.advance(timedelta(hours=1))
            assert await store.reconsider(held, policy=policy, score=OWNERS_STAMPS) is not None
        else:
            touched = await store.set_preferences(
                NotificationPreferences(
                    reaches=(
                        ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),
                    ),
                ),
                score=OWNERS_STAMPS,
            )
            assert touched == 1

        record = await store.get(held)
        assert record is not None
        assert record.home == RecordHome.shared()
        assert record.score == narrowed_to(before.score, privacy_of(OWNERS_STAMPS))
        assert privacy_of(record.score) == Viewers.named((OWNER_PERSON_ID,))
        assert (record.say, record.level) == (before.say, before.level)

    @pytest.mark.parametrize("score", list(REFUSED_SCORES), ids=list(REFUSED_SCORES))
    async def test_a_score_no_write_may_carry_is_refused_before_anything_is_written(
        self, factory: StoreFactory, policy: NotificationPolicy, score: str
    ) -> None:
        """ADR-0417 §10:1: a stamp naming any person but the owner, or no score: no change.

        Refused before the atomic act, as the rule's score, as a candidate's and on every
        changing write, so the policy is not asked and no record and no unit of budget is
        written (ADR-0386 §6:2).
        """
        clock = MutableClock()
        store = factory(now=clock)
        held = await self._held_for_the_quiet_window(store, policy, OWNERS_SCORE)
        clock.advance(timedelta(hours=1))
        refused = REFUSED_SCORES[score]
        before = (await store.export(), await store.preferences())
        writes: list[Callable[[], Awaitable[object]]] = [
            lambda: store.admit(candidate(key="k2"), policy=policy, score=refused),
            lambda: store.admit(
                candidate_round_validation(refused),
                policy=policy,
                score=rule_score(OWNERS_SCORE),
            ),
            lambda: store.reconsider(held, policy=policy, score=refused),
            lambda: store.dismiss(held, score=refused),
            lambda: store.set_preferences(NotificationPreferences(), score=refused),
        ]

        for write in writes:
            with pytest.raises((ValueError, TypeError), match=r"score|stamp|viewers|stored"):
                await write()

        assert (await store.export(), await store.preferences()) == before

    @pytest.mark.parametrize("score", list(REFUSED_SCORES), ids=list(REFUSED_SCORES))
    async def test_a_refused_admission_asks_no_policy_and_spends_no_budget(
        self, factory: StoreFactory, policy: NotificationPolicy, score: str
    ) -> None:
        """ADR-0386 §6:2, ADR-0417 §10:1: refused before the atomic act, the policy unasked.

        A budget of one interruption shows no unit was spent, since the next admission the
        store may write still interrupts.
        """
        store = factory(now=MutableClock())
        await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
                interruption_budget=1,
            )
        )
        asked: list[NotificationCandidate] = []

        class _Asked:
            async def rule(self, offered: NotificationCandidate, **facts: object) -> object:
                asked.append(offered)
                # A spy forwarding whatever the store hands it; the facts' types are §4's.
                return await policy.rule(offered, **facts)  # type: ignore[arg-type]

        refused = REFUSED_SCORES[score]
        perishing = candidate(key="k1", expires_at=NOW + timedelta(days=1))
        admissions = [
            (perishing, refused),
            (candidate_round_validation(refused), rule_score(OWNERS_SCORE)),
        ]
        for offered, written in admissions:
            with pytest.raises((ValueError, TypeError), match=r"score|stamp|viewers|stored"):
                # The spy takes the facts as keywords, not the Protocol's exact signature.
                await store.admit(offered, policy=_Asked(), score=written)  # type: ignore[arg-type]

        assert asked == []
        assert await store.export() == []
        spent = await store.admit(perishing, policy=policy, score=rule_score(OWNERS_SCORE))
        assert spent.kind is NotificationDispositionKind.INTERRUPT

    # --- §8: what writes a record, and what does not ----------------------

    async def test_a_hold_writes_a_record_and_names_it(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """§8: ``HOLD`` and ``INTERRUPT`` write durable records."""
        ruling = await store.admit(candidate(), policy=policy, score=rule_score(OWNERS_SCORE))

        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.notification_id is not None
        assert await store.get(ruling.notification_id) is not None

    async def test_a_duplicate_is_dropped_and_writes_no_record(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """§8's whole purpose: re-noticing is expected, and must be safe.

        A scheduler-driven producer over a receding window proposes the same
        thing every tick — ADR-0093 §5 guarantees it and ADR-0111 §11 rules out a
        cursor as the remedy — so idempotence lives here rather than upstream.
        The ``DROP`` writing **no** record is half of it: a store that wrote one
        and marked it a duplicate would fill its own cap with the repetition it
        exists to absorb.
        """
        first = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        second = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        assert second.kind is NotificationDispositionKind.DROP
        assert second.reason is NotificationCondition.DUPLICATE
        assert second.notification_id is None
        assert [record.id for record in await store.held()] == [first.notification_id]

    async def test_a_key_re_offered_after_a_dismissal_is_a_duplicate_until_its_fact_perishes(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §§1-2: the duplicate rule reads the **suppressing** population.

        **This is #1372.** A delivery acknowledgement dismisses the record
        (ADR-0131 §3b), a cursorless producer re-notices the same fact on the next
        tick (ADR-0132 §5, §10), and under ADR-0130 §8's actionable-set test the
        key was free the instant the notification succeeded — one event, three
        interruptions, and a day's budget spent. A dismissal is a statement about
        the *record*; the fact's own lifetime is the candidate's declared expiry,
        and the record goes on speaking for its key until then.

        The ``DROP`` writing **no** record is half of it, exactly as for an
        actionable predecessor: a store that wrote one would fill its own cap with
        the repetition it exists to absorb.
        """
        clock = MutableClock()
        store = factory(now=clock)
        expiry = NOW + timedelta(hours=1)
        first = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert first.notification_id is not None
        assert await store.dismiss(first.notification_id) is True

        clock.advance(timedelta(minutes=30))
        second = await store.admit(
            candidate(key="k1", expires_at=expiry, noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert second.kind is NotificationDispositionKind.DROP
        assert second.reason is NotificationCondition.DUPLICATE
        assert second.notification_id is None
        assert [record.id for record in await store.held()] == [first.notification_id]

    async def test_at_its_expiry_a_dismissed_record_stops_speaking_for_its_key(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §1: the horizon is the declared expiry, observed both ways.

        The *same* candidate re-offered there is dropped as **expired** and not as
        a duplicate — ADR-0130 §5 evaluates expiry first, and its order is
        normative — while a candidate carrying the same key with a live expiry is
        admitted afresh. Asserting only the first would leave a store that
        suppresses forever looking correct, both answers being a ``DROP``.
        """
        clock = MutableClock()
        store = factory(now=clock)
        expiry = NOW + timedelta(hours=1)
        perishing = candidate(key="k1", expires_at=expiry)
        first = await store.admit(perishing, policy=policy, score=rule_score(OWNERS_SCORE))
        assert first.notification_id is not None
        assert await store.dismiss(first.notification_id) is True

        clock.at = expiry
        stale = await store.admit(perishing, policy=policy, score=rule_score(OWNERS_SCORE))

        assert stale.kind is NotificationDispositionKind.DROP
        assert stale.reason is NotificationCondition.EXPIRED

        afresh = await store.admit(
            candidate(key="k1", expires_at=clock.at + timedelta(hours=1), noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert afresh.kind is not NotificationDispositionKind.DROP
        assert afresh.notification_id != first.notification_id

    async def test_a_key_re_offered_after_a_no_expiry_record_was_dismissed_is_not_a_duplicate(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §1's third clause: a candidate declaring no expiry is left where it was.

        Such a record's speech ends exactly where its actionability ends, because
        the horizon is the producer's own declared expiry and **no implementation
        may supply a default one** — a global window would be ADR-0130 §11's
        refused priority score in another costume, right for a calendar occurrence
        and uncalibratable for whatever ships next.

        The decision therefore buys nothing here, and says so rather than implying
        coverage it does not give: such a candidate can never interrupt at all,
        ADR-0130 §5 making a declared expiry the first condition of ``INTERRUPT``,
        so it cannot produce #1372's failure either.
        """
        first = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert first.notification_id is not None
        await store.dismiss(first.notification_id)

        second = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        assert second.kind is not NotificationDispositionKind.DROP
        assert second.notification_id != first.notification_id

    async def test_a_record_dropped_by_a_reconsideration_speaks_for_nothing(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §1: a ``DROP`` ends speech, and the case that makes it matter.

        A ``DROP`` on a reconsideration comes from an expiry or from a class
        lowered to ``off`` (ADR-0130 §5). While the class is ``off`` the reach
        condition is evaluated **before** the duplicate one, so suppression there
        would buy nothing — every offer of the key is dropped naming the reach and
        writes nothing either way. What it would cost is this: the owner changes
        their mind faster than the fact perishes, turns the class back up inside
        the candidate's lifetime, and must be reachable about it.
        """
        clock = MutableClock()
        store = factory(now=clock)
        expiry = NOW + timedelta(days=1)
        first = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert first.notification_id is not None
        await store.set_preferences(reaching(CLASS, NotificationReach.OFF))
        dropped = await store.reconsider(first.notification_id, policy=policy)
        assert dropped is not None
        assert dropped.kind is NotificationDispositionKind.DROP
        assert dropped.reason is NotificationCondition.REACH_OFF

        clock.advance(timedelta(minutes=5))
        await store.set_preferences(reaching(CLASS, NotificationReach.INTERRUPT))
        again = await store.admit(
            candidate(key="k1", expires_at=expiry, noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert again.kind is not NotificationDispositionKind.DROP
        assert again.notification_id != first.notification_id

    async def test_a_drop_silences_a_record_from_its_own_instant_and_not_before(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §1: a dropped record speaks for nothing **after it ceased**.

        Before that instant it is actionable, and an actionable record speaks —
        the first disjunct, not the second. So a store ruling at an instant
        *earlier* than a drop stamp it already holds must still read the record as
        a duplicate. Only a clock that ran backwards between the two writes
        produces one, and nothing in ADR-0130 promises a monotone clock: this seam
        takes its instant from an injected reading and §1's predicate is total
        over the record, answering at **any** instant rather than at the ones a
        well-behaved deployment happens to supply.

        **It is a store-divergence case rather than a deployment one**, which is
        why it belongs here. A backend narrowing its lookup by ``dropped_at IS
        NULL`` in storage answers "not a duplicate" where a backend asking the
        record answers "duplicate" — the two conforming stores disagreeing about
        the instant a key stops speaking, which is the drift ADR-0215 §7 puts the
        predicate on the type to prevent.
        """
        clock = MutableClock()
        store = factory(now=clock)
        expiry = NOW + timedelta(days=1)
        first = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert first.notification_id is not None
        clock.advance(timedelta(hours=1))
        await store.set_preferences(reaching(CLASS, NotificationReach.OFF))
        dropped = await store.reconsider(first.notification_id, policy=policy)
        assert dropped is not None
        assert dropped.kind is NotificationDispositionKind.DROP

        clock.at = NOW + timedelta(minutes=30)  # before the drop this store holds
        await store.set_preferences(reaching(CLASS, NotificationReach.HOLD))
        again = await store.admit(
            candidate(key="k1", expires_at=expiry, noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert again.kind is NotificationDispositionKind.DROP
        assert again.reason is NotificationCondition.DUPLICATE

    async def test_a_record_that_has_stopped_speaking_never_speaks_again(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §1's monotonicity, at the one boundary a store can move across.

        A dismissal offered to a record whose candidate has already expired changes
        nothing — the store reports ``False``, the cessation instant a retention
        horizon runs from not being movable by a second call — and it cannot revive
        the key either. A store that stamped the dismissal anyway and then read the
        second disjunct off it would suppress a key its own expiry had already
        freed, which is speech running backwards.
        """
        clock = MutableClock()
        store = factory(now=clock, retention=None)
        expiry = NOW + timedelta(hours=1)
        first = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert first.notification_id is not None

        clock.at = expiry
        assert await store.dismiss(first.notification_id) is False

        afresh = await store.admit(
            candidate(key="k1", expires_at=clock.at + timedelta(hours=1), noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert afresh.kind is not NotificationDispositionKind.DROP
        assert afresh.notification_id is not None
        assert await store.delete(afresh.notification_id) is True

        clock.advance(timedelta(days=3650))
        later = await store.admit(
            candidate(key="k1", expires_at=clock.at + timedelta(hours=1), noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert later.kind is not NotificationDispositionKind.DROP

    async def test_a_key_alternates_between_free_and_suppressed_with_nothing_purged(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §§1-2 over a retained tail, under ADR-0130 §7's ``retention = None``.

        Nothing is ever purged here, so every predecessor is still in the store on
        every offer — which is what makes this the case a store gets wrong by
        reading its retained rows as one set rather than by asking each of them
        whether it speaks. The key is admitted, freed by its first record's expiry,
        admitted again, suppressed while that second record stands dismissed inside
        its own expiry, and admitted once more past it.

        It is also where the lookup's *shape* shows: ADR-0215 §2 reads **every**
        record retained under the key rather than the most recently admitted one,
        because a store that ran under ADR-0130 §8 can hold two speaking for one
        key at once and carries no marker telling the two vintages apart.
        """
        clock = MutableClock()
        store = factory(now=clock, retention=None)
        first_expiry = NOW + timedelta(hours=1)
        first = await store.admit(
            candidate(key="k1", expires_at=first_expiry),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert first.notification_id is not None

        clock.at = first_expiry
        second_expiry = clock.at + timedelta(hours=1)
        second = await store.admit(
            candidate(key="k1", expires_at=second_expiry, noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert second.kind is not NotificationDispositionKind.DROP
        assert second.notification_id is not None
        assert await store.dismiss(second.notification_id) is True

        clock.advance(timedelta(minutes=30))
        suppressed = await store.admit(
            candidate(key="k1", expires_at=second_expiry, noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert suppressed.kind is NotificationDispositionKind.DROP
        assert suppressed.reason is NotificationCondition.DUPLICATE

        clock.at = second_expiry
        third = await store.admit(
            candidate(key="k1", expires_at=clock.at + timedelta(hours=1), noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert third.kind is not NotificationDispositionKind.DROP
        assert len(await store.held()) == 3

    async def test_a_key_re_offered_after_its_record_expired_is_not_a_duplicate(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """The same rule reached by expiry rather than by a dismissal (§7).

        Expiry ends actionability without deleting anything, so the record is
        still enumerable and still exported — and its key still speaks for
        nothing.
        """
        clock = MutableClock()
        store = factory(now=clock)
        expiry = NOW + timedelta(hours=1)
        first = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        clock.advance(timedelta(hours=2))

        second = await store.admit(
            candidate(key="k1", expires_at=clock.at + timedelta(hours=1), noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert second.kind is not NotificationDispositionKind.DROP
        assert {record.id for record in await store.held()} == {
            first.notification_id,
            second.notification_id,
        }

    # --- §7: the cap ------------------------------------------------------

    async def test_the_cap_refuses_at_its_boundary_and_displaces_nothing(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7, §11: the cap **refuses**, and an implementing lane may not relax it.

        The producer still holds what it proposed and can propose again; an
        evicted record is gone with nobody left to notice. That asymmetry is why
        ADR-0078 §7 chose refusal for the deferral queue and why §11 makes this
        one unrelaxable.
        """
        store = factory(now=MutableClock(), cap=1)
        admitted = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        refused = await store.admit(
            candidate(key="k2"), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        assert refused.kind is NotificationDispositionKind.DROP
        assert refused.reason is NotificationCondition.AT_CAP
        assert [record.id for record in await store.held()] == [admitted.notification_id]

    async def test_a_dismissal_frees_capacity_under_the_cap_while_its_key_still_speaks(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7 and ADR-0215 §3: the cap counts **actionable** records, and no others.

        Counting every retained record instead would make a hundred dismissed
        notifications under a retention of ``None`` close the store permanently —
        the failure the actionable-set choice exists to prevent.

        **The two populations are asserted together here, because it is one store
        answering two questions and the answers differ.** Capacity is about the
        list a person reads and suppression is about repeat contact over one fact;
        ADR-0215 §3 keeps the cap exactly where ADR-0130 §7 put it and forbids
        reading its widening into any clause. So the dismissed record's slot is
        free for another key at the same instant its own key is still shut.
        """
        store = factory(now=MutableClock(), cap=1)
        expiry = NOW + timedelta(hours=1)
        first = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert first.notification_id is not None
        assert await store.dismiss(first.notification_id) is True

        admitted = await store.admit(
            candidate(key="k2", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        assert admitted.kind is not NotificationDispositionKind.DROP

        still_shut = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        assert still_shut.kind is NotificationDispositionKind.DROP
        assert still_shut.reason is NotificationCondition.DUPLICATE

    # --- §5: reconsideration ---------------------------------------------

    async def test_a_record_held_behind_a_quiet_window_interrupts_once_it_clears(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§5's reconsideration, end to end, on the condition time resolves.

        Held behind the window, due at its end, re-ruled afresh against the
        standing state as it then is, and **not** read as a duplicate of itself —
        which is the one way a store could get this exactly backwards and drop
        every record it woke.
        """
        clock = MutableClock()
        store = factory(now=clock)
        await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
                quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
            )
        )
        held = await store.admit(
            candidate(expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert held.kind is NotificationDispositionKind.HOLD
        assert held.reason is NotificationCondition.QUIET_WINDOW
        assert held.notification_id is not None
        assert held.reconsider_at == datetime(2026, 8, 11, 13, 0, tzinfo=UTC)

        assert await store.due() == []
        clock.advance(timedelta(hours=1))
        assert [record.id for record in await store.due()] == [held.notification_id]
        again = await store.reconsider(held.notification_id, policy=policy)

        assert again is not None
        assert again.kind is NotificationDispositionKind.INTERRUPT
        assert again.notification_id == held.notification_id
        assert len(await store.held()) == 1

    async def test_a_record_held_behind_the_budget_interrupts_once_it_frees(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """The same path on the other condition time resolves (§5, §6).

        A unit is spent when a disposition is **recorded**, never when contact is
        attempted, so the window this waits on is computable with no channel in
        existence — which is what lets the bound hold at all today.
        """
        clock = MutableClock()
        store = factory(now=clock)
        await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
                interruption_budget=1,
                budget_window=timedelta(hours=2),
            )
        )
        spent = await store.admit(
            candidate(key="k1", expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert spent.kind is NotificationDispositionKind.INTERRUPT

        held = await store.admit(
            candidate(key="k2", expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert held.kind is NotificationDispositionKind.HOLD
        assert held.reason is NotificationCondition.BUDGET
        assert held.notification_id is not None
        assert held.reconsider_at == NOW + timedelta(hours=2)

        clock.advance(timedelta(hours=3))
        again = await store.reconsider(held.notification_id, policy=policy)

        assert again is not None
        assert again.kind is NotificationDispositionKind.INTERRUPT

    async def test_a_record_that_has_not_fallen_due_is_not_reconsidered(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """``reconsider_at`` is a floor: before it, nothing may re-rule.

        The ``None`` is a spelling for "there was nothing to do" rather than a
        fault, because a job driving this over a page of due records races other
        writers by construction.
        """
        clock = MutableClock()
        store = factory(now=clock)
        await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
                quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
            )
        )
        held = await store.admit(
            candidate(expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert held.notification_id is not None

        assert await store.reconsider(held.notification_id, policy=policy) is None
        assert await store.reconsider("no-such-record", policy=policy) is None

    # --- §6: a standing-setting write re-arms what it reaches -------------

    async def test_raising_a_class_to_interrupt_makes_a_held_record_due(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§6's ordinary case, and the leg's exit test in its natural order.

        Reach is not a condition time resolves, so a record held because its
        class was at ``hold`` carries no due instant from its ruling and would
        otherwise sit there until it expired — the user raises the class, agrees
        to be interrupted, and is not.
        """
        clock = MutableClock()
        store = factory(now=clock)
        held = await store.admit(
            candidate(expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert held.reason is NotificationCondition.REACH_INTERRUPT
        assert held.reconsider_at is None
        assert held.notification_id is not None

        touched = await store.set_preferences(reaching(CLASS, NotificationReach.INTERRUPT))

        assert touched == 1
        assert [record.id for record in await store.due()] == [held.notification_id]
        again = await store.reconsider(held.notification_id, policy=policy)
        assert again is not None
        assert again.kind is NotificationDispositionKind.INTERRUPT

    async def test_raising_the_budget_moves_a_doubly_held_record_earlier(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§6's argument for reading the **whole** failed set, as its own example.

        A record held inside a quiet window closing at 14:00 whose budget is also
        spent until 17:00 is due at 17:00. Raising the budget at 12:30 must move
        it to 12:30 — a rule reading only the recorded first reason sees "quiet
        window", leaves it at 17:00, and loses the hours the user just bought. It
        then re-rules and re-holds to 14:00, which is why ``reconsider_at`` is a
        floor rather than a schedule, and why a setting write may move it earlier.
        """
        opened = NOW - timedelta(hours=1)  # 11:00, before the quiet window opens
        clock = MutableClock(opened)
        store = factory(now=clock)
        settings = NotificationPreferences(
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            quiet_windows=(QuietWindow.between(time(12, 0), time(14, 0)),),
            interruption_budget=1,
            budget_window=timedelta(hours=6),
        )
        await store.set_preferences(settings)
        spent = await store.admit(
            candidate(key="k0", noticed_at=opened, expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert spent.kind is NotificationDispositionKind.INTERRUPT

        clock.advance(timedelta(minutes=75))  # 12:15, inside the window
        held = await store.admit(
            candidate(key="k1", noticed_at=clock.at, expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert held.failed == (
            NotificationCondition.QUIET_WINDOW,
            NotificationCondition.BUDGET,
        )
        assert held.reason is NotificationCondition.QUIET_WINDOW
        assert held.reconsider_at == opened + timedelta(hours=6)  # 17:00, the later of the two
        assert held.notification_id is not None

        clock.advance(timedelta(minutes=15))  # 12:30
        touched = await store.set_preferences(
            settings.model_copy(update={"interruption_budget": 5})
        )

        assert touched == 1
        record = await store.get(held.notification_id)
        assert record is not None
        assert record.reconsider_at == clock.at
        again = await store.reconsider(held.notification_id, policy=policy)
        assert again is not None
        assert again.kind is NotificationDispositionKind.HOLD
        assert again.reason is NotificationCondition.QUIET_WINDOW
        assert again.reconsider_at == datetime(2026, 8, 11, 14, 0, tzinfo=UTC)

    async def test_lowering_a_class_to_off_drops_every_actionable_held_record(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§6's exception, and the one direction that runs the other way.

        Every other setting change can only turn a hold into contact, so reaching
        a record it cannot help is merely wasted work. Turning a class off is a
        user asking for **less**, and a rule reading the failed set would leave a
        record held for an absent expiry actionable — suppressing duplicates
        forever — which is the one direction where under-reaching costs the user
        rather than the machine. The record below is exactly that one.
        """
        clock = MutableClock()
        store = factory(now=clock)
        no_expiry = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert no_expiry.reason is NotificationCondition.PERISHABLE
        assert no_expiry.reconsider_at is None
        assert no_expiry.notification_id is not None
        elsewhere = await store.admit(
            candidate(key="k2", notification_class=OTHER_CLASS),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert elsewhere.notification_id is not None

        touched = await store.set_preferences(reaching(CLASS, NotificationReach.OFF))

        assert touched == 1
        dropped = await store.reconsider(no_expiry.notification_id, policy=policy)
        assert dropped is not None
        assert dropped.kind is NotificationDispositionKind.DROP
        assert dropped.reason is NotificationCondition.REACH_OFF
        record = await store.get(no_expiry.notification_id)
        assert record is not None
        assert record.is_actionable_at(clock.at) is False
        untouched = await store.get(elsewhere.notification_id)
        assert untouched is not None
        assert untouched.reconsider_at is None

    async def test_no_setting_change_reaches_a_record_already_interrupted(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§6: reconsideration is an operation on a **held** record throughout.

        An ``INTERRUPT`` was a decision to reach the user, which by then may have
        been carried out; unmaking it is a transport question this ADR does not
        own and §10 leaves whole to the delivery seam.
        """
        clock = MutableClock()
        store = factory(now=clock)
        await store.set_preferences(reaching(CLASS, NotificationReach.INTERRUPT))
        interrupted = await store.admit(
            candidate(expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert interrupted.kind is NotificationDispositionKind.INTERRUPT
        assert interrupted.notification_id is not None

        touched = await store.set_preferences(reaching(CLASS, NotificationReach.OFF))

        assert touched == 0
        record = await store.get(interrupted.notification_id)
        assert record is not None
        assert record.kind is NotificationDispositionKind.INTERRUPT
        assert record.is_actionable_at(clock.at) is True

    # --- §3: two rulings never proceed on the same fact --------------------

    async def test_two_concurrent_offers_cannot_both_take_the_last_slot(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§3: the cap check and the write are one atomic act.

        Without it the cap is advisory, and the guarantee §7 states
        unconditionally — "at the cap a new candidate is ruled ``DROP``" —
        becomes a race the deployment loses first on the busiest day.
        """
        store = factory(now=MutableClock(), cap=1)

        rulings = await asyncio.gather(
            store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)),
            store.admit(candidate(key="k2"), policy=policy, score=rule_score(OWNERS_SCORE)),
        )

        kinds = [ruling.kind for ruling in rulings]
        assert kinds.count(NotificationDispositionKind.DROP) == 1
        assert len(await store.held()) == 1

    async def test_two_concurrent_offers_cannot_both_take_the_last_unit(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§3, on the budget: the read and the recording are one act.

        **The budget is what bounds a wrong producer.** A policy can be right
        about every individual candidate and still be intolerable in aggregate,
        and no per-candidate condition catches that — so a budget two racing
        rulings can both spend is no bound at all.
        """
        store = factory(now=MutableClock())
        await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
                interruption_budget=1,
            )
        )
        expires = NOW + timedelta(days=1)

        rulings = await asyncio.gather(
            store.admit(
                candidate(key="k1", expires_at=expires),
                policy=policy,
                score=rule_score(OWNERS_SCORE),
            ),
            store.admit(
                candidate(key="k2", expires_at=expires),
                policy=policy,
                score=rule_score(OWNERS_SCORE),
            ),
        )

        kinds = [ruling.kind for ruling in rulings]
        assert kinds.count(NotificationDispositionKind.INTERRUPT) == 1
        assert kinds.count(NotificationDispositionKind.HOLD) == 1

    async def test_two_concurrent_offers_of_one_key_cannot_both_find_it_absent(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§3, on the duplicate lookup: it and the write are one act.

        A ``HOLD`` racing another ``HOLD`` breaks duplicate suppression exactly
        as a raced ``INTERRUPT`` breaks the budget, which is why §3's clause
        covers **every** durable outcome rather than the interrupting one alone.
        """
        store = factory(now=MutableClock())

        rulings = await asyncio.gather(
            store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)),
            store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)),
        )

        kinds = [ruling.kind for ruling in rulings]
        assert kinds.count(NotificationDispositionKind.DROP) == 1
        assert len(await store.held()) == 1

    @pytest.mark.parametrize("destroy", ["delete", "clear", "purge"])
    async def test_destroying_an_interrupt_record_refunds_no_unit_of_budget(
        self, factory: StoreFactory, policy: NotificationPolicy, destroy: str
    ) -> None:
        """§5: "no spent unit is refunded except by an act that says so".

        A store deriving its spend count from the records it still holds refunds
        one on all three of these, and none of them says so. **The purge is the
        one that matters most**: it is a *scheduler's* act, so the bound §5 exists
        to make computable would widen on a timer wherever a deployment
        configured a retention shorter than the budget window — which is what the
        short retention below is.

        Destroying the record of an interruption does not unmake the
        interruption. What the user destroys is what the notification *said*; the
        budget is a rate limiter, and the instant it remembers carries no key, no
        summary and no class.
        """
        clock = MutableClock()
        store = factory(now=clock, retention=timedelta(minutes=1))
        await store.set_preferences(
            NotificationPreferences(
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
                interruption_budget=1,
                budget_window=timedelta(hours=6),
            )
        )
        spent = await store.admit(
            candidate(key="k1", expires_at=NOW + timedelta(minutes=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert spent.kind is NotificationDispositionKind.INTERRUPT
        assert spent.notification_id is not None

        if destroy == "delete":
            assert await store.delete(spent.notification_id) is True
        elif destroy == "clear":
            assert await store.clear() == 1
        else:
            assert await store.dismiss(spent.notification_id) is True
            # Past the record's own retention **and** past its candidate's
            # expiry, since a record still speaking for its key is not purged
            # whatever its retention says (ADR-0215 §4).
            clock.advance(timedelta(minutes=2))
            assert await store.purge() == 1
        assert await store.held() == []

        held = await store.admit(
            candidate(key="k2", noticed_at=clock.at, expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        assert held.kind is NotificationDispositionKind.HOLD
        assert held.reason is NotificationCondition.BUDGET

    # --- §7: retention -----------------------------------------------------

    async def test_no_actionable_record_is_purged_however_long_it_has_run(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7: retention yields, because §8's guarantee is unconditional.

        Measured from admission, a record whose expiry sits beyond the horizon is
        purged while still actionable — at which point its key suppresses
        nothing, a cursorless producer re-notices the same fact, and the same
        observation interrupts a second time on a schedule set by the retention
        figure.
        """
        clock = MutableClock()
        store = factory(now=clock, retention=timedelta(days=1))
        await store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE))

        clock.advance(timedelta(days=3650))

        assert await store.purge() == 0
        assert len(await store.held()) == 1

    @pytest.mark.parametrize("cessation", ["dismissed", "expired", "dropped"])
    async def test_retention_runs_from_cessation_and_the_horizon_is_exclusive(
        self, factory: StoreFactory, policy: NotificationPolicy, cessation: str
    ) -> None:
        """§7, §9: purged neither before nor **at** the horizon, but after it.

        Measured from the instant the record ceased to be actionable, and from
        that instant however it was reached — all three ways are asserted,
        because a store anchoring on ``admitted_at`` gets two of them right by
        accident whenever admission and cessation coincide.
        """
        retention = timedelta(days=7)
        clock = MutableClock()
        store = factory(now=clock, retention=retention)
        ceased_at = await self._cease(store, policy, clock, how=cessation)

        clock.at = ceased_at + retention
        assert await store.purge() == 0, "a record is retained at its horizon, not past it"

        clock.at = ceased_at + retention + timedelta(microseconds=1)
        assert await store.purge() == 1
        assert await store.held() == []

    async def test_a_dismissed_records_purge_waits_for_the_later_of_its_two_horizons(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §4: no record is purged while it still speaks for its key.

        This is ADR-0130 §7's own argument applied to the clause that moved.
        Without it, a deployment with a short retention reproduces #1372 on a
        slower schedule: the record is purged, its key suppresses nothing, and the
        cursorless producer's next re-notice interrupts a second time about a fact
        that has not yet perished.

        **Neither boundary direction moves.** Retention is still tested strictly —
        at the horizon the record is held, past it it is not — and §1's expiry
        horizon is still half-open, so a record whose expiry falls **later** than
        its retention horizon is purged *at* that expiry, speech ending there while
        retention elapsed strictly earlier.
        """
        retention = timedelta(hours=1)
        clock = MutableClock()
        store = factory(now=clock, retention=retention)
        expiry = NOW + timedelta(hours=3)
        ruling = await store.admit(
            candidate(key="k1", expires_at=expiry), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None
        assert await store.dismiss(ruling.notification_id) is True

        clock.at = NOW + retention + timedelta(microseconds=1)
        assert await store.purge() == 0, "retention elapsed, but the key still speaks"
        clock.at = expiry - timedelta(microseconds=1)
        assert await store.purge() == 0

        clock.at = expiry

        assert await store.purge() == 1
        assert await store.held() == []

    async def test_a_dismissed_record_whose_fact_perishes_first_is_purged_where_it_always_was(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §4's other half: it lengthens nothing that was already there.

        Where the candidate's expiry falls at or before the retention horizon the
        clause adds nothing at all, and the record is purged exactly where ADR-0130
        §7 put it — strictly after ``ceased + retention``, never at it. A record
        dismissed at ``D`` whose candidate expired at ``D + 1 hour`` under a
        retention of seven days was purgeable strictly after ``D + 7 days`` before
        this decision and still is.
        """
        retention = timedelta(days=7)
        clock = MutableClock()
        store = factory(now=clock, retention=retention)
        ruling = await store.admit(
            candidate(key="k1", expires_at=NOW + timedelta(hours=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert ruling.notification_id is not None
        assert await store.dismiss(ruling.notification_id) is True
        horizon = NOW + retention

        clock.at = horizon
        assert await store.purge() == 0, "a record is retained at its horizon, not past it"

        clock.at = horizon + timedelta(microseconds=1)

        assert await store.purge() == 1
        assert await store.held() == []

    async def test_a_dropped_record_is_purged_at_its_retention_horizon_whatever_its_expiry(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0215 §1's precedence, seen through §4's guard: a ``DROP`` ends speech.

        A record a reconsideration dropped speaks for nothing from the instant it
        ceased, however far in the future its candidate's expiry lies, so §4's
        clause reaches it not at all and it is purged strictly after its retention
        horizon — exactly where ADR-0130 §7 has it.

        The store-reachable half of §7's obligation. A record carrying a dismissal
        **beside** the drop cannot be built through this Protocol — ``dismiss``
        refuses a record that is not actionable and a reconsideration never reaches
        a dismissed one — so the pair itself is pinned directly on the type, in
        ``tests/core/test_notification_types.py``.
        """
        retention = timedelta(hours=1)
        clock = MutableClock()
        store = factory(now=clock, retention=retention)
        ruling = await store.admit(
            candidate(key="k1", expires_at=NOW + timedelta(days=3650)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert ruling.notification_id is not None
        await store.set_preferences(reaching(CLASS, NotificationReach.OFF))
        dropped = await store.reconsider(ruling.notification_id, policy=policy)
        assert dropped is not None
        assert dropped.kind is NotificationDispositionKind.DROP

        clock.at = NOW + retention
        assert await store.purge() == 0

        clock.at = NOW + retention + timedelta(microseconds=1)

        assert await store.purge() == 1
        assert await store.held() == []

    async def test_a_retention_of_none_is_never_purged(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7: ``None`` is the deliberate "keep them", and it is complete.

        The duration axis is where the escape lives, the cap having no
        "unlimited" spelling — so this is the one way a user says "hold on to
        these", and a store treating it as zero would destroy exactly what they
        asked to keep.
        """
        clock = MutableClock()
        store = factory(now=clock, retention=None)
        ceased_at = await self._cease(store, policy, clock, how="dismissed")

        clock.at = ceased_at + timedelta(days=3650)

        assert await store.purge() == 0
        assert len(await store.held()) == 1

    async def test_a_retention_horizon_past_the_calendar_purges_nothing(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7's exclusive horizon, at the far edge of the range §7 leaves unbounded.

        §7 puts **no ceiling** on a retention — the deliberate escape is ``None``
        — so a record that ceased yesterday under a retention of some ten thousand
        years has a horizon outside the calendar entirely. Elapsed is elapsed: it
        has not arrived and will not, so this is the clause above asserted where
        the sum ``ceased + retention`` cannot be formed, rather than a new one.

        **It belongs in the shared suite rather than in either backend's**,
        because a horizon nobody can represent is exactly where two
        implementations diverge silently: one raises out of ``purge``, the other
        reads the failure as "not yet", and §7's boundary stops having one
        definition. The figure below is inside what a durable backend can stamp as
        exact microseconds in a signed 64-bit column, so no implementation may
        refuse it at admission and answer the question that way.

        The record must also **survive**: a ``purge`` that returned zero because
        it abandoned the sweep would satisfy a count-only assertion, and ADR-0083
        §7's job sweeps two other stores in the same operation.
        """
        retention = timedelta(days=4_000_000)
        clock = MutableClock()
        store = factory(now=clock, retention=retention)
        ceased_at = await self._cease(store, policy, clock, how="dismissed")
        with pytest.raises(OverflowError):
            ceased_at + retention  # the horizon itself, unrepresentable

        clock.advance(timedelta(days=3650))

        assert await store.purge() == 0
        assert len(await store.held()) == 1

    async def _cease(
        self,
        store: NotificationStore,
        policy: NotificationPolicy,
        clock: MutableClock,
        *,
        how: str,
    ) -> datetime:
        """Admit one record and end its actionability the named way.

        Args:
            store: The subject.
            policy: The ruling to apply.
            clock: The clock the subject reads, moved as the case needs.
            how: ``dismissed``, ``expired`` or ``dropped``.

        Returns:
            The instant the record ceased to be actionable.
        """
        if how == "expired":
            expiry = clock.at + timedelta(hours=1)
            await store.admit(
                candidate(key="k1", expires_at=expiry),
                policy=policy,
                score=rule_score(OWNERS_SCORE),
            )
            clock.at = expiry
            return expiry
        if how == "dismissed":
            ruling = await store.admit(
                candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
            )
            assert ruling.notification_id is not None
            clock.advance(timedelta(hours=1))
            assert await store.dismiss(ruling.notification_id) is True
            return clock.at
        ruling = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None
        clock.advance(timedelta(hours=1))
        await store.set_preferences(reaching(CLASS, NotificationReach.OFF))
        dropped = await store.reconsider(ruling.notification_id, policy=policy)
        assert dropped is not None
        assert dropped.kind is NotificationDispositionKind.DROP
        return clock.at

    # --- §9: the four data-right shapes -----------------------------------

    async def test_a_deleted_record_is_gone_from_the_enumeration_and_the_export(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """§9, ADR-0004 §6: the delete right, and what it must actually reach.

        **A dismissal is not a deletion**, so this surface is the one the delete
        right reaches and that one is not. An implementation hiding a deleted
        record from the enumeration while leaving it in the export would hand the
        user back, in a file they asked for, the thing they asked to destroy.
        """
        ruling = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None

        assert await store.delete(ruling.notification_id) is True

        assert await store.held() == []
        assert await store.export() == []
        assert await store.get(ruling.notification_id) is None
        assert await store.delete(ruling.notification_id) is False

    async def test_a_dismissed_record_stays_readable_and_exported(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """§9: dismissal ends actionability and leaves the record readable.

        Which is what makes the two acts different rather than two spellings of
        one, and what §7 means by "expiry deletes nothing".
        """
        ruling = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None

        assert await store.dismiss(ruling.notification_id) is True

        assert [record.id for record in await store.held()] == [ruling.notification_id]
        assert [record.id for record in await store.export()] == [ruling.notification_id]
        assert await store.dismiss(ruling.notification_id) is False

    async def test_clear_destroys_every_record(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """§9: the sweep half of the data right, unconditional as ``delete`` is."""
        await store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE))
        await store.admit(candidate(key="k2"), policy=policy, score=rule_score(OWNERS_SCORE))

        assert await store.clear() == 2

        assert await store.export() == []

    async def test_clear_leaves_the_standing_settings_alone(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """The settings are the user's *choices*, not the user's notifications.

        A sweep that silently restored every class to ``hold`` would undo a
        "never tell me this" the user meant to keep, which is the one direction
        §6 says costs the user rather than the machine.
        """
        await store.set_preferences(reaching(CLASS, NotificationReach.OFF))
        await store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE))

        await store.clear()

        preferences = await store.preferences()
        assert preferences.reach_for(CLASS) is NotificationReach.OFF

    async def test_the_enumeration_orders_oldest_first(
        self, factory: StoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0078 §7's ordering, taken for its reason (§11).

        The cap refuses rather than evicts, so the record blocking a newer one is
        the oldest actionable one and belongs on the first page. §11 declines an
        urgency-ordered or imminent-expiry view here as ADR-0078 §7 declined it
        there.
        """
        clock = MutableClock()
        store = factory(now=clock)
        first = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        clock.advance(timedelta(minutes=5))
        second = await store.admit(
            candidate(key="k2", noticed_at=clock.at), policy=policy, score=rule_score(OWNERS_SCORE)
        )

        assert [record.id for record in await store.held()] == [
            first.notification_id,
            second.notification_id,
        ]
        assert [record.id for record in await store.held(limit=1)] == [first.notification_id]
        assert [record.id for record in await store.held(limit=1, offset=1)] == [
            second.notification_id
        ]

    @pytest.mark.parametrize(
        "bad", [-1, 2**63, 1.5, True], ids=["negative", "wide", "float", "bool"]
    )
    async def test_a_malformed_page_argument_is_refused(
        self, store: NotificationStore, bad: object
    ) -> None:
        """ADR-0073 §2's posture, inherited rather than restated.

        **The type is part of the range.** Two stores disagreeing about a bad
        argument — one slicing a list on ``1.5`` where the other raises out of its
        driver — is the failure that rule exists to stop.
        """
        with pytest.raises(ValueError, match="limit"):
            await store.held(limit=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="offset"):
            await store.held(offset=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="limit"):
            await store.due(limit=bad)  # type: ignore[arg-type]

    # --- §2: Tier 0 never reaches this store ------------------------------

    async def test_a_secret_candidate_is_refused_at_validation_and_reaches_no_store(
        self, store: NotificationStore, policy: NotificationPolicy
    ) -> None:
        """§2: refused **at validation**, not gated at disposition.

        ADR-0004 §3 is unconditional that a Tier 0 value lives in the OS keyring,
        "never in the memory database, never in a committed file", and this store
        is a database holding free text a producer wrote to be shown to a person.
        Refusing at construction is what keeps that true of *every* disposition,
        including the held one — a rule that only stopped Tier 0 interrupting
        would still have written it down.
        """
        with pytest.raises(ValueError, match="SECRET"):
            candidate(sensitivity=DataTier.SECRET)

        assert await store.export() == []

    # --- a store bound to a sight (ADR-0383 §7, §8, §9:3, §11) ---------------------

    @pytest.fixture
    @abstractmethod
    def sight_factory(self) -> SightStoreFactory:
        """Build fresh, empty subjects in a mode, their ids from a counter starting afresh.

        Two subjects given one history mint the same ids; each one's bindings withhold or
        count as the mode says (ADR-0383 §7:10). The cases of ADR-0383 §7, §8, §9:3 and
        §11 build the stores they compare with it.
        """

    @pytest.mark.parametrize("sight_name", list(SIGHTS))
    async def test_a_bound_store_answers_as_the_same_store_holding_only_what_its_sight_sees(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy, sight_name: str
    ) -> None:
        """§9:3's shared obligation, for every read member (§7:2, §8:1, §8:2).

        Two stores take one history; from the second every record the sight does not see
        is deleted, which refunds no unit of budget and changes no setting. The first,
        bound to the sight and withholding, answers every call in the battery as the
        second does: the same records in the same order, every page and offset, what is
        due, the export, the settings, and "not found" for a record it does not hold.
        """
        sight = SIGHTS[sight_name]
        bound_clock, only_clock = MutableClock(), MutableClock()
        bound_store = sight_factory(mode=SightMode.WITHHOLD, now=bound_clock)
        holding_only = sight_factory(mode=SightMode.WITHHOLD, now=only_clock)
        ids = await _sight_history(bound_store, bound_clock, policy)
        assert await _sight_history(holding_only, only_clock, policy) == ids
        for record in await holding_only.export():
            if not sight.sees(record.home):
                assert await holding_only.delete(record.id) is True
        await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery(ids))

    async def test_the_sights_hold_the_records_six_says(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """The obligation above has something to bite on: each sight's held records.

        The owner's work holds every record; a run over the owner's domain the owner's;
        one over the shared things, and a work for no one, the shared things'; an
        unidentified sender's work and a producer with no facts, none, since no record is
        recorded as made by an activation (§6, §7:4).
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        await _sight_history(store, clock, policy)
        records = await store.export()
        owners = {one.id for one in records if one.home == RecordHome.owners()}
        shared = {one.id for one in records if one.home == RecordHome.shared()}
        assert owners
        assert shared
        held = {
            name: {one.id for one in await store.bound(sight).export()}
            for name, sight in SIGHTS.items()
        }
        assert held == {
            "owners-work": owners | shared,
            "unidentified-senders-work": set(),
            "work-for-no-one": shared,
            "producer-with-no-facts": set(),
            "run-over-the-shared-things": shared,
            "run-over-the-owners-domain": owners,
        }

    async def test_a_record_scored_anyone_in_another_home_is_not_seen_by_a_no_one_bound(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0393 §6:3: a held notification is seen by its home alone, whatever its score.

        One of the owner's, scored anyone, is withheld from a work for no one, which sees
        the shared things by home, in the export and by its id; the unbound store holds
        it with the score it was given.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        ruling = await store.admit(
            candidate(key="own-anyone", score=OWNERS_AT_ANYONE),
            policy=policy,
            score=rule_score(Placement()),
        )
        assert ruling.notification_id is not None, ruling
        [record] = await store.export()
        assert record.placement.reach.is_anyone
        bound = store.bound(SIGHTS["work-for-no-one"])
        assert await bound.export() == []
        assert await bound.dismiss(ruling.notification_id) is False

    async def test_a_write_naming_a_record_a_bound_store_does_not_hold_is_as_for_one_never_written(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7:5, §8:2: ``False`` and ``None``, writing nothing; a sweep reaches the held alone.

        A dismissal, a deletion and a reconsideration naming a record the binding does not
        hold change nothing; ``clear`` removes and counts only the records it holds, and
        the rest stand.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        ids = await _sight_history(store, clock, policy)
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        before = await store.export()
        assert await bound.dismiss(ids["shared-held"]) is False
        assert await bound.delete(ids["shared-held"]) is False
        assert await bound.reconsider(ids["shared-held"], policy=policy) is None
        assert await store.export() == before
        assert await store.reconsider(ids["shared-held"], policy=policy) is not None
        owners = [one.id for one in before if one.home == RecordHome.owners()]
        assert await bound.clear() == len(owners)
        assert {one.id for one in await store.export()} == {
            one.id for one in before if one.home == RecordHome.shared()
        }

    async def test_a_bound_stores_purge_reaches_only_what_it_holds(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7:2: a purge removes, and counts, only the purgeable records it holds."""
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        gone: dict[RecordHome, str] = {}
        for home in (RecordHome.owners(), RecordHome.shared()):
            ruling = await store.admit(
                candidate(
                    key=f"k-{home.kind}",
                    expires_at=NOW + timedelta(hours=1),
                    score=HOME_STAMPS[home],
                ),
                policy=policy,
                score=rule_score(OWNERS_SCORE),
            )
            assert ruling.notification_id is not None
            assert await store.dismiss(ruling.notification_id) is True
            gone[home] = ruling.notification_id
        clock.advance(timedelta(days=30))
        assert await store.bound(SIGHTS["run-over-the-shared-things"]).purge() == 1
        assert await store.get(gone[RecordHome.shared()]) is None
        assert await store.get(gone[RecordHome.owners()]) is not None
        assert await store.purge() == 1

    async def test_an_admission_through_a_binding_is_ruled_against_the_records_it_holds(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7:2, §8:1, §8:2: the duplicate lookup and the cap read the held records alone.

        A record of another home speaking for the key does not make an offer a duplicate,
        nor does it fill a slot under the cap, so nothing about it shows through the
        ruling; and no admission drops, displaces or changes it. Unbound, both rule
        ``DROP``.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock, cap=1)
        shared = await store.admit(
            candidate(key="k1", score=A_STRANGERS_STAMPS),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert shared.notification_id is not None
        before = await store.get(shared.notification_id)
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        duplicate = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert duplicate.reason is NotificationCondition.DUPLICATE
        at_cap = await store.admit(
            candidate(key="k2"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert at_cap.reason is NotificationCondition.AT_CAP
        admitted = await bound.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert admitted.kind is NotificationDispositionKind.HOLD
        assert admitted.notification_id is not None
        assert await store.get(shared.notification_id) == before
        record = await bound.get(admitted.notification_id)
        assert record is not None
        assert record.home == RecordHome.owners()

    async def test_a_withholding_binding_drops_a_duplicate_and_refuses_over_its_cap(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0388 §6:1, §6:2; ADR-0130 §7, §8: the limits hold whole for the home it sees.

        Bound to a run over the owner's domain and withholding, with a cap of one, the
        store holds the owner's records: a second offer of a key is dropped as a
        duplicate, and an offer of another key is dropped on the cap, as before the
        format step; one record is written.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock, cap=1)
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        first = await bound.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        duplicate = await bound.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        over = await bound.admit(candidate(key="k2"), policy=policy, score=rule_score(OWNERS_SCORE))
        assert first.kind is NotificationDispositionKind.HOLD
        assert (duplicate.kind, duplicate.reason) == (
            NotificationDispositionKind.DROP,
            NotificationCondition.DUPLICATE,
        )
        assert (over.kind, over.reason) == (
            NotificationDispositionKind.DROP,
            NotificationCondition.AT_CAP,
        )
        assert [record.id for record in await store.held()] == [first.notification_id]

    async def test_a_withholding_admission_whose_record_lands_outside_the_sight_is_refused(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0388 §6:2: withholding, the write is made only where the sight sees its home.

        A candidate whose only speaker is Unknown makes a record whose score derives the
        shared things (ADR-0417 §9). Bound to a run over the owner's domain and
        withholding, the store refuses it before its atomic act: twice offered, neither is
        written, so nothing lands in a home the sight's limits do not read, and no unit
        of budget is spent; the same offer through a run over the shared things is made.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        await store.set_preferences(
            NotificationPreferences(
                interruption_budget=1,
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            )
        )
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        for _ in range(2):
            with pytest.raises(ValueError, match=r"ADR-0388 §6:2"):
                await bound.admit(
                    candidate(
                        key="k1", expires_at=NOW + timedelta(days=1), score=A_STRANGERS_STAMPS
                    ),
                    policy=policy,
                    score=rule_score(OWNERS_SCORE),
                )
        assert await store.held() == []
        spent = await bound.admit(
            candidate(key="k2", expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert spent.kind is NotificationDispositionKind.INTERRUPT
        shared = await store.bound(SIGHTS["run-over-the-shared-things"]).admit(
            candidate(key="k1", score=A_STRANGERS_STAMPS),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert shared.notification_id is not None

    async def test_a_counting_admission_answers_as_an_unbound_store_does(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0388 §1 ("changes nothing a bound store in the counting mode answers"),
        ruling A9: the refusal outside the sight is the withholding mode's alone.

        Bound to a run over the owner's domain in the counting mode, offers whose records
        land in the shared things are ruled and written exactly as an unbound store rules
        and writes them: the first interrupts and spends the one unit of budget, a second
        offer of its key is dropped as a duplicate, and an offer of another key is held on
        the spent budget. The dispositions, the records and the budget match the unbound
        store's, step by step.
        """
        offers = [
            candidate(key="k1", expires_at=NOW + timedelta(days=1), score=A_STRANGERS_STAMPS),
            candidate(key="k1", expires_at=NOW + timedelta(days=1), score=A_STRANGERS_STAMPS),
            candidate(key="k2", expires_at=NOW + timedelta(days=1), score=A_STRANGERS_STAMPS),
        ]
        answered: list[list[NotificationDisposition]] = []
        records: list[list[HeldNotification]] = []
        for binding in ("unbound", "counting"):
            store = sight_factory(mode=SightMode.COUNT, now=MutableClock())
            await store.set_preferences(
                NotificationPreferences(
                    interruption_budget=1,
                    reaches=(
                        ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),
                    ),
                )
            )
            admitting = (
                store if binding == "unbound" else store.bound(SIGHTS["run-over-the-owners-domain"])
            )
            answered.append(
                [
                    await admitting.admit(offered, policy=policy, score=rule_score(OWNERS_SCORE))
                    for offered in offers
                ]
            )
            records.append(await store.held())
        unbound, counting = answered
        assert counting == unbound
        assert [(one.kind, one.reason) for one in counting] == [
            (NotificationDispositionKind.INTERRUPT, NotificationCondition.PERISHABLE),
            (NotificationDispositionKind.DROP, NotificationCondition.DUPLICATE),
            (NotificationDispositionKind.HOLD, NotificationCondition.BUDGET),
        ]
        assert records[1] == records[0]
        assert [one.home for one in records[1]] == [RecordHome.shared()] * 2

    async def test_the_budget_is_spent_alike_bound_or_not(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§8:5: the spend ledger counts interruptions recorded, not records, store-wide.

        A unit an admission of another home spent is spent for a binding too, so a
        perishable offer through it is held on the budget rather than interrupting.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        await store.set_preferences(
            NotificationPreferences(
                interruption_budget=1,
                reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
            )
        )
        spent = await store.admit(
            candidate(key="k1", expires_at=NOW + timedelta(days=1), score=A_STRANGERS_STAMPS),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert spent.kind is NotificationDispositionKind.INTERRUPT
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        held = await bound.admit(
            candidate(key="k2", expires_at=NOW + timedelta(days=1)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert held.kind is NotificationDispositionKind.HOLD
        assert held.reason is NotificationCondition.BUDGET

    async def test_a_setting_written_through_a_binding_re_arms_only_what_it_holds(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7:5: the setting is the store's; the re-arming changes held records alone.

        Two records held for a quiet window, one of each home; a binding over the
        owner's domain removes the window, which stands for every later read, and makes
        due only the owner's record, answering one.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        quiet = NotificationPreferences(
            quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
        )
        await store.set_preferences(quiet)
        held: dict[RecordHome, str] = {}
        for home in (RecordHome.owners(), RecordHome.shared()):
            ruling = await store.admit(
                candidate(
                    key=f"k-{home.kind}",
                    expires_at=NOW + timedelta(days=1),
                    score=HOME_STAMPS[home],
                ),
                policy=policy,
                score=rule_score(OWNERS_SCORE),
            )
            assert ruling.notification_id is not None
            held[home] = ruling.notification_id
        shared_before = await store.get(held[RecordHome.shared()])
        clock.advance(timedelta(minutes=5))
        open_window = quiet.model_copy(update={"quiet_windows": ()})
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        assert await bound.set_preferences(open_window) == 1
        assert await store.preferences() == open_window
        assert await store.get(held[RecordHome.shared()]) == shared_before
        owners = await store.get(held[RecordHome.owners()])
        assert owners is not None
        assert owners.reconsider_at == clock.at

    async def test_a_store_bound_in_the_counting_mode_answers_as_unbound_and_counts(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7:10, §11:1 to §11:3: counting changes no answer and writes one event a read.

        Every call in the battery answers through a counting binding as the unbound store
        does, and no write is refused for the sight. A read's event carries the store,
        the member, how many records it gave back, how many the sight would have withheld
        by reason, and the reader and bounds as codes, and nothing else: no id, no text.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.COUNT, now=clock)
        ids = await _sight_history(store, clock, policy)
        sight = SIGHTS["unidentified-senders-work"]
        await assert_answers_alike(store.bound(sight), store, _sight_battery(ids))
        with structlog.testing.capture_logs() as events:
            exported = await store.bound(sight).export()
        counted = [event for event in events if event["event"] == "sight_counted"]
        assert counted == [
            {
                "event": "sight_counted",
                "log_level": "info",
                "store": "notifications",
                "member": "export",
                "given": len(exported),
                "other_home": 0,
                "no_home": 0,
                "sees_nothing": len(exported),
                "reader": "work",
                "bounds": ["anyone", "person_owner"],
            }
        ]
        assert await store.bound(sight).dismiss(ids["owners-held"]) is True

    async def test_every_read_member_writes_one_count_event_when_counting(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§11:1: one event for each read, named by its member; the writes write none.

        The settings, which are no record, count none.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.COUNT, now=clock)
        ids = await _sight_history(store, clock, policy)
        bound = store.bound(SIGHTS["run-over-the-owners-domain"])
        everything = await store.export()
        shared = sum(one.home == RecordHome.shared() for one in everything)
        due = await store.due()
        due_shared = sum(one.home == RecordHome.shared() for one in due)
        calls: list[tuple[str, Callable[[NotificationStore], Awaitable[object]], int, int]] = [
            ("get", lambda s: s.get(ids["shared-held"]), 1, 1),
            ("get", lambda s: s.get("ntf-never"), 0, 0),
            ("held", lambda s: s.held(), len(everything), shared),
            ("due", lambda s: s.due(), len(due), due_shared),
            ("export", lambda s: s.export(), len(everything), shared),
            ("preferences", lambda s: s.preferences(), 0, 0),
        ]
        for member, call, given, other_home in calls:
            with structlog.testing.capture_logs() as events:
                await call(bound)
            counted = [event for event in events if event["event"] == "sight_counted"]
            assert [
                (event["member"], event["given"], event["other_home"]) for event in counted
            ] == [(member, given, other_home)], member
            assert counted[0]["bounds"] == ["domain", "person_owner"]
        with structlog.testing.capture_logs() as events:
            await bound.admit(candidate(key="later"), policy=policy, score=rule_score(OWNERS_SCORE))
            await bound.dismiss(ids["shared-held"])
            await bound.set_preferences(NotificationPreferences())
        assert not [event for event in events if event["event"] == "sight_counted"]

    async def test_a_store_bound_twice_is_bound_to_the_meet_of_the_two_sights(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§6:6, §7:1: binding again never widens; two sights that do not meet are refused."""
        clock = MutableClock()
        store = sight_factory(mode=SightMode.WITHHOLD, now=clock)
        await _sight_history(store, clock, policy)
        owners = SIGHTS["owners-work"]
        assert await store.bound(owners).bound(SIGHTS["unidentified-senders-work"]).export() == []
        with pytest.raises(ValueError, match="meet"):
            store.bound(owners).bound(SIGHTS["run-over-the-shared-things"])

    async def test_a_bound_store_reads_what_the_unbound_store_writes_after_binding(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """§7:1: a binding is over the store's own records and settings, not a copy."""
        store = sight_factory(mode=SightMode.WITHHOLD, now=MutableClock())
        bound = store.bound(SIGHTS["run-over-the-shared-things"])
        later = await store.admit(
            candidate(key="later", score=A_STRANGERS_STAMPS),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert later.notification_id is not None
        assert await bound.get(later.notification_id) is not None
        settings = reaching(CLASS, NotificationReach.INTERRUPT)
        await store.set_preferences(settings)
        assert await bound.preferences() == settings
        assert await bound.delete(later.notification_id) is True
        assert await store.get(later.notification_id) is None

    # --- a store bound to the owner's sight (ADR-0385 §3:3 to §3:5) ----------------

    @pytest.mark.parametrize("mode", list(SightMode))
    @pytest.mark.parametrize("act", list(_OWNERS_ACTS))
    async def test_the_owners_sight_is_withheld_for_in_either_mode_and_counts_nothing(
        self,
        sight_factory: SightStoreFactory,
        policy: NotificationPolicy,
        act: str,
        mode: SightMode,
    ) -> None:
        """ADR-0385 §3:5: bound to the owner's sight, a store withholds in either mode.

        §9:3's obligation, with the bound store built in ``mode``: it answers every call
        in the battery as the same store holding only what the owner's sight sees, in
        the counting build too, and writes no ``sight_counted`` event (ADR-0383 §11:1).
        """
        sight = _OWNERS_ACTS[act]
        bound_clock, only_clock = MutableClock(), MutableClock()
        bound_store = sight_factory(mode=mode, now=bound_clock)
        holding_only = sight_factory(mode=SightMode.WITHHOLD, now=only_clock)
        ids = await _sight_history(bound_store, bound_clock, policy)
        assert await _sight_history(holding_only, only_clock, policy) == ids
        for record in await holding_only.export():
            if not sight.sees(record.home):
                assert await holding_only.delete(record.id) is True
        with structlog.testing.capture_logs() as events:
            await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery(ids))
        assert not [event for event in events if event["event"] == "sight_counted"]

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_holds_the_domain_it_names_and_from_none_both(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy, mode: SightMode
    ) -> None:
        """ADR-0385 §3:3, §3:4: from none both homes; from a domain that domain alone."""
        clock = MutableClock()
        store = sight_factory(mode=mode, now=clock)
        await _sight_history(store, clock, policy)
        records = await store.export()
        owners = {one.id for one in records if one.home == RecordHome.owners()}
        shared = {one.id for one in records if one.home == RecordHome.shared()}
        assert owners
        assert shared
        held = {
            name: {one.id for one in await store.bound(sight).export()}
            for name, sight in _OWNERS_ACTS.items()
        }
        assert held == {
            "from-none": owners | shared,
            "from-the-owners-domain": owners,
            "from-the-shared-things": shared,
        }

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_refuses_a_write_naming_a_record_it_does_not_see(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy, mode: SightMode
    ) -> None:
        """ADR-0383 §7:5, §8:2 for the owner's sight, in either mode.

        A dismissal, a deletion and a reconsideration naming a record of the domain the
        act did not name answer as for one never written and change nothing.
        """
        clock = MutableClock()
        store = sight_factory(mode=mode, now=clock)
        ids = await _sight_history(store, clock, policy)
        before = await store.export()
        for act, unseen in (
            ("from-the-owners-domain", ids["shared-held"]),
            ("from-the-shared-things", ids["owners-held"]),
        ):
            bound = store.bound(_OWNERS_ACTS[act])
            assert await bound.get(unseen) is None
            assert await bound.dismiss(unseen) is False
            assert await bound.delete(unseen) is False
            assert await bound.reconsider(unseen, policy=policy) is None
        assert await store.export() == before

    async def test_a_counting_store_bound_to_a_runs_sight_still_counts(
        self, sight_factory: SightStoreFactory, policy: NotificationPolicy
    ) -> None:
        """ADR-0383 §7:10, §11:1 stand for every other reader of a store built to count.

        Bound to the owner's sight, the store withholds and counts nothing; the same
        store bound to a run's sight answers as unbound and counts, as before.
        """
        clock = MutableClock()
        store = sight_factory(mode=SightMode.COUNT, now=clock)
        ids = await _sight_history(store, clock, policy)
        with structlog.testing.capture_logs() as events:
            withheld = await store.bound(_OWNERS_ACTS["from-the-shared-things"]).get(
                ids["owners-held"]
            )
            counted_read = await store.bound(SIGHTS["run-over-the-shared-things"]).get(
                ids["owners-held"]
            )
        counted = [event for event in events if event["event"] == "sight_counted"]
        assert withheld is None
        assert counted_read is not None
        assert [(event["member"], event["reader"], event["other_home"]) for event in counted] == [
            ("get", "run", 1)
        ]


async def _sight_history(
    store: NotificationStore, clock: MutableClock, policy: NotificationPolicy
) -> dict[str, str]:
    """Write one history of records of both homes into ``store``, by the unbound doors.

    Records held for a quiet window and so due once it closes, held at a class's reach
    and due never, one dismissed, a duplicate dropped, one reconsidered into an
    interruption and one interrupting, so every read member has records of both homes
    to give back. Returns each record's id by name.
    """
    await store.set_preferences(
        NotificationPreferences(
            quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
            reaches=(ClassReach(notification_class=CLASS, reach=NotificationReach.INTERRUPT),),
        )
    )
    perishes = NOW + timedelta(days=1)
    offers = [
        ("owners-due", candidate(key="own-1", expires_at=perishes), RecordHome.owners()),
        ("shared-held", candidate(key="sh-1", expires_at=perishes), RecordHome.shared()),
        (
            "owners-held",
            candidate(key="own-2", notification_class=OTHER_CLASS),
            RecordHome.owners(),
        ),
        ("shared-due", candidate(key="sh-2", expires_at=perishes), RecordHome.shared()),
        ("shared-kept", candidate(key="sh-3", notification_class=OTHER_CLASS), RecordHome.shared()),
    ]
    ids: dict[str, str] = {}
    for name, offered, home in offers:
        homed = offered.model_copy(update={"score": HOME_STAMPS[home]})
        ruling = await store.admit(homed, policy=policy, score=rule_score(OWNERS_SCORE))
        assert ruling.notification_id is not None, ruling
        ids[name] = ruling.notification_id
        clock.advance(timedelta(minutes=1))
    assert await store.dismiss(ids["shared-kept"]) is True
    dropped = await store.admit(
        candidate(key="own-1"), policy=policy, score=rule_score(OWNERS_SCORE)
    )
    assert dropped.notification_id is None
    clock.advance(timedelta(hours=1))
    assert await store.reconsider(ids["shared-due"], policy=policy) is not None
    late = await store.admit(
        candidate(key="own-3", expires_at=perishes), policy=policy, score=rule_score(OWNERS_SCORE)
    )
    assert late.notification_id is not None
    ids["owners-late"] = late.notification_id
    return ids


def _on(member: str, *args: Any, **kwargs: Any) -> Callable[[NotificationStore], Awaitable[object]]:
    """A call of ``member`` with these arguments, made on whichever store it is given."""

    def call(store: NotificationStore) -> Awaitable[object]:
        return cast("Awaitable[object]", getattr(store, member)(*args, **kwargs))

    return call


def _sight_battery(ids: dict[str, str]) -> list[ReadCall[NotificationStore]]:
    """Every read member, with the arguments that reach its pages, order and "not found"."""
    calls: list[ReadCall[NotificationStore]] = [
        ReadCall(f"get({record_id})", _on("get", record_id))
        for record_id in [*ids.values(), "ntf-never"]
    ]
    for offset in range(len(ids) + 1):
        calls += [
            ReadCall(f"held(1, {offset})", _on("held", limit=1, offset=offset)),
            ReadCall(f"held(2, {offset})", _on("held", limit=2, offset=offset)),
            ReadCall(f"due(1, {offset})", _on("due", limit=1, offset=offset)),
        ]
    calls += [
        ReadCall("held()", _on("held")),
        ReadCall("due()", _on("due")),
        ReadCall("export()", _on("export")),
        ReadCall("preferences()", _on("preferences")),
    ]
    return calls


class SightStoreFactory(Protocol):
    """Builds a fresh subject in a mode, its ids drawn from a counter starting afresh."""

    def __call__(
        self, *, mode: SightMode, now: Callable[[], datetime], cap: int = ...
    ) -> NotificationStore:
        """Build one store.

        Args:
            mode: Whether its bindings withhold or only count (ADR-0383 §7:10).
            now: The clock it reads.
            cap: The most actionable records it holds.

        Returns:
            The store.
        """
        ...


# ---------------------------------------------------------------------------
# NotificationWriter
# ---------------------------------------------------------------------------


class NotificationWriterContract(ABC):
    """What every ``NotificationWriter`` implementation must do (ADR-0130 §1, §3)."""

    @pytest.fixture
    @abstractmethod
    def writer(self) -> NotificationWriter:
        """The subject, over a store and a policy of the binding's choosing."""

    @abstractmethod
    def store_of(self, writer: NotificationWriter) -> NotificationStore:
        """The store one subject writes through.

        A method rather than a fixture, so that a suite reaching for a subject's
        collaborator cannot be mistaken for a suite handed a **second** subject —
        which is what the Protocol-triad check refuses, and rightly.

        Args:
            writer: The subject.

        Returns:
            The store behind it.
        """

    async def test_the_seam_returns_the_ruling_and_records_it(
        self, writer: NotificationWriter
    ) -> None:
        """§3: one call — read, rule, record, return.

        ADR-0028 §3 ruled that one method suffices for the memory write path
        "because conflict detection is not a separate stage"; the same holds
        here, and it is what keeps a producer from ever holding the pieces.
        """
        ruling = await writer.offer(candidate(key="k1"))

        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.notification_id is not None
        assert ruling.notification_class == CLASS
        stored = await self.store_of(writer).get(ruling.notification_id)
        assert stored is not None
        assert stored.candidate.candidate_key == "k1"

    async def test_a_producers_record_takes_the_owners_domain(
        self, writer: NotificationWriter
    ) -> None:
        """ADR-0383 §4:3, ADR-0386 §3:2: the seam supplies the home; the candidate has none.

        A notification a producer makes from a source takes the home of whoever the
        source belongs to: the owner, in this milestone.
        """
        ruling = await writer.offer(candidate(key="k1"))

        assert ruling.notification_id is not None
        stored = await self.store_of(writer).get(ruling.notification_id)
        assert stored is not None
        assert stored.home == RecordHome.owners()

    async def test_a_producers_record_carries_its_candidate_s_stamps(
        self, writer: NotificationWriter
    ) -> None:
        """ADR-0417 §6's notifications row: what its producer read, and the hub's stamp.

        A calendar entry's candidate is a stranger's at none (ADR-0395 §3's producer row):
        the record's derived say and level are the candidate's, the seam adding no speaker
        but the hub.
        """
        ruling = await writer.offer(candidate(key="k1", score=A_STRANGERS_STAMPS))

        assert ruling.notification_id is not None
        stored = await self.store_of(writer).get(ruling.notification_id)
        assert stored is not None
        assert set(A_STRANGERS_STAMPS.stamps) <= set(stored.score.stamps)
        assert {one.speaker for one in stored.score.stamps} == {UNKNOWN, HUB_ENTITY_ID}
        assert (stored.say, stored.level) == (Say.a_stranger(), Sureness.NONE)

    async def test_a_candidate_whose_score_no_write_may_carry_is_refused(
        self, writer: NotificationWriter
    ) -> None:
        """ADR-0417 §10:2: another person's stamp is refused, and nothing is recorded."""
        with pytest.raises(ValueError, match=r"stamp|stored"):
            await writer.offer(candidate_round_validation(REFUSED_SCORES["another-person-speaks"]))

        assert await self.store_of(writer).held() == []

    async def test_a_dropped_offer_writes_no_record(self, writer: NotificationWriter) -> None:
        """§8: a ``DROP`` writes nothing, so re-noticing cannot fill the store.

        The producer holds no channel and takes no action on the strength of
        having produced a candidate (§1); this ruling is the whole of what it
        gets back, and there is deliberately nothing to read behind it.
        """
        await writer.offer(candidate(key="k1"))

        second = await writer.offer(candidate(key="k1"))

        assert second.kind is NotificationDispositionKind.DROP
        assert second.reason is NotificationCondition.DUPLICATE
        assert second.notification_id is None
        assert len(await self.store_of(writer).held()) == 1

    async def test_the_seam_carries_the_class_so_a_surface_can_tune_it(
        self, writer: NotificationWriter
    ) -> None:
        """§6: every disposition names its class, including a dropped one.

        A surface rendering an interruption offers the two acts that tune it in
        one step — dismissing the notification, and lowering that class's reach —
        and it can only offer the second if the disposition says which class.
        """
        ruling = await writer.offer(candidate(key="k1", notification_class=OTHER_CLASS))

        assert ruling.notification_class == OTHER_CLASS
