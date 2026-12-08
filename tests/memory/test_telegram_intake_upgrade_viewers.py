"""ADR-0326 §4:2's test, for ADR-0417 §8:4: a telegram intake file the base build wrote.

``tests/memory/legacy/telegram-intake-before-adr-0417.db`` was written by the build at
``db598d7f2``, the format step's base, at the label ``2``, through its own
``SqliteTelegramIntakeRecord`` and never by hand-built SQL: two updates taken in, a typing
indicator claimed, and four labels fixed, the owner on two, anyone on one and no one on
the last. Beside it, ``telegram-intake-before-adr-0417.json`` is what that build read
back, written by that code too: its export, what it recorded of each update, and each
update's label as a later fix returned it.

The head opens a copy and upgrades it in place to the label ``3`` (ADR-0417 §8:2). Every
record is carried (§8:4, ADR-0326 §4:4): a label's people set becomes viewers, anyone as
anyone and named people as named persons, and nothing else moves. A build at the label
``2`` refuses the upgraded file (ADR-0326 §5:3).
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
from ai_assistant.core.types import OWNER_PERSON_ID, PeopleSet, Viewers
from ai_assistant.memory.telegram_intake import (
    PEOPLE_SET_SCHEMA_VERSION,
    SqliteTelegramIntakeRecord,
)

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "telegram-intake-before-adr-0417.db"
_READ_BACK: Final = _LEGACY / "telegram-intake-before-adr-0417.json"

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
_VIEWERS_LABEL: Final = 3

_UPDATES: Final = (100, 101, 102, 103)

_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("PRAGMA user_version").fetchone()
    return int(version)


def _schema(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(
            conn.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )


def _rows(path: Path, table: str) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return conn.execute(f'SELECT * FROM "{table}" ORDER BY rowid').fetchall()  # noqa: S608 — a fixed table name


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


def _converted(label: dict[str, Any]) -> Viewers:
    """The viewers a read-back label converts to, as §8:4 states it, restated here."""
    people = PeopleSet.model_validate(label)
    if people.is_anyone:
        return Viewers.anyone()
    return Viewers.named(people.people)


def test_the_fixture_is_the_base_builds_file() -> None:
    """The file is at the label ``2`` and holds the four labels as people sets."""
    assert _label(_FIXTURE) == PEOPLE_SET_SCHEMA_VERSION == 2
    assert len(_rows(_FIXTURE, "labels")) == 4
    assert len(_rows(_FIXTURE, "intake")) == 2


async def test_every_record_reads_back_converted(legacy: Path) -> None:
    """ADR-0417 §8:4, ADR-0326 §4:2: every label carried as viewers, the rest unchanged."""
    store = SqliteTelegramIntakeRecord(path=legacy)
    try:
        exported = (await store.export()).model_dump(mode="json")
        recorded = {
            str(key): value.model_dump(mode="json")
            for key, value in (await store.recorded(list(_UPDATES))).items()
        }
        held = await store.fix_labels(list(_UPDATES), Viewers.no_one())
    finally:
        store.close()

    previous = _previous()
    assert _label(legacy) == _VIEWERS_LABEL
    labels = exported.pop("labels")
    before = previous["export"].pop("labels")
    assert exported == previous["export"]
    assert recorded == previous["recorded"]
    assert [one["update_id"] for one in labels] == [one["update_id"] for one in before]
    assert [Viewers.model_validate(one["viewers"]) for one in labels] == [
        _converted(one["label"]) for one in before
    ]
    assert held == {int(key): _converted(value) for key, value in previous["labels"].items()}
    assert held == {
        100: _OWNER,
        101: _OWNER,
        102: Viewers.anyone(),
        103: Viewers.no_one(),
    }


async def test_each_label_reads_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0417 §9:2: the built label each update carries is derived unchanged."""
    store = SqliteTelegramIntakeRecord(path=legacy)
    try:
        exported = await store.export()
    finally:
        store.close()

    before = _previous()["export"]["labels"]
    assert [one.label for one in exported.labels] == [
        PeopleSet.model_validate(one["label"]) for one in before
    ]


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the file at ``3`` is opened as it stands."""
    SqliteTelegramIntakeRecord(path=legacy).close()
    once = _rows(legacy, "labels")
    SqliteTelegramIntakeRecord(path=legacy).close()

    assert _rows(legacy, "labels") == once
    assert _label(legacy) == _VIEWERS_LABEL


async def test_the_upgraded_file_takes_a_write_and_a_read_after_a_reopen(legacy: Path) -> None:
    """ADR-0326 §4:2: the store is usable at its new label."""
    SqliteTelegramIntakeRecord(path=legacy).close()
    store = SqliteTelegramIntakeRecord(path=legacy)
    try:
        assert await store.fix_labels([104, 100], Viewers.anyone()) == {
            100: _OWNER,
            104: Viewers.anyone(),
        }
    finally:
        store.close()


@pytest.mark.parametrize(
    "damaged",
    [
        '\'{"kind":"named","people":["person:other"],"groups":[]}\'',
        '\'{"kind":"named","people":[],"groups":["group:household"]}\'',
    ],
    ids=["another-person", "a-group"],
)
def test_a_label_that_does_not_convert_refuses_the_file_untouched(
    legacy: Path, damaged: str
) -> None:
    """ADR-0326 §4:3, §5:1: a label the base build never wrote is a damaged file.

    The upgrade completes or leaves the file as it found it. Another person stays damage
    here though ADR-0429 §5:2 lets a live write name one: that build wrote no such label.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"INSERT INTO labels(update_id, label) VALUES (105, {damaged})")  # noqa: S608  # fixed test literals
        conn.commit()
    before = (_schema(legacy), _rows(legacy, "labels"))

    with pytest.raises(TelegramIntakeRecordError, match="cannot be converted"):
        SqliteTelegramIntakeRecord(path=legacy)

    assert (_schema(legacy), _rows(legacy, "labels")) == before
    assert _label(legacy) == PEOPLE_SET_SCHEMA_VERSION
    # The step's column rename rolled back with it: once the damaged row is repaired, a
    # later open completes the upgrade.
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DELETE FROM labels WHERE update_id = 105")
        conn.commit()
    SqliteTelegramIntakeRecord(path=legacy).close()
    assert _label(legacy) == _VIEWERS_LABEL


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the build at ``2`` refuses ``3``, as this one refuses ``4``."""
    SqliteTelegramIntakeRecord(path=legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {_VIEWERS_LABEL + 1}")
        conn.commit()

    with pytest.raises(TelegramIntakeRecordError, match=f"schema version {_VIEWERS_LABEL + 1}"):
        SqliteTelegramIntakeRecord(path=legacy)
