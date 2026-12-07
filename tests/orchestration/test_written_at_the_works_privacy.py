"""What a work writes keeps the work's privacy (ADR-0412 §6, its rule 4; §13's lane 4).

Once ADR-0393 §4:4 has ended, a message a work sends is scored the work's mark when it sends
it, not met with the place's audience (§6:1), and the store's own step still meets it with
each stored record it names (ADR-0390 §5:5); a ticket's text, sent on a yes beyond the mark,
takes the place's audience (§5:5, ADR-0396 §8:3's last limb). A work's episode is held, while
open, by the placeholder ADR-0286 §1:3 has it carry, and its freezing write sets the work's
privacy at freezing in place of it (§6:1, #3906). A memory, a note, a task and an approval
request take the work's privacy as built (ADR-0393 §4:3, ADR-0394 §3:5), and nothing written
before is re-labelled (§6:4).

**The guard** (ADR-0412 §12's last paragraph): in a person's own private chat at its default
privacy, a reply and an episode are scored as on ``main`` before this change, the owner.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import holder
from story_support import AT
from task_support import activation, spawn_effect
from test_activation_writer import _AT, Wiring
from test_approval_calls import _DAY, _asker, _call, _effect, _nothing
from test_mark_recorded_episode import (
    STORED_TODAYS,
    TODAYS,
    _first_pass,
    _frozen,
    _round,
    _state,
    _stored,
)
from test_phases_approvals import _start
from test_phases_ticket_text import _a_ticket_for_a_text, _Approval, _approvals_end, _hub, _Line
from test_task_manager import _call as _task_call
from test_task_manager import _spawner, _World

from ai_assistant.core.types import (
    ChannelInput,
    MessageAuthor,
    MessageReceipt,
    NewConversation,
    NewMessage,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    SendOutcome,
    TextChannelPayload,
    ToolResult,
    WholeTextReply,
    people_meet,
    score_of,
)
from ai_assistant.orchestration import telegram
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    admit_channel,
)
from ai_assistant.orchestration.approval_calls import ApprovalCalls, asking
from ai_assistant.orchestration.cut import Block, BlockKind, handed_round, handed_understanding
from ai_assistant.orchestration.episode_reads import is_open_episode, without_open_episodes
from ai_assistant.orchestration.phase_path import Fitted, _ConversationWriter
from ai_assistant.orchestration.task_scheduler import SPAWN, spawning
from ai_assistant.testing import FakeConversationStore, FakePlanStore
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import message_score, placed_home_stamps

if TYPE_CHECKING:
    from collections.abc import Iterator

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
HOME: Final = RecordHome.owners()
PERSONS: Final = RecordHome.person("person:owner")
ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)
OWNERS_INPUT: Final = Block(kind=BlockKind.INPUT, people=OWNER)
ANYONES_MESSAGE: Final = Block(kind=BlockKind.MESSAGE, people=ANYONE)
OWNERS_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=OWNER)
NO_ONES_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=NO_ONE)
#: A hub chat's audience: the owner, as its kind declares it (ADR-0393 §3:2).
CHATS_AUDIENCE: Final = OWNER


def _scored(people: PeopleSet) -> Placement:
    """A score a write's rule sets from ``people``, at the work's one clock reading."""
    return score_of(people, at=AT)


def _frozen_at(people: PeopleSet) -> Placement:
    """An episode's score a write's rule sets from ``people``, at the writer's reading."""
    return score_of(people, at=_AT)


def _main_sent_score(mark: PeopleSet, audience: PeopleSet) -> Placement:
    """What ``main`` scored a message before this change: the mark met with the audience."""
    return score_of(people_meet(mark, audience), at=AT)


@contextlib.contextmanager
def _working(label: PeopleSet, *shown: Block) -> Iterator[ActivationState]:
    """A work of the owner's, its input labelled ``label`` and its mark recorded, running.

    ``label`` is its place's privacy when the input arrived (ADR-0393 §5:1): the owner in
    their own private chat at its default, anyone in a chat set to start wider. ``shown`` is
    what its run was handed, which its mark meets (ADR-0394 §3:1).
    """
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: "4f0c2a8e-6b1d-4e3a-9c5f-7d2e8b1a3c61",
        senders=(OWNER_SENDER,),
        labels=(label,),
        records_mark=True,
    )
    handed_understanding(state, 1, (Block(kind=BlockKind.INPUT, people=label), *shown))
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        yield state
    finally:
        CURRENT_ACTIVATION.reset(token)


