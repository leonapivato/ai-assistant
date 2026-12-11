"""ADR-0418 §8, end to end: a scripted understanding's doubt reaches the deciding check.

The owner's hub chat message asks for a booking whose table starts at ``normal``
(``tables_support.BOOK_STARTS``), under a policy that allows it, so only the check decides.
Understanding, a scripted model, replies with each doubt in turn. ``none``: the booking
runs, as on ``main``. ``weak``: the owner is checked at weak, short of the default row,
and the call needs the owner's yes, which nothing in this harness can ask for. ``unknown``:
Unknown's voice is checked beside the owner's, short by speaker, the same. The version
records the reply's doubt; the episode's score stays as built (ADR-0438 §7:1) while the
work's reply carries the lowering's stamps (§7:2).
"""

from __future__ import annotations

import json
from typing import Final

import pytest
from exchange_support import reported, says
from tables_support import started_tables
from test_engine import Harness
from test_engine_phases import _BOOK, _call, _conversation, _messages, _phases, _say, _settled
from test_the_lowering import _OWNER_WEAK, _UNKNOWN
from understanding_support import understanding_stage

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActionRequest,
    MessageAuthor,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    RequesterDoubt,
    RoundResponse,
    Sureness,
    VoiceOutcome,
)
from ai_assistant.testing import FakeModelProvider, FakeToolCallingCompleter

pytestmark = pytest.mark.anyio

_IDS: Final = [one.value for one in RequesterDoubt]


class _Allows:
    """A policy that allows every call, so the check alone decides (ADR-0418 §6:17)."""

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        del request
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="test: allowed")

    async def resolve(self, confirmed: PermissionDecision, *, approved: bool) -> PermissionRuling:
        del confirmed, approved
        msg = "the phases resume nothing (ADR-0306 §4:8)"
        raise AssertionError(msg)


@pytest.mark.parametrize("doubt", list(RequesterDoubt), ids=_IDS)
async def test_understandings_doubt_decides_the_booking_through_the_check(
    doubt: RequesterDoubt,
) -> None:
    reply = {"understanding": "They want a table booked.", "unsure_of_requester": doubt.value}
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(calls=(_call("c1", "book", date="2026-10-12"),)),
        says("Here is where that stands."),
        RoundResponse(),
    )
    harness = Harness(
        understanding=understanding_stage(model=FakeModelProvider(reply=json.dumps(reply))),
        tools=(_BOOK,),
        phases=_phases(completer, policy=_Allows(), tables=started_tables()),
    )
    conversation = await _conversation(harness)

    await _say(harness, conversation, "book a table for tomorrow")
    episode = await _settled(harness, conversation)

    record = episode.processing_record
    assert record is not None
    (version,) = record.understanding
    assert version.unsure_of_requester is doubt, "§8:2: the version records the reply's"
    (entry,) = [one for one in record.call_records if one.capability == "book"]
    assert entry.authority is not None
    voices = {(one.speaker, one.sureness, one.outcome) for one in entry.authority.voices}
    (call,) = reported(completer.calls[1], 0)
    if doubt is RequesterDoubt.NONE:
        assert call["outcome"] == "done"
        # ADR-0445 §13's row 17: beside the hub's voice, a kept step of every score, skipped.
        assert voices == {
            (HUB_ENTITY_ID, Sureness.NORMAL, VoiceOutcome.SKIPPED),
            (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_NO_ROW),
        }
        assert harness.invoker.invocations != []
    else:
        assert call["outcome"] == "refused"
        assert call["because"].startswith("it needs approval")
        assert harness.invoker.invocations == []
        short = (
            (OWNER_PERSON_ID, Sureness.WEAK, VoiceOutcome.SHORT_BY_SURENESS)
            if doubt is RequesterDoubt.WEAK
            else (UNKNOWN, None, VoiceOutcome.SHORT_BY_SPEAKER)
        )
        assert short in voices

    added = {RequesterDoubt.NONE: set(), RequesterDoubt.WEAK: {_OWNER_WEAK}}.get(doubt, {_UNKNOWN})
    # ADR-0438 §7:1: the episode as built, its parts' scores alone.
    assert not added & set(episode.score.stamps)
    # §7:2: the work's own reply carries the activation's score, the lowering's stamps in it.
    (answer,) = [
        one
        for one in await _messages(harness, conversation)
        if one.author is MessageAuthor.ASSISTANT
    ]
    assert added <= set(answer.score.stamps)
