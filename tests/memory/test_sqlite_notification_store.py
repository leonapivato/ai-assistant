"""``SqliteNotificationStore`` passes the shared suites, plus its own parts.

ADR-0028 §8's convention applied to a fourth store: the suites are bound to the
**production** store and policy as well as to the canonical fakes, because a
suite bound only to the double certifies the double while the real store drifts.
That is what the duplication in
:mod:`ai_assistant.memory.notification_policy` is safe under — two
implementations of one ruling, held to one set of assertions.

Beside the bindings are the properties that belong to *this* backend and to no
contract: the owner-only file mode ADR-0004 §4 requires of a Tier 1 store, the
durability of a record and of a spent unit of budget across a reopen, the
refusals a corrupt row earns, and the one guarantee this backend buys that the
fake cannot — that ADR-0130 §3's atomic act is a single ``BEGIN IMMEDIATE``
transaction spanning the policy's ruling.
"""

from __future__ import annotations

import asyncio
import sqlite3
import stat
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time, timedelta
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
import structlog
from notification_contract import (
    NOW,
    MutableClock,
    NotificationPolicyContract,
    NotificationStoreContract,
    SightStoreFactory,
    StoreFactory,
    candidate,
)

from ai_assistant.core.errors import NotificationStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ClassReach,
    NotificationCandidate,
    NotificationCondition,
    NotificationDispositionKind,
    NotificationPreferences,
    NotificationReach,
    QuietWindow,
    RecordHome,
    Score,
    Sight,
    SightMode,
    Stamp,
    Sureness,
    Viewers,
    rule_score,
)
from ai_assistant.memory.notification_policy import DefaultNotificationPolicy
from ai_assistant.memory.notification_store import (
    _MAX_RETENTION,
    SqliteNotificationStore,
    _run_to_completion,
)
from ai_assistant.testing import OWNERS_SCORE, FakeTraceSink
from ai_assistant.testing.cancellation import ThreadSuspension
from ai_assistant.testing.scores import OWNERS_STAMPS, home_stamps
from sight_equivalence import SIGHTS

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator
    from pathlib import Path

    from ai_assistant.core.protocols import NotificationPolicy, NotificationStore

_RETENTION = timedelta(days=7)
_CAP = 100


def _fixed_now() -> datetime:
    return NOW


def _perishable(key: str = "k1") -> NotificationCandidate:
    """A candidate that would interrupt, so a case can spend a unit of budget."""
    return candidate(key=key, expires_at=NOW + timedelta(days=1))


def _interrupting() -> NotificationPreferences:
    """Settings under which a perishable candidate is ruled ``INTERRUPT``."""
    return NotificationPreferences(
        reaches=(ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),)
    )


def _replant_expiry(path: Path, notification_id: str, expires_at: datetime) -> None:
    """Move one retained record's *declared* expiry, behind the store's back.

    The legacy overlap ADR-0215 §2 describes cannot be reached through
    ``NotificationStore``'s surface on a store running under that decision, and §7
    adds no member that would let a test admit a chosen record. So it is planted —
    but only the one field the overlap turns on, and through the store's own encoder
    (:meth:`~pydantic.BaseModel.model_dump_json`, which ``_write`` uses for this
    column), so the row format is stated once in the store and not a second time
    here.

    Args:
        path: The store's database file.
        notification_id: Whose candidate to rewrite.
        expires_at: The expiry the planted record declares.
    """
    conn = sqlite3.connect(path)
    try:
        row = conn.execute(
            "SELECT candidate FROM notifications WHERE id = ?", (notification_id,)
        ).fetchone()
        assert row is not None
        planted = NotificationCandidate.model_validate_json(row[0]).model_copy(
            update={"expires_at": expires_at}
        )
        conn.execute(
            "UPDATE notifications SET candidate = ? WHERE id = ?",
            (planted.model_dump_json(), notification_id),
        )
        conn.commit()
    finally:
        conn.close()


class TestSqliteNotificationPolicyContract(NotificationPolicyContract):
    """Runs DefaultNotificationPolicy through the shared NotificationPolicy suite."""

    @pytest.fixture
    def policy(self) -> NotificationPolicy:
        return DefaultNotificationPolicy()

    @pytest.fixture
    def policy_in(self) -> Callable[[str], NotificationPolicy]:
        def build(timezone: str) -> NotificationPolicy:
            return DefaultNotificationPolicy(timezone=timezone)

        return build


class TestSqliteNotificationStoreContract(NotificationStoreContract):
    """Runs SqliteNotificationStore through the shared NotificationStore suite."""

    @pytest.fixture
    def store(self, tmp_path: Path) -> Iterator[NotificationStore]:
        realised = SqliteNotificationStore(
            traces_sink=FakeTraceSink(), path=tmp_path / "notifications.db", now=_fixed_now
        )
        try:
            yield realised
        finally:
            realised.close()

    @pytest.fixture
    def factory(self, tmp_path: Path) -> Iterator[StoreFactory]:
        """Build subjects over the injected seams, closing each at teardown.

        A function rather than the class itself, deliberately: the class object
        *structurally satisfies* ``NotificationStore``, so handing it over would
        look to the Protocol-triad check like a second subject standing beside
        the fake.
        """
        opened: list[SqliteNotificationStore] = []

        def build(
            *,
            now: Callable[[], datetime],
            retention: timedelta | None = _RETENTION,
            cap: int = _CAP,
        ) -> NotificationStore:
            realised = SqliteNotificationStore(
                traces_sink=FakeTraceSink(),
                path=tmp_path / f"notifications-{len(opened)}.db",
                now=now,
                retention=retention,
                cap=cap,
            )
            opened.append(realised)
            return realised

        try:
            yield build
        finally:
            for realised in opened:
                realised.close()

    @pytest.fixture
    def sight_factory(self) -> Iterator[SightStoreFactory]:
        """Build subjects in a mode, in memory, their ids from a counter starting afresh."""
        opened: list[SqliteNotificationStore] = []

        def build(
            *, mode: SightMode, now: Callable[[], datetime], cap: int = _CAP
        ) -> NotificationStore:
            ids = count(1)
            realised = SqliteNotificationStore(
                traces_sink=FakeTraceSink(),
                path=":memory:",
                now=now,
                cap=cap,
                new_id=lambda: f"ntf-{next(ids)}",
                sight_mode=mode,
            )
            opened.append(realised)
            return realised

        try:
            yield build
        finally:
            for realised in opened:
                realised.close()

    @pytest.fixture
    def policy(self) -> NotificationPolicy:
        return DefaultNotificationPolicy()


