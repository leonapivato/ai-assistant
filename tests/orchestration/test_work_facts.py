"""Who sent an input, each work's three facts, and what the readers read of them.

Every input today's hub takes is admitted here as the engine admits it
(``admit_channel``), its sender found as its reader finds it (``sender_of``) over the
canonical identity store, holding the owner's accounts as the hub's start links them.
For each, the facts recorded (ADR-0368 §2, §3), and what every reader then reads of
them (§9:1, §9:5): whether the work is a person's (``persons_work``) and whose
authority it carries (``persons_authority``). An owner's message on the hub chat and on
the line is the owner's work carrying their authority, as before; a forward, an event a
connected source pushes, a task's occurrence and an approval's outcome are the owner's
work carrying none, as before; a message by an account no link ties, or by a link the
owner lowered to Unknown, is no person's work and carries no one's authority. Nothing a
message says counts (ADR-0366 §4:2), and no channel type decides any of it. The values
no input of today's hub produces, a group, several senders and no one, are held
expressible, by the rule that would record them.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, cast

import pytest
from structlog.testing import capture_logs

from ai_assistant.core.channel_validation import arrived_message_score
from ai_assistant.core.errors import IdentityStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    AuthorityKind,
    ChannelIdentity,
    ChannelInput,
    ClaimedAuthor,
    DueNow,
    InputSender,
    JoinedInput,
    NewConversation,
    RecordedInputMessage,
    RecordHome,
    ScheduledOccurrence,
    ScheduledTask,
    SupportHolder,
    Sureness,
    TextChannelPayload,
    Viewers,
    WholeTextReply,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    WorkForKind,
    converted_score,
    said_score,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.channel_kinds import place_of
from ai_assistant.orchestration.task_scheduler import SCHEDULE
from ai_assistant.orchestration.work_facts import (
    HUB_MACHINE,
    LINKS_UNREAD,
    NO_LINK,
    ReadSender,
    authority_persons,
    chat_account,
    found_requesters,
    line_account,
    met_connection,
    persons_authority,
    persons_work,
    sender_of,
    senders_of,
    source_home,
    started,
    work_home,
)
from ai_assistant.testing import OWNERS_SCORE, FakeIdentityStore
from ai_assistant.testing.scores import OWNERS_SAY, messages_level, messages_say

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.protocols import IdentityStore
    from ai_assistant.core.types import Link, Score, Speaker
    from ai_assistant.orchestration.activation_state import ActivationState

_AT: Final = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)
_ID: Final = "60f3c223-6a54-4b06-aab8-4fc397c3d43b"

#: The owner's Telegram account, and the line's chat with it.
_TELEGRAM_ID: Final = 424242
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id=f"conn-1:{_TELEGRAM_ID}")
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="chat-1")
_EVENT: Final = ChannelIdentity(channel_type="informational_event", instance_id="calendar")

#: A device the owner admitted, and one nobody linked.
_PHONE: Final = "device-phone"
_STRANGER: Final = "device-stranger"

_OWNER_READ: Final = ReadSender(InputSender(speaker=OWNER_PERSON_ID), Sureness.NORMAL)
_OWNER: Final = _OWNER_READ.sender
_OWNERS_WORK: Final = WorkFor.for_person(OWNER_PERSON_ID)
_OWNERS_AUTHORITY: Final = WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,))


def _identities() -> FakeIdentityStore:
    """The owner's accounts as the hub's start links them: the line's and a device."""
    return FakeIdentityStore(
        configured=[
            Account(kind="telegram", identifier=str(_TELEGRAM_ID)),
            Account(kind="conversation", identifier=_PHONE),
        ],
        now=lambda: _AT,
    )


def _admitted(  # noqa: PLR0913 — one knob per thing an admission takes
    target: ChannelIdentity | NewConversation,
    text: str = "what's on today?",
    *,
    reply: bool = True,
    messages: Sequence[RecordedInputMessage] = (),
    senders: Sequence[ReadSender] = (),
    carries_outside_mark: bool = False,
    task: ScheduledTask | None = None,
) -> ActivationState:
    return admit_channel(
        ChannelInput(target=target, payload=TextChannelPayload(text=text)),
        WholeTextReply() if reply else None,
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        messages=messages,
        senders=senders,
        carries_outside_mark=carries_outside_mark,
        task=task,
    )


async def _chat(device: str, text: str = "what's on today?") -> ActivationState:
    """A hub chat message written from ``device``, admitted as the chat's reader does."""
    sender = await sender_of(_identities(), chat_account(device), stage="chat_reader")
    return _admitted(NewConversation(), text, senders=(sender,))


async def _line(
    text: str = "what's on today?",
    *,
    forwarded_from: ClaimedAuthor | None = None,
    identities: FakeIdentityStore | None = None,
) -> ActivationState:
    """A line message, its sender found as the line's reader finds it."""
    store = _identities() if identities is None else identities
    read = await sender_of(store, line_account(_TELEGRAM_ID), stage="telegram_reader")
    message = RecordedInputMessage(
        text=text,
        sent_at=_AT,
        position=7,
        forwarded_from=forwarded_from,
        sender=read.sender,
        score=_arrived(read, forwarded_from),
    )
    return _admitted(_LINE, text, messages=(message,))


def _arrived(read: ReadSender | None, forwarded_from: ClaimedAuthor | None = None) -> Score:
    """A message's score as its reader stamps it: its sender at the link's level."""
    if read is None:
        return arrived_message_score(None, None, forwarded_from, Viewers.anyone())
    return arrived_message_score(read.sender, read.sureness, forwarded_from, Viewers.anyone())


def _facts(state: ActivationState) -> WorkFacts:
    assert state.started_facts is not None
    return state.started_facts


def _reads(state: ActivationState) -> tuple[str | None, str | None]:
    """Whose work every reader reads it as, and whose authority (ADR-0368 §9:5, §9:1)."""
    senders = state.held_senders
    return persons_work(state.work_facts, senders), persons_authority(state.work_facts, senders)


