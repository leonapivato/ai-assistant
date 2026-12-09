"""ADR-0326 §7's upgrade check, as this tree's build runs both halves of it.

CI's ``upgrade`` job runs ``scripts/upgrade_check.py run``: the base's build writes a
data directory and this build reads it. These cases run both halves with *this* build,
which is what the next pull request's base will run, so a writer that no longer works
against the package fails here, on the pull request that broke it, rather than on the
next one. They also pin what makes the check fail: a store refusing the directory, a
record read back otherwise, and a file no store claims (§7:1 to §7:3).
"""

from __future__ import annotations

import ast
import asyncio
import json
import sqlite3
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import upgrade_check
import upgrade_stores
from upgrade_check import compare, coverage, first_difference, read, read_back, write
from upgrade_stores import NOT_STORES, STORES, Records, Store, check_settings, to_json

from ai_assistant.app import diagnostic_record_directory
from ai_assistant.core.types import OWNER_PERSON_ID, PeopleSet
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.service.lock import LOCK_FILENAME
from ai_assistant.testing import FakeTraceSink
from ai_assistant.wire.address import ADMIN_SOCKET_FILENAME, SOCKET_FILENAME

if TYPE_CHECKING:
    from upgrade_stores import Json

_PACKAGE = Path(__file__).resolve().parents[2] / "src" / "ai_assistant"