# --- this backend's own properties ----------------------------------------


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteNotificationStore]:
    """A store on a file, so a case can reopen it or inspect its mode."""
    realised = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "notifications.db", now=_fixed_now
    )
    try:
        yield realised
    finally:
        realised.close()


@pytest.mark.parametrize(
    "cap",
    [0, -1, 2**63, 1.5, True],
    ids=["zero", "negative", "over-wide", "a-float", "a-bool"],
)
def test_the_store_refuses_a_cap_it_cannot_work_under(tmp_path: Path, cap: object) -> None:
    """ADR-0130 §7, refused at construction on ADR-0022 §4a's arrangement.

    A cap of ``0`` is at capacity before its first admission, so every candidate
    would be dropped while the system reported health — the class of value §4a
    refuses when the store is built rather than per admission.
    """
    with pytest.raises(ValueError, match="cap must be an int"):
        SqliteNotificationStore(traces_sink=FakeTraceSink(), path=tmp_path / "n.db", cap=cap)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "retention",
    [timedelta(0), timedelta(seconds=-1), 7],
    ids=["zero", "negative", "not-a-duration"],
)
def test_the_store_refuses_a_retention_it_cannot_work_under(
    tmp_path: Path, retention: object
) -> None:
    """``None`` is the only spelling for "never purged" (ADR-0130 §7)."""
    with pytest.raises(ValueError, match="retention must be"):
        SqliteNotificationStore(
            traces_sink=FakeTraceSink(),
            path=tmp_path / "n.db",
            retention=retention,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    "retention",
    [timedelta.max, _MAX_RETENTION + timedelta(microseconds=1)],
    ids=["the-longest-duration-there-is", "one-microsecond-past-the-ceiling"],
)
def test_the_store_refuses_a_retention_it_cannot_persist(
    tmp_path: Path, retention: timedelta
) -> None:
    """A duration ``Settings`` accepts and this column cannot hold (ADR-0022 §4a).

    ADR-0130 §7 puts no ceiling on a retention — the deliberate escape is
    ``None`` — and ``Settings.notification_retention`` is bounded only by being
    strictly positive, so this is one config edit away rather than theoretical.
    This store stamps a retention as exact microseconds into a signed 64-bit
    column, and ``timedelta.max`` is about ten times what that holds.

    Accepted here it would be §4a's own failure exactly: the store opens, the hub
    reports health, and **every** admission that writes a record dies binding an
    ``int`` the driver refuses — with a raw ``OverflowError``, outside the
    ``NotificationStoreError`` this seam documents. Refused here, the deployment
    fails once, at startup, naming the value.
    """
    with pytest.raises(ValueError, match="retention must be at most"):
        SqliteNotificationStore(
            traces_sink=FakeTraceSink(), path=tmp_path / "n.db", retention=retention
        )


async def test_the_longest_persistable_retention_round_trips(tmp_path: Path) -> None:
    """The boundary is admissible, not merely the values short of it.

    A ceiling asserted only from the refusing side would pass just as happily
    over one set an order of magnitude too low, which would silently shorten a
    retention an operator chose.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "n.db",
        now=_fixed_now,
        retention=_MAX_RETENTION,
    )
    try:
        ruling = await store.admit(
            candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None

        record = await store.get(ruling.notification_id)

        assert record is not None
        assert record.retention == _MAX_RETENTION
    finally:
        store.close()


async def test_a_horizon_past_the_calendar_is_not_purgeable_and_does_not_raise(
    tmp_path: Path,
) -> None:
    """The sweep survives a record whose horizon leaves representable time.

    :data:`_MAX_RETENTION` permits a retention of a few hundred thousand years,
    because the ceiling that bounds it is SQLite's integer column rather than the
    calendar, so a record dismissed today under it has a horizon past the end of
    representable time. ``HeldNotification.is_purgeable_at`` answers it by
    measuring the elapsed span — ``moment - ceased``, whose operands are both
    already in range — rather than by materialising ``ceased + retention``, the
    spelling that raised ``OverflowError`` here until #954 was fixed.

    **This case is the backend's, not the predicate's**, which is why it stays
    after the store stopped guarding the predicate: ``purge`` is called by
    ADR-0083 §7's **shared** retention job, sweeping the memory store and the
    deferral queue in one operation, so a raw error out of this sweep would stop
    every store's retention being enforced while the job logged a failure and
    retried forever. "Not purgeable" is also the true answer — a horizon past the
    end of representable time has not elapsed, and will not.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "n.db",
        now=_fixed_now,
        retention=_MAX_RETENTION,
    )
    try:
        ruling = await store.admit(
            candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None
        assert await store.dismiss(ruling.notification_id) is True
        held = await store.get(ruling.notification_id)
        assert held is not None

        assert await store.purge() == 0

        assert len(await store.export()) == 1
    finally:
        store.close()


def test_the_database_file_is_owner_only(tmp_path: Path) -> None:
    """ADR-0004 §4: a Tier 1 store's file is readable by nobody else.

    A candidate carries free text a producer wrote to be shown to a person, so
    this store inherits every obligation the ``MemoryStore`` carries.
    """
    path = tmp_path / "notifications.db"

    realised = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=path, now=_fixed_now)
    realised.close()

    assert stat.S_IMODE(path.stat().st_mode) == 0o600


async def test_a_record_survives_a_reopen(tmp_path: Path) -> None:
    """Durability is the whole point of this backend over the fake."""
    path = tmp_path / "notifications.db"
    first = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=path, now=_fixed_now)
    ruling = await first.admit(
        candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
    )
    first.close()
    assert ruling.notification_id is not None

    second = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=path, now=_fixed_now)
    try:
        recovered = await second.get(ruling.notification_id)
    finally:
        second.close()

    assert recovered is not None
    assert recovered.candidate.candidate_key == "k1"
    assert recovered.kind is NotificationDispositionKind.HOLD
    assert recovered.reason is NotificationCondition.PERISHABLE
    assert recovered.retention == _RETENTION


