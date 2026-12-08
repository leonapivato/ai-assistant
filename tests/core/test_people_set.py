"""The people set, its meet, its refusal and the place string (ADR-0393 §2, §3:1).

ADR-0393 §2:1: one value for a set of people, anyone or named people and groups, each by
its identity id, none, one or several. §2:2: its meet is ADR-0369 §7:3's, one function.
§2:3: every writer refuses a set naming a group or any person but the owner, through one
function. §3:1: a place's settings, keyed by its place string, holding its start level.
"""

from __future__ import annotations

from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    OWNER_PERSON_ID,
    PeopleSet,
    PeopleSetKind,
    PlaceSettings,
    RecordHome,
    Viewers,
    ViewersKind,
    home_may_be_written,
    home_people,
    people_meet,
    people_set_may_be_written,
)

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
SAM: Final = "person:sam"
MAREN: Final = "person:maren"
HOUSEHOLD: Final = "group:household"
FAMILY: Final = "group:family"


# --- the value (§2:1) ------------------------------------------------------------------


def test_the_constructors_are_the_three_sets_a_write_carries() -> None:
    assert PeopleSet(kind=PeopleSetKind.ANYONE) == ANYONE
    assert PeopleSet(kind=PeopleSetKind.NAMED, people=(OWNER_PERSON_ID,)) == OWNER
    assert PeopleSet(kind=PeopleSetKind.NAMED) == NO_ONE
    assert ANYONE.is_anyone
    assert not ANYONE.is_no_one
    assert NO_ONE.is_no_one
    assert not NO_ONE.is_anyone
    assert not OWNER.is_anyone
    assert not OWNER.is_no_one


def test_anyone_no_one_and_the_owner_are_three_different_sets() -> None:
    assert len({ANYONE, OWNER, NO_ONE}) == 3


def test_a_set_is_equal_whatever_order_or_repetition_names_it() -> None:
    first = PeopleSet.named(people=(SAM, MAREN, SAM), groups=(HOUSEHOLD, FAMILY))
    second = PeopleSet.named(people=(MAREN, SAM), groups=(FAMILY, HOUSEHOLD, FAMILY))

    assert first == second
    assert hash(first) == hash(second)
    assert first.people == (MAREN, SAM)
    assert first.groups == (FAMILY, HOUSEHOLD)
    assert first.model_dump_json() == second.model_dump_json()


def test_a_person_and_a_group_of_one_id_are_two_sets() -> None:
    assert PeopleSet.named(people=(SAM,)) != PeopleSet.named(groups=(SAM,))


def test_an_id_is_held_verbatim() -> None:
    assert PeopleSet.named(people=(" person:sam",)).people == (" person:sam",)
    assert PeopleSet.named(people=(" person:sam",)) != PeopleSet.named(people=(SAM,))


