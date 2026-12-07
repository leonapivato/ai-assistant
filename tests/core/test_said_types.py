"""ADR-0395 §3 and §4 in ``core``: each text's say and level, where a record carries them.

The rows code sets on an arriving message (§3's first five rows), an input's say and
level as its messages' (§3:3), a record's two required fields (§4:1), the one judgment a
writer makes of them (§2:5), and the fold no write takes anyone out of or raises (§3:5).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationRecall,
    ActivationUnderstanding,
    BeliefBand,
    ChannelContext,
    ChannelIdentity,
    ClaimedAuthor,
    EpisodeProcessingRecord,
    EpisodicMemory,
    InputSender,
    JoinedInput,
    MemoryKind,
    MemorySource,
    Placement,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    Say,
    Score,
    Stamp,
    Sureness,
    UnderstandingOmission,
    UnderstandingProducer,
    UnderstandingReferent,
    Viewers,
    WholeTextReply,
    derived_level,
    derived_say,
    episode_part_scores,
    episode_taken_with_its_parts,
    home_say,
    input_holds_its_messages,
    level_field_of,
    levels_kept,
    message_said,
    said_folded,
    said_kept,
    said_may_be_written,
    said_score,
    say_field_of,
    says_kept,
    scores_together,
    sender_said,
    with_hubs_stamp,
)
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import rescored

if TYPE_CHECKING:
    from ai_assistant.core.types import LevelField, SayField

_AT: Final = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="owner-line")
_OWNER: Final = Say.owner()
_STRANGER: Final = Say.a_stranger()
_BOTH: Final = Say.owner_with_a_stranger()


# --- §3's first five rows: an arriving message ---------------------------------------


def test_a_message_from_the_owner_carries_the_owners_say_at_its_senders_level() -> None:
    sender = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL)
    assert message_said(sender, None) == (_OWNER, Sureness.NORMAL)
    weak = InputSender(person=OWNER_PERSON_ID, level=Sureness.WEAK)
    assert message_said(weak, None) == (_OWNER, Sureness.WEAK)


@pytest.mark.parametrize(
    "sender",
    [
        InputSender(person=None, level=Sureness.NONE),
        InputSender(person=OWNER_PERSON_ID, level=Sureness.NONE),
        InputSender(person=None, level=Sureness.NONE, links_unread=True),
        InputSender(person="person:someone-else", level=Sureness.NORMAL),
        None,
    ],
    ids=["unidentified", "owner-link-lowered", "links-unread", "not-admitted", "none-recorded"],
)
def test_a_message_whose_writer_is_not_established_is_a_strangers_at_none(
    sender: InputSender | None,
) -> None:
    """§3's second row; a person the hub does not admit is no one a say may name (§2:5)."""
    assert message_said(sender, None) == (_STRANGER, Sureness.NONE)


def test_forwarded_words_are_a_strangers_at_none_whoever_forwarded_them() -> None:
    """§3's fourth row and §3:2: no kind establishes a forward's writer today."""
    owner = InputSender(person=OWNER_PERSON_ID, level=Sureness.STRONG)
    assert message_said(owner, ClaimedAuthor(name="Sam", account_id=7)) == (
        _STRANGER,
        Sureness.NONE,
    )


def test_a_links_unread_owner_on_the_hubs_machine_is_the_owners() -> None:
    """ADR-0374 §3:2: the owner at the hub chat's declared most, identified, §3's first row."""
    held = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL, links_unread=True)
    assert sender_said(held) == (_OWNER, Sureness.NORMAL)


# --- §3:3: an input's say and level are its messages' --------------------------------


def _message(say: Say, level: Sureness) -> RecordedInputMessage:
    return RecordedInputMessage(
        text="hi",
        sent_at=_AT,
        score=said_score(say, level),
    )


def _trigger(
    messages: tuple[RecordedInputMessage, ...], say: object, level: object
) -> RecordedChannelTrigger:
    return RecordedChannelTrigger.model_validate(
        {
            "target": _LINE,
            "channel": _LINE,
            "payload": RecordedTextInput(text="hi"),
            "context": ChannelContext(),
            "reply": WholeTextReply(),
            "parties": None,
            "messages": messages,
            # An input stores its score from ADR-0417's format step (§6, §9:1), the say
            # and the level it derives (§9:2).
            "score": said_score(say, level),  # type: ignore[arg-type]
        }
    )


