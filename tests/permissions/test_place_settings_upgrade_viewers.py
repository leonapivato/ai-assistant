"""ADR-0326 §4:2's test, for ADR-0417 §8:4: a place settings file the base build wrote.

``tests/permissions/legacy/place-settings-before-adr-0417.db`` was written by the build at
``db598d7f2``, the format step's base, at the label ``1``, through its own
``SqlitePlaceSettingsStore`` and never by hand-built SQL: four places, one at anyone, two
at the owner (one set at anyone first), and one at no one. Beside it,
``place-settings-before-adr-0417.json`` is what that build's export read back, written by
that code too.

The head opens a copy and upgrades it in place to the label ``2`` (ADR-0417 §8:2). Every
record is carried (§8:4, ADR-0326 §4:4): a start level becomes starting viewers, anyone as
anyone and named people as named persons, and the audience is left unset. A build at the
label ``1`` refuses the upgraded file (ADR-0326 §5:3).
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import OWNER_PERSON_ID, PeopleSet, PlaceSettings, Viewers
from ai_assistant.permissions import SqlitePlaceSettingsStore, place_settings
from ai_assistant.permissions.place_settings import START_LEVEL_SCHEMA_VERSION

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "place-settings-before-adr-0417.db"
_READ_BACK: Final = _LEGACY / "place-settings-before-adr-0417.json"

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
_VIEWERS_LABEL: Final = 2

_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (version,) = conn.execute("PRAGMA user_version").fetchone()
    return int(version)


def _rows(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return conn.execute("SELECT * FROM settings ORDER BY rowid").fetchall()


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the base build wrote, so the fixture itself never changes."""
    target = tmp_path / "place_settings.db"
    shutil.copyfile(_FIXTURE, target)
    target.chmod(0o600)
    return target


def _previous() -> list[dict[str, Any]]:
    loaded = json.loads(_READ_BACK.read_text())
    assert isinstance(loaded, dict)
    export = loaded["export"]
    assert isinstance(export, list)
    return export


def _converted(record: dict[str, Any]) -> PlaceSettings:
    """A read-back record as §8:4 converts it, restated here."""
    people = PeopleSet.model_validate(record["start_level"])
    viewers = Viewers.anyone() if people.is_anyone else Viewers.named(people.people)
    return PlaceSettings(place=record["place"], starting_viewers=viewers, audience=None)


def test_the_fixture_is_the_base_builds_file() -> None:
    """The file is at the label ``1`` and holds four places."""
    assert _label(_FIXTURE) == START_LEVEL_SCHEMA_VERSION == 1
    assert len(_rows(_FIXTURE)) == 4


async def test_every_record_reads_back_converted(legacy: Path) -> None:
    """ADR-0417 §8:4, ADR-0326 §4:2: every place carried, its audience unset."""
    store = SqlitePlaceSettingsStore(path=legacy)
    try:
        exported = await store.export()
    finally:
        store.close()

    previous = _previous()
    assert _label(legacy) == _VIEWERS_LABEL
    assert exported == tuple(_converted(one) for one in previous)
    assert {one.place: one.starting_viewers for one in exported} == {
        "account:conn-mail": _OWNER,
        "conversation:chat-1": Viewers.anyone(),
        "informational_event:doorbell": Viewers.no_one(),
        "telegram:conn-bot/424242": _OWNER,
    }
    assert all(one.audience is None for one in exported)


async def test_each_start_level_reads_as_the_base_build_read_it(legacy: Path) -> None:
    """ADR-0417 §9:2: the built start level each place has is derived unchanged."""
    store = SqlitePlaceSettingsStore(path=legacy)
    try:
        exported = await store.export()
    finally:
        store.close()

    assert [(one.place, one.start_level) for one in exported] == [
        (one["place"], PeopleSet.model_validate(one["start_level"])) for one in _previous()
    ]


async def test_a_second_open_changes_nothing(legacy: Path) -> None:
    """ADR-0326 §4:3: the upgrade ran once, and the file at ``2`` is opened as it stands."""
    SqlitePlaceSettingsStore(path=legacy).close()
    once = _rows(legacy)
    SqlitePlaceSettingsStore(path=legacy).close()

    assert _rows(legacy) == once
    assert _label(legacy) == _VIEWERS_LABEL


async def test_the_upgraded_file_takes_a_write_and_a_read_after_a_reopen(legacy: Path) -> None:
    """ADR-0326 §4:2: the store is usable at its new label."""
    SqlitePlaceSettingsStore(path=legacy).close()
    store = SqlitePlaceSettingsStore(path=legacy)
    try:
        written = await store.set_starting_viewers("conversation:chat-1", _OWNER)
        assert await store.settings("conversation:chat-1") == written
        assert written.start_level == PeopleSet.owner()
    finally:
        store.close()


@pytest.mark.parametrize(
    "damaged",
    [
        '\'{"kind":"named","people":["person:sam"],"groups":[]}\'',
        '\'{"kind":"named","people":[],"groups":["group:household"]}\'',
    ],
    ids=["another-person", "a-group"],
)
def test_a_level_that_does_not_convert_refuses_the_file_untouched(
    legacy: Path, damaged: str
) -> None:
    """ADR-0326 §4:3, §5:1: a level the base build never wrote is a damaged file.

    Another person stays damage here though ADR-0429 §5:2 lets a live write name one: that
    build wrote no such level.
    """
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            f"INSERT INTO settings(place, start_level) VALUES ('conversation:other', {damaged})"  # noqa: S608  # fixed test literals
        )
        conn.commit()
    before = _rows(legacy)

    with pytest.raises(PlaceSettingsStoreError, match="cannot be converted"):
        SqlitePlaceSettingsStore(path=legacy)

    assert _rows(legacy) == before
    assert _label(legacy) == START_LEVEL_SCHEMA_VERSION


def test_an_upgrade_that_fails_after_its_changes_begin_leaves_the_file_as_it_was(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a step refused after its column changes and its row updates rolls
    back whole, schema, rows and label; once nothing refuses, a later open completes it."""

    def _schema() -> list[tuple[Any, ...]]:
        with contextlib.closing(sqlite3.connect(legacy)) as conn:
            return sorted(
                conn.execute(
                    "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
                )
            )

    before = (_schema(), _rows(legacy))
    converted = place_settings._upgrade_start_levels

    def converted_then_refused(conn: sqlite3.Connection) -> None:
        converted(conn)
        raise sqlite3.OperationalError("refused")

    with monkeypatch.context() as patched:
        patched.setattr(place_settings, "_upgrade_start_levels", converted_then_refused)
        with pytest.raises(PlaceSettingsStoreError):
            SqlitePlaceSettingsStore(path=legacy)

    assert (_schema(), _rows(legacy)) == before
    assert _label(legacy) == START_LEVEL_SCHEMA_VERSION
    SqlitePlaceSettingsStore(path=legacy).close()
    assert _label(legacy) == _VIEWERS_LABEL


def test_a_build_at_the_earlier_label_refuses_the_upgraded_file(legacy: Path) -> None:
    """ADR-0326 §5:3: the build at ``1`` refuses ``2``, as this one refuses ``3``."""
    SqlitePlaceSettingsStore(path=legacy).close()
    with contextlib.closing(sqlite3.connect(legacy)) as conn:
        conn.execute(f"PRAGMA user_version = {_VIEWERS_LABEL + 1}")
        conn.commit()

    with pytest.raises(PlaceSettingsStoreError, match=f"schema version {_VIEWERS_LABEL + 1}"):
        SqlitePlaceSettingsStore(path=legacy)
