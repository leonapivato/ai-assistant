"""ADR-0326 §4:2's test, for ADR-0417 §8:3: notification and outbox files earlier builds wrote.

``tests/memory/legacy/notifications-before-adr-0417.db`` and ``outbox-before-adr-0417.db``
were written by the build at ``0fbb79a5e``, the format step's base, at the labels ``3`` and
``1``, through its own ``SqliteNotificationStore`` and ``SqliteNotificationOutbox`` and never
by hand-built SQL: standing settings with a quiet window, a class's reach and a budget; an
interruption, a held record of a stranger's say, a dismissed record of the shared things, and
a spent unit of budget; an outbox with an entry queued and an entry leased. Beside each, a
``.json`` holds that build's read-back of the file, written by that code too. The files
earlier releases wrote at the earlier labels, kept beside this test, are opened here as well.

The head opens a copy of each and upgrades it in place to its new label (ADR-0417 §8:2),
every earlier step running first, in order (§8:8). Under the owner's ruling recorded on
issue #3998 (§8:6), every record is dropped and the store left as its code first creates it
(§8:3): no held record, the settings' shipped defaults and no spent unit; no queued entry
and counters starting where a new outbox's do. Each then takes a read and a write after a
reopen, and the step completes whole or leaves the file as it was (ADR-0326 §4:3).

What each earlier step carried is no longer read back by any build from this one on: the
format step drops it in the same transaction, so the tests that pinned those steps' shapes
are replaced by this one, which runs each over the file its release wrote, and by
``test_notification_stores_earlier_steps.py``, which stops the chain before the drop and
holds each step to what the base build wrote (§8:8).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest

from ai_assistant.core.errors import NotificationOutboxError, NotificationStoreError
from ai_assistant.core.types import (
    DataTier,
    NotificationCandidate,
    NotificationDispositionKind,
    NotificationEnqueue,
    NotificationPreferences,
    rule_score,
    scores_together,
)
from ai_assistant.memory.notification_outbox import (
    OUTBOX_SCHEMA_VERSION,
    SAID_OUTBOX_SCHEMA_VERSION,
    SqliteNotificationOutbox,
)
from ai_assistant.memory.notification_policy import DefaultNotificationPolicy
from ai_assistant.memory.notification_store import (
    NOTIFICATION_SCHEMA_VERSION,
    SAID_NOTIFICATION_SCHEMA_VERSION,
    SqliteNotificationStore,
)
from ai_assistant.testing import FakeTraceSink
from ai_assistant.testing.scores import OWNERS_SCORE, OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Iterator

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_NOTIFICATIONS: Final = _LEGACY / "notifications-before-adr-0417.db"
_OUTBOX: Final = _LEGACY / "outbox-before-adr-0417.db"

#: Every notification file an earlier release wrote that the tree keeps, by the label it
#: holds; the format step's base's last.
_EARLIER_NOTIFICATIONS: Final = {
    "before-adr-0383": (_LEGACY / "notifications-before-adr-0383.db", 0),
    "before-adr-0393": (_LEGACY / "notifications-before-adr-0393.db", 1),
    "before-adr-0395": (_LEGACY / "notifications-before-adr-0395.db", 2),
    "before-adr-0417": (_NOTIFICATIONS, 3),
}
_EARLIER_OUTBOXES: Final = {
    "before-adr-0395": (_LEGACY / "outbox-before-adr-0395.db", 0),
    "before-adr-0417": (_OUTBOX, 1),
}

#: The labels this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
_NOTIFICATIONS_LABEL: Final = 4
_OUTBOX_LABEL: Final = 2

_NOTIFICATION_TABLES: Final = (
    "notifications",
    "notification_preferences",
    "notification_interruptions",
)
_OUTBOX_TABLES: Final = ("outbox", "outbox_counters")

_NOW: Final = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("PRAGMA user_version").fetchone()
    return int(version)


def _schema(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(
            conn.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )


def _rows(path: Path, tables: tuple[str, ...]) -> dict[str, list[tuple[Any, ...]]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            table: conn.execute(f"SELECT * FROM {table}").fetchall()  # noqa: S608 — names are this test's constants
            for table in tables
        }


def _every_row(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table the file holds, by the table, the file's own list of them."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {
            table: sorted(conn.execute(f'SELECT * FROM "{table}"').fetchall())  # noqa: S608 — names the file itself lists
            for table in tables
        }


def _with_retired_records(path: Path) -> None:
    """Plant a populated table no build of the store made, as a file altered by hand holds."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE retired_records(id TEXT PRIMARY KEY, data TEXT)")
        conn.execute("INSERT INTO retired_records VALUES ('r-1', 'a record no build reads')")
        conn.commit()


