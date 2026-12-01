"""ADR-0326 §4:2's test, for ADR-0393 §4:6 and §5:4: a plan file the previous release wrote.

``tests/planning/legacy/plans-before-scores.db`` was written by the previous release's own
``SqlitePlanStore`` (the build at ``04b0142a2``, at the label ``22``), through its public
members alone and never by hand-built SQL, from a copy of ``plans-before-adr-0393.db``
(whose one observation record the build at ``2db70e693`` wrote, its findings' scores in
the two stored words). It holds: two effect records written alone, the owner's call and a
message of the shared things, finished, and six more claimed with three tasks and three
requests; two observation records, the owner's and the shared things'; three tasks, the
owner's rule the person set, the assistant's one-off and a guest's; and three requests,
the owner's pending, the owner's approved with a card, and a guest's.

No record that build wrote carries a score of its own, which every one this build writes
does (§4:2), and no task or request a mark (§5:4), so the label moves to 23. The head opens
a copy and upgrades it in place: every effect, observation, task and request gets its
home's people as its score, set by derivation with no instant, so none is anyone's
(§4:6); each task and request gets the person it is for as its mark (§5:4's last limb), a
guest's task its guest; each finding's score is respelled from its word to its people set,
keeping its setter and instant; nothing is written into the say or the level (§8:1); and
every other byte stays. A file it cannot carry so is refused and left as it was found.
"""

from __future__ import annotations

import copy
import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
from record_scores import scored, unscored

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationEffect,
    ApprovalRequest,
    Memory,
    ObservationRecord,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    Say,
    ScheduledTask,
    Sureness,
    home_people,
    home_score,
)
from ai_assistant.planning import SqlitePlanStore, sqlite_store
from ai_assistant.testing import OWNERS_SCORE

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-scores.db"
_NOW: Final = datetime(2026, 11, 29, 13, tzinfo=UTC)
_GUEST: Final = "person:guest"

#: Each scored table, its key column, its blob's column, and the type a blob decodes as.
_TABLES: Final[dict[str, tuple[str, type[Any]]]] = {
    "activation_effects": ("id", ActivationEffect),
    "observations": ("episode_id", ObservationRecord),
    "scheduled_tasks": ("id", ScheduledTask),
    "approval_requests": ("id", ApprovalRequest),
}


def _now() -> datetime:
    return _NOW


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqlitePlanStore:
    return SqlitePlanStore(path=path, now=_now)


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _blobs(path: Path, table: str) -> dict[str, dict[str, Any]]:
    """Each row's blob of ``table``, decoded, by its key."""
    key, _ = _TABLES[table]
    with sqlite3.connect(path) as conn:
        rows = conn.execute(f"SELECT {key}, data FROM {table}").fetchall()  # noqa: S608 — constants only
    return {str(one): json.loads(str(data)) for one, data in rows}


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table's rows, its blob left out, read out of band and in a fixed order."""
    with sqlite3.connect(path) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        held: dict[str, list[tuple[Any, ...]]] = {}
        for table in tables:
            columns = [str(row[1]) for row in conn.execute(f"PRAGMA table_info('{table}')")]
            kept = ", ".join(one for one in columns if one != "data")
            held[table] = sorted(
                conn.execute(f"SELECT {kept} FROM {table}").fetchall(),  # noqa: S608 — names read from the file's own catalogue
                key=repr,
            )
    return held


def _home(
    record: ActivationEffect | ObservationRecord | ScheduledTask | ApprovalRequest,
) -> RecordHome:
    if isinstance(record, (ScheduledTask, ApprovalRequest)):
        return RecordHome.person(record.person)
    return record.home


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 22, holding every kind of record that release wrote, none with a score."""
    assert _label(_FIXTURE) == "22"
    counts = {table: len(_blobs(_FIXTURE, table)) for table in _TABLES}
    assert counts == {
        "activation_effects": 8,
        "observations": 2,
        "scheduled_tasks": 3,
        "approval_requests": 3,
    }
    for table in _TABLES:
        for blob in _blobs(_FIXTURE, table).values():
            assert "placement" not in blob
            assert "mark" not in blob
    persons = {blob["person"] for blob in _blobs(_FIXTURE, "scheduled_tasks").values()}
    assert persons == {"person:owner", _GUEST}
    homes = {blob["home"]["kind"] for blob in _blobs(_FIXTURE, "activation_effects").values()}
    assert homes == {"person", "shared"}


async def test_every_record_reads_back_as_the_previous_release_wrote_it_scored(
    legacy: Path,
) -> None:
    """§4:4 of ADR-0326, §4:6: each record reads back whole, with the step's fields alone."""
    before = {table: _blobs(legacy, table) for table in _TABLES}
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    assert _label(legacy) == "23"
    read = {
        "activation_effects": {one.id: one for one in export.activation_effects},
        "observations": {one.episode: one for one in export.observations},
        "scheduled_tasks": {one.id: one for one in export.scheduled_tasks},
        "approval_requests": {one.id: one for one in export.approval_requests},
    }
    for table, (_, kind) in _TABLES.items():
        expected = {key: _decoded(kind, scored(blob)) for key, blob in before[table].items()}
        assert read[table] == expected, table


