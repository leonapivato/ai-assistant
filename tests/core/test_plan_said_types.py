"""ADR-0395 §4:1, as ADR-0417 §9:2 derives them: the say and the level on the plan's records.

Each ``ScheduledTask``, ``ApprovalRequest`` and ``ObservationRecord``, and ``TaskSpawn``,
the input ``write_scheduled_task`` mints a task from, stores one score and derives its say
and level from it; ``ActivationEffect`` carries neither. ``plan_record_said`` gives every
record of one that stores who said it, an observation record's findings and framed
memories among them, for ``stored_record_judged`` to judge (ADR-0395 §2:5, ADR-0417 §10:1).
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
    Memory,
    ObservationFinding,
    ObservationRecord,
    ObservationState,
    PlanExport,
    Say,
    ScheduledTask,
    Sureness,
    TaskSpawn,
    converted_score,
    plan_record_said,
    stored_record_judged,
)
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from pydantic import BaseModel

_AT: Final = datetime(2026, 11, 30, 9, tzinfo=UTC)
_EPISODE: Final = "activation:act-1"


@pytest.mark.parametrize(
    "model",
    [ScheduledTask, TaskSpawn, ApprovalRequest, ObservationRecord],
    ids=lambda one: one.__name__,
)
def test_each_record_and_input_derives_both_from_its_score(
    model: type[BaseModel],
) -> None:
    """ADR-0417 §9:2: neither is stored; each is derived from the required score."""
    assert model.model_fields["score"].is_required(), model.__name__
    assert not {"say", "level"} & set(model.model_fields), model.__name__
    for name in ("say", "level"):
        assert isinstance(getattr(model, name), property), (model.__name__, name)


def test_an_effect_record_carries_neither() -> None:
    """§4:1: no writer of §3 puts text in an effect record."""
    assert not {"say", "level"} & set(ActivationEffect.model_fields)


def _observation(**fields: object) -> ObservationRecord:
    return ObservationRecord.model_validate(
        {
            "episode": _EPISODE,
            "score": converted_score(Say.owner(), LOWERS_NOTHING, OWNERS_SCORE),
            "state": ObservationState.WAITING,
            **fields,
        }
    )


def test_an_observation_record_given_a_say_and_a_level_without_a_placement_is_refused() -> None:
    """ADR-0417 §9:3: only a say, a level and a placement together convert to a score."""
    held = _observation().model_dump()
    del held["score"]
    with pytest.raises(ValidationError):
        ObservationRecord.model_validate({**held, "say": Say.owner(), "level": LOWERS_NOTHING})


def test_plan_record_said_gives_the_record_each_finding_and_each_framed_memory() -> None:
    """§4:1, #3838, ADR-0417 §6: an observation record's findings carry their own score, and
    its framed memories their own say and level, each judged."""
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
        score=OWNERS_STAMPS,
    )
    record = _observation(findings=(finding,))

    held = plan_record_said(record)

    assert held == (record, finding, framed[0].memory, framed[1].memory)
    # A framed memory stores its score from ADR-0417's format step (§9:1), judged as a
    # write judges a scored record's, and derives its say and level (§9:2).
    for one in held[2:]:
        stored_record_judged(one)
    assert [(one.say, one.level) for one in held[2:] if isinstance(one, Memory)] == [
        (Say.a_stranger(), Sureness.NONE),
        (Say.a_stranger(), Sureness.NONE),
    ]


def test_a_framed_memory_naming_another_person_is_refused_by_its_judgment() -> None:
    """§2:5: ``stored_record_judged`` refuses a framed memory's say naming anyone but the
    owner."""
    framed = FramedMemory(
        memory=memory("observed:1", "Ada.", say=Say(people=("person:bob",)), level=LOWERS_NOTHING)
    )
    finding = ObservationFinding(
        id="f1",
        episode=_EPISODE,
        claim="Ada is the sister.",
        rests_on=(InputPart(episode=_EPISODE),),
        framed=(framed,),
        score=OWNERS_STAMPS,
    )
    (_, _, held) = plan_record_said(_observation(findings=(finding,)))
    # From ADR-0417's format step the framed memory stores its score (§9:1), refused by
    # the judgment of a scored record's (§10:2).
    with pytest.raises(ValueError, match="may not be stored"):
        stored_record_judged(held)


def test_the_plan_export_carries_the_fields_and_round_trips_them() -> None:
    """ADR-0039 §10: a reader of 33 refuses the fields as extra, so the label moved at 34;
    the document is at the current label (37, ADR-0418 §5:5)."""
    record = _observation(
        score=converted_score(Say.owner_with_a_stranger(), Sureness.WEAK, OWNERS_SCORE)
    )
    export = PlanExport(exported_at=_AT, observations=(record,))

    assert export.schema_version == 37
    back = PlanExport.model_validate_json(export.model_dump_json())
    assert back == export
    assert (back.observations[0].say, back.observations[0].level) == (
        Say.owner_with_a_stranger(),
        Sureness.WEAK,
    )
