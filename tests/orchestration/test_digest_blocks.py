"""A digest's blocks, and the shapes a fetch fills, carrying their people (ADR-0394 §2:1).

A digest is a run: what it put in front of its model is its blocks, a result's as a fetch
returned it (§2:4). The evidence planning is shown of it is built from them (reading 1).
A look-up's matters carry their summary version's score; an older item its message's; a
listing what it is built from; a task's lineage item its task's mark.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any, Final

import pytest
from said_support import built, parts
from story_support import AT
from test_digesting import _DEADLINE, _QUESTION, _held, _Provider, _reply, _stage
from understanding_support import OWNERS_SIGHT

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    EpisodicMemory,
    Memory,
    MessageAuthor,
    PeopleSet,
    Placement,
    PlacementSetter,
    TranscriptMessage,
    converted_score,
)
from ai_assistant.orchestration.cut import Block, BlockKind, BuiltFrom, people_of
from ai_assistant.orchestration.digesting import ActivationLabels
from ai_assistant.orchestration.phase_path import digested_evidence, listings_scored
from ai_assistant.orchestration.planning import CallOutcome, CallOutcomeKind, PeerShown
from ai_assistant.orchestration.said import Recorded
from ai_assistant.orchestration.task_scheduler import ActivationEntry, StillLive, TaskListing
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE, FakeMemoryStore
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import NO_ONES_STAMPS

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
NO_ONES: Final = Placement(reach=NO_ONE, set_by=PlacementSetter.OWNER_ACT, set_at=AT)


def _no_ones[R: EpisodicMemory | Memory](record: R) -> R:
    """``record`` below every cut: ADR-0417 §9's note converts a person's reach of no one
    to that person alone, so a record of no one is stamped :data:`NO_ONES_STAMPS`."""
    copied: object = record.model_copy(update={"score": NO_ONES_STAMPS})
    return copied  # type: ignore[return-value]  # a copy of ``record``, of its own type


def _of(blocks: tuple[Block, ...]) -> list[tuple[BlockKind, PeopleSet, bool]]:
    return [(one.kind, one.people, one.fetched) for one in blocks]


# --- a digest's blocks ----------------------------------------------------------------


@pytest.mark.parametrize(("capability", "people"), [("search_web", ANYONE), ("", NO_ONE)])
async def test_a_result_s_digest_read_the_result_as_a_fetch_returned_it(
    capability: str, people: PeopleSet
) -> None:
    stage, _ = _stage(_Provider(lambda _: _reply()))
    digested = await stage.digest_result(
        _held(),
        question=_QUESTION,
        labels=ActivationLabels(),
        deadline=_DEADLINE,
        capability=capability,
    )
    assert _of(digested.blocks) == [(BlockKind.RESULT, people, True)]


@pytest.mark.parametrize(("result_id", "fetched"), [("result:7", True), (None, False)])
async def test_a_records_digest_read_each_memory_by_its_score(
    result_id: str | None, fetched: bool
) -> None:
    """A result's records are what a fetch returned; recall's digest's are recall's."""
    stage, _ = _stage(_Provider(lambda _: _reply()))
    records = (
        memory("m-1", "Riverside has space.", placement=OWNERS_SCORE),
        _no_ones(memory("m-2", "Sunday is free.")),
    )

    async def fetch() -> tuple[Any, ...]:
        return records

    digested = await stage.digest_records(
        fetch,
        result_id=result_id,
        question=_QUESTION,
        labels=ActivationLabels(),
        deadline=_DEADLINE,
    )
    assert digested is not None
    assert _of(digested.blocks) == [
        (BlockKind.MEMORY, OWNER, fetched),
        (BlockKind.MEMORY, NO_ONE, fetched),
    ]


async def test_the_evidence_planning_is_shown_is_built_from_what_the_digest_read() -> None:
    """Reading 1: a digest's people are the meet of what it digested."""
    stage, _ = _stage(_Provider(lambda _: _reply()))
    records = (memory("m-1", "Riverside has space.", placement=OWNERS_SCORE),)

    async def fetch() -> tuple[Any, ...]:
        return records

    digested = await stage.digest_records(
        fetch, result_id=None, question=_QUESTION, labels=ActivationLabels(), deadline=_DEADLINE
    )
    assert digested is not None
    shown = digested_evidence(digested, digested.labels)
    assert shown.built_from is not None
    assert shown.built_from.people == (OWNER,)
    assert people_of(shown.built_from) == OWNER


async def test_a_digest_whose_deadline_passed_before_its_call_was_shown_nothing() -> None:
    """ADR-0394 §3:1: a record is put in front of the model as the call is made."""
    from datetime import datetime  # noqa: PLC0415 — one case's instant

    provider = _Provider(lambda _: _reply())
    stage, _ = _stage(provider)
    past = datetime(2000, 1, 1, tzinfo=AT.tzinfo)

    digested = await stage.digest_result(
        _held(), question=_QUESTION, labels=ActivationLabels(), deadline=past, capability="x"
    )

    assert provider.calls == []
    assert digested.blocks == ()


