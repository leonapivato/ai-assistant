"""Each write a work makes through acting, scored from its mark once ADR-0393 §4:4 has ended.

ADR-0393 §4:3, §4:4, §5:4, ADR-0394 §3:5: an effect record a round's call is claimed under,
a task a work sets and a request it asks are records the work writes, so each takes the
work's mark when acting runs its call, and a task and a request record that mark as theirs.
While §4:4 holds each is scored for its home's people and marked so, exactly as before;
every work has a floor (ADR-0431 §3:1), so none is left without a mark. A task the owner's own act
replaces is no work's write, and stays its home's people's whatever.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Final

import pytest
from sight_support import SIGHT, holder, in_a_work
from task_support import AT, activation, spawn_effect
from test_acting import _authorized, _Invoker, _round, _stage
from test_approval_calls import _DAY, _asker, _call, _effect, _nothing
from test_task_manager import _call as _task_call
from test_task_manager import _spawner, _World

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    ToolResult,
    converted_score,
    home_people,
    home_score,
    said_score,
    with_hubs_stamp,
)
from ai_assistant.orchestration.approval_calls import ApprovalCalls, asking
from ai_assistant.orchestration.cut import Block, BlockKind, handed_understanding
from ai_assistant.orchestration.held_results import HeldResults
from ai_assistant.orchestration.task_scheduler import SPAWN, spawning
from ai_assistant.testing import FakePlanStore
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
PERSONS: Final = RecordHome.person("person:owner")


@contextlib.contextmanager
def _marked(
    *, recorded: bool, shown: PeopleSet, floor: PeopleSet | None = ANYONE
) -> Iterator[ActivationState]:
    """Inside a work whose input is labelled ``floor`` and whose run was shown ``shown``."""
    with in_a_work(at=AT) as state:
        state.records_mark = recorded
        if floor is not None:
            state.trigger = state.trigger.model_copy(
                update={"score": said_score(state.trigger.say, state.trigger.level, (floor,))}
            )
        handed_understanding(state, 1, (Block(kind=BlockKind.MEMORY, people=shown),))
        yield state


def _scored(people: PeopleSet) -> Placement:
    return (
        Placement()
        if people.is_anyone
        else Placement(reach=people, set_by=PlacementSetter.DERIVED, set_at=AT)
    )


CASES: Final = [
    pytest.param(False, ANYONE, ANYONE, None, id="counting-anyone"),
    pytest.param(False, OWNER, ANYONE, None, id="counting-owner"),
    pytest.param(True, ANYONE, ANYONE, ANYONE, id="recorded-anyone"),
    pytest.param(True, OWNER, ANYONE, OWNER, id="recorded-owner"),
]
"""Whether the mark is recorded, what the run was shown, the floor, and the mark the writes
take; ``None`` for today's, the home's people's. No case has no floor: every work has one
(ADR-0431 §3:1), and a work whose input records no label derives anyone, which is
``recorded-anyone``."""


# --- an effect record acting claims (ADR-0393 §4:3) ---------------------------------------


@pytest.mark.parametrize(("recorded", "shown", "floor", "mark"), CASES)
async def test_an_effect_record_takes_the_work_s_mark_once_it_is_recorded(
    *, recorded: bool, shown: PeopleSet, floor: PeopleSet | None, mark: PeopleSet | None
) -> None:
    plans = FakePlanStore(now=lambda: AT)
    home = RecordHome.owners()
    with _marked(recorded=recorded, shown=shown, floor=floor) as state:
        await _stage(plans).act(
            home=home,
            sight=SIGHT,
            held=HeldResults(),
            authorized=_round(_authorized("book", effect="e1")),
            scores=lambda _call, home, at: with_hubs_stamp(
                converted_score(OWNERS_SAY, LOWERS_NOTHING, state.score_at(home, at))
            ),
        )

    (record,) = (await plans.export()).activation_effects
    claimed = record.claimed_at
    expected = home_score(home, at=claimed) if mark is None else _claimed(mark, claimed)
    # ADR-0417 §6's plans row: the work's score at its mark, and the hub's stamp.
    assert record.score == with_hubs_stamp(converted_score(OWNERS_SAY, LOWERS_NOTHING, expected))


def _claimed(people: PeopleSet, at: object) -> Placement:
    if people.is_anyone:
        return Placement()
    return Placement(reach=people, set_by=PlacementSetter.DERIVED, set_at=at)  # type: ignore[arg-type]  # the claim's own instant


async def test_an_effect_record_in_a_round_handed_no_scoring_is_refused_before_its_claim() -> None:
    """ADR-0417 §6's plans row, ADR-0431 §2:2 (the coordinator's ruling on the final round's
    architecture 5, tree ``d8db10566bc8``): an effect record is claimed only under the
    scoring its round was handed, never one made from its home. A call that gets a record,
    in a round handed none, is refused before it is claimed or run, as a round with no
    work running is; a call that gets none still runs."""
    plans = FakePlanStore(now=lambda: AT)
    invoker = _Invoker()
    stage = _stage(plans, invoker)
    with pytest.raises(RuntimeError, match="no scoring"):
        await stage.act(
            home=RecordHome.owners(),
            sight=SIGHT,
            held=HeldResults(),
            authorized=_round(_authorized("book", effect="e1")),
        )

    assert (await plans.export()).activation_effects == ()
    assert invoker.calls == []
    looked = await stage.act(
        home=RecordHome.owners(),
        sight=SIGHT,
        held=HeldResults(),
        authorized=_round(_authorized("lookup")),
    )
    assert [str(one.call.call.request.tool.capability) for one in looked.calls] == ["lookup"]
    assert len(invoker.calls) == 1


# --- a task a work sets (ADR-0394 §3:5) ---------------------------------------------------


@pytest.mark.parametrize(("recorded", "shown", "floor", "mark"), CASES)
async def test_a_task_records_the_setting_work_s_mark_once_it_is_recorded(
    *, recorded: bool, shown: PeopleSet, floor: PeopleSet | None, mark: PeopleSet | None
) -> None:
    world = _World()
    spawner = _spawner(activation())
    call = _task_call(SPAWN, {"instruction": "check back", "delay_minutes": 30})
    with _marked(recorded=recorded, shown=shown, floor=floor), spawning(spawner):
        written = await world.calls.run_claiming(
            call, spawn_effect(spawner.activation_id), match=None, deliberate_repeat=False
        )
    assert isinstance(written, ToolResult)

    (task,) = (await world.plans.export()).scheduled_tasks
    home = RecordHome.person(task.person)
    if mark is None:
        assert (
            task.placement.reach == home_score(home, at=AT).reach
        )  # ADR-0417 §9: the instant does not come back
        assert task.mark == home_people(home)
    else:
        assert (
            task.placement.reach == _scored(mark).reach
        )  # ADR-0417 §9: the instant does not come back
        assert task.mark == mark


# --- a request a work asks (ADR-0394 §3:5) ------------------------------------------------


@pytest.mark.parametrize(("recorded", "shown", "floor", "mark"), CASES)
async def test_a_request_records_the_asking_work_s_mark_once_it_is_recorded(
    *, recorded: bool, shown: PeopleSet, floor: PeopleSet | None, mark: PeopleSet | None
) -> None:
    plans = FakePlanStore()
    runner = ApprovalCalls(stores=holder(plans=plans), expiry=_DAY, now=lambda: AT, wake=_nothing)
    with _marked(recorded=recorded, shown=shown, floor=floor), asking(_asker()):
        answer = await runner.run_claiming(_call(), _effect(), match=None, deliberate_repeat=False)
    assert isinstance(answer, ToolResult)

    (request,) = (await plans.export()).approval_requests
    home = RecordHome.person(request.person)
    if mark is None:
        assert (
            request.placement.reach == home_score(home, at=AT).reach
        )  # ADR-0417 §9: the instant does not come back
        assert request.mark == home_people(home)
    else:
        assert (
            request.placement.reach == _scored(mark).reach
        )  # ADR-0417 §9: the instant does not come back
        assert request.mark == mark


async def test_a_person_s_act_on_a_request_s_score_changes_neither_its_mark() -> None:
    """ADR-0393 §5:5: the mark recorded is the asking work's; nothing the asking work does
    after, a narrower run included, reaches the stored request."""
    plans = FakePlanStore()
    runner = ApprovalCalls(stores=holder(plans=plans), expiry=_DAY, now=lambda: AT, wake=_nothing)
    with _marked(recorded=True, shown=ANYONE) as state, asking(_asker()):
        await runner.run_claiming(_call(), _effect(), match=None, deliberate_repeat=False)
        handed_understanding(state, 2, (Block(kind=BlockKind.MEMORY, people=OWNER),))
        assert state.mark == OWNER

    (request,) = (await plans.export()).approval_requests
    assert request.mark == ANYONE


# --- a record a work writes through its state (ADR-0393 §4:3) -----------------------------


@pytest.mark.parametrize(("recorded", "shown", "floor", "mark"), CASES)
async def test_a_story_or_profile_write_reads_the_work_s_score_off_its_state(
    *, recorded: bool, shown: PeopleSet, floor: PeopleSet | None, mark: PeopleSet | None
) -> None:
    """``score_for``, which the story calls, the story-links stage and the person calls read
    for every record they write in a work (ADR-0393 §4:3)."""
    with _marked(recorded=recorded, shown=shown, floor=floor) as state:
        score = state.score_for(PERSONS)
    assert score == (home_score(PERSONS, at=AT) if mark is None else _scored(mark))