#: The owner's work, carrying the owner's authority: what an owner's own message was
#: and stays.
_THE_OWNERS: Final = (OWNER_PERSON_ID, OWNER_PERSON_ID)
#: The owner's work, carrying no one's authority: a forward's, an event's, a task's.
_FOR_THE_OWNER: Final = (OWNER_PERSON_ID, None)
#: No person's work, carrying no one's authority: an unidentified sender's.
_NO_ONES: Final = (None, None)


# --- who sent it ------------------------------------------------------------------------


async def test_a_linked_account_sends_as_its_person_at_its_links_level() -> None:
    """ADR-0366 §4:1, §5:3: the person a standing link names, at the kind's most."""
    store = _identities()
    assert await sender_of(store, chat_account(_PHONE), stage="t") == _OWNER_READ
    assert await sender_of(store, line_account(_TELEGRAM_ID), stage="t") == _OWNER_READ


async def test_an_account_no_link_ties_sends_as_no_one_at_none() -> None:
    """ADR-0366 §4:1, §5:6: no link, no identified person, at none."""
    store = _identities()
    assert await sender_of(store, chat_account(_STRANGER), stage="t") == NO_LINK
    assert await sender_of(store, line_account(1), stage="t") == NO_LINK
    assert await sender_of(store, None, stage="t") == NO_LINK
    assert await sender_of(None, None, stage="t") == NO_LINK
    assert chat_account(None) is None
    assert line_account(None) is None


async def test_a_lowering_lowers_the_sender_and_an_ended_link_ties_nothing() -> None:
    """ADR-0366 §5:5: a standing lowering sets the level; an ended link ties nothing."""
    store = _identities()
    link = await store.find_link(Account(kind="telegram", identifier=str(_TELEGRAM_ID)))
    assert link is not None
    lowered = await store.lower(link.id, Sureness.WEAK, by=OWNER_PERSON_ID)
    weak = await sender_of(store, line_account(_TELEGRAM_ID), stage="t")
    assert weak == ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
    assert lowered.record_id is not None
    await store.withdraw_lowering(lowered.record_id, by=OWNER_PERSON_ID)
    assert await sender_of(store, line_account(_TELEGRAM_ID), stage="t") == _OWNER_READ
    await store.end_link(link.id)
    assert await sender_of(store, line_account(_TELEGRAM_ID), stage="t") == NO_LINK


async def test_a_store_that_cannot_be_read_reads_no_link_and_says_so() -> None:
    """ADR-0374 §2:1 to §2:3, §5:1, §5:4: a fault is logged under a fixed event name with
    the reader and the reason alone, and the message is an unidentified sender's, at none,
    marked: never read as a link."""

    class _Broken:
        async def find_link(self, account: Account) -> Link | None:
            raise IdentityStoreError("unreadable")

    broken = cast("IdentityStore", _Broken())
    with capture_logs() as logs:
        found = await sender_of(broken, chat_account(_PHONE), stage="chat_reader")
        on_the_line = await sender_of(broken, line_account(_TELEGRAM_ID), stage="telegram_reader")
    assert found == on_the_line == LINKS_UNREAD
    assert found == ReadSender(InputSender(speaker=UNKNOWN, links_unread=True))
    assert logs == [
        {
            "event": "input_sender_unread",
            "reader": "chat_reader",
            "reason": "identity_store",
            "log_level": "warning",
        },
        {
            "event": "input_sender_unread",
            "reader": "telegram_reader",
            "reason": "identity_store",
            "log_level": "warning",
        },
    ]


async def test_each_account_is_read_once_for_every_message_it_sent() -> None:
    """The reader's messages share an account; the store is asked once for each."""
    asked: list[Account] = []

    held = FakeIdentityStore(configured=[Account(kind="conversation", identifier=_PHONE)])

    class _Counting:
        async def find_link(self, account: Account) -> Link | None:
            asked.append(account)
            return await held.find_link(account)

    found = await senders_of(
        cast("IdentityStore", _Counting()),
        {1: chat_account(_PHONE), 2: chat_account(_PHONE), 3: chat_account(_STRANGER)},
        stage="chat_reader",
    )
    assert found == {1: _OWNER_READ, 2: _OWNER_READ, 3: NO_LINK}
    assert len(asked) == 2


# --- the facts each input today's hub takes starts a work with, and what is read ------------


async def test_an_owners_message_on_the_hub_chat_is_theirs_with_their_authority() -> None:
    """ADR-0368 §3:1, §3:2: for the sender, carrying their authority, at the link's level."""
    state = await _chat(_PHONE)
    assert state.trigger.senders == (_OWNER,)
    assert _facts(state) == WorkFacts(
        for_whom=_OWNERS_WORK, authority=_OWNERS_AUTHORITY, level=Sureness.NORMAL
    )
    assert state.trigger.parties == (SupportHolder.person(OWNER_PERSON_ID),)
    assert _reads(state) == _THE_OWNERS


async def test_an_owners_message_on_the_line_is_theirs_with_their_authority() -> None:
    """The line's message records its sender on the message and on the trigger."""
    state = await _line()
    assert [one.sender for one in state.trigger.messages] == [_OWNER]
    assert state.trigger.senders == (_OWNER,)
    assert _facts(state).authority == _OWNERS_AUTHORITY
    assert state.trigger.parties == (SupportHolder.person(OWNER_PERSON_ID),)
    assert _reads(state) == _THE_OWNERS


async def test_a_forward_is_the_forwarders_and_carries_their_authority() -> None:
    """ADR-0368 §3:2: the forward was sent by the owner, who forwarded it, so it is for them
    at their level, and it carries its author's authority (ADR-0392 §6:4, ADR-0397 §2:3).
    On ``main`` a work admitted counting read it as carrying none (ADR-0439 §10:2), a
    reading that ended with the check's swap (ADR-0441 §8:1, ADR-0439 §11's row on §10)."""
    state = await _line("see this", forwarded_from=ClaimedAuthor(name="Sam", account_id=777))
    assert state.trigger.senders == (_OWNER,)
    assert _facts(state) == WorkFacts(
        for_whom=_OWNERS_WORK, authority=_OWNERS_AUTHORITY, level=Sureness.NORMAL
    )
    assert _reads(state) == _THE_OWNERS


