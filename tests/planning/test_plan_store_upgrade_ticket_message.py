"""ADR-0326 §4:2's test, for ADR-0408 §7: a plan file the release before a text's ticket wrote.

``tests/planning/legacy/plans-before-adr-0408.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``b4e923898``, at the label ``25``), through its
public members alone and never by hand-built SQL. It holds:

- one stop record, ``act-before-stopped``;
- nine effect records: a call finished, ``e-before-call``; a message done at position 7,
  ``m-before-sent``; a message claimed with no outcome, ``m-before-open``; a call spending
  a question part, ``e-before-part``; three ``request_approval`` records, each naming the
  request it wrote; a call claimed under a ticket and finished, ``e-before-ticket``; and a
  spawn's record, ``spawn-t-before``;
- three approval requests for ``person:owner``: ``q-before-used``, approved, its ticket
  used by ``e-before-ticket``; ``q-before-pending``, pending, with a card carrying
  ``tok-before-pending``; and ``q-before-pin``, a ``pin`` carrying its wording, denied;
- one scheduled task, ``t-before``, and one observation record, of
  ``activation:act-before-1``.

No request holds a ``send_text`` call and no message carries a ticket (ADR-0408 §7:2), so
the head upgrades the file in place by the label alone (ADR-0326 §4:1, §4:4): every row of
every table stays as the file holds it, every record reads back and serialises to the
bytes the file holds, and only the label moves, to 26. The upgraded file then holds what
a build at 25 refuses, a request's place and a message carrying a ticket, across a reopen;
and a build at 25 refuses the file at 26 at the open (ADR-0326 §5:3).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    PLACED_CAPABILITY,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    ApprovalWriteAnswer,
    CostBasis,
    Idempotency,
    ObservationRecord,
    RecordHome,
    RequestedCall,
    Reversibility,
    RiskLevel,
    ScheduledTask,
    TicketClaim,
    TicketState,
    ToolCost,
    ToolDefinition,
    ToolOutcome,
)
from ai_assistant.planning import SqlitePlanStore, sqlite_store
from ai_assistant.testing import OWNERS_MARK, OWNERS_SCORE, with_phase_declaration
from ai_assistant.testing.scores import OWNERS_SAY

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0408.db"
_NOW: Final = datetime(2026, 12, 3, 12, tzinfo=UTC)

#: Each table, its key column, the column it is ordered by, and the type a blob decodes as.
_TABLES: Final[dict[str, tuple[str, str, type[Any]]]] = {
    "activation_effects": ("id", "claimed_seq", ActivationEffect),
    "observations": ("episode_id", "episode_id", ObservationRecord),
    "scheduled_tasks": ("id", "written_seq", ScheduledTask),
    "approval_requests": ("id", "written_seq", ApprovalRequest),
}

_EFFECTS: Final = [
    "e-before-call",
    "m-before-sent",
    "m-before-open",
    "e-before-part",
    "ask-q-before-used",
    "e-before-ticket",
    "ask-q-before-pending",
    "ask-q-before-pin",
    "spawn-t-before",
]
_REQUESTS: Final = ["q-before-used", "q-before-pending", "q-before-pin"]
_PLACE: Final = "telegram:line"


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


def _rows(path: Path) -> dict[str, list[tuple[Any, ...]]]:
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


def _blobs(path: Path, table: str) -> dict[str, str]:
    """A table's blobs, as the bytes the file holds, by key, in the table's own order."""
    key, order, _ = _TABLES[table]
    with sqlite3.connect(path) as conn:
        return {
            str(one): str(data)
            for one, data in conn.execute(f"SELECT {key}, data FROM {table} ORDER BY {order}")  # noqa: S608 — names are this module's constants
        }


def _text_tool() -> ToolDefinition:
    return ToolDefinition(
        **with_phase_declaration(  # type: ignore[arg-type]  # heterogeneous test kwargs
            {
                "id": "messages",
                "capability": PLACED_CAPABILITY,
                "description": "Send a text into a chat.",
                "risk_level": RiskLevel.MEDIUM,
                "reversibility": Reversibility.IRREVERSIBLE,
                "side_effecting": True,
                "reads": (),
                "writes": (),
                "discloses": (),
                "cost": ToolCost(basis=CostBasis.FREE),
                "idempotency": Idempotency.NONE,
                "parameters_schema": {
                    "type": "object",
                    "properties": {
                        "connection": {"type": "string", "pattern": "^L[1-9][0-9]*$"},
                        "words": {"type": "string"},
                    },
                    "required": ["connection", "words"],
                },
            }
        )
    )


def _text_request() -> ApprovalRequest:
    """A request for a text, recording its place, as lane C's planning would write it."""
    return ApprovalRequest(
        id="q-after-text",
        person="person:owner",
        activation_id="act-after",
        round="r1",
        call=RequestedCall(
            tool=_text_tool(),
            values={"connection": "L1", "words": "Running late, back by six."},
            place=_PLACE,
        ),
        why="You asked me to send this to your Telegram chat.",
        written_at=_NOW,
        expires_at=_NOW + timedelta(hours=24),
        placement=OWNERS_SCORE,
        mark=OWNERS_MARK,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )


def _asking(request: ApprovalRequest) -> ActivationEffect:
    return ActivationEffect(
        placement=OWNERS_SCORE,
        home=RecordHome.owners(),
        id="ask-after-text",
        activation_id=request.activation_id,
        round=request.round,
        capability="request_approval",
        values_digest="e" * 64,
        decision_id="d-ask-after-text",
        claimed_at=_NOW,
        request=request.id,
    )


