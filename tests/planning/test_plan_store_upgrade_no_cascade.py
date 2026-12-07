"""ADR-0326 §4:2's test, for ADR-0352: a file the release before the cascade's removal wrote.

``tests/planning/legacy/plans-before-no-cascade.db`` was written by the previous
release's own ``SqlitePlanStore`` (the build at ``a57545310``, at the label ``17``),
through its public members alone, never by hand-built SQL. It holds:

- two stop records, ``act-before-stopped`` and ``act-cascaded``, and two cascade
  records, ``act-cascaded``, written before its stop record as ``Engine._stop`` wrote
  them, and ``act-cascaded-alone``, naming an activation that set up nothing;
- below ``act-cascaded``: ``t-below-pending``, due at an instant; ``t-below-pushed``,
  pushed to ``act-below-pushed`` with its outcome unwritten; ``t-grandchild``, which
  ``act-below-pushed`` spawned, still pending; and ``t-below-rule``, a rule the person
  set, first pushed to ``act-below-rule``, its successor pending;
- outside every cascaded lineage, all spawned by ``act-free``: ``t-free``, pending;
  ``t-waiter``, waiting on ``t-below-pending``; and ``t-free-pushed``, pushed to
  ``act-free-pushed`` with its outcome unwritten;
- the seven spawns' effect records.

The head opens a copy and must upgrade it in place (ADR-0326 §4:1, ADR-0352 §2:6,
§6:4): in one step, end *cancelled* every pending occurrence below a cascade record, as
ADR-0350 §7:5's push step refused it before; give a stop record to the activation of
every occurrence below one that is pushed with its outcome unwritten, so ADR-0350 §8:1
ends it *stopped* at start; drop the cascade records; carry every other record as it
stands (ADR-0326 §4:4); move the label to 18; and leave the file exactly as it found it
where the open fails (§4:3).
"""

from __future__ import annotations

import asyncio
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_FIXTURE = Path(__file__).parent / "legacy" / "plans-before-no-cascade.db"

_NOW = datetime(2026, 10, 27, 12, tzinfo=UTC)

_TABLES_BEFORE = {
    "meta",
    "stopped_activations",
    "activation_effects",
    "observations",
    "scheduled_tasks",
    "cascade_records",
}

_TASKS = [
    "t-below-pending",
    "t-below-pushed",
    "t-below-rule",
    "t-grandchild",
    "t-free",
    "t-waiter",
    "t-free-pushed",
]


def _now() -> datetime:
    return _NOW


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _dump(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table's rows, read out of band and in a fixed order."""
    with sqlite3.connect(path) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        return {
            table: sorted(conn.execute(f"SELECT * FROM {table}").fetchall(), key=repr)  # noqa: S608 — names read from the file's own catalogue
            for table in tables
        }


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 17, the five record tables, and the records the docstring names."""
    dumped = _dump(_FIXTURE)

    assert _label(_FIXTURE) == "17"
    assert set(dumped) == _TABLES_BEFORE
    assert dumped["cascade_records"] == [("act-cascaded",), ("act-cascaded-alone",)]
    assert dumped["stopped_activations"] == [("act-before-stopped",), ("act-cascaded",)]
    assert sorted(str(row[0]) for row in dumped["scheduled_tasks"]) == sorted(_TASKS)
    assert len(dumped["activation_effects"]) == len(_TASKS)


async def test_a_failed_upgrade_leaves_the_file_as_it_found_it(legacy: Path) -> None:
    """§4:3: a blanked cascade record is damage, and the open rolls back every step."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE cascade_records SET activation_id = '  ' WHERE activation_id = ?",
            ("act-cascaded-alone",),
        )
    before = _dump(legacy)

    with pytest.raises(PlanningError):
        SqlitePlanStore(path=legacy, now=_now)

    assert _label(legacy) == "17"
    assert _dump(legacy) == before


@pytest.mark.parametrize(
    "failure",
    [
        RuntimeError("the clock is down"),
        OSError("the clock's device is gone"),
        sqlite3.OperationalError("the clock's own database is locked"),
        asyncio.CancelledError(),
    ],
    ids=["runtime-error", "os-error", "sqlite-error", "cancelled"],
)
async def test_a_clock_failing_in_the_upgrade_rolls_it_back_and_closes_the_connection(
    legacy: Path, monkeypatch: pytest.MonkeyPatch, failure: BaseException
) -> None:
    """§4:3, ADR-0026 §2: the clock's own failure propagates as itself, leaving nothing open.

    The upgrade reads the clock for the instant it ends an occurrence cancelled. Where
    the injected clock raises, the open fails with exactly what it raised — never
    relabelled ``PlanningError``, even where it is an ``OSError`` or a ``sqlite3.Error``,
    which the open translates when its own I/O raises them — the file is as it was, and
    the connection the open made is closed rather than leaked.
    """
    opened: list[sqlite3.Connection] = []
    connect = sqlite3.connect

    def recording(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        conn: sqlite3.Connection = connect(*args, **kwargs)
        opened.append(conn)
        return conn

    def failing() -> datetime:
        raise failure

    before = _dump(legacy)
    monkeypatch.setattr(sqlite3, "connect", recording)

    with pytest.raises(type(failure)) as raised:
        SqlitePlanStore(path=legacy, now=failing)

    monkeypatch.undo()
    assert raised.value is failure
    assert (failure.__cause__, failure.__context__) == (None, None)
    (conn,) = opened
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")
    assert _label(legacy) == "17"
    assert _dump(legacy) == before


async def test_a_clock_failure_keeps_its_own_chain(legacy: Path) -> None:
    """ADR-0026 §2: what the clock raised while handling another error keeps that error.

    A clock that fails while handling its device's error raises with the device's error
    as its context. The open raises it as it is: neither its cause nor its context is
    replaced by the store's own machinery.
    """
    device = OSError("device unavailable")

    def failing() -> datetime:
        try:
            raise device
        except OSError:
            msg = "clock failed"
            raise RuntimeError(msg)  # noqa: B904 — the implicit chain is what is tested

    with pytest.raises(RuntimeError, match="clock failed") as raised:
        SqlitePlanStore(path=legacy, now=failing)

    assert raised.value.__context__ is device
    assert raised.value.__cause__ is None
    assert not raised.value.__suppress_context__
    assert _label(legacy) == "17"
