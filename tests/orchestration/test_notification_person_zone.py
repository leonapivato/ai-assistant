"""The quiet windows are read in the zone of the person a notification is for.

ADR-0338 §3:6, as §13 reads it over ADR-0130 §6:4: quiet windows are read in the zone of
the person they are for, and in ``Settings.timezone`` where that is empty. A policy's zone
stays a construction-time property of the instance (``NotificationPolicy``), so what
varies is which instance a ruling is handed, picked by
:class:`~ai_assistant.orchestration.notifications.RulingPolicy` just before each ruling,
on the write stage's live path. The engine's reconsideration, the other ruling path, is
removed while ADR-0416 stands (§3:1, §5:1), and its cases went with it (§7:3).

The instant is 09:00 UTC, which is 18:00 in Tokyo and 10:00 in Lisbon, and the quiet
window is 17:00 to 19:00 local: quiet in the owner's zone, and not in the hub's.

Every collaborator is a canonical fake from ``ai_assistant.testing``, so nothing here
imports a subsystem concrete (CLAUDE.md golden rule 1).
"""

from __future__ import annotations

from datetime import time, timedelta
from typing import TYPE_CHECKING, Final
from zoneinfo import ZoneInfo

import pytest
from test_engine import (
    AT,
)

from ai_assistant.core.errors import (
    NotificationStoreError,
    PersonModelStoreError,
)
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    ClassReach,
    DataTier,
    NotificationCandidate,
    NotificationCondition,
    NotificationDispositionKind,
    NotificationPreferences,
    NotificationReach,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    Placement,
    PlacementSetter,
    ProfileField,
    QuietWindow,
    Score,
    Stamp,
    Sureness,
    Viewers,
    privacy_of,
)
from ai_assistant.orchestration import NotificationWriteStage
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.notifications import RulingPolicy
from ai_assistant.orchestration.person_block import person_zone
from ai_assistant.testing import (
    FakeMemoryStore,
    FakeNotificationOutbox,
    FakeNotificationPolicy,
    FakeNotificationStore,
)
from ai_assistant.testing.person_model import FakePersonModelStore, profile_of
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.core.protocols import NotificationPolicy
    from ai_assistant.core.types import NotificationDisposition

pytestmark = pytest.mark.anyio

_CLASS = "calendar"
_PANEL = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
_TOKYO = "Asia/Tokyo"
_LISBON = "Europe/Lisbon"


class _Factory:
    """The composition root's zone-to-policy factory, recording the zones it built for."""

    def __init__(self) -> None:
        self.zones: list[str] = []

    def __call__(self, zone: ZoneInfo) -> NotificationPolicy:
        self.zones.append(zone.key)
        return FakeNotificationPolicy(timezone=zone)


def _candidate(key: str = "k1") -> NotificationCandidate:
    """A perishable candidate, so the quiet window is what decides it (ADR-0130 §5)."""
    return NotificationCandidate(
        candidate_key=key,
        producer="a-producer",
        notification_class=_CLASS,
        summary="something the user did not ask for",
        noticed_at=AT,
        expires_at=AT + timedelta(days=1),
        confidence=0.5,
        sensitivity=DataTier.PERSONAL,
        score=OWNERS_STAMPS,
    )


def _quiet_evening(reach: NotificationReach) -> NotificationPreferences:
    return NotificationPreferences(
        reaches=(ClassReach(notification_class=_CLASS, reach=reach),),
        quiet_windows=(QuietWindow.between(time(17, 0), time(19, 0)),),
    )


async def _people(zone: str | None) -> FakePersonModelStore:
    people = FakePersonModelStore(now=lambda: AT)
    if zone is not None:
        await people.set_field(
            OWNER_PERSON_ID, ProfileField.TIME_ZONE, zone, act=_PANEL, score=OWNERS_STAMPS
        )
    return people


async def _store(reach: NotificationReach) -> FakeNotificationStore:
    store = FakeNotificationStore(now=lambda: AT)
    await store.set_preferences(_quiet_evening(reach))
    return store


# --- the pick ------------------------------------------------------------------------


async def test_the_owners_zone_picks_a_policy_built_for_it() -> None:
    factory = _Factory()
    default = FakeNotificationPolicy(timezone="UTC")
    pick = RulingPolicy(default=default, policy_for=factory)

    picked = await pick.pick_through(await _people(_TOKYO))

    assert picked is not default
    assert factory.zones == [_TOKYO]


async def test_an_empty_zone_picks_the_hubs_policy() -> None:
    """§3:6: where the person's zone is empty, ``Settings.timezone`` governs."""
    factory = _Factory()
    default = FakeNotificationPolicy(timezone="UTC")
    pick = RulingPolicy(default=default, policy_for=factory)

    assert await pick.pick_through(await _people(None)) is default
    assert factory.zones == []


