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

    def recording(state: Any, blocks: Any, *, counting: bool) -> None:
        counted.append(("digest", tuple(blocks)))
        count(state, blocks, counting=counting)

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


async def test_a_digest_that_read_nothing_is_code_s_notice_and_leaves_the_mark(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0394 §2:1: where a digest comes back with nothing read, planning is shown code's
    notice alone, built from no record, so the mark is what it was."""
    from ai_assistant.orchestration.digesting import DigestingStage  # noqa: PLC0415

    async def vanished(*_args: Any, **_kwargs: Any) -> None:
        return None

    monkeypatch.setattr(DigestingStage, "digest_result", vanished)
    rounds: list[tuple[tuple[Any, ...], PeopleSet, PeopleSet]] = []
    count = cut.counted_round

    def recording(state: Any, run: str, blocks: Any, *, briefing: bool, counting: bool) -> None:
        before = state.mark
        count(state, run, blocks, briefing=briefing, counting=counting)
        rounds.append((tuple(blocks), before, state.mark))

    monkeypatch.setattr(phase_path, "counted_round", recording)
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(
            calls=(
                text_call("Let me look that up."),
                _call("c1", "search_web", query="museum hours", looking_for="when it opens"),
            ),
        ),
        says("I could not read it.", call_id="say-2"),
        RoundResponse(),
    )
    harness = _harness(completer, searcher=FakeWebSearcher(results=("Open daily, 9 to 5.",)))
    conversation = await _conversation(harness)

    await _say(harness, conversation, "when does the museum open?")
    await _settled(harness, conversation)

    (evidence, before, after) = next(
        ([one for one in blocks if one.kind is BlockKind.EVIDENCE], before, after)
        for blocks, before, after in rounds
        if any(one.kind is BlockKind.EVIDENCE for one in blocks)
    )
    assert [(one.people, one.fetched) for one in evidence] == [(PeopleSet.anyone(), True)]
    assert after == before
