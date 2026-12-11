"""ADR-0444 §6:2's named records and their scores, read through the work's sight.

PO-d1's first read (ADR-0451 §2:2), read by nothing: which stored records a call of each
declared tool names, ADR-0444 §6's table row by row; and what each supplies, read through
the stores ``BoundStores`` binds to the work's sight, on the canonical fakes and on the
SQLite stores alike: a record the sight sees supplies its score; one it does not see, or
one never written, supplies nothing (ADR-0420 §4:12); a fault reading one is
``NAMED_UNREAD``, never read as no such record (ADR-0451 §3:2); a held result supplies
nothing (§4:1); and a running work supplies its stored open episode's score, none where
its admission write was not made (§4:2).
"""

from __future__ import annotations

import importlib
import pkgutil
import sqlite3
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import AT, OWNER_ONLY, activation, address, episode
from task_support import CHAT
from test_pass_sight import _OWNER, _UNIDENTIFIED, _admitted

from ai_assistant import orchestration, tools
from ai_assistant.core.errors import MemoryStoreError, PlanningError, StoryStoreError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    CallAudience,
    CallKind,
    DueNow,
    LabelKind,
    LinkAct,
    LinkActHow,
    RecordHome,
    Score,
    SightMode,
    Stamp,
    StoryActor,
    StoryNoteAuthor,
    Sureness,
    TaskSpawn,
    TaskWriteAnswer,
    ToolDefinition,
    Viewers,
    converted_score,
    privacy_of,
)
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.memory.story_store import SqliteStoryStore
from ai_assistant.models.embeddings import HashingEmbedder
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.named_records import (
    FOLLOWS_MERGES,
    NAMED_LABEL_ARGUMENTS,
    NAMED_UNREAD,
    NAMES_NO_STORED_RECORD,
    NamedRecord,
    named_scores,
    records_named,
)
from ai_assistant.orchestration.place_acts import connection_account
from ai_assistant.orchestration.privacy_check import check_privacy
from ai_assistant.orchestration.task_scheduler import SPAWN_CAPABILITY
from ai_assistant.planning.sqlite_store import SqlitePlanStore
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeMemoryStore,
    FakePlanStore,
    FakeStoryStore,
    FakeTraceSink,
)
from ai_assistant.testing.identities import FakeIdentityStore
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.testing.scores import placed_home_stamps, rescored

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.protocols import MemoryStore, PlanStore, StoryStore
    from ai_assistant.core.types import FrozenJson, Sight

_OWNERS: Final = RecordHome.owners()

#: A past work of the owner's, and a running one, by their activations.
_EARLIER: Final = "a-earlier"
_RUNNING: Final = "a-running"
#: A running work whose admission write was never made.
_UNADMITTED: Final = "a-unadmitted"
_TASK: Final = "task:own"
_MEMORY: Final = "fact-trip"
_NEVER: Final = "story:never"

