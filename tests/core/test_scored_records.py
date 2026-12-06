"""ADR-0417 §9:1 to §9:3 through the one shared mechanism, :class:`ScoredRecord`.

A record type §6 gives a score stores that score and none of the built fields (§9:1); each
built field it had is a read-only value derived by §9's derivations, never serialized,
stored or sent (§9:2); its constructor, given a say, a level and a placement and no score,
converts them by §9's conversion, and given both refuses (§9:3); and a copy that names a
derived value raises rather than setting nothing (the coordinator's ruling 3). The record
types here are the person model's (ADR-0417 §6's rows; ADR-0419's ``Profile`` row), the
first the format step moves onto the mechanism.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core import types as types_module
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    BUILT_FIELDS,
    HUB_ENTITY_ID,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    PersonSuggestion,
    Pin,
    Placement,
    PlacementSetter,
    Profile,
    ProfileChange,
    ProfileField,
    ProfilePart,
    ProposedSuggestion,
    RecordHome,
    Say,
    Score,
    ScoredRecord,
    Stamp,
    StyleMark,
    SuggestionKind,
    Sureness,
    Viewers,
    converted_score,
    derived_level,
    derived_placement,
    derived_say,
    profile_score,
    scores_together,
)

_AT: Final = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
_PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
_OWNERS_PLACEMENT: Final = Placement(
    reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_AT
)
_OWNERS: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID, viewers=Viewers.named((OWNER_PERSON_ID,)), sureness=Sureness.NORMAL
    )
)
_UNKNOWNS: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
_HUBS: Final = Score.of(HUB_STAMP)


def _change(**given: object) -> ProfileChange:
    return ProfileChange.model_validate(
        {
            "person_id": OWNER_PERSON_ID,
            "field": ProfileField.NAME,
            "old": None,
            "new": "Robin",
            "at": _AT,
            "act": _PANEL,
            **given,
        }
    )


def _pin(**given: object) -> Pin:
    return Pin.model_validate(
        {
            "id": "pin-1",
            "person_id": OWNER_PERSON_ID,
            "memory_id": "memory-1",
            "pinned_at": _AT,
            "act": _PANEL,
            **given,
        }
    )


# --- §9:1, §9:2: the score stored, the built fields derived and never serialized ----------


@pytest.mark.parametrize(
    ("kind", "derived"),
    [
        (ProfileChange, {"say", "level", "placement"}),
        (PersonSuggestion, {"say", "level", "placement"}),
        (Profile, {"say", "level", "placement"}),
        (Pin, {"placement"}),
        (StyleMark, {"placement"}),
    ],
    ids=lambda one: getattr(one, "__name__", ""),
)
def test_each_record_stores_its_score_and_derives_exactly_its_built_fields(
    kind: type[ScoredRecord], derived: set[str]
) -> None:
    """§9:1: ``score`` is a required stored field; no built field is one (§6:1)."""
    assert issubclass(kind, ScoredRecord)
    assert kind.model_fields["score"].is_required()
    assert not set(BUILT_FIELDS) & set(kind.model_fields)
    assert kind.derived_fields() == derived


def test_the_built_fields_are_the_derivations_of_the_score() -> None:
    """§9:2: say, level and placement are §9's derivations of the score, read-only."""
    score = scores_together(_OWNERS, _UNKNOWNS)
    change = _change(score=score)

    assert change.say == derived_say(score) == Say.owner_with_a_stranger()
    assert change.level == derived_level(score) == Sureness.NORMAL
    assert change.placement == derived_placement(score)
    with pytest.raises(ValidationError):
        change.say = ADDS_NO_ONE  # type: ignore[misc]


def test_no_built_field_is_serialized() -> None:
    """§9:2: a dump, and so what a store holds and the wire sends, holds the score alone."""
    change = _change(score=_OWNERS)
    pin = _pin(score=_OWNERS)

    for record in (change, pin, Profile.unset()):
        dumped = record.model_dump(mode="json")
        assert "score" in dumped
        assert not set(BUILT_FIELDS) & set(dumped)
        assert type(record).model_validate_json(record.model_dump_json()) == record


# --- §9:3: the conversion, and its refusals -------------------------------------------------


