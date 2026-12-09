"""ADR-0395 §3 and §4 in ``core``: each text's say and level, where a record carries them.

The rows code sets on an arriving message (§3's first five rows), an input's say and
level as its messages' (§3:3), a record's two required fields (§4:1), the one judgment a
writer makes of them (§2:5), and the fold no write takes anyone out of or raises (§3:5).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, Literal

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationRecall,
    ActivationRerun,
    ActivationUnderstanding,
    BeliefBand,
    CallOutcomeKind,
    CallShowed,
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
    PlanningRound,
    ProcessingReason,
    ProcessingStatus,
    ProposedCall,
    Provenance,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordedCall,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedMessageScore,
    RecordedTextInput,
    RecordHome,
    Say,
    Score,
    ShownRecord,
    ShownRecordKind,
    ShownText,
    Stamp,
    Sureness,
    UnderstandingOmission,
    UnderstandingProducer,
    UnderstandingReferent,
    Viewers,
    WholeTextReply,
    derived_home,
    derived_level,
    derived_say,
    episode_part_scores,
    episode_taken_parts,
    episode_taken_with_its_parts,
    holders_of,
    home_say,
    input_holds_its_messages,
    is_rerun_episode,
    level_field_of,
    levels_kept,
    message_said,
    privacy_of,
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
from ai_assistant.testing.scores import RecallTaken, rescored

if TYPE_CHECKING:
    from ai_assistant.core.types import LevelField, SayField, Speaker

_AT: Final = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
#: Every run of recall taken in: the work's say has taken in what each showed (ADR-0435 §2:2), as at
#: the freeze of a work
#: whose every run was handed its records.
_EVERY_RUN: Final = RecallTaken(
    recall_taken=True, second_recall_taken=True, rerun_recall_taken=True
)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="owner-line")
_OWNER: Final = Say.owner()
_STRANGER: Final = Say.a_stranger()
_BOTH: Final = Say.owner_with_a_stranger()


# --- §3's first five rows: an arriving message ---------------------------------------


def test_a_message_from_the_owner_carries_the_owners_say_at_its_senders_level() -> None:
    assert message_said(OWNER_PERSON_ID, Sureness.NORMAL, None) == (_OWNER, Sureness.NORMAL)
    assert message_said(OWNER_PERSON_ID, Sureness.WEAK, None) == (_OWNER, Sureness.WEAK)


@pytest.mark.parametrize(
    ("speaker", "sureness"),
    [
        (UNKNOWN, None),
        (OWNER_PERSON_ID, Sureness.NONE),
        ("person:someone-else", Sureness.NORMAL),
        (None, None),
    ],
    ids=["unidentified", "owner-link-lowered", "not-admitted", "none-recorded"],
)
def test_a_message_whose_writer_is_not_established_is_a_strangers_at_none(
    speaker: Speaker | None, sureness: Sureness | None
) -> None:
    """§3's second row; a person the hub does not admit is no one a say may name (§2:5)."""
    assert message_said(speaker, sureness, None) == (_STRANGER, Sureness.NONE)


def test_forwarded_words_are_a_strangers_at_none_whoever_forwarded_them() -> None:
    """§3's fourth row and §3:2: no kind establishes a forward's writer today."""
    forwarded_from = ClaimedAuthor(name="Sam", account_id=7)
    assert message_said(OWNER_PERSON_ID, Sureness.STRONG, forwarded_from) == (
        _STRANGER,
        Sureness.NONE,
    )


def test_a_links_unread_owner_on_the_hubs_machine_is_the_owners() -> None:
    """ADR-0374 §3:2: the owner at the hub chat's declared most, identified, §3's first row."""
    held = InputSender(speaker=OWNER_PERSON_ID, links_unread=True)
    assert sender_said(held.speaker, Sureness.NORMAL) == (_OWNER, Sureness.NORMAL)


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
        requesters=(UNKNOWN,),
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
                requesters=(UNKNOWN,),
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
    held = episode_taken_with_its_parts(public, processing, at_none=False, **_EVERY_RUN)
    assert set(held.stamps) == {*public.stamps, *private.score.stamps}
    episode = EpisodicMemory.model_validate(_scored_episode(held, processing))
    assert said_may_be_written(episode)


def _hub_chat_trigger(
    scores: tuple[RecordedMessageScore, ...], score: Score, *, messages: tuple[object, ...] = ()
) -> RecordedChannelTrigger:
    """A hub chat trigger, recording no messages, holding ``scores`` by position."""
    return RecordedChannelTrigger.model_validate(
        {
            "target": _LINE,
            "channel": _LINE,
            "payload": RecordedTextInput(text="hi"),
            "context": ChannelContext(),
            "reply": WholeTextReply(),
            "parties": None,
            "messages": messages,
            "message_scores": scores,
            "score": score,
        }
    )


