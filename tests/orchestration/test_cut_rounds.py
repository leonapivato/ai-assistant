"""Each run's blocks kept on the state, and each planning round counted (ADR-0394 §3:1, §6:3).

Every run's blocks are kept for the keeping, understanding's and planning's. A planning
round is counted against the cut: the briefing once, again where a join has narrowed the
cut since, and each later round only what its report adds (the coordinator's reading 6).
"""

from __future__ import annotations

from typing import Any, Final

import pytest
from structlog.testing import capture_logs
from test_cut import (
    ANYONE,
    OWNER,
    OWNERS_EPISODE,
    OWNERS_INPUT,
    _as_logged,
    _joined,
    _run,
    _version,
    _work,
    _zeros,
)

from ai_assistant.orchestration.cut import (
    RUN_COUNTED,
    Block,
    BlockKind,
    RunBlocks,
    counted_round,
    handed_round,
)

pytestmark = pytest.mark.anyio

OWNERS_NOTE: Final = Block(kind=BlockKind.NOTE, people=OWNER)
OWNERS_WORK: Final = Block(kind=BlockKind.WORK, people=OWNER)
OWNERS_FINDINGS: Final = Block(kind=BlockKind.EVIDENCE, people=OWNER)


def _round(state: Any, run: str, blocks: tuple[Block, ...], *, briefing: bool) -> list[Any]:
    handed_round(state, run, blocks)
    with capture_logs() as logs:
        counted_round(state, blocks, briefing=briefing, counting=True)
    return [_as_logged(one) for one in logs if one["event"] == RUN_COUNTED]


async def test_each_run_s_blocks_are_kept_in_the_order_run() -> None:
    state = _work(ANYONE)
    await _run(state, _version(1), (OWNERS_INPUT,))
    handed_round(state, "round:1", (OWNERS_EPISODE,))
    counted_round(state, (OWNERS_EPISODE,), briefing=True, counting=False)
    handed_round(state, "round:2", (OWNERS_NOTE,))
    counted_round(state, (OWNERS_NOTE,), briefing=False, counting=False)

    assert state.run_blocks == (
        RunBlocks(stage="understanding", run="1", blocks=(OWNERS_INPUT,)),
        RunBlocks(stage="planning", run="round:1", blocks=(OWNERS_EPISODE,)),
        RunBlocks(stage="planning", run="round:2", blocks=(OWNERS_NOTE,)),
    )


async def test_the_briefing_is_counted_once_and_a_report_only_for_what_it_adds() -> None:
    """Counted by kind over another work's entry and a digest's findings alone (ADR-0457
    §2:1): the owner's episode and note, kinds a bound store returns, are in the blocks and
    counted as kept by nothing. On ``main`` the count counted them too."""
    state = _work(ANYONE)
    await _run(state, _version(1), ())

    (briefing,) = _round(
        state, "round:1", (OWNERS_INPUT, OWNERS_EPISODE, OWNERS_WORK), briefing=True
    )
    (report,) = _round(state, "round:2", (OWNERS_NOTE, OWNERS_FINDINGS), briefing=False)

    assert (briefing["stage"], briefing["against"], briefing["bound"]) == (
        "planning",
        "cut",
        "anyone",
    )
    assert (briefing["blocks"], briefing["kept"]) == (3, _zeros(work=1))
    assert (report["blocks"], report["kept"]) == (2, _zeros(evidence=1))


async def test_a_join_that_narrows_the_cut_counts_the_briefing_again_once() -> None:
    """Reading 6: once more whenever the cut has narrowed since it was last counted."""
    state = _work(ANYONE)
    await _run(state, _version(1), ())
    _round(state, "round:1", (OWNERS_INPUT, OWNERS_EPISODE), briefing=True)
    state.take_inputs((_joined(OWNER),), merged=())

    (narrowed,) = _round(state, "round:2", (OWNERS_NOTE,), briefing=False)
    (after,) = _round(state, "round:3", (), briefing=False)

    assert (narrowed["bound"], narrowed["blocks"], narrowed["kept"]) == ("owner", 3, _zeros())
    assert (after["blocks"], after["kept"]) == (0, _zeros())


async def test_a_round_before_any_cut_is_kept_and_not_counted() -> None:
    state = _work(ANYONE)
    assert _round(state, "round:1", (OWNERS_EPISODE,), briefing=True) == []
    assert state.run_blocks == (
        RunBlocks(stage="planning", run="round:1", blocks=(OWNERS_EPISODE,)),
    )


async def test_while_deciding_a_round_is_kept_and_not_counted() -> None:
    state = _work(ANYONE)
    await _run(state, _version(1), ())
    handed_round(state, "round:1", (OWNERS_EPISODE,))
    with capture_logs() as logs:
        counted_round(state, (OWNERS_EPISODE,), briefing=True, counting=False)
    assert [one for one in logs if one["event"] == RUN_COUNTED] == []
    assert state.run_blocks[-1].blocks == (OWNERS_EPISODE,)


async def test_a_round_is_kept_as_it_is_handed_and_counting_it_keeps_nothing_more() -> None:
    """#3834: kept once, at the hand-over (§3:1); the count keeps nothing again."""
    state = _work(ANYONE)
    await _run(state, _version(1), ())
    handed_round(state, "round:1", (OWNERS_EPISODE,))
    kept = state.run_blocks
    assert state.mark == OWNER, "met as the model is handed the round"

    counted_round(state, (OWNERS_EPISODE,), briefing=True, counting=True)

    assert state.run_blocks == kept
