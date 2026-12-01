"""ADR-0395 §3, §4:2 and §5:1 at arrival: each input's say and level, and the work's.

Code sets an arriving input's say and level from what it arrived with (§3's first five
rows, §3:2): a message the owner sent carries the owner's say at its sender's level,
forwarded words and an unidentified sender's a stranger's at none, and an input that
records messages carries their says taken together and the lowest of their levels (§3:3).
An input no person sent takes the rows for it: an event's report is a source's text shown
by no rule, a task's occurrence its instruction's, an approval's outcome its request's
as its own work's input and adds no one, lowering nothing, offered to the work that asked.
The work's say and level are its inputs' from its start, taken together and lowered at
each join with the sureness its facts then record (§5:1's first and last limbs), and
never rise; its episode takes them at every write, folded (§5:6). Nothing reads them to
decide anything yet (§6:1).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Final

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ApprovalRequest,
    ChannelIdentity,
    ChannelInput,
    ClaimedAuthor,
    InputSender,
    JoinedInput,
    LevelField,
    RecordedInputMessage,
    Say,
    SayField,
    ScheduledTask,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.matters import held_inputs
from ai_assistant.orchestration.plan_said import request_said, task_said
from ai_assistant.testing.parties import OWNER_SENDER

_AT: Final = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="chat-1")
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="owner-line")
_EVENT: Final = ChannelIdentity(channel_type="informational_event", instance_id="thermostat")
_OWNER: Final = Say.owner()
_STRANGER: Final = Say.a_stranger()
_BOTH: Final = Say.owner_with_a_stranger()
_UNKNOWN: Final = InputSender(person=None, level=Sureness.NONE)


def _admitted(
    target: ChannelIdentity,
    *,
    messages: tuple[RecordedInputMessage, ...] = (),
    senders: tuple[InputSender, ...] = (),
    said: tuple[SayField, LevelField] | None = None,
    activation_id: str = "3f2c1a9e-8b4d-4c6e-9f1a-2b3c4d5e6f70",
) -> ActivationState:
    return admit_channel(
        ChannelInput(target=target, payload=TextChannelPayload(text="Book Riverside")),
        WholeTextReply() if target is not _EVENT else None,
        clock=lambda: _AT,
        id_factory=lambda: activation_id,
        messages=messages,
        senders=senders,
        said=said,
    )


def _sent(text: str, sender: InputSender, *, forward: bool = False) -> RecordedInputMessage:
    """A message as the line's sensor records it, before admission stamps it."""
    return RecordedInputMessage(
        text=text,
        sent_at=_AT,
        sender=sender,
        forwarded_from=ClaimedAuthor(name="Sam", account_id=7) if forward else None,
        say=_OWNER,
        level=LOWERS_NOTHING,
    )


def test_a_hub_chat_input_from_the_owner_is_the_owners_at_their_level() -> None:
    state = _admitted(_CHAT, senders=(OWNER_SENDER,))
    assert (state.trigger.say, state.trigger.level) == (_OWNER, Sureness.NORMAL)
    assert (state.say, state.level) == (_OWNER, Sureness.NORMAL)


def test_admission_sets_each_messages_say_whatever_it_arrived_with() -> None:
    """§3:1: code sets it at admission from its sender and any forward mark, never taking
    what the message arrived carrying; the forward is a stranger's at none (§3:2)."""
    state = _admitted(
        _LINE,
        messages=(
            _sent("what about this", OWNER_SENDER),
            _sent("free prize!", OWNER_SENDER, forward=True),
        ),
    )
    said = [(one.say, one.level) for one in state.trigger.messages]
    assert said == [(_OWNER, Sureness.NORMAL), (_STRANGER, Sureness.NONE)]
    assert (state.trigger.say, state.trigger.level) == (_BOTH, Sureness.NONE)
    assert (state.say, state.level) == (_BOTH, Sureness.NONE)


def test_an_unidentified_senders_input_is_a_strangers_at_none() -> None:
    state = _admitted(_LINE, messages=(_sent("hi", _UNKNOWN),))
    assert (state.trigger.say, state.trigger.level) == (_STRANGER, Sureness.NONE)
    assert (state.say, state.level) == (_STRANGER, Sureness.NONE)


def test_an_identified_person_the_hub_does_not_admit_is_a_strangers_at_none() -> None:
    """§1:2: the hub admits the owner alone, and no say may name another (§2:5)."""
    other = InputSender(person="person:a-guest", level=Sureness.NORMAL)
    state = _admitted(_LINE, messages=(_sent("hi", other),))
    assert (state.trigger.say, state.trigger.level) == (_STRANGER, Sureness.NONE)


