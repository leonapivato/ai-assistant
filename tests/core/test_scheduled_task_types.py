"""ADR-0350 §12:1-§12:3, §12:7-§12:8: the Task Scheduler's types in ``core``.

The scheduled task, its occurrence and their enumerations; the spawn the plan store writes
one from and what it answers; the two label kinds; the round's place; and the export's
new parts. Behaviour over a store is the ``PlanStore`` conformance suite's.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    ENDED_OCCURRENCE_STATES,
    LOWERS_NOTHING,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    SCHEDULED_TASK_INSTRUCTION_MAX_CHARS,
    UNKNOWN,
    ChannelIdentity,
    DueAfterTasks,
    DueAt,
    DueNow,
    LabelKind,
    OccurrencePush,
    OccurrenceState,
    PlanExport,
    PlanningLabel,
    PlanningRound,
    ScheduledOccurrence,
    ScheduledTask,
    ScheduledTaskAuthor,
    ScheduledTaskCancel,
    ScheduledTaskWrite,
    Sureness,
    TaskRefusal,
    TaskSpawn,
    TaskWriteAnswer,
    label_prefix,
    reach_score,
)
from ai_assistant.testing import OWNERS_MARK, OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_SAY

_AT = datetime(2026, 10, 25, 8, tzinfo=UTC)
_HUB_CHAT = ChannelIdentity(channel_type="conversation", instance_id="c-1")
_LINE = ChannelIdentity(channel_type="telegram", instance_id="line")


#: A task's score and its mark (ADR-0393 §4:2, §5:4), each required: the owner's.
_SCORED: Final[dict[str, Any]] = {
    "placement": OWNERS_SCORE,
    "mark": OWNERS_MARK,
    # ADR-0395 §4:1: its instruction's say and level, each required.
    "say": OWNERS_SAY,
    "level": LOWERS_NOTHING,
}


def _set_by(author: object) -> dict[str, Any]:
    """Who set a task of ``author`` (ADR-0368 §6:1): the person at normal, or no one at none.

    ADR-0418 §5:7: as its requesters, the owner (at normal, the instruction's score's) or
    Unknown alone. With the task's score and mark beside them, which every task and spawn
    carries.
    """
    if author is ScheduledTaskAuthor.PERSON:
        return {"requesters": (OWNER_PERSON_ID,), "setting_connection": None, **_SCORED}
    return {"requesters": (UNKNOWN,), "setting_connection": None, **_SCORED}


def _task(**fields: Any) -> ScheduledTask:
    """A task due now, set in a conversation, with fields overridden."""
    return ScheduledTask.model_validate(
        {
            "id": "t1",
            "when": DueNow(),
            "instruction": "remind me to call Mom",
            "parent": "act-1",
            "set_in": _HUB_CHAT,
            "set_at": _AT,
            "chain_length": 1,
            "occurrences": (ScheduledOccurrence(number=1, due_at=_AT),),
            **_set_by(ScheduledTaskAuthor.PERSON),
            **fields,
        }
    )


# --- the enumerations (§12:1) ---------------------------------------------------------


def test_the_author_and_the_state_enumerations_are_the_decisions() -> None:
    """§12:1: the person or the assistant; and the eight states, in the decision's order."""
    assert [one.value for one in ScheduledTaskAuthor] == ["person", "assistant"]
    assert [one.value for one in OccurrenceState] == [
        "pending",
        "pushed",
        "done",
        "couldnt_finish",
        "stopped",
        "interrupted",
        "cancelled",
        "skipped",
    ]
    assert set(OccurrenceState) - ENDED_OCCURRENCE_STATES == {
        OccurrenceState.PENDING,
        OccurrenceState.PUSHED,
    }


# --- the occurrence --------------------------------------------------------------------


def test_an_occurrence_counts_its_pushes_and_names_the_one_it_is_pushed_to() -> None:
    """§8:5: the count is the activations named; the last names a pushed occurrence."""
    pushed = ScheduledOccurrence(
        number=1, due_at=_AT, state=OccurrenceState.PUSHED, activations=("a1", "a2")
    )
    again = pushed.model_copy(update={"state": OccurrenceState.PENDING})

    assert (pushed.pushes, pushed.pushed_to, pushed.ended) == (2, "a2", False)
    assert (again.pushes, again.pushed_to) == (2, None)