def test_conversions_racing_on_first_use_each_convert_and_leave_the_next_whole() -> None:
    """§9:3 under threads: the adapters a conversion reads are built as one whole pair.

    The cache is emptied so every thread meets the first use together; each conversion
    and one after them all take the score §9's conversion gives.
    """
    types_module._built_adapters.cache_clear()
    barrier = threading.Barrier(8)

    def convert() -> Score:
        barrier.wait()
        return _change(say=Say.owner(), level=Sureness.WEAK, placement=_OWNERS_PLACEMENT).score

    with ThreadPoolExecutor(max_workers=8) as pool:
        scores = list(pool.map(lambda _: convert(), range(8)))

    expected = converted_score(Say.owner(), Sureness.WEAK, _OWNERS_PLACEMENT)
    assert scores == [expected] * 8
    assert _change(say=Say.owner(), level=Sureness.WEAK, placement=_OWNERS_PLACEMENT).score == (
        expected
    )


def test_a_say_a_level_and_a_placement_and_no_score_convert() -> None:
    """§9:3: the record takes the score §9's conversion gives them."""
    change = _change(say=Say.owner(), level=Sureness.WEAK, placement=_OWNERS_PLACEMENT)

    assert change.score == converted_score(Say.owner(), Sureness.WEAK, _OWNERS_PLACEMENT)
    assert (change.say, change.level) == (Say.owner(), Sureness.WEAK)
    assert change.placement.reach == PeopleSet.owner()


def test_the_conversion_reads_json_as_it_reads_values() -> None:
    """§9:3, on a built record's own JSON: the same score as from the values."""
    built = (
        '{"person_id": "person:owner", "field": "name", "old": null, "new": "Robin", '
        '"at": "2026-12-06T09:00:00Z", "act": {"how": "panel", "by": "person:owner"}, '
        '"say": {"people": ["person:owner"], "stranger": false}, "level": "weak", '
        '"placement": {"reach": {"kind": "named", "people": ["person:owner"], "groups": []}, '
        '"set_by": "derived", "set_at": "2026-12-06T09:00:00Z"}}'
    )

    assert ProfileChange.model_validate_json(built).score == converted_score(
        Say.owner(), Sureness.WEAK, _OWNERS_PLACEMENT
    )


def test_a_score_and_a_built_field_together_are_refused() -> None:
    """§9:3: given both, the constructor refuses."""
    with pytest.raises(ValidationError, match=r"§9:3"):
        _change(score=_OWNERS, say=Say.owner())
    with pytest.raises(ValidationError, match=r"§9:3"):
        _pin(score=_OWNERS, placement=_OWNERS_PLACEMENT)


@pytest.mark.parametrize(
    "given",
    [
        {"say": Say.owner(), "level": Sureness.NORMAL},
        {"placement": _OWNERS_PLACEMENT},
        {"say": Say.owner(), "placement": _OWNERS_PLACEMENT},
    ],
    ids=["no-placement", "a-placement-alone", "no-level"],
)
def test_fewer_than_the_three_and_no_score_are_refused(given: dict[str, object]) -> None:
    """§9:8: a site giving less than a say, a level and a placement gives its score."""
    with pytest.raises(ValidationError, match=r"§9:8"):
        _change(**given)


def test_a_record_with_no_say_and_level_does_not_convert_a_placement() -> None:
    """§9:8: a pin had a placement alone, so its sites give their score; none converts."""
    with pytest.raises(ValidationError, match=r"§9:8"):
        _pin(placement=_OWNERS_PLACEMENT)
    with pytest.raises(ValidationError, match=r"§9:8"):
        _pin(say=Say.owner(), level=Sureness.NORMAL, placement=_OWNERS_PLACEMENT)


def test_a_profile_takes_no_built_field() -> None:
    """ADR-0419 §2:5: no conversion gives a profile its parts."""
    with pytest.raises(ValidationError):
        Profile.model_validate(
            {"say": ADDS_NO_ONE, "level": LOWERS_NOTHING, "placement": Placement()}
        )


# --- the guard: no copy silently updates a derived value -----------------------------------


@pytest.mark.parametrize("name", BUILT_FIELDS)
def test_a_copy_naming_a_built_field_raises(name: str) -> None:
    """The coordinator's ruling 3: a copy that would set nothing raises instead."""
    for record in (_change(score=_OWNERS), _pin(score=_OWNERS), Profile.unset()):
        with pytest.raises(TypeError, match=name):
            record.model_copy(update={name: None})


