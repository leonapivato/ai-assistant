"""``PROTOCOL_VERSION`` moved once for the command that sets a kind's audience (ADR-0444 §3:4).

ADR-0420 §12:5 has each lane of its build bump the constant exactly where ADR-0124 §9:2
requires it, and PO-b (ADR-0444 §2:3) adds ``AssistantEngine.set_kind_audience`` to the
promoted method set, whose answer may carry ``RowChange.audience`` and the new
``RowRefusal`` member ``unknown_viewer`` (§3:4). A test holds that the number moved and
that the move is accounted for in the log a reviewer reads, as
``test_kind_audience_protocol_version.py`` does for PO-a: ADR-0124 §9 makes the bump rule a
review obligation and decides no mechanical check. The cases below send the command's
answers through the codec's own projection and read them back.
"""

from __future__ import annotations

import inspect
import json
from enum import StrEnum
from typing import Final

import pytest
from pydantic import BaseModel, ValidationError

from ai_assistant.core.types import RowChange, RowChangeKind, RowRefusal, Viewers
from ai_assistant.wire import envelope
from ai_assistant.wire.codec import encode_projection, project
from ai_assistant.wire.surface import METHODS

#: The version PO-b moves to, read at the moment the change landed, and the one it moves
#: from. The absolute figure has one home, ``tests/core/test_engine_surface_closure.py``.
_MOVED_TO: Final = 171
_MOVED_FROM: Final = 170


def _sent(value: object) -> dict[str, object]:
    sent: dict[str, object] = json.loads(encode_projection(project(value)))
    return sent


def test_the_protocol_version_moved_past_the_figure_this_change_reached() -> None:
    """§12:5: the move, asserted as a move and not as a state."""
    assert envelope.PROTOCOL_VERSION >= _MOVED_TO


def test_the_log_carries_an_entry_naming_this_decision_and_its_ground() -> None:
    """The entry names ADR-0444's cut, the method and the refusal, and the one it follows
    stands."""
    source = inspect.getsource(envelope)
    entry = source.split(f"#: {_MOVED_TO}: ")[-1].split("PROTOCOL_VERSION: Final")[0]
    flat = " ".join(line.removeprefix("#:").strip() for line in entry.splitlines())

    assert "ADR-0444 §2:3" in flat
    assert "set_kind_audience" in flat
    assert "unknown_viewer" in flat
    assert f"#: {_MOVED_FROM}: " in source, (
        "the log is appended to and never rewritten: the entry this move follows stands"
    )


def test_the_method_is_on_the_promoted_surface() -> None:
    """ADR-0124 §9:2's method-set limb: a hub at the earlier version does not serve it."""
    assert "set_kind_audience" in METHODS


class _RefusalBefore(StrEnum):
    """``RowRefusal`` as a peer at the earlier version declares it: its six members."""

    KIND_NOT_HELD = "kind_not_held"
    NOT_A_ROWS_SPEAKER = "not_a_rows_speaker"
    NO_SUCH_ROW = "no_such_row"
    STRICTER_THAN_UNKNOWNS = "stricter_than_unknowns"
    UNKNOWN_KIND = "unknown_kind"
    UNKNOWN_SPEAKER = "unknown_speaker"


class _ChangeBefore(BaseModel):
    """``RowChange``'s refusal as a peer at the earlier version reads it."""

    model_config = {"extra": "ignore"}
    kind: RowChangeKind
    refusal: _RefusalBefore | None = None


def test_an_unknown_viewer_crosses_and_a_peer_at_the_earlier_version_refuses_it() -> None:
    """ADR-0124 §9:2's type limb: the seventh refusal comes back whole, and an older peer,
    whose closed enum lacks it, refuses the frame."""
    change = RowChange(kind=RowChangeKind.REFUSED, refusal=RowRefusal.UNKNOWN_VIEWER)
    sent = _sent(change)

    assert sent["refusal"] == "unknown_viewer"
    assert RowChange.model_validate(sent) == change
    with pytest.raises(ValidationError, match="refusal"):
        _ChangeBefore.model_validate(sent)
    assert [one.value for one in _RefusalBefore] == [
        one.value for one in RowRefusal if one is not RowRefusal.UNKNOWN_VIEWER
    ]


def test_the_audience_a_change_set_crosses_as_named() -> None:
    """The command's answer carries the audience as named, a group unresolved (§4:3)."""
    audience = Viewers.named(["group:household", "person:owner"])
    change = RowChange(kind=RowChangeKind.CHANGED, audience=audience)
    sent = _sent(change)

    assert sent["audience"] == audience.model_dump(mode="json")
    assert RowChange.model_validate(sent) == change