@pytest.mark.parametrize(
    ("fields", "fault"),
    [
        ({"state": OccurrenceState.DONE, "activations": ("a1",)}, "when it ended"),
        ({"ended_at": _AT}, "when it ended"),
        ({"state": OccurrenceState.PUSHED}, "names its activation"),
        (
            {"state": OccurrenceState.PUSHED, "activations": ("a1",), "due_at": None},
            "fell due",
        ),
        ({"activations": ("a1", "a1")}, "each activation once"),
        ({"second_try": True}, "pushed again"),
        (
            {"state": OccurrenceState.SKIPPED, "activations": ("a1",), "ended_at": _AT},
            "never pushed",
        ),
    ],
)
def test_an_occurrence_whose_parts_disagree_is_refused(fields: dict[str, Any], fault: str) -> None:
    with pytest.raises(ValidationError, match=fault):
        ScheduledOccurrence.model_validate({"number": 1, "due_at": _AT, **fields})


def test_a_waiting_occurrence_has_no_due_instant_until_its_waits_end() -> None:
    """§5:4: pending with no instant is a task waiting on named tasks."""
    waiting = ScheduledOccurrence(number=1)
    assert (waiting.state, waiting.due_at) == (OccurrenceState.PENDING, None)


# --- the task --------------------------------------------------------------------------


def test_a_task_round_trips_and_reads_its_ending_from_its_occurrence() -> None:
    """§3:6: every part it holds survives its JSON, and it ends when its occurrence does."""
    task = _task(
        when=DueAt(at=_AT + timedelta(hours=1)),
        places=(_LINE, _HUB_CHAT),
        outside_content=True,
        occurrences=(
            ScheduledOccurrence(
                number=1,
                due_at=_AT + timedelta(hours=1),
                state=OccurrenceState.DONE,
                activations=("a1",),
                ended_at=_AT + timedelta(hours=2),
            ),
        ),
    )

    assert ScheduledTask.model_validate_json(task.model_dump_json()) == task
    assert (task.pending, task.ended, task.ended_at) == (False, True, _AT + timedelta(hours=2))
    assert task.activations == ("a1",)
    assert task.occurrence(1) is task.occurrences[0]
    assert task.occurrence(2) is None


@pytest.mark.parametrize(
    ("fields", "fault"),
    [
        ({"occurrences": (ScheduledOccurrence(number=2, due_at=_AT),)}, "numbered from one"),
        (
            {
                "occurrences": (
                    ScheduledOccurrence(number=1, due_at=_AT),
                    ScheduledOccurrence(number=2, due_at=_AT),
                )
            },
            "a task with no rule holds one occurrence",
        ),
        ({"places": (_LINE, _LINE)}, "each place once"),
        ({"when": DueAfterTasks(tasks=("t1",))}, "never waits on itself"),
        ({"occurrences": (ScheduledOccurrence(number=1, due_at=_AT + timedelta(1)),)}, "set"),
        ({"when": DueAt(at=_AT + timedelta(hours=1))}, "falls due at it"),
        ({"instruction": "x" * (SCHEDULED_TASK_INSTRUCTION_MAX_CHARS + 1)}, "at most"),
        ({"instruction": "  "}, "blank"),
        ({"chain_length": 0}, "greater than or equal"),
    ],
)
def test_a_task_whose_parts_disagree_is_refused(fields: dict[str, Any], fault: str) -> None:
    with pytest.raises(ValidationError, match=fault):
        _task(**fields)


# --- who set it (ADR-0368 §6:1, §6:3, §6:4) --------------------------------------------


def test_a_task_records_who_set_it_and_round_trips() -> None:
    """§6:1, §6:3, §6:4: the person its author names, the level, and the connection."""
    # ADR-0418 §5:7: the level is read from the instruction's score, the owner's at weak.
    task = _task(level=Sureness.WEAK, setting_connection="telegram:line")

    assert (task.author_person, task.setting_level, task.setting_connection) == (
        "person:owner",
        Sureness.WEAK,
        "telegram:line",
    )
    assert ScheduledTask.model_validate_json(task.model_dump_json()) == task


