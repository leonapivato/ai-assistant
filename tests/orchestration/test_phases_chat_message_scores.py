"""A hub chat input's messages, each a part of its trigger by position (ADR-0417 §6).

ADR-0417 §6's row for ``RecordedChannelTrigger``: where an input records no messages, as
the hub chat's trigger does, its score is the scores of the stored transcript messages its
payload joins, taken together, each message a part named by its position with its score
as read (§6:2, §4:14). The engine fixes each on the trigger at admission, and the episode
takes them in (§4:13). The review's architecture 8 on tree ``15fa636afaf0``; the PR's
reading 99 gives way for the hub chat.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

from phases_support import (
    PHONE,
    answered,
    frozen,
    hold_start_waits,
    open_conversation,
    phases_harness,
    said,
    until,
)

from ai_assistant.core.types import (
    HUB_DEVICE_ID,
    Account,
    ChatDevice,
    DeviceAccess,
    EpisodicMemory,
    MessageAuthor,
    RecordedMessageScore,
    UserMessage,
    holds_its_parts,
    said_may_be_written,
    scores_together,
)
from ai_assistant.testing import FakeIdentityStore

if TYPE_CHECKING:
    import pytest
    from test_engine import Harness

#: A device of the owner's that no link identifies: its words are Unknown's.
_LAPTOP: Final = ChatDevice(device_id="laptop", access=DeviceAccess.READ_WRITE)


async def _one_frozen(harness: Harness) -> EpisodicMemory:
    found: list[EpisodicMemory] = []

    async def done() -> bool:
        found[:] = await frozen(harness)
        return len(found) == 1

    await until(done, what="the activation's episode to freeze")
    return found[0]


async def test_a_hub_chat_input_holds_each_message_s_score_as_read_by_position() -> None:
    """§6's row, §6:2: the trigger records no messages, and holds the one message's score
    as the transcript holds it, by its position; the trigger's score is that score, and
    the episode's holds every stamp of it."""
    linked = FakeIdentityStore(
        configured=[
            Account(kind="conversation", identifier=one) for one in (HUB_DEVICE_ID, PHONE.device_id)
        ]
    )
    harness = phases_harness(identities=linked)
    conversation = await open_conversation(harness)
    await harness.engine.write_message(conversation, message=said("m-1", "hi"))
    messages = await answered(harness, conversation, 1)
    episode = await _one_frozen(harness)
    await harness.engine.aclose()

    (user,) = [one for one in messages if one.author is MessageAuthor.USER]
    record = episode.processing_record
    assert record is not None
    assert record.trigger.messages == ()
    assert record.trigger.message_scores == (
        RecordedMessageScore(position=user.position, score=user.score),
    )
    assert record.trigger.score == user.score
    assert holds_its_parts(episode.score, [user.score])
    assert record.trigger.say == user.say
    assert record.trigger.level == user.level


async def test_two_messages_of_different_scores_are_each_held_at_their_own_position(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§6's row, §6:2, §4:14 (the final round's adversarial 10 on tree ``d8db10566bc8``):
    one input admitting a linked device's message and an unlinked device's together holds
    each one's score as read at its own position, never the batch's combined score; the
    trigger's score is theirs taken together, apart from either."""
    linked = FakeIdentityStore(
        configured=[
            Account(kind="conversation", identifier=one) for one in (HUB_DEVICE_ID, PHONE.device_id)
        ]
    )
    harness = phases_harness(identities=linked, chat_start_wait=timedelta(milliseconds=200))
    await harness.engine.set_my_devices([PHONE, _LAPTOP])
    conversation = (await harness.engine.start_conversation()).id
    over = hold_start_waits(harness, monkeypatch)
    await harness.engine.write_message(conversation, message=said("m-1", "hi"))
    await harness.engine.write_message(
        conversation, message=UserMessage(device_id=_LAPTOP.device_id, message_id="m-2", text="yo")
    )
    over.set()
    messages = await answered(harness, conversation, 1)
    episode = await _one_frozen(harness)
    await harness.engine.aclose()

    users = [one for one in messages if one.author is MessageAuthor.USER]
    assert len(users) == 2
    owners, strangers = users
    assert owners.score != strangers.score
    record = episode.processing_record
    assert record is not None
    assert record.trigger.messages == ()
    assert record.trigger.message_scores == (
        RecordedMessageScore(position=owners.position, score=owners.score),
        RecordedMessageScore(position=strangers.position, score=strangers.score),
    )
    together = scores_together(owners.score, strangers.score)
    assert record.trigger.score == together
    assert together not in (owners.score, strangers.score)
    # The unlinked device's words put the work at none, so the episode takes the owner's
    # stamp in as Unknown's at its viewers (ADR-0434 §3:1); the writer's judgment holds it.
    assert holds_its_parts(episode.score, [strangers.score])
    assert said_may_be_written(episode)
