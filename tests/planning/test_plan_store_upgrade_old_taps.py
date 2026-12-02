"""ADR-0409 §5:5, §6:1: the plan store's step past label 24 names an old tap's tapper at normal.

A request's answer is its tap, an input from its tapper (ADR-0402 §2:1). ADR-0409 §5:5
rewrites, in place and at the same label (§6:1), the one rule ADR-0407 §11:2 gave it: a tap
naming a person names them at normal, whatever level it records, weak, none or strong, and
where it records none (ADR-0377 §4:3); a tap naming no one keeps anyone's voice. Every other
rule of the step stands as built (§5:6), and so does its event.

Over ``tests/planning/legacy/plans-before-adr-0401.db``, the file the live build writes at
label 24 (its own ADR-0326 §4:2 test is ``test_plan_store_upgrade_voices.py``), each record
rewritten out of band to the level a case needs before the head opens it. The expected
values are stated from the ADR here, never read from the store's own upgrade.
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
    OWNER_PERSON_ID,
    InputSender,
    LevelField,
    PlanExport,
    RecordHome,
    Say,
    SayField,
    Sureness,
    home_say,
    said_taken_together,
    sender_said,
)
from ai_assistant.planning import SqlitePlanStore
from ai_assistant.testing.scores import OWNERS_SAY

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0401.db"
_NOW: Final = datetime(2026, 12, 2, 12, tzinfo=UTC)

#: The fixture's request whose answer names the owner (at weak, as written).
_TAPPED: Final = "r-tapped-weak"
#: The fixture's request whose answer names no one, at no recorded level.
_NO_ONES: Final = "r-owner-approved"

#: Each table whose records carry a voice, and its key column.
_TABLES: Final = {
    "scheduled_tasks": "id",
    "approval_requests": "id",
    "observations": "episode_id",
}

#: Every level a stored tap can record (ADR-0377 §4:1, §4:3): each level, and none recorded.
_TAP_LEVELS: Final = ("none", "weak", "normal", "strong", None)


def _now() -> datetime:
    return _NOW


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the live build wrote, so the fixture itself never changes."""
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
    with sqlite3.connect(path) as conn:
        rows = conn.execute(f"SELECT {_TABLES[table]}, data FROM {table}").fetchall()  # noqa: S608 — constants only
    return {str(key): json.loads(str(data)) for key, data in rows}


def _rewrite(path: Path, table: str, key: str, blob: dict[str, Any]) -> None:
    """Store ``blob`` at ``key``, out of band."""
    with sqlite3.connect(path) as conn:
        conn.execute(
            f"UPDATE {table} SET data = ? WHERE {_TABLES[table]} = ?",  # noqa: S608 — constants only
            (json.dumps(blob), key),
        )


def _with_tap(path: Path, key: str, **answer: object) -> None:
    """Rewrite request ``key``'s answer's fields to ``answer``, out of band."""
    blob = _blobs(path, "approval_requests")[key]
    _rewrite(path, "approval_requests", key, {**blob, "answer": {**blob["answer"], **answer}})


async def _export(path: Path) -> PlanExport:
    store = _open(path)
    try:
        return await store.export()
    finally:
        store.close()


@pytest.mark.parametrize("held", _TAP_LEVELS, ids=[str(one) for one in _TAP_LEVELS])
async def test_a_tap_naming_a_person_names_them_at_normal_whatever_it_recorded(
    legacy: Path, held: str | None
) -> None:
    """§5:5: at weak, at none with a tapper, at strong, or with no level recorded, the
    tapper is at normal after the step; the tapper and every other field of the answer
    stay."""
    _with_tap(legacy, _TAPPED, level=held)
    before = _blobs(legacy, "approval_requests")[_TAPPED]["answer"]

    export = await _export(legacy)

    (request,) = [one for one in export.approval_requests if one.id == _TAPPED]
    assert request.answer is not None
    assert (request.answer.person, request.answer.level) == (OWNER_PERSON_ID, Sureness.NORMAL)
    after = _blobs(legacy, "approval_requests")[_TAPPED]["answer"]
    assert list(after) == list(before)
    assert {**after, "level": held} == before


