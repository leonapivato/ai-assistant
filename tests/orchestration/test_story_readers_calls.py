"""ADR-0356 §14:9: the tidy-up, over an episode before and after it.

The matters pass's half went with the pass (ADR-0416 §3:1, §5:1, §7:3). The tidy-up reads
an episode through ``core``'s one projection with owner-only records withheld
(ADR-0312 §4:3), and shows the assistant's reply as the episode records it, its
``outcome``: the words each message call delivered, as its entry holds them, after the
decision (§8:9), and the messages its rounds' text wrote before. A round's notes are
placed for the owner alone (ADR-0307 §4:4), so it does not show them, and does not read
them as the message.
"""

from __future__ import annotations

import json
from typing import Any, Final

import pytest
from story_support import AT, episode, memory_of
from test_story_tidy_up import (
    _OWNERS,
    _OWNERS_SIGHT,
    _note,
    _reply,
    _shown,
    _stories,
    _story,
    _tidy_up,
)

from ai_assistant.core.types import (
    CallOutcomeKind,
    ChannelIdentity,
    DeliveryStatus,
    EpisodeProcessingRecord,
    EpisodicMemory,
    PlanningRound,
    ProposedCall,
    RecordedCall,
    RecordedDelivery,
    reach_score,
)
from ai_assistant.testing import FakeModelProvider
from ai_assistant.testing.scores import with_its_parts

_NOTES: Final = "Riverside had two pitches left; the user wants the quieter one"
_SENT: Final = "I booked pitch 4 at Riverside for the 18th."
_SAID: Final = "Riverside has pitch 4 free on the 18th."
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")


def _after(activation_id: str) -> EpisodicMemory:
    """An episode recorded after the decision: notes, no text, a message call's entry."""
    planned = PlanningRound(
        id="r1",
        recorded_at=AT,
        notes=_NOTES,
        calls=(ProposedCall(call_id="c1", name="text", arguments={"words": _SENT}),),
        score=reach_score(None),
    )
    entry = RecordedCall(
        round="r1",
        call_id="c1",
        capability="text",
        effect=True,
        outcome=CallOutcomeKind.DONE,
        delivered=RecordedDelivery(words=_SENT, went=_CHAT, status=DeliveryStatus.SENT),
        recorded_at=AT,
    )
    return _with(episode(activation_id), rounds=(planned,), call_records=(entry,), outcome=_SENT)


def _before(activation_id: str) -> EpisodicMemory:
    """An episode recorded before the decision: its round's text is the message it wrote."""
    planned = PlanningRound(
        id="r1", recorded_at=AT, text=_SAID, notes=_NOTES, score=reach_score(None)
    )
    return _with(episode(activation_id), rounds=(planned,), outcome=_SAID)


def _with(record: EpisodicMemory, *, outcome: str, **fields: Any) -> EpisodicMemory:
    processing = record.processing_record
    assert processing is not None
    rebuilt = EpisodeProcessingRecord.model_validate({**dict(processing), **fields})
    return with_its_parts(
        record.model_copy(update={"processing_record": rebuilt, "outcome": outcome})
    )


_SHAPES: Final = [
    pytest.param(_after, _SENT, id="after"),
    pytest.param(_before, _SAID, id="before"),
]


@pytest.mark.parametrize(("recorded", "reply"), _SHAPES)
async def test_the_tidy_up_shows_the_message_and_never_the_notes(recorded: Any, reply: str) -> None:
    stories = _stories()
    memory = await memory_of(recorded("a-1"))
    trip = await _story(stories, "a-1")
    await _note(stories, trip, "Camping at Riverside in mid-October.")
    model = FakeModelProvider(_reply(["A camping trip."]))

    await _tidy_up(model, stories, memory).run(trip, sight=_OWNERS_SIGHT, tends=_OWNERS)

    shown = _shown(model)
    (rendered,) = shown["episodes"]
    assert rendered["assistants_reply"] == reply
    assert _NOTES not in json.dumps(shown)
