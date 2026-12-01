"""A digest cancelled once its model was shown a result is still counted (ADR-0394 §3:1, §6:3).

What a digest's model was shown is held as each call is made, so a digest cancelled beside
a failed step still keeps and counts it.
"""

from __future__ import annotations

from typing import Any

import pytest
from exchange_support import text_call
from phases_support import chat_turn, phases_harness
from test_engine_phases import _call
from test_phases_defects import _BrokenWriter, _StalledDigests

from ai_assistant.core.types import PeopleSet, RoundResponse
from ai_assistant.orchestration import cut, phase_path
from ai_assistant.orchestration.cut import BlockKind
from ai_assistant.testing import FakeToolCallingCompleter
from ai_assistant.testing.searching import FakeWebSearcher

pytestmark = pytest.mark.anyio


async def test_a_digest_cancelled_beside_a_failed_step_still_counts_what_it_was_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    counted: list[tuple[str, tuple[Any, ...]]] = []
    count = cut.counted_digest

    def recording(state: Any, run: str, blocks: Any, *, counting: bool) -> None:
        counted.append((run, tuple(blocks)))
        count(state, run, blocks, counting=counting)

    monkeypatch.setattr(phase_path, "counted_digest", recording)
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(
            calls=(
                text_call("Let me look that up."),
                _call("c1", "search_web", query="museum hours", looking_for="opening"),
            ),
        )
    )
    harness = phases_harness(
        completer,
        phases={
            "searcher": FakeWebSearcher(results=("Open daily from 9:00.",)),
            "wrap": _BrokenWriter,
            "digests": _StalledDigests(reply="unused"),
        },
    )

    await chat_turn(harness, "when does the museum open?")

    (blocks,) = [blocks for run, blocks in counted if run != "recall"]
    assert [(one.kind, one.people, one.fetched) for one in blocks] == [
        (BlockKind.RESULT, PeopleSet.anyone(), True)
    ]
