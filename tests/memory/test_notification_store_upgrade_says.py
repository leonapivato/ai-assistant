"""ADR-0326 §4:2's test, for ADR-0395 §4:5 and §3's last row: a notification file the base
build wrote, before the say and the level.

``tests/memory/legacy/notifications-before-adr-0395.db`` was written by the build at
``92a0ad66f``, the last before this step, through its own ``SqliteNotificationStore`` and
never by hand-built SQL: it starts from a copy of ``notifications-before-adr-0393.db``,
which that build upgraded to the label ``2``, and adds an interruption of the owner's (a
flight, ``note-6``) and a held record of the hub's shared things (a package, ``note-7``),
and dismisses the parcel (``note-2``). Beside it, ``notifications-before-adr-0395.json`` is
what that build read back, written by that code too.

The head opens a copy and upgrades it in place to ``3``: it refuses nothing (ADR-0326
§5:1), drops nothing (§4:4), reads every record back as that build did, and gives every
record, dismissed, dropped and interrupting ones included, and the candidate it holds, its
home's people's say, the owner's for the owner's domain and the shared things alike, never
a stranger's (ADR-0391 §2:4), and lowering nothing: no record here carries a mark of
resting on outside content. One log event gives the counts (ADR-0395 §6:3). A build at the
label ``2`` refuses the upgraded file (ADR-0326 §5:3).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import pytest
import structlog
from notification_said import SAID_COLUMNS, unsaid_record, unsaid_row

from ai_assistant.core.errors import NotificationStoreError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    DataTier,
    NotificationCandidate,
    NotificationCondition,
    NotificationDispositionKind,
    RecordHome,
    Say,
    Sureness,
    home_say,
)
from ai_assistant.memory.notification_store import (
    NOTIFICATION_SCHEMA_VERSION,
    SCORED_NOTIFICATION_SCHEMA_VERSION,
    SqliteNotificationStore,
)
from ai_assistant.testing import OWNERS_SCORE, FakeNotificationPolicy, FakeTraceSink

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "notifications-before-adr-0395.db"
_READ_BACK: Final = _LEGACY / "notifications-before-adr-0395.json"

#: The file before the scores, which the head carries through both steps.
_UNSCORED: Final = _LEGACY / "notifications-before-adr-0393.db"

#: The instant the head opens the file at: an hour after the base build wrote it.
_NOW: Final = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)

_RECORDS: Final = ("note-1", "note-2", "note-3", "note-4", "note-5", "note-6", "note-7")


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


def test_the_fixture_is_the_base_builds_file() -> None:
    """The file is at the scores' label, its records carry no say or level, and both the
    owner's domain and the shared things are among their homes."""
    assert _label(_FIXTURE) == SCORED_NOTIFICATION_SCHEMA_VERSION == 2
    columns, rows = _tables(_FIXTURE)["notifications"]
    assert not set(SAID_COLUMNS) & set(columns)
    assert sorted(row[0] for row in rows) == list(_RECORDS)
    assert {row[columns.index("home_kind")] for row in rows} == {"person", "shared"}
    for row in rows:
        assert not set(SAID_COLUMNS) & set(json.loads(row[columns.index("candidate")]))


def test_the_upgrade_s_say_is_each_home_s_people_s_the_owner_s() -> None:
    """ADR-0395 §3's last row, ADR-0391 §2:4: the owner's domain and the shared things alike."""
    assert home_say(RecordHome.owners()) == Say.owner()
    assert home_say(RecordHome.shared()) == Say.owner()


