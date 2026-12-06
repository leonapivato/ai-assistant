"""The say, taken together, the two forms that pass, and the refusal (ADR-0395 §2).

ADR-0395 §2:1: the say is people the hub admits, each by identity id and each once, with or
without a stranger; it names no group, and is never none and never empty. §2:2: says
combine by one function, taken together. §2:3: the level is ``Sureness``, combined by the
lowest. §2:4: a field holds a say or adds no one, a level or lowers nothing, and taken
together and the lowest pass over that form. §2:5: every writer refuses a say naming any
person but the owner. §2:6: the say and the people set are two types.
"""

from __future__ import annotations

import inspect
import re
from itertools import product
from typing import Final

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from ai_assistant.core import types
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    ANYONE_GROUP_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    AddsNoOne,
    LevelField,
    LowersNothing,
    PeopleSet,
    Say,
    SayField,
    Sureness,
    level_of,
    people_meet,
    people_set_may_be_written,
    say_may_be_written,
    say_of,
    says_taken_together,
)

OWNER: Final = Say.owner()
STRANGER: Final = Say.a_stranger()
BOTH: Final = Say.owner_with_a_stranger()
SAM: Final = "person:sam"
MAREN: Final = "person:maren"


# --- the value (§2:1) ------------------------------------------------------------------


def test_the_constructors_are_the_three_says_a_write_carries() -> None:
    assert Say(people=(OWNER_PERSON_ID,)) == OWNER
    assert Say(stranger=True) == STRANGER
    assert Say(people=(OWNER_PERSON_ID,), stranger=True) == BOTH
    assert OWNER.people == (OWNER_PERSON_ID,)
    assert not OWNER.stranger
    assert STRANGER.people == ()
    assert STRANGER.stranger
    assert BOTH.people == (OWNER_PERSON_ID,)
    assert BOTH.stranger
    assert len({OWNER, STRANGER, BOTH}) == 3


def test_a_say_is_equal_whatever_order_or_repetition_names_its_people() -> None:
    first = Say(people=(SAM, MAREN, SAM, OWNER_PERSON_ID))
    second = Say(people=(OWNER_PERSON_ID, MAREN, SAM, MAREN))

    assert first == second
    assert hash(first) == hash(second)
    assert first.people == (MAREN, OWNER_PERSON_ID, SAM)
    assert first.model_dump_json() == second.model_dump_json()


def test_an_id_is_held_verbatim() -> None:
    assert Say(people=(" person:sam",)).people == (" person:sam",)
    assert Say(people=(" person:sam",)) != Say(people=(SAM,))