@pytest.mark.parametrize("held", ["none", None], ids=["none", "unrecorded"])
async def test_a_tap_naming_no_one_keeps_anyones_voice(legacy: Path, held: str | None) -> None:
    """§5:5: a tap naming no one names no person to give normal; it is anyone's, as it
    holds it, and its row's answer is not rewritten."""
    _with_tap(legacy, _NO_ONES, person=None, level=held)
    before = _blobs(legacy, "approval_requests")[_NO_ONES]["answer"]

    export = await _export(legacy)

    (request,) = [one for one in export.approval_requests if one.id == _NO_ONES]
    assert request.answer is not None
    assert (request.answer.person, request.answer.level) == (
        None,
        None if held is None else Sureness.NONE,
    )
    assert request.answer.level_read is Sureness.NONE
    assert _blobs(legacy, "approval_requests")[_NO_ONES]["answer"] == before


def _below_normal(say: SayField, level: LevelField) -> bool:
    """Whether a text names a person at a strength below normal (ADR-0409 §5:1)."""
    return (
        isinstance(say, Say)
        and bool(say.people)
        and isinstance(level, Sureness)
        and (level < Sureness.NORMAL)
    )


def _the_owners(home: RecordHome) -> bool:
    """Whether a record's home is the owner's or the shared things', whose people are the
    owner (ADR-0369 §7:1)."""
    try:
        return home_say(home).people == (OWNER_PERSON_ID,)
    except ValueError:
        return False


def _tasks_below_normal(export: PlanExport) -> list[str]:
    """Each owner's task naming a person below normal, by its say or by its setting."""
    found: list[str] = []
    for task in export.scheduled_tasks:
        if not _the_owners(RecordHome.person(task.person)):
            continue
        if _below_normal(task.say, task.level):
            found.append(f"task {task.id}")
        if task.author_person == task.person and task.setting_level < Sureness.NORMAL:
            found.append(f"task {task.id}'s setting")
    return found


def _requests_below_normal(export: PlanExport) -> list[str]:
    """Each owner's request naming a person below normal, by its say or by its tap."""
    found: list[str] = []
    for request in export.approval_requests:
        if not _the_owners(RecordHome.person(request.person)):
            continue
        if _below_normal(request.say, request.level):
            found.append(f"request {request.id}")
        tap = request.answer
        if tap is not None and tap.person is not None and tap.level_read < Sureness.NORMAL:
            found.append(f"request {request.id}'s tap")
    return found


def _named_below_normal(export: PlanExport) -> list[str]:
    """Every voice of the owner's records and the shared things' ``export`` holds that names
    a person below normal.

    The property's scope, in so many words: the owner's records and the shared things'.
    It leaves two kinds the step keeps as they hold, a guest-homed record and a task's
    setting naming another than its home's person, since ADR-0409 §1:2 rules a hub that
    admits the owner alone, §5:6 keeps ADR-0407 §11:1's rule for every other record, and
    ADR-0407 §5:4 has every writer refuse a say naming any person but the owner; neither
    can arise on a hub that has only admitted the owner, and what such an old record
    becomes is milestone 24's.
    """
    found = [*_tasks_below_normal(export), *_requests_below_normal(export)]
    for record in export.observations:
        if _the_owners(record.home) and _below_normal(record.say, record.level):
            found.append(f"observation {record.episode}")
        found.extend(
            f"framed {one.memory.id}"
            for finding in record.findings
            for one in finding.framed
            if _the_owners(one.memory.home) and _below_normal(one.memory.say, one.memory.level)
        )
    return found


def _held_at(path: Path, level: str | None) -> None:
    """Rewrite, out of band, every voice the owner's records hold to ``level``.

    Each owner's or shared things' task, request and observation record, and each framed
    memory, at ``level`` (left as stored where ``level`` is ``None``, which no say's level
    is); each task the owner set, its setting at ``level`` (none where ``None``); and each
    answer naming a person, its tap at ``level``. A guest's records are left as the live
    build wrote them.
    """
    for table in _TABLES:
        for key, blob in _blobs(path, table).items():
            if blob["say"]["people"] != [OWNER_PERSON_ID]:
                continue
            if level is not None:
                blob["level"] = level
                for finding in blob.get("findings", []):
                    for one in finding.get("framed", []):
                        one["memory"]["level"] = level
            if blob.get("author_person") is not None:
                blob["setting_level"] = level or "none"
            answer = blob.get("answer")
            if isinstance(answer, dict) and answer.get("person") is not None:
                answer["level"] = level
            _rewrite(path, table, key, blob)