@pytest.fixture(scope="module")
def written(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """One data directory this build wrote, with its snapshot, shared by the cases."""
    root = tmp_path_factory.mktemp("upgrade")
    directory, snapshot = root / "data", root / "snapshot.json"
    assert write(directory, snapshot) == []
    return directory, snapshot


def _copy(written: tuple[Path, Path], tmp_path: Path) -> tuple[Path, Path]:
    """A private copy of the written directory and its snapshot, for a case to change."""
    import shutil  # noqa: PLC0415

    directory, snapshot = written
    shutil.copytree(directory, tmp_path / "data")
    shutil.copy(snapshot, tmp_path / "snapshot.json")
    return tmp_path / "data", tmp_path / "snapshot.json"


def _snapshot(path: Path) -> dict[str, Json]:
    loaded = json.loads(path.read_text())
    assert isinstance(loaded, dict)
    return loaded


def _records(snapshot: dict[str, Json], store: str) -> dict[str, Json]:
    stores = snapshot["stores"]
    assert isinstance(stores, dict)
    section = stores[store]
    assert isinstance(section, dict)
    records = section["records"]
    assert isinstance(records, dict)
    return records


# --- the round trip ----------------------------------------------------------------------


def test_this_build_reads_back_what_it_wrote(written: tuple[Path, Path]) -> None:
    """The next pull request's base runs this writer; it must work today (§7:1)."""
    directory, snapshot = written
    assert read(directory, snapshot) == []


def test_every_store_is_written_and_read_back(written: tuple[Path, Path]) -> None:
    """A store the snapshot holds no record of would be checked for nothing."""
    snapshot = _snapshot(written[1])
    stores = snapshot["stores"]
    assert isinstance(stores, dict)
    assert sorted(stores) == sorted(store.name for store in STORES)
    for store in STORES:
        assert _records(snapshot, store.name), f"{store.name} reads back no record"


def test_the_memory_writer_writes_a_record_naming_its_taker(written: tuple[Path, Path]) -> None:
    """ADR-0352 §5:2, §6:5: a frozen record carrying ``taken_over_by``, so a later base
    writes one and a later head reads it back."""
    episode = _records(_snapshot(written[1]), "memory")["record/mem-episode-taken-over"]
    assert isinstance(episode, dict)
    record = episode["processing_record"]
    assert isinstance(record, dict)
    assert (record["reason"], record["taken_over_by"]) == ("stopped", "act-upgrade-2")


def test_the_memory_writer_writes_the_shapes_adr_0332_adds(written: tuple[Path, Path]) -> None:
    """ADR-0332 §7:1 to §7:5: an episode carrying each, so a later base writes them too.

    The base's copy of the writer is what the next pull request's check runs, so the
    record's ``joined``, an understanding's ``continues`` and the takeover's stage and rule
    are each read back here, by this build, from what it wrote.
    """
    episode = _records(_snapshot(written[1]), "memory")["record/mem-episode-joined"]
    assert isinstance(episode, dict)
    record = episode["processing_record"]
    assert isinstance(record, dict)
    joined = record["joined"]
    assert isinstance(joined, list)
    # ADR-0349 §10:7: the inputs an absorbed activation held, each naming it, side by side.
    assert [one["taken_over_from"] for one in joined if isinstance(one, dict)] == [
        None,
        "act-upgrade-line",
        "act-upgrade-line",
    ]
    understanding = record["understanding"]
    assert isinstance(understanding, list)
    # ADR-0349 §10:2: a sequence, empty, of one, and of two.
    assert [one["continues"] for one in understanding if isinstance(one, dict)] == [
        [],
        ["act-upgrade-line"],
        ["act-upgrade-line", "act-upgrade-web"],
    ]
    stages = record["stages"]
    assert isinstance(stages, list)
    assert {"stage": "takeover", "due": "takeover_undecided"}.items() <= next(
        one.items() for one in stages if isinstance(one, dict) and one["stage"] == "takeover"
    )


def test_the_memory_writer_writes_a_pins_support(written: tuple[Path, Path]) -> None:
    """ADR-0338 §4:4: a memory carrying a pinned support, so a later base writes one too.

    The base's copy of the writer is what the next pull request's check runs, so the
    ``pin`` part and the ``pinned`` origin are read back here, by this build, from what it
    wrote.
    """
    record = _records(_snapshot(written[1]), "memory")["record/mem-pinned"]
    assert isinstance(record, dict)
    supports = record["supports"]
    assert isinstance(supports, list)
    pinned = [one for one in supports if isinstance(one, dict) and one["origin"] == "pinned"]
    assert [one["points_at"] for one in pinned] == [{"part": "pin", "pin": "pin-upgrade"}]
    assert {"direction": "for", "backs_as_worded": True, "how_sure": "sure"}.items() <= (
        pinned[0].items()
    )


def _occurrences(task: Json) -> list[tuple[Json, Json]]:
    """A scheduled task's occurrences as read back, each as its number and state."""
    assert isinstance(task, dict)
    occurrences = task["occurrences"]
    assert isinstance(occurrences, list)
    return [(one["number"], one["state"]) for one in occurrences if isinstance(one, dict)]


def test_the_plan_writer_writes_scheduled_tasks_and_a_rule(
    written: tuple[Path, Path],
) -> None:
    """ADR-0350 §12:3, ADR-0340 §9: so a later base writes them, and its head reads them.

    The base's copy of the writer is what the next pull request's check runs, so each
    when, each occurrence state a push and a settle leave, and the rule's skipped and
    successor occurrences are read back here, by this build, from what it wrote. No
    cascade record is written or read back (ADR-0352 §6:1, §6:3).
    """
    plans = _records(_snapshot(written[1]), "plans")
    tasks = {key: value for key, value in plans.items() if key.startswith("task/")}
    assert sorted(tasks) == [
        "task/task-upgrade-after",
        "task/task-upgrade-at",
        "task/task-upgrade-now",
        "task/task-upgrade-rule",
    ]
    whens = {key: value["when"] for key, value in tasks.items() if isinstance(value, dict)}
    assert {key: when["kind"] for key, when in whens.items() if isinstance(when, dict)} == {
        "task/task-upgrade-after": "tasks_ending",
        "task/task-upgrade-at": "instant",
        "task/task-upgrade-now": "now",
        "task/task-upgrade-rule": "rule",
    }
    assert _occurrences(tasks["task/task-upgrade-now"]) == [(1, "done")]
    assert _occurrences(tasks["task/task-upgrade-at"]) == [(1, "pending")]
    assert _occurrences(tasks["task/task-upgrade-after"]) == [(1, "pending")]
    assert _occurrences(tasks["task/task-upgrade-rule"]) == [
        (1, "skipped"),
        (2, "skipped"),
        (3, "pushed"),
        (4, "pending"),
    ]
    rule = whens["task/task-upgrade-rule"]
    assert isinstance(rule, dict)
    assert {
        "repeats": "weekly",
        "days": ["tuesday", "thursday"],
        "zone": "America/New_York",
    }.items() <= (rule.items())
    assert not [key for key in plans if key.startswith("cascade/")]
    assert all(f"effect/effect-{key.removeprefix('task/')}" in plans for key in tasks)


def test_the_plan_writer_writes_approval_requests(written: tuple[Path, Path]) -> None:
    """ADR-0361 §8:2: so a later base writes them, and its head reads them back.

    One request waits; the other carries its card and token, the tap that approved it,
    its ticket spent by the call it held, and its outcome marked pushed.
    """
    plans = _records(_snapshot(written[1]), "plans")
    requests = {key: value for key, value in plans.items() if key.startswith("approval/")}
    assert sorted(requests) == ["approval/q-upgrade-approved", "approval/q-upgrade-waiting"]
    waiting = requests["approval/q-upgrade-waiting"]
    approved = requests["approval/q-upgrade-approved"]
    assert isinstance(waiting, dict)
    assert isinstance(approved, dict)
    assert (waiting["state"], waiting["ticket"], waiting["cards"]) == ("pending", None, [])
    assert {
        "state": "approved",
        "ticket": "used",
        "spent_by": "effect-upgrade-ticket",
        "pushed_to": "act-upgrade-approval",
    }.items() <= approved.items()
    assert approved["cards"] == [
        {
            "place": {"channel_type": "telegram", "instance_id": "upgrade-line", "kind": "channel"},
            "position": 7,
            "token": "upgrade-card-1",
        }
    ]
    ticketed = plans["effect/effect-upgrade-ticket"]
    assert isinstance(ticketed, dict)
    assert ticketed["ticket"] == "q-upgrade-approved"


def test_the_place_settings_writer_writes_a_set_and_a_replaced_level(
    written: tuple[Path, Path],
) -> None:
    """ADR-0393 §3:1, ADR-0326 §7:3: the store of place settings, so a later base writes it.

    A conversation set to anyone, and the line's chat set to anyone and then back to its
    audience, so a later head reads back a record written and one replaced.
    """
    places = _records(_snapshot(written[1]), "place_settings")
    # ADR-0417 §6: starting viewers in place of a start level, and no audience set.
    assert places == {
        "place/conversation:upgrade-chat": {
            "place": "conversation:upgrade-chat",
            "starting_viewers": {"kind": "anyone", "names": []},
            "audience": None,
        },
        "place/telegram:upgrade-line": {
            "place": "telegram:upgrade-line",
            "starting_viewers": {"kind": "named", "names": [OWNER_PERSON_ID]},
            "audience": None,
        },
    }


def test_the_plan_stores_cascade_carry_is_what_its_upgrade_does(
    written: tuple[Path, Path],
) -> None:
    """ADR-0352 §2:6, §6:3: the carry from shape 4 drops the cascade records, and only them.

    The base before ADR-0352 writes what this build's writer writes and one cascade record
    more, ``act-upgrade-cascade``, naming an activation outside every lineage; its
    read-back is this build's with that one key added. The head's upgrade retires the
    record with nothing below it to reach, so the carried read-back is this build's
    exactly, and an uncarried one differs.
    """
    head = _records(_snapshot(written[1]), "plans")
    base: Records = {**head, "cascade/act-upgrade-cascade": "act-upgrade-cascade"}
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[4](base)
    # And ADR-0393's, which reads every score back as a people set (§4:1, §4:6).
    carried = plans.carries[8](carried)

    assert plans.shape == 14  # Q2b (ADR-0418 §7:5): the addressees carry, from shape 13
    assert carried == head
    assert upgrade_check.compare_records("plans", carried, head) == []
    assert upgrade_check.compare_records("plans", base, head) != []


def test_the_reads_leave_the_directory_as_they_found_it(
    written: tuple[Path, Path], tmp_path: Path
) -> None:
    """Reads run on a copy, so the outbox's leasing read never reaches the directory."""
    directory, _ = _copy(written, tmp_path)
    before = {path.name: path.read_bytes() for path in directory.iterdir()}
    records, problems = asyncio.run(read_back(directory, STORES))
    assert problems == []
    assert records["outbox"], "the outbox's read claimed nothing"
    assert {path.name: path.read_bytes() for path in directory.iterdir()} == before


# --- what fails the check ----------------------------------------------------------------


def test_a_file_no_store_claims_fails_the_check(written: tuple[Path, Path], tmp_path: Path) -> None:
    """A store added to the hub and not to the check is caught by its file (§7:3)."""
    directory, snapshot = _copy(written, tmp_path)
    sqlite3.connect(directory / "wishes.db").close()
    problems = read(directory, snapshot)
    assert len(problems) == 1
    assert problems[0].startswith("wishes.db:")
    assert "ADR-0326 §7:3" in problems[0]


def test_a_store_that_refuses_the_directory_fails_the_check(
    written: tuple[Path, Path], tmp_path: Path
) -> None:
    """A label the head will not open is a refusal, reported where it happens (§7:1)."""
    directory, snapshot = _copy(written, tmp_path)
    with sqlite3.connect(directory / "stories.db") as conn:
        conn.execute("PRAGMA user_version = 99")
    conn.close()
    problems = read(directory, snapshot)
    assert any(
        p.startswith("the build refuses the data directory: StoryStoreError") for p in problems
    )
    assert any(p.startswith("stories: refuses to read back") for p in problems)


def test_a_record_read_back_otherwise_fails_the_check(
    written: tuple[Path, Path], tmp_path: Path
) -> None:
    """The base read one thing and the head another: §7:2's failure."""
    directory, snapshot_path = _copy(written, tmp_path)
    snapshot = _snapshot(snapshot_path)
    grant = _records(snapshot, "grants")["grant/grant-upgrade-1"]
    assert isinstance(grant, dict)
    grant["source"] = "mail"
    snapshot_path.write_text(json.dumps(snapshot))
    assert read(directory, snapshot_path) == [
        'grants grant/grant-upgrade-1: /source: the base read "mail", the head reads "calendar"'
    ]


def _vectors(directory: Path) -> sqlite3.Connection:
    """A connection to the memory store's file that can read and write its vectors."""
    import sqlite_vec  # noqa: PLC0415  # only the cases that edit the index need it

    conn = sqlite3.connect(directory / "memory.db")
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    return conn


def test_a_memory_store_that_loses_its_vectors_fails_the_check(
    written: tuple[Path, Path], tmp_path: Path
) -> None:
    """Every row kept and the vector index lost: ``search`` finds nothing, and the check says so."""
    directory, snapshot = _copy(written, tmp_path)
    conn = _vectors(directory)
    with conn:
        conn.execute("DELETE FROM vec_records")
    conn.close()
    problems = read(directory, snapshot)
    # One per record with content: three memories and four episodes.
    assert len(problems) == 7, problems
    assert all(p.startswith("memory nearest/") for p in problems), problems
    assert all(p.endswith(", the head reads []") for p in problems), problems


def test_a_memory_store_whose_vectors_moved_fails_the_check(
    written: tuple[Path, Path], tmp_path: Path
) -> None:
    """Two records' vectors exchanged: each is still found, and neither is its own nearest."""
    directory, snapshot = _copy(written, tmp_path)
    conn = _vectors(directory)
    rows = dict(conn.execute("SELECT id, rowid FROM records").fetchall())
    one, other = rows["mem-said"], rows["mem-remembered"]
    vectors = dict(conn.execute("SELECT rowid, embedding FROM vec_records").fetchall())
    with conn:
        conn.execute("DELETE FROM vec_records WHERE rowid IN (?, ?)", (one, other))
        conn.execute(
            "INSERT INTO vec_records(rowid, embedding) VALUES (?, ?), (?, ?)",
            (one, vectors[other], other, vectors[one]),
        )
    conn.close()
    assert sorted(read(directory, snapshot)) == [
        'memory nearest/mem-remembered: [0]: the base read "mem-remembered", '
        'the head reads "mem-said"',
        'memory nearest/mem-said: [0]: the base read "mem-said", the head reads "mem-remembered"',
    ]


def test_a_record_the_head_loses_fails_the_check(
    written: tuple[Path, Path], tmp_path: Path
) -> None:
    """A record the base wrote and the head no longer reads back."""
    directory, snapshot_path = _copy(written, tmp_path)
    snapshot = _snapshot(snapshot_path)
    _records(snapshot, "reads")["read/read-upgrade-9"] = {"id": "read-upgrade-9"}
    snapshot_path.write_text(json.dumps(snapshot))
    assert read(directory, snapshot_path) == [
        "reads read/read-upgrade-9: the base wrote it and the head reads back none"
    ]


def test_a_field_the_head_adds_passes(written: tuple[Path, Path], tmp_path: Path) -> None:
    """A field added with a default reads back where the base read none: no carry owed."""
    directory, snapshot_path = _copy(written, tmp_path)
    snapshot = _snapshot(snapshot_path)
    grant = _records(snapshot, "grants")["grant/grant-upgrade-2"]
    assert isinstance(grant, dict)
    del grant["revokes"]
    snapshot_path.write_text(json.dumps(snapshot))
    assert read(directory, snapshot_path) == []


def test_a_store_the_head_drops_fails_the_check(written: tuple[Path, Path], tmp_path: Path) -> None:
    """Every store the base wrote is one the head must still open and read."""
    directory, snapshot_path = _copy(written, tmp_path)
    snapshot = _snapshot(snapshot_path)
    stores = snapshot["stores"]
    assert isinstance(stores, dict)
    stores["wishes"] = {"shape": 1, "records": {}}
    snapshot_path.write_text(json.dumps(snapshot))
    assert read(directory, snapshot_path) == [
        "wishes: the base wrote this store and the head checks no store of that name"
    ]


# --- shapes and carries ------------------------------------------------------------------


async def _nothing(directory: Path, *_: object) -> None:
    del directory


async def _none(directory: Path) -> Records:
    del directory
    return {}


def _renamed(records: Records) -> Records:
    """Shape 1 to 2: the record's ``name`` became ``title``."""
    carried: Records = {}
    for key, value in records.items():
        assert isinstance(value, dict)
        carried[key] = {("title" if name == "name" else name): item for name, item in value.items()}
    return carried


def _snapshot_of(shape: int, records: Records) -> dict[str, Json]:
    return {"format": 1, "stores": {"things": {"shape": shape, "records": dict(records)}}}


def test_a_carry_turns_the_base_shape_into_the_head_shape() -> None:
    """A head that renames a field says how its upgrade carries it (§7:2)."""
    store = Store("things", ("things.db",), _nothing, _none, shape=2, carries={1: _renamed})
    snapshot = _snapshot_of(1, {"thing/1": {"name": "a"}})
    assert compare(snapshot, {"things": {"thing/1": {"title": "a"}}}, [store]) == []


def test_a_shape_with_no_carry_fails_the_check() -> None:
    store = Store("things", ("things.db",), _nothing, _none, shape=2)
    problems = compare(_snapshot_of(1, {}), {"things": {}}, [store])
    assert len(problems) == 1
    assert "no carry from shape 1" in problems[0]


def test_a_base_shape_the_head_does_not_know_fails_the_check() -> None:
    store = Store("things", ("things.db",), _nothing, _none, shape=1)
    problems = compare(_snapshot_of(2, {}), {"things": {}}, [store])
    assert problems == [
        "things: the base reads it back at shape 2 and the head only knows shapes up to 1"
    ]


@pytest.mark.integration
def test_the_plan_stores_setter_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0368 §6:3: the carry from shape 5 says what the head's upgrade past 19 reads back.

    Taken over the file the previous release wrote with tasks of both authors in it
    (``tests/planning/legacy``). The base's read-back is each record as that release
    exported it, which is the stored blob; carried to shape 6, every task gains who set
    it, the person's at normal and the assistant's at none, and every record of it is
    read back by this build after the upgrade, the carry's values held to what the head
    actually reads.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-task-author.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [
                str(one)
                for (one,) in conn.execute(
                    "SELECT activation_id FROM stopped_activations ORDER BY activation_id"
                )
            ],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [],
            **{
                f"task/{task_id}": json.loads(data)
                for task_id, data in conn.execute("SELECT id, data FROM scheduled_tasks")
            },
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[5](base)
    # And ADR-0393's, which reads every score back as a people set (§4:1, §4:6).
    carried = plans.carries[8](carried)
    head = asyncio.run(plans.read(tmp_path))

    assert plans.shape == 14  # Q2b (ADR-0418 §7:5): the addressees carry, from shape 13
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    # The head may read back more than the base did, so the carry is what holds it to
    # these values: carried to another level, the head reads back other than it says.
    persons = carried["task/t-person-at"]
    assert isinstance(persons, dict)
    weak = {**carried, "task/t-person-at": {**persons, "setting_level": "weak"}}
    assert upgrade_check.compare_records("plans", weak, head) != []
    setters = {
        key: (value["author_person"], value["setting_level"], value["setting_connection"])
        for key, value in carried.items()
        if key.startswith("task/") and isinstance(value, dict)
    }
    assert set(setters.values()) == {(None, "none", None), ("person:owner", "normal", None)}


@pytest.mark.integration
def test_the_plan_stores_tapper_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0377 §4:3: the carry from shape 6 says what the head's upgrade past 20 reads back.

    Taken over the file the previous release wrote with answered requests in it, from
    both surfaces (``tests/planning/legacy``). The base's read-back is each record as that
    release exported it, which is the stored blob; carried to shape 7, every answer gains
    the request's person at no recorded level, and carried on past shape 10 that tapper is
    at normal (ADR-0409 §5:5); every unanswered request is as it was, and every record of
    it is read back by this build after the upgrade, the carry's values held to what the
    head actually reads.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-tap-person.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [
                str(one)
                for (one,) in conn.execute(
                    "SELECT activation_id FROM stopped_activations ORDER BY activation_id"
                )
            ],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [],
            **{
                f"approval/{request_id}": json.loads(data)
                for request_id, data in conn.execute("SELECT id, data FROM approval_requests")
            },
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[6](base)
    # And ADR-0393's, which reads every score back as a people set (§4:1, §4:6).
    carried = plans.carries[8](carried)
    # And ADR-0401's step under ADR-0409 §5:5, which names each answer's tapper at normal.
    carried = plans.carries[10](carried)
    head = asyncio.run(plans.read(tmp_path))

    assert plans.shape == 14  # Q2b (ADR-0418 §7:5): the addressees carry, from shape 13
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    # The head may read back more than the base did, so the carry is what holds it to
    # these values: an answer carried at no recorded level, the head reads back other.
    line = carried["approval/q-before-line"]
    assert isinstance(line, dict)
    answer = line["answer"]
    assert isinstance(answer, dict)
    unrecorded = {
        **carried,
        "approval/q-before-line": {**line, "answer": {**answer, "level": None}},
    }
    assert upgrade_check.compare_records("plans", unrecorded, head) != []
    tappers = {
        key: None
        if value["answer"] is None
        else (value["answer"]["person"], value["answer"]["level"])
        for key, value in carried.items()
        if key.startswith("approval/")
        and isinstance(value, dict)
        and (value["answer"] is None or isinstance(value["answer"], dict))
    }
    assert tappers == {
        "approval/q-before-line": ("person:owner", "normal"),
        "approval/q-before-panel": ("person:owner", "normal"),
        "approval/q-before-void": ("person:owner", "normal"),
        "approval/q-before-pending": None,
        "approval/q-before-expired": None,
    }


@pytest.mark.integration
def test_the_plan_stores_scored_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0393 §4:6, §5:4: the carry from shape 9 says what the head's upgrade past 22 reads.

    Taken over the file the previous release wrote with every kind of record in it
    (``tests/planning/legacy/plans-before-scores.db``), a guest's task and request and the
    shared things' effect and observation among them. The base's read-back is each record
    as that release exported it, which is the stored blob with each finding's word read as
    its people set; carried to shape 10, every record gains its home's people as its score,
    set by derivation with no instant, and each task and request the person it is for as
    its mark, the carry's values held to what the head actually reads.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-scores.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [
                json.loads(data)
                for (data,) in conn.execute("SELECT data FROM observations ORDER BY episode_id")
            ],
            **{
                f"task/{task_id}": json.loads(data)
                for task_id, data in conn.execute("SELECT id, data FROM scheduled_tasks")
            },
            **{
                f"approval/{request_id}": json.loads(data)
                for request_id, data in conn.execute("SELECT id, data FROM approval_requests")
            },
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    # The base read each finding's word back as its people set (ADR-0393 §4:1).
    carried = plans.carries[9](plans.carries[8](base))
    head = asyncio.run(plans.read(tmp_path))

    assert plans.shape == 14  # Q2b (ADR-0418 §7:5): the addressees carry, from shape 13
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    # The head may read back more than the base did, so the carry is what holds it: a
    # guest's task marked for the owner, or an effect scored anyone, reads back other.
    guests = carried["task/t-guest"]
    assert isinstance(guests, dict)
    owners_mark = to_json(PeopleSet.owner())
    wrong_mark: Records = {**carried, "task/t-guest": {**guests, "mark": owners_mark}}
    assert upgrade_check.compare_records("plans", wrong_mark, head) != []
    effect = carried["effect/eff-call"]
    assert isinstance(effect, dict)
    anyone: Json = {"reach": to_json(PeopleSet.anyone()), "set_by": None, "set_at": None}
    wide: Records = {**carried, "effect/eff-call": {**effect, "placement": anyone}}
    assert upgrade_check.compare_records("plans", wide, head) != []


