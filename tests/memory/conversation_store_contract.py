"""Shared conformance suite for the ConversationStore Protocol (ADR-0074 §9).

Every ``ConversationStore`` implementation must pass this suite (CONTRIBUTING,
"Protocol conformance suites"). A concrete test subclasses
:class:`ConversationStoreContract` and overrides the ``store`` and ``factory``
fixtures; the suite asserts only behaviour *universal* to the contract.

Two subjects, deliberately. ``store`` is the plain one, built with the
implementation's own defaults — that is what pins the *defaults* the contract
names, and it is the fixture the Protocol-triad check evaluates. ``factory``
builds a store with a movable clock, a scripted id factory and chosen durations,
because most of ADR-0074's obligations — the insert-if-absent retry, the
tombstone grace, the retention horizon and the reclaim race — are unreachable
against a store whose clock and id source are fixed.

What is **not** here, and why. ADR-0074 §9's cross-store protocol — the deletion
sweep, the retention reclaim's liveness question, the compensating delete, the
user-facing export's liveness filter — spans two stores and the coordinator
between them, so it is the capture stage's to test (`tests/orchestration/`). What
this suite holds is every obligation that is *local to one store*, including the
store-level half of the serialisation and reclaim-race clauses, so that every
implementation is held to them rather than only the wiring.

Named ``*_contract`` (not ``test_*``) so pytest collects it only via a
``Test``-prefixed subclass, never the abstract base directly.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Protocol, cast

import pytest
import structlog
from pydantic import ValidationError

from ai_assistant.core.errors import ConversationStoreError, UnknownConversationError
from ai_assistant.core.types import (
    CHAT_DEVICES_MAX,
    CHAT_SNAPSHOT_ENTRIES,
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    TRANSCRIPT_MESSAGE_MAX_CHARS,
    UNKNOWN,
    ChatDevice,
    ConversationDeletedChange,
    ConversationStartedChange,
    DeletedMessage,
    DeviceAccess,
    DeviceChange,
    DeviceConversation,
    DevicesChangedChange,
    ExportedMessage,
    InputSender,
    MessageAddedChange,
    MessageAuthor,
    MessageDeletedChange,
    MessageVouch,
    NewMessage,
    PeopleSet,
    Placement,
    RecordHome,
    RecordHomeKind,
    Say,
    Score,
    ScoreSightMode,
    SendOutcome,
    Sight,
    SightMode,
    Stamp,
    Sureness,
    TranscriptMessage,
    Viewers,
    ViewersAdded,
    ViewersAddedKind,
    ViewersRefusal,
    VouchRefusal,
    converted_score,
    derived_placement,
    holders_of,
    privacy_of,
    rule_score,
    vouched,
)
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.cancellation import held_at_its_first_await, settle
from ai_assistant.testing.scores import (
    OWNERS_STAMPS,
    STRANGERS_STAMPS,
    message_score,
    placed_home_stamps,
    rescored,
)
from sight_equivalence import AN_ENTITY, SIGHTS, ReadCall, assert_answers_alike

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Coroutine
    from contextlib import AbstractAsyncContextManager

    from ai_assistant.core.protocols import ConversationStore
    from ai_assistant.core.types import LevelField, SayField, Speaker
    from ai_assistant.testing.cancellation import SuspendedCall, SuspendedMidWrite

#: The instant every store fixture's clock starts at.
_NOW = datetime(2026, 6, 1, tzinfo=UTC)

#: The placement the owner's stamp derives (ADR-0417 §9's derivations): the owner's people,
#: set by derivation with no instant. What a record handed :data:`OWNERS_STAMPS`, or a score
#: converted from :data:`OWNERS_SCORE`, reads back as its placement.
_OWNERS_PLACED = derived_placement(OWNERS_STAMPS)

#: An entity other than the hub, as the one viewer a message may have (ADR-0417 §3:1).
_ENTITY_VIEWER: Final = "entity:" + "e" * 32

#: Scores holding a stamp no write may store (ADR-0417 §10:1): another person speaking.
#: Another person among the viewers is admitted from ADR-0429's lane PN (its §5:1).
_UNSTORABLE_IDS: Final = ("another-person-speaks",)
_UNSTORABLE: Final = (
    Score.of(
        Stamp(
            speaker="person:other",
            viewers=Viewers.named(("person:other",)),
            sureness=Sureness.NORMAL,
        )
    ),
)


def _homes_stamps(home: RecordHome) -> Score:
    """A score naming the people of a home no write may carry: another person, or a group's
    member, as its speaker, which no write may store either (ADR-0417 §10:1)."""
    speaker = home.id if home.kind is RecordHomeKind.PERSON else "person:member"
    assert speaker is not None
    return Score.of(
        Stamp(speaker=speaker, viewers=Viewers.named((speaker,)), sureness=Sureness.NORMAL)
    )


_MINUTE = timedelta(minutes=1)
_HOUR = timedelta(hours=1)
_DAY = timedelta(days=1)

#: The durations the ``factory``-built stores use unless a case varies them:
#: short enough that a case can step over them, long enough that nothing expires
#: by accident.
_GRACE = _HOUR
_RETENTION = 7 * _DAY

#: Episode ids in the shape ADR-0283 §2 gives every episode. Opaque to the store: it
#: neither derives nor parses them.
_EPISODE = "activation:episode-1"
_OTHER_EPISODE = "activation:episode-2"
_LEFT_EPISODE = "activation:left"
_RIGHT_EPISODE = "activation:right"

#: The devices ADR-0293's cases use (§3): a phone that reads and writes, a watch that
#: only reads (§3:5's example), and a laptop that is in no set until a case adds it.
_PHONE = ChatDevice(device_id="phone", access=DeviceAccess.READ_WRITE)
_WATCH = ChatDevice(device_id="watch", access=DeviceAccess.READ)
_LAPTOP = ChatDevice(device_id="laptop", access=DeviceAccess.READ_WRITE)
#: A device that is an end for writing alone: it writes and is not shown the
#: conversation (ADR-0293 §3:5, ADR-0296 §4:5).
_KEYBOARD = ChatDevice(device_id="keyboard", access=DeviceAccess.WRITE)


def _said(
    text: str, *, message_id: str, device: str = "phone", replies_to: int | None = None
) -> NewMessage:
    """A user's message from ``device`` with the id the device chose (ADR-0293 §4:1)."""
    return NewMessage(
        author=MessageAuthor.USER,
        text=text,
        device_id=device,
        message_id=message_id,
        replies_to=replies_to,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


def _answered(
    text: str,
    *,
    replies_to: int | None = None,
    cut_off: bool = False,
    effect_id: str | None = None,
) -> NewMessage:
    """An assistant's message through the chat's writer (ADR-0293 §6).

    ``effect_id`` is the effect record it was claimed under, where it was (ADR-0350
    §12:9).
    """
    return NewMessage(
        author=MessageAuthor.ASSISTANT,
        text=text,
        replies_to=replies_to,
        cut_off=cut_off,
        effect_id=effect_id,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


def _homed(
    author: MessageAuthor,
    home: RecordHome,
    message_id: str,
    *,
    device: str = "phone",
    replies_to: int | None = None,
) -> NewMessage:
    """A message of ``author`` carrying ``home``: a user's from ``device``, or an answer."""
    if author is MessageAuthor.USER:
        return NewMessage(
            author=author,
            text="Across?",
            device_id=device,
            message_id=message_id,
            replies_to=replies_to,
            score=message_score(
                home=home, placement=OWNERS_SCORE, say=OWNERS_SAY, level=LOWERS_NOTHING
            ),
        )
    return NewMessage(
        author=author,
        text="Across.",
        replies_to=replies_to,
        score=message_score(
            home=home, placement=OWNERS_SCORE, say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
    )


async def _chat(store: ConversationStore) -> str:
    """Put the phone and the watch in "my devices" and start a conversation on them."""
    await store.set_my_devices([_PHONE, _WATCH])
    return (await store.start(score=OWNERS_STAMPS)).id


async def _seen_by(store: ConversationStore, device: str, *, after: int = 0) -> list[Any]:
    """Every change after ``after`` that ``device`` may see, walking small pages."""
    return [one.change for one in await _entries_seen_by(store, device, after=after)]


async def _entries_seen_by(
    store: ConversationStore, device: str, *, after: int = 0
) -> list[DeviceChange]:
    """Every change ``device`` may see after ``after``, each with its snapshot, if any."""
    seen: list[DeviceChange] = []
    cursor = after
    while True:
        page = await store.device_changes(device, after=cursor, limit=2)
        seen.extend(page.changes)
        if not page.changes:
            return seen
        cursor = page.next_after


def _kinds(changes: list[Any]) -> list[str]:
    """Each change's ``kind``, in order."""
    return [one.kind for one in changes]


async def _all_changes(store: ConversationStore, *, after: int = 0) -> list[Any]:
    """Every change after ``after``, walking the pages to the end."""
    seen: list[Any] = []
    cursor = after
    while True:
        page = await store.changes(after=cursor, limit=3)
        seen.extend(page.changes)
        if not page.changes:
            return seen
        cursor = page.next_after


#: What a failure of the exclusion cases means, in one place (ADR-0074 §8): two
#: mutations of one conversation interleaved, so one of them acted on state the
#: other had already replaced.
_INTERLEAVED = (
    "two mutations of one conversation interleaved: the store's per-conversation "
    "exclusion is not holding, so a recorded turn, an activity mark, a deletion "
    "stamp and a reclaim can each act on state another has already replaced"
)

#: What a failure of the cancellation case below means (ADR-0060 §3).
#: What a failure of the input-observation cases below means, in one place.
_TORN_INPUT = (
    "the store derived its outcome from more than one observation of the argument "
    "it was handed, so a caller's mid-flight mutation reached part of the write"
)
#: The read-side version of the same failure.
_LATE_ARGUMENT = (
    "the store read its argument only after suspending, so it answered for a "
    "version of it the caller supplied after the call had begun"
)
_RELEASED_EARLY = (
    "the cancelled call released its resource while its own work was still "
    "running, so a second caller reached it before the first had finished"
)


#: The speakers a widening of the owner's own messages names (ADR-0420 §11:3).
_OWNERS: Final = frozenset({OWNER_PERSON_ID})

#: A vouch's score as ``vouched`` makes it of the owner's own message (ADR-0458 §6:1).
_A_VOUCH: Final = vouched(OWNERS_STAMPS, OWNER_PERSON_ID)

#: The answers a widening gives, by name.
_CHANGED: Final = ViewersAdded(kind=ViewersAddedKind.CHANGED)
_ALREADY_HELD: Final = ViewersAdded(kind=ViewersAddedKind.ALREADY_HELD)
_NO_SUCH_RECORD: Final = ViewersAdded(
    kind=ViewersAddedKind.REFUSED, refusal=ViewersRefusal.NO_SUCH_RECORD
)
_NO_HOLDER_NAMED: Final = ViewersAdded(
    kind=ViewersAddedKind.REFUSED, refusal=ViewersRefusal.NO_HOLDER_NAMED
)


def _speakers(score: Score) -> frozenset[Any]:
    """Every speaker a score's stamps name: the holders a widening may name."""
    return frozenset(one.speaker for one in score.stamps)


#: The owner's sights, one for each domain an owner's act may name and one for none
#: (ADR-0385 §3:3), by name.
_OWNERS_ACTS: Final[dict[str, Sight]] = {
    "from-none": Sight.of_owners_act(None),
    "from-the-owners-domain": Sight.of_owners_act(RecordHome.owners()),
    "from-the-shared-things": Sight.of_owners_act(RecordHome.shared()),
}


class MovableClock:
    """A clock a case can step forward, so a deadline is reachable in a test."""

    def __init__(self, start: datetime = _NOW) -> None:
        self._now = start

    def __call__(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        """Move the clock forward by ``delta``."""
        self._now += delta


class ScriptedIds:
    """An id factory that hands out a fixed script, then a distinct fallback.

    ADR-0074 §1's insert-if-absent retry is only reachable through an id source
    that repeats, and the source is injected precisely so that it can.
    """

    def __init__(self, script: list[str]) -> None:
        self._script = list(script)
        self._served = 0

    def __call__(self) -> str:
        self._served += 1
        if self._script:
            return self._script.pop(0)
        return f"fallback-{self._served}"


class SightStoreFactory(Protocol):
    """Builds an empty subject, in ``mode`` and ``score_mode``, which nothing reads.

    On the clock and the id source given, and the implementation's own durations, so
    two stores built alike and handed one history hold the same records under the same
    ids, positions and sequence numbers (ADR-0383 §9:3). From ADR-0420's PI-a every
    binding withholds and sees by stamps whatever the two modes (§6:10).
    """

    def __call__(
        self,
        mode: SightMode,
        *,
        now: Callable[[], datetime],
        new_id: Callable[[], str],
        score_mode: ScoreSightMode = ScoreSightMode.COUNT,
    ) -> ConversationStore:
        """Return a store wired to these seams, in ``mode`` and ``score_mode``."""
        ...


class KeepOnly(Protocol):
    """Makes ``store`` the same store holding only what ``sight`` sees (ADR-0383 §9:3).

    Each implementation's own: every message or marker ``sight`` does not see by its
    stamps (ADR-0420 §6:7) is removed as though never written, with the bookkeeping about
    it and the changes naming it; every conversation ``sight`` does not hold, by itself
    (:meth:`~ai_assistant.core.types.Sight.holds_conversation`) or, where it holds one so,
    through a message of it it sees (ADR-0442 §9:2), is removed with what is kept under
    it, judged before anything is removed; a conversation's deletion is removed where
    ``sight`` holds no conversation of the home the deletion carries, whether or not its
    conversation stands (ADR-0389 §3:2, ADR-0442 §9:5). Every device row goes (§3:3), so a
    conversation's start is recorded with no devices, a deletion keeps no reader and no
    change sets devices, **save for a sight**
    :meth:`~ai_assistant.core.types.Sight.of_owners_act` **made**, for which "my devices"
    and the device rows of each conversation kept stay as they were (ADR-0389 §2:1).
    A message's vouch is kept where ``sight`` sees it by its own score and its original
    is kept, and a kept message's or vouch's ``replies_to`` naming a position left with no
    record names nothing (ADR-0458 §7:4, §7:5). Every number the store issued stays as it
    was (§8:5): the positions, the sequence numbers and the change stream's head. Decided
    record by record by the one predicate, and never by the store's own query, so the
    obligation compares the two.
    """

    def __call__(self, store: ConversationStore, sight: Sight) -> None:
        """Remove from ``store`` every record ``sight`` does not hold, and every device row."""
        ...


class ConversationStoreFactory(Protocol):
    """Builds the subject with every injected seam the contract names."""

    def __call__(
        self,
        *,
        now: Callable[[], datetime],
        new_id: Callable[[], str],
        retention: timedelta | None,
        tombstone_grace: timedelta,
        purge_batch: int,
    ) -> ConversationStore:
        """Return a store wired to these seams."""
        ...


def _build(  # noqa: PLR0913 — one keyword per injected seam
    factory: ConversationStoreFactory,
    *,
    now: Callable[[], datetime] | None = None,
    new_id: Callable[[], str] | None = None,
    retention: timedelta | None = _RETENTION,
    tombstone_grace: timedelta = _GRACE,
    purge_batch: int = 100,
) -> ConversationStore:
    """Build a subject, filling in whatever the case does not care about."""
    return factory(
        now=now or MovableClock(),
        new_id=new_id or ScriptedIds([]),
        retention=retention,
        tombstone_grace=tombstone_grace,
        purge_batch=purge_batch,
    )


async def _seed(
    store: ConversationStore, count: int, *, at: datetime = _NOW
) -> tuple[str, list[str]]:
    """Start a conversation and record ``count`` episodes on it, returning their ids.

    The ids are in ADR-0283 §2's ``activation:`` shape and opaque to the store.
    """
    conversation = await store.start(score=OWNERS_STAMPS)
    episode_ids = [f"activation:{conversation.id}-{index}" for index in range(count)]
    for index, episode_id in enumerate(episode_ids):
        await store.record_turn(
            conversation.id, episode_id=episode_id, occurred_at=at + index * _MINUTE
        )
    return conversation.id, episode_ids


async def _walk_stamped(store: ConversationStore, *, page: int) -> list[str]:
    """Walk every stamped conversation id forwards through ``after_id``."""
    seen: list[str] = []
    cursor: str | None = None
    while True:
        batch = await store.stamped_conversation_ids(limit=page, after_id=cursor)
        if not batch:
            return seen
        seen.extend(batch)
        cursor = batch[-1]


async def _walk_stamped_from(
    store: ConversationStore, *, cursor: str | None, page: int
) -> list[str]:
    """Continue a stamped walk from ``cursor``, which may name no row at all."""
    seen: list[str] = []
    while True:
        batch = await store.stamped_conversation_ids(limit=page, after_id=cursor)
        if not batch:
            return seen
        seen.extend(batch)
        cursor = batch[-1]


async def _stamp_many(store: ConversationStore, count: int) -> list[str]:
    """Start ``count`` conversations and stamp every one of them deleted."""
    started = [await store.start(score=OWNERS_STAMPS) for _ in range(count)]
    for conversation in started:
        assert await store.stamp_deleted(conversation.id) is True
    return sorted(one.id for one in started)


class _CancellationOp(Protocol):
    """One locked ``ConversationStore`` operation ADR-0060's case drives.

    Every ``async with self._lock`` site is a separate place the resource could be
    handed over early (#370), so the same cancelled-first / concurrent-second
    scenario runs against each rather than only against ``start``. :meth:`first`
    and :meth:`second` act on two *independent* subjects, because the clause's
    third paragraph makes the cancelled call's effect indeterminate to the caller
    — under ADR-0054's shield a cancelled write that reached its commit is durably
    written — so only the second's outcome is assertable.

    **Reads are operations too** (#492). ADR-0060 §3 binds any method that acquires
    the resource, and each of this store's five locked reads holds the connection
    lock around its own worker-thread SQL — so a regression replacing one read's
    ``_run_to_completion`` with a bare ``to_thread`` would hand the connection to a
    concurrent caller while that read's worker still used it, and every mutation
    case would still pass.
    """

    name: str

    async def prepare(self, store: ConversationStore) -> None:
        """Establish anything the operation needs before it can run."""
        ...

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """The call the case suspends inside the resource and then cancels."""
        ...

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """The concurrent call barred from the resource until the first is done."""
        ...

    async def verify(self, store: ConversationStore) -> None:
        """Assert the resource survived: the second call is whole and reads work."""
        ...


class _PairedOp:
    """Two independent conversations, and one locked mutation driven against each."""

    name = ""

    def __init__(self) -> None:
        self.left = ""
        self.right = ""

    async def prepare(self, store: ConversationStore) -> None:
        """Start the two conversations the two calls act on."""
        self.left = (await store.start(score=OWNERS_STAMPS)).id
        self.right = (await store.start(score=OWNERS_STAMPS)).id

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """The call the case suspends mid-write and then cancels."""
        raise NotImplementedError

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """The concurrent call barred from the resource until the first is done."""
        raise NotImplementedError

    async def verify(self, store: ConversationStore) -> None:
        """Assert the resource survived."""
        raise NotImplementedError


class _StartOp(_PairedOp):
    """``start`` — a locked mutation like the rest, and the only one with no subject."""

    name = "start"

    async def prepare(self, store: ConversationStore) -> None:
        """Nothing to seed: ``start`` mints its own subject."""

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Mint a conversation — the call that is cancelled."""
        return store.start(score=OWNERS_STAMPS)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Mint another concurrently."""
        return store.start(score=OWNERS_STAMPS)

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent conversation is there and every record still decodes."""
        assert await store.recent(), "the concurrent start should have landed a conversation"


class _MarkActiveOp(_PairedOp):
    """``mark_active`` — ADR-0074 §9.4's activity stamp, its own lock site."""

    name = "mark_active"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Mark the left conversation active — the call that is cancelled."""
        return store.mark_active(self.left)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Mark the right one active concurrently."""
        return store.mark_active(self.right)

    async def verify(self, store: ConversationStore) -> None:
        """Both records are still readable, the concurrent one above all."""
        assert await store.get(self.right) is not None
        assert await store.get(self.left) is not None


class _StampDeletedOp(_PairedOp):
    """``stamp_deleted`` — ADR-0074 §8's tombstone, its own lock site."""

    name = "stamp_deleted"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Stamp the left conversation deleted — the call that is cancelled."""
        return store.stamp_deleted(self.left)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Stamp the right one concurrently."""
        return store.stamp_deleted(self.right)

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent stamp landed whole: withheld from reads *and* enumerable."""
        assert await store.get(self.right) is None
        assert self.right in await store.stamped_conversation_ids()


class _DropIfEligibleOp(_PairedOp):
    """``drop_if_eligible`` — a locked mutation whether or not it drops anything.

    The two subjects are deliberately left **ineligible**. The hook builds its own
    store with the implementation's own durations, and neither the suite nor the
    hook can step a clock across the seam :class:`SuspendedMidWrite` exposes — but
    that costs this case nothing, because eligibility is judged *inside* the
    transaction the lock site opens, so an ineligible drop enters and holds the
    resource exactly as an eligible one does. What a drop *does* is pinned by the
    reclaim and tombstone cases above; what is pinned here is the resource.
    """

    name = "drop_if_eligible"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Try to reclaim the left conversation — the call that is cancelled."""
        return store.drop_if_eligible(self.left)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Try to reclaim the right one concurrently."""
        return store.drop_if_eligible(self.right)

    async def verify(self, store: ConversationStore) -> None:
        """Neither was eligible, so both records survive and reads still work."""
        assert await store.get(self.right) is not None
        assert {one.id for one in await store.recent()} >= {self.left, self.right}


class _ReadOp:
    """A locked ``ConversationStore`` read, against a store seeded the same way (#492).

    The two calls are the *same* read against independent subjects, because what
    distinguishes a read op is its lock site and both calls have to enter it.
    Nothing is asserted about the cancelled read's answer — it has none, its task
    was cancelled — so :meth:`verify` pins the state the second call had to see,
    re-read once the scenario is over.
    """

    name = ""

    def __init__(self) -> None:
        """Hold the ids the reads below address."""
        self.left = ""
        self.right = ""
        self.stamped = ""

    async def prepare(self, store: ConversationStore) -> None:
        """Two live conversations with a recorded turn each, plus one stamped."""
        self.left = (await store.start(score=OWNERS_STAMPS)).id
        self.right = (await store.start(score=OWNERS_STAMPS)).id
        await store.record_turn(self.left, episode_id=_LEFT_EPISODE, occurred_at=_NOW)
        await store.record_turn(self.right, episode_id=_RIGHT_EPISODE, occurred_at=_NOW)
        self.stamped = (await store.start(score=OWNERS_STAMPS)).id
        assert await store.stamp_deleted(self.stamped) is True

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """The read the case suspends inside the resource and then cancels."""
        raise NotImplementedError

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """The concurrent read barred from the resource until the first is done."""
        raise NotImplementedError

    async def verify(self, store: ConversationStore) -> None:
        """A read cancelled mid-flight leaves the store whole and still readable."""
        right = await store.get(self.right)
        assert right is not None
        assert right.last_turn_at == _NOW
        assert await store.stamped_conversation_ids() == [self.stamped]
        exported = await store.export()
        assert {one.id for one in exported.conversations} == {self.left, self.right}


class _GetOp(_ReadOp):
    """``get`` — one conversation by id, under the connection lock."""

    name = "get"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the left conversation — the call that is cancelled."""
        return store.get(self.left)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the right one concurrently."""
        return store.get(self.right)


class _StampedConversationIdsOp(_ReadOp):
    """``stamped_conversation_ids`` — ADR-0076 §2's lexical walk, its own lock site."""

    name = "stamped_conversation_ids"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Walk the tombstones — the call that is cancelled."""
        return store.stamped_conversation_ids(limit=1)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Walk them again concurrently, from a cursor."""
        return store.stamped_conversation_ids(limit=1, after_id="")


class _RecentOp(_ReadOp):
    """``recent`` — the activity-ordered page, its own lock site."""

    name = "recent"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the newest page — the call that is cancelled."""
        return store.recent(limit=2)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read a narrower page concurrently."""
        return store.recent(limit=1)


class _ExportOp(_ReadOp):
    """``export`` — the whole-store read, its own lock site."""

    name = "export"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Export everything — the call that is cancelled."""
        return store.export()

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Export again concurrently."""
        return store.export()


class _RecordTurnOp(_PairedOp):
    """``record_turn`` — ADR-0283 §6:2's write, its own lock site."""

    name = "record_turn"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Record an episode on the left conversation — the call that is cancelled."""
        return store.record_turn(self.left, episode_id=_LEFT_EPISODE, occurred_at=_NOW)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Record an episode on the right one concurrently."""
        return store.record_turn(self.right, episode_id=_RIGHT_EPISODE, occurred_at=_NOW)

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent write is whole; the cancelled one is all-or-nothing."""
        right = await store.get(self.right)
        assert right is not None
        assert right.last_turn_at == _NOW
        left = await store.get(self.left)
        assert left is not None
        assert left.last_turn_at in (None, _NOW)


class _ChatPairedOp(_PairedOp):
    """A chat-space mutation on two conversations, both on the phone (ADR-0293)."""

    async def prepare(self, store: ConversationStore) -> None:
        """Put the phone in "my devices", then start the two conversations on it."""
        await store.set_my_devices([_PHONE])
        await super().prepare(store)


class _AppendMessageOp(_ChatPairedOp):
    """``append_message`` — ADR-0293 §4's write, its own lock site."""

    name = "append_message"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Write into the left conversation — the call that is cancelled."""
        return store.append_message(self.left, _said("left", message_id="m-1"))

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Write into the right one concurrently."""
        return store.append_message(self.right, _said("right", message_id="m-1"))

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent write is whole; the cancelled one all-or-nothing."""
        right = await store.transcript(self.right)
        left = await store.transcript(self.left)
        assert right is not None
        assert left is not None
        assert [one.position for one in right.entries] == [1]
        assert len(left.entries) in {0, 1}


class _DeleteMessageOp(_ChatPairedOp):
    """``delete_message`` — ADR-0293 §5:8's act, its own lock site."""

    name = "delete_message"

    async def prepare(self, store: ConversationStore) -> None:
        """Start the two conversations, each holding one message."""
        await super().prepare(store)
        await store.append_message(self.left, _said("left", message_id="m-1"))
        await store.append_message(self.right, _said("right", message_id="m-1"))

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Delete the left message — the call that is cancelled."""
        return store.delete_message(self.left, 1)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Delete the right one concurrently."""
        return store.delete_message(self.right, 1)

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent deletion left its marker."""
        right = await store.transcript(self.right)
        assert right is not None
        assert right.entries == (DeletedMessage(conversation_id=self.right, position=1),)


class _SetConversationDevicesOp(_ChatPairedOp):
    """``set_conversation_devices`` — ADR-0293 §3:3's act, its own lock site."""

    name = "set_conversation_devices"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Move the left conversation to the watch — the call that is cancelled."""
        return store.set_conversation_devices(self.left, [_WATCH])

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Move the right one concurrently."""
        return store.set_conversation_devices(self.right, [_WATCH])

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent change landed whole."""
        assert await store.conversation_devices(self.right) == (_WATCH,)
        assert await store.conversation_devices(self.left) in {(_PHONE,), (_WATCH,)}


class _TakeInOp(_DeleteMessageOp):
    """``take_in`` — ADR-0293 §6:6's bookkeeping, its own lock site."""

    name = "take_in"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Take in the left message — the call that is cancelled."""
        return store.take_in(self.left, positions=[1], activation_id="a-left")

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Take in the right one concurrently."""
        return store.take_in(self.right, positions=[1], activation_id="a-right")

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent mark landed."""
        assert await store.taken_in(self.right, positions=[1]) == {1: "a-right"}


class _AddViewersOp(_DeleteMessageOp):
    """``add_viewers`` — ADR-0420 §11:3's widening, its own lock site."""

    name = "add_viewers"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Widen the left message — the call that is cancelled."""
        return store.add_viewers(
            self.left, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
        )

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Widen the right one concurrently."""
        return store.add_viewers(
            self.right, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
        )

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent widening landed whole."""
        right = await store.transcript(self.right)
        assert right is not None
        (entry,) = right.entries
        assert isinstance(entry, TranscriptMessage)
        assert privacy_of(entry.score).is_anyone


class _VouchMessageOp(_DeleteMessageOp):
    """``vouch_message`` — ADR-0458 §6:2's vouch, its own lock site."""

    name = "vouch_message"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Vouch for the left message — the call that is cancelled."""
        return store.vouch_message(self.left, 1, voucher=OWNER_PERSON_ID)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Vouch for the right one concurrently."""
        return store.vouch_message(self.right, 1, voucher=OWNER_PERSON_ID)

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent vouch landed whole; the cancelled one all-or-nothing."""
        vouches = {one.conversation_id for one in (await store.export()).vouches}
        assert self.right in vouches
        assert vouches <= {self.left, self.right}


class _SetMyDevicesOp(_PairedOp):
    """``set_my_devices`` — ADR-0293 §3:1's act on the chat space, its own lock site."""

    name = "set_my_devices"

    async def prepare(self, store: ConversationStore) -> None:
        """Nothing to seed: the chat space always has its set."""

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Set the phone — the call that is cancelled."""
        return store.set_my_devices([_PHONE])

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Set the watch, after it."""
        return store.set_my_devices([_WATCH])

    async def verify(self, store: ConversationStore) -> None:
        """The second set is the one standing: it was barred until the first finished."""
        assert await store.my_devices() == (_WATCH,)


class _ChatReadOp(_ReadOp):
    """A chat-space read, against two conversations on the phone holding a message each."""

    async def prepare(self, store: ConversationStore) -> None:
        """Seed as the other reads do, with the phone and a message in each."""
        await store.set_my_devices([_PHONE])
        await super().prepare(store)
        await store.append_message(self.left, _said("left", message_id="m-1"))
        await store.append_message(self.right, _said("right", message_id="m-1"))

    async def verify(self, store: ConversationStore) -> None:
        """The reads still answer, the transcript above all."""
        await super().verify(store)
        right = await store.transcript(self.right)
        assert right is not None
        assert [one.position for one in right.entries] == [1]


class _TranscriptOp(_ChatReadOp):
    """``transcript`` — ADR-0293 §5:13's read, its own lock site."""

    name = "transcript"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the left transcript — the call that is cancelled."""
        return store.transcript(self.left)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the right one concurrently."""
        return store.transcript(self.right)


class _ChangesOp(_ChatReadOp):
    """``changes`` — ADR-0293 §5:11's read, its own lock site."""

    name = "changes"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the stream — the call that is cancelled."""
        return store.changes(after=0)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read it restricted, concurrently."""
        return store.changes(after=0, conversation_ids=[self.right])


class _MyDevicesOp(_ChatReadOp):
    """``my_devices`` — its own lock site."""

    name = "my_devices"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read "my devices" — the call that is cancelled."""
        return store.my_devices()

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read it again concurrently."""
        return store.my_devices()


class _ConversationDevicesOp(_ChatReadOp):
    """``conversation_devices`` — its own lock site."""

    name = "conversation_devices"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the left conversation's devices — the call that is cancelled."""
        return store.conversation_devices(self.left)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the right one's concurrently."""
        return store.conversation_devices(self.right)


class _UntakenMessagesOp(_ChatReadOp):
    """``untaken_messages`` — ADR-0293 §6:3's read, its own lock site."""

    name = "untaken_messages"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the left conversation's waiting messages — the call that is cancelled."""
        return store.untaken_messages(self.left)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the right one's concurrently."""
        return store.untaken_messages(self.right)


class _ConversationsAwaitingOp(_ChatReadOp):
    """``conversations_awaiting`` — ADR-0293 §6:9's walk, its own lock site."""

    name = "conversations_awaiting"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Walk the waiting conversations — the call that is cancelled."""
        return store.conversations_awaiting(limit=1)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Walk them again concurrently, from a cursor."""
        return store.conversations_awaiting(limit=1, after_id="")


class _TakenInOp(_ChatReadOp):
    """``taken_in`` — ADR-0293 §6:6's read, its own lock site."""

    name = "taken_in"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the left conversation's bookkeeping — the call that is cancelled."""
        return store.taken_in(self.left, positions=[1])

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the right one's concurrently."""
        return store.taken_in(self.right, positions=[1])


class _EffectPositionOp(_ChatReadOp):
    """``effect_position`` — ADR-0350 §12:9's read, its own lock site."""

    name = "effect_position"

    async def prepare(self, store: ConversationStore) -> None:
        """Seed as the other chat reads do, with a claimed message in each."""
        await super().prepare(store)
        await store.append_message(self.left, _answered("left", effect_id="effect-left"))
        await store.append_message(self.right, _answered("right", effect_id="effect-right"))

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the left claim — the call that is cancelled."""
        return store.effect_position(self.left, "effect-left")

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the right one concurrently."""
        return store.effect_position(self.right, "effect-right")

    async def verify(self, store: ConversationStore) -> None:
        """The reads still answer, the claim among them."""
        right = await store.transcript(self.right)
        assert right is not None
        assert [one.position for one in right.entries] == [1, 2]
        assert await store.effect_position(self.right, "effect-right") == 2


class _DeviceChangesOp(_ChatReadOp):
    """``device_changes`` — ADR-0296 §4:5's read, its own lock site."""

    name = "device_changes"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read the phone's changes — the call that is cancelled."""
        return store.device_changes("phone", after=0)

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Read them again concurrently."""
        return store.device_changes("phone", after=0, limit=1)


class _DeviceConversationsOp(_ChatReadOp):
    """``device_conversations`` — a device's own listing, its own lock site."""

    name = "device_conversations"

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """List the phone's conversations — the call that is cancelled."""
        return store.device_conversations("phone")

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """List a narrower page concurrently."""
        return store.device_conversations("phone", limit=1)


class _RemoveDeviceOp(_PairedOp):
    """``remove_device`` — ADR-0296 §3:6's revocation, its own lock site."""

    name = "remove_device"

    async def prepare(self, store: ConversationStore) -> None:
        """Put the phone and the watch in "my devices" and start both conversations on them."""
        await store.set_my_devices([_PHONE, _WATCH])
        await super().prepare(store)

    def first(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Remove the phone — the call that is cancelled."""
        return store.remove_device("phone")

    def second(self, store: ConversationStore) -> Coroutine[Any, Any, object]:
        """Remove the watch concurrently."""
        return store.remove_device("watch")

    async def verify(self, store: ConversationStore) -> None:
        """The concurrent removal landed whole; the cancelled one all-or-nothing."""
        mine = {one.device_id for one in await store.my_devices()}
        left = await store.conversation_devices(self.left)
        right = await store.conversation_devices(self.right)
        assert left is not None
        assert right is not None
        assert "watch" not in mine | {one.device_id for one in (*left, *right)}
        phone_held = [
            "phone" in mine,
            *("phone" in {d.device_id for d in s} for s in (left, right)),
        ]
        assert all(phone_held) or not any(phone_held)


#: Every locked ``ConversationStore`` operation ADR-0060's case is run against:
#: each is a distinct ``async with self._lock`` site. The mutations came first
#: (#370's granularity, discharged here by #487); the five reads are the same
#: invariant on the other half of the surface (#492), since ADR-0060 §3 binds any
#: method that acquires the resource rather than any method that mutates.
_CANCELLATION_OPS: tuple[Callable[[], _CancellationOp], ...] = (
    _StartOp,
    _MarkActiveOp,
    _StampDeletedOp,
    _DropIfEligibleOp,
    _RecordTurnOp,
    _GetOp,
    _StampedConversationIdsOp,
    _RecentOp,
    _ExportOp,
    _AppendMessageOp,
    _DeleteMessageOp,
    _SetConversationDevicesOp,
    _TakeInOp,
    _AddViewersOp,
    _VouchMessageOp,
    _SetMyDevicesOp,
    _TranscriptOp,
    _ChangesOp,
    _MyDevicesOp,
    _ConversationDevicesOp,
    _UntakenMessagesOp,
    _ConversationsAwaitingOp,
    _TakenInOp,
    _EffectPositionOp,
    _DeviceChangesOp,
    _DeviceConversationsOp,
    _RemoveDeviceOp,
)


class ConversationStoreContract:
    """What every ``ConversationStore`` implementation must do (ADR-0074 §9)."""

    @pytest.fixture
    def store(self) -> ConversationStore:
        """The subject, built with the implementation's own defaults."""
        raise NotImplementedError

    @pytest.fixture
    def factory(self) -> ConversationStoreFactory:
        """Builds a subject with a movable clock and a scripted id source."""
        raise NotImplementedError

    @pytest.fixture
    def defaults(self) -> tuple[ConversationStore, MovableClock]:
        """A subject on the implementation's own durations, with a movable clock.

        The pair ``store`` cannot be: the *defaults* under test here are the two
        durations, and neither is reachable without stepping a clock over them.
        """
        raise NotImplementedError

    @pytest.fixture
    def purge_default(self) -> int:
        """The purge batch the ``store`` fixture's implementation defaults to."""
        raise NotImplementedError

    # --- the score on each conversation and message (ADR-0393 §4:2) -----------

    async def test_start_writes_the_score_it_is_handed_and_every_read_gives_it(
        self, store: ConversationStore
    ) -> None:
        """§4:2, §4:3: the conversation carries its score; no later write moves it."""
        conversation = await store.start(score=STRANGERS_STAMPS)
        assert conversation.placement == _OWNERS_PLACED
        await store.mark_active(conversation.id)
        got = await store.get(conversation.id)
        assert got is not None
        assert got.placement == _OWNERS_PLACED
        (listed,) = await store.recent()
        assert listed.placement == _OWNERS_PLACED
        (exported,) = (await store.export()).conversations
        assert exported.placement == _OWNERS_PLACED

    async def test_a_message_carries_its_own_score_to_every_read(
        self, store: ConversationStore
    ) -> None:
        """§4:2, §5:1: each message's score is its own, not its conversation's, and the
        transcript, the change stream, the reader's intake and the export all give it."""
        conversation_id = await _chat(store)
        said = rescored(_said("Open.", message_id="m-1"), placement=Placement())
        receipt = await store.append_message(conversation_id, said)
        assert receipt.outcome is SendOutcome.RECORDED
        await store.append_message(conversation_id, _answered("Narrow."))
        page = await store.transcript(conversation_id)
        assert page is not None
        scores = [one.placement for one in page.entries if isinstance(one, TranscriptMessage)]
        assert scores == [Placement(), _OWNERS_PLACED]
        added = [
            one.message.placement
            for one in await _all_changes(store)
            if isinstance(one, MessageAddedChange)
        ]
        assert added == [Placement(), _OWNERS_PLACED]
        (waiting,) = await store.untaken_messages(conversation_id)
        assert waiting.placement == Placement()
        assert [one.placement for one in (await store.export()).messages] == scores

    async def test_a_repeat_records_nothing_so_the_first_write_s_score_stands(
        self, store: ConversationStore
    ) -> None:
        """§5:1: a message's label is fixed once, by the write that recorded it."""
        conversation_id = await _chat(store)
        first = _said("Once.", message_id="m-1")
        await store.append_message(conversation_id, first)
        again = await store.append_message(conversation_id, rescored(first, placement=Placement()))
        assert again.outcome is SendOutcome.REPEATED
        page = await store.transcript(conversation_id)
        assert page is not None
        (stored,) = page.entries
        assert isinstance(stored, TranscriptMessage)
        assert stored.placement == _OWNERS_PLACED

    async def test_marking_active_and_recording_a_turn_meet_the_writer_s_score_in(
        self, store: ConversationStore
    ) -> None:
        """ADR-0393 §4:5: a work's change of a conversation gives it the meet of its score
        and the one the write's rule gives; a change handed none leaves it as it was."""
        opened, turned = [
            await store.start(score=placed_home_stamps(RecordHome.owners(), Placement()))
            for _ in range(2)
        ]
        await store.mark_active(opened.id)
        unchanged = await store.get(opened.id)
        assert unchanged is not None
        assert unchanged.placement == Placement()
        marked = await store.mark_active(opened.id, score=rule_score(OWNERS_SCORE))
        assert marked.placement == _OWNERS_PLACED
        recorded = await store.record_turn(
            turned.id,
            episode_id="activation:a1",
            occurred_at=datetime(2026, 1, 1, tzinfo=UTC),
            score=rule_score(OWNERS_SCORE),
        )
        assert recorded is not None
        assert recorded.placement == _OWNERS_PLACED
        for one in (opened.id, turned.id):
            got = await store.get(one)
            assert got is not None
            assert got.placement == _OWNERS_PLACED
        # A meet, never an overwrite: a wider score handed leaves the narrower one.
        widened = await store.mark_active(opened.id, score=rule_score(Placement()))
        assert widened.placement == _OWNERS_PLACED
        again = await store.record_turn(
            turned.id,
            episode_id="activation:a2",
            occurred_at=datetime(2026, 1, 2, tzinfo=UTC),
            score=rule_score(Placement()),
        )
        assert again is not None
        assert again.placement == _OWNERS_PLACED

    async def test_a_reply_is_met_with_the_score_of_the_message_it_replies_to(
        self, store: ConversationStore
    ) -> None:
        """ADR-0390 §5:5: a reply names the message it replies to, so the write that adds
        the name gives it the meet of its score and that message's; a deleted message is
        no longer held, and bounds nothing."""
        conversation_id = await _chat(store)
        await store.append_message(conversation_id, _answered("Narrow."))
        open_reply = rescored(_said("Open.", message_id="m-1", replies_to=1), placement=Placement())
        await store.append_message(conversation_id, open_reply)
        await store.append_message(conversation_id, _said("Open too.", message_id="m-2"))
        assert await store.delete_message(conversation_id, 1)
        late = rescored(_said("Late.", message_id="m-3", replies_to=1), placement=Placement())
        await store.append_message(conversation_id, late)
        page = await store.transcript(conversation_id)
        assert page is not None
        scores = {
            one.position: one.placement
            for one in page.entries
            if isinstance(one, TranscriptMessage)
        }
        assert scores == {2: _OWNERS_PLACED, 3: _OWNERS_PLACED, 4: Placement()}
        privacies = {
            one.position: privacy_of(one.score)
            for one in page.entries
            if isinstance(one, TranscriptMessage)
        }
        assert privacies == {
            2: Viewers.named((OWNER_PERSON_ID,)),
            3: Viewers.named((OWNER_PERSON_ID,)),
            4: Viewers.anyone(),
        }

    async def test_a_public_reply_to_an_owner_private_message_is_seen_by_the_owner_alone(
        self, store: ConversationStore
    ) -> None:
        """ADR-0390 §5:5, ADR-0417 §4:9, ruling A1: the owner's public reply to a message
        the owner alone sees is narrowed under its own speaker to that message's privacy:
        seen by the owner alone, the hub not added beside them, with every stamp it was
        handed kept and its say, level and home as they were."""
        conversation_id = await _chat(store)
        await store.append_message(conversation_id, _answered("Narrow."))
        public = Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
        reply = _said("Open.", message_id="m-1", replies_to=1).model_copy(
            update={"score": Score.of(public)}
        )

        await store.append_message(conversation_id, reply)

        page = await store.transcript(conversation_id)
        assert page is not None
        replied = page.entries[1]
        assert isinstance(replied, TranscriptMessage)
        assert replied.score == Score.of(public, *OWNERS_STAMPS.stamps)
        assert privacy_of(replied.score) == Viewers.named((OWNER_PERSON_ID,))
        assert (replied.say, replied.level, replied.home) == (
            OWNERS_SAY,
            Sureness.NORMAL,
            RecordHome.owners(),
        )

    async def test_the_owners_reply_to_a_message_seen_by_no_one_comes_back_no_ones_with_the_hub(
        self, store: ConversationStore
    ) -> None:
        """ADR-0390 §5:5 and ADR-0436 §2: the
        owner's reply to a message whose privacy is no one is narrowed exactly to the meet.
        Its one speaker, the owner, is kept among the viewers of its stamp under the owner
        (§4:3), so one stamp of the hub is added at the replied message's privacy: its
        privacy and reach come back no one, as the tree ``14a5cad43`` held them, and its
        say, level and home are the ones it was handed, unchanged."""
        conversation_id = await _chat(store)
        seen_by_no_one = Score.of(
            *OWNERS_STAMPS.stamps, Stamp(speaker=UNKNOWN, viewers=Viewers.no_one())
        )
        assert privacy_of(seen_by_no_one) == Viewers.no_one()
        await store.append_message(
            conversation_id,
            _said("Who?", message_id="m-0").model_copy(update={"score": seen_by_no_one}),
        )
        public = Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
        handed = Score.of(public)
        reply = _said("Me.", message_id="m-1", replies_to=1).model_copy(update={"score": handed})

        await store.append_message(conversation_id, reply)

        page = await store.transcript(conversation_id)
        assert page is not None
        replied = page.entries[1]
        assert isinstance(replied, TranscriptMessage)
        hubs = Stamp(
            speaker=HUB_ENTITY_ID, viewers=Viewers.named((HUB_ENTITY_ID,)), sureness=Sureness.NORMAL
        )
        assert replied.score == Score.of(public, *OWNERS_STAMPS.stamps, hubs)
        assert privacy_of(replied.score) == Viewers.no_one()
        assert replied.placement.reach == PeopleSet.no_one()
        assert holders_of(replied.score) == holders_of(handed) | {HUB_ENTITY_ID}
        assert (replied.say, replied.level, replied.home) == (
            OWNERS_SAY,
            Sureness.NORMAL,
            RecordHome.owners(),
        )

    @pytest.mark.parametrize(
        ("replied_viewers", "privacy"),
        [
            pytest.param(Viewers.no_one(), Viewers.no_one(), id="to-no-one"),
            pytest.param(
                Viewers.named((_ENTITY_VIEWER,)),
                Viewers.named((_ENTITY_VIEWER,)),
                id="to-an-entity-alone",
            ),
        ],
    )
    async def test_a_reply_of_two_speakers_is_narrowed_to_no_one_or_an_entity_exactly(
        self, store: ConversationStore, replied_viewers: Viewers, privacy: Viewers
    ) -> None:
        """Ruling A1, ADR-0417 §4:9: a reply whose score holds Unknown beside the hub is
        narrowed to the replied message's privacy exactly, no one or an entity alone, and
        no viewer is added."""
        conversation_id = await _chat(store)
        shared = Score.of(Stamp(speaker=UNKNOWN, viewers=replied_viewers))
        await store.append_message(
            conversation_id,
            _said("Who?", message_id="m-1").model_copy(update={"score": shared}),
        )
        handed = Score.of(HUB_STAMP, Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
        reply = _answered("Them.", replies_to=1).model_copy(update={"score": handed})

        await store.append_message(conversation_id, reply)

        page = await store.transcript(conversation_id)
        assert page is not None
        answered = page.entries[1]
        assert isinstance(answered, TranscriptMessage)
        assert set(handed.stamps) <= set(answered.score.stamps)
        assert privacy_of(answered.score) == privacy
        assert (answered.say, answered.level, answered.home) == (
            Say.a_stranger(),
            Sureness.NONE,
            RecordHome.shared(),
        )

    async def test_the_hubs_reply_alone_names_the_hub_beside_the_replied_privacy(
        self, store: ConversationStore
    ) -> None:
        """Ruling A1, ADR-0417 §4's closing paragraph: a reply whose only speaker is the hub
        keeps ``entity:hub`` among its named viewers (§4:3), so narrowed to a message seen
        by no one it is seen by the hub alone, and nothing else is added."""
        conversation_id = await _chat(store)
        shared = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.no_one()))
        await store.append_message(
            conversation_id,
            _said("Who?", message_id="m-1").model_copy(update={"score": shared}),
        )
        reply = _answered("Them.", replies_to=1).model_copy(update={"score": Score.of(HUB_STAMP)})

        await store.append_message(conversation_id, reply)

        page = await store.transcript(conversation_id)
        assert page is not None
        answered = page.entries[1]
        assert isinstance(answered, TranscriptMessage)
        assert answered.score == Score.of(
            HUB_STAMP,
            Stamp(
                speaker=HUB_ENTITY_ID,
                viewers=Viewers.named((HUB_ENTITY_ID,)),
                sureness=Sureness.NORMAL,
            ),
        )
        assert privacy_of(answered.score) == Viewers.named((HUB_ENTITY_ID,))

    @pytest.mark.parametrize("score", _UNSTORABLE, ids=list(_UNSTORABLE_IDS))
    async def test_a_score_no_write_may_carry_is_refused_before_any_write(
        self, store: ConversationStore, score: Score
    ) -> None:
        """ADR-0417 §10:1: ``start`` and ``append_message`` refuse a score holding a stamp
        that names any person but the owner, with ``ValueError``, writing nothing."""
        conversation_id = await _chat(store)
        before = await _all_changes(store)
        with pytest.raises(ValueError, match="may not be stored"):
            await store.start(score=score)
        with pytest.raises(ValueError, match="may not be stored"):
            await store.append_message(
                conversation_id,
                _said("Nope.", message_id="m-1").model_copy(update={"score": score}),
            )
        assert await _all_changes(store) == before
        assert [one.id for one in await store.recent()] == [conversation_id]
        page = await store.transcript(conversation_id)
        assert page is not None
        assert page.entries == ()

    async def test_a_score_that_is_no_score_is_refused(self, store: ConversationStore) -> None:
        """ADR-0417 §10:1: a minting write's score is a ``Score``; anything else is refused."""
        with pytest.raises((TypeError, ValueError)):
            await store.start(score=PeopleSet.owner())  # type: ignore[arg-type]
        assert await store.recent() == []

    async def test_a_write_without_a_score_does_not_reach_the_store(
        self, store: ConversationStore
    ) -> None:
        """§4:2: the score is required, with no default, on ``start`` and ``NewMessage``."""
        with pytest.raises(TypeError):
            await store.start(home=RecordHome.owners())  # type: ignore[call-arg]
        with pytest.raises(ValidationError):
            NewMessage(  # type: ignore[call-arg]
                author=MessageAuthor.ASSISTANT, home=RecordHome.owners(), text="Unscored."
            )
        assert await store.recent() == []

    # --- the say and the level (ADR-0395 §3, §4:1) ---------------------------

    async def test_a_message_carries_the_say_and_level_it_is_handed_to_every_read(
        self, store: ConversationStore
    ) -> None:
        """§4:1, §3:1: each message's say and level are those its ``NewMessage`` carried,
        recorded as handed and never changed: the transcript, the change stream, the
        reader's intake and the export all give them; a reply takes nothing from the
        message it replies to, and a repeat records nothing."""
        conversation_id = await _chat(store)
        # ADR-0417 §9: each message's score converted from the say and level it carries;
        # a person at none reads back a stranger, so the owner beside one is at normal.
        expected: list[tuple[SayField, LevelField]] = [
            (Say.a_stranger(), Sureness.NONE),
            (Say.owner_with_a_stranger(), Sureness.NORMAL),
            (OWNERS_SAY, Sureness.NORMAL),
        ]
        scores = [converted_score(say, level, OWNERS_SCORE) for say, level in expected]
        forwarded = _said("Fwd.", message_id="m-1").model_copy(update={"score": scores[0]})
        await store.append_message(conversation_id, forwarded)
        await store.append_message(
            conversation_id, _answered("Read it.").model_copy(update={"score": scores[1]})
        )
        reply = _said("Thanks.", message_id="m-2", replies_to=2).model_copy(
            update={"score": scores[2]}
        )
        await store.append_message(conversation_id, reply)
        again = await store.append_message(
            conversation_id, forwarded.model_copy(update={"score": scores[2]})
        )
        assert again.outcome is SendOutcome.REPEATED
        page = await store.transcript(conversation_id)
        assert page is not None
        held = [(one.say, one.level) for one in page.entries if isinstance(one, TranscriptMessage)]
        assert held == expected
        added = [
            (one.message.say, one.message.level)
            for one in await _all_changes(store)
            if isinstance(one, MessageAddedChange)
        ]
        assert added == expected
        waiting = await store.untaken_messages(conversation_id)
        assert [(one.say, one.level) for one in waiting] == [expected[0], expected[2]]
        assert [(one.say, one.level) for one in (await store.export()).messages] == expected

    @pytest.mark.parametrize(
        "score",
        [None, PeopleSet.owner(), Score.model_construct(stamps=()), *_UNSTORABLE],
        ids=["no-score", "a-people-set", "no-stamp", *_UNSTORABLE_IDS],
    )
    async def test_a_message_built_round_validation_is_refused_before_any_write(
        self, store: ConversationStore, score: object
    ) -> None:
        """ADR-0417 §9:1, §10:1: ``append_message`` judges the score a message stores, so one
        built round validation with no score, a value that is no score, or a score no write
        may store is refused, writing nothing."""
        conversation_id = await _chat(store)
        before = await _all_changes(store)
        fields = {**dict(_said("Nope.", message_id="m-1")), "score": score}
        built_round = NewMessage.model_construct(
            **{name: value for name, value in fields.items() if value is not None}
        )
        with pytest.raises((TypeError, ValueError)):
            await store.append_message(conversation_id, built_round)
        assert await _all_changes(store) == before
        page = await store.transcript(conversation_id)
        assert page is not None
        assert page.entries == ()

    async def test_a_message_without_a_say_or_level_does_not_validate(self) -> None:
        """§4:1: the say and the level are required, with no default, on ``NewMessage``."""
        with pytest.raises(ValidationError):
            NewMessage(  # type: ignore[call-arg]
                author=MessageAuthor.ASSISTANT,
                home=RecordHome.owners(),
                placement=OWNERS_SCORE,
                text="Unsaid.",
            )

    # --- identity and lifecycle ---------------------------------------------

    async def test_start_mints_a_fresh_conversation_that_has_no_turn_yet(
        self, store: ConversationStore
    ) -> None:
        """§1, §2: the id exists before any turn, and ``last_turn_at`` is unset."""
        first = await store.start(score=OWNERS_STAMPS)
        second = await store.start(score=OWNERS_STAMPS)

        assert first.id != second.id, "each conversation gets its own opaque id"
        assert first.last_turn_at is None, "no turn has landed yet"
        assert first.last_active_at == first.started_at, "creation is activity"
        assert await store.get(first.id) == first

    async def test_a_repeating_id_factory_never_overwrites_a_conversation(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§1: ``start`` re-mints on collision instead of clobbering or sharing."""
        store = _build(factory, new_id=ScriptedIds(["taken", "taken", "fresh"]))
        first = await store.start(score=OWNERS_STAMPS)
        await store.record_turn(first.id, episode_id=_EPISODE, occurred_at=_NOW)

        second = await store.start(score=OWNERS_STAMPS)

        assert second.id != first.id, "a colliding mint must not hand back someone else's"
        assert second.last_turn_at is None, "the new conversation is empty"
        kept = await store.get(first.id)
        assert kept is not None
        assert kept.last_turn_at == _NOW, "the first was not overwritten"

    async def test_an_id_factory_that_only_repeats_fails_loudly(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§1: an exhausted retry budget raises rather than returning a stranger's."""
        store = _build(factory, new_id=lambda: "always-the-same")
        first = await store.start(score=OWNERS_STAMPS)
        await store.record_turn(first.id, episode_id=_EPISODE, occurred_at=_NOW)

        with pytest.raises(ConversationStoreError):
            await store.start(score=OWNERS_STAMPS)

        kept = await store.get(first.id)
        assert kept is not None
        assert kept.last_turn_at == _NOW, "nothing was overwritten"

    async def test_an_id_factory_that_hands_back_something_unusable_is_this_seams_error(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§1: a broken id source is refused, and refused as the seam's own error.

        The id factory is injected, so what it returns is not something the store
        may assume: a blank string identifies nothing while looking present, and a
        value that is not even a string leaks a raw ``TypeError`` out of any store
        that probes its index with the value before validating it. Both are the
        same failure — the store must not build a conversation around an id it
        cannot use — and both must arrive as ``ConversationStoreError``.
        """
        blank = _build(factory, new_id=lambda: "   ")
        with pytest.raises(ConversationStoreError):
            await blank.start(score=OWNERS_STAMPS)

        # Deliberately violating the factory's own annotation: the point is a
        # source that misbehaves, which no type check at this seam can prevent.
        unusable = _build(factory, new_id=cast("Callable[[], str]", list))
        with pytest.raises(ConversationStoreError):
            await unusable.start(score=OWNERS_STAMPS)

    async def test_a_deadline_near_the_end_of_time_does_not_overflow(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§7, §8: eligibility is a comparison, and a comparison cannot raise.

        ``checked_clock`` admits a reading a *day* short of ``datetime.max``
        (ADR-0026 §3), so a store judging ``stamp + horizon <= now`` raises
        ``OverflowError`` out of a method the contract documents as returning a
        bool. Judged as ``now - stamp >= horizon`` it cannot: the difference of
        two datetimes is always representable.
        """
        clock = MovableClock(datetime.max.replace(tzinfo=UTC) - 2 * _DAY)
        store = _build(factory, now=clock, retention=_RETENTION, tombstone_grace=_GRACE)
        conversation = await store.start(score=OWNERS_STAMPS)

        assert await store.drop_if_eligible(conversation.id) is False

        await store.stamp_deleted(conversation.id)
        assert await store.drop_if_eligible(conversation.id) is False

    async def test_an_unknown_id_is_refused_rather_than_created(
        self, store: ConversationStore
    ) -> None:
        """§1: a typo or a stale id never silently starts a conversation."""
        assert await store.get("nobody") is None
        for call in (store.mark_active("nobody"),):
            with pytest.raises(ConversationStoreError):
                await call
        assert await store.record_turn("nobody", episode_id=_EPISODE, occurred_at=_NOW) is None

        assert await store.recent() == [], "no conversation was created by any refusal"

    async def test_mark_active_moves_activity_and_leaves_the_turn_stamp_alone(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§2: activity is "someone was here"; a recorded turn is a different fact."""
        clock = MovableClock()
        store = _build(factory, now=clock)
        started = await store.start(score=OWNERS_STAMPS)
        clock.advance(_HOUR)

        marked = await store.mark_active(started.id)

        assert marked.last_active_at == _NOW + _HOUR
        assert marked.last_turn_at is None, "an attempted continuation is not a recorded turn"
        assert marked.started_at == started.started_at

    # --- the ordinal invariant and the derived id ---------------------------

    # --- ADR-0283 §6: record_turn ------------------------------------------------

    async def test_record_turn_stamps_the_turn_from_the_episode_and_not_the_clock(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§6:2: ``last_turn_at`` is set to ``occurred_at``; activity is left alone.

        The clock is moved away from the reading the call carries, so a store that
        stamped its own clock, or moved ``last_active_at`` too, is caught. The
        returned conversation is the one as written.
        """
        clock = MovableClock()
        store = _build(factory, now=clock)
        conversation = await store.start(score=OWNERS_STAMPS)
        clock.advance(_HOUR)
        occurred = _NOW + _MINUTE

        recorded = await store.record_turn(
            conversation.id, episode_id=_EPISODE, occurred_at=occurred
        )

        assert recorded is not None
        assert recorded.id == conversation.id
        assert recorded.last_turn_at == occurred
        assert recorded.last_active_at == conversation.last_active_at
        assert await store.get(conversation.id) == recorded

    async def test_record_turn_refuses_a_naive_instant_or_a_blank_episode_id(
        self, store: ConversationStore
    ) -> None:
        """§6:3: both arguments go through ``core``'s annotated types, before any I/O.

        A naive instant would be localised to the host's zone (ADR-0023 §3), and a
        blank id would name no episode.
        """
        conversation = await store.start(score=OWNERS_STAMPS)

        naive = datetime(2026, 6, 1)  # noqa: DTZ001 — the naive reading is the subject
        with pytest.raises(ValueError, match="occurred_at"):
            await store.record_turn(conversation.id, episode_id=_EPISODE, occurred_at=naive)
        with pytest.raises(ValueError, match="episode_id"):
            await store.record_turn(conversation.id, episode_id="  ", occurred_at=_NOW)

        read = await store.get(conversation.id)
        assert read is not None
        assert read.last_turn_at is None

    async def test_record_turn_on_an_absent_or_stamped_conversation_writes_nothing(
        self, store: ConversationStore
    ) -> None:
        """§6:2: ``None``, nothing written, and nothing raised.

        The writer reads this ``None`` as its deletion verification (§7:2), so it is
        an ordinary answer rather than ``UnknownConversationError`` — and it never
        creates the conversation it was asked about (ADR-0074 §1).
        """
        assert (
            await store.record_turn("no-such-conversation", episode_id=_EPISODE, occurred_at=_NOW)
            is None
        )
        assert await store.get("no-such-conversation") is None

        conversation = await store.start(score=OWNERS_STAMPS)
        assert await store.stamp_deleted(conversation.id) is True
        assert (
            await store.record_turn(conversation.id, episode_id=_EPISODE, occurred_at=_NOW) is None
        )

    async def test_a_recorded_turn_and_a_deletion_issued_together_serialise(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§6:8: the exclusion covers ``record_turn``.

        Whichever lands first, the outcome is one of two consistent states: the
        episode recorded and then the conversation stamped, or the stamp first and
        ``None``. The stamp is never lost under the write — the tombstone stands, and
        the conversation stays enumerable for the sweep.
        """
        store = _build(factory)
        conversation = await store.start(score=OWNERS_STAMPS)

        recorded, stamped = await asyncio.gather(
            store.record_turn(conversation.id, episode_id=_EPISODE, occurred_at=_NOW),
            store.stamp_deleted(conversation.id),
        )

        assert stamped is True, "the deletion is unconditional and must have happened"
        assert await store.get(conversation.id) is None, _INTERLEAVED
        assert conversation.id in await store.stamped_conversation_ids(), _INTERLEAVED
        if recorded is not None:
            assert recorded.last_turn_at == _NOW
            assert recorded.deleted_at is None, (
                f"{_INTERLEAVED}: a recorded conversation is the one as it stood before the stamp"
            )

    # --- the reverse lookups -------------------------------------------------

    # --- bounded, ordered reads ---------------------------------------------

    async def test_a_zero_page_is_an_empty_page(self, store: ConversationStore) -> None:
        """Asking for nothing is a question with an answer, not an unbounded read."""
        await _stamp_many(store, 2)
        await _seed(store, 2)

        assert await store.recent(limit=0) == []
        assert await store.stamped_conversation_ids(limit=0) == []

    async def test_recent_orders_by_last_activity_with_the_id_as_tie_break(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§2: some total order must be named, or two stores answer differently."""
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["b", "a", "c"]))
        await store.start(score=OWNERS_STAMPS)  # b, at _NOW
        await store.start(score=OWNERS_STAMPS)  # a, at _NOW — ties with b
        clock.advance(_HOUR)
        await store.start(score=OWNERS_STAMPS)  # c, later

        listed = [one.id for one in await store.recent()]

        assert listed == ["c", "a", "b"], "activity descending, then id ascending"

    async def test_recent_orders_an_empty_conversation_beside_one_with_turns(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§2: the sort key is activity, never ``last_turn_at``.

        The case a suite built only from conversations that have turns never
        reaches, and the one that catches a store sorting on ``last_turn_at``: an
        empty conversation opened a minute ago must not sink below one whose last
        turn landed an hour before.
        """
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["older", "newer"]))
        older = await store.start(score=OWNERS_STAMPS)
        await store.record_turn(older.id, episode_id=_EPISODE, occurred_at=_NOW)
        clock.advance(_HOUR)
        await store.start(score=OWNERS_STAMPS)  # newer, and empty

        listed = [one.id for one in await store.recent()]

        assert listed == ["newer", "older"], (
            "a conversation with no turn at all has to be orderable, so the key is "
            "activity — which every conversation has — and not the turn stamp"
        )

    async def test_recent_is_bounded_by_default(self, factory: ConversationStoreFactory) -> None:
        """§9.3: 50, the figure ``AuditTrail.recent`` set and ADR-0073 §2 reused."""
        store = _build(factory)
        for _ in range(52):
            await store.start(score=OWNERS_STAMPS)

        assert len(await store.recent()) == 50

    async def test_recent_pages_by_offset(self, factory: ConversationStoreFactory) -> None:
        """A page is the slice ``[offset : offset + limit]`` of the ordered sequence."""
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["a", "b", "c", "d"]))
        for _ in range(4):
            await store.start(score=OWNERS_STAMPS)
            clock.advance(_MINUTE)

        assert [one.id for one in await store.recent(limit=2)] == ["d", "c"]
        assert [one.id for one in await store.recent(limit=2, offset=2)] == ["b", "a"]
        assert await store.recent(limit=2, offset=9) == []

    @pytest.mark.parametrize("bad", [-1, 2**63, 2**64])
    async def test_a_paging_argument_out_of_range_is_refused(
        self, store: ConversationStore, bad: int
    ) -> None:
        """ADR-0073 §2's posture, inherited: refused, never clamped."""
        await _seed(store, 1)

        with pytest.raises(ValueError, match="must be an int"):
            await store.recent(limit=bad)
        with pytest.raises(ValueError, match="must be an int"):
            await store.recent(offset=bad)
        with pytest.raises(ValueError, match="must be an int"):
            await store.stamped_conversation_ids(limit=bad)

    @pytest.mark.parametrize("bad", [1.5, "3", True], ids=["float", "str", "bool"])
    async def test_a_paging_argument_that_is_not_an_integer_is_refused(
        self, store: ConversationStore, bad: object
    ) -> None:
        """ADR-0073 §2 is about a *signed 64-bit integer*, so the type is the range.

        Without this, the two backends disagree about the same bad argument —
        ``LIMIT 1.5`` reaches SQLite as a datatype error while an in-memory store
        slices a list and raises ``TypeError`` — which is the failure that rule
        exists to stop. ``True`` is in the list because ``bool`` is an ``int``
        subclass and is not a page size.
        """
        await _seed(store, 1)
        limit = cast("int", bad)

        with pytest.raises(ValueError, match="must be an int"):
            await store.recent(limit=limit)
        with pytest.raises(ValueError, match="must be an int"):
            await store.recent(offset=limit)
        with pytest.raises(ValueError, match="must be an int"):
            await store.stamped_conversation_ids(limit=limit)

    async def test_recent_has_no_none_spelling_for_its_limit(
        self, store: ConversationStore
    ) -> None:
        """``recent``'s ``limit`` has a named default of 50 and no ``None`` spelling.

        So passing one is the same malformed argument as any other non-integer.
        """
        await _seed(store, 1)

        with pytest.raises(ValueError, match="must be an int"):
            await store.recent(limit=cast("int", None))

    async def test_a_fresh_conversation_carries_no_observation_watermark(
        self, store: ConversationStore
    ) -> None:
        """ADR-0285 §4: the cursor is gone from the record and from the contract.

        Asserted on what every presenting read hands back rather than on the type
        alone, so an implementation that went on carrying the member — or an
        operation to write it — fails here rather than passing silently.
        """
        conversation_id, _ = await _seed(store, 1)

        read = await store.get(conversation_id)
        assert read is not None
        assert "observed_through" not in type(read).model_fields
        assert not hasattr(store, "record_observed")

    # --- the tombstone -------------------------------------------------------

    async def test_a_stamped_conversation_is_hidden_from_every_presenting_read(
        self, store: ConversationStore
    ) -> None:
        """§9: the pair that keeps a tombstone from being a readable record."""
        conversation_id, _ = await _seed(store, 2)
        await store.record_turn(conversation_id, episode_id=_EPISODE, occurred_at=_NOW)

        assert await store.stamp_deleted(conversation_id) is True

        assert await store.get(conversation_id) is None
        assert await store.recent() == []
        assert (await store.export()).conversations == ()

        assert await store.stamped_conversation_ids() == [conversation_id], (
            "the sweep must still be able to find the tombstone it has to finish"
        )

    async def test_writing_to_a_stamped_conversation_is_refused(
        self, store: ConversationStore
    ) -> None:
        """§8: the stamp is what stops a racing capture slipping a turn in behind it."""
        conversation_id, _ = await _seed(store, 1)
        await store.stamp_deleted(conversation_id)

        assert (
            await store.record_turn(conversation_id, episode_id=_EPISODE, occurred_at=_NOW) is None
        )
        with pytest.raises(ConversationStoreError):
            await store.mark_active(conversation_id)

    async def test_stamping_reports_whether_it_acted_and_never_creates(
        self, store: ConversationStore
    ) -> None:
        """§8: the protocol is re-runnable, so a repeat is a no-op rather than an error."""
        conversation_id, _ = await _seed(store, 1)

        assert await store.stamp_deleted(conversation_id) is True
        assert await store.stamp_deleted(conversation_id) is False
        assert await store.stamp_deleted("nobody") is False
        assert await store.recent() == [], "refusing to stamp an unknown id creates nothing"

    async def test_a_tombstone_survives_its_grace_and_is_dropped_after_it(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§8: the grace keeps the record naming a pending intent alive past the deletion."""
        clock = MovableClock()
        store = _build(factory, now=clock, tombstone_grace=_GRACE)
        conversation_id, _ = await _seed(store, 2)
        await store.stamp_deleted(conversation_id)

        assert await store.drop_if_eligible(conversation_id) is False, "still inside the grace"
        assert await store.stamped_conversation_ids() == [conversation_id], (
            "the record naming the pending deletion is still there to be found"
        )

        clock.advance(_GRACE)

        assert await store.drop_if_eligible(conversation_id) is True

    async def test_a_reclaim_is_idempotent_and_a_late_capture_is_refused(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§8: the residue this ADR accepts, pinned rather than rediscovered.

        Once the tombstone has been reclaimed, a capture that lands *after* it has
        nowhere to record itself: ``record_turn`` answers ``None`` and writes nothing,
        which the writer reads as the deletion verification failing (ADR-0283 §7:2).
        The reclaim itself can run any number of times.
        """
        clock = MovableClock()
        store = _build(factory, now=clock)
        conversation_id, _ = await _seed(store, 1)
        await store.stamp_deleted(conversation_id)
        clock.advance(_GRACE)

        assert await store.drop_if_eligible(conversation_id) is True
        assert await store.drop_if_eligible(conversation_id) is False, "a re-run is a no-op"

        assert (
            await store.record_turn(conversation_id, episode_id=_EPISODE, occurred_at=clock())
            is None
        )
        assert await store.get(conversation_id) is None, "and the late write created nothing"

    # --- enumerating the tombstones (ADR-0076) -------------------------------

    async def test_a_stamped_conversation_is_enumerable_and_an_unstamped_one_is_not(
        self, store: ConversationStore
    ) -> None:
        """ADR-0076 §4.1: the pair, so returning everything passes neither half.

        This is the read the whole ADR exists for. Without it a process that died
        between §8's stamp and its drop left a tombstone no later run could
        rediscover, so the deletion was never finished.
        """
        stamped, _ = await _seed(store, 1)
        live, _ = await _seed(store, 1)
        await store.stamp_deleted(stamped)

        assert await store.stamped_conversation_ids() == [stamped]
        assert live not in await store.stamped_conversation_ids()

    async def test_a_dropped_conversation_is_not_enumerated(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0076 §4.2: the trivially-true half, and what makes the walk terminate."""
        clock = MovableClock()
        store = _build(factory, now=clock)
        conversation_id, _ = await _seed(store, 1)
        await store.stamp_deleted(conversation_id)
        clock.advance(_GRACE)

        assert await store.drop_if_eligible(conversation_id) is True

        assert await store.stamped_conversation_ids() == []

    async def test_grace_is_not_a_filter_on_the_enumeration(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0076 §4.3: a conversation stamped a moment ago is still enumerated.

        §8's step 2 destroys a stamped conversation's episodes **whether or not**
        its grace has elapsed; only step 3 is conditional, and step 3 is
        ``drop_if_eligible``, which judges for itself under the exclusion. An
        implementation that pre-filtered on the grace here would hide exactly the
        tombstones whose episodes still have to be destroyed.
        """
        clock = MovableClock()
        store = _build(factory, now=clock, tombstone_grace=_GRACE)
        conversation_id, _ = await _seed(store, 1)
        await store.stamp_deleted(conversation_id)

        assert await store.stamped_conversation_ids() == [conversation_id]
        assert await store.drop_if_eligible(conversation_id) is False, "still inside the grace"

    async def test_a_crashed_deletion_is_rediscoverable_and_finishable(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0076 §4.4: the clause this ADR exists for.

        The interrupted §8 sequence: stamp, then *nothing* — no purge, no drop, as
        a process death between steps leaves it. A later run must be able to find
        the tombstone and finish the deletion once the grace has elapsed; which
        episodes it destroys is the channel's to answer (ADR-0283 §7:3), not this
        store's.
        """
        clock = MovableClock()
        store = _build(factory, now=clock, tombstone_grace=_GRACE)
        conversation_id, _ = await _seed(store, 3)
        await store.stamp_deleted(conversation_id)

        assert await store.stamped_conversation_ids() == [conversation_id]

        clock.advance(_GRACE)

        assert await store.drop_if_eligible(conversation_id) is True
        assert await store.stamped_conversation_ids() == []

    async def test_the_stamped_walk_reaches_every_batch(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0076 §4.5: more tombstones than one batch, drained, each seen once."""
        store = _build(factory, purge_batch=2)
        ids = await _stamp_many(store, 7)

        walked = await _walk_stamped(store, page=2)

        assert walked == ids, "the walk must visit every tombstone exactly once, id ascending"

    async def test_the_stamped_walk_survives_its_own_drops(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0076 §4.6: the clause the lexical cursor exists for.

        The ordinary sweep sequence drops the rows it is walking, so by the time it
        asks for the next batch the id it carries names nothing. An implementation
        resolving the cursor by looking the row up passes every other clause here
        and stalls after its first page in ordinary use — exactly when the sweep is
        working correctly.
        """
        clock = MovableClock()
        store = _build(factory, now=clock, tombstone_grace=_GRACE, purge_batch=2)
        ids = await _stamp_many(store, 7)
        clock.advance(_GRACE)

        seen: list[str] = []
        cursor: str | None = None
        while True:
            batch = await store.stamped_conversation_ids(limit=2, after_id=cursor)
            if not batch:
                break
            seen.extend(batch)
            for conversation_id in batch:
                assert await store.drop_if_eligible(conversation_id) is True
            cursor = batch[-1]  # this row is now gone

        assert seen == ids, "a cursor placed by row lookup would stall after the first page"

    async def test_a_row_dropped_by_another_sweeper_still_positions_the_walk(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0076 §4.6, from outside: someone else drops the cursor row.

        Same case, arriving from a second caller rather than from this walk's own
        drops — which is the one the start-up sweep actually meets.
        """
        clock = MovableClock()
        store = _build(factory, now=clock, tombstone_grace=_GRACE, purge_batch=2)
        ids = await _stamp_many(store, 5)
        clock.advance(_GRACE)

        first = await store.stamped_conversation_ids(limit=2)
        assert first == ids[:2]
        # A *second* sweeper finishes the conversation this walk is about to page
        # from, so the cursor names no row by the time it is used.
        assert await store.drop_if_eligible(first[-1]) is True

        rest = await _walk_stamped_from(store, cursor=first[-1], page=2)

        assert rest == ids[2:], "the walk must reach the remaining tombstones and terminate"

    async def test_the_enumeration_is_id_ascending_and_bounded_by_the_configured_batch(
        self, store: ConversationStore, purge_default: int
    ) -> None:
        """ADR-0076 §4.7: the order, and the default — 100, the purge walk's figure.

        Exercised with more than a batch of tombstones so the figure is really
        asserted: a suite testing only small explicit values never reaches either
        (ADR-0073 §8), and an unasserted default is two stores answering the same
        sweep differently.
        """
        ids = await _stamp_many(store, purge_default + 2)

        page = await store.stamped_conversation_ids()

        assert len(page) == purge_default
        assert page == ids[:purge_default], "id ascending, and the batch is the configured one"

    async def test_the_stamped_enumerations_paging_posture(self, store: ConversationStore) -> None:
        """ADR-0076 §4.8: out of range refused, ``limit=0`` empty, an absent cursor placed.

        The last half is the negative of the lexical-cursor clause: ``after_id``
        names a *position in the id space*, so an id naming no row is a perfectly
        good cursor rather than an error — which is what keeps a resumed walk
        working after its rows have been dropped.
        """
        ids = await _stamp_many(store, 2)

        for bad in (-1, 2**63, 2**64):
            with pytest.raises(ValueError, match="must be an int"):
                await store.stamped_conversation_ids(limit=bad)
        with pytest.raises(ValueError, match="must be an int"):
            await store.stamped_conversation_ids(limit=cast("int", 1.5))
        assert await store.stamped_conversation_ids(limit=0) == []
        assert await store.stamped_conversation_ids(after_id="") == ids, (
            "a cursor before every id positions the walk at the beginning"
        )
        assert await store.stamped_conversation_ids(after_id=ids[-1] + "￿") == [], (
            "a cursor naming no row positions the walk rather than raising"
        )

    async def test_the_enumeration_is_not_a_way_around_the_front_door(
        self, store: ConversationStore
    ) -> None:
        """ADR-0076 §4.9: every other read still refuses the conversation it names.

        Asserted on the *same* conversation while it is enumerable here, because
        that pair is the whole of what bounds this method: the return shape and the
        reads that still say nothing.
        """
        conversation_id, _ = await _seed(store, 1)
        await store.record_turn(conversation_id, episode_id=_EPISODE, occurred_at=_NOW)
        await store.stamp_deleted(conversation_id)

        assert await store.stamped_conversation_ids() == [conversation_id]

        assert await store.get(conversation_id) is None
        assert await store.recent() == []
        assert (await store.export()).conversations == ()

    async def test_an_unknown_id_raises_the_narrow_subclass(self, store: ConversationStore) -> None:
        """ADR-0076 §4.10, first half: every method that refuses an unknown id.

        The sweep's whole use for the subclass is telling *someone else already
        finished this one* from *stop*, so an implementation that raised the base
        class here would leave a start-up sweep unable to carry on past a
        conversation another sweeper had just dropped.
        """
        for call in (store.mark_active("nobody"),):
            with pytest.raises(UnknownConversationError):
                await call

    async def test_a_store_fault_raises_the_base_class_and_not_the_subclass(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0076 §4.10, second half: a subclass raised for everything buys less than nothing.

        A non-conforming clock reading is a genuine store fault every
        implementation reaches (ADR-0026 §7), and it must arrive as the base class:
        a sweep that treated it as "already done" would silently skip the
        conversations after it and report success.
        """
        store = _build(factory, now=lambda: datetime(2026, 6, 1))  # noqa: DTZ001 — the fault

        with pytest.raises(ConversationStoreError) as raised:
            await store.start(score=OWNERS_STAMPS)

        assert not isinstance(raised.value, UnknownConversationError), (
            "a store fault is not 'this conversation is already gone', and a sweep "
            "that read it as one would abandon the rest of its work quietly"
        )

    # --- retention reclaim ---------------------------------------------------

    async def test_an_idle_conversation_is_reclaimed_only_once_past_the_horizon(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§7: eligibility is activity against the horizon in force when reclaim runs."""
        clock = MovableClock()
        store = _build(factory, now=clock, retention=_RETENTION)
        conversation = await store.start(score=OWNERS_STAMPS)

        clock.advance(_RETENTION - _MINUTE)
        assert await store.drop_if_eligible(conversation.id) is False

        clock.advance(_MINUTE)
        assert await store.drop_if_eligible(conversation.id) is True
        assert await store.get(conversation.id) is None

    async def test_the_default_retention_horizon_is_finite(
        self, defaults: tuple[ConversationStore, MovableClock]
    ) -> None:
        """§7: an unset horizon is finite, never unbounded retention.

        The pair with the explicit-``None`` case below is what catches an
        implementation that inherited a nullable duration's ``None`` default and so
        ships unbounded retention while passing every other clause.
        """
        store, clock = defaults
        conversation = await store.start(score=OWNERS_STAMPS)

        clock.advance(3650 * _DAY)

        assert await store.drop_if_eligible(conversation.id) is True, (
            "a store whose default horizon were unset would refuse this forever"
        )

    async def test_the_default_tombstone_grace_is_positive_and_finite(
        self, defaults: tuple[ConversationStore, MovableClock]
    ) -> None:
        """§8: unset stamps a positive finite grace — the two failures, both closed.

        Zero would drop the record immediately, which is the orphaned late write the
        tombstone exists to catch; unbounded would keep every deleted
        conversation's record forever.
        """
        store, clock = defaults
        conversation = await store.start(score=OWNERS_STAMPS)
        await store.stamp_deleted(conversation.id)

        assert await store.drop_if_eligible(conversation.id) is False, "the grace is positive"

        clock.advance(3650 * _DAY)

        assert await store.drop_if_eligible(conversation.id) is True, "the grace is finite"

    async def test_activity_within_the_horizon_defeats_a_reclaim(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§9.4: the boundary, in the direction where the continuation wins."""
        clock = MovableClock()
        store = _build(factory, now=clock, retention=_RETENTION)
        conversation = await store.start(score=OWNERS_STAMPS)
        clock.advance(_RETENTION)

        await store.mark_active(conversation.id)

        assert await store.drop_if_eligible(conversation.id) is False, (
            "eligibility is re-checked under the exclusion, so a continuation that "
            "landed first makes the conversation ineligible and the reclaim skips it"
        )
        assert await store.get(conversation.id) is not None

    async def test_a_reclaim_that_lands_first_refuses_the_continuation_behind_it(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§9.4: the boundary, in the direction where the reclaim wins."""
        clock = MovableClock()
        store = _build(factory, now=clock, retention=_RETENTION)
        conversation = await store.start(score=OWNERS_STAMPS)
        clock.advance(_RETENTION)

        assert await store.drop_if_eligible(conversation.id) is True

        with pytest.raises(ConversationStoreError):
            await store.mark_active(conversation.id)

    async def test_a_reclaim_racing_a_continuation_resolves_one_way_or_the_other(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§9.4: issued together, the two never half-happen.

        A reclaim whose eligibility is decided outside the exclusion passes a
        single-threaded test and destroys a conversation the user just returned to,
        so the assertion is on the *conjunction*: dropped implies gone and the mark
        refused; not dropped implies the mark landed and the record stands.
        """
        clock = MovableClock()
        store = _build(factory, now=clock, retention=_RETENTION)
        conversation = await store.start(score=OWNERS_STAMPS)
        clock.advance(_RETENTION)

        dropped, marked = await asyncio.gather(
            store.drop_if_eligible(conversation.id),
            store.mark_active(conversation.id),
            return_exceptions=True,
        )

        surviving = await store.get(conversation.id)
        if dropped is True:
            assert isinstance(marked, ConversationStoreError), _INTERLEAVED
            assert surviving is None, _INTERLEAVED
        else:
            assert dropped is False
            assert not isinstance(marked, BaseException), marked
            assert surviving is not None, _INTERLEAVED
            assert surviving.last_active_at == clock(), _INTERLEAVED

    async def test_reclaim_is_switched_off_when_retention_is_unset(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§7: "keep the episodes forever" is not a setting under which records vanish."""
        clock = MovableClock()
        store = _build(factory, now=clock, retention=None)
        conversation = await store.start(score=OWNERS_STAMPS)

        clock.advance(1000 * _DAY)

        assert await store.drop_if_eligible(conversation.id) is False, (
            "with no duration there is no horizon to compare against, so the "
            "comparison is switched off rather than read as 'everything is past it'"
        )
        assert await store.get(conversation.id) is not None

    async def test_a_deletion_is_reclaimed_even_when_retention_is_unset(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§7: under ``None``, deletion is the only thing that removes a conversation."""
        clock = MovableClock()
        store = _build(factory, now=clock, retention=None)
        conversation = await store.start(score=OWNERS_STAMPS)
        await store.stamp_deleted(conversation.id)

        clock.advance(_GRACE)

        assert await store.drop_if_eligible(conversation.id) is True

    # --- export --------------------------------------------------------------

    async def test_export_carries_the_conversations_in_order_and_no_history(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§9, ADR-0283 §4:3: the store's own snapshot, ordered as its reads are.

        The conversations and nothing else: a recorded episode leaves no trace in the
        document beyond the conversation's own ``last_turn_at``.
        """
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["first", "second"]))
        first = await store.start(score=OWNERS_STAMPS)
        await store.record_turn(first.id, episode_id=_EPISODE, occurred_at=_NOW + _MINUTE)
        clock.advance(_HOUR)
        second = await store.start(score=OWNERS_STAMPS)

        exported = await store.export()

        assert [one.id for one in exported.conversations] == [second.id, first.id]
        assert exported.conversations[1].last_turn_at == _NOW + _MINUTE
        assert exported.schema_version == 12
        assert set(exported.model_dump()) == {
            "schema_version",
            "exported_at",
            "conversations",
            "messages",
            "vouches",
        }
        assert exported.messages == ()

    async def test_export_omits_a_stamped_conversation(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§9: a stamped conversation is deleted as far as every read is concerned."""
        store = _build(factory, new_id=ScriptedIds(["kept", "stamped"]))
        kept, _ = await _seed(store, 1)
        stamped, _ = await _seed(store, 1)
        await store.stamp_deleted(stamped)

        exported = await store.export()

        assert [one.id for one in exported.conversations] == [kept]

    async def test_export_carries_an_empty_conversation(self, store: ConversationStore) -> None:
        """A conversation with no turns is state the user holds; it exports as itself."""
        conversation = await store.start(score=OWNERS_STAMPS)

        exported = await store.export()

        assert [one.id for one in exported.conversations] == [conversation.id]
        assert exported.conversations[0].last_turn_at is None

    # --- the chat space: the transcript (ADR-0293 §4, §5) --------------------

    async def test_a_started_conversation_is_empty_and_on_my_devices(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§2:1, §3:1: starting creates an empty conversation shown on "my devices"."""
        store = _build(factory, new_id=ScriptedIds(["c-1"]))
        await store.set_my_devices([_WATCH, _PHONE])

        started = await store.start(score=OWNERS_STAMPS)

        page = await store.transcript(started.id)
        assert page is not None
        assert page.entries == ()
        assert await store.conversation_devices(started.id) == (_PHONE, _WATCH)
        changes = await _all_changes(store)
        assert changes[-1] == ConversationStartedChange(
            seq=changes[-1].seq, conversation_id="c-1", devices=(_PHONE, _WATCH)
        )

    async def test_a_message_is_recorded_at_the_next_position_and_answers_received(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§4:4, §5:2: the send answers with the position; the entry is exactly it."""
        clock = MovableClock()
        store = _build(factory, now=clock)
        conversation = await _chat(store)
        clock.advance(_MINUTE)

        first = await store.append_message(
            conversation, _said("book the campsite", message_id="m-1")
        )
        second = await store.append_message(conversation, _answered("Which weekend?", replies_to=1))

        assert (first.outcome, first.position) == (SendOutcome.RECORDED, 1)
        assert (second.outcome, second.position) == (SendOutcome.RECORDED, 2)
        page = await store.transcript(conversation)
        assert page is not None
        assert page.entries == (
            TranscriptMessage(
                conversation_id=conversation,
                position=1,
                written_at=_NOW + _MINUTE,
                author=MessageAuthor.USER,
                text="book the campsite",
                device_id="phone",
                message_id="m-1",
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            TranscriptMessage(
                conversation_id=conversation,
                position=2,
                written_at=_NOW + _MINUTE,
                author=MessageAuthor.ASSISTANT,
                text="Which weekend?",
                replies_to=1,
                # ADR-0390 §5:5: a reply is narrowed to the privacy of the message it
                # replies to under its own speaker (ruling A1): the owner's stamp at the
                # owner's privacy is the one it holds already, so its score is as handed.
                score=OWNERS_STAMPS,
            ),
        )
        assert converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE) == OWNERS_STAMPS

    async def test_a_repeated_send_is_the_same_message(self, store: ConversationStore) -> None:
        """§4:2: the same device and id is one entry and one change, at one position."""
        conversation = await _chat(store)
        first = await store.append_message(conversation, _said("hello", message_id="m-1"))
        before = await store.changes(after=0)

        again = await store.append_message(conversation, _said("hello again", message_id="m-1"))

        assert (again.outcome, again.position) == (SendOutcome.REPEATED, first.position)
        page = await store.transcript(conversation)
        assert page is not None
        assert [one.position for one in page.entries] == [1]
        assert (await store.changes(after=before.next_after)).changes == ()

    async def test_a_message_keeps_the_device_it_came_through_on_every_read(
        self, store: ConversationStore
    ) -> None:
        """ADR-0378 §4:2, §8:2: the device a message came through is recorded and read back.

        Beside the device it is written from, on the transcript, the change stream, a
        device's changes, the messages waiting and the export; one written without it
        came through the device it is written from.
        """
        conversation = await _chat(store)
        named = NewMessage(
            author=MessageAuthor.USER,
            text="through the gateway",
            device_id="phone",
            message_id="m-1",
            came_through="gateway",
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        await store.append_message(conversation, named)
        await store.append_message(conversation, _said("from itself", message_id="m-2"))

        page = await store.transcript(conversation)
        assert page is not None
        written = [one for one in page.entries if isinstance(one, TranscriptMessage)]
        assert [(one.device_id, one.came_through) for one in written] == [
            ("phone", "gateway"),
            ("phone", "phone"),
        ]
        added = [one.message for one in await _all_changes(store) if one.kind == "message_added"]
        assert [one.came_through for one in added] == ["gateway", "phone"]
        seen = [
            one.change.message
            for one in await _entries_seen_by(store, "phone")
            if isinstance(one.change, MessageAddedChange)
        ]
        assert [one.came_through for one in seen] == ["gateway", "phone"]
        waiting = await store.untaken_messages(conversation)
        assert [one.came_through for one in waiting] == ["gateway", "phone"]
        exported = await store.export()
        assert [one.came_through for one in exported.messages] == ["gateway", "phone"]

    async def test_an_assistants_message_comes_through_no_device(
        self, store: ConversationStore
    ) -> None:
        """ADR-0378 §4:2: only a user's message records a device it came through."""
        conversation = await _chat(store)
        await store.append_message(conversation, _answered("Hello."))

        page = await store.transcript(conversation)
        assert page is not None
        (entry,) = page.entries
        assert isinstance(entry, TranscriptMessage)
        assert entry.came_through is None

    async def test_a_late_repeat_of_a_deleted_message_does_not_come_back(
        self, store: ConversationStore
    ) -> None:
        """§4:3, §5:12: the marker keeps the id, so the repeat is still recognised."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("oops", message_id="m-1"))
        assert await store.delete_message(conversation, 1) is True

        again = await store.append_message(conversation, _said("oops", message_id="m-1"))

        assert (again.outcome, again.position) == (SendOutcome.REPEATED, 1)
        page = await store.transcript(conversation)
        assert page is not None
        assert page.entries == (DeletedMessage(conversation_id=conversation, position=1),)

    async def test_one_id_from_two_devices_is_two_messages(self, store: ConversationStore) -> None:
        """§4:1: a message id is unique per device, not across devices."""
        await store.set_my_devices([_PHONE, _LAPTOP])
        conversation = (await store.start(score=OWNERS_STAMPS)).id

        one = await store.append_message(conversation, _said("a", message_id="m-1"))
        other = await store.append_message(
            conversation, _said("b", message_id="m-1", device="laptop")
        )

        assert (one.position, other.position) == (1, 2)
        assert other.outcome is SendOutcome.RECORDED

    async def test_only_a_conversations_writing_devices_write_in_it(
        self, store: ConversationStore
    ) -> None:
        """§7:2, §3:5: a device outside the set, or one that only reads, writes nothing."""
        conversation = await _chat(store)
        before = await store.changes(after=0)

        stranger = await store.append_message(
            conversation, _said("hi", message_id="m-1", device="laptop")
        )
        reader = await store.append_message(
            conversation, _said("hi", message_id="m-2", device="watch")
        )

        assert (stranger.outcome, stranger.position) == (SendOutcome.NOT_AN_END, None)
        assert (reader.outcome, reader.position) == (SendOutcome.NOT_AN_END, None)
        page = await store.transcript(conversation)
        assert page is not None
        assert page.entries == ()
        assert (await store.changes(after=before.next_after)).changes == ()

    async def test_a_reply_names_an_earlier_message_deleted_or_not(
        self, store: ConversationStore
    ) -> None:
        """§4:5, §5:8: a reply to a deleted message is recorded; one to none is refused."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("first", message_id="m-1"))
        assert await store.delete_message(conversation, 1) is True

        to_deleted = await store.append_message(
            conversation, _said("about that", message_id="m-2", replies_to=1)
        )
        to_nothing = await store.append_message(conversation, _answered("?", replies_to=3))

        assert (to_deleted.outcome, to_deleted.position) == (SendOutcome.RECORDED, 2)
        assert (to_nothing.outcome, to_nothing.position) == (SendOutcome.NO_SUCH_REPLY, None)
        page = await store.transcript(conversation)
        assert page is not None
        assert [one.position for one in page.entries] == [1, 2]

    async def test_a_cut_off_answer_is_recorded_as_one(self, store: ConversationStore) -> None:
        """§6:16: what was sent is recorded, marked cut off."""
        conversation = await _chat(store)

        await store.append_message(conversation, _answered("Looking into", cut_off=True))

        page = await store.transcript(conversation)
        assert page is not None
        (entry,) = page.entries
        assert isinstance(entry, TranscriptMessage)
        assert entry.cut_off is True

    async def test_deleting_a_message_leaves_its_marker_and_its_reply(
        self, store: ConversationStore
    ) -> None:
        """§5:8, §5:12: the message alone goes; its reply stays naming it; no reuse."""
        conversation = await _chat(store)
        await store.append_message(conversation, _answered("Pinecrest it is"))
        await store.append_message(
            conversation, _said("no, the other one", message_id="m-1", replies_to=1)
        )

        assert await store.delete_message(conversation, 1) is True
        assert await store.delete_message(conversation, 1) is False
        assert await store.delete_message(conversation, 9) is False
        later = await store.append_message(conversation, _answered("Sorry."))

        assert later.position == 3
        page = await store.transcript(conversation)
        assert page is not None
        assert page.entries[0] == DeletedMessage(conversation_id=conversation, position=1)
        reply = page.entries[1]
        assert isinstance(reply, TranscriptMessage)
        assert reply.replies_to == 1

    async def test_a_deleted_messages_text_leaves_the_change_stream(
        self, store: ConversationStore
    ) -> None:
        """§5:10, §5:12: the addition goes from the stream and a deletion is recorded."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("my PIN is 1234", message_id="m-1"))

        await store.delete_message(conversation, 1)

        changes = await _all_changes(store)
        assert not any(isinstance(one, MessageAddedChange) for one in changes)
        assert isinstance(changes[-1], MessageDeletedChange)
        assert changes[-1].marker == DeletedMessage(conversation_id=conversation, position=1)
        assert "1234" not in repr(changes)

    async def test_the_transcript_acts_refuse_an_unknown_or_stamped_conversation(
        self, store: ConversationStore
    ) -> None:
        """§2:2: a message never creates a conversation; a deleted one takes none."""
        stamped = await _chat(store)
        assert await store.stamp_deleted(stamped) is True

        for conversation_id in ("nobody", stamped):
            with pytest.raises(UnknownConversationError):
                await store.append_message(conversation_id, _said("hi", message_id="m-1"))
            with pytest.raises(UnknownConversationError):
                await store.delete_message(conversation_id, 1)
            with pytest.raises(UnknownConversationError):
                await store.set_conversation_devices(conversation_id, [_PHONE])
            with pytest.raises(UnknownConversationError):
                await store.take_in(conversation_id, positions=[1], activation_id="a-1")
            assert await store.transcript(conversation_id) is None
            assert await store.conversation_devices(conversation_id) is None
            assert await store.untaken_messages(conversation_id) == ()
            assert await store.taken_in(conversation_id, positions=[1]) == {}

    async def test_a_message_over_the_size_bound_cannot_be_sent(self) -> None:
        """§4:7: refused with the error on the send, so nothing reaches a store."""
        with pytest.raises(ValidationError):
            _said("x" * (TRANSCRIPT_MESSAGE_MAX_CHARS + 1), message_id="m-1")

    async def test_the_snapshot_is_the_recent_messages_and_older_ones_load_by_range(
        self, store: ConversationStore
    ) -> None:
        """§5:13: the last ``limit`` entries, then those before a position."""
        conversation = await _chat(store)
        for index in range(1, 6):
            await store.append_message(conversation, _said(f"m{index}", message_id=f"m-{index}"))
        await store.delete_message(conversation, 4)

        snapshot = await store.transcript(conversation, limit=3)
        older = await store.transcript(conversation, before=3, limit=10)
        nothing = await store.transcript(conversation, limit=0)
        # A limit above the count but below twice it, and the default: every entry.
        wider = await store.transcript(conversation, limit=6)
        default = await store.transcript(conversation)
        assert wider is not None
        assert default is not None
        assert [one.position for one in wider.entries] == [1, 2, 3, 4, 5]
        assert default == wider

        assert snapshot is not None
        assert older is not None
        assert nothing is not None
        assert [one.position for one in snapshot.entries] == [3, 4, 5]
        assert isinstance(snapshot.entries[1], DeletedMessage)
        assert [one.position for one in older.entries] == [1, 2]
        assert nothing.entries == ()
        assert snapshot.as_of == (await store.changes(after=0)).next_after

    async def test_the_transcript_reads_refuse_a_malformed_page(
        self, store: ConversationStore
    ) -> None:
        """ADR-0073 §2's posture on the new reads, before any I/O."""
        conversation = await _chat(store)
        for bad in (0, -1, 1.5, True, 2**63):
            with pytest.raises(ValueError, match="before"):
                await store.transcript(conversation, before=bad)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="position"):
                await store.delete_message(conversation, bad)  # type: ignore[arg-type]
        for bad in (-1, 1.5, True, 2**63):
            with pytest.raises(ValueError, match="limit"):
                await store.transcript(conversation, limit=bad)  # type: ignore[arg-type]

    # --- the chat space: the change stream (ADR-0293 §5:10, §5:11) ---------------

    async def test_every_change_is_numbered_across_the_chat_space(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§5:10: one counter, increasing, over every kind of change."""
        store = _build(factory, new_id=ScriptedIds(["c-1", "c-2"]))
        await store.set_my_devices([_PHONE])
        first = (await store.start(score=OWNERS_STAMPS)).id
        second = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(first, _said("a", message_id="m-1"))
        await store.append_message(second, _said("b", message_id="m-1"))
        await store.set_conversation_devices(second, [_PHONE, _WATCH])
        await store.delete_message(first, 1)
        await store.stamp_deleted(second)

        changes = await _all_changes(store)

        seqs = [one.seq for one in changes]
        assert seqs == sorted(seqs)
        assert len(set(seqs)) == len(seqs)
        assert [type(one) for one in changes] == [
            DevicesChangedChange,
            ConversationStartedChange,
            MessageDeletedChange,
            ConversationDeletedChange,
        ]
        assert changes[0].conversation_id is None
        assert (changes[2].conversation_id, changes[3].conversation_id) == (first, second)

    async def test_catching_up_is_every_change_after_the_cursor(
        self, store: ConversationStore
    ) -> None:
        """§5:11: one request after a cursor, paged, never repeating a change."""
        conversation = await _chat(store)
        middle = await store.changes(after=0)
        for index in range(5):
            await store.append_message(conversation, _said(str(index), message_id=f"m-{index}"))

        first = await store.changes(after=middle.next_after, limit=2)
        rest = await store.changes(after=first.next_after)
        done = await store.changes(after=rest.next_after)

        added = [*first.changes, *rest.changes]
        assert len(first.changes) == 2
        assert [one.message.position for one in added if isinstance(one, MessageAddedChange)] == [
            1,
            2,
            3,
            4,
            5,
        ]
        assert done.changes == ()
        assert done.next_after == rest.next_after

    async def test_a_restricted_read_carries_its_conversations_and_my_devices(
        self, store: ConversationStore
    ) -> None:
        """§5:11: a reader of some conversations sees theirs and "my devices", and moves on."""
        await store.set_my_devices([_PHONE])
        mine = (await store.start(score=OWNERS_STAMPS)).id
        other = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(other, _said("not yours", message_id="m-1"))
        await store.set_my_devices([_PHONE, _WATCH])
        await store.append_message(mine, _said("yours", message_id="m-1"))
        await store.append_message(other, _said("not yours either", message_id="m-2"))

        page = await store.changes(after=0, conversation_ids=[mine])

        assert all(one.conversation_id in {mine, None} for one in page.changes)
        assert [type(one) for one in page.changes] == [
            DevicesChangedChange,
            ConversationStartedChange,
            DevicesChangedChange,
            MessageAddedChange,
        ]
        everything = await store.changes(after=0)
        assert page.next_after == everything.next_after

    async def test_a_cursor_past_the_stream_is_answered_with_where_the_stream_is(
        self, store: ConversationStore
    ) -> None:
        """A store started afresh answers a cursor beyond it with a lower one."""
        await _chat(store)
        head = (await store.changes(after=0)).next_after

        beyond = await store.changes(after=head + 100)

        assert beyond.changes == ()
        assert beyond.next_after == head

    async def test_the_change_stream_refuses_a_malformed_read(
        self, store: ConversationStore
    ) -> None:
        """ADR-0073 §2's posture, and a bare ``str`` is not a list of ids."""
        for bad in (-1, 1.5, True, 2**63):
            with pytest.raises(ValueError, match="after"):
                await store.changes(after=bad)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="limit"):
                await store.changes(after=0, limit=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="conversation_ids"):
            await store.changes(after=0, conversation_ids="c-1")
        with pytest.raises(ValueError, match="conversation_ids"):
            await store.changes(after=0, conversation_ids=[1])  # type: ignore[list-item]
        with pytest.raises(ValueError, match="conversation_ids"):
            await store.changes(after=0, conversation_ids=["c"] * 1001)
        assert (await store.changes(after=7, limit=0)).next_after == 7

    async def test_deleting_a_conversation_deletes_its_transcript_and_says_so(
        self, store: ConversationStore
    ) -> None:
        """§2:3: the transcript goes; the stream keeps only the deletion."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("forget me", message_id="m-1"))

        assert await store.stamp_deleted(conversation) is True

        assert await store.transcript(conversation) is None
        mine = (await store.changes(after=0, conversation_ids=[conversation])).changes
        assert [type(one) for one in mine if one.conversation_id == conversation] == [
            ConversationDeletedChange
        ]
        assert (await store.export()).messages == ()

    async def test_dropping_a_stamped_conversation_keeps_the_news_of_its_deletion(
        self, factory: ConversationStoreFactory
    ) -> None:
        """A device catching up after the grace still learns the conversation went."""
        clock = MovableClock()
        store = _build(factory, now=clock)
        conversation = await _chat(store)
        await store.stamp_deleted(conversation)
        clock.advance(_GRACE)

        assert await store.drop_if_eligible(conversation) is True

        kinds = [
            type(one) for one in await _all_changes(store) if one.conversation_id == conversation
        ]
        assert kinds == [ConversationDeletedChange]

    async def test_reclaim_never_drops_a_conversation_that_holds_a_message(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§5:4: a transcript is kept until the user deletes it; a marker is no message."""
        clock = MovableClock()
        store = _build(factory, now=clock)
        holding = await _chat(store)
        emptied = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(holding, _said("keep", message_id="m-1"))
        await store.append_message(emptied, _said("gone", message_id="m-1"))
        await store.delete_message(emptied, 1)
        clock.advance(_RETENTION)

        assert await store.drop_if_eligible(holding) is False
        assert await store.drop_if_eligible(emptied) is True

        assert await store.get(holding) is not None
        changes = await _all_changes(store)
        assert [type(one) for one in changes if one.conversation_id == emptied] == [
            ConversationDeletedChange
        ]

    # --- the chat space: devices (ADR-0293 §3) ------------------------------------

    async def test_my_devices_is_one_set_and_changing_it_is_recorded(
        self, store: ConversationStore
    ) -> None:
        """§3:1: set whole, read back in one order, recorded only where it changes."""
        assert await store.my_devices() == ()

        assert await store.set_my_devices([_WATCH, _PHONE]) is True
        assert await store.set_my_devices([_PHONE, _WATCH]) is False

        assert await store.my_devices() == (_PHONE, _WATCH)
        changes = await _all_changes(store)
        assert changes == [DevicesChangedChange(seq=changes[0].seq, devices=(_PHONE, _WATCH))]

    async def test_a_conversations_devices_differ_from_my_devices_and_from_each_other(
        self, store: ConversationStore
    ) -> None:
        """§3:1, §3:3: a new conversation starts on "my devices"; each changes alone."""
        earlier = await _chat(store)
        assert await store.set_conversation_devices(earlier, [_PHONE]) is True
        assert await store.set_conversation_devices(earlier, [_PHONE]) is False
        await store.set_my_devices([_LAPTOP])
        later = (await store.start(score=OWNERS_STAMPS)).id

        assert await store.conversation_devices(earlier) == (_PHONE,)
        assert await store.conversation_devices(later) == (_LAPTOP,)
        assert await store.my_devices() == (_LAPTOP,)
        refused = await store.append_message(
            earlier, _said("hi", message_id="m-1", device="laptop")
        )
        assert refused.outcome is SendOutcome.NOT_AN_END

    async def test_a_set_of_devices_is_refused_where_it_is_malformed(
        self, store: ConversationStore
    ) -> None:
        """One device named twice, a ``str``, or something that is not a device."""
        conversation = await _chat(store)
        twice = [_PHONE, ChatDevice(device_id="phone", access=DeviceAccess.READ)]
        for bad in (twice, "phone", ["phone"]):
            with pytest.raises(ValueError, match="devices"):
                await store.set_my_devices(bad)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="devices"):
                await store.set_conversation_devices(conversation, bad)  # type: ignore[arg-type]

    # --- the chat space: the reader's bookkeeping (ADR-0293 §6) ------------------

    async def test_the_reader_takes_in_the_users_waiting_messages_once(
        self, store: ConversationStore
    ) -> None:
        """§6:3, §6:6, §6:9: untaken until marked; marked once, by the first activation."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        await store.append_message(conversation, _answered("noted"))
        await store.append_message(conversation, _said("two", message_id="m-2"))
        await store.append_message(conversation, _said("three", message_id="m-3"))
        await store.delete_message(conversation, 4)

        waiting = await store.untaken_messages(conversation)
        marked = await store.take_in(conversation, positions=[1, 2, 3, 4, 3], activation_id="a-1")
        again = await store.take_in(conversation, positions=[1, 3], activation_id="a-2")

        assert [one.position for one in waiting] == [1, 3]
        assert marked == (1, 3)
        assert again == ()
        assert await store.untaken_messages(conversation) == ()
        assert await store.taken_in(conversation, positions=[1, 2, 3, 4]) == {1: "a-1", 3: "a-1"}

    async def test_the_reader_finds_every_conversation_still_awaiting_it(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§6:9: after a restart, the conversations with messages never taken in."""
        store = _build(factory, new_id=ScriptedIds(["c-b", "c-a", "c-c", "c-d"]))
        await store.set_my_devices([_PHONE])
        second = (await store.start(score=OWNERS_STAMPS)).id
        first = (await store.start(score=OWNERS_STAMPS)).id
        answered = (await store.start(score=OWNERS_STAMPS)).id
        stamped = (await store.start(score=OWNERS_STAMPS)).id
        for conversation in (first, second, stamped):
            await store.append_message(conversation, _said("hi", message_id="m-1"))
        await store.append_message(answered, _answered("unprompted"))
        await store.stamp_deleted(stamped)

        assert await store.conversations_awaiting() == [first, second]
        assert await store.conversations_awaiting(limit=1, after_id=first) == [second]
        await store.take_in(first, positions=[1], activation_id="a-1")
        assert await store.conversations_awaiting() == [second]

    async def test_the_bookkeeping_is_in_no_transcript_read_and_no_change(
        self, store: ConversationStore
    ) -> None:
        """§6:7: the conversation does not know whether the assistant has read it."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("hi", message_id="m-1"))
        before_page = await store.transcript(conversation)
        before_changes = await store.changes(after=0)

        await store.take_in(conversation, positions=[1], activation_id="a-1")

        assert await store.transcript(conversation) == before_page
        assert await store.changes(after=0) == before_changes

    async def test_the_bookkeeping_refuses_a_malformed_call(self, store: ConversationStore) -> None:
        """Positions are ints from 1, at most 1000; the activation a non-blank id."""
        conversation = await _chat(store)
        for bad in ("1", [0], [True], [1.5], [1] * 1001):
            with pytest.raises(ValueError, match="position"):
                await store.take_in(conversation, positions=bad, activation_id="a-1")  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="position"):
                await store.taken_in(conversation, positions=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="activation_id"):
            await store.take_in(conversation, positions=[1], activation_id=" ")
        for bad_limit in (-1, True):
            with pytest.raises(ValueError, match="limit"):
                await store.untaken_messages(conversation, limit=bad_limit)
            with pytest.raises(ValueError, match="limit"):
                await store.conversations_awaiting(limit=bad_limit)

    # --- the chat space: one device's view (ADR-0296 §3, §4) ----------------------

    async def test_a_device_sees_the_changes_of_the_conversations_it_reads(
        self, store: ConversationStore
    ) -> None:
        """§4:5: a reading end sees its conversation; a device that is no end does not."""
        await store.set_my_devices([_PHONE, _WATCH])
        shown = (await store.start(score=OWNERS_STAMPS)).id
        await store.set_my_devices([_LAPTOP])
        elsewhere = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(shown, _said("hi", message_id="m-1"))
        await store.append_message(elsewhere, _said("not here", message_id="m-1", device="laptop"))

        for device in ("phone", "watch"):
            seen = await _seen_by(store, device)
            assert {one.conversation_id for one in seen if one.conversation_id} == {shown}
            assert "message_added" in _kinds(seen)
        assert {one.conversation_id for one in await _seen_by(store, "laptop")} == {
            None,
            elsewhere,
        }
        assert await _seen_by(store, "stranger") == []

    async def test_a_device_sees_the_change_that_removed_it_and_nothing_after(
        self, store: ConversationStore
    ) -> None:
        """ADR-0296 §4:8: the removal reaches the removed device; later changes do not."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("deleted later", message_id="m-1"))
        await store.append_message(conversation, _said("kept", message_id="m-2"))
        await store.set_conversation_devices(conversation, [_PHONE])
        await store.append_message(conversation, _said("after", message_id="m-3"))
        await store.delete_message(conversation, 1)

        seen = await _seen_by(store, "watch")

        # The deletion took the first message's addition out of the stream (§5:10),
        # and it came after the watch was removed, so the watch sees neither.
        assert _kinds(seen) == [
            "devices_changed",
            "conversation_started",
            "message_added",
            "devices_changed",
        ]
        assert seen[2].message.position == 2
        assert seen[-1] == DevicesChangedChange(
            seq=seen[-1].seq, conversation_id=conversation, devices=(_PHONE,)
        )
        assert _kinds(await _seen_by(store, "phone"))[-4:] == [
            "message_added",
            "devices_changed",
            "message_added",
            "message_deleted",
        ]

    async def test_a_device_added_late_sees_from_the_change_that_added_it(
        self, store: ConversationStore
    ) -> None:
        """ADR-0296 §4:7: nothing from before it joined; the snapshot covers that."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("before", message_id="m-1"))
        await store.set_conversation_devices(conversation, [_PHONE, _WATCH, _LAPTOP])
        await store.append_message(conversation, _said("after", message_id="m-2"))

        seen = await _seen_by(store, "laptop")

        assert _kinds(seen) == ["devices_changed", "message_added"]
        assert seen[0].devices == (_LAPTOP, _PHONE, _WATCH)
        assert seen[1].message.position == 2

    async def test_whether_a_change_reaches_a_device_is_decided_as_of_that_change(
        self, store: ConversationStore
    ) -> None:
        """A later change of membership does not reach back over an earlier change."""
        conversation = await _chat(store)
        await store.set_conversation_devices(conversation, [_PHONE])
        await store.append_message(conversation, _said("while away", message_id="m-1"))
        await store.set_conversation_devices(conversation, [_PHONE, _WATCH])
        await store.append_message(conversation, _said("back", message_id="m-2"))

        seen = await _seen_by(store, "watch")

        added = [one.message.position for one in seen if isinstance(one, MessageAddedChange)]
        assert added == [2]
        assert _kinds(seen).count("devices_changed") == 3  # my devices, left, rejoined

    async def test_a_writing_end_alone_is_shown_its_membership_and_nothing_said(
        self, store: ConversationStore
    ) -> None:
        """§3:5: a device that only writes is not shown the conversation's messages."""
        await store.set_my_devices([_PHONE, _KEYBOARD])
        conversation = (await store.start(score=OWNERS_STAMPS)).id
        sent = await store.append_message(
            conversation, _said("typed", message_id="m-1", device="keyboard")
        )
        await store.append_message(conversation, _answered("read it"))

        seen = await _seen_by(store, "keyboard")

        assert sent.outcome is SendOutcome.RECORDED
        assert _kinds(seen) == ["devices_changed", "conversation_started"]
        assert await store.device_conversations("keyboard") == []

    async def test_a_change_to_my_devices_reaches_the_devices_in_either_set(
        self, store: ConversationStore
    ) -> None:
        """A device sees "my devices" change while it is in the set or as it leaves it."""
        await store.set_my_devices([_PHONE])
        await store.set_my_devices([_PHONE, _WATCH])
        await store.set_my_devices([_PHONE])
        await store.set_my_devices([_PHONE, _LAPTOP])

        assert [one.devices for one in await _seen_by(store, "watch")] == [
            (_PHONE, _WATCH),
            (_PHONE,),
        ]
        assert len(await _seen_by(store, "phone")) == 4
        assert len(await _seen_by(store, "laptop")) == 1

    async def test_a_deletion_reaches_the_devices_that_read_the_conversation(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§2:3, §4:8: deleted or reclaimed, a conversation's readers learn it went."""
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["stamped", "reclaimed"]))
        await store.set_my_devices([_PHONE, _WATCH, _KEYBOARD])
        stamped = (await store.start(score=OWNERS_STAMPS)).id
        reclaimed = (await store.start(score=OWNERS_STAMPS)).id
        await store.set_conversation_devices(stamped, [_PHONE])
        await store.set_my_devices([_LAPTOP])

        assert await store.stamp_deleted(stamped) is True
        clock.advance(_RETENTION)
        assert await store.drop_if_eligible(reclaimed) is True

        def deleted(seen: list[Any]) -> set[str]:
            return {one.conversation_id for one in seen if one.kind == "conversation_deleted"}

        # The watch read the stamped conversation before it was moved off it, and the
        # deletion cleared that removal from the stream, so it carries the news.
        assert deleted(await _seen_by(store, "phone")) == {stamped, reclaimed}
        assert deleted(await _seen_by(store, "watch")) == {stamped, reclaimed}
        assert deleted(await _seen_by(store, "keyboard")) == set()
        assert deleted(await _seen_by(store, "laptop")) == set()

    async def test_a_removed_device_catching_up_after_a_deletion_still_drops_it(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0296 §4:8: the deletion that clears a removal tells the removed device."""
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["stamped", "reclaimed"]))
        await store.set_my_devices([_PHONE, _WATCH])
        stamped = (await store.start(score=OWNERS_STAMPS)).id
        reclaimed = (await store.start(score=OWNERS_STAMPS)).id
        saved = (await store.device_changes("watch", after=0)).next_after
        for conversation in (stamped, reclaimed):
            await store.set_conversation_devices(conversation, [_PHONE])
        await store.set_conversation_devices(stamped, [_PHONE, _KEYBOARD])

        await store.stamp_deleted(stamped)
        clock.advance(_RETENTION)
        assert await store.drop_if_eligible(reclaimed) is True

        caught_up = await _seen_by(store, "watch", after=saved)
        assert {one.conversation_id for one in caught_up if one.kind == "conversation_deleted"} == {
            stamped,
            reclaimed,
        }
        assert not [
            one for one in await _seen_by(store, "keyboard") if one.kind == "conversation_deleted"
        ]

    async def test_a_deletion_reaches_readers_beyond_one_sets_bound(
        self, store: ConversationStore
    ) -> None:
        """Each set holds at most ``CHAT_DEVICES_MAX``; a history of readers does not."""
        conversation = await _chat(store)
        for index in range(CHAT_DEVICES_MAX + 3):
            reader = ChatDevice(device_id=f"reader-{index:03}", access=DeviceAccess.READ)
            await store.set_conversation_devices(conversation, [_PHONE, reader])

        await store.stamp_deleted(conversation)

        for device in ("watch", "reader-000", f"reader-{CHAT_DEVICES_MAX + 2:03}"):
            seen = await _seen_by(store, device)
            assert [one.kind for one in seen][-1] == "conversation_deleted"

    async def test_the_change_that_adds_a_reader_carries_the_conversation_as_of_it(
        self, store: ConversationStore
    ) -> None:
        """ADR-0298 §7:6-§7:7: the snapshot as of the adding change, and with it alone."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("deleted since", message_id="m-1"))
        await store.append_message(conversation, _said("kept", message_id="m-2"))
        await store.set_conversation_devices(conversation, [_PHONE, _WATCH, _LAPTOP])
        await store.append_message(conversation, _said("after", message_id="m-3"))
        await store.delete_message(conversation, 1)

        seen = await _entries_seen_by(store, "laptop")

        added, later, deletion = seen
        assert isinstance(added.change, DevicesChangedChange)
        snapshot = added.snapshot
        assert snapshot is not None
        assert all(one.conversation_id == conversation for one in snapshot)
        # Deleted since, so shown as its marker; recorded after, so not shown at all.
        assert snapshot[0] == DeletedMessage(conversation_id=conversation, position=1)
        assert [one.position for one in snapshot] == [1, 2]
        assert isinstance(snapshot[1], TranscriptMessage)
        assert snapshot[1].text == "kept"
        assert later.snapshot is None
        assert isinstance(later.change, MessageAddedChange)
        assert deletion.snapshot is None
        # The devices that already read it are given no snapshot by the same change.
        for device in ("phone", "watch"):
            entries = await _entries_seen_by(store, device)
            assert [one.snapshot for one in entries if one.seq == added.seq] == [None]

    async def test_a_start_gives_each_reading_end_an_empty_snapshot(
        self, store: ConversationStore
    ) -> None:
        """§7:6: a start makes its reading ends ends, and nothing was recorded before it."""
        await store.set_my_devices([_PHONE, _WATCH, _KEYBOARD])
        await store.start(score=OWNERS_STAMPS)

        for device in ("phone", "watch"):
            mine, started = await _entries_seen_by(store, device)
            assert mine.snapshot is None, "my devices belongs to no conversation"
            assert isinstance(started.change, ConversationStartedChange)
            assert started.snapshot is not None
            assert started.snapshot == ()
        writing = await _entries_seen_by(store, "keyboard")
        assert [one.snapshot for one in writing] == [None, None], "a writer is shown nothing"

    async def test_a_snapshot_is_given_where_reading_begins_and_nowhere_else(
        self, store: ConversationStore
    ) -> None:
        """Widening to reading adds a reader; a reader keeping its reading is not added."""
        await store.set_my_devices([_PHONE, _WATCH, _KEYBOARD])
        conversation = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(conversation, _said("one", message_id="m-1"))
        reading = ChatDevice(device_id="keyboard", access=DeviceAccess.READ_WRITE)
        widened = ChatDevice(device_id="watch", access=DeviceAccess.READ_WRITE)
        await store.set_conversation_devices(conversation, [_PHONE, reading, widened])

        keyboard = await _entries_seen_by(store, "keyboard")
        watch = await _entries_seen_by(store, "watch")

        snapshot = keyboard[-1].snapshot
        assert snapshot is not None
        assert [one.position for one in snapshot] == [1]
        assert watch[-1].snapshot is None

    async def test_a_device_rejoining_gets_the_snapshot_of_its_return(
        self, store: ConversationStore
    ) -> None:
        """§7:7: each interval of reading opens with the conversation as it stood then."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("first", message_id="m-1"))
        await store.set_conversation_devices(conversation, [_PHONE])
        await store.append_message(conversation, _said("while away", message_id="m-2"))
        await store.set_conversation_devices(conversation, [_PHONE, _WATCH])

        seen = await _entries_seen_by(store, "watch")
        snapshots = [one.snapshot for one in seen if one.snapshot is not None]

        assert [[one.position for one in page] for page in snapshots] == [[], [1, 2]]

    async def test_a_snapshot_holds_the_newest_entries_it_may(
        self, store: ConversationStore
    ) -> None:
        """At most ``CHAT_SNAPSHOT_ENTRIES``, the newest, ascending."""
        conversation = await _chat(store)
        total = CHAT_SNAPSHOT_ENTRIES + 3
        for index in range(total):
            await store.append_message(conversation, _said(str(index), message_id=f"m-{index}"))
        await store.set_conversation_devices(conversation, [_PHONE, _WATCH, _LAPTOP])

        (added,) = await _entries_seen_by(store, "laptop")

        assert added.snapshot is not None
        positions = [one.position for one in added.snapshot]
        assert positions == list(range(total - CHAT_SNAPSHOT_ENTRIES + 1, total + 1))

    async def test_a_deleted_messages_addition_reaches_no_device(
        self, store: ConversationStore
    ) -> None:
        """§5:12: a reader sees the marker, never the text that was deleted."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("oops", message_id="m-1"))
        await store.delete_message(conversation, 1)

        seen = await _seen_by(store, "watch")

        assert _kinds(seen)[-1:] == ["message_deleted"]
        assert "message_added" not in _kinds(seen)

    async def test_a_devices_cursor_moves_over_what_it_does_not_see(
        self, store: ConversationStore
    ) -> None:
        """ADR-0296 §4:6: a device sees gaps, and a quiet device keeps up."""
        conversation = await _chat(store)
        everything = await store.changes(after=0)
        for index in range(3):
            await store.append_message(conversation, _said(str(index), message_id=f"m-{index}"))
        head = (await store.changes(after=0)).next_after

        quiet = await store.device_changes("laptop", after=0)
        first = await store.device_changes("watch", after=everything.next_after, limit=2)
        rest = await store.device_changes("watch", after=first.next_after, limit=2)

        assert quiet.changes == ()
        assert quiet.next_after == head
        assert len(first.changes) == 2
        assert first.next_after == first.changes[-1].seq
        assert len(rest.changes) == 1
        assert rest.next_after == head
        assert (await store.device_changes("watch", after=4, limit=0)).next_after == 4
        assert (await store.device_changes("watch", after=head + 9)).next_after == head

    async def test_device_scoped_reads_refuse_a_malformed_call(
        self, store: ConversationStore
    ) -> None:
        """A device is a non-blank ``str``; paging carries ADR-0073 §2's posture."""
        for bad_device in ("", "  ", 7, None):
            with pytest.raises(ValueError, match="device_id"):
                await store.device_changes(bad_device, after=0)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="device_id"):
                await store.device_conversations(bad_device)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="device_id"):
                await store.remove_device(bad_device)  # type: ignore[arg-type]
        for bad in (-1, 1.5, True, 2**63):
            with pytest.raises(ValueError, match="after"):
                await store.device_changes("phone", after=bad)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="limit"):
                await store.device_changes("phone", after=0, limit=bad)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="limit"):
                await store.device_conversations("phone", limit=bad)  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="offset"):
                await store.device_conversations("phone", offset=bad)  # type: ignore[arg-type]

    async def test_a_device_lists_the_conversations_it_reads_as_recent_orders_them(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0296 §4:5, §4:7: its reading conversations, with its access, newest first."""
        clock = MovableClock()
        ids = ScriptedIds(["c-old", "c-tie-b", "c-tie-a", "c-gone", "c-off"])
        store = _build(factory, now=clock, new_id=ids)
        await store.set_my_devices([_PHONE, _WATCH])
        old = (await store.start(score=OWNERS_STAMPS)).id
        clock.advance(_HOUR)
        tie_b = (await store.start(score=OWNERS_STAMPS)).id
        tie_a = (await store.start(score=OWNERS_STAMPS)).id
        gone = (await store.start(score=OWNERS_STAMPS)).id
        off = (await store.start(score=OWNERS_STAMPS)).id
        await store.set_conversation_devices(off, [_PHONE])
        await store.stamp_deleted(gone)
        assert off < tie_a

        watch = await store.device_conversations("watch")
        phone = await store.device_conversations("phone", limit=2, offset=1)

        assert [one.conversation.id for one in watch] == [tie_a, tie_b, old]
        assert {one.access for one in watch} == {DeviceAccess.READ}
        for one in watch:
            assert one.conversation == await store.get(one.conversation.id)
        assert [one.conversation.id for one in phone] == [tie_a, tie_b]
        assert {one.access for one in phone} == {DeviceAccess.READ_WRITE}
        assert isinstance(phone[0], DeviceConversation)
        assert await store.device_conversations("watch", limit=0) == []
        assert await store.device_conversations("watch", offset=3) == []
        assert await store.device_conversations("stranger") == []

    async def test_removing_a_device_takes_it_out_of_every_set_and_says_so(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0296 §3:6: out of "my devices" and every conversation, each a change."""
        store = _build(factory, new_id=ScriptedIds(["c-1", "c-2", "c-3", "c-4"]))
        await store.set_my_devices([_PHONE, _WATCH])
        first = (await store.start(score=OWNERS_STAMPS)).id
        second = (await store.start(score=OWNERS_STAMPS)).id
        without = (await store.start(score=OWNERS_STAMPS)).id
        stamped = (await store.start(score=OWNERS_STAMPS)).id
        await store.set_conversation_devices(without, [_WATCH])
        await store.stamp_deleted(stamped)
        cursor = (await store.changes(after=0)).next_after

        assert await store.remove_device("phone") is True
        assert await store.remove_device("phone") is False

        assert await store.my_devices() == (_WATCH,)
        for conversation in (first, second, without):
            assert await store.conversation_devices(conversation) == (_WATCH,)
        recorded = (await store.changes(after=cursor)).changes
        assert recorded == (
            DevicesChangedChange(seq=recorded[0].seq, devices=(_WATCH,)),
            DevicesChangedChange(seq=recorded[1].seq, conversation_id=first, devices=(_WATCH,)),
            DevicesChangedChange(seq=recorded[2].seq, conversation_id=second, devices=(_WATCH,)),
        )
        assert await _seen_by(store, "phone", after=cursor) == list(recorded)
        assert await _seen_by(store, "watch", after=cursor) == list(recorded)
        refused = await store.append_message(first, _said("still here?", message_id="m-1"))
        assert refused.outcome is SendOutcome.NOT_AN_END
        assert await store.device_conversations("phone") == []
        assert await store.conversation_devices((await store.start(score=OWNERS_STAMPS)).id) == (
            _WATCH,
        )
        assert await store.remove_device("stranger") is False

    async def test_removing_a_device_is_one_step_against_starting_a_conversation(
        self, store: ConversationStore
    ) -> None:
        """No conversation started alongside a removal keeps the removed device."""
        await store.set_my_devices([_PHONE, _WATCH])
        await store.start(score=OWNERS_STAMPS)

        results = await asyncio.gather(
            store.start(score=OWNERS_STAMPS),
            store.remove_device("phone"),
            store.start(score=OWNERS_STAMPS),
            store.start(score=OWNERS_STAMPS),
        )

        assert results[1] is True
        assert await store.my_devices() == (_WATCH,)
        for conversation in await store.recent():
            assert await store.conversation_devices(conversation.id) == (_WATCH,)

    # --- the chat space: the claim a message was written under (ADR-0350 §12:9) ---

    async def test_an_assistants_message_records_the_claim_it_was_written_under(
        self, store: ConversationStore
    ) -> None:
        """§12:9: the claim is recorded with the message, and the read answers for it.

        A message written under no claim, and a user's message, answer for none, and a
        claim the conversation never held is ``None``, never an error.
        """
        conversation = await _chat(store)
        await store.append_message(conversation, _said("when is it?", message_id="m-1"))
        claimed = await store.append_message(
            conversation, _answered("Thursday at nine.", replies_to=1, effect_id="effect-1")
        )
        await store.append_message(conversation, _answered("Anything else?"))

        assert (claimed.outcome, claimed.position) == (SendOutcome.RECORDED, 2)
        assert await store.effect_position(conversation, "effect-1") == 2
        assert await store.effect_position(conversation, "effect-never") is None

    async def test_a_claimed_message_deleted_is_still_found_at_its_position(
        self, store: ConversationStore
    ) -> None:
        """§12:9, ADR-0293 §5:12: a message the user deleted was still written.

        The marker keeps the claim as it keeps a device's message id, and the position is
        never reused, so the read answers with it while the transcript shows the marker.
        """
        conversation = await _chat(store)
        await store.append_message(conversation, _answered("Time to call Mom.", effect_id="e-1"))
        assert await store.delete_message(conversation, 1) is True

        assert await store.effect_position(conversation, "e-1") == 1
        page = await store.transcript(conversation)
        assert page is not None
        assert page.entries == (DeletedMessage(conversation_id=conversation, position=1),)

    async def test_a_second_write_under_one_claim_is_that_message(
        self, store: ConversationStore
    ) -> None:
        """§12:9: one claim is one message, so a repeat of it writes nothing, deleted or not."""
        conversation = await _chat(store)
        await store.append_message(conversation, _answered("On it.", effect_id="e-1"))
        before = await store.changes(after=0)

        again = await store.append_message(
            conversation, _answered("On it, again.", effect_id="e-1")
        )
        assert await store.delete_message(conversation, 1) is True
        after_deleting = await store.changes(after=0)
        late = await store.append_message(conversation, _answered("On it.", effect_id="e-1"))

        assert (again.outcome, again.position) == (SendOutcome.REPEATED, 1)
        assert (late.outcome, late.position) == (SendOutcome.REPEATED, 1)
        page = await store.transcript(conversation)
        assert page is not None
        assert page.entries == (DeletedMessage(conversation_id=conversation, position=1),)
        assert _kinds(list((await store.changes(after=before.next_after)).changes)) == [
            "message_deleted"
        ]
        assert (await store.changes(after=after_deleting.next_after)).changes == ()

    async def test_a_claim_is_answered_for_in_its_own_conversation_alone(
        self, store: ConversationStore
    ) -> None:
        """§12:9: the read is for a conversation and an id; another conversation's is not it.

        The claim names one message of its conversation, so the same id written in a
        second conversation is that conversation's own message.
        """
        conversation = await _chat(store)
        other = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(conversation, _answered("here", effect_id="e-1"))

        assert await store.effect_position(other, "e-1") is None
        there = await store.append_message(other, _answered("there", effect_id="e-1"))
        assert (there.outcome, there.position) == (SendOutcome.RECORDED, 1)
        assert await store.effect_position(conversation, "e-1") == 1
        assert await store.effect_position(other, "e-1") == 1

    async def test_the_claim_read_refuses_a_gone_conversation_and_a_malformed_id(
        self, store: ConversationStore
    ) -> None:
        """§8:11: a gone place is no answer that the message was not sent, so it raises.

        ``None`` already says the conversation holds no such message; an absent or
        stamped conversation is the narrow refusal instead, and a malformed id is
        refused before any I/O.
        """
        stamped = await _chat(store)
        await store.append_message(stamped, _answered("bye", effect_id="e-1"))
        assert await store.stamp_deleted(stamped) is True
        live = (await store.start(score=OWNERS_STAMPS)).id

        for conversation_id in ("nobody", stamped):
            with pytest.raises(UnknownConversationError):
                await store.effect_position(conversation_id, "e-1")
        for bad in ("", "   ", 3, None, b"e-1"):
            with pytest.raises(ValueError, match="effect_id"):
                await store.effect_position(live, cast("str", bad))

    async def test_no_read_a_device_is_answered_from_carries_the_claim(
        self, store: ConversationStore
    ) -> None:
        """§12:9: the id is shown on no message a device reads.

        Not the transcript, not the change stream, not a device's own view and not its
        snapshot: each carries the message as a ``TranscriptMessage``, which has no
        member for it.
        """
        conversation = await _chat(store)
        await store.append_message(conversation, _said("ping", message_id="m-1"))
        await store.append_message(conversation, _answered("pong", effect_id="secret-effect"))
        await store.set_conversation_devices(conversation, [_PHONE, _WATCH, _LAPTOP])

        reads: list[Any] = [
            await store.transcript(conversation),
            await store.changes(after=0),
            await store.device_changes("phone", after=0),
            await store.device_changes("laptop", after=0),
            await store.untaken_messages(conversation),
        ]

        for read in reads:
            assert "secret-effect" not in repr(read)
            assert "effect_id" not in repr(read)
        page = reads[0]
        assert page is not None
        assert all(type(one) in {TranscriptMessage, DeletedMessage} for one in page.entries)

    async def test_export_carries_each_messages_claim_with_it(
        self, store: ConversationStore
    ) -> None:
        """§12:9, ADR-0004 §6: the export is the user's data, the claim with its message."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("ping", message_id="m-1"))
        await store.append_message(conversation, _answered("pong", effect_id="e-1"))
        await store.append_message(conversation, _answered("and another"))

        exported = await store.export()

        assert all(type(one) is ExportedMessage for one in exported.messages)
        assert [(one.position, one.effect_id) for one in exported.messages] == [
            (1, None),
            (2, "e-1"),
            (3, None),
        ]

    async def test_two_writes_under_one_claim_issued_together_record_it_once(
        self, store: ConversationStore
    ) -> None:
        """The exclusion: two writes of one claim never both record it."""
        conversation = await _chat(store)

        receipts = await asyncio.gather(
            store.append_message(conversation, _answered("a", effect_id="e-1")),
            store.append_message(conversation, _answered("b", effect_id="e-1")),
        )

        outcomes = sorted(one.outcome.value for one in receipts)
        assert outcomes == [SendOutcome.RECORDED.value, SendOutcome.REPEATED.value], _INTERLEAVED
        assert {one.position for one in receipts} == {1}, _INTERLEAVED
        page = await store.transcript(conversation)
        assert page is not None
        assert [one.position for one in page.entries] == [1], _INTERLEAVED

    # --- the chat space: export and serialisation (ADR-0293 §5:3) -----------------

    async def test_export_carries_every_standing_message_in_order(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§5:3, ADR-0292 §3:11: the transcripts are the user's data; markers carry nothing."""
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["older", "newer"]))
        await store.set_my_devices([_PHONE])
        older = (await store.start(score=OWNERS_STAMPS)).id
        clock.advance(_HOUR)
        newer = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(older, _said("a", message_id="m-1"))
        await store.append_message(older, _said("b", message_id="m-2"))
        await store.append_message(newer, _said("c", message_id="m-1"))
        await store.delete_message(older, 1)

        exported = await store.export()

        assert [(one.conversation_id, one.position) for one in exported.messages] == [
            (newer, 1),
            (older, 2),
        ]

    async def test_two_sends_issued_together_take_distinct_positions(
        self, store: ConversationStore
    ) -> None:
        """The exclusion: two writes never draw one position or one sequence number."""
        conversation = await _chat(store)

        receipts = await asyncio.gather(
            store.append_message(conversation, _said("a", message_id="m-1")),
            store.append_message(conversation, _said("b", message_id="m-2")),
            store.append_message(conversation, _said("a", message_id="m-1")),
        )

        recorded = sorted(
            one.position or 0 for one in receipts if one.outcome is SendOutcome.RECORDED
        )
        repeated = [one for one in receipts if one.outcome is SendOutcome.REPEATED]
        assert recorded == [1, 2], _INTERLEAVED
        assert len(repeated) == 1, _INTERLEAVED
        changes = await _all_changes(store)
        assert len({one.seq for one in changes}) == len(changes), _INTERLEAVED

    # --- a record's home (ADR-0383 §2 to §5, ADR-0386 §4 and §6) ------------

    def test_start_takes_its_score_as_a_required_keyword(self, store: ConversationStore) -> None:
        """ADR-0417 §12: ``start`` takes the minting write's score, required with no default."""
        score = inspect.signature(store.start).parameters["score"]

        assert score.kind is inspect.Parameter.KEYWORD_ONLY
        assert score.default is inspect.Parameter.empty

    @pytest.mark.parametrize(
        "home", [RecordHome.owners(), RecordHome.shared()], ids=["owners", "shared"]
    )
    async def test_every_read_of_a_conversation_gives_back_its_home(
        self, store: ConversationStore, home: RecordHome
    ) -> None:
        """ADR-0383 §2:2, ADR-0386 §4:1: the home ``start`` is handed is kept, and read back.

        By the read of one conversation, the listing, the export and one device's view,
        and kept as both its kind and its identifier.
        """
        await store.set_my_devices([_PHONE])
        started = await store.start(score=placed_home_stamps(home, OWNERS_SCORE))

        assert started.home == home
        got = await store.get(started.id)
        assert got is not None
        assert got.home == home
        assert [one.home for one in await store.recent()] == [home]
        assert [one.home for one in (await store.export()).conversations] == [home]
        listed = await store.device_conversations("phone")
        assert [one.conversation.home for one in listed] == [home]

    @pytest.mark.parametrize(
        "home", [RecordHome.owners(), RecordHome.shared()], ids=["owners", "shared"]
    )
    async def test_every_read_of_a_message_gives_back_its_home(
        self, store: ConversationStore, home: RecordHome
    ) -> None:
        """ADR-0386 §4:2: each message carries the home its ``NewMessage`` did, on every read.

        The transcript, the change stream, one device's view and the snapshot a device
        added later is given, the messages waiting for the reader, and the export.
        """
        await store.set_my_devices([_PHONE])
        conversation = (await store.start(score=placed_home_stamps(home, OWNERS_SCORE))).id
        said = NewMessage(
            author=MessageAuthor.USER,
            text="Is the lake warm?",
            device_id="phone",
            message_id="phone-1",
            score=message_score(
                home=home, placement=OWNERS_SCORE, say=OWNERS_SAY, level=LOWERS_NOTHING
            ),
        )
        answered = NewMessage(
            author=MessageAuthor.ASSISTANT,
            text="Warm enough.",
            score=message_score(
                home=home, placement=OWNERS_SCORE, say=OWNERS_SAY, level=LOWERS_NOTHING
            ),
        )
        await store.append_message(conversation, said)
        await store.append_message(conversation, answered)
        assert await store.set_conversation_devices(conversation, [_PHONE, _WATCH])

        page = await store.transcript(conversation)
        assert page is not None
        entries = [one for one in page.entries if isinstance(one, TranscriptMessage)]
        assert [one.home for one in entries] == [home, home]
        added = [one.message for one in await _all_changes(store) if one.kind == "message_added"]
        assert [one.home for one in added] == [home, home]
        seen = [
            one.message for one in await _seen_by(store, "phone") if one.kind == "message_added"
        ]
        assert [one.home for one in seen] == [home, home]
        (joined,) = [one for one in await _entries_seen_by(store, "watch") if one.snapshot]
        shown = [one for one in joined.snapshot or () if isinstance(one, TranscriptMessage)]
        assert [one.home for one in shown] == [home, home]
        assert [one.home for one in await store.untaken_messages(conversation)] == [home]
        assert [one.home for one in (await store.export()).messages] == [home, home]

    @pytest.mark.parametrize(
        "home",
        [RecordHome.group("group:household"), RecordHome.person("person:sam")],
        ids=["a-group", "another-person"],
    )
    async def test_start_refuses_a_home_no_write_may_carry_before_any_io(
        self, factory: ConversationStoreFactory, home: RecordHome
    ) -> None:
        """ADR-0386 §6:2, ADR-0383 §2:3: ``ValueError``, and nothing minted or recorded.

        The id factory is not drawn on either: the next conversation started takes the
        first id the script holds.
        """
        store = _build(factory, new_id=ScriptedIds(["first"]))

        with pytest.raises(ValueError, match="may not be stored"):
            await store.start(score=_homes_stamps(home))

        assert await store.recent() == []
        assert await _all_changes(store) == []
        assert (await store.start(score=OWNERS_STAMPS)).id == "first"

    @pytest.mark.parametrize(
        "home",
        [RecordHome.group("group:household"), RecordHome.person("person:sam")],
        ids=["a-group", "another-person"],
    )
    async def test_append_message_refuses_a_home_no_write_may_carry_before_any_io(
        self, store: ConversationStore, home: RecordHome
    ) -> None:
        """ADR-0386 §6:2, ADR-0283 §6:3: ``ValueError`` before any I/O, so nothing is written.

        Before any I/O: even a conversation the store does not hold is not reported,
        which only a read would find.
        """
        conversation = await _chat(store)
        before = await _all_changes(store)
        refused = NewMessage(
            author=MessageAuthor.ASSISTANT, text="Not here.", score=_homes_stamps(home)
        )

        with pytest.raises(ValueError, match="may not be stored"):
            await store.append_message(conversation, refused)
        with pytest.raises(ValueError, match="may not be stored"):
            await store.append_message("no-such-conversation", refused)

        page = await store.transcript(conversation)
        assert page is not None
        assert page.entries == ()
        assert await _all_changes(store) == before

    async def test_a_write_that_changes_a_conversation_leaves_its_home(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0383 §4:6: marking it active and recording a turn leave its home as it was."""
        clock = MovableClock()
        store = _build(factory, now=clock)
        conversation = await store.start(score=STRANGERS_STAMPS)

        clock.advance(_MINUTE)
        marked = await store.mark_active(conversation.id)
        recorded = await store.record_turn(
            conversation.id, episode_id=_EPISODE, occurred_at=_NOW + _MINUTE
        )

        assert marked.home == RecordHome.shared()
        assert recorded is not None
        assert recorded.home == RecordHome.shared()

    @pytest.mark.parametrize("author", [MessageAuthor.USER, MessageAuthor.ASSISTANT])
    async def test_a_message_of_another_home_than_its_conversation_is_recorded(
        self, store: ConversationStore, author: MessageAuthor
    ) -> None:
        """ADR-0383 §3: a message carries its own home, which need not be its conversation's.

        Being in a conversation is no name §4:7 or §8:3 lists, so it is recorded with
        the home it carries, either author.
        """
        conversation = await _chat(store)

        written = await store.append_message(
            conversation, _homed(author, RecordHome.shared(), "m-1")
        )

        assert (written.outcome, written.position) == (SendOutcome.RECORDED, 1)
        page = await store.transcript(conversation)
        assert page is not None
        (entry,) = page.entries
        assert isinstance(entry, TranscriptMessage)
        assert entry.home == RecordHome.shared()

    @pytest.mark.parametrize(
        ("replied", "replying"),
        [
            (RecordHome.owners(), RecordHome.shared()),
            (RecordHome.shared(), RecordHome.owners()),
        ],
        ids=["shared-to-owners", "owners-to-shared"],
    )
    @pytest.mark.parametrize("deleted", [False, True], ids=["standing", "deleted"])
    async def test_a_reply_to_a_message_of_another_home_is_refused(
        self,
        store: ConversationStore,
        replied: RecordHome,
        replying: RecordHome,
        *,
        deleted: bool,
    ) -> None:
        """ADR-0383 §4:7, "a reply": refused whether what it names stands or was deleted.

        The two messages share one conversation, which holds both homes, so it is the
        home of the message replied to that refuses the reply and nothing else. A
        deleted message's marker carries no home a read gives back (ADR-0293 §5:12),
        and the store still answers by the home its message had. A reply of the same
        home as what it names is recorded, naming it (§5:8), in the same conversation.
        """
        conversation = await _chat(store)
        await store.append_message(conversation, _homed(MessageAuthor.USER, replied, "m-1"))
        if deleted:
            assert await store.delete_message(conversation, 1) is True
        before = await _all_changes(store)

        across = await store.append_message(
            conversation, _homed(MessageAuthor.USER, replying, "m-2", replies_to=1)
        )

        assert (across.outcome, across.position) == (SendOutcome.ANOTHER_HOME, None)
        page = await store.transcript(conversation)
        assert page is not None
        assert [one.position for one in page.entries] == [1]
        assert await _all_changes(store) == before
        same = await store.append_message(
            conversation, _homed(MessageAuthor.USER, replied, "m-2", replies_to=1)
        )
        assert (same.outcome, same.position) == (SendOutcome.RECORDED, 2)
        alone = await store.append_message(
            conversation, _homed(MessageAuthor.USER, replying, "m-3")
        )
        assert (alone.outcome, alone.position) == (SendOutcome.RECORDED, 3)

    async def test_another_home_is_answered_after_every_other_outcome(
        self, store: ConversationStore
    ) -> None:
        """Its place: after ``REPEATED``, ``NOT_AN_END`` and ``NO_SUCH_REPLY``.

        Each send below replies across homes: a repeat is still that message, a device
        not an end for writing still writes nothing as ever, and a reply to a position
        never held is still ``NO_SUCH_REPLY`` (ADR-0293 §4:2, §7:2, §4:5).
        """
        conversation = await _chat(store)
        first = await store.append_message(conversation, _said("hello", message_id="m-1"))
        shared = RecordHome.shared()

        repeated = await store.append_message(
            conversation, _homed(MessageAuthor.USER, shared, "m-1", replies_to=1)
        )
        not_an_end = await store.append_message(
            conversation, _homed(MessageAuthor.USER, shared, "m-2", device="watch", replies_to=1)
        )
        no_reply = await store.append_message(
            conversation, _homed(MessageAuthor.USER, shared, "m-3", replies_to=5)
        )

        assert (repeated.outcome, repeated.position) == (SendOutcome.REPEATED, first.position)
        assert (not_an_end.outcome, not_an_end.position) == (SendOutcome.NOT_AN_END, None)
        assert (no_reply.outcome, no_reply.position) == (SendOutcome.NO_SUCH_REPLY, None)

    async def test_deleting_a_message_leaves_every_other_message_its_home(
        self, store: ConversationStore
    ) -> None:
        """ADR-0383 §4:6: a deletion changes no home; its marker carries none (§5:12)."""
        conversation = (await store.start(score=STRANGERS_STAMPS)).id
        for text in ("One.", "Two."):
            await store.append_message(
                conversation,
                NewMessage(
                    author=MessageAuthor.ASSISTANT,
                    text=text,
                    score=message_score(
                        home=RecordHome.shared(),
                        placement=OWNERS_SCORE,
                        say=OWNERS_SAY,
                        level=LOWERS_NOTHING,
                    ),
                ),
            )

        assert await store.delete_message(conversation, 1) is True

        page = await store.transcript(conversation)
        assert page is not None
        marker, kept = page.entries
        assert marker == DeletedMessage(conversation_id=conversation, position=1)
        assert isinstance(kept, TranscriptMessage)
        assert kept.home == RecordHome.shared()

    # --- detachment and construction ----------------------------------------

    async def test_reads_return_detached_frozen_snapshots(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§9.5: what a caller holds cannot be changed by the store, or by the caller.

        The exchanged types are frozen, so detachment costs nothing — but a store
        that grew a mutable internal row and handed one out would break both
        halves at once, which is why both are asserted rather than assumed.
        """
        clock = MovableClock()
        store = _build(factory, now=clock)
        conversation = await store.start(score=OWNERS_STAMPS)
        await store.record_turn(conversation.id, episode_id=_EPISODE, occurred_at=_NOW)

        clock.advance(_HOUR)
        await store.mark_active(conversation.id)

        assert conversation.last_active_at == _NOW, "the caller's snapshot did not move"
        with pytest.raises(ValidationError):
            conversation.last_active_at = _NOW + _DAY

    @pytest.mark.parametrize("grace", [timedelta(0), -timedelta(seconds=1)])
    async def test_a_zero_or_negative_tombstone_grace_is_refused_at_construction(
        self, factory: ConversationStoreFactory, grace: timedelta
    ) -> None:
        """§8: both values break the deletion protocol, in opposite directions."""
        with pytest.raises(ValueError, match="tombstone_grace"):
            _build(factory, tombstone_grace=grace)

    @pytest.mark.parametrize("bad", [None, "30 days", 30], ids=["none", "str", "int"])
    async def test_a_malformed_duration_is_refused_at_construction(
        self, factory: ConversationStoreFactory, bad: object
    ) -> None:
        """The constructor documents ``ValueError`` for a duration it will not take.

        Whatever is wrong with it: ``None <= timedelta(0)`` raises ``TypeError``,
        so the type has to be checked before the comparison or the promise is only
        kept for the values that happen to compare.
        """
        with pytest.raises(ValueError, match="tombstone_grace"):
            _build(factory, tombstone_grace=cast("timedelta", bad))
        if bad is not None:  # `retention=None` is the ratified "keep forever" (§7)
            with pytest.raises(ValueError, match="retention"):
                _build(factory, retention=cast("timedelta", bad))

    async def test_a_non_positive_retention_is_refused_at_construction(
        self, factory: ConversationStoreFactory
    ) -> None:
        """§7: ``None`` disables reclaim; zero is not a spelling for it."""
        with pytest.raises(ValueError, match="retention"):
            _build(factory, retention=timedelta(0))

    # --- cancellation (ADR-0060) ---------------------------------------------

    #: Whether this implementation acquires nothing whose safety outlives the
    #: coroutine — no connection, lock, spawned task, file handle or transaction a
    #: ``CancelledError`` could unwind past. ``core.protocols``' clause is then
    #: vacuously satisfied and there is nothing for the case below to observe.
    #: Left ``False``, the suite requires the implementation to *prove* the
    #: invariant by overriding :meth:`store_suspended_mid_write`, so a new durable
    #: backend that reintroduces ADR-0054's bug fails here rather than passing a
    #: suite that never looked. Opting out is a visible declaration in the subclass.
    acquires_no_shared_resource: bool = False

    def store_suspended_mid_write(
        self,
    ) -> AbstractAsyncContextManager[SuspendedMidWrite[ConversationStore]]:
        """Supply a store whose named locked operation can be stopped *inside* its resource.

        Override unless :attr:`acquires_no_shared_resource` is set. ADR-0074 §9.5
        binds this store to ``core.protocols``' standing cancellation clause like
        every other Protocol, and ADR-0060 §3 is explicit that asserting only that
        ``CancelledError`` escapes is worthless — the *pre*-ADR-0054 code did that
        correctly and released the connection anyway. So the case cancels a call
        while it is held open inside the resource and watches what a second caller
        can reach.

        The returned :class:`SuspendedMidWrite` carries the store, its
        ``ResourceLog``, and an ``arm(operation)`` lever the case calls — *after*
        its preconditions, so a fake arming its single resource suspends the
        operation under test rather than a setup write. Every distinct
        ``async with self._lock`` site is a separate place the same regression can
        reappear — the locked *reads* included, since ADR-0060 §3 binds any method
        that acquires the resource (#370, #492) — so ``arm`` says how it stops a
        given one: a worker thread parked mid-SQL, a fake's modelled resource.

        The ``ResourceLog`` is not redundant with the blocked-caller assertion. That
        one is decisive only where queueing is loop-bound; a store whose work runs
        on an executor can leave a second call pending for reasons that have nothing
        to do with the resource, and the log settles it directly.
        """
        raise NotImplementedError

    @pytest.mark.optional_obligation
    @pytest.mark.parametrize("make_op", _CANCELLATION_OPS, ids=lambda op: op().name)
    async def test_a_cancelled_operation_holds_its_resource_until_the_work_finishes(
        self, make_op: Callable[[], _CancellationOp]
    ) -> None:
        """``core.protocols``' cancellation clause, on every locked call (ADR-0074 §9.5).

        A cancelled call must not hand the resource to the next caller while the
        work it started is still using it. The second call is what makes this a test
        of the invariant rather than of propagation: a single cancelled call in
        isolation looks identical either way (ADR-0060 §3).

        The first call's *effect* is deliberately not asserted (the op's ``verify``
        pins only what a caller may rely on): the clause's third paragraph makes it
        indeterminate, since under ADR-0054's shield a cancelled write that reached
        its commit is durably written. What is pinned is that the second call is
        whole and the store still serves reads.

        **Named for an operation, not a mutation.** ADR-0060 §3 binds any method
        that acquires the resource; the mutations were covered first (#487) and
        the five locked reads are the same invariant on the other half of the
        surface (#492). A read that released the connection under cancellation while
        its worker still held it is the identical ADR-0054 hazard, and no mutation
        case can see it.
        """
        if self.acquires_no_shared_resource:
            pytest.skip("implementation acquires nothing whose safety outlives the coroutine")

        op = make_op()
        async with self.store_suspended_mid_write() as harness:
            store = harness.store
            await op.prepare(store)
            # Armed *after* the preconditions, so a fake arming its one resource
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

                # Again, because deferring *one* cancellation is not the contract: a
                # second delivered while the deferred wait runs must not escape and
                # unwind out of the resource either (ADR-0054's helper loops on
                # ``while not done.is_set()`` for exactly this).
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
            # were never inside the resource at once. A delta, because a fake's
            # preconditions pass through the same logged resource.
            assert not harness.log.overlapped, _RELEASED_EARLY
            assert harness.log.visits - visited_before == 2, (
                "both calls should have reached the resource by now"
            )

            await op.verify(store)

    # --- input observation (ADR-0065) ----------------------------------------

    #: Whether this implementation performs no ``await`` between the coroutine's
    #: first executed line and the point its caller-owned argument is observed — no
    #: suspension window for a mutation to land in. ``core.protocols``' input clause
    #: is then discharged by "do not suspend" and the two cases below reduce to a
    #: post-call assertion, correctly: a call with no window has none to tear in.
    #: Left ``False``, the suite requires the implementation to open that window by
    #: overriding :meth:`store_suspended_at_its_first_await`. Nothing declares it —
    #: both shipped subjects suspend before they read anything — so it is stated
    #: hypothetically, as the declaration a future non-suspending backend makes
    #: rather than as a description of one that exists. Deliberately *not* the same
    #: declaration as :attr:`acquires_no_shared_resource`: ADR-0065 §"This is not
    #: ADR-0060's axis" holds that the two have different vacuity sets.
    observes_without_suspending: bool = False

    def store_suspended_at_its_first_await(
        self,
    ) -> AbstractAsyncContextManager[tuple[ConversationStore, Callable[[str], SuspendedCall]]]:
        """Supply a store whose next call to a **named operation** stops at its first ``await``.

        Override unless :attr:`observes_without_suspending` is set. The suite runs
        any preconditions the operation needs, then calls the returned
        ``arm(operation)`` to get the :class:`SuspendedCall` lever back — after the
        preconditions, so a store arming one collaborator suspends the operation
        under test rather than a setup write. The named call must suspend at its own
        first ``await`` and stay there until the case releases it; later calls run
        free, because the cases go on to read the store back.

        **The position is part of the hook's contract, not the implementer's
        choice** (ADR-0065 §3). A hook fired at method *entry* would let the mutation
        land before the method had read anything, so the store would observe one
        coherent mutated version, the case would pass, and a tear at the real window
        would survive untested. The first ``await`` is exactly the boundary the
        clause draws: a conforming call has taken its one observation before that
        point and cannot be reached by the mutation, while a call that reads its
        argument afterwards answers from the later version.

        The operations the cases below arm are the ones that take a caller-owned
        sequence. Returned as a context manager so the subject is disposed of the way
        that implementation needs.
        """
        raise NotImplementedError

    @contextlib.asynccontextmanager
    async def _observation_subject(
        self, store: ConversationStore
    ) -> AsyncIterator[tuple[ConversationStore, Callable[[str], SuspendedCall] | None]]:
        """The store the two cases below drive, and the lever arming one of its calls.

        ``None`` for the lever where the implementation declares itself
        non-suspending (:attr:`observes_without_suspending`); the ``store`` fixture
        is then the subject, since there is no window to open and nothing to build.
        The caller arms *after* its own preconditions, which is why the lever is
        handed out rather than the gate. Mirrors ``MemoryStoreContract``'s helper of
        the same name.
        """
        if self.observes_without_suspending:
            yield store, None
            return
        async with self.store_suspended_at_its_first_await() as (subject, arm):
            yield subject, arm

    async def test_setting_devices_observes_its_set_before_its_first_await(
        self, store: ConversationStore
    ) -> None:
        """ADR-0065 on ``set_conversation_devices``' ``devices``, a caller's list."""
        async with self._observation_subject(store) as (subject, arm):
            conversation = await _chat(subject)
            asked = [_WATCH]
            gate = None if arm is None else arm("set_conversation_devices")
            call = subject.set_conversation_devices(conversation, asked)
            async with held_at_its_first_await(gate, call) as pending:
                asked[0] = _LAPTOP
                asked.append(_PHONE)
            await pending

            assert await subject.conversation_devices(conversation) == (_WATCH,), _LATE_ARGUMENT

    async def test_changes_observes_its_restriction_before_its_first_await(
        self, store: ConversationStore
    ) -> None:
        """ADR-0065 on ``changes``' ``conversation_ids``, a caller's list."""
        async with self._observation_subject(store) as (subject, arm):
            mine = await _chat(subject)
            other = (await subject.start(score=OWNERS_STAMPS)).id
            asked = [mine]
            gate = None if arm is None else arm("changes")
            call = subject.changes(after=0, conversation_ids=asked)
            async with held_at_its_first_await(gate, call) as pending:
                asked[0] = other
            found = await pending

            assert {one.conversation_id for one in found.changes} == {mine, None}, _LATE_ARGUMENT

    async def test_take_in_observes_its_positions_before_its_first_await(
        self, store: ConversationStore
    ) -> None:
        """ADR-0065 on ``take_in``'s ``positions``, a caller's list."""
        async with self._observation_subject(store) as (subject, arm):
            conversation = await _chat(subject)
            await subject.append_message(conversation, _said("one", message_id="m-1"))
            await subject.append_message(conversation, _said("two", message_id="m-2"))
            asked = [1]
            gate = None if arm is None else arm("take_in")
            call = subject.take_in(conversation, positions=asked, activation_id="a-1")
            async with held_at_its_first_await(gate, call) as pending:
                asked[0] = 2
            marked = await pending

            assert marked == (1,), _LATE_ARGUMENT

    # --- a store bound to a sight (ADR-0383 §7, §8, §9:3; ADR-0420 §6:7, §6:10) ----

    @pytest.fixture
    def sight_store_factory(self) -> SightStoreFactory:
        """Override to build an empty store in a mode, on a given clock and id source."""
        raise NotImplementedError

    @pytest.fixture
    def keep_only(self) -> KeepOnly:
        """Override with the implementation's own way to hold only what a sight sees."""
        raise NotImplementedError

    async def _sight_pair(
        self, factory: SightStoreFactory, mode: SightMode = SightMode.WITHHOLD
    ) -> tuple[ConversationStore, ConversationStore]:
        """Two stores in ``mode`` that took the sight history, record by record."""
        made = []
        for _ in range(2):
            clock = MovableClock()
            store = factory(mode, now=clock, new_id=ScriptedIds(list(_SCORE_CONVERSATIONS)))
            await _score_history(store, clock)
            made.append(store)
        return made[0], made[1]

    @pytest.mark.parametrize("sight_name", [*SIGHTS, *_OWNERS_ACTS])
    async def test_a_bound_store_answers_as_the_same_store_holding_only_what_its_sight_sees(
        self, sight_store_factory: SightStoreFactory, keep_only: KeepOnly, sight_name: str
    ) -> None:
        """§9:3's shared obligation, for every read member (§7:2, §8:1, §8:2, §8:5).

        Two stores take one history; from the second every message or marker the sight
        does not see by its stamps, every conversation it does not hold (ADR-0442 §9:2),
        and every device row a work's, a producer's or a run's sight holds none of, is
        removed as though never written, leaving every position, sequence number and the
        stream's head as they are. The first, bound to the sight, answers every call in
        the battery as the second does: the same records in the same order, the same pages
        and cursors, and "not found" for a conversation or a message it does not hold.
        """
        sight = _SIGHTS_AND_OWNERS_ACTS[sight_name]
        bound_store, holding_only = await self._sight_pair(sight_store_factory)
        keep_only(holding_only, sight)
        await assert_answers_alike(bound_store.bound(sight), holding_only, _score_battery())

    async def test_the_sights_withhold_what_they_do_not_see(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """The obligation above has something to bite on: each sight's held set.

        Read off each message's privacy, not off the predicate (ADR-0420 §6:7): the
        owner's work and the runs hold every conversation, an empty one's place among
        them, and every message whose privacy is anyone or names the owner; an
        unidentified sender's work, an event's with Unknown requesting and a producer with
        no requesters, what anyone may see, and a conversation only through such a message
        of it (ADR-0442 §9:2), a deleted message's marker by the score it keeps; the
        entity's work, what anyone may see or names it.
        """
        store, _ = await self._sight_pair(sight_store_factory)
        everything = await store.export()
        held = {}
        for name, sight in SIGHTS.items():
            exported = await store.bound(sight).export()
            held[name] = (
                {one.id for one in exported.conversations},
                {(one.conversation_id, one.position) for one in exported.messages},
            )
        privacies = {
            (one.conversation_id, one.position): privacy_of(one.score)
            for one in everything.messages
        }
        anyones = {key for key, one in privacies.items() if one.is_anyone}
        owners = anyones | {key for key, one in privacies.items() if OWNER_PERSON_ID in one.names}
        entitys = anyones | {key for key, one in privacies.items() if AN_ENTITY in one.names}
        assert anyones == {(_A, 9), (_A, 10), (_B, 5), (_F, 1)}
        assert set(privacies) - owners == {(_B, 6)}
        assert entitys - anyones == {(_B, 6)}
        every = {one.id for one in everything.conversations}
        assert {_A, _B, _F, _G} <= every
        for name in ("owners-work", "run-over-the-owners-domain", "run-over-the-shared-things"):
            assert held[name] == (every, owners), name
        for name in (
            "unidentified-senders-work",
            "unknowns-work-with-no-sender",
            "producer-with-no-facts",
        ):
            assert held[name] == ({_A, _B, _F}, anyones), name
        assert held["entitys-work"] == ({_A, _B, _F}, entitys)
        page = await store.bound(SIGHTS["unidentified-senders-work"]).transcript(_F)
        assert page is not None
        assert [(type(one), one.position) for one in page.entries] == [
            (TranscriptMessage, 1),
            (DeletedMessage, 3),
        ]

    async def test_an_empty_conversation_takes_its_first_write_through_the_owners_sight(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0442 §9:2 (ADR-0293 §2:1): the owner's sights hold every conversation, an empty
        one among them, so a conversation just started takes its first write through the
        owner's act's sight and the owner's work's; any other sight holds it only once it
        keeps a message that sight sees, and before that refuses a write into it."""
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["empty", "other"])
        )
        for sight in (_OWNERS_ACTS["from-none"], SIGHTS["owners-work"]):
            conversation = (await store.start(score=OWNERS_STAMPS)).id
            bound = store.bound(sight)
            assert await bound.get(conversation) is not None
            written = await bound.append_message(conversation, _answered("hello"))
            assert written.outcome is SendOutcome.RECORDED
        unidentified = store.bound(SIGHTS["unidentified-senders-work"])
        with pytest.raises(UnknownConversationError):
            await unidentified.append_message("empty", _answered("into a place not held"))
        await store.append_message("other", rescored(_answered("open"), placement=_ANYONE_SCORE))
        assert await unidentified.get("other") is not None

    async def test_only_the_owners_person_bound_holds_a_conversation_by_itself(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0442 §9:2: the limb is the owner's ``person`` bound, not any person's.

        A work of another person (one ``create_person`` could name) holds an empty
        conversation not by itself, as the owner's work does, but only through a message it
        sees: an empty one it does not hold, and one keeping a message anyone may see it
        does.
        """
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["empty", "open"])
        )
        another = "person:another"
        sight = Sight.of_work(
            (another,),
            (InputSender(speaker=another),),
            activation="a-1",
            covers=None,
            ask_answered=False,
        )
        empty = (await store.start(score=OWNERS_STAMPS)).id
        opened = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(opened, rescored(_answered("open"), placement=_ANYONE_SCORE))
        bound = store.bound(sight)
        assert await bound.get(empty) is None
        assert await store.bound(SIGHTS["owners-work"]).get(empty) is not None
        assert await bound.get(opened) is not None

    async def test_a_bound_store_gives_back_no_device_row(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """§3:3: device rows carry no home, and no member of a bound store gives one back.

        "My devices" and a held conversation's devices are empty, no device is listed a
        conversation or reached by a change, and the change stream carries no change to
        a set of devices and a conversation's start with none; the unbound store answers
        as it did.
        """
        store, _ = await self._sight_pair(sight_store_factory)
        bound = store.bound(SIGHTS["owners-work"])
        assert await store.my_devices() == (_PHONE, _WATCH)
        assert await bound.my_devices() == ()
        assert await bound.conversation_devices(_A) == ()
        assert await bound.conversation_devices(_C) is None
        assert await bound.device_conversations("phone") == []
        whole = await store.changes(after=0, limit=1000)
        seen = await bound.device_changes("phone", after=0)
        assert seen.changes == ()
        assert seen.next_after == whole.next_after
        changes = (await bound.changes(after=0, limit=1000)).changes
        assert not [one for one in changes if isinstance(one, DevicesChangedChange)]
        started = [one for one in changes if isinstance(one, ConversationStartedChange)]
        assert started
        assert all(one.devices == () for one in started)
        assert any(isinstance(one, DevicesChangedChange) for one in whole.changes), (
            "the history sets devices"
        )

    async def test_a_bound_store_refuses_a_write_to_a_record_it_does_not_hold(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """§7:5, §8:2: a write naming a record the sight does not see is refused as unknown.

        Through an unidentified sender's work: a conversation it does not hold, one keeping
        the owner's messages alone, is one never started, an append into it included; in
        one it holds for a message anyone may see, a message it does not see is one never
        written: not deleted, passed over by ``take_in``, and a reply to it is
        ``NO_SUCH_REPLY`` (§4:8). A conversation keeping a message it does not hold is
        neither stamped nor dropped. Nothing is written, and the unbound store answers as
        before; a write to what it holds lands.
        """
        store, _ = await self._sight_pair(sight_store_factory)
        bound = store.bound(SIGHTS["unidentified-senders-work"])
        before = await store.export()
        changes_before = await store.changes(after=0, limit=1000)
        with pytest.raises(UnknownConversationError):
            await bound.mark_active(_G)
        assert await bound.record_turn(_G, episode_id=_EPISODE, occurred_at=_NOW) is None
        assert await bound.stamp_deleted(_G) is False
        assert await bound.drop_if_eligible(_G) is False
        with pytest.raises(UnknownConversationError):
            await bound.delete_message(_G, 1)
        with pytest.raises(UnknownConversationError):
            await bound.set_conversation_devices(_G, [_PHONE])
        with pytest.raises(UnknownConversationError):
            await bound.take_in(_G, positions=[1], activation_id="a-later")
        with pytest.raises(UnknownConversationError):
            await bound.effect_position(_G, "effect-g2")
        with pytest.raises(UnknownConversationError):
            await bound.append_message(_G, _answered("into a place not held"))
        # In the owner's conversation it holds, the owner's message at 7 it does not see.
        assert await bound.delete_message(_A, 7) is False
        assert await bound.take_in(_A, positions=[7], activation_id="a-later") == ()
        replied = await bound.append_message(
            _A, _to_anyone(MessageAuthor.USER, RecordHome.owners(), "m-a-reply", replies_to=7)
        )
        assert replied.outcome is SendOutcome.NO_SUCH_REPLY
        assert await bound.stamp_deleted(_A) is False
        assert await store.export() == before
        assert await store.changes(after=0, limit=1000) == changes_before
        # What it holds, it writes.
        assert await bound.take_in(_A, positions=[9], activation_id="a-later") == (9,)
        assert await bound.delete_message(_A, 10) is True
        written = await bound.append_message(
            _A, _to_anyone(MessageAuthor.USER, RecordHome.owners(), "m-a-later", replies_to=9)
        )
        assert written.outcome is SendOutcome.RECORDED

    async def test_a_store_built_to_count_withholds_all_the_same(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0420 §6:10: neither ``SightMode`` nor ``ScoreSightMode`` is read from PI-a.

        A store built to count by home and by score and bound to a sight answers every call
        in the battery as one built to withhold and add, and writes no ``sight_counted`` or
        ``sight_score_counted`` event.
        """
        sight = SIGHTS["unidentified-senders-work"]
        made = []
        for mode, score_mode in (
            (SightMode.COUNT, ScoreSightMode.COUNT),
            (SightMode.WITHHOLD, ScoreSightMode.ADD),
        ):
            clock = MovableClock()
            store = sight_store_factory(
                mode,
                now=clock,
                new_id=ScriptedIds(list(_SCORE_CONVERSATIONS)),
                score_mode=score_mode,
            )
            await _score_history(store, clock)
            made.append(store)
        counting, withholding = made
        with structlog.testing.capture_logs() as events:
            await assert_answers_alike(
                counting.bound(sight), withholding.bound(sight), _score_battery()
            )
        assert not [
            event for event in events if event["event"] in {"sight_counted", "sight_score_counted"}
        ]

    async def test_a_conversation_awaiting_only_for_messages_not_held_is_not_listed(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """A conversation is listed as awaiting for its messages not taken in, held ones.

        A conversation whose only such message is the owner's alone is listed by the
        owner's work and not by an unidentified sender's, which holds neither it nor the
        message (ADR-0420 §6:7, ADR-0442 §9:2).
        """
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["only"])
        )
        await store.set_my_devices([_PHONE])
        await store.start(score=STRANGERS_STAMPS)
        await store.append_message("only", _homed(MessageAuthor.USER, RecordHome.owners(), "m-1"))
        assert await store.bound(SIGHTS["owners-work"]).conversations_awaiting() == ["only"]
        assert await store.bound(SIGHTS["unidentified-senders-work"]).conversations_awaiting() == []

    async def test_a_store_bound_twice_is_bound_to_the_meet_of_the_two_sights(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """§6:6, §7:1: binding again never widens; two sights that do not meet are refused."""
        store, _ = await self._sight_pair(sight_store_factory)
        owners = SIGHTS["owners-work"]
        unidentified = SIGHTS["unidentified-senders-work"]
        twice = await store.bound(owners).bound(unidentified).export()
        once = await store.bound(unidentified).export()
        assert twice == once
        assert len(once.conversations) < len((await store.bound(owners).export()).conversations)
        with pytest.raises(ValueError, match="meet"):
            store.bound(owners).bound(SIGHTS["run-over-the-shared-things"])

    async def test_binding_again_never_widens_what_a_message_holds(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0383 §6:6 with ADR-0442 §9:2: a store bound twice holds no more than once.

        The owner's conversation holds one message, of the shared things and scored
        anyone. Bound to each work's sight and again to each other's, the store bound twice
        gives back no conversation and no message the store bound once does not.
        """
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["conv-g"])
        )
        await store.start(score=OWNERS_STAMPS)
        open_to_anyone = rescored(_shared_answer("open"), placement=_ANYONE_SCORE)
        await store.append_message("conv-g", open_to_anyone)

        async def held(bound: ConversationStore) -> set[tuple[str, int]]:
            page = await bound.transcript("conv-g")
            exported = await bound.export()
            return {
                *(("conversation", 0) for _ in exported.conversations),
                *(("exported", one.position) for one in exported.messages),
                *(() if page is None else (("page", one.position) for one in page.entries)),
            }

        works = ["owners-work", "unidentified-senders-work", "entitys-work"]
        for first in works:
            once = store.bound(SIGHTS[first])
            for second in works:
                assert await held(once.bound(SIGHTS[second])) <= await held(once), (first, second)

    async def test_a_bound_store_writes_to_what_it_holds_through_its_messages(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0383 §7:5 over what is held through a message: what it holds, it writes.

        Bound to an unidentified sender's work, the conversation held only for its
        messages anyone may see takes a turn and a message's deletion, and the message of
        the owner's alone in it is one never written.
        """
        store, _ = await self._sight_pair(sight_store_factory)
        bound = store.bound(SIGHTS["unidentified-senders-work"])
        assert await bound.delete_message(_F, 2) is False
        assert await bound.take_in(_F, positions=[2], activation_id="a-later") == ()
        assert await bound.stamp_deleted(_F) is False
        assert await bound.take_in(_F, positions=[1], activation_id="a-later") == (1,)
        assert await bound.delete_message(_F, 1) is True
        await bound.mark_active(_F)
        with pytest.raises(UnknownConversationError):
            await bound.mark_active(_C)

    async def test_a_bound_store_reads_what_the_unbound_store_writes_after_binding(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """§7:1: a binding is over the store's own records, not a copy of them."""
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["later"])
        )
        bound = store.bound(SIGHTS["owners-work"])
        await store.start(score=OWNERS_STAMPS)
        assert await bound.get("later") is not None
        await bound.append_message("later", _answered("hello"))
        page = await store.transcript("later")
        assert page is not None
        assert [one.position for one in page.entries] == [1]

    # --- a store bound to the owner's sight (ADR-0420 §6:9; ADR-0442 §8:4, §9) --------

    @pytest.mark.parametrize("mode", list(SightMode))
    @pytest.mark.parametrize("act", list(_OWNERS_ACTS))
    async def test_the_owners_sight_is_withheld_for_in_either_mode_and_counts_nothing(
        self,
        sight_store_factory: SightStoreFactory,
        keep_only: KeepOnly,
        act: str,
        mode: SightMode,
    ) -> None:
        """ADR-0385 §3:5, ADR-0420 §6:10: bound to the owner's sight, a store withholds.

        §9:3's obligation, with the bound store built in ``mode``: it answers every call in
        the battery as the same store holding only what the owner's sight sees, with "my
        devices" and the device rows of each conversation it holds (ADR-0389 §2, §7), its
        devices listings, changes and device changes, pages and snapshots included, in the
        counting build too, and writes no ``sight_counted`` event (ADR-0383 §11:1).
        """
        sight = _OWNERS_ACTS[act]
        bound_store, _ = await self._sight_pair(sight_store_factory, mode)
        _, holding_only = await self._sight_pair(sight_store_factory)
        keep_only(holding_only, sight)
        with structlog.testing.capture_logs() as events:
            await assert_answers_alike(bound_store.bound(sight), holding_only, _score_battery())
        assert not [event for event in events if event["event"] == "sight_counted"]

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_holds_the_domain_it_names_and_from_none_both(
        self, sight_store_factory: SightStoreFactory, mode: SightMode
    ) -> None:
        """ADR-0420 §6:9, ADR-0442 §8:4, §9:1, §9:2: from none, every conversation and what
        the owner may see; from a domain (``export_domain``'s), the conversations whose
        stored home is that domain and, in them, of what the owner may see, the messages
        whose score derives that domain. A message of the entity's alone is held by none
        (§14's row A4)."""
        store, _ = await self._sight_pair(sight_store_factory, mode)
        everything = await store.export()
        held = {}
        for name, sight in _OWNERS_ACTS.items():
            exported = await store.bound(sight).export()
            held[name] = (
                {one.id for one in exported.conversations},
                {(one.conversation_id, one.position) for one in exported.messages},
            )
        homes = {one.id: one.home for one in everything.conversations}
        seen = {
            (one.conversation_id, one.position): one.home
            for one in everything.messages
            if privacy_of(one.score).is_anyone or OWNER_PERSON_ID in privacy_of(one.score).names
        }
        assert (_B, 6) not in seen
        assert held["from-none"] == (set(homes), set(seen))
        for name, domain in (
            ("from-the-owners-domain", RecordHome.owners()),
            ("from-the-shared-things", RecordHome.shared()),
        ):
            conversations = {one for one, home in homes.items() if home == domain}
            assert held[name] == (
                conversations,
                {key for key, home in seen.items() if key[0] in conversations and home == domain},
            ), name
        assert held["from-the-shared-things"][0] == {_B}

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_refuses_a_write_naming_a_record_it_does_not_see(
        self, sight_store_factory: SightStoreFactory, mode: SightMode
    ) -> None:
        """ADR-0383 §7:5, §8:2 for the owner's sight, in either mode.

        From the owner's domain, the shared conversation is one never started; in the
        owner's conversation, a shared message is one never written, not deleted, and a
        reply to it is ``NO_SUCH_REPLY``. Nothing is written.
        """
        store, _ = await self._sight_pair(sight_store_factory, mode)
        bound = store.bound(_OWNERS_ACTS["from-the-owners-domain"])
        before = await store.export()
        assert await bound.get(_B) is None
        assert await bound.stamp_deleted(_B) is False
        with pytest.raises(UnknownConversationError):
            await bound.delete_message(_B, 1)
        with pytest.raises(UnknownConversationError):
            await bound.append_message(_B, _answered("into a place not seen"))
        shared_in_a = [
            one.position
            for one in before.messages
            if one.conversation_id == _A and one.home == RecordHome.shared()
        ]
        assert shared_in_a
        assert await bound.delete_message(_A, shared_in_a[0]) is False
        replied = await bound.append_message(
            _A,
            _homed(MessageAuthor.USER, RecordHome.owners(), "m-a-reply", replies_to=shared_in_a[0]),
        )
        assert replied.outcome is SendOutcome.NO_SUCH_REPLY
        assert await store.export() == before

    # --- the device rows the owner's sight holds (ADR-0389 §2) ----------------------

    @pytest.mark.parametrize("mode", list(SightMode))
    @pytest.mark.parametrize("act", list(_OWNERS_ACTS))
    async def test_the_owners_sight_holds_the_device_rows_of_what_it_holds(
        self, sight_store_factory: SightStoreFactory, act: str, mode: SightMode
    ) -> None:
        """ADR-0389 §2:1, §2:3: "my devices" as unbound, and the devices of each it holds.

        ``my_devices`` is the unbound set; ``conversation_devices`` the unbound set of a
        conversation it holds and ``None`` for one it does not; ``device_conversations``
        the unbound listing narrowed to the conversations it holds; and ``changes``
        carries the change to "my devices" and the devices a start recorded.
        """
        sight = _OWNERS_ACTS[act]
        store, _ = await self._sight_pair(sight_store_factory, mode)
        bound = store.bound(sight)
        assert await bound.my_devices() == await store.my_devices() == (_PHONE, _WATCH)
        held = set()
        for one in [*_SCORE_CONVERSATIONS, _NEVER]:
            if await bound.get(one) is None:
                assert await bound.conversation_devices(one) is None, one
            else:
                held.add(one)
                devices = await store.conversation_devices(one)
                assert devices
                assert await bound.conversation_devices(one) == devices, one
        assert held, "the sight holds a conversation"
        for device in ("phone", "watch", "laptop", "never"):
            listed = await store.device_conversations(device)
            assert await bound.device_conversations(device) == [
                one for one in listed if one.conversation.id in held
            ], device
        changes = (await bound.changes(after=0, limit=1000)).changes
        mine = [
            one.devices
            for one in changes
            if isinstance(one, DevicesChangedChange) and one.conversation_id is None
        ]
        assert mine == [(_PHONE, _WATCH)]
        started = [one for one in changes if isinstance(one, ConversationStartedChange)]
        assert {one.conversation_id for one in started} == held
        assert all(one.devices for one in started)
        if act == "from-none":
            assert held == {_A, _B, _F, _G}
            assert await bound.device_conversations("laptop") != []

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_snapshots_the_newest_messages_it_holds(
        self, sight_store_factory: SightStoreFactory, keep_only: KeepOnly, mode: SightMode
    ) -> None:
        """ADR-0389 §2:3: a change adding a reader carries the newest messages it holds.

        A conversation of the owner's holds the owner's messages and the shared things'
        in turn, more than a snapshot's worth of each, one of the owner's deleted; a
        device added to it is given, bound to the owner's sight from the owner's domain,
        the newest ``CHAT_SNAPSHOT_ENTRIES`` of the owner's, the marker among them, the
        sight applied before the limit, as the same store holding only those gives it.
        """
        sight = _OWNERS_ACTS["from-the-owners-domain"]
        total = 2 * CHAT_SNAPSHOT_ENTRIES + 6
        made = []
        for store_mode in (mode, SightMode.WITHHOLD):
            store = sight_store_factory(store_mode, now=MovableClock(), new_id=ScriptedIds(["s"]))
            await store.set_my_devices([_PHONE])
            await store.start(score=OWNERS_STAMPS)
            for index in range(total):
                home = RecordHome.owners() if index % 2 == 0 else RecordHome.shared()
                await store.append_message(
                    "s", _homed(MessageAuthor.USER, home, f"m-{index}", device="phone")
                )
            assert await store.delete_message("s", total - 1) is True
            await store.set_conversation_devices("s", [_PHONE, _LAPTOP])
            await store.append_message("s", _said("after", message_id="m-after"))
            made.append(store)
        bound_store, holding_only = made
        keep_only(holding_only, sight)
        calls = [
            _named("device_changes", "laptop", after=0),
            _named("device_changes", "laptop", after=0, limit=1),
            _named("device_changes", "phone", after=0),
        ]
        await assert_answers_alike(bound_store.bound(sight), holding_only, calls)
        added = [
            one
            for one in (await bound_store.bound(sight).device_changes("laptop", after=0)).changes
            if one.snapshot
        ]
        assert len(added) == 1
        snapshot = added[0].snapshot
        assert snapshot is not None
        positions = [one.position for one in snapshot]
        owners = list(range(1, total + 1, 2))
        assert positions == owners[-CHAT_SNAPSHOT_ENTRIES:]
        assert isinstance(snapshot[-1], DeletedMessage)

    # --- a conversation's deletion keeps its home (ADR-0389 §3) ---------------------

    async def _deletions(
        self, factory: SightStoreFactory, mode: SightMode
    ) -> tuple[ConversationStore, MovableClock]:
        """Two conversations of each home, one of each stamped and one of each reclaimable.

        ``del-owners`` starts on "my devices", the phone and the watch, and is then set to
        the phone and the laptop, so the watch read it once; ``del-owners`` and
        ``del-shared`` are stamped, and ``rec-owners`` and ``rec-shared`` hold no message,
        so a reclaim, the implementation's own retention past, drops them.
        """
        clock = MovableClock()
        store = factory(mode, now=clock, new_id=ScriptedIds(list(_DELETIONS)))
        await store.set_my_devices([_PHONE, _WATCH])
        for one in _DELETIONS.values():
            await store.start(score=placed_home_stamps(one, OWNERS_SCORE))
        await store.set_conversation_devices("del-owners", [_PHONE, _LAPTOP])
        clock.advance(_MINUTE)
        assert await store.stamp_deleted("del-owners") is True
        assert await store.stamp_deleted("del-shared") is True
        return store, clock

    @staticmethod
    async def _deleted(store: ConversationStore) -> set[str]:
        """The conversations whose deletion ``store`` gives back."""
        return {
            one.conversation_id
            for one in await _all_changes(store)
            if isinstance(one, ConversationDeletedChange)
        }

    @pytest.mark.parametrize("mode", list(SightMode))
    @pytest.mark.parametrize("sight_name", [*SIGHTS, *_OWNERS_ACTS])
    async def test_a_deletion_is_held_with_its_conversation_before_and_after_its_row_is_dropped(
        self, sight_store_factory: SightStoreFactory, sight_name: str, mode: SightMode
    ) -> None:
        """ADR-0389 §3:1, §3:2, ADR-0442 §9:5: a deletion is held with its conversation.

        For every sight, before and after ``drop_if_eligible`` removes a stamped
        conversation's row, and for a reclaim, which records the deletion and drops the
        row in one step: given back where the sight holds a conversation of the home the
        deletion carries (ADR-0442 §9:2) and withheld where it does not, in either build
        (ADR-0420 §6:10). None of these conversations keeps a message, so a sight other
        than the owner's holds none of their deletions.
        """
        sight = _SIGHTS_AND_OWNERS_ACTS[sight_name]
        store, clock = await self._deletions(sight_store_factory, mode)
        bound = store.bound(sight)

        def seen(names: set[str]) -> set[str]:
            return {one for one in names if sight.holds_conversation(_DELETIONS[one])}

        stamped = {"del-owners", "del-shared"}
        assert await self._deleted(store) == stamped
        assert await self._deleted(bound) == seen(stamped)
        clock.advance(31 * _DAY)
        for one in _DELETIONS:
            assert await store.drop_if_eligible(one) is True, one
        assert await store.get("rec-owners") is None
        assert await self._deleted(store) == set(_DELETIONS)
        assert await self._deleted(bound) == seen(set(_DELETIONS))

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_a_dropped_deletion_reaches_every_device_that_read_it_for_the_owner(
        self, sight_store_factory: SightStoreFactory, mode: SightMode
    ) -> None:
        """ADR-0389 §7: bound to the owner's sight, after the drop, every reader is told.

        The watch read ``del-owners`` before it was set to the phone and the laptop, and
        is still reached by its deletion after the row is gone, as are the phone and the
        laptop; a reclaimed conversation's deletion reaches the devices it started on.
        From the shared things the owner's deletions reach no device, and a store bound
        to a work's, a producer's or a run's sight reaches none at all (§4:1).
        """
        store, clock = await self._deletions(sight_store_factory, mode)
        clock.advance(31 * _DAY)
        for one in _DELETIONS:
            assert await store.drop_if_eligible(one) is True, one
        owners = store.bound(_OWNERS_ACTS["from-none"])
        shared = store.bound(_OWNERS_ACTS["from-the-shared-things"])

        async def told(bound: ConversationStore, device: str) -> set[str]:
            return {
                one.conversation_id
                for one in await _seen_by(bound, device)
                if isinstance(one, ConversationDeletedChange)
            }

        assert await told(owners, "watch") == set(_DELETIONS)
        assert await told(owners, "phone") == set(_DELETIONS)
        assert await told(owners, "laptop") == {"del-owners"}
        assert await told(store, "watch") == set(_DELETIONS)
        assert await told(shared, "watch") == {"del-shared", "rec-shared"}
        assert await told(shared, "laptop") == set()
        for sight in SIGHTS.values():
            assert await _seen_by(store.bound(sight), "watch") == []

    # --- widening (ADR-0420 §11:3; ADR-0458 §7:2, §7:3, §7:5) -------------------------

    async def test_a_widening_adds_viewers_to_the_named_speakers_stamps_alone(
        self, store: ConversationStore
    ) -> None:
        """ADR-0420 §11:3: the viewers join every stamp of a speaker named, and no other.

        A message of two speakers, the owner's and the hub's, widened for the owner alone
        to an entity: the owner's stamp names the entity beside the owner, the hub's is as
        it was, and the answer is ``changed``. Asked again it is ``already_held``, and to
        anyone the owner's stamp becomes anyone's.
        """
        conversation = await _chat(store)
        hubs = Stamp(
            speaker=HUB_ENTITY_ID,
            viewers=Viewers.named((HUB_ENTITY_ID, OWNER_PERSON_ID)),
            sureness=Sureness.NORMAL,
        )
        two = Score.of(*OWNERS_STAMPS.stamps, hubs)
        await store.append_message(
            conversation, NewMessage(author=MessageAuthor.ASSISTANT, text="Two.", score=two)
        )

        added = await store.add_viewers(
            conversation,
            1,
            speakers=_OWNERS,
            viewers=Viewers.named((_ENTITY_VIEWER,)),
            by=OWNER_PERSON_ID,
        )

        assert added == _CHANGED
        wider = Score.of(
            Stamp(
                speaker=OWNER_PERSON_ID,
                viewers=Viewers.named((OWNER_PERSON_ID, _ENTITY_VIEWER)),
                sureness=Sureness.NORMAL,
            ),
            hubs,
        )
        page = await store.transcript(conversation)
        assert page is not None
        assert [one.score for one in page.entries if isinstance(one, TranscriptMessage)] == [wider]
        again = await store.add_viewers(
            conversation,
            1,
            speakers=_OWNERS,
            viewers=Viewers.named((_ENTITY_VIEWER,)),
            by=OWNER_PERSON_ID,
        )
        assert again == _ALREADY_HELD
        assert (
            await store.add_viewers(
                conversation, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
            )
            == _CHANGED
        )
        page = await store.transcript(conversation)
        assert page is not None
        (entry,) = page.entries
        assert isinstance(entry, TranscriptMessage)
        assert entry.score == Score.of(
            Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL),
            hubs,
        )

    async def test_a_widening_reaches_an_unknown_hold_named_as_unknown(
        self, store: ConversationStore
    ) -> None:
        """ADR-0420 §11:3: Unknown is a speaker a widening may name, as any holder is."""
        conversation = await _chat(store)
        await store.append_message(
            conversation,
            NewMessage(
                author=MessageAuthor.USER,
                text="From whom?",
                device_id="phone",
                message_id="m-1",
                score=STRANGERS_STAMPS,
            ),
        )
        assert (
            await store.add_viewers(
                conversation, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
            )
            == _NO_HOLDER_NAMED
        )
        assert (
            await store.add_viewers(
                conversation,
                1,
                speakers=frozenset({UNKNOWN}),
                viewers=Viewers.anyone(),
                by=OWNER_PERSON_ID,
            )
            == _CHANGED
        )
        page = await store.transcript(conversation)
        assert page is not None
        (entry,) = page.entries
        assert isinstance(entry, TranscriptMessage)
        assert entry.score == Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))

    async def test_a_widening_records_no_change_and_every_read_gives_the_wider_score(
        self, store: ConversationStore
    ) -> None:
        """ADR-0458 §7:3, §7:5: no change row, nothing of the widening kept; ADR-0420 §11:3:
        no record built from the message changes, its reply and its vouch among them.

        The stream's head does not move, and the message's addition, the transcript, a
        device's change and the export each give the wider score; the reply narrowed to it
        and its vouch are as they were.
        """
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        await store.append_message(conversation, _said("two", message_id="m-2", replies_to=1))
        vouch = await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)
        assert vouch.vouch is not None
        before = await store.changes(after=0)
        reply = (await store.export()).messages[1]

        assert (
            await store.add_viewers(
                conversation, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
            )
            == _CHANGED
        )

        after = await store.changes(after=0)
        assert after.next_after == before.next_after
        assert [one.seq for one in after.changes] == [one.seq for one in before.changes]
        (added,) = [
            one
            for one in after.changes
            if isinstance(one, MessageAddedChange) and one.message.position == 1
        ]
        assert privacy_of(added.message.score).is_anyone
        (seen,) = [
            one
            for one in await _seen_by(store, "phone")
            if isinstance(one, MessageAddedChange) and one.message.position == 1
        ]
        assert seen == added
        exported = await store.export()
        assert privacy_of(exported.messages[0].score).is_anyone
        assert exported.messages[1] == reply
        assert exported.vouches == (vouch.vouch,)

    async def test_a_widening_refuses_a_record_it_does_not_hold_and_writes_nothing(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0458 §7:2: ``no_such_record`` for a message never held, a deleted message's
        marker, and one in a conversation never started or stamped deleted, raising
        nothing; ``no_holder_named`` for a set naming none of its holders, the empty set
        among them. Nothing is written."""
        store = _build(factory, new_id=ScriptedIds(["c", "stamped"]))
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        await store.append_message(conversation, _said("two", message_id="m-2"))
        assert await store.delete_message(conversation, 2) is True
        stamped = (await store.start(score=OWNERS_STAMPS)).id
        assert await store.stamp_deleted(stamped) is True
        before = await store.export()
        changes = await store.changes(after=0)

        for named, position in ((conversation, 3), (conversation, 2), ("never", 1), (stamped, 1)):
            assert (
                await store.add_viewers(
                    named, position, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
                )
                == _NO_SUCH_RECORD
            ), (named, position)
        for speakers in (frozenset(), frozenset({HUB_ENTITY_ID}), frozenset({UNKNOWN})):
            assert (
                await store.add_viewers(
                    conversation,
                    1,
                    speakers=speakers,
                    viewers=Viewers.anyone(),
                    by=OWNER_PERSON_ID,
                )
                == _NO_HOLDER_NAMED
            ), speakers
        assert await store.export() == before
        assert await store.changes(after=0) == changes

    @pytest.mark.parametrize(
        ("speakers", "viewers", "by"),
        [
            pytest.param(
                _OWNERS, Viewers.named((COMMON_PROVIDERS_GROUP_ID,)), OWNER_PERSON_ID, id="group"
            ),
            pytest.param(_OWNERS, "anyone", OWNER_PERSON_ID, id="viewers-not-viewers"),
            pytest.param({OWNER_PERSON_ID}, Viewers.anyone(), OWNER_PERSON_ID, id="a-set"),
            pytest.param(
                frozenset({"person:other"}), Viewers.anyone(), OWNER_PERSON_ID, id="another-person"
            ),
            pytest.param(
                frozenset({COMMON_PROVIDERS_GROUP_ID}),
                Viewers.anyone(),
                OWNER_PERSON_ID,
                id="a-group-speaks",
            ),
            pytest.param(
                frozenset({b"person:owner"}), Viewers.anyone(), OWNER_PERSON_ID, id="bytes-only"
            ),
            pytest.param(
                frozenset({OWNER_PERSON_ID, b"entity:hub"}),
                Viewers.anyone(),
                OWNER_PERSON_ID,
                id="bytes-beside-a-holder",
            ),
            pytest.param(_OWNERS, Viewers.anyone(), b"person:owner", id="by-bytes"),
            pytest.param(_OWNERS, Viewers.anyone(), HUB_ENTITY_ID, id="by-an-entity"),
            pytest.param(_OWNERS, Viewers.anyone(), "owner", id="by-no-identifier"),
        ],
    )
    async def test_a_widenings_malformed_argument_is_refused_before_anything_is_read(
        self, store: ConversationStore, speakers: Any, viewers: Any, by: Any
    ) -> None:
        """ADR-0458 §7:2: viewers naming a group, and a speaker or viewers no stored stamp may
        hold, are the caller's error and no refusal: ``ValueError`` before any I/O, so even
        a conversation never started is not reported, and nothing is written."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        before = await store.export()
        for named in ("never", conversation):
            with pytest.raises(ValueError, match=r"."):
                await store.add_viewers(named, 1, speakers=speakers, viewers=viewers, by=by)
        with pytest.raises(ValueError, match=r"."):
            await store.add_viewers(
                conversation, 0, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
            )
        assert await store.export() == before

    # --- a message's vouch (ADR-0420 §11:6; ADR-0458 §6:2, §6:8, §7:1, §7:5) -----------

    async def test_a_vouch_copies_its_original_and_is_kept_beside_the_transcript(
        self, store: ConversationStore
    ) -> None:
        """ADR-0458 §6:2, §7:1: the vouch keeps the original's position, instant, author,
        device fields and words, with the score handed and ``vouched_from`` the original's
        position; no change is recorded, no transcript, change, untaken or device read
        gives it back, the export carries it beside its original, and the original stays as
        it was. An assistant's message is vouched for as a user's is, its claim not copied.
        """
        conversation = await _chat(store)
        await store.append_message(
            conversation,
            NewMessage(
                author=MessageAuthor.USER,
                text="From whom?",
                device_id="phone",
                message_id="m-1",
                score=STRANGERS_STAMPS,
            ),
        )
        await store.append_message(
            conversation, _answered("Two.", replies_to=None, effect_id="effect-2")
        )
        before = await store.export()
        page = await store.transcript(conversation)
        changes = await store.changes(after=0)
        untaken = await store.untaken_messages(conversation)
        seen = await _entries_seen_by(store, "phone")
        original, answer = (
            TranscriptMessage(
                **{key: held for key, held in dict(one).items() if key != "effect_id"}
            )
            for one in before.messages
        )

        first = await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)
        second = await store.vouch_message(conversation, 2, voucher=OWNER_PERSON_ID)

        expected_first = original.model_copy(
            update={"score": vouched(STRANGERS_STAMPS, OWNER_PERSON_ID), "vouched_from": 1}
        )
        expected_second = answer.model_copy(update={"score": _A_VOUCH, "vouched_from": 2})
        assert first == MessageVouch(vouch=expected_first)
        assert second == MessageVouch(vouch=expected_second)
        assert await store.transcript(conversation) == page
        assert await store.changes(after=0) == changes
        assert await store.untaken_messages(conversation) == untaken
        assert await _entries_seen_by(store, "phone") == seen
        exported = await store.export()
        assert exported.messages == before.messages
        assert exported.vouches == (expected_first, expected_second)
        assert "effect_id" not in exported.vouches[1].model_dump()
        assert exported.vouches[1].model_dump()["vouched_from"] == 2
        assert await store.effect_position(conversation, "effect-2") == 2

    async def test_a_vouch_refuses_a_message_it_does_not_hold_or_one_already_vouched(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0458 §6:8: ``no_such_record`` where no standing message is at the position, a
        marker, a position never held and a conversation never started or stamped among
        them, and ``already_vouched`` where one already has a vouch, writing nothing."""
        store = _build(factory, new_id=ScriptedIds(["c", "stamped"]))
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        await store.append_message(conversation, _said("two", message_id="m-2"))
        assert await store.delete_message(conversation, 2) is True
        stamped = (await store.start(score=OWNERS_STAMPS)).id
        assert await store.stamp_deleted(stamped) is True
        assert (
            await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)
        ).vouch is not None
        before = await store.export()
        changes = await store.changes(after=0)

        refused = MessageVouch(refusal=VouchRefusal.NO_SUCH_RECORD)
        for named, position in ((conversation, 3), (conversation, 2), ("never", 1), (stamped, 1)):
            assert await store.vouch_message(named, position, voucher=OWNER_PERSON_ID) == refused, (
                named,
                position,
            )
        assert await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID) == MessageVouch(
            refusal=VouchRefusal.ALREADY_VOUCHED
        )
        assert await store.export() == before
        assert await store.changes(after=0) == changes

    @pytest.mark.parametrize(
        "voucher",
        [
            pytest.param(None, id="none"),
            pytest.param(b"person:owner", id="bytes"),
            pytest.param("owner", id="no-identifier"),
            pytest.param(HUB_ENTITY_ID, id="an-entity"),
            pytest.param(COMMON_PROVIDERS_GROUP_ID, id="a-group"),
            pytest.param("person:other", id="another-person-no-stamp-may-name"),
        ],
    )
    async def test_a_voucher_no_stored_stamp_may_name_is_refused_before_anything_is_read(
        self, store: ConversationStore, voucher: Any
    ) -> None:
        """ADR-0420 §11:5, ADR-0458 §6:1: the voucher is a person a stored stamp may name as
        its speaker; any other is the caller's error, ``ValueError`` before any I/O, so even
        a conversation never started is not reported, and nothing is written."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        for named in ("never", conversation):
            with pytest.raises(ValueError, match=r"."):
                await store.vouch_message(named, 1, voucher=voucher)
        with pytest.raises(ValueError, match=r"."):
            await store.vouch_message(conversation, 0, voucher=OWNER_PERSON_ID)
        assert (await store.export()).vouches == ()

    async def test_the_store_writes_the_vouched_score_of_the_stored_original_and_no_other(
        self, store: ConversationStore
    ) -> None:
        """ADR-0420 §11:6, ADR-0458 §6:1, ADR-0414 §11:3, §11:4: the vouch's score is
        ``vouched`` of the original's as the step reads it, its viewers unchanged, and the
        member takes no score, so none other can be written: a stranger's message vouched
        for by the owner, an owner's message widened before it is vouched for, and one
        widened after, whose vouch keeps the viewers it was written with."""
        conversation = await _chat(store)
        await store.append_message(
            conversation,
            NewMessage(
                author=MessageAuthor.USER,
                text="From whom?",
                device_id="phone",
                message_id="m-1",
                score=STRANGERS_STAMPS,
            ),
        )
        await store.append_message(conversation, _said("two", message_id="m-2"))
        await store.append_message(conversation, _said("three", message_id="m-3"))
        assert "voucher" in inspect.signature(store.vouch_message).parameters
        assert "score" not in inspect.signature(store.vouch_message).parameters
        to_an_entity = Viewers.named((_ENTITY_VIEWER,))
        await store.add_viewers(
            conversation, 2, speakers=_OWNERS, viewers=to_an_entity, by=OWNER_PERSON_ID
        )
        before = {one.position: one.score for one in (await store.export()).messages}

        for position in (1, 2, 3):
            answer = await store.vouch_message(conversation, position, voucher=OWNER_PERSON_ID)
            assert answer.vouch is not None
            assert answer.vouch.score == vouched(before[position], OWNER_PERSON_ID), position
            assert privacy_of(answer.vouch.score) == privacy_of(before[position]), position
        await store.add_viewers(
            conversation, 3, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
        )

        exported = await store.export()
        assert [one.score for one in exported.vouches] == [
            vouched(before[position], OWNER_PERSON_ID) for position in (1, 2, 3)
        ]
        assert exported.vouches[0].score == Score.of(
            Stamp(
                speaker=OWNER_PERSON_ID,
                viewers=Viewers.named((OWNER_PERSON_ID,)),
                sureness=Sureness.NORMAL,
            )
        )

    async def test_a_message_the_voucher_may_not_see_is_answered_as_never_written(
        self, store: ConversationStore
    ) -> None:
        """ADR-0414 §11:1: a person vouches only for what they may see. Where a stamp's named
        viewers lack the voucher, ``vouched`` refuses, and the member answers
        ``no_such_record``, writing nothing, before it would tell of a vouch already held."""
        conversation = await _chat(store)
        await store.append_message(
            conversation,
            NewMessage(author=MessageAuthor.ASSISTANT, text="Not yours.", score=_AN_ENTITYS),
        )
        before = await store.export()

        answer = await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)

        assert answer == MessageVouch(refusal=VouchRefusal.NO_SUCH_RECORD)
        assert await store.export() == before

    async def test_deleting_a_message_deletes_its_vouch_in_the_same_step(
        self, store: ConversationStore
    ) -> None:
        """ADR-0458 §7:5: no copy of words the person deleted stays; the message can no
        longer be vouched for, and a vouch of another message stands."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        await store.append_message(conversation, _said("two", message_id="m-2"))
        await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)
        kept = (await store.vouch_message(conversation, 2, voucher=OWNER_PERSON_ID)).vouch

        assert await store.delete_message(conversation, 1) is True

        assert (await store.export()).vouches == (kept,)
        assert await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID) == MessageVouch(
            refusal=VouchRefusal.NO_SUCH_RECORD
        )

    async def test_a_conversation_stamped_or_dropped_takes_its_vouches_with_it(
        self, factory: ConversationStoreFactory
    ) -> None:
        """ADR-0458 §7:5: ``stamp_deleted`` and ``drop_if_eligible`` drop a conversation's
        vouches with it, so none is left for a conversation minted later to inherit."""
        clock = MovableClock()
        store = _build(factory, now=clock, new_id=ScriptedIds(["c", "c"]))
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)

        assert await store.stamp_deleted(conversation) is True
        assert (await store.export()).vouches == ()
        clock.advance(_GRACE)
        assert await store.drop_if_eligible(conversation) is True
        again = await store.start(score=OWNERS_STAMPS)
        assert again.id == conversation
        await store.append_message(again.id, _said("one again", message_id="m-1"))

        assert (await store.export()).vouches == ()
        assert (await store.vouch_message(again.id, 1, voucher=OWNER_PERSON_ID)).vouch is not None

    async def test_two_vouches_of_one_message_at_once_write_one(
        self, store: ConversationStore
    ) -> None:
        """ADR-0458 §6:8 under the per-conversation exclusion: one vouch is written and the
        other call is answered ``already_vouched``."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))

        answers = await asyncio.gather(
            store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID),
            store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID),
        )

        assert sorted(str(one.refusal) for one in answers) == ["None", "already_vouched"]
        assert len((await store.export()).vouches) == 1

    async def test_a_widening_of_the_original_changes_no_vouch(
        self, store: ConversationStore
    ) -> None:
        """ADR-0420 §11:3: a widening changes no record built from the message."""
        conversation = await _chat(store)
        await store.append_message(conversation, _said("one", message_id="m-1"))
        vouch = (await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)).vouch
        await store.add_viewers(
            conversation, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
        )
        assert (await store.export()).vouches == (vouch,)

    # --- bound: widening, vouching and the names a read leaves out (ADR-0458 §7:2, §7:4) --

    @pytest.mark.parametrize("sight_name", [*SIGHTS, *_OWNERS_ACTS])
    async def test_a_bound_store_widens_and_vouches_as_holding_only_what_it_sees(
        self, sight_store_factory: SightStoreFactory, keep_only: KeepOnly, sight_name: str
    ) -> None:
        """ADR-0383 §7:5, §8:2, §9:3; ADR-0458 §7:2, §6:8: for every sight, both members
        answer every position of every conversation, one never started among them, as the
        same store holding only what the sight sees: a message, a marker or a conversation
        it does not hold as never written, ``no_such_record``, and what it holds widened and
        vouched for alike; then, what the writes made held as the sight holds it, every read
        in the battery answers alike."""
        sight = _SIGHTS_AND_OWNERS_ACTS[sight_name]
        made = []
        for _ in range(2):
            clock = MovableClock()
            built = sight_store_factory(
                SightMode.WITHHOLD, now=clock, new_id=ScriptedIds(list(_SCORE_CONVERSATIONS))
            )
            await _vouch_history(built, clock)
            made.append(built)
        bound_store, holding_only = made
        keep_only(holding_only, sight)
        bound = bound_store.bound(sight)
        targets = [(one, at) for one in (*_SCORE_CONVERSATIONS, _NEVER) for at in range(1, 13)]
        for named, position in targets:
            assert await bound.vouch_message(
                named, position, voucher=OWNER_PERSON_ID
            ) == await holding_only.vouch_message(named, position, voucher=OWNER_PERSON_ID), (
                named,
                position,
            )
        speakers: frozenset[Speaker] = frozenset(
            {OWNER_PERSON_ID, UNKNOWN, HUB_ENTITY_ID, AN_ENTITY}
        )
        for named, position in targets:
            widened = [
                await one.add_viewers(
                    named,
                    position,
                    speakers=speakers,
                    viewers=Viewers.named((AN_ENTITY,)),
                    by=OWNER_PERSON_ID,
                )
                for one in (bound, holding_only)
            ]
            assert widened[0] == widened[1], (named, position)
        # A vouch the writes made may be one the sight does not hold, its derived home
        # another than its original's for a sight by a domain: held as the store would
        # hold only what the sight sees, after the writes too.
        keep_only(holding_only, sight)
        await assert_answers_alike(bound, holding_only, _score_battery())

    @pytest.mark.parametrize(
        "sight_name", ["owners-work-with-an-unidentified-sender", "owners-work-in-a-default-chat"]
    )
    async def test_a_bound_store_answers_already_vouched_of_a_vouch_its_sight_does_not_hold(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """ADR-0383 §7:11, ADR-0458 §6:8, as the coordinator ruled on the pre-review's M1:
        whether a message already has a vouch is a write's own check over every record the
        store holds. The owner's message vouched for by the owner, then widened to anyone,
        whose vouch keeps the owner's viewers (ADR-0420 §11:3): a work of the owner's whose
        sight holds the message and not the vouch, a bound by an unidentified sender's or a
        ``covers`` bound among its bounds, is answered ``already_vouched``, and nothing is
        written; the answer carries no text of the vouch."""
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["m1"])
        )
        await store.set_my_devices([_PHONE])
        conversation = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(conversation, _said("one", message_id="m-1"))
        assert (await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)).vouch
        await store.add_viewers(
            conversation, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
        )
        sight = SIGHTS[sight_name]
        assert OWNER_PERSON_ID in sight.person_requesters
        bound = store.bound(sight)
        held = await bound.export()
        assert [one.position for one in held.messages] == [1]
        assert held.vouches == ()
        before = await store.export()

        answer = await bound.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)

        assert answer == MessageVouch(refusal=VouchRefusal.ALREADY_VOUCHED)
        assert await store.export() == before

    async def test_a_bound_store_writes_nothing_past_a_vouch_it_does_not_hold(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0383 §7:5, ADR-0458 §7:5: a widening of the original leaves its vouch as it
        was (ADR-0420 §11:3), so an unidentified sender's work holds the owner's message
        widened to anyone and not its vouch. Deleting the message would delete the vouch,
        and stamping the conversation would drop it: through that sight neither is done,
        and nothing is written; the owner's work, which holds both, deletes."""
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["w"])
        )
        await store.set_my_devices([_PHONE])
        conversation = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(conversation, _said("one", message_id="m-1"))
        assert (await store.vouch_message(conversation, 1, voucher=OWNER_PERSON_ID)).vouch
        await store.add_viewers(
            conversation, 1, speakers=_OWNERS, viewers=Viewers.anyone(), by=OWNER_PERSON_ID
        )
        unidentified = store.bound(SIGHTS["unidentified-senders-work"])
        assert await unidentified.get(conversation) is not None
        assert (await unidentified.export()).vouches == ()
        before = await store.export()

        assert await unidentified.delete_message(conversation, 1) is False
        assert await unidentified.stamp_deleted(conversation) is False
        assert await store.export() == before
        assert await store.bound(SIGHTS["owners-work"]).delete_message(conversation, 1) is True
        assert (await store.export()).vouches == ()

    async def test_a_bound_read_leaves_out_a_name_of_a_message_it_does_not_hold(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0458 §7:4 (ADR-0420 §6:6): a reply widened past its original, and a reply to
        a marker it does not see, are given by an unidentified sender's work with no
        ``replies_to``, in the transcript, the untaken messages, the change stream and the
        export, a vouch of the reply with them; the owner's work and the unbound store give
        each name as written."""
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["r"])
        )
        await store.set_my_devices([_PHONE])
        conversation = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(conversation, _said("one", message_id="m-1"))
        await store.append_message(conversation, _said("two", message_id="m-2", replies_to=1))
        reply = (await store.export()).messages[1]
        assert (
            await store.add_viewers(
                conversation,
                2,
                speakers=_speakers(reply.score),
                viewers=Viewers.anyone(),
                by=OWNER_PERSON_ID,
            )
            == _CHANGED
        )
        await store.append_message(conversation, _said("three", message_id="m-3"))
        assert await store.delete_message(conversation, 3) is True
        await store.append_message(
            conversation, _to_anyone(MessageAuthor.USER, RecordHome.owners(), "m-4", replies_to=3)
        )
        await store.vouch_message(conversation, 2, voucher=OWNER_PERSON_ID)

        async def names(one: ConversationStore) -> dict[str, list[tuple[int, int | None]]]:
            page = await one.transcript(conversation)
            assert page is not None
            exported = await one.export()
            return {
                "page": [
                    (entry.position, entry.replies_to)
                    for entry in page.entries
                    if isinstance(entry, TranscriptMessage)
                ],
                "untaken": [
                    (entry.position, entry.replies_to)
                    for entry in await one.untaken_messages(conversation)
                ],
                "changes": [
                    (change.message.position, change.message.replies_to)
                    for change in await _all_changes(one)
                    if isinstance(change, MessageAddedChange)
                ],
                "export": [(entry.position, entry.replies_to) for entry in exported.messages],
                "vouches": [(entry.position, entry.replies_to) for entry in exported.vouches],
            }

        whole = {"page": [(1, None), (2, 1), (4, 3)], "vouches": [(2, 1)]}
        for one in (store, store.bound(SIGHTS["owners-work"])):
            found = await names(one)
            assert found["page"] == whole["page"]
            assert found["untaken"] == found["changes"] == found["export"] == whole["page"]
            assert found["vouches"] == whole["vouches"]
        found = await names(store.bound(SIGHTS["unidentified-senders-work"]))
        assert found == {
            "page": [(2, None), (4, None)],
            "untaken": [(2, None), (4, None)],
            "changes": [(2, None), (4, None)],
            "export": [(2, None), (4, None)],
            "vouches": [(2, None)],
        }

    async def test_a_bound_export_gives_a_vouch_only_with_its_original(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0458 §7:4, §7:5: a vouch's position names its original, so a bound export
        gives a vouch only where it holds the vouch by its own score and the original too.

        A vouch keeps its original's viewers (ADR-0414 §11:3), so a sight by privacy holds
        both or neither; a sight by a domain can hold one alone, its score's speakers
        deriving its home: in the owner's conversation, a stranger's message, of the shared
        things, vouched for by the owner, whose vouch is the owner's. The owner's act from
        the owner's domain holds the vouch and not the message, and gives neither; from no
        domain it gives both.
        """
        store = sight_store_factory(
            SightMode.WITHHOLD, now=MovableClock(), new_id=ScriptedIds(["v"])
        )
        await store.set_my_devices([_PHONE])
        conversation = (await store.start(score=OWNERS_STAMPS)).id
        await store.append_message(
            conversation,
            NewMessage(
                author=MessageAuthor.USER,
                text="From whom?",
                device_id="phone",
                message_id="m-1",
                score=STRANGERS_STAMPS,
            ),
        )
        await store.append_message(conversation, _said("two", message_id="m-2"))
        for position in (1, 2):
            assert (
                await store.vouch_message(conversation, position, voucher=OWNER_PERSON_ID)
            ).vouch

        whole = await store.export()
        assert [one.position for one in whole.vouches] == [1, 2]
        assert whole.vouches[0].home == RecordHome.owners()
        assert whole.messages[0].home == RecordHome.shared()
        owners = await store.bound(_OWNERS_ACTS["from-the-owners-domain"]).export()
        assert [one.position for one in owners.messages] == [2]
        assert [one.position for one in owners.vouches] == [2]
        every = await store.bound(_OWNERS_ACTS["from-none"]).export()
        assert [one.position for one in every.vouches] == [1, 2]

    @pytest.mark.parametrize("sight_name", [*SIGHTS, *_OWNERS_ACTS])
    async def test_a_store_holding_vouches_and_widenings_answers_bound_as_holding_only_those(
        self, sight_store_factory: SightStoreFactory, keep_only: KeepOnly, sight_name: str
    ) -> None:
        """§9:3's shared obligation over the vouches and widenings ADR-0458 §2:3 adds.

        The score history, then widenings, replies naming what a sight may not hold, and
        vouches of every privacy (:func:`_vouch_history`); bound to each sight the store
        answers every call in the battery as the same store holding only what the sight
        sees, a vouch held with its original and no name of a record left out (§7:4).
        """
        sight = _SIGHTS_AND_OWNERS_ACTS[sight_name]
        made = []
        for _ in range(2):
            clock = MovableClock()
            built = sight_store_factory(
                SightMode.WITHHOLD, now=clock, new_id=ScriptedIds(list(_SCORE_CONVERSATIONS))
            )
            await _vouch_history(built, clock)
            made.append(built)
        bound_store, holding_only = made
        keep_only(holding_only, sight)
        await assert_answers_alike(bound_store.bound(sight), holding_only, _score_battery())


# --- the history and the battery of ADR-0383 §9:3's obligation ---------------------

#: The conversations the sight history starts, in the order it mints them.
_A, _B, _C, _D, _E = "conv-a", "conv-b", "conv-c", "conv-d", "conv-e"
_SIGHT_CONVERSATIONS: tuple[str, ...] = (_A, _B, _C, _D, _E)

#: An id no conversation carries.
_NEVER = "conv-never"

#: The conversations of the deletion cases, each with the home it is started in.
_DELETIONS: Final[dict[str, RecordHome]] = {
    "del-owners": RecordHome.owners(),
    "del-shared": RecordHome.shared(),
    "rec-owners": RecordHome.owners(),
    "rec-shared": RecordHome.shared(),
}

#: Every sight the suite binds by name: ADR-0383 §9:3's and the owner's.
_SIGHTS_AND_OWNERS_ACTS: Final[dict[str, Sight]] = {**SIGHTS, **_OWNERS_ACTS}

#: The effect records the history's assistant messages are claimed under, and one never.
_SIGHT_EFFECTS: tuple[str, ...] = (
    "effect-a2",
    "effect-a3",
    "effect-b4",
    "effect-g2",
    "effect-never",
)


def _shared_answer(text: str, *, effect_id: str | None = None) -> NewMessage:
    """An assistant's message of the shared things: a work for no one's reply."""
    return NewMessage(
        author=MessageAuthor.ASSISTANT,
        text=text,
        effect_id=effect_id,
        score=message_score(
            home=RecordHome.shared(), placement=OWNERS_SCORE, say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
    )


async def _sight_history(store: ConversationStore, clock: MovableClock) -> None:
    """One history of both homes, every kind of record and change, in one order.

    ``conv-a`` is the owner's and holds the owner's messages and the shared things'
    (a work for no one's reply), a reply, two markers, bookkeeping and claims;
    ``conv-b`` is the shared things' and holds the owner's message too; ``conv-c`` and
    ``conv-d`` are stamped deleted, one of each home; ``conv-e`` is dropped, so its
    deletion names a conversation no row holds. Devices are set on "my devices" and on
    ``conv-b``. The clock moves between acts, so the conversations' activity orders
    them.
    """
    await store.set_my_devices([_PHONE, _WATCH])
    for home in (
        RecordHome.owners(),
        RecordHome.shared(),
        RecordHome.owners(),
        RecordHome.shared(),
        RecordHome.owners(),
    ):
        clock.advance(_MINUTE)
        await store.start(score=placed_home_stamps(home, OWNERS_SCORE))
    owners, shared = RecordHome.owners(), RecordHome.shared()
    await store.append_message(_A, _said("one", message_id="a-1"))
    await store.append_message(_A, _answered("two", effect_id="effect-a2"))
    await store.append_message(_A, _shared_answer("three", effect_id="effect-a3"))
    await store.append_message(_A, _said("four", message_id="a-4", replies_to=1))
    await store.append_message(_A, _shared_answer("five"))
    await store.append_message(_A, _said("six", message_id="a-6"))
    await store.append_message(_A, _said("seven", message_id="a-7"))
    await store.append_message(_A, _shared_answer("eight"))
    assert await store.take_in(_A, positions=[1, 4], activation_id="own") == (1, 4)
    assert await store.delete_message(_A, 5) is True
    assert await store.delete_message(_A, 6) is True
    await store.set_conversation_devices(_B, [_PHONE, _LAPTOP])
    await store.append_message(_B, _homed(MessageAuthor.USER, shared, "b-1"))
    await store.append_message(_B, _homed(MessageAuthor.USER, owners, "b-2"))
    await store.append_message(_B, _homed(MessageAuthor.USER, shared, "b-3"))
    await store.append_message(_B, _shared_answer("four", effect_id="effect-b4"))
    assert await store.take_in(_B, positions=[1, 2], activation_id="other") == (1, 2)
    await store.append_message(_C, _said("gone", message_id="c-1"))
    await store.append_message(_D, _homed(MessageAuthor.USER, shared, "d-1"))
    assert await store.stamp_deleted(_C) is True
    assert await store.stamp_deleted(_D) is True
    assert await store.stamp_deleted(_E) is True
    clock.advance(_DAY)
    assert await store.drop_if_eligible(_E) is True
    clock.advance(_MINUTE)
    await store.mark_active(_B)


#: The conversations the score history starts: the sight history's, then two more.
_F, _G = "conv-f", "conv-g"
_SCORE_CONVERSATIONS: tuple[str, ...] = (*_SIGHT_CONVERSATIONS, _F, _G)

#: A score of an entity's voice, its viewers that entity alone: a message holding it has a
#: privacy naming neither the owner nor anyone (ADR-0442 §14's row A4).
_AN_ENTITYS: Final = Score.of(
    Stamp(speaker=AN_ENTITY, viewers=Viewers.named((AN_ENTITY,)), sureness=Sureness.NORMAL)
)

#: A score of anyone: what a message said in a place set to anyone carries (ADR-0393 §5:1).
_ANYONE_SCORE: Final = Placement()


def _to_anyone(
    author: MessageAuthor, home: RecordHome, message_id: str, *, replies_to: int | None = None
) -> NewMessage:
    """A message of ``author`` in ``home``, scored anyone: a user's from the phone."""
    return rescored(
        _homed(author, home, message_id, replies_to=replies_to), placement=_ANYONE_SCORE
    )


async def _score_history(store: ConversationStore, clock: MovableClock) -> None:
    """The sight history, then messages of every privacy a sight reads (ADR-0420 §6:7).

    Every message of the sight history is the owner's alone to see. ``conv-a``, the
    owner's, gains the owner's message and the shared things' answer, each scored anyone,
    at 9 and 10; ``conv-b``, the shared things', the owner's message scored anyone at 5,
    taken in, and an entity's alone at 6; ``conv-f``, the owner's, a message scored anyone
    at 1, one scored for the owner at 2, and one scored anyone at 3, deleted, so its marker
    keeps that score; and ``conv-g``, the owner's, the owner's message alone at 1 and an
    answer claimed under ``effect-g2`` at 2, so a sight that sees no message of it holds
    it only if it holds every conversation (ADR-0442 §9:2).
    """
    await _sight_history(store, clock)
    owners, shared = RecordHome.owners(), RecordHome.shared()
    clock.advance(_MINUTE)
    await store.append_message(_A, _to_anyone(MessageAuthor.USER, owners, "a-9"))
    await store.append_message(_A, _to_anyone(MessageAuthor.ASSISTANT, shared, ""))
    await store.append_message(_B, _to_anyone(MessageAuthor.USER, owners, "b-5"))
    assert await store.take_in(_B, positions=[5], activation_id="other") == (5,)
    clock.advance(_MINUTE)
    assert (await store.start(score=placed_home_stamps(owners, _OWNERS_PLACED))).id == _F
    await store.append_message(_F, _to_anyone(MessageAuthor.USER, owners, "f-1"))
    await store.append_message(_F, _homed(MessageAuthor.USER, owners, "f-2"))
    await store.append_message(_F, _to_anyone(MessageAuthor.USER, owners, "f-3"))
    assert await store.delete_message(_F, 3) is True
    await store.append_message(
        _B,
        NewMessage(
            author=MessageAuthor.USER,
            text="Only the provider's.",
            device_id="phone",
            message_id="b-6",
            score=_AN_ENTITYS,
        ),
    )
    clock.advance(_MINUTE)
    assert (await store.start(score=placed_home_stamps(owners, _OWNERS_PLACED))).id == _G
    await store.append_message(_G, _homed(MessageAuthor.USER, owners, "g-1"))
    await store.append_message(_G, _answered("two", effect_id="effect-g2"))


async def _vouch_history(store: ConversationStore, clock: MovableClock) -> None:
    """The score history, then the widenings, replies and vouches ADR-0458 §2:3 adds.

    In ``conv-a``, the owner's, a reply scored anyone to the owner's deleted message at 6,
    at 11, and the owner's message at 7 widened to anyone; in ``conv-g``, a reply to its
    owner's message, at 3, narrowed to it and then widened to anyone, so a sight seeing
    anyone holds the conversation through it and not the message it names; and the
    owner's vouches of ``conv-a``'s 1, the owner's alone, and 9, anyone's, and of
    ``conv-f``'s 2, the owner's alone, each ``vouched`` of its original as the store makes
    it.
    """
    await _score_history(store, clock)
    owners = RecordHome.owners()
    anyone = Viewers.anyone()
    await store.append_message(_A, _to_anyone(MessageAuthor.USER, owners, "a-11", replies_to=6))
    exported = await store.export()
    scored = {(one.conversation_id, one.position): one.score for one in exported.messages}
    assert (
        await store.add_viewers(
            _A, 7, speakers=_speakers(scored[_A, 7]), viewers=anyone, by=OWNER_PERSON_ID
        )
    ).kind is ViewersAddedKind.CHANGED
    await store.append_message(_G, _said("three", message_id="g-3", replies_to=1))
    reply = (await store.export()).messages
    (g3,) = [one for one in reply if (one.conversation_id, one.position) == (_G, 3)]
    assert (
        await store.add_viewers(
            _G, 3, speakers=_speakers(g3.score), viewers=anyone, by=OWNER_PERSON_ID
        )
    ).kind is ViewersAddedKind.CHANGED
    for conversation, position in ((_A, 1), (_A, 9), (_F, 2)):
        vouch = await store.vouch_message(conversation, position, voucher=OWNER_PERSON_ID)
        assert vouch.vouch is not None


def _score_battery() -> list[ReadCall[ConversationStore]]:
    """The battery, over the score history's conversations and its longer stream."""
    return _sight_battery(conversations=_SCORE_CONVERSATIONS, changes=60)


def _on(member: str, *args: Any, **kwargs: Any) -> Callable[[ConversationStore], Any]:
    """Call ``member`` with these arguments on whichever store a read is made on."""
    return lambda store: getattr(store, member)(*args, **kwargs)


def _named(member: str, *args: Any, **kwargs: Any) -> ReadCall[ConversationStore]:
    """One call of a read member, named for the failure message by its arguments."""
    shown = ", ".join([*(repr(one) for one in args), *(f"{k}={v!r}" for k, v in kwargs.items())])
    return ReadCall(f"{member}({shown})", _on(member, *args, **kwargs))


def _sight_battery(
    *, conversations: tuple[str, ...] = _SIGHT_CONVERSATIONS, changes: int = 40
) -> list[ReadCall[ConversationStore]]:
    """Every read member, with the arguments that reach its pages, cursors and absence."""
    ids = [*conversations, _NEVER]
    calls: list[ReadCall[ConversationStore]] = [
        _named("export"),
        _named("my_devices"),
        _named("recent"),
        _named("recent", limit=2, offset=1),
        *(_named("recent", limit=1, offset=offset) for offset in range(4)),
        _named("stamped_conversation_ids"),
        _named("stamped_conversation_ids", limit=1),
        _named("stamped_conversation_ids", after_id=_C),
        _named("conversations_awaiting"),
        _named("conversations_awaiting", limit=1),
        _named("conversations_awaiting", after_id=_A),
        _named("changes", after=0, conversation_ids=[_A]),
        _named("changes", after=0, conversation_ids=[_B, _NEVER]),
        *(_named("changes", after=after, limit=2) for after in range(changes)),
        _named("changes", after=0),
    ]
    for one in ids:
        calls += [
            _named("get", one),
            _named("transcript", one),
            _named("transcript", one, limit=1),
            _named("transcript", one, limit=2),
            _named("transcript", one, before=4, limit=2),
            _named("transcript", one, before=2),
            _named("conversation_devices", one),
            _named("untaken_messages", one),
            _named("untaken_messages", one, limit=1),
            _named("taken_in", one, positions=list(range(1, 10))),
            *(_named("effect_position", one, effect) for effect in _SIGHT_EFFECTS),
        ]
    for device in ("phone", "watch", "laptop", "never"):
        calls += [
            _named("device_changes", device, after=0),
            _named("device_changes", device, after=0, limit=1),
            _named("device_conversations", device),
            _named("device_conversations", device, limit=1, offset=1),
        ]
    return calls