async def test_a_spent_unit_of_budget_survives_a_reopen(tmp_path: Path) -> None:
    """ADR-0130 §5: "no spent unit is refunded except by an act that says so".

    A restart is not such an act. A store keeping its spend ledger only in memory
    would hand a wrong producer a fresh budget on every hub restart, which is
    exactly the bound §5 exists to make computable.
    """
    path = tmp_path / "notifications.db"
    policy = DefaultNotificationPolicy()
    first = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=path, now=_fixed_now)
    await first.set_preferences(
        NotificationPreferences(
            reaches=(ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),),
            interruption_budget=1,
        )
    )
    assert (
        await first.admit(_perishable("k1"), policy=policy, score=rule_score(OWNERS_SCORE))
    ).kind is (NotificationDispositionKind.INTERRUPT)
    first.close()

    second = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=path, now=_fixed_now)
    try:
        second_ruling = await second.admit(
            _perishable("k2"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
    finally:
        second.close()

    assert second_ruling.kind is NotificationDispositionKind.HOLD
    assert second_ruling.reason is NotificationCondition.BUDGET


async def test_a_spend_outside_the_window_is_swept_from_the_ledger(
    tmp_path: Path,
) -> None:
    """The ledger is bounded by the window, not by uptime (ADR-0130 §6).

    Entries outside the window in force are deleted rather than merely skipped,
    which is what keeps a long-lived hub's rate-limiter state from growing
    without bound.
    """
    clock = MutableClock()
    store = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=clock)
    policy = DefaultNotificationPolicy()
    try:
        await store.set_preferences(_interrupting())
        await store.admit(_perishable("k1"), policy=policy, score=rule_score(OWNERS_SCORE))
        clock.advance(timedelta(days=2))

        # Still perishable at the advanced clock, so this ruling spends a unit
        # while the first one's has fallen out of the rolling window.
        await store.admit(
            candidate(key="k2", expires_at=NOW + timedelta(days=5)),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        rows = store._conn.execute("SELECT COUNT(*) FROM notification_interruptions").fetchone()
    finally:
        store.close()

    assert rows[0] == 1


@pytest.mark.parametrize(
    "window",
    [timedelta.max, timedelta(days=999_999_998)],
    ids=["the-widest-window-there-is", "wider-than-the-clock-can-reach-back"],
)
async def test_a_budget_window_at_the_edge_of_the_range_still_rules(
    tmp_path: Path, window: timedelta
) -> None:
    """A user-writable duration may not reach the store as raw arithmetic.

    ``budget_window`` is a standing setting written through the engine surface
    and bounded only by ``gt=timedelta(0)`` (ADR-0130 §6), so ``timedelta.max`` is
    one ``set_notification_preferences`` call away. Both ``now - window`` and
    ``spent + window`` overflow there, and an ``OverflowError`` escaping a seam
    that documents ``NotificationStoreError`` would surface as a traceback out of
    an adapter's ``AssistantError`` boundary.

    The answers are the honest ones rather than a clamp: a window the clock cannot
    reach back across prunes nothing, and a unit whose window ends beyond the
    representable range is one **time alone will not free** — which §5 spells as a
    ``HOLD`` carrying no ``reconsider_at``, since a due instant there would promise
    a re-ruling that can only re-hold on every tick for the life of the record.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    policy = DefaultNotificationPolicy()
    try:
        await store.set_preferences(
            NotificationPreferences(
                reaches=(
                    ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),
                ),
                interruption_budget=1,
                budget_window=window,
            )
        )
        first = await store.admit(_perishable("k1"), policy=policy, score=rule_score(OWNERS_SCORE))
        assert first.kind is NotificationDispositionKind.INTERRUPT

        second = await store.admit(_perishable("k2"), policy=policy, score=rule_score(OWNERS_SCORE))

        assert second.kind is NotificationDispositionKind.HOLD
        assert second.reason is NotificationCondition.BUDGET
        assert second.reconsider_at is None
    finally:
        store.close()


async def test_the_preferences_survive_a_clear(tmp_path: Path) -> None:
    """ADR-0130 §9: a sweep of the records leaves the user's settings alone.

    A ``clear`` that silently restored every class to ``hold`` would undo a
    "never tell me this" the user meant to keep.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    try:
        await store.set_preferences(_interrupting())
        await store.admit(
            candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )

        assert await store.clear() == 1

        assert (await store.preferences()).reach_for("calendar") is NotificationReach.INTERRUPT
    finally:
        store.close()


async def test_a_corrupt_row_is_reported_as_this_stores_error(tmp_path: Path) -> None:
    """Not a raw ``ValidationError`` no ``AssistantError`` boundary catches.

    A corrupt row is a *store* fault rather than a caller's, and an adapter that
    renders an ``AssistantError`` would otherwise print a traceback.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    try:
        ruling = await store.admit(
            candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None
        store._conn.execute(
            "UPDATE notifications SET kind = 'shouted' WHERE id = ?", (ruling.notification_id,)
        )

        with pytest.raises(NotificationStoreError, match="not a known kind"):
            await store.get(ruling.notification_id)
    finally:
        store.close()


async def test_a_corrupt_failed_set_is_reported_as_this_stores_error(tmp_path: Path) -> None:
    """The one column this backend encodes itself rather than through pydantic."""
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    try:
        ruling = await store.admit(
            candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )
        assert ruling.notification_id is not None
        store._conn.execute(
            "UPDATE notifications SET failed = '{' WHERE id = ?", (ruling.notification_id,)
        )

        with pytest.raises(NotificationStoreError, match="not readable JSON"):
            await store.get(ruling.notification_id)
    finally:
        store.close()


#: Another person, a speaker no write stores (ADR-0417 §10:2; ADR-0429 §5:1 keeps the limb).
_SAM: Final = "person:sam"

#: Candidate scores whose stamps :func:`~ai_assistant.core.types.checked_stamps` refuses, each
#: a score its type admits (ADR-0417 §10:1, §10:2): another person speaking alone, at either
#: sureness, and beside the owner, the outer score left as written.
_FORBIDDEN_CANDIDATE_SCORES: Final[dict[str, Score]] = {
    "another-person-speaks": Score.of(
        Stamp(speaker=_SAM, viewers=Viewers.named((_SAM,)), sureness=Sureness.NORMAL)
    ),
    "another-person-speaks-to-anyone-at-weak": Score.of(
        Stamp(speaker=_SAM, viewers=Viewers.anyone(), sureness=Sureness.WEAK)
    ),
    "another-person-beside-the-owner": Score(
        stamps=(
            *OWNERS_STAMPS.stamps,
            Stamp(speaker=_SAM, viewers=Viewers.named((_SAM,)), sureness=Sureness.NORMAL),
        )
    ),
}

#: Every call that reads a held record, each run over the store a case built.
_READS: Final[dict[str, Callable[[SqliteNotificationStore, str], Awaitable[object]]]] = {
    "get": lambda store, held: store.get(held),
    "held": lambda store, _: store.held(),
    "due": lambda store, _: store.due(),
    "export": lambda store, _: store.export(),
    "reconsider": lambda store, held: store.reconsider(
        held, policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
    ),
    "dismiss": lambda store, held: store.dismiss(held, score=rule_score(OWNERS_SCORE)),
    "re-arm": lambda store, _: store.set_preferences(
        _interrupting(), score=rule_score(OWNERS_SCORE)
    ),
}


async def _held_and_due(store: SqliteNotificationStore, clock: MutableClock) -> str:
    """A record held for a quiet window ending at 13:00, the clock moved past it."""
    await store.set_preferences(
        NotificationPreferences(
            quiet_windows=(QuietWindow.between(time(11, 0), time(13, 0)),),
            reaches=(ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),),
        )
    )
    ruling = await store.admit(
        _perishable(), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
    )
    assert ruling.kind is NotificationDispositionKind.HOLD
    assert ruling.notification_id is not None
    clock.advance(timedelta(hours=1))
    return ruling.notification_id


def _stored(store: SqliteNotificationStore) -> tuple[list[Any], ...]:
    """Every row of every table the store writes, as the file holds them."""
    return tuple(
        store._conn.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()  # noqa: S608
        for table in (
            "notifications",
            "notification_preferences",
            "notification_interruptions",
        )
    )


@pytest.mark.parametrize("read", list(_READS), ids=list(_READS))
@pytest.mark.parametrize(
    "stored", list(_FORBIDDEN_CANDIDATE_SCORES), ids=list(_FORBIDDEN_CANDIDATE_SCORES)
)
async def test_a_candidate_score_no_write_stores_is_a_corrupt_row(stored: str, read: str) -> None:
    """ADR-0417 §10:1, §10:2: a held record's candidate score is judged as its own score is.

    A row whose candidate names a speaker no write may store, its outer score as written, is
    read as corrupt by every call that reads it, before a ruling weighs it or a write stores
    it again, and the file is left as it was.
    """
    clock = MutableClock()
    store = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=":memory:", now=clock)
    try:
        held = await _held_and_due(store, clock)
        record = await store.get(held)
        assert record is not None
        planted = record.candidate.model_copy(update={"score": _FORBIDDEN_CANDIDATE_SCORES[stored]})
        store._conn.execute(
            "UPDATE notifications SET candidate = ? WHERE id = ?",
            (planted.model_dump_json(), held),
        )
        before = _stored(store)

        with pytest.raises(NotificationStoreError, match="candidate's score"):
            await _READS[read](store, held)

        assert _stored(store) == before
    finally:
        store.close()


async def test_a_well_formed_candidate_score_reads_as_before() -> None:
    """ADR-0417 §10:1 with ADR-0429 §5:1: a candidate whose stamp's viewers name another
    person is one a write stores, so it reads, and is re-ruled, as written."""
    clock = MutableClock()
    store = SqliteNotificationStore(traces_sink=FakeTraceSink(), path=":memory:", now=clock)
    try:
        held = await _held_and_due(store, clock)
        record = await store.get(held)
        assert record is not None
        narrower = record.candidate.model_copy(
            update={
                "score": Score.of(
                    Stamp(
                        speaker=OWNER_PERSON_ID,
                        viewers=Viewers.named((OWNER_PERSON_ID, _SAM)),
                        sureness=Sureness.NORMAL,
                    )
                )
            }
        )
        store._conn.execute(
            "UPDATE notifications SET candidate = ? WHERE id = ?",
            (narrower.model_dump_json(), held),
        )

        read = await store.get(held)
        assert read == record.model_copy(update={"candidate": narrower})
        assert [one.id for one in await store.due()] == [held]
        assert await store.reconsider(
            held, policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )
        reruled = await store.get(held)
        assert reruled is not None
        assert reruled.candidate == narrower
    finally:
        store.close()


async def test_corrupt_preferences_are_reported_as_this_stores_error(tmp_path: Path) -> None:
    """An empty store defaults; a *corrupt* one is a fault and says so.

    The two are different facts, and answering the defaults over a corrupt row
    would silently drop a "never tell me this" the user had set.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    try:
        await store.set_preferences(_interrupting())
        store._conn.execute(
            "INSERT OR REPLACE INTO notification_preferences(id, value) VALUES(1, ?)",
            ('{"interruption_budget": -3}',),
        )

        with pytest.raises(NotificationStoreError, match="corrupt"):
            await store.preferences()
    finally:
        store.close()


async def test_an_unusable_clock_is_reported_as_this_stores_error(tmp_path: Path) -> None:
    """ADR-0026 §4, §7: this seam never reaches a `core` field validator.

    Every reading becomes an integer microsecond epoch, so the producer is the
    only place a naive reading can be caught.
    """
    naive = NOW.replace(tzinfo=None)
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=lambda: naive
    )
    try:
        with pytest.raises(NotificationStoreError):
            await store.due()
    finally:
        store.close()


async def test_a_bad_clock_reaching_a_ruling_rolls_back_and_leaves_the_store_usable(
    tmp_path: Path,
) -> None:
    """The ruling instant is read **inside** the exclusion, so its fault is too.

    Every comparison ADR-0130 §5 makes is against that instant, so it is read
    after the write lock is taken rather than before the call queued — otherwise a
    candidate that perished while waiting could still be ruled perishable and
    spend a unit of budget on an opportunity that had already gone.

    Reading it there puts a clock fault *inside* an open transaction, which is
    what this pins: a transaction left open on a shared connection is a resource
    held with nothing running that will release it, and the next ``BEGIN`` would
    fail with "cannot start a transaction within a transaction" for every later
    caller. The second admission succeeding is the observable that it rolled back.
    """
    readings = [NOW.replace(tzinfo=None), NOW, NOW]
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=lambda: readings.pop(0)
    )
    try:
        with pytest.raises(NotificationStoreError):
            await store.admit(
                candidate(key="k1"),
                policy=DefaultNotificationPolicy(),
                score=rule_score(OWNERS_SCORE),
            )

        recovered = await store.admit(
            candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )

        assert recovered.notification_id is not None
        assert len(await store.export()) == 1
    finally:
        store.close()


