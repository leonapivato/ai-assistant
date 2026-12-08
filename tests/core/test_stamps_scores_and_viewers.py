"""ADR-0417's types: sureness, speakers, viewers, stamps, scores and their functions.

§2 to §4's values and functions, §9's derivations and conversion, and §10's function, as
ADR-0417 §14 item 1 delivers them. Each law §4's note lists is a test naming its clause;
§11's five worked examples are built from the stamps they state; §9's round trip is
checked where it holds and where it does not.
"""

from __future__ import annotations

import itertools
from datetime import UTC, datetime
from typing import Final

import pytest
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    ANYONE_GROUP_ID,
    HUB_ENTITY_ID,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    IdentityKind,
    LevelField,
    Lowering,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    Say,
    SayField,
    Score,
    Speaker,
    Stamp,
    Sureness,
    Unknown,
    Viewers,
    ViewersKind,
    checked_said,
    converted_score,
    derived_home,
    derived_level,
    derived_placement,
    derived_reach,
    derived_say,
    holders_of,
    home_may_be_written,
    identity_kind,
    level_field_may_be_written,
    lowest_sureness,
    narrowed_to,
    narrowed_to_the_meet,
    narrowest_viewers,
    people_set_may_be_written,
    privacy_of,
    said_taken_together,
    say_may_be_written,
    score_taken_in,
    scores_together,
    speakers_under,
    stamp_may_be_stored,
    sureness_level,
    viewers_meet,
)

OWNER: Final = OWNER_PERSON_ID
HUB: Final = HUB_ENTITY_ID
OTHER: Final = "person:" + "a" * 32
SEARCH: Final = "entity:" + "b" * 32
MAIL: Final = "entity:" + "c" * 32
FAMILY: Final = "group:" + "d" * 32
_AT: Final = datetime(2026, 12, 6, 12, tzinfo=UTC)


def _named(*names: str) -> Viewers:
    return Viewers.named(names)


def _stamp(speaker: Speaker, viewers: Viewers, sureness: Sureness | None = None) -> Stamp:
    return Stamp(speaker=speaker, viewers=viewers, sureness=sureness)


def _unknown(viewers: Viewers) -> Stamp:
    return Stamp(speaker=UNKNOWN, viewers=viewers)


# A pool of valid stamps, each speaker with more than one stamp, so that the laws are
# checked across speakers both sides hold and speakers one side alone holds.
_POOL: Final = (
    _stamp(OWNER, _named(OWNER), Sureness.NORMAL),
    _stamp(OWNER, _named(OWNER, SEARCH), Sureness.WEAK),
    _stamp(OWNER, Viewers.anyone(), Sureness.NORMAL),
    _unknown(Viewers.anyone()),
    _unknown(_named(OWNER)),
    _unknown(Viewers.no_one()),
    HUB_STAMP,
    _stamp(HUB, _named(HUB, OWNER), Sureness.NORMAL),
    _stamp(SEARCH, _named(SEARCH, OWNER), Sureness.NORMAL),
    _stamp(OTHER, _named(OTHER, OWNER), Sureness.WEAK),
)

_SCORES: Final = (
    *(Score.of(one) for one in _POOL[:6]),
    Score.of(_POOL[0], _POOL[3]),
    Score.of(_POOL[1], _POOL[6], _POOL[9]),
    Score.of(_POOL[2], _POOL[4], _POOL[7]),
    Score.of(_POOL[5], _POOL[8]),
    Score.of(*_POOL),
)

_VIEWERS: Final = (
    Viewers.anyone(),
    Viewers.no_one(),
    _named(OWNER),
    _named(OWNER, SEARCH),
    _named(OWNER, FAMILY),
    _named(FAMILY, MAIL, OTHER),
    _named(SEARCH),
)


# --- §2: sureness and Unknown ----------------------------------------------------------


def test_confirmed_is_declared_after_strong_and_ranks_highest() -> None:
    """§2:6: while ``strong`` stands, ``confirmed`` ranks highest."""
    assert list(Sureness)[-1] is Sureness.CONFIRMED
    assert Sureness.CONFIRMED > Sureness.STRONG > Sureness.NORMAL
    assert max(Sureness) is Sureness.CONFIRMED
    assert Sureness.CONFIRMED.value == "confirmed"


def test_none_and_strong_stay_members_until_the_last_lane() -> None:
    """§2:5: the built fields keep reading ``none`` and ``strong``."""
    assert Sureness("none") is Sureness.NONE
    assert Sureness("strong") is Sureness.STRONG


@pytest.mark.parametrize(
    "build",
    [
        pytest.param(
            lambda: Lowering(id="lowering:1", level=Sureness.CONFIRMED, by=OWNER, made_at=_AT),
            id="lowering",
        ),
        pytest.param(
            lambda: TypeAdapter[LevelField](LevelField).validate_json(b'"confirmed"'),
            id="level-field",
        ),
    ],
)
def test_no_built_field_holds_confirmed(build: object) -> None:
    """§2:2: no stored field that says at what sureness someone spoke holds ``confirmed``."""
    assert callable(build)
    with pytest.raises(ValidationError, match="confirmed"):
        build()


def test_no_write_and_no_argument_carries_confirmed() -> None:
    """§2:2, as the built writes and arguments judge a level."""
    assert not level_field_may_be_written(Sureness.CONFIRMED)
    assert level_field_may_be_written(Sureness.STRONG)
    with pytest.raises(ValueError, match="a level no write may carry"):
        checked_said(Say.owner(), Sureness.CONFIRMED)
    for given in (Sureness.CONFIRMED, "confirmed"):
        with pytest.raises(ValueError, match="none, weak, normal and strong"):
            sureness_level(given)
    assert sureness_level("strong") is Sureness.STRONG


def test_unknown_is_one_value_a_speaker_and_never_a_sureness() -> None:
    """§2:4: ``UNKNOWN``, the one member of ``Unknown``; no text and no sureness."""
    assert list(Unknown) == [UNKNOWN]
    assert not isinstance(UNKNOWN, str)
    assert not isinstance(UNKNOWN, Sureness)
    with pytest.raises(ValidationError):
        TypeAdapter(Sureness).validate_python(UNKNOWN)
    assert TypeAdapter[Speaker](Speaker).validate_python(UNKNOWN) is UNKNOWN
    assert TypeAdapter[Speaker](Speaker).validate_json(b'"unknown"') is UNKNOWN


# --- §3: one identifier scheme, speakers and viewers -----------------------------------


@pytest.mark.parametrize(
    ("identifier", "kind"),
    [
        (OWNER, IdentityKind.PERSON),
        (OTHER, IdentityKind.PERSON),
        (HUB, IdentityKind.ENTITY),
        (SEARCH, IdentityKind.ENTITY),
        (ANYONE_GROUP_ID, IdentityKind.GROUP),
        (FAMILY, IdentityKind.GROUP),
        ("person:a:b", IdentityKind.PERSON),
    ],
)
def test_an_identifier_names_its_kind(identifier: str, kind: IdentityKind) -> None:
    """§3:1: a text ``<kind>:<name>``, the kind person, entity or group."""
    assert identity_kind(identifier) is kind


@pytest.mark.parametrize(
    "identifier", ["owner", "person:", "person: ", ":owner", "user:owner", "Person:owner", ""]
)
def test_an_identifier_not_of_the_scheme_is_refused(identifier: str) -> None:
    """§3:1."""
    with pytest.raises(ValueError, match=r"<kind>:<name>"):
        identity_kind(identifier)


