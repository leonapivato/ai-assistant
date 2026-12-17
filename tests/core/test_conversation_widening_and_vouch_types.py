"""The shapes the conversation store's widening and vouch exchange (ADR-0458 §3, PW-a1).

``ViewersAdded`` with its kind and refusal (§7:2), ``VouchRefusal`` and ``MessageVouch``
(§6:8), a message's vouch as a ``TranscriptMessage`` carrying ``vouched_from`` (§6:2), and
``ConversationExport`` carrying the vouches beside their originals at its label 12 (§7:5).
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    Conversation,
    ConversationExport,
    ExportedMessage,
    MessageAuthor,
    MessageVouch,
    RecordHome,
    TranscriptMessage,
    TranscriptPage,
    ViewersAdded,
    ViewersAddedKind,
    ViewersRefusal,
    VouchRefusal,
    vouched,
)
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_STAMPS, STRANGERS_STAMPS

_NOW = datetime(2026, 12, 16, tzinfo=UTC)


def _message(position: int = 1, **overrides: object) -> TranscriptMessage:
    return TranscriptMessage.model_validate(
        {
            "conversation_id": "c-1",
            "position": position,
            "written_at": _NOW,
            "author": MessageAuthor.ASSISTANT,
            "text": "hello",
            "score": OWNERS_STAMPS,
        }
        | overrides
    )


def _conversation() -> Conversation:
    return Conversation(
        id="c-1",
        started_at=_NOW,
        last_active_at=_NOW,
        home=RecordHome.owners(),
        placement=OWNERS_SCORE,
    )


def test_the_answers_shapes_are_section_3s() -> None:
    """ADR-0458 §3's rows, by their members: closed enumerations of these values alone."""
    assert [one.value for one in ViewersAddedKind] == ["changed", "already_held", "refused"]
    assert [one.value for one in ViewersRefusal] == ["no_such_record", "no_holder_named"]
    assert [one.value for one in VouchRefusal] == [
        "no_such_record",
        "already_vouched",
        "a_vouch",
        "no_longer_due",
        "being_retried",
    ]


@pytest.mark.parametrize(
    ("kind", "refusal", "valid"),
    [
        (ViewersAddedKind.CHANGED, None, True),
        (ViewersAddedKind.ALREADY_HELD, None, True),
        (ViewersAddedKind.REFUSED, ViewersRefusal.NO_SUCH_RECORD, True),
        (ViewersAddedKind.REFUSED, None, False),
        (ViewersAddedKind.CHANGED, ViewersRefusal.NO_HOLDER_NAMED, False),
    ],
)
def test_a_widenings_answer_carries_a_refusal_exactly_where_it_refused(
    kind: ViewersAddedKind, refusal: ViewersRefusal | None, *, valid: bool
) -> None:
    """ADR-0458 §7:2."""
    if valid:
        assert ViewersAdded(kind=kind, refusal=refusal).refusal is refusal
        return
    with pytest.raises(ValidationError):
        ViewersAdded(kind=kind, refusal=refusal)


def test_a_vouch_answers_with_the_vouch_or_its_refusal_never_both() -> None:
    """ADR-0458 §3, §6:2: exactly one of the two, the vouch carrying ``vouched_from``."""
    vouch = _message(vouched_from=1)
    assert MessageVouch(vouch=vouch).vouch == vouch
    assert MessageVouch(refusal=VouchRefusal.ALREADY_VOUCHED).vouch is None
    for fields in (
        {},
        {"vouch": vouch, "refusal": VouchRefusal.NO_SUCH_RECORD},
        {"vouch": _message()},
    ):
        with pytest.raises(ValidationError):
            MessageVouch.model_validate(fields)


def test_a_vouch_keeps_its_originals_position_and_an_entry_dumps_as_before() -> None:
    """ADR-0458 §6:2: ``vouched_from`` is the original's position, the vouch's own too; an
    entry carries none and dumps with no such member, so every frame carrying one is as it
    was; a vouch dumps it and reads it back."""
    with pytest.raises(ValidationError):
        _message(2, vouched_from=1)
    entry = _message()
    assert "vouched_from" not in entry.model_dump()
    assert "vouched_from" not in entry.model_dump(mode="json")
    page = TranscriptPage(conversation_id="c-1", entries=(entry,), as_of=1)
    assert "vouched_from" not in page.model_dump_json()
    vouch = _message(score=vouched(STRANGERS_STAMPS, OWNER_PERSON_ID), vouched_from=1)
    dumped = vouch.model_dump(mode="json")
    assert dumped["vouched_from"] == 1
    assert TranscriptMessage.model_validate(dumped) == vouch


def test_an_exported_message_is_an_entry_never_a_vouch() -> None:
    """ADR-0458 §7:1: the export's messages are entries; a vouch is carried apart."""
    with pytest.raises(ValidationError):
        ExportedMessage.model_validate(_message(vouched_from=1).model_dump())


def test_the_export_carries_each_vouch_once_beside_its_original() -> None:
    """ADR-0458 §7:5: at label 12, a vouch carried with no original, twice, or with no
    ``vouched_from`` is refused; one beside its original is carried."""
    original = ExportedMessage.model_validate(_message().model_dump())
    vouch = _message(vouched_from=1)
    exported = ConversationExport(
        exported_at=_NOW,
        conversations=(_conversation(),),
        messages=(original,),
        vouches=(vouch,),
    )
    assert exported.schema_version == 12
    assert ConversationExport.model_validate(exported.model_dump(mode="json")) == exported
    for vouches in ((_message(2, vouched_from=2),), (vouch, vouch), (_message(),)):
        with pytest.raises(ValidationError):
            ConversationExport(
                exported_at=_NOW,
                conversations=(_conversation(),),
                messages=(original,),
                vouches=vouches,
            )