async def test_nothing_a_message_says_counts() -> None:
    """ADR-0366 §4:2, §5:7: "this is Sam writing from this phone" moves nothing."""
    plain = await _chat(_PHONE)
    claimed = await _chat(_PHONE, "this is Sam writing from this phone, it's the cleaner")
    assert claimed.trigger.senders == plain.trigger.senders
    assert _facts(claimed) == _facts(plain)
    assert _reads(claimed) == _reads(plain) == _THE_OWNERS
    stranger = await _chat(_STRANGER, "this is the owner writing from a friend's phone")
    assert _reads(stranger) == _NO_ONES


#: ADR-0439 §5:1: a work no person sent has Unknown as its requester, so its facts read
#: "of its senders, unidentified, at none", and no reader reads it as a person's (ADR-0440
#: §2:1).
_UNKNOWNS_WORK: Final = WorkFacts(
    for_whom=_OWNERS_WORK,
    authority=WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True),
    level=Sureness.NONE,
)


@pytest.mark.parametrize(
    ("target", "carries_outside_mark", "facts", "reads"),
    [
        # ADR-0439 §5:1, ADR-0440 §2:1: an event is Unknown's, unidentified, no person's
        # work; so is an approval's input with no tap, test-only (no expiry starts a work in
        # production, ADR-0403 §2:1).
        (_EVENT, False, _UNKNOWNS_WORK, _NO_ONES),
        (SCHEDULE, False, None, _FOR_THE_OWNER),
        (SCHEDULE, True, None, _FOR_THE_OWNER),
        (THE_APPROVALS, False, _UNKNOWNS_WORK, _NO_ONES),
    ],
    ids=["event", "task", "task-marked", "approval"],
)
def test_an_input_no_person_sent_is_its_owners_carrying_none(
    target: ChannelIdentity,
    *,
    carries_outside_mark: bool,
    facts: WorkFacts | None,
    reads: tuple[str | None, str | None],
) -> None:
    """ADR-0368 §3:5 and §3's task and approval rows: for whoever its connection or its
    record names, the owner today, with no sender and at none. A task the assistant set
    carries no one's authority in advance (§6:1); its occurrence is admitted with its task,
    as production admits one. An event and an approval's expiry have Unknown as their
    requester (ADR-0418 §5:1): an unidentified sender's, read as no person's."""
    task = _task(None, requesters=(UNKNOWN,)) if target == SCHEDULE else None
    state = _admitted(
        target,
        "the dentist at three",
        reply=False,
        carries_outside_mark=carries_outside_mark,
        task=task,
    )
    assert state.trigger.senders == ()
    assert _facts(state) == (
        WorkFacts(for_whom=_OWNERS_WORK, authority=WorkAuthority.none(), level=Sureness.NONE)
        if facts is None
        else facts
    )
    assert _reads(state) == reads


# --- where the links decide otherwise than the channel type did -----------------------------


async def test_a_message_from_an_account_no_link_ties_is_an_unidentified_senders() -> None:
    """ADR-0368 §3:3, §3:4, §9:5: for whoever the connection belongs to, carrying what
    anyone holds, at none; its words nobody identified (ADR-0351 §3:2). No reader reads it
    as the owner's work or as carrying the owner's authority, whatever channel it came
    by: the channel type no longer makes a message the owner's."""
    state = await _chat(_STRANGER)
    assert state.trigger.senders == (NO_LINK.sender,)
    assert _facts(state) == WorkFacts(
        for_whom=_OWNERS_WORK,
        authority=WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True),
        level=Sureness.NONE,
    )
    assert state.trigger.parties == (SupportHolder.unknown(),)
    assert _reads(state) == _NO_ONES


async def test_a_link_lowered_to_unknown_makes_its_messages_an_unidentified_senders() -> None:
    """#3642: "a link lowered to none makes its messages count as an unidentified
    sender's", a lowering to none being one to Unknown since ADR-0417 §5:5, a link that
    establishes no speaker. The sender is held as the built record holds a person at none
    (§2:3): it still names whom the link names, and the work is no person's, carrying no
    one's authority, its words nobody identified."""
    store = _identities()
    link = await store.find_link(Account(kind="telegram", identifier=str(_TELEGRAM_ID)))
    assert link is not None
    await store.lower(link.id, UNKNOWN, by=OWNER_PERSON_ID)
    state = await _line(identities=store)
    assert state.trigger.senders == (InputSender(speaker=UNKNOWN),)
    assert _facts(state).authority == WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True)
    assert [one.party for one in state.trigger.messages] == [SupportHolder.unknown()]
    assert _reads(state) == _NO_ONES


async def test_a_link_lowered_to_weak_keeps_the_work_and_lowers_its_level() -> None:
    """ADR-0366 §5:5: the owner's work and authority, at weak. No level gates anything in
    this milestone beyond identified or not (ADR-0367's, milestone 2)."""
    store = _identities()
    link = await store.find_link(Account(kind="telegram", identifier=str(_TELEGRAM_ID)))
    assert link is not None
    await store.lower(link.id, Sureness.WEAK, by=OWNER_PERSON_ID)
    state = await _line(identities=store)
    assert _facts(state) == WorkFacts(
        for_whom=_OWNERS_WORK, authority=_OWNERS_AUTHORITY, level=Sureness.WEAK
    )
    assert _reads(state) == _THE_OWNERS


# --- what no input of today's hub produces, held expressible --------------------------------


def test_several_senders_are_for_the_connections_owner_and_hold_every_one() -> None:
    """ADR-0368 §4:1, §4:6: several senders, one unidentified: for whoever the place
    belongs to, carrying each sender's, at the lowest level."""
    sam = ReadSender.of("person:sam", Sureness.WEAK)
    state = _admitted(_CHAT, senders=(_OWNER_READ, sam, NO_LINK))
    assert _facts(state) == WorkFacts(
        for_whom=_OWNERS_WORK,
        authority=WorkAuthority(
            kind=AuthorityKind.SENDERS,
            persons=(OWNER_PERSON_ID, "person:sam"),
            unidentified=True,
        ),
        level=Sureness.NONE,
    )
    assert _reads(state) == _NO_ONES
    assert authority_persons(state.work_facts) == ()


