"""The line's second read of its window, bounded by position (ADR-0455 §5:2, ADR-0457 §7).

Pre-review B-M2 and B-m2: the line's second read admitted a hub's line by its claim and a
card by its request's writing, each at or before the first read's moment. A line is claimed,
with its words, before it is sent, and a card is recorded after its request is written, so a
line claimed before the first read and sent after it, and a card recorded after it, were in
the second read and not the first. From PI-b3b the second read is also bounded as the hub
chat's is (``ChatReader.windowed``): no line and no card past the input's last position,
which only narrows. Driven over ``test_telegram_reader``'s line, its reader read directly as
the engine's second read reads it (``engine._line_window_again``).

Each case was driven on this branch only; ``main`` is read, never run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from story_support import episode
from telegram_support import AT, text
from test_telegram_reader import _card_on_the_line, _Line, _said

from ai_assistant.testing import FakeMemoryStore, FakePlanStore

if TYPE_CHECKING:
    from ai_assistant.orchestration.understanding import TranscriptWindow

#: The input's one message, at its Telegram id.
INPUT_POSITION: Final = 40
#: A hub's line sent before the input, claimed before the first read.
EARLIER_LINE: Final = 21
#: A hub's line claimed before the first read and sent after the input, at a later id.
LATE_LINE: Final = 950


def _positions(window: TranscriptWindow) -> set[int]:
    return {one.position for one in window.messages}


async def test_b_m2_a_line_and_a_card_arriving_after_the_input_are_not_in_the_second_read() -> None:
    """Pre-review B-M2, B-m2; ADR-0455 §5:2 ("nothing written, frozen, ended or asked after
    its first read"), ADR-0457 §7 ("a card arriving between the first read and the re-run's
    start in neither second read"). A hub's line claimed at the first read's moment and sent
    at a position past the input's, and a card whose request was written at that moment and
    recorded past the input's position, as each arrives between the first read and the
    re-run's start. ``main`` read the window once. On the lane's head the second read held
    both, its claim and its writing at the moment; from PI-b3b neither is in it, while the
    hub's line sent before the input is, as in the first read. Driven on this branch."""
    memory = FakeMemoryStore(now=lambda: AT)
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(memory=memory, plans=plans)
    await _said(plans, "act-earlier", EARLIER_LINE, "Saturday is free.", at=AT)
    # A card is shown only where the sight returns its asking episode (second read BLK-1).
    await memory.add(episode("act-ask", text="Book the table"))
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    assert card.position is not None
    assert card.position > INPUT_POSITION, "the premise: the card came after the input"
    assert request.written_at <= AT, "the premise: its request written by the first read"
    await _said(plans, "act-late", LATE_LINE, "Running late.", at=AT)
    line.fake.hold(text(10, "and then?", message_id=INPUT_POSITION))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()
    (taken,) = line.inputs

    unbounded = (await line.reader.windowed(taken, sight=line.sight)).window
    again = (await line.reader.windowed(taken, sight=line.sight, read_at=AT)).window

    assert unbounded is not None
    assert again is not None
    assert {EARLIER_LINE, card.position, LATE_LINE} <= _positions(unbounded)
    assert EARLIER_LINE in _positions(again)
    assert card.position not in _positions(again)
    assert LATE_LINE not in _positions(again)