@pytest.mark.integration
def test_the_plan_stores_sure_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0407 §11:1, ADR-0401 §3:1: the carry from shape 10 says what the head's upgrade
    past 24 reads.

    Taken over the file the live build wrote with records at every level in it
    (``tests/planning/legacy/plans-before-adr-0401.db``). The base's read-back is each
    record as that release exported it, which is the stored blob; carried to shape 11,
    every owner's task, request and observation record, and each framed memory, is the
    owner's at normal, a task the owner set carries their voice at normal, a request's tap
    names its tapper at normal and one naming no one keeps anyone's voice (ADR-0409 §5:5),
    a guest's records keep what they hold, and nothing else moves, the carry's values held
    to what the head actually reads.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-adr-0401.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [
                json.loads(data)
                for (data,) in conn.execute("SELECT data FROM observations ORDER BY episode_id")
            ],
            **{
                f"task/{task_id}": json.loads(data)
                for task_id, data in conn.execute("SELECT id, data FROM scheduled_tasks")
            },
            **{
                f"approval/{request_id}": json.loads(data)
                for request_id, data in conn.execute("SELECT id, data FROM approval_requests")
            },
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[10](base)
    head = asyncio.run(plans.read(tmp_path))

    assert plans.shape == 14  # Q2b (ADR-0418 §7:5): the addressees carry, from shape 13
    assert upgrade_check.compare_records("plans", base, head) != []
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    # The carry is what holds the head to §11: a task carried at its old weak, or with its
    # old setting, reads back other.
    task = carried["task/t-at-weak"]
    assert isinstance(task, dict)
    weak: Records = {**carried, "task/t-at-weak": {**task, "level": "weak"}}
    assert upgrade_check.compare_records("plans", weak, head) != []
    setter = carried["task/t-set-weak"]
    assert isinstance(setter, dict)
    assert setter["setting_level"] == "normal"
    set_weak: Records = {**carried, "task/t-set-weak": {**setter, "setting_level": "weak"}}
    assert upgrade_check.compare_records("plans", set_weak, head) != []
    # And a tap naming its tapper is at normal, one naming no one as it was (ADR-0409 §5:5).
    tapped = carried["approval/r-tapped-weak"]
    no_ones = carried["approval/r-owner-approved"]
    assert isinstance(tapped, dict)
    assert isinstance(no_ones, dict)
    assert isinstance(tapped["answer"], dict)
    assert isinstance(no_ones["answer"], dict)
    assert (tapped["answer"]["person"], tapped["answer"]["level"]) == ("person:owner", "normal")
    assert (no_ones["answer"]["person"], no_ones["answer"]["level"]) == (None, None)
    tap_weak: Records = {
        **carried,
        "approval/r-tapped-weak": {**tapped, "answer": {**tapped["answer"], "level": "weak"}},
    }
    assert upgrade_check.compare_records("plans", tap_weak, head) != []
    guest = carried["task/t-guest"]
    assert isinstance(guest, dict)
    assert (guest["say"], guest["level"]) == (
        {"people": ["person:guest"], "stranger": False},
        "lowers_nothing",
    )
    framed = [
        one["memory"]
        for record in json.loads(json.dumps(carried["observations"]))
        for finding in record["findings"]
        for one in finding.get("framed", [])
    ]
    assert len(framed) == 8
    assert {(json.dumps(one["say"]), one["level"]) for one in framed} == {
        (json.dumps({"people": ["person:owner"], "stranger": False}), "normal")
    }


