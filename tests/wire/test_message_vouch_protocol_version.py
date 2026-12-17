"""``PROTOCOL_VERSION`` moved once for PW-a1's conversation export (ADR-0458 §2:3, §3:2).

ADR-0458 §2:1 and ADR-0420 §12:5 have each lane of the widening's and the vouching's build
advance the constant where a type it changes crosses the wire: ``ConversationExport``
carries ``vouches`` at its label 12, carried wherever a frame carries a domain export
(ADR-0124 §9:2). ``ViewersAdded`` and ``MessageVouch`` cross no frame (ADR-0458 §3:2). A
test holds that the number moved and that the move is accounted for in the log a reviewer
reads, as ``test_holder_ticket_protocol_version.py`` does.
"""

from __future__ import annotations

import inspect
from typing import Final

from ai_assistant.wire import envelope

#: The version PW-a1 moves to, read at the moment the lane landed, and the one it moves
#: from. The absolute figure has one home, ``tests/core/test_engine_surface_closure.py``.
_MOVED_TO: Final = 174
_MOVED_FROM: Final = 173


def test_the_protocol_version_moved_past_the_figure_this_lane_reached() -> None:
    """ADR-0458 §2:3: the move, asserted as a move and not as a state."""
    assert envelope.PROTOCOL_VERSION >= _MOVED_TO


def test_the_log_carries_an_entry_naming_this_decision_and_what_crosses() -> None:
    """The entry names ADR-0458 §2:3, the export and its vouches, and the one it follows
    stands."""
    source = inspect.getsource(envelope)
    entry = source.split(f"#: {_MOVED_TO}: ")[-1].split("PROTOCOL_VERSION: Final")[0]
    flat = " ".join(line.removeprefix("#:").strip() for line in entry.splitlines())

    assert "ADR-0458 §2:3" in flat
    assert "ConversationExport" in flat
    assert "vouches" in flat
    assert "MessageVouch" in flat
    assert f"#: {_MOVED_FROM}: " in source, (
        "the log is appended to and never rewritten: the entry this move follows stands"
    )