#: Every tool of ADR-0444 §6's table, with a call of it naming its records by the ids
#: planning's check maps their labels to, and the records it names.
_S, _S2, _E, _N, _M, _T, _R = "story:s1", "story:s2", "activation:e1", "7", "m1", "task:t1", "r1"
_TABLE: Final[tuple[tuple[str, dict[str, FrozenJson], tuple[NamedRecord, ...]], ...]] = (
    ("start_matter", {"inside": _S}, (NamedRecord(kind=LabelKind.STORY, id=_S),)),
    ("note_matter", {"matter": _S, "note": "a note"}, (NamedRecord(kind=LabelKind.STORY, id=_S),)),
    ("read_matter", {"matter": _S}, (NamedRecord(kind=LabelKind.STORY, id=_S),)),
    ("tidy_matter", {"matter": _S}, (NamedRecord(kind=LabelKind.STORY, id=_S),)),
    (
        "add_to_matter",
        {"matter": _S, "member_episode": _E},
        (NamedRecord(kind=LabelKind.STORY, id=_S), NamedRecord(kind=LabelKind.EPISODE, id=_E)),
    ),
    (
        "remove_from_matter",
        {"matter": _S, "member_story": _S2},
        (NamedRecord(kind=LabelKind.STORY, id=_S), NamedRecord(kind=LabelKind.STORY, id=_S2)),
    ),
    (
        "merge_matters",
        {"matter": _S, "into": _S2},
        (NamedRecord(kind=LabelKind.STORY, id=_S), NamedRecord(kind=LabelKind.STORY, id=_S2)),
    ),
    (
        "move_to_matter",
        {"matter": _S, "to": _S2, "episodes": [_E], "notes": [_N]},
        (
            NamedRecord(kind=LabelKind.STORY, id=_S),
            NamedRecord(kind=LabelKind.STORY, id=_S2),
            NamedRecord(kind=LabelKind.EPISODE, id=_E),
            NamedRecord(kind=LabelKind.NOTE, id=_N, story=_S),
        ),
    ),
    (
        "split_matter",
        {"matter": _S, "episodes": [_E], "matters": [_S2], "notes": [_N]},
        (
            NamedRecord(kind=LabelKind.STORY, id=_S),
            NamedRecord(kind=LabelKind.EPISODE, id=_E),
            NamedRecord(kind=LabelKind.STORY, id=_S2),
            NamedRecord(kind=LabelKind.NOTE, id=_N, story=_S),
        ),
    ),
    (
        "group_matters",
        {"matters": [_S, _S2], "notes": ["a first note"]},
        (NamedRecord(kind=LabelKind.STORY, id=_S), NamedRecord(kind=LabelKind.STORY, id=_S2)),
    ),
    ("pin_memory", {"memory": _M}, (NamedRecord(kind=LabelKind.MEMORY, id=_M),)),
    ("unpin_memory", {"memory": _M}, (NamedRecord(kind=LabelKind.MEMORY, id=_M),)),
    ("read_episode", {"episode": _E}, (NamedRecord(kind=LabelKind.EPISODE, id=_E),)),
    ("stop_work", {"work": _E}, (NamedRecord(kind=LabelKind.EPISODE, id=_E),)),
    (
        "answer_offer",
        {"offer": _E, "take": True},
        (NamedRecord(kind=LabelKind.EPISODE, id=_E),),
    ),
    ("cancel_task", {"task": _T}, (NamedRecord(kind=LabelKind.SCHEDULED_TASK, id=_T),)),
    (
        "spawn_task",
        {"after": [_T], "replaces": "task:t2", "places": ["telegram:line"]},
        (
            NamedRecord(kind=LabelKind.SCHEDULED_TASK, id=_T),
            NamedRecord(kind=LabelKind.SCHEDULED_TASK, id="task:t2"),
        ),
    ),
    ("reread_result", {"result": _R}, (NamedRecord(kind=LabelKind.RESULT, id=_R),)),
)


#: The capabilities of the story tools, whose code follows a named story through its
#: merges; ``read_matter`` is not one.
_STORY_TOOLS: Final = frozenset(
    {
        "start_matter",
        "note_matter",
        "tidy_matter",
        "add_to_matter",
        "remove_from_matter",
        "merge_matters",
        "move_to_matter",
        "split_matter",
        "group_matters",
    }
)


def _as_the_tool_reads(capability: str, named: tuple[NamedRecord, ...]) -> tuple[NamedRecord, ...]:
    """``named`` with each story a story tool names followed through its merges."""
    if capability not in _STORY_TOOLS:
        return named
    return tuple(
        replace(one, follows_merges=True) if one.kind is LabelKind.STORY else one for one in named
    )


# --- which records a call names (ADR-0444 §6's table) --------------------------------


@pytest.mark.parametrize(
    ("capability", "parameters", "named"), _TABLE, ids=[row[0] for row in _TABLE]
)
def test_each_row_of_the_table_names_its_records(
    capability: str, parameters: dict[str, FrozenJson], named: tuple[NamedRecord, ...]
) -> None:
    """ADR-0444 §6's table: each tool's call names the records its label arguments name,
    a split argument read where its id was written and a note on the story it leaves; a
    story a story tool names is followed through its merges, ``read_matter``'s is not."""
    assert records_named(capability, parameters) == _as_the_tool_reads(capability, named)


def test_remember_facts_records_are_named_though_it_is_not_offered() -> None:
    """ADR-0416 §6:1 withholds it only "while the observer does not run": were it offered
    again, its episodes, results and memory would be named, not silently nothing."""
    named = records_named(
        "remember_fact",
        {
            "rests_on_stimuli": [_E],
            "rests_on_responses": ["activation:e2"],
            "rests_on_results": [_R],
            "memory": _M,
            "fact": "The trip is in June.",
        },
    )
    assert named == (
        NamedRecord(kind=LabelKind.EPISODE, id=_E),
        NamedRecord(kind=LabelKind.EPISODE, id="activation:e2"),
        NamedRecord(kind=LabelKind.RESULT, id=_R),
        NamedRecord(kind=LabelKind.MEMORY, id=_M),
    )