def _owner_said() -> tuple[Any, Any]:
    """The say and level of the owner's own work, which an earlier reply of theirs carries."""
    with _working(OWNER) as state:
        return state.said_now()


OWNER_SENDER_SAID: Final = _owner_said()


@dataclass
class _Transcript:
    """The chat writer's fit and send, recording what the transcript is handed."""

    held: list[NewMessage] = field(default_factory=list)

    def fitted(self, conversation_id: str, message: NewMessage) -> NewMessage:
        del conversation_id
        return message

    async def send(self, conversation_id: str, message: NewMessage) -> MessageReceipt | None:
        self.held.append(message)
        return MessageReceipt(
            conversation_id=conversation_id, outcome=SendOutcome.RECORDED, position=len(self.held)
        )


async def _reply(state: ActivationState, *, on_a_yes: bool = False) -> NewMessage:
    """The work's message into a hub chat, delivered as the phases deliver it."""
    del state  # running: the delivery reads it off the worker's admission
    transcript = _Transcript()
    place = _ConversationWriter(writer=transcript, conversation_id="conv-1")
    fitted = replace(place.fitted("the reply"), audience=CHATS_AUDIENCE, on_a_yes=on_a_yes)
    await place.deliver(fitted, effect_id="effect-1")
    (message,) = transcript.held
    return message


# --- the guard: the person's own private chat at its default privacy -----------------------


async def test_guard_in_the_private_chat_a_reply_is_scored_the_owner_as_on_main() -> None:
    """ADR-0412 §12: the starting privacy is the owner, the place's audience the owner, so
    the mark alone and the mark met with the audience are one score."""
    for shown in ((), (OWNERS_MEMORY,), (ANYONES_MESSAGE,)):
        with _working(OWNER, *shown) as state:
            assert state.mark == OWNER
            message = await _reply(state)
        assert message.placement.reach == _scored(OWNER).reach
        assert message.placement.reach == _main_sent_score(OWNER, CHATS_AUDIENCE).reach


async def test_guard_in_the_private_chat_an_episode_is_scored_the_owner_as_on_main() -> None:
    """Every write of it, open and frozen, the owner's home's people: today's score."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(OWNER,))
    await wiring.admit(state)
    opened = await _stored(wiring)
    await _first_pass(wiring, state, OWNERS_INPUT, ANYONES_MESSAGE)
    extended = await _round(wiring, state, OWNERS_MEMORY)
    frozen = await _frozen(wiring, state)

    assert state.mark == OWNER
    assert [one.placement for one in (opened, extended, frozen)] == [STORED_TODAYS] * 3
    assert _frozen_at(OWNER) == TODAYS


# --- a work at anyone in a place whose audience is the owner (a chat set wider) ------------


async def test_a_work_at_anyone_in_a_chat_set_wider_replies_at_anyone() -> None:
    """§6:1: on ``main`` the reply was the owner, the narrowest the place allows."""
    with _working(ANYONE, ANYONES_MESSAGE) as state:
        assert state.mark == ANYONE
        message = await _reply(state)
    assert message.placement == Placement(), "the work's privacy, anyone"
    assert _main_sent_score(ANYONE, CHATS_AUDIENCE) == _scored(OWNER), "as it was on main"


async def test_a_work_at_anyone_freezes_its_episode_at_anyone() -> None:
    """§6:1: the freezing write sets the work's privacy, not the meet with the open writes'."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    opened = await _stored(wiring)
    await _first_pass(wiring, state, ANYONES_INPUT)
    extended = await _round(wiring, state, ANYONES_MESSAGE)
    frozen = await _frozen(wiring, state)

    assert state.mark == ANYONE
    assert frozen.placement == Placement()
    assert [one.placement for one in (opened, extended)] == [STORED_TODAYS] * 2, (
        "as built while open"
    )


# --- a work made private to its person in that place ---------------------------------------


async def test_a_work_made_private_to_its_person_replies_at_that_person() -> None:
    with _working(ANYONE, ANYONES_MESSAGE) as state:
        handed_round(state, "round:1", (OWNERS_MEMORY,))
        assert state.mark == OWNER
        message = await _reply(state)
    assert message.placement.reach == _scored(OWNER).reach


async def test_a_work_made_private_to_its_person_freezes_its_episode_at_that_person() -> None:
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    await _first_pass(wiring, state, ANYONES_INPUT)
    await _round(wiring, state, OWNERS_MEMORY)
    frozen = await _frozen(wiring, state)

    assert state.mark == OWNER
    assert frozen.placement == _frozen_at(OWNER).model_copy(update={"set_at": None})


