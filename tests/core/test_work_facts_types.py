"""Who sent an input, and a work's three facts, as ``core`` types hold them (ADR-0368 §2).

``InputSender`` is who sent an input or a message (ADR-0366 §4:1, §5:6; ADR-0368 §2:6);
``WorkFacts`` with ``WorkFor`` and ``WorkAuthority`` are the three facts (§2:1 to §2:3).
Each value the decision names is expressible, a group, several senders, an unidentified
sender, an author in advance and no one among them, and each shape the decision rules out
is refused. The trigger, its messages and a joined input record senders as ADR-0368 §2:6
places them, and a processing record its facts and, through its joined inputs, the facts
as they stand.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    AuthorityKind,
    ChannelContext,
    ChannelIdentity,
    EpisodeProcessingRecord,
    InputSender,
    JoinedInput,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    Sureness,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    WorkForKind,
    canonical_senders,
    said_score,
    senders_level,
)
from ai_assistant.testing.parties import OWNERS_WORDS
from ai_assistant.testing.scores import OWNERS_SAY, messages_level, messages_say

_AT: Final = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:42")
_SAM: Final = "person:sam"

_OWNER: Final = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL)
_NO_LINK: Final = InputSender(person=None, level=Sureness.NONE)


def _message(text: str = "hello", *, sender: InputSender | None = _OWNER) -> RecordedInputMessage:
    return RecordedInputMessage(
        text=text,
        sent_at=_AT,
        party=OWNERS_WORDS[0],
        sender=sender,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )


def _trigger(
    *,
    messages: tuple[RecordedInputMessage, ...] = (),
    senders: tuple[InputSender, ...] = (),
) -> RecordedChannelTrigger:
    return RecordedChannelTrigger(
        target=_LINE,
        channel=_LINE,
        payload=RecordedTextInput(text="hello"),
        context=ChannelContext(),
        reply=None,
        parties=OWNERS_WORDS,
        messages=messages,
        senders=senders,
        score=said_score(messages_say(messages), messages_level(messages)),
    )


# --- who sent it ----------------------------------------------------------------------


def test_a_sender_no_link_ties_is_at_none() -> None:
    """ADR-0366 §5:6: an input that arrived by no link is at none."""
    assert not _NO_LINK.identified
    with pytest.raises(ValidationError, match="at none"):
        InputSender(person=None, level=Sureness.NORMAL)


def test_identified_is_a_person_at_weak_or_above() -> None:
    """ADR-0368 §9:4: established is weak or above; a link lowered to none is not."""
    assert _OWNER.identified
    assert InputSender(person=OWNER_PERSON_ID, level=Sureness.WEAK).identified
    assert not InputSender(person=OWNER_PERSON_ID, level=Sureness.NONE).identified


def test_canonical_senders_names_each_person_once_at_their_lowest() -> None:
    """ADR-0368 §4:1: one entry per person, at the lowest level, people then no person."""
    weak = InputSender(person=OWNER_PERSON_ID, level=Sureness.WEAK)
    sam = InputSender(person=_SAM, level=Sureness.NORMAL)
    assert canonical_senders([_NO_LINK, _OWNER, sam, weak, _NO_LINK]) == (weak, sam, _NO_LINK)
    assert canonical_senders([]) == ()
    assert senders_level([_OWNER, weak]) is Sureness.WEAK
    assert senders_level([]) is None


def test_a_trigger_records_its_senders_beside_its_author() -> None:
    """ADR-0368 §2:6: on the trigger, canonical, and exactly its messages' where it
    records messages."""
    held = _trigger(messages=(_message(), _message("again")), senders=(_OWNER,))
    assert held.senders == (_OWNER,)
    assert _trigger().senders == ()
    with pytest.raises(ValidationError, match="exactly its messages"):
        _trigger(messages=(_message(),), senders=())
    with pytest.raises(ValidationError, match="each person once"):
        _trigger(senders=(_NO_LINK, _OWNER))
    with pytest.raises(ValidationError, match="all record their sender"):
        _trigger(messages=(_message(), _message(sender=None)), senders=(_OWNER,))


def test_a_trigger_with_no_messages_records_its_senders_alone() -> None:
    """The hub chat's trigger records no messages, so it carries its senders itself."""
    assert _trigger(senders=(_OWNER, _NO_LINK)).senders == (_OWNER, _NO_LINK)