def test_a_hub_chat_trigger_holds_each_message_s_score_by_position() -> None:
    """ADR-0417 §6's row, §6:2, §4:14 (the review's architecture 8 on tree
    ``15fa636afaf0``): a trigger recording no messages holds each message's score as read,
    by position, and its score holds every stamp of each; one missing a stamp, positions
    out of order, or scores beside recorded messages are refused."""
    private = _owners_own(_OWNER_ALONE)
    public = _owners_own(Viewers.anyone())
    scores = (
        RecordedMessageScore(position=1, score=private),
        RecordedMessageScore(position=3, score=public),
    )
    together = scores_together(private, public)

    trigger = _hub_chat_trigger(scores, together)

    assert trigger.message_scores == scores
    assert episode_part_scores(_processing(trigger))[:3] == (together, private, public)
    with pytest.raises(ValidationError, match="as read"):
        _hub_chat_trigger(scores, public)
    with pytest.raises(ValidationError, match="ascending position"):
        _hub_chat_trigger((scores[1], scores[0]), together)
    message = RecordedInputMessage(text="hi", sent_at=_AT, score=private)
    with pytest.raises(ValidationError, match="records their scores on them"):
        _hub_chat_trigger(scores, together, messages=(message,))
    assert "message_scores" not in _trigger((), _OWNER, Sureness.NORMAL).model_dump()


def test_a_public_trigger_round_a_private_message_is_refused_inside_any_episode() -> None:
    """ADR-0417 §4:13: the trigger built round its validation lacks its message's stamp,
    so no episode holding it may be written, even one whose score holds every stamp."""
    private = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    lying = _owners_trigger(private, _owners_own(Viewers.anyone()))
    processing = _processing(lying)
    every = episode_taken_with_its_parts(
        Score.of(HUB_STAMP), processing, at_none=False, **_EVERY_RUN
    )
    bypassed = EpisodicMemory.model_construct(
        **dict(EpisodicMemory.model_validate(_episode(say=_OWNER, level=Sureness.NORMAL)))
        | {"score": every, "processing_record": processing}
    )
    assert not said_may_be_written(bypassed)


def test_a_trigger_copied_round_its_message_scores_is_refused_inside_any_episode() -> None:
    """ADR-0417 §6's row, §6:2 (the final round's architecture 6 and adversarial 1 on
    tree ``d8db10566bc8``): a hub chat trigger copied to a public score round an
    owner-only message's score as read lacks that message's stamp, so no episode holding
    it may be written, even one whose score holds every stamp; its decoder refuses it."""
    private = _owners_own(_OWNER_ALONE)
    public = _owners_own(Viewers.anyone())
    scores = (RecordedMessageScore(position=1, score=private),)
    lying = _hub_chat_trigger(scores, scores_together(private, public)).model_copy(
        update={"score": public}
    )
    processing = _processing(lying)
    every = Score.of(HUB_STAMP, *private.stamps, *public.stamps)
    bypassed = EpisodicMemory.model_construct(
        **dict(EpisodicMemory.model_validate(_episode(say=_OWNER, level=Sureness.NORMAL)))
        | {"score": every, "processing_record": processing}
    )
    assert not said_may_be_written(bypassed)
    with pytest.raises(ValidationError, match="as read"):
        RecordedChannelTrigger.model_validate_json(lying.model_dump_json())
    honest = _hub_chat_trigger(scores, scores_together(private, public))
    written = EpisodicMemory.model_construct(
        **dict(bypassed) | {"processing_record": _processing(honest)}
    )
    assert said_may_be_written(written)


def _episode_holding(processing: EpisodeProcessingRecord) -> EpisodicMemory:
    """An owner-only episode of ``processing``, its score holding every stamp of its parts."""
    score = episode_taken_with_its_parts(
        with_hubs_stamp(_owners_own(_OWNER_ALONE)), processing, at_none=False, **_EVERY_RUN
    )
    return EpisodicMemory.model_validate(_scored_episode(score, processing))


def _with_processing(episode: EpisodicMemory, **update: object) -> EpisodicMemory:
    """``episode`` with its processing record's fields updated round the validators."""
    assert episode.processing_record is not None
    record = episode.processing_record.model_copy(update=update)
    return episode.model_copy(update={"processing_record": record})


