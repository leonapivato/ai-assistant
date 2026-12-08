"""ADR-0326 §4:2's test, for ADR-0417 §8:3: plan files earlier builds wrote.

``tests/planning/legacy/plans-before-adr-0417.db`` was written by the build at
``0fbb79a5e``, the format step's base, at the label ``26``, through its own
``SqlitePlanStore`` and never by hand-built SQL: it opened a copy of the 0401 fixture, which
holds effect records of calls and messages, observation records, scheduled tasks and
approval requests, carried them to its label, and recorded a stop. Beside it, a ``.json``
holds that build's export of the file, written by that code too. The files earlier releases
wrote at the earlier labels, kept beside this test, are opened here as well.

The head opens a copy of each and upgrades it in place to its new label (ADR-0417 §8:2),
every earlier step running first, in order (§8:8; ``test_plan_store_earlier_steps.py`` holds
each to what the base build wrote). Under the owner's ruling recorded on issue #3998
(§8:6), every record is dropped and the store left as its code first creates it (§8:3): no
record of any kind, and ``meta`` holding its label alone. It then takes a read and a write
after a reopen, and the step completes whole or leaves the file as it was (ADR-0326 §4:3).

What each earlier step carried is no longer read back by any build from this one on: the
format step drops it in the same transaction, so the tests that pinned those steps' shapes
through the store are replaced by this one and by the earlier steps' test.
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

from ai_assistant.core.errors import PlanningError
from ai_assistant.planning.sqlite_store import SqlitePlanStore

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "plans-before-adr-0417.db"
_READ_BACK: Final = _LEGACY / "plans-before-adr-0417.json"

#: Every plan file an earlier release wrote that the tree keeps, by the label it holds,
#: save the requesters step's, the addressees step's and the words step's, written at the
#: format step's own label 27, at 28 and at 29 and so never through it
#: (``test_plan_store_upgrade_requesters.py``, ``test_plan_store_upgrade_addressees.py`` and
#: ``test_plan_store_upgrade_message_words.py`` open them).
_EARLIER: Final = {
    path.name.removeprefix("plans-").removesuffix(".db"): path
    for path in sorted(_LEGACY.glob("plans-before-*.db"))
    if path.name
    not in {
        "plans-before-requesters.db",
        "plans-before-addressees.db",
        "plans-before-message-words.db",
    }
}

#: The label this build writes, restated rather than imported: a step taken without this
#: test noticing is the drift worth failing on.
# Q1 (ADR-0418 §5): the requesters step takes the format step's 27 to 28; Q2b (§7:5): the
# addressees step takes it on to 29; PI-c (ADR-0420 §6:12): the label alone, to 30.
_LABEL: Final = 30

_NOW: Final = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def _meta(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(conn.execute("SELECT key, value FROM meta"))


def _schema(path: Path) -> list[tuple[Any, ...]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return sorted(
            conn.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        names = [
            str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        ]
        return {
            name: conn.execute(f"SELECT * FROM {name}").fetchall()  # noqa: S608 — names the file itself lists
            for name in sorted(names)
        }


def _copy(tmp_path: Path, source: Path) -> Path:
    """A copy of a file an earlier build wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(source, target)
    target.chmod(0o600)
    return target


def _store(path: Path) -> SqlitePlanStore:
    return SqlitePlanStore(path=path, now=lambda: _NOW)


def test_the_base_file_holds_what_its_read_back_names() -> None:
    """The fixture is what the base wrote: its label, and every kind of record."""
    assert _meta(_FIXTURE)[0] == ("observation_revision", "5")
    assert ("schema_version", "26") in _meta(_FIXTURE)
    exported = json.loads(_READ_BACK.read_text())
    rows = _rows(_FIXTURE)
    for kind in (
        "stopped_activations",
        "activation_effects",
        "observations",
        "scheduled_tasks",
        "approval_requests",
    ):
        assert len(exported[kind]) == len(rows[kind]) > 0, kind


@pytest.mark.parametrize("name", sorted(_EARLIER))
async def test_an_earlier_file_is_stepped_to_hold_what_a_new_store_holds(
    tmp_path: Path, name: str
) -> None:
    """§8:3: at the new label, the schema a new store makes, no record and ``meta`` its
    label alone; then a read and a write after a reopen."""
    path = _copy(tmp_path, _EARLIER[name])
    fresh = tmp_path / "fresh.db"
    _store(fresh).close()

    _store(path).close()

    assert _meta(path) == [("schema_version", str(_LABEL))] == _meta(fresh)
    assert _schema(path) == _schema(fresh)
    assert _rows(path) == _rows(fresh)
    store = _store(path)
    try:
        exported = await store.export()
        assert exported.activation_effects == ()
        assert exported.observations == ()
        assert exported.scheduled_tasks == ()
        assert exported.approval_requests == ()
        await store.record_stop("act-after")
        assert await store.stopped_activations(["act-after"]) == ("act-after",)
    finally:
        store.close()


def test_a_step_that_fails_leaves_the_file_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §4:3: a failure after the format step began rolls the open back whole, and
    a later open completes it."""
    path = _copy(tmp_path, _FIXTURE)
    schema, rows, meta = _schema(path), _rows(path), _meta(path)
    stepped = SqlitePlanStore._format_step

    def failing(store: SqlitePlanStore, conn: sqlite3.Connection, held: int) -> None:
        stepped(store, conn, held)
        msg = "injected after the drop"
        raise sqlite3.OperationalError(msg)

    monkeypatch.setattr(SqlitePlanStore, "_format_step", failing)
    with pytest.raises(PlanningError):
        _store(path)
    assert (_schema(path), _rows(path), _meta(path)) == (schema, rows, meta)

    monkeypatch.setattr(SqlitePlanStore, "_format_step", stepped)
    _store(path).close()
    assert ("schema_version", str(_LABEL)) in _meta(path)
    assert _rows(path)["activation_effects"] == []


def test_a_file_at_a_later_label_is_refused_with_nothing_changed(tmp_path: Path) -> None:
    """ADR-0326 §5:3: a label this build neither writes nor upgrades."""
    path = tmp_path / "plans.db"
    _store(path).close()
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", (str(_LABEL + 1),))
        conn.commit()
    schema, meta = _schema(path), _meta(path)
    with pytest.raises(PlanningError, match="newer"):
        _store(path)
    assert (_schema(path), _meta(path)) == (schema, meta)