@pytest.mark.integration
def test_the_plan_stores_sure_carry_gives_a_setting_with_no_say_read_back(
    tmp_path: Path,
) -> None:
    """ADR-0407 §11:1: a base before ADR-0395 reads back a task's setting and no say, and
    the head's step still gives the owner's setting normal, so the carry says so too.

    Taken over the file the release before ADR-0395 wrote (label 23, the same shape), its
    owner's task set at weak out of band, as a build at that label could write one.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-adr-0395.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        (data,) = conn.execute(
            "SELECT data FROM scheduled_tasks WHERE id = 't-owner-rule'"
        ).fetchone()
        task = {**json.loads(data), "setting_level": "weak"}
        assert task["author_person"] == "person:owner"
        assert "say" not in task
        conn.execute(
            "UPDATE scheduled_tasks SET data = ? WHERE id = 't-owner-rule'", (json.dumps(task),)
        )
        base: Records = {
            "stopped": [],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [
                json.loads(data)
                for (data,) in conn.execute("SELECT data FROM observations ORDER BY episode_id")
            ],
            **{
                f"task/{task_id}": json.loads(data)
                for task_id, data in conn.execute("SELECT id, data FROM scheduled_tasks")
            },
            **{
                f"approval/{request_id}": json.loads(data)
                for request_id, data in conn.execute("SELECT id, data FROM approval_requests")
            },
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[10](base)
    head = asyncio.run(plans.read(tmp_path))

    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    carried_task = carried["task/t-owner-rule"]
    assert isinstance(carried_task, dict)
    assert carried_task["setting_level"] == "normal"
    assert "say" not in carried_task
    assert upgrade_check.compare_records("plans", base, head) != []


@pytest.mark.integration
def test_the_plan_stores_home_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0383 §5:1: the carry from shape 7 says what the head's upgrade past 21 reads back.

    Taken over the file the previous release wrote with effect and observation records in
    it (``tests/planning/legacy``). The base's read-back is each record as that release
    exported it, which is the stored blob; carried to shape 8, every effect and every
    observation record gains the owner's domain as its home, no task or request gains
    one, and every record of it is read back by this build after the upgrade, the carry's
    home held to what the head actually reads.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-adr-0383.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [
                str(one)
                for (one,) in conn.execute(
                    "SELECT activation_id FROM stopped_activations ORDER BY activation_id"
                )
            ],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [
                json.loads(data)
                for (data,) in conn.execute("SELECT data FROM observations ORDER BY episode_id")
            ],
            **{
                f"task/{task_id}": json.loads(data)
                for task_id, data in conn.execute("SELECT id, data FROM scheduled_tasks")
            },
            **{
                f"approval/{request_id}": json.loads(data)
                for request_id, data in conn.execute("SELECT id, data FROM approval_requests")
            },
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[7](base)
    # And ADR-0393's, which reads every score back as a people set (§4:1, §4:6).
    carried = plans.carries[8](carried)
    # And ADR-0393 §4:6, §5:4's, which scores every record and marks each task
    # and request.
    carried = plans.carries[9](carried)
    head = asyncio.run(plans.read(tmp_path))

    assert plans.shape == 14  # Q2b (ADR-0418 §7:5): the addressees carry, from shape 13
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    # The head may read back more than the base did, so the carry is what holds it to
    # the owner's domain: carried to the shared things, the head reads back other.
    effect = carried["effect/effect-before-done"]
    assert isinstance(effect, dict)
    shared_home: Json = {"kind": "shared"}
    shared: Records = {**carried, "effect/effect-before-done": {**effect, "home": shared_home}}
    assert upgrade_check.compare_records("plans", shared, head) != []
    owners: Json = {"kind": "person", "id": "person:owner"}
    observations = carried["observations"]
    assert isinstance(observations, list)
    homes = [
        value.get("home")
        for key, value in carried.items()
        if key.startswith(("effect/", "task/", "approval/")) and isinstance(value, dict)
    ] + [one.get("home") for one in observations if isinstance(one, dict)]
    assert homes.count(owners) == 9 + 4
    assert homes.count(None) == 2


@pytest.mark.integration
def test_the_plan_stores_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0329 §16:10: the carry from shape 1 says what the head's upgrade reads back.

    Taken over the file the previous release wrote (``tests/planning/legacy``), so the
    carry is held to the store's real upgrade rather than to a hand-built record. The
    base's read-back is the stop records and each effect record as that release
    exported them, which is the stored blob; carried to shape 2, every record of it is
    read back by this build after the upgrade, and nothing more.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-adr-0329.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [
                str(one)
                for (one,) in conn.execute(
                    "SELECT activation_id FROM stopped_activations ORDER BY activation_id"
                )
            ],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[2](plans.carries[1](base))
    # And ADR-0393's, which reads every score back as a people set (§4:1, §4:6).
    carried = plans.carries[8](carried)
    head = asyncio.run(plans.read(tmp_path))

    assert plans.shape == 14  # Q2b (ADR-0418 §7:5): the addressees carry, from shape 13
    assert carried["observations"] == []
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []


@pytest.mark.integration
def test_the_plan_stores_finding_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """#3205 (ADR-0329 §16:1): the carry from shape 2 says what the head's upgrade reads back.

    Taken over the file the previous release wrote with observation records in it
    (``tests/planning/legacy``). The base's read-back is the stop record, the effect
    record and each observation record as that release exported them, which is the
    stored blob; carried to shape 3, every finding gains ``supply`` and ``written``
    empty, and every record of it is read back by this build after the upgrade — the
    carry's empty values held to what the head actually reads, not just tolerated.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-observation-carry.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [
                str(one) for (one,) in conn.execute("SELECT activation_id FROM stopped_activations")
            ],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [
                json.loads(data)
                for (data,) in conn.execute("SELECT data FROM observations ORDER BY episode_id")
            ],
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[2](base)
    # And ADR-0393's, which reads every score back as a people set (§4:1, §4:6).
    carried = plans.carries[8](carried)
    head = asyncio.run(plans.read(tmp_path))

    observations = carried["observations"]
    assert isinstance(observations, list)
    findings = [
        one
        for record in observations
        if isinstance(record, dict) and isinstance(record["findings"], list)
        for one in record["findings"]
    ]
    assert findings
    assert all(isinstance(one, dict) and one["supply"] is None for one in findings)
    assert all(isinstance(one, dict) and one["written"] == [] for one in findings)
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    # And the drop holds the head to no record: a head keeping the carried one differs.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), carried) != []