def test_the_tools_that_name_records_are_the_tables() -> None:
    """Every declared tool whose call names a stored record is a row of the table, with
    ``remember_fact``, and no other: a place (``spawn_task``'s ``places``,
    ``send_email``'s ``from``) is no stored record."""
    assert set(NAMED_LABEL_ARGUMENTS) == {row[0] for row in _TABLE} | {"remember_fact"}
    assert FOLLOWS_MERGES == _STORY_TOOLS


def _declarations() -> dict[str, ToolDefinition]:
    """Every tool declared at a module's top level in ``orchestration`` and ``tools``, by
    capability: what the running hub registers is drawn from them."""
    found: dict[str, ToolDefinition] = {}
    for package in (orchestration, tools):
        for module in pkgutil.walk_packages(package.__path__, f"{package.__name__}."):
            for value in vars(importlib.import_module(module.name)).values():
                held = value if isinstance(value, tuple) else (value,)
                for one in held:
                    if isinstance(one, ToolDefinition):
                        found[str(one.capability)] = one
    return found


def test_every_declared_tool_is_placed_so_none_silently_names_nothing() -> None:
    """A closed world: each declaration's capability names its records by the map, names
    none by the explicit set, or is ``request_approval``, which names its nested call's;
    a tool declared later and placed in neither fails here."""
    declared = _declarations()
    placed = {*NAMED_LABEL_ARGUMENTS, *NAMES_NO_STORED_RECORD, "request_approval"}
    assert {"send_email", "search_web", "pin_memory", "request_approval"} <= set(declared)
    assert set(declared) <= placed, set(declared) - placed
    assert not set(NAMED_LABEL_ARGUMENTS) & NAMES_NO_STORED_RECORD
    assert set(declared) >= NAMES_NO_STORED_RECORD


def test_a_capability_placed_in_neither_cannot_be_read() -> None:
    with pytest.raises(ValueError, match="no map places"):
        records_named("a_tool_added_later", {"memory": _M})


@pytest.mark.parametrize(
    "capability",
    [
        "send_text",
        "send_email",
        "search_web",
        "read_forecast",
        "booking_availability",
        "book_stay",
        "report_current_time",
        "search_memories",
        "search_episodes",
        "read_origin_history",
        "search_connections",
        "list_tasks",
        "set_profile_field",
    ],
)
def test_every_other_tool_names_no_record(capability: str) -> None:
    """ADR-0444 §6's note: their words are text, not labels, or they name no record."""
    assert records_named(capability, {"memory": _M, "from": "user", "via": "L1"}) == ()


def test_an_argument_left_out_names_nothing_and_a_record_named_twice_is_named_once() -> None:
    named = records_named("move_to_matter", {"matter": _S, "to": _S, "episodes": [_E, _E]})
    assert named == (
        NamedRecord(kind=LabelKind.STORY, id=_S, follows_merges=True),
        NamedRecord(kind=LabelKind.EPISODE, id=_E),
    )


@pytest.mark.parametrize(
    "parameters",
    [{"memory": 3}, {"memory": ""}, {"memory": ["m1", None]}],
    ids=["a number", "a blank", "a list holding no id"],
)
def test_an_argument_naming_its_records_by_no_id_cannot_be_read(
    parameters: dict[str, FrozenJson],
) -> None:
    with pytest.raises(ValueError, match="by no id"):
        records_named("pin_memory", parameters)


def test_an_id_shaped_like_a_label_is_read_as_an_id() -> None:
    """Planning's check replaces every label with an id, or refuses the call, before the
    check, and a stored id may be any non-blank text: the spelling is never read."""
    assert records_named("pin_memory", {"memory": "M3"}) == (
        NamedRecord(kind=LabelKind.MEMORY, id="M3"),
    )
    assert records_named("read_episode", {"episode": "E2"}) == (
        NamedRecord(kind=LabelKind.EPISODE, id="E2"),
    )


# --- a request's nested call (ADR-0444 §8:2) -----------------------------------------


def test_a_request_names_what_the_call_it_asks_about_names() -> None:
    """ADR-0444 §8:2: the nested call's named records, read from ``call``, which holds
    ``{"tool": <capability>, "arguments": {...}}`` (``approvals.nested_call``)."""
    asked: dict[str, FrozenJson] = {
        "call": {"tool": "note_matter", "arguments": {"matter": _S, "note": "Pack."}},
        "why": "to note it",
    }
    assert records_named("request_approval", asked) == (
        NamedRecord(kind=LabelKind.STORY, id=_S, follows_merges=True),
    )
    searched: dict[str, FrozenJson] = {
        "call": {"tool": "search_web", "arguments": {"query": "weather"}}
    }
    assert records_named("request_approval", searched) == ()


