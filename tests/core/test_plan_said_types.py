"""ADR-0395 §4:1: the say and the level on the plan store's records.

Each ``ScheduledTask``, ``ApprovalRequest`` and ``ObservationRecord``, and ``TaskSpawn``,
the input ``write_scheduled_task`` mints a task from, carries a say and a level, required
with no default, beside its score; ``ActivationEffect`` carries neither. A request is taken
whole, so it is its own minting input. ``plan_record_said`` gives every record of one that
carries them, an observation record's framed memories among them, for ``stored_said`` to
judge (§2:5). ``PlanExport`` moves to 34 for them.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationEffect,
    ApprovalRequest,
    FramedMemory,
    InputPart,
    ObservationFinding,
    ObservationRecord,
    ObservationState,
    PlanExport,
    RecordHome,
    Say,
    ScheduledTask,
    Sureness,
    TaskSpawn,
    plan_record_said,
    stored_said,
)
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory

if TYPE_CHECKING:
    from pydantic import BaseModel

_AT: Final = datetime(2026, 11, 30, 9, tzinfo=UTC)
_EPISODE: Final = "activation:act-1"


@pytest.mark.parametrize(
    "model",
    [ScheduledTask, TaskSpawn, ApprovalRequest, ObservationRecord],
    ids=lambda one: one.__name__,
)
def test_each_record_and_input_carries_both_required_with_no_default(
    model: type[BaseModel],
) -> None:
    """§4:1: in the two names ADR-0393 §8:1 reserved, each required, with no default,
    beside its score (after its mark where it has one)."""
    names = list(model.model_fields)
    for name in ("say", "level"):
        assert model.model_fields[name].is_required(), (model.__name__, name)
    beside = "mark" if "mark" in names else "placement"
    assert names[names.index(beside) + 1 : names.index(beside) + 3] == ["say", "level"]


def test_an_effect_record_carries_neither() -> None:
    """§4:1: no writer of §3 puts text in an effect record."""
    assert not {"say", "level"} & set(ActivationEffect.model_fields)


def _observation(**fields: object) -> ObservationRecord:
    return ObservationRecord.model_validate(
        {
            "episode": _EPISODE,
            "home": RecordHome.owners(),
            "placement": OWNERS_SCORE,
            "say": Say.owner(),
            "level": LOWERS_NOTHING,
            "state": ObservationState.WAITING,
            **fields,
        }
    )


@pytest.mark.parametrize("missing", ["say", "level"])
def test_an_observation_record_without_either_does_not_validate(missing: str) -> None:
    """A write without a say or a level does not type-check, and does not validate."""
    held = _observation().model_dump()
    del held[missing]
    with pytest.raises(ValidationError):
        ObservationRecord.model_validate(held)


def test_plan_record_said_gives_the_record_and_each_framed_memory() -> None:
    """§4:1, #3838: an observation record's framed memories carry their own, each judged."""
    framed = tuple(
        FramedMemory(
            memory=memory(f"observed:{index}", "Ada.", say=Say.a_stranger(), level=Sureness.NONE)
        )
        for index in (1, 2)
    )
    finding = ObservationFinding(
        id="f1",
        episode=_EPISODE,
        claim="Ada is the sister.",
        rests_on=(InputPart(episode=_EPISODE),),
        framed=framed,
    )
    record = _observation(findings=(finding,))

    held = plan_record_said(record)

    assert held == (record, framed[0].memory, framed[1].memory)
    assert [stored_said(one) for one in held] == [
        (Say.owner(), LOWERS_NOTHING),
        (Say.a_stranger(), Sureness.NONE),
        (Say.a_stranger(), Sureness.NONE),
    ]


def test_a_framed_memory_naming_another_person_is_refused_by_its_judgment() -> None:
    """§2:5: ``stored_said`` refuses a framed memory's say naming anyone but the owner."""
    framed = FramedMemory(
        memory=memory("observed:1", "Ada.", say=Say(people=("person:bob",)), level=LOWERS_NOTHING)
    )
    finding = ObservationFinding(
        id="f1",
        episode=_EPISODE,
        claim="Ada is the sister.",
        rests_on=(InputPart(episode=_EPISODE),),
        framed=(framed,),
    )
    (_, held) = plan_record_said(_observation(findings=(finding,)))
    with pytest.raises(ValueError, match="no write may carry"):
        stored_said(held)


def test_the_plan_export_carries_the_fields_and_round_trips_them() -> None:
    """ADR-0039 §10: a reader of 33 refuses the fields as extra, so the label moved at 34;
    the document is at the current label (35, ADR-0408 §7:3)."""
    record = _observation(say=Say.owner_with_a_stranger(), level=Sureness.WEAK)
    export = PlanExport(exported_at=_AT, observations=(record,))

    assert export.schema_version == 35
    back = PlanExport.model_validate_json(export.model_dump_json())
    assert back == export
    assert (back.observations[0].say, back.observations[0].level) == (
        Say.owner_with_a_stranger(),
        Sureness.WEAK,
    )
