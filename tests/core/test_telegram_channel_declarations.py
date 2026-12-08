"""The ``telegram`` channel type's declarations in ``core`` (ADR-0323 §4, §15's first rows).

Its input's parties are declared per input — a forward's original sender, claimed, for
an input that takes in a forward, the owner otherwise (§4:11, ADR-0351 §3:1); it is a
type whose kind establishes the user as an author in its places, as the hub chat's is
(§4:8); and it is admitted by its reader in the hub alone, never by ``receive``'s
dispatch table (§4:1, §4:3). The
recorded input keeps each message it took in, dated, with a forward's sender claimed
(§4:10, §5:4).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.channel_validation import (
    arrived_message_score,
    declared_input,
    sent_by_a_person,
    snapshot,
)
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ApprovalGiver,
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    ClaimedAuthor,
    NewConversation,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    Sureness,
    TextChannelPayload,
    Viewers,
    WholeTextReply,
    parties_are_outside,
    parties_are_persons_own,
    said_score,
)
from ai_assistant.testing.parties import OWNER_SENDER, OWNERS_WORDS, line_input
from ai_assistant.testing.scores import OWNERS_SAY, messages_level, messages_say

LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-0001/424242")
AT: Final = datetime(2026, 10, 17, 9, 0, tzinfo=UTC)


_TYPED: Final = RecordedInputMessage(
    text="ok",
    sent_at=AT,
    position=1,
    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
)
_FORWARDED: Final = RecordedInputMessage(
    text="see you",
    sent_at=AT,
    position=2,
    forwarded_from=ClaimedAuthor(name="Sam"),
    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
)


def test_the_lines_parties_are_declared_per_input() -> None:
    """§4:11, ADR-0351 §3:1, §3:2: its sender's words for an input taking in no forward,
    the owner's where the owner's link sent it, and outside for one that does."""
    typed, _ = declared_input(LINE, (_TYPED.model_copy(update={"sender": OWNER_SENDER}),))
    forwarded, _ = declared_input(LINE, (_FORWARDED,))
    assert typed == OWNERS_WORDS
    assert parties_are_persons_own(typed)
    assert parties_are_outside(forwarded)


@pytest.mark.parametrize(
    "target",
    [NewConversation(), ChannelIdentity(channel_type="informational_event", instance_id="x")],
)
def test_a_kind_taking_in_no_forward_declares_no_party_for_one(
    target: NewConversation | ChannelIdentity,
) -> None:
    with pytest.raises(ValueError, match="takes in no forward"):
        declared_input(target, (_FORWARDED,))


def test_the_kinds_a_person_sends_on_are_the_chat_and_the_line() -> None:
    """ADR-0366 §4:1: a person sends on the hub chat and the line by an account; no other."""
    assert sent_by_a_person("conversation")
    assert sent_by_a_person("telegram")
    assert not sent_by_a_person("informational_event")
    assert not sent_by_a_person("email")


@pytest.mark.parametrize("reply", [None, WholeTextReply()], ids=["no-reply", "whole-text"])
def test_receive_admits_no_telegram_input(reply: WholeTextReply | None) -> None:
    """§4:1, §4:3: only the line's reader establishes the user, so no caller injects one."""
    supplied = ChannelInput(target=LINE, payload=TextChannelPayload(text="yes, do it"))
    with pytest.raises(ValueError, match="unsupported channel"):
        snapshot(supplied, reply)


def test_the_line_has_its_own_approval_giver() -> None:
    """§4:9: added beside the hub chat's, never renaming it; ADR-0361 §4:9 adds the taps'."""
    assert {one.value for one in ApprovalGiver} == {
        "user_through_hub_chat",
        "user_through_telegram",
        "user_tap_on_telegram_card",
        "user_tap_on_hub_panel",
    }


def _trigger(*messages: RecordedInputMessage) -> RecordedChannelTrigger:
    return RecordedChannelTrigger(
        target=LINE,
        channel=LINE,
        payload=RecordedTextInput(text="\n\n".join(one.text for one in messages)),
        context=ChannelContext(),
        reply=WholeTextReply(),
        # ADR-0351 §2:6: an input of messages carries their parties, as the line
        # declares each.
        parties=line_input(messages)[0],
        messages=line_input(messages)[1],
        score=said_score(
            messages_say(line_input(messages)[1]), messages_level(line_input(messages)[1])
        ),
    )


def test_the_recorded_input_keeps_each_message_dated_with_a_forwards_sender() -> None:
    """§4:10, §5:4: separate and dated in the episode, a forward's author claimed."""
    forwarded = RecordedInputMessage(
        text="Lunch?",
        sent_at=AT,
        position=7,
        forwarded_from=ClaimedAuthor(name="Sam", account_id=77),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    own = RecordedInputMessage(
        text="Is that ok?",
        sent_at=AT,
        position=8,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )

    trigger = _trigger(forwarded, own)
    again = RecordedChannelTrigger.model_validate_json(trigger.model_dump_json())

    assert again == trigger
    assert again.messages[0].forwarded_from == ClaimedAuthor(name="Sam", account_id=77)


def test_a_trigger_recording_no_messages_reads_as_before() -> None:
    """A channel that records none leaves them empty, and a stored trigger reads whole."""
    stored: dict[str, object] = {
        "kind": "channel_input",
        "target": {"kind": "channel", "channel_type": "conversation", "instance_id": "c"},
        "channel": None,
        "payload": {"modality": "text", "text": "hi"},
        "context": {"history": [], "reply_to": None},
        "reply": {"kind": "whole_text"},
        "parties": [{"kind": "person", "identifier": "person:owner"}],
        # A trigger stores its score from ADR-0417's format step (§6, §9:1).
        "score": said_score(OWNERS_SAY, Sureness.NORMAL).model_dump(mode="json"),
    }
    assert RecordedChannelTrigger.model_validate(stored).messages == ()


def test_a_recorded_message_refuses_a_naive_time_and_an_unknown_field() -> None:
    with pytest.raises(ValidationError):
        RecordedInputMessage(
            text="hi",
            sent_at=datetime(2026, 1, 1),  # noqa: DTZ001 — the naive time refused
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        )
    with pytest.raises(ValidationError):
        RecordedInputMessage.model_validate({"text": "hi", "sent_at": AT, "author": "me"})


def test_a_message_s_arrival_viewers_naming_a_group_are_refused() -> None:
    """ADR-0417 §3:7 (the review's architecture 11 on tree ``15fa636afaf0``): a stamp's
    viewers name no group, and only the identity store can name its members, so the code
    that fixes the stamp names them first, outside ``core``; viewers still naming one are
    refused here, never cut."""
    group = "group:" + "d" * 32
    with pytest.raises(ValueError, match="name no group"):
        arrived_message_score(
            OWNER_SENDER, Sureness.NORMAL, None, Viewers.named(("person:owner", group))
        )
    held = arrived_message_score(
        OWNER_SENDER, Sureness.NORMAL, None, Viewers.named(("person:owner",))
    )
    assert [one.viewers for one in held.stamps] == [Viewers.named(("person:owner",))]
