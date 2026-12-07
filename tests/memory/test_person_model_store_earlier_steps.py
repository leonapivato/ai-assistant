"""ADR-0417 §8:8, ADR-0428 §3:4: the person model's steps before the format step still work.

The format step drops every record in the transaction its earlier steps run in, so no read
shows what those steps carried: a step left out, or run out of order, would leave the
upgraded file the same. These tests stop the chain before the drop and compare every row with
what the build at ``0fbb79a5e``, the format step's base, left in the same file, and hold the
steps to their order.

``tests/memory/legacy/person-model-after-earlier-steps.json`` was written by that build's own
code: it opened a copy of each older file the tree keeps beside this test (at the labels ``1``,
``2`` and ``3``) through its own ``SqlitePersonModelStore``, so every earlier step ran, and
every row of every table was recorded, in stored order with its columns, with the label it
reached.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest

from ai_assistant.memory.person_model_store import SqlitePersonModelStore

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_AFTER: Final = _LEGACY / "person-model-after-earlier-steps.json"

#: The label the earlier steps leave a file at, restated rather than imported.
_VOICED: Final = 4

_TABLES: Final = ("persons", "fields", "changes", "pins", "marks", "suggestions")

#: Each file's label, and the steps the open runs over it, in the order it must run them.
_STEPS: Final = {
    "before-adr-0362": ["scores", "said", "voices", "stamps"],
    "before-adr-0393": ["scores", "said", "voices", "stamps"],
    "before-adr-0395": ["said", "voices", "stamps"],
    "before-adr-0401": ["voices", "stamps"],
}

_BEFORE: Final = json.loads(_AFTER.read_text())


def _copy(tmp_path: Path, source: Path) -> Path:
    target = tmp_path / "person_model.db"
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _tables(path: Path) -> dict[str, Any]:
    """Every row of each table, in stored order, with its columns, and the file's label."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        held: dict[str, Any] = {}
        for table in _TABLES:
            cursor = conn.execute(f"SELECT * FROM {table} ORDER BY rowid")  # noqa: S608 — names are this test's constants
            held[table] = {
                "columns": [column[0] for column in cursor.description],
                "rows": [list(row) for row in cursor.fetchall()],
            }
        (held["label"],) = conn.execute("PRAGMA user_version").fetchone()
        return held


def test_the_fixture_holds_every_file_the_tree_keeps() -> None:
    """The base build's rows are there for each older file, each at the label it reached."""
    assert sorted(_BEFORE) == sorted(_STEPS)
    assert {one["label"] for one in _BEFORE.values()} == {_VOICED}
    assert all(one["changes"]["rows"] for one in _BEFORE.values())
    assert all(one["suggestions"]["rows"] for one in _BEFORE.values())


@pytest.mark.parametrize("name", sorted(_STEPS))
def test_each_earlier_step_runs_in_order_and_writes_what_the_base_build_wrote(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scores', the says' and the voices' steps run, each once and in that order, before
    the format step, and leave every row of every table as the base build left it."""
    path = _copy(tmp_path, _LEGACY / f"person-model-{name}.db")
    ran: list[str] = []

    def recorded(step: str, original: Callable[[sqlite3.Connection], None]) -> object:
        def run(conn: sqlite3.Connection) -> None:
            ran.append(step)
            original(conn)

        return staticmethod(run)

    for step in ("scores", "said", "voices"):
        attribute = f"_upgrade_to_{step}"
        original = getattr(SqlitePersonModelStore, attribute)
        monkeypatch.setattr(SqlitePersonModelStore, attribute, recorded(step, original))

    def no_format_step(_cls: type[SqlitePersonModelStore], _conn: sqlite3.Connection) -> None:
        """The format step left out, so the earlier steps' rows stay to be read."""
        ran.append("stamps")

    monkeypatch.setattr(SqlitePersonModelStore, "_upgrade_to_stamps", classmethod(no_format_step))
    SqlitePersonModelStore(path=path, field_chars=200).close()

    assert ran == _STEPS[name]
    assert _tables(path) == _BEFORE[name]