#: Each way a trigger's messages' scores can be copied round
#: ``_the_scores_are_one_per_message``, as the update the copy makes.
_SCORES_COPIED: Final[dict[str, dict[str, object]]] = {
    "a-position-twice": {
        "message_scores": (
            RecordedMessageScore(position=1, score=_owners_own(_OWNER_ALONE)),
            RecordedMessageScore(position=1, score=_owners_own(_OWNER_ALONE)),
        )
    },
    "positions-out-of-order": {
        "message_scores": (
            RecordedMessageScore(position=3, score=_owners_own(_OWNER_ALONE)),
            RecordedMessageScore(position=1, score=_owners_own(_OWNER_ALONE)),
        )
    },
    "beside-recorded-messages": {
        "messages": (RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE)),)
    },
}


@pytest.mark.parametrize("copied", list(_SCORES_COPIED))
def test_a_trigger_copied_round_its_message_scores_order_is_refused(copied: str) -> None:
    """ADR-0417 §6's row, §6:2 (the last round's adversarial 4 on tree ``44ed76ddc7f4``):
    a hub chat trigger copied round ``_the_scores_are_one_per_message`` (a position twice,
    positions out of order, or its scores beside messages it records), its score holding
    every stamp of them, is refused by the write guard as its decoder refuses it."""
    private = _owners_own(_OWNER_ALONE)
    honest = _hub_chat_trigger(
        (
            RecordedMessageScore(position=1, score=private),
            RecordedMessageScore(position=3, score=private),
        ),
        private,
    )
    episode = _episode_holding(_processing(honest))
    assert said_may_be_written(episode)
    lying = honest.model_copy(update=_SCORES_COPIED[copied])

    assert not said_may_be_written(_with_processing(episode, trigger=lying))
    with pytest.raises(ValidationError):
        RecordedChannelTrigger.model_validate_json(lying.model_dump_json())


@pytest.mark.parametrize(
    ("kind", "excerpt"),
    [
        ("episode", ""),
        ("memory", ""),
        ("story", ""),
        ("running", ""),
        # Issue #4081: a channel item holding a text requires its score as they do.
        ("channel_item", "Can we do Saturday?"),
    ],
)
def test_a_referent_copied_round_its_required_score_is_refused(
    kind: Literal["episode", "memory", "story", "running", "channel_item"], excerpt: str
) -> None:
    """ADR-0417 §6:2 (the last round's adversarial 2 on tree ``44ed76ddc7f4``): a
    referent whose validator requires a score, a channel item holding a text among them,
    copied to none round its validator inside an otherwise writable episode, is refused by
    the write guard, as its decoder refuses the episode; a ``channel_item`` holding no
    text, a deleted message's marker, storing none stays optional and is written."""
    read = Score.of(Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE))
    message = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    trigger = _owners_trigger(message, message.score)

    def understood(referent: UnderstandingReferent) -> ActivationUnderstanding:
        return ActivationUnderstanding(
            version=1,
            recorded_at=_AT,
            producer=UnderstandingProducer.INTERPRETATION,
            meaning="hi",
            meaning_referents=(referent,),
            score=message.score,
        )

    held = UnderstandingReferent(kind=kind, id="m1", source="x", excerpt=excerpt, score=read)
    episode = _episode_holding(
        _processing(trigger, understanding=(understood(held),), understanding_omitted=None)
    )
    assert said_may_be_written(episode)
    copied = understood(held).model_copy(
        update={"meaning_referents": (held.model_copy(update={"score": None}),)}
    )
    bypassed = _with_processing(episode, understanding=(copied,))

    assert not said_may_be_written(bypassed)
    with pytest.raises(ValidationError, match="carries"):
        EpisodicMemory.model_validate_json(bypassed.model_dump_json())
    supplied = UnderstandingReferent(kind="channel_item", source="x", excerpt="")
    optional = _episode_holding(
        _processing(trigger, understanding=(understood(supplied),), understanding_omitted=None)
    )
    assert said_may_be_written(optional)