@pytest.mark.parametrize(
    "asked",
    [
        {},
        {"call": "pin_memory"},
        {"call": {"tool": "pin_memory"}},
        {"call": {"tool": "", "arguments": {}}},
        {"call": {"tool": "request_approval", "arguments": {"call": {}}}},
        {"call": {"tool": "a_tool_added_later", "arguments": {}}},
    ],
    ids=["no call", "not an object", "no arguments", "no tool", "a request", "unplaced"],
)
def test_a_nested_call_that_cannot_be_read_is_unread(asked: dict[str, FrozenJson]) -> None:
    with pytest.raises(ValueError, match="cannot be read"):
        records_named("request_approval", asked)


def test_a_note_is_named_on_the_story_the_call_names_it_on() -> None:
    with pytest.raises(ValueError, match="no story"):
        records_named("move_to_matter", {"notes": [_N]})
    with pytest.raises(ValueError, match="on the story"):
        NamedRecord(kind=LabelKind.STORY, id=_S, story=_S2)
    with pytest.raises(ValueError, match="only a story"):
        NamedRecord(kind=LabelKind.MEMORY, id=_M, follows_merges=True)


# --- the world: each store, fake or SQLite, built to withhold ------------------------


def _effect(name: str) -> ActivationEffect:
    return ActivationEffect(
        id=f"effect:{name}",
        activation_id=f"act-{name}",
        round=f"round:{name}",
        capability=SPAWN_CAPABILITY,
        values_digest="0" * 64,
        decision_id=f"decision:{name}",
        claimed_at=AT - timedelta(minutes=5),
        score=placed_home_stamps(_OWNERS, OWNERS_SCORE),
    )


class _World:
    """The memory, story and plan stores behind one holder, seeded with the owner's
    records: a memory, a past and a running work's episodes, a story with a note, and a
    task, each scored at a privacy of the owner alone, so a stranger's sight sees none of
    them by its home on ``main`` or by its stamps on the sight by stamps."""

    def __init__(self, memory_store: MemoryStore, stories: StoryStore, plans: PlanStore) -> None:
        self.memory = memory_store
        self.stories = stories
        self.plans = plans
        self.stores = BoundStores(memory=memory_store, stories=stories, plans=plans)
        self.story = ""
        self.note = ""
        self.scores: dict[str, Score] = {}

    async def seed(self) -> None:
        fact = rescored(
            memory(_MEMORY, "Plan the camping trip.", said_support(when=AT, added_at=AT)),
            placement=OWNER_ONLY,
        )
        earlier = episode(_EARLIER, placement=OWNER_ONLY)
        for one in (fact, earlier, episode(_RUNNING, open_=True)):
            await self.memory.add(one)
            self.scores[one.id] = one.score
        story_score = placed_home_stamps(_OWNERS, OWNERS_SCORE)
        made = await self.stories.create(
            [activation(_EARLIER)], actor=StoryActor.OWNER, score=story_score
        )
        assert made.story_id is not None
        self.story = str(made.story_id)
        self.scores[self.story] = story_score
        note_score = converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE)
        noted = await self.stories.append_note(
            self.story, "Bring the tent.", author=StoryNoteAuthor.OWNER, score=note_score
        )
        assert noted.note is not None
        self.note = str(noted.note.note_id)
        self.scores[self.note] = noted.note.score
        task_score = converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE)
        written = await self.plans.write_scheduled_task(
            TaskSpawn(
                id=_TASK,
                requesters=(OWNER_PERSON_ID,),
                setting_connection=None,
                when=DueNow(),
                places=(),
                instruction="check the listings",
                set_in=CHAT,
                set_at=AT,
                score=task_score,
            ),
            _effect("spawn"),
            match=None,
            replace_any=True,
            chain_limit=10,
            pending_limit=50,
        )
        assert written.answer is TaskWriteAnswer.WRITTEN, written
        (task,) = await self.plans.scheduled_tasks([_TASK])
        self.scores[_TASK] = task.score
        for record, score in self.scores.items():
            assert privacy_of(score) == Viewers.named((OWNER_PERSON_ID,)), record