def test_an_event_is_a_sources_text_shown_by_no_rule() -> None:
    """A stranger's at none, whether the caller states it or the input arrived with no one."""
    stated = _admitted(_EVENT, said=(_STRANGER, Sureness.NONE))
    unstated = _admitted(_EVENT)
    for state in (stated, unstated):
        assert (state.trigger.say, state.trigger.level) == (_STRANGER, Sureness.NONE)


def test_a_task_and_a_request_give_the_last_row_until_the_plan_store_carries_their_own() -> None:
    """§3:2's rows, as far as the memory store's records reach: §3's last row for each."""
    # Only the outside-content mark is read: a task built to carry it alone.
    assert task_said(ScheduledTask.model_construct(outside_content=False)) == (
        _OWNER,
        LOWERS_NOTHING,
    )
    assert task_said(ScheduledTask.model_construct(outside_content=True)) == (
        _OWNER,
        Sureness.WEAK,
    )
    assert request_said(ApprovalRequest.model_construct()) == (_OWNER, LOWERS_NOTHING)


def _joined(sender: InputSender, *, forward: bool = False) -> JoinedInput:
    state = _admitted(_LINE, messages=(_sent("and this", sender, forward=forward),))
    messages = state.trigger.messages
    return JoinedInput(
        joined_at=_AT + timedelta(seconds=5),
        channel=_LINE,
        messages=messages,
        say=state.trigger.say,
        level=state.trigger.level,
    )


def test_a_join_widens_the_works_say_and_lowers_its_level_and_nothing_raises_either() -> None:
    state = _admitted(_LINE, messages=(_sent("book it", OWNER_SENDER),))
    assert (state.say, state.level) == (_OWNER, Sureness.NORMAL)
    first = state.episode_said()

    state.take_inputs([_joined(OWNER_SENDER, forward=True)], merged=["act-0"])
    assert (state.say, state.level) == (_BOTH, Sureness.NONE)

    state.take_inputs([_joined(OWNER_SENDER)], merged=["act-0"])
    assert (state.say, state.level) == (_BOTH, Sureness.NONE), "a later join never raises"
    assert first == (_OWNER, Sureness.NORMAL)
    assert state.episode_said() == (_BOTH, Sureness.NONE)


def test_the_episode_keeps_what_its_earlier_writes_carried() -> None:
    """§5:6: each write is met with what the episode carries, so it never rises, whatever
    the work's own say and level do later."""
    state = _admitted(_LINE, messages=(_sent("hi", _UNKNOWN),))
    assert state.episode_said() == (_STRANGER, Sureness.NONE)
    state.trigger = state.trigger.model_copy(
        update={
            "messages": (),
            "say": _OWNER,
            "level": Sureness.STRONG,
        }
    )
    assert state.said_now() == (_OWNER, Sureness.NONE), "its sureness stays as recorded"
    assert state.episode_said() == (_BOTH, Sureness.NONE)


def test_an_approvals_outcome_offered_to_the_work_that_asked_adds_no_one() -> None:
    """§3:2: offered to the work that asked, the outcome adds no one and lowers nothing; as
    its own work's input it carries its request's (§3's row, its last row until the plan
    store carries the request's own)."""
    approvals = ChannelIdentity(channel_type="approvals", instance_id="approvals")
    outcome = _admitted(
        approvals,
        said=(_OWNER, LOWERS_NOTHING),
        activation_id="7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
    )
    assert (outcome.trigger.say, outcome.trigger.level) == (_OWNER, LOWERS_NOTHING)
    outcome.input_messages = (
        RecordedInputMessage(text="approved", sent_at=_AT, say=ADDS_NO_ONE, level=LOWERS_NOTHING),
    )
    asking = _admitted(_LINE, messages=(_sent("send it", OWNER_SENDER),))

    asking.take_inputs(held_inputs(outcome, at=_AT), merged=[str(outcome.activation_id)])

    (joined,) = asking.joined
    assert (joined.say, joined.level) == (ADDS_NO_ONE, LOWERS_NOTHING)
    assert (asking.say, asking.level) == (_OWNER, Sureness.NORMAL)


def test_nothing_the_owner_sent_from_their_own_machine_lowers_the_work() -> None:
    """ADR-0374 §3:2: links unread on the hub's own machine are the owner's, identified."""
    held = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL, links_unread=True)
    state = _admitted(_CHAT, senders=(held,))
    assert (state.say, state.level) == (_OWNER, Sureness.NORMAL)