def _copy(tmp_path: Path, source: Path, name: str) -> Path:
    """A copy of a file an earlier build wrote, so the fixture itself never changes."""
    target = tmp_path / name
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _store(path: Path) -> SqliteNotificationStore:
    return SqliteNotificationStore(path=path, traces_sink=FakeTraceSink(), now=lambda: _NOW)


@contextlib.contextmanager
def _outbox(path: Path, records: Path) -> Iterator[SqliteNotificationOutbox]:
    store = _store(records)
    try:
        outbox = SqliteNotificationOutbox(
            path=path,
            records=store,
            lease=timedelta(minutes=5),
            max_entries=50,
            max_bytes=1_000_000,
            candidate_ceiling=100_000,
            now=lambda: _NOW,
        )
        try:
            yield outbox
        finally:
            outbox.close()
    finally:
        store.close()


def _candidate(key: str) -> NotificationCandidate:
    return NotificationCandidate(
        candidate_key=key,
        producer="upcoming",
        notification_class="calendar",
        summary=f"About {key}.",
        noticed_at=_NOW - timedelta(minutes=5),
        expires_at=_NOW + timedelta(days=1),
        confidence=0.8,
        sensitivity=DataTier.PERSONAL,
        score=OWNERS_STAMPS,
    )


@pytest.fixture
def notifications(tmp_path: Path) -> Path:
    """A copy of the notification file the format step's base wrote."""
    return _copy(tmp_path, _NOTIFICATIONS, "notifications.db")


@pytest.fixture
def outbox(tmp_path: Path) -> Path:
    """A copy of the outbox file the format step's base wrote."""
    return _copy(tmp_path, _OUTBOX, "outbox.db")


def test_the_base_build_wrote_every_kind_of_record() -> None:
    """The fixtures hold what the step drops, as the base read them."""
    written = json.loads(_NOTIFICATIONS.with_suffix(".json").read_text())
    queued = json.loads(_OUTBOX.with_suffix(".json").read_text())
    assert _label(_NOTIFICATIONS) == SAID_NOTIFICATION_SCHEMA_VERSION == 3
    assert _label(_OUTBOX) == SAID_OUTBOX_SCHEMA_VERSION == 1
    assert written["rulings"] == ["interrupt", "hold", "hold"]
    assert len(written["export"]) == 3
    assert written["preferences"] != NotificationPreferences().model_dump(mode="json")
    assert sorted(queued["entries"]) == ["dentist", "train"]
    assert queued["leased"] == "dentist"
    rows = _rows(_NOTIFICATIONS, _NOTIFICATION_TABLES)
    assert len(rows["notification_interruptions"]) == 1
    assert len(_rows(_OUTBOX, _OUTBOX_TABLES)["outbox"]) == 2


@pytest.mark.parametrize("earlier", list(_EARLIER_NOTIFICATIONS), ids=list(_EARLIER_NOTIFICATIONS))
async def test_the_notification_upgrade_drops_every_record(tmp_path: Path, earlier: str) -> None:
    """§8:3: no held record, the shipped settings and no spent unit; earlier steps first."""
    source, label = _EARLIER_NOTIFICATIONS[earlier]
    path = _copy(tmp_path, source, "notifications.db")
    assert _label(path) == label

    store = _store(path)
    try:
        exported = await store.export()
        preferences = await store.preferences()
    finally:
        store.close()

    assert _label(path) == _NOTIFICATIONS_LABEL == NOTIFICATION_SCHEMA_VERSION
    assert exported == []
    assert preferences == NotificationPreferences()
    assert _rows(path, _NOTIFICATION_TABLES) == {table: [] for table in _NOTIFICATION_TABLES}


