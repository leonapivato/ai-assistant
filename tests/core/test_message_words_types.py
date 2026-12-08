"""ADR-0420 §6:12: a message's effect record may carry the words it is to send.

``ActivationEffect.text`` is optional and absent by default, set by the code that sends a
message on the record it claims; a call's record never carries it. A record holding none
is stored, dumped and read back exactly as it was before the field.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import ActivationEffect, RecordHome
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import placed_home_stamps

_AT: Final = datetime(2026, 12, 8, 19, 0, tzinfo=UTC)


def _message(**update: object) -> ActivationEffect:
    return ActivationEffect.model_validate(
        {
            "id": "m-1",
            "activation_id": "act-1",
            "round": "round-1",
            "place": "telegram:line",
            "claimed_at": _AT,
            "score": placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
            **update,
        }
    )


def test_a_message_carries_no_words_by_default_and_dumps_none() -> None:
    record = _message()
    assert record.text is None
    assert "text" not in record.model_dump()
    assert "text" not in record.model_dump(mode="json")


def test_a_message_carries_the_words_it_is_to_send() -> None:
    record = _message(text="Saturday is free too.")
    assert record.text == "Saturday is free too."
    assert ActivationEffect.model_validate_json(record.model_dump_json()) == record


def test_a_call_carries_no_words() -> None:
    with pytest.raises(ValidationError, match="carries no words"):
        _message(
            place=None,
            capability="book_stay",
            values_digest="a" * 64,
            decision_id="d-1",
            text="booked",
        )


def test_words_with_no_utf8_encoding_are_refused() -> None:
    with pytest.raises(ValidationError):
        _message(text="\ud800")
