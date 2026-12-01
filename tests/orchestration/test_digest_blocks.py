"""A digest's blocks, and the shapes a fetch fills, carrying their people (ADR-0394 §2:1).

A digest is a run: what it put in front of its model is its blocks, a result's as a fetch
returned it (§2:4). The evidence planning is shown of it is built from them (reading 1).
A look-up's matters carry their summary version's score; an older item its message's; a
listing what it is built from; a task's lineage item its task's mark.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Final

import pytest
from story_support import AT, OWNER_ONLY, episode, memory_of
from test_digesting import _DEADLINE, _QUESTION, _held, _Provider, _reply, _stage
from understanding_support import OWNERS_SIGHT

from ai_assistant.core.types import (
    MessageAuthor,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    TranscriptMessage,
)
from ai_assistant.orchestration.cut import Block, BlockKind, BuiltFrom, people_of
from ai_assistant.orchestration.digesting import ActivationLabels
from ai_assistant.orchestration.phase_path import digested_evidence, listings_scored
from ai_assistant.orchestration.planning import CallOutcome, CallOutcomeKind, PeerShown
from ai_assistant.orchestration.task_scheduler import ActivationEntry, StillLive, TaskListing
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakePlanStore
from ai_assistant.testing.memories import memory

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
NO_ONES: Final = Placement(reach=NO_ONE, set_by=PlacementSetter.OWNER_ACT, set_at=AT)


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
        memory("m-2", "Sunday is free.", placement=NO_ONES),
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
    assert shown.built_from == BuiltFrom((OWNER,))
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


async def test_an_empty_listing_beside_one_whose_read_failed_stays_anyone_s() -> None:
    """A listing of none is built from no record, whatever became of another's read."""
    import asyncio  # noqa: PLC0415 — one case's clock

    listing = TaskListing(listed=True, running=(_activation("a-1"),))
    empty, unread = await listings_scored(
        (_listed(tasks=TaskListing(listed=True)), _listed(tasks=listing)),
        plans=FakePlanStore(now=lambda: AT).bound(OWNERS_SIGHT),
        memory=FakeMemoryStore(now=lambda: AT).bound(OWNERS_SIGHT),
        until=asyncio.get_running_loop().time() - 1,
    )
    assert empty.tasks_from == BuiltFrom(())
    assert unread.tasks_from == BuiltFrom((NO_ONE,))


async def test_a_digest_cancelled_once_its_call_was_made_keeps_what_it_was_shown() -> None:
    """ADR-0394 §3:1: the caller holds what was handed, cancellation included."""
    import asyncio  # noqa: PLC0415 — one case's clock

    called = asyncio.Event()

    def delay(_messages: object) -> float:
        called.set()
        return 60.0

    provider = _Provider(lambda _: _reply(), delay=delay)
    stage, _ = _stage(provider)
    told: list[Block] = []
    task = asyncio.create_task(
        stage.digest_result(
            _held(),
            question=_QUESTION,
            labels=ActivationLabels(),
            deadline=_DEADLINE,
            capability="search_web",
            handed_to=told.extend,
        )
    )
    await called.wait()
    assert _of(tuple(told)) == [(BlockKind.RESULT, ANYONE, True)], "told as the call is made"
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert _of(tuple(told)) == [(BlockKind.RESULT, ANYONE, True)]


async def test_an_empty_listing_is_built_from_no_record_and_reads_nothing() -> None:
    scored = await listings_scored(
        (_listed(tasks=TaskListing(listed=True)),),
        plans=FakePlanStore(now=lambda: AT).bound(OWNERS_SIGHT),
        memory=FakeMemoryStore(now=lambda: AT).bound(OWNERS_SIGHT),
        until=None,
    )
    (one,) = scored
    assert one.tasks_from == BuiltFrom(())
    assert people_of(one.tasks_from) == ANYONE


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


async def test_a_listing_s_people_are_its_works_episodes_and_its_tasks() -> None:
    held = await memory_of(episode("a-1", placement=OWNER_ONLY), episode("a-2"))
    listing = TaskListing(listed=True, running=(_activation("a-1"), _activation("a-2")))
    plain = _listed()

    scored = await listings_scored(
        (_listed(tasks=listing), plain),
        plans=FakePlanStore(now=lambda: AT).bound(OWNERS_SIGHT),
        memory=held.bound(OWNERS_SIGHT),
        until=_far(),
    )

    first, second = scored
    assert first.tasks_from is not None
    assert people_of(first.tasks_from) == OWNER
    assert second == plain


