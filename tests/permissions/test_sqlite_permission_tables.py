"""SqlitePermissionTableStore passes the shared suite, and what only a file owes (ADR-0418 §3).

The binding runs the store through
:class:`~permission_table_store_contract.PermissionTableStoreContract`. Below it, what only
a persistent store has: an owner-only file that holds no kind until its starting tables
are written, kinds and rows and removals that survive a reopen, two handles on one file
deciding as one store, the schema label that advances the line store's file's (§3:12)
and then the table store's own for each kind's stated audience (ADR-0420 §12:3),
**a file the line store wrote stepped in place, every line dropped** (§3:13, over the
file the previous release's own line store wrote, ADR-0326 §4:2), **a file the table store
wrote before the audience stepped in place, no one written on every held kind and every
row kept** (ADR-0444 §12:1, §12:2, over the file the previous release's own table store
wrote), the seam's error for a backend fault and a corrupt row or audience, identifiers
minted again rather than reused, and a cancelled call that keeps the connection until its
worker is done.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import shutil
import sqlite3
import stat
import threading
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import structlog.testing
from permission_table_store_contract import (
    EMAIL,
    EMAIL_START,
    SEARCH,
    SEARCH_START,
    SOMEONE,
    START,
    PermissionTableStoreContract,
    PermissionTableStoreFactory,
    changed,
    ticking,
)

from ai_assistant.core.errors import PermissionTableStoreError
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    CallKind,
    KindAudience,
    Row,
    RowChange,
    RowChangeKind,
    Sureness,
    Viewers,
)
from ai_assistant.permissions import tables as tables_module
from ai_assistant.permissions.tables import (
    LINE_STORE_SCHEMA_VERSION,
    PERMISSION_TABLES_SCHEMA_VERSION,
    ROWS_ONLY_SCHEMA_VERSION,
    SqlitePermissionTableStore,
    _audience_from,
    _row_from,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator

    from ai_assistant.core.protocols import PermissionTableStore

pytestmark = pytest.mark.anyio


class TestSqlitePermissionTableStoreContract(PermissionTableStoreContract):
    """Runs SqlitePermissionTableStore through the shared PermissionTableStore suite."""

    @pytest.fixture
    def opened(self) -> Iterator[list[SqlitePermissionTableStore]]:
        held: list[SqlitePermissionTableStore] = []
        yield held
        for store in held:
            store.close()

    @pytest.fixture
    def factory(
        self, tmp_path: Path, opened: list[SqlitePermissionTableStore]
    ) -> PermissionTableStoreFactory:
        def build(*, now: Callable[[], datetime]) -> PermissionTableStore:
            store = SqlitePermissionTableStore(
                path=tmp_path / f"permission_lines-{len(opened)}.db", now=now
            )
            opened.append(store)
            return store

        return build


def _open(
    path: Path | str,
    *,
    now: Callable[[], datetime] | None = None,
    new_id: Callable[[], str] | None = None,
) -> SqlitePermissionTableStore:
    """The store at ``path``, on a ticking clock from ``START`` where none is named."""
    if new_id is None:
        return SqlitePermissionTableStore(path=path, now=now or ticking())
    return SqlitePermissionTableStore(path=path, now=now or ticking(), new_id=new_id)


def _sql(path: Path, *statements: str) -> None:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        for statement in statements:
            conn.execute(statement)
        conn.commit()


def _count(path: Path, table: str) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        found: int = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608 — the test's own table names
        return found


# --- persistence -------------------------------------------------------------------


async def test_the_file_is_owner_only(tmp_path: Path) -> None:
    path = tmp_path / "permission_lines.db"
    journal = tmp_path / "permission_lines.db-journal"
    journal.write_bytes(b"")
    journal.chmod(0o644)

    store = _open(path)
    try:
        await store.write_starting_tables([EMAIL_START])
    finally:
        store.close()

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with contextlib.suppress(FileNotFoundError):
        assert stat.S_IMODE(journal.stat().st_mode) == 0o600


async def test_no_opening_holds_a_kind(tmp_path: Path) -> None:
    """A kind is held from the step that writes its starting table, never from an opening."""
    path = tmp_path / "permission_lines.db"
    _open(path).close()
    _open(path).close()

    assert _count(path, "kinds") == _count(path, "rows") == 0


async def test_every_kind_row_and_removal_survives_a_reopen(tmp_path: Path) -> None:
    path = tmp_path / "permission_lines.db"
    first = _open(path)
    try:
        await first.write_starting_tables([EMAIL_START, SEARCH_START])
        (row,) = changed(await first.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)).made
        (gone,) = changed(
            await first.set_threshold(EMAIL, SOMEONE, Sureness.NORMAL, by=OWNER_PERSON_ID)
        ).removed
        changed(await first.set_default_rows(SEARCH, None, unknown_may=True, by=OWNER_PERSON_ID))
        tables = await first.tables()
        history = await first.history(EMAIL)
    finally:
        first.close()

    again = _open(path)
    try:
        assert await again.tables() == tables
        assert await again.history(EMAIL) == history
        assert await again.row(row.id) == gone
        # What the reopened store holds still decides.
        assert await again.write_starting_tables([EMAIL_START]) == ()
        repeat = await again.set_threshold(EMAIL, SOMEONE, Sureness.NORMAL, by=OWNER_PERSON_ID)
        assert repeat == RowChange(kind=RowChangeKind.UNCHANGED)
    finally:
        again.close()


async def test_two_handles_on_one_file_share_one_store(tmp_path: Path) -> None:
    """Each write's one step holds across handles, as across processes."""
    path = tmp_path / "permission_lines.db"
    one = _open(path)
    other = _open(path)
    try:
        assert await one.write_starting_tables([EMAIL_START]) == (EMAIL,)
        assert await other.write_starting_tables([EMAIL_START]) == ()
        (row,) = changed(await one.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)).made
        again = await other.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)
        (gone,) = changed(await other.remove_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)).removed

        assert again == RowChange(kind=RowChangeKind.UNCHANGED)
        assert gone.id == row.id
        assert await one.row(row.id) == gone
    finally:
        one.close()
        other.close()


