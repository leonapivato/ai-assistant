"""ADR-0326 §4:2's test, for ADR-0338 §8:6: a file the release before the recorded wording wrote.

``tests/planning/legacy/plans-before-request-wording.db`` was written by the previous
release's own ``SqlitePlanStore`` (the build at ``2f300c539``, at the label ``19``),
through its public members alone, never by hand-built SQL. It holds six approval requests
for ``person:owner``, one of every state and ticket that release could write, each with
the effect record that wrote it:

- ``q-before-pin``, a pin, pending, with a card whose buttons carry ``tok-before-pin``;
- ``q-before-unpin``, an unpin, approved, its ticket held, with a card posted with no
  buttons, and its outcome pushed to ``act-before-unpin-approval``;
- ``q-before-remember``, a remember replacing ``assertion:before-1``, denied and pushed;
- ``q-before-stay``, a booking marked a deliberate repeat, approved, its ticket used by
  ``effect-before-stay``;
- ``q-before-void``, a pin, approved, its ticket made void;
- ``q-before-expired``, an unpin left to expire.

A request's call's ``wording`` is left out of a dump where it is unset, so each stored
request validates unchanged: the upgrade is the empty one ADR-0326 §4's note names, and
the label stays ``19``. The head opens a copy, writes nothing to open it, and reads every
record back as it was, each request serialising to the bytes the file holds. The opened
file then holds a pin's request carrying its wording, which outlives a reopen.

This build's open moves the label on to ``21``: the step past 19 rewrites a scheduled
task's row alone (ADR-0368 §6:3), and the file holds none; the step past 20 gives each
answered request's answer who tapped, the request's person at no recorded level (ADR-0377
§4:3), and nothing else moves.
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-request-wording.db"

#: When the previous release wrote the first request, and when the head opens the file.
_WROTE_AT: Final = datetime(2026, 11, 1, 12, tzinfo=UTC)
_NOW: Final = _WROTE_AT + timedelta(hours=2)

_TABLES: Final = {
    "meta",
    "stopped_activations",
    "activation_effects",
    "observations",
    "scheduled_tasks",
    "approval_requests",
}

_REQUESTS: Final = [
    "q-before-pin",
    "q-before-unpin",
    "q-before-remember",
    "q-before-stay",
    "q-before-void",
    "q-before-expired",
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


def _stored_requests(path: Path) -> list[str]:
    """The requests the file holds, as the bytes it holds them in, in the order written."""
    with sqlite3.connect(path) as conn:
        return [
            str(data)
            for (data,) in conn.execute("SELECT data FROM approval_requests ORDER BY written_seq")
        ]


def _open(path: Path) -> SqlitePlanStore:
    return SqlitePlanStore(path=path, now=_now)


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 19, the six tables, and the requests the docstring names."""
    dumped = _dump(_FIXTURE)

    assert _label(_FIXTURE) == "19"
    assert set(dumped) == _TABLES
    assert [str(row[0]) for row in dumped["approval_requests"]] == sorted(_REQUESTS)
    assert sorted(str(row[0]) for row in dumped["activation_effects"]) == sorted(
        [*(f"ask-{one}" for one in _REQUESTS), "effect-before-stay"]
    )
    assert all('"wording"' not in data for data in _stored_requests(_FIXTURE))


async def test_each_stored_request_serialises_to_the_bytes_the_file_holds(legacy: Path) -> None:
    """A dump leaves ``wording`` out where it is unset, so no stored request moves."""
    store = _open(legacy)
    try:
        read = await store.approval_requests(_REQUESTS)
    finally:
        store.close()

    assert [one.model_dump_json() for one in read] == _stored_requests(legacy)
