"""A hub chat input's messages, each a part of its trigger by position (ADR-0417 §6).

ADR-0417 §6's row for ``RecordedChannelTrigger``: where an input records no messages, as
the hub chat's trigger does, its score is the scores of the stored transcript messages its
payload joins, taken together, each message a part named by its position with its score
as read (§6:2, §4:14). The engine fixes each on the trigger at admission, and the episode
takes them in (§4:13). The review's architecture 8 on tree ``15fa636afaf0``; the PR's
reading 99 gives way for the hub chat.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from phases_support import PHONE, answered, frozen, open_conversation, phases_harness, said, until

from ai_assistant.core.types import (
    HUB_DEVICE_ID,
    Account,
    EpisodicMemory,
    MessageAuthor,
    RecordedMessageScore,
    holds_its_parts,
)
from ai_assistant.testing import FakeIdentityStore

if TYPE_CHECKING:
    from test_engine import Harness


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
