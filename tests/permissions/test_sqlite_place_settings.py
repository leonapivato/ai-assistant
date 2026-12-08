"""SqlitePlaceSettingsStore passes the shared suite, and what only a file owes (ADR-0393 §3).

The binding runs the store through
:class:`~place_settings_store_contract.PlaceSettingsStoreContract`. Below it, what only a
persistent store has: an owner-only file; records that survive a reopen; two handles on
one file acting as one store; the first schema label (ADR-0393 §8:2) and ADR-0326 §5:3's
refusal of a file under any other; the seam's error for a backend fault and a corrupt
row; a write the backend fails leaving the place's settings as they stood (§3:5); and a
cancelled call that keeps the connection until its worker is done.
"""

from __future__ import annotations

import asyncio
import contextlib
import sqlite3
import stat
import threading
from typing import TYPE_CHECKING, Final

import pytest
from place_settings_store_contract import (
    ANYONE,
    CHAT,
    EVERY_PLACE,
    LINE,
    MAIL,
    OWNER,
    PlaceSettingsStoreContract,
    PlaceSettingsStoreFactory,
)

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import Viewers
from ai_assistant.permissions import SqlitePlaceSettingsStore
from ai_assistant.permissions.place_settings import PLACE_SETTINGS_SCHEMA_VERSION

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from ai_assistant.core.protocols import PlaceSettingsStore
    from ai_assistant.core.types import PlaceSettings

pytestmark = pytest.mark.anyio


class TestSqlitePlaceSettingsStoreContract(PlaceSettingsStoreContract):
    """Runs SqlitePlaceSettingsStore through the shared PlaceSettingsStore suite."""

    @pytest.fixture
    def opened(self) -> Iterator[list[SqlitePlaceSettingsStore]]:
        held: list[SqlitePlaceSettingsStore] = []
        yield held
        for store in held:
            store.close()

    @pytest.fixture
    def factory(
        self, tmp_path: Path, opened: list[SqlitePlaceSettingsStore]
    ) -> PlaceSettingsStoreFactory:
        def build() -> PlaceSettingsStore:
            store = SqlitePlaceSettingsStore(path=tmp_path / f"place_settings-{len(opened)}.db")
            opened.append(store)
            return store

        return build


def _sql(path: Path, *statements: str) -> None:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        for statement in statements:
            conn.execute(statement)
        conn.commit()


