"""``PROTOCOL_VERSION`` moved once for a call's ``authority`` (ADR-0418 §6:16, §10:7).

ADR-0418 §10:7 has each lane of its build bump the constant exactly where ADR-0124 §9:2
requires it, and lane Q2a (ADR-0441 §2:2) adds ``RecordedCall.authority``, a field of a
type the wire carries inside every episode's processing record. A test holds that the
number moved and that the move is accounted for in the log a reviewer reads, as
``test_call_records_protocol_version.py`` does: ADR-0124 §9 makes the bump rule a review
obligation and decides no mechanical check. The cases below send a record through the
codec's own projection and read it back: the field crosses even unset, which a peer at
the earlier version refuses as extra, and an entry carrying an outcome comes back whole.
"""

from __future__ import annotations

import inspect
import json
from datetime import UTC, datetime
from typing import Final

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    SOLE_KIND,
    AuthorityCheck,
    CallKind,
    CallOutcomeKind,
    ChannelContext,
    CheckVerdict,
    EpisodeProcessingRecord,
    EpisodicMemory,
    MemorySource,
    NewConversation,
    Placement,
    PlanningRound,
    ProcessingReason,
    ProcessingStatus,
    ProposedCall,
    Provenance,
    RecordedCall,
    RecordedChannelTrigger,
    RecordedTextInput,
    RecordHome,
    Sureness,
    UnderstandingOmission,
    VoiceCheck,
    VoiceOutcome,
    WholeTextReply,
    reach_score,
    said_score,
)
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.parties import OWNERS_WORDS
from ai_assistant.testing.scores import OWNERS_SAY, message_score
from ai_assistant.wire import envelope
from ai_assistant.wire.codec import encode_projection, project

#: The version lane Q2a moves to, read at the moment the lane landed, and the one it moves
#: from. The absolute figure has one home, ``tests/core/test_engine_surface_closure.py``.
_MOVED_TO: Final = 164
_MOVED_FROM: Final = 163

_AT: Final = datetime(2026, 12, 8, 16, 0, tzinfo=UTC)

_ASKED: Final = AuthorityCheck(
    kind=CallKind(capability="send_email", name=SOLE_KIND),
    verdict=CheckVerdict.ASKS,
    voices=(
        VoiceCheck(
            speaker=OWNER_PERSON_ID,
            sureness=Sureness.NORMAL,
            outcome=VoiceOutcome.SHORT_BY_SURENESS,
            row="row-1",
            threshold=Sureness.CONFIRMED,
        ),
    ),
    addressees=(OWNER_PERSON_ID,),
)


def test_the_protocol_version_moved_past_the_figure_this_lane_reached() -> None:
    """§10:7: the move, asserted as a move and not as a state."""
    assert envelope.PROTOCOL_VERSION >= _MOVED_TO


def test_the_log_carries_an_entry_naming_this_decision_and_its_ground() -> None:
    """The entry names ADR-0418 §6:16 and its ground, and the one it follows stands."""
    source = inspect.getsource(envelope)
    entry = source.split(f"#: {_MOVED_TO}: ")[-1].split("PROTOCOL_VERSION: Final")[0]
    flat = " ".join(line.removeprefix("#:").strip() for line in entry.splitlines())

    assert "ADR-0418 §6:16" in flat
    assert "authority" in flat
    assert f"#: {_MOVED_FROM}: " in source, (
        "the log is appended to and never rewritten: the entry this move follows stands"
    )


def _episode(authority: AuthorityCheck | None) -> EpisodicMemory:
    planned = PlanningRound(
        id="round-1",
        recorded_at=_AT,
        calls=(ProposedCall(call_id="c1", name="send_email", arguments={}),),
        score=reach_score(None),
    )
    record = EpisodeProcessingRecord(
        activation_id="act-1",
        requesters=(OWNER_PERSON_ID,),
        started_at=_AT,
        ended_at=_AT,
        trigger=RecordedChannelTrigger(
            target=NewConversation(),
            channel=None,
            payload=RecordedTextInput(text="write to the plumber"),
            context=ChannelContext(),
            reply=WholeTextReply(),
            parties=OWNERS_WORDS,
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        ),
        status=ProcessingStatus.COMPLETED,
        reason=ProcessingReason.RETURNED,
        understanding_omitted=UnderstandingOmission.NOT_REACHED,
        stages=ended_pass(_AT),
        rounds=(planned,),
        call_records=(
            RecordedCall(
                round="round-1",
                call_id="c1",
                capability="send_email",
                effect=True,
                outcome=CallOutcomeKind.NEEDS_YOU,
                recorded_at=_AT,
                authority=authority,
            ),
        ),
    )
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id="activation:act-1",
        content="write to the plumber",
        occurred_at=_AT,
        outcome="It needs your yes.",
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.5, last_updated=_AT),
        processing_record=record,
    )


def test_the_field_crosses_the_wire_even_unset() -> None:
    """ADR-0124 §9:2's type limb: an entry with no outcome still sends ``authority``, so a
    peer at the earlier version, which forbids extra fields, refuses the frame."""
    episode = _episode(None)
    sent: dict[str, object] = json.loads(encode_projection(project(episode)))
    processing = sent["processing_record"]
    assert isinstance(processing, dict)
    (entry,) = processing["call_records"]
    assert "authority" in entry
    assert entry["authority"] is None
    assert EpisodicMemory.model_validate(sent) == episode


def test_an_entry_carrying_an_outcome_round_trips_through_the_codec() -> None:
    """§6:16: each call's record keeps its whole outcome, and the wire carries it whole."""
    episode = _episode(_ASKED)
    sent: dict[str, object] = json.loads(encode_projection(project(episode)))
    processing = sent["processing_record"]
    assert isinstance(processing, dict)
    (entry,) = processing["call_records"]
    assert entry["authority"]["verdict"] == "asks"
    assert entry["authority"]["addressees"] == [OWNER_PERSON_ID]
    assert EpisodicMemory.model_validate(sent) == episode