@pytest.mark.integration
def test_the_plan_stores_annotation_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0346 §4:5, §4:6: the carry from shape 3 says what the head's upgrade reads back.

    Taken over the file the release before ADR-0346 wrote (``tests/planning/legacy``).
    Carried to shape 4, every record gains no ``declines``, every finding no
    ``annotations``, and every outcome no ``unclear`` and nothing ``asked``, and every
    record of it is read back by this build after the upgrade.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "planning" / "legacy"
    shutil.copyfile(legacy / "plans-before-annotations.db", tmp_path / "plans.db")
    with sqlite3.connect(tmp_path / "plans.db") as conn:
        base: Records = {
            "stopped": [
                str(one) for (one,) in conn.execute("SELECT activation_id FROM stopped_activations")
            ],
            **{
                f"effect/{effect_id}": json.loads(data)
                for effect_id, data in conn.execute("SELECT id, data FROM activation_effects")
            },
            "observations": [
                json.loads(data)
                for (data,) in conn.execute("SELECT data FROM observations ORDER BY episode_id")
            ],
        }
    (plans,) = [one for one in STORES if one.name == "plans"]

    carried = plans.carries[3](base)
    # And ADR-0393's, which reads every score back as a people set (§4:1, §4:6).
    carried = plans.carries[8](carried)
    head = asyncio.run(plans.read(tmp_path))

    observations = carried["observations"]
    assert isinstance(observations, list)
    assert all(isinstance(one, dict) and one["declines"] == [] for one in observations)
    findings = [
        one
        for record in observations
        if isinstance(record, dict) and isinstance(record["findings"], list)
        for one in record["findings"]
    ]
    assert findings
    assert all(isinstance(one, dict) and one["annotations"] is None for one in findings)
    # ADR-0417 §8:3: the head's format step then drops every record, as the last carry
    # says; what the earlier steps made of the file is held to the base's own by
    # ``tests/planning/test_plan_store_earlier_steps.py``.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), head) == []
    # And the drop holds the head to no record: a head keeping the carried one differs.
    assert upgrade_check.compare_records("plans", plans.carries[11](carried), carried) != []


