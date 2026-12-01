"""ADR-0326 §4:2's test, for ADR-0395 §4:5 and §3's last row: an outbox the base build wrote.

``tests/memory/legacy/outbox-before-adr-0395.db`` was written by the build at
``92a0ad66f``, the last before this step, through its own ``SqliteNotificationOutbox`` and
never by hand-built SQL: three candidates offered (a dentist, a train and a parcel, in that
order) and the first claimed, so the file holds a leased entry beside two waiting ones and
counters past their start. Every build before this step wrote the file with no label.
Beside it, ``outbox-before-adr-0395.json`` is what that build read back, each entry
claimed in turn from a copy with its lease voided.

The head opens a copy and gives the file its first label, ``1`` (ADR-0326 §4's note): it
refuses nothing (§5:1), drops, evicts and reorders nothing (§4:4), leaves every lease and
counter where it was, writes into every queued candidate the say of the home it is held
for, the owner's, never a stranger's (ADR-0391 §2:4), lowering nothing, measures each
entry's cost again over what it now holds (ADR-0131 §3), and reads every entry back as that
build did with those two members beside. One log event gives the counts (ADR-0395 §6:3). A
label above it is refused, and an earlier build, which reads no label, refuses each
upgraded entry when it reads it.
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
from notification_said import LEVEL_JSON, SAY_JSON, unsaid_candidate_text
from pydantic import BaseModel, ConfigDict, ValidationError, create_model

from ai_assistant.core.errors import NotificationOutboxError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import LOWERS_NOTHING, NotificationCandidate, Say
from ai_assistant.memory import SqliteNotificationOutbox
from ai_assistant.memory.notification_outbox import (
    OUTBOX_SCHEMA_VERSION,
    UNLABELLED_OUTBOX_SCHEMA_VERSION,
    _cost_of,
)
from ai_assistant.testing import FakeNotificationStore

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "outbox-before-adr-0395.db"
_READ_BACK: Final = _LEGACY / "outbox-before-adr-0395.json"

#: The instant the base build wrote the file at, and the head opens it at an hour later.
_WRITTEN: Final = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
_NOW: Final = _WRITTEN + timedelta(hours=1)

_KEYS: Final = ("dentist", "train", "parcel")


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
    target = tmp_path / "outbox.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path, *, now: datetime = _NOW) -> SqliteNotificationOutbox:
    return SqliteNotificationOutbox(
        path=path,
        records=FakeNotificationStore(now=lambda: now),
        lease=timedelta(seconds=120),
        max_entries=256,
        max_bytes=1024 * 1024,
        candidate_ceiling=1024 * 1024,
        now=lambda: now,
        new_token=lambda: "1" * 32,
    )


def _previous() -> dict[str, Any]:
    loaded = json.loads(_READ_BACK.read_text())
    assert isinstance(loaded, dict)
    return loaded


async def _claim_all(outbox: SqliteNotificationOutbox) -> dict[str, NotificationCandidate]:
    await outbox.recover_leases()
    claimed: dict[str, NotificationCandidate] = {}
    while (delivery := await outbox.claim()) is not None:
        claimed[delivery.notification.candidate_key] = delivery.notification
    return claimed


def test_the_fixture_is_the_base_builds_file() -> None:
    """Unlabelled, three entries in order, the first leased, no candidate with a say."""
    assert _label(_FIXTURE) == UNLABELLED_OUTBOX_SCHEMA_VERSION == 0
    columns, rows = _tables(_FIXTURE)["outbox"]
    assert [row[columns.index("candidate_key")] for row in rows] == list(_KEYS)
    leased = [row[columns.index("leased_at")] is not None for row in rows]
    assert leased == [True, False, False]
    for row in rows:
        assert not {"say", "level"} & set(json.loads(row[columns.index("candidate")]))


async def test_every_entry_reads_back_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped; every candidate the owner's, lowering nothing."""
    outbox = _open(legacy)
    try:
        claimed = await _claim_all(outbox)
    finally:
        outbox.close()

    assert _label(legacy) == OUTBOX_SCHEMA_VERSION == 1
    previous = _previous()["entries"]
    assert list(claimed) == list(_KEYS)
    for key, candidate in claimed.items():
        assert (candidate.say, candidate.level) == (Say.owner(), LOWERS_NOTHING)
        dumped = candidate.model_dump(mode="json")
        assert (dumped.pop("say"), dumped.pop("level")) == (SAY_JSON, LEVEL_JSON)
        assert dumped == previous[key]