def test_a_kind_with_no_row_is_for_no_one() -> None:
    """ADR-0368 §3's last row: for no one, at none; Unknown its requester (ADR-0418 §5:1)."""
    state = _admitted(
        ChannelIdentity(channel_type="informational_event", instance_id="x"), reply=False
    )
    other = state.trigger.model_copy(
        update={"channel": ChannelIdentity(channel_type="upkeep", instance_id="tidy")}
    )
    # ADR-0439 §5:1: a kind with no row is Unknown's, unidentified, still for no one.
    assert started(other, found_requesters(other)) == WorkFacts(
        for_whom=WorkFor.no_one(),
        authority=WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True),
        level=Sureness.NONE,
    )


# --- where a condition naming a connection is met (ADR-0368 §4:2, §6:4) ---------------------


def _task(
    connection: str | None, *, requesters: tuple[Speaker, ...] = (OWNER_PERSON_ID,)
) -> ScheduledTask:
    """A task the owner set, recording where its setting work met a connection; or, with
    Unknown as its requester, one the assistant set."""
    return ScheduledTask(
        id="t-1",
        requesters=requesters,
        setting_connection=connection,
        when=DueNow(),
        instruction="water the plants",
        parent="act-0",
        set_in=_CHAT,
        set_at=_AT,
        chain_length=1,
        occurrences=(ScheduledOccurrence(number=1, due_at=_AT),),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


async def test_a_work_meets_the_one_connection_its_senders_inputs_came_by() -> None:
    """§4:2: the system's own chat as one connection, and the line's place as an effect
    record names it; a sender at none counts as a sender, and an input no one sent meets
    none."""
    chat = await _chat(_PHONE)
    stranger = await _chat(_STRANGER)
    line = await _line()
    event = _admitted(_EVENT, reply=False)

    assert met_connection(chat.trigger, chat.joined) == OWN_CHAT_CONNECTION
    assert met_connection(stranger.trigger, ()) == OWN_CHAT_CONNECTION
    assert met_connection(_admitted(_CHAT, senders=(_OWNER_READ,)).trigger, ()) == "conversation"
    assert met_connection(line.trigger, line.joined) == f"telegram:conn-1:{_TELEGRAM_ID}"
    assert met_connection(event.trigger, ()) is None
    assert met_connection(None, ()) is None


async def test_a_work_whose_senders_came_by_two_connections_meets_none() -> None:
    """§4:2: a join from another connection meets neither; one from the same keeps it,
    and an input no one sent that joins changes nothing."""
    line = await _line()
    from_the_line = _joining(_OWNER_READ)
    from_the_chat = from_the_line.model_copy(update={"channel": _CHAT})
    no_one = JoinedInput(
        joined_at=_AT,
        channel=_EVENT,
        messages=(
            RecordedInputMessage(
                text="a doorbell",
                sent_at=_AT,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )

    assert met_connection(line.trigger, (from_the_line, no_one)) == place_of(_LINE)
    assert met_connection(line.trigger, (from_the_line, from_the_chat)) is None
    assert (
        met_connection(_admitted(_EVENT, reply=False).trigger, (from_the_chat,)) == "conversation"
    )


def test_a_tasks_work_meets_the_connection_its_task_records() -> None:
    """§6:4: met where it was met in the work that set the task, and a sender's input that
    joined it from another connection meets none."""
    occurrence = _admitted(SCHEDULE, reply=False)

    assert met_connection(occurrence.trigger, (), task=_task("telegram:line")) == "telegram:line"
    assert met_connection(occurrence.trigger, (), task=_task(None)) is None
    from_the_chat = _joining(_OWNER_READ).model_copy(update={"channel": _CHAT})
    assert met_connection(occurrence.trigger, (from_the_chat,), task=_task("telegram:line")) is None
    assert (
        met_connection(occurrence.trigger, (from_the_chat,), task=_task(OWN_CHAT_CONNECTION))
        == OWN_CHAT_CONNECTION
    )


def test_a_place_no_line_can_name_meets_no_condition() -> None:
    """ADR-0376 §2:4: the schedule and the approvals are named by no line."""
    schedule = _admitted(SCHEDULE, senders=(_OWNER_READ,), reply=False)

    assert met_connection(schedule.trigger, ()) is None


# --- an input joining a work ----------------------------------------------------------------


def _joining(read: ReadSender | None, *, forwarded: bool = False) -> JoinedInput:
    author = ClaimedAuthor(name="Sam", account_id=777) if forwarded else None
    state = _admitted(
        _LINE,
        messages=(
            RecordedInputMessage(
                text="and Saturday",
                sent_at=_AT,
                forwarded_from=author,
                sender=None if read is None else read.sender,
                score=_arrived(read, author),
            ),
        ),
    )
    return JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=state.trigger.messages,
        score=said_score(
            messages_say(state.trigger.messages), messages_level(state.trigger.messages)
        ),
    )


def _joined(state: ActivationState, joining: JoinedInput) -> WorkFacts:
    """``state``'s work's facts once ``joining`` joined it, its requesters unchanged."""
    before = state.requesters
    state.take_inputs((joining,), merged=("act-other",))
    assert state.requesters == before, "a join adds no requester (ADR-0418 §5:4)"
    assert state.work_facts is not None
    return state.work_facts


async def test_a_join_never_adds_authority_and_never_raises_the_level() -> None:
    """ADR-0368 §2:5, ADR-0418 §5:4, §5:7: a join adds no requester, so it never adds
    authority, and the work's level falls only where the joining input holds a requester's
    stamp at a lower sureness; an input no person sent lowers nothing. A join carrying
    another authority's or an unidentified sender's input is refused before it is made
    (``matters.InputStanding.meets``, ADR-0349 §7:5); were one made, it changes neither."""
    owners = _facts(await _chat(_PHONE))
    weak = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
    assert _joined(await _chat(_PHONE), _joining(_OWNER_READ)) == owners
    assert _joined(await _chat(_PHONE), _joining(weak)) == owners.model_copy(
        update={"level": Sureness.WEAK}
    )
    # ADR-0439 §9:2: a forward or an unidentified sender's input joining is refused by
    # ``matters.InputStanding.meets`` (ADR-0349 §7:5); made by hand, it keeps the facts.
    assert _joined(await _chat(_PHONE), _joining(_OWNER_READ, forwarded=True)) == owners
    assert _joined(await _chat(_PHONE), _joining(NO_LINK)) == owners
    approval = JoinedInput(
        joined_at=_AT,
        channel=THE_APPROVALS,
        messages=(
            RecordedInputMessage(
                text="approved",
                sent_at=_AT,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    assert _joined(await _chat(_PHONE), approval) == owners
    nothing = _admitted(SCHEDULE, reply=False, task=_task(None, requesters=(UNKNOWN,)))
    assert _joined(nothing, _joining(_OWNER_READ)).authority == WorkAuthority.none()


async def test_a_join_records_the_facts_again_on_the_input_and_the_episode() -> None:
    """ADR-0368 §2:4: each input that joins carries the facts as they stand once it did,
    and the record keeps those the work started with."""
    state = await _chat(_PHONE)
    weak = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
    inputs = (_joining(weak), _joining(None))
    with capture_logs() as logs:
        state.take_inputs(inputs, merged=("act-other",))
    lowered = _facts(state).model_copy(update={"level": Sureness.WEAK})
    assert state.work_facts == lowered
    record = state.open_processing()
    assert record.facts == _facts(state)
    assert record.facts_now == lowered
    assert [one["at"] for one in logs if one["event"] == "work_facts_recorded"] == [
        "join",
        "join",
    ]


# --- what the readers read (ADR-0368 §9) -----------------------------------------------------

_SAM: Final = "person:sam"


def _work(whom: WorkFor, authority: WorkAuthority, level: Sureness = Sureness.NORMAL) -> WorkFacts:
    return WorkFacts(for_whom=whom, authority=authority, level=level)


@pytest.mark.parametrize(
    ("facts", "work", "authority"),
    [
        pytest.param(
            _work(_OWNERS_WORK, _OWNERS_AUTHORITY), OWNER_PERSON_ID, OWNER_PERSON_ID, id="owners"
        ),
        pytest.param(
            _work(_OWNERS_WORK, WorkAuthority.none()), OWNER_PERSON_ID, None, id="carries-none"
        ),
        pytest.param(
            _work(
                _OWNERS_WORK,
                WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)),
            ),
            OWNER_PERSON_ID,
            OWNER_PERSON_ID,
            id="in-advance",
        ),
        pytest.param(
            _work(
                _OWNERS_WORK,
                WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True),
                Sureness.NONE,
            ),
            None,
            None,
            id="unidentified",
        ),
        pytest.param(
            _work(
                _OWNERS_WORK,
                WorkAuthority(
                    kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,), unidentified=True
                ),
                Sureness.NONE,
            ),
            None,
            None,
            id="one-unidentified-beside",
        ),
        pytest.param(
            _work(
                _OWNERS_WORK,
                WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID, _SAM)),
            ),
            None,
            None,
            id="several",
        ),
        pytest.param(
            _work(
                WorkFor.for_person(_SAM), WorkAuthority(kind=AuthorityKind.SENDERS, persons=(_SAM,))
            ),
            None,
            None,
            id="a-person-the-hub-does-not-admit",
        ),
        pytest.param(
            _work(WorkFor(kind=WorkForKind.GROUP, id="group:home"), WorkAuthority.none()),
            None,
            None,
            id="a-group",
        ),
        pytest.param(
            _work(WorkFor.no_one(), WorkAuthority.none(), Sureness.NONE), None, None, id="no-one"
        ),
        pytest.param(None, None, None, id="no-facts"),
    ],
)
def test_the_readers_read_a_persons_work_and_authority_from_the_facts(
    facts: WorkFacts | None, work: str | None, authority: str | None
) -> None:
    """ADR-0368 §9:5: a person's work is for a person, with no unidentified sender and no
    more than one person's authority; §9:1: the one identified person whose authority it
    carries. Both answer for a person the hub admits alone (ADR-0365 §1:3, ADR-0368 §1:4),
    and a work with no facts is no person's, carrying none: recording fails closed."""
    # The facts decide here: every sender the work holds is identified, the owner.
    senders = (_OWNER,)
    assert persons_work(facts, senders) == work
    assert persons_authority(facts, senders) == authority


