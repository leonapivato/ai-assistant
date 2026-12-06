"""The composition root wires ADR-0300 §5's tidy-up, and its values.

The interim run that started one at the freeze is gone with the switch (ADR-0309 §5:8);
planning's tidy-up call is what runs it (ADR-0307 §7, ADR-0300 §10:4), through the
phases' story calls. The scheduled tidy-up that also ran it, and the matters pass, are
removed while ADR-0416 stands (§3:1, §5:1), and planning's call keeps running it (§4:5).
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from ai_assistant.app import build_engine, composition
from ai_assistant.app.composition import (
    RECALL_THRESHOLDS,
    STORY_TIDY_UP_BUDGET,
    STORY_TIDY_UP_EXCERPT_CHARS,
    STORY_TIDY_UP_OTHER_STORIES,
    UNDERSTANDING_EXCERPT_CHARS,
    UNDERSTANDING_STORY_CANDIDATES,
)
from ai_assistant.core.config import Settings
from ai_assistant.orchestration.story_calls import StoryCalls
from ai_assistant.orchestration.story_tidy_up import StoryTidyUp

if TYPE_CHECKING:
    from pathlib import Path


def test_the_tidy_ups_values_are_this_lanes() -> None:
    assert STORY_TIDY_UP_EXCERPT_CHARS == UNDERSTANDING_EXCERPT_CHARS
    assert STORY_TIDY_UP_OTHER_STORIES == UNDERSTANDING_STORY_CANDIDATES
    assert timedelta(minutes=2) == STORY_TIDY_UP_BUDGET


async def test_planning_s_tidy_up_tidies_over_the_one_story_store_on_consolidations_route(
    tmp_path: Path,
) -> None:
    engine = build_engine(Settings(), data_dir=tmp_path)
    try:
        assert not hasattr(engine, "_interim_tidy_up"), "the interim run is gone"
        assert engine._phases is not None
        calls = engine._phases._story_calls
        assert isinstance(calls, StoryCalls)
        tidy_up = calls._tidy_up
        assert isinstance(tidy_up, StoryTidyUp)
        # One story store and one memory store, the engine surface's and the loop's,
        # through the one holder every pass reads by, bound to each run's sight
        # (ADR-0383 §9:1, ADR-0384 §7:1).
        assert tidy_up._stores is calls._stores
        assert tidy_up._stores._stories is engine._stories
        assert tidy_up._stores._memory is engine._memory
        # The route the deployment names for background work over its own records
        # (ADR-0328 §14:4), never the conversational one the phases reach through.
        assert engine._understanding is not None
        assert tidy_up._model is not engine._understanding._model
        assert (tidy_up._excerpt_chars, tidy_up._other_stories, tidy_up._budget) == (
            STORY_TIDY_UP_EXCERPT_CHARS,
            STORY_TIDY_UP_OTHER_STORIES,
            STORY_TIDY_UP_BUDGET,
        )
        # ADR-0303 §5:7: the lookalike search keeps what recall would, at recall's
        # threshold for the embedder this deployment wires.
        assert tidy_up._threshold == RECALL_THRESHOLDS[Settings().embedder]
    finally:
        await engine.aclose()


async def test_the_root_builds_no_scheduled_tidy_up_and_no_matters_pass(tmp_path: Path) -> None:
    """ADR-0416 §3:1, §5:1: both are removed, not left unwired; no setting arms them.

    A configuration naming the interval that armed them still loads, and still builds
    neither (§5:1).
    """
    settings = Settings(consolidation_interval=timedelta(hours=1))
    engine = build_engine(settings, data_dir=tmp_path)
    try:
        assert not hasattr(engine, "_scheduled_tidy_up")
        assert not hasattr(engine, "_matters_pass")
        assert not hasattr(engine, "tidy_stories")
        assert not hasattr(engine, "decide_story_flags")
    finally:
        await engine.aclose()
    for removed in (
        "SCHEDULED_TIDY_UP_THRESHOLD",
        "SCHEDULED_TIDY_UP_QUIET",
        "SCHEDULED_TIDY_UP_PER_RUN",
        "MATTERS_PASS_DECISIONS",
        "MattersPass",
        "ScheduledTidyUp",
    ):
        assert not hasattr(composition, removed), removed
    assert "matters_pass" not in {prompt.name for prompt in composition.PROMPTS}