async def test_an_id_source_returning_a_present_id_raises_and_commits_nothing(
    tmp_path: Path,
) -> None:
    """A collision is a fault, never an overwrite (ADR-0078's rule).

    Absorbing it would lose a record silently and leave two dispositions naming
    one id. **Nothing is committed by a failed admission** — no record, and no
    unit of budget.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "n.db",
        now=_fixed_now,
        new_id=lambda: "always-the-same",
    )
    policy = DefaultNotificationPolicy()
    try:
        await store.set_preferences(_interrupting())
        await store.admit(_perishable("k1"), policy=policy, score=rule_score(OWNERS_SCORE))

        with pytest.raises(NotificationStoreError, match="already holds"):
            await store.admit(_perishable("k2"), policy=policy, score=rule_score(OWNERS_SCORE))

        assert len(await store.export()) == 1
        # The failed admission left no unit behind it either: the ledger still
        # holds only the one the first, successful, admission spent.
        spent = store._conn.execute("SELECT COUNT(*) FROM notification_interruptions").fetchone()
        assert spent[0] == 1
    finally:
        store.close()


async def test_a_blank_id_source_raises_before_anything_is_written(tmp_path: Path) -> None:
    """A caller supplies no id here, so there is no argument for a ``ValueError``."""
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "n.db",
        now=_fixed_now,
        new_id=lambda: "   ",
    )
    try:
        with pytest.raises(NotificationStoreError, match="not an identifier"):
            await store.admit(
                candidate(key="k1"),
                policy=DefaultNotificationPolicy(),
                score=rule_score(OWNERS_SCORE),
            )

        assert await store.export() == []
    finally:
        store.close()


async def test_the_ruling_runs_inside_one_write_transaction(tmp_path: Path) -> None:
    """ADR-0130 §3: the read, the ruling and the write are **one atomic act**.

    This is the guarantee the fake cannot buy — its exclusion is an
    ``asyncio.Lock``, which holds across coroutines on one loop and not across
    processes. Here the policy is asked with ``BEGIN IMMEDIATE`` already taken,
    so a second *process* cannot interleave between the facts and the record they
    were ruled against. Asserted by having the policy observe the connection's
    transaction state at the moment it is asked, which is the only place the
    property is visible.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    inner = DefaultNotificationPolicy()
    seen: list[bool] = []

    class Observing:
        async def rule(self, subject, **facts):  # type: ignore[no-untyped-def]
            seen.append(store._conn.in_transaction)
            return await inner.rule(subject, **facts)

    try:
        await store.admit(
            candidate(key="k1"),
            policy=Observing(),  # type: ignore[arg-type]
            score=rule_score(OWNERS_SCORE),
        )
    finally:
        store.close()

    assert seen == [True]


