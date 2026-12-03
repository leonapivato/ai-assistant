"""The activation controller over constructed states and fake stages (ADR-0280 §3 to §6).

What a whole pass records, per activation kind, is in ``test_engine_stage_record.py``.
These cases hold the rules, the loop guard, the fixed defaults and the record's bound
apart from any engine.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from structlog.testing import capture_logs

from ai_assistant.core.diagnostics import diagnosed_activation_id, write_diagnostic
from ai_assistant.core.errors import MemoryStoreError, ModelTimeoutError, PlanningError
from ai_assistant.core.types import (
    ENDING_CONTROLLER_RULES,
    ControllerRule,
    ControllerStage,
    DiagnosticKind,
    DiagnosticSource,
    StageEntry,
    StageOutcome,
)
from ai_assistant.orchestration.controller import (
    ACTIVATION_RULES,
    ActivationController,
    Rule,
    Stage,
    StageRecord,
    StageResult,
    TolerantStage,
)
from ai_assistant.testing import FakeDiagnosticSink

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

_AT: Final = datetime(2026, 9, 27, tzinfo=UTC)


@dataclass
class _Facts:
    """A constructed working set: every decision a plain field (``PassFacts``)."""

    conversation_turn: bool = False
    informational_event: bool = False
    conversation_resolved: bool = False
    windows_decided: bool = False
    recall_wired: bool = False
    recall_decided: bool = False
    deadline_passed: bool = False
    understanding_wired: bool = False
    understanding_decided: bool = False
    understanding_recorded: bool = False
    story_links_wired: bool = False
    story_links_decided: bool = False
    phases: _Phases | None = None
    inputs_held: int = 1
    understanding_version: int | None = None
    takeover_undecided: bool = False
    rerun_due: bool = False
    reran: bool = False


@dataclass
class _Phases:
    """A constructed phase working set: every decision a plain field (``PhaseFacts``)."""

    recalled_again: bool = False
    recall_kept_outside: bool = False
    recall_digested: bool = False
    rounds: int = 0
    round_limit: int = 3
    latest_round: str | None = None
    latest_has_calls: bool = False
    latest_has_text: bool = False
    latest_authorized: bool = False
    latest_allows: bool = False
    latest_acted: bool = False
    latest_digests_due: bool = False
    latest_calls_beyond_tidy_ups: bool = False
    latest_brings_another: bool = False
    latest_message_held: bool = False


#: The controller's mechanism cases' own table: the rows of §3's table that answer
#: without the phases' working set, kept here so those cases exercise the mechanism —
#: the first answer decides, the loop guard, tolerance, deadlines, the stop mark and the
#: record — over stages a case can fake. The old path's rows the cases used to run over
#: left with its stages and rules (ADR-0309 §3:6). The controller's own table is §3's,
#: :data:`ACTIVATION_RULES`, pinned below.
_MECHANISM_RULES: Final[tuple[Rule, ...]] = (
    *(
        rule
        for rule in ACTIVATION_RULES
        if rule.name
        in {
            ControllerRule.CONVERSATION_UNRESOLVED,
            ControllerRule.WINDOWS_UNASSEMBLED,
            ControllerRule.NOT_RECALLED,
            ControllerRule.NOT_UNDERSTOOD,
            ControllerRule.STORY_LINKS_UNRECORDED,
        }
    ),
    Rule(ControllerRule.NOTHING_DUE, lambda _: True, ControllerStage.END),
)


def _due(facts: _Facts) -> Rule:
    return next(rule for rule in _MECHANISM_RULES if rule.answers(facts))


_TURN: Final = _Facts(conversation_turn=True)
_RESOLVED: Final = replace(_TURN, conversation_resolved=True)
_UNDERSTOOD: Final = replace(
    _RESOLVED, understanding_wired=True, windows_decided=True, understanding_decided=True
)


def _linked() -> _Facts:
    """A pass on which the story links are due and nothing before them.

    The one stage the mechanism cases run where any stage would do. A new value each
    call, since a stage writes its decision onto the working set it is handed.
    """
    return _Facts(informational_event=True, story_links_wired=True, understanding_recorded=True)


# --- §4: the table, over constructed states ---------------------------------------


@pytest.mark.parametrize(
    ("facts", "rule", "stage"),
    [
        (
            _TURN,
            ControllerRule.CONVERSATION_UNRESOLVED,
            ControllerStage.BEGIN_CONVERSATION,
        ),
        # ADR-0282 §3: the windows first, wherever understanding is wired.
        (
            replace(_RESOLVED, understanding_wired=True),
            ControllerRule.WINDOWS_UNASSEMBLED,
            ControllerStage.WINDOWS,
        ),
        (
            replace(_RESOLVED, understanding_wired=True, recall_wired=True),
            ControllerRule.WINDOWS_UNASSEMBLED,
            ControllerStage.WINDOWS,
        ),
        (
            _Facts(informational_event=True, understanding_wired=True, recall_wired=True),
            ControllerRule.WINDOWS_UNASSEMBLED,
            ControllerStage.WINDOWS,
        ),
        (
            replace(_RESOLVED, understanding_wired=True, windows_decided=True),
            ControllerRule.NOT_UNDERSTOOD,
            ControllerStage.UNDERSTANDING,
        ),
        (
            replace(_RESOLVED, understanding_wired=True, windows_decided=True, recall_wired=True),
            ControllerRule.NOT_RECALLED,
            ControllerStage.RECALL,
        ),
        (
            replace(
                _RESOLVED,
                understanding_wired=True,
                windows_decided=True,
                recall_wired=True,
                recall_decided=True,
            ),
            ControllerRule.NOT_UNDERSTOOD,
            ControllerStage.UNDERSTANDING,
        ),
        (
            _Facts(
                informational_event=True,
                understanding_wired=True,
                windows_decided=True,
                recall_wired=True,
            ),
            ControllerRule.NOT_RECALLED,
            ControllerStage.RECALL,
        ),
        # Recall is wired only beside understanding (ADR-0281 §2).
        (
            _Facts(informational_event=True, recall_wired=True),
            ControllerRule.NOTHING_DUE,
            ControllerStage.END,
        ),
        # ADR-0300 §6:11: the story links once understanding is a recorded version.
        (
            replace(_UNDERSTOOD, story_links_wired=True, understanding_recorded=True),
            ControllerRule.STORY_LINKS_UNRECORDED,
            ControllerStage.STORY_LINKS,
        ),
        (
            _Facts(
                informational_event=True,
                understanding_wired=True,
                windows_decided=True,
                understanding_decided=True,
                understanding_recorded=True,
                story_links_wired=True,
            ),
            ControllerRule.STORY_LINKS_UNRECORDED,
            ControllerStage.STORY_LINKS,
        ),
        (
            replace(
                _UNDERSTOOD,
                story_links_wired=True,
                understanding_recorded=True,
                story_links_decided=True,
            ),
            ControllerRule.NOTHING_DUE,
            ControllerStage.END,
        ),
        # Wired, but no version recorded: the rule does not answer.
        (
            replace(_UNDERSTOOD, story_links_wired=True),
            ControllerRule.NOTHING_DUE,
            ControllerStage.END,
        ),
        # A version recorded, and no stage wired: the rule does not answer.
        (
            replace(_UNDERSTOOD, understanding_recorded=True),
            ControllerRule.NOTHING_DUE,
            ControllerStage.END,
        ),
        (_RESOLVED, ControllerRule.NOTHING_DUE, ControllerStage.END),
        (_Facts(informational_event=True), ControllerRule.NOTHING_DUE, ControllerStage.END),
    ],
)
def test_the_first_rule_that_answers_decides(
    facts: _Facts, rule: ControllerRule, stage: ControllerStage
) -> None:
    due = _due(facts)
    assert (due.name, due.makes_due) == (rule, stage)


# --- §3, §5, §6: the loop, over fake stages ---------------------------------------


def _clock() -> tuple[list[datetime], object]:
    readings: list[datetime] = []
    ticks = count()

    def now() -> datetime:
        reading = _AT + timedelta(seconds=next(ticks))
        readings.append(reading)
        return reading

    return readings, now


@dataclass
class _FakeStage:
    """A stage that sets one decision, or ends as scripted."""

    name: ControllerStage
    decide: str | None = None
    result: StageResult = field(default_factory=lambda: StageResult(StageOutcome.DONE))
    runs: int = 0

    async def run(self, state: _Facts) -> StageResult:
        self.runs += 1
        if self.decide is not None:
            setattr(state, self.decide, True)
        return self.result


async def _run(
    facts: _Facts, *stages: _FakeStage, rules: tuple[Rule, ...] = _MECHANISM_RULES
) -> StageRecord:
    _, now = _clock()
    record = StageRecord()
    controller = ActivationController(stages=stages, clock=now, rules=rules)  # type: ignore[arg-type]  # the clock is a plain callable
    await controller.run(facts, record)
    return record


def _shape(record: StageRecord) -> list[tuple[ControllerStage, ControllerRule, StageOutcome]]:
    return [(entry.stage, entry.due, entry.outcome) for entry in record.entries]


async def test_the_controller_runs_what_is_due_until_nothing_is() -> None:
    record = await _run(
        replace(_linked(), understanding_wired=True, windows_decided=True),
        _FakeStage(ControllerStage.UNDERSTANDING, "understanding_decided"),
        _FakeStage(ControllerStage.STORY_LINKS, "story_links_decided"),
    )
    assert _shape(record) == [
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.STORY_LINKS, ControllerRule.STORY_LINKS_UNRECORDED, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]
    first, second, end = record.entries
    assert first.started_at < first.ended_at <= second.started_at < second.ended_at
    assert end.started_at == end.ended_at


async def test_a_rule_naming_a_stage_already_run_ends_the_pass_on_the_loop_guard() -> None:
    """§4's M38 loop guard: a stage that decides nothing is due again, and is not rerun."""
    stuck = _FakeStage(ControllerStage.STORY_LINKS)
    record = await _run(_linked(), stuck)
    assert stuck.runs == 1
    assert _shape(record) == [
        (ControllerStage.STORY_LINKS, ControllerRule.STORY_LINKS_UNRECORDED, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.STAGE_REPEATED, StageOutcome.DONE),
    ]