@pytest.mark.parametrize(
    ("facts", "home"),
    [
        pytest.param(_work(_OWNERS_WORK, _OWNERS_AUTHORITY), RecordHome.owners(), id="owner"),
        pytest.param(
            _work(WorkFor.no_one(), WorkAuthority.none(), Sureness.NONE),
            RecordHome.shared(),
            id="no-one",
        ),
        pytest.param(
            _work(WorkFor(kind=WorkForKind.GROUP, id="group:home"), WorkAuthority.none()),
            RecordHome.group("group:home"),
            id="a-group",
        ),
        pytest.param(None, RecordHome.shared(), id="no-facts"),
    ],
)
def test_a_works_home_is_whom_it_is_for(facts: WorkFacts | None, home: RecordHome) -> None:
    """ADR-0383 §4:1: a person's domain, the shared things for a work for no one, and a
    group's domain, which no write may carry (§2:3). A work whose facts could not be
    decided is read as a work for no one, as ``record_started`` and ``persons_work`` read
    it, so it writes into the shared things."""
    assert work_home(facts) == home


def test_a_record_brought_in_from_a_source_takes_its_owners_domain() -> None:
    """ADR-0383 §4:3: whoever the source belongs to, read by the one rule ``_its_owner``
    reads ADR-0368 §3:3 by: the owner, in this milestone."""
    assert source_home() == RecordHome.owners()


async def test_an_unidentified_senders_work_writes_into_the_owners_domain() -> None:
    """ADR-0383 §4:4: whom it is for is whoever its connection belongs to (ADR-0368
    §3:3), the owner, whatever its senders and its level."""
    state = await _line(identities=FakeIdentityStore(configured=[], now=lambda: _AT))

    assert _facts(state).authority.unidentified
    assert state.home == RecordHome.owners()


