"""ADR-0393 §4 and §5 at the type: the score as a people set, the labels, the floor, the mark.

The meet on :class:`Placement` over people sets (§4:1, §4:5), the score required on the
records the memory store holds and a minted record's own default (§4:2, the coordinator's
ruling on the minted record), the narrowing's one word, an input's labels and its floor
(§5:2), the work's floor and mark on the processing record (§5:3), the extension rule that
never widens either (§5:5), and the one place every set a stored record carries is read
from for :func:`people_set_may_be_written` (§2:3).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from ai_assistant.core.episode_encoding import episode_extends
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelContext,
    ChannelIdentity,
    EpisodeProcessingRecord,
    EpisodicMemory,
    JoinedInput,
    Memory,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProposedNarrowing,
    Provenance,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    Say,
    SemanticMemory,
    labels_floor,
    people_set_may_be_written,
    record_people_sets,
    said_score,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import OWNERS_SAY

_AT = datetime(2026, 11, 29, 9, 0, tzinfo=UTC)
_LATER = _AT + timedelta(hours=1)

_ANYONE = PeopleSet.anyone()
_OWNER = PeopleSet.owner()
_NO_ONE = PeopleSet.no_one()
_ADA = PeopleSet.named(people=("person:ada",))
_BOTH = PeopleSet.named(people=("person:ada", "person:owner"))
_CHANNEL = ChannelIdentity(channel_type="conversation", instance_id="chat-1")


def _derived(reach: PeopleSet, at: datetime | None = _AT) -> Placement:
    return Placement(reach=reach, set_by=PlacementSetter.DERIVED, set_at=at)


# --- §4:1: the score's reach is a people set -----------------------------------------


def test_the_default_placement_is_anyone_with_no_setter() -> None:
    assert Placement() == Placement(reach=_ANYONE)
    assert Placement().reach.is_anyone
    assert Placement().set_by is None


@pytest.mark.parametrize("reach", [_OWNER, _NO_ONE, _ADA, _BOTH], ids=str)
def test_every_named_set_takes_each_setter_the_table_allows(reach: PeopleSet) -> None:
    """A named set, any set but anyone, is what ``OWNER`` was: each narrowing setter."""
    for setter in PlacementSetter:
        assert Placement(reach=reach, set_by=setter, set_at=_AT).reach == reach


def test_a_named_set_with_no_setter_is_refused() -> None:
    with pytest.raises(ValidationError, match="named reach carries no setter"):
        Placement(reach=_NO_ONE)


def test_a_score_round_trips_as_its_people_set() -> None:
    score = _derived(_OWNER)
    dumped = score.model_dump(mode="json")
    assert dumped["reach"] == {"kind": "named", "people": ["person:owner"], "groups": []}
    assert Placement.model_validate_json(score.model_dump_json()) == score


def test_a_reach_spelled_as_an_old_word_is_refused() -> None:
    """``core`` carries no decoder of the retired words: a store translates at its edge."""
    for word in ("anyone", "owner"):
        with pytest.raises(ValidationError):
            Placement.model_validate({"reach": word, "set_by": None, "set_at": None})


# --- §4:5: the meet -------------------------------------------------------------------


def test_the_meet_of_anyone_and_a_named_set_is_the_named_set() -> None:
    met = Placement.narrowest_of([Placement(), _derived(_OWNER)])
    assert met == _derived(_OWNER)


def test_the_meet_names_only_who_both_name() -> None:
    proposed = Placement(reach=_BOTH, set_by=PlacementSetter.PROPOSED, set_at=_LATER)
    met = Placement.narrowest_of([proposed, _derived(_OWNER)])
    assert met.reach == _OWNER
    assert met.set_by is PlacementSetter.DERIVED


def test_two_named_sets_naming_no_one_in_common_meet_in_no_one() -> None:
    """A meet no side carries takes its setter from the sides that narrowed it."""
    met = Placement.narrowest_of(
        [
            Placement(reach=_ADA, set_by=PlacementSetter.OWNER_ACT, set_at=_AT),
            Placement(reach=_OWNER, set_by=PlacementSetter.PROPOSED, set_at=_LATER),
        ]
    )
    assert met.reach == _NO_ONE
    assert met.set_by is PlacementSetter.OWNER_ACT
    assert met.set_at == _AT


def test_the_meet_is_never_wider_than_either_side() -> None:
    sides = [Placement(), _derived(_OWNER), _derived(_BOTH), _derived(_NO_ONE)]
    for one in sides:
        for other in sides:
            met = one.folded_with(other).reach
            for side in (one.reach, other.reach):
                assert side.is_anyone or set(met.people) <= set(side.people)
            assert met.is_anyone == (one.reach.is_anyone and other.reach.is_anyone)


def test_the_fold_still_discards_a_proposal_against_an_act() -> None:
    act = Placement(reach=_ANYONE, set_by=PlacementSetter.OWNER_ACT, set_at=_AT)
    proposed = Placement(reach=_OWNER, set_by=PlacementSetter.PROPOSED, set_at=_LATER)
    assert act.folded_with(proposed) == act
    assert proposed.folded_with(act) == act


# --- §4:2: the score is required on the records the store holds ----------------------


def _episode(**fields: Any) -> dict[str, Any]:
    return {
        "id": "e1",
        "home": RecordHome.owners(),
        "content": "The user asked about the flights.",
        "occurred_at": _AT,
        "provenance": Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
        "say": Say.owner(),
        "level": LOWERS_NOTHING,
        **fields,
    }


def test_an_episode_without_a_score_is_refused() -> None:
    with pytest.raises(ValidationError, match="placement"):
        EpisodicMemory.model_validate(_episode())
    # From ADR-0417's format step the placement is derived from the stored score, and its
    # instant does not come back through the conversion (§9's note).
    assert EpisodicMemory.model_validate(_episode(placement=_derived(_OWNER))).placement == (
        _derived(_OWNER, None)
    )


def test_a_memory_without_a_score_is_refused() -> None:
    held = memory("m1", "The user's sister is called Ada.").model_dump()
    # From ADR-0417's format step the record stores its score in place of its placement.
    del held["score"]
    with pytest.raises(ValidationError, match="score"):
        Memory.model_validate(held)


def test_the_envelope_holds_no_default_for_the_score() -> None:
    for model in (EpisodicMemory, Memory):
        assert model.model_fields["score"].is_required()


def test_a_minted_record_keeps_its_own_default_of_anyone() -> None:
    """The coordinator's ruling: a minted record, never stored and homeless, is anyone."""
    assert not SemanticMemory.model_fields["placement"].is_required()
    assert SemanticMemory.model_fields["placement"].get_default(call_default_factory=True) == (
        Placement()
    )