def test_an_input_recording_messages_carries_them_taken_together() -> None:
    """ADR-0407 §5:2: the forward's anyone's voice lowers no level its sender's words hold.

    Since ADR-0417's format step an input's score holds every stamp of its messages'
    (§4:13, the coordinator's ruling A3 on PR #4021), so one missing a message's stamp is
    refused, whatever say and level it derives."""
    messages = (_message(_OWNER, Sureness.NORMAL), _message(_STRANGER, Sureness.NONE))
    trigger = _trigger(messages, _BOTH, Sureness.NORMAL)
    assert (trigger.say, trigger.level) == (_BOTH, Sureness.NORMAL)
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        _trigger(messages, _OWNER, Sureness.NORMAL)
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        _trigger(messages, _BOTH, Sureness.NONE)
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        JoinedInput(
            joined_at=_AT,
            channel=_LINE,
            messages=messages,
            score=said_score(_OWNER, Sureness.NORMAL),
        )


def _owners_own(viewers: Viewers) -> Score:
    """The owner's stamp at normal under ``viewers``: one speaker, one sureness."""
    return Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=viewers, sureness=Sureness.NORMAL))


_OWNER_ALONE: Final = Viewers.named((OWNER_PERSON_ID,))


def test_an_input_lacking_a_private_messages_stamp_is_refused_whatever_it_derives() -> None:
    """ADR-0417 §4:13 (adversarial finding 3 on PR #4021): an owner-only message inside a
    public score of the same speaker and sureness derives the same say and level, and is
    still not inside it: the part's stamp is missing."""
    private = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    public = _owners_own(Viewers.anyone())
    assert (derived_say(public), derived_level(public)) == (private.say, private.level)
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        RecordedChannelTrigger.model_validate(
            {
                "target": _LINE,
                "channel": _LINE,
                "payload": RecordedTextInput(text="hi"),
                "context": ChannelContext(),
                "reply": WholeTextReply(),
                "parties": None,
                "messages": (private,),
                "score": public,
            }
        )
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        JoinedInput(joined_at=_AT, channel=_LINE, messages=(private,), score=public)
    # The same, the other way round: a public message inside an owner-only score.
    open_message = RecordedInputMessage(text="hi", sent_at=_AT, score=public)
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        JoinedInput(
            joined_at=_AT,
            channel=_LINE,
            messages=(open_message,),
            score=_owners_own(_OWNER_ALONE),
        )
    # Holding the part's stamp beside the public one, it is inside.
    both = scores_together(public, private.score)
    joined = JoinedInput(joined_at=_AT, channel=_LINE, messages=(private,), score=both)
    assert joined.score == both
    assert input_holds_its_messages(both, (private,))
    assert not input_holds_its_messages(public, (private,))


def test_an_input_of_messages_that_add_no_one_adds_no_one() -> None:
    """§3:2: an approval's outcome offered to the work that asked."""
    stated = RecordedInputMessage(
        text="approved",
        sent_at=_AT,
        score=said_score(ADDS_NO_ONE, LOWERS_NOTHING),
    )
    joined = JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=(stated,),
        score=said_score(ADDS_NO_ONE, LOWERS_NOTHING),
    )
    assert (joined.say, joined.level) == (ADDS_NO_ONE, LOWERS_NOTHING)


def test_the_folds_pass_over_the_two_forms_and_give_them_where_nothing_else_is() -> None:
    assert say_field_of(()) is ADDS_NO_ONE
    assert say_field_of((ADDS_NO_ONE, _OWNER)) == _OWNER
    assert level_field_of(()) is LOWERS_NOTHING
    assert level_field_of((LOWERS_NOTHING, Sureness.WEAK)) is Sureness.WEAK


# --- §4:1: required, with no default ---------------------------------------------------


def _episode(**fields: object) -> dict[str, object]:
    return {
        "id": "e1",
        "home": RecordHome.owners(),
        "placement": Placement(),
        "content": "c",
        "occurred_at": _AT,
        "provenance": Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
        **fields,
    }


