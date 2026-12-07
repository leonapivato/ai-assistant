"""What a channel kind declares, in code, and how a recorded place is read (ADR-0323 §9).

The Telegram kind is the first declared in code, so its shape is the general one: a
field per row of ADR-0292's table. Its admission rows are ``core``'s register, read and
never restated. A message's place is ``<channel type>:<instance id>``, and whether a
recorded place is one where the user is established is read from it, so authorizing
names no channel (§4:5, §4:8).
"""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime
from typing import Final

import pytest

from ai_assistant.core.channel_validation import declared_input
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ApprovalGiver,
    ChannelIdentity,
    ClaimedAuthor,
    RecordedInputMessage,
    SupportHolder,
    said_score,
)
from ai_assistant.orchestration.channel_kinds import (
    Audience,
    WindowSource,
    asked_on_a_card,
    card_name,
    card_places,
    place_of,
)
from ai_assistant.orchestration.conversations import conversation_channel
from ai_assistant.orchestration.telegram import (
    TELEGRAM,
    TELEGRAM_DESCRIPTION,
    line_channel,
)
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import OWNERS_SAY

_AT: Final = datetime(2026, 10, 28, 9, tzinfo=UTC)


def test_a_place_is_its_channel_type_then_its_instance() -> None:
    assert place_of(conversation_channel("c-1")) == "conversation:c-1"
    assert place_of(line_channel("conn-1", 42)) == "telegram:conn-1/42"


def test_the_telegram_kind_declares_what_its_table_states() -> None:
    """§9:1: each row in the ADR-0292 clause it names."""
    assert TELEGRAM.channel_type == "telegram"
    assert TELEGRAM.window is WindowSource.EPISODES
    assert TELEGRAM.audience is Audience.PRIVATE
    assert TELEGRAM.text_only
    assert TELEGRAM.message_limit == 4096
    assert TELEGRAM.push_filter is None
    assert TELEGRAM.description == TELEGRAM_DESCRIPTION
    assert "plain text" in TELEGRAM.description
    assert TELEGRAM.sent_by_a_person
    assert TELEGRAM.approval_giver is ApprovalGiver.USER_THROUGH_TELEGRAM


def test_the_kind_reads_its_parties_per_input_from_cores_register() -> None:
    """ADR-0351 §3:1: the line's message is the owner's, a forward its sender's, claimed."""
    line = line_channel("conn-1", 42)
    typed = RecordedInputMessage(
        text="hi",
        sent_at=_AT,
        sender=OWNER_SENDER,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    forwarded = RecordedInputMessage(
        text="see you",
        sent_at=_AT,
        forwarded_from=ClaimedAuthor(name="Sam", account_id=7),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    assert TELEGRAM.input_parties(line, (typed,)) == declared_input(line, (typed,))
    parties, (message,) = TELEGRAM.input_parties(line, (forwarded,))
    assert parties == (SupportHolder.source("7", claimed=True),)
    assert message.party == parties[0]
    with pytest.raises(ValueError, match="its own channels"):
        TELEGRAM.input_parties(conversation_channel("c-1"), (typed,))


def test_a_kind_no_person_sends_on_gives_no_approval() -> None:
    with pytest.raises(ValueError, match="a person sends on"):
        dataclasses.replace(TELEGRAM, channel_type="informational_event")


def test_a_window_says_how_many_items_it_holds_and_none_says_none() -> None:
    with pytest.raises(ValueError, match="how many items"):
        dataclasses.replace(TELEGRAM, window=WindowSource.NONE)
    with pytest.raises(ValueError, match="at least one item"):
        dataclasses.replace(TELEGRAM, window_items=0)


def test_the_lines_channel_is_keyed_by_its_connection_and_its_chat() -> None:
    """§2:3: a changed account, or a new bot for the same account, is a new place."""
    one = line_channel("conn-1", 42)
    assert one == ChannelIdentity(channel_type="telegram", instance_id="conn-1/42")
    assert line_channel("conn-2", 42) != one
    assert line_channel("conn-1", 43) != one


# --- ADR-0408 §3:6, §3:7, §4:1: a text asked on a card ---------------------------------


def test_a_card_names_a_place_by_its_kinds_words_for_a_person() -> None:
    """§4:1: the card's own "Asked ..." words without their preposition, never the place's
    identifier; none for a kind that declares none."""
    assert card_name("telegram:abc") == "Telegram"
    assert card_name("conversation:c1") == "the hub chat"
    assert card_name("event:board") is None
    assert card_name("no place") is None


def test_only_a_one_place_kind_that_takes_text_and_is_named_may_be_asked_into() -> None:
    """§3:6, §3:7: the line's chat may; the hub chat's conversations, a kind with no text
    and a kind with no name for a person never do."""
    assert asked_on_a_card("telegram:abc")
    assert not asked_on_a_card("conversation:c1")
    assert not asked_on_a_card("task_scheduler:schedule")
    assert not asked_on_a_card("event:board")


def test_a_place_is_asked_into_only_where_it_is_the_one_place_of_its_kind() -> None:
    """§3:6: two places of one kind would read alike on a card, so neither is asked into."""
    assert card_places(["conversation:c1", "telegram:abc", "account:mail"]) == {"telegram:abc"}
    assert card_places(["telegram:abc", "telegram:def"]) == frozenset()
    assert card_places(["telegram:abc", "telegram:abc"]) == {"telegram:abc"}