@pytest.mark.parametrize("given", [None, 1, UNKNOWN, Viewers.anyone(), Sureness.NORMAL])
def test_an_identifier_is_text(given: object) -> None:
    """§3:1: and exactly text, so a level spelled as one is not read as an identifier."""
    with pytest.raises(TypeError, match="identifier is text"):
        identity_kind(given)  # type: ignore[arg-type]  # the refusal under test


def test_the_hub_is_the_entity_hub() -> None:
    """§3:3."""
    assert HUB_ENTITY_ID == "entity:hub"
    assert identity_kind(HUB_ENTITY_ID) is IdentityKind.ENTITY


@pytest.mark.parametrize("speaker", [OWNER, OTHER, HUB, SEARCH, UNKNOWN])
def test_a_speaker_is_a_persons_or_an_entitys_identifier_or_unknown(speaker: Speaker) -> None:
    """§3:2."""
    assert TypeAdapter[Speaker](Speaker).validate_python(speaker) == speaker


@pytest.mark.parametrize("speaker", [FAMILY, ANYONE_GROUP_ID, "owner", ""])
def test_no_group_and_no_malformed_text_is_a_speaker(speaker: str) -> None:
    """§3:2: no group is a speaker."""
    with pytest.raises(ValidationError):
        TypeAdapter[Speaker](Speaker).validate_python(speaker)
    with pytest.raises(ValidationError):
        Stamp(speaker=speaker, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)


def test_viewers_are_anyone_or_named_each_once_in_one_order() -> None:
    """§3:4: two viewers naming the same are equal and store alike."""
    one = _named(SEARCH, OWNER, FAMILY, OWNER)
    other = _named(FAMILY, SEARCH, OWNER)
    assert one == other
    assert one.names == tuple(sorted({SEARCH, OWNER, FAMILY}))
    assert one.model_dump_json() == other.model_dump_json()
    assert Viewers.model_validate_json(one.model_dump_json()) == one
    assert (one.persons, one.entities, one.groups) == ((OWNER,), (SEARCH,), (FAMILY,))
    assert Viewers.anyone().is_anyone
    assert not Viewers.no_one().is_anyone
    assert Viewers.no_one().names == ()


def test_viewers_that_are_anyone_name_no_one_and_named_viewers_never_name_anyone() -> None:
    """§3:5."""
    with pytest.raises(ValidationError, match="anyone name no one"):
        Viewers(kind=ViewersKind.ANYONE, names=(OWNER,))
    with pytest.raises(ValidationError, match="group:anyone"):
        _named(OWNER, ANYONE_GROUP_ID)
    with pytest.raises(ValidationError, match=r"<kind>:<name>"):
        _named("owner")
    with pytest.raises(ValueError, match="never one text's characters"):
        Viewers.named(OWNER)


def test_a_speaker_and_viewers_are_two_types() -> None:
    """§3:6: no function reads one as the other."""
    score = Score.of(_stamp(OWNER, _named(OWNER), Sureness.NORMAL))
    with pytest.raises(TypeError, match="viewers meet only viewers"):
        viewers_meet(Viewers.anyone(), OWNER)  # type: ignore[arg-type]  # under test
    with pytest.raises(TypeError, match="viewers meet only viewers"):
        viewers_meet(PeopleSet.owner(), Viewers.anyone())  # type: ignore[arg-type]  # under test
    for read in (lowest_sureness, narrowest_viewers):
        with pytest.raises(TypeError, match="a speaker is"):
            read(score, _named(OWNER))  # type: ignore[arg-type]  # under test
    with pytest.raises(ValidationError):
        Stamp(speaker=_named(OWNER), viewers=Viewers.anyone(), sureness=Sureness.NORMAL)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Stamp(speaker=OWNER, viewers=OWNER, sureness=Sureness.NORMAL)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Stamp(speaker=OWNER, viewers=PeopleSet.owner(), sureness=Sureness.NORMAL)  # type: ignore[arg-type]


def test_a_stamps_viewers_name_no_group() -> None:
    """§3:7: the code fixing a stamp names a group's members in its place."""
    with pytest.raises(ValidationError, match="name no group"):
        _stamp(OWNER, _named(OWNER, FAMILY), Sureness.NORMAL)
    with pytest.raises(ValidationError, match="name no group"):
        _unknown(_named(FAMILY))


# --- §4: a stamp, a score, and the functions --------------------------------------------


def test_a_stamp_holds_a_sureness_exactly_where_its_speaker_is_not_unknown() -> None:
    """§4:1."""
    with pytest.raises(ValidationError, match="exactly where"):
        _stamp(UNKNOWN, Viewers.anyone(), Sureness.NORMAL)
    with pytest.raises(ValidationError, match="exactly where"):
        _stamp(OWNER, Viewers.anyone())
    assert _unknown(Viewers.anyone()).sureness is None


@pytest.mark.parametrize("sureness", [Sureness.NONE, Sureness.STRONG, Sureness.CONFIRMED], ids=str)
def test_a_stamp_refuses_a_sureness_other_than_weak_or_normal(sureness: Sureness) -> None:
    """§4:2, §2:2, §2:5."""
    with pytest.raises(ValidationError, match="weak or normal"):
        _stamp(OWNER, Viewers.anyone(), sureness)


@pytest.mark.parametrize("sureness", [Sureness.WEAK, Sureness.NORMAL], ids=str)
def test_a_stamp_holds_weak_or_normal(sureness: Sureness) -> None:
    """§4:2."""
    assert _stamp(OWNER, Viewers.anyone(), sureness).sureness is sureness


@pytest.mark.parametrize("speaker", [OWNER, HUB, SEARCH])
def test_a_stamps_named_viewers_name_its_speaker(speaker: str) -> None:
    """§4:3: unless they are anyone; Unknown is no one named."""
    with pytest.raises(ValidationError, match="name its speaker"):
        _stamp(speaker, Viewers.no_one(), Sureness.NORMAL)
    with pytest.raises(ValidationError, match="name its speaker"):
        _stamp(speaker, _named(OTHER), Sureness.NORMAL)
    assert _stamp(speaker, _named(speaker), Sureness.NORMAL).viewers == _named(speaker)
    assert _unknown(Viewers.no_one()).viewers == Viewers.no_one()


def test_a_score_is_a_non_empty_set_of_stamps_in_one_order() -> None:
    """§4:4: two scores of the same stamps are equal and store alike."""
    with pytest.raises(ValidationError, match="never empty"):
        Score(stamps=())
    one = Score.of(_POOL[0], _POOL[3], HUB_STAMP, _POOL[0])
    other = Score.of(HUB_STAMP, _POOL[3], _POOL[0])
    assert one == other
    assert len(one.stamps) == 3
    assert one.model_dump_json() == other.model_dump_json()
    for score in _SCORES:
        assert Score.model_validate_json(score.model_dump_json()) == score
        assert Score.model_validate(score.model_dump()) == score


def test_scores_together_is_commutative_associative_and_idempotent() -> None:
    """§4:5."""
    for one, other in itertools.product(_SCORES, repeat=2):
        assert scores_together(one, other) == scores_together(other, one)
    for one in _SCORES:
        assert scores_together(one, one) == one
    for one, other, third in itertools.product(_SCORES, repeat=3):
        assert scores_together(scores_together(one, other), third) == scores_together(
            one, scores_together(other, third)
        )


def test_scores_together_keeps_every_stamp_of_each_side() -> None:
    """§4:5: their union."""
    for one, other in itertools.product(_SCORES, repeat=2):
        together = set(scores_together(one, other).stamps)
        assert together == set(one.stamps) | set(other.stamps)