async def test_a_policy_that_raises_leaves_the_store_untouched(tmp_path: Path) -> None:
    """The ruling transaction rolls back, and the connection stays usable.

    A transaction left open on a shared connection is a resource held with
    nothing running that will release it: the next ``BEGIN`` fails with "cannot
    start a transaction within a transaction" and the store is poisoned for every
    later caller (``memory/_transactions.py``). The second admission is what
    proves the rollback happened.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )

    class Exploding:
        async def rule(self, subject, **facts):  # type: ignore[no-untyped-def]
            msg = "no"
            raise RuntimeError(msg)

    try:
        with pytest.raises(RuntimeError, match="no"):
            await store.admit(
                candidate(key="k1"),
                policy=Exploding(),  # type: ignore[arg-type]
                score=rule_score(OWNERS_SCORE),
            )

        assert await store.export() == []
        assert (
            await store.admit(
                candidate(key="k1"),
                policy=DefaultNotificationPolicy(),
                score=rule_score(OWNERS_SCORE),
            )
        ).notification_id is not None
    finally:
        store.close()


async def test_a_cancellation_landing_on_the_begin_leaves_no_transaction_open(
    tmp_path: Path,
) -> None:
    """ADR-0060's resource clause, at the one hop that can lose the connection.

    ``_run_to_completion`` re-raises a cancellation only once the worker has
    **physically finished** — that is the whole point of it, because a thread
    cannot be interrupted and releasing the lock under a running worker would let
    a second caller onto the same connection. The consequence is that a
    cancellation landing on the acquiring hop leaves ``BEGIN IMMEDIATE`` genuinely
    executed and *then* raises. Acquired above the ``try``, that raise leaves the
    context manager's entry without ever running its cleanup: no rollback, the
    lock released, and the connection still in a transaction — after which every
    later caller fails with "cannot start a transaction within a transaction" and
    the store is poisoned for the life of the process.

    This is the case the sibling SQLite stores are structurally immune to, since
    their whole transaction runs inside one worker hop. This store's spans three,
    with the policy's ruling between them (ADR-0130 §3), so it has to close the
    window itself — and the second admission succeeding is the observable that it
    does.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    suspension = ThreadSuspension()
    original = store._begin_sync
    armed = threading.Event()

    def blocking(what: str) -> None:
        original(what)  # the transaction really opens before the cancel lands
        if not armed.is_set():  # the first caller only; later ones run free
            armed.set()
            suspension.hold()

    store._begin_sync = blocking  # type: ignore[method-assign]
    try:
        parked = asyncio.create_task(
            store.admit(
                candidate(key="k1"),
                policy=DefaultNotificationPolicy(),
                score=rule_score(OWNERS_SCORE),
            )
        )
        await suspension.reached()
        parked.cancel()
        suspension.release()
        with pytest.raises(asyncio.CancelledError):
            await parked

        assert store._conn.in_transaction is False
        recovered = await store.admit(
            candidate(key="k1"), policy=DefaultNotificationPolicy(), score=rule_score(OWNERS_SCORE)
        )

        assert recovered.notification_id is not None
        assert len(await store.export()) == 1
    finally:
        suspension.release()
        store.close()