def test_an_episode_holds_its_referents_and_recalled_items_scores_as_read() -> None:
    """ADR-0417 §6:2, §4:14: each element naming a stored record carries the score it was
    read with, and the episode's score holds every stamp of each."""
    message = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    trigger = _owners_trigger(message, message.score)
    read = Score.of(Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE))
    running = Score.of(
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=Viewers.named((OWNER_PERSON_ID, "entity:running")),
            sureness=Sureness.NORMAL,
        )
    )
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
            # ADR-0417 §6:2 (the final round's architecture 3): a running work's input in
            # brief, a text the activation saw, carries its score.
            UnderstandingReferent(
                kind="running", id="activation:a-2", source="x", excerpt="hi", score=running
            ),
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
    assert set(episode_part_scores(processing)) >= {read, running, recalled, message.score}
    without = with_hubs_stamp(message.score)
    assert not said_may_be_written(
        EpisodicMemory.model_validate(_scored_episode(without, processing))
    )
    held = episode_taken_with_its_parts(without, processing, at_none=False, **_EVERY_RUN)
    assert {*read.stamps, *recalled.stamps} <= set(held.stamps)
    assert said_may_be_written(EpisodicMemory.model_validate(_scored_episode(held, processing)))


def test_an_episode_holds_the_score_of_each_text_and_record_a_recorded_call_showed() -> None:
    """ADR-0417 §6:2 (the final round's architecture 2): each text a recorded call's
    result showed planning carries the score of what it was shown from, and each record it
    showed the score it was read at, the episode's parts take both in, and the write guard
    refuses an episode lacking either."""
    message = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))
    trigger = _owners_trigger(message, message.score)
    stranger = Score.of(Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE))
    older = _owners_seen_with("older")
    recorded = _owners_seen_with("memory")
    planned = PlanningRound(
        id="round-1",
        recorded_at=_AT,
        calls=(ProposedCall(call_id="c1", name="search_web", arguments={"q": "x"}),),
        score=message.score,
    )
    entry = RecordedCall(
        round="round-1",
        call_id="c1",
        capability="search_web",
        effect=False,
        outcome=CallOutcomeKind.DONE,
        recorded_at=_AT,
        showed=CallShowed(
            parts=(
                ShownText(text="the page's words", score=stranger),
                ShownRecord(kind=ShownRecordKind.MEMORY, id="m1", score=recorded),
                ShownText(text="an older message", score=older),
            )
        ),
    )
    processing = _processing(trigger, rounds=(planned,), call_records=(entry,))
    assert {stranger, older, recorded} <= set(episode_part_scores(processing))
    without = with_hubs_stamp(message.score)
    assert not said_may_be_written(
        EpisodicMemory.model_validate(_scored_episode(without, processing))
    )
    held = episode_taken_with_its_parts(without, processing, at_none=False, **_EVERY_RUN)
    assert {*stranger.stamps, *older.stamps, *recorded.stamps} <= set(held.stamps)
    assert said_may_be_written(EpisodicMemory.model_validate(_scored_episode(held, processing)))
    # Lacking the shown record's score alone, the guard still refuses it.
    lacking = Score.of(*(one for one in held.stamps if one not in recorded.stamps))
    assert not said_may_be_written(
        EpisodicMemory.model_validate(_scored_episode(lacking, processing))
    )
    # A write while the work stands at none takes them in with each person's stamp held
    # as Unknown at its viewers (ADR-0434 §3, ADR-0417 §2:3), as every other part.
    at_none = episode_taken_with_its_parts(without, processing, at_none=True, **_EVERY_RUN)
    assert Stamp(speaker=UNKNOWN, viewers=older.stamps[0].viewers) in at_none.stamps
    assert Stamp(speaker=UNKNOWN, viewers=recorded.stamps[0].viewers) in at_none.stamps
    assert said_may_be_written(EpisodicMemory.model_validate(_scored_episode(at_none, processing)))


# --- what an episode takes in: ADR-0434 §2 and §3 ---
#
# ADR-0434 §2:1: a re-run episode takes in
# no stamp of a version its re-run replaced (ADR-0404 §2:1), and a work standing at none
# takes its parts in with every person's stamp held as Unknown (ADR-0417 §2:3).


def _owners_seen_with(entity: str) -> Score:
    """The owner's stamp at normal seen by the owner and ``entity``: a part told apart."""
    return _owners_own(Viewers.named((OWNER_PERSON_ID, f"entity:{entity}")))


def _version(number: int, score: Score, read: Score) -> ActivationUnderstanding:
    """Understanding's version ``number``, scored ``score``, naming a record read as ``read``."""
    return ActivationUnderstanding(
        version=number,
        recorded_at=_AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="hi",
        meaning_referents=(
            UnderstandingReferent(
                kind="episode", id=f"e{number}", source="x", excerpt="", score=read
            ),
        ),
        score=score,
    )