async def test_a_work_more_private_than_its_home_freezes_at_its_privacy() -> None:
    """A mark narrower than the home's people: the episode is that narrow at freezing."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    await _first_pass(wiring, state, ANYONES_INPUT)
    await _round(wiring, state, NO_ONES_MEMORY)
    frozen = await _frozen(wiring, state)

    # ADR-0417 §9's note: the owner's reach of no one comes back the owner alone, and the
    # instant does not come back.
    assert frozen.placement == STORED_TODAYS


async def test_a_withheld_supply_still_meets_the_frozen_score_with_the_home_s_people() -> None:
    """§6:1's last sentence: ADR-0394 §5:1's row on a withheld supply stands."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, withheld=True, labels=(ANYONE,))
    await wiring.admit(state)
    await _first_pass(wiring, state, ANYONES_INPUT)
    frozen = await _frozen(wiring, state)

    assert state.mark == ANYONE
    assert frozen.placement == STORED_TODAYS


# --- a message naming a stored record more private than the work ---------------------------


async def test_a_message_naming_a_more_private_record_is_narrowed_by_the_store() -> None:
    """ADR-0390 §5:5, the store's step, unchanged: the work's anyone score, met with the
    owner's message it replies to, is recorded the owner; one naming nothing stays anyone."""
    conversations = FakeConversationStore(now=lambda: AT)
    conversation = await conversations.start(score=placed_home_stamps(HOME, Placement()))
    private = await conversations.append_message(
        conversation.id,
        NewMessage(
            author=MessageAuthor.ASSISTANT,
            score=message_score(
                home=HOME,
                placement=_scored(OWNER),
                say=OWNER_SENDER_SAID[0],
                level=OWNER_SENDER_SAID[1],
            ),
            text="the appointment went well",
        ),
    )
    with _working(ANYONE) as state:
        assert state.mark == ANYONE
        sent = state.sent_score(HOME, CHATS_AUDIENCE)
        say, level = state.said_now()
    assert sent == Placement()
    base = NewMessage(
        author=MessageAuthor.ASSISTANT,
        score=message_score(home=HOME, placement=sent, say=say, level=level),
        text="ok",
    )
    naming = await conversations.append_message(
        conversation.id, base.model_copy(update={"replies_to": private.position})
    )
    plain = await conversations.append_message(conversation.id, base)

    transcript = {one.position: one for one in await _transcript(conversations, conversation.id)}
    assert transcript[naming.position].placement.reach == _scored(OWNER).reach
    assert transcript[plain.position].placement == Placement()


async def _transcript(conversations: FakeConversationStore, conversation_id: str) -> list[Any]:
    page = await conversations.transcript(conversation_id)
    assert page is not None
    return list(page.entries)


# --- a message sent on a yes beyond the mark -----------------------------------------------


async def test_a_message_on_a_yes_beyond_the_mark_takes_the_place_s_audience() -> None:
    """§5:5, ADR-0396 §8:3's last limb: the place's audience; the work's mark unchanged."""
    with _working(ANYONE, NO_ONES_MEMORY) as state:
        assert state.mark == NO_ONE
        message = await _reply(state, on_a_yes=True)
        assert state.mark == NO_ONE, "a yes widens no mark"
        assert state.score_for(HOME) == Placement(
            reach=NO_ONE, set_by=PlacementSetter.DERIVED, set_at=AT
        )
    assert message.placement.reach == _scored(CHATS_AUDIENCE).reach


async def test_only_a_ticket_s_text_is_sent_on_a_yes(monkeypatch: pytest.MonkeyPatch) -> None:
    """The phases mark a ticket's text, and only it, as sent on a yes (ADR-0408 §5:1)."""
    handed: list[Fitted] = []
    deliver = telegram._PlaceWriter.deliver

    async def spying(self: telegram._PlaceWriter, fitted: Fitted, *, effect_id: str) -> Any:
        handed.append(fitted)
        return await deliver(self, fitted, effect_id=effect_id)

    monkeypatch.setattr(telegram._PlaceWriter, "deliver", spying)
    line = _Line()
    harness = _hub(line, _Approval())
    await harness.engine.start()
    try:
        await _start(harness, "text me when you're done")
        request = await _a_ticket_for_a_text(harness)
        await _approvals_end(harness, request)
    finally:
        await harness.engine.aclose()

    (ticketed,) = handed
    assert ticketed.on_a_yes is True
    assert Fitted(text="any").on_a_yes is False, "every other text is not"