@pytest.mark.parametrize(
    ("outcome", "error", "ending"),
    [
        (StageOutcome.FAILED, PlanningError("broken"), ControllerRule.STAGE_FAILED),
        (StageOutcome.TIMED_OUT, ModelTimeoutError("late"), ControllerRule.STAGE_TIMED_OUT),
    ],
)
async def test_a_stage_that_did_not_end_done_ends_the_pass_and_reraises_its_error(
    outcome: StageOutcome, error: Exception, ending: ControllerRule
) -> None:
    """§5's fixed defaults: the end entry first, then the same error, unchanged."""
    _, now = _clock()
    record = StageRecord()
    controller = ActivationController(
        stages=(_FakeStage(ControllerStage.STORY_LINKS, result=StageResult(outcome, error)),),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
    )
    with pytest.raises(type(error)) as caught:
        await controller.run(_linked(), record)
    assert caught.value is error
    assert _shape(record) == [
        (ControllerStage.STORY_LINKS, ControllerRule.STORY_LINKS_UNRECORDED, outcome),
        (ControllerStage.END, ending, StageOutcome.DONE),
    ]


# --- ADR-0281 §5: a failure-tolerant stage -----------------------------------------------


_EVENT_WIRED: Final = _Facts(
    informational_event=True, understanding_wired=True, windows_decided=True, recall_wired=True
)


def _tolerated(outcome: StageOutcome, error: Exception) -> _FakeStage:
    """A tolerant recall that records its decision, then returns ``outcome`` tolerated."""
    return _FakeStage(
        ControllerStage.RECALL,
        "recall_decided",
        result=StageResult(outcome, error, tolerated=True),
    )


@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (StageOutcome.FAILED, MemoryStoreError("down")),
        (StageOutcome.TIMED_OUT, TimeoutError()),
    ],
)
async def test_a_tolerated_result_is_recorded_and_understanding_follows(
    outcome: StageOutcome, error: Exception
) -> None:
    record = await _run(
        replace(_EVENT_WIRED),
        _tolerated(outcome, error),
        _FakeStage(ControllerStage.UNDERSTANDING, "understanding_decided"),
    )
    assert _shape(record) == [
        (ControllerStage.RECALL, ControllerRule.NOT_RECALLED, outcome),
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]


async def test_a_tolerated_result_past_the_pass_deadline_ends_the_pass_and_reraises() -> None:
    late = ModelTimeoutError("the pass's deadline passed")
    record = StageRecord()
    _, now = _clock()
    controller = ActivationController(
        stages=(_tolerated(StageOutcome.TIMED_OUT, late),),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
    )
    with pytest.raises(ModelTimeoutError) as caught:
        await controller.run(replace(_EVENT_WIRED, deadline_passed=True), record)
    assert caught.value is late
    assert _shape(record) == [
        (ControllerStage.RECALL, ControllerRule.NOT_RECALLED, StageOutcome.TIMED_OUT),
        (ControllerStage.END, ControllerRule.STAGE_TIMED_OUT, StageOutcome.DONE),
    ]


async def test_an_error_escaping_a_tolerant_stage_ends_the_pass_as_stage_failed() -> None:
    broken = PlanningError("escaped")

    async def body(_: _Facts) -> StageResult:
        raise broken

    record = StageRecord()
    _, now = _clock()
    controller = ActivationController(
        stages=(TolerantStage(ControllerStage.RECALL, body),),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
    )
    with pytest.raises(PlanningError) as caught:
        await controller.run(replace(_EVENT_WIRED), record)
    assert caught.value is broken
    assert _shape(record) == [
        (ControllerStage.RECALL, ControllerRule.NOT_RECALLED, StageOutcome.FAILED),
        (ControllerStage.END, ControllerRule.STAGE_FAILED, StageOutcome.DONE),
    ]


async def test_a_result_not_marked_tolerated_takes_the_fixed_default() -> None:
    """Only the stage that caught and handled a failure marks it; nothing else continues."""
    record = StageRecord()
    _, now = _clock()
    failed = MemoryStoreError("down")
    controller = ActivationController(
        stages=(
            _FakeStage(
                ControllerStage.RECALL,
                "recall_decided",
                result=StageResult(StageOutcome.FAILED, failed),
            ),
        ),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
    )
    with pytest.raises(MemoryStoreError):
        await controller.run(replace(_EVENT_WIRED), record)
    assert record.entries[-1].due is ControllerRule.STAGE_FAILED


@pytest.mark.parametrize(
    ("raised", "outcome"),
    [
        (PlanningError("broken"), StageOutcome.FAILED),
        (ModelTimeoutError("late"), StageOutcome.TIMED_OUT),
    ],
)
async def test_a_tolerant_stage_classifies_an_escaped_raise_and_never_tolerates_it(
    raised: Exception, outcome: StageOutcome
) -> None:
    async def body(_: _Facts) -> StageResult:
        raise raised

    assert await TolerantStage(ControllerStage.RECALL, body).run(_Facts()) == StageResult(
        outcome, raised
    )


async def test_a_tolerant_stage_whose_deadline_passed_is_not_entered_or_tolerated() -> None:
    late = ModelTimeoutError("the deadline passed")
    entered = False

    async def body(_: _Facts) -> StageResult:
        nonlocal entered
        entered = True
        return StageResult(StageOutcome.DONE)

    stage = TolerantStage(ControllerStage.RECALL, body, expired=lambda _: late)
    assert await stage.run(_Facts()) == StageResult(StageOutcome.TIMED_OUT, late)
    assert not entered


@pytest.mark.parametrize(
    "returned",
    [
        StageResult(StageOutcome.DONE),
        StageResult(StageOutcome.FAILED, MemoryStoreError("down"), tolerated=True),
    ],
    ids=["done", "tolerated"],
)
async def test_a_tolerant_stage_that_returns_past_its_deadline_is_timed_out(
    returned: StageResult,
) -> None:
    """ADR-0281 §5: past the deadline, whatever the body returned is the expiry."""
    late = ModelTimeoutError("the deadline passed")
    reads = iter((None, late))

    async def body(_: _Facts) -> StageResult:
        return returned

    stage = TolerantStage(ControllerStage.RECALL, body, expired=lambda _: next(reads))
    assert await stage.run(_Facts()) == StageResult(StageOutcome.TIMED_OUT, late)


async def test_a_tolerant_stage_returns_what_its_body_returned() -> None:
    tolerated = StageResult(StageOutcome.FAILED, MemoryStoreError("down"), tolerated=True)

    async def body(_: _Facts) -> StageResult:
        return tolerated

    assert await TolerantStage(ControllerStage.RECALL, body).run(_Facts()) is tolerated


async def test_a_pass_cancelled_inside_a_stage_ends_interrupted() -> None:
    """§5: appended in the controller's ``finally``, before the cancellation propagates."""
    entered = asyncio.Event()

    async def hang(_: _Facts) -> None:
        entered.set()
        await asyncio.Event().wait()

    _, now = _clock()
    record = StageRecord()
    controller = ActivationController(
        stages=(Stage(ControllerStage.STORY_LINKS, hang),),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
    )
    task = asyncio.create_task(controller.run(_linked(), record))
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert _shape(record) == [(ControllerStage.END, ControllerRule.INTERRUPTED, StageOutcome.DONE)]


