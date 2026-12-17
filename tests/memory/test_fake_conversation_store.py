"""The canonical FakeConversationStore passes the shared conformance suite.

This is what lets other subsystems trust
``ai_assistant.testing.FakeConversationStore`` as a stand-in for a real store: it
is held to the same contract as ``SqliteConversationStore``.
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from conversation_store_contract import (
    ConversationStoreContract,
    ConversationStoreFactory,
    KeepOnly,
    MovableClock,
    SightStoreFactory,
)

from ai_assistant.core.errors import ConversationStoreError, UnknownConversationError
from ai_assistant.core.types import (
    ConversationDeletedChange,
    ConversationStartedChange,
    DevicesChangedChange,
    MessageAddedChange,
    MessageDeletedChange,
    ScoreSightMode,
    SightMode,
    SightReader,
    TranscriptMessage,
)
from ai_assistant.testing import FakeConversationStore
from ai_assistant.testing.cancellation import SuspendedMidWrite, settle
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from ai_assistant.core.protocols import ConversationStore
    from ai_assistant.core.types import ChatChange, Sight
    from ai_assistant.testing.cancellation import SuspendedCall

#: The fake's own defaults, restated here rather than imported: the suite asserts
#: the store *behaves* to these figures, so a default changed without this test
#: noticing is exactly the drift worth failing on.
_PURGE_DEFAULT = 100


def _fixed_now() -> datetime:
    return datetime(2026, 6, 1, tzinfo=UTC)


class TestFakeConversationStoreContract(ConversationStoreContract):
    """Runs FakeConversationStore through the shared ConversationStore suite."""

    @pytest.fixture
    def store(self) -> ConversationStore:
        return FakeConversationStore(now=_fixed_now)

    @pytest.fixture
    def defaults(self) -> tuple[ConversationStore, MovableClock]:
        clock = MovableClock()
        return FakeConversationStore(now=clock), clock

    @pytest.fixture
    def factory(self) -> ConversationStoreFactory:
        def build(
            *,
            now: Callable[[], datetime],
            new_id: Callable[[], str],
            retention: timedelta | None,
            tombstone_grace: timedelta,
            purge_batch: int,
        ) -> ConversationStore:
            return FakeConversationStore(
                now=now,
                new_id=new_id,
                retention=retention,
                tombstone_grace=tombstone_grace,
                purge_batch=purge_batch,
            )

        return build

    @pytest.fixture
    def purge_default(self) -> int:
        return _PURGE_DEFAULT

    @pytest.fixture
    def sight_store_factory(self) -> SightStoreFactory:
        def build(
            mode: SightMode,
            *,
            now: Callable[[], datetime],
            new_id: Callable[[], str],
            score_mode: ScoreSightMode = ScoreSightMode.COUNT,
        ) -> ConversationStore:
            return FakeConversationStore(
                now=now, new_id=new_id, sight_mode=mode, score_mode=score_mode
            )

        return build

    @pytest.fixture
    def keep_only(self) -> KeepOnly:
        return _keep_only

    @contextlib.asynccontextmanager
    async def store_suspended_mid_write(
        self,
    ) -> AsyncIterator[SuspendedMidWrite[ConversationStore]]:
        """The fake models the resource it does not really own (ADR-0060 §3).

        Dicts need no serialising, so without this the canonical fake could only opt
        out — and ADR-0060's case would run solely against the ``sqlite3`` store,
        the implementation that already holds the invariant. Every mutation passes
        through the *one* modelled resource, so ``arm`` ignores which operation it
        is handed: the parametrised cases (#370) exercise the same ``held()`` path
        here and earn their keep on the ``sqlite3`` store, where each operation is a
        separate lock site. Nothing to dispose of, hence the bare yield.
        """
        store = FakeConversationStore(now=_fixed_now)
        yield SuspendedMidWrite(
            store=store,
            log=store.resource_log,
            arm=lambda _operation: store.suspend_next_operation(),
        )

    @contextlib.asynccontextmanager
    async def store_suspended_at_its_first_await(
        self,
    ) -> AsyncIterator[tuple[ConversationStore, Callable[[str], SuspendedCall]]]:
        """The same modelled resource, read for ADR-0065's position instead.

        One hook serves both clauses here because the fake's resource sits exactly at
        the boundary they share: every method enters it before it observes any
        argument, so the armed suspension *is* the call's first ``await``. ``arm``
        ignores the operation for the reason it does above — one modelled resource
        serves every call.
        """
        store = FakeConversationStore(now=_fixed_now)
        yield store, lambda _operation: store.suspend_next_operation()


async def test_no_lock_is_kept_for_a_conversation_the_store_does_not_hold() -> None:
    """#453: every call against an id that names nothing used to leave a lock behind.

    ``_exclusive`` takes the lock *before* checking whether the id exists — which it
    must, or a concurrent ``stamp_deleted`` and ``record_turn`` could both observe the
    conversation as live — so the entry was created for a typo, a dropped
    conversation and a refused write alike, and ``_locks`` grew without bound in a
    long-running or fuzzing process. Read off the dict because there is nowhere else
    the leak is observable: every one of these calls is a no-op or an error either
    way, which is exactly why it went unnoticed.
    """
    store = FakeConversationStore(now=_fixed_now, tombstone_grace=timedelta(hours=1))

    assert await store.stamp_deleted("nobody") is False
    assert await store.drop_if_eligible("nobody") is False
    assert (
        await store.record_turn("nobody", episode_id="activation:a-1", occurred_at=_fixed_now())
        is None
    )
    with pytest.raises(UnknownConversationError):
        await store.mark_active("nobody")

    assert store._locks == {}


async def test_no_lock_is_kept_for_a_conversation_that_was_dropped() -> None:
    """The other half: a conversation that really existed and then went away."""
    clock = MovableClock()
    grace = timedelta(hours=1)
    store = FakeConversationStore(now=clock, tombstone_grace=grace)

    conversation = await store.start(score=OWNERS_STAMPS)
    await store.record_turn(conversation.id, episode_id="activation:a-1", occurred_at=clock())
    assert await store.stamp_deleted(conversation.id) is True
    clock.advance(grace)
    assert await store.drop_if_eligible(conversation.id) is True

    assert store._locks == {}


async def test_the_exclusion_hands_one_lock_to_every_caller_of_one_id() -> None:
    """Discarding the entry must not hand a late arrival a lock of its own.

    This is the failure the fix had to avoid, and the one thing this fake must not
    have: an exclusion that goes on being *acquired* while silently ceasing to
    *exclude*. A **queue** is what makes it observable, so the case builds one —
    a caller inside, a second waiting behind it, and only then a third arriving
    after the first has left. An implementation that popped the entry as soon as
    its first holder departed would mint a second lock for that third caller, which
    would enter beside the second rather than queue behind it.

    Driven through ``_exclusive`` directly: it is a private seam, but the property
    is about lock *identity* across arrivals and there is no public surface on which
    to observe it — every mutation acquires and releases within one call.
    """
    store = FakeConversationStore(now=_fixed_now)
    inside: list[str] = []
    gates = {name: asyncio.Event() for name in ("first", "second", "third")}

    async def mutate(name: str) -> None:
        async with store._exclusive("c-1"):
            inside.append(name)
            await gates[name].wait()

    first = asyncio.ensure_future(mutate("first"))
    await settle()
    second = asyncio.ensure_future(mutate("second"))
    await settle()
    assert inside == ["first"], "the second caller must queue, not run beside the first"

    gates["first"].set()
    await settle()
    assert inside == ["first", "second"], "the second caller should have been let through"

    third = asyncio.ensure_future(mutate("third"))
    await settle()
    assert inside == ["first", "second"], (
        "a third caller arriving after the first left was handed its own lock and ran "
        "inside the exclusion beside the second — the exclusion has stopped excluding"
    )

    for name in ("second", "third"):
        gates[name].set()
        await settle()
    await asyncio.gather(first, second, third)

    assert store._locks == {}, "and nothing is left behind once nobody holds it"


async def test_the_fake_refuses_a_clock_that_is_not_a_conforming_reading() -> None:
    """A fake looser than the contract certifies consumers a real store rejects.

    ``ConversationStoreError``, not the raw ``ValueError`` ``core`` raises, because
    that is what the persistent store raises at the same seam (ADR-0026 §4, §7).
    """
    store = FakeConversationStore(now=lambda: datetime(2026, 6, 1))  # noqa: DTZ001 — the point

    with pytest.raises(ConversationStoreError):
        await store.start(score=OWNERS_STAMPS)


def _keep_only(store: ConversationStore, sight: Sight) -> None:
    """Make the fake hold only what ``sight`` sees, as though nothing else was written.

    The ``KeepOnly`` the shared suite asks of each implementation, written against the
    fake's own state and decided by the one predicate (ADR-0420 §6:7, ADR-0442 §9:2):
    every message or marker ``sight`` does not see by its stamps goes, with its
    bookkeeping, claims and changes; a conversation goes unless the sight holds it by
    itself (:meth:`~ai_assistant.core.types.Sight.holds_conversation`) or, where it holds
    one so, through a message of it it sees, judged before anything goes; a deletion goes
    unless the sight holds a conversation of the home kept beside it, whether or not its
    conversation stands (ADR-0389 §3:2, ADR-0442 §9:5). Every device row goes, a start is
    recorded with no devices and a deletion with no readers (ADR-0383 §3:3), save for the
    owner's sight, which keeps "my devices" and the device rows of each conversation kept
    (ADR-0389 §2:1). The counter is left as it is (ADR-0383 §8:5).
    """
    assert isinstance(store, FakeConversationStore)
    owners = sight.reader is SightReader.OWNERS_ACT
    kept_conversations = {
        conversation_id
        for conversation_id, conversation in store._conversations.items()
        if sight.holds_conversation(conversation.home)
        or (
            sight.holds_by_its_messages
            and any(
                sight.sees(store._message_score(conversation_id, position))
                for position in store._messages.get(conversation_id, {})
            )
        )
    }
    kept_messages = {
        (conversation_id, position)
        for conversation_id, held in store._messages.items()
        for position in held
        if sight.sees(store._message_score(conversation_id, position))
    }
    for conversation_id in list(store._conversations):
        if conversation_id not in kept_conversations:
            del store._conversations[conversation_id]
            store._clear_chat_of(conversation_id)
    for conversation_id, held in store._messages.items():
        for position in list(held):
            if (conversation_id, position) not in kept_messages:
                _forget_message(store, conversation_id, position)
    _forget_names(store, sight)
    store._changes[:] = [
        one.model_copy(update={"devices": ()})
        if isinstance(one, ConversationStartedChange) and not owners
        else one
        for one in store._changes
        if _kept(store, one, sight)
    ]
    if owners:
        return
    store._shared.my_devices = ()
    for conversation_id in store._devices:
        store._devices[conversation_id] = ()
    for seq in store._deleted_ends:
        store._deleted_ends[seq] = ()


def _forget_message(store: FakeConversationStore, conversation_id: str, position: int) -> None:
    """Remove one message or marker from the fake, with its bookkeeping and claims."""
    del store._messages[conversation_id][position]
    store._marker_homes[conversation_id].pop(position, None)
    store._marker_scores[conversation_id].pop(position, None)
    store._taken[conversation_id].pop(position, None)
    sent, claimed = store._sent[conversation_id], store._claimed[conversation_id]
    for sent_key in [key for key, at in sent.items() if at == position]:
        del sent[sent_key]
    for claim in [key for key, at in claimed.items() if at == position]:
        del claimed[claim]


def _forget_names(store: FakeConversationStore, sight: Sight) -> None:
    """Leave out every name of a record no longer held, and every vouch not held (§7:4).

    ADR-0458 §7:4: a kept message's ``replies_to`` naming a position left with no record
    names nothing, its addition's copy with it; a vouch is kept where ``sight`` sees it by
    its own score and its original is kept (§7:5).
    """

    def named(message: TranscriptMessage) -> TranscriptMessage:
        held = store._messages.get(message.conversation_id, {})
        if message.replies_to is None or message.replies_to in held:
            return message
        return message.model_copy(update={"replies_to": None})

    for held in store._messages.values():
        for position, one in held.items():
            if isinstance(one, TranscriptMessage):
                held[position] = named(one)
    store._changes[:] = [
        one.model_copy(update={"message": named(one.message)})
        if isinstance(one, MessageAddedChange)
        else one
        for one in store._changes
    ]
    for conversation_id, vouches in store._vouches.items():
        held = store._messages.get(conversation_id, {})
        for position in list(vouches):
            if position in held and sight.sees(vouches[position].score):
                vouches[position] = named(vouches[position])
            else:
                del vouches[position]


def _kept(store: FakeConversationStore, change: ChatChange, sight: Sight) -> bool:
    """Whether a store holding only what is left would have recorded ``change``."""
    if isinstance(change, ConversationDeletedChange):
        return sight.holds_conversation(store._deleted_homes.get(change.seq))
    owners = sight.reader is SightReader.OWNERS_ACT
    if isinstance(change, DevicesChangedChange) and (not owners or change.conversation_id is None):
        return owners
    conversation_id = change.conversation_id
    if conversation_id not in store._conversations:
        return False
    if isinstance(change, MessageAddedChange):
        return change.message.position in store._messages[conversation_id]
    if isinstance(change, MessageDeletedChange):
        return change.marker.position in store._messages[conversation_id]
    return True
