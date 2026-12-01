"""A task's lineage items carry the mark their task records (ADR-0394 §2:1).

A task's occurrence and its instruction are shown as the schedule's window, each item's
people the mark the task records (ADR-0370 §4:3, ADR-0393 §5:4).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from phases_support import phases_harness
from task_support import AT, activation, seams, spawn_effect
from test_phases_task_scheduler import _responder, _silent, _until_scheduled

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelIdentity,
    DueNow,
    ScheduledTaskAuthor,
    Sureness,
    TaskSpawn,
)
from ai_assistant.orchestration.phase_path import PhasePath
from ai_assistant.testing import OWNERS_MARK, OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from ai_assistant.orchestration.planning import PlaceItem

pytestmark = pytest.mark.anyio


async def test_a_task_s_lineage_items_carry_its_mark(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[PlaceItem, ...]] = []
    begin = PhasePath.begin_task

    def recording(self: PhasePath, **given: Any) -> Any:
        seen.append(tuple(given["lineage"]))
        return begin(self, **given)

    monkeypatch.setattr(PhasePath, "begin_task", recording)
    harness = phases_harness(_responder(_silent, _silent), task_scheduler=seams())
    spawned = await harness.plans.write_scheduled_task(
        TaskSpawn(
            placement=OWNERS_SCORE,
            mark=OWNERS_MARK,
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
            id="task:lineage",
            person=OWNER_PERSON_ID,
            author=ScheduledTaskAuthor.ASSISTANT,
            author_person=None,
            setting_level=Sureness.NONE,
            setting_connection=None,
            when=DueNow(),
            instruction="water the plants",
            set_in=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
            set_at=AT,
            outside_content=False,
        ),
        spawn_effect(activation()),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert spawned.task is not None
    await harness.engine.start()
    try:
        await _until_scheduled(harness, 1)
    finally:
        await harness.engine.aclose()

    (lineage,) = seen
    assert lineage
    assert {None if one.people is None else one.people.people for one in lineage} == {OWNERS_MARK}
