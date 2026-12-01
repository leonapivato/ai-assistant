"""ADR-0326 §4:2's test, for ADR-0393 §4:6 and §8:1: a notification file the base build wrote.

``tests/memory/legacy/notifications-before-adr-0393.db`` was written by the build at
``11e82df6b``, the last before the scores, through its own ``SqliteNotificationStore`` and
never by hand-built SQL: it starts from a copy of ``notifications-before-adr-0383.db``,
which that build upgraded to its label ``1``, and adds a held record of the hub's shared
things and an interruption of the owner's. Beside it, ``notifications-before-adr-0393.json``
is what that build read back, written by that code too.

No record that build wrote carries a score. The head opens a copy and upgrades it in place
through the label ``2`` to ``3``: it refuses nothing (ADR-0326 §5:1), drops nothing
(§4:4), reads every record back as that build did, and gives every record, dismissed and
interrupting ones included, its home's people as its score, set by derivation with no
instant (ADR-0393 §4:6), the shared things' people being the owner (ADR-0369 §7:1), so
none is anyone's. The preferences and the spend ledger do not move. The say and the level
the step to ``3`` writes are in columns of their own and in the candidate, never inside a
score; this test takes them back out (``notification_said``), and that step's test is
``test_notification_store_upgrade_says.py``. A build at the label ``1`` refuses the
upgraded file (ADR-0326 §5:3).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest
from notification_said import SAID_COLUMNS, unsaid_record, unsaid_row

from ai_assistant.core.errors import NotificationStoreError
from ai_assistant.core.types import PeopleSet, Placement, PlacementSetter, RecordHome, home_score
from ai_assistant.memory._episode_format import SCORE_RESERVED_NAMES
from ai_assistant.memory.notification_store import (
    HOMES_NOTIFICATION_SCHEMA_VERSION,
    NOTIFICATION_SCHEMA_VERSION,
    SCORED_NOTIFICATION_SCHEMA_VERSION,
    SqliteNotificationStore,
)
from ai_assistant.testing import FakeTraceSink

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "notifications-before-adr-0393.db"
_READ_BACK: Final = _LEGACY / "notifications-before-adr-0393.json"

#: The instant the head opens the file at: an hour after the base build wrote it.
_NOW: Final = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)

_RECORDS: Final = ("note-1", "note-2", "note-3", "note-4", "note-5")

#: The score the upgrade writes into every record (ADR-0393 §4:6).
_UPGRADED: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("PRAGMA user_version").fetchone()
    return int(version)


def _tables(path: Path) -> dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]]:
    """Every table's columns and rows, in rowid order, read out of band."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        names = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        held: dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]] = {}
        for name in names:
            cursor = conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid')  # noqa: S608 — names read from the file's own catalogue
            held[name] = (tuple(one[0] for one in cursor.description), cursor.fetchall())
    return held


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the base build wrote, so the fixture itself never changes."""
    target = tmp_path / "notifications.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqliteNotificationStore:
    return SqliteNotificationStore(
        path=path, traces_sink=FakeTraceSink(), now=lambda: _NOW, new_id=lambda: "head-1"
    )


def _previous() -> dict[str, Any]:
    loaded = json.loads(_READ_BACK.read_text())
    assert isinstance(loaded, dict)
    return loaded


def _unscored(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each record with its score, say and level taken out, each held to be the upgrade's."""
    records = [unsaid_record(one) for one in records]
    for record in records:
        assert record["placement"] == _UPGRADED.model_dump(mode="json"), record
    return [{key: one for key, one in record.items() if key != "placement"} for record in records]


def test_the_fixture_is_the_base_builds_file() -> None:
    """The file is at the home's label, its records hold no score, one is the shared things'."""
    assert _label(_FIXTURE) == HOMES_NOTIFICATION_SCHEMA_VERSION == 1
    columns, rows = _tables(_FIXTURE)["notifications"]
    assert "placement" not in columns
    assert sorted(row[0] for row in rows) == list(_RECORDS)
    homes = {row[columns.index("home_kind")] for row in rows}
    assert homes == {"person", "shared"}


def test_the_upgrades_score_is_each_home_s_people_derived_with_no_instant() -> None:
    """ADR-0393 §4:6, ADR-0369 §7:1: the owner's and the shared things' people alike."""
    assert home_score(RecordHome.owners(), at=None) == _UPGRADED
    assert home_score(RecordHome.shared(), at=None) == _UPGRADED


async def test_every_record_reads_back_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, every record scored for its home's people."""
    store = _open(legacy)
    try:
        exported = [one.model_dump(mode="json") for one in await store.export()]
        held = [one.model_dump(mode="json") for one in await store.held(limit=50)]
        preferences = (await store.preferences()).model_dump(mode="json")
    finally:
        store.close()

    previous = _previous()
    assert SCORED_NOTIFICATION_SCHEMA_VERSION == 2
    assert _label(legacy) == NOTIFICATION_SCHEMA_VERSION == 3
    assert _unscored(exported) == previous["export"]
    assert _unscored(held) == previous["held"]
    assert preferences == previous["preferences"]