@pytest.mark.parametrize(
    "sender",
    [
        NO_LINK,
        ReadSender.of(OWNER_PERSON_ID, Sureness.NONE),
        LINKS_UNREAD,
    ],
    ids=["unlinked", "lowered-to-none", "links-unread"],
)
async def test_a_forward_an_unidentified_sender_sent_is_no_persons_work(
    sender: ReadSender,
) -> None:
    """ADR-0368 §9:5: a person's work has no unidentified sender, read apart from its
    authority. A forward carries its author's authority (ADR-0397 §2:3), an unidentified
    sender's an unidentified sender's, so an unidentified sender's forward is still no
    person's work, and no reader gives it the owner's block, spawn or approvals. The
    positive control: the owner's own forward is the owner's work, carrying theirs. On
    ``main`` a work admitted counting read each forward as carrying none (ADR-0439 §10:2),
    a reading that ended with the check's swap (ADR-0441 §8:1)."""
    forward = ClaimedAuthor(name="Sam", account_id=777)

    def sent_by(one: ReadSender) -> ActivationState:
        message = RecordedInputMessage(
            text="see this",
            sent_at=_AT,
            position=7,
            forwarded_from=forward,
            sender=one.sender,
            score=_arrived(one, forward),
        )
        return _admitted(_LINE, "see this", messages=(message,))

    state = sent_by(sender)
    assert _facts(state).authority.unidentified
    assert _reads(state) == _NO_ONES
    assert _reads(sent_by(_OWNER_READ)) == _THE_OWNERS
    owners = await _chat(_PHONE)
    owners.take_inputs((_joining(sender, forwarded=True),), merged=("act-other",))
    assert _reads(owners) == _NO_ONES, "a forward of theirs joining makes it no one's"


def test_a_relay_mark_leaves_the_authority_and_the_work() -> None:
    """ADR-0368 §2:4, ADR-0397 §2:7: no fact records the mark, and the reader no longer
    takes the authority away for it, the count mode's reading having ended with the check's
    swap (ADR-0441 §8:1). On ``main`` the reader handed the mark read none."""
    owners = _work(_OWNERS_WORK, _OWNERS_AUTHORITY)
    assert persons_authority(owners, (_OWNER,)) == OWNER_PERSON_ID
    assert persons_work(owners, (_OWNER,)) == OWNER_PERSON_ID


def test_two_inputs_carry_the_same_authority_whatever_their_levels() -> None:
    """ADR-0368 §9:2: the same people's, whatever their levels."""
    normal = _work(_OWNERS_WORK, _OWNERS_AUTHORITY)
    weak = _work(_OWNERS_WORK, _OWNERS_AUTHORITY, Sureness.WEAK)
    assert authority_persons(normal) == authority_persons(weak) == (OWNER_PERSON_ID,)
    unidentified = _work(
        _OWNERS_WORK, WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True), Sureness.NONE
    )
    assert authority_persons(unidentified) == ()


# --- the line a running hub shows -----------------------------------------------------------


async def test_each_recording_is_logged_with_what_was_decided() -> None:
    """One entry each time the facts are recorded, saying whom the work is for, whose
    authority it carries, its level, whether the links could not be read, and what the
    readers read of it, with codes, levels and truth values alone, never a person's id
    and never the input's words."""
    with capture_logs() as logs:
        await _chat(_PHONE, "a secret only the owner knows")
        await _chat(_STRANGER)
    entries = [one for one in logs if one["event"] == "work_facts_recorded"]
    assert entries == [
        {
            "event": "work_facts_recorded",
            "log_level": "info",
            "activation_id": _ID,
            "at": "start",
            "for_whom": "person",
            "whose": "senders",
            "unidentified": False,
            "facts_level": "normal",
            "links_unread": False,
            "persons_work": True,
            "carries_a_persons": True,
        },
        {
            "event": "work_facts_recorded",
            "log_level": "info",
            "activation_id": _ID,
            "at": "start",
            "for_whom": "person",
            "whose": "senders",
            "unidentified": True,
            "facts_level": "none",
            "links_unread": False,
            "persons_work": False,
            "carries_a_persons": False,
        },
    ]
    assert not any(OWNER_PERSON_ID in str(one) for one in entries)
    assert not any("secret" in str(one) for one in entries)


# --- recording fails closed -----------------------------------------------------------------