def test_scores_together_takes_scores_alone() -> None:
    """§4:5."""
    with pytest.raises(TypeError, match="a score is expected"):
        scores_together(_SCORES[0], HUB_STAMP)  # type: ignore[arg-type]  # under test


def test_lowest_sureness_of_a_union_is_the_lower_of_the_two_sides() -> None:
    """§4:6: for a speaker both hold; ``None`` for Unknown."""
    checked = 0
    for one, other in itertools.product(_SCORES, repeat=2):
        both = holders_of(one) & holders_of(other)
        together = scores_together(one, other)
        for speaker in both:
            mine, theirs = lowest_sureness(one, speaker), lowest_sureness(other, speaker)
            if speaker is UNKNOWN:
                assert (mine, theirs, lowest_sureness(together, speaker)) == (None, None, None)
            else:
                assert mine is not None
                assert theirs is not None
                assert lowest_sureness(together, speaker) is min(mine, theirs)
            checked += 1
    assert checked


def test_lowest_sureness_is_the_lowest_among_a_speakers_stamps() -> None:
    """§4:6."""
    score = Score.of(_POOL[0], _POOL[1], _POOL[2], HUB_STAMP, _POOL[3])
    assert lowest_sureness(score, OWNER) is Sureness.WEAK
    assert lowest_sureness(score, HUB) is Sureness.NORMAL
    assert lowest_sureness(score, UNKNOWN) is None


@pytest.mark.parametrize("read", [lowest_sureness, narrowest_viewers])
def test_a_speaker_holding_no_stamp_has_no_sureness_and_no_hold_in_a_score(
    read: object,
) -> None:
    """§4:6, §4:8: neither is given for a speaker the score does not hold."""
    assert callable(read)
    score = Score.of(HUB_STAMP)
    for speaker in (OWNER, UNKNOWN, SEARCH):
        with pytest.raises(ValueError, match="holds no stamp"):
            read(score, speaker)
    with pytest.raises(ValueError, match="no group is a speaker"):
        read(score, FAMILY)


def test_viewers_meet_is_commutative_associative_and_idempotent_with_anyone_its_identity() -> None:
    """§4:7."""
    for one, other in itertools.product(_VIEWERS, repeat=2):
        assert viewers_meet(one, other) == viewers_meet(other, one)
    for one in _VIEWERS:
        assert viewers_meet(one, one) == one
        assert viewers_meet(Viewers.anyone(), one) == one
        assert viewers_meet(one, Viewers.anyone()) == one
    for one, other, third in itertools.product(_VIEWERS, repeat=3):
        assert viewers_meet(viewers_meet(one, other), third) == viewers_meet(
            one, viewers_meet(other, third)
        )


def test_viewers_meet_never_names_what_either_side_does_not() -> None:
    """§4:7: by identifier, each person, entity and group both name."""
    for one, other in itertools.product(_VIEWERS, repeat=2):
        met = viewers_meet(one, other)
        for side in (one, other):
            assert side.is_anyone or set(met.names) <= set(side.names)
        if not one.is_anyone and not other.is_anyone:
            assert set(met.names) == set(one.names) & set(other.names)
    assert viewers_meet(_named(OWNER), _named(SEARCH)) == Viewers.no_one()


def test_narrowest_viewers_of_a_union_is_the_meet_of_the_two_sides() -> None:
    """§4:8: for a speaker both hold."""
    checked = 0
    for one, other in itertools.product(_SCORES, repeat=2):
        together = scores_together(one, other)
        for speaker in holders_of(one) & holders_of(other):
            assert narrowest_viewers(together, speaker) == viewers_meet(
                narrowest_viewers(one, speaker), narrowest_viewers(other, speaker)
            )
            checked += 1
    assert checked


def test_narrowest_viewers_is_the_meet_of_a_speakers_stamps_viewers() -> None:
    """§4:8."""
    score = Score.of(_POOL[0], _POOL[1], _POOL[2], _POOL[8])
    assert narrowest_viewers(score, OWNER) == _named(OWNER)
    assert narrowest_viewers(score, SEARCH) == _named(SEARCH, OWNER)


def test_privacy_of_a_union_is_the_meet_of_the_two_sides() -> None:
    """§4:9."""
    for one, other in itertools.product(_SCORES, repeat=2):
        assert privacy_of(scores_together(one, other)) == viewers_meet(
            privacy_of(one), privacy_of(other)
        )


def test_privacy_meets_every_stamp_a_trusted_entitys_included() -> None:
    """§4:9, ADR-0414 §3:3, §3:9."""
    score = Score.of(_POOL[1], _POOL[8])
    assert privacy_of(score) == _named(OWNER, SEARCH)
    assert privacy_of(Score.of(_POOL[1], _POOL[8], _POOL[0])) == _named(OWNER)
    assert privacy_of(Score.of(HUB_STAMP)) == Viewers.anyone()


def test_holders_of_a_union_is_the_union_of_the_two_sides() -> None:
    """§4:10."""
    for one, other in itertools.product(_SCORES, repeat=2):
        assert holders_of(scores_together(one, other)) == holders_of(one) | holders_of(other)
    assert holders_of(Score.of(*_POOL)) == {OWNER, UNKNOWN, HUB, SEARCH, OTHER}


def test_no_stamp_holds_confirmed_none_or_strong_and_each_names_its_speaker() -> None:
    """§4:2, §4:3: over every stamp of every score the functions above give."""
    scores = [
        *_SCORES,
        *(scores_together(one, other) for one, other in itertools.product(_SCORES, repeat=2)),
    ]
    for score in scores:
        for stamp in score.stamps:
            assert stamp.sureness in {None, Sureness.WEAK, Sureness.NORMAL}
            if stamp.speaker is not UNKNOWN:
                assert stamp.viewers.is_anyone or stamp.speaker in stamp.viewers.names


def test_the_hubs_stamp_is_a_valid_stamp() -> None:
    """§4:11: (``entity:hub``, anyone, ``normal``)."""
    assert (HUB_STAMP.speaker, HUB_STAMP.viewers, HUB_STAMP.sureness) == (
        HUB_ENTITY_ID,
        Viewers.anyone(),
        Sureness.NORMAL,
    )
    assert Stamp.model_validate(HUB_STAMP.model_dump()) == HUB_STAMP
    assert Stamp.model_validate_json(HUB_STAMP.model_dump_json()) == HUB_STAMP
    assert stamp_may_be_stored(HUB_STAMP)


def test_a_combined_cubs_parts_stamps_are_all_in_its_score() -> None:
    """§4:13: a combined CUB's score holds every stamp of each of its parts' scores."""
    for one, other in itertools.product(_SCORES, repeat=2):
        combined = scores_together(scores_together(one, other), Score.of(HUB_STAMP))
        for part in (one, other):
            assert set(part.stamps) <= set(combined.stamps)
        assert set(combined.stamps) - set(one.stamps) - set(other.stamps) <= {HUB_STAMP}


# --- §4:5, §4:9: a narrowing under the speakers a score holds (ruling A1) ---------------
#
# The coordinator's ruling A1 for the format step: a record narrowed to another's privacy
# takes a stamp under each speaker it already holds, at that speaker's lowest sureness,
# with those viewers (ADR-0414 §5:4, §5:5's shape). No speaker is added, so its derived
# say, level and home stay; its privacy is the meet wherever a valid score can hold it.

#: The viewers a stamp may carry: every one of :data:`_VIEWERS` that names no group.
_STAMP_VIEWERS: Final = tuple(one for one in _VIEWERS if not one.groups)


