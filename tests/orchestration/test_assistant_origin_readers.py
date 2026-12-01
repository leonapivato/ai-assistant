"""ADR-0350 §6:12, §12:7: every reader that attributes an input by its origin.

An input whose origin is ``assistant`` is a scheduled task's instruction, which the Task
Scheduler pushes when the task falls due. Each reader that attributes an input by its
origin (ADR-0284 §2:3) attributes it as written by the assistant, never as something the
person said, and none shows its text as the person's.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from ai_assistant.core.episode_encoding import project_episode
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationUnderstanding,
    ChannelContext,
    ChannelIdentity,
    ControllerRule,
    ControllerStage,
    EpisodeProcessingRecord,
    EpisodeProjection,
    EpisodicMemory,
    MemorySource,
    Placement,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecordedChannelTrigger,
    RecordedTextInput,
    RecordHome,
    StageEntry,
    StageOutcome,
    UnderstandingProducer,
)
from ai_assistant.orchestration import matters_pass, planning, story_tidy_up, understanding
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.parties import (
    ASSISTANTS_WORDS,
)
from ai_assistant.testing.scores import OWNERS_SAY

_AT = datetime(2026, 10, 25, 8, tzinfo=UTC)
_SCHEDULE = ChannelIdentity(channel_type="task_scheduler", instance_id="schedule")
_INSTRUCTION = "INSTRUCTION-SENTINEL: check whether the listing is still up"
_USERS = "the user just sent"


def _scheduled_episode() -> EpisodicMemory:
    """A frozen episode of an activation the Task Scheduler started."""
    return EpisodicMemory(
        placement=Placement(),
        home=RecordHome.owners(),
        id="activation:step",
        content="",
        occurred_at=_AT,
        outcome="It is still listed.",
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
        processing_record=EpisodeProcessingRecord(
            activation_id="step",
            started_at=_AT,
            ended_at=_AT + timedelta(seconds=1),
            trigger=RecordedChannelTrigger(
                target=_SCHEDULE,
                channel=_SCHEDULE,
                payload=RecordedTextInput(text=_INSTRUCTION),
                context=ChannelContext(),
                reply=None,
                parties=ASSISTANTS_WORDS,
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            status=ProcessingStatus.COMPLETED,
            reason=ProcessingReason.RETURNED,
            understanding=(
                ActivationUnderstanding(
                    version=1,
                    recorded_at=_AT,
                    producer=UnderstandingProducer.INTERPRETATION,
                    meaning="Checking the apartment listing again.",
                ),
            ),
            stages=(
                StageEntry(
                    stage=ControllerStage.END,
                    due=ControllerRule.NOTHING_DUE,
                    started_at=_AT,
                    ended_at=_AT,
                    outcome=StageOutcome.DONE,
                ),
            ),
        ),
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )


def _projection() -> EpisodeProjection:
    return project_episode(_scheduled_episode(), excerpt_chars=400)


def _renderer() -> understanding._Renderer:
    """Understanding's renderer for one pass on the schedule, for the owner, named."""
    return understanding._Renderer(
        excerpt_chars=400,
        zone=ZoneInfo("UTC"),
        own_zone=False,
        naming=understanding._Naming(person_id=OWNER_PERSON_ID, name="Maren"),
        channel=_SCHEDULE,
        now=_AT,
        received_at=_AT,
        profiled=True,
    )


def test_understanding_attributes_the_input_it_reads_as_the_assistants_instruction() -> None:
    """The activation's own input: the system's task, never the person's words.

    ADR-0353 §3:2, §7:1: a ``task`` tag from the system, framed as scheduled work.
    """
    sentence, tag = _renderer()._stimulus(
        _INSTRUCTION,
        window=understanding.SuppliedWindow(ChannelContext()),
        parties=ASSISTANTS_WORDS,
        trigger=None,
        joined=(),
        by_position={},
    )

    assert "a step of scheduled work came due" in sentence
    assert tag == f'<task from="the system">{_INSTRUCTION}</task>'
    assert "Maren" not in sentence + tag


def test_understanding_attributes_an_earlier_step_as_work_the_assistant_scheduled() -> None:
    """An earlier step in memory: the system's task, its text not shown (ADR-0284 §8:1)."""
    rendered = "\n".join(_renderer()._remembered(_scheduled_episode(), admit_outside=True))

    assert 'origin="the schedule"' in rendered
    assert '<task from="the system" withheld="yes"/>' in rendered
    assert "Maren" not in rendered
    assert _INSTRUCTION not in rendered


def test_the_matters_pass_and_the_tidy_up_attribute_it_and_never_show_it_as_the_users() -> None:
    projection = _projection()

    passed = matters_pass._Episode(
        activation_id="step",
        home=RecordHome.owners(),
        linked=(),
        projection=projection,
        placement=OWNERS_SCORE,
    ).rendering("E1", {})
    tidied = story_tidy_up._Episode(
        activation_id="step",
        projection=projection,
        placement=OWNERS_SCORE,
        said=(OWNERS_SAY, LOWERS_NOTHING),
    ).rendering("E1")

    for rendered in (passed, tidied):
        assert "the assistant scheduled" in str(rendered["item"])
        assert "the_users_own_input" not in rendered
        assert _INSTRUCTION not in json.dumps(rendered, default=str)


def test_planning_shows_an_earlier_steps_input_as_the_assistants_and_not_its_text() -> None:
    """Planning's short view: the system's task, withheld, unmarked (ADR-0356 §9:1)."""
    lines, marked = planning.short_view(
        _projection(),
        "E1",
        naming=planning._Naming(person_id=OWNER_PERSON_ID, name="Maren"),
        at=lambda instant: instant.isoformat(),
        place=lambda kind, thing: None,
    )
    rendered = "\n".join(lines)

    assert '<task from="the system" withheld="yes"/>' in rendered
    assert "Maren" not in rendered
    assert _INSTRUCTION not in rendered
    assert marked is False