def test_a_joined_input_records_its_messages_senders() -> None:
    """ADR-0368 §2:6: each message of a joined input records its sender, or none does."""
    joined = JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=(_message(),),
        score=said_score(messages_say((_message(),)), messages_level((_message(),))),
    )
    assert joined.senders == (_OWNER,)
    with pytest.raises(ValidationError, match="all record their sender"):
        JoinedInput(
            joined_at=_AT,
            channel=_LINE,
            messages=(_message(), _message(sender=None)),
            score=said_score(
                messages_say((_message(), _message(sender=None))),
                messages_level((_message(), _message(sender=None))),
            ),
        )


# --- when the links could not be read (ADR-0374 §5, §7) ---------------------------------

_UNREAD: Final = InputSender(person=None, level=Sureness.NONE, links_unread=True)
_OWNER_UNREAD: Final = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL, links_unread=True)


def test_a_sender_recorded_before_the_mark_reads_as_one_whose_links_were_read() -> None:
    """ADR-0374 §7: the field defaults to unmarked, so a stored sender without it reads
    as one a read of the links found; the mark is a strict boolean."""
    assert not _OWNER.links_unread
    assert InputSender.model_validate({"person": None, "level": "none"}) == _NO_LINK
    stored = InputSender.model_validate_json(_OWNER_UNREAD.model_dump_json())
    assert stored == _OWNER_UNREAD
    with pytest.raises(ValidationError):
        InputSender.model_validate({"person": None, "level": "none", "links_unread": "yes"})


def test_a_fault_makes_no_one_but_the_owner_anyone() -> None:
    """ADR-0374 §1:2, §2:2, §3:2: a sender set because the links could not be read is no
    identified person, or the owner on the hub's own machine; never anyone else."""
    assert not _UNREAD.identified
    assert _OWNER_UNREAD.identified
    with pytest.raises(ValidationError, match="no one, or the owner"):
        InputSender(person=_SAM, level=Sureness.NORMAL, links_unread=True)
    with pytest.raises(ValidationError, match="at none"):
        InputSender(person=None, level=Sureness.WEAK, links_unread=True)


def test_the_combined_sender_is_marked_where_any_is() -> None:
    """ADR-0374 §5:2: combined per person, marked where any entry naming it is, at the
    lowest level, as before."""
    weak = InputSender(person=OWNER_PERSON_ID, level=Sureness.WEAK)
    assert canonical_senders([_OWNER_UNREAD, weak, _NO_LINK, _UNREAD]) == (
        InputSender(person=OWNER_PERSON_ID, level=Sureness.WEAK, links_unread=True),
        _UNREAD,
    )
    assert canonical_senders([_OWNER, _NO_LINK]) == (_OWNER, _NO_LINK)


def test_the_mark_is_held_alike_on_a_trigger_its_messages_and_a_join() -> None:
    """ADR-0374 §5:1, §5:2 beside ADR-0368 §2:6: a trigger's senders are its messages'
    combined with the mark, and a join's the same; a trigger dropping the mark is refused."""
    messages = (_message(sender=_OWNER), _message("again", sender=_OWNER_UNREAD))
    assert _trigger(messages=messages, senders=(_OWNER_UNREAD,)).senders == (_OWNER_UNREAD,)
    with pytest.raises(ValidationError, match="exactly its messages"):
        _trigger(messages=messages, senders=(_OWNER,))
    joined = JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=messages,
        score=said_score(messages_say(messages), messages_level(messages)),
    )
    assert joined.senders == (_OWNER_UNREAD,)
    with pytest.raises(ValidationError, match="each person once"):
        _trigger(senders=(_OWNER, _OWNER_UNREAD))


# --- the three facts --------------------------------------------------------------------