def test_a_set_round_trips_through_json() -> None:
    for one in (ANYONE, OWNER, NO_ONE, PeopleSet.named(people=(SAM,), groups=(HOUSEHOLD,))):
        assert PeopleSet.model_validate_json(one.model_dump_json()) == one


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "anyone", "people": [OWNER_PERSON_ID]},
        {"kind": "anyone", "groups": [HOUSEHOLD]},
        {"kind": "named", "people": [""]},
        {"kind": "named", "groups": ["  "]},
        {"kind": "named", "groups": [ANYONE_GROUP_ID]},
        {"kind": "named", "people": [ANYONE_GROUP_ID]},
        {"kind": "everyone"},
        {"people": [OWNER_PERSON_ID]},
        {"kind": "named", "others": []},
    ],
    ids=[
        "anyone-naming-a-person",
        "anyone-naming-a-group",
        "blank-person",
        "blank-group",
        "the-anyone-group",
        "the-anyone-group-as-a-person",
        "unknown-kind",
        "no-kind",
        "extra-field",
    ],
)
def test_a_malformed_set_is_refused(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        PeopleSet.model_validate(fields)


def test_a_set_is_frozen() -> None:
    with pytest.raises(ValidationError):
        OWNER.people = (SAM,)


# --- the meet (§2:2, ADR-0369 §7:3) -----------------------------------------------------


@pytest.mark.parametrize(
    "other",
    [ANYONE, OWNER, NO_ONE, PeopleSet.named(people=(SAM,), groups=(HOUSEHOLD,))],
    ids=["anyone", "owner", "no-one", "named"],
)
def test_anyone_met_with_any_set_is_that_set(other: PeopleSet) -> None:
    assert people_meet(ANYONE, other) == other
    assert people_meet(other, ANYONE) == other


def test_the_owner_met_with_the_owner_is_the_owner() -> None:
    assert people_meet(OWNER, OWNER) == OWNER


def test_the_owner_met_with_no_one_is_no_one() -> None:
    assert people_meet(OWNER, NO_ONE) == NO_ONE
    assert people_meet(NO_ONE, OWNER) == NO_ONE


def test_no_one_met_with_no_one_is_no_one() -> None:
    assert people_meet(NO_ONE, NO_ONE) == NO_ONE


def test_the_meet_names_each_group_both_name() -> None:
    first = PeopleSet.named(groups=(HOUSEHOLD, FAMILY))
    second = PeopleSet.named(groups=(FAMILY, "group:work"))

    assert people_meet(first, second) == PeopleSet.named(groups=(FAMILY,))


def test_the_meet_names_each_person_both_name() -> None:
    first = PeopleSet.named(people=(OWNER_PERSON_ID, SAM))
    second = PeopleSet.named(people=(SAM, MAREN))

    assert people_meet(first, second) == PeopleSet.named(people=(SAM,))


def test_a_meet_naming_no_one_in_common_is_no_one() -> None:
    first = PeopleSet.named(people=(SAM,), groups=(HOUSEHOLD,))
    second = PeopleSet.named(people=(MAREN,), groups=(FAMILY,))

    assert people_meet(first, second) == NO_ONE


def test_the_meet_is_by_name_and_never_wider_than_either_side() -> None:
    """A person one side names and the other takes in by a group is not named (§2:2)."""
    first = PeopleSet.named(people=(SAM,))
    second = PeopleSet.named(groups=(HOUSEHOLD,))

    assert people_meet(first, second) == NO_ONE


def test_the_meet_is_commutative_and_idempotent() -> None:
    sets = (
        ANYONE,
        OWNER,
        NO_ONE,
        PeopleSet.named(people=(SAM, OWNER_PERSON_ID), groups=(HOUSEHOLD,)),
        PeopleSet.named(people=(SAM,), groups=(HOUSEHOLD, FAMILY)),
    )
    for one in sets:
        assert people_meet(one, one) == one
        for other in sets:
            assert people_meet(one, other) == people_meet(other, one)


# --- the refusal (§2:3) ----------------------------------------------------------------


@pytest.mark.parametrize("people", [ANYONE, OWNER, NO_ONE], ids=["anyone", "owner", "no-one"])
def test_anyone_the_owner_and_no_one_may_be_written(people: PeopleSet) -> None:
    assert people_set_may_be_written(people)


@pytest.mark.parametrize(
    "people",
    [
        PeopleSet.named(groups=(HOUSEHOLD,)),
        PeopleSet.named(people=(OWNER_PERSON_ID,), groups=(HOUSEHOLD,)),
        PeopleSet.named(people=(SAM,), groups=(HOUSEHOLD,)),
        PeopleSet.named(people=(f" {OWNER_PERSON_ID}",)),
        PeopleSet.named(people=("entity:search",)),
        PeopleSet.named(people=("sam",)),
    ],
    ids=[
        "a-group",
        "the-owner-and-a-group",
        "another-and-a-group",
        "spaced",
        "an-entity",
        "no-scheme",
    ],
)
def test_a_group_or_what_is_no_persons_may_not_be_written(people: PeopleSet) -> None:
    assert not people_set_may_be_written(people)


@pytest.mark.parametrize(
    "people",
    [PeopleSet.named(people=(SAM,)), PeopleSet.named(people=(OWNER_PERSON_ID, SAM))],
    ids=["another-person", "the-owner-and-another"],
)
def test_a_set_naming_another_person_may_be_written(people: PeopleSet) -> None:
    """ADR-0429 §5:2: from PN, a set naming any person, as viewers may."""
    assert people_set_may_be_written(people)


class _Owner(str):
    """A ``str`` that claims equality with anything, as no valid id does."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return hash(OWNER_PERSON_ID)


class _Subset(PeopleSet):
    """A subclass, which no valid set is."""


@pytest.mark.parametrize(
    "people",
    [
        PeopleSet.model_construct(kind=PeopleSetKind.ANYONE, people=(SAM,), groups=()),
        PeopleSet.model_construct(kind=PeopleSetKind.NAMED, people=[OWNER_PERSON_ID], groups=()),
        PeopleSet.model_construct(kind="anyone", people=(), groups=()),
        PeopleSet.model_construct(kind=PeopleSetKind.NAMED, people=(_Owner(SAM),), groups=()),
        PeopleSet.model_construct(kind=PeopleSetKind.NAMED, groups=(ANYONE_GROUP_ID,)),
        OWNER.model_copy(update={"people": (SAM, OWNER_PERSON_ID)}),
        OWNER.model_copy(update={"extra": 1}),
        _Subset(kind=PeopleSetKind.ANYONE),
        "anyone",
        None,
    ],
    ids=[
        "anyone-naming",
        "a-list",
        "a-bare-kind",
        "a-str-claiming-equality",
        "the-anyone-group",
        "a-copy",
        "an-extra-field",
        "a-subclass",
        "text",
        "none",
    ],
)
def test_a_value_built_round_validation_may_not_be_written(people: object) -> None:
    assert not people_set_may_be_written(people)  # type: ignore[arg-type]  # the malformed value under test


# --- a home's people (§2's note, ADR-0369 §7:1) ----------------------------------------


def test_a_homes_people_are_written_by_name() -> None:
    assert home_people(RecordHome.owners()) == OWNER
    assert home_people(RecordHome.shared()) == OWNER
    assert home_people(RecordHome.person(SAM)) == PeopleSet.named(people=(SAM,))
    assert home_people(RecordHome.group(HOUSEHOLD)) == PeopleSet.named(groups=(HOUSEHOLD,))


def test_a_groups_domains_people_may_not_be_written() -> None:
    """ADR-0429 §5:2: a person's domain's people are a set a write may carry from PN, its
    home still one no write carries (``home_may_be_written`` refuses as built)."""
    assert people_set_may_be_written(home_people(RecordHome.owners()))
    assert people_set_may_be_written(home_people(RecordHome.shared()))
    assert people_set_may_be_written(home_people(RecordHome.person(SAM)))
    assert not home_may_be_written(RecordHome.person(SAM))
    assert not people_set_may_be_written(home_people(RecordHome.group(HOUSEHOLD)))


def test_a_home_built_round_validation_with_no_id_is_a_value_error() -> None:
    with pytest.raises(ValueError, match="names its id"):
        home_people(RecordHome.model_construct(kind="person", id=None))


# --- a place's settings (§3:1) ---------------------------------------------------------


@pytest.mark.parametrize(
    "place",
    [
        "conversation:chat-1",
        "telegram:conn-bot/424242",
        "task_scheduler:schedule",
        "approvals:approvals",
        "account:conn-mail",
        "informational_event:doorbell",
        "conversation:a:b",
    ],
)
def test_a_place_string_is_held_verbatim(place: str) -> None:
    assert (
        PlaceSettings(place=place, starting_viewers=Viewers.anyone(), audience=None).place == place
    )


@pytest.mark.parametrize(
    "place",
    [
        "",
        "  ",
        "conversation",
        ":chat-1",
        "conversation:",
        "conversation: ",
        " conversation:chat-1",
        "conversation:chat-1 ",
        "conversation :chat-1",
        "conversation: chat-1",
    ],
)
def test_what_is_not_a_place_string_is_refused(place: str) -> None:
    with pytest.raises(ValidationError):
        PlaceSettings(place=place, starting_viewers=Viewers.anyone(), audience=None)


def test_a_places_settings_hold_their_starting_viewers_and_audience() -> None:
    """ADR-0417 §6: values, no stamp; the built start level derived, never stored (§9:2)."""
    settings = PlaceSettings(
        place="conversation:chat-1", starting_viewers=Viewers.anyone(), audience=None
    )

    assert settings.model_dump() == {
        "place": "conversation:chat-1",
        "starting_viewers": {"kind": ViewersKind.ANYONE, "names": ()},
        "audience": None,
    }
    assert settings.start_level == ANYONE
    with pytest.raises(ValidationError):
        PlaceSettings.model_validate({"place": "conversation:chat-1", "start_level": ANYONE})


def test_a_places_record_holds_the_audience_its_writer_judged() -> None:
    """ADR-0417 §6, ADR-0420 §2:2, §8:4: the audience is inside the starting viewers as its
    writer judges it, with the carrier and each group's members, which no record knows, so
    the record holds either value as written (the review's finding on tree
    ``313475879153``)."""
    owner = Viewers.named((OWNER_PERSON_ID,))
    held = PlaceSettings(
        place="conversation:chat-1", starting_viewers=Viewers.anyone(), audience=owner
    )
    grouped = PlaceSettings(
        place="telegram:line",
        starting_viewers=Viewers.named((OWNER_PERSON_ID, "group:common-providers")),
        audience=Viewers.named((OWNER_PERSON_ID, "entity:" + "e" * 32)),
    )

    assert held.audience == owner
    assert grouped.audience is not None
    assert grouped.audience.entities == ("entity:" + "e" * 32,)


@pytest.mark.parametrize(
    "named", [{"people": SAM}, {"groups": HOUSEHOLD}], ids=["people", "groups"]
)
def test_one_text_given_for_the_ids_is_refused(named: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="never one text's characters"):
        PeopleSet.named(**named)