class _Holding:
    """A ``new_id`` whose first minting waits, inside its write's step, until released."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self._minted = 0

    def __call__(self) -> str:
        self._minted += 1
        if self._minted == 1:
            self.entered.set()
            self.release.wait(timeout=5)
        return f"row:held-{self._minted}"


class _Watching:
    """What one handle's connection began running, as SQLite traces each statement."""

    def __init__(self, store: SqlitePermissionTableStore) -> None:
        self.began = threading.Event()
        self.read = threading.Event()
        # The trace runs as each statement starts, before a ``BEGIN`` waits for a lock.
        store._conn.set_trace_callback(self._saw)

    def _saw(self, statement: str) -> None:
        if statement.startswith("BEGIN"):
            self.began.set()
        elif statement.startswith("SELECT"):
            self.read.set()


async def _contend[T](
    first: Callable[[], Awaitable[T]],
    second: Callable[[], Awaitable[T]],
    holding: _Holding,
    watching: _Watching,
) -> tuple[T, T]:
    """Hold ``first`` inside its step until ``second`` has begun its own, then release.

    ``second`` is seen to begin its step while ``first`` holds its one, and seen to read
    nothing until ``first`` lets go: a write that read and then wrote outside one step
    would read the absence ``first`` is about to fill, and fail here.
    """
    one: asyncio.Future[T] = asyncio.ensure_future(first())
    assert await asyncio.to_thread(holding.entered.wait, 5)
    other: asyncio.Future[T] = asyncio.ensure_future(second())
    assert await asyncio.to_thread(watching.began.wait, 5)
    assert not await asyncio.to_thread(watching.read.wait, 0.3)
    holding.release.set()
    return await one, await other


async def test_two_handles_contending_for_one_kinds_starting_table_write_it_once(
    tmp_path: Path,
) -> None:
    path = tmp_path / "permission_lines.db"
    _open(path).close()
    holding = _Holding()
    one = _open(path, new_id=holding)
    other = _open(path)
    try:
        written = await _contend(
            lambda: one.write_starting_tables([SEARCH_START]),
            lambda: other.write_starting_tables([SEARCH_START]),
            holding,
            _Watching(other),
        )

        assert written == ((SEARCH,), ())
        assert len(await other.history(SEARCH)) == 2
    finally:
        holding.release.set()
        one.close()
        other.close()


async def test_two_handles_contending_for_one_speakers_row_make_one(tmp_path: Path) -> None:
    path = tmp_path / "permission_lines.db"
    seed = _open(path)
    try:
        await seed.write_starting_tables([EMAIL_START])
    finally:
        seed.close()
    holding = _Holding()
    one = _open(path, new_id=holding)
    other = _open(path)
    try:
        first, second = await _contend(
            lambda: one.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID),
            lambda: other.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID),
            holding,
            _Watching(other),
        )

        assert first.kind is RowChangeKind.CHANGED
        assert second == RowChange(kind=RowChangeKind.UNCHANGED)
        history = await other.history(EMAIL)
        assert [one.subject for one in history] == [history[0].subject, SOMEONE]
    finally:
        holding.release.set()
        one.close()
        other.close()


def test_a_new_store_advances_the_line_stores_label(tmp_path: Path) -> None:
    """ADR-0418 §3:12: the table store's schema change advances the file's label, and
    ADR-0420 §12:3's advances it once more, for each kind's stated audience."""
    path = tmp_path / "permission_lines.db"
    _open(path).close()

    with contextlib.closing(sqlite3.connect(path)) as conn:
        assert (
            conn.execute("PRAGMA user_version").fetchone()[0]
            == PERMISSION_TABLES_SCHEMA_VERSION
            == ROWS_ONLY_SCHEMA_VERSION + 1
            == LINE_STORE_SCHEMA_VERSION + 2
        )


# --- a file the line store wrote (ADR-0418 §3:12, §3:13; ADR-0326 §4:2) ----------------
#
# ``tests/permissions/legacy/permission_lines-before-adr-0418.db`` was written by the
# previous release's own ``SqlitePermissionLineStore`` (the build at ``7f93210e8``, at its
# label ``1``), through its public ``record_making`` and ``record_removal`` alone, never by
# hand-built SQL: a grant to the owner on ``search_memories`` and a limit to anyone on
# ``send_email``, standing, and a grant on ``report_current_time``, removed. Beside it,
# ``permission_lines-before-adr-0418.json`` is what that build read back. On the owner's
# ruling recorded on issue #4008 (ADR-0326 §3:4, §4:4), the step drops every line, standing
# or removed, and the file holds no kind until the hub's start writes its starting tables.