def _run(item_id: str, score: Score) -> ActivationRecall:
    """A run of recall that found one item, read as ``score``."""
    item = RecalledItem(
        kind=MemoryKind.MEMORY,
        id=item_id,
        excerpt="",
        provenance=RecallProvenance.USER,
        standing=BeliefBand.ASSERTED,
        rests_on_recorded_external_content=False,
        found_by=(RecallCue.ACTIVATION_INPUT,),
        score=score,
    )
    return ActivationRecall(
        outcome=RecallOutcome.FOUND, cues=(RecallCue.ACTIVATION_INPUT,), items=(item,)
    )


_PARTS: Final = {
    name: _owners_seen_with(name)
    for name in (
        *(f"{kind}{one}" for one in range(1, 6) for kind in ("v", "r")),
        "first-recall",
        "second-recall",
        "rerun-recall",
    )
}
_PRIVATE: Final = RecordedInputMessage(text="hi", sent_at=_AT, score=_owners_own(_OWNER_ALONE))


def _rerun_record(*, later: bool, **fields: object) -> EpisodeProcessingRecord:
    """A work that re-ran after versions 1 and 2, with version 3 recorded after it or not.

    Its first pass's run of recall is ``recall``, its second pass's ``rerun``'s (ADR-0394
    §4:6). Every part is the owner's at normal, each seen by the owner and its own entity,
    so each is told apart by its stamp.
    """
    versions = tuple(
        _version(one, _PARTS[f"v{one}"], _PARTS[f"r{one}"]) for one in range(1, 4 if later else 3)
    )
    return _processing(
        _owners_trigger(_PRIVATE, _PRIVATE.score),
        understanding=versions,
        understanding_omitted=None,
        recall=_run("i1", _PARTS["first-recall"]),
        rerun=ActivationRerun(recall=_run("i2", _PARTS["rerun-recall"]), replaced=2),
        **fields,
    )


def test_a_rerun_episode_takes_in_no_replaced_version_nor_its_first_passs_recall() -> None:
    """ADR-0404 §2:1: "nothing its first pass's run was shown is met into any write of it".
    The record holds its re-run and version 3, recorded after it, so the episode takes in
    exactly its trigger and message, version 3 and its referent, and the second pass's run
    of recall: neither replaced version, nor their referents, nor the first pass's run."""
    processing = _rerun_record(later=True)
    assert is_rerun_episode(processing)

    taken = episode_taken_parts(processing, at_none=False, **_EVERY_RUN)

    assert taken == (
        _PRIVATE.score,
        _PRIVATE.score,
        _PARTS["v3"],
        _PARTS["r3"],
        _PARTS["rerun-recall"],
    )
    left_out = {_PARTS[one] for one in ("v1", "r1", "v2", "r2", "first-recall")}
    assert left_out <= set(episode_part_scores(processing))
    assert not left_out & set(taken)


def test_a_record_holding_a_rerun_and_no_later_version_takes_its_first_passs_in() -> None:
    """ADR-0404 §2:2: every write that is not a re-run episode's takes its first pass's
    parts in; a record holding its re-run but no version recorded after it is one."""
    processing = _rerun_record(later=False)
    assert not is_rerun_episode(processing)

    assert episode_taken_parts(processing, at_none=False, **_EVERY_RUN) == episode_part_scores(
        processing
    )
    assert {_PARTS[one] for one in ("v1", "r1", "v2", "r2", "first-recall")} <= set(
        episode_taken_parts(processing, at_none=False, **_EVERY_RUN)
    )


def test_a_rerun_episodes_replaced_version_keeps_its_own_score_in_the_record() -> None:
    """ADR-0404 §3:3, ADR-0436 §3:1: the version a re-run replaced keeps the score it was
    recorded with, and the episode written holds it unchanged, though its own score takes
    in no stamp of it."""
    processing = _rerun_record(later=True)
    score = episode_taken_with_its_parts(
        with_hubs_stamp(_PRIVATE.score), processing, at_none=False, **_EVERY_RUN
    )
    episode = EpisodicMemory.model_validate(_scored_episode(score, processing))

    record = episode.processing_record
    assert record is not None
    first, second, _ = record.understanding
    assert (first.score, second.score) == (_PARTS["v1"], _PARTS["v2"])
    assert (first.meaning_referents[0].score, second.meaning_referents[0].score) == (
        _PARTS["r1"],
        _PARTS["r2"],
    )
    assert record.recall == processing.recall
    assert not {
        *_PARTS["v1"].stamps,
        *_PARTS["r1"].stamps,
        *_PARTS["v2"].stamps,
        *_PARTS["r2"].stamps,
        *_PARTS["first-recall"].stamps,
    } & set(episode.score.stamps)