@pytest.mark.parametrize("held", _TAP_LEVELS, ids=[str(one) for one in _TAP_LEVELS])
async def test_no_record_leaves_the_step_naming_a_person_below_normal(
    legacy: Path, held: str | None
) -> None:
    """§5:1, §5:5, §5:6: every record of the owner's and the shared things' held at
    ``held``, whatever its kind, its setting and its tap among them, leaves the step naming
    no person below normal (the scope :func:`_named_below_normal` states, and the two kinds
    it leaves); and each answered
    request's own voices taken together with its tap's (ADR-0402 §2:1, ADR-0407 §5:2) are
    its person's at normal."""
    _held_at(legacy, held)
    # The case is held as it says: the owner's tap, setting and records at ``held``.
    assert _blobs(legacy, "approval_requests")[_TAPPED]["answer"]["level"] == held
    assert _blobs(legacy, "scheduled_tasks")["t-set-weak"]["setting_level"] == (held or "none")
    if held is not None:
        assert _blobs(legacy, "observations")["activation:act-0401"]["level"] == held

    export = await _export(legacy)

    assert _label(legacy) == "26"
    assert _named_below_normal(export) == []
    answered = [one for one in export.approval_requests if one.answer is not None]
    assert {one.id for one in answered} == {_TAPPED, _NO_ONES}
    for request in answered:
        assert request.answer is not None
        tapper = InputSender(person=request.answer.person, level=request.answer.level_read)
        folded = said_taken_together(((request.say, request.level), sender_said(tapper)))
        expected = (
            (OWNERS_SAY, Sureness.NORMAL)
            if request.answer.person is not None
            else (Say.owner_with_a_stranger(), Sureness.NORMAL)
        )
        assert folded == expected, request.id


async def test_a_stepped_store_is_not_changed_again(legacy: Path) -> None:
    """ADR-0326 §4:3, ADR-0409 §6:1: the step runs once. A second open rewrites nothing, and
    a tap the stepped file holds at weak, as one recorded after the switch is, reads back at
    weak across a reopen."""
    _open(legacy).close()
    once = {table: _blobs(legacy, table) for table in _TABLES}
    _open(legacy).close()
    assert {table: _blobs(legacy, table) for table in _TABLES} == once

    _with_tap(legacy, _TAPPED, level="weak")
    store = _open(legacy)
    try:
        (request,) = await store.approval_requests([_TAPPED])
    finally:
        store.close()

    assert request.answer is not None
    assert (request.answer.person, request.answer.level) == (OWNER_PERSON_ID, Sureness.WEAK)
    assert _label(legacy) == "26"


@pytest.mark.parametrize(
    "answer",
    [
        "tapped",
        {"who": "user_tap_on_telegram_card", "at": "2026-01-01T01:00:00Z", "person": 7},
        {
            "who": "user_tap_on_telegram_card",
            "at": "2026-01-01T01:00:00Z",
            "person": OWNER_PERSON_ID,
            "level": "very",
        },
    ],
    ids=["answer-not-an-object", "a-tapper-not-text", "a-tap-level-of-no-form"],
)
async def test_a_tap_in_no_shape_the_live_build_wrote_behaves_as_built(
    legacy: Path, answer: object
) -> None:
    """ADR-0409 §5:6, ADR-0326 §5:1: the step before §5:5 read no answer, so a damaged one
    stepped with its file and was refused as damage on a read. It still is: the step leaves
    an answer it cannot read as a tap as stored, the file steps to 26, and a read of that
    request is refused."""
    blob = _blobs(legacy, "approval_requests")[_TAPPED]
    _rewrite(legacy, "approval_requests", _TAPPED, {**blob, "answer": answer})
    held = _blobs(legacy, "approval_requests")[_TAPPED]

    store = _open(legacy)
    try:
        with pytest.raises(PlanningError, match="no longer validates"):
            await store.approval_requests([_TAPPED])
    finally:
        store.close()

    assert _label(legacy) == "26"
    assert _blobs(legacy, "approval_requests")[_TAPPED] == held