def _decoded(kind: type[Any], blob: dict[str, Any]) -> object:
    """A blob as the store must read it back: an observation's framed memories, stored
    without a say and a level, take ADR-0395 §3's last row, stated here from the ADR (the
    owner's say; weak where the memory rests on outside content, lowering nothing
    otherwise) and never by the store's own decoder."""
    if kind is not ObservationRecord:
        return kind.model_validate(blob)
    held = copy.deepcopy(blob)
    for finding in held.get("findings", ()):
        for one in finding.get("framed", ()):
            memory = one["memory"]
            assert "say" not in memory
            assert "level" not in memory
            said = {"say": Say.owner(), "level": LOWERS_NOTHING}
            outside = Memory.model_validate({**memory, **said}).rests_on_outside_content
            one["memory"] = {
                **memory,
                **said,
                "level": Sureness.WEAK if outside else LOWERS_NOTHING,
            }
    return ObservationRecord.model_validate(held)


async def test_no_record_from_before_is_anyone_s(legacy: Path) -> None:
    """§4:6: every record's score is its home's people, set by derivation with no instant."""
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    records: tuple[ActivationEffect | ObservationRecord | ScheduledTask | ApprovalRequest, ...] = (
        *export.activation_effects,
        *export.observations,
        *export.scheduled_tasks,
        *export.approval_requests,
    )
    assert len(records) == 16
    for record in records:
        assert not record.placement.reach.is_anyone
        assert record.placement == Placement(
            reach=home_people(_home(record)), set_by=PlacementSetter.DERIVED, set_at=None
        )
    shared = [one for one in export.activation_effects if one.home == RecordHome.shared()]
    assert shared
    assert all(one.placement.reach == PeopleSet.owner() for one in shared)


async def test_an_old_task_and_request_are_marked_for_the_person_each_is_for(
    legacy: Path,
) -> None:
    """§5:4's last limb: a task or a request written before the mark reads as its person's."""
    store = _open(legacy)
    try:
        export = await store.export()
    finally:
        store.close()

    marked: tuple[ScheduledTask | ApprovalRequest, ...] = (
        *export.scheduled_tasks,
        *export.approval_requests,
    )
    assert {one.id: one.mark for one in marked} == {
        one.id: PeopleSet.named(people=(one.person,)) for one in marked
    }
    guests = [one for one in marked if one.person == _GUEST]
    assert len(guests) == 2
    assert all(one.mark == PeopleSet.named(people=(_GUEST,)) for one in guests)


async def test_a_findings_scores_are_respelled_with_their_setters_and_instants(
    legacy: Path,
) -> None:
    """The coordinator's ruling on PR #3810: the two stored words become people sets."""
    episode = "activation:act-before-0393"
    held = _blobs(legacy, "observations")[episode]
    _open(legacy).close()
    after = _blobs(legacy, "observations")[episode]

    for was, now in zip(held["findings"], after["findings"], strict=True):
        if was["supply"] is None:
            assert now["supply"] is None
        else:
            assert {k: v for k, v in now["supply"].items() if k != "reach"} == {
                k: v for k, v in was["supply"].items() if k != "reach"
            }
            assert now["supply"]["reach"] == _set_of(was["supply"]["reach"])
        for one_was, one_now in zip(was["framed"], now["framed"], strict=True):
            placed_was = one_was["memory"]["placement"]
            placed_now = one_now["memory"]["placement"]
            assert placed_now["set_by"] == placed_was["set_by"]
            assert placed_now["set_at"] == placed_was["set_at"]
            assert placed_now["reach"] == _set_of(placed_was["reach"])
        # An annotation's narrowing keeps its one word in both builds.
        if was.get("annotations"):
            assert now["annotations"] == was["annotations"]


def _set_of(word: str) -> object:
    people = {"anyone": PeopleSet.anyone(), "owner": PeopleSet.owner()}[word]
    return people.model_dump(mode="json")