def test_a_task_the_person_set_may_record_the_person_at_none() -> None:
    """A level its setting work carried for the person that was not recorded is none."""
    assert _task(level=Sureness.NONE).setting_level is Sureness.NONE


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("person", OWNER_PERSON_ID),
        ("author", ScheduledTaskAuthor.PERSON),
        ("author_person", OWNER_PERSON_ID),
        ("setting_level", Sureness.NORMAL),
    ],
)
def test_a_task_records_who_set_it_by_its_requesters_alone(field: str, value: object) -> None:
    """§6:1 as ADR-0418 §5:5 and §5:7 read it: what can still be written of who set a task.

    A task and a spawn store their requesters, required and never empty, and nothing else of
    who set them: each of the four fields ``main`` stored is refused as extra, so no setter
    can disagree with its author (``main``'s refusal of a disagreeing one has nothing left
    to refuse), and the author, its person and the level are derived (§5:7).
    """
    extra = rf"(?m)^{field}\n\s+Extra inputs are not permitted"
    with pytest.raises(ValidationError, match=extra):
        _task(**{field: value})
    with pytest.raises(ValidationError, match=extra):
        _spawn(**{field: value})
    with pytest.raises(ValidationError, match="requesters"):
        _task(requesters=())


def test_a_task_no_person_requested_has_the_assistant_as_author_at_none() -> None:
    """§6:1, ADR-0418 §5:7: Unknown alone is the assistant's, at none, whatever its score."""
    task = _task(requesters=(UNKNOWN,), level=Sureness.WEAK)
    spawn = _spawn(level=Sureness.WEAK)
    for one in (task, spawn):
        assert (one.author, one.author_person, one.setting_level, one.person) == (
            ScheduledTaskAuthor.ASSISTANT,
            None,
            Sureness.NONE,
            OWNER_PERSON_ID,
        )


@pytest.mark.parametrize(
    "connection", ["conversation:c-1", "task_scheduler:schedule", "approvals:a", "line", ""]
)
def test_a_task_records_a_connection_only_as_a_line_names_one(connection: str) -> None:
    """§6:4, ADR-0376 §2:4: the system's own chat as one, and never the schedule."""
    with pytest.raises(ValidationError):
        _task(setting_connection=connection)
    assert _task(setting_connection=OWN_CHAT_CONNECTION).setting_connection == "conversation"


# ADR-0418 §5:7: the stored who-set-it is its requesters and its connection.
@pytest.mark.parametrize("missing", ["requesters", "setting_connection"])
def test_a_task_stored_before_it_recorded_who_set_it_does_not_validate(missing: str) -> None:
    """Each field is required: a task from before them reads only as the upgrade wrote it."""
    held = _task().model_dump(mode="json")
    del held[missing]
    with pytest.raises(ValidationError, match=missing):
        ScheduledTask.model_validate(held)


def test_a_wait_names_each_task_once_and_at_least_one() -> None:
    """§5:4: a hub event naming tasks names some, and none twice."""
    with pytest.raises(ValidationError):
        DueAfterTasks(tasks=())
    with pytest.raises(ValidationError, match="each task it names once"):
        DueAfterTasks(tasks=("t1", "t1"))


# --- the spawn and what the store answers ---------------------------------------------


def _spawn(**fields: Any) -> TaskSpawn:
    return TaskSpawn.model_validate(
        {
            "id": "t2",
            "when": DueNow(),
            "instruction": "check back",
            "set_in": _HUB_CHAT,
            "set_at": _AT,
            **_set_by(ScheduledTaskAuthor.ASSISTANT),
            **fields,
        }
    )


@pytest.mark.parametrize(
    ("fields", "fault"),
    [
        ({"places": (_HUB_CHAT, _HUB_CHAT)}, "each place once"),
        ({"when": DueAfterTasks(tasks=("t2",))}, "never waits on itself"),
        ({"replaces": "t2"}, "never the one it writes"),
    ],
)
def test_a_spawn_whose_parts_disagree_is_refused(fields: dict[str, Any], fault: str) -> None:
    with pytest.raises(ValidationError, match=fault):
        _spawn(**fields)