# --- a listing's people ---------------------------------------------------------------


async def test_a_digest_cancelled_once_its_call_was_made_keeps_what_it_was_shown() -> None:
    """ADR-0394 §3:1: the caller holds what was handed, cancellation included."""
    import asyncio  # noqa: PLC0415 — one case's clock

    called = asyncio.Event()

    def delay(_messages: object) -> float:
        called.set()
        return 60.0

    provider = _Provider(lambda _: _reply(), delay=delay)
    stage, _ = _stage(provider)
    told: list[tuple[Block, ...]] = []
    task = asyncio.create_task(
        stage.digest_result(
            _held(),
            question=_QUESTION,
            labels=ActivationLabels(),
            deadline=_DEADLINE,
            capability="search_web",
            handed_to=told.append,
        )
    )
    await called.wait()
    assert [_of(one) for one in told] == [[(BlockKind.RESULT, ANYONE, True)]], (
        "told as the call is made"
    )
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert [_of(one) for one in told] == [[(BlockKind.RESULT, ANYONE, True)]]


def _listed(**outcome: Any) -> CallOutcome:
    return CallOutcome(
        round_id="r-1", call_id="c-1", kind=CallOutcomeKind.DONE, result_id="result:1", **outcome
    )


def _activation(activation_id: str) -> ActivationEntry:
    return ActivationEntry(
        activation_id=activation_id,
        started="now",
        place="the chat",
        status="running",
        input=None,
        outside=False,
    )


def test_a_listing_carries_its_entries_people_and_an_empty_one_is_anyone_s() -> None:
    """#3839: each entry's people, as the reads that built it gave them, are passed on and
    met, reading no store; a listing of none is built from no record."""
    from ai_assistant.orchestration.task_scheduler import TaskEntry  # noqa: PLC0415

    task = TaskEntry(
        task_id="task:1",
        state="scheduled",
        falls_due="soon",
        instruction=None,
        outside=False,
        places=(),
        parent="",
        parent_text="",
        author="",
        built_from=parts(OWNER, OWNER),
    )
    work = replace(_activation("a-1"), built_from=parts(ANYONE))
    peer = PeerShown(activation_id="a-peer", ended=True, set_up=StillLive(activations=(work,)))
    plain = _listed()
    empty, works, tasks, set_up, unsaid, other = listings_scored(
        (
            _listed(tasks=TaskListing(listed=True)),
            _listed(tasks=TaskListing(listed=True, recent=(work,))),
            _listed(tasks=TaskListing(listed=True, scheduled=(task,))),
            _listed(peer=peer),
            _listed(tasks=TaskListing(listed=True, running=(_activation("a-2"),))),
            plain,
        )
    )
    assert empty.tasks_from == BuiltFrom(())
    assert people_of(empty.tasks_from) == ANYONE
    assert works.tasks_from == set_up.tasks_from == built(ANYONE)
    assert tasks.tasks_from == built(OWNER, OWNER)
    assert unsaid.tasks_from == BuiltFrom((Recorded.unread(),)), (
        "an entry that says nothing fails closed"
    )
    assert other == plain


def _far() -> float:
    import asyncio  # noqa: PLC0415 — one case's clock

    return asyncio.get_running_loop().time() + 60


# --- a look-up's matters and items ----------------------------------------------------


async def test_a_look_up_s_matter_carries_its_summary_s_score_where_its_line_is_shown() -> None:
    from test_phase_path_stories import _World  # noqa: PLC0415 — the story harness

    from ai_assistant.orchestration.episode_lookups import _matter  # noqa: PLC0415
    from ai_assistant.orchestration.story_privacy import SummaryVisibility  # noqa: PLC0415

    world = _World(FakeMemoryStore(now=lambda: AT))
    trip = await world.story("a-1")
    await world.tidied(trip, "A camping trip.")
    state = await world.stories.current_summary(trip)
    assert state is not None
    stories = world.stories.bound(OWNERS_SIGHT)

    shown = await _matter(stories, state, SummaryVisibility(owner_records=True), until=_far())
    withheld = await _matter(stories, state, SummaryVisibility(owner_records=False), until=_far())

    assert shown.summary_score is not None
    assert (shown.first_line, shown.summary_score.people) == ("A camping trip.", OWNER)
    assert withheld.summary_score is None


def test_an_older_item_carries_its_message_s_score() -> None:
    from ai_assistant.orchestration.episode_lookups import _item  # noqa: PLC0415

    message = TranscriptMessage(
        conversation_id="c-1",
        position=1,
        written_at=AT - timedelta(minutes=5),
        author=MessageAuthor.USER,
        text="Find a campsite.",
        device_id="phone",
        message_id="m-1",
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, NO_ONES),
    )
    assert _item(message, {}).people == Recorded.of(message)