def _fakes() -> _World:
    mode = SightMode.WITHHOLD
    return _World(
        FakeMemoryStore(now=lambda: AT, sight_mode=mode),
        FakeStoryStore(now=lambda: AT, sight_mode=mode),
        FakePlanStore(now=lambda: AT, sight_mode=mode),
    )


def _sqlite() -> _World:
    mode = SightMode.WITHHOLD
    return _World(
        SqliteMemoryStore(
            path=":memory:",
            embedder=HashingEmbedder(dimensions=64),
            traces_sink=FakeTraceSink(),
            now=lambda: AT,
            sight_mode=mode,
        ),
        SqliteStoryStore(path=":memory:", now=lambda: AT, sight_mode=mode),
        SqlitePlanStore(path=":memory:", now=lambda: AT, sight_mode=mode),
    )


_BACKENDS: Final = pytest.mark.parametrize("build", [_fakes, _sqlite], ids=["fake", "sqlite"])


async def _seeded(build: Any) -> _World:
    world: _World = build()
    await world.seed()
    return world


def _sight(*senders: Any) -> Sight:
    sight = _admitted(*senders).sight
    assert sight is not None
    return sight


_OWNERS_SIGHT: Final = _OWNER
_A_STRANGERS_SIGHT: Final = _UNIDENTIFIED


def _calls(world: _World) -> dict[str, tuple[str, dict[str, FrozenJson], str]]:
    """One call per store and kind of record, with the record whose score it supplies."""
    return {
        "a memory": ("pin_memory", {"memory": _MEMORY}, _MEMORY),
        "an episode": ("read_episode", {"episode": address(_EARLIER)}, address(_EARLIER)),
        "a story": ("read_matter", {"matter": world.story}, world.story),
        "a note": (
            "move_to_matter",
            {"matter": world.story, "notes": [world.note]},
            world.note,
        ),
        "a task": ("cancel_task", {"task": _TASK}, _TASK),
    }


_KINDS: Final = pytest.mark.parametrize(
    "named", ["a memory", "an episode", "a story", "a note", "a task"]
)


async def _supplied(
    world: _World, capability: str, parameters: Mapping[str, FrozenJson], sight: Sight
) -> object:
    found = await named_scores(capability, parameters, stores=world.stores, sight=sight)
    if found is NAMED_UNREAD:
        return found
    assert isinstance(found, tuple)
    return {one.stands_as or one.record.id: one.score for one in found}


# --- what each supplies, per store (ADR-0420 §4:2, §4:12; ADR-0451 §3:2) --------------


@_BACKENDS
@_KINDS
async def test_a_record_the_sight_sees_supplies_its_score(build: Any, named: str) -> None:
    world = await _seeded(build)
    capability, parameters, record = _calls(world)[named]

    supplied = await _supplied(world, capability, parameters, _sight(_OWNERS_SIGHT))

    expected = {record: world.scores[record]}
    if named == "a note":
        expected[world.story] = world.scores[world.story]
    assert supplied == expected


@_BACKENDS
@_KINDS
async def test_a_record_the_sight_does_not_see_supplies_nothing(build: Any, named: str) -> None:
    """ADR-0420 §4:12: answered as for no such record, none of its score read."""
    world = await _seeded(build)
    capability, parameters, _ = _calls(world)[named]

    supplied = await _supplied(world, capability, parameters, _sight(_A_STRANGERS_SIGHT))

    assert supplied == {}


@_BACKENDS
async def test_a_record_never_written_supplies_nothing(build: Any) -> None:
    world = await _seeded(build)
    sight = _sight(_OWNERS_SIGHT)
    for capability, parameters in (
        ("pin_memory", {"memory": "m-never"}),
        ("read_episode", {"episode": address("a-never")}),
        ("read_matter", {"matter": _NEVER}),
        ("move_to_matter", {"matter": world.story, "notes": ["999"]}),
        ("cancel_task", {"task": "task:never"}),
    ):
        supplied = await _supplied(world, capability, parameters, sight)
        assert supplied in ({}, {world.story: world.scores[world.story]}), capability


@_BACKENDS
async def test_a_seen_record_whose_id_is_shaped_like_a_label_supplies_its_score(
    build: Any,
) -> None:
    """The adversarial review's regression: planning maps the label it showed, ``M1``, to
    the memory whose id is ``M3``, and that memory's score is supplied (ADR-0444 §6:2)."""
    world = await _seeded(build)
    shaped = rescored(
        memory("M3", "The tent is in the loft.", said_support(when=AT, added_at=AT)),
        placement=OWNER_ONLY,
    )
    await world.memory.add(shaped)

    supplied = await _supplied(world, "pin_memory", {"memory": "M3"}, _sight(_OWNERS_SIGHT))

    assert supplied == {"M3": shaped.score}