# --- an open episode, and what no work is shown --------------------------------------------


async def test_an_open_episode_keeps_its_placeholder_and_reaches_no_model() -> None:
    """ADR-0286 §1:3, §6:4, as built: open, the home's people, set by derivation, whatever
    the mark; and a reader feeding a model leaves it out as a missing id."""
    wiring = Wiring()
    state = await _state(wiring, recorded=True, labels=(ANYONE,))
    await wiring.admit(state)
    await _first_pass(wiring, state, ANYONES_INPUT)
    opened = await _stored(wiring)

    assert state.mark == ANYONE
    assert is_open_episode(opened)
    assert opened.placement == STORED_TODAYS
    assert opened.placement.set_by is PlacementSetter.DERIVED
    assert without_open_episodes({opened.id: opened}) == {}


# --- a memory, a note, a task and a request: as built (ADR-0393 §4:3, ADR-0394 §3:5) --------

WORKS: Final = [
    pytest.param(ANYONE, (), ANYONE, id="a-work-at-anyone"),
    pytest.param(ANYONE, (OWNERS_MEMORY,), OWNER, id="a-work-at-its-person"),
]
"""A work in a chat set wider: its input's label, what its run was shown, and its privacy."""


@pytest.mark.parametrize(("label", "shown", "privacy"), WORKS)
async def test_a_memory_and_a_note_take_the_work_s_privacy(
    label: PeopleSet, shown: tuple[Block, ...], privacy: PeopleSet
) -> None:
    """``score_for``, which the person calls and the story calls read for every record they
    write in a work: the work's privacy, the place's audience read for none."""
    with _working(label, *shown) as state:
        assert state.score_for(PERSONS) == _scored(privacy)
        assert state.score_for(HOME) == _scored(privacy)


@pytest.mark.parametrize(("label", "shown", "privacy"), WORKS)
async def test_a_task_takes_the_setting_work_s_privacy(
    label: PeopleSet, shown: tuple[Block, ...], privacy: PeopleSet
) -> None:
    world = _World()
    spawner = _spawner(activation())
    call = _task_call(SPAWN, {"instruction": "check back", "delay_minutes": 30})
    with _working(label, *shown), spawning(spawner):
        written = await world.calls.run_claiming(
            call, spawn_effect(spawner.activation_id), match=None, deliberate_repeat=False
        )
    assert isinstance(written, ToolResult)
    (task,) = (await world.plans.export()).scheduled_tasks
    assert (task.placement.reach, task.mark) == (privacy, privacy)


@pytest.mark.parametrize(("label", "shown", "privacy"), WORKS)
async def test_a_request_takes_the_asking_work_s_privacy(
    label: PeopleSet, shown: tuple[Block, ...], privacy: PeopleSet
) -> None:
    plans = FakePlanStore()
    runner = ApprovalCalls(stores=holder(plans=plans), expiry=_DAY, now=lambda: AT, wake=_nothing)
    with _working(label, *shown), asking(_asker()):
        answer = await runner.run_claiming(_call(), _effect(), match=None, deliberate_repeat=False)
    assert isinstance(answer, ToolResult)
    (request,) = (await plans.export()).approval_requests
    assert (request.placement.reach, request.mark) == (privacy, privacy)


# --- §6:4: nothing written before is re-labelled ------------------------------------------


async def test_a_record_written_before_keeps_its_score() -> None:
    """A transcript message scored the owner stays so; a later work's write touches it not."""
    conversations = FakeConversationStore(now=lambda: AT)
    conversation = await conversations.start(score=placed_home_stamps(HOME, Placement()))
    earlier = await conversations.append_message(
        conversation.id,
        NewMessage(
            author=MessageAuthor.ASSISTANT,
            score=message_score(
                home=HOME,
                placement=_scored(OWNER),
                say=OWNER_SENDER_SAID[0],
                level=OWNER_SENDER_SAID[1],
            ),
            text="an earlier reply, scored the owner",
        ),
    )
    with _working(ANYONE) as state:
        say, level = state.said_now()
        await conversations.append_message(
            conversation.id,
            NewMessage(
                author=MessageAuthor.ASSISTANT,
                score=message_score(
                    home=HOME,
                    placement=state.sent_score(HOME, CHATS_AUDIENCE),
                    say=say,
                    level=level,
                ),
                text="a later reply",
            ),
        )
    transcript = {one.position: one for one in await _transcript(conversations, conversation.id)}
    assert transcript[earlier.position].placement.reach == _scored(OWNER).reach
