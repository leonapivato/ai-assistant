"""The cut's say decides nothing while the check counts, through the engine (ADR-0398 §6:2).

Driven through a chat turn in the owner's chat at its own level, over a memory recall
finds: the owner's, so never below the cut's audience, but below its say (it holds a
stranger), or at a lower level than the work's (weak), which is below no cut (ADR-0407
§9:1). With the cut mode counting and with it deciding, the work does not re-run and every
stage is shown the memory; the say's ground's event counts the first, and nothing counts
the second.
"""

from __future__ import annotations

from typing import Final

import pytest
from phases_support import (
    chat_turn,
    entries,
    open_conversation,
    phases_harness,
    processing,
    replying,
)
from structlog.testing import capture_logs
from test_engine import AT
from understanding_support import STATED_PROPOSAL, recall_stage, understanding_stage

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ControllerRule,
    PeopleSet,
    Say,
    Sureness,
)
from ai_assistant.orchestration.cut import GROUNDS_CUT_COUNTED, CutMode
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePlaceSettingsStore,
)
from ai_assistant.testing.memories import memory

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
#: The person's words, which recall searches by.
ASKED: Final = "camping trip"
#: What only the memory below the cut's say, or at a lower level, says.
HELD_WORDS: Final = "camping trip with Ada"

SAY_ALONE: Final = {"say": Say.owner_with_a_stranger(), "level": LOWERS_NOTHING}
LEVEL_ALONE: Final = {"say": Say.owner(), "level": Sureness.WEAK}


@pytest.mark.parametrize("mode", [CutMode.COUNT, CutMode.DECIDE])
@pytest.mark.parametrize("said", [SAY_ALONE, LEVEL_ALONE], ids=["say-alone", "level-alone"])
async def test_a_block_below_the_say_or_at_a_lower_level_is_shown_and_makes_no_re_run(
    mode: CutMode, said: dict[str, object]
) -> None:
    store = FakeMemoryStore(now=lambda: AT)
    await store.add(memory("m-held", HELD_WORDS, placement=OWNERS_SCORE, **said))
    model = FakeModelProvider(reply=STATED_PROPOSAL)
    planning = replying()
    settings = FakePlaceSettingsStore()
    harness = phases_harness(
        planning,
        memory=store,
        understanding=understanding_stage(model=model),
        recall=recall_stage(store),
        place_settings=settings,
        cut_mode=mode,
    )
    conversation = await open_conversation(harness)
    await settings.set_start_level(f"conversation:{conversation}", OWNER)

    with capture_logs() as logs:
        _, episode = await chat_turn(harness, ASKED, conversation=conversation, message_id="m-1")

    record = processing(episode)
    assert ControllerRule.RERUN_DUE not in [rule for _, rule, _ in entries(record)]
    assert record.rerun is None
    assert [one.version for one in record.understanding] == [1]
    assert record.recall is not None
    assert [item.id for item in record.recall.items] == ["m-held"]
    assert len(model.calls) == 1
    assert "Ada" in str(model.calls[0].messages[1].content)
    assert "Ada" in planning.calls[0].exchange.briefing
    (event,) = [one for one in logs if one["event"] == GROUNDS_CUT_COUNTED]
    assert event["rerun_beyond_audience"] is (said is SAY_ALONE)
    assert dict(event["say_below"])["memory"] == (1 if said is SAY_ALONE else 0)
    assert "level_below" not in event
