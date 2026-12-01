"""The say and the level on the person model's records (ADR-0395 §4:1).

The profile, each change and each suggestion carry both, each required with no default, in
the two names ADR-0393 §8:1 reserved beside the score; a pin and a style mark carry neither.
"""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from typing import Any, Final

import pytest
from pydantic import BaseModel, ValidationError

from ai_assistant.core.protocols import PersonModelStore
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    PersonActHow,
    PersonModelAct,
    PersonSuggestion,
    Pin,
    Profile,
    ProfileChange,
    ProfileField,
    ProposedSuggestion,
    Say,
    StyleMark,
    SuggestionKind,
    Sureness,
)
from ai_assistant.memory.person_model_store import SqlitePersonModelStore
from ai_assistant.testing import OWNERS_SCORE, FakePersonModelStore

_AT: Final = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
_PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)

#: Each record's fields but its say and level.
_FIELDS: Final[dict[type[BaseModel], dict[str, object]]] = {
    Profile: {"name": "Robin", "placement": OWNERS_SCORE},
    ProfileChange: {
        "person_id": OWNER_PERSON_ID,
        "field": ProfileField.NAME,
        "old": None,
        "new": "Robin",
        "at": _AT,
        "act": _PANEL,
        "placement": OWNERS_SCORE,
    },
    PersonSuggestion: {
        "id": "suggestion:1",
        "person_id": OWNER_PERSON_ID,
        "proposed": ProposedSuggestion(
            kind=SuggestionKind.PIN, memory_id="memory:1", episode_id="activation:1"
        ),
        "recorded_at": _AT,
        "placement": OWNERS_SCORE,
    },
}


@pytest.mark.parametrize("record", [Profile, ProfileChange, PersonSuggestion], ids=str)
def test_each_record_requires_its_say_and_level_with_no_default(record: type[BaseModel]) -> None:
    """§4:1: a record without either does not validate; with both it does."""
    fields = _FIELDS[record]
    for missing in ("say", "level"):
        given = {"say": Say.owner(), "level": Sureness.WEAK}
        del given[missing]
        with pytest.raises(ValidationError, match=missing):
            record(**fields, **given)
        assert record.model_fields[missing].is_required()

    held: Any = record(**fields, say=Say.owner_with_a_stranger(), level=LOWERS_NOTHING)
    assert (held.say, held.level) == (Say.owner_with_a_stranger(), LOWERS_NOTHING)
    assert record.model_validate_json(held.model_dump_json()) == held


@pytest.mark.parametrize("record", [Profile, ProfileChange, PersonSuggestion], ids=str)
def test_each_record_holds_the_two_forms(record: type[BaseModel]) -> None:
    """§2:4: adds no one and lowers nothing are held as themselves, and round trip."""
    held = record(**_FIELDS[record], say=ADDS_NO_ONE, level=LOWERS_NOTHING)

    assert record.model_validate_json(held.model_dump_json()) == held
    assert held.model_dump(mode="json")["say"] == "adds_no_one"


def test_a_pin_and_a_style_mark_carry_neither() -> None:
    """§4:1: a record no writer of §3 puts text in carries neither name."""
    for record in (Pin, StyleMark):
        assert not {"say", "level"} & set(record.model_fields), record
    with pytest.raises(ValidationError, match="say"):
        Pin.model_validate(
            {
                "id": "pin:1",
                "person_id": OWNER_PERSON_ID,
                "memory_id": "memory:1",
                "pinned_at": _AT,
                "act": _PANEL,
                "placement": OWNERS_SCORE,
                "say": Say.owner(),
            }
        )


def test_the_profile_s_value_reads_the_five_fields_alone() -> None:
    """§6:1: the say and the level are no field, and nothing reads them as one."""
    profile = Profile(
        name="Robin", placement=OWNERS_SCORE, say=Say.a_stranger(), level=Sureness.NONE
    )

    assert [profile.value(one) for one in ProfileField] == ["Robin", None, None, None, None]


@pytest.mark.parametrize(
    "owner", [PersonModelStore, FakePersonModelStore, SqlitePersonModelStore], ids=str
)
def test_the_two_minting_members_take_both_as_required_keywords(owner: type) -> None:
    """§4:1, §9: ``set_field`` and ``record_suggestion`` take the say and the level with no
    default; ``accept_suggestion`` takes neither (§3:6), nor does any other member."""
    for member in ("set_field", "record_suggestion"):
        parameters = inspect.signature(getattr(owner, member)).parameters
        for name in ("say", "level"):
            assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY, (member, name)
            assert parameters[name].default is inspect.Parameter.empty, (member, name)
    for member in (
        "accept_suggestion",
        "dismiss_suggestion",
        "add_pin",
        "remove_pin",
        "add_style_mark",
        "remove_style_mark",
    ):
        parameters = inspect.signature(getattr(owner, member)).parameters
        assert not {"say", "level"} & set(parameters), member