async def test_no_record_is_anyone_s_after_the_upgrade(legacy: Path) -> None:
    """ADR-0393 §4:6: "No record from before the upgrade is anyone's"."""
    store = _open(legacy)
    try:
        records = await store.export()
    finally:
        store.close()

    assert len(records) == len(_RECORDS)
    assert all(one.placement == _UPGRADED for one in records)
    assert not any(one.placement.reach.is_anyone for one in records)


async def test_the_upgrade_writes_the_score_and_moves_nothing_else(legacy: Path) -> None:
    """ADR-0326 §4:4: only the records' rows change, each gaining its score."""
    before = _tables(legacy)
    _open(legacy).close()
    after = _tables(legacy)

    assert set(after) == set(before)
    for name, (columns, rows) in before.items():
        if name == "notifications":
            continue
        assert after[name] == (columns, rows), name
    columns, rows = before["notifications"]
    upgraded_columns, upgraded_rows = after["notifications"]
    assert upgraded_columns == (*columns, "placement", *SAID_COLUMNS)
    assert [unsaid_row(upgraded_columns, row) for row in upgraded_rows] == [
        (*row, _UPGRADED.model_dump_json()) for row in rows
    ]


async def test_neither_reserved_name_is_written_into_a_score(legacy: Path) -> None:
    """ADR-0393 §8:1: the score's step wrote neither reserved name; the say and the level
    are the next step's own two columns, never a member of a score."""
    _open(legacy).close()
    columns, rows = _tables(legacy)["notifications"]

    assert columns[-2:] == SAID_COLUMNS == SCORE_RESERVED_NAMES
    for row in rows:
        assert not set(SCORE_RESERVED_NAMES) & set(json.loads(row[columns.index("placement")]))


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the file at ``2`` is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)
    _open(legacy).close()

    assert _tables(legacy) == once
    assert _label(legacy) == NOTIFICATION_SCHEMA_VERSION


async def test_a_record_whose_home_does_not_read_is_left_unscored_and_refused(
    legacy: Path,
) -> None:
    """ADR-0383 §5:3: a row with no readable home is given no score, never anyone's."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("UPDATE notifications SET home_kind = 'nobody' WHERE id = 'note-2'")
        conn.commit()

    store = _open(legacy)
    try:
        columns, rows = _tables(legacy)["notifications"]
        scores = {row[0]: row[columns.index("placement")] for row in rows}
        assert scores["note-2"] is None
        assert {one for key, one in scores.items() if key != "note-2"} == {
            _UPGRADED.model_dump_json()
        }
        with pytest.raises(NotificationStoreError, match="corrupt"):
            await store.export()
    finally:
        store.close()


async def test_a_held_record_with_no_score_is_corrupt_never_anyone_s(legacy: Path) -> None:
    """ADR-0393 §4:2: a row whose score is missing is refused as corrupt."""
    _open(legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("UPDATE notifications SET placement = NULL WHERE id = 'note-4'")
        conn.commit()

    store = _open(legacy)
    try:
        with pytest.raises(NotificationStoreError, match="score"):
            await store.get("note-4")
    finally:
        store.close()


def test_an_upgrade_that_fails_leaves_the_file_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade completes or leaves the file as it found it.

    The column is added and every record but the last scored before the last record's
    score is refused, so only a rollback of the whole step leaves the file as it was; once
    nothing refuses, a later open completes it.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_last_score BEFORE UPDATE ON notifications "
            "WHEN OLD.id = 'note-5' BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(NotificationStoreError):
        _open(legacy)

    assert _tables(legacy) == before
    assert _label(legacy) == HOMES_NOTIFICATION_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER refuse_the_last_score")
        conn.commit()
    _open(legacy).close()
    assert _label(legacy) == NOTIFICATION_SCHEMA_VERSION
    columns, rows = _tables(legacy)["notifications"]
    assert {row[columns.index("placement")] for row in rows} == {_UPGRADED.model_dump_json()}


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: a build writing ``1`` refuses ``2``, as this one refuses ``3``.

    The earlier build's own check admits only ``0`` and ``1``, so it refuses a file at
    ``2``; this build, at ``2``, refuses the label above it the same way, untouched.
    """
    _open(legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {NOTIFICATION_SCHEMA_VERSION + 1}")
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(
        NotificationStoreError, match=f"schema version {NOTIFICATION_SCHEMA_VERSION + 1}"
    ):
        _open(legacy)

    assert _tables(legacy) == before
