"""ADR-0417 §8:8: every plan store step before the format step still does what it did.

The format step drops every record in the transaction its earlier steps run in, so no read
shows what those steps carried. This test stops the open before the drop and compares every
row of every table with what the build at ``0fbb79a5e``, the format step's base, left in the
same file.

``tests/planning/legacy/plans-after-earlier-steps/`` was written by that build's own
code, one file for each older plan file, named by it: it opened a copy of each older plan
file the tree keeps beside this test through its own ``SqlitePlanStore``, so every earlier
step ran, and every row of every table was
recorded. Two steps read a record through its type, the cascade records' retirement (the
files labelled 16 and 17) and the says' step's reading of an observation record (the files
labelled 23 and below that hold one); each reads the shape that build stored
(``ai_assistant.planning._built_shapes``), and this test holds them to its bytes.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.planning.sqlite_store import SqlitePlanStore

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_AFTER: Final = {
    path.stem: json.loads(path.read_text())
    for path in (_LEGACY / "plans-after-earlier-steps").glob("*.json")
}


def test_every_older_plan_file_has_its_recorded_rows() -> None:
    """The base's rows are one file per older plan file, nineteen in all."""
    assert len(_AFTER) == 19


#: The label the base build's steps leave a file at, and the one this build writes,
#: restated rather than imported.
_BASE_LABEL: Final = "26"
# Q1 (ADR-0418 §5): the requesters step takes the format step's 27 to 28; Q2b (§7:5): the
# addressees step takes it on to 29; PI-c (ADR-0420 §6:12): the label alone, to 30.
_LABEL: Final = "30"

_NOW: Final = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def _tables(path: Path) -> dict[str, Any]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        names = sorted(
            str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        )
        held: dict[str, Any] = {}
        for name in names:
            cursor = conn.execute(f"SELECT * FROM {name} ORDER BY rowid")  # noqa: S608 — names the file itself lists
            held[name] = {
                "columns": [column[0] for column in cursor.description],
                "rows": [list(row) for row in cursor.fetchall()],
            }
        return held


def _no_format_step(_store: SqlitePlanStore, _conn: sqlite3.Connection, _held: int) -> None:
    """The format step left out, so the earlier steps' rows stay to be read."""


def _no_requesters_step(_conn: sqlite3.Connection) -> None:
    """ADR-0418 §5:9's step, which runs after the format step, left out with it."""


def _no_addressees_step(_conn: sqlite3.Connection) -> None:
    """ADR-0418 §7:5's step, which runs after the format step, left out with it."""


def _labelled(tables: dict[str, Any], label: str) -> dict[str, Any]:
    """``tables`` with the label's row in ``meta`` read as ``label``."""
    meta = tables["meta"]
    rows = [
        [key, label] if key == "schema_version" else [key, value] for key, value in meta["rows"]
    ]
    return {**tables, "meta": {**meta, "rows": rows}}


@pytest.mark.parametrize("name", sorted(_AFTER))
def test_each_earlier_plan_step_writes_what_the_base_build_wrote(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every row of every table, the cascades' retirement and the observations' says
    among them, as the base build left the file; the label moved on to this build's."""
    path = tmp_path / f"plans-{name}.db"
    shutil.copyfile(_LEGACY / f"plans-{name}.db", path)
    path.chmod(0o600)

    monkeypatch.setattr(SqlitePlanStore, "_format_step", _no_format_step)
    monkeypatch.setattr(SqlitePlanStore, "_record_requesters", staticmethod(_no_requesters_step))
    monkeypatch.setattr(SqlitePlanStore, "_record_addressees", staticmethod(_no_addressees_step))
    SqlitePlanStore(path=path, now=lambda: _NOW).close()

    assert _tables(path) == _labelled(_AFTER[name], _LABEL)
    assert ["schema_version", _BASE_LABEL] in _AFTER[name]["meta"]["rows"]