@pytest.mark.parametrize("missing", ["say", "level"])
def test_a_record_without_its_say_or_its_level_is_refused(missing: str) -> None:
    fields = _episode(say=_OWNER, level=LOWERS_NOTHING)
    del fields[missing]
    with pytest.raises(ValidationError, match=missing):
        EpisodicMemory.model_validate(fields)
    with pytest.raises(ValidationError, match=missing):
        RecordedInputMessage.model_validate(
            {"text": "hi", "sent_at": _AT, "say": _OWNER, "level": LOWERS_NOTHING} | {missing: 1}
        )


def test_the_two_forms_round_trip_through_the_records_json() -> None:
    episode = EpisodicMemory.model_validate(_episode(say=_BOTH, level=Sureness.WEAK))
    assert EpisodicMemory.model_validate_json(episode.model_dump_json()) == episode
    unlowered = EpisodicMemory.model_validate(_episode(say=ADDS_NO_ONE, level=LOWERS_NOTHING))
    assert EpisodicMemory.model_validate_json(unlowered.model_dump_json()) == unlowered


# --- §2:5: the one judgment a writer makes ----------------------------------------------


def test_a_say_naming_anyone_but_the_owner_is_refused_for_a_write() -> None:
    held = memory("m1", "c", say=_OWNER, level=Sureness.WEAK)
    assert said_may_be_written(held)
    other = rescored(held, say=Say(people=("person:someone-else",)))
    assert not said_may_be_written(other)


def _stamped_round_its_validation(sureness: object) -> Score:
    """The owner's score, its one stamp's sureness ``sureness`` past the stamp's validation."""
    stamp = Stamp.model_construct(
        speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=sureness
    )
    return Score.model_construct(stamps=(stamp,))


@pytest.mark.parametrize(
    "score",
    [
        {"stamps": [{"speaker": "person:owner", "viewers": {"kind": "anyone"}}]},
        "adds_no_one",
        _stamped_round_its_validation("weak"),
        _stamped_round_its_validation("lowers_nothing"),
        _stamped_round_its_validation(2),
    ],
    ids=["a-mapping", "text-for-the-form", "text-for-a-level", "text-for-the-form", "a-number"],
)
def test_a_record_built_round_its_validation_is_refused_for_a_write(score: object) -> None:
    """From ADR-0417's format step a record stores its score and derives its say and level
    (§9:1, §9:2), so the field built round its validation is the score."""
    held = memory("m1", "c")
    bypassed = held.model_construct(**{**dict(held), "score": score})
    assert not said_may_be_written(bypassed)


def test_an_input_built_round_its_validation_out_of_step_with_its_messages_is_refused() -> None:
    messages = (_message(_STRANGER, Sureness.NONE),)
    trigger = _trigger(messages, _STRANGER, Sureness.NONE)
    lying = trigger.model_construct(
        **{**dict(trigger), "score": said_score(_OWNER, Sureness.NORMAL)}
    )
    episode = EpisodicMemory.model_validate(_episode(say=_OWNER, level=Sureness.NONE))
    processing_free = episode.model_construct(**dict(episode))
    assert said_may_be_written(processing_free)
    processing = EpisodeProcessingRecord(
        activation_id="a1",
        started_at=_AT,
        ended_at=_AT,
        trigger=trigger,
        status=ProcessingStatus.COMPLETED,
        reason=ProcessingReason.RETURNED,
        understanding_omitted=UnderstandingOmission.NOT_REACHED,
        stages=ended_pass(_AT),
    )
    honest = episode.model_copy(update={"processing_record": processing})
    assert said_may_be_written(honest)
    bypassed = honest.model_copy(
        update={"processing_record": processing.model_copy(update={"trigger": lying})}
    )
    assert not said_may_be_written(bypassed)


def _owners_trigger(message: RecordedInputMessage, score: Score) -> RecordedChannelTrigger:
    return RecordedChannelTrigger.model_construct(
        target=_LINE,
        channel=_LINE,
        payload=RecordedTextInput(text="hi"),
        context=ChannelContext(),
        reply=WholeTextReply(),
        parties=None,
        messages=(message,),
        senders=(),
        message_devices=(),
        score=score,
    )