def test_a_copy_of_stored_fields_is_a_copy() -> None:
    """A copy naming stored fields alone is pydantic's own."""
    pin = _pin(score=_OWNERS)

    removed = pin.model_copy(update={"removed_at": _AT, "score": _UNKNOWNS})

    assert (removed.removed_at, removed.score) == (_AT, _UNKNOWNS)


# --- the profile's parts (ADR-0419 §2) ------------------------------------------------------


def test_a_profile_that_sets_no_field_is_the_hub_s_stamp_alone() -> None:
    """ADR-0419 §2:4, ADR-0417 §8:3: no part; adds no one, lowers nothing, anyone's."""
    profile = Profile.unset()

    assert (profile.parts, profile.score) == ((), _HUBS)
    assert (profile.say, profile.level) == (ADDS_NO_ONE, LOWERS_NOTHING)
    assert profile.placement == Placement()


def test_a_profile_s_score_is_its_parts_and_the_hub_s_stamp() -> None:
    """ADR-0419 §2:2 to §2:4, and §5's first example: each part keeps its own score."""
    named = Profile.unset().with_value(ProfileField.NAME, "Robin", _OWNERS)
    both = named.with_value(ProfileField.LANGUAGE, "Português", _UNKNOWNS)

    assert both.parts == (
        ProfilePart(field=ProfileField.NAME, score=_OWNERS),
        ProfilePart(field=ProfileField.LANGUAGE, score=_UNKNOWNS),
    )
    assert (
        both.score
        == profile_score(both.parts)
        == scores_together(_HUBS, scores_together(_OWNERS, _UNKNOWNS))
    )
    assert both.part(ProfileField.NAME) == ProfilePart(field=ProfileField.NAME, score=_OWNERS)
    assert both.with_value(ProfileField.LANGUAGE, None, _HUBS) == named
    assert both.without([ProfileField.LANGUAGE]) == named


@pytest.mark.parametrize(
    "given",
    [
        {"name": "Robin", "parts": ()},
        {"parts": (ProfilePart(field=ProfileField.NAME, score=_OWNERS),)},
        {
            "name": "Robin",
            "parts": (
                ProfilePart(field=ProfileField.NAME, score=_OWNERS),
                ProfilePart(field=ProfileField.NAME, score=_UNKNOWNS),
            ),
        },
    ],
    ids=["a-field-with-no-part", "a-part-with-no-field", "a-field-twice"],
)
def test_a_profile_s_parts_are_exactly_the_fields_it_sets(given: dict[str, object]) -> None:
    """ADR-0419 §2:1, §2:3."""
    parts = given.get("parts", ())
    assert isinstance(parts, tuple)
    with pytest.raises(ValidationError, match=r"ADR-0419"):
        Profile.model_validate({**given, "score": profile_score(parts)})


def test_a_profile_whose_score_is_not_its_parts_is_refused() -> None:
    """ADR-0419 §2:4: it holds no other stamp, and every part's."""
    parts = (ProfilePart(field=ProfileField.NAME, score=_OWNERS),)
    with pytest.raises(ValidationError, match=r"§2:4"):
        Profile.model_validate({"name": "Robin", "parts": parts, "score": _OWNERS})
    with pytest.raises(ValidationError, match=r"§2:4"):
        Profile.model_validate(
            {"name": "Robin", "parts": parts, "score": scores_together(_HUBS, _UNKNOWNS)}
        )


def test_the_derived_home_of_a_record_the_owner_speaks_in_is_the_owner_s() -> None:
    """§9's derivations, for a record that had a home: the owner's where the owner speaks."""
    suggestion = PersonSuggestion(
        id="suggestion-1",
        person_id=OWNER_PERSON_ID,
        proposed=ProposedSuggestion(
            kind=SuggestionKind.PIN, memory_id="memory-1", episode_id="act-1"
        ),
        recorded_at=_AT,
        score=_OWNERS,
    )

    assert suggestion.say == Say.owner()
    assert "home" not in suggestion.derived_fields()
    assert RecordHome.owners() != RecordHome.shared()
    assert HUB_ENTITY_ID not in suggestion.placement.reach.people