async def test_every_record_reads_back_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped; every record and its candidate the owner's
    say, lowering nothing."""
    store = _open(legacy)
    try:
        exported = await store.export()
        held = await store.held(limit=50)
        preferences = (await store.preferences()).model_dump(mode="json")
    finally:
        store.close()

    previous = _previous()
    assert _label(legacy) == NOTIFICATION_SCHEMA_VERSION == 3
    assert [unsaid_record(one.model_dump(mode="json")) for one in exported] == previous["export"]
    assert [unsaid_record(one.model_dump(mode="json")) for one in held] == previous["held"]
    assert preferences == previous["preferences"]
    for record in exported:
        assert (record.say, record.level) == (Say.owner(), LOWERS_NOTHING)
        assert (record.candidate.say, record.candidate.level) == (Say.owner(), LOWERS_NOTHING)


async def test_no_record_is_given_a_stranger_s_say_or_any_level(legacy: Path) -> None:
    """ADR-0391 §2:4: a record from before is its home's people's, never a stranger's."""
    store = _open(legacy)
    try:
        records = await store.export()
    finally:
        store.close()

    assert len(records) == len(_RECORDS)
    assert not any(isinstance(one.say, Say) and one.say.stranger for one in records)
    assert not any(isinstance(one.level, Sureness) for one in records)


async def test_the_upgrade_adds_the_two_columns_and_moves_no_other_byte(legacy: Path) -> None:
    """ADR-0326 §4:4: only the records' rows change, each gaining its say and level and its
    candidate the same two members; the preferences and the spend ledger stay."""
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
    assert upgraded_columns == (*columns, *SAID_COLUMNS)
    assert [unsaid_row(upgraded_columns, row) for row in upgraded_rows] == rows