# --- the narrowing's one word -------------------------------------------------------


def test_a_proposed_narrowing_is_the_one_word_owner() -> None:
    narrowing = ProposedNarrowing(reach="owner", note="Between us.")
    assert narrowing.model_dump(mode="json") == {"reach": "owner", "note": "Between us."}
    with pytest.raises(ValidationError):
        ProposedNarrowing.model_validate({"reach": "anyone", "note": "Everyone."})


# --- §5:2: an input's labels and floor -----------------------------------------------


def _trigger(*labels: PeopleSet) -> RecordedChannelTrigger:
    return RecordedChannelTrigger(
        target=_CHANNEL,
        channel=_CHANNEL,
        payload=RecordedTextInput(text="Book Riverside"),
        context=ChannelContext(),
        reply=None,
        parties=None,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, labels),
    )


def _joined(*labels: PeopleSet) -> JoinedInput:
    # The coordinator's ruling A2 on PR #4021: the message takes its input's label when it
    # arrived as its stamps' viewers, and the input's score is its messages' (A3).
    message = RecordedInputMessage(
        text="for four",
        sent_at=_LATER,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, labels),
    )
    return JoinedInput(joined_at=_LATER, channel=_CHANNEL, messages=(message,), score=message.score)


def test_an_inputs_labels_are_a_set_held_in_one_order() -> None:
    trigger = _trigger(_OWNER, _ANYONE, _OWNER)
    assert trigger.labels == _trigger(_ANYONE, _OWNER).labels
    # From ADR-0417's format step an input stores its score and derives its labels as
    # their one meet (§9:2).
    assert trigger.labels == (_OWNER,)


def test_an_inputs_floor_is_its_labels_meet() -> None:
    # From ADR-0417's format step the labels are derived as their one meet (§9:2), anyone
    # included (ADR-0431 §3:1, §3:2), so an input recorded with no label has the floor
    # anyone, never none; and a person's reach of no one comes back that person alone
    # (§9's note), the owner speaking here.
    assert _trigger(_ANYONE).floor == _ANYONE
    assert _trigger(_ANYONE, _OWNER).floor == _OWNER
    assert _trigger(_ADA, _OWNER).floor == _OWNER
    assert _trigger().floor == _ANYONE
    assert _joined(_OWNER).floor == _OWNER


