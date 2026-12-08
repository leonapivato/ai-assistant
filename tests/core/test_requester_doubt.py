"""ADR-0418 §8:1 and §8:2: understanding's doubt of its sender, as a reply and as a record."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.reply_shapes import reply_schema
from ai_assistant.core.types import (
    ActivationUnderstanding,
    ProposedActivationUnderstanding,
    RequesterDoubt,
    UnderstandingProducer,
    reach_score,
)

_NOW: Final = datetime(2026, 12, 8, 21, tzinfo=UTC)


def _recorded(**overrides: object) -> dict[str, object]:
    """A version as the store holds it, before the field existed, with ``overrides``."""
    return {
        "version": 1,
        "recorded_at": _NOW.isoformat(),
        "producer": UnderstandingProducer.INTERPRETATION.value,
        "meaning": "They want to book a table.",
        "score": reach_score(None).model_dump(mode="json"),
        **overrides,
    }


def test_the_doubt_is_a_closed_enum_of_none_weak_and_unknown() -> None:
    """§8:1: exactly three members, each its own name."""
    assert [one.value for one in RequesterDoubt] == ["none", "weak", "unknown"]


def test_a_reply_doubts_nothing_by_default() -> None:
    """§8:1: ``none`` where the reply leaves the field out."""
    proposal = ProposedActivationUnderstanding.model_validate_json('{"understanding": "hi"}')
    assert proposal.unsure_of_requester is RequesterDoubt.NONE


@pytest.mark.parametrize("doubt", list(RequesterDoubt), ids=[one.value for one in RequesterDoubt])
def test_a_reply_may_name_each_doubt(doubt: RequesterDoubt) -> None:
    """§8:1: each member, as a reply writes it in JSON."""
    proposal = ProposedActivationUnderstanding.model_validate_json(
        f'{{"understanding": "hi", "unsure_of_requester": "{doubt.value}"}}'
    )
    assert proposal.unsure_of_requester is doubt


@pytest.mark.parametrize("written", ['"maybe"', '"Weak"', "true", "null", "1", '["weak"]'])
def test_a_reply_naming_no_member_does_not_parse(written: str) -> None:
    """A value outside the enum is a reply that does not parse, as a malformed ``relayed``
    is: the stage's one repair is what it costs (ADR-0354 §8:3)."""
    with pytest.raises(ValidationError):
        ProposedActivationUnderstanding.model_validate_json(
            f'{{"understanding": "hi", "unsure_of_requester": {written}}}'
        )
    with pytest.raises(ValidationError):
        ProposedActivationUnderstanding.model_validate_json(
            '{"understanding": "hi", "relayed": "maybe"}'
        )


def test_the_replys_schema_names_the_three_values_and_requires_none() -> None:
    """The schema sent for the reply: the field is optional, its values the enum's."""
    schema = reply_schema(ProposedActivationUnderstanding)
    assert schema["required"] == ["understanding"]
    properties = schema["properties"]
    assert isinstance(properties, dict)
    field = properties["unsure_of_requester"]
    assert isinstance(field, dict)
    assert field["default"] == "none"
    definitions = schema["$defs"]
    assert isinstance(definitions, dict)
    assert definitions["RequesterDoubt"]["enum"] == ["none", "weak", "unknown"]


def test_a_version_recorded_before_the_field_validates_unchanged() -> None:
    """§8:2: a stored version with no such field reads as one doubting nothing."""
    version = ActivationUnderstanding.model_validate(_recorded())
    assert version.unsure_of_requester is RequesterDoubt.NONE


@pytest.mark.parametrize("doubt", list(RequesterDoubt), ids=[one.value for one in RequesterDoubt])
def test_a_version_records_the_doubt_and_round_trips(doubt: RequesterDoubt) -> None:
    """§8:2: the version records the reply's doubt, and its dump reads back the same."""
    version = ActivationUnderstanding.model_validate(_recorded(unsure_of_requester=doubt.value))
    assert version.unsure_of_requester is doubt
    dumped = version.model_dump(mode="json")
    assert dumped["unsure_of_requester"] == doubt.value
    assert ActivationUnderstanding.model_validate_json(version.model_dump_json()) == version


def test_a_version_refuses_a_doubt_outside_the_enum() -> None:
    with pytest.raises(ValidationError):
        ActivationUnderstanding.model_validate(_recorded(unsure_of_requester="maybe"))
