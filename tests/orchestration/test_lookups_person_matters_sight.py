"""A work's look-ups, its person block and its matters calls read through its sight.

Milestone 22's B8e (ADR-0383 §7:5, §7:7, §9:1): the memory search and a candidate's
lookup, the episode look-ups, the connections search, the person block and the person
model a work reads and writes, and the peer view and stop record of the running-work
coordinator each go through the stores
:class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to the sight the work
carries. An unidentified sender's work finds nothing of the owner's alone, and the owner's
work reads as today at every level, each by stamps (ADR-0420 §6:7, §6:8); from PI-a a
store built to count withholds all the same (§6:10).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import by_whom
from story_support import AT, address, episode
from structlog.testing import capture_logs
from test_lookups import _call
from test_pass_sight import _OWNER, _OWNER_WEAK, _UNIDENTIFIED, _admitted

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationStop,
    MessageAuthor,
    NewMessage,
    PersonActHow,
    PersonModelAct,
    PersonModelRefusal,
    PersonModelWriteKind,
    ProfileField,
    SightBound,
    SightMode,
    SightReader,
    converted_score,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.episode_lookups import EpisodeLookUpReads, OlderSource
from ai_assistant.orchestration.lookups import (
    READ_EPISODE,
    READ_OLDER_HISTORY,
    SEARCH_CONNECTIONS,
    SEARCH_EPISODES,
    SEARCH_MEMORY,
    ConnectionSearch,
    LookUps,
    searched_ids,
)
from ai_assistant.orchestration.matters import Matters
from ai_assistant.orchestration.person_block import PersonBlocks, Pinned, PinRefusal
from ai_assistant.orchestration.phase_path import place_name
from ai_assistant.orchestration.planning import (
    ConnectionsFound,
    EpisodeRead,
    EpisodesFound,
    OlderHistory,
)
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeConversationStore,
    FakeMemoryStore,
    FakePersonModelStore,
    FakePlanStore,
    FakeStoryStore,
)
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.testing.scores import OWNERS_STAMPS, rescored

if TYPE_CHECKING:
    from ai_assistant.core.types import InputSender, Sight
    from ai_assistant.orchestration.activation_state import ActivationState

_BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
_PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)

#: The words every record a look-up should find holds, so the fake scores it 1.0.
_QUERY: Final = "camping trip Riverside"
_TEXT: Final = "Plan the camping trip to Riverside."
#: The owner's remembered fact, an earlier work's episode, both in the owner's domain.
#: The owner's fact and earlier episode are the owner's alone: from ADR-0420's PI-a a
#: sight sees by stamps (§6:7), and a record of anyone is held by an unidentified sender's
#: work too (ADR-0442 §14's row A1), so the owner's own is one whose privacy names the
#: owner alone, as the owner's chat messages here are.
_FACT: Final = rescored(
    memory("fact-trip", _TEXT, said_support(when=AT, added_at=AT)), placement=OWNERS_SCORE
)
_EARLIER: Final = "5d0c6a37-3c1e-4b8e-9e43-6f7a1c2b9d10"
#: Another work of the owner's, which a merge or a take stops.
_OTHER: Final = "0b9f2c4e-7a51-4d3f-8c62-1e5d4a3b2c19"


async def _no_stop(activation_id: str) -> ActivationStop:
    del activation_id
    return ActivationStop.STOPPED


class _World:
    """Every store a converted holder reads, each built to ``mode``, behind one holder,
    as the composition root wires them, with the owner's records in each."""

    def __init__(self, mode: SightMode) -> None:
        self.memory = FakeMemoryStore(now=lambda: AT, sight_mode=mode)
        self.stories = FakeStoryStore(now=lambda: AT, sight_mode=mode)
        self.chat = FakeConversationStore(sight_mode=mode)
        self.plans = FakePlanStore(now=lambda: AT, sight_mode=mode)
        self.people = FakePersonModelStore(now=lambda: AT, sight_mode=mode)
        self.stores = BoundStores(
            memory=self.memory,
            stories=self.stories,
            people=self.people,
            conversations=self.chat,
            plans=self.plans,
        )
        self.look_ups = LookUps(
            stores=self.stores,
            views=None,
            search_limit=5,
            episodes=EpisodeLookUpReads(
                stores=self.stores,
                threshold=0.5,
                limit=6,
                search_page=3,
                history_page=10,
                full_page=20,
                excerpt_chars=500,
            ),
            connections=ConnectionSearch(stores=self.stores, scan=10, page_size=5),
        )
        self.blocks = PersonBlocks(store=self.people, memory=self.memory, stores=self.stores)
        self.matters = Matters(
            running=list,
            stores=self.stores,
            stop=_no_stop,
            held_input_limit=4,
            in_progress_limit=5,
        )
        self.older: OlderSource | None = None

    async def seed(self) -> None:
        await self.memory.add(_FACT)
        await self.memory.add(episode(_EARLIER, text=_TEXT, placement=OWNERS_SCORE))
        await self.people.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Leo", act=_PANEL, score=OWNERS_STAMPS
        )
        await self.people.add_pin(OWNER_PERSON_ID, _FACT.id, act=_PANEL, score=OWNERS_STAMPS)
        chat = await self.chat.start(score=OWNERS_STAMPS)
        earlier = await self.chat.append_message(
            chat.id,
            NewMessage(
                author=MessageAuthor.ASSISTANT,
                text=_TEXT,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
        )
        latest = await self.chat.append_message(
            chat.id,
            NewMessage(
                author=MessageAuthor.ASSISTANT,
                text="Booked.",
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
        )
        assert earlier.position is not None
        assert latest.position is not None
        self.older = OlderSource(conversation_id=chat.id, before=latest.position)

    async def looked_up(self, sight: Sight) -> dict[str, Any]:
        """Every look-up a work runs, under one round's scope read by ``sight``."""
        with LookUps.scope(
            audience=_BOUNDED, owner_records=True, sight=lambda: sight, older=self.older
        ) as scope:
            searched = await self.look_ups.run(_call(SEARCH_MEMORY, decision="m", query=_QUERY))
            similar = await self.look_ups.similar(_TEXT, limit=5)
            await self.look_ups.run(_call(SEARCH_EPISODES, decision="e", query=_QUERY))
            await self.look_ups.run(_call(READ_EPISODE, decision="r", episode=address(_EARLIER)))
            await self.look_ups.run(_call(READ_OLDER_HISTORY, decision="o"))
            await self.look_ups.run(_call(SEARCH_CONNECTIONS, decision="c", query="Riverside"))
        found = scope.found
        episodes, read = found["e"], found["r"]
        older, connections = found["o"], found["c"]
        assert isinstance(episodes, EpisodesFound)
        assert isinstance(read, EpisodeRead)
        assert isinstance(older, OlderHistory)
        assert isinstance(connections, ConnectionsFound)
        assert similar is not None
        return {
            "memories": list(searched_ids(getattr(searched, "output", None))),
            "similar": [one.id for one in similar],
            "episodes": [one.record.id for one in episodes.episodes],
            "read": read.record is not None,
            "older": [one.text for one in older.items],
            "connections": len(connections.connections),
        }


async def _seeded(mode: SightMode) -> _World:
    world = _World(mode)
    await world.seed()
    return world


def _sight(state: ActivationState) -> Sight:
    sight = state.sight
    assert sight is not None
    return sight


#: What the owner's work finds today, and what every work finds in the counting build.
_AS_TODAY: Final = {
    "memories": [_FACT.id],
    "similar": [_FACT.id],
    "episodes": [address(_EARLIER)],
    "read": True,
    "older": [_TEXT],
    "connections": 1,
}

_NOTHING: Final = {
    "memories": [],
    "similar": [],
    "episodes": [],
    "read": False,
    "older": [],
    "connections": 0,
}


# --- the look-ups (ADR-0383 §7:7; ADR-0387 §4:3, §5:1) -----------------------------------


@pytest.mark.parametrize("sender", [_OWNER, _OWNER_WEAK], ids=["normal", "weak"])
async def test_the_owners_work_looks_up_as_today(sender: InputSender) -> None:
    world = await _seeded(SightMode.WITHHOLD)
    assert await world.looked_up(_sight(_admitted(sender))) == _AS_TODAY


async def test_an_unidentified_senders_work_looks_up_nothing_of_the_owners() -> None:
    """§6's second row: its chat's older messages, the owner's memories, episodes and
    conversations are each one the store does not hold (§7:9, §8:2)."""
    world = await _seeded(SightMode.WITHHOLD)
    assert await world.looked_up(_sight(_admitted(_UNIDENTIFIED))) == _NOTHING


async def test_a_join_that_narrows_the_sight_narrows_the_next_look_up() -> None:
    """§6:6: the scope reads the sight at each read, so a join mid-round narrows it."""
    world = await _seeded(SightMode.WITHHOLD)
    state = _admitted(_OWNER)
    with LookUps.scope(audience=_BOUNDED, owner_records=True, sight=lambda: _sight(state)):
        before = await world.look_ups.similar(_TEXT, limit=5)
        state.take_inputs((_joining(),), merged=("act-other",))
        after = await world.look_ups.similar(_TEXT, limit=5)
    assert before is not None
    assert [one.id for one in before] == [_FACT.id]
    assert after == ()


def _joining() -> Any:
    from test_pass_sight import _joining as joining  # noqa: PLC0415 — one helper

    return joining(_UNIDENTIFIED)


# --- the person block and the person model (§7:5, §7:7) ----------------------------------


@pytest.mark.parametrize("sender", [_OWNER, _OWNER_WEAK], ids=["normal", "weak"])
async def test_the_owners_work_is_given_its_block_and_writes_as_today(
    sender: InputSender,
) -> None:
    world = await _seeded(SightMode.WITHHOLD)
    sight = _sight(_admitted(sender))
    block = await world.blocks.assemble(OWNER_PERSON_ID, supply=_BOUNDED, sight=sight)
    assert block is not None
    assert block.profile.value(ProfileField.NAME) == "Leo"
    assert [one.id for one in block.pinned] == [_FACT.id]
    assert await world.blocks.still_held(block, sight=sight) == block
    written = await world.blocks.people(sight).set_field(
        OWNER_PERSON_ID, ProfileField.ADDRESS, "Robin", act=_PANEL, score=OWNERS_STAMPS
    )
    assert written.kind is PersonModelWriteKind.WRITTEN
    unpinned = await world.blocks.unpin(OWNER_PERSON_ID, _FACT.id, sight=sight)
    assert (unpinned.showing, unpinned.removed) == (1, 1)
    pinned = await world.blocks.pin(
        OWNER_PERSON_ID, _FACT.id, act=_PANEL, sight=sight, score=OWNERS_STAMPS
    )
    assert pinned.write is not None
    assert pinned.write.kind is PersonModelWriteKind.WRITTEN


async def _nothing_written() -> _World:
    """A hub holding no person record and no memory: what a sight that sees none is."""
    world = _World(SightMode.WITHHOLD)
    await world.people.clear()
    return world


async def test_an_unidentified_senders_person_block_is_a_hub_with_no_person_records() -> None:
    """Its work is no person's (ADR-0368 §9:5), so none is assembled; asked for the
    owner's under its sight, the assembly gives what a hub with no person record gives,
    and so does the name of whose place it is (ADR-0375 §6:3)."""
    world = await _seeded(SightMode.WITHHOLD)
    state = _admitted(_UNIDENTIFIED)
    sight = _sight(state)
    empty = await _nothing_written()
    owners = _sight(_admitted(_OWNER))
    assert await world.blocks.assemble(OWNER_PERSON_ID, supply=_BOUNDED, sight=sight) is None
    assert await empty.blocks.assemble(OWNER_PERSON_ID, supply=_BOUNDED, sight=owners) is None
    named = await place_name(world.blocks, state.work_facts, sight=sight, stage="planning")
    unnamed = await place_name(empty.blocks, state.work_facts, sight=owners, stage="planning")
    assert named is None
    assert named == unnamed
    # The owner's own work, at the same place, is told the name as today.
    assert await place_name(world.blocks, state.work_facts, sight=owners, stage="planning") == "Leo"


async def test_an_unidentified_senders_person_model_calls_answer_as_for_none_written() -> None:
    """§7:5, §8:2: each write names a person, or a memory, the bound store does not hold,
    and is answered exactly as in a hub where none was ever written."""
    world = await _seeded(SightMode.WITHHOLD)
    sight = _sight(_admitted(_UNIDENTIFIED))
    empty = await _nothing_written()
    owners = _sight(_admitted(_OWNER))

    async def calls(blocks: PersonBlocks, at: Sight) -> tuple[object, ...]:
        written = await blocks.people(at).set_field(
            OWNER_PERSON_ID, ProfileField.ADDRESS, "Robin", act=_PANEL, score=OWNERS_STAMPS
        )
        pinned = await blocks.pin(
            OWNER_PERSON_ID, _FACT.id, act=_PANEL, sight=at, score=OWNERS_STAMPS
        )
        unpinned = await blocks.unpin(OWNER_PERSON_ID, _FACT.id, sight=at)
        ends = await blocks.current_ends([_FACT.id], sight=at)
        return written.kind, written.refusal, pinned, unpinned, ends

    told = await calls(world.blocks, sight)
    assert told == await calls(empty.blocks, owners)
    assert told[:3] == (
        PersonModelWriteKind.REFUSED,
        PersonModelRefusal.UNKNOWN_PERSON,
        Pinned(refused=PinRefusal.NOT_CURRENT),
    )
    # Nothing of the owner's changed: their name, and their pin, stand.
    model = await world.people.read(OWNER_PERSON_ID)
    assert model is not None
    assert model.profile.value(ProfileField.ADDRESS) is None
    assert [one.memory_id for one in model.standing_pins] == [_FACT.id]


async def test_the_owners_panel_still_reads_unbound() -> None:
    """A call naming no sight is the owner's own act (milestone 22's B10), as today."""
    world = await _seeded(SightMode.WITHHOLD)
    ends = await world.blocks.current_ends([_FACT.id])
    assert [one.id for one in ends.values()] == [_FACT.id]


# --- the peer view and the stop record (§3:3, §7:7, §7:11) -------------------------------


@pytest.mark.parametrize("sender", [_OWNER, _OWNER_WEAK], ids=["normal", "weak"])
async def test_the_owners_work_is_shown_the_owners_other_work(sender: InputSender) -> None:
    world = await _seeded(SightMode.WITHHOLD)
    sight = _sight(_admitted(sender))
    assert await world.matters.peer(_EARLIER, owner_records=True, sight=sight) is not None


async def test_an_unidentified_senders_peer_view_shows_nothing_of_the_owners_work() -> None:
    """An episode its sight does not see is one with no episode: no view (§8:2)."""
    world = await _seeded(SightMode.WITHHOLD)
    sight = _sight(_admitted(_UNIDENTIFIED))
    assert await world.matters.peer(_EARLIER, owner_records=True, sight=sight) is None


@pytest.mark.parametrize("sender", [_OWNER, _UNIDENTIFIED], ids=["owner", "unidentified"])
async def test_a_stop_a_work_records_is_written_whatever_its_sight_sees(
    sender: InputSender,
) -> None:
    """A stop record carries no home and no sight holds one (§3:3): the bound store writes
    it as the unbound store does, whichever work it names, and no bound read gives it
    back, while the unbound store and a write's own check still read it (§7:11)."""
    world = await _seeded(SightMode.WITHHOLD)
    sight = _sight(_admitted(sender))
    await world.matters.record_stop(_OTHER, deadline=None, stage="takeover", sight=sight)
    assert await world.plans.stopped_activations([_OTHER]) == (_OTHER,)
    assert await world.plans.bound(sight).stopped_activations([_OTHER]) == ()


# --- the engine's pass (ADR-0420 §6:8) ------------------------------------------------


async def test_the_engines_pass_assembles_the_block_by_its_admitted_works_sight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On a chat turn from the owner's linked device, the block's person-model reads are
    a work's, bound to the owner's sight (ADR-0420 §6:8): the owner's ``person`` bound
    alone. A store built to count withholds all the same and writes no count (§6:10)."""
    from phases_support import chat_turn, phases_harness  # noqa: PLC0415 — one harness
    from test_engine import AT as HARNESS_AT  # noqa: PLC0415

    memory_store = FakeMemoryStore(now=lambda: HARNESS_AT)
    await memory_store.add(_FACT)
    people = FakePersonModelStore()
    sights = _recording(monkeypatch, FakePersonModelStore)
    await people.add_pin(OWNER_PERSON_ID, _FACT.id, act=_PANEL, score=OWNERS_STAMPS)
    blocks = PersonBlocks(store=people, memory=memory_store)
    harness = phases_harness(memory=memory_store, person_blocks=blocks)
    with capture_logs() as logs:
        await chat_turn(harness, "What should I cook tonight?")
    works = [one for one in sights if one.reader is SightReader.WORK]
    assert works
    assert all(by_whom(one) == (SightBound.person(OWNER_PERSON_ID),) for one in works)
    assert not [one for one in logs if one["event"] == "sight_counted"]


def _recording(monkeypatch: pytest.MonkeyPatch, kind: type[Any]) -> list[Sight]:
    """Each sight a store of ``kind`` is bound to from now, in the order bound."""
    sights: list[Sight] = []
    original = kind.bound

    def bound(self: Any, sight: Sight) -> Any:
        sights.append(sight)
        return original(self, sight)

    monkeypatch.setattr(kind, "bound", bound)
    return sights
