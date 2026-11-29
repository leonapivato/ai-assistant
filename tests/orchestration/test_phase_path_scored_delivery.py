"""ADR-0393 §4:4 at the phases' delivery: a message is fitted at the widest score it can carry.

The phases fit a round's text to what a read of the transcript can return, and then
deliver it scored for the work's home's people at the work's clock. A score read later
than the fit can be wider in its bytes than one read at the fit (an instant with a
fraction of a second against a whole one), so the fit is measured at the widest score a
write can carry: the delivery then never needs a further cut, and the text the work
records as delivered is the text the transcript holds (ADR-0284 §4:1, ADR-0307 §10).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import count
from typing import Final

from story_support import owners_work

from ai_assistant.core.types import (
    MessageReceipt,
    NewMessage,
    PeopleSet,
    PlacementSetter,
    SendOutcome,
    ToolOutcome,
)
from ai_assistant.orchestration.conversations import fitted_message
from ai_assistant.orchestration.phase_path import _ConversationWriter

#: The payload limit the place's writer fits to: small, so the score's bytes decide the cut.
_LIMIT: Final = 4096

_CONVERSATION: Final = "conv-1"


@dataclass
class _Writer:
    """The chat writer's fit and send, recording what the transcript holds."""

    held: list[NewMessage] = field(default_factory=list)

    def fitted(self, conversation_id: str, message: NewMessage) -> NewMessage:
        return fitted_message(conversation_id, message, max_bytes=_LIMIT)

    async def send(self, conversation_id: str, message: NewMessage) -> MessageReceipt | None:
        # As the chat writer does: what it records is the message fitted again.
        recorded = self.fitted(conversation_id, message)
        self.held.append(recorded)
        return MessageReceipt(
            conversation_id=conversation_id,
            outcome=SendOutcome.RECORDED,
            position=len(self.held),
        )


async def test_what_is_reported_delivered_is_what_the_transcript_holds() -> None:
    """A delivery whose score is read at a fraction of a second, its widest instant, writes
    the text the fit gave, which the episode records as delivered."""
    start = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
    readings = count(1)
    writer = _Writer()
    place = _ConversationWriter(writer=writer, conversation_id=_CONVERSATION)
    with owners_work() as state:
        state.clock = lambda: start + timedelta(microseconds=next(readings))
        fitted = place.fitted("x" * 8000)
        delivered = await place.deliver(fitted, effect_id="effect-1")

    assert fitted.cut_off is True
    assert delivered.outcome is ToolOutcome.SUCCEEDED
    (held,) = writer.held
    assert delivered.written == held.text == fitted.text
    assert held.placement.reach == PeopleSet.owner()
    assert held.placement.set_by is PlacementSetter.DERIVED
    assert held.placement.set_at is not None
    assert held.placement.set_at.microsecond != 0, "the delivery's instant has a fraction"
