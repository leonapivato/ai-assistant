"""ADR-0326 §4:2's test, for ADR-0418 §5:9: the plan store's step from 27 to 28.

At 27 a scheduled task stored who set it as ``person``, ``author``, ``author_person`` and
``setting_level`` (ADR-0368 §6:1); from 28 it stores its ``requesters`` alone, each of the
four derived from them and its instruction's score (§5:5, §5:7). The open rewrites each
task's stored JSON (``_record_requesters`` and ``_requesters_task`` in
``ai_assistant.planning.sqlite_store``): a task its person set has that person, its
``author_person``, as its requesters, and one the assistant set has Unknown; the four
fields go; the promoted ``person`` column is the derived person; every other byte's value
is kept (ADR-0326 §4:4).

**The file the previous release wrote.** ``tests/planning/legacy/plans-before-requesters.db``
was written by the build at ``ef8d6edaa``, this step's base, at its label 27, through its own
``SqlitePlanStore`` and never by hand-built SQL; beside it, ``plans-before-requesters.json`` is
that build's export of it, written by that code too. It holds eight tasks with their spawns'
effect records and a stop record: tasks the owner set at normal, at weak (with the line it was
set on) and at none (as the build recorded a task the owner replaced by command, its
instruction the owner's, lowering nothing); a task the assistant set for the owner, and one
for a person other than the owner; a rule the owner set; and a task the owner set that a task
the assistant set replaced. The head opens a copy (ADR-0326 §4:2): the label moves, every task
is carried as §5:9 says and every other value kept, and each reads back through the store with
what its requesters and instruction's score derive (§5:7; ADR-0439 §7:1, §7:4).

**The synthetic file, extra coverage.** The test also makes a file: it writes three tasks with
this build's own store, then rewrites each task's stored JSON into the shape the previous
release wrote, by hand and out of band, and sets the label back to 27. The three are: a task
the owner set, at normal; one the assistant set for the owner, at none; and one the
assistant set for a person other than the owner, at none, its ``person`` column that
person's. The last is read from 28 on as the owner's: whom a task is for is derived from
its requesters, the person among them, else the owner (§5's derivations).

A task recording no author as ADR-0368 §6:1 wrote one is refused as damage, and the open
rolled back, the label and every row as they were (§4:3, §5:1).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationEffect,
    ChannelIdentity,
    DueAt,
    RecordHome,
    ScheduledTaskAuthor,
    Speaker,
    Sureness,
    TaskSpawn,
    TaskWriteAnswer,
    converted_score,
)
from ai_assistant.planning import SqlitePlanStore
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

pytestmark = pytest.mark.integration

_NOW: Final = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = "27"
# The label the open leaves: 28 is this step's, and ADR-0418 §7:5's step, which changes no
# task, takes the file on to 29, and ADR-0420 §6:12's, the label alone, to 30.
_AFTER: Final = "30"

_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
_GUEST: Final = "person:guest"

#: Each task: the requesters this build writes it with, and the four fields the previous
#: release stored in their place, with its ``person`` column.
_TASKS: Final[dict[str, dict[str, Any]]] = {
    "t-person": {
        "requesters": (OWNER_PERSON_ID,),
        "old": {
            "person": OWNER_PERSON_ID,
            "author": "person",
            "author_person": OWNER_PERSON_ID,
            "setting_level": "normal",
        },
    },
    "t-assistant": {
        "requesters": (UNKNOWN,),
        "old": {
            "person": OWNER_PERSON_ID,
            "author": "assistant",
            "author_person": None,
            "setting_level": "none",
        },
    },
    "t-guest-assistant": {
        "requesters": (UNKNOWN,),
        "old": {
            "person": _GUEST,
            "author": "assistant",
            "author_person": None,
            "setting_level": "none",
        },
    },
}

_FOUR: Final = ("person", "author", "author_person", "setting_level")


def _now() -> datetime:
    return _NOW


def _spawn(task_id: str, requesters: tuple[Speaker, ...]) -> TaskSpawn:
    """A spawn as acting states it, its instruction the owner's at normal."""
    return TaskSpawn(
        id=task_id,
        requesters=requesters,
        setting_connection=None,
        when=DueAt(at=_NOW + timedelta(hours=1)),
        instruction=f"do the step {task_id}",
        set_in=_CHAT,
        set_at=_NOW,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


def _effect(task_id: str) -> ActivationEffect:
    """The spawn's effect record, claimed with no outcome."""
    return ActivationEffect(
        id=f"spawn-{task_id}",
        activation_id="act-1",
        round="r1",
        capability="spawn",
        values_digest=hashlib.sha256(task_id.encode()).hexdigest(),
        decision_id=f"d-{task_id}",
        claimed_at=_NOW,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )


def _label(path: Path) -> str:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _dump(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table's rows, read out of band and in a fixed order."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        return {
            table: sorted(conn.execute(f"SELECT * FROM {table}").fetchall(), key=repr)  # noqa: S608 — names read from the file's own catalogue
            for table in tables
        }


def _tasks(path: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    """Each task's ``person`` column and its stored JSON, decoded, by id."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            str(task_id): (str(person), json.loads(data))
            for task_id, person, data in conn.execute(
                "SELECT id, person, data FROM scheduled_tasks"
            )
        }


def _others(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table but the tasks' and ``meta``, which the step rewrites."""
    return {
        table: rows
        for table, rows in _dump(path).items()
        if table not in {"scheduled_tasks", "meta"}
    }


async def _written(path: Path) -> None:
    store = SqlitePlanStore(path=path, now=_now)
    try:
        for task_id, task in _TASKS.items():
            answer = await store.write_scheduled_task(
                _spawn(task_id, task["requesters"]),
                _effect(task_id),
                match=None,
                chain_limit=10,
                pending_limit=50,
            )
            assert answer.answer is TaskWriteAnswer.WRITTEN, answer
    finally:
        store.close()


def _stepped_back(path: Path) -> None:
    """Rewrite each task into the previous release's shape, and the label to 27."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        for task_id, task in _TASKS.items():
            (data,) = conn.execute(
                "SELECT data FROM scheduled_tasks WHERE id = ?", (task_id,)
            ).fetchone()
            held = json.loads(data)
            held.pop("requesters")
            held.update(task["old"])
            conn.execute(
                "UPDATE scheduled_tasks SET data = ?, person = ? WHERE id = ?",
                (json.dumps(held, separators=(",", ":")), task["old"]["person"], task_id),
            )
        conn.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", (_BEFORE,))
        conn.commit()


@pytest.fixture
async def files(tmp_path: Path) -> tuple[Path, dict[str, tuple[str, dict[str, Any]]]]:
    """The label-27 file, and each task as this build first wrote it."""
    path = tmp_path / "plans.db"
    await _written(path)
    written = _tasks(path)
    _stepped_back(path)
    return path, written


def test_the_file_holds_the_previous_releases_shape(
    files: tuple[Path, dict[str, tuple[str, dict[str, Any]]]],
) -> None:
    """At 27, each task holding the four fields and no requesters."""
    path, _ = files
    assert _label(path) == _BEFORE
    for task_id, (person, data) in _tasks(path).items():
        assert "requesters" not in data
        assert {key: data[key] for key in _FOUR} == _TASKS[task_id]["old"]
        assert person == _TASKS[task_id]["old"]["person"]


async def test_every_task_is_carried_to_its_requesters_and_kept_otherwise(
    files: tuple[Path, dict[str, tuple[str, dict[str, Any]]]],
) -> None:
    """ADR-0418 §5:9, ADR-0326 §4:4: at 28, a person's task has that person as its
    requesters and the assistant's has Unknown, the four fields gone, the ``person``
    column the derived person, and every other value of every row as this build first
    wrote it; every other table untouched."""
    path, written = files
    others = _others(path)

    SqlitePlanStore(path=path, now=_now).close()

    assert _label(path) == _AFTER
    upgraded = _tasks(path)
    assert {key: one[1]["requesters"] for key, one in upgraded.items()} == {
        "t-person": [OWNER_PERSON_ID],
        "t-assistant": ["unknown"],
        "t-guest-assistant": ["unknown"],
    }
    for _person, data in upgraded.values():
        assert not set(_FOUR) & set(data)
    # The derived person, the owner, for the guest's task too: none of its requesters
    # is a person.
    assert {key: one[0] for key, one in upgraded.items()} == dict.fromkeys(_TASKS, OWNER_PERSON_ID)
    assert upgraded == written
    assert _others(path) == others


async def test_each_task_reads_back_with_what_its_requesters_derive(
    files: tuple[Path, dict[str, tuple[str, dict[str, Any]]]],
) -> None:
    """§5:7 read through the store: the owner's task the owner's, set by the person at
    normal, its instruction's score holding the owner at normal; the assistant's, the
    owner's, set by the assistant at none."""
    path, _ = files
    store = SqlitePlanStore(path=path, now=_now)
    try:
        held = {one.id: one for one in await store.scheduled_tasks(sorted(_TASKS))}
    finally:
        store.close()

    person = held["t-person"]
    assert person.requesters == (OWNER_PERSON_ID,)
    assert (person.person, person.author, person.author_person, person.setting_level) == (
        OWNER_PERSON_ID,
        ScheduledTaskAuthor.PERSON,
        OWNER_PERSON_ID,
        Sureness.NORMAL,
    )
    for task_id in ("t-assistant", "t-guest-assistant"):
        task = held[task_id]
        assert task.requesters == (UNKNOWN,)
        assert (task.person, task.author, task.author_person, task.setting_level) == (
            OWNER_PERSON_ID,
            ScheduledTaskAuthor.ASSISTANT,
            None,
            Sureness.NONE,
        )


async def test_the_upgraded_file_reopens_as_it_is(
    files: tuple[Path, dict[str, tuple[str, dict[str, Any]]]],
) -> None:
    """The step is taken once: a second open at 28 rewrites nothing."""
    path, _ = files
    SqlitePlanStore(path=path, now=_now).close()
    upgraded = _dump(path)

    SqlitePlanStore(path=path, now=_now).close()

    assert _dump(path) == upgraded


@pytest.mark.parametrize(
    "damage",
    [
        {"author": "person", "author_person": None},
        {"author": "assistant", "author_person": OWNER_PERSON_ID},
        {"author": "robot"},
        {"author": None},
    ],
    ids=["person-naming-no-one", "assistant-naming-one", "no-such-author", "no-author"],
)
async def test_a_task_recording_no_author_is_refused_and_the_open_rolled_back(
    files: tuple[Path, dict[str, tuple[str, dict[str, Any]]]], damage: dict[str, Any]
) -> None:
    """ADR-0326 §5:1, §4:3: a task recording no author as ADR-0368 §6:1 wrote one is
    refused as damage, and the file left exactly as it was found, its label 27."""
    path, _ = files
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (data,) = conn.execute("SELECT data FROM scheduled_tasks WHERE id = 't-person'").fetchone()
        held = json.loads(data)
        held.update(damage)
        if held.get("author") is None:
            held.pop("author")
        conn.execute(
            "UPDATE scheduled_tasks SET data = ? WHERE id = 't-person'",
            (json.dumps(held, separators=(",", ":")),),
        )
        conn.commit()
    before = _dump(path)

    with pytest.raises(PlanningError, match="t-person"):
        SqlitePlanStore(path=path, now=_now)

    assert _label(path) == _BEFORE
    assert _dump(path) == before


def test_a_task_not_json_is_refused_and_the_open_rolled_back(
    files: tuple[Path, dict[str, tuple[str, dict[str, Any]]]],
) -> None:
    """ADR-0326 §5:1: a task that is not JSON is refused, nothing changed."""
    path, _ = files
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("UPDATE scheduled_tasks SET data = 'not json' WHERE id = 't-assistant'")
        conn.commit()
    before = _dump(path)

    with pytest.raises(PlanningError, match="t-assistant"):
        SqlitePlanStore(path=path, now=_now)

    assert _label(path) == _BEFORE
    assert _dump(path) == before


# --- the file the previous release wrote (ADR-0326 §4:2) -----------------------------------

_LEGACY: Final = Path(__file__).parent / "legacy"
_BASE_FILE: Final = _LEGACY / "plans-before-requesters.db"
_BASE_READ_BACK: Final = _LEGACY / "plans-before-requesters.json"

#: Each task the base wrote, by id: the requesters §5:9 gives it, and what this build
#: derives from them and its instruction's score (§5:7): its author, its author's person
#: and its setting level. Whom each is for is the owner (§5's derivations).
_BASE_TASKS: Final[dict[str, tuple[list[str], ScheduledTaskAuthor, str | None, Sureness]]] = {
    "t-person-normal": (
        [OWNER_PERSON_ID],
        ScheduledTaskAuthor.PERSON,
        OWNER_PERSON_ID,
        Sureness.NORMAL,
    ),
    "t-person-weak": (
        [OWNER_PERSON_ID],
        ScheduledTaskAuthor.PERSON,
        OWNER_PERSON_ID,
        Sureness.WEAK,
    ),
    # Recorded at none, as the build recorded a task the owner replaced by command; its
    # instruction holds the owner at normal, so it reads normal (ADR-0439 §7:4, §12's row).
    "t-person-none": (
        [OWNER_PERSON_ID],
        ScheduledTaskAuthor.PERSON,
        OWNER_PERSON_ID,
        Sureness.NORMAL,
    ),
    "t-assistant": (["unknown"], ScheduledTaskAuthor.ASSISTANT, None, Sureness.NONE),
    "t-guest-assistant": (["unknown"], ScheduledTaskAuthor.ASSISTANT, None, Sureness.NONE),
    "t-rule": ([OWNER_PERSON_ID], ScheduledTaskAuthor.PERSON, OWNER_PERSON_ID, Sureness.NORMAL),
    "t-replaced": (
        [OWNER_PERSON_ID],
        ScheduledTaskAuthor.PERSON,
        OWNER_PERSON_ID,
        Sureness.NORMAL,
    ),
    "t-replacement": (["unknown"], ScheduledTaskAuthor.ASSISTANT, None, Sureness.NONE),
}


@pytest.fixture
def base_file(tmp_path: Path) -> Path:
    """A copy of the file the base wrote, so the fixture itself never changes."""
    path = tmp_path / "plans.db"
    shutil.copyfile(_BASE_FILE, path)
    path.chmod(0o600)
    return path


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label 27, each task holding the four fields
    and no requesters, and the base's export of each task as stored."""
    read_back = json.loads(_BASE_READ_BACK.read_text())
    assert read_back["written_by"] == "ef8d6edaa"
    assert _label(_BASE_FILE) == _BEFORE
    exported = {one["id"]: one for one in read_back["export"]["scheduled_tasks"]}
    held = _tasks(_BASE_FILE)
    assert set(held) == set(exported) == set(_BASE_TASKS)
    for task_id, (person, data) in held.items():
        assert "requesters" not in data
        assert {key: data[key] for key in _FOUR} == {key: exported[task_id][key] for key in _FOUR}
        assert person == data["person"]
    assert held["t-guest-assistant"][0] == "person:guest"
    assert held["t-person-none"][1]["setting_level"] == "none"


async def test_the_base_file_is_carried_to_its_requesters_and_kept_otherwise(
    base_file: Path,
) -> None:
    """ADR-0418 §5:9, ADR-0326 §4:2, §4:4: at 28, each task the base wrote has its
    requesters, the four fields gone, the ``person`` column the derived person (the
    owner, the guest's task included), and every other value as the base wrote it; every
    other table untouched."""
    before = _tasks(base_file)
    others = _others(base_file)

    SqlitePlanStore(path=base_file, now=_now).close()

    assert _label(base_file) == _AFTER
    after = _tasks(base_file)
    assert set(after) == set(before)
    for task_id, (requesters, *_derived) in _BASE_TASKS.items():
        person, data = after[task_id]
        expected = {key: value for key, value in before[task_id][1].items() if key not in _FOUR}
        expected["requesters"] = requesters
        assert data == expected, task_id
        assert person == OWNER_PERSON_ID, task_id
    assert _others(base_file) == others


async def test_the_base_file_reads_back_with_what_its_requesters_derive(
    base_file: Path,
) -> None:
    """§5:7 read through the store: every task the base wrote reads back through this
    build's model, for the owner, its author, author's person and setting level derived
    from its requesters and its instruction's score; every other value as the base's
    export gives it."""
    read_back = json.loads(_BASE_READ_BACK.read_text())
    exported = {one["id"]: one for one in read_back["export"]["scheduled_tasks"]}
    store = SqlitePlanStore(path=base_file, now=_now)
    try:
        held = {one.id: one for one in await store.scheduled_tasks(sorted(_BASE_TASKS))}
        everything = await store.export()
    finally:
        store.close()

    assert set(held) == set(_BASE_TASKS)
    assert len(everything.scheduled_tasks) == len(_BASE_TASKS)
    assert len(everything.activation_effects) == len(read_back["export"]["activation_effects"])
    assert everything.stopped_activations == tuple(read_back["export"]["stopped_activations"])
    for task_id, (requesters, author, author_person, level) in _BASE_TASKS.items():
        task = held[task_id]
        assert task.model_dump(mode="json")["requesters"] == requesters, task_id
        assert (task.person, task.author, task.author_person, task.setting_level) == (
            OWNER_PERSON_ID,
            author,
            author_person,
            level,
        ), task_id
        dumped = task.model_dump(mode="json")
        base = exported[task_id]
        for key in set(base) - {*_FOUR, "requesters"}:
            assert dumped.get(key) == base[key], (task_id, key)


def test_the_base_file_reopens_as_it_is(base_file: Path) -> None:
    """The step is taken once: a second open at 28 rewrites nothing."""
    SqlitePlanStore(path=base_file, now=_now).close()
    upgraded = _dump(base_file)

    SqlitePlanStore(path=base_file, now=_now).close()

    assert _dump(base_file) == upgraded


_DROP: Final = object()


@pytest.mark.parametrize(
    ("task_id", "damage"),
    [
        ("t-person-normal", {"author": []}),
        ("t-person-normal", {"author": 7}),
        ("t-assistant", {"author_person": 7}),
        ("t-assistant", {"author_person": OWNER_PERSON_ID}),
        ("t-person-normal", {"author_person": ""}),
        ("t-person-normal", {"author_person": []}),
        ("t-person-normal", {"author_person": _DROP}),
        ("t-person-normal", {"author_person": "group:family"}),
        ("t-person-normal", {"author_person": "someone"}),
        ("t-person-normal", {"author_person": "\ud800"}),
        ("t-person-normal", {"author_person": "entity:doorbell"}),
        ("t-rule", {"author_person": "entity:doorbell"}),
        ("t-person-normal", {"setting_level": "invalid-level"}),
        ("t-person-normal", {"setting_level": []}),
        ("t-person-normal", {"setting_level": "confirmed"}),
        ("t-person-normal", {"setting_level": _DROP}),
        ("t-assistant", {"setting_level": "normal"}),
        ("t-person-normal", {"person": 7}),
        ("t-person-normal", {"person": " "}),
        ("t-person-normal", {"person": _DROP}),
    ],
    ids=[
        "author-a-list",
        "author-a-number",
        "assistant-naming-a-number",
        "assistant-naming-a-person",
        "author-person-blank",
        "author-person-a-list",
        "author-person-missing",
        "author-person-a-group",
        "author-person-no-scheme",
        "author-person-unencodable",
        "author-person-an-entity",
        "a-rule-set-by-an-entity",
        "level-no-level",
        "level-a-list",
        "level-confirmed",
        "level-missing",
        "assistant-above-none",
        "person-a-number",
        "person-blank",
        "person-missing",
    ],
)
def test_a_malformed_setter_in_the_base_file_is_refused_and_the_open_rolled_back(
    base_file: Path, task_id: str, damage: dict[str, Any]
) -> None:
    """ADR-0326 §5:1, §4:3: a task whose fields for who set it are not of the types, the
    values or the pairings the release before ADR-0418 §5 wrote (ADR-0368 §6:1) is refused
    as damage, a ``PlanningError`` and never another error, and the file left exactly as
    it was found, its label 27, the tasks the step had already rewritten too."""
    with contextlib.closing(sqlite3.connect(base_file)) as conn:
        (data,) = conn.execute(
            "SELECT data FROM scheduled_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        held = json.loads(data)
        for key, value in damage.items():
            if value is _DROP:
                held.pop(key)
            else:
                held[key] = value
        conn.execute(
            "UPDATE scheduled_tasks SET data = ? WHERE id = ?",
            (json.dumps(held, separators=(",", ":")), task_id),
        )
        conn.commit()
    before = _dump(base_file)

    with pytest.raises(PlanningError, match=task_id):
        SqlitePlanStore(path=base_file, now=_now)

    assert _label(base_file) == _BEFORE
    assert _dump(base_file) == before


@pytest.mark.parametrize("rule", [False, True], ids=["a-task", "a-rule"])
async def test_a_task_another_person_set_promotes_the_person_its_requesters_derive(
    base_file: Path, rule: bool
) -> None:
    """ADR-0418 §5:9 and its derivations: a task whose ``author_person`` names a person other
    than the owner has that person as its requesters, and the ``person`` column promotes
    the person ``ScheduledTask.person`` derives from them, so it reads back through the
    store with its column and its derived person agreeing, a rule (whose author must be
    the person, ADR-0340 §4:1) included."""
    task_id = "t-rule" if rule else "t-person-normal"
    author_person = "person:guest"
    with contextlib.closing(sqlite3.connect(base_file)) as conn:
        (data,) = conn.execute(
            "SELECT data FROM scheduled_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        held = json.loads(data)
        held["author_person"] = author_person
        conn.execute(
            "UPDATE scheduled_tasks SET data = ? WHERE id = ?",
            (json.dumps(held, separators=(",", ":")), task_id),
        )
        conn.commit()

    store = SqlitePlanStore(path=base_file, now=_now)
    try:
        (task,) = await store.scheduled_tasks([task_id])
    finally:
        store.close()

    assert _label(base_file) == _AFTER
    person, stored = _tasks(base_file)[task_id]
    assert stored["requesters"] == [author_person]
    assert person == author_person == task.person
    assert task.author is ScheduledTaskAuthor.PERSON