def _rows(path: Path) -> list[tuple[str, str, str | None]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return conn.execute(
            "SELECT place, starting_viewers, audience FROM settings ORDER BY place"
        ).fetchall()


async def _export(path: Path) -> tuple[PlaceSettings, ...]:
    store = SqlitePlaceSettingsStore(path=path)
    try:
        return await store.export()
    finally:
        store.close()


# --- persistence ---------------------------------------------------------------------


async def test_the_file_is_owner_only(tmp_path: Path) -> None:
    path = tmp_path / "place_settings.db"
    journal = tmp_path / "place_settings.db-journal"
    journal.write_bytes(b"")
    journal.chmod(0o644)

    store = SqlitePlaceSettingsStore(path=path)
    try:
        await store.set_starting_viewers(CHAT, ANYONE)
    finally:
        store.close()

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with contextlib.suppress(FileNotFoundError):
        assert stat.S_IMODE(journal.stat().st_mode) == 0o600


async def test_every_record_survives_a_reopen(tmp_path: Path) -> None:
    path = tmp_path / "place_settings.db"
    first = SqlitePlaceSettingsStore(path=path)
    try:
        written = [await first.set_starting_viewers(place, ANYONE) for place in EVERY_PLACE]
        written[1] = await first.set_starting_viewers(EVERY_PLACE[1], OWNER)
    finally:
        first.close()

    assert await _export(path) == tuple(sorted(written, key=lambda one: one.place))


async def test_the_viewers_are_held_as_their_kind_and_their_ids(tmp_path: Path) -> None:
    """ADR-0417 §6: starting viewers as their JSON, the audience unset (§8:4)."""
    path = tmp_path / "place_settings.db"
    store = SqlitePlaceSettingsStore(path=path)
    try:
        await store.set_starting_viewers(CHAT, OWNER)
        await store.set_starting_viewers(LINE, ANYONE)
    finally:
        store.close()

    assert _rows(path) == [
        (CHAT, '{"kind":"named","names":["person:owner"]}', None),
        (LINE, '{"kind":"anyone","names":[]}', None),
    ]


async def test_two_handles_on_one_file_share_one_store(tmp_path: Path) -> None:
    path = tmp_path / "place_settings.db"
    one = SqlitePlaceSettingsStore(path=path)
    other = SqlitePlaceSettingsStore(path=path)
    try:
        await one.set_starting_viewers(MAIL, ANYONE)
        again = await other.set_starting_viewers(MAIL, OWNER)

        assert await one.settings(MAIL) == again
        assert len(_rows(path)) == 1
    finally:
        one.close()
        other.close()


# --- the label (ADR-0326 §5:3, ADR-0393 §8:2) -----------------------------------------


def test_a_new_store_writes_its_first_schema_version(tmp_path: Path) -> None:
    path = tmp_path / "place_settings.db"
    SqlitePlaceSettingsStore(path=path).close()

    with contextlib.closing(sqlite3.connect(path)) as conn:
        assert (
            conn.execute("PRAGMA user_version").fetchone()[0] == PLACE_SETTINGS_SCHEMA_VERSION == 2
        )


@pytest.mark.parametrize("version", [0, PLACE_SETTINGS_SCHEMA_VERSION + 1, 7])
async def test_a_file_of_another_schema_is_refused_untouched(tmp_path: Path, version: int) -> None:
    """A later build's file is refused, not read (ADR-0326 §5:3), and left as it was."""
    path = tmp_path / "place_settings.db"
    _sql(path, "CREATE TABLE settings(place TEXT PRIMARY KEY)", f"PRAGMA user_version = {version}")

    with pytest.raises(PlaceSettingsStoreError, match=f"schema version {version}"):
        SqlitePlaceSettingsStore(path=path)

    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert tables == {"settings"}
        assert conn.execute("SELECT count(*) FROM settings").fetchone()[0] == 0
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version


@pytest.mark.parametrize("version", [1, 2, PLACE_SETTINGS_SCHEMA_VERSION + 1, 7])
def test_a_labelled_file_with_no_tables_is_refused_untouched(tmp_path: Path, version: int) -> None:
    """ADR-0326 §5:3: a newer label is refused whether or not the file holds a table."""
    path = tmp_path / "place_settings.db"
    _sql(path, f"PRAGMA user_version = {version}")

    with pytest.raises(PlaceSettingsStoreError, match=f"schema version {version}"):
        SqlitePlaceSettingsStore(path=path)

    with contextlib.closing(sqlite3.connect(path)) as conn:
        assert conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version


# --- faults --------------------------------------------------------------------------


def test_a_path_that_cannot_be_opened_is_the_seams_error(tmp_path: Path) -> None:
    with pytest.raises(PlaceSettingsStoreError):
        SqlitePlaceSettingsStore(path=str(tmp_path / "bad\0name.db"))
    with pytest.raises(PlaceSettingsStoreError):
        SqlitePlaceSettingsStore(path=tmp_path / "missing" / "place_settings.db")


async def test_a_closed_backend_is_the_seams_error() -> None:
    store = SqlitePlaceSettingsStore(path=":memory:")
    store.close()

    with pytest.raises(PlaceSettingsStoreError):
        await store.settings(CHAT)
    with pytest.raises(PlaceSettingsStoreError):
        await store.set_starting_viewers(CHAT, ANYONE)
    with pytest.raises(PlaceSettingsStoreError):
        await store.export()


@pytest.mark.parametrize(
    ("place", "start_level"),
    [
        ("'conversation:chat-1'", "'not json'"),
        ("'conversation:chat-1'", """'{"kind":"everyone","names":[]}'"""),
        ("'conversation:chat-1'", """'{"kind":"anyone","names":["person:sam"]}'"""),
        ("'conversation:chat-1'", """'{"kind":"named","names":[""]}'"""),
        ("'conversation:chat-1'", "7"),
        ("' conversation:chat-1'", """'{"kind":"anyone","names":[]}'"""),
        ("'no-separator'", """'{"kind":"anyone","names":[]}'"""),
        ("X'00'", """'{"kind":"anyone","names":[]}'"""),
        ("'conversation:chat-1'", """'{"kind":"named","names":["person:sam"]}'"""),
        ("'conversation:chat-1'", """'{"kind":"anyone","people":[],"groups":[]}'"""),
    ],
    ids=[
        "json",
        "kind",
        "anyone-naming",
        "blank-id",
        "number",
        "spaced",
        "separator",
        "blob",
        "another-person",
        "a-people-set",
    ],
)
async def test_a_corrupt_row_is_the_seams_error(
    tmp_path: Path, place: str, start_level: str
) -> None:
    """A row that is not a place's settings is a fault, never read as a level."""
    path = tmp_path / "place_settings.db"
    SqlitePlaceSettingsStore(path=path).close()
    _sql(path, f"INSERT INTO settings(place, starting_viewers) VALUES ({place}, {start_level})")  # noqa: S608  # fixed test literals

    store = SqlitePlaceSettingsStore(path=path)
    try:
        with pytest.raises(PlaceSettingsStoreError, match="corrupt"):
            await store.export()
        if place == "'conversation:chat-1'":
            with pytest.raises(PlaceSettingsStoreError, match="corrupt"):
                await store.settings(CHAT)
    finally:
        store.close()


#: Audiences a row may not hold beside valid starting viewers (#4040): not viewers, another
#: person (ADR-0417 §10:2), one outside the starting viewers (ADR-0414 §7:2), not text.
_CORRUPT_AUDIENCES: Final = (
    pytest.param("'not json'", id="json"),
    pytest.param("""'{"kind":"named","names":["person:sam"]}'""", id="another-person"),
    pytest.param(
        """'{"kind":"named","names":["person:owner","person:sam"]}'""",
        id="the-owner-beside-another",
    ),
    pytest.param("""'{"kind":"anyone","names":[]}'""", id="wider-than-the-starting-viewers"),
    pytest.param("7", id="number"),
)

#: The valid starting viewers each corrupt audience is stored beside: the owner.
_OWNERS_VIEWERS: Final = """'{"kind":"named","names":["person:owner"]}'"""


@pytest.mark.parametrize("audience", _CORRUPT_AUDIENCES)
async def test_a_row_with_a_corrupt_audience_is_the_seams_error_on_read(
    tmp_path: Path, audience: str
) -> None:
    """#4040: an audience no record may hold is a fault, never exported or read."""
    path = tmp_path / "place_settings.db"
    SqlitePlaceSettingsStore(path=path).close()
    row = f"VALUES ('{CHAT}', {_OWNERS_VIEWERS}, {audience})"
    _sql(
        path, f"INSERT INTO settings(place, starting_viewers, audience) {row}"
    )  # fixed test literals

    store = SqlitePlaceSettingsStore(path=path)
    try:
        with pytest.raises(PlaceSettingsStoreError, match="corrupt"):
            await store.export()
        with pytest.raises(PlaceSettingsStoreError, match="corrupt"):
            await store.settings(CHAT)
    finally:
        store.close()


@pytest.mark.parametrize("audience", _CORRUPT_AUDIENCES)
async def test_a_write_over_a_row_with_a_corrupt_audience_changes_nothing(
    tmp_path: Path, audience: str
) -> None:
    """#4040, ADR-0393 §3:5: neither write overwrites a row whose audience is corrupt."""
    path = tmp_path / "place_settings.db"
    SqlitePlaceSettingsStore(path=path).close()
    row = f"VALUES ('{CHAT}', {_OWNERS_VIEWERS}, {audience})"
    _sql(
        path, f"INSERT INTO settings(place, starting_viewers, audience) {row}"
    )  # fixed test literals
    before = _rows(path)

    store = SqlitePlaceSettingsStore(path=path)
    try:
        with pytest.raises(PlaceSettingsStoreError, match="corrupt"):
            await store.set_starting_viewers(CHAT, ANYONE)
        with pytest.raises(PlaceSettingsStoreError, match="corrupt"):
            await store.set_audience(CHAT, OWNER, starting_viewers=OWNER)
    finally:
        store.close()

    assert _rows(path) == before


async def test_a_write_over_a_corrupt_row_is_the_seams_error_and_changes_nothing(
    tmp_path: Path,
) -> None:
    """A standing row that is not a place's settings is a fault, never overwritten (§3:5)."""
    path = tmp_path / "place_settings.db"
    SqlitePlaceSettingsStore(path=path).close()
    _sql(path, f"INSERT INTO settings(place, starting_viewers) VALUES ('{CHAT}', 'not json')")  # noqa: S608  # fixed test literals
    before = _rows(path)

    store = SqlitePlaceSettingsStore(path=path)
    try:
        with pytest.raises(PlaceSettingsStoreError, match="corrupt"):
            await store.set_starting_viewers(CHAT, ANYONE)
    finally:
        store.close()

    assert _rows(path) == before == [(CHAT, "not json", None)]


@pytest.mark.parametrize(
    ("event", "place"), [("UPDATE", CHAT), ("INSERT", LINE)], ids=["replace", "new"]
)
async def test_a_write_the_backend_fails_after_changing_a_row_is_rolled_back(
    tmp_path: Path, event: str, place: str
) -> None:
    """No fault changes a place's settings (ADR-0393 §3:5), even one after the row changed.

    ``RAISE(FAIL)`` in an ``AFTER`` trigger keeps the row's change in its statement, so
    only the store's rolling back of the whole step leaves the settings as they stood.
    """
    path = tmp_path / "place_settings.db"
    store = SqlitePlaceSettingsStore(path=path)
    try:
        standing = await store.set_starting_viewers(CHAT, OWNER)
        _sql(
            path,
            f"CREATE TRIGGER refuse AFTER {event} ON settings "
            "BEGIN SELECT RAISE(FAIL, 'refused'); END",
        )
        before = _rows(path)

        with pytest.raises(PlaceSettingsStoreError, match="refused"):
            await store.set_starting_viewers(place, ANYONE)

        assert _rows(path) == before
        assert await store.export() == (standing,)

        _sql(path, "DROP TRIGGER refuse")
        written = await store.set_starting_viewers(place, ANYONE)
        assert await store.settings(place) == written
    finally:
        store.close()


async def test_a_cancelled_call_keeps_the_connection_until_its_worker_is_done(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered = threading.Event()
    release = threading.Event()
    store = SqlitePlaceSettingsStore(path=tmp_path / "place_settings.db")
    write = store._set_starting_sync  # the worker under test is held mid-write
    readings = iter([True, False])

    def slow_write(place: str, starting: Viewers) -> PlaceSettings:
        if next(readings):
            entered.set()
            release.wait(timeout=5)
        return write(place, starting)

    monkeypatch.setattr(store, "_set_starting_sync", slow_write)
    try:
        first = asyncio.create_task(store.set_starting_viewers(CHAT, ANYONE))
        await asyncio.to_thread(entered.wait, 5)
        first.cancel()
        second = asyncio.create_task(store.set_starting_viewers(MAIL, OWNER))
        await asyncio.sleep(0.05)
        assert not second.done()  # the lock is still held for the running worker

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert (await second).place == MAIL
        assert [one.place for one in await store.export()] == [MAIL, CHAT]
    finally:
        release.set()
        store.close()


async def test_a_standing_audience_stands_and_bounds_every_later_write(tmp_path: Path) -> None:
    """ADR-0414 §7:2, ADR-0417 §6: starting viewers that keep the standing audience inside
    them are written, the audience as it was; ones that would leave it outside are refused
    with nothing changed. No member sets an audience, so the case writes one into the file."""
    path = tmp_path / "place_settings.db"
    store = SqlitePlaceSettingsStore(path=path)
    try:
        await store.set_starting_viewers(CHAT, OWNER)
    finally:
        store.close()
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(
            "UPDATE settings SET audience = ? WHERE place = ?", (OWNER.model_dump_json(), CHAT)
        )
        conn.commit()

    store = SqlitePlaceSettingsStore(path=path)
    try:
        widened = await store.set_starting_viewers(CHAT, ANYONE)
        with pytest.raises(ValueError, match="audience"):
            await store.set_starting_viewers(CHAT, Viewers.no_one())
        held = await store.settings(CHAT)
    finally:
        store.close()

    assert widened.audience == OWNER
    assert held == widened
