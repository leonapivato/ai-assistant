"""ADR-0408 §3:1, §3:3, §3:4, §6:1, §6:7, §7:3: a requested text's place, and a text's ticket.

A requested ``send_text`` records the place it goes into beside its values, left out of a
dump where unset so every request stored before it reads as it was; no call of another
capability carries one; and two requested texts are the same only into the same place. A
message's effect record may carry the ticket it is sent under, and still no question
part and no request. ``PlanExport`` carries both, at its label 37 since ADR-0418 §5.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    PLACED_CAPABILITY,
    ActivationEffect,
    ApprovalRequest,
    CostBasis,
    Idempotency,
    PlanExport,
    RecordHome,
    RequestedCall,
    Reversibility,
    RiskLevel,
    ToolCost,
    ToolDefinition,
    converted_score,
)
from ai_assistant.orchestration.message_tools import TEXT_CAPABILITY
from ai_assistant.testing import OWNERS_SCORE, with_phase_declaration
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

_AT: Final = datetime(2026, 12, 2, 9, tzinfo=UTC)
_PLACE: Final = "telegram:line"


def _tool(capability: str = PLACED_CAPABILITY) -> ToolDefinition:
    return ToolDefinition(
        **with_phase_declaration(  # type: ignore[arg-type]  # heterogeneous test kwargs
            {
                "id": "messages",
                "capability": capability,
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


def _text(**overrides: Any) -> RequestedCall:
    fields: dict[str, Any] = {
        "tool": _tool(),
        "values": {"connection": "L1", "words": "Running late."},
        "place": _PLACE,
    }
    fields.update(overrides)
    return RequestedCall(**fields)


def _message(**overrides: Any) -> ActivationEffect:
    fields: dict[str, Any] = {
        "id": "m1",
        "activation_id": "act-approval",
        "score": placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        "round": "r1",
        "place": _PLACE,
        "claimed_at": _AT,
        "ticket": "q1",
    }
    fields.update(overrides)
    return ActivationEffect(**fields)


def test_the_placed_capability_is_the_one_a_text_is_sent_by() -> None:
    """§3:3, §6:4: ``core``'s name for the call is the name ``orchestration`` declares."""
    assert PLACED_CAPABILITY == TEXT_CAPABILITY == "send_text"


def test_a_requested_text_records_its_place_beside_its_values() -> None:
    """§3:1, §3:5: the label stays in the values as planning sent it; the place is beside
    them, and no part of the request the call makes."""
    call = _text()

    assert call.place == _PLACE
    assert call.values["connection"] == "L1"
    assert call.request.parameters == {"connection": "L1", "words": "Running late."}
    assert RequestedCall.model_validate_json(call.model_dump_json()) == call


def test_a_call_recording_no_place_dumps_as_it_did() -> None:
    """§6:7: left out of a dump where unset, so a stored request reads and is stored as it
    was; set, it is dumped."""
    assert "place" not in _text(place=None).model_dump(mode="json")
    assert _text().model_dump(mode="json")["place"] == _PLACE


def test_no_call_of_another_capability_carries_a_place() -> None:
    """§3:3: only a requested ``send_text`` carries one."""
    with pytest.raises(ValidationError, match="only a requested text"):
        _text(tool=_tool("send_email"))
    assert _text(tool=_tool("send_email"), place=None).place is None


def test_two_requested_texts_are_the_same_only_into_the_same_place() -> None:
    """§3:4: sameness compares the place as well as the capability, values and binding."""
    assert _text().same_call(_text())
    assert not _text().same_call(_text(place="telegram:another"))
    assert not _text().same_call(_text(place=None))


def test_a_message_may_carry_the_ticket_it_is_sent_under() -> None:
    """§6:1: a message's effect names the request whose ticket it spends, and round-trips."""
    message = _message()

    assert (message.is_call, message.ticket, message.under_approval) == (False, "q1", True)
    assert message.model_dump(mode="json")["ticket"] == "q1"
    assert ActivationEffect.model_validate_json(message.model_dump_json()) == message


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        pytest.param({"request": "q1", "ticket": None}, "no request", id="a-request"),
        pytest.param({"place": None}, "with its place", id="no-place"),
        pytest.param({"values_digest": "a" * 64}, "no capability", id="a-calls-field"),
    ],
)
def test_a_message_under_a_ticket_is_still_a_whole_message(
    overrides: dict[str, Any], match: str
) -> None:
    """§6:1: a message still carries no question part and no request, and is a message."""
    with pytest.raises(ValidationError, match=match):
        _message(**overrides)


def test_the_export_carries_a_requested_text_and_a_texts_record_at_35() -> None:
    """§7:3: a reader of 34 refuses either, so the label moves; both round-trip."""
    request = ApprovalRequest(
        id="q1",
        addressees=("person:owner",),
        activation_id="act-ask",
        round="r1",
        call=_text(),
        why="You asked me to send this to your Telegram chat.",
        written_at=_AT,
        expires_at=_AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    export = PlanExport(
        exported_at=_AT, activation_effects=(_message(),), approval_requests=(request,)
    )

    assert export.schema_version == 38
    assert PlanExport.model_validate_json(export.model_dump_json()) == export