async def _spin(iterations: int = 50) -> None:
    """Yield to the event loop repeatedly so a pending cancellation can unwind."""
    for _ in range(iterations):
        await asyncio.sleep(0)


async def test_repeated_cancellation_does_not_consume_the_executor() -> None:
    """Absorbing a cancellation costs one executor job, however many arrive (#697).

    Each absorbed cancellation hands the loop something to wait on. A copy that
    submits a fresh blocking ``done.wait`` per cancellation leaves every earlier
    one running, because nothing can interrupt a thread parked in ``Event.wait``
    before the worker sets it — so repeated cancellation of *one* blocked call
    occupies the whole default pool and starves unrelated thread work, which turns
    a single stalled store operation into a process that can run none.

    Pinned in this module rather than once for the family, because ADR-0060
    refuses this helper a shared home: each copy is a separate place the reuse can
    be lost, and a single pin on one copy is exactly how six later copies came to
    be written with the defect rather than without it (#697).

    The pool is deliberately small and the probe is the assertion: counting
    threads would measure the executor's growth policy, while the probe measures
    the property — that something else can still run. The cancellation is still
    re-raised at the end, because a "fix" that stopped absorbing it would bound
    the pool by abandoning ADR-0054's invariant instead.

    The bounded executor is installed as this loop's default because the helper
    submits to ``None``; pytest-asyncio gives each test its own loop, so the
    substitution dies with the test and only the pool needs shutting down.
    """
    workers = 4
    loop = asyncio.get_running_loop()
    executor = ThreadPoolExecutor(max_workers=workers)
    loop.set_default_executor(executor)
    release = threading.Event()
    entered = threading.Event()

    def blocked() -> str:
        entered.set()
        if not release.wait(timeout=5):  # pragma: no cover - only on a hang
            msg = "the blocked worker was never released"
            raise AssertionError(msg)
        return "done"

    call = asyncio.ensure_future(_run_to_completion(blocked))
    try:
        assert await asyncio.to_thread(entered.wait, 5), "worker never entered"
        for _ in range(workers * 3):
            call.cancel()
            await _spin()

        probe = loop.run_in_executor(executor, lambda: "probe")
        finished, _ = await asyncio.wait([probe], timeout=1)
        assert finished, "the absorbed cancellations consumed the whole executor"

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await call
    finally:
        # Released and settled *before* the pool is shut down, so a failing run
        # reports the assertion above rather than a "cannot schedule new futures
        # after shutdown" from the helper still submitting into a closing pool.
        release.set()
        await asyncio.gather(call, return_exceptions=True)
        executor.shutdown(wait=True)


async def test_two_concurrent_offers_serialise_on_this_backend(tmp_path: Path) -> None:
    """§3 over a real connection: two coroutines never share one transaction.

    The shared suite asserts the *outcome*; this asserts that the mechanism
    reaching it is a serialised connection rather than two overlapping
    transactions, which is the failure ``sqlite3`` reports rather than absorbs.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now, cap=1
    )
    policy = DefaultNotificationPolicy()
    try:
        rulings = await asyncio.gather(
            store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)),
            store.admit(candidate(key="k2"), policy=policy, score=rule_score(OWNERS_SCORE)),
        )

        kinds = [ruling.kind for ruling in rulings]
        assert kinds.count(NotificationDispositionKind.DROP) == 1
        assert len(await store.held()) == 1
    finally:
        store.close()


async def test_a_quiet_window_is_read_in_the_configured_zone(tmp_path: Path) -> None:
    """ADR-0130 §6: quiet windows are read in ``Settings.timezone``.

    Midday UTC is the middle of the night in ``Pacific/Kiritimati`` (UTC+14), so
    a window a UTC-reading policy would call clear is one this policy is inside —
    which is the whole of why the zone is the policy's one construction-time
    property.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=_fixed_now
    )
    try:
        await store.set_preferences(
            NotificationPreferences(
                reaches=(
                    ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),
                ),
                quiet_windows=(QuietWindow(start=0, end=7 * 60),),
            )
        )

        ruling = await store.admit(
            _perishable("k1"),
            policy=DefaultNotificationPolicy(timezone="Pacific/Kiritimati"),
            score=rule_score(OWNERS_SCORE),
        )

        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.reason is NotificationCondition.QUIET_WINDOW

        assert ruling.reconsider_at == datetime(2026, 8, 11, 17, 0, tzinfo=UTC)
    finally:
        store.close()