@pytest.mark.parametrize("lacking", ["message", "v3", "r3"])
def test_the_write_gate_takes_a_rerun_episode_holding_exactly_what_it_takes_in(
    lacking: str,
) -> None:
    """The write's judgment (ADR-0417 §2:5, §4:13) is stamp inclusion of what the episode
    takes in (ADR-0434 §2): a re-run episode holding
    exactly those parts' stamps, and none of what it left out, is written; one lacking a
    taken part's stamp is refused. A run of recall's item is no such part: the record
    cannot say when the work's say took it in
    (:func:`test_the_write_gate_takes_a_run_of_recall_held_or_not`)."""
    processing = _rerun_record(later=True)
    held = episode_taken_with_its_parts(
        with_hubs_stamp(_PRIVATE.score), processing, at_none=False, **_EVERY_RUN
    )
    assert said_may_be_written(EpisodicMemory.model_validate(_scored_episode(held, processing)))

    missing = _PRIVATE.score if lacking == "message" else _PARTS[lacking]
    without = Score(stamps=tuple(one for one in held.stamps if one not in missing.stamps))
    assert not said_may_be_written(
        EpisodicMemory.model_validate(_scored_episode(without, processing))
    )


@pytest.mark.parametrize(
    ("held", "elided", "replaced", "kept"),
    [
        pytest.param((1, 3), 1, 2, (3,), id="a-replaced-version-elided"),
        pytest.param((1, 5), 3, 2, (5,), id="second-pass-versions-elided-too"),
        pytest.param((1, 3), 1, 3, None, id="no-version-after-the-rerun"),
    ],
)
def test_a_rerun_episode_counts_its_elided_versions_as_the_engine_does(
    held: tuple[int, ...], elided: int, replaced: int, kept: tuple[int, ...] | None
) -> None:
    """ADR-0394 §4:6: ``replaced`` counts the versions the record elided (ADR-0276 §7:4),
    and the history keeps version 1 beside the latest. So whether the record is a re-run
    episode's counts them, as the engine's own reading has it (``rerun_episode``), and of
    the versions it holds those its re-run replaced are left out with the first pass's run
    of recall (ADR-0404 §2:1); with no version after the re-run, every part is taken in
    (§2:2)."""
    versions = tuple(_version(one, _PARTS[f"v{one}"], _PARTS[f"r{one}"]) for one in held)
    processing = EpisodeProcessingRecord.model_validate(
        dict(_rerun_record(later=True))
        | {
            "understanding": versions,
            "understanding_elided": elided,
            "rerun": ActivationRerun(recall=_run("i2", _PARTS["rerun-recall"]), replaced=replaced),
        }
    )
    assert is_rerun_episode(processing) is (kept is not None)

    taken = episode_taken_parts(processing, at_none=False, **_EVERY_RUN)

    if kept is None:
        assert taken == episode_part_scores(processing)
        return
    assert taken == (
        _PRIVATE.score,
        _PRIVATE.score,
        *(score for one in kept for score in (_PARTS[f"v{one}"], _PARTS[f"r{one}"])),
        _PARTS["rerun-recall"],
    )


# --- a run of recall, from the write at which the work's say takes it in ---
#
# ADR-0435 §2:2: where a re-run episode does
# not leave it out, an episode takes a run of recall into its score from the first write
# at which the work's say, as the build counts it (ADR-0395 §5:1), takes in what that run
# showed, and not before: the moment a run is handed it, whether or not it records a
# version. The writer says which runs it has taken in.


def _three_runs(*, understood: bool) -> EpisodeProcessingRecord:
    """A work's record holding all three runs of recall, a version of understanding or none.

    Its first run, ``recall``; recall's second run; and a re-run's, which with no version
    recorded after it leaves the record no re-run episode's (ADR-0404 §2:2).
    """
    return _processing(
        _owners_trigger(_PRIVATE, _PRIVATE.score),
        understanding=(_version(1, _PARTS["v1"], _PARTS["r1"]),) if understood else (),
        understanding_omitted=None if understood else UnderstandingOmission.FAILED,
        recall=_run("i1", _PARTS["first-recall"]),
        recall_second_run=_run("i3", _PARTS["second-recall"]),
        rerun=ActivationRerun(recall=_run("i2", _PARTS["rerun-recall"]), replaced=1),
    )