async def test_the_upgrade_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§6:3, §6:4: the store, and by kind of record how many it gave weak and how many
    lowers nothing; no text, no words and no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert events == [
        {
            "event": "store_said_upgraded",
            "log_level": "info",
            "store": "notifications",
            "weak": {},
            "lowers_nothing": {"notification": 7},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event


async def test_the_steps_chain_from_the_file_before_the_scores(tmp_path: Path) -> None:
    """ADR-0326 §4:5: a file at the home's label is carried through ``2`` to ``3``."""
    target = tmp_path / "notifications.db"
    shutil.copyfile(_UNSCORED, target)

    with structlog.testing.capture_logs() as logs:
        store = _open(target)
    try:
        records = await store.export()
    finally:
        store.close()

    assert _label(target) == NOTIFICATION_SCHEMA_VERSION
    assert {(one.say, one.level) for one in records} == {(Say.owner(), LOWERS_NOTHING)}
    [event] = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert event["lowers_nothing"] == {"notification": 5}


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the file at ``3`` is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert _tables(legacy) == once
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_an_upgraded_record_still_speaks_for_its_key(legacy: Path) -> None:
    """ADR-0215 §2: the flight's record suppresses its key across the upgrade, though the
    candidate a calendar entry now makes is a stranger's at none and the record the owner's.
    The duplicate lookup reads the key alone."""
    store = _open(legacy)
    try:
        again = NotificationCandidate(
            candidate_key="flight",
            producer="upcoming",
            notification_class="calendar",
            summary="About flight.",
            noticed_at=_NOW - timedelta(minutes=1),
            expires_at=_NOW + timedelta(days=20),
            confidence=0.8,
            sensitivity=DataTier.PERSONAL,
            say=Say.a_stranger(),
            level=Sureness.NONE,
        )
        ruling = await store.admit(
            again, home=RecordHome.owners(), policy=FakeNotificationPolicy(), placement=OWNERS_SCORE
        )
        record = await store.get("note-6")
    finally:
        store.close()

    assert ruling.kind is NotificationDispositionKind.DROP
    assert ruling.reason is NotificationCondition.DUPLICATE
    assert record is not None
    assert (record.say, record.level) == (Say.owner(), LOWERS_NOTHING)


async def test_a_record_whose_home_does_not_read_is_left_without_and_refused(
    legacy: Path,
) -> None:
    """A row with no readable home is given no say, never anyone's, and its candidate is
    left as it was, for the read to refuse as corrupt (ADR-0383 §5:3)."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("UPDATE notifications SET home_kind = 'nobody' WHERE id = 'note-2'")
        conn.commit()
    before = {row[0]: row for row in _tables(legacy)["notifications"][1]}

    store = _open(legacy)
    try:
        columns, rows = _tables(legacy)["notifications"]
        by_id = {row[0]: row for row in rows}
        assert by_id["note-2"][-2:] == (None, None)
        at = columns.index("candidate")
        assert by_id["note-2"][at] == before["note-2"][at]
        with pytest.raises(NotificationStoreError, match="corrupt"):
            await store.export()
    finally:
        store.close()


@pytest.mark.parametrize(
    "damage",
    [
        (
            "past-the-digit-limit",
            lambda stored: stored.replace('"confidence":0.8', '"confidence":' + "9" * 5000),
        ),
        (
            "already-said",
            lambda stored: json.dumps(
                {
                    **json.loads(stored),
                    "say": Say.owner().model_dump(mode="json"),
                    "level": "strong",
                }
            ),
        ),
    ],
    ids=lambda damage: damage[0],
)
async def test_a_candidate_no_earlier_build_wrote_is_left_without_and_refused(
    legacy: Path, damage: tuple[str, Any]
) -> None:
    """A candidate past the JSON parser's digit limit, or already holding a say and a
    level, is no candidate an earlier build wrote: opening is no fault, the record is given
    neither, and the read refuses it as corrupt."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        (stored,) = conn.execute(
            "SELECT candidate FROM notifications WHERE id = 'note-3'"
        ).fetchone()
        damaged = damage[1](stored)
        assert damaged != stored
        conn.execute("UPDATE notifications SET candidate = ? WHERE id = 'note-3'", (damaged,))
        conn.commit()

    store = _open(legacy)
    try:
        columns, rows = _tables(legacy)["notifications"]
        row = {one[0]: one for one in rows}["note-3"]
        assert row[-2:] == (None, None)
        assert row[columns.index("candidate")] == damaged
        with pytest.raises(NotificationStoreError):
            await store.get("note-3")
        assert await store.get("note-1") is not None
    finally:
        store.close()


async def test_a_record_with_no_say_is_corrupt_never_anyone_s(legacy: Path) -> None:
    """ADR-0395 §4:1: a row whose say or level is missing is refused, never read as one."""
    _open(legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("UPDATE notifications SET say = NULL WHERE id = 'note-4'")
        conn.execute("UPDATE notifications SET level = 'unsure' WHERE id = 'note-5'")
        conn.commit()

    store = _open(legacy)
    try:
        with pytest.raises(NotificationStoreError, match="say"):
            await store.get("note-4")
        with pytest.raises(NotificationStoreError, match="corrupt"):
            await store.get("note-5")
    finally:
        store.close()


def test_an_upgrade_that_fails_leaves_the_file_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade completes or leaves the file as it found it.

    The columns are added and every record but the last written before the last record's
    write is refused, so only a rollback of the whole step leaves the file as it was; once
    nothing refuses, a later open completes it.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_last_say BEFORE UPDATE ON notifications "
            "WHEN OLD.id = 'note-7' BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(NotificationStoreError):
        _open(legacy)

    assert _tables(legacy) == before
    assert _label(legacy) == SCORED_NOTIFICATION_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER refuse_the_last_say")
        conn.commit()
    _open(legacy).close()
    assert _label(legacy) == NOTIFICATION_SCHEMA_VERSION


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the base build admits ``0``, ``1`` and ``2``, so it refuses ``3``.

    Its check is this one's with its labels: a file under any label it does not know is
    refused before anything is written. This build refuses the label above its own the same
    way, leaving it untouched.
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


def test_a_new_file_is_made_at_the_label_with_the_two_columns(tmp_path: Path) -> None:
    """A file no build wrote is made at this layout, the say and the level last."""
    path = tmp_path / "notifications.db"
    _open(path).close()

    assert _label(path) == NOTIFICATION_SCHEMA_VERSION
    columns, rows = _tables(path)["notifications"]
    assert columns[-2:] == SAID_COLUMNS
    assert rows == []
