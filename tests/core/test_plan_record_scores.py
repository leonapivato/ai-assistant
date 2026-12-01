"""ADR-0393 §4:2 and §5:4 on the plan store's records: a required score, and a task's mark.

``ActivationEffect``, ``ObservationRecord``, ``ScheduledTask`` and ``ApprovalRequest`` each
carry ``placement`` with no default, and a task, its spawn and a request ``mark``, so no
write can leave either out: a constructor call without one does not type-check (mypy's
``call-arg``), and a value built from fields without one is refused here.
:func:`plan_record_people_sets` gives every set such a record carries, for each writer to
judge by ``people_set_may_be_written`` (§2:3).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Final

import pytest
from pydantic import BaseModel, ValidationError

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationEffect,
    ApprovalRequest,
    ChannelIdentity,
    CostBasis,
    DueNow,
    Idempotency,
    InputPart,
    ObservationFinding,
    ObservationRecord,
    ObservationState,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    RequestedCall,
    Reversibility,
    RiskLevel,
    ScheduledOccurrence,
    ScheduledTask,
    ScheduledTaskAuthor,
    Sureness,
    TaskSpawn,
    ToolCost,
    ToolDefinition,
    plan_record_people_sets,
)
from ai_assistant.testing import OWNERS_MARK, OWNERS_SCORE, with_phase_declaration
from ai_assistant.testing.scores import OWNERS_SAY

_AT: Final = datetime(2026, 11, 29, 9, tzinfo=UTC)
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
_NO_ONE: Final = Placement(reach=PeopleSet.no_one(), set_by=PlacementSetter.DERIVED, set_at=_AT)


def _tool() -> ToolDefinition:
    return ToolDefinition(
        **with_phase_declaration(  # type: ignore[arg-type]  # heterogeneous test kwargs
            {
                "id": "stays",
                "capability": "book_stay",
                "description": "Book a stay.",
                "risk_level": RiskLevel.HIGH,
                "reversibility": Reversibility.IRREVERSIBLE,
                "side_effecting": True,
                "reads": (),
                "writes": (),
                "discloses": (),
                "cost": ToolCost(basis=CostBasis.FREE),
                "idempotency": Idempotency.NONE,
                "parameters_schema": {"type": "object", "properties": {}},
            }
        )
    )


def _effect() -> ActivationEffect:
    return ActivationEffect(
        id="e1",
        activation_id="act-1",
        home=RecordHome.owners(),
        placement=OWNERS_SCORE,
        round="r1",
        place="c-1",
        claimed_at=_AT,
    )


def _observation() -> ObservationRecord:
    return ObservationRecord(
        episode="activation:act-1",
        home=RecordHome.owners(),
        placement=OWNERS_SCORE,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
        state=ObservationState.SKIPPED,
    )


_SETTER: Final[dict[str, Any]] = {
    "author": ScheduledTaskAuthor.ASSISTANT,
    "author_person": None,
    "setting_level": Sureness.NONE,
    "setting_connection": None,
}


def _spawn() -> TaskSpawn:
    return TaskSpawn(
        id="t1",
        person="person:owner",
        **_SETTER,
        placement=OWNERS_SCORE,
        mark=OWNERS_MARK,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
        when=DueNow(),
        instruction="water the plants",
        set_in=_CHAT,
        set_at=_AT,
    )


def _task() -> ScheduledTask:
    return ScheduledTask(
        id="t1",
        person="person:owner",
        **_SETTER,
        placement=OWNERS_SCORE,
        mark=OWNERS_MARK,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
        when=DueNow(),
        instruction="water the plants",
        parent="act-1",
        set_in=_CHAT,
        set_at=_AT,
        chain_length=1,
        occurrences=(ScheduledOccurrence(number=1, due_at=_AT),),
    )


def _request() -> ApprovalRequest:
    return ApprovalRequest(
        id="q1",
        person="person:owner",
        activation_id="act-ask",
        round="r1",
        call=RequestedCall(tool=_tool(), values={}),
        why="You asked me to book it.",
        written_at=_AT,
        expires_at=_AT + timedelta(hours=24),
        placement=OWNERS_SCORE,
        mark=OWNERS_MARK,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )


_RECORDS: Final = {
    "effect": _effect,
    "observation": _observation,
    "spawn": _spawn,
    "task": _task,
    "request": _request,
}

_REQUIRED: Final = [
    ("effect", "placement"),
    ("observation", "placement"),
    ("spawn", "placement"),
    ("spawn", "mark"),
    ("task", "placement"),
    ("task", "mark"),
    ("request", "placement"),
    ("request", "mark"),
]


@pytest.mark.parametrize(("kind", "field"), _REQUIRED, ids=[f"{k}-{f}" for k, f in _REQUIRED])
def test_a_record_without_its_score_or_its_mark_is_refused(kind: str, field: str) -> None:
    """§4:2, §5:4: required, with no default, so a record built without one is no record."""
    record: BaseModel = _RECORDS[kind]()
    fields = record.model_dump()
    assert field in fields
    del fields[field]

    with pytest.raises(ValidationError, match=field):
        type(record).model_validate(fields)


@pytest.mark.parametrize("kind", list(_RECORDS))
def test_each_record_round_trips_its_score_and_mark(kind: str) -> None:
    """A score of no one, and a mark of no one, are values the type holds (§2:1)."""
    record: BaseModel = _RECORDS[kind]()
    update: dict[str, object] = {"placement": _NO_ONE}
    if "mark" in type(record).model_fields:
        update["mark"] = PeopleSet.no_one()
    changed = type(record).model_validate({**record.model_dump(), **update})

    assert type(record).model_validate_json(changed.model_dump_json()) == changed
    assert changed.model_dump()["placement"] == _NO_ONE.model_dump()


def test_the_people_sets_a_plan_record_carries_are_each_given() -> None:
    """§2:3: its score's reach first, a task's and a request's mark, and on an observation
    record each finding's supply and each framed memory's score, for every writer to judge."""
    guest = PeopleSet.named(people=("person:guest",))
    task = _task().model_copy(update={"mark": guest})
    request = _request().model_copy(update={"placement": _NO_ONE})
    supplied = Placement(reach=guest, set_by=PlacementSetter.DERIVED, set_at=_AT)
    finding = ObservationFinding(
        id="f1",
        episode="activation:act-1",
        claim="A claim.",
        rests_on=(InputPart(episode="activation:act-1", message=0),),
        supply=supplied,
    )
    observation = _observation().model_copy(update={"findings": (finding,)})

    assert plan_record_people_sets(_effect()) == (PeopleSet.owner(),)
    assert plan_record_people_sets(task) == (PeopleSet.owner(), guest)
    assert plan_record_people_sets(request) == (PeopleSet.no_one(), PeopleSet.owner())
    assert plan_record_people_sets(observation) == (PeopleSet.owner(), guest)
