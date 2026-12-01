"""A planning round meets the mark as its model is handed its rendering (#3834, ADR-0394 §3:1).

Planning hands the round's blocks over just before its completer is asked, and the phases
keep them on the work's state then, so a round that fails or is cancelled has met the mark
too; the count, made when the round returns, keeps nothing again.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import OWNER_ONLY, episode
from test_cut import ANYONE, OWNER, _work
from test_planning import _inputs, _now

from ai_assistant.core.errors import ModelError
from ai_assistant.core.types import RoundResponse
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    counted_round,
    handed_round,
    handed_understanding,
)
from ai_assistant.orchestration.planning import PLANNING_PROMPT, PlanningStage
from ai_assistant.testing import FakeToolCallingCompleter, default_prompt

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import OfferedTool, PlanningExchange
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)


class _Recorder:
    async def record(self, *_args: object) -> None:
        return None


def _stage(completer: Any, *, diagnostics: Any = None) -> PlanningStage:
    ids = iter(f"round:{n}" for n in range(100))
    return PlanningStage(
        prompt=default_prompt(PLANNING_PROMPT),
        completer=completer,
        recorder=_Recorder(),
        excerpt_chars=200,
        now=_now,
        new_id=lambda: next(ids),
        diagnostics=diagnostics,
    )


def _state() -> ActivationState:
    """A wide work: its mark is anyone's until a round shows it something narrower."""
    state = _work(ANYONE)
    handed_understanding(state, 1, (ANYONES_INPUT,))
    assert state.mark == ANYONE
    return state


def _given(state: ActivationState) -> Any:
    """A briefing showing an owner-scored episode, handed over to ``state``."""
    return replace(
        _inputs(episodes=(episode("a-0", placement=OWNER_ONLY),)),
        handed=partial(handed_round, state),
    )


def _planning(state: ActivationState) -> list[tuple[str, tuple[Block, ...]]]:
    return [(one.run, one.blocks) for one in state.run_blocks if one.stage == "planning"]


async def test_a_round_whose_completer_fails_has_met_the_mark() -> None:
    state = _state()
    at_hand_over: list[Any] = []

    def failing(_exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        at_hand_over.append(state.mark)
        msg = "the provider is down"
        raise RuntimeError(msg)

    with pytest.raises(ModelError):
        await _stage(FakeToolCallingCompleter(response=failing)).plan(_given(state))

    assert at_hand_over == [OWNER], "met as the model is handed the round"
    assert state.mark == OWNER, "and still, after the failure"
    ((run, blocks),) = _planning(state)
    assert run == "round:0"
    assert any(one.kind is BlockKind.EPISODE and one.people == OWNER for one in blocks)


async def test_a_round_cancelled_while_its_model_reads_has_met_the_mark() -> None:
    state = _state()
    asked = asyncio.Event()

    class _Waiting:
        async def respond(self, *_args: object, **_kwargs: object) -> RoundResponse:
            asked.set()
            await asyncio.Event().wait()
            raise AssertionError  # pragma: no cover — cancelled first

    task = asyncio.create_task(_stage(_Waiting()).plan(_given(state)))
    await asked.wait()
    assert state.mark == OWNER, "met as the model is handed the round"
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert state.mark == OWNER
    assert len(_planning(state)) == 1


async def test_a_round_cancelled_before_its_model_is_asked_has_not_met_the_mark() -> None:
    """Handed only once its request is written, just before its completer is asked: a
    round cancelled while the request is being written shows its model nothing."""
    from ai_assistant.core.diagnostics import diagnosed_activation  # noqa: PLC0415

    state = _state()
    writing = asyncio.Event()

    class _StalledSink:
        async def write(self, _entry: object) -> None:
            writing.set()
            await asyncio.Event().wait()

    completer = FakeToolCallingCompleter(RoundResponse(text="ok"))

    async def planned() -> object:
        with diagnosed_activation("a1", clock=_now):
            return await _stage(completer, diagnostics=_StalledSink()).plan(_given(state))

    task = asyncio.create_task(planned())
    await writing.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert completer.calls == []
    assert _planning(state) == []
    assert state.mark == ANYONE


async def test_a_round_that_returns_is_kept_once_under_its_own_id() -> None:
    state = _state()
    planned = await _stage(FakeToolCallingCompleter(RoundResponse(text="ok"))).plan(_given(state))
    counted_round(state, planned.blocks, briefing=True, counting=True)

    assert _planning(state) == [(planned.round.id, planned.blocks)]
    assert state.mark == OWNER


async def test_a_round_handed_to_no_one_is_planned_as_before() -> None:
    """Planning alone, as the counting tests drive it: nothing is told, nothing changes."""
    completer = FakeToolCallingCompleter(RoundResponse(text="ok"))
    alone = await _stage(completer).plan(_inputs(episodes=(episode("a-0", placement=OWNER_ONLY),)))
    briefing = completer.last_call.exchange.briefing

    state = _state()
    other = FakeToolCallingCompleter(RoundResponse(text="ok"))
    told = await _stage(other).plan(_given(state))

    assert other.last_call.exchange.briefing == briefing, "the rendering is unchanged"
    assert told.blocks == alone.blocks


async def test_the_phases_keep_a_failing_round_s_blocks_as_it_is_handed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The phases hand planning their keeping; a round that fails was kept all the same."""
    from test_engine_phases import _conversation, _harness, _say, _settled  # noqa: PLC0415

    from ai_assistant.orchestration import cut, phase_path  # noqa: PLC0415

    kept: list[tuple[str, tuple[Block, ...]]] = []
    asked: list[int] = []
    keep = cut.handed_round

    def recording(state: Any, run: str, blocks: Any) -> None:
        kept.append((run, tuple(blocks)))
        keep(state, run, blocks)

    def failing(_exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        asked.append(len(kept))
        msg = "the provider is down"
        raise RuntimeError(msg)

    monkeypatch.setattr(phase_path, "handed_round", recording)
    harness = _harness(FakeToolCallingCompleter(response=failing))
    conversation = await _conversation(harness)

    await _say(harness, conversation, "when does the museum open?")
    await _settled(harness, conversation)

    assert asked, "the round was asked"
    assert asked[0] == 1, "kept before its completer was asked"
    assert any(one.kind is BlockKind.INPUT for one in kept[0][1])