def _derived_home(score: Score) -> RecordHome | None:
    """The derived home, or ``None`` where two persons speak and none is derived (§9)."""
    try:
        return derived_home(score)
    except ValueError:
        return None


def _with(viewers: Viewers, *names: str) -> Viewers:
    return viewers if viewers.is_anyone else _named(*viewers.names, *names)


def test_speakers_under_gives_one_stamp_per_speaker_at_its_lowest_sureness() -> None:
    """Ruling A1, §4:3, §4:6: exactly the speakers the score names, each once, at its own
    lowest sureness (none for Unknown), with the viewers, the speaker added where named."""
    checked = 0
    for score, viewers in itertools.product(_SCORES, _STAMP_VIEWERS):
        under = speakers_under(score, viewers)
        assert holders_of(under) == holders_of(score)
        assert len(under.stamps) == len(holders_of(score))
        for stamp in under.stamps:
            assert stamp.sureness == lowest_sureness(score, stamp.speaker)
            expected = viewers if stamp.speaker is UNKNOWN else _with(viewers, stamp.speaker)
            assert stamp.viewers == expected
            checked += 1
    assert checked


def test_speakers_under_states_its_stamps_exactly() -> None:
    """Ruling A1: the owner's weak stamp is the lower; Unknown carries the viewers alone."""
    score = Score.of(_POOL[0], _POOL[1], _POOL[3], _POOL[8])

    assert speakers_under(score, _named(MAIL)) == Score.of(
        _stamp(OWNER, _named(MAIL, OWNER), Sureness.WEAK),
        _unknown(_named(MAIL)),
        _stamp(SEARCH, _named(MAIL, SEARCH), Sureness.NORMAL),
    )
    assert speakers_under(score, Viewers.anyone()) == Score.of(
        _stamp(OWNER, Viewers.anyone(), Sureness.WEAK),
        _unknown(Viewers.anyone()),
        _stamp(SEARCH, Viewers.anyone(), Sureness.NORMAL),
    )


def test_speakers_under_refuses_group_viewers_and_values_of_another_type() -> None:
    """§3:7: a stamp's viewers name no group; §3:6: viewers and a score are their types."""
    with pytest.raises(ValueError, match="name no group"):
        speakers_under(Score.of(_POOL[0]), _named(OWNER, FAMILY))
    with pytest.raises(TypeError, match="a score is expected"):
        speakers_under(_POOL[0], Viewers.anyone())  # type: ignore[arg-type]  # the refusal
    with pytest.raises(TypeError, match="viewers meet only viewers"):
        speakers_under(Score.of(_POOL[0]), OWNER)  # type: ignore[arg-type]  # the refusal


def test_narrowed_to_keeps_every_stamp_and_adds_no_speaker() -> None:
    """Ruling A1, §4:5, ADR-0414 §5:8: every stamp kept, no speaker added, no sureness
    lowered, so the derived say, level and home are as they were."""
    for score, viewers in itertools.product(_SCORES, _STAMP_VIEWERS):
        narrowed = narrowed_to(score, viewers)
        assert set(score.stamps) <= set(narrowed.stamps)
        assert narrowed == scores_together(score, speakers_under(score, viewers))
        assert holders_of(narrowed) == holders_of(score)
        for speaker in holders_of(score):
            assert lowest_sureness(narrowed, speaker) == lowest_sureness(score, speaker)
        assert (derived_say(narrowed), derived_level(narrowed)) == (
            derived_say(score),
            derived_level(score),
        )
        assert _derived_home(narrowed) == _derived_home(score)


def test_narrowed_to_gives_the_meet_where_two_speakers_or_unknown_hold_the_score() -> None:
    """Ruling A1, §4:9: with two speakers or more, or Unknown among them, the privacy is
    exactly the meet of the score's and the viewers."""
    checked = 0
    for score, viewers in itertools.product(_SCORES, _STAMP_VIEWERS):
        if len(holders_of(score)) < 2 and UNKNOWN not in holders_of(score):
            continue
        assert privacy_of(narrowed_to(score, viewers)) == viewers_meet(privacy_of(score), viewers)
        checked += 1
    assert checked


@pytest.mark.parametrize(
    ("score", "viewers", "privacy"),
    [
        pytest.param(
            Score.of(_POOL[2], _unknown(Viewers.anyone())),
            _named(OWNER),
            _named(OWNER),
            id="the-owner-and-unknown-to-the-owner",
        ),
        pytest.param(
            Score.of(_POOL[2], _unknown(Viewers.anyone())),
            Viewers.no_one(),
            Viewers.no_one(),
            id="the-owner-and-unknown-to-no-one",
        ),
        pytest.param(
            Score.of(_POOL[2], _unknown(Viewers.anyone())),
            _named(SEARCH),
            _named(SEARCH),
            id="the-owner-and-unknown-to-an-entity-alone",
        ),
        pytest.param(
            Score.of(_POOL[2], HUB_STAMP),
            _named(OWNER),
            _named(OWNER),
            id="the-owner-and-the-hub-to-the-owner",
        ),
        pytest.param(
            Score.of(_POOL[2], HUB_STAMP),
            Viewers.no_one(),
            Viewers.no_one(),
            id="the-owner-and-the-hub-to-no-one",
        ),
        pytest.param(
            Score.of(_unknown(_named(OWNER))),
            _named(SEARCH),
            Viewers.no_one(),
            id="unknown-alone-met",
        ),
        pytest.param(
            Score.of(_POOL[0], _POOL[8]),
            _named(SEARCH, MAIL),
            Viewers.no_one(),
            id="owner-only-and-an-entity-to-entities",
        ),
    ],
)
def test_narrowed_to_states_the_meet_exactly(
    score: Score, viewers: Viewers, privacy: Viewers
) -> None:
    """Ruling A1: the privacy as an explicit value, never the hub added beside it."""
    assert privacy_of(narrowed_to(score, viewers)) == privacy


def test_narrowed_to_a_hub_only_score_names_the_hub_beside_the_viewers() -> None:
    """Ruling A1, ADR-0417 §4's closing paragraph: the hub alone holds the score, so §4:3
    keeps ``entity:hub`` among any named viewers, and the privacy names nothing else."""
    hubs = Score.of(HUB_STAMP)

    assert privacy_of(narrowed_to(hubs, _named(OWNER))) == _named(HUB, OWNER)
    assert privacy_of(narrowed_to(hubs, Viewers.no_one())) == _named(HUB)
    assert privacy_of(narrowed_to(hubs, _named(SEARCH, MAIL))) == _named(HUB, SEARCH, MAIL)
    assert privacy_of(narrowed_to(hubs, Viewers.anyone())) == Viewers.anyone()
    narrower = Score.of(_stamp(HUB, _named(HUB, OWNER), Sureness.NORMAL))
    assert privacy_of(narrowed_to(narrower, _named(SEARCH))) == _named(HUB)


def test_narrowed_to_a_single_named_speaker_keeps_that_speaker_among_its_viewers() -> None:
    """Ruling A1, §4:3: where one speaker alone that is not Unknown holds the score, the
    privacy is the meet with the viewers and that speaker, whoever it is: a person's alone
    narrowed to viewers lacking that person keeps the person (a valid score whose only
    speaker is that person can hold no privacy without them)."""
    for score, viewers in itertools.product(_SCORES, _STAMP_VIEWERS):
        holders = holders_of(score)
        if len(holders) != 1 or UNKNOWN in holders:
            continue
        (speaker,) = holders
        assert isinstance(speaker, str)
        assert privacy_of(narrowed_to(score, viewers)) == viewers_meet(
            privacy_of(score), _with(viewers, speaker)
        )
    owners = Score.of(_POOL[2])
    assert privacy_of(narrowed_to(owners, _named(OTHER))) == _named(OTHER, OWNER)
    assert privacy_of(narrowed_to(owners, Viewers.no_one())) == _named(OWNER)
    assert privacy_of(narrowed_to(owners, _named(OWNER, SEARCH))) == _named(OWNER, SEARCH)


