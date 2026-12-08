"""``PROTOCOL_VERSION`` moved once for a message's words (ADR-0420 §6:12, §12:5).

ADR-0420 §12:5 has each lane of its build bump the constant exactly where ADR-0124 §9:2
requires it, and PI-c (ADR-0442 §3:4) adds ``ActivationEffect.text``, a field of a type the
wire carries inside every plan export (``DomainExport.plans``). A test holds that the
number moved and that the move is accounted for in the log a reviewer reads, as
``test_call_authority_protocol_version.py`` does: ADR-0124 §9 makes the bump rule a review
obligation and decides no mechanical check. The cases below send an export through the
codec's own projection and read it back: a message's words cross, which a peer at the
earlier version refuses as extra, and a record holding none crosses as it did.
"""

from __future__ import annotations

import inspect
import json
from datetime import UTC, datetime
from typing import Final

from ai_assistant.core.types import ActivationEffect, PlanExport, RecordHome, ToolOutcome
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import placed_home_stamps
from ai_assistant.wire import envelope
from ai_assistant.wire.codec import encode_projection, project

#: The version PI-c moves to, read at the moment the change landed, and the one it moves
#: from. The absolute figure has one home, ``tests/core/test_engine_surface_closure.py``.
_MOVED_TO: Final = 166
_MOVED_FROM: Final = 165

_AT: Final = datetime(2026, 12, 8, 19, 0, tzinfo=UTC)


def _line(text: str | None) -> ActivationEffect:
    return ActivationEffect(
        id="m-1",
        activation_id="act-1",
        round="round-1",
        place="telegram:line",
        position=21,
        outcome=ToolOutcome.SUCCEEDED,
        claimed_at=_AT,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        text=text,
    )


def _sent(effect: ActivationEffect) -> tuple[PlanExport, dict[str, object]]:
    export = PlanExport(exported_at=_AT, activation_effects=(effect,))
    return export, json.loads(encode_projection(project(export)))


def test_the_protocol_version_moved_past_the_figure_this_change_reached() -> None:
    """§12:5: the move, asserted as a move and not as a state."""
    assert envelope.PROTOCOL_VERSION >= _MOVED_TO


def test_the_log_carries_an_entry_naming_this_decision_and_its_ground() -> None:
    """The entry names ADR-0420 §6:12 and its ground, and the one it follows stands."""
    source = inspect.getsource(envelope)
    entry = source.split(f"#: {_MOVED_TO}: ")[-1].split("PROTOCOL_VERSION: Final")[0]
    flat = " ".join(line.removeprefix("#:").strip() for line in entry.splitlines())

    assert "ADR-0420 §6:12" in flat
    assert "text" in flat
    assert f"#: {_MOVED_FROM}: " in source, (
        "the log is appended to and never rewritten: the entry this move follows stands"
    )


def test_a_messages_words_cross_the_wire_and_come_back_whole() -> None:
    """ADR-0124 §9:2's type limb: the words cross, so a peer at the earlier version, which
    forbids extra fields, refuses the frame."""
    export, sent = _sent(_line("Saturday is free too."))
    effects = sent["activation_effects"]
    assert isinstance(effects, list)
    (record,) = effects
    assert record["text"] == "Saturday is free too."
    assert PlanExport.model_validate(sent) == export


def test_a_record_holding_no_words_crosses_as_it_did() -> None:
    """A record claimed before the field, or a call's, sends no ``text`` at all."""
    export, sent = _sent(_line(None))
    effects = sent["activation_effects"]
    assert isinstance(effects, list)
    (record,) = effects
    assert "text" not in record
    assert PlanExport.model_validate(sent) == export
