"""ADR-0326 §4:2's test, in ADR-0380 §3:2's manner, for ADR-0418 §4:1, §4:4 and §6:15.

``tests/permissions/legacy/audit-before-adr-0418.db`` was written by the previous
release's own ``SqliteAuditTrail`` (the build at ``7f93210e8``, at the label ``6``),
through its public ``record`` alone, never by hand-built SQL, with the line store of
that build beside it to resolve a ruling resting on a made grant. It holds two decisions,
each holding by value the declaration that build declared, with its default grant and no
kinds:

- ``d-before-rows-search``, an ``ALLOW`` on ``search_memories`` resting on the made
  grant ``line:legacy-grant``, which names it;
- ``d-before-rows-email``, a ``CONFIRM`` on ``send_email``.

Beside it, ``audit-before-adr-0418.json`` is what that build read back. A declaration
with no kinds leaves the field out of its dump, and a default grant is decoded still
(§4:4), so each stored decision validates unchanged: the upgrade is the empty one ADR-0326
§4's note names, and the label stays ``6``. A decision naming a line reads unchanged,
since the trail resolves a pointer when it appends a decision and never when it reads one
(ADR-0418 §3's note). A decision the head then records holds this build's declaration,
its kinds named and no default grant, and one resting on a row resolves in the table
store.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

import pytest

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    SOLE_KIND,
    ActionRequest,
    CallKind,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    StartingTable,
    Sureness,
    Viewers,
)
from ai_assistant.orchestration.lookups import SEARCH_MEMORY
from ai_assistant.permissions import SqliteAuditTrail
from ai_assistant.testing import FakePermissionTableStore
from ai_assistant.tools.send_email import EMAIL

pytestmark = pytest.mark.integration

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "audit-before-adr-0418.db"
_READ_BACK: Final = _LEGACY / "audit-before-adr-0418.json"

#: When the previous release wrote, and when the head opens the file.
_WROTE_AT: Final = datetime(2026, 12, 6, 9, 5, tzinfo=UTC)
_NOW: Final = _WROTE_AT + timedelta(hours=1)

_DECISIONS: Final = ("d-before-rows-email", "d-before-rows-search")


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "audit.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _stored(path: Path) -> dict[str, str]:
    """Each decision as the bytes the file holds it in."""
    with sqlite3.connect(path) as conn:
        return {str(one): str(data) for one, data in conn.execute("SELECT id, data FROM decisions")}


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 6, the decisions the docstring names, each declaration with a default
    grant and no kinds."""
    assert _label(_FIXTURE) == "6"
    stored = _stored(_FIXTURE)
    assert sorted(stored) == sorted(_DECISIONS)
    assert all('"default_grant"' in data for data in stored.values())
    assert all('"kinds"' not in data for data in stored.values())


async def test_every_record_reads_back_as_the_previous_release_read_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4, ADR-0418 §4:4: each whole, each declaration's grant decoded."""
    trail = SqliteAuditTrail(path=legacy, now=lambda: _NOW)
    try:
        decisions = {one.id: one for one in await trail.export()}
    finally:
        trail.close()

    read_back = json.loads(_READ_BACK.read_text())
    assert {key: one.model_dump(mode="json") for key, one in decisions.items()} == read_back
    search = decisions["d-before-rows-search"]
    assert search.ruling.outcome is PermissionOutcome.ALLOW
    assert search.ruling.authorised_by == "line:legacy-grant"
    assert decisions["d-before-rows-email"].ruling.outcome is PermissionOutcome.CONFIRM
    assert all(one.tool.default_grant is not None for one in decisions.values())
    assert all(one.tool.kinds is None for one in decisions.values())
    assert _label(legacy) == "6"


async def test_a_stored_declaration_differs_from_this_builds_by_its_grant_and_kinds(
    legacy: Path,
) -> None:
    """The one change across the release: a declaration pinned before holds a default
    grant and names no kinds, so it never equals this build's (ADR-0380's consequences)."""
    trail = SqliteAuditTrail(path=legacy, now=lambda: _NOW)
    try:
        decisions = {one.id: one for one in await trail.export()}
    finally:
        trail.close()

    for decision, current in (
        (decisions["d-before-rows-email"], EMAIL),
        (decisions["d-before-rows-search"], SEARCH_MEMORY),
    ):
        assert current.default_grant is None
        assert current.kinds == (SOLE_KIND,)
        assert decision.tool != current
        assert decision.tool.model_copy(update={"default_grant": None, "kinds": (SOLE_KIND,)}) == (
            current
        )


async def test_a_decision_recorded_after_rests_on_a_row_beside_the_old_ones(legacy: Path) -> None:
    """ADR-0418 §6:15: the head's trail resolves a row in the table store; the decisions
    naming a line read on unchanged beside it, across a reopen."""
    tables = FakePermissionTableStore(now=lambda: _NOW - timedelta(minutes=5))
    kind = CallKind(capability="search_memories", name=SOLE_KIND)
    await tables.write_starting_tables(
        [
            StartingTable(
                kind=kind,
                default_threshold=Sureness.WEAK,
                unknown_may=True,
                audience=Viewers.no_one(),
            )
        ]
    )
    own = (await tables.add_row(kind, OWNER_PERSON_ID, by=OWNER_PERSON_ID)).made[0]
    recorded = PermissionDecision.from_request(
        ActionRequest(tool=SEARCH_MEMORY, parameters={"query": "the boat"}, rests_on=own.id),
        PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="ruled", authorised_by=own.id),
        id="d-after-rows",
        decided_at=_NOW,
    )
    trail = SqliteAuditTrail(path=legacy, now=lambda: _NOW, tables=tables)
    try:
        await trail.record(recorded)
    finally:
        trail.close()

    again = SqliteAuditTrail(path=legacy, now=lambda: _NOW)
    try:
        decisions = {one.id: one for one in await again.export()}
    finally:
        again.close()
    assert sorted(decisions) == sorted((*_DECISIONS, "d-after-rows"))
    assert decisions["d-after-rows"] == recorded
    assert decisions["d-after-rows"].tool.kinds == (SOLE_KIND,)
    assert decisions["d-after-rows"].tool.default_grant is None
    assert decisions["d-before-rows-search"].ruling.authorised_by == "line:legacy-grant"
    assert _label(legacy) == "6"