# --- ADR-0436 §2: a narrowing outside ADR-0433 §2's later writes is exact ---------
#
# ADR-0436 §2: a reply, an acceptance's change and part, a
# replacing task, a fold's narrowing and a split's new story take ``narrowed_to``'s result
# and, where its privacy is not the meet, one stamp of the hub at the handed viewers.


def _hubs_at(viewers: Viewers) -> Stamp:
    """The hub's stamp ADR-0436 §2:2 adds for ``viewers``: ``entity:hub`` added where named."""
    return _stamp(HUB, _with(viewers, HUB), Sureness.NORMAL)


def test_narrowed_to_the_meet_keeps_every_stamp_adds_no_voice_and_gives_the_meet() -> None:
    """ADR-0436 §2: every stamp of ``narrowed_to``'s result kept, the derived say, level and home
    unchanged, and the privacy exactly the meet, save that it names ``entity:hub`` where
    the hub is the score's only speaker (ADR-0417 §4's closing paragraph)."""
    added = 0
    for score, viewers in itertools.product(_SCORES, _STAMP_VIEWERS):
        narrowed = narrowed_to_the_meet(score, viewers)
        assert set(narrowed_to(score, viewers).stamps) <= set(narrowed.stamps)
        assert holders_of(narrowed) - {HUB} == holders_of(score) - {HUB}
        assert (derived_say(narrowed), derived_level(narrowed)) == (
            derived_say(score),
            derived_level(score),
        )
        assert _derived_home(narrowed) == _derived_home(score)
        if holders_of(score) == {HUB}:
            assert privacy_of(narrowed) == viewers_meet(privacy_of(score), _with(viewers, HUB))
        else:
            assert privacy_of(narrowed) == viewers_meet(privacy_of(score), viewers)
        added += narrowed != narrowed_to(score, viewers)
    assert added


@pytest.mark.parametrize(
    ("score", "viewers", "privacy", "hubs_added"),
    [
        pytest.param(
            Score.of(_POOL[2]),
            Viewers.no_one(),
            Viewers.no_one(),
            True,
            id="a-sole-person-to-no-one",
        ),
        pytest.param(
            Score.of(_POOL[2]),
            _named(OTHER),
            _named(OTHER),
            True,
            id="a-sole-person-outside-the-viewers",
        ),
        pytest.param(
            Score.of(_POOL[2]),
            _named(OWNER),
            _named(OWNER),
            False,
            id="a-sole-person-inside-the-viewers",
        ),
        pytest.param(
            Score.of(_stamp(SEARCH, Viewers.anyone(), Sureness.NORMAL)),
            _named(OWNER),
            _named(OWNER),
            True,
            id="a-sole-entity-other-than-the-hub",
        ),
        pytest.param(
            Score.of(HUB_STAMP),
            _named(OWNER),
            _named(HUB, OWNER),
            False,
            id="the-hub-alone",
        ),
        pytest.param(
            Score.of(HUB_STAMP),
            Viewers.no_one(),
            _named(HUB),
            False,
            id="the-hub-alone-to-no-one",
        ),
        pytest.param(
            Score.of(_POOL[2], _POOL[9]),
            _named(SEARCH),
            Viewers.no_one(),
            False,
            id="two-speakers",
        ),
        pytest.param(
            Score.of(_unknown(Viewers.anyone())),
            _named(OWNER),
            _named(OWNER),
            False,
            id="unknown",
        ),
        pytest.param(
            Score.of(_POOL[0]),
            Viewers.anyone(),
            _named(OWNER),
            False,
            id="anyone",
        ),
    ],
)
def test_narrowed_to_the_meet_states_the_privacy_and_the_hubs_stamp(
    score: Score, viewers: Viewers, privacy: Viewers, hubs_added: bool
) -> None:
    """ADR-0436 §2, case by case: a sole person outside the viewers, a sole entity other than the
    hub, the hub alone, two speakers, Unknown and anyone. The hub's stamp (``entity:hub``,
    the viewers with ``entity:hub`` added where named, ``normal``) is added exactly where
    ``narrowed_to`` alone does not reach the meet; no Unknown stamp is ever added."""
    narrowed = narrowed_to_the_meet(score, viewers)

    assert privacy_of(narrowed) == privacy
    if hubs_added:
        assert narrowed == scores_together(narrowed_to(score, viewers), Score.of(_hubs_at(viewers)))
    else:
        assert narrowed == narrowed_to(score, viewers)
    assert holders_of(narrowed) - holders_of(score) <= {HUB}


def test_narrowed_to_the_meet_refuses_as_narrowed_to_does() -> None:
    """§3:7, §3:6: a group among the viewers, or a value of another type, is refused."""
    with pytest.raises(ValueError, match="name no group"):
        narrowed_to_the_meet(Score.of(_POOL[0]), _named(OWNER, FAMILY))
    with pytest.raises(TypeError, match="viewers meet only viewers"):
        narrowed_to_the_meet(Score.of(_POOL[0]), OWNER)  # type: ignore[arg-type]  # the refusal


class _Held(BaseModel):
    """A record holding a score, for :func:`score_taken_in`."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    text: str
    score: Score


class _Unscored(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    text: str


def test_score_taken_in_adds_to_the_stored_score_and_drops_no_stamp() -> None:
    """Ruling A4, §4:5, ADR-0414 §5:8: the record's score taken together with what the
    write contributes; every stored stamp kept; the rest of the record as it was."""
    for stored, contribution in itertools.product(_SCORES, repeat=2):
        record = _Held(text="kept", score=stored)
        taken = score_taken_in(record, contribution)
        assert taken.score == scores_together(stored, contribution)
        assert set(stored.stamps) <= set(taken.score.stamps)
        assert taken.text == "kept"
        assert record.score == stored


def test_score_taken_in_keeps_a_hub_only_stamp_beside_a_public_owners() -> None:
    """Ruling A4: a public owner's stamp and a hub-only one keep the hub-only privacy when
    a public owner's score is taken in; a rebuild from the derived values would not."""
    hub_only = _stamp(HUB, _named(HUB), Sureness.NORMAL)
    record = _Held(text="a memory", score=Score.of(_POOL[2], hub_only))

    taken = score_taken_in(record, Score.of(_POOL[2]))

    assert taken.score == Score.of(_POOL[2], hub_only)
    assert privacy_of(taken.score) == _named(HUB)


def test_score_taken_in_refuses_a_record_without_a_score_or_a_stamp_for_a_score() -> None:
    """Ruling A4: it takes a record that holds a score, and a score."""
    held = _Held(text="t", score=Score.of(HUB_STAMP))
    with pytest.raises(TypeError, match="a record holding a score is expected"):
        score_taken_in(_Unscored(text="none"), Score.of(HUB_STAMP))
    with pytest.raises(TypeError, match="a score is expected"):
        score_taken_in(held, HUB_STAMP)  # type: ignore[arg-type]  # the refusal under test


# --- §11: the worked examples -----------------------------------------------------------
#
# ``cp`` is the common providers' members when the stamp was fixed: none until the owner
# rules them (§5:4, §3:7), and one entity to show that a member changes no derived value.