def test_a_say_round_trips_through_json() -> None:
    for one in (OWNER, STRANGER, BOTH, Say(people=(SAM, MAREN), stranger=True)):
        assert Say.model_validate_json(one.model_dump_json()) == one


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"people": []},
        {"people": [], "stranger": False},
        {"people": [ANYONE_GROUP_ID]},
        {"people": [OWNER_PERSON_ID, ANYONE_GROUP_ID]},
        {"people": [""]},
        {"people": ["  "]},
        {"people": OWNER_PERSON_ID},
        {"people": [OWNER_PERSON_ID], "groups": ["group:household"]},
        {"kind": "anyone"},
        {"kind": "named", "people": [OWNER_PERSON_ID], "groups": []},
        {"people": [OWNER_PERSON_ID], "none": True},
        {"stranger": None},
        {"stranger": 1},
        {"stranger": "true"},
    ],
    ids=[
        "nothing",
        "no-one",
        "no-one-and-no-stranger",
        "anyone",
        "the-owner-and-anyone",
        "blank-person",
        "whitespace-person",
        "one-text-for-the-ids",
        "a-group",
        "anyone-as-a-people-set",
        "the-owner-as-a-people-set",
        "none",
        "a-stranger-of-none",
        "a-stranger-of-one",
        "a-stranger-of-text",
    ],
)
def test_a_say_cannot_be_built_empty_with_a_group_or_as_anyone_no_one_or_none(
    fields: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        Say.model_validate(fields)


def test_a_say_is_frozen() -> None:
    with pytest.raises(ValidationError):
        OWNER.stranger = True


# --- taken together (§2:2) -------------------------------------------------------------


def test_the_owner_with_the_owner_is_the_owner() -> None:
    assert says_taken_together(OWNER, OWNER) == OWNER


def test_the_owner_with_a_stranger_is_the_owners_with_a_stranger() -> None:
    assert says_taken_together(OWNER, STRANGER) == BOTH
    assert says_taken_together(STRANGER, OWNER) == BOTH


def test_a_stranger_with_a_stranger_is_a_strangers() -> None:
    assert says_taken_together(STRANGER, STRANGER) == STRANGER


def test_two_different_people_are_both_named() -> None:
    assert says_taken_together(Say(people=(SAM,)), Say(people=(MAREN,))) == Say(people=(SAM, MAREN))
    assert says_taken_together(OWNER, Say(people=(SAM,), stranger=True)) == Say(
        people=(OWNER_PERSON_ID, SAM), stranger=True
    )


_SAYS: Final = (
    OWNER,
    STRANGER,
    BOTH,
    Say(people=(SAM,)),
    Say(people=(SAM, MAREN), stranger=True),
    Say(people=(MAREN, OWNER_PERSON_ID)),
)


def test_taken_together_is_commutative_associative_and_idempotent() -> None:
    for one in _SAYS:
        assert says_taken_together(one, one) == one
    for one, other in product(_SAYS, repeat=2):
        assert says_taken_together(one, other) == says_taken_together(other, one)
    for one, other, third in product(_SAYS, repeat=3):
        assert says_taken_together(says_taken_together(one, other), third) == says_taken_together(
            one, says_taken_together(other, third)
        )


def test_taken_together_never_drops_a_person_or_a_stranger() -> None:
    for one, other in product(_SAYS, repeat=2):
        together = says_taken_together(one, other)
        assert set(one.people) | set(other.people) == set(together.people)
        assert together.stranger is (one.stranger or other.stranger)


@pytest.mark.parametrize(
    "other",
    [PeopleSet.owner(), PeopleSet.anyone(), ADDS_NO_ONE, None, "person:owner"],
    ids=["a-people-set", "anyone", "adds-no-one", "none", "text"],
)
def test_taken_together_takes_only_says(other: object) -> None:
    with pytest.raises(TypeError):
        says_taken_together(OWNER, other)  # type: ignore[arg-type]  # the wrong type under test
    with pytest.raises(TypeError):
        says_taken_together(other, OWNER)  # type: ignore[arg-type]  # the wrong type under test


# --- the two forms of §2:4 and their folds ---------------------------------------------


def test_neither_form_is_a_say_or_a_level() -> None:
    assert not isinstance(ADDS_NO_ONE, (Say, Sureness, str))
    assert not isinstance(LOWERS_NOTHING, (Say, Sureness, str))
    assert ADDS_NO_ONE is AddsNoOne.ADDS_NO_ONE
    assert LOWERS_NOTHING is LowersNothing.LOWERS_NOTHING
    with pytest.raises(ValidationError):
        Say.model_validate(ADDS_NO_ONE.value)
    with pytest.raises(ValueError, match="lowers_nothing"):
        Sureness(LOWERS_NOTHING.value)


def test_lowers_nothing_compares_with_no_level() -> None:
    for level in Sureness:
        with pytest.raises(TypeError):
            _ = level < LOWERS_NOTHING
        with pytest.raises(TypeError):
            _ = LOWERS_NOTHING < level  # noqa: SIM300  # the reflected comparison under test


def test_a_say_field_holds_a_say_or_adds_no_one_and_round_trips() -> None:
    adapter: TypeAdapter[SayField] = TypeAdapter[SayField](SayField)
    for one in (OWNER, STRANGER, BOTH, ADDS_NO_ONE):
        assert adapter.validate_json(adapter.dump_json(one)) == one
    assert adapter.validate_json(b'"adds_no_one"') is ADDS_NO_ONE
    for bad in (b"{}", b'"lowers_nothing"', b'"none"', b"null", b'{"kind": "anyone"}'):
        with pytest.raises(ValidationError):
            adapter.validate_json(bad)


def test_a_level_field_holds_a_level_or_lowers_nothing_and_round_trips() -> None:
    adapter: TypeAdapter[LevelField] = TypeAdapter[LevelField](LevelField)
    for one in (*(one for one in Sureness if one is not Sureness.CONFIRMED), LOWERS_NOTHING):
        assert adapter.validate_json(adapter.dump_json(one)) == one
    assert adapter.validate_json(b'"lowers_nothing"') is LOWERS_NOTHING
    assert adapter.validate_json(b'"none"') is Sureness.NONE
    for bad in (b'"adds_no_one"', b'"lowest"', b"null"):
        with pytest.raises(ValidationError):
            adapter.validate_json(bad)


def test_the_say_fold_takes_the_says_together_and_passes_over_adds_no_one() -> None:
    assert say_of([OWNER]) == OWNER
    assert say_of([ADDS_NO_ONE, OWNER, ADDS_NO_ONE]) == OWNER
    assert say_of([OWNER, ADDS_NO_ONE, STRANGER]) == BOTH
    strangers: list[SayField] = [STRANGER, STRANGER, ADDS_NO_ONE]
    assert say_of(iter(strangers)) == STRANGER
    assert say_of([Say(people=(SAM,)), ADDS_NO_ONE, Say(people=(MAREN,))]) == Say(
        people=(SAM, MAREN)
    )


@pytest.mark.parametrize(
    "values", [[], [ADDS_NO_ONE], [ADDS_NO_ONE, ADDS_NO_ONE]], ids=["none", "one", "two"]
)
def test_the_say_fold_refuses_where_every_value_adds_no_one(values: list[SayField]) -> None:
    with pytest.raises(ValueError, match="adds no one"):
        say_of(values)


@pytest.mark.parametrize(
    "value",
    [PeopleSet.owner(), LOWERS_NOTHING, Sureness.WEAK, "adds_no_one", None],
    ids=["a-people-set", "lowers-nothing", "a-level", "text", "none"],
)
def test_the_say_fold_takes_only_say_fields(value: object) -> None:
    with pytest.raises(TypeError):
        say_of([OWNER, value])  # type: ignore[list-item]  # the wrong type under test


def test_the_level_fold_takes_the_lowest_and_passes_over_lowers_nothing() -> None:
    assert level_of([Sureness.STRONG]) is Sureness.STRONG
    assert level_of([LOWERS_NOTHING, Sureness.NORMAL, LOWERS_NOTHING]) is Sureness.NORMAL
    assert level_of([Sureness.NORMAL, LOWERS_NOTHING, Sureness.WEAK]) is Sureness.WEAK
    assert level_of(iter([Sureness.STRONG, Sureness.NONE, Sureness.WEAK])) is Sureness.NONE
    for one, other in product(Sureness, repeat=2):
        assert level_of([one, LOWERS_NOTHING, other]) is min(one, other)


@pytest.mark.parametrize(
    "values", [[], [LOWERS_NOTHING], [LOWERS_NOTHING, LOWERS_NOTHING]], ids=["none", "one", "two"]
)
def test_the_level_fold_refuses_where_every_value_lowers_nothing(
    values: list[LevelField],
) -> None:
    with pytest.raises(ValueError, match="lowers nothing"):
        level_of(values)


@pytest.mark.parametrize(
    "value",
    [ADDS_NO_ONE, OWNER, "weak", "lowers_nothing", None],
    ids=["adds-no-one", "a-say", "text", "text-of-the-form", "none"],
)
def test_the_level_fold_takes_only_level_fields(value: object) -> None:
    with pytest.raises(TypeError):
        level_of([Sureness.WEAK, value])  # type: ignore[list-item]  # the wrong type under test


# --- the refusal (§2:5) ----------------------------------------------------------------


@pytest.mark.parametrize("say", [OWNER, STRANGER, BOTH], ids=["owner", "stranger", "both"])
def test_the_owners_a_strangers_and_both_may_be_written(say: Say) -> None:
    assert say_may_be_written(say)


@pytest.mark.parametrize(
    "say",
    [
        Say(people=(SAM,)),
        Say(people=(SAM,), stranger=True),
        Say(people=(OWNER_PERSON_ID, SAM)),
        Say(people=(OWNER_PERSON_ID, SAM), stranger=True),
        Say(people=(f" {OWNER_PERSON_ID}",)),
    ],
    ids=[
        "another-person",
        "another-person-with-a-stranger",
        "the-owner-and-another",
        "the-owner-another-and-a-stranger",
        "spaced",
    ],
)
def test_a_say_naming_another_person_may_not_be_written(say: Say) -> None:
    assert not say_may_be_written(say)


class _Owner(str):
    """A ``str`` that claims equality with anything, as no valid id does."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return hash(OWNER_PERSON_ID)


class _SubSay(Say):
    """A subclass, which no valid say is."""


@pytest.mark.parametrize(
    "say",
    [
        Say.model_construct(people=(), stranger=False),
        Say.model_construct(people=[OWNER_PERSON_ID], stranger=False),
        Say.model_construct(people=(OWNER_PERSON_ID,), stranger=1),
        Say.model_construct(people=(_Owner(SAM),), stranger=False),
        OWNER.model_copy(update={"people": (SAM,)}),
        OWNER.model_copy(update={"groups": ()}),
        _SubSay(people=(OWNER_PERSON_ID,)),
        PeopleSet.owner(),
        "owner",
        None,
    ],
    ids=[
        "empty",
        "a-list",
        "an-int-for-a-bool",
        "a-str-claiming-equality",
        "a-copy",
        "an-extra-field",
        "a-subclass",
        "a-people-set",
        "text",
        "none",
    ],
)
def test_a_value_built_round_validation_may_not_be_written(say: object) -> None:
    assert not say_may_be_written(say)  # type: ignore[arg-type]  # the malformed value under test


# --- two types (§2:6) ------------------------------------------------------------------


def test_a_say_and_a_people_set_never_convert() -> None:
    """Neither is the other, validates from the other, or is read by the other's functions."""
    assert not issubclass(Say, PeopleSet)
    assert not issubclass(PeopleSet, Say)
    assert set(Say.__mro__) & set(PeopleSet.__mro__) == set(BaseModel.__mro__)
    assert not set(Say.model_fields) & {"kind", "groups"}

    for people in (PeopleSet.owner(), PeopleSet.anyone(), PeopleSet.no_one()):
        with pytest.raises(ValidationError):
            Say.model_validate(people.model_dump())
        with pytest.raises(ValidationError):
            Say.model_validate(people)
        assert not say_may_be_written(people)  # type: ignore[arg-type]  # the other type
    for say in (OWNER, STRANGER, BOTH):
        with pytest.raises(ValidationError):
            PeopleSet.model_validate(say.model_dump())
        with pytest.raises(ValidationError):
            PeopleSet.model_validate(say)
        assert not people_set_may_be_written(say)  # type: ignore[arg-type]  # the other type
        with pytest.raises(AttributeError):
            people_meet(say, PeopleSet.anyone())  # type: ignore[arg-type]  # the other type


_SAY: Final = re.compile(r"\bSay\b")
_PEOPLE_SET: Final = re.compile(r"\bPeopleSet\b")


def _signatures() -> list[tuple[str, str, str]]:
    """Every function and method ``core/types.py`` defines: its name, what it takes, returns.

    Annotations are read unevaluated, as the module writes them; a method takes its class.
    """
    held: list[tuple[str, str, str]] = []
    owners: list[object] = [types]
    owners.extend(
        one
        for _, one in inspect.getmembers(types, inspect.isclass)
        if one.__module__ == types.__name__
    )
    for owner in owners:
        for name, member in vars(owner).items():
            function = (
                member.__func__ if isinstance(member, (classmethod, staticmethod)) else member
            )
            if isinstance(member, property):
                function = member.fget
            if not inspect.isfunction(function) or function.__module__ != types.__name__:
                continue
            signature = inspect.signature(function)
            takes = " ".join(str(one.annotation) for one in signature.parameters.values())
            if owner is not types:
                takes = f"{getattr(owner, '__name__', '')} {takes}"
            held.append(
                (
                    f"{getattr(owner, '__name__', '')}.{name}",
                    takes,
                    str(signature.return_annotation),
                )
            )
    return held


def test_no_function_in_core_reads_a_say_as_a_people_set_or_back() -> None:
    """No function of ``core/types.py`` takes one of the two and returns the other (§2:6)."""
    found = _signatures()
    assert any(name.endswith(".says_taken_together") for name, _, _ in found)
    assert any(name == "Say.owner" for name, _, _ in found)
    converting = []
    for name, takes, returns in found:
        if (_SAY.search(takes) and _PEOPLE_SET.search(returns)) or (
            _PEOPLE_SET.search(takes) and _SAY.search(returns)
        ):
            converting.append(name)
    assert converting == []
