"""Whose authority a work would carry, which the offer's ceiling reads (ADR-0397 §2:3, §2:7).

A forward's and a relayed input's carry their author's, and the built facts and readers now
read them so too, the count mode's readings having left with lane Q2c (ADR-0441 §8:1,
ADR-0439 §10:2). The worked-out check's own functions, whom it ran for, its join and its
event, left with the counting arm (ADR-0418 §10:3), and their tests with them.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    AuthorityKind,
    CallKind,
    ChannelIdentity,
    ChannelInput,
    CheckedFor,
    ClaimedAuthor,
    InputSender,
    JoinedInput,
    KindTable,
    RecordedInputMessage,
    Row,
    Sureness,
    TextChannelPayload,
    Viewers,
    WholeTextReply,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    said_score,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.say_check import (
    WouldCarry,
    would_carry,
)
from ai_assistant.orchestration.work_facts import (
    check_runs_for,
    found_requesters,
    persons_authority,
    started,
)
from ai_assistant.testing.scores import OWNERS_SAY, messages_level, messages_say

if TYPE_CHECKING:
    from ai_assistant.orchestration.activation_state import ActivationState

_AT: Final = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:424242")
_CHAT: Final = "conversation:chat-1"
_ACCOUNT: Final = "account:conn-a"
_OWNER: Final = InputSender(speaker=OWNER_PERSON_ID)
_UNIDENTIFIED: Final = InputSender(speaker=UNKNOWN)
_SAM: Final = ClaimedAuthor(name="Sam", account_id=777)


def _row(kind: CallKind, subject: object, threshold: Sureness | None, number: int) -> Row:
    return Row.model_validate(
        {
            "id": f"row:{kind.capability}-{number}",
            "kind": kind,
            "subject": subject,
            "threshold": threshold,
            "made_by": HUB_ENTITY_ID,
            "made_at": _AT,
        }
    )


def _kind_table(
    capability: str,
    default: Sureness | None,
    *,
    unknown_may: bool = False,
    own: Sureness | None = None,
    name: str = "any",
) -> KindTable:
    """A kind's table: the default row at ``default``, Unknown's row, and the owner's own."""
    kind = CallKind(capability=capability, name=name)
    rows: list[Row] = []
    if own is not None:
        rows.append(_row(kind, OWNER_PERSON_ID, own, 1))
    if default is not None:
        rows.append(_row(kind, ANY_KNOWN_SPEAKER, default, 2))
    if unknown_may:
        rows.append(_row(kind, UNKNOWN, None, 3))
    return KindTable(kind=kind, rows=tuple(rows), audience=Viewers.no_one())


#: A look-up's kind, as every look-up's starts: anyone (ADR-0418 §3's table).
_LOOKUP: Final = _kind_table("lookup", Sureness.WEAK, unknown_may=True)
#: A write's kind, at weak: a person's, Unknown may not (ADR-0415 §5:11).
_WRITE: Final = _kind_table("book", Sureness.WEAK)
#: An email's kind, at confirmed (ADR-0415 §5:1).
_EMAIL: Final = _kind_table("send_email", Sureness.CONFIRMED)
#: A booking's kind holding the owner's own row alone, at weak.
_OWNERS_BOOK: Final = _kind_table("book", None, own=Sureness.WEAK)
#: A reply's kind, and a text to a contact's, as each starts (ADR-0415 §5:7, §5:8).
_REPLY: Final = _kind_table("send_text", Sureness.WEAK, unknown_may=True, name="reply")
_TO_CONTACT: Final = _kind_table("send_text", Sureness.NORMAL, name="to_contact")

_OWNERS: Final = WouldCarry(persons=(OWNER_PERSON_ID,))


def _now() -> datetime:
    return _AT


def _message(sender: InputSender, *, forwarded: bool = False) -> RecordedInputMessage:
    return RecordedInputMessage(
        text="see this",
        sent_at=_AT,
        position=7,
        forwarded_from=_SAM if forwarded else None,
        sender=sender,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )


def _on_the_line(*messages: RecordedInputMessage) -> ActivationState:
    """A line message, admitted as the engine admits one."""
    return admit_channel(
        ChannelInput(target=_LINE, payload=TextChannelPayload(text="see this")),
        WholeTextReply(),
        clock=_now,
        id_factory=lambda: "60f3c223-6a54-4b06-aab8-4fc397c3d43b",
        messages=messages,
    )