_COMMON_PROVIDERS: Final = [pytest.param((), id="cp-none"), pytest.param((SEARCH,), id="cp-one")]


def _owners_message(cp: tuple[str, ...]) -> Stamp:
    return _stamp(OWNER, _named(OWNER, *cp), Sureness.NORMAL)


_PAGE: Final = _unknown(Viewers.anyone())


@pytest.mark.parametrize("cp", _COMMON_PROVIDERS)
def test_example_a_message_from_the_owner_at_normal_in_the_owners_chat(
    cp: tuple[str, ...],
) -> None:
    """§11, first example."""
    score = Score.of(_owners_message(cp))

    assert score.stamps == (_owners_message(cp),)
    assert holders_of(score) == {OWNER}
    assert privacy_of(score) == _named(OWNER, *cp)
    assert derived_say(score) == Say.owner()
    assert derived_level(score) is Sureness.NORMAL
    assert derived_reach(score) == PeopleSet.owner()
    assert derived_placement(score) == Placement(
        reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED
    )
    assert derived_home(score) == RecordHome.owners()


def test_example_a_web_pages_text_read_in_an_activation() -> None:
    """§11, second example: the page is (Unknown, anyone); a general tool's description is
    the hub's (hub, anyone, ``normal``)."""
    page = Score.of(_PAGE)
    tool = Score.of(_stamp(HUB, Viewers.anyone(), Sureness.NORMAL))

    assert page.stamps == (_stamp(UNKNOWN, Viewers.anyone()),)
    assert tool.stamps == (HUB_STAMP,)
    assert (derived_say(page), derived_level(page)) == (Say.a_stranger(), Sureness.NONE)
    assert (derived_placement(page), derived_home(page)) == (Placement(), RecordHome.shared())
    assert (derived_say(tool), derived_level(tool)) == (ADDS_NO_ONE, LOWERS_NOTHING)
    assert (derived_placement(tool), derived_home(tool)) == (Placement(), RecordHome.shared())


@pytest.mark.parametrize("cp", _COMMON_PROVIDERS)
def test_example_a_note_written_from_both(cp: tuple[str, ...]) -> None:
    """§11, third example: the activation's whole score."""
    shown = (Score.of(_owners_message(cp)), Score.of(_PAGE), Score.of(HUB_STAMP))
    note = scores_together(scores_together(shown[0], shown[1]), shown[2])

    assert note == Score.of(_owners_message(cp), _PAGE, HUB_STAMP)
    assert holders_of(note) == {OWNER, UNKNOWN, HUB}
    assert privacy_of(note) == _named(OWNER, *cp)
    assert derived_say(note) == Say.owner_with_a_stranger()
    assert derived_level(note) is Sureness.NORMAL
    assert derived_reach(note) == PeopleSet.owner()
    assert derived_home(note) == RecordHome.owners()


@pytest.mark.parametrize("cp", _COMMON_PROVIDERS)
def test_example_an_episode_with_two_cubs(cp: tuple[str, ...]) -> None:
    """§11, fourth example: two parts, each its own score; the episode holds both and the
    hub's stamp, and the parts keep which stamp came from which."""
    message, page = Score.of(_owners_message(cp)), Score.of(_PAGE)
    episode = scores_together(scores_together(message, page), Score.of(HUB_STAMP))

    assert episode == Score.of(_owners_message(cp), _PAGE, HUB_STAMP)
    assert message.stamps == (_owners_message(cp),)
    assert page.stamps == (_PAGE,)
    for part in (message, page):
        assert set(part.stamps) <= set(episode.stamps)


@pytest.mark.parametrize("cp", _COMMON_PROVIDERS)
def test_example_a_task_with_stored_requesters(cp: tuple[str, ...]) -> None:
    """§11, fifth example: the instruction's score is the setting activation's.

    The requesters value is not this lane's (ADR-0417 §14 items 2 to 4), so only the
    instruction's scores are checked here.
    """
    instruction = scores_together(Score.of(_owners_message(cp)), Score.of(HUB_STAMP))
    after_the_page = scores_together(instruction, Score.of(_PAGE))

    assert instruction == Score.of(_owners_message(cp), HUB_STAMP)
    assert holders_of(instruction) == {OWNER, HUB}
    assert after_the_page == Score.of(_owners_message(cp), HUB_STAMP, _PAGE)
    assert holders_of(after_the_page) == {OWNER, HUB, UNKNOWN}
    assert (derived_say(instruction), derived_level(instruction)) == (
        Say.owner(),
        Sureness.NORMAL,
    )
    assert (derived_say(after_the_page), derived_level(after_the_page)) == (
        Say.owner_with_a_stranger(),
        Sureness.NORMAL,
    )


# --- §9: the derivations ----------------------------------------------------------------


def _text_of(stamp: Stamp) -> tuple[SayField, LevelField]:
    """One stamp as the built fold reads a text: a person's say at its level; a stranger
    at none for Unknown; a stranger at its sureness for an entity other than the hub; and
    adds no one, lowering nothing, for the hub."""
    if stamp.speaker is UNKNOWN:
        return Say.a_stranger(), Sureness.NONE
    assert isinstance(stamp.speaker, str)
    assert stamp.sureness is not None
    if stamp.speaker == HUB:
        return ADDS_NO_ONE, LOWERS_NOTHING
    if identity_kind(stamp.speaker) is IdentityKind.ENTITY:
        return Say.a_stranger(), stamp.sureness
    return Say(people=(stamp.speaker,)), stamp.sureness


def test_the_derived_say_and_level_are_said_taken_togethers_reading_of_the_stamps() -> None:
    """§9, the derivations: "This is ``said_taken_together``'s reading of the same texts"."""
    scores = [
        *_SCORES,
        *(scores_together(one, other) for one, other in itertools.product(_SCORES, repeat=2)),
        Score.of(HUB_STAMP),
        Score.of(HUB_STAMP, _POOL[8]),
        Score.of(_POOL[1], _POOL[8]),
    ]
    for score in scores:
        texts = [_text_of(one) for one in score.stamps]
        assert (derived_say(score), derived_level(score)) == said_taken_together(texts)


def test_an_entity_other_than_the_hub_speaks_as_a_stranger_and_is_left_out_of_a_reach() -> None:
    """§9: it lowers and never raises what a built check allows, and narrows a reach."""
    alone = Score.of(_POOL[8])
    with_the_owner = Score.of(_POOL[0], _POOL[8])

    assert (derived_say(alone), derived_level(alone)) == (Say.a_stranger(), Sureness.NONE)
    assert derived_reach(alone) == PeopleSet.owner()
    assert derived_say(with_the_owner) == Say.owner_with_a_stranger()
    assert derived_level(with_the_owner) is Sureness.NORMAL
    assert derived_reach(Score.of(_POOL[1])) == PeopleSet.owner()


def test_the_level_is_the_lowest_of_the_persons_stamps() -> None:
    """§9: the hub's and an entity's surenesses are not a person's."""
    score = Score.of(_POOL[1], _POOL[0], HUB_STAMP, _POOL[8])
    assert derived_level(score) is Sureness.WEAK
    assert derived_level(Score.of(_POOL[0], _stamp(SEARCH, Viewers.anyone(), Sureness.WEAK))) is (
        Sureness.NORMAL
    )