@pytest.mark.integration
def test_the_story_stores_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0347 §5, ADR-0417 §8:3: the carries from shape 1 say what the head reads back.

    Taken over the file the previous release wrote (``tests/memory/legacy``), with what
    that release's own reader read back from it beside it, so both halves are the
    previous release's code. Carried to shape 2, each story's current summary is kept
    at the version that wrote it and no earlier version gains text, which is what this
    build reads back after the upgrade, and nothing more.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "memory" / "legacy"
    shutil.copyfile(legacy / "stories-before-adr-0347.db", tmp_path / "stories.db")
    base = upgrade_stores.cast_records(
        json.loads((legacy / "stories-before-adr-0347.json").read_text())
    )
    (stories,) = [one for one in STORES if one.name == "stories"]

    carried = stories.carries[1](base)
    head = asyncio.run(stories.read(tmp_path))

    assert stories.shape == 4
    assert carried["position"] == 17
    trip = carried["kept/story:legacy-1"]
    assert isinstance(trip, list)
    assert [one["summary"] is None for one in trip if isinstance(one, dict)] == [
        True,
        True,
        False,
    ]
    # ADR-0417 §8:3: the head's format step then drops every record, which the later
    # carries restate, so the head reads back what they carry and nothing more.
    dropped = stories.carries[3](stories.carries[2](carried))
    assert dropped == {"position": 0}
    assert upgrade_check.compare_records("stories", dropped, head) == []
    # And the carry holds the head to no record: a head keeping one differs from it.
    kept = {**head, "kept/story:legacy-1": trip}
    assert upgrade_check.compare_records("stories", dropped, kept) != []