def _joining(sender: InputSender, *, forwarded: bool = False) -> JoinedInput:
    messages = _on_the_line(_message(sender, forwarded=forwarded)).trigger.messages
    return JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=messages,
        score=said_score(messages_say(messages), messages_level(messages)),
    )


# --- whose authority a work would carry (§2:3, §2:7) ---------------------------------------


def test_the_owners_own_words_would_carry_what_their_facts_carry() -> None:
    state = _on_the_line(_message(_OWNER))
    assert would_carry(state.work_facts, state.trigger, state.joined) == _OWNERS


def test_a_forward_would_carry_its_authors_authority_and_so_do_the_built_facts() -> None:
    """§2:3: ``started`` records the author's authority too, and the readers built on it
    read it: the count mode's reading of a forward as carrying none ended with the check's
    swap (ADR-0441 §8:1, ADR-0439 §10:2). On ``main`` a work admitted counting recorded none,
    and ``persons_authority`` read none."""
    state = _on_the_line(_message(_OWNER, forwarded=True))
    assert state.work_facts is not None
    assert state.work_facts.authority.persons == (OWNER_PERSON_ID,)
    assert started(state.trigger, found_requesters(state.trigger)) == state.work_facts
    assert persons_authority(state.work_facts, state.held_senders) == OWNER_PERSON_ID
    assert would_carry(state.work_facts, state.trigger, state.joined) == _OWNERS


def test_a_relayed_input_would_carry_its_authors_authority() -> None:
    """§2:7: a relay mark changes no fact (ADR-0368 §2:4), and no reader here reads it: the
    count mode's reading of a relayed input as carrying none ended with the check's swap
    (ADR-0441 §8:1). On ``main`` ``persons_authority`` and ``check_runs_for`` were handed the
    mark and read none, for no one."""
    state = _on_the_line(_message(_OWNER))
    facts = state.work_facts
    assert persons_authority(facts, state.held_senders) == OWNER_PERSON_ID
    assert check_runs_for(facts, own_input=True) == (
        CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
    )
    assert would_carry(facts, state.trigger, state.joined) == _OWNERS


def test_an_unidentified_senders_forward_would_carry_an_unidentified_senders() -> None:
    state = _on_the_line(_message(_UNIDENTIFIED, forwarded=True))
    assert would_carry(state.work_facts, state.trigger, ()) == WouldCarry(unidentified=True)


def test_a_join_keeps_the_authority_only_where_the_joining_inputs_is_the_same() -> None:
    """ADR-0368 §2:5 as ``joined`` reads it, a forward joining read as its author's."""
    owners = _on_the_line(_message(_OWNER))
    none = WorkFacts(
        for_whom=WorkFor.for_person(OWNER_PERSON_ID),
        authority=WorkAuthority.none(),
        level=Sureness.NORMAL,
    )
    forward = (_joining(_OWNER, forwarded=True),)
    assert would_carry(none, owners.trigger, forward) == _OWNERS
    stranger = (_joining(_UNIDENTIFIED),)
    assert would_carry(none, owners.trigger, stranger) == WouldCarry()


def test_a_work_with_no_facts_or_no_sender_would_carry_none() -> None:
    approval = admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=_now,
        id_factory=lambda: "60f3c223-6a54-4b06-aab8-4fc397c3d43b",
    )
    # ADR-0439 §5:1: an approval's input with no tap has Unknown as its requester,
    # unidentified. Test-only: an expiry starts no work in production (ADR-0403 §2:1).
    assert would_carry(approval.work_facts, approval.trigger, ()) == WouldCarry(unidentified=True)
    assert would_carry(None, approval.trigger, ()) == WouldCarry()


def test_a_tasks_work_would_carry_its_authors_authority_in_advance() -> None:
    state = _on_the_line(_message(_OWNER))
    in_advance = WorkFacts(
        for_whom=WorkFor.for_person(OWNER_PERSON_ID),
        authority=WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)),
        level=Sureness.NORMAL,
    )
    assert would_carry(in_advance, state.trigger, ()) == _OWNERS