@_BACKENDS
async def test_a_label_planning_did_not_map_names_no_record_and_supplies_nothing(
    build: Any,
) -> None:
    """ADR-0420 §4:12: read as an id, a label left unmapped names no record any store
    holds, and is answered as a label that names nothing is: nothing supplied."""
    world = await _seeded(build)
    sight = _sight(_OWNERS_SIGHT)
    for capability, parameters in (
        ("pin_memory", {"memory": "M1"}),
        ("read_episode", {"episode": "E1"}),
        ("read_matter", {"matter": "S1"}),
        ("cancel_task", {"task": "T1"}),
    ):
        assert await _supplied(world, capability, parameters, sight) == {}, capability


#: Each store's read a named record's score goes through, with the error its backing
#: failing raises.
_READS: Final = (
    ("memory", "get", MemoryStoreError),
    ("stories", "header", StoryStoreError),
    ("stories", "notes", StoryStoreError),
    ("plans", "scheduled_tasks", PlanningError),
)


def _break(
    world: _World,
    monkeypatch: pytest.MonkeyPatch,
    reads: tuple[tuple[str, str, type[Exception]], ...] = _READS,
) -> None:
    """Make each read of ``reads`` fail, every one by default, as its backing failing
    makes the store raise its own error; the seeded records stay as they were."""
    for store, member, error in reads:

        async def down(*_: object, __error: type[Exception] = error, **___: object) -> object:
            msg = "the backing is down"
            raise __error(msg)

        monkeypatch.setattr(type(getattr(world, store)), member, down)


