"""ADR-0395 §3, §4:1 at the hub chat's transcript: one decision for a message's say and level.

A message a person says is given its say and level as it arrives, at the transcript write,
from its sender as the links then read it (``message_said``), and the conversation store
keeps them on the stored message. The input that takes it in records exactly those: the
stored message and the recorded one carry the same, decided once, whatever the links read
by the time the reader takes it in. A message the work sends carries the work's say and
level when written (§5:6). Nothing reads either to decide what a pass is shown (§6:1).
"""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import product
from typing import TYPE_CHECKING, Final

from identity_support import owners_identities
from test_chat_reader import _answered, _conversation, _episodes, _harness, _messages, _said
from test_engine import AT
from understanding_support import recall_stage

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    InputSender,
    MessageAuthor,
    PeopleSet,
    Placement,
    RecordHome,
    Say,
    Sureness,
    TranscriptMessage,
    Viewers,
    converted_score,
    holders_of,
    lowest_sureness,
    narrowed_to,
    with_hubs_stamp,
)
from ai_assistant.orchestration.conversations import WIDEST_STAMPS
from ai_assistant.orchestration.engine import _chat_recorded
from ai_assistant.orchestration.work_facts import chat_account
from ai_assistant.testing import OWNERS_SCORE, FakeConversationStore, FakeMemoryStore
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import message_score

if TYPE_CHECKING:
    from ai_assistant.core.types import LevelField, SayField
    from ai_assistant.testing import FakeIdentityStore

#: The device the chat reader's harness writes from.
_PHONE: Final = "phone"


async def _lower(store: FakeIdentityStore, level: Sureness) -> None:
    account = chat_account(_PHONE)
    assert account is not None
    link = await store.find_link(account)
    assert link is not None
    await store.lower(link.id, level, by=OWNER_PERSON_ID)


async def test_the_stored_message_and_the_recorded_one_carry_the_same() -> None:
    """§3's first row: the owner's message is the owner's say at its sender's level, on
    the transcript and on the input that takes it in alike."""
    harness = _harness()
    conversation = await _conversation(harness)

    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    written = await _answered(harness, conversation, 1)

    (stored,) = [one for one in written if one.author is MessageAuthor.USER]
    assert stored.say == Say.owner()
    assert isinstance(stored.level, Sureness)
    (episode,) = await _episodes(harness.memory)
    processing = episode.processing_record
    assert processing is not None
    (sender,) = processing.trigger.senders
    # ADR-0418 §5:6: a sender's level is read from its input's score.
    assert stored.level == lowest_sureness(processing.trigger.score, sender.speaker)
    assert (processing.trigger.say, processing.trigger.level) == (stored.say, stored.level)


async def test_a_message_from_a_device_no_link_ties_is_a_strangers_at_none() -> None:
    """§3's second row: a message whose writer code does not establish carries a
    stranger's say at none, stored and recorded alike."""
    harness = _harness(identities=None)
    conversation = await _conversation(harness)

    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    written = await _answered(harness, conversation, 1)

    (stored,) = [one for one in written if one.author is MessageAuthor.USER]
    assert (stored.say, stored.level) == (Say.a_stranger(), Sureness.NONE)
    (episode,) = await _episodes(harness.memory)
    processing = episode.processing_record
    assert processing is not None
    assert (processing.trigger.say, processing.trigger.level) == (Say.a_stranger(), Sureness.NONE)


async def test_a_strangers_work_that_read_the_owners_record_stays_a_strangers_at_none() -> None:
    """ADR-0434 §3:1: a
    stranger's work, at none, whose run of recall read a record of the owner's, stands at
    none, so its episode takes the recalled item's score in with the owner's stamp held as
    Unknown at the same viewers (ADR-0417 §2:3). Its say and level stay the work's, a
    stranger's at none (ADR-0395 §5:6), its home stays where it was, the shared things
    (ADR-0431 §2:3); the item keeps the owner's score whole.

    The owner's record is placed for anyone: a stranger's work, an ``anyone`` bound alone
    from ADR-0420's PI-a, holds a record of anyone (ADR-0442 §14's row A1) and no narrower
    one, which a store built to withhold, as production's is, never gave it on ``main``
    either (ADR-0420 §6:10). The episode stays narrowed to the owner alone, as its own
    input's place has it."""
    store = FakeMemoryStore(now=lambda: AT)
    await store.add(
        memory("m-owners", "camping trip with Ada", placement=Placement(), say=Say.owner())
    )
    harness = _harness(identities=None, memory=store, recall=recall_stage(store))
    conversation = await _conversation(harness)

    await harness.engine.write_message(conversation, message=_said("m-1", "camping trip"))
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(store)
    processing = episode.processing_record
    assert processing is not None
    assert processing.recall is not None
    (item,) = processing.recall.items
    assert item.id == "m-owners"
    assert holders_of(item.score) == {OWNER_PERSON_ID}
    assert (episode.say, episode.level, episode.home) == (
        Say.a_stranger(),
        Sureness.NONE,
        RecordHome.shared(),
    )
    assert OWNER_PERSON_ID not in holders_of(episode.score)
    assert episode.placement.reach == PeopleSet.owner()