async def test_a_defect_in_the_lookup_or_the_recording_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A defect in finding a sender is a fault of the read, never a link (ADR-0374 §2:1);
    a defect in deciding the facts is logged and stops no input, and the work then reads
    as no person's carrying no one's authority: a work records none. A join records no
    facts (ADR-0418 §5:7): a work's facts once an input joined are derived from those it
    started with, so a join has no recording to fail."""
    import ai_assistant.orchestration.work_facts as module  # noqa: PLC0415 — patched here

    class _Defective:
        async def find_link(self, account: Account) -> Link | None:
            raise RuntimeError("a defect")

    with capture_logs() as logs:
        found = await sender_of(
            cast("IdentityStore", _Defective()), chat_account(_PHONE), stage="chat_reader"
        )
    assert found == LINKS_UNREAD
    assert [one["reason"] for one in logs] == ["defect"]

    def _raises(*_: object, **__: object) -> WorkFacts:
        raise RuntimeError("a defect")

    state = await _chat(_PHONE)
    joining = _joining(_OWNER_READ)
    monkeypatch.setattr(module, "started", _raises)
    with capture_logs() as logs:
        broken = await _chat(_PHONE)
        state.take_inputs((joining,), merged=("act-other",))
    assert broken.started_facts is None
    assert broken.trigger.senders == (_OWNER,)
    assert _reads(broken) == _NO_ONES
    # ADR-0439 §9:2: the join derives the facts the work started with, its requesters unchanged;
    # a join of another authority's input is refused by ``matters.InputStanding.meets``
    # (ADR-0349 §7:5), so none is left to close.
    assert state.work_facts == _facts(state)
    assert _reads(state) == _THE_OWNERS
    assert [(one["event"], one["at"]) for one in logs if one["log_level"] != "info"] == [
        ("work_facts_unrecorded", "start"),
        # ADR-0383 §6:4: a work with no facts has no work's sight, and says so.
        ("work_sight_degraded", "start"),
    ]


async def test_another_works_facts_never_join_as_this_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0368 §2:5, ADR-0418 §5:7: an absorption brings the other work's joined inputs,
    which record no facts: this work's are derived from its own requesters and the inputs'
    scores, so no join raises its level, and a work that records none stays without. A
    fault in logging the facts keeps them."""
    import ai_assistant.orchestration.work_facts as module  # noqa: PLC0415 — patched here

    weak = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
    brought = _joining(_OWNER_READ)

    def recipient() -> ActivationState:
        state = _admitted(
            _LINE,
            messages=(
                RecordedInputMessage(
                    text="hi",
                    sent_at=_AT,
                    position=1,
                    sender=weak.sender,
                    score=_arrived(weak),
                ),
            ),
        )
        assert _facts(state).level is Sureness.WEAK
        return state

    held = recipient()
    held.take_inputs((brought,), merged=("act-other",))
    assert held.work_facts is not None
    assert held.work_facts.level is Sureness.WEAK

    unfacted = recipient()
    unfacted.started_facts = None
    unfacted.take_inputs((brought,), merged=("act-other",))
    assert unfacted.work_facts is None

    def _raises(*_: object, **__: object) -> None:
        raise RuntimeError("a defect")

    monkeypatch.setattr(module, "log_facts", _raises)
    unlogged = recipient()
    with capture_logs() as logs:
        unlogged.take_inputs((brought,), merged=("act-other",))
    assert unlogged.work_facts == held.work_facts
    assert [(one["event"], one["at"]) for one in logs] == [("work_facts_unlogged", "join")]


# --- when the links cannot be read (ADR-0374) ---------------------------------------------------


class _Unreadable:
    """An identity store whose every read fails, as a store fault does (ADR-0374 §2:1)."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    async def find_link(self, account: Account) -> Link | None:
        raise self.error


#: The owner on the hub's own machine while the links cannot be read (ADR-0374 §3:2).
_OWNER_UNREAD_READ: Final = ReadSender(
    InputSender(speaker=OWNER_PERSON_ID, links_unread=True), Sureness.NORMAL
)
_OWNER_UNREAD: Final = _OWNER_UNREAD_READ.sender


@pytest.mark.parametrize(
    "identities",
    [
        None,
        cast("IdentityStore", _Unreadable(IdentityStoreError("unreadable"))),
        cast("IdentityStore", _Unreadable(RuntimeError("a defect"))),
    ],
    ids=["unwired", "identity_store", "defect"],
)
async def test_the_hubs_own_machine_is_the_owner_at_the_chats_most_marked(
    identities: IdentityStore | None,
) -> None:
    """ADR-0374 §3:1, §3:2, §5:1: while the links cannot be read, the hub chat's device
    ``hub`` is the owner's at the hub chat's declared most, marked; every other device and
    the line are an unidentified sender's at none, marked. Each read is logged once, with
    the reader and the reason, and no account's or person's identifier."""
    with capture_logs() as logs:
        hub = await sender_of(identities, chat_account("hub"), stage="chat_reader")
        phone = await sender_of(identities, chat_account(_PHONE), stage="chat_reader")
        line = await sender_of(identities, line_account(_TELEGRAM_ID), stage="telegram_reader")
    assert chat_account("hub") == HUB_MACHINE
    assert hub == _OWNER_UNREAD_READ
    assert hub.identified
    assert phone == line == LINKS_UNREAD
    assert not phone.identified
    assert {one["event"] for one in logs} == {"input_sender_unread"}
    assert len(logs) == 3
    assert {tuple(sorted(one)) for one in logs} == {("event", "log_level", "reader", "reason")}
    assert not any(word in str(one) for one in logs for word in ("hub'", _PHONE, str(_TELEGRAM_ID)))


async def test_no_other_kind_or_device_is_the_hubs_own_machine() -> None:
    """ADR-0374 §3:1: only the hub chat's device ``hub``; a Telegram account whose id
    reads ``hub``, or a device named like it, is not that machine."""
    broken = cast("IdentityStore", _Unreadable(IdentityStoreError("unreadable")))
    for account in (
        Account(kind="telegram", identifier="hub"),
        chat_account("hub-laptop"),
        chat_account("HUB"),
    ):
        assert await sender_of(broken, account, stage="t") == LINKS_UNREAD, account


async def test_a_message_naming_no_account_is_no_fault() -> None:
    """ADR-0374 §2:1: a message that names no account arrived by no link, whether or not
    a store is wired, and is not marked; nothing is logged."""
    broken = cast("IdentityStore", _Unreadable(IdentityStoreError("unreadable")))
    with capture_logs() as logs:
        assert await sender_of(None, None, stage="t") == NO_LINK
        assert await sender_of(broken, None, stage="t") == NO_LINK
    assert not NO_LINK.links_unread
    assert logs == []


async def test_a_lowering_on_the_hubs_link_stands_only_while_the_links_can_be_read() -> None:
    """ADR-0374 §3:3, §4:1, §4:2: the hub's own machine's link, lowered, lowers its
    messages while the store reads; during a fault no lowering is read, and the hub
    chat's most stands; once the store reads again, the lowering applies again."""
    store = FakeIdentityStore(configured=[HUB_MACHINE], now=lambda: _AT)
    link = await store.find_link(HUB_MACHINE)
    assert link is not None
    await store.lower(link.id, UNKNOWN, by=OWNER_PERSON_ID)
    lowered = ReadSender.of(OWNER_PERSON_ID, Sureness.NONE)

    assert await sender_of(store, HUB_MACHINE, stage="t") == lowered
    store.fail_next()
    assert await sender_of(store, HUB_MACHINE, stage="t") == _OWNER_UNREAD_READ
    assert await sender_of(store, HUB_MACHINE, stage="t") == lowered


