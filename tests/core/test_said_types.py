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
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelContext,
    ChannelIdentity,
    ClaimedAuthor,
    EpisodeProcessingRecord,
    EpisodicMemory,
    InputSender,
    JoinedInput,
    MemorySource,
    Placement,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    Say,
    Score,
    Stamp,
    Sureness,
    UnderstandingOmission,
    Viewers,
    WholeTextReply,
    home_say,
    level_field_of,
    levels_kept,
    message_said,
    said_folded,
    said_kept,
    said_may_be_written,
    said_score,
    say_field_of,
    says_kept,
    sender_said,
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
    """ADR-0407 §5:2: the forward's anyone's voice lowers no level its sender's words hold."""
    messages = (_message(_OWNER, Sureness.NORMAL), _message(_STRANGER, Sureness.NONE))
    trigger = _trigger(messages, _BOTH, Sureness.NORMAL)
    assert (trigger.say, trigger.level) == (_BOTH, Sureness.NORMAL)
    with pytest.raises(ValidationError, match="ADR-0395 §3:3"):
        _trigger(messages, _OWNER, Sureness.NORMAL)
    with pytest.raises(ValidationError, match="ADR-0395 §3:3"):
        _trigger(messages, _BOTH, Sureness.NONE)
    with pytest.raises(ValidationError, match="ADR-0395 §3:3"):
        JoinedInput(
            joined_at=_AT,
            channel=_LINE,
            messages=messages,
            score=said_score(_OWNER, Sureness.NORMAL),
        )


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
