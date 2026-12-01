"""A result digested beside acting is counted by its tool's people (ADR-0394 §2:1, §6:3).

Digesting runs while acting may still run (ADR-0308 §4:2), so the tool a result came from
is noted as the result is first held, and its digest's blocks carry reading 5's people.
"""

from __future__ import annotations

from typing import Any

import pytest
from exchange_support import says, text_call
from test_engine_phases import _call, _conversation, _harness, _say, _settled

from ai_assistant.core.types import PeopleSet, RoundResponse
from ai_assistant.orchestration import cut, phase_path
from ai_assistant.orchestration.cut import BlockKind
from ai_assistant.testing import FakeToolCallingCompleter
from ai_assistant.testing.searching import FakeWebSearcher

pytestmark = pytest.mark.anyio


async def test_a_search_s_digest_is_counted_as_public_content_while_acting_runs(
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
                _call("c1", "search_web", query="museum hours", looking_for="when it opens"),
            ),
        ),
        says("It opens at nine.", call_id="say-2"),
        RoundResponse(),
    )
    harness = _harness(completer, searcher=FakeWebSearcher(results=("Open daily, 9 to 5.",)))
    conversation = await _conversation(harness)

    await _say(harness, conversation, "when does the museum open?")
    await _settled(harness, conversation)

    (blocks,) = [blocks for run, blocks in counted if run != "recall"]
    assert [(one.kind, one.people, one.fetched) for one in blocks] == [
        (BlockKind.RESULT, PeopleSet.anyone(), True)
    ]
