"""The composition root's one pin reaches a task's fetch: counting, as composed.

ADR-0398 §6:1 adds no mode: a task's work's fetch (§5:1) decides from the check decision's
switch, whose mode the root fixes at :data:`~ai_assistant.app.composition.SAY_CHECK_MODE`
and builds the authorizer with (ADR-0397 §7:1). The engine reads it from its phases'
authorizer as it is built, so no second pin and no setting carries it. This build counts,
and the authorizer still refuses a deciding value, so no composed hub decides.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from phases_composition_support import build_phased, wired_phases

from ai_assistant.app import composition
from ai_assistant.orchestration.say_check import SayCheckMode

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.anyio


def test_this_build_counts() -> None:
    """§6:1: while the check counts, a task's work stays a work with no sender (§6:2)."""
    assert composition.SAY_CHECK_MODE is SayCheckMode.COUNT


async def test_the_engine_reads_the_one_pin_through_its_authorizer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built = build_phased(tmp_path, monkeypatch)
    try:
        phases = wired_phases(built.engine)
        assert phases._authorizing.say_check is SayCheckMode.COUNT
        assert phases.say_check_mode is SayCheckMode.COUNT
        assert built.engine._say_check is SayCheckMode.COUNT
    finally:
        await built.engine.aclose()


def test_no_hub_is_composed_with_the_check_deciding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The authorizer's refusal stands: the switch lane lifts it, not this one."""
    monkeypatch.setattr(composition, "SAY_CHECK_MODE", SayCheckMode.DECIDE)
    with pytest.raises(ValueError, match="decides only from its switch"):
        build_phased(tmp_path, monkeypatch)