@pytest.mark.parametrize(
    ("raised", "outcome"),
    [
        (PlanningError("broken"), StageOutcome.FAILED),
        (ModelTimeoutError("late"), StageOutcome.TIMED_OUT),
        (TimeoutError(), StageOutcome.TIMED_OUT),
    ],
)
async def test_a_wrapped_method_is_classified_by_what_it_raised(
    raised: Exception, outcome: StageOutcome
) -> None:
    async def body(_: _Facts) -> None:
        raise raised

    result = await Stage(ControllerStage.PLANNING, body).run(_Facts())
    assert result == StageResult(outcome, raised)


async def test_a_stage_whose_deadline_already_passed_is_not_entered() -> None:
    """§5: not run, and ``timed_out`` carrying the deadline error."""
    entered = False
    late = ModelTimeoutError("the deadline passed")

    async def body(_: _Facts) -> None:
        nonlocal entered
        entered = True

    stage = Stage(ControllerStage.UNDERSTANDING, body, expired=lambda _: late)
    assert await stage.run(_Facts()) == StageResult(StageOutcome.TIMED_OUT, late)
    assert not entered
    assert await Stage(ControllerStage.UNDERSTANDING, body, expired=lambda _: None).run(
        _Facts()
    ) == StageResult(StageOutcome.DONE)
    assert entered


async def test_a_wrapped_method_that_returns_is_done() -> None:
    async def body(_: _Facts) -> None:
        return None

    assert await Stage(ControllerStage.PLANNING, body).run(_Facts()) == StageResult(
        StageOutcome.DONE
    )


# --- §6: the record ---------------------------------------------------------------


def _entry(second: int) -> StageEntry:
    at = _AT + timedelta(seconds=second)
    return StageEntry(
        stage=ControllerStage.PLANNING,
        due=ControllerRule.ROUND_DUE,
        started_at=at,
        ended_at=at,
        outcome=StageOutcome.DONE,
    )


def test_a_record_over_its_bound_keeps_the_first_half_and_the_last_and_counts_the_rest() -> None:
    record = StageRecord([_entry(second) for second in range(9)])
    record.end(ControllerRule.STAGE_REPEATED, _AT + timedelta(seconds=9))
    kept, elided = record.bounded(4)
    assert elided == 6
    assert [entry.started_at.second for entry in kept] == [0, 1, 8, 9]
    assert kept[-1].stage is ControllerStage.END


def test_a_record_within_its_bound_is_written_whole() -> None:
    record = StageRecord([_entry(0)])
    record.end(ControllerRule.NOTHING_DUE, _AT)
    kept, elided = record.bounded(64)
    assert (len(kept), elided) == (2, 0)


def test_a_supplied_ending_is_appended_to_the_written_record_only_where_none_stands() -> None:
    record = StageRecord()
    kept, _ = record.bounded(64, ending=(ControllerRule.INTERRUPTED, _AT))
    assert [(entry.stage, entry.due) for entry in kept] == [
        (ControllerStage.END, ControllerRule.INTERRUPTED)
    ]
    assert record.entries == [], "the state is not changed by a finalization reading"
    record.end(ControllerRule.NOTHING_DUE, _AT)
    kept, _ = record.bounded(64, ending=(ControllerRule.INTERRUPTED, _AT))
    assert [entry.due for entry in kept] == [ControllerRule.NOTHING_DUE]


def test_a_supplied_ending_past_the_bound_is_kept_as_the_last_entry() -> None:
    record = StageRecord([_entry(second) for second in range(5)])
    kept, elided = record.bounded(2, ending=(ControllerRule.INTERRUPTED, _AT))
    assert elided == 4
    assert [entry.stage for entry in kept] == [ControllerStage.PLANNING, ControllerStage.END]


def test_nothing_is_appended_after_the_end_entry() -> None:
    record = StageRecord()
    record.end(ControllerRule.NOTHING_DUE, _AT)
    with pytest.raises(RuntimeError, match="exactly one end entry"):
        record.end(ControllerRule.NOTHING_DUE, _AT)


def test_a_bound_below_two_is_refused() -> None:
    with pytest.raises(ValueError, match="first entry and its end entry"):
        StageRecord().bounded(1)


# --- ADR-0297 §4: a stopped pass -------------------------------------------------------


@dataclass
class _Mark:
    """An activation's stop mark, as the controller reads it."""

    stopped: bool = False

    def __call__(self) -> bool:
        return self.stopped


@dataclass
class _StoppingStage(_FakeStage):
    """A stage that sets the stop mark while it runs, then ends as scripted."""

    mark: _Mark = field(default_factory=_Mark)

    async def run(self, state: _Facts) -> StageResult:
        self.mark.stopped = True
        return await super().run(state)


def _stoppable(mark: _Mark, *stages: _FakeStage) -> ActivationController[_Facts]:
    _, now = _clock()
    return ActivationController(
        stages=stages,
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
        stopped=mark,
    )


async def test_a_mark_set_before_the_controller_runs_no_stage_and_ends_stopped() -> None:
    """§4:1-§4:3: read before the rules are evaluated, so nothing is due and nothing runs."""
    mark = _Mark(stopped=True)
    stage = _FakeStage(ControllerStage.STORY_LINKS, "story_links_decided")
    record = StageRecord()

    await _stoppable(mark, stage).run(_linked(), record)

    assert stage.runs == 0
    assert _shape(record) == [(ControllerStage.END, ControllerRule.STOPPED, StageOutcome.DONE)]


async def test_a_mark_set_during_a_stage_ends_the_pass_before_the_next() -> None:
    """§4:1: read again once the stage's result is in hand; the next stage never starts."""
    mark = _Mark()
    first = _StoppingStage(ControllerStage.UNDERSTANDING, "understanding_decided", mark=mark)
    second = _FakeStage(ControllerStage.STORY_LINKS, "story_links_decided")
    record = StageRecord()

    await _stoppable(mark, first, second).run(
        _Facts(informational_event=True, understanding_wired=True, windows_decided=True), record
    )

    assert (first.runs, second.runs) == (1, 0)
    assert _shape(record) == [
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.STOPPED, StageOutcome.DONE),
    ]


@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (StageOutcome.FAILED, PlanningError("refused")),
        (StageOutcome.TIMED_OUT, ModelTimeoutError("late")),
    ],
)
async def test_a_stage_failing_after_the_mark_ends_stopped_and_is_not_reraised(
    outcome: StageOutcome, error: Exception
) -> None:
    """§4:4: the stop was taken in first, so it is what ended the pass."""
    mark = _Mark()
    failing = _StoppingStage(
        ControllerStage.STORY_LINKS, result=StageResult(outcome, error), mark=mark
    )
    record = StageRecord()

    await _stoppable(mark, failing).run(_linked(), record)

    assert _shape(record) == [
        (ControllerStage.STORY_LINKS, ControllerRule.STORY_LINKS_UNRECORDED, outcome),
        (ControllerStage.END, ControllerRule.STOPPED, StageOutcome.DONE),
    ]


async def test_a_cancellation_reaching_a_marked_pass_propagates_with_the_stops_end_entry() -> None:
    """§4:3: no task is cancelled by a stop, but one that is still propagates (ADR-0060)."""
    mark = _Mark()
    entered = asyncio.Event()

    async def hang(_: _Facts) -> None:
        mark.stopped = True
        entered.set()
        await asyncio.Event().wait()

    record = StageRecord()
    _, now = _clock()
    controller = ActivationController(
        stages=(Stage(ControllerStage.STORY_LINKS, hang),),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
        stopped=mark,
    )
    task = asyncio.create_task(controller.run(_linked(), record))
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert _shape(record) == [(ControllerStage.END, ControllerRule.STOPPED, StageOutcome.DONE)]


async def test_a_pass_ended_by_a_rule_is_not_moved_by_a_later_mark() -> None:
    """§3:3: the end entry appended first decides; the mark cannot rewrite it."""
    mark = _Mark()
    record = StageRecord()

    await _stoppable(mark).run(replace(_linked(), story_links_decided=True), record)
    mark.stopped = True

    assert _shape(record) == [(ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE)]


# --- #2927: the error a stop keeps from being re-raised -----------------------------


#: Words a stage's error carries, which no log line may (ADR-0314 §3:2).
_PRIVATE: Final = "the user's private words"


def _raising_after_the_mark(mark: _Mark, error: Exception | None) -> ActivationController[_Facts]:
    """A pass whose one stage sets the stop mark, then raises ``error`` or decides."""

    async def body(state: _Facts) -> None:
        mark.stopped = True
        if error is not None:
            raise error
        state.story_links_decided = True

    _, now = _clock()
    return ActivationController(
        stages=(Stage(ControllerStage.STORY_LINKS, body),),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
        stopped=mark,
        activation_id="a-1",
    )


