"""``PROTOCOL_VERSION`` moved for the home on stories and held notifications (ADR-0124 §9:2).

ADR-0386 §2:1 and §3:1 put ADR-0383 §2's home on ``StoryHeader`` and ``HeldNotification``,
and both cross the wire: a header on every story read the engine answers, a held
notification on every page ``notifications`` answers. ADR-0386 §1:3 leaves the version to
ADR-0124 §9:2, which advances it in the change that makes a frame one peer sends invalid
for the other. A test holds that the number moved and that the move is accounted for in
the log a reviewer reads, as the earlier moves' tests do; the cases below send each type
through the codec's own projection and read it back, and hold that one sent without a
home, as a peer at the earlier version sends it, is refused.
"""

from __future__ import annotations

import inspect
import json
from datetime import UTC, datetime, timedelta
from typing import Final

import pytest
from pydantic import BaseModel, ValidationError

from ai_assistant.core.types import (
    DataTier,
    HeldNotification,
    NotificationCandidate,
    NotificationCondition,
    NotificationDispositionKind,
    RecordHome,
    StoryHeader,
)
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_STAMPS, placed_home_stamps
from ai_assistant.wire import envelope
from ai_assistant.wire.codec import encode_projection, project

#: The version this lane moves to, read at the moment it landed, and the one it moves
#: from. The absolute figure has one home, ``tests/core/test_engine_surface_closure.py``.
_MOVED_TO: Final = 138
_MOVED_FROM: Final = 137

_AT: Final = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)


def test_the_protocol_version_moved_past_the_figure_this_lane_reached() -> None:
    """ADR-0124 §9:2: the move, asserted as a move and not as a state."""
    assert envelope.PROTOCOL_VERSION >= _MOVED_TO


def test_the_log_carries_an_entry_naming_these_decisions_and_their_ground() -> None:
    """The entry names ADR-0386, the home and both types, and the one it follows stands."""
    source = inspect.getsource(envelope)
    entry = source.split(f"#: {_MOVED_TO}: ")[-1].split("PROTOCOL_VERSION: Final")[0]
    flat = " ".join(line.removeprefix("#:").strip() for line in entry.splitlines())

    assert "ADR-0386" in flat
    assert "home" in flat
    assert "StoryHeader" in flat
    assert "HeldNotification" in flat
    assert f"#: {_MOVED_FROM}: " in source, (
        "the log is appended to and never rewritten: the entry this move follows stands"
    )


def _header() -> StoryHeader:
    return StoryHeader(
        story_id="story:1",
        created_at=_AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )


def _held() -> HeldNotification:
    return HeldNotification(
        id="note-1",
        score=OWNERS_STAMPS,
        candidate=NotificationCandidate(
            candidate_key="k1",
            producer="upcoming",
            notification_class="calendar",
            summary="The dentist is on Thursday.",
            noticed_at=_AT,
            confidence=0.8,
            sensitivity=DataTier.PERSONAL,
            score=OWNERS_STAMPS,
        ),
        kind=NotificationDispositionKind.HOLD,
        reason=NotificationCondition.REACH_INTERRUPT,
        failed=(NotificationCondition.REACH_INTERRUPT,),
        ruled_at=_AT,
        admitted_at=_AT,
        retention=timedelta(days=7),
    )


def _records() -> tuple[BaseModel, ...]:
    return _header(), _held()


def test_a_story_header_crosses_with_its_score_and_no_built_field() -> None:
    """ADR-0417 §9:2 at protocol 159: the score crosses; the home and the placement are
    derived and never sent, and a peer sending either is refused, a header having no say
    to convert (§9:3, §9:8)."""
    record = _records()[0]
    sent: dict[str, object] = json.loads(encode_projection(project(record)))

    assert not {"home", "placement"} & set(sent)
    assert type(record).model_validate(sent) == record
    assert record.model_dump(mode="json")["score"] == sent["score"]
    with pytest.raises(ValidationError, match="refuses both"):
        type(record).model_validate({**sent, "home": {"kind": "shared", "id": None}})
    without = {key: value for key, value in sent.items() if key != "score"}
    with pytest.raises(ValidationError, match="gives its score"):
        type(record).model_validate({**without, "home": {"kind": "shared", "id": None}})


def test_a_held_notification_crosses_with_its_score_and_no_built_field() -> None:
    """ADR-0417 §9:2 at protocol 159: the score crosses; the home, the placement, the say
    and the level are derived and never sent, and a peer sending one beside a score is
    refused (§9:3)."""
    record = _records()[1]
    sent: dict[str, object] = json.loads(encode_projection(project(record)))

    assert not {"home", "placement", "say", "level"} & set(sent)
    assert type(record).model_validate(sent) == record
    with pytest.raises(ValidationError, match="refuses both"):
        type(record).model_validate({**sent, "home": {"kind": "shared", "id": None}})
