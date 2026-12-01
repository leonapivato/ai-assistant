"""A task listing carries its entries' say and level beside what a model is shown (§5:7).

ADR-0395 §5:7: no model is shown a say or a level. A call on the Task Scheduler carries
each entry's records through its result, which planning reads back into the listing and
renders without them; so the listing planning is shown is the same, byte for byte, whatever
the say and level its entries carry.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest
from test_planning import _call, _inputs, _stage

from ai_assistant.core.types import PeopleSet, RoundResponse, Say, Sureness
from ai_assistant.orchestration.cut import BuiltFrom
from ai_assistant.orchestration.planning import CallOutcome, CallOutcomeKind
from ai_assistant.orchestration.said import NOTHING, Recorded, Said
from ai_assistant.orchestration.task_scheduler import (
    ActivationEntry,
    TaskEntry,
    TaskListing,
    decode_listing,
    encode_listing,
)

if TYPE_CHECKING:
    from ai_assistant.orchestration.planning import PlanningInputs

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
#: What a work shown a forward nothing establishes writes.
LOWERED: Final = Said(say=Say.owner_with_a_stranger(), level=Sureness.NONE)


def _listing(said: Said) -> TaskListing:
    built = (Recorded(people=OWNER, said=said), Recorded(people=OWNER, said=NOTHING))
    task = TaskEntry(
        task_id="task:1",
        state="scheduled",
        falls_due="Friday at 9",
        instruction="Book the campsite.",
        outside=False,
        places=("the chat",),
        parent="act-1",
        parent_text="spawned in the chat",
        author="assistant",
        built_from=built,
    )
    ended = ActivationEntry(
        activation_id="act-2",
        started="Thursday at 8",
        place="the schedule",
        status="succeeded",
        input="Book the campsite.",
        outside=False,
        built_from=built,
    )
    return TaskListing(listed=True, scheduled=(task,), recent=(ended,))


async def _shown(listing: TaskListing) -> str:
    """The exchange planning's model is handed in the round after the call came back."""
    held = decode_listing(encode_listing(listing))
    assert held == listing, "the call's result carries every entry's records whole"
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", "list_tasks"),)), RoundResponse(text="done")
    )
    given: PlanningInputs = _inputs()
    planned = await stage.plan(given)
    outcome = CallOutcome(
        round_id=planned.round.id,
        call_id="c1",
        kind=CallOutcomeKind.DONE,
        result_id="result:1",
        tasks=held,
        tasks_from=BuiltFrom(held.built_from),
    )
    later = replace(
        given,
        work=planned.work,
        rounds=(planned.round,),
        labels=planned.labels,
        outcomes=(outcome,),
    )
    await stage.plan(later)
    return completer.calls[-1].exchange.model_dump_json()


async def test_the_listing_a_model_is_shown_is_the_same_whatever_its_entries_say() -> None:
    shown = await _shown(_listing(NOTHING))
    lowered = await _shown(_listing(LOWERED))

    assert "Book the campsite." in shown, "the listing is rendered"
    assert lowered == shown
    for word in ("stranger", "adds_no_one", "lowers_nothing", "person:owner"):
        assert word not in shown