def _errors(logs: Sequence[MutableMapping[str, Any]]) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["log_level"] == "error"]


async def test_a_defect_a_stop_keeps_from_being_reraised_is_logged_by_class_and_frames() -> None:
    """ADR-0297 §4 still ends the pass ``stopped``; the defect is logged once, wordless."""
    mark = _Mark()
    record = StageRecord()

    with capture_logs() as logs:
        await _raising_after_the_mark(mark, ValueError(_PRIVATE)).run(_linked(), record)

    assert _shape(record) == [
        (ControllerStage.STORY_LINKS, ControllerRule.STORY_LINKS_UNRECORDED, StageOutcome.FAILED),
        (ControllerStage.END, ControllerRule.STOPPED, StageOutcome.DONE),
    ]
    (line,) = _errors(logs)
    assert line["event"] == "stopped_stage_failed"
    assert line["stage"] == ControllerStage.STORY_LINKS.value
    assert line["activation_id"] == "a-1"
    assert line["error"] == "ValueError"
    assert "in body" in line["traceback"]
    assert "exc_info" not in line
    assert _PRIVATE not in repr(logs)


@pytest.mark.parametrize(
    "error",
    [PlanningError(_PRIVATE), ModelTimeoutError(_PRIVATE), TimeoutError(_PRIVATE)],
    ids=["operational", "deadline", "timeout"],
)
async def test_an_expected_error_a_stop_keeps_from_being_reraised_logs_nothing(
    error: Exception,
) -> None:
    mark = _Mark()
    record = StageRecord()

    with capture_logs() as logs:
        await _raising_after_the_mark(mark, error).run(_linked(), record)

    assert record.entries[-1].due is ControllerRule.STOPPED
    assert _errors(logs) == []
    assert _PRIVATE not in repr(logs)


async def test_a_stage_that_ends_done_once_the_mark_is_set_logs_nothing() -> None:
    mark = _Mark()
    record = StageRecord()

    with capture_logs() as logs:
        await _raising_after_the_mark(mark, None).run(_linked(), record)

    assert _shape(record) == [
        (ControllerStage.STORY_LINKS, ControllerRule.STORY_LINKS_UNRECORDED, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.STOPPED, StageOutcome.DONE),
    ]
    assert logs == []


async def test_a_defect_on_an_unmarked_pass_is_reraised_and_left_to_its_caller_to_log() -> None:
    """Only a stop keeps an error from its caller; one re-raised is logged there (#2904)."""
    error = ValueError(_PRIVATE)

    async def body(_: _Facts) -> None:
        raise error

    _, now = _clock()
    controller = ActivationController(
        stages=(Stage(ControllerStage.STORY_LINKS, body),),
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
        stopped=_Mark(),
        activation_id="a-1",
    )

    with capture_logs() as logs, pytest.raises(ValueError, match=_PRIVATE) as caught:
        await controller.run(_linked(), StageRecord())

    assert caught.value is error
    assert logs == []


# --- ADR-0309 §3: the phases' table, the round's step and the per-round guard ----------


_PHASE_PASS: Final = _Facts(
    conversation_turn=True,
    conversation_resolved=True,
    understanding_wired=True,
    windows_decided=True,
    understanding_decided=True,
    understanding_recorded=True,
)


def _phase_due(phases: _Phases, facts: _Facts = _PHASE_PASS) -> Rule:
    return next(rule for rule in ACTIVATION_RULES if rule.answers(replace(facts, phases=phases)))


def test_the_controllers_one_table_is_section_3s_rows_in_order() -> None:
    """ADR-0309 §3's thirteen rows, in order, the last always answering (§2:6, §7:1).

    With ADR-0332 §4:5's row, ``takeover_undecided``, immediately after
    ``story_links_unrecorded``, and ADR-0394 §4:3's, ``rerun_due``, immediately before
    ``not_understood``. The old path's rows are gone from it, and its stages and rules
    from ``core`` (§3:6): no routing, event summary, goal, turn loop, drive or compose
    stage or rule remains.
    """
    assert [rule.name for rule in ACTIVATION_RULES] == [
        ControllerRule.CONVERSATION_UNRESOLVED,
        ControllerRule.WINDOWS_UNASSEMBLED,
        ControllerRule.NOT_RECALLED,
        ControllerRule.RERUN_DUE,
        ControllerRule.NOT_UNDERSTOOD,
        ControllerRule.STORY_LINKS_UNRECORDED,
        ControllerRule.TAKEOVER_UNDECIDED,
        ControllerRule.UNDERSTOOD_NOT_RECALLED,
        ControllerRule.RECALL_UNDIGESTED,
        ControllerRule.FIRST_ROUND_DUE,
        ControllerRule.ROUND_UNAUTHORIZED,
        ControllerRule.ROUND_AUTHORIZED,
        ControllerRule.ROUND_LIMIT_REACHED,
        ControllerRule.ROUND_DUE,
        ControllerRule.NOTHING_DUE,
    ]
    assert ACTIVATION_RULES[-1].answers(_Facts())
    assert {rule.value for rule in ControllerRule}.isdisjoint(
        {
            "route_unchecked",
            "route_taken",
            "event_unsummarized",
            "association_due",
            "disambiguation_raised",
            "continuing_unreconciled",
            "unplanned",
            "plan_has_steps",
            "reply_owed",
            "park_answered",
        }
    )
    assert {stage.value for stage in ControllerStage}.isdisjoint(
        {
            "routing",
            "event_summary",
            "associate_goal",
            "ask_disambiguation",
            "reconcile",
            "turn_loop",
            "drive",
            "compose",
        }
    )


def _rerun_row() -> Rule:
    return next(rule for rule in ACTIVATION_RULES if rule.name is ControllerRule.RERUN_DUE)


def test_the_rerun_row_makes_recall_due_under_a_scope_of_its_own() -> None:
    """ADR-0394 §4:3, §4:4: it makes ``recall`` due, scoped apart from recall's other two
    rows, so the loop guard admits recall at most once under each."""
    row = _rerun_row()
    assert row.makes_due is ControllerStage.RECALL
    assert row.beside is None
    assert row.per is not None
    scopes = {
        None if rule.per is None else rule.per(_PHASE_PASS)
        for rule in ACTIVATION_RULES
        if rule.makes_due is ControllerStage.RECALL
    }
    assert len(scopes) == 3
    assert ControllerRule.RERUN_DUE not in ENDING_CONTROLLER_RULES


_ANY_PASS: Final = (
    _Facts(),
    _TURN,
    _RESOLVED,
    _UNDERSTOOD,
    _PHASE_PASS,
    replace(_PHASE_PASS, recall_wired=True, recall_decided=True),
    replace(_PHASE_PASS, understanding_decided=False, inputs_held=2),
    _linked(),
)


@pytest.mark.parametrize("facts", _ANY_PASS)
@pytest.mark.parametrize(
    "phases", [None, _Phases(), _Phases(recalled_again=True, rounds=1, latest_round="r1")]
)
def test_the_rerun_row_never_answers(facts: _Facts, phases: _Phases | None) -> None:
    """ADR-0394 §6:2: while its mode counts, the working set's ``rerun_due`` never holds,
    so the row never answers and on every pass the first rule that answers is the one it
    was before."""
    state = replace(facts, phases=phases)
    assert not _rerun_row().answers(state)
    without = tuple(rule for rule in ACTIVATION_RULES if rule.name is not ControllerRule.RERUN_DUE)
    try:
        before = next(rule for rule in without if rule.answers(state)).name
    except RuntimeError:
        # A phase row reached on a pass the phases do not plan raises the same either way.
        with pytest.raises(RuntimeError):
            next(rule for rule in ACTIVATION_RULES if rule.answers(state))
        return
    assert next(rule for rule in ACTIVATION_RULES if rule.answers(state)).name is before


@pytest.mark.parametrize("understood", [True, False])
def test_the_rerun_row_answers_where_the_re_run_is_due_before_understanding(
    understood: bool,
) -> None:
    """ADR-0394 §4:3: it answers where the working set says the re-run is due, before
    ``not_understood``, the story links and every phase row."""
    facts = replace(
        _PHASE_PASS,
        recall_wired=True,
        recall_decided=True,
        story_links_wired=True,
        understanding_decided=understood,
        rerun_due=True,
        phases=_Phases(),
    )
    rule = next(rule for rule in ACTIVATION_RULES if rule.answers(facts))
    assert (rule.name, rule.makes_due) == (ControllerRule.RERUN_DUE, ControllerStage.RECALL)