def test_the_story_writer_leaves_a_replaced_summary_kept(written: tuple[Path, Path]) -> None:
    """ADR-0347 §2: the writer replaces a summary, so a later build reads a kept one back.

    A story whose log holds two versions with text has a summary a later write replaced.
    """
    _, snapshot = written
    records = _records(_snapshot(snapshot), "stories")
    with_text = [
        sum(1 for one in value if isinstance(one, dict) and one["summary"] is not None)
        for key, value in records.items()
        if key.startswith("kept/") and isinstance(value, list)
    ]
    assert max(with_text) >= 2
    assert isinstance(records["position"], int)


def test_a_snapshot_format_the_head_does_not_know_fails_the_check() -> None:
    assert compare({"format": 99, "stores": {}}, {}, STORES) == [
        "the snapshot is format 99; this build reads 1"
    ]


@pytest.mark.parametrize(
    ("expected", "actual", "found"),
    [
        ({"a": 1}, {"a": 1, "b": 2}, None),
        ({"a": [1, {"b": 2}]}, {"a": [1, {"b": 2, "c": 3}]}, None),
        ({"a": 1}, {"a": True}, "/a: the base read 1, the head reads true"),
        ({"a": [1, 2]}, {"a": [1]}, "/a: the base read [1, 2], the head reads [1]"),
        ({"a": {"b": 1}}, {"a": {}}, "/a/b: the base read 1, the head reads nothing"),
        ({"a": [{"b": 1}]}, {"a": [{"b": 2}]}, "/a[0]/b: the base read 1, the head reads 2"),
        ("x", "x", None),
        (1, 1.0, "the record: the base read 1, the head reads 1.0"),
    ],
)
def test_the_head_may_read_back_more_and_nothing_else(
    expected: Json, actual: Json, found: str | None
) -> None:
    assert first_difference(expected, actual) == found


# --- what the data directory holds -------------------------------------------------------


def test_what_is_not_a_store_is_what_the_package_names(tmp_path: Path) -> None:
    """The lock, the sockets and the diagnostic record, by the package's own names (§2:2, §8)."""
    record = diagnostic_record_directory(check_settings(tmp_path), data_dir=tmp_path)
    assert record.parent == tmp_path
    assert (
        frozenset({LOCK_FILENAME, SOCKET_FILENAME, ADMIN_SOCKET_FILENAME, record.name})
        == NOT_STORES
    )


def test_coverage_names_a_store_that_left_no_file(tmp_path: Path) -> None:
    assert coverage(tmp_path, STORES[:1], NOT_STORES) == [
        "traces: no file under the data directory matches traces.db"
    ]


def test_coverage_counts_sidecars_and_skips_what_is_not_a_store(tmp_path: Path) -> None:
    for name in ("traces.db", "traces.db-wal", "traces.db-shm", "hub.lock", "diagnostics"):
        (tmp_path / name).touch()
    assert coverage(tmp_path, STORES[:1], NOT_STORES) == []


