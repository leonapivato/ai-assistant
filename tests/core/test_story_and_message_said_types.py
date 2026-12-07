"""ADR-0395 §2:4, §2:5, §4:1: the say and the level on the story and conversation records.

Each ``StoryNote``, ``StorySummaryVersion``, ``TranscriptMessage`` and ``NewMessage``, and
each input a minting member takes (``StoryFirstNote``, ``StorySummaryDraft``), carries a
say and a level, required with no default; ``StoryHeader`` and ``Conversation`` carry
neither. ``checked_said`` is the one judgment every writer of them makes, and
``stored_said`` makes it over a record's stored fields, so one built round validation is
refused as one that failed it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    Conversation,
    MessageAuthor,
    NewMessage,
    PeopleSet,
    RecordHome,
    Say,
    StoryFirstNote,
    StoryHeader,
    StoryNote,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryVersion,
    Sureness,
    TranscriptMessage,
    checked_said,
    converted_score,
    stored_said,
)
from ai_assistant.testing import OWNERS_SCORE

if TYPE_CHECKING:
    from pydantic import BaseModel

_AT: Final = datetime(2026, 11, 30, 9, tzinfo=UTC)

_CARRYING: Final[tuple[type[BaseModel], ...]] = (TranscriptMessage, NewMessage)

#: The story records ADR-0417's format step moved: each stores its score and derives its
#: say and level (§9:1, §9:2).
_DERIVING: Final[tuple[type[BaseModel], ...]] = (
    StoryNote,
    StoryFirstNote,
    StorySummaryVersion,
    StorySummaryDraft,
)


@pytest.mark.parametrize("model", _CARRYING, ids=lambda one: one.__name__)
def test_each_record_and_input_carries_both_required_with_no_default(
    model: type[BaseModel],
) -> None:
    """§4:1: in the two names ADR-0393 §8:1 reserved, each required, with no default."""
    for name in ("say", "level"):
        field = model.model_fields[name]
        assert field.is_required(), (model.__name__, name)


@pytest.mark.parametrize("model", _DERIVING, ids=lambda one: one.__name__)
def test_a_story_record_stores_its_score_and_derives_both(model: type[BaseModel]) -> None:
    """ADR-0417 §9:1, §9:2: the score required with no default, the two derived, unstored."""
    assert model.model_fields["score"].is_required()
    assert not {"say", "level", "placement"} & set(model.model_fields)
    assert all(isinstance(getattr(model, name), property) for name in ("say", "level"))


@pytest.mark.parametrize("model", [StoryHeader, Conversation], ids=lambda one: one.__name__)
def test_a_record_no_writer_puts_text_in_carries_neither(model: type[BaseModel]) -> None:
    """§4:1: a story and a conversation carry neither."""
    assert not {"say", "level"} & set(model.model_fields)


@pytest.mark.parametrize(
    "say", [Say.owner(), Say.a_stranger(), Say.owner_with_a_stranger(), ADDS_NO_ONE]
)
@pytest.mark.parametrize(
    "level", [*(one for one in Sureness if one is not Sureness.CONFIRMED), LOWERS_NOTHING]
)
def test_every_say_and_level_a_write_may_carry_is_checked_through(
    say: object, level: object
) -> None:
    """§2:4, §2:5: the owner's, a stranger's, both, or adds no one; any level, or lowers
    nothing."""
    assert checked_said(say, level) == (say, level)


@pytest.mark.parametrize(
    ("say", "level"),
    [
        (Say(people=("person:other",)), LOWERS_NOTHING),
        (Say(people=(OWNER_PERSON_ID, "person:other")), LOWERS_NOTHING),
        (Say(people=("person:other",), stranger=True), LOWERS_NOTHING),
        (PeopleSet.owner(), LOWERS_NOTHING),
        ("adds_no_one", LOWERS_NOTHING),
        (None, LOWERS_NOTHING),
        (Say.owner(), "weak"),
        (Say.owner(), "lowers_nothing"),
        (Say.owner(), 2),
        (Say.owner(), None),
    ],
)
def test_anything_else_is_refused(say: object, level: object) -> None:
    """§2:5, §2:6: a say naming anyone but the owner, a people set, text spelling a form
    or a level, and none at all are refused, as no write may carry them."""
    with pytest.raises(ValueError, match="no write may carry"):
        checked_said(say, level)


def test_a_record_built_round_validation_is_refused_by_its_stored_fields() -> None:
    """§2:5: ``stored_said`` reads the instance's own fields, so a record missing either,
    or holding a value of another type in it, is refused rather than read."""
    whole = NewMessage(
        author=MessageAuthor.ASSISTANT,
        home=RecordHome.owners(),
        placement=OWNERS_SCORE,
        say=Say.a_stranger(),
        level=Sureness.NONE,
        text="hello",
    )
    assert stored_said(whole) == (Say.a_stranger(), Sureness.NONE)
    fields = dict(whole)
    for missing in ("say", "level"):
        held = {name: value for name, value in fields.items() if name != missing}
        with pytest.raises(ValueError, match="no write may carry"):
            stored_said(NewMessage.model_construct(**held))
    with pytest.raises(ValueError, match="no write may carry"):
        stored_said(NewMessage.model_construct(**{**fields, "say": Say.owner().model_dump()}))


def test_a_message_round_trips_its_say_and_level_through_json() -> None:
    """§2:4: both forms written explicitly, and read back as written."""
    for say, level in ((ADDS_NO_ONE, LOWERS_NOTHING), (Say.owner_with_a_stranger(), Sureness.WEAK)):
        message = TranscriptMessage(
            conversation_id="c-1",
            position=1,
            written_at=_AT,
            author=MessageAuthor.ASSISTANT,
            home=RecordHome.owners(),
            placement=OWNERS_SCORE,
            say=say,
            level=level,
            text="hello",
        )
        assert TranscriptMessage.model_validate_json(message.model_dump_json()) == message


def test_a_note_s_first_note_and_draft_hold_what_they_are_given() -> None:
    """§4:1, ADR-0417 §9:2: the inputs a minting member takes derive the say and level
    their score gives."""
    note = StoryFirstNote(
        text="Planned.",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-1",
        score=converted_score(Say.owner_with_a_stranger(), Sureness.NONE, OWNERS_SCORE),
    )
    draft = StorySummaryDraft(
        outside=False,
        score=converted_score(ADDS_NO_ONE, LOWERS_NOTHING, OWNERS_SCORE),
    )
    # ADR-0417 §9's note: a person at none comes back a stranger through the conversion.
    assert (note.say, note.level) == (Say.a_stranger(), Sureness.NONE)
    assert (draft.say, draft.level) == (ADDS_NO_ONE, LOWERS_NOTHING)