async def test_the_decision_is_made_once_as_the_message_arrives() -> None:
    """§3:1: fixed when it arrives. A link lowered after the write and before the reader
    takes the message in changes neither the stored message's level nor the input's: the
    input records what the transcript holds. The message is written with no reader
    running, and taken in by an engine built after the link was lowered, over the same
    stores, so nothing of the order is left to timing."""
    identities = owners_identities()
    conversations = FakeConversationStore(now=lambda: AT)
    memory = FakeMemoryStore(now=lambda: AT)
    before = _harness(store=conversations, memory=memory, identities=identities, chat_reader=False)
    conversation = await _conversation(before)
    await before.engine.write_message(conversation, message=_said("m-1", "hi"))
    await before.engine.aclose()
    (waiting,) = await conversations.untaken_messages(conversation)
    await _lower(identities, Sureness.WEAK)

    after = _harness(store=conversations, memory=memory, identities=identities)
    await after.engine.start()
    await _answered(after, conversation, 1)

    assert waiting.level is Sureness.NORMAL
    (episode,) = await _episodes(memory)
    processing = episode.processing_record
    assert processing is not None
    (sender,) = processing.trigger.senders
    # ADR-0439 §8: the trigger's score is the message's as it arrived, nothing added;
    # the input records what the transcript holds, the owner at normal.
    assert processing.trigger.score.model_dump_json() == waiting.score.model_dump_json()
    assert lowest_sureness(processing.trigger.score, sender.speaker) is Sureness.NORMAL
    assert (processing.trigger.say, processing.trigger.level) == (waiting.say, waiting.level)
    # ADR-0439 §8: the stored record's derived facts read its scores alone, so they
    # show the arrival's level; the take-in level, weak, is the live work's, unstored, and
    # reaches the episode only through what the work wrote at it.
    assert processing.facts.level is Sureness.NORMAL
    assert episode.level is Sureness.WEAK


async def test_the_works_reply_carries_the_works_say_and_level_when_written() -> None:
    """§5:6: a message a work sends takes the work's say and level when written: here the
    owner's at the level its input arrived at."""
    harness = _harness()
    conversation = await _conversation(harness)

    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    written = await _answered(harness, conversation, 1)

    (said,) = [one for one in written if one.author is MessageAuthor.USER]
    (reply,) = [one for one in written if one.author is MessageAuthor.ASSISTANT]
    assert (reply.say, reply.level) == (said.say, said.level)
    stored = await _messages(harness.conversation_store, conversation)
    assert [(one.say, one.level) for one in stored] == [(said.say, said.level)] * 2


def test_the_recorded_message_takes_the_stored_messages_say_and_level() -> None:
    """§3:1, §4:2: the message an input holding it records carries exactly the say and
    level the transcript holds, never one decided again from the sender read at take-in:
    here the stored message's, though its sender as read now is the owner at normal."""
    stored = TranscriptMessage(
        conversation_id="c-1",
        position=1,
        written_at=datetime(2026, 11, 30, 9, tzinfo=UTC),
        author=MessageAuthor.USER,
        # ADR-0417 §9: a stranger's message derives the shared things as its home.
        score=message_score(
            home=RecordHome.shared(),
            placement=OWNERS_SCORE,
            say=Say.a_stranger(),
            level=Sureness.NONE,
        ),
        text="hi",
        device_id=_PHONE,
        message_id="m-1",
    )
    recorded = _chat_recorded(stored, InputSender(speaker=OWNER_PERSON_ID))

    assert (recorded.say, recorded.level) == (Say.a_stranger(), Sureness.NONE)
    assert recorded.sender == InputSender(speaker=OWNER_PERSON_ID)


def test_a_message_is_measured_at_the_widest_score_a_write_carries() -> None:
    """ADR-0417 §6's row: a message is fitted before the write that records it fixes its
    score, so it is measured at a score that costs no less than any a write may carry."""
    says: tuple[SayField, ...] = (
        Say.owner(),
        Say.a_stranger(),
        Say.owner_with_a_stranger(),
        ADDS_NO_ONE,
    )
    levels: tuple[LevelField, ...] = (
        Sureness.WEAK,
        Sureness.NORMAL,
        Sureness.STRONG,
        Sureness.NONE,
        LOWERS_NOTHING,
    )
    widest = len(WIDEST_STAMPS.model_dump_json())
    # A reply is narrowed to the replied message's privacy (ruling A1, `narrowed_to`):
    # in this build a message's is anyone or the owner alone.
    replied = (Viewers.anyone(), Viewers.named((OWNER_PERSON_ID,)))
    for say, level, placement in product(says, levels, (Placement(), OWNERS_SCORE)):
        score = converted_score(say, level, placement)
        for carried in (score, *(narrowed_to(score, one) for one in replied)):
            assert len(carried.model_dump_json()) <= widest
    # The text the code ships, the *couldn't finish* message, takes the writing work's
    # score and the hub's stamp (ADR-0417 §6's row, ADR-0414 §5:1, §3:6). It replies to
    # nothing, so no write narrows it.
    for say, level, placement in product(says, levels, (Placement(), OWNERS_SCORE)):
        shipped = with_hubs_stamp(converted_score(say, level, placement))
        assert len(shipped.model_dump_json()) <= widest