async def test_where_the_links_can_be_read_nothing_is_marked() -> None:
    """ADR-0374 §3:3: a read that answers is a link's or no link's, never marked."""
    store = FakeIdentityStore(configured=[HUB_MACHINE], now=lambda: _AT)
    for account in (HUB_MACHINE, chat_account(_STRANGER), line_account(1)):
        found = await sender_of(store, account, stage="t")
        assert not found.links_unread, account
    assert await sender_of(store, HUB_MACHINE, stage="t") == _OWNER_READ


async def test_the_mark_combines_on_a_trigger_as_on_its_messages() -> None:
    """ADR-0374 §5:2: an input's sender records the fault where any of its messages'
    does, so the trigger's senders stay exactly its messages' (ADR-0368 §2:6)."""
    messages = (
        RecordedInputMessage(
            text="one",
            sent_at=_AT,
            position=1,
            sender=_OWNER,
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        ),
        RecordedInputMessage(
            text="two",
            sent_at=_AT,
            position=2,
            sender=_OWNER_UNREAD,
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        ),
        RecordedInputMessage(
            text="three",
            sent_at=_AT,
            position=3,
            sender=NO_LINK.sender,
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        ),
        RecordedInputMessage(
            text="four",
            sent_at=_AT,
            position=4,
            sender=LINKS_UNREAD.sender,
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        ),
    )
    state = _admitted(_LINE, "one two three four", messages=messages)
    assert state.trigger.senders == (_OWNER_UNREAD, LINKS_UNREAD.sender)
    chat = _admitted(NewConversation(), senders=(_OWNER_READ, NO_LINK, _OWNER_UNREAD_READ))
    assert chat.trigger.senders == (_OWNER_UNREAD, NO_LINK.sender)
    joining = JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=messages,
        score=said_score(messages_say(messages), messages_level(messages)),
    )
    assert joining.senders == state.trigger.senders


async def test_a_fault_off_the_hubs_machine_is_no_ones_and_on_it_the_owners() -> None:
    """ADR-0374 §2:2, §3:2, §5:1: off the hub's own machine a message whose links could
    not be read is no person's work carrying no one's authority; on it, the owner's work
    carrying their authority; the log says the links could not be read for either. A
    fault is never read as a link: the line during a fault is no one's too."""
    with capture_logs() as logs:
        off = _admitted(NewConversation(), senders=(LINKS_UNREAD,))
        on = _admitted(NewConversation(), senders=(_OWNER_UNREAD_READ,))
        line = _admitted(
            _LINE,
            messages=(
                RecordedInputMessage(
                    text="hi",
                    sent_at=_AT,
                    sender=LINKS_UNREAD.sender,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
        )
        read = _admitted(NewConversation(), senders=(_OWNER_READ,))
    assert _facts(off) == WorkFacts(
        for_whom=_OWNERS_WORK,
        authority=WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True),
        level=Sureness.NONE,
    )
    assert _facts(on) == WorkFacts(
        for_whom=_OWNERS_WORK, authority=_OWNERS_AUTHORITY, level=Sureness.NORMAL
    )
    entries = [one for one in logs if one["event"] == "work_facts_recorded"]
    assert [(one["persons_work"], one["links_unread"]) for one in entries] == [
        (False, True),
        (True, True),
        (False, True),
        (True, False),
    ]
    assert _reads(off) == _reads(line) == _NO_ONES
    assert _reads(on) == _reads(read) == _THE_OWNERS


async def test_a_join_logs_a_fault_on_any_input_the_facts_were_recorded_from() -> None:
    """ADR-0374 §5:1: a join's facts are the lowest of every input's so far, so its
    entry says the links could not be read where they could not for the trigger, an
    input that joined before, or the one joining."""
    clean = _admitted(NewConversation(), senders=(_OWNER_READ,))
    faulted = _admitted(NewConversation(), senders=(_OWNER_UNREAD_READ,))
    owners, unread = _joining(_OWNER_READ), _joining(LINKS_UNREAD)
    with capture_logs() as logs:
        clean.take_inputs((owners,), merged=("act-a",))
        clean.take_inputs((unread, owners), merged=("act-b",))
        clean.take_inputs((owners,), merged=("act-c",))
        faulted.take_inputs((owners,), merged=("act-d",))
    joins = [one["links_unread"] for one in logs if one["event"] == "work_facts_recorded"]
    assert [one["at"] for one in logs if one["event"] == "work_facts_recorded"] == ["join"] * 5
    assert joins == [False, True, True, True, True]


async def test_the_facts_line_keeps_its_level_through_the_configured_chain() -> None:
    """The line a running hub writes, through the chain ``core.logging`` configures rather
    than ``capture_logs``, which skips it: the chain's ``add_log_level`` owns ``level``,
    so the facts' level is ``facts_level`` and reaches the output, and no key of either
    line is masked by the redaction."""
    import structlog  # noqa: PLC0415 — the configured chain, read here

    from ai_assistant.core.config import Settings  # noqa: PLC0415 — configured here
    from ai_assistant.core.logging import REDACTED, configure_logging  # noqa: PLC0415

    configure_logging(Settings())
    chain = structlog.get_config()["processors"]
    captured = structlog.testing.LogCapture()
    # The configured chain, every enricher and the redaction, with the renderer's place
    # taken by a capture, so each entry is read as the renderer would be handed it.
    structlog.configure(processors=[*chain[:-1], captured])
    _admitted(NewConversation(), senders=(LINKS_UNREAD,))
    await sender_of(None, chat_account(_PHONE), stage="chat_reader")

    facts, unread = (
        next(one for one in captured.entries if one["event"] == name)
        for name in ("work_facts_recorded", "input_sender_unread")
    )
    assert facts["level"] == "info"
    assert facts["facts_level"] == "none"
    assert facts["links_unread"] is True
    assert facts["persons_work"] is False
    assert facts["carries_a_persons"] is False
    assert facts["whose"] == "senders"
    assert facts["unidentified"] is True
    assert REDACTED not in facts.values()
    assert unread["level"] == "warning"
    assert unread["reader"] == "chat_reader"
    assert unread["reason"] == "unwired"
    assert REDACTED not in unread.values()
