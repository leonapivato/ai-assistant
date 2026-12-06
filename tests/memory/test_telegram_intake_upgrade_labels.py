"""ADR-0326 §4:2's test, for ADR-0393 §5:1: a telegram intake file the base build wrote.

``tests/memory/legacy/telegram-intake-before-adr-0393.db`` was written by the build at
``2a28d355f``, the last before the line kept its labels, through its own
``SqliteTelegramIntakeRecord`` and never by hand-built SQL: updates taken in by two
activations, three answered, typing indicators finished and open, a restart's message
claimed, a done poll and an open one carrying the offset owed. Beside it,
``telegram-intake-before-adr-0393.json`` is what that build read back, written by that
code too.

That build kept no label: it held each line update's label in the engine's memory. The
head opens a copy and upgrades it in place to its own label, ``3`` since ADR-0417's format
step (whose own test, over a file at ``2``, is ``test_telegram_intake_upgrade_viewers.py``):
it refuses nothing (ADR-0326 §5:1), drops nothing (§4:4), reads every record back as that
build did, and holds no label, since none was ever written; the labels' table is created
empty and no other byte moves. A build at the label ``1`` refuses the upgraded file
(ADR-0326 §5:3).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import TelegramIntakeRecordError
from ai_assistant.core.types import OWNER_PERSON_ID, Viewers
from ai_assistant.memory.telegram_intake import (
    UNLABELLED_SCHEMA_VERSION,
    SqliteTelegramIntakeRecord,
)

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "telegram-intake-before-adr-0393.db"
_READ_BACK: Final = _LEGACY / "telegram-intake-before-adr-0393.json"

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
_LABELLED: Final = 3

#: The update ids the base build's file holds anything of, and one past them.
_UPDATES: Final = tuple(range(100, 108))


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
    target = tmp_path / "telegram-intake.db"
    shutil.copyfile(_FIXTURE, target)
    target.chmod(0o600)
    return target


def _previous() -> dict[str, Any]:
    loaded = json.loads(_READ_BACK.read_text())
    assert isinstance(loaded, dict)
    return loaded


def test_the_fixture_is_the_base_builds_file() -> None:
    """The file is at the earlier label and holds no label of any update."""
    assert _label(_FIXTURE) == UNLABELLED_SCHEMA_VERSION == 1
    tables = _tables(_FIXTURE)
    assert set(tables) == {"calls", "intake", "owed", "sqlite_sequence"}
    assert len(tables["intake"][1]) == 6
    assert len(tables["calls"][1]) == 8


async def test_every_record_reads_back_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: nothing dropped, nothing changed, and no label held."""
    store = SqliteTelegramIntakeRecord(path=legacy)
    try:
        exported = (await store.export()).model_dump(mode="json")
        recorded = {
            str(key): value.model_dump(mode="json")
            for key, value in (await store.recorded(list(_UPDATES))).items()
        }
    finally:
        store.close()

    previous = _previous()
    assert _label(legacy) == _LABELLED
    assert exported.pop("labels") == []
    assert exported == previous["export"]
    assert recorded == previous["recorded"]


async def test_the_upgrade_creates_the_labels_table_and_moves_nothing_else(
    legacy: Path,
) -> None:
    """ADR-0326 §4:4: every table the file held is as it was; the new one is empty."""
    before = _tables(legacy)
    SqliteTelegramIntakeRecord(path=legacy).close()
    after = _tables(legacy)

    assert after.pop("labels") == (("update_id", "viewers"), [])
    assert after == before


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the file at ``2`` is opened as it stands."""
    SqliteTelegramIntakeRecord(path=legacy).close()
    once = _tables(legacy)
    SqliteTelegramIntakeRecord(path=legacy).close()

    assert _tables(legacy) == once
    assert _label(legacy) == _LABELLED


async def test_the_upgraded_file_keeps_each_label_it_fixes(legacy: Path) -> None:
    """ADR-0393 §5:1: from the upgrade on, a label fixed is kept across a reopen.

    An update the base build took in before the deploy and whose label it held in memory
    alone has none here: its first intake under this build fixes it.
    """
    store = SqliteTelegramIntakeRecord(path=legacy)
    try:
        owner = Viewers.named((OWNER_PERSON_ID,))
        assert await store.fix_labels([107], owner) == {107: owner}
    finally:
        store.close()

    again = SqliteTelegramIntakeRecord(path=legacy)
    try:
        owner = Viewers.named((OWNER_PERSON_ID,))
        assert await again.fix_labels([107], Viewers.anyone()) == {107: owner}
        assert set(await again.recorded([107])) == set()
    finally:
        again.close()


def test_an_upgrade_that_fails_leaves_the_file_as_it_was(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade completes or leaves the file as it found it.

    The labels' table is created before the offset's row is ensured, and that row's insert
    is refused, so only a rollback of the whole step leaves the file as it was; once
    nothing refuses, a later open completes it.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            "CREATE TRIGGER refuse_the_offset_row BEFORE INSERT ON owed "
            "BEGIN SELECT RAISE(ABORT, 'refused'); END"
        )
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(TelegramIntakeRecordError):
        SqliteTelegramIntakeRecord(path=legacy)

    assert _tables(legacy) == before
    assert "labels" not in before
    assert _label(legacy) == UNLABELLED_SCHEMA_VERSION
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER refuse_the_offset_row")
        conn.commit()
    SqliteTelegramIntakeRecord(path=legacy).close()
    assert _label(legacy) == _LABELLED
    assert _tables(legacy)["labels"] == (("update_id", "viewers"), [])


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: a build writing ``1`` refuses ``2``, as this one refuses ``3``.

    The earlier build's own check opens a file holding tables only at ``1``, so it refuses
    a file at ``2``; this build, at ``2``, refuses the label above it the same way,
    untouched.
    """
    SqliteTelegramIntakeRecord(path=legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {_LABELLED + 1}")
        conn.commit()
    before = _tables(legacy)

    with pytest.raises(TelegramIntakeRecordError, match=f"schema version {_LABELLED + 1}"):
        SqliteTelegramIntakeRecord(path=legacy)

    assert _tables(legacy) == before
    assert _label(legacy) == _LABELLED + 1


def test_an_unlabelled_file_holding_tables_is_refused(legacy: Path) -> None:
    """ADR-0326 §5:1: no release wrote tables under the label ``0``, so none is guessed at."""
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("PRAGMA user_version = 0")
        conn.commit()

    with pytest.raises(TelegramIntakeRecordError, match="schema version 0"):
        SqliteTelegramIntakeRecord(path=legacy)
