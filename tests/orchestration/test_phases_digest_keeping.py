"""The phases hand each digest what the work's run keeps back (ADR-0394 §2:3, §2:4).

A turn through the engine and its phases, where the mode decides, which no composed engine
is built in yet, so the case sets it on the harness's engine and its phases: the digest of
a search's result is handed the work's keeping as the cut stands, by which a fetch is never
kept back, and the turn answers as it would.
"""

from __future__ import annotations

from typing import Any

import pytest
from exchange_support import says, text_call
from test_engine_phases import _call, _conversation, _harness, _say, _settled

from ai_assistant.core.types import PeopleSet, RoundResponse
from ai_assistant.orchestration.cut import BlockKind, CutMode, Keeping
from ai_assistant.orchestration.digesting import DigestingStage
from ai_assistant.testing import FakeToolCallingCompleter
from ai_assistant.testing.searching import FakeWebSearcher

pytestmark = pytest.mark.anyio


async def test_a_search_s_digest_is_handed_the_work_s_keeping_and_reads_its_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handed: list[tuple[Keeping | None, Any]] = []
    digest = DigestingStage.digest_result

    async def recording(self: DigestingStage, *args: Any, **kwargs: Any) -> Any:
        digested = await digest(self, *args, **kwargs)
        handed.append((kwargs.get("keeping"), digested))
        return digested

    monkeypatch.setattr(DigestingStage, "digest_result", recording)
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
    harness.engine._cut_mode = CutMode.DECIDE
    phases = harness.engine._phases
    assert phases is not None
    phases.attach_cut_mode(CutMode.DECIDE)
    conversation = await _conversation(harness)

    await _say(harness, conversation, "when does the museum open?")
    await _settled(harness, conversation)

    ((keeping, digested),) = handed
    assert keeping is not None
    assert (keeping.against, keeping.fetch_floor) == ("cut", None)
    assert digested is not None
    assert [(one.kind, one.people, one.fetched) for one in digested.blocks] == [
        (BlockKind.RESULT, PeopleSet.anyone(), True)
    ]