def test_labels_floor_is_the_meet_or_none() -> None:
    assert labels_floor([]) is None
    assert labels_floor([_ANYONE, _BOTH, _OWNER]) == _OWNER


# --- §5:3: the work's floor and mark -------------------------------------------------


def _processing(
    trigger: RecordedChannelTrigger, *joined: JoinedInput, **fields: Any
) -> EpisodeProcessingRecord:
    # ADR-0418 §5:4: required, the owner's, whose say every input here carries.
    return EpisodeProcessingRecord(
        activation_id="act-1",
        started_at=_AT,
        trigger=trigger,
        joined=joined,
        requesters=(OWNER_PERSON_ID,),
        **fields,
    )


def test_the_floor_is_the_meet_of_every_inputs_labels() -> None:
    """From ADR-0417's format step the floor is derived and the mark is no field (§9:1)."""
    record = _processing(_trigger(_ANYONE), _joined(_OWNER))
    assert record.floor == _OWNER
    assert "mark" not in EpisodeProcessingRecord.model_fields


@pytest.mark.parametrize(
    ("floor", "because"),
    [
        pytest.param(_ANYONE, "wider than a joined input's label", id="wider"),
        pytest.param(None, "absent where labels are recorded", id="absent"),
        pytest.param(_NO_ONE, "narrower than any input says", id="narrower"),
    ],
)
def test_a_floor_other_than_the_inputs_meet_is_refused(
    floor: PeopleSet | None, because: str
) -> None:
    """From ADR-0417's format step no floor is stored (§9:1): any floor given is refused,
    and the floor is the inputs' labels' meet, derived (§9:2)."""
    with pytest.raises(ValidationError, match="floor"):
        _processing(_trigger(_ANYONE), _joined(_OWNER), floor=floor)
    assert _processing(_trigger(_ANYONE), _joined(_OWNER)).floor == _OWNER
    assert because


def test_a_record_whose_inputs_record_no_label_has_the_floor_anyone() -> None:
    """ADR-0431 §3:1, §3:2: every work has a floor, anyone where no input records a label."""
    assert _processing(_trigger()).floor == _ANYONE
    with pytest.raises(ValidationError):
        _processing(_trigger(), floor=_OWNER)


def _open(processing: EpisodeProcessingRecord) -> EpisodicMemory:
    return EpisodicMemory.model_validate(
        _episode(content="", placement=_derived(_OWNER), processing_record=processing)
    )


def test_the_floor_falls_only_at_a_join() -> None:
    """§5:3, §5:5: met again at each join, so an extension may narrow it, never widen it."""
    before = _open(_processing(_trigger(_ANYONE)))
    joined = _open(_processing(_trigger(_ANYONE), _joined(_OWNER)))

    assert episode_extends(before, joined)
    assert not episode_extends(joined, before)


def test_a_mark_once_set_is_never_widened_or_dropped() -> None:
    """From ADR-0417's format step the processing record holds no mark (§9:1): the work's
    mark is taken into the episode's score, so none is given or stored apart from it."""
    for mark in (None, _ANYONE, _OWNER):
        with pytest.raises(ValidationError, match="mark"):
            _processing(_trigger(_ANYONE), _joined(_OWNER), mark=mark)


# --- §2:3: every set a stored record carries -----------------------------------------


def test_every_set_an_episode_carries_is_read_for_a_writer() -> None:
    episode = _open(_processing(_trigger(_ANYONE), _joined(_OWNER, _ANYONE)))
    # Its score, the trigger's label, the joined input's two as their one meet, and the
    # floor. From ADR-0417's format step the labels are derived as their one meet, anyone
    # included (ADR-0431 §3:1, §3:2), the floor is derived, and there is no mark (§9:1,
    # §9:2).
    assert record_people_sets(episode) == (_OWNER, _ANYONE, _OWNER, _OWNER)


def test_a_set_naming_a_group_is_one_no_write_may_carry() -> None:
    """§2:3 refuses at the writers: the type holds any set, a writer asks; from ADR-0429's
    lane PN a set naming another person is admitted (§5:2), and a group's still refused."""
    for allowed in (_ANYONE, _OWNER, _NO_ONE, _ADA, _BOTH):
        assert people_set_may_be_written(allowed)
    for refused in (PeopleSet.named(groups=("group:house",)),):
        assert not people_set_may_be_written(refused)