def test_understanding_s_scope_sets_the_second_pass_apart() -> None:
    """ADR-0394 §4:4: on a work that re-ran, understanding's loop guard is scoped apart
    from its first pass's, for the same count of inputs held."""
    row = next(rule for rule in ACTIVATION_RULES if rule.name is ControllerRule.NOT_UNDERSTOOD)
    assert row.per is not None
    first = row.per(_PHASE_PASS)
    second = row.per(replace(_PHASE_PASS, reran=True))
    assert first == 1
    assert second != first
    assert row.per(replace(_PHASE_PASS, reran=True, inputs_held=2)) != second


@dataclass
class _Rerunning:
    """Recall and understanding over a pass whose first pass owes a re-run (ADR-0394 §4:3).

    Recall's first run, then understanding's first, after which the re-run is due; the
    re-run's recall begins the second pass, and understanding runs once more. ``stuck``
    leaves the re-run due once its recall has run, as a stage that decided nothing would.
    """

    name: ControllerStage
    runs: int = 0
    stuck: bool = False
    holds_understanding: bool = True

    async def run(self, state: _Facts) -> StageResult:
        self.runs += 1
        if self.name is ControllerStage.RECALL:
            if not state.recall_decided:
                state.recall_decided = True
            elif state.rerun_due:
                state.rerun_due = self.stuck
                state.reran = True
                state.understanding_decided = False
                state.understanding_recorded = False
            else:
                assert state.phases is not None
                state.phases.recalled_again = True
        else:
            state.understanding_decided = self.holds_understanding or not state.reran
            state.understanding_recorded = True
            state.rerun_due = not state.reran
        return StageResult(StageOutcome.DONE)


_RERUN_RULES: Final = (
    *(
        rule
        for rule in ACTIVATION_RULES
        if rule.name
        in {
            ControllerRule.NOT_RECALLED,
            ControllerRule.RERUN_DUE,
            ControllerRule.NOT_UNDERSTOOD,
            ControllerRule.UNDERSTOOD_NOT_RECALLED,
        }
    ),
    Rule(ControllerRule.NOTHING_DUE, lambda _: True, ControllerStage.END),
)


def _rerunning_pass() -> _Facts:
    return _Facts(
        informational_event=True,
        recall_wired=True,
        understanding_wired=True,
        windows_decided=True,
        phases=_Phases(),
    )


async def test_a_re_run_runs_recall_three_times_and_understanding_once_more() -> None:
    """ADR-0394 §4:4: recall at most three times on the pass, each under its own row, and
    understanding once more than the inputs the work holds."""
    recall = _Rerunning(ControllerStage.RECALL)
    understanding = _Rerunning(ControllerStage.UNDERSTANDING)

    record = await _run(_rerunning_pass(), recall, understanding, rules=_RERUN_RULES)  # type: ignore[arg-type]  # fake stages over the fake facts

    assert _shape(record) == [
        (ControllerStage.RECALL, ControllerRule.NOT_RECALLED, StageOutcome.DONE),
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.RECALL, ControllerRule.RERUN_DUE, StageOutcome.DONE),
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.RECALL, ControllerRule.UNDERSTOOD_NOT_RECALLED, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]
    assert (recall.runs, understanding.runs) == (3, 2)


async def test_the_loop_guard_ends_a_pass_that_would_re_run_twice() -> None:
    """ADR-0280 §4:6's guard, scoped to the re-run's row: recall runs under it once."""
    recall = _Rerunning(ControllerStage.RECALL, stuck=True)
    understanding = _Rerunning(ControllerStage.UNDERSTANDING)

    record = await _run(_rerunning_pass(), recall, understanding, rules=_RERUN_RULES)  # type: ignore[arg-type]  # fake stages over the fake facts

    assert [due for _, due, _ in _shape(record)].count(ControllerRule.RERUN_DUE) == 1
    assert record.entries[-1].due is ControllerRule.STAGE_REPEATED


async def test_the_loop_guard_ends_a_second_pass_that_would_understand_twice() -> None:
    """ADR-0280 §4:6's guard, scoped to the second pass: understanding runs once more."""
    recall = _Rerunning(ControllerStage.RECALL)
    understanding = _Rerunning(ControllerStage.UNDERSTANDING, holds_understanding=False)

    record = await _run(_rerunning_pass(), recall, understanding, rules=_RERUN_RULES)  # type: ignore[arg-type]  # fake stages over the fake facts

    assert understanding.runs == 2
    assert record.entries[-1].due is ControllerRule.STAGE_REPEATED


def test_recall_runs_again_once_understanding_has_recorded_and_before_the_first_round() -> None:
    """ADR-0308 §2:9, §3's row 6: after the story links, before ``first_round_due``."""
    facts = replace(_PHASE_PASS, recall_wired=True, recall_decided=True)
    rule = _phase_due(_Phases(), facts)
    assert (rule.name, rule.makes_due) == (
        ControllerRule.UNDERSTOOD_NOT_RECALLED,
        ControllerStage.RECALL,
    )
    linking = replace(facts, story_links_wired=True)
    assert _phase_due(_Phases(), linking).name is ControllerRule.STORY_LINKS_UNRECORDED
    assert _phase_due(_Phases(recalled_again=True), facts).name is ControllerRule.FIRST_ROUND_DUE


def test_recall_does_not_run_again_where_it_is_not_wired_or_nothing_is_recorded() -> None:
    assert _phase_due(_Phases()).name is ControllerRule.FIRST_ROUND_DUE
    unrecorded = replace(
        _PHASE_PASS, recall_wired=True, recall_decided=True, understanding_recorded=False
    )
    assert _phase_due(_Phases(), unrecorded).name is ControllerRule.NOTHING_DUE


def test_a_phase_rule_on_a_pass_the_phases_do_not_plan_is_a_defect() -> None:
    with pytest.raises(RuntimeError, match="only on a pass the phases plan"):
        next(rule for rule in ACTIVATION_RULES if rule.answers(_PHASE_PASS))


def test_the_first_round_is_due_once_understanding_has_recorded() -> None:
    """ADR-0307 §8:6, and §3's row 8 following ``story_links_unrecorded``."""
    rule = _phase_due(_Phases())
    assert (rule.name, rule.makes_due) == (ControllerRule.FIRST_ROUND_DUE, ControllerStage.PLANNING)
    linking = replace(_PHASE_PASS, story_links_wired=True)
    assert _phase_due(_Phases(), linking).name is ControllerRule.STORY_LINKS_UNRECORDED


@pytest.mark.parametrize(
    "latest",
    [
        _Phases(rounds=1, latest_round="r1", latest_has_calls=True),
        _Phases(rounds=1, latest_round="r1", latest_has_text=True),
    ],
)
def test_a_round_with_a_call_or_text_is_authorized_first(latest: _Phases) -> None:
    rule = _phase_due(latest)
    assert (rule.name, rule.makes_due) == (
        ControllerRule.ROUND_UNAUTHORIZED,
        ControllerStage.AUTHORIZING,
    )


def test_a_round_with_neither_a_call_nor_text_ends_the_pass() -> None:
    """ADR-0315 §2:3: no progress ends the activation after its message."""
    latest = _Phases(rounds=1, latest_round="r1")
    assert _phase_due(latest).name is ControllerRule.NOTHING_DUE


def test_an_authorized_round_runs_acting_and_digesting_beside_it_for_outside_text() -> None:
    """§3:3: digesting beside acting only where an allowed call may bring outside text."""
    decided = _Phases(
        rounds=1,
        latest_round="r1",
        latest_has_calls=True,
        latest_authorized=True,
        latest_allows=True,
    )
    rule = _phase_due(decided)
    assert (rule.name, rule.makes_due, rule.beside) == (
        ControllerRule.ROUND_AUTHORIZED,
        ControllerStage.ACTING,
        ControllerStage.DIGESTING,
    )
    assert rule.beside_when is not None
    assert not rule.beside_when(replace(_PHASE_PASS, phases=decided))
    assert rule.beside_when(replace(_PHASE_PASS, phases=replace(decided, latest_digests_due=True)))


_FINISHED: Final = _Phases(
    rounds=1,
    latest_round="r",
    latest_has_calls=True,
    latest_calls_beyond_tidy_ups=True,
    latest_authorized=True,
    latest_allows=True,
    latest_acted=True,
)

#: A round whose only calls are tidy-ups, every one of them finished.
_TIDIED: Final = replace(_FINISHED, latest_calls_beyond_tidy_ups=False)


