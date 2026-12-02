"""The composition root's one pin reaches a task's fetch: deciding, as composed.

ADR-0398 §6:1 adds no mode: a task's work's fetch (§5:1) decides from the check decision's
switch, whose mode the root fixes at :data:`~ai_assistant.app.composition.SAY_CHECK_MODE`
and builds the authorizer with (ADR-0397 §7:1). The engine reads it from its phases'
authorizer as it is built, so no second pin and no setting carries it. This build is the
switch (ADR-0397 §7:6, ADR-0398 §6:6), and its cut decides too, so the arm is live.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from phases_composition_support import build_phased, wired_phases

from ai_assistant.app import composition
from ai_assistant.orchestration import cut as cut_module
from ai_assistant.orchestration.cut import has_a_sender
from ai_assistant.orchestration.say_check import SayCheckMode

if TYPE_CHECKING:
    from pathlib import Path

    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio


def test_this_build_decides() -> None:
    """§6:1: from the check's switch, a task's work is one with a sender (§5:1)."""
    assert composition.SAY_CHECK_MODE is SayCheckMode.DECIDE


async def test_the_engine_reads_the_one_pin_through_its_authorizer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built = build_phased(tmp_path, monkeypatch)
    try:
        phases = wired_phases(built.engine)
        assert phases._authorizing.say_check is SayCheckMode.DECIDE
        assert phases.say_check_mode is SayCheckMode.DECIDE
        assert built.engine._say_check is SayCheckMode.DECIDE
    finally:
        await built.engine.aclose()


def test_a_tasks_work_whose_author_is_a_person_is_one_with_a_sender(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§5:1: with the root's two values, a task's work whose author in advance is a person
    is no work with no sender, whatever its inputs hold."""
    # A task's work, as far as the one reading reads it: no sender among its inputs, and
    # facts carrying a person's authority in advance.
    state = cast("ActivationState", SimpleNamespace(held_senders=(), work_facts=None))
    monkeypatch.setattr(cut_module, "carries_in_advance", lambda _facts: True)
    assert has_a_sender(state, cut=composition.CUT_MODE, say_check=composition.SAY_CHECK_MODE)
    monkeypatch.setattr(cut_module, "carries_in_advance", lambda _facts: False)
    assert not has_a_sender(
        state, cut=composition.CUT_MODE, say_check=composition.SAY_CHECK_MODE
    ), "§5:3: one whose author is the assistant stays one with no sender"