async def test_a_task_the_store_does_not_give_back_is_no_one_s() -> None:
    from ai_assistant.orchestration.task_scheduler import TaskEntry  # noqa: PLC0415

    task = TaskEntry(
        task_id="task:gone",
        state="scheduled",
        falls_due="soon",
        instruction=None,
        outside=False,
        places=(),
        parent="",
        parent_text="",
        author="",
    )
    scored = await listings_scored(
        (_listed(tasks=TaskListing(listed=True, scheduled=(task,))),),
        plans=FakePlanStore(now=lambda: AT).bound(OWNERS_SIGHT),
        memory=FakeMemoryStore(now=lambda: AT).bound(OWNERS_SIGHT),
        until=_far(),
    )
    (one,) = scored
    assert one.tasks_from is not None
    assert people_of(one.tasks_from) == NO_ONE


async def test_a_stop_s_set_up_is_listed_and_a_listing_unread_in_time_no_one_s() -> None:
    import asyncio  # noqa: PLC0415 — one case's clock

    peer = PeerShown(
        activation_id="a-peer", ended=True, set_up=StillLive(activations=(_activation("a-1"),))
    )
    scored = await listings_scored(
        (_listed(peer=peer),),
        plans=FakePlanStore(now=lambda: AT).bound(OWNERS_SIGHT),
        memory=FakeMemoryStore(now=lambda: AT).bound(OWNERS_SIGHT),
        until=asyncio.get_running_loop().time() - 1,
    )
    (one,) = scored
    assert one.tasks_from == BuiltFrom((NO_ONE,))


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

    assert (shown.first_line, shown.summary_score) == ("A camping trip.", OWNER)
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
        home=RecordHome.owners(),
        placement=NO_ONES,
    )
    assert _item(message, {}).people == NO_ONE


async def test_a_listed_work_whose_episode_is_gone_is_no_one_s() -> None:
    """What the listing caught of it is still shown: never wider for what is not read."""
    scored = await listings_scored(
        (_listed(tasks=TaskListing(listed=True, recent=(_activation("a-gone"),))),),
        plans=FakePlanStore(now=lambda: AT).bound(OWNERS_SIGHT),
        memory=FakeMemoryStore(now=lambda: AT).bound(OWNERS_SIGHT),
        until=_far(),
    )
    (one,) = scored
    assert one.tasks_from == BuiltFrom((NO_ONE,))


@pytest.mark.parametrize(("shows", "people"), [(True, OWNER), (False, ANYONE)])
async def test_a_listing_is_built_from_the_effect_records_its_places_are_read_from(
    shows: bool, people: PeopleSet
) -> None:
    """ADR-0394 §2:1: where a listed work wrote is read from its effect records, so a
    public episode with a private message's place shown is the private record's too."""
    from dataclasses import replace  # noqa: PLC0415 — one case's entry

    from ai_assistant.core.types import ActivationEffect, ToolOutcome  # noqa: PLC0415

    plans = FakePlanStore(now=lambda: AT)
    effect = ActivationEffect(
        placement=OWNERS_SCORE,
        home=RecordHome.owners(),
        id="effect:a-1:1",
        activation_id="a-1",
        round="round:1",
        place="telegram:chat:1",
        claimed_at=AT,
    )
    await plans.claim_activation_effect(effect, match=None)
    await plans.finish_activation_effect(effect.id, ToolOutcome.SUCCEEDED, position=1)
    entry = replace(
        _activation("a-1"), wrote_into=("telegram:chat:1",) if shows else (), status="done"
    )
    held = await memory_of(episode("a-1"))

    scored = await listings_scored(
        (_listed(tasks=TaskListing(listed=True, recent=(entry,))),),
        plans=plans.bound(OWNERS_SIGHT),
        memory=held.bound(OWNERS_SIGHT),
        until=_far(),
    )

    (one,) = scored
    assert one.tasks_from is not None
    assert people_of(one.tasks_from) == people