@pytest.mark.parametrize(
    ("latest", "due"),
    [
        # A call other than a tidy-up, finished: another round runs, whatever it brought
        # back, a call done with nothing brought included (ADR-0315 §2:1).
        (_FINISHED, ControllerRule.ROUND_DUE),
        # Nothing was allowed, so nothing ran: every call has finished, refused or
        # needing the user, and another round runs.
        (replace(_FINISHED, latest_allows=False, latest_acted=False), ControllerRule.ROUND_DUE),
        # Only tidy-ups: the activation ends after the round's message (§2:2).
        (_TIDIED, ControllerRule.NOTHING_DUE),
        # Only tidy-ups, refused: a refused tidy-up brings no round either (§2:2).
        (replace(_TIDIED, latest_allows=False, latest_acted=False), ControllerRule.NOTHING_DUE),
        # A round past the limit ends the pass instead of running (§2:4).
        (replace(_FINISHED, rounds=3), ControllerRule.ROUND_LIMIT_REACHED),
        # A tidy-up-only round at the limit ends as nothing due, not as the limit.
        (replace(_TIDIED, rounds=3), ControllerRule.NOTHING_DUE),
        # Calls still running: neither another round nor the end.
        (replace(_FINISHED, latest_acted=False), ControllerRule.ROUND_AUTHORIZED),
    ],
    ids=[
        "finished",
        "nothing-allowed",
        "tidy-ups-only",
        "tidy-ups-refused",
        "past-the-limit",
        "tidy-ups-at-the-limit",
        "still-running",
    ],
)
def test_the_next_round_is_due_once_every_call_other_than_a_tidy_up_has_finished(
    latest: _Phases, due: ControllerRule
) -> None:
    assert _phase_due(latest).name is due


#: A round with its own message and no call, which the check of a send held (ADR-0412 §5:3).
_HELD: Final = _Phases(
    rounds=1,
    latest_round="r",
    latest_has_text=True,
    latest_authorized=True,
    latest_message_held=True,
)


@pytest.mark.parametrize(
    ("latest", "due"),
    [
        # It comes back to planning: a further round, as after a round whose calls finished.
        (_HELD, ControllerRule.ROUND_DUE),
        # Within the round limit: at it, the pass ends there.
        (replace(_HELD, rounds=3), ControllerRule.ROUND_LIMIT_REACHED),
        # A message not held, with no call, ends the pass as before (ADR-0315 §2:3).
        (replace(_HELD, latest_message_held=False), ControllerRule.NOTHING_DUE),
        # Beside a call still running, it waits for the call, as any round does.
        (
            replace(_HELD, latest_has_calls=True, latest_allows=True),
            ControllerRule.ROUND_AUTHORIZED,
        ),
    ],
    ids=["held", "held-at-the-limit", "not-held", "held-beside-a-running-call"],
)
def test_a_round_whose_own_message_the_check_of_a_send_held_brings_another(
    latest: _Phases, due: ControllerRule
) -> None:
    assert _phase_due(latest).name is due


@dataclass
class _Recalling:
    """A recall stage over ``_Facts``: the first run decides, then the second, as scripted."""

    name: ControllerStage = ControllerStage.RECALL
    second_decides: bool = True
    runs: int = 0

    async def run(self, state: _Facts) -> StageResult:
        self.runs += 1
        assert state.phases is not None
        if not state.recall_decided:
            state.recall_decided = True
        elif self.second_decides:
            state.phases.recalled_again = True
        return StageResult(StageOutcome.DONE)


@dataclass
class _PhaseStage:
    """A phase stage over ``_Phases``: it applies its decisions, then ends as scripted."""

    name: ControllerStage
    decide: dict[str, object] = field(default_factory=dict)
    result: StageResult = field(default_factory=lambda: StageResult(StageOutcome.DONE))
    wait: asyncio.Event | None = None
    runs: int = 0
    cancelled: bool = False
    started: asyncio.Event = field(default_factory=asyncio.Event)

    async def run(self, state: _Facts) -> StageResult:
        self.runs += 1
        self.started.set()
        assert state.phases is not None
        for name, value in self.decide.items():
            setattr(state.phases, name, value)
        if self.wait is not None:
            try:
                await self.wait.wait()
            except asyncio.CancelledError:
                self.cancelled = True
                raise
        return self.result


def _phase_controller(*stages: _PhaseStage | _Recalling) -> ActivationController[_Facts]:
    _, now = _clock()
    return ActivationController(
        stages=stages,
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=ACTIVATION_RULES,
    )


_PLANS_A_CALL: Final[dict[str, object]] = {
    "rounds": 1,
    "latest_round": "r1",
    "latest_has_calls": True,
    "latest_has_text": True,
}
_ALLOWS_A_SEARCH: Final[dict[str, object]] = {
    "latest_authorized": True,
    "latest_allows": True,
    "latest_digests_due": True,
}