async def test_the_upgrade_writes_the_candidates_and_their_costs_and_moves_no_other_byte(
    legacy: Path,
) -> None:
    """ADR-0326 §4:4, ADR-0131 §3: each entry's candidate gains the two members and its
    cost is measured again over what the outbox now persists; nothing else moves, the
    order, the lease, the departure and both counters among it."""
    before = _tables(legacy)
    _open(legacy).close()
    after = _tables(legacy)

    assert set(after) == set(before)
    assert after["outbox_counters"] == before["outbox_counters"]
    columns, rows = before["outbox"]
    assert after["outbox"][0] == columns
    at, cost = columns.index("candidate"), columns.index("cost")
    for old, new in zip(rows, after["outbox"][1], strict=True):
        assert unsaid_candidate_text(new[at]) == old[at]
        assert new[cost] == _cost_of(new[0], new[at], new[columns.index("record_id")])
        assert new[cost] > old[cost]
        kept = [one for index, one in enumerate(new) if index not in {at, cost}]
        assert kept == [one for index, one in enumerate(old) if index not in {at, cost}]


async def test_the_upgrade_writes_one_event_of_counts_and_codes_alone(legacy: Path) -> None:
    """§6:3, §6:4: the store, and by kind how many it gave weak and how many lowers nothing;
    no text, no words and no identifier, and nothing the redaction masks."""
    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    events = [one for one in logs if one["event"] == "store_said_upgraded"]
    assert events == [
        {
            "event": "store_said_upgraded",
            "log_level": "info",
            "store": "outbox",
            "weak": {},
            "lowers_nothing": {"entry": 3},
        }
    ]
    (event,) = events
    assert redact_sensitive(None, "info", dict(event)) == event


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the labelled file is opened as it stands."""
    _open(legacy).close()
    once = _tables(legacy)

    with structlog.testing.capture_logs() as logs:
        _open(legacy).close()

    assert _tables(legacy) == once
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]


async def test_the_leased_entry_stays_leased_across_the_upgrade(legacy: Path) -> None:
    """ADR-0131 §3: the dentist's lease, taken by the base build, still holds at its
    instant, so a poll then gets the train, the next in order."""
    outbox = _open(legacy, now=_WRITTEN + timedelta(seconds=30))
    try:
        delivery = await outbox.claim()
    finally:
        outbox.close()

    assert delivery is not None
    assert delivery.notification.candidate_key == "train"


async def test_an_entry_whose_candidate_does_not_read_is_left_as_it_was(legacy: Path) -> None:
    """A corrupt entry is given no say, never anyone's, and the read refuses it."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("UPDATE outbox SET candidate = '{\"not\": 1}' WHERE candidate_key = 'train'")
        conn.commit()

    outbox = _open(legacy)
    try:
        columns, rows = _tables(legacy)["outbox"]
        by_key = {row[0]: row for row in rows}
        assert by_key["train"][columns.index("candidate")] == '{"not": 1}'
        with pytest.raises(NotificationOutboxError, match="no longer validates"):
            await outbox.claim()
    finally:
        outbox.close()


