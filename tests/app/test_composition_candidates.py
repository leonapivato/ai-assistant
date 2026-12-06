"""Planning's side of the observer, as the composition root wires it (ADR-0416 §6).

While the observer does not run, neither ``remember`` nor ``note_reliance`` is offered,
registered or run (ADR-0416 §6:1-§6:2), and no observer is built or run on either trigger
(§3:1, §5:1). ADR-0328 §13's interim, under which ``remember`` wrote through
``MemoryPolicy``, stays retired with the composition root's switch that kept it (ADR-0329
§2:3, §19:3), so no constant and no setting can bring it back.

**Nothing here opens a socket.** Every case builds the engine over a hashing embedder and
closes it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ai_assistant.app import build_engine, composition
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.orchestration.acting import OwnRecordsByCapability
from ai_assistant.orchestration.phase_path import PhasePath
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE, REMEMBER_CAPABILITY

if TYPE_CHECKING:
    from pathlib import Path

    from ai_assistant.orchestration.engine import Engine

#: The capability ``note_reliance`` was offered under, which no declaration now holds.
_NOTE_RELIANCE: str = "note_reliance"


def _phases(tmp_path: Path) -> tuple[Engine, PhasePath]:
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    phases = engine._phases
    assert isinstance(phases, PhasePath)
    return engine, phases


def test_no_switch_and_no_setting_brings_the_interim_back() -> None:
    """ADR-0329 §2:3: ``remember`` writes nothing, and nothing a hub reads changes that."""
    assert not hasattr(composition, "REMEMBER_RECORDS_CANDIDATES")
    assert not any("candidate" in name for name in Settings.model_fields)


def test_no_constant_names_a_candidates_lookup_or_the_observer() -> None:
    """ADR-0416 §5:1: removed, not unwired: no bound of either is left to arm one."""
    assert not hasattr(composition, "CANDIDATE_LOOKUP_LIMIT")
    assert not [name for name in vars(composition) if name.startswith("OBSERVER_")]


async def test_neither_remember_nor_note_reliance_is_offered_or_run(tmp_path: Path) -> None:
    """ADR-0416 §6:1-§6:2: not offered, not registered, no runner, no label arguments."""
    engine, phases = _phases(tmp_path)
    try:
        offered = {str(one.capability) for one in await phases._offered()}
        assert REMEMBER_CAPABILITY not in offered
        assert _NOTE_RELIANCE not in offered
        assert await phases._tools.get(REMEMBER_CANDIDATE.id) is None
        assert await phases._tools.get(_NOTE_RELIANCE) is None
        runners = phases._acting._own_records
        # The Task Scheduler's runners sit beside the composition root's seam (ADR-0350 §4:3).
        while not isinstance(runners, OwnRecordsByCapability):
            runners = runners._beside  # type: ignore[attr-defined]  # the seam beside them
        assert REMEMBER_CAPABILITY not in runners._runners
        assert REMEMBER_CAPABILITY not in phases._label_arguments
        assert _NOTE_RELIANCE not in phases._label_arguments
    finally:
        await engine.aclose()


async def test_no_observer_is_built(tmp_path: Path) -> None:
    """ADR-0416 §3:1, §5:1: the engine is handed no observer and has no run to start."""
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    try:
        assert not hasattr(engine, "_observer")
        assert not hasattr(engine, "observe_episodes")
    finally:
        await engine.aclose()