def test_the_hub_alone_adds_no_one_and_lowers_nothing() -> None:
    """§9."""
    score = Score.of(HUB_STAMP, _POOL[7])
    assert (derived_say(score), derived_level(score)) == (ADDS_NO_ONE, LOWERS_NOTHING)
    assert derived_placement(score) == Placement(
        reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED
    )
    assert derived_home(score) == RecordHome.shared()


def test_a_placement_is_derived_with_no_setter_where_anyone_and_derived_where_narrower() -> None:
    """§9: no setter and no instant where anyone; ``DERIVED`` where narrower."""
    assert derived_placement(Score.of(_PAGE)) == Placement()
    assert derived_placement(Score.of(_unknown(Viewers.no_one()))) == Placement(
        reach=PeopleSet.no_one(), set_by=PlacementSetter.DERIVED
    )
    narrowed = derived_placement(Score.of(_POOL[0]))
    assert (narrowed.set_by, narrowed.set_at) == (PlacementSetter.DERIVED, None)


def test_the_home_is_the_owners_where_the_owner_holds_a_stamp_and_shared_otherwise() -> None:
    """§9."""
    assert derived_home(Score.of(_POOL[0], _PAGE)) == RecordHome.owners()
    assert derived_home(Score.of(_PAGE, HUB_STAMP, _POOL[8])) == RecordHome.shared()
    assert derived_home(Score.of(_POOL[9])) == RecordHome.shared()


def test_no_home_is_derived_where_two_persons_speak() -> None:
    """§9: "a home is single-valued, so such a record has no home to derive"."""
    with pytest.raises(ValueError, match="no home to derive"):
        derived_home(Score.of(_POOL[0], _POOL[9]))
    assert derived_say(Score.of(_POOL[0], _POOL[9])) == Say(people=(OTHER, OWNER))


@pytest.mark.parametrize(
    "derive", [derived_say, derived_level, derived_reach, derived_placement, derived_home]
)
def test_a_derivation_takes_a_score_alone(derive: object) -> None:
    """§9."""
    assert callable(derive)
    with pytest.raises(TypeError, match="a score is expected"):
        derive(HUB_STAMP)


def test_every_derived_value_of_one_person_is_one_the_built_refusals_admit() -> None:
    """§10's note: each derived value names only the owner, a stranger, anyone or no one,
    so the built refusals of §10:3 admit all of them."""
    scores = [
        *(one for one in _SCORES if OTHER not in holders_of(one)),
        *(
            scores_together(one, other)
            for one, other in itertools.product(_SCORES, repeat=2)
            if OTHER not in holders_of(one) | holders_of(other)
        ),
    ]
    for score in scores:
        say = derived_say(score)
        assert say is ADDS_NO_ONE or say_may_be_written(say)
        assert people_set_may_be_written(derived_reach(score))
        assert home_may_be_written(derived_home(score))


# --- §9: the conversion, and the round trip ---------------------------------------------

_OWNERS: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)
_NO_ONES: Final = Placement(reach=PeopleSet.no_one(), set_by=PlacementSetter.DERIVED)


def _round_trip(say: SayField, level: LevelField, placement: Placement) -> tuple[object, ...]:
    score = converted_score(say, level, placement)
    return derived_say(score), derived_level(score), derived_placement(score)


@pytest.mark.parametrize(
    ("say", "level", "placement"),
    [
        (Say.owner(), Sureness.NORMAL, Placement()),
        (Say.owner(), Sureness.WEAK, _OWNERS),
        (Say.owner_with_a_stranger(), Sureness.NORMAL, Placement()),
        (Say.owner_with_a_stranger(), Sureness.WEAK, _OWNERS),
        (Say.owner_with_a_stranger(), Sureness.NORMAL, _NO_ONES),
        (Say.a_stranger(), Sureness.NONE, Placement()),
        (Say.a_stranger(), Sureness.NONE, _OWNERS),
        (Say.a_stranger(), Sureness.NONE, _NO_ONES),
        (ADDS_NO_ONE, LOWERS_NOTHING, Placement()),
        (ADDS_NO_ONE, LOWERS_NOTHING, _OWNERS),
        (ADDS_NO_ONE, LOWERS_NOTHING, _NO_ONES),
    ],
)
def test_the_built_values_the_conversion_carries_come_back_unchanged(
    say: SayField, level: LevelField, placement: Placement
) -> None:
    """§9: the derivations of the conversion give back the built say, level and placement."""
    assert _round_trip(say, level, placement) == (say, level, placement)


def test_the_conversion_gives_the_stamps_section_9_states() -> None:
    """§9, the conversion."""
    assert converted_score(Say.owner(), Sureness.STRONG, Placement()) == Score.of(
        _stamp(OWNER, Viewers.anyone(), Sureness.NORMAL)
    )
    assert converted_score(Say.owner_with_a_stranger(), Sureness.WEAK, _NO_ONES) == Score.of(
        _stamp(OWNER, _named(OWNER), Sureness.WEAK), _unknown(Viewers.no_one())
    )
    assert converted_score(Say.owner(), Sureness.NONE, _OWNERS) == Score.of(_unknown(_named(OWNER)))
    assert converted_score(ADDS_NO_ONE, LOWERS_NOTHING, Placement()) == Score.of(HUB_STAMP)
    assert converted_score(ADDS_NO_ONE, Sureness.WEAK, _OWNERS) == Score.of(
        _stamp(HUB, _named(HUB, OWNER), Sureness.NORMAL)
    )
    assert converted_score(Say.owner(), LOWERS_NOTHING, _OWNERS) == Score.of(
        _stamp(OWNER, _named(OWNER), Sureness.NORMAL)
    )


@pytest.mark.parametrize(
    ("built", "back"),
    [
        pytest.param(
            (Say.owner(), Sureness.STRONG, Placement()),
            (Say.owner(), Sureness.NORMAL, Placement()),
            id="strong-comes-back-normal",
        ),
        pytest.param(
            (Say.owner(), Sureness.NONE, Placement()),
            (Say.a_stranger(), Sureness.NONE, Placement()),
            id="a-person-at-none-comes-back-a-stranger",
        ),
        pytest.param(
            (Say.owner(), Sureness.NORMAL, _NO_ONES),
            (Say.owner(), Sureness.NORMAL, _OWNERS),
            id="a-persons-reach-of-no-one-comes-back-that-person",
        ),
        pytest.param(
            (ADDS_NO_ONE, Sureness.WEAK, Placement()),
            (ADDS_NO_ONE, LOWERS_NOTHING, Placement()),
            id="adds-no-one-at-a-level-comes-back-lowering-nothing",
        ),
        pytest.param(
            (
                Say.owner(),
                Sureness.NORMAL,
                Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.OWNER_ACT, set_at=_AT),
            ),
            (Say.owner(), Sureness.NORMAL, _OWNERS),
            id="an-owners-act-comes-back-derived-with-no-instant",
        ),
        pytest.param(
            (
                Say.owner(),
                Sureness.NORMAL,
                Placement(reach=PeopleSet.anyone(), set_by=PlacementSetter.OWNER_ACT, set_at=_AT),
            ),
            (Say.owner(), Sureness.NORMAL, Placement()),
            id="an-owners-act-to-anyone-comes-back-with-no-setter",
        ),
        pytest.param(
            (
                Say.owner(),
                Sureness.NORMAL,
                Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.PROPOSED, set_at=_AT),
            ),
            (Say.owner(), Sureness.NORMAL, _OWNERS),
            id="a-proposal-comes-back-derived-with-no-instant",
        ),
        pytest.param(
            (
                Say.owner(),
                Sureness.NORMAL,
                Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_AT),
            ),
            (Say.owner(), Sureness.NORMAL, _OWNERS),
            id="a-derived-placements-instant-does-not-come-back",
        ),
        pytest.param(
            (Say.owner(), LOWERS_NOTHING, Placement()),
            (Say.owner(), Sureness.NORMAL, Placement()),
            id="a-person-lowering-nothing-comes-back-normal",
        ),
        pytest.param(
            (Say.a_stranger(), Sureness.WEAK, Placement()),
            (Say.a_stranger(), Sureness.NONE, Placement()),
            id="a-stranger-alone-at-a-level-comes-back-at-none",
        ),
    ],
)
def test_the_built_values_section_9_names_do_not_come_back_unchanged(
    built: tuple[SayField, LevelField, Placement], back: tuple[object, ...]
) -> None:
    """§9, "Where it is total, and where not": the values that do not come back unchanged."""
    assert _round_trip(*built) == back
    assert _round_trip(*built) != built