@pytest.mark.parametrize("wired", ["no_store", "no_factory", "neither"])
async def test_unwired_every_ruling_is_handed_the_hubs_policy(wired: str) -> None:
    """With the person model off, every ruling is ruled exactly as before it."""
    people = await _people(_TOKYO)
    default = FakeNotificationPolicy(timezone="UTC")
    pick = RulingPolicy(
        default=default,
        policy_for=None if wired in {"no_factory", "neither"} else _Factory(),
    )

    assert await pick.pick_through(None if wired in {"no_store", "neither"} else people) is default


async def test_a_changed_zone_governs_the_next_pick() -> None:
    """Read just before each ruling and never cached, so no restart is needed."""
    factory = _Factory()
    people = await _people(_TOKYO)
    pick = RulingPolicy(default=FakeNotificationPolicy(timezone="UTC"), policy_for=factory)
    await pick.pick_through(people)

    await people.set_field(
        OWNER_PERSON_ID, ProfileField.TIME_ZONE, _LISBON, act=_PANEL, score=OWNERS_STAMPS
    )
    await pick.pick_through(people)

    assert factory.zones == [_TOKYO, _LISBON]


async def test_a_store_fault_picks_no_policy() -> None:
    """The fault reaches the caller as the ruling paths' declared store fault, chained."""
    factory = _Factory()
    people = await _people(_TOKYO)
    pick = RulingPolicy(default=FakeNotificationPolicy(timezone="UTC"), policy_for=factory)
    people.fail_next()

    with pytest.raises(NotificationStoreError, match="person-model store") as raised:
        await pick.pick_through(people)
    assert isinstance(raised.value.__cause__, PersonModelStoreError)
    assert factory.zones == []


async def test_a_zone_that_does_not_resolve_picks_the_hubs_policy() -> None:
    """Lane 4's reading, shared: a store's defect is logged and the hub's zone governs."""
    people = await _people(None)
    # A deliberate reach-in: the store refuses such a zone on every write (§3:2), so a
    # held one can only be a defect, which no member can produce.
    people._people[OWNER_PERSON_ID].profile = profile_of(
        time_zone="Mars/Olympus", score=OWNERS_STAMPS
    )
    default = FakeNotificationPolicy(timezone="UTC")
    pick = RulingPolicy(default=default, policy_for=_Factory())

    assert await pick.pick_through(people) is default


def test_the_zone_is_read_by_the_one_reading_planning_uses() -> None:
    assert person_zone(None, stage="test") is None
    assert person_zone(profile_of(score=OWNERS_STAMPS), stage="test") is None
    assert person_zone(
        profile_of(time_zone=_TOKYO, score=OWNERS_STAMPS),
        stage="test",
    ) == ZoneInfo(_TOKYO)
    assert (
        person_zone(
            profile_of(time_zone="Mars/Olympus", score=OWNERS_STAMPS),
            stage="test",
        )
        is None
    )


# --- the live path: the write stage ---------------------------------------------------


def _stage(
    store: FakeNotificationStore,
    people: FakePersonModelStore | None,
    outbox: FakeNotificationOutbox,
) -> NotificationWriteStage:
    """The live path over a holder of the two stores, as the root builds it (ADR-0388 §7:1)."""
    return NotificationWriteStage(
        stores=BoundStores(
            memory=FakeMemoryStore(now=lambda: AT), notifications=store, people=people
        ),
        policy=FakeNotificationPolicy(timezone="UTC"),
        outbox=outbox,
        policy_for=_Factory(),
        read_zone=people is not None,
    )


async def _offered(people: FakePersonModelStore | None) -> NotificationDisposition:
    store = await _store(NotificationReach.INTERRUPT)
    stage = _stage(store, people, FakeNotificationOutbox(records=store, now=lambda: AT))
    return await stage.offer(_candidate())


async def test_a_fresh_candidate_is_held_in_the_owners_quiet_window() -> None:
    ruling = await _offered(await _people(_TOKYO))

    assert ruling.kind is NotificationDispositionKind.HOLD
    assert ruling.reason is NotificationCondition.QUIET_WINDOW
    # The window ends at 19:00 in Tokyo, 10:00 UTC: the due instant is the owner's too.
    assert ruling.reconsider_at == AT + timedelta(hours=1)


@pytest.mark.parametrize("zone", [None, "no_store"], ids=["empty_zone", "no_store"])
async def test_a_fresh_candidate_is_ruled_in_the_hubs_zone_otherwise(zone: str | None) -> None:
    people = None if zone == "no_store" else await _people(zone)

    ruling = await _offered(people)

    assert ruling.kind is NotificationDispositionKind.INTERRUPT