@pytest.mark.parametrize(
    "ends_at",
    [time(2, 1), time(2, 29), time(2, 30), time(2, 59)],
    ids=["02:01", "02:29", "02:30", "02:59"],
)
async def test_a_window_ending_inside_a_spring_gap_resolves_to_the_transition(
    tmp_path: Path, ends_at: time
) -> None:
    """ADR-0130 §5: **the earliest** instant at which the condition could next hold.

    ``America/New_York`` skips 02:00 to 02:59 local on 2026-03-08, so a quiet window
    ending anywhere in there never arrives on any clock; §5 asks for the instant
    the clock next passes it, which is the transition itself — ``07:00:00Z``, to
    the microsecond.

    **Every endpoint is asserted because 02:30 is a coincidence.** A one-hour
    bracket's first midpoint *is* the transition for that endpoint alone, so a
    bisection that stopped a second short would look exact there and be up to a
    second late everywhere else — which is not merely imprecise. §5 makes
    ``reconsider_at`` the instant *before* which a record may not be
    reconsidered, so an answer past the transition means the job ticking at the
    transition finds the record not due and the user waits another whole
    interval, five minutes by default.

    The canonical fake bisects the same way, and the clause is in the shared
    suite: ``tests/core/notification_contract.py`` holds every implementation to
    these endpoints.
    """
    transition = datetime(2026, 3, 8, 7, 0, tzinfo=UTC)
    # 01:30 EST, inside the window and before the gap.
    inside = datetime(2026, 3, 8, 6, 30, tzinfo=UTC)
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=tmp_path / "n.db", now=lambda: inside
    )
    try:
        await store.set_preferences(
            NotificationPreferences(
                reaches=(
                    ClassReach(notification_class="calendar", reach=NotificationReach.INTERRUPT),
                ),
                quiet_windows=(QuietWindow.between(time(1, 0), ends_at),),
            )
        )

        ruling = await store.admit(
            candidate(key="k1", noticed_at=inside, expires_at=inside + timedelta(days=1)),
            policy=DefaultNotificationPolicy(timezone="America/New_York"),
            score=rule_score(OWNERS_SCORE),
        )

        assert ruling.kind is NotificationDispositionKind.HOLD
        assert ruling.reason is NotificationCondition.QUIET_WINDOW
        assert ruling.reconsider_at == transition
    finally:
        store.close()


def test_opening_over_an_unusable_path_is_reported_as_this_stores_error(
    tmp_path: Path,
) -> None:
    """A directory is not a database, and the failure carries the seam's error."""
    with pytest.raises(NotificationStoreError, match="failed to open notification store"):
        SqliteNotificationStore(traces_sink=FakeTraceSink(), path=tmp_path)


def test_a_path_the_driver_refuses_outright_is_still_this_stores_error() -> None:
    """A path with an embedded NUL leaves ``sqlite3.connect`` as a ``ValueError``.

    Neither a ``sqlite3.Error`` nor an ``OSError``, so a constructor catching only
    those lets a bare builtin escape the ``NotificationStoreError`` boundary this
    constructor documents — and this one already raises ``ValueError`` for a
    tuning figure it refuses, so an untranslated one from the path would read as
    that instead (#1933). No filesystem is touched: the driver refuses the
    argument before it opens anything.
    """
    with pytest.raises(NotificationStoreError, match="failed to open notification store"):
        SqliteNotificationStore(traces_sink=FakeTraceSink(), path="notifications\x00.db")


def test_a_reopen_over_a_foreign_schema_is_reported_as_this_stores_error(
    tmp_path: Path,
) -> None:
    """A file that is not a SQLite database fails at open, not at first read."""
    path = tmp_path / "notifications.db"
    path.write_bytes(b"not a database at all, not even slightly")

    with pytest.raises(NotificationStoreError, match="failed to open notification store"):
        SqliteNotificationStore(traces_sink=FakeTraceSink(), path=path)