async def test_the_upgrade_writes_the_score_and_moves_nothing_else(legacy: Path) -> None:
    """§4:4 of ADR-0326: every column of every row, and every other byte of a blob, stays."""
    before_rows = _rows(legacy)
    before = {table: _blobs(legacy, table) for table in _TABLES}
    _open(legacy).close()

    after_rows = _rows(legacy)
    assert {k: v for k, v in after_rows.items() if k != "meta"} == {
        k: v for k, v in before_rows.items() if k != "meta"
    }
    for table in _TABLES:
        after = _blobs(legacy, table)
        assert {key: unscored(blob) for key, blob in after.items()} == before[table], table


async def test_the_reserved_names_are_written_into_nowhere(legacy: Path) -> None:
    """§8:1: the say and the level are reserved beside each score by name alone."""
    assert sqlite_store.SCORE_RESERVED_NAMES == ("say", "level")
    store = _open(legacy)
    try:
        await store.write_observation(
            ObservationRecord.model_validate(
                {
                    "episode": "activation:act-after",
                    "home": RecordHome.owners(),
                    "placement": OWNERS_SCORE,
                    "state": "skipped",
                }
            ),
            expected_revision=0,
        )
    finally:
        store.close()
    for table in _TABLES:
        for blob in _blobs(legacy, table).values():
            assert "placement" in blob
            assert not set(blob) & set(sqlite_store.SCORE_RESERVED_NAMES), blob


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the upgraded file is opened as it stands."""
    _open(legacy).close()
    once = {table: _blobs(legacy, table) for table in _TABLES}
    _open(legacy).close()

    assert {table: _blobs(legacy, table) for table in _TABLES} == once
    assert _label(legacy) == "23"


async def test_an_older_build_refuses_the_upgraded_file(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §5:3: the previous release reads 22 and upgrades 12 to 21, so it refuses 23.

    The previous release's open is this one with its two labels: the same refusal of a
    label newer than its own, which the head's open has not changed.
    """
    _open(legacy).close()
    monkeypatch.setattr(sqlite_store, "_SCHEMA_VERSION", 22)
    monkeypatch.setattr(sqlite_store, "_UPGRADABLE", tuple(range(12, 22)))

    with pytest.raises(PlanningError, match="newer than this code reads"):
        _open(legacy)


@pytest.mark.parametrize(
    ("table", "key", "change"),
    [
        ("activation_effects", "eff-call", {"placement": {"reach": "anyone"}}),
        ("scheduled_tasks", "t-owner-once", {"mark": None}),
        ("approval_requests", "r-guest", {"say": "x"}),
        ("scheduled_tasks", "t-guest", {"person": 7}),
        ("activation_effects", "eff-message", {"home": {"kind": "nobody", "id": None}}),
    ],
    ids=["a-score-already", "a-mark-already", "a-reserved-name", "no-person", "no-home"],
)
async def test_a_record_no_earlier_release_wrote_is_refused_and_the_file_left_as_it_was(
    legacy: Path, table: str, key: str, change: dict[str, Any]
) -> None:
    """ADR-0326 §5:1, §4:3: damage is refused, never scored as anyone's, and nothing moves."""
    column, _ = _TABLES[table]
    blob = {**_blobs(legacy, table)[key], **change}
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            f"UPDATE {table} SET data = ? WHERE {column} = ?",  # noqa: S608 — constants only
            (json.dumps(blob), key),
        )
    before = {one: _blobs(legacy, one) for one in _TABLES}

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "22"
    assert {one: _blobs(legacy, one) for one in _TABLES} == before


async def test_a_findings_score_no_release_wrote_is_refused(legacy: Path) -> None:
    """A finding's reach that is neither stored word is damage, refused, nothing moved."""
    episode = "activation:act-before-0393"
    blob = _blobs(legacy, "observations")[episode]
    blob["findings"][0]["supply"]["reach"] = "the household"
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE observations SET data = ? WHERE episode_id = ?", (json.dumps(blob), episode)
        )

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "22"


async def test_writes_after_the_upgrade_carry_their_scores_and_marks(legacy: Path) -> None:
    """The upgraded file takes this build's records, and a task's changes keep its mark."""
    store = _open(legacy)
    try:
        await store.cancel_scheduled_task("t-owner-once")
        (task,) = await store.scheduled_tasks(["t-owner-once"])
        assert task.mark == PeopleSet.owner()
        assert task.placement == home_score(RecordHome.owners(), at=None)
    finally:
        store.close()