def test_a_write_carries_its_task_or_its_reason_as_its_answer_says() -> None:
    """§3:3, §4:5: the task exactly where written, the reason exactly where refused."""
    ScheduledTaskWrite(answer=TaskWriteAnswer.WRITTEN, task=_task())
    ScheduledTaskWrite(answer=TaskWriteAnswer.REFUSED, reason=TaskRefusal.CHAIN_LIMIT)
    ScheduledTaskWrite(answer=TaskWriteAnswer.ALREADY_DONE)
    with pytest.raises(ValidationError, match="its task"):
        ScheduledTaskWrite(answer=TaskWriteAnswer.WRITTEN)
    with pytest.raises(ValidationError, match="a reason"):
        ScheduledTaskWrite(answer=TaskWriteAnswer.REFUSED)
    with pytest.raises(ValidationError, match="a reason"):
        ScheduledTaskWrite(answer=TaskWriteAnswer.ALREADY_USED, reason=TaskRefusal.CHAIN_LIMIT)


def test_a_cancel_carries_its_task_or_its_reason() -> None:
    ScheduledTaskCancel(task=_task())
    ScheduledTaskCancel(reason=TaskRefusal.NOTHING_PENDING)
    with pytest.raises(ValidationError):
        ScheduledTaskCancel()
    with pytest.raises(ValidationError):
        ScheduledTaskCancel(task=_task(), reason=TaskRefusal.NOTHING_PENDING)


# --- the labels (§12:2) and the round's place (§12:8) ------------------------------------


def test_a_scheduled_task_and_a_place_are_labelled_t_and_l() -> None:
    """§12:2: two label kinds, with prefixes no other kind has."""
    assert (label_prefix(LabelKind.SCHEDULED_TASK), label_prefix(LabelKind.PLACE)) == ("T", "L")
    PlanningLabel(label="T1", kind=LabelKind.SCHEDULED_TASK, id="t1")
    PlanningLabel(label="L12", kind=LabelKind.PLACE, id="conversation:c-1")
    with pytest.raises(ValidationError, match="its kind's prefix"):
        PlanningLabel(label="L1", kind=LabelKind.SCHEDULED_TASK, id="t1")


def test_a_round_names_the_place_its_message_goes_into_and_validates_without_it() -> None:
    """§12:8: a place for a round carrying a message; a round written before still reads."""
    placed = PlanningRound(
        id="r1", recorded_at=_AT, text="Time to call Mom.", place=_LINE, score=reach_score(None)
    )
    before = PlanningRound.model_validate(
        {"id": "r2", "recorded_at": _AT, "text": "Hi.", "score": reach_score(None)}
    )

    assert PlanningRound.model_validate_json(placed.model_dump_json()) == placed
    assert before.place is None
    with pytest.raises(ValidationError, match="names the place"):
        PlanningRound(id="r3", recorded_at=_AT, place=_LINE, score=reach_score(None))


# --- the export (§12:3) -----------------------------------------------------------------


def test_the_export_refuses_a_task_twice() -> None:
    with pytest.raises(ValidationError, match="duplicate scheduled task"):
        PlanExport(exported_at=_AT, scheduled_tasks=(_task(), _task()))
    exported = PlanExport(exported_at=_AT, scheduled_tasks=(_task(),))
    assert PlanExport.model_validate_json(exported.model_dump_json()) == exported


def test_the_export_carries_no_cascade_record() -> None:
    """ADR-0352 §6:3: ``cascades`` is gone, so a document carrying it is refused as extra."""
    assert "cascades" not in PlanExport.model_fields
    with pytest.raises(ValidationError, match="cascades"):
        PlanExport.model_validate({"exported_at": _AT, "cascades": ["a1"]})


def test_a_push_has_no_cascade_answer() -> None:
    """ADR-0352 §6:2: ``OccurrencePush`` loses ``cascade_cancelled``, its recorded exception."""
    assert {one.value for one in OccurrencePush} == {"pushed", "not_pending"}