async def test_a_store_fault_on_the_live_path_rules_and_writes_nothing() -> None:
    """The safe reading: no ruling, so no zone that is not the owner's moves their night."""
    people = await _people(_TOKYO)
    store = await _store(NotificationReach.INTERRUPT)
    outbox = FakeNotificationOutbox(records=store, now=lambda: AT)
    stage = _stage(store, people, outbox)
    people.fail_next()

    with pytest.raises(NotificationStoreError, match="person-model store") as raised:
        await stage.offer(_candidate())
    assert isinstance(raised.value.__cause__, PersonModelStoreError)

    assert await store.export() == []
    assert await outbox.claim() is None

    # The producer's next pass offers it again, and it is ruled in the owner's zone.
    ruling = await stage.offer(_candidate())
    assert ruling.reason is NotificationCondition.QUIET_WINDOW


# --- the zone's profile scores what its ruling writes (ADR-0393 §4:3, §4:5) -------------

_NO_ONES: Final = Placement(
    reach=PeopleSet.no_one(), set_by=PlacementSetter.DERIVED, set_at=AT - timedelta(days=1)
)


async def _narrowed_people(zone: str) -> FakePersonModelStore:
    """The owner's zone, set by a write scored for no one, which narrows the profile."""
    people = FakePersonModelStore(now=lambda: AT)
    await people.set_field(
        OWNER_PERSON_ID,
        ProfileField.TIME_ZONE,
        zone,
        act=_PANEL,
        # A person's reach of no one converts to that person alone (ADR-0417 §9's note), so
        # the write that narrows the profile to no one is Unknown's, viewers naming no one.
        score=Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.named(()))),
    )
    return people


async def test_the_pick_gives_the_score_of_the_profile_it_read_the_zone_from() -> None:
    people = await _narrowed_people(_TOKYO)
    pick = RulingPolicy(default=FakeNotificationPolicy(timezone="UTC"), policy_for=_Factory())

    _, score = await pick.pick_scored_through(people)
    _, unread = await RulingPolicy(default=FakeNotificationPolicy()).pick_scored_through(people)

    assert score is not None
    assert score.reach.is_no_one
    assert unread is None


async def _owners_alone_people(zone: str) -> FakePersonModelStore:
    """The owner's zone, set by a write scored for the owner alone, narrowing the profile."""
    people = FakePersonModelStore(now=lambda: AT)
    await people.set_field(
        OWNER_PERSON_ID,
        ProfileField.TIME_ZONE,
        zone,
        act=_PANEL,
        score=Score.of(
            Stamp(
                speaker=OWNER_PERSON_ID,
                viewers=Viewers.named((OWNER_PERSON_ID,)),
                sureness=Sureness.NORMAL,
            )
        ),
    )
    return people


async def test_a_fresh_candidate_ruled_in_the_owners_zone_is_written_at_its_homes_people() -> None:
    """A candidate ruled in the zone of a profile the run's sight sees is written, its reach
    the owner, its home's people.

    Under ADR-0420's PI-a the run's sight, the owner's ``person`` bound (ADR-0442 §8:3),
    sees no profile narrower than the home's people, the owner alone, so the profile's
    narrowing of the record cannot be seen here; and from PI-b2 a part narrowed to no one is
    not read at all, so the zone it holds is left out and the record written (the next
    case).
    """
    store = await _store(NotificationReach.INTERRUPT)
    stage = _stage(
        store,
        await _owners_alone_people(_TOKYO),
        FakeNotificationOutbox(records=store, now=lambda: AT),
    )

    ruling = await stage.offer(_candidate())

    assert ruling.notification_id is not None
    record = await store.get(ruling.notification_id)
    assert record is not None
    assert record.placement.reach == PeopleSet.owner()


async def test_a_zone_whose_part_the_run_does_not_hold_is_left_out_and_the_hubs_rules() -> None:
    """A zone whose part is at privacy no one is not read, and the hub's zone rules.

    From ADR-0420's PI-a a run reads by its person bound alone, the owner's (ADR-0442
    §8:3, §14's row A6, test-only: no production code drives this stage), which sees no
    record whose privacy is no one (§14's row A4's case). From PI-b2 the person-model store
    bound to it holds each part of the profile by its own score (ADR-0454 §2:1), so it does
    not hold the zone's part at no one and gives the profile without it, a part read as
    never written and so a field not set (§4:2): the candidate is ruled in the hub's zone,
    where nothing is quiet, and written at the score of what the run read, the owner alone.
    No row of ADR-0454 §7 lists it: a run's reads are test-only (ADR-0442 §14's row A6), and
    nothing in ``src`` constructs this stage. Until PI-b2 the store gave the whole profile,
    the record took its score narrowed to no one, and the store bound to the run refused its
    admission (ADR-0388 §6:2), writing nothing.
    """
    store = await _store(NotificationReach.INTERRUPT)
    stage = _stage(
        store, await _narrowed_people(_TOKYO), FakeNotificationOutbox(records=store, now=lambda: AT)
    )

    ruling = await stage.offer(_candidate())

    assert ruling.kind is NotificationDispositionKind.INTERRUPT
    (record,) = await store.export()
    assert privacy_of(record.score) == Viewers.named((OWNER_PERSON_ID,))