def _database_names(tree: ast.AST) -> set[str]:
    """Every literal file name ending ``.db`` in ``tree``, an f-string's fields as ``*``."""
    names: set[str] = set()
    parts = {
        id(part)
        for node in ast.walk(tree)
        if isinstance(node, ast.JoinedStr)
        for part in node.values
    }
    for node in ast.walk(tree):
        if id(node) in parts:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
        elif isinstance(node, ast.JoinedStr):
            text = "".join(
                str(part.value) if isinstance(part, ast.Constant) else "*" for part in node.values
            )
        else:
            continue
        if (
            text.endswith(".db")
            and text.replace("*", "x").replace("-", "_").replace(".", "_").isidentifier()
        ):
            names.add(text)
    return names


def test_every_database_file_the_package_names_is_a_store_the_check_covers() -> None:
    """A store that only a setting opens is caught here, where no composition opens it."""
    named: set[str] = set()
    for module in _PACKAGE.rglob("*.py"):
        named |= _database_names(ast.parse(module.read_text(), filename=str(module)))
    patterns = {pattern for store in STORES for pattern in store.files}
    assert named, "the scan found no database file names at all"
    assert named <= patterns, (
        f"{sorted(named - patterns)}: named in the package and covered by no store in "
        "scripts/upgrade_stores.py (ADR-0326 §7:3)"
    )


def test_store_names_and_files_are_distinct() -> None:
    names = [store.name for store in STORES]
    files = [pattern for store in STORES for pattern in store.files]
    assert len(set(names)) == len(names)
    assert len(set(files)) == len(files)


def test_the_check_refuses_ambient_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """An ``ASSISTANT_*`` variable could steer the composition; ``run`` clears them."""
    monkeypatch.setenv("ASSISTANT_DATA_DIR", "/elsewhere")
    assert upgrade_check.main(["read", "/nowhere", "/nowhere.json"]) == 2


def test_the_writer_refuses_a_directory_that_holds_anything(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "memory.db").touch()
    with pytest.raises(upgrade_check.CheckError, match="not empty"):
        write(tmp_path / "data", tmp_path / "snapshot.json")


def test_a_relative_keep_names_one_place_for_both_builds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The writer runs from the base's worktree, the reader from here: one absolute path."""
    monkeypatch.chdir(tmp_path)
    data, snapshot = upgrade_check._kept(Path("saved"), tmp_path / "scratch")
    assert data == tmp_path / "saved" / "data"
    assert snapshot == tmp_path / "saved" / "base-snapshot.json"
    assert data.parent.is_dir()


def _tree(root: Path, pin: bytes) -> Path:
    """A tree with the two pin modules and one vendored file."""
    for module in upgrade_check._PINS:
        (root / module).parent.mkdir(parents=True, exist_ok=True)
        (root / module).write_bytes(pin)
    (root / upgrade_check._VENDOR / "model").mkdir(parents=True)
    (root / upgrade_check._VENDOR / "model" / "weights").write_bytes(b"weights")
    return root


def test_the_base_gets_this_trees_models_only_where_both_pin_the_same(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model re-pinned here would fail the base's verification, so it is not seeded."""
    monkeypatch.setattr(upgrade_check, "_ROOT", _tree(tmp_path / "head", b"pins v2"))
    differing = tmp_path / "differing"
    for module in upgrade_check._PINS:
        (differing / module).parent.mkdir(parents=True, exist_ok=True)
        (differing / module).write_bytes(b"pins v1")
    assert upgrade_check._seed_vendor(differing) is False
    assert not (differing / upgrade_check._VENDOR).exists()
    alike = tmp_path / "alike"
    for module in upgrade_check._PINS:
        (alike / module).parent.mkdir(parents=True, exist_ok=True)
        (alike / module).write_bytes(b"pins v2")
    assert upgrade_check._seed_vendor(alike) is True
    assert (alike / upgrade_check._VENDOR / "model" / "weights").read_bytes() == b"weights"


def test_the_modules_say_what_they_are_for() -> None:
    """The two docstrings are where a lane changing a store learns what it owes."""
    assert "ADR-0326 §7:3" in (upgrade_stores.__doc__ or "")
    assert "ADR-0326 §7" in (upgrade_check.__doc__ or "")


@pytest.mark.integration
def test_the_memory_stores_channel_item_carry_is_what_its_upgrade_does(tmp_path: Path) -> None:
    """ADR-0417 §6:2: the carry from shape 11 says what the head's step past 38 reads.

    Taken over the file the base of that step wrote
    (``tests/memory/legacy/memory-before-channel-item-scores.db``). The base's read-back is
    each record as that release exported it; carried to shape 12, each channel item holding
    a text and stored with no score carries the event's trigger's score, or in a line's
    episode its version's taken together with the episode's, and the carry's values are
    held to what the head actually reads: an item given its version's score alone reads
    back other.
    """
    import shutil  # noqa: PLC0415

    legacy = Path(__file__).resolve().parents[1] / "memory" / "legacy"
    shutil.copyfile(legacy / "memory-before-channel-item-scores.db", tmp_path / "memory.db")
    exported = json.loads((legacy / "memory-before-channel-item-scores.json").read_text())
    base: Records = {f"record/{one['id']}": one for one in exported["export"]}
    (memory,) = [one for one in STORES if one.name == "memory"]

    carried = memory.carries[11](base)
    # The fixture's own embedder, which the check's settings do not share: the records as
    # the head's store reads them back, keyed as the check keys them.
    store = SqliteMemoryStore(
        traces_sink=FakeTraceSink(),
        path=tmp_path / "memory.db",
        embedder=HashingEmbedder(dimensions=8),
    )
    try:
        exported_back = asyncio.run(store.export())
    finally:
        store.close()
    records: Records = {f"record/{one.id}": to_json(one) for one in exported_back}

    assert memory.shape == 12  # BK2 (ADR-0417 §6:2): the channel items' scores, from 11
    assert upgrade_check.compare_records("memory", carried, records) == []
    # Read as plain JSON, its shape the carry's.
    line = json.loads(json.dumps(carried["record/activation:line-understood"]))
    first, _ = line["processing_record"]["understanding"]
    assert first["meaning_referents"][0]["score"] != first["score"]
    first["meaning_referents"][0]["score"] = first["score"]
    wrong: Records = {**carried, "record/activation:line-understood": line}
    assert upgrade_check.compare_records("memory", wrong, records) != []