@_BACKENDS
@_KINDS
async def test_a_fault_reading_a_record_is_unread_never_no_such_record(
    build: Any, named: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0451 §3:2: the fault is a distinct answer, never read as no such record."""
    world = await _seeded(build)
    capability, parameters, _ = _calls(world)[named]
    _break(world, monkeypatch)

    found = await named_scores(
        capability, parameters, stores=world.stores, sight=_sight(_OWNERS_SIGHT)
    )

    assert found is NAMED_UNREAD
    assert not isinstance(found, tuple)


@_BACKENDS
async def test_a_note_page_that_cannot_be_read_is_unread(
    build: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The story's header reads, its notes do not: the note's narrower score is never
    dropped as if the note were not there (ADR-0451 §3:2)."""
    world = await _seeded(build)
    _break(world, monkeypatch, (("stories", "notes", StoryStoreError),))

    found = await named_scores(
        "move_to_matter",
        {"matter": world.story, "notes": [world.note]},
        stores=world.stores,
        sight=_sight(_OWNERS_SIGHT),
    )

    assert found is NAMED_UNREAD


@_BACKENDS
async def test_a_later_note_page_that_cannot_be_read_is_unread(
    build: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first page of the story's notes reads and does not hold the note named; the
    next page fails: unread, never the first page's answer of no such note."""
    world = await _seeded(build)
    later = await world.stories.append_note(
        world.story,
        "Bring the stove.",
        author=StoryNoteAuthor.OWNER,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    assert later.note is not None
    held = type(world.stories)
    read = held.notes
    pages: list[object] = []

    async def first_page_then_down(self: Any, story_id: str, **kwargs: Any) -> Any:
        if pages:
            msg = "the backing is down"
            raise StoryStoreError(msg)
        page = await read(self, story_id, **kwargs)
        pages.append(page)
        assert page is not None
        return page.model_copy(update={"notes": page.notes[:1], "next_cursor": 1})

    monkeypatch.setattr(held, "notes", first_page_then_down)

    found = await named_scores(
        "move_to_matter",
        {"matter": world.story, "notes": [str(later.note.note_id)]},
        stores=world.stores,
        sight=_sight(_OWNERS_SIGHT),
    )

    assert len(pages) == 1
    assert found is NAMED_UNREAD


async def test_a_store_not_wired_cannot_read_what_a_call_names() -> None:
    """A holder with no story or plan store cannot read a story or a task: unread."""
    memory_only = BoundStores(memory=FakeMemoryStore())
    sight = _sight(_OWNERS_SIGHT)
    for capability, parameters in (
        ("read_matter", {"matter": _S}),
        ("cancel_task", {"task": _T}),
    ):
        found = await named_scores(capability, parameters, stores=memory_only, sight=sight)
        assert found is NAMED_UNREAD, capability


async def test_an_argument_naming_no_id_is_unread() -> None:
    found = await named_scores(
        "pin_memory", {"memory": 3}, stores=_fakes().stores, sight=_sight(_OWNERS_SIGHT)
    )
    assert found is NAMED_UNREAD


async def test_a_driver_error_no_store_wrapped_is_unread(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every fault fails closed: the SQLite memory store's read raises its driver's error
    unwrapped, and it is answered unread all the same, never raised to the caller."""
    world = await _seeded(_sqlite)

    def locked(*_: object, **__: object) -> object:
        msg = "database is locked"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(SqliteMemoryStore, "_get_sync", locked)

    found = await named_scores(
        "pin_memory", {"memory": _MEMORY}, stores=world.stores, sight=_sight(_OWNERS_SIGHT)
    )

    assert found is NAMED_UNREAD


async def test_a_request_reads_the_records_its_nested_call_names() -> None:
    """ADR-0444 §8:2: a card's surfaces take the nested call's named records; one that
    cannot be read is unread."""
    world = await _seeded(_fakes)
    sight = _sight(_OWNERS_SIGHT)
    asked: dict[str, FrozenJson] = {
        "call": {"tool": "pin_memory", "arguments": {"memory": _MEMORY}}
    }

    supplied = await _supplied(world, "request_approval", asked, sight)
    unread = await named_scores(
        "request_approval", {"call": "pin_memory"}, stores=world.stores, sight=sight
    )

    assert supplied == {_MEMORY: world.scores[_MEMORY]}
    assert unread is NAMED_UNREAD


async def test_a_call_naming_no_record_reads_no_store(monkeypatch: pytest.MonkeyPatch) -> None:
    world = await _seeded(_fakes)
    _break(world, monkeypatch)
    found = await named_scores(
        "search_web", {"query": "weather"}, stores=world.stores, sight=_sight(_OWNERS_SIGHT)
    )
    assert found == ()


# --- a held result, and a running work (ADR-0451 §4:1, §4:2) -------------------------


async def test_a_held_result_supplies_no_score_and_reads_no_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0451 §4:1: a held result is never saved, so it is no stored record."""
    world = await _seeded(_fakes)
    _break(world, monkeypatch)
    found = await named_scores(
        "reread_result", {"result": _R}, stores=world.stores, sight=_sight(_OWNERS_SIGHT)
    )
    assert found == ()


@_BACKENDS
async def test_a_running_work_supplies_its_stored_open_episodes_score(build: Any) -> None:
    """ADR-0451 §4:2: its episode is written open by its admission, and read as any named
    record's is, through the work's sight."""
    world = await _seeded(build)
    sight = _sight(_OWNERS_SIGHT)
    for capability, argument in (("stop_work", "work"), ("answer_offer", "offer")):
        supplied = await _supplied(world, capability, {argument: address(_RUNNING)}, sight)
        assert supplied == {address(_RUNNING): world.scores[address(_RUNNING)]}, capability


@_BACKENDS
async def test_a_running_work_whose_admission_write_was_not_made_supplies_none(
    build: Any,
) -> None:
    world = await _seeded(build)
    supplied = await _supplied(
        world, "stop_work", {"work": address(_UNADMITTED)}, _sight(_OWNERS_SIGHT)
    )
    assert supplied == {}


@_BACKENDS
async def test_a_running_works_episode_the_sight_does_not_see_supplies_none(build: Any) -> None:
    world = await _seeded(build)
    supplied = await _supplied(
        world, "stop_work", {"work": address(_RUNNING)}, _sight(_A_STRANGERS_SIGHT)
    )
    assert supplied == {}


# --- a story or a note on a story merged since it was shown -------------------------


async def _merged_into_the_owners(world: _World) -> str:
    """Merge a story whose privacy is anyone into one whose privacy is the owner alone,
    and answer the anyone story's id."""
    anyone = Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
    )
    wide = await world.stories.create([activation("a-wide")], actor=StoryActor.OWNER, score=anyone)
    assert wide.story_id is not None
    merged = await world.stories.merge(str(wide.story_id), world.story, actor=StoryActor.OWNER)
    assert merged.refusal is None, merged
    return str(wide.story_id)


@_BACKENDS
async def test_a_story_tool_supplies_the_named_story_and_the_one_it_stands_as_now(
    build: Any,
) -> None:
    """ADR-0420 §4:2: each record as its tool's code reads it and as it stands when the
    call is checked. A story tool acts on the story the named one was merged into, so both
    scores are supplied, and together they are never wider than either: a story at anyone
    merged into one at the owner alone compares the owner alone."""
    world = await _seeded(build)
    wide = await _merged_into_the_owners(world)
    now = await world.stories.header(world.story)
    assert now is not None

    found = await named_scores(
        "note_matter",
        {"matter": wide, "note": "Pack."},
        stores=world.stores,
        sight=_sight(_OWNERS_SIGHT),
    )

    assert isinstance(found, tuple)
    assert [(one.record.id, one.stands_as) for one in found] == [
        (wide, None),
        (wide, world.story),
    ]
    assert found[0].score.stamps[0].viewers == Viewers.anyone()
    assert found[1].score == now.score
    together = check_privacy(
        CallKind(capability="note_matter", name="any"),
        CallAudience(stated_audience=Viewers.no_one(), provider=None, target_audience=None),
        Score.of(
            Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
        ),
        named=(one.score for one in found),
        under_a_ticket=False,
    )
    assert together.privacy == Viewers.named((OWNER_PERSON_ID,))


@_BACKENDS
async def test_read_matter_reads_the_story_as_named(build: Any) -> None:
    """``read_matter`` shows a merged story's header alone (``stories.summary``): its story
    supplies its own score, not followed."""
    world = await _seeded(build)
    wide = await _merged_into_the_owners(world)

    found = await named_scores(
        "read_matter", {"matter": wide}, stores=world.stores, sight=_sight(_OWNERS_SIGHT)
    )

    assert isinstance(found, tuple)
    assert [(one.record.id, one.stands_as) for one in found] == [(wide, None)]


async def test_a_note_is_read_on_the_story_its_story_was_merged_into() -> None:
    """A merge moves every note of the absorbed story into the target: the note is read
    where the move's own check reads it, through the story's merges."""
    world = await _seeded(_fakes)
    target = await world.stories.create(
        [activation(_RUNNING)],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(_OWNERS, OWNERS_SCORE),
    )
    assert target.story_id is not None
    merged = await world.stories.merge(world.story, str(target.story_id), actor=StoryActor.OWNER)
    assert merged.refusal is None, merged

    supplied = await _supplied(
        world,
        "move_to_matter",
        {"matter": world.story, "notes": [world.note]},
        _sight(_OWNERS_SIGHT),
    )

    assert isinstance(supplied, dict)
    assert supplied[world.note] == world.scores[world.note]
    assert str(target.story_id) in supplied


# --- a score that names entities: the common providers' group has members and the
# --- line's carrier is linked (ADR-0451 §12)


async def test_a_score_naming_entities_is_supplied_whole() -> None:
    """On a fixture whose common providers' group has members and whose line's carrier is
    linked, a record whose score names those entities supplies that score whole, entities
    included, not a person-only reach of it. The read takes no identity store, so the
    fixture changes nothing on its path: what it pins is that the score is the record's own."""
    identities = FakeIdentityStore()
    act = LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID)
    search = await identities.create_entity(by=OWNER_PERSON_ID)
    carrier = await identities.create_entity(by=OWNER_PERSON_ID)
    assert search.record_id is not None
    assert carrier.record_id is not None
    await identities.link(search.record_id, connection_account("account:search"), act=act)
    await identities.link(carrier.record_id, connection_account("telegram:line"), act=act)
    await identities.set_group_members(
        COMMON_PROVIDERS_GROUP_ID, (search.record_id, carrier.record_id), by=OWNER_PERSON_ID
    )
    group = await identities.group(COMMON_PROVIDERS_GROUP_ID)
    assert group is not None
    with_providers = Viewers.named((OWNER_PERSON_ID, *group.members))
    world = await _seeded(_fakes)
    placed = Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=with_providers, sureness=Sureness.NORMAL)
    )
    held = memory("fact-line", "The line's plan.", said_support(when=AT, added_at=AT))
    await world.memory.add(held.model_copy(update={"score": placed}))

    found = await named_scores(
        "pin_memory", {"memory": "fact-line"}, stores=world.stores, sight=_sight(_OWNERS_SIGHT)
    )

    assert isinstance(found, tuple)
    assert [one.score for one in found] == [placed]
    assert privacy_of(found[0].score) == with_providers