@pytest.mark.parametrize("earlier", list(_EARLIER_OUTBOXES), ids=list(_EARLIER_OUTBOXES))
async def test_the_outbox_upgrade_drops_every_entry(tmp_path: Path, earlier: str) -> None:
    """§8:3: no queued or leased entry, and the counters a new outbox starts at."""
    source, label = _EARLIER_OUTBOXES[earlier]
    path = _copy(tmp_path, source, "outbox.db")
    assert _label(path) == label

    with _outbox(path, tmp_path / "notifications.db") as opened:
        claimed = await opened.claim()

    assert _label(path) == _OUTBOX_LABEL == OUTBOX_SCHEMA_VERSION
    assert claimed is None
    assert _rows(path, _OUTBOX_TABLES) == {"outbox": [], "outbox_counters": [(1, 1, 1)]}


async def test_the_upgraded_files_are_as_each_store_first_creates_them(
    notifications: Path, outbox: Path, tmp_path: Path
) -> None:
    """§8:3: every table and index as a new store's."""
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    with _outbox(fresh / "outbox.db", fresh / "notifications.db"):
        pass
    with _outbox(outbox, notifications):
        pass

    assert _schema(notifications) == _schema(fresh / "notifications.db")
    assert _schema(outbox) == _schema(fresh / "outbox.db")


@pytest.mark.parametrize("earlier", list(_EARLIER_NOTIFICATIONS), ids=list(_EARLIER_NOTIFICATIONS))
async def test_a_notification_file_holding_a_table_no_build_made_is_left_as_first_created(
    tmp_path: Path, earlier: str
) -> None:
    """§8:3: the step drops every record the file holds, those of a populated table the
    store never made among them, and leaves exactly a new store's schema and rows."""
    source, _ = _EARLIER_NOTIFICATIONS[earlier]
    path = _copy(tmp_path, source, "notifications.db")
    _with_retired_records(path)
    fresh = tmp_path / "fresh.db"
    _store(fresh).close()

    store = _store(path)
    try:
        exported = await store.export()
    finally:
        store.close()

    assert exported == []
    assert _label(path) == _NOTIFICATIONS_LABEL
    assert _schema(path) == _schema(fresh)
    assert _every_row(path) == _every_row(fresh)


@pytest.mark.parametrize("earlier", list(_EARLIER_OUTBOXES), ids=list(_EARLIER_OUTBOXES))
async def test_an_outbox_file_holding_a_table_no_build_made_is_left_as_first_created(
    tmp_path: Path, earlier: str
) -> None:
    """§8:3: the step drops every entry the file holds, those of a populated table the
    outbox never made among them, and leaves exactly a new outbox's schema and rows."""
    source, _ = _EARLIER_OUTBOXES[earlier]
    path = _copy(tmp_path, source, "outbox.db")
    _with_retired_records(path)
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    with _outbox(fresh / "outbox.db", fresh / "notifications.db"):
        pass

    with _outbox(path, tmp_path / "notifications.db") as opened:
        claimed = await opened.claim()

    assert claimed is None
    assert _label(path) == _OUTBOX_LABEL
    assert _schema(path) == _schema(fresh / "outbox.db")
    assert _every_row(path) == _every_row(fresh / "outbox.db")


async def test_each_store_takes_a_read_and_a_write_after_a_reopen(
    notifications: Path, outbox: Path
) -> None:
    """ADR-0417 §8:7: an admission, an offer and the reads that give each back."""
    with _outbox(outbox, notifications):
        pass

    store = _store(notifications)
    try:
        ruling = await store.admit(
            _candidate("dentist"),
            score=rule_score(OWNERS_SCORE),
            policy=DefaultNotificationPolicy(),
        )
    finally:
        store.close()
    with _outbox(outbox, notifications) as opened:
        offered = await opened.offer(_candidate("dentist"))
    assert ruling.notification_id is not None
    store = _store(notifications)
    try:
        record = await store.get(ruling.notification_id)
    finally:
        store.close()
    with _outbox(outbox, notifications) as opened:
        delivery = await opened.claim()

    assert ruling.kind is NotificationDispositionKind.HOLD
    assert record is not None
    assert record.score == scores_together(OWNERS_STAMPS, rule_score(OWNERS_SCORE))
    assert offered is NotificationEnqueue.ENQUEUED
    assert delivery is not None
    assert delivery.notification == _candidate("dentist")
    assert (_label(notifications), _label(outbox)) == (_NOTIFICATIONS_LABEL, _OUTBOX_LABEL)


