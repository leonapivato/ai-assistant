"""The owner's trigger a case builds holds its messages' scores, each stamp intact.

The final round's adversarial 6 on tree ``d8db10566bc8``: an input recording its messages is
a combined CUB of them, its score their scores taken together (ADR-0417 §6's row, §4:13),
so :func:`identity_support.owners_trigger` takes theirs together rather than collapsing
them into one derived say and level, which drops a stamp where the owner's messages arrive
at different surenesses.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from identity_support import owners_trigger

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelIdentity,
    InputSender,
    RecordedInputMessage,
    Sureness,
    holds_its_parts,
    lowest_sureness,
    said_score,
    scores_together,
)
from ai_assistant.testing.scores import OWNERS_SAY

_AT: Final = datetime(2026, 1, 1, tzinfo=UTC)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="owner-line")


def _message(position: int, level: Sureness) -> RecordedInputMessage:
    """A message the owner's account sent at ``level``."""
    return RecordedInputMessage(
        text=f"message {position}",
        sent_at=_AT,
        position=position,
        sender=InputSender(speaker=OWNER_PERSON_ID),
        score=said_score(OWNERS_SAY, level),
    )


def test_messages_of_the_owner_at_two_surenesses_are_each_held() -> None:
    trigger = owners_trigger(
        _LINE, messages=(_message(1, Sureness.NORMAL), _message(2, Sureness.WEAK))
    )

    normal, weak = (one.score for one in trigger.messages)
    assert normal != weak
    assert trigger.score == scores_together(normal, weak)
    assert holds_its_parts(trigger.score, [normal, weak])
    assert lowest_sureness(trigger.score, OWNER_PERSON_ID) is Sureness.WEAK
    assert trigger.level is Sureness.WEAK


def test_one_message_is_its_own_score() -> None:
    trigger = owners_trigger(_LINE, messages=(_message(1, Sureness.NORMAL),))

    (message,) = trigger.messages
    assert trigger.score == message.score


def test_with_no_messages_the_owners_trigger_holds_the_owners_stamp() -> None:
    """No message to take together: the owner's stamp at normal, as the transcript gives a
    message of theirs, so their level reads from the score (lane Q1's setup correction,
    ADR-0418 §5:6)."""
    trigger = owners_trigger(ChannelIdentity(channel_type="conversation", instance_id="c-1"))

    assert trigger.messages == ()
    assert lowest_sureness(trigger.score, OWNER_PERSON_ID) is Sureness.NORMAL


def test_with_no_messages_and_no_sender_the_trigger_keeps_its_fallback_as_built() -> None:
    """A kind no person sends on: the score the helper gave before, no person's."""
    trigger = owners_trigger(ChannelIdentity(channel_type="task_scheduler", instance_id="s"))

    assert trigger.senders == ()
    assert trigger.score == said_score(ADDS_NO_ONE, LOWERS_NOTHING)