def test_whom_a_work_is_for_is_a_person_a_group_or_no_one() -> None:
    """ADR-0368 §2:1: each named by its id, and no one by none."""
    assert WorkFor.for_person(OWNER_PERSON_ID).id == OWNER_PERSON_ID
    assert WorkFor(kind=WorkForKind.GROUP, id="group:household").kind is WorkForKind.GROUP
    assert WorkFor.no_one().id is None
    with pytest.raises(ValidationError):
        WorkFor(kind=WorkForKind.PERSON)
    with pytest.raises(ValidationError):
        WorkFor(kind=WorkForKind.NO_ONE, id=OWNER_PERSON_ID)


def test_whose_authority_names_whom_its_kind_names() -> None:
    """ADR-0368 §2:2: its senders, each identified or not; one person in advance; none."""
    several = WorkAuthority(
        kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID, _SAM), unidentified=True
    )
    assert several.carries_a_persons
    assert WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True).carries_a_persons is False
    assert WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(_SAM,)).carries_a_persons
    assert not WorkAuthority.none().carries_a_persons
    for kind, persons, unidentified in (
        (AuthorityKind.SENDERS, (), False),
        (AuthorityKind.IN_ADVANCE, (), False),
        (AuthorityKind.IN_ADVANCE, (OWNER_PERSON_ID, _SAM), False),
        (AuthorityKind.IN_ADVANCE, (_SAM,), True),
        (AuthorityKind.NONE, (_SAM,), False),
        (AuthorityKind.NONE, (), True),
        (AuthorityKind.SENDERS, (_SAM, OWNER_PERSON_ID), False),
        (AuthorityKind.SENDERS, (_SAM, _SAM), False),
    ):
        with pytest.raises(ValidationError):
            WorkAuthority(kind=kind, persons=persons, unidentified=unidentified)


def test_a_work_is_at_the_level_its_senders_allow() -> None:
    """ADR-0368 §4:1, §9:4: an unidentified sender's work is at none, and one carrying only
    identified senders' authority is above it."""
    whom = WorkFor.for_person(OWNER_PERSON_ID)
    anyone = WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True)
    owners = WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,))
    assert WorkFacts(for_whom=whom, authority=anyone, level=Sureness.NONE)
    assert WorkFacts(for_whom=whom, authority=owners, level=Sureness.WEAK)
    assert WorkFacts(for_whom=whom, authority=WorkAuthority.none(), level=Sureness.NORMAL)
    with pytest.raises(ValidationError, match="at none"):
        WorkFacts(for_whom=whom, authority=anyone, level=Sureness.NORMAL)
    with pytest.raises(ValidationError, match="above none"):
        WorkFacts(for_whom=whom, authority=owners, level=Sureness.NONE)


def test_the_record_keeps_the_facts_and_its_joins_the_facts_as_they_stand() -> None:
    """ADR-0368 §2:4: recorded when the work starts, and again when an input joins it."""
    started = WorkFacts(
        for_whom=WorkFor.for_person(OWNER_PERSON_ID),
        authority=WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,)),
        level=Sureness.NORMAL,
    )
    lowered = started.model_copy(update={"level": Sureness.WEAK})
    trigger = _trigger(messages=(_message(),), senders=(_OWNER,))
    record = EpisodeProcessingRecord(
        activation_id="act-1", started_at=_AT, trigger=trigger, facts=started
    )
    assert record.facts_now == started
    joined = record.model_copy(
        update={
            "joined": (
                JoinedInput(
                    joined_at=_AT,
                    channel=_LINE,
                    messages=(_message(),),
                    facts=lowered,
                    score=said_score(messages_say((_message(),)), messages_level((_message(),))),
                ),
                JoinedInput(
                    joined_at=_AT,
                    channel=_LINE,
                    messages=(_message(sender=None),),
                    score=said_score(
                        messages_say((_message(sender=None),)),
                        messages_level((_message(sender=None),)),
                    ),
                ),
            )
        }
    )
    assert joined.facts == started
    assert joined.facts_now == lowered
    assert (
        EpisodeProcessingRecord(activation_id="act-2", started_at=_AT, trigger=trigger).facts_now
        is None
    )