@pytest.mark.parametrize(
    ("say", "home"),
    [
        (Say.owner(), RecordHome.owners()),
        (Say.owner_with_a_stranger(), RecordHome.owners()),
        (Say.a_stranger(), RecordHome.shared()),
        (ADDS_NO_ONE, RecordHome.shared()),
    ],
)
def test_the_home_is_not_converted_and_comes_back_from_the_speakers(
    say: SayField, home: RecordHome
) -> None:
    """§9: a record whose speakers do not include the owner comes back the shared things,
    whatever home it had."""
    level: LevelField = LOWERS_NOTHING if say is ADDS_NO_ONE else Sureness.NORMAL
    assert derived_home(converted_score(say, level, Placement())) == home


def test_the_conversion_refuses_what_no_built_field_holds_or_no_stamp_can() -> None:
    """§2:2, §3:1, §3:7."""
    with pytest.raises(ValueError, match="confirmed"):
        converted_score(Say.owner(), Sureness.CONFIRMED, Placement())
    with pytest.raises(ValueError, match="confirmed"):
        converted_score(ADDS_NO_ONE, Sureness.CONFIRMED, Placement())
    family = Placement(reach=PeopleSet.named(groups=(FAMILY,)), set_by=PlacementSetter.DERIVED)
    with pytest.raises(ValueError, match="only its members"):
        converted_score(Say.owner(), Sureness.NORMAL, family)
    hub_reach = Placement(reach=PeopleSet.named(people=(HUB,)), set_by=PlacementSetter.DERIVED)
    with pytest.raises(ValueError, match="persons' identifiers alone"):
        converted_score(Say.owner(), Sureness.NORMAL, hub_reach)
    with pytest.raises(ValueError, match="persons' identifiers alone"):
        converted_score(Say(people=(SEARCH,)), Sureness.NORMAL, Placement())
    with pytest.raises(TypeError, match="a say field holds"):
        converted_score(PeopleSet.owner(), Sureness.NORMAL, Placement())  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="a level field holds"):
        converted_score(Say.owner(), "normal", Placement())  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="a placement is expected"):
        converted_score(Say.owner(), Sureness.NORMAL, PeopleSet.owner())  # type: ignore[arg-type]


def test_a_second_persons_say_converts_to_their_own_stamp() -> None:
    """§9: for each person the say names, a stamp of that person."""
    score = converted_score(Say(people=(OWNER, OTHER)), Sureness.WEAK, _OWNERS)
    assert score == Score.of(
        _stamp(OWNER, _named(OWNER), Sureness.WEAK),
        _stamp(OTHER, _named(OWNER, OTHER), Sureness.WEAK),
    )


# --- §10: stamp_may_be_stored -----------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        *_POOL[:9],
        Viewers.anyone(),
        Viewers.no_one(),
        _named(OWNER),
        _named(OWNER, SEARCH, HUB),
        _named(FAMILY),
        _named(OWNER, FAMILY, MAIL),
    ],
    ids=repr,
)
def test_a_stamp_or_viewers_naming_no_person_but_the_owner_may_be_stored(
    value: Stamp | Viewers,
) -> None:
    """§10:1: any entity, anyone, and any group in viewers that are not a stamp's."""
    assert stamp_may_be_stored(value)


@pytest.mark.parametrize(
    "value",
    [
        _POOL[9],
        _stamp(OTHER, Viewers.anyone(), Sureness.NORMAL),
    ],
    ids=repr,
)
def test_a_stamp_another_person_speaks_is_refused(value: Stamp | Viewers) -> None:
    """ADR-0429 §5:1: a speaker other than the owner, until a later decision gives a voice."""
    assert not stamp_may_be_stored(value)


@pytest.mark.parametrize(
    "value",
    [
        _unknown(_named(OTHER)),
        _stamp(SEARCH, _named(SEARCH, OTHER), Sureness.NORMAL),
        _named(OTHER),
        _named(OWNER, OTHER, FAMILY),
    ],
    ids=repr,
)
def test_viewers_naming_another_person_may_be_stored(value: Stamp | Viewers) -> None:
    """ADR-0429 §5:1: from PN, viewers name any person, a stamp's among them."""
    assert stamp_may_be_stored(value)


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(
            Stamp.model_construct(
                speaker=OWNER, viewers=Viewers.anyone(), sureness=Sureness.STRONG
            ),
            id="stamp-at-strong",
        ),
        pytest.param(
            Stamp.model_construct(speaker=OWNER, viewers=_named(OWNER, FAMILY), sureness=None),
            id="stamp-naming-a-group-and-no-sureness",
        ),
        pytest.param(
            Stamp.model_construct(speaker=FAMILY, viewers=Viewers.anyone()), id="group-speaker"
        ),
        pytest.param(
            Stamp.model_construct(speaker="unknown", viewers=Viewers.anyone(), sureness=None),
            id="unknown-as-text",
        ),
        pytest.param(
            Stamp.model_construct(
                speaker=OWNER, viewers=PeopleSet.anyone(), sureness=Sureness.NORMAL
            ),
            id="a-people-set-as-viewers",
        ),
        pytest.param(Viewers.model_construct(kind="anyone", names=()), id="viewers-kind-as-text"),
        pytest.param(
            Viewers.model_construct(kind=ViewersKind.NAMED, names=[OWNER]),
            id="viewers-names-as-a-list",
        ),
        pytest.param(
            Viewers.model_construct(kind=ViewersKind.NAMED, names=(OWNER, ANYONE_GROUP_ID)),
            id="viewers-naming-anyone",
        ),
        pytest.param(
            Viewers.model_construct(kind=ViewersKind.NAMED, names=(SEARCH, OWNER, SEARCH)),
            id="viewers-out-of-order",
        ),
        pytest.param(PeopleSet.owner(), id="a-people-set"),
        pytest.param(OWNER, id="a-speaker"),
        pytest.param(Score.of(HUB_STAMP), id="a-score"),
    ],
)
def test_a_value_built_round_validation_or_of_another_type_is_refused(value: object) -> None:
    """§10:1: judged by its stored fields alone."""
    assert not stamp_may_be_stored(value)  # type: ignore[arg-type]  # the refusal under test


def test_the_built_refusals_stand_beside_it() -> None:
    """§10:3: they stay and judge the built values."""
    assert people_set_may_be_written(PeopleSet.owner())
    assert not people_set_may_be_written(PeopleSet.named(groups=(FAMILY,)))
    assert say_may_be_written(Say.owner_with_a_stranger())
    assert not say_may_be_written(Say(people=(OTHER,)))
    assert home_may_be_written(RecordHome.shared())
    assert not home_may_be_written(RecordHome.person(OTHER))