def _text_message() -> ActivationEffect:
    return ActivationEffect(
        placement=OWNERS_SCORE,
        home=RecordHome.owners(),
        id="m-after-text",
        activation_id="act-after-approval",
        round="r1",
        place=_PLACE,
        claimed_at=_NOW + timedelta(hours=1),
        ticket="q-after-text",
    )


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 25, the records the docstring names, and no place and no message's ticket."""
    rows = _rows(_FIXTURE)

    assert _label(_FIXTURE) == "25"
    assert rows["stopped_activations"] == [("act-before-stopped",)]
    assert list(_blobs(_FIXTURE, "activation_effects")) == _EFFECTS
    assert list(_blobs(_FIXTURE, "approval_requests")) == _REQUESTS
    assert list(_blobs(_FIXTURE, "scheduled_tasks")) == ["t-before"]
    assert list(_blobs(_FIXTURE, "observations")) == ["activation:act-before-1"]
    requests = [json.loads(blob) for blob in _blobs(_FIXTURE, "approval_requests").values()]
    assert all("place" not in one["call"] for one in requests)
    effects = [json.loads(blob) for blob in _blobs(_FIXTURE, "activation_effects").values()]
    assert all("ticket" not in one for one in effects if one.get("capability") is None)


async def test_the_step_moves_the_label_alone(legacy: Path) -> None:
    """ADR-0408 §7:2, ADR-0326 §4:1, §4:4: every row of every table stays; the label is 26."""
    before = _rows(legacy)

    _open(legacy).close()

    after = _rows(legacy)
    assert _label(legacy) == "26"
    assert {k: v for k, v in after.items() if k != "meta"} == {
        k: v for k, v in before.items() if k != "meta"
    }
    assert dict(after["meta"]) == {**dict(before["meta"]), "schema_version": "26"}


async def test_every_record_reads_back_as_the_previous_release_wrote_it(legacy: Path) -> None:
    """ADR-0326 §4:2, §4:4: each record whole, serialising to the bytes the file holds."""
    stored = {table: _blobs(legacy, table) for table in _TABLES}

    store = _open(legacy)
    try:
        export = await store.export()
        by_token = await store.approval_request_by_token("tok-before-pending")
    finally:
        store.close()

    assert export.schema_version == 35
    assert export.stopped_activations == ("act-before-stopped",)
    read: dict[str, dict[str, Any]] = {
        "activation_effects": {one.id: one for one in export.activation_effects},
        "observations": {one.episode: one for one in export.observations},
        "scheduled_tasks": {one.id: one for one in export.scheduled_tasks},
        "approval_requests": {one.id: one for one in export.approval_requests},
    }
    for table, records in read.items():
        assert list(records) == list(stored[table]), table
        assert {key: one.model_dump_json() for key, one in records.items()} == stored[table]
    effects = read["activation_effects"]
    requests = read["approval_requests"]
    assert (effects["m-before-sent"].outcome, effects["m-before-sent"].position) == (
        ToolOutcome.SUCCEEDED,
        7,
    )
    assert all(one.ticket is None for one in effects.values() if not one.is_call)
    assert effects["e-before-ticket"].ticket == "q-before-used"
    assert [(one.state, one.ticket, one.spent_by) for one in requests.values()] == [
        (ApprovalRequestState.APPROVED, TicketState.USED, "e-before-ticket"),
        (ApprovalRequestState.PENDING, None, None),
        (ApprovalRequestState.DENIED, None, None),
    ]
    assert all(one.call.place is None for one in requests.values())
    assert requests["q-before-pin"].call.wording == "Robin is vegetarian."
    assert by_token == requests["q-before-pending"]


async def test_the_upgraded_file_holds_a_texts_place_and_its_ticket_across_a_reopen(
    legacy: Path,
) -> None:
    """ADR-0408 §6:2, §6:7: what a build at 25 refuses is written, and outlives a reopen."""
    request = _text_request()
    store = _open(legacy)
    try:
        written = await store.write_approval_request(request, _asking(request), match=None)
        assert written.answer is ApprovalWriteAnswer.WRITTEN
        tap = ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=_NOW + timedelta(minutes=5))
        await store.answer_approval_request(request.id, ApprovalRequestState.APPROVED, tap)
        assert await store.claim_ticket_message(_text_message()) is TicketClaim.CLAIMED
    finally:
        store.close()

    store = _open(legacy)
    try:
        (held,) = await store.approval_requests([request.id])
        (message,) = await store.activation_effects(["act-after-approval"])
    finally:
        store.close()

    assert held.call.place == _PLACE
    assert (held.ticket, held.spent_by) == (TicketState.USED, "m-after-text")
    assert message == _text_message()


async def test_an_older_build_refuses_the_stepped_file(
    legacy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0408 §7:1, ADR-0326 §5:3: the previous release reads 25 and upgrades 12 to 24,
    so it refuses 26 at the open.

    The previous release's open is this one with its two labels: the same refusal of a
    label newer than its own, which the head's open has not changed.
    """
    _open(legacy).close()
    monkeypatch.setattr(sqlite_store, "_SCHEMA_VERSION", 25)
    monkeypatch.setattr(sqlite_store, "_UPGRADABLE", tuple(range(12, 25)))

    with pytest.raises(PlanningError, match="newer than this code reads"):
        _open(legacy)
    assert _label(legacy) == "26"
