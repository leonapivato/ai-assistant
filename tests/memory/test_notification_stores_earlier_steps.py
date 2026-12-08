"""ADR-0417 §8:8: the notification and outbox steps before the format step still do what they did.

The format step drops every record in the transaction its earlier steps run in, so no read
shows what those steps carried. These tests stop the chain before the drop and compare each
row with what the build at ``0fbb79a5e``, the format step's base, left in the same file.

``tests/memory/legacy/notifications-after-earlier-steps.json`` and
``outbox-after-earlier-steps.json`` were written by that build's own code: it opened a copy of
each older file the tree keeps beside this test (the notification files at the labels ``0``,
``1`` and ``2``; the outbox file unlabelled) through its own ``SqliteNotificationStore`` and
``SqliteNotificationOutbox``, so every earlier step ran, and every row of every table was
recorded with the label it reached. The earlier steps read a stored candidate in the shape
that build stored (:class:`~ai_assistant.memory._says_upgrade.SaidCandidate`), and the
outbox's unlabelled step still refuses, untouched, a file no earlier build wrote.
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

from ai_assistant.core.errors import NotificationOutboxError
from ai_assistant.memory._says_upgrade import SaidCandidate
from ai_assistant.memory.notification_outbox import SqliteNotificationOutbox
from ai_assistant.memory.notification_store import SqliteNotificationStore
from ai_assistant.testing import FakeTraceSink

if TYPE_CHECKING:
    from collections.abc import Iterator

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_NOTIFICATIONS_AFTER: Final = _LEGACY / "notifications-after-earlier-steps.json"
_OUTBOX_AFTER: Final = _LEGACY / "outbox-after-earlier-steps.json"

#: The labels the earlier steps leave a file at, restated rather than imported.
_SAID_NOTIFICATIONS: Final = 3
_SAID_OUTBOX: Final = 1

_NOTIFICATION_TABLES: Final = (
    "notifications",
    "notification_preferences",
    "notification_interruptions",
)
_OUTBOX_TABLES: Final = ("outbox", "outbox_counters")

_NOW: Final = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def _copy(tmp_path: Path, source: Path) -> Path:
    target = tmp_path / source.name
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _tables(path: Path, tables: tuple[str, ...]) -> dict[str, Any]:
    """Every row of each table, in stored order, with its columns, as the record holds them."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        held: dict[str, Any] = {}
        for table in tables:
            cursor = conn.execute(f"SELECT * FROM {table} ORDER BY rowid")  # noqa: S608 — names are this test's constants
            held[table] = {
                "columns": [column[0] for column in cursor.description],
                "rows": [list(row) for row in cursor.fetchall()],
            }
        return held


def _whole(path: Path) -> list[tuple[Any, ...]]:
    """The file's schema, every row of every table and its label."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        schema = sorted(
            conn.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )
        rows = [
            (name, *row)
            for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            for row in conn.execute(f"SELECT * FROM {name} ORDER BY rowid")  # noqa: S608 — names the file itself lists
        ]
        (label,) = conn.execute("PRAGMA user_version").fetchone()
    return [*schema, *rows, ("label", label)]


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
        outbox.close()
        yield outbox
    finally:
        store.close()


def _no_format_step(_conn: sqlite3.Connection) -> None:
    """The format step left out, so the earlier steps' rows stay to be read."""


_NOTIFICATIONS_BEFORE: Final = json.loads(_NOTIFICATIONS_AFTER.read_text())
_OUTBOXES_BEFORE: Final = json.loads(_OUTBOX_AFTER.read_text())


@pytest.mark.parametrize("name", sorted(_NOTIFICATIONS_BEFORE))
def test_each_earlier_notification_step_writes_what_the_base_build_wrote(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The home's, the scores' and the says' steps leave every row as the base build did,
    each candidate given its say and level and stored byte for byte as that build stored it."""
    path = _copy(tmp_path, _LEGACY / f"notifications-{name}.db")
    expected = _NOTIFICATIONS_BEFORE[name]
    assert expected["label"] == _SAID_NOTIFICATIONS

    monkeypatch.setattr(
        SqliteNotificationStore, "_upgrade_to_stamps", staticmethod(_no_format_step)
    )
    _store(path).close()

    held = _tables(path, _NOTIFICATION_TABLES)
    assert held == {table: expected[table] for table in _NOTIFICATION_TABLES}
    records = held["notifications"]
    candidates = [row[records["columns"].index("candidate")] for row in records["rows"]]
    assert candidates
    assert all(SaidCandidate.model_validate_json(each).say is not None for each in candidates)


@pytest.mark.parametrize("name", sorted(_OUTBOXES_BEFORE))
def test_the_earlier_outbox_step_writes_what_the_base_build_wrote(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The unlabelled step gives every queued candidate its say and level, and measures its
    cost again, as the base build did; no entry, lease or counter moves otherwise."""
    path = _copy(tmp_path, _LEGACY / f"outbox-{name}.db")
    expected = _OUTBOXES_BEFORE[name]
    assert expected["label"] == _SAID_OUTBOX

    monkeypatch.setattr(
        SqliteNotificationOutbox, "_upgrade_to_stamps", staticmethod(_no_format_step)
    )
    with _outbox(path, tmp_path / "records.db"):
        pass

    held = _tables(path, _OUTBOX_TABLES)
    assert held == {table: expected[table] for table in _OUTBOX_TABLES}
    entries = held["outbox"]
    assert entries["rows"]
    assert all(
        SaidCandidate.model_validate_json(row[entries["columns"].index("candidate")]).say
        is not None
        for row in entries["rows"]
    )


@pytest.mark.parametrize(
    ("say", "level"),
    [
        ({"people": ["person:someone-else"], "stranger": False}, "strong"),
        ({"people": ["person:owner"], "stranger": False}, "lowers_nothing"),
    ],
    ids=["another-person-s", "the-owner-s"],
)
@pytest.mark.parametrize("damaged", ["first", "last"])
@pytest.mark.parametrize("name", sorted(_OUTBOXES_BEFORE))
def test_an_unlabelled_entry_already_carrying_a_say_and_a_level_is_refused_untouched(
    name: str, say: dict[str, Any], level: str, damaged: str, tmp_path: Path
) -> None:
    """ADR-0326 §5:1: an unlabelled outbox whose entry already reads as a said candidate is
    no file an earlier build wrote, so the open is refused and the file left as it was,
    schema, rows and label: never emptied by the format step that follows.

    The damaged entry is the first the step reads, refused before any rewrite, or the last,
    refused after every entry before it was rewritten: ADR-0326 §4:3 has the whole step
    roll back, so no earlier entry is left rewritten in a file still at its old label."""
    path = _copy(tmp_path, _LEGACY / f"outbox-{name}.db")
    with contextlib.closing(sqlite3.connect(path)) as conn:
        # The order the step reads its entries in: the same statement over the same file.
        entries = conn.execute("SELECT candidate_key, candidate FROM outbox").fetchall()
        assert len(entries) >= 2, "an earlier entry to rewrite before the damaged one"
        (key, stored) = entries[0] if damaged == "first" else entries[-1]
        planted = json.dumps({**json.loads(stored), "say": say, "level": level})
        conn.execute("UPDATE outbox SET candidate = ? WHERE candidate_key = ?", (planted, key))
        conn.commit()
    before = _whole(path)
    assert ("label", 0) in before

    with (
        pytest.raises(NotificationOutboxError, match="damaged"),
        _outbox(path, tmp_path / "records.db"),
    ):
        pass

    assert _whole(path) == before