@pytest.mark.parametrize("understood", [True, False], ids=["a-version", "no-version"])
@pytest.mark.parametrize(
    ("taken", "runs"),
    [
        pytest.param({}, (), id="none-yet"),
        pytest.param({"recall_taken": True}, ("first-recall",), id="the-first"),
        pytest.param({"second_recall_taken": True}, ("second-recall",), id="the-second"),
        pytest.param({"rerun_recall_taken": True}, ("rerun-recall",), id="the-reruns"),
        pytest.param(
            dict(_EVERY_RUN), ("first-recall", "second-recall", "rerun-recall"), id="every-run"
        ),
    ],
)
def test_an_episode_takes_in_each_run_of_recall_its_works_say_has_taken_in(
    taken: dict[str, bool], runs: tuple[str, ...], *, understood: bool
) -> None:
    """Each run of recall is taken in exactly where the writer says the work's say has
    taken it in, whether or not understanding recorded a version: a run handed to an
    understanding run that then failed counts as one whose version was recorded. A run
    not taken in keeps its items' scores in the record."""
    processing = _three_runs(understood=understood)
    said = RecallTaken(
        recall_taken=taken.get("recall_taken", False),
        second_recall_taken=taken.get("second_recall_taken", False),
        rerun_recall_taken=taken.get("rerun_recall_taken", False),
    )

    parts = episode_taken_parts(processing, at_none=False, **said)

    recall = {_PARTS[one] for one in ("first-recall", "second-recall", "rerun-recall")}
    assert {one for one in parts if one in recall} == {_PARTS[one] for one in runs}
    others = [one for one in episode_part_scores(processing) if one not in recall]
    assert [one for one in parts if one not in recall] == others
    held = episode_taken_with_its_parts(
        with_hubs_stamp(_PRIVATE.score), processing, at_none=False, **said
    )
    for name in runs:
        assert set(_PARTS[name].stamps) <= set(held.stamps)
    for left in recall - {_PARTS[name] for name in runs}:
        assert not set(left.stamps) & set(held.stamps)


def test_a_rerun_episode_leaves_its_first_passs_recall_out_though_its_say_took_it_in() -> None:
    """ADR-0404 §2:1 stands beside the ruling: the first pass's run was handed its
    version 1, so the work's say took it in, and still no write of a re-run episode takes
    it in."""
    processing = _rerun_record(later=True)
    assert is_rerun_episode(processing)

    taken = episode_taken_parts(processing, at_none=False, **_EVERY_RUN)

    assert _PARTS["first-recall"] not in taken
    assert _PARTS["rerun-recall"] in taken


@pytest.mark.parametrize("held", ["none", "first", "second", "rerun", "every"])
def test_the_write_gate_takes_a_run_of_recall_held_or_not(held: str) -> None:
    """The write's judgment (ADR-0417 §4:13) cannot know which runs of recall the work's
    say had taken in at the write: so a run of recall's items' stamps may be held or not,
    in any combination, and every other part's must be. Lacking any other part's, it is
    refused."""
    processing = _three_runs(understood=True)
    said = RecallTaken(
        recall_taken=held in {"first", "every"},
        second_recall_taken=held in {"second", "every"},
        rerun_recall_taken=held in {"rerun", "every"},
    )
    score = episode_taken_with_its_parts(
        with_hubs_stamp(_PRIVATE.score), processing, at_none=False, **said
    )
    assert said_may_be_written(EpisodicMemory.model_validate(_scored_episode(score, processing)))

    for lacking in (_PARTS["v1"], _PARTS["r1"]):
        without = Score(stamps=tuple(one for one in score.stamps if one not in lacking.stamps))
        assert not said_may_be_written(
            EpisodicMemory.model_validate(_scored_episode(without, processing))
        )


def _held_unknown(score: Score) -> Score:
    """``score`` with the owner's stamps as Unknown's at the same viewers, by hand."""
    return Score(
        stamps=tuple(
            Stamp(speaker=UNKNOWN, viewers=one.viewers) if one.speaker == OWNER_PERSON_ID else one
            for one in score.stamps
        )
    )


def _owners_parts_record() -> EpisodeProcessingRecord:
    """A work's record whose parts are the owner's: a private message, a version, a run."""
    return _processing(
        _owners_trigger(_PRIVATE, _PRIVATE.score),
        understanding=(_version(1, _PARTS["v1"], _PARTS["r1"]),),
        understanding_omitted=None,
        recall=_run("i1", _PARTS["first-recall"]),
    )