async def test_an_entry_past_the_parser_s_digit_limit_is_left_and_refused(
    legacy: Path,
) -> None:
    """A candidate holding an integer past the JSON parser's digit limit is no candidate
    an earlier build wrote: opening is no fault, and the read refuses it as corrupt."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        (stored,) = conn.execute(
            "SELECT candidate FROM outbox WHERE candidate_key = 'train'"
        ).fetchone()
        damaged = stored.replace('"confidence":0.8', '"confidence":' + "9" * 5000)
        assert damaged != stored
        conn.execute("UPDATE outbox SET candidate = ? WHERE candidate_key = 'train'", (damaged,))
        conn.commit()

    outbox = _open(legacy)
    try:
        columns, rows = _tables(legacy)["outbox"]
        assert {row[0]: row for row in rows}["train"][columns.index("candidate")] == damaged
        with pytest.raises(NotificationOutboxError, match="no longer validates"):
            await outbox.claim()
    finally:
        outbox.close()


@pytest.mark.parametrize(
    ("say", "level"),
    [
        ({"people": ["person:someone-else"], "stranger": False}, "strong"),
        ({"people": ["person:owner"], "stranger": False}, "lowers_nothing"),
    ],
    ids=["another-person-s", "the-owner-s"],
)
def test_an_unlabelled_entry_already_carrying_a_say_and_a_level_is_refused(
    legacy: Path, say: dict[str, Any], level: str
) -> None:
    """ADR-0326 §5:1: an unlabelled file whose entry already reads as this build's is no
    file an earlier build wrote, and the outbox has no other column a read could refuse
    the entry by; so the file is refused as damaged and left as it was, never read with a
    say no step gave it."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        (stored,) = conn.execute(
            "SELECT candidate FROM outbox WHERE candidate_key = 'train'"
        ).fetchone()
        planted = json.dumps({**json.loads(stored), "say": say, "level": level})
        conn.execute("UPDATE outbox SET candidate = ? WHERE candidate_key = 'train'", (planted,))
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(NotificationOutboxError, match="damaged"):
        _open(legacy)

    assert _tables(legacy) == before
    assert _label(legacy) == UNLABELLED_OUTBOX_SCHEMA_VERSION


def test_an_upgrade_that_fails_leaves_the_file_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade completes or leaves the file as it found it, unlabelled."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_last_entry BEFORE UPDATE ON outbox "
            "WHEN OLD.candidate_key = 'parcel' BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(NotificationOutboxError):
        _open(legacy)

    assert _tables(legacy) == before
    assert _label(legacy) == UNLABELLED_OUTBOX_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER refuse_the_last_entry")
        conn.commit()
    _open(legacy).close()
    assert _label(legacy) == OUTBOX_SCHEMA_VERSION


def test_a_label_above_this_build_s_is_refused_and_the_file_left_as_it_was(
    legacy: Path,
) -> None:
    """ADR-0326 §5:3: no build opens a file whose label is newer than the one it writes."""
    _open(legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {OUTBOX_SCHEMA_VERSION + 1}")
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(
        NotificationOutboxError, match=f"schema version {OUTBOX_SCHEMA_VERSION + 1}"
    ):
        _open(legacy)

    assert _tables(legacy) == before


def _base_candidate() -> type[BaseModel]:
    """The candidate as the base build read it: every member but the two, extras forbidden."""
    fields: dict[str, Any] = {
        name: (info.annotation, info)
        for name, info in NotificationCandidate.model_fields.items()
        if name not in {"say", "level"}
    }
    return create_model(
        "BaseBuildCandidate", __config__=ConfigDict(extra="forbid", frozen=True), **fields
    )


def test_an_earlier_build_refuses_each_upgraded_entry_when_it_reads_it(legacy: Path) -> None:
    """ADR-0326 §5:3, as far as a build reading no label can keep it.

    Every earlier build opened the outbox reading no label, so it cannot refuse the file
    at open; it reads each entry through a candidate whose two new members are extras it
    forbids, so it refuses every upgraded entry as no longer validating rather than read
    one, as it read every entry it wrote.
    """
    base = _base_candidate()
    columns, rows = _tables(_FIXTURE)["outbox"]
    for row in rows:
        base.model_validate_json(row[columns.index("candidate")])

    _open(legacy).close()

    columns, rows = _tables(legacy)["outbox"]
    for row in rows:
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            base.model_validate_json(row[columns.index("candidate")])


def test_a_new_file_is_made_at_the_label(tmp_path: Path) -> None:
    """A file no build wrote is made at this layout and labelled, with no event."""
    path = tmp_path / "outbox.db"
    with structlog.testing.capture_logs() as logs:
        _open(path).close()

    assert _label(path) == OUTBOX_SCHEMA_VERSION
    assert _tables(path)["outbox"][1] == []
    assert not [one for one in logs if one["event"] == "store_said_upgraded"]
