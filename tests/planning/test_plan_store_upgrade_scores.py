"""ADR-0326 §4:2's test, for ADR-0393 §4:6 and §5:4: a plan file the previous release wrote.

``tests/planning/legacy/plans-before-scores.db`` was written by the previous release's own
``SqlitePlanStore`` (the build at ``04b0142a2``, at the label ``22``), through its public
members alone and never by hand-built SQL, from a copy of ``plans-before-adr-0393.db``
(whose one observation record the build at ``2db70e693`` wrote, its findings' scores in
the two stored words). It holds: two effect records written alone, the owner's call and a
message of the shared things, finished, and six more claimed with three tasks and three
requests; two observation records, the owner's and the shared things'; three tasks, the
owner's rule the person set, the assistant's one-off and a guest's; and three requests,
the owner's pending, the owner's approved with a card, and a guest's.

No record that build wrote carries a score of its own, which every one this build writes
does (§4:2), and no task or request a mark (§5:4), so the label moves to 23. The head opens
a copy and upgrades it in place: every effect, observation, task and request gets its
home's people as its score, set by derivation with no instant, so none is anyone's
(§4:6); each task and request gets the person it is for as its mark (§5:4's last limb), a
guest's task its guest; each finding's score is respelled from its word to its people set,
keeping its setter and instant; the step past 23 then writes the say and the level
(ADR-0395 §4:5), which :func:`record_scores.unscored` takes back out with this step's; and
every other byte stays. A file it cannot carry so is refused and left as it was found.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    ActivationEffect,
    ApprovalRequest,
    ObservationRecord,
    ScheduledTask,
)
from ai_assistant.planning import SqlitePlanStore, sqlite_store

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-scores.db"
_NOW: Final = datetime(2026, 11, 29, 13, tzinfo=UTC)
_GUEST: Final = "person:guest"

#: Each scored table, its key column, its blob's column, and the type a blob decodes as.
_TABLES: Final[dict[str, tuple[str, type[Any]]]] = {
    "activation_effects": ("id", ActivationEffect),
    "observations": ("episode_id", ObservationRecord),
    "scheduled_tasks": ("id", ScheduledTask),
    "approval_requests": ("id", ApprovalRequest),
}


def _now() -> datetime:
    return _NOW


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _open(path: Path) -> SqlitePlanStore:
    return SqlitePlanStore(path=path, now=_now)


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _blobs(path: Path, table: str) -> dict[str, dict[str, Any]]:
    """Each row's blob of ``table``, decoded, by its key."""
    key, _ = _TABLES[table]
    with sqlite3.connect(path) as conn:
        rows = conn.execute(f"SELECT {key}, data FROM {table}").fetchall()  # noqa: S608 — constants only
    return {str(one): json.loads(str(data)) for one, data in rows}


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 22, holding every kind of record that release wrote, none with a score."""
    assert _label(_FIXTURE) == "22"
    counts = {table: len(_blobs(_FIXTURE, table)) for table in _TABLES}
    assert counts == {
        "activation_effects": 8,
        "observations": 2,
        "scheduled_tasks": 3,
        "approval_requests": 3,
    }
    for table in _TABLES:
        for blob in _blobs(_FIXTURE, table).values():
            assert "placement" not in blob
            assert "mark" not in blob
    persons = {blob["person"] for blob in _blobs(_FIXTURE, "scheduled_tasks").values()}
    assert persons == {"person:owner", _GUEST}
    homes = {blob["home"]["kind"] for blob in _blobs(_FIXTURE, "activation_effects").values()}
    assert homes == {"person", "shared"}


async def test_an_older_build_refuses_the_upgraded_file(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0326 §5:3: the previous release reads 22 and upgrades 12 to 21, so it refuses 23.

    The previous release's open is this one with its two labels: the same refusal of a
    label newer than its own, which the head's open has not changed.
    """
    _open(legacy).close()
    monkeypatch.setattr(sqlite_store, "_SCHEMA_VERSION", 22)
    monkeypatch.setattr(sqlite_store, "_UPGRADABLE", tuple(range(12, 22)))

    with pytest.raises(PlanningError, match="newer than this code reads"):
        _open(legacy)


@pytest.mark.parametrize(
    ("table", "key", "change"),
    [
        ("activation_effects", "eff-call", {"placement": {"reach": "anyone"}}),
        ("scheduled_tasks", "t-owner-once", {"mark": None}),
        ("approval_requests", "r-guest", {"say": "x"}),
        ("scheduled_tasks", "t-guest", {"person": 7}),
        ("activation_effects", "eff-message", {"home": {"kind": "nobody", "id": None}}),
    ],
    ids=["a-score-already", "a-mark-already", "a-reserved-name", "no-person", "no-home"],
)
async def test_a_record_no_earlier_release_wrote_is_refused_and_the_file_left_as_it_was(
    legacy: Path, table: str, key: str, change: dict[str, Any]
) -> None:
    """ADR-0326 §5:1, §4:3: damage is refused, never scored as anyone's, and nothing moves."""
    column, _ = _TABLES[table]
    blob = {**_blobs(legacy, table)[key], **change}
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            f"UPDATE {table} SET data = ? WHERE {column} = ?",  # noqa: S608 — constants only
            (json.dumps(blob), key),
        )
    before = {one: _blobs(legacy, one) for one in _TABLES}

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "22"
    assert {one: _blobs(legacy, one) for one in _TABLES} == before


async def test_a_findings_score_no_release_wrote_is_refused(legacy: Path) -> None:
    """A finding's reach that is neither stored word is damage, refused, nothing moved."""
    episode = "activation:act-before-0393"
    blob = _blobs(legacy, "observations")[episode]
    blob["findings"][0]["supply"]["reach"] = "the household"
    with sqlite3.connect(legacy) as conn:
        conn.execute(
            "UPDATE observations SET data = ? WHERE episode_id = ?", (json.dumps(blob), episode)
        )

    with pytest.raises(PlanningError, match="damaged"):
        _open(legacy)

    assert _label(legacy) == "22"