async def test_one_round_runs_acting_and_digesting_as_one_step_each_with_its_own_entry() -> None:
    """§3:3-§3:4: the step ends when both have, and each records an entry due the rule."""
    record = StageRecord()
    await _phase_controller(
        _PhaseStage(ControllerStage.PLANNING, dict(_PLANS_A_CALL)),
        _PhaseStage(ControllerStage.AUTHORIZING, dict(_ALLOWS_A_SEARCH)),
        _PhaseStage(ControllerStage.ACTING, {"latest_acted": True}),
        _PhaseStage(ControllerStage.DIGESTING),
    ).run(replace(_PHASE_PASS, phases=_Phases()), record)
    assert _shape(record) == [
        (ControllerStage.PLANNING, ControllerRule.FIRST_ROUND_DUE, StageOutcome.DONE),
        (ControllerStage.AUTHORIZING, ControllerRule.ROUND_UNAUTHORIZED, StageOutcome.DONE),
        (ControllerStage.ACTING, ControllerRule.ROUND_AUTHORIZED, StageOutcome.DONE),
        (ControllerStage.DIGESTING, ControllerRule.ROUND_AUTHORIZED, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]
    acting, digesting = record.entries[2:4]
    assert acting.started_at == digesting.started_at


async def test_acting_alone_runs_where_no_allowed_call_may_bring_outside_text() -> None:
    digesting = _PhaseStage(ControllerStage.DIGESTING)
    record = StageRecord()
    await _phase_controller(
        _PhaseStage(ControllerStage.PLANNING, dict(_PLANS_A_CALL)),
        _PhaseStage(
            ControllerStage.AUTHORIZING, {"latest_authorized": True, "latest_allows": True}
        ),
        _PhaseStage(ControllerStage.ACTING, {"latest_acted": True}),
        digesting,
    ).run(replace(_PHASE_PASS, phases=_Phases()), record)
    assert digesting.runs == 0
    assert [entry.stage for entry in record.entries][2:] == [
        ControllerStage.ACTING,
        ControllerStage.END,
    ]


@pytest.mark.parametrize(
    ("outcome", "ending"),
    [
        (StageOutcome.FAILED, ControllerRule.STAGE_FAILED),
        (StageOutcome.TIMED_OUT, ControllerRule.STAGE_TIMED_OUT),
    ],
)
async def test_acting_that_does_not_end_done_cancels_digesting_and_ends_on_its_error(
    outcome: StageOutcome, ending: ControllerRule
) -> None:
    """§3:4: the fixed default for acting; digesting, cancelled, records ``failed``."""
    error = PlanningError("the claim failed")
    digesting = _PhaseStage(ControllerStage.DIGESTING, wait=asyncio.Event())
    record = StageRecord()
    with pytest.raises(PlanningError) as caught:
        await _phase_controller(
            _PhaseStage(ControllerStage.PLANNING, dict(_PLANS_A_CALL)),
            _PhaseStage(ControllerStage.AUTHORIZING, dict(_ALLOWS_A_SEARCH)),
            _PhaseStage(ControllerStage.ACTING, result=StageResult(outcome, error)),
            digesting,
        ).run(replace(_PHASE_PASS, phases=_Phases()), record)
    assert caught.value is error
    assert digesting.cancelled
    assert _shape(record)[2:] == [
        (ControllerStage.ACTING, ControllerRule.ROUND_AUTHORIZED, outcome),
        (ControllerStage.DIGESTING, ControllerRule.ROUND_AUTHORIZED, StageOutcome.FAILED),
        (ControllerStage.END, ending, StageOutcome.DONE),
    ]


async def test_a_cancelled_step_cancels_both_stages_and_ends_interrupted() -> None:
    acting = _PhaseStage(ControllerStage.ACTING, wait=asyncio.Event())
    digesting = _PhaseStage(ControllerStage.DIGESTING, wait=asyncio.Event())
    record = StageRecord()
    controller = _phase_controller(
        _PhaseStage(ControllerStage.PLANNING, dict(_PLANS_A_CALL)),
        _PhaseStage(ControllerStage.AUTHORIZING, dict(_ALLOWS_A_SEARCH)),
        acting,
        digesting,
    )
    task = asyncio.ensure_future(controller.run(replace(_PHASE_PASS, phases=_Phases()), record))
    await asyncio.gather(acting.started.wait(), digesting.started.wait())
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert acting.cancelled
    assert digesting.cancelled
    assert record.entries[-1].due is ControllerRule.INTERRUPTED


@dataclass
class _NextRound(_PhaseStage):
    """A planning stage that records one more round each time it runs."""

    async def run(self, state: _Facts) -> StageResult:
        result = await super().run(state)
        assert state.phases is not None
        state.phases.rounds += 1
        state.phases.latest_round = f"r{state.phases.rounds}"
        return result


async def test_planning_runs_once_per_round_until_the_round_limit_ends_the_pass() -> None:
    """§3:5, ADR-0307 §11: the guard is scoped to the latest round, not to the pass."""
    planning = _NextRound(
        ControllerStage.PLANNING,
        {
            "latest_has_calls": True,
            "latest_calls_beyond_tidy_ups": True,
            "latest_authorized": True,
        },
    )
    record = StageRecord()
    await _phase_controller(planning).run(
        replace(_PHASE_PASS, phases=_Phases(round_limit=3)), record
    )
    assert planning.runs == 3
    assert [entry.due for entry in record.entries] == [
        ControllerRule.FIRST_ROUND_DUE,
        ControllerRule.ROUND_DUE,
        ControllerRule.ROUND_DUE,
        ControllerRule.ROUND_LIMIT_REACHED,
    ]


async def test_planning_due_again_for_a_round_it_already_followed_is_guarded() -> None:
    stuck = _PhaseStage(
        ControllerStage.PLANNING,
        {
            "rounds": 1,
            "latest_round": "r1",
            "latest_has_calls": True,
            "latest_authorized": True,
            "latest_calls_beyond_tidy_ups": True,
        },
    )
    record = StageRecord()
    await _phase_controller(stuck).run(replace(_PHASE_PASS, phases=_Phases()), record)
    assert stuck.runs == 2
    assert record.entries[-1].due is ControllerRule.STAGE_REPEATED


async def test_recall_runs_twice_on_a_pass_the_second_under_its_own_row() -> None:
    """ADR-0308 §2:9-§2:10: first before understanding, then once it has recorded."""
    recall = _Recalling()
    record = StageRecord()
    await _phase_controller(
        recall, _PhaseStage(ControllerStage.PLANNING, {"rounds": 1, "latest_round": "r1"})
    ).run(replace(_PHASE_PASS, recall_wired=True, phases=_Phases()), record)
    assert recall.runs == 2
    assert _shape(record) == [
        (ControllerStage.RECALL, ControllerRule.NOT_RECALLED, StageOutcome.DONE),
        (ControllerStage.RECALL, ControllerRule.UNDERSTOOD_NOT_RECALLED, StageOutcome.DONE),
        (ControllerStage.PLANNING, ControllerRule.FIRST_ROUND_DUE, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]


async def test_a_pass_that_would_run_recall_a_third_time_is_guarded() -> None:
    """ADR-0308 §2:10: ADR-0280 §4:6's guard ends it, recall having run twice."""
    recall = _Recalling(second_decides=False)
    planning = _PhaseStage(ControllerStage.PLANNING)
    record = StageRecord()
    await _phase_controller(recall, planning).run(
        replace(_PHASE_PASS, recall_wired=True, phases=_Phases()), record
    )
    assert (recall.runs, planning.runs) == (2, 0)
    assert [entry.due for entry in record.entries] == [
        ControllerRule.NOT_RECALLED,
        ControllerRule.UNDERSTOOD_NOT_RECALLED,
        ControllerRule.STAGE_REPEATED,
    ]


# --- ADR-0308 §4:5-§4:6, ADR-0309 §3's row 7: recall's digest ---------------------------


_RECALLED_OUTSIDE: Final = _Phases(recalled_again=True, recall_kept_outside=True)


def test_recall_digest_is_due_once_the_second_run_has_decided_and_kept_outside_records() -> None:
    """§4:5: after the second run's row, before ``first_round_due``."""
    rule = _phase_due(_RECALLED_OUTSIDE)
    assert (rule.name, rule.makes_due, rule.beside) == (
        ControllerRule.RECALL_UNDIGESTED,
        ControllerStage.DIGESTING,
        None,
    )
    # The second run's row is read first: no digest before the second-run decision.
    facts = replace(_PHASE_PASS, recall_wired=True, recall_decided=True)
    assert (
        _phase_due(replace(_RECALLED_OUTSIDE, recalled_again=False), facts).name
        is ControllerRule.UNDERSTOOD_NOT_RECALLED
    )


@pytest.mark.parametrize(
    "phases",
    [
        # No second-run decision: recall's not wired, so neither run row answers.
        _Phases(recall_kept_outside=True),
        # Neither run kept a memory record whose source is outside.
        _Phases(recalled_again=True),
        # Recall's digest is recorded, whatever came of it.
        replace(_RECALLED_OUTSIDE, recall_digested=True),
    ],
)
def test_recall_digest_is_not_due_otherwise_and_the_first_round_follows(phases: _Phases) -> None:
    assert _phase_due(phases).name is ControllerRule.FIRST_ROUND_DUE


def test_the_first_round_waits_for_recall_digest() -> None:
    """§4:6, ADR-0307 §8:6: the second run has finished only once its digest is recorded."""
    assert _phase_due(_RECALLED_OUTSIDE).name is ControllerRule.RECALL_UNDIGESTED
    digested = replace(_RECALLED_OUTSIDE, recall_digested=True)
    assert _phase_due(digested).name is ControllerRule.FIRST_ROUND_DUE


async def test_recall_digest_runs_once_before_the_first_round_then_digesting_beside_acting() -> (
    None
):
    """ADR-0309 §3:5: once for recall's digest, and once per round beside acting."""
    recall = _Recalling()
    digesting = _PhaseStage(ControllerStage.DIGESTING, {"recall_digested": True})
    record = StageRecord()
    await _phase_controller(
        recall,
        digesting,
        _PhaseStage(ControllerStage.PLANNING, dict(_PLANS_A_CALL)),
        _PhaseStage(ControllerStage.AUTHORIZING, dict(_ALLOWS_A_SEARCH)),
        _PhaseStage(ControllerStage.ACTING, {"latest_acted": True}),
    ).run(
        replace(_PHASE_PASS, recall_wired=True, phases=_Phases(recall_kept_outside=True)),
        record,
    )
    assert digesting.runs == 2
    assert _shape(record) == [
        (ControllerStage.RECALL, ControllerRule.NOT_RECALLED, StageOutcome.DONE),
        (ControllerStage.RECALL, ControllerRule.UNDERSTOOD_NOT_RECALLED, StageOutcome.DONE),
        (ControllerStage.DIGESTING, ControllerRule.RECALL_UNDIGESTED, StageOutcome.DONE),
        (ControllerStage.PLANNING, ControllerRule.FIRST_ROUND_DUE, StageOutcome.DONE),
        (ControllerStage.AUTHORIZING, ControllerRule.ROUND_UNAUTHORIZED, StageOutcome.DONE),
        (ControllerStage.ACTING, ControllerRule.ROUND_AUTHORIZED, StageOutcome.DONE),
        (ControllerStage.DIGESTING, ControllerRule.ROUND_AUTHORIZED, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]


async def test_a_pass_that_would_run_recall_digest_again_is_guarded() -> None:
    """§3:5: digesting runs once for recall's digest; ADR-0280 §4:6's guard ends a second."""
    stuck = _PhaseStage(ControllerStage.DIGESTING)
    planning = _PhaseStage(ControllerStage.PLANNING)
    record = StageRecord()
    await _phase_controller(stuck, planning).run(
        replace(_PHASE_PASS, phases=replace(_RECALLED_OUTSIDE)), record
    )
    assert (stuck.runs, planning.runs) == (1, 0)
    assert [entry.due for entry in record.entries] == [
        ControllerRule.RECALL_UNDIGESTED,
        ControllerRule.STAGE_REPEATED,
    ]


async def test_a_failed_recall_digest_tolerated_goes_on_to_the_first_round() -> None:
    """§4:12: digesting is failure-tolerant; its decision is held, so the row is done."""
    digesting = _PhaseStage(
        ControllerStage.DIGESTING,
        {"recall_digested": True},
        result=StageResult(StageOutcome.FAILED, PlanningError("unread"), tolerated=True),
    )
    planning = _PhaseStage(ControllerStage.PLANNING, {"rounds": 1, "latest_round": "r1"})
    record = StageRecord()
    await _phase_controller(digesting, planning).run(
        replace(_PHASE_PASS, phases=replace(_RECALLED_OUTSIDE)), record
    )
    assert _shape(record) == [
        (ControllerStage.DIGESTING, ControllerRule.RECALL_UNDIGESTED, StageOutcome.FAILED),
        (ControllerStage.PLANNING, ControllerRule.FIRST_ROUND_DUE, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]


# --- ADR-0314 §4, §5:4: the controller's step entries and the activation it binds ---------

_ACTIVATION: Final = "3f2b8c4e-1d5a-4e7b-9c0d-2a6f8e1b7c35"


@dataclass
class _Diagnosing:
    """A stage that writes one entry of its own, and records what it saw bound."""

    name: ControllerStage
    decide: str
    sink: FakeDiagnosticSink
    seen: list[str | None] = field(default_factory=list)

    async def run(self, state: _Facts) -> StageResult:
        self.seen.append(diagnosed_activation_id())
        await write_diagnostic(
            self.sink, DiagnosticSource.UNDERSTANDING, DiagnosticKind.GIVEN, lambda: {"n": 1}
        )
        setattr(state, self.decide, True)
        return StageResult(StageOutcome.DONE)


def _diagnosed(
    *stages: object, sink: FakeDiagnosticSink | None, activation_id: str | None = _ACTIVATION
) -> ActivationController[_Facts]:
    _, now = _clock()
    return ActivationController(
        stages=stages,  # type: ignore[arg-type]  # fakes standing for stages
        clock=now,  # type: ignore[arg-type]  # a plain callable
        rules=_MECHANISM_RULES,
        activation_id=activation_id,
        diagnostics=sink,
    )


async def test_each_entry_the_controller_appends_is_written_as_a_step() -> None:
    """§4: the rule that answered, the stage, when it started and ended, and how it ended."""
    sink = FakeDiagnosticSink()
    record = StageRecord()

    await _diagnosed(
        _FakeStage(ControllerStage.UNDERSTANDING, "understanding_decided"),
        _FakeStage(ControllerStage.STORY_LINKS, "story_links_decided"),
        sink=sink,
    ).run(replace(_linked(), understanding_wired=True, windows_decided=True), record)

    steps = sink.of(DiagnosticSource.CONTROLLER, DiagnosticKind.STEP)
    assert [dict(step.body) for step in steps] == [
        entry.model_dump(mode="json") for entry in record.entries
    ]
    assert {step.activation_id for step in steps} == {_ACTIVATION}


async def test_every_stage_runs_under_the_activation_the_controller_binds() -> None:
    """§5:4: a stage's own entries are written for the activation, with no argument."""
    sink = FakeDiagnosticSink()
    stage = _Diagnosing(ControllerStage.STORY_LINKS, "story_links_decided", sink)

    await _diagnosed(stage, sink=sink).run(_linked(), StageRecord())

    assert stage.seen == [_ACTIVATION]
    assert [one.activation_id for one in sink.of(DiagnosticSource.UNDERSTANDING)] == [_ACTIVATION]
    assert diagnosed_activation_id() is None


async def test_a_failed_step_is_written_with_its_failure() -> None:
    error = PlanningError("the store is down")
    sink = FakeDiagnosticSink()
    controller = _diagnosed(
        _FakeStage(ControllerStage.STORY_LINKS, result=StageResult(StageOutcome.FAILED, error)),
        sink=sink,
    )

    with pytest.raises(PlanningError):
        await controller.run(_linked(), StageRecord())

    failed, ended = sink.of(DiagnosticSource.CONTROLLER)
    assert failed.body["outcome"] == "failed"
    assert failed.body["failure"] == {"class": "PlanningError", "message": "the store is down"}
    assert (ended.body["stage"], ended.body["due"]) == ("end", "stage_failed")


async def test_a_pass_with_no_admitted_activation_or_no_sink_writes_nothing() -> None:
    """§5:4: nothing is written where none is bound; §2:1: nor where the record is off."""
    sink = FakeDiagnosticSink()
    unbound = _Diagnosing(ControllerStage.STORY_LINKS, "story_links_decided", sink)

    await _diagnosed(unbound, sink=sink, activation_id=None).run(_linked(), StageRecord())
    await _diagnosed(_FakeStage(ControllerStage.STORY_LINKS, "story_links_decided"), sink=None).run(
        _linked(), StageRecord()
    )

    assert unbound.seen == [None]
    assert sink.recorded == ()


async def test_a_cancelled_pass_awaits_no_write_on_its_way_out() -> None:
    """The interrupted end entry is appended, and nothing is awaited under cancellation."""
    sink = FakeDiagnosticSink()
    entered = asyncio.Event()

    async def hang(_: _Facts) -> None:
        entered.set()
        await asyncio.Event().wait()

    record = StageRecord()
    running = asyncio.ensure_future(
        _diagnosed(Stage(ControllerStage.STORY_LINKS, hang), sink=sink).run(_linked(), record)
    )
    await entered.wait()
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    assert record.entries[-1].due is ControllerRule.INTERRUPTED
    assert sink.of(DiagnosticSource.CONTROLLER) == ()


# --- ADR-0332: a join, and the takeover ---------------------------------------------


def test_the_takeover_row_answers_after_the_story_links_and_before_recall_runs_again() -> None:
    """ADR-0332 §4:5: ``takeover_undecided`` sits immediately after ``story_links_unrecorded``."""
    facts = replace(
        _PHASE_PASS,
        recall_wired=True,
        recall_decided=True,
        takeover_undecided=True,
        understanding_version=1,
    )
    rule = _phase_due(_Phases(), facts)
    assert (rule.name, rule.makes_due) == (
        ControllerRule.TAKEOVER_UNDECIDED,
        ControllerStage.TAKEOVER,
    )
    linking = replace(facts, story_links_wired=True)
    assert _phase_due(_Phases(), linking).name is ControllerRule.STORY_LINKS_UNRECORDED
    decided = replace(facts, takeover_undecided=False)
    assert _phase_due(_Phases(), decided).name is ControllerRule.UNDERSTOOD_NOT_RECALLED


@dataclass
class _JoiningStage:
    """Understanding, over a pass an input joins while its first run is in flight."""

    name: ControllerStage = ControllerStage.UNDERSTANDING
    runs: int = 0
    decides: bool = True

    async def run(self, state: _Facts) -> StageResult:
        self.runs += 1
        state.understanding_decided = self.decides
        if self.runs == 1:
            # §3:9: the join lands while the stage runs, so no decision covers it.
            state.inputs_held += 1
            state.understanding_decided = False
        return StageResult(StageOutcome.DONE)


async def test_a_join_makes_understanding_due_again_once_for_each_count_of_inputs_held() -> None:
    """ADR-0332 §3:9: ``not_understood`` answers again, its guard scoped to the count."""
    facts = _Facts(informational_event=True, understanding_wired=True, windows_decided=True)
    stage = _JoiningStage()
    record = await _run(facts, stage)  # type: ignore[arg-type]  # a fake stage over the fake facts
    assert stage.runs == 2
    assert _shape(record) == [
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.NOTHING_DUE, StageOutcome.DONE),
    ]

    # Once per count: a stage that decides nothing for the new count is not run again.
    stuck = _JoiningStage(decides=False)
    record = await _run(
        _Facts(informational_event=True, understanding_wired=True, windows_decided=True),
        stuck,  # type: ignore[arg-type]  # a fake stage over the fake facts
    )
    assert stuck.runs == 2
    assert record.entries[-1].due is ControllerRule.STAGE_REPEATED


async def test_the_takeover_runs_once_for_each_understanding_version() -> None:
    """ADR-0332 §4:5: ADR-0280 §4:6's guard, scoped to the version, for ``takeover``."""
    rules = (
        *(rule for rule in ACTIVATION_RULES if rule.name is ControllerRule.TAKEOVER_UNDECIDED),
        Rule(ControllerRule.NOTHING_DUE, lambda _: True, ControllerStage.END),
    )

    @dataclass
    class _Takeover:
        name: ControllerStage = ControllerStage.TAKEOVER
        runs: int = 0

        async def run(self, state: _Facts) -> StageResult:
            self.runs += 1
            # The first decides nothing for version 1 and a join records version 2;
            # the second decides nothing for version 2, which the guard then ends.
            state.understanding_version = 2
            return StageResult(StageOutcome.DONE)

    stage = _Takeover()
    facts = _Facts(takeover_undecided=True, understanding_version=1)
    record = await _run(facts, stage, rules=rules)  # type: ignore[arg-type]  # a fake stage over the fake facts
    assert stage.runs == 2
    assert _shape(record) == [
        (ControllerStage.TAKEOVER, ControllerRule.TAKEOVER_UNDECIDED, StageOutcome.DONE),
        (ControllerStage.TAKEOVER, ControllerRule.TAKEOVER_UNDECIDED, StageOutcome.DONE),
        (ControllerStage.END, ControllerRule.STAGE_REPEATED, StageOutcome.DONE),
    ]