async def test_a_second_open_changes_nothing(notifications: Path, outbox: Path) -> None:
    """ADR-0326 §4:1: each step runs once; the labels then stand."""
    with _outbox(outbox, notifications):
        pass
    before = (_rows(notifications, _NOTIFICATION_TABLES), _rows(outbox, _OUTBOX_TABLES))

    with _outbox(outbox, notifications):
        pass

    assert (_rows(notifications, _NOTIFICATION_TABLES), _rows(outbox, _OUTBOX_TABLES)) == before


def test_a_notification_upgrade_that_fails_leaves_the_file_as_it_was(
    notifications: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: the tables dropped and their making refused roll back whole."""
    before = (_schema(notifications), _rows(notifications, _NOTIFICATION_TABLES))

    def refused(*_args: object, **_kwargs: object) -> None:
        raise sqlite3.OperationalError("refused")

    with monkeypatch.context() as patched:
        patched.setattr(SqliteNotificationStore, "_create_schema", staticmethod(refused))
        with pytest.raises(NotificationStoreError):
            _store(notifications)

    assert (_schema(notifications), _rows(notifications, _NOTIFICATION_TABLES)) == before
    assert _label(notifications) == SAID_NOTIFICATION_SCHEMA_VERSION
    _store(notifications).close()
    assert _label(notifications) == _NOTIFICATIONS_LABEL


def test_an_outbox_upgrade_that_fails_leaves_the_file_as_it_was(
    notifications: Path, outbox: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: the queue dropped and the step refused before its label roll back."""
    before = (_schema(outbox), _rows(outbox, _OUTBOX_TABLES))
    dropped = SqliteNotificationOutbox._upgrade_to_stamps

    def dropped_then_refused(conn: sqlite3.Connection) -> None:
        dropped(conn)
        raise sqlite3.OperationalError("refused")

    with monkeypatch.context() as patched:
        patched.setattr(
            SqliteNotificationOutbox, "_upgrade_to_stamps", staticmethod(dropped_then_refused)
        )
        with pytest.raises(NotificationOutboxError), _outbox(outbox, notifications):
            pass

    assert (_schema(outbox), _rows(outbox, _OUTBOX_TABLES)) == before
    assert _label(outbox) == SAID_OUTBOX_SCHEMA_VERSION


def test_a_label_above_this_build_s_is_refused_untouched(notifications: Path, outbox: Path) -> None:
    """ADR-0326 §5:3: the base build refuses this build's labels as this build refuses the
    one above its own: a populated file is left as it was found, schema, rows and label."""
    for path, label in ((notifications, _NOTIFICATIONS_LABEL + 1), (outbox, _OUTBOX_LABEL + 1)):
        with contextlib.closing(sqlite3.connect(path)) as conn:
            conn.execute(f"PRAGMA user_version = {label}")
    before = (
        _schema(notifications),
        _rows(notifications, _NOTIFICATION_TABLES),
        _schema(outbox),
        _rows(outbox, _OUTBOX_TABLES),
    )
    assert before[1]["notifications"]
    assert before[3]["outbox"]

    with pytest.raises(NotificationStoreError, match="schema version"):
        _store(notifications)
    with pytest.raises(NotificationOutboxError, match="schema version"):
        _outbox(outbox, notifications.with_name("fresh-notifications.db")).__enter__()

    assert (
        _schema(notifications),
        _rows(notifications, _NOTIFICATION_TABLES),
        _schema(outbox),
        _rows(outbox, _OUTBOX_TABLES),
    ) == before
    assert (_label(notifications), _label(outbox)) == (
        _NOTIFICATIONS_LABEL + 1,
        _OUTBOX_LABEL + 1,
    )
