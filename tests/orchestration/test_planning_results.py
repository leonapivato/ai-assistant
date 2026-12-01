"""What a call's result shows, recorded as what a fetch returned (ADR-0394 §2:1, §2:4).

Each block a result renders is recorded where it renders it, marked fetched; a raw result's
people are reading 5's by its tool, a listing's and a peer's what they are built from, a
digest's what it read (reading 1).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import OWNER_ONLY, episode
from test_planning import _call, _inputs, _stage

from ai_assistant.core.types import PeopleSet, RoundResponse
from ai_assistant.orchestration.cut import Block, BlockKind, BuiltFrom
from ai_assistant.orchestration.planning import (
    CallOutcome,
    CallOutcomeKind,
    DigestedEvidence,
    DigestItem,
    EpisodesFound,
    EpisodeShown,
    MatterShown,
    PeerShown,
)
from ai_assistant.orchestration.task_scheduler import TaskListing

if TYPE_CHECKING:
    from ai_assistant.orchestration.planning import PlanningInputs

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()


async def _report_blocks(
    capability: str, *, evidence: tuple[DigestedEvidence, ...] = (), **outcome: Any
) -> tuple[Block, ...]:
    """The blocks of the round after one whose one call came back as ``outcome`` says."""
    stage, _, _ = _stage(
        RoundResponse(calls=(_call("c1", capability),)), RoundResponse(text="done")
    )
    given: PlanningInputs = _inputs()
    planned = await stage.plan(given)
    fields: dict[str, Any] = {"kind": CallOutcomeKind.DONE, "result_id": "result:1"}
    fields.update(outcome)
    later = replace(
        given,
        work=planned.work,
        rounds=(planned.round,),
        labels=planned.labels,
        outcomes=(CallOutcome(round_id=planned.round.id, call_id="c1", **fields),),
        evidence=evidence,
    )
    second = await stage.plan(later)
    return second.blocks


def _of(blocks: tuple[Block, ...]) -> list[tuple[BlockKind, PeopleSet, bool]]:
    return [(one.kind, one.people, one.fetched) for one in blocks]


async def test_a_raw_result_is_a_fetched_block_of_its_tool_s_people() -> None:
    blocks = await _report_blocks("list_tasks", result={"found": "x"}, ran="search_web")
    assert _of(blocks) == [(BlockKind.RESULT, ANYONE, True)]


async def test_a_raw_result_of_a_tool_no_ruling_places_is_no_one_s() -> None:
    blocks = await _report_blocks("list_tasks", result={"found": "x"}, ran="a_new_tool")
    assert _of(blocks) == [(BlockKind.RESULT, NO_ONE, True)]


async def test_a_digested_result_s_evidence_is_what_the_digest_read() -> None:
    """Reading 1: the meet of what it digested."""
    evidence = DigestedEvidence(
        result_id="result:1",
        answered=True,
        items=(
            DigestItem(
                text="Riverside has space.", source_kind=_result_kind(), source_id="result:1"
            ),
        ),
        question="space?",
        built_from=BuiltFrom((ANYONE, OWNER)),
    )
    blocks = await _report_blocks(
        "list_tasks", digested=True, ran="search_web", evidence=(evidence,)
    )
    assert (BlockKind.EVIDENCE, OWNER, True) in _of(blocks)
    assert BlockKind.RESULT not in [one.kind for one in blocks]


def _result_kind() -> Any:
    from ai_assistant.core.types import LabelKind  # noqa: PLC0415 — one case's kind

    return LabelKind.RESULT


async def test_a_task_listing_is_a_fetched_block_of_what_it_is_built_from() -> None:
    blocks = await _report_blocks(
        "list_tasks", tasks=TaskListing(listed=True), tasks_from=BuiltFrom((OWNER,))
    )
    assert _of(blocks) == [(BlockKind.TASK, OWNER, True)]


async def test_a_listing_whose_people_were_not_read_is_no_one_s() -> None:
    blocks = await _report_blocks("list_tasks", tasks=TaskListing(listed=True))
    assert _of(blocks) == [(BlockKind.TASK, NO_ONE, True)]


async def test_a_peer_a_call_came_back_with_is_a_fetched_work_block() -> None:
    peer = PeerShown(activation_id="a-peer", ended=True, built_from=BuiltFrom((OWNER,)))
    blocks = await _report_blocks("stop_work", peer=peer)
    assert _of(blocks) == [(BlockKind.WORK, OWNER, True)]


async def test_an_episode_search_s_episodes_and_matters_are_fetched_blocks() -> None:
    found = EpisodesFound(
        page=1,
        episodes=(
            EpisodeShown(
                record=episode("a-1", placement=OWNER_ONLY),
                matters=(
                    MatterShown(
                        story_id="story:1",
                        summary_version=1,
                        first_line="A camping trip.",
                        summary_score=NO_ONE,
                    ),
                ),
            ),
        ),
    )
    blocks = await _report_blocks("search_episodes", episodes=found)
    assert _of(blocks) == [
        (BlockKind.EPISODE, OWNER, True),
        (BlockKind.SUMMARY, NO_ONE, True),
    ]


async def test_a_briefing_s_recall_digest_is_evidence_the_cut_counts() -> None:
    """Recall is no fetch: its digest's evidence is not marked fetched."""
    stage, _, _ = _stage()
    evidence = DigestedEvidence(
        result_id=None, answered=True, items=(), question=None, built_from=BuiltFrom((OWNER,))
    )
    planned = await stage.plan(_inputs(evidence=(evidence,)))
    assert (BlockKind.EVIDENCE, OWNER, False) in _of(planned.blocks)