def _processing(trigger: RecordedChannelTrigger, **fields: object) -> EpisodeProcessingRecord:
    return EpisodeProcessingRecord.model_construct(
        **dict(
            EpisodeProcessingRecord(
                activation_id="a1",
                started_at=_AT,
                ended_at=_AT,
                trigger=_trigger((), _OWNER, Sureness.NORMAL),
                status=ProcessingStatus.COMPLETED,
                reason=ProcessingReason.RETURNED,
                understanding_omitted=UnderstandingOmission.NOT_REACHED,
                stages=ended_pass(_AT),
            )
        )
        | {"trigger": trigger}
        | fields
    )


def _scored_episode(score: Score, processing: EpisodeProcessingRecord) -> dict[str, object]:
    fields = _episode(score=score, processing_record=processing)
    del fields["home"], fields["placement"]
    return fields


def test_an_episode_lacking_its_parts_stamps_is_refused_whatever_it_derives() -> None:
    """ADR-0417 §4:13, §6:2 (adversarial finding 3 on PR #4021): an owner-only message in
    an owner-only trigger, inside a public episode of the same speaker and sureness, is
    refused by every writer's judgment; holding its parts' stamps, it is written."""
    private = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    trigger = _owners_trigger(private, private.score)
    processing = _processing(trigger)
    public = with_hubs_stamp(_owners_own(Viewers.anyone()))
    lacking = EpisodicMemory.model_validate(_scored_episode(public, processing))
    assert (lacking.say, lacking.level) == (private.say, private.level)
    assert not said_may_be_written(lacking)
    held = episode_taken_with_its_parts(public, processing)
    assert set(held.stamps) == {*public.stamps, *private.score.stamps}
    episode = EpisodicMemory.model_validate(_scored_episode(held, processing))
    assert said_may_be_written(episode)


def test_a_public_trigger_round_a_private_message_is_refused_inside_any_episode() -> None:
    """ADR-0417 §4:13: the trigger built round its validation lacks its message's stamp,
    so no episode holding it may be written, even one whose score holds every stamp."""
    private = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    lying = _owners_trigger(private, _owners_own(Viewers.anyone()))
    processing = _processing(lying)
    every = episode_taken_with_its_parts(Score.of(HUB_STAMP), processing)
    bypassed = EpisodicMemory.model_construct(
        **dict(EpisodicMemory.model_validate(_episode(say=_OWNER, level=Sureness.NORMAL)))
        | {"score": every, "processing_record": processing}
    )
    assert not said_may_be_written(bypassed)


def test_an_episode_holds_its_referents_and_recalled_items_scores_as_read() -> None:
    """ADR-0417 §6:2, §4:14: each element naming a stored record carries the score it was
    read with, and the episode's score holds every stamp of each."""
    message = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    trigger = _owners_trigger(message, message.score)
    read = Score.of(Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE))
    recalled = Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER_ALONE, sureness=Sureness.WEAK)
    )
    version = ActivationUnderstanding(
        version=1,
        recorded_at=_AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="hi",
        meaning_referents=(
            UnderstandingReferent(kind="episode", id="e0", source="x", excerpt="", score=read),
        ),
        score=message.score,
    )
    item = RecalledItem(
        kind=MemoryKind.MEMORY,
        id="m1",
        excerpt="",
        provenance=RecallProvenance.USER,
        standing=BeliefBand.ASSERTED,
        rests_on_recorded_external_content=False,
        found_by=(RecallCue.ACTIVATION_INPUT,),
        score=recalled,
    )
    processing = _processing(
        trigger,
        understanding=(version,),
        understanding_omitted=None,
        recall=ActivationRecall(
            outcome=RecallOutcome.FOUND, cues=(RecallCue.ACTIVATION_INPUT,), items=(item,)
        ),
    )
    assert set(episode_part_scores(processing)) >= {read, recalled, message.score}
    without = with_hubs_stamp(message.score)
    assert not said_may_be_written(
        EpisodicMemory.model_validate(_scored_episode(without, processing))
    )
    held = episode_taken_with_its_parts(without, processing)
    assert {*read.stamps, *recalled.stamps} <= set(held.stamps)
    assert said_may_be_written(EpisodicMemory.model_validate(_scored_episode(held, processing)))