def test_a_failed_open_leaks_no_connection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The connection is closed when preparing the schema fails.

    Not cosmetic: a leaked handle on a Tier 1 file outlives the failure that
    produced it, and on a hub that retries the open it accumulates.
    """
    opened: list[sqlite3.Connection] = []
    real_connect = sqlite3.connect

    def connect(database: str, **kwargs: Any) -> sqlite3.Connection:
        conn: sqlite3.Connection = real_connect(database, **kwargs)
        opened.append(conn)
        return conn

    def refuse(_store: SqliteNotificationStore) -> None:
        msg = "no"
        raise OSError(msg)

    monkeypatch.setattr(sqlite3, "connect", connect)
    monkeypatch.setattr(SqliteNotificationStore, "_restrict_permissions", refuse)

    with pytest.raises(NotificationStoreError):
        SqliteNotificationStore(traces_sink=FakeTraceSink(), path=tmp_path / "n.db")

    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        opened[0].execute("SELECT 1")


async def test_a_legacy_overlap_suppresses_through_the_more_recently_admitted_record(
    tmp_path: Path,
) -> None:
    """ADR-0215 §2's whole-population lookup, against the pair it was written for.

    §2 is normative that the lookup "reads **every** record the store retains under
    the offered key, and rules the offer ``DROP`` where any one of them speaks at
    the ruling instant. No implementation may narrow that to a single record — the
    most recently admitted or any other." Every arm in the shared suite is taken on
    a store that has only ever run under ADR-0215, where at most one record per key
    ever speaks, so a backend that read the most recently admitted row alone would
    pass all of them (#1814).

    The pair that separates the two is a *legacy* overlap, and §2 says exactly how
    it arises: "A store that ran under ADR-0130 §8 admitted a second record for a
    key the moment the first was dismissed; where that first record's candidate
    declared the *later* expiry, both of the pair speak under §1 until the earlier
    horizon passes." It is unreachable through ``NotificationStore``'s own surface
    under this decision — a suppressing record makes every offer of its key a
    ``DROP``, and a ``DROP`` writes nothing — and §7 adds no way to admit a chosen
    record, so the pair is planted in this backend's own storage. That is why the
    case lives here and beside the fake rather than in the shared suite: §7 records
    that the suite "could not pin it in any case".

    **Only the one column the overlap needs is rewritten, and through the encoder
    the store itself writes with**, so this test is not a second spelling of the row
    format: the stored candidate is decoded, its declared expiry moved out, and the
    same ``model_dump_json`` put back.

    **Only the newest-record narrowing needs an arm here, and that asymmetry is §2's
    own.** A store running under ADR-0215 admits at most one speaking record per key,
    so the pair in which the *newest* is silent is the one no suite can construct —
    which is why it is planted. The inverse pair, where the older record has expired
    and the younger still speaks, is the ordinary alternation ADR-0130 §8 produces and
    is reachable through the Protocol, so ADR-0215 §7 already put it in the shared
    suite: "under ``retention = None``, where nothing is purged, a key freed by its
    first record's expiry is admitted afresh, suppressed again while that second
    record stands dismissed and inside its own expiry". Narrowing either store to the
    *oldest* row under the key fails that arm —
    ``NotificationStoreContract.test_a_key_alternates_between_free_and_suppressed_with_nothing_purged``
    — so restating it here would be two statements of one contract, which §7 warns
    against, and would close nothing.
    """
    clock = MutableClock()
    path = tmp_path / "notifications.db"
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=path, now=clock, retention=_RETENTION, cap=_CAP
    )
    policy = DefaultNotificationPolicy()
    try:
        # The older record, admitted and dismissed the way ADR-0130 §8 left the key
        # free. Its declared expiry is moved out below, to the `late` horizon.
        early = NOW + timedelta(hours=1)
        older = await store.admit(
            candidate(key="k1", expires_at=early), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert older.notification_id is not None
        assert await store.dismiss(older.notification_id) is True

        # The younger record, admitted for the same key once the older stopped
        # speaking — which is what ADR-0130 §8 permitted the instant it was
        # dismissed, and what this store does at the earlier record's expiry.
        clock.at = early
        younger = await store.admit(
            candidate(key="k1", expires_at=early + timedelta(hours=1), noticed_at=early),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )
        assert younger.notification_id is not None
        assert younger.kind is not NotificationDispositionKind.DROP

        # The overlap, planted: the *older* record now declares the *later* expiry.
        late = NOW + timedelta(hours=10)
        _replant_expiry(path, older.notification_id, late)

        # Between the two horizons. The younger record — the most recently admitted
        # — has perished and speaks for nothing; the older one speaks until `late`.
        clock.at = early + timedelta(hours=2)
        held = {record.id: record for record in await store.held()}
        assert set(held) == {older.notification_id, younger.notification_id}
        assert held[younger.notification_id].speaks_for_its_key_at(clock.at) is False
        assert held[older.notification_id].speaks_for_its_key_at(clock.at) is True

        offered = await store.admit(
            candidate(key="k1", expires_at=late + timedelta(hours=1), noticed_at=clock.at),
            policy=policy,
            score=rule_score(OWNERS_SCORE),
        )

        # A lookup narrowed to the most recently admitted row would admit this.
        assert offered.kind is NotificationDispositionKind.DROP
        assert offered.reason is NotificationCondition.DUPLICATE
        assert offered.notification_id is None
        assert len(await store.held()) == 2  # a DROP writes no record
    finally:
        store.close()


# --- a store bound to a sight: what the file alone can hold (ADR-0383 §5:3, §7) --------


#: Stored score values from which no home derives (ADR-0417 §9:2): no score at all, text
#: that is no score, a score in bytes, and a score of two persons' voices, which no write
#: stores while one person is admitted and from which no home derives (§9's note).
_HOMELESS_SCORES: Final[dict[str, object]] = {
    "not-a-score": "not a score",
    "a-number": 7,
    "bytes": OWNERS_STAMPS.model_dump_json().encode(),
    "two-persons": Score(
        stamps=(
            *OWNERS_STAMPS.stamps,
            Stamp(
                speaker="person:sam",
                viewers=Viewers.named(("person:sam",)),
                sureness=Sureness.NORMAL,
            ),
        )
    ).model_dump_json(),
}


@pytest.mark.parametrize("stored", list(_HOMELESS_SCORES), ids=list(_HOMELESS_SCORES))
async def test_a_record_whose_home_the_store_cannot_read_is_held_by_no_sight(
    stored: str,
) -> None:
    """§5:3: the home of no one, given back, counted and changed by no binding.

    A record's home is derived from its stored score (ADR-0417 §9:2), so a score from
    which none derives is a home the store cannot read.

    Withholding, every sight passes over it in a read, a page and an admission's facts,
    and a write naming it answers as for a record never written; the unbound store,
    reading it, reports a corrupt record.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(),
        path=":memory:",
        now=_fixed_now,
        cap=1,
        sight_mode=SightMode.WITHHOLD,
    )
    policy = DefaultNotificationPolicy()
    try:
        ruling = await store.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        odd = ruling.notification_id
        assert odd is not None
        store._conn.execute(
            "UPDATE notifications SET score = ? WHERE id = ?", (_HOMELESS_SCORES[stored], odd)
        )
        for sight in SIGHTS.values():
            bound = store.bound(sight)
            assert await bound.get(odd) is None
            assert await bound.held() == []
            assert await bound.export() == []
            assert await bound.dismiss(odd) is False
            assert await bound.delete(odd) is False
        owners = store.bound(SIGHTS["owners-work"])
        again = await owners.admit(
            candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE)
        )
        assert again.kind is not NotificationDispositionKind.DROP, again
        with pytest.raises(NotificationStoreError):
            await store.get(odd)
    finally:
        store.close()


@pytest.mark.parametrize("mode", list(SightMode))
async def test_the_owners_sight_holds_no_record_with_no_home_in_either_mode(
    mode: SightMode,
) -> None:
    """ADR-0385 §3:3, §3:5 with ADR-0383 §5:3: the owner's sight from none sees no such record.

    Bound to the owner's sight, in either mode, a record whose score was made one no home
    derives from outside the store is given back by no read, a write naming it answers as
    for a record never written, and no count event is written; the shared record beside it
    is held.
    """
    store = SqliteNotificationStore(
        traces_sink=FakeTraceSink(), path=":memory:", now=_fixed_now, sight_mode=mode
    )
    policy = DefaultNotificationPolicy()
    try:
        odd = (
            await store.admit(candidate(key="k1"), policy=policy, score=rule_score(OWNERS_SCORE))
        ).notification_id
        kept = (
            await store.admit(
                candidate(key="k2").model_copy(update={"score": home_stamps(RecordHome.shared())}),
                policy=policy,
                score=rule_score(OWNERS_SCORE),
            )
        ).notification_id
        assert odd is not None
        assert kept is not None
        store._conn.execute("UPDATE notifications SET score = 'not a score' WHERE id = ?", (odd,))
        bound = store.bound(Sight.of_owners_act(None))
        with structlog.testing.capture_logs() as events:
            assert await bound.get(odd) is None
            assert [one.id for one in await bound.export()] == [kept]
            assert await bound.dismiss(odd) is False
            assert await bound.delete(odd) is False
        assert not [event for event in events if event["event"] == "sight_counted"]
    finally:
        store.close()