_LEGACY: Final = Path(__file__).parent / "legacy"
_LINES_FIXTURE: Final = _LEGACY / "permission_lines-before-adr-0418.db"
_LINES_READ_BACK: Final = _LEGACY / "permission_lines-before-adr-0418.json"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _label_and_tables(path: Path) -> tuple[int, set[str]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        label = int(conn.execute("PRAGMA user_version").fetchone()[0])
        names = {
            str(one[0])
            for one in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    return label, names


@pytest.fixture
def legacy_lines(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "permission_lines.db"
    shutil.copyfile(_LINES_FIXTURE, target)
    return target


def test_the_fixture_is_the_previous_releases_line_store_file() -> None:
    """Labelled 1, holding the line store's table alone, two lines standing and one removed."""
    label, names = _label_and_tables(_LINES_FIXTURE)
    assert label == LINE_STORE_SCHEMA_VERSION == 1
    assert names == {"lines", "sqlite_sequence"}
    read = json.loads(_LINES_READ_BACK.read_text())
    assert [one["id"] for one in read["standing"]] == ["line:legacy-grant", "line:legacy-limit"]
    assert read["lines"]["line:legacy-removed"]["removed_at"] is not None
    with contextlib.closing(sqlite3.connect(_LINES_FIXTURE)) as conn:
        assert conn.execute("SELECT count(*) FROM lines").fetchone()[0] == 3


async def test_the_step_drops_every_line_and_holds_no_kind(legacy_lines: Path) -> None:
    """§3:13: no line is kept, standing or removed; the store's tables are made, holding
    no kind, at its own label; no refusal (ADR-0326 §5:1)."""
    with structlog.testing.capture_logs() as logs:
        store = _open(legacy_lines)
    try:
        assert await store.tables() == ()
        assert await store.history(EMAIL) == ()
        assert await store.row("line:legacy-grant") is None
    finally:
        store.close()

    label, names = _label_and_tables(legacy_lines)
    assert label == PERMISSION_TABLES_SCHEMA_VERSION
    assert "lines" not in names
    assert {"kinds", "rows"} <= names
    with contextlib.closing(sqlite3.connect(legacy_lines)) as conn:
        sequences = {str(one[0]) for one in conn.execute("SELECT name FROM sqlite_sequence")}
    assert "lines" not in sequences
    (dropped,) = [one for one in logs if one["event"] == "permission_lines_dropped"]
    assert (dropped["standing"], dropped["removed"]) == (2, 1)
    assert not any("legacy" in str(value) for one in logs for value in one.values())


async def test_the_stepped_file_takes_the_starting_tables_and_a_second_open_steps_nothing(
    legacy_lines: Path,
) -> None:
    """The step runs once; the file then holds what the hub's start writes, across a
    reopen, and no row reuses a dropped line's identifier."""
    store = _open(legacy_lines)
    try:
        assert await store.write_starting_tables([EMAIL_START, SEARCH_START]) == (EMAIL, SEARCH)
        held = await store.tables()
    finally:
        store.close()
    once = _digest(legacy_lines)

    again = _open(legacy_lines)
    try:
        assert await again.tables() == held
    finally:
        again.close()
    assert _label_and_tables(legacy_lines)[0] == PERMISSION_TABLES_SCHEMA_VERSION
    assert _digest(legacy_lines) == once


async def test_a_step_failing_after_the_drop_leaves_the_file_as_it_was_and_is_retried(
    legacy_lines: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: the drop, the new tables and the new label land together or not at
    all. A step that fails after the lines are dropped, as the tables are created, rolls
    the drop back: the file keeps its label, its table and every line; the next open steps
    it again."""
    before = _digest(legacy_lines)
    monkeypatch.setattr(tables_module, "_SCHEMA", (*tables_module._SCHEMA, "NOT SQL"))

    with pytest.raises(PermissionTableStoreError):
        _open(legacy_lines)

    assert _digest(legacy_lines) == before
    assert _label_and_tables(legacy_lines) == (
        LINE_STORE_SCHEMA_VERSION,
        {"lines", "sqlite_sequence"},
    )
    with contextlib.closing(sqlite3.connect(legacy_lines)) as conn:
        assert conn.execute("SELECT count(*) FROM lines").fetchone()[0] == 3

    monkeypatch.undo()
    store = _open(legacy_lines)
    try:
        assert await store.tables() == ()
    finally:
        store.close()
    label, names = _label_and_tables(legacy_lines)
    assert label == PERMISSION_TABLES_SCHEMA_VERSION
    assert "lines" not in names


@pytest.mark.parametrize("extra", ["CREATE TABLE kinds(capability TEXT)", "CREATE TABLE other(x)"])
async def test_a_file_at_the_line_stores_label_beside_other_tables_is_refused_untouched(
    legacy_lines: Path, extra: str
) -> None:
    """A file no release wrote is not stepped: refused before anything is written."""
    _sql(legacy_lines, extra)
    before = _digest(legacy_lines)

    with pytest.raises(PermissionTableStoreError, match="line store never wrote"):
        _open(legacy_lines)

    assert _digest(legacy_lines) == before


@pytest.mark.parametrize("version", [0, PERMISSION_TABLES_SCHEMA_VERSION + 1, 7])
async def test_a_file_of_another_schema_is_refused_untouched(tmp_path: Path, version: int) -> None:
    path = tmp_path / "permission_lines.db"
    _sql(path, "CREATE TABLE lines(id TEXT PRIMARY KEY)", f"PRAGMA user_version = {version}")

    with pytest.raises(PermissionTableStoreError, match=f"schema version {version}"):
        _open(path)

    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert tables == {"lines"}
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version


@pytest.mark.parametrize(
    "version", [1, ROWS_ONLY_SCHEMA_VERSION, PERMISSION_TABLES_SCHEMA_VERSION, 7]
)
def test_a_labelled_file_with_no_tables_is_refused_untouched(tmp_path: Path, version: int) -> None:
    """ADR-0326 §5:3: a label is refused where the file holds no table, its own included."""
    path = tmp_path / "permission_lines.db"
    _sql(path, f"PRAGMA user_version = {version}")

    with pytest.raises(PermissionTableStoreError, match=f"schema version {version}"):
        _open(path)

    with contextlib.closing(sqlite3.connect(path)) as conn:
        assert conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version


# --- faults ------------------------------------------------------------------------


def test_a_path_that_cannot_be_opened_is_the_seams_error(tmp_path: Path) -> None:
    with pytest.raises(PermissionTableStoreError):
        _open(str(tmp_path / "bad\0name.db"))
    with pytest.raises(PermissionTableStoreError):
        _open(tmp_path / "missing" / "permission_lines.db")


async def test_a_closed_backend_is_the_seams_error() -> None:
    store = SqlitePermissionTableStore(path=":memory:")
    store.close()

    for member in (
        store.tables,
        lambda: store.table(EMAIL),
        lambda: store.row("row:1"),
        lambda: store.history(EMAIL),
        lambda: store.audience_history(EMAIL),
        lambda: store.write_starting_tables([EMAIL_START]),
        lambda: store.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID),
        lambda: store.set_threshold(EMAIL, SOMEONE, Sureness.WEAK, by=OWNER_PERSON_ID),
        lambda: store.remove_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID),
        lambda: store.set_default_rows(EMAIL, None, unknown_may=False, by=OWNER_PERSON_ID),
        lambda: store.set_audience(EMAIL, Viewers.anyone(), by=OWNER_PERSON_ID),
    ):
        with pytest.raises(PermissionTableStoreError):
            await member()


_A_ROW = (
    "INSERT INTO rows(id, capability, name, subject, threshold, made_by, made_at) "
    "VALUES ('row:x', 'send_email', 'any', {subject}, {threshold}, {made_by}, {made_at})"
)


def _row(**values: str) -> str:
    fields = {
        "subject": "'person:someone-else'",
        "threshold": "'normal'",
        "made_by": "'person:owner'",
        "made_at": "'2026-12-06T09:00:00+00:00'",
    }
    return _A_ROW.format(**(fields | values))


@pytest.mark.parametrize(
    "statement",
    [
        _row(subject="'entity:hub'"),
        _row(subject="'group:household'"),
        _row(subject="'someone'"),
        _row(threshold="'strong'"),
        _row(threshold="NULL"),
        _row(subject="'unknown'"),
        _row(made_by="'group:household'"),
        _row(made_at="'not-an-instant'"),
    ],
    ids=[
        "hub",
        "group",
        "not-an-identifier",
        "threshold",
        "no-threshold",
        "unknown-with-a-threshold",
        "maker",
        "instant",
    ],
)
async def test_a_corrupt_row_is_the_seams_error(tmp_path: Path, statement: str) -> None:
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([EMAIL_START])
    finally:
        store.close()
    _sql(path, statement)

    store = _open(path)
    try:
        for member in (
            store.tables,
            lambda: store.table(EMAIL),
            lambda: store.row("row:x"),
            lambda: store.history(EMAIL),
            lambda: store.add_row(EMAIL, OWNER_PERSON_ID, by=OWNER_PERSON_ID),
        ):
            with pytest.raises(PermissionTableStoreError, match="corrupt"):
                await member()
    finally:
        store.close()
    assert _count(path, "rows") == 2


@pytest.mark.parametrize(
    "removal",
    [
        "removed_at = ''",
        "removed_at = 'not-an-instant'",
        "removed_by = 'person:owner'",
        "removed_at = '2026-12-06T09:00:05+00:00'",
    ],
    ids=["blank-instant", "bad-instant", "remover-only", "instant-only"],
)
async def test_a_corrupt_removal_fails_the_read_rather_than_hide_its_row(
    tmp_path: Path, removal: str
) -> None:
    """A stricter own row whose removal is corrupt never leaves its speaker the default."""
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([SEARCH_START])
        changed(await store.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID))
        (own,) = changed(
            await store.set_threshold(SEARCH, SOMEONE, Sureness.CONFIRMED, by=OWNER_PERSON_ID)
        ).made
    finally:
        store.close()
    _sql(path, f"UPDATE rows SET {removal} WHERE id = '{own.id}'")  # noqa: S608 — the test's own values

    store = _open(path)
    try:
        for member in (
            store.tables,
            lambda: store.table(SEARCH),
            lambda: store.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID),
            lambda: store.set_threshold(SEARCH, SOMEONE, Sureness.WEAK, by=OWNER_PERSON_ID),
            lambda: store.remove_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID),
            lambda: store.set_default_rows(SEARCH, None, unknown_may=False, by=OWNER_PERSON_ID),
        ):
            with pytest.raises(PermissionTableStoreError, match="corrupt"):
                await member()
    finally:
        store.close()
    assert _count(path, "rows") == 4


@pytest.mark.parametrize(
    "column", ["id", "capability", "name", "subject", "threshold", "made_by", "made_at"]
)
async def test_the_file_refuses_a_column_that_holds_no_text(tmp_path: Path, column: str) -> None:
    """A BLOB in a key a query filters on would hide its row; the file refuses it."""
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([EMAIL_START])
        changed(await store.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))
        history = await store.history(EMAIL)
    finally:
        store.close()

    with pytest.raises(sqlite3.IntegrityError, match="cannot store BLOB"):
        _sql(path, f"UPDATE rows SET {column} = CAST({column} AS BLOB) WHERE seq = 2")  # noqa: S608 — the test's own values

    store = _open(path)
    try:
        assert await store.history(EMAIL) == history
    finally:
        store.close()


@pytest.mark.parametrize("column", range(9))
def test_a_stored_value_that_is_not_text_is_a_corrupt_row(column: int) -> None:
    """Read back, a non-text value is refused rather than coerced to text."""
    stored: list[object] = [
        "row:x",
        "send_email",
        "any",
        SOMEONE,
        "normal",
        OWNER_PERSON_ID,
        "2026-12-06T09:00:00+00:00",
        None,
        None,
    ]
    stored[column] = b"row:x"

    with pytest.raises(PermissionTableStoreError, match="corrupt"):
        _row_from(stored)


@pytest.mark.parametrize("member", ["set_threshold", "set_default_rows"])
async def test_a_replacement_that_fails_after_its_removal_keeps_the_row_standing(
    tmp_path: Path, member: str
) -> None:
    """A replacement is one step: a fault after the removal undoes the removal (§2:7)."""
    path = tmp_path / "permission_lines.db"
    store = _open(path, new_id=_Minting())
    try:
        await store.write_starting_tables([EMAIL_START])
        changed(await store.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))
        tables = await store.tables()
        history = await store.history(EMAIL)
    finally:
        store.close()

    # Every identifier this handle mints is one a row already carries, so the replacement
    # fails after its removal has been written inside the step.
    store = _open(path, new_id=lambda: history[0].id)
    try:
        replace = (
            store.set_threshold(EMAIL, SOMEONE, Sureness.NORMAL, by=OWNER_PERSON_ID)
            if member == "set_threshold"
            else store.set_default_rows(
                EMAIL, Sureness.NORMAL, unknown_may=False, by=OWNER_PERSON_ID
            )
        )
        with pytest.raises(PermissionTableStoreError, match="minted"):
            await replace
        assert await store.tables() == tables
    finally:
        store.close()

    again = _open(path)
    try:
        assert await again.tables() == tables
        assert await again.history(EMAIL) == history
    finally:
        again.close()


@pytest.mark.parametrize(
    "damage",
    [
        "UPDATE rows SET capability = '' WHERE seq = 2",
        "UPDATE rows SET name = 'other' WHERE seq = 2",
        "DELETE FROM kinds",
    ],
    ids=["blank-capability", "unheld-kind", "kind-record-gone"],
)
async def test_a_row_of_no_held_kind_fails_the_read_rather_than_hide(
    tmp_path: Path, damage: str
) -> None:
    """A stricter own row moved out of its kind never leaves its speaker the default."""
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([SEARCH_START])
        changed(await store.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID))
        changed(await store.set_threshold(SEARCH, SOMEONE, Sureness.CONFIRMED, by=OWNER_PERSON_ID))
    finally:
        store.close()
    _sql(path, damage)

    store = _open(path)
    try:
        for member in (
            store.tables,
            lambda: store.table(SEARCH),
            lambda: store.history(SEARCH),
            lambda: store.write_starting_tables([SEARCH_START]),
            lambda: store.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID),
            lambda: store.set_threshold(SEARCH, SOMEONE, Sureness.WEAK, by=OWNER_PERSON_ID),
            lambda: store.remove_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID),
            lambda: store.set_default_rows(SEARCH, None, unknown_may=False, by=OWNER_PERSON_ID),
        ):
            with pytest.raises(PermissionTableStoreError, match="corrupt"):
                await member()
    finally:
        store.close()


async def test_standing_rows_that_make_no_table_are_the_seams_error(tmp_path: Path) -> None:
    """A default row above weak beside Unknown's row is no table (§2:9)."""
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([EMAIL_START])
    finally:
        store.close()
    _sql(path, _row(subject="'unknown'", threshold="NULL"))

    store = _open(path)
    try:
        with pytest.raises(PermissionTableStoreError, match="do not make a table"):
            await store.table(EMAIL)
    finally:
        store.close()


async def test_a_write_whose_clock_fails_writes_nothing(tmp_path: Path) -> None:
    readings = iter([START, datetime(2026, 12, 6)])  # noqa: DTZ001  # the naive reading under test
    path = tmp_path / "permission_lines.db"
    store = _open(path, now=lambda: next(readings))
    try:
        await store.write_starting_tables([SEARCH_START])
        before = await store.tables()

        with pytest.raises(PermissionTableStoreError, match="clock"):
            await store.set_default_rows(SEARCH, None, unknown_may=False, by=OWNER_PERSON_ID)

        assert await store.tables() == before
    finally:
        store.close()
    assert _count(path, "rows") == 2


async def test_a_starting_step_whose_clock_fails_holds_no_kind(tmp_path: Path) -> None:
    path = tmp_path / "permission_lines.db"
    store = _open(path, now=lambda: datetime(2026, 12, 6))  # noqa: DTZ001  # the naive reading under test
    try:
        with pytest.raises(PermissionTableStoreError, match="clock"):
            await store.write_starting_tables([EMAIL_START])

        assert await store.tables() == ()
    finally:
        store.close()
    assert _count(path, "kinds") == 0


# --- identifiers and cancellation --------------------------------------------------


class _Minting:
    """A ``new_id`` that mints the identifiers given in turn, then fresh ones."""

    def __init__(self, *ids: str) -> None:
        self._ids = list(ids)
        self._fresh = 0

    def __call__(self) -> str:
        if self._ids:
            return self._ids.pop(0)
        self._fresh += 1
        return f"row:fresh-{self._fresh}"


async def test_an_identifier_a_removed_row_carries_is_minted_again(tmp_path: Path) -> None:
    """ADR-0418 §2:5: an identifier is never reused, a removed row's included."""
    store = _open(tmp_path / "permission_lines.db", new_id=_Minting("row:one", "row:one"))
    try:
        await store.write_starting_tables([EMAIL_START])
        (start,) = await store.history(EMAIL)
        changed(await store.set_default_rows(EMAIL, None, unknown_may=True, by=OWNER_PERSON_ID))
        (unknowns,) = (one for one in await store.history(EMAIL) if one.subject is UNKNOWN)
    finally:
        store.close()

    assert start.id == "row:one"
    assert unknowns.id == "row:fresh-1"


async def test_one_step_never_mints_one_identifier_twice(tmp_path: Path) -> None:
    store = _open(tmp_path / "permission_lines.db", new_id=_Minting("row:a", "row:a"))
    try:
        await store.write_starting_tables([SEARCH_START])
        ids = [one.id for one in await store.history(SEARCH)]
    finally:
        store.close()

    assert ids == ["row:a", "row:fresh-1"]


async def test_a_factory_that_keeps_minting_a_held_identifier_fails_untouched(
    tmp_path: Path,
) -> None:
    path = tmp_path / "permission_lines.db"
    store = _open(path, new_id=lambda: "row:one")
    try:
        await store.write_starting_tables([EMAIL_START])
        before = await store.tables()

        with pytest.raises(PermissionTableStoreError, match="minted"):
            await store.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)
        with pytest.raises(PermissionTableStoreError, match="minted"):
            await store.write_starting_tables([SEARCH_START])

        assert await store.tables() == before
    finally:
        store.close()
    assert _count(path, "rows") == 1
    assert _count(path, "kinds") == 1


@pytest.mark.parametrize("minted", ["", "  ", 7])
async def test_a_minted_identifier_that_is_not_one_is_the_seams_error(
    tmp_path: Path, minted: object
) -> None:
    store = _open(tmp_path / "permission_lines.db", new_id=lambda: minted)  # type: ignore[arg-type, return-value]  # the malformed factory under test
    try:
        with pytest.raises(PermissionTableStoreError, match="not one"):
            await store.write_starting_tables([EMAIL_START])

        assert await store.tables() == ()
    finally:
        store.close()


async def test_a_cancelled_call_keeps_the_connection_until_its_worker_is_done(
    tmp_path: Path,
) -> None:
    entered = threading.Event()
    release = threading.Event()
    minted = iter(["row:start", "row:slow", "row:second"])

    def slow_id() -> str:
        attempt = next(minted)
        if attempt == "row:slow":
            entered.set()
            release.wait(timeout=5)
        return attempt

    store = _open(tmp_path / "permission_lines.db", new_id=slow_id)
    try:
        await store.write_starting_tables([EMAIL_START])
        first = asyncio.create_task(store.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))
        await asyncio.to_thread(entered.wait, 5)
        first.cancel()
        second = asyncio.create_task(store.add_row(EMAIL, OWNER_PERSON_ID, by=OWNER_PERSON_ID))
        await asyncio.sleep(0.05)
        assert not second.done()  # the lock is still held for the running worker

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        (made,) = changed(await second).made
        assert made.id == "row:second"
        assert [one.id for one in await store.history(EMAIL)] == [
            "row:start",
            "row:slow",
            "row:second",
        ]
    finally:
        release.set()
        store.close()


# --- a kind's stated audience, as the file keeps it (ADR-0420 §3:10, ADR-0444 §3:2) ------


async def test_every_audience_and_its_history_survive_a_reopen(tmp_path: Path) -> None:
    path = tmp_path / "permission_lines.db"
    first = _open(path)
    try:
        await first.write_starting_tables([EMAIL_START, SEARCH_START])
        named = Viewers.named(["group:household", SOMEONE])
        changed(await first.set_audience(EMAIL, named, by=OWNER_PERSON_ID))
        changed(await first.set_audience(SEARCH, Viewers.anyone(), by=OWNER_PERSON_ID))
        tables = await first.tables()
        history = await first.audience_history(EMAIL)
    finally:
        first.close()

    again = _open(path)
    try:
        assert await again.tables() == tables
        assert await again.audience_history(EMAIL) == history
        assert [one.audience for one in history] == [Viewers.no_one(), named]
        # What the reopened store holds still decides.
        repeat = await again.set_audience(EMAIL, named, by=OWNER_PERSON_ID)
        assert repeat == RowChange(kind=RowChangeKind.UNCHANGED)
    finally:
        again.close()


class _HoldingClock:
    """A clock whose first reading waits, inside its write's step, until released."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self._readings = 0

    def __call__(self) -> datetime:
        self._readings += 1
        if self._readings == 1:
            self.entered.set()
            self.release.wait(timeout=5)
        return START


async def test_two_handles_contending_for_one_audience_set_it_once(tmp_path: Path) -> None:
    """``set_audience``'s one step holds across handles, as across processes."""
    path = tmp_path / "permission_lines.db"
    seed = _open(path)
    try:
        await seed.write_starting_tables([EMAIL_START])
    finally:
        seed.close()
    clock = _HoldingClock()
    one = _open(path, now=clock)
    other = _open(path)
    audience = Viewers.named([OWNER_PERSON_ID])
    try:
        first: asyncio.Future[RowChange] = asyncio.ensure_future(
            one.set_audience(EMAIL, audience, by=OWNER_PERSON_ID)
        )
        assert await asyncio.to_thread(clock.entered.wait, 5)
        watching = _Watching(other)
        second: asyncio.Future[RowChange] = asyncio.ensure_future(
            other.set_audience(EMAIL, audience, by=OWNER_PERSON_ID)
        )
        assert await asyncio.to_thread(watching.began.wait, 5)
        assert not await asyncio.to_thread(watching.read.wait, 0.3)
        clock.release.set()

        assert await first == RowChange(kind=RowChangeKind.CHANGED, audience=audience)
        assert await second == RowChange(kind=RowChangeKind.UNCHANGED)
        assert len(await other.audience_history(EMAIL)) == 2
    finally:
        clock.release.set()
        one.close()
        other.close()


async def test_an_audience_whose_clock_fails_writes_nothing(tmp_path: Path) -> None:
    readings = iter([START, datetime(2026, 12, 6)])  # noqa: DTZ001  # the naive reading under test
    path = tmp_path / "permission_lines.db"
    store = _open(path, now=lambda: next(readings))
    try:
        await store.write_starting_tables([SEARCH_START])
        before = await store.audience_history(SEARCH)

        with pytest.raises(PermissionTableStoreError, match="clock"):
            await store.set_audience(SEARCH, Viewers.anyone(), by=OWNER_PERSON_ID)

        assert await store.audience_history(SEARCH) == before
    finally:
        store.close()
    assert _count(path, "audiences") == 1


async def test_the_file_holds_an_audience_as_named_in_canonical_json(tmp_path: Path) -> None:
    """A stored no one round-trips as no one; a group is held as named, never resolved."""
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([EMAIL_START])
        changed(
            await store.set_audience(
                EMAIL, Viewers.named([SOMEONE, "group:household"]), by=OWNER_PERSON_ID
            )
        )
    finally:
        store.close()

    with contextlib.closing(sqlite3.connect(path)) as conn:
        held = [one[0] for one in conn.execute("SELECT audience FROM audiences ORDER BY seq")]
    assert held == [
        '{"kind":"named","names":[]}',
        '{"kind":"named","names":["group:household","person:someone-else"]}',
    ]


_AN_AUDIENCE = (
    "INSERT INTO audiences(capability, name, audience, made_by, made_at) "
    "VALUES ({capability}, 'any', {audience}, {made_by}, {made_at})"
)


def _audience(**values: str) -> str:
    fields = {
        "capability": "'send_email'",
        "audience": """'{"kind":"anyone","names":[]}'""",
        "made_by": "'person:owner'",
        "made_at": "'2026-12-06T09:00:05+00:00'",
    }
    return _AN_AUDIENCE.format(**(fields | values))


@pytest.mark.parametrize(
    "damage",
    [
        _audience(audience="'not json'"),
        _audience(audience="""'{"kind":"anyone","names":["person:owner"]}'"""),
        _audience(audience="""'{"kind":"named","names":["group:anyone"]}'"""),
        _audience(audience="""'{"kind":"named","names":["someone"]}'"""),
        _audience(made_by="'group:household'"),
        _audience(made_at="'not-an-instant'"),
        _audience(capability="'search_web'"),
        "DELETE FROM audiences",
    ],
    ids=[
        "not-json",
        "anyone-naming",
        "anyone-group",
        "no-identifier",
        "maker",
        "instant",
        "of-no-held-kind",
        "a-held-kind-with-none",
    ],
)
async def test_a_corrupt_audience_is_the_seams_error(tmp_path: Path, damage: str) -> None:
    """A stored value that is not one fails the read rather than leave an earlier value,
    or none, standing in for it; and the write that would decide on it."""
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([EMAIL_START])
    finally:
        store.close()
    _sql(path, damage)

    store = _open(path)
    try:
        for member in (
            store.tables,
            lambda: store.table(EMAIL),
            lambda: store.audience_history(EMAIL),
            lambda: store.set_audience(EMAIL, Viewers.no_one(), by=OWNER_PERSON_ID),
            lambda: store.add_row(EMAIL, OWNER_PERSON_ID, by=OWNER_PERSON_ID),
        ):
            with pytest.raises(PermissionTableStoreError, match="corrupt"):
                await member()
    finally:
        store.close()


@pytest.mark.parametrize("column", ["capability", "name", "audience", "made_by", "made_at"])
async def test_the_file_refuses_an_audience_column_that_holds_no_text(
    tmp_path: Path, column: str
) -> None:
    path = tmp_path / "permission_lines.db"
    store = _open(path)
    try:
        await store.write_starting_tables([EMAIL_START])
        history = await store.audience_history(EMAIL)
    finally:
        store.close()

    with pytest.raises(sqlite3.IntegrityError, match="cannot store BLOB"):
        _sql(path, f"UPDATE audiences SET {column} = CAST({column} AS BLOB)")  # noqa: S608 — the test's own values

    store = _open(path)
    try:
        assert await store.audience_history(EMAIL) == history
    finally:
        store.close()


@pytest.mark.parametrize("column", range(5))
def test_a_stored_audience_value_that_is_not_text_is_corrupt(column: int) -> None:
    stored: list[object] = [
        "send_email",
        "any",
        '{"kind":"named","names":[]}',
        OWNER_PERSON_ID,
        "2026-12-06T09:00:00+00:00",
    ]
    stored[column] = b"x"

    with pytest.raises(PermissionTableStoreError, match="corrupt"):
        _audience_from(stored)


# --- a file the table store wrote before the audience (ADR-0444 §12:1, §12:2) -----------
#
# ``tests/permissions/legacy/permission_lines-before-adr-0444.db`` was written by the
# previous release's own ``SqlitePermissionTableStore`` (the build at ``1705cd148``, at its
# label ``2``), through its public members alone, never by hand-built SQL, on a clock
# ticking a second from 2026-12-09 09:00 UTC: three kinds' starting tables, by the hub
# (``send_email``'s at confirmed, ``send_text``/``reply``'s anyone, ``spawn_task``/
# ``with_rule``'s with no rows); then the owner's own row on ``send_email``, raised to
# normal, an entity's row on ``reply`` made and removed, and ``with_rule``'s default row
# set to normal. Beside it, ``permission_lines-before-adr-0444.json`` is what that build
# read back: every table and every kind's history. The step keeps every kind and row and
# writes no one on every held kind, made by the hub (ADR-0420 §3:2, ADR-0444 §12:1).

_ROWS_FIXTURE: Final = _LEGACY / "permission_lines-before-adr-0444.db"
_ROWS_READ_BACK: Final = _LEGACY / "permission_lines-before-adr-0444.json"

#: The instant the step reads from the clock it is opened on.
_STEPPED_AT: Final = datetime(2026, 12, 9, 12, 0, tzinfo=START.tzinfo)


@pytest.fixture
def legacy_rows(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "permission_lines.db"
    shutil.copyfile(_ROWS_FIXTURE, target)
    return target


def _read_back() -> tuple[tuple[CallKind, ...], dict[CallKind, tuple[Row, ...]], list[object]]:
    """The kinds, their histories and their tables as the previous release read them."""
    read = json.loads(_ROWS_READ_BACK.read_text())
    tables: list[object] = read["tables"]
    kinds = tuple(CallKind.model_validate(one["kind"]) for one in read["tables"])
    histories = {
        CallKind.model_validate(rows[0]["kind"]): tuple(Row.model_validate(one) for one in rows)
        for rows in read["history"].values()
    }
    return kinds, histories, tables


def test_the_fixture_is_the_previous_releases_table_store_file() -> None:
    """Labelled 2, holding the kinds, the rows and SQLite's sequence alone, three kinds."""
    label, names = _label_and_tables(_ROWS_FIXTURE)
    assert label == ROWS_ONLY_SCHEMA_VERSION == 2
    assert names == {"kinds", "rows", "sqlite_sequence"}
    kinds, histories, _ = _read_back()
    assert [str(one) for one in kinds] == [
        str(CallKind(capability="send_email", name="any")),
        str(CallKind(capability="send_text", name="reply")),
        str(CallKind(capability="spawn_task", name="with_rule")),
    ]
    assert sum(len(one) for one in histories.values()) == 7
    assert sum(1 for rows in histories.values() for one in rows if not one.standing) == 2


async def test_the_step_writes_no_one_on_every_held_kind_and_keeps_every_row(
    legacy_rows: Path,
) -> None:
    """ADR-0444 §12:2: every kind and row read back as that build read them, each kind's
    stated audience no one, made by the hub at the step's one reading of the clock, at the
    store's own label; no refusal (ADR-0326 §5:1)."""
    kinds, histories, tables = _read_back()
    with structlog.testing.capture_logs() as logs:
        store = _open(legacy_rows, now=lambda: _STEPPED_AT)
    try:
        held = await store.tables()
        assert tuple(one.kind for one in held) == kinds
        assert [one.model_dump(mode="json", exclude={"audience"}) for one in held] == tables
        assert {one.audience for one in held} == {Viewers.no_one()}
        for kind in kinds:
            assert await store.history(kind) == histories[kind]
            assert await store.audience_history(kind) == (
                KindAudience(
                    kind=kind,
                    audience=Viewers.no_one(),
                    made_by=HUB_ENTITY_ID,
                    made_at=_STEPPED_AT,
                ),
            )
    finally:
        store.close()

    label, names = _label_and_tables(legacy_rows)
    assert label == PERMISSION_TABLES_SCHEMA_VERSION
    assert names == {"kinds", "rows", "audiences", "sqlite_sequence"}
    (written,) = [one for one in logs if one["event"] == "permission_audiences_written"]
    assert written["kinds"] == 3


async def test_the_stepped_file_decides_and_a_second_open_steps_nothing(
    legacy_rows: Path,
) -> None:
    """The step runs once; the rows it kept still decide, and a new audience is kept
    beside the one the step wrote."""
    kinds, _, _ = _read_back()
    email = kinds[0]
    store = _open(legacy_rows, now=lambda: _STEPPED_AT)
    try:
        assert await store.write_starting_tables([EMAIL_START]) == ()
        repeat = await store.set_threshold(email, OWNER_PERSON_ID, Sureness.NORMAL, by=SOMEONE)
        assert repeat == RowChange(kind=RowChangeKind.UNCHANGED)
        changed(await store.set_audience(email, Viewers.anyone(), by=OWNER_PERSON_ID))
        held = await store.tables()
    finally:
        store.close()
    once = _digest(legacy_rows)

    again = _open(legacy_rows)
    try:
        assert await again.tables() == held
        assert [one.audience for one in await again.audience_history(email)] == [
            Viewers.no_one(),
            Viewers.anyone(),
        ]
    finally:
        again.close()
    assert _digest(legacy_rows) == once


async def test_a_step_that_fails_leaves_the_file_as_it_was_and_is_retried(
    legacy_rows: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: the audiences, the values written and the new label land together or
    not at all."""
    before = _digest(legacy_rows)
    monkeypatch.setattr(
        tables_module, "_AUDIENCE_SCHEMA", (*tables_module._AUDIENCE_SCHEMA, "NOT SQL")
    )

    with pytest.raises(PermissionTableStoreError):
        _open(legacy_rows)

    assert _digest(legacy_rows) == before
    assert _label_and_tables(legacy_rows) == (
        ROWS_ONLY_SCHEMA_VERSION,
        {"kinds", "rows", "sqlite_sequence"},
    )

    monkeypatch.undo()
    store = _open(legacy_rows)
    try:
        assert {one.audience for one in await store.tables()} == {Viewers.no_one()}
    finally:
        store.close()


async def test_a_step_whose_clock_fails_leaves_the_file_as_it_was(legacy_rows: Path) -> None:
    before = _digest(legacy_rows)

    with pytest.raises(PermissionTableStoreError, match="clock"):
        _open(legacy_rows, now=lambda: datetime(2026, 12, 9))  # noqa: DTZ001  # the naive reading under test

    assert _digest(legacy_rows) == before


async def test_a_file_at_the_earlier_label_holding_no_kind_is_stepped(tmp_path: Path) -> None:
    """A file the hub never started on: the step writes no value and reads no clock.

    Its tables are the earlier label's, which this store's row tables still are.
    """
    path = tmp_path / "permission_lines.db"
    _sql(path, *tables_module._SCHEMA, f"PRAGMA user_version = {ROWS_ONLY_SCHEMA_VERSION}")

    def no_clock() -> datetime:
        raise AssertionError

    _open(path, now=no_clock).close()

    assert _label_and_tables(path) == (
        PERMISSION_TABLES_SCHEMA_VERSION,
        {"kinds", "rows", "audiences", "sqlite_sequence"},
    )
    assert _count(path, "audiences") == 0


@pytest.mark.parametrize("extra", ["CREATE TABLE audiences(x TEXT)", "CREATE TABLE other(x TEXT)"])
async def test_a_file_at_the_earlier_label_beside_other_tables_is_refused_untouched(
    legacy_rows: Path, extra: str
) -> None:
    """A file no release wrote is not stepped: refused before anything is written."""
    _sql(legacy_rows, extra)
    before = _digest(legacy_rows)

    with pytest.raises(PermissionTableStoreError, match="never wrote"):
        _open(legacy_rows)

    assert _digest(legacy_rows) == before


async def test_the_line_stores_file_steps_to_this_label_holding_no_kind(
    legacy_lines: Path,
) -> None:
    """Upgrades chain (ADR-0326 §4:5): a file at label 1 comes to this label in one open,
    with the audiences, holding no kind."""
    store = _open(legacy_lines)
    try:
        assert await store.tables() == ()
        assert await store.write_starting_tables([EMAIL_START]) == (EMAIL,)
        table = await store.table(EMAIL)
    finally:
        store.close()

    assert table is not None
    assert (table.kind, table.audience) == (EMAIL, Viewers.no_one())
    assert [(one.subject, one.threshold, one.made_by) for one in table.rows] == [
        (ANY_KNOWN_SPEAKER, Sureness.CONFIRMED, HUB_ENTITY_ID)
    ]
    assert _label_and_tables(legacy_lines)[1] == {"kinds", "rows", "audiences", "sqlite_sequence"}