# --- §3:5: no write takes anyone out or raises a level ----------------------------------


def test_a_fold_takes_the_says_together_and_the_lower_level() -> None:
    held = memory("m1", "c", say=_OWNER, level=Sureness.NORMAL)
    assert said_folded(held, _STRANGER, Sureness.NONE) == (_BOTH, Sureness.NORMAL)
    assert said_folded(held, _OWNER, Sureness.WEAK) == (_OWNER, Sureness.WEAK)
    assert said_folded(held, ADDS_NO_ONE, LOWERS_NOTHING) == (_OWNER, Sureness.NORMAL)
    # ``LOWERS_NOTHING`` beside a person comes back ``normal`` (ADR-0417 §9's note), and
    # ``strong`` is no stamp's (§4:2): a record lowering nothing is the hub's alone.
    unlowered = memory("m2", "c", say=_OWNER, level=LOWERS_NOTHING)
    assert said_folded(unlowered, _OWNER, Sureness.STRONG) == (_OWNER, Sureness.NORMAL)
    hubs = memory("m3", "c", say=ADDS_NO_ONE, level=LOWERS_NOTHING)
    assert said_folded(hubs, _OWNER, Sureness.STRONG) == (_OWNER, Sureness.STRONG)


@pytest.mark.parametrize(
    ("before", "after", "kept"),
    [
        (_OWNER, _OWNER, True),
        (_OWNER, _BOTH, True),
        (_BOTH, _OWNER, False),
        (_STRANGER, _OWNER, False),
        (ADDS_NO_ONE, _OWNER, True),
        (_OWNER, ADDS_NO_ONE, False),
    ],
)
def test_a_say_is_kept_only_where_no_one_is_taken_out(
    before: Say, after: Say, *, kept: bool
) -> None:
    assert says_kept(before, after) is kept


@pytest.mark.parametrize(
    ("before", "after", "kept"),
    [
        ((_OWNER, Sureness.NORMAL), (_OWNER, Sureness.WEAK), True),
        ((_OWNER, Sureness.WEAK), (_OWNER, Sureness.WEAK), True),
        ((_OWNER, Sureness.WEAK), (_OWNER, Sureness.NORMAL), False),
        ((_OWNER, LOWERS_NOTHING), (_OWNER, Sureness.STRONG), True),
        ((_OWNER, Sureness.NONE), (_OWNER, LOWERS_NOTHING), False),
        ((_OWNER, Sureness.NONE), (_BOTH, Sureness.NORMAL), False),
        ((_STRANGER, Sureness.NONE), (_BOTH, Sureness.NORMAL), True),
        ((_STRANGER, Sureness.NONE), (_STRANGER, Sureness.WEAK), False),
        ((ADDS_NO_ONE, Sureness.WEAK), (_OWNER, Sureness.NORMAL), False),
        ((ADDS_NO_ONE, LOWERS_NOTHING), (_OWNER, Sureness.STRONG), True),
    ],
)
def test_a_level_is_kept_only_where_it_does_not_rise(
    before: tuple[SayField, LevelField], after: tuple[SayField, LevelField], *, kept: bool
) -> None:
    """ADR-0395 §3:5 as ADR-0407 §5:2 folds: anyone's voice alone bounds no person's level."""
    assert levels_kept(before, after) is kept


def test_a_write_over_a_stored_record_is_judged_on_its_own_say_and_level() -> None:
    stored = memory("m1", "c", say=_BOTH, level=Sureness.WEAK)
    assert said_kept(stored, stored)
    assert not said_kept(stored, rescored(stored, say=_OWNER))
    assert not said_kept(stored, rescored(stored, level=Sureness.NORMAL))


# --- §3's last row: a home's people's say ---------------------------------------------


def test_a_homes_say_is_its_peoples_and_never_a_strangers() -> None:
    assert home_say(RecordHome.owners()) == _OWNER
    assert home_say(RecordHome.shared()) == _OWNER
    with pytest.raises(ValueError, match="group"):
        home_say(RecordHome.group("group:family"))
