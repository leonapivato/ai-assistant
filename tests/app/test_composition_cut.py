"""The composition root's cut: deciding, as composed, and counting, built by hand (ADR-0394 §6).

The root fixes the mode at :data:`~ai_assistant.app.composition.CUT_MODE`, which this build
sets to deciding (§6:5), and constructs the engine with it; what that turns on is
``test_composition_audience_decides``'s. The counting build before it, the switch's undo,
is the same root with the value set back by hand: there each work's cut is taken once its
first pass's understanding is recorded and written as one ``reading_cut_counted`` event, in
codes and numbers alone, and what the work is shown and answers is what it was before.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from phases_composition_support import REPLY, build_phased
from structlog.testing import capture_logs

from ai_assistant.app import composition
from ai_assistant.core.types import PeopleSet, converted_viewers
from ai_assistant.orchestration.cut import CUT_COUNTED, RUN_COUNTED, BlockKind, CutMode

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

pytestmark = pytest.mark.anyio


def _counted(logs: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [dict(one) for one in logs if one["event"] in {CUT_COUNTED, RUN_COUNTED}]


def test_this_build_decides() -> None:
    """§6:1, §6:5: the build that added the cut counted; this one switches it."""
    assert composition.CUT_MODE is CutMode.DECIDE


async def test_the_engine_is_built_deciding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built = build_phased(tmp_path, monkeypatch)
    try:
        assert built.engine._cut_mode is CutMode.DECIDE
    finally:
        await built.engine.aclose()


async def test_an_engine_may_still_be_built_counting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The undo: the counting build is the same root with ``CUT_MODE`` set back."""
    monkeypatch.setattr(composition, "CUT_MODE", CutMode.COUNT)
    built = build_phased(tmp_path, monkeypatch)
    try:
        assert built.engine._cut_mode is CutMode.COUNT
    finally:
        await built.engine.aclose()


async def test_a_turn_in_the_owner_s_chat_at_its_own_level_counts_nothing_below_its_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§6's closing note: a chat at its own level, its cut the owner, keeps nothing back.
    The counting build, by hand."""
    monkeypatch.setattr(composition, "CUT_MODE", CutMode.COUNT)
    built = build_phased(tmp_path, monkeypatch)
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        await built.say("Is the camping trip still on?", conversation)
        with capture_logs() as logs:
            await built.say("And is the canoe booked?", conversation)
        answered = await built.answered(conversation)
    finally:
        await built.engine.aclose()

    assert answered == [REPLY, REPLY]
    (event,) = [one for one in _counted(logs) if one["event"] == CUT_COUNTED]
    assert (event["floor"], event["cut"], event["would_rerun"]) == ("owner", "owner", False)
    assert event["below"] == tuple((kind.value, 0) for kind in BlockKind)
    assert (event["sender"], event["reader"]) == (True, "work")
    assert event["blocks"] >= 2, "the input and the earlier turn's messages"
    # ADR-0394 §6:3, reading 6: the briefing counted once, a report what it adds.
    rounds = [one for one in _counted(logs) if one["event"] == RUN_COUNTED]
    assert [one["stage"] for one in rounds] == ["planning", "planning"]
    assert rounds[0]["blocks"] >= 2
    assert all(one["kept"] == tuple((kind.value, 0) for kind in BlockKind) for one in rounds)


async def test_a_turn_in_a_chat_set_to_anyone_counts_the_owner_s_records_below_its_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§4:3's condition, counted and not acted on: the work is shown and answers as it did.
    The counting build, by hand; deciding, the work re-runs
    (``test_composition_audience_decides``)."""
    monkeypatch.setattr(composition, "CUT_MODE", CutMode.COUNT)
    built = build_phased(tmp_path, monkeypatch)
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        await built.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(PeopleSet.anyone())
        )
        await built.say("Is the camping trip still on?", conversation)
        with capture_logs() as logs:
            await built.say("And is the canoe booked?", conversation)
        answered = await built.answered(conversation)
    finally:
        await built.engine.aclose()

    assert answered == [REPLY, REPLY]
    (event,) = [one for one in _counted(logs) if one["event"] == CUT_COUNTED]
    assert (event["floor"], event["cut"]) == ("anyone", "anyone")
    # The earlier reply, scored the home's people while ADR-0393 §4:4 holds, is below it.
    assert event["would_rerun"] is True
    below = dict(event["below"])
    assert below["message"] >= 1
    assert below["input"] == 0
    # Planning's briefing is shown the same records, and they are counted there too.
    briefing = next(one for one in _counted(logs) if one["event"] == RUN_COUNTED)
    assert briefing["stage"] == "planning"
    assert dict(briefing["kept"])["message"] >= 1
    assert dict(briefing["kept"])["input"] == 0
