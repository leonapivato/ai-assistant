"""A task's work's fetch, behind the check's mode (ADR-0398 §5, §6:1, §6:2).

From the check decision's switch, in a build in which ADR-0394's mode decides too, a task's
work whose author in advance is a person is no work with no sender for ADR-0394 §2:2 and
§2:4: its fetches return what is below its floor, within its sight (§5:1); its first
pass, as every work's, is bounded by its floor (ADR-0412 §3:2, §7:2). The assistant's
task's work, an approval's outcome's and an event's
stay bounded (§5:3). While either mode counts, every one of them is a work with no sender,
as built (§6:2). Each case here sets the modes where they are read, as it was built before
the composition root's switch.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

import pytest
from said_support import parts
from test_cut import _run, _version
from test_engine_cut_filter import _Active, _deciding, _episodes, _pass, _shown, _understood
from test_planning import _call, _inputs, _stage

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelIdentity,
    ChannelInput,
    DueNow,
    PeopleSet,
    Placement,
    RoundResponse,
    ScheduledOccurrence,
    ScheduledTask,
    TextChannelPayload,
    converted_score,
)
from ai_assistant.orchestration.activation_state import (
    admit_channel,
)
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.cut import (
    CUT_COUNTED,
    Block,
    BlockKind,
    BuiltFrom,
    CutMode,
    Keeping,
    TakenCut,
    has_a_sender,
    keeping,
)
from ai_assistant.orchestration.planning import CallOutcome, CallOutcomeKind
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.task_scheduler import SCHEDULE, ActivationEntry, TaskListing
from ai_assistant.orchestration.work_facts import carries_in_advance
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Callable

    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
AT: Final = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
EVENTS: Final = ChannelIdentity(channel_type="informational_event", instance_id="calendar")
WORK_ID: Final = "5e0d4c1b-2a3f-4e5d-8c7b-6a5f4e3d2c1b"

#: Both modes deciding: the build of the check decision's switch, holding ADR-0394's.
SWITCHED: Final = (CutMode.DECIDE, SayCheckMode.DECIDE)
#: The modes in which ADR-0398 §5:1 counts: either one counting (§6:1).
COUNTING: Final = (
    (CutMode.DECIDE, SayCheckMode.COUNT),
    (CutMode.COUNT, SayCheckMode.DECIDE),
    (CutMode.COUNT, SayCheckMode.COUNT),
)


def _task(*, by_a_person: bool) -> ScheduledTask:
    """A task set in a chat at anyone, by the owner, or by the assistant."""
    return ScheduledTask(
        id="t-1",
        requesters=(OWNER_PERSON_ID,) if by_a_person else (UNKNOWN,),
        setting_connection=None,
        when=DueNow(),
        instruction="water the plants",
        parent="act-0",
        set_in=ChannelIdentity(channel_type="telegram", instance_id="line"),
        set_at=AT,
        chain_length=1,
        occurrences=(ScheduledOccurrence(number=1, due_at=AT),),
        # Its mark anyone, the label its occurrence's work arrives with (ADR-0412 §7:2): its
        # input's score is its instruction's (ADR-0417 §6's row).
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement()),
    )


def _admitted(target: ChannelIdentity, *, task: ScheduledTask | None = None) -> ActivationState:
    """A work no person sent, its floor anyone, as its record's mark or its place has it."""
    return admit_channel(
        ChannelInput(target=target, payload=TextChannelPayload(text="it is time")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        task=task,
        labels=(ANYONE,),
    )


def persons_task() -> ActivationState:
    """A task's work whose author in advance is a person, the owner (ADR-0383 §6:4)."""
    return _admitted(SCHEDULE, task=_task(by_a_person=True))


def assistants_task() -> ActivationState:
    """A task's work whose author is the assistant (ADR-0383 §6:5)."""
    return _admitted(SCHEDULE, task=_task(by_a_person=False))


def approvals_outcome() -> ActivationState:
    """An approval's outcome's work."""
    return _admitted(THE_APPROVALS)


def events_work() -> ActivationState:
    """An event's work."""
    return _admitted(EVENTS)


#: Each work with no sender as built, and whether §5:1 makes it one with a sender.
WORKS: Final[list[tuple[Callable[[], ActivationState], bool]]] = [
    (persons_task, True),
    (assistants_task, False),
    (approvals_outcome, False),
    (events_work, False),
]
_IDS: Final = ["persons_task", "assistants_task", "approvals_outcome", "events_work"]


def _cut(state: ActivationState) -> ActivationState:
    """``state`` once its first pass took a cut at anyone."""
    state.take_cut(TakenCut(people=ANYONE, links=0, unread=0, first_pass=()))
    return state


# --- how the author is told -----------------------------------------------------------------


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
def test_the_facts_tell_a_persons_task_from_every_other_work_no_person_sent(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """ADR-0368 §6:1, ADR-0383 §6:4: only a task whose task records a person starts its work
    carrying that person's authority in advance, and none of the four records a sender."""
    state = work()
    assert state.held_senders == ()
    assert carries_in_advance(state.work_facts) is persons


# --- the one reading ------------------------------------------------------------------------


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
def test_from_the_switch_a_persons_task_is_a_work_with_a_sender(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """§5:1, §5:3: with both modes deciding, the person's task's work alone."""
    cut, say_check = SWITCHED
    assert has_a_sender(work(), cut=cut, say_check=say_check) is persons


@pytest.mark.parametrize(("cut", "say_check"), COUNTING)
@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
def test_while_either_mode_counts_every_one_is_a_work_with_no_sender(
    work: Callable[[], ActivationState], cut: CutMode, say_check: SayCheckMode, *, persons: bool
) -> None:
    """§6:1, §6:2: while it counts, a task's work stays a work with no sender."""
    del persons
    assert has_a_sender(work(), cut=cut, say_check=say_check) is False


@pytest.mark.parametrize(("cut", "say_check"), [SWITCHED, *COUNTING])
def test_a_work_whose_inputs_hold_a_sender_has_one_in_every_build(
    cut: CutMode, say_check: SayCheckMode
) -> None:
    state = admit_channel(
        ChannelInput(target=SCHEDULE, payload=TextChannelPayload(text="hello")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_READ,),
        labels=(ANYONE,),
    )
    assert has_a_sender(state, cut=cut, say_check=say_check) is True


def test_a_task_s_work_whose_facts_were_not_recorded_stays_bounded() -> None:
    """Recording fails closed: a work with no facts is no person's task's (ADR-0368 §9)."""
    state = persons_task()
    state.started_facts = None
    cut, say_check = SWITCHED
    assert state.work_facts is None
    assert has_a_sender(state, cut=cut, say_check=say_check) is False


# --- what a run keeps back ------------------------------------------------------------------


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
def test_with_both_modes_deciding_every_first_pass_is_bounded_by_its_floor(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """ADR-0412 §3:2, §7:2, superseding ADR-0394 §2:2: every first pass is shown only what
    its floor admits, the person's task's as the others' (§5:3); the person's task's fetches
    alone are not bounded by it (§5:1)."""
    cut, say_check = SWITCHED
    held = keeping(work(), cut, say_check=say_check)
    assert held == Keeping(bound=ANYONE, against="floor", fetch_floor=None if persons else ANYONE)


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
def test_with_both_modes_deciding_only_the_persons_task_fetches_below_its_floor(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """§5:1: after its first pass every run is bounded by the cut, and its fetches by
    nothing for being below its floor (ADR-0394 §2:3, §2:4); the others' by their floor."""
    cut, say_check = SWITCHED
    held = keeping(_cut(work()), cut, say_check=say_check)
    assert held == Keeping(bound=ANYONE, against="cut", fetch_floor=None if persons else ANYONE)


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
def test_with_the_check_counting_and_the_cut_deciding_all_four_are_bounded_as_built(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """§6:2: the cut decides as ADR-0394 built it, and a task's work has no sender."""
    del persons
    assert keeping(work(), CutMode.DECIDE, say_check=SayCheckMode.COUNT) == Keeping(
        bound=ANYONE, against="floor", fetch_floor=ANYONE
    )
    assert keeping(_cut(work()), CutMode.DECIDE, say_check=SayCheckMode.COUNT) == Keeping(
        bound=ANYONE, against="cut", fetch_floor=ANYONE
    )


@pytest.mark.parametrize("say_check", list(SayCheckMode))
@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
def test_with_the_cut_counting_nothing_is_kept_back_at_all(
    work: Callable[[], ActivationState], say_check: SayCheckMode, *, persons: bool
) -> None:
    """ADR-0394 §6:2: while the cut counts every stage puts in front what it puts today."""
    del persons
    assert keeping(work(), CutMode.COUNT, say_check=say_check) is None
    assert keeping(_cut(work()), CutMode.COUNT, say_check=say_check) is None


# --- a view the phases read for a fetch, and a fetch's result -------------------------------


async def _shown_of(held: Keeping | None, capability: str, **done: Any) -> str:
    """What a round is shown of its one call of ``capability``, done as ``done`` says."""
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", capability),)), RoundResponse(text="done")
    )
    given = _inputs(keeping=held)
    planned = await stage.plan(given)
    outcome = CallOutcome(
        round_id=planned.round.id,
        call_id="c1",
        kind=CallOutcomeKind.DONE,
        result_id="result:1",
        **done,
    )
    await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            outcomes=(outcome,),
        )
    )
    (result,) = completer.last_call.exchange.steps[-1].report.results
    return result.text


async def _search_shown(held: Keeping | None) -> str:
    """What a round is shown of a memory search that found the owner's record."""
    records = (memory("m-1", "The door code is 4512.", placement=OWNERS_SCORE),)
    return await _shown_of(held, "search_memories", records=records)


async def _listing_shown(held: Keeping | None) -> str:
    """What a round is shown of a listing whose one running work is the owner's.

    Its running entry is its live part, read from the engine's live states, which the
    keeping as built stays over (ADR-0457 §7:4).
    """
    running = ActivationEntry(
        activation_id="a-running",
        started="",
        place="the schedule",
        status="running",
        input="The door code is 4512.",
        outside=False,
        built_from=parts(OWNER),
    )
    listing = TaskListing(listed=True, running=(running,))
    return await _shown_of(
        held,
        "list_tasks",
        tasks=listing,
        tasks_from=BuiltFrom(listing.built_from),
        tasks_live_from=BuiltFrom(listing.live_from),
    )


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
async def test_a_fetch_returns_what_is_below_the_persons_task_floor(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """§5:1: planning's listing shows the person's task's work the owner's running work,
    below its floor of anyone; every other work no person sent is not shown it (§5:3). A
    listing's live part is one the fetch floor stays over (ADR-0457 §7:4)."""
    cut, say_check = SWITCHED
    text = await _listing_shown(keeping(_cut(work()), cut, say_check=say_check))
    assert ("4512" in text) is persons


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
async def test_a_memory_search_returns_what_is_below_every_work_s_floor(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """ADR-0449 §5:2: the fetch floor is removed over a memory, a kind a bound store
    returns, so planning's memory search shows every one of the four works the owner's
    record. On ``main`` the floor keeping's fetch floor kept it back from all but the
    person's task's work."""
    del persons
    cut, say_check = SWITCHED
    text = await _search_shown(keeping(_cut(work()), cut, say_check=say_check))
    assert "4512" in text


# --- through the engine ---------------------------------------------------------------------


async def _engine_deciding(*records: Any, recall: bool = False) -> tuple[Any, Any]:
    """A harness's engine with both modes set where they are read, as the switch would."""
    harness, model = await _deciding(*records, recall=recall)
    harness.engine._say_check = SayCheckMode.DECIDE
    return harness, model


async def test_the_engine_bounds_a_persons_task_s_first_pass_by_its_floor() -> None:
    """ADR-0412 §3:2, §7:2: understanding's first run of the person's task's work, its floor
    anyone, is not shown the owner's episode; a model of the work may look narrower (§4)."""
    harness, model = await _engine_deciding(*_episodes())
    state = persons_task()

    events = await _understood(harness, state)

    assert "Ada" not in _shown(model).content
    (event,) = events
    assert (event["against"], event["bound"]) == ("floor", "anyone")


@pytest.mark.parametrize("work", [assistants_task, approvals_outcome, events_work])
async def test_the_engine_bounds_every_other_work_no_person_sent_by_its_floor(
    work: Callable[[], ActivationState],
) -> None:
    """§5:3: the assistant's task's, an approval's outcome's and an event's first pass."""
    harness, model = await _engine_deciding(*_episodes())
    state = work()

    events = await _understood(harness, state)

    assert "Ada" not in _shown(model).content
    (event,) = events
    assert (event["against"], event["bound"]) == ("floor", "anyone")


async def test_the_engine_bounds_a_persons_task_by_its_floor_while_the_check_counts() -> None:
    """§6:2: the cut deciding and the check counting, as the audience switch's engine was."""
    harness, model = await _deciding(*_episodes())
    assert harness.engine._say_check is SayCheckMode.COUNT
    state = persons_task()

    events = await _understood(harness, state)

    assert "Ada" not in _shown(model).content
    (event,) = events
    assert (event["against"], event["bound"]) == ("floor", "anyone")


@pytest.mark.parametrize(("work", "persons"), WORKS, ids=_IDS)
async def test_recall_s_first_run_keeps_no_find_below_any_work_s_floor(
    work: Callable[[], ActivationState], *, persons: bool
) -> None:
    """ADR-0412 §3:2 at ADR-0394 §4:5's keep: recall's first run is a first-pass stage, and
    the person's task's is bounded by its floor as every other's is."""
    del persons
    secret = memory("m-1", "camping trip with Ada", placement=OWNERS_SCORE)
    plain = memory("m-2", "camping trip by the lake")
    harness, _ = await _engine_deciding(secret, plain, recall=True)
    state = work()
    working = _pass(state)

    with _Active(state):
        await harness.engine._recall_stage(working)

    assert working.recalled is not None
    kept = {item.id for item in working.recalled.result.items}
    assert kept == {"m-2"}


# --- the count ------------------------------------------------------------------------------


async def test_while_the_cut_counts_a_persons_task_is_counted_as_a_work_with_no_sender() -> None:
    """§6:2: the count's ``sender`` is as built, so its first run is counted against its
    floor too (ADR-0394 §6:3)."""
    state = persons_task()

    events = await _run(state, _version(1), (Block(kind=BlockKind.EPISODE, people=OWNER),))

    (cut_event,) = [one for one in events if one["event"] == CUT_COUNTED]
    assert cut_event["sender"] is False
    assert [one["against"] for one in events if one["event"] != CUT_COUNTED] == ["floor"]


# --- how the mode reaches the sites ---------------------------------------------------------


class _Switched(AuthorizingStage):
    """An authorizer whose check decides, as the switch builds it; this build's refuses it."""

    @property
    def say_check(self) -> SayCheckMode:
        return SayCheckMode.DECIDE


@pytest.mark.parametrize("authorizing", [AuthorizingStage, _Switched])
def test_the_engine_its_phases_and_their_story_reads_read_the_authorizers_mode(
    authorizing: type[AuthorizingStage],
) -> None:
    """The one pin reaches every keeping by construction: the phases read their
    authorizer's mode, their story reads are handed it with the cut's, and the engine reads
    theirs as it is built."""
    from test_engine_phases import _harness  # noqa: PLC0415 — the engine with its phases

    from ai_assistant.testing import FakeStoryStore, FakeToolCallingCompleter  # noqa: PLC0415

    built = _harness(FakeToolCallingCompleter(), stories=FakeStoryStore(), authorizing=authorizing)
    expected = SayCheckMode.COUNT if authorizing is AuthorizingStage else SayCheckMode.DECIDE
    phases = built.engine._phases
    assert phases is not None
    assert phases.say_check_mode is expected
    assert built.engine._say_check is expected
    reads = phases._story_reads
    assert reads is not None
    assert reads._say_check is expected


def test_the_engine_with_no_phases_checks_nothing_and_counts() -> None:
    from test_engine import Harness  # noqa: PLC0415

    assert Harness().engine._say_check is SayCheckMode.COUNT