def test_a_work_at_none_takes_its_parts_viewers_and_no_persons_stamp() -> None:
    """ADR-0417 §2:3 ("a built person at none is held as Unknown"), ADR-0434
    §3:1: at a write at which the work stands at none (the level
    its state holds, which the writer passes as ``at_none``), the episode takes each part's
    stamps in with every person's held as Unknown at the same viewers. So its derived say,
    level and home stay the work's (ADR-0395 §5:6, ADR-0402 §2:2), the parts' viewers
    still narrow it, and each part keeps its own score whole."""
    processing = _owners_parts_record()
    at_none = with_hubs_stamp(said_score(_STRANGER, Sureness.NONE))
    assert derived_level(at_none) is Sureness.NONE

    taken = episode_taken_parts(processing, at_none=True, **_EVERY_RUN)

    assert taken == tuple(_held_unknown(one) for one in episode_part_scores(processing))  # type: ignore[arg-type]
    assert taken[0] == Score.of(Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE))
    held = episode_taken_with_its_parts(at_none, processing, at_none=True, **_EVERY_RUN)
    assert OWNER_PERSON_ID not in holders_of(held)
    assert (derived_say(held), derived_level(held), derived_home(held)) == (
        _STRANGER,
        Sureness.NONE,
        RecordHome.shared(),
    )
    assert privacy_of(held) == _OWNER_ALONE
    episode = EpisodicMemory.model_validate(_scored_episode(held, processing))
    assert (episode.say, episode.level, episode.home) == (
        _STRANGER,
        Sureness.NONE,
        RecordHome.shared(),
    )
    assert said_may_be_written(episode)
    record = episode.processing_record
    assert record is not None
    assert record.trigger.messages[0].score == _PRIVATE.score
    assert record.understanding[0].score == _PARTS["v1"]
    # The parts' viewers narrow it: the work's score alone, lacking them, is refused.
    assert not said_may_be_written(
        EpisodicMemory.model_validate(_scored_episode(at_none, processing))
    )
    # And taken whole, the owner's stamps would raise its level and move its home.
    whole = scores_together(at_none, _PRIVATE.score)
    assert (derived_level(whole), derived_home(whole)) == (Sureness.NORMAL, RecordHome.owners())


def test_the_hub_alone_is_not_at_none_and_takes_its_parts_whole() -> None:
    """ADR-0434 §3:2: the hub alone (``LOWERS_NOTHING``)
    is not at none, so its episode takes each part's score in whole (ADR-0417 §4:13)."""
    processing = _owners_parts_record()
    hubs = Score.of(HUB_STAMP)
    assert derived_level(hubs) is LOWERS_NOTHING

    held = episode_taken_with_its_parts(hubs, processing, at_none=False, **_EVERY_RUN)

    assert episode_taken_parts(processing, at_none=False, **_EVERY_RUN) == episode_part_scores(
        processing
    )
    for part in episode_part_scores(processing):
        assert set(part.stamps) <= set(held.stamps)  # type: ignore[attr-defined]
    assert (derived_say(held), derived_home(held)) == (_OWNER, RecordHome.owners())
    assert said_may_be_written(EpisodicMemory.model_validate(_scored_episode(held, processing)))


@pytest.mark.parametrize(
    ("instead", "written"),
    [
        pytest.param(Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE), True, id="unknown-same"),
        pytest.param(_PRIVATE.score.stamps[0], True, id="whole"),
        pytest.param(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()), False, id="unknown-wider"),
        pytest.param(
            Stamp(speaker=UNKNOWN, viewers=Viewers.named((OWNER_PERSON_ID, "entity:other"))),
            False,
            id="unknown-other-viewers",
        ),
    ],
)
def test_the_write_gate_takes_a_persons_part_stamp_whole_or_as_unknown_at_its_viewers(
    instead: Stamp, *, written: bool
) -> None:
    """ADR-0417 §2:3, §4:13 and ADR-0434 §3:1, §3:3: an episode's score holds each person's stamp of
    each part it takes in either whole, as a write before its work stood at none stored
    it, which no later write drops, or held as Unknown at that stamp's viewers, as a write
    at none takes it. Held as Unknown at any other viewers, the part's stamp is missing
    and the write is refused."""
    processing = _owners_parts_record()
    at_none = with_hubs_stamp(said_score(_STRANGER, Sureness.NONE))
    held = episode_taken_with_its_parts(at_none, processing, at_none=True, **_EVERY_RUN)
    # The private message's (and its trigger's) owner's stamp, held as Unknown at its
    # viewers; no other part holds a stamp at the owner alone.
    taken = Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE)
    assert taken in held.stamps
    replaced = Score(stamps=(*(one for one in held.stamps if one != taken), instead))

    episode = EpisodicMemory.model_validate(_scored_episode(replaced, processing))

    assert said_may_be_written(episode) is written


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
