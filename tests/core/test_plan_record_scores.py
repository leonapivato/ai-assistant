"""ADR-0417 §6 on the plan store's records: a required score, and the built fields derived.

``ActivationEffect``, ``ObservationRecord``, ``ScheduledTask``, ``TaskSpawn`` and
``ApprovalRequest`` each carry ``score`` with no default, so no write can leave it out: a
constructor call without one does not type-check (mypy's ``call-arg``), and a value built
from fields without one is refused here. A task's and a request's mark is derived from the
score (§9:2), as their placement, say and level are.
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
    OWNER_PERSON_ID,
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
    Score,
    Stamp,
    Sureness,
    TaskSpawn,
    ToolCost,
    ToolDefinition,
    Viewers,
    converted_score,
    derived_level,
    derived_reach,
    derived_say,
    narrowed_to,
    plan_record_people_sets,
    privacy_of,
    rule_score,
)
from ai_assistant.testing import OWNERS_SCORE, with_phase_declaration
from ai_assistant.testing.scores import NO_ONES_STAMPS, OWNERS_SAY, placed_home_stamps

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
        round="r1",
        place="c-1",
        claimed_at=_AT,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )


def _observation() -> ObservationRecord:
    return ObservationRecord(
        episode="activation:act-1",
        state=ObservationState.SKIPPED,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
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
        when=DueNow(),
        instruction="water the plants",
        set_in=_CHAT,
        set_at=_AT,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


def _task() -> ScheduledTask:
    return ScheduledTask(
        id="t1",
        person="person:owner",
        **_SETTER,
        when=DueNow(),
        instruction="water the plants",
        parent="act-1",
        set_in=_CHAT,
        set_at=_AT,
        chain_length=1,
        occurrences=(ScheduledOccurrence(number=1, due_at=_AT),),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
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
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


_RECORDS: Final = {
    "effect": _effect,
    "observation": _observation,
    "spawn": _spawn,
    "task": _task,
    "request": _request,
}

_BUILT: Final = ("placement", "home", "say", "level", "mark")


@pytest.mark.parametrize("kind", list(_RECORDS))
def test_a_record_without_its_score_is_refused_and_stores_no_built_field(kind: str) -> None:
    """ADR-0417 §6:1, §9:2: the score is required, with no default, so a record built without
    one is no record; and none of its built fields is stored, each derived from the score."""
    record: BaseModel = _RECORDS[kind]()
    fields = record.model_dump()
    assert not set(fields) & set(_BUILT)
    del fields["score"]

    with pytest.raises(ValidationError, match="score"):
        type(record).model_validate(fields)


@pytest.mark.parametrize("kind", list(_RECORDS))
def test_each_record_round_trips_a_score_of_no_one_and_derives_its_mark(kind: str) -> None:
    """ADR-0417 §4:9, §9:2: a score whose privacy is no one is a value each type holds, and a
    task's and a request's mark is derived from it, as a placement's reach is."""
    record: BaseModel = _RECORDS[kind]()
    changed = type(record).model_validate({**record.model_dump(), "score": NO_ONES_STAMPS})

    assert type(record).model_validate_json(changed.model_dump_json()) == changed
    assert getattr(changed, "placement").reach == PeopleSet.no_one()  # noqa: B009 — any record
    if kind in {"spawn", "task", "request"}:
        assert getattr(changed, "mark") == PeopleSet.no_one()  # noqa: B009 — not every record


def test_the_people_sets_a_plan_record_carries_are_each_given() -> None:
    """§2:3: its derived reach first, a task's and a request's derived mark, and on an
    observation record each finding's derived reach and each framed memory's score."""
    request = _request().model_copy(update={"score": NO_ONES_STAMPS})
    supplied = Placement(reach=PeopleSet.anyone())
    finding = ObservationFinding(
        id="f1",
        episode="activation:act-1",
        claim="A claim.",
        rests_on=(InputPart(episode="activation:act-1", message=0),),
        score=rule_score(supplied),
    )
    observation = _observation().model_copy(update={"findings": (finding,)})

    assert plan_record_people_sets(_effect()) == (PeopleSet.owner(),)
    assert plan_record_people_sets(_task()) == (PeopleSet.owner(), PeopleSet.owner())
    assert plan_record_people_sets(request) == (PeopleSet.no_one(), PeopleSet.no_one())
    assert plan_record_people_sets(observation) == (PeopleSet.owner(), PeopleSet.anyone())


_SAM: Final = "person:sam"


def _stamped(speaker: str, *viewers: str) -> Score:
    return Score.of(
        Stamp(speaker=speaker, viewers=Viewers.named(viewers), sureness=Sureness.NORMAL)
    )


def test_a_replaces_score_narrows_its_mark_to_the_meet_where_two_people_are_admitted() -> None:
    """The PR's reading 44, as ruling A1 gives it: a replace's task is scored as both plan
    stores score it, the spawn's score narrowed to the replaced task's privacy under the
    spawn's own speakers (ADR-0417 §6's plans row, :func:`narrowed_to`). Its say and level
    stay the spawn's, and its derived mark is the meet of the two privacies, where the built
    mark was the spawn's alone: with a second person admitted, a spawn seen by the owner and
    Sam replacing a task seen by the owner alone gives a task seen by the owner alone, the
    hub not added beside them."""
    spawn = _stamped(OWNER_PERSON_ID, OWNER_PERSON_ID, _SAM)
    replaced = _stamped(OWNER_PERSON_ID, OWNER_PERSON_ID)

    task = _task().model_copy(update={"score": narrowed_to(spawn, privacy_of(replaced))})

    assert derived_reach(spawn) == PeopleSet.named(people=(OWNER_PERSON_ID, _SAM))
    assert privacy_of(task.score) == Viewers.named((OWNER_PERSON_ID,))
    assert task.score == Score.of(
        *spawn.stamps,
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=Viewers.named((OWNER_PERSON_ID,)),
            sureness=Sureness.NORMAL,
        ),
    )
    assert task.mark == PeopleSet.named(people=(OWNER_PERSON_ID,))
    assert (task.say, task.level) == (derived_say(spawn), derived_level(spawn))
