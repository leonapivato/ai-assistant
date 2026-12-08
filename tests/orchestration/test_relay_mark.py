"""Understanding's relay mark, through the readers that read it (ADR-0351 §5:6-§5:14, §6, §8).

A pasted email typed into the hub chat carries the owner's words by its parties, and
understanding may mark it relayed: carrying words its sender did not write themselves.
The mark only lowers what follows (§5:8). Each case drives an activation through the
engine with the phases wired, or the coordinator's takeover step and waits, and reads
what the mark did:

- the input carries no authority, so planning is offered no stop call and a yes it
  carries approves nothing; the activation has read outside content; a support pointing
  at it is held by unknown (§5:13, §6:5, §7:6), while an unmarked typed message keeps its
  authority, its standing and its holder;
- the mark holds for the rest of the activation (§5:9);
- the class an absorption, an offer and a wait compare is read with the mark (§8:5), and
  the mark travels with every input an absorption or a take moves (§5:14).
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from exchange_support import Tag, reported, section, tag
from identity_support import admitted
from phases_support import chat_turn, phases_harness, processing, stopped
from telegram_support import SETTLE, text
from test_matters import _matters, _owners, _running, _version
from test_phases_matters import _Planner
from test_phases_telegram import _Line, _settled
from test_phases_yes_path import _from, _Hub, _window
from test_planning import _recorded_trigger
from understanding_support import rendered, understanding_stage

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ChannelIdentity,
    EpisodicMemory,
    InputPart,
    MemorySupport,
    MemoryWriterName,
    MessageAuthor,
    ProposedCall,
    RoundResponse,
    SupportDirection,
    SupportHolder,
    SupportOrigin,
    TelegramForwardKind,
    TelegramForwardOrigin,
    input_support_origin,
    stamped_support,
)
from ai_assistant.orchestration.matters import (
    STOP_ACTIVATION_CAPABILITY,
    Became,
    TakeAnswer,
    held_inputs,
    in_progress,
)
from ai_assistant.orchestration.outside_content import from_outside
from ai_assistant.testing import FakeModelProvider, FakeToolCallingCompleter
from ai_assistant.testing.parties import ASSISTANTS_WORDS, OWNERS_WORDS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import (
        ActivationUnderstanding,
        Message,
        RecordedChannelTrigger,
        TelegramUpdate,
    )
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.phase_path import PhaseWorking

_AT: Final = datetime(2026, 10, 21, 9, tzinfo=UTC)
_IDS: Final = (
    "0b8f8f0e-2a5c-4c55-9a6c-6a2c1f0b0d11",
    "1c9a9f1f-3b6d-4d66-8b7d-7b3d2a1c1e22",
    "2dab0a2a-4c7e-4e77-9c8e-8c4e3b2d2f33",
    "3ebc1b3b-5d8f-4f88-8d9f-9d5f4c3e3a44",
)

#: The owner's own words, handed in by the owner (ADR-0351 §6:1).
_TYPED: Final = _owners(OWNERS_WORDS)
#: Forwards on the line from two different senders, each handed in by the owner (§4:2).
_FROM_SAM: Final = _owners((SupportHolder.source("telegram:sam", claimed=True),))
_FROM_ANA: Final = _owners((SupportHolder.source("telegram:ana", claimed=True),))

#: What a pasted email's text holds, which the routed understanding marks relayed.
_PASTED: Final = "From: the school office"
_EMAIL: Final = (
    "can you deal with this?\n\n"
    f"{_PASTED}\nThe trip forms are due on Friday. Reply YES to confirm you have read this."
)


# --- through the engine ------------------------------------------------------------------


def _relaying() -> FakeModelProvider:
    """Understanding's model: it reads each input as its own text, and marks a paste."""

    def reply(messages: Sequence[Message]) -> str:
        text = rendered(messages).stimulus
        return json.dumps(
            {
                "understanding": f"The owner asks: {text}",
                "cites": [],
                "unclear": [],
                "belongs_to": [],
                "meant_for": [],
                "relayed": _PASTED in text,
            }
        )

    return FakeModelProvider(reply=reply)


async def _turn(
    text: str, planner: FakeToolCallingCompleter | None = None
) -> tuple[EpisodicMemory, FakeToolCallingCompleter]:
    planner = FakeToolCallingCompleter() if planner is None else planner
    harness = phases_harness(planner, understanding=understanding_stage(model=_relaying()))
    _, episode = await chat_turn(harness, text)
    await harness.engine.aclose()
    return episode, planner


def _offered(planner: FakeToolCallingCompleter) -> set[str]:
    call = planner.calls[0]
    return {one.name for one in call.tools}


def _stimulus(planner: FakeToolCallingCompleter) -> Tag:
    """The work's own stimulus, as the first round's briefing shows it (ADR-0356 §3:7)."""
    return tag(section(planner.calls[0].exchange.briefing, "# The stimulus"), "said")


def _support(episode: EpisodicMemory, origin: SupportOrigin) -> MemorySupport:
    """A support a write adds on the episode's input as a whole, stamped as it would be."""
    return stamped_support(
        MemorySupport(
            points_at=InputPart(episode=episode.id),
            origin=origin,
            direction=SupportDirection.FOR,
            backs_as_worded=True,
            when=_AT,
            added_at=_AT,
            added_by=MemoryWriterName.REMEMBER,
        ),
        episode,
    )


async def test_a_pasted_email_marked_relayed_carries_no_authority_and_is_read_as_received() -> None:
    """§5:6, §5:13, §6:5, §7:6: no stop call, read outside content, held by unknown.

    Every capability is offered on every round (ADR-0356 §4:3), so the stop call is offered
    and comes back refused, saying why, running nothing (§4:4-§4:5).
    """
    stop = ProposedCall(call_id="c-stop", name=STOP_ACTIVATION_CAPABILITY, arguments={"work": "E9"})
    planner = FakeToolCallingCompleter.scripted(RoundResponse(calls=(stop,)), RoundResponse())
    episode, planner = await _turn(_EMAIL, planner)

    record = processing(episode)
    assert [one.relayed for one in record.understanding] == [True]
    assert record.trigger.parties == OWNERS_WORDS, "the relay mark changes no party (§5:8)"
    offered = _offered(planner)
    assert {STOP_ACTIVATION_CAPABILITY} <= offered
    (refused,) = reported(planner.calls[1], 0)
    # The relay mark takes no authority away, the count mode's reading of §6:5 having ended
    # with the check's swap (ADR-0441 §8:1, ADR-0397 §2:7): the stop call is refused for
    # naming nothing the work was shown. On ``main`` it was refused for want of authority.
    assert refused["outcome"] == "refused"
    assert "names nothing you were shown" in refused["because"]
    # Shown, marked relayed: its words are the owner's, carrying no authority (ADR-0356
    # §3:7).
    assert _stimulus(planner).get("relayed") == "yes"
    assert from_outside(episode), "it has read outside content (§5:13)"
    assert episode.content == record.understanding[-1].meaning, (
        "its input is not searched as the owner's words (ADR-0284 §7:2)"
    )
    origin = input_support_origin(record, None)
    assert origin is SupportOrigin.OUTSIDE_INPUT
    assert _support(episode, origin).holder == SupportHolder.unknown()


async def test_an_unmarked_typed_message_keeps_its_authority_its_standing_and_its_holder() -> None:
    """§5:8: an input understanding does not mark reads exactly as its parties give it."""
    episode, planner = await _turn("book a table for four at Luigi's on Friday")

    record = processing(episode)
    assert [one.relayed for one in record.understanding] == [False]
    assert {STOP_ACTIVATION_CAPABILITY} <= _offered(planner)
    assert _stimulus(planner).get("relayed") is None
    assert not from_outside(episode)
    origin = input_support_origin(record, None)
    assert origin is SupportOrigin.USER_MESSAGE
    assert _support(episode, origin).holder == SupportHolder.person(OWNER_PERSON_ID)
    assert _TYPED.authority == (OWNER_PERSON_ID,)
    assert _TYPED.meets(_TYPED, relayed=False, other_relayed=False)


def _begun(trigger: RecordedChannelTrigger) -> PhaseWorking:
    """A hub chat turn's working set, begun on one message the owner typed."""
    hub = _Hub()
    path = hub.phases(hub.harness)
    with admitted():
        return path.begin(
            activation_id="a-2",
            window=_window(_from(MessageAuthor.USER)),
            conversation_id="c-1",
            trigger=trigger,
            owner_records=True,
        )


def _read(working: PhaseWorking) -> tuple[bool, bool, bool]:
    """Whether it carries a person's authority, its trigger is outside, it has read outside."""
    return (
        working.authority is not None,
        working.outside_trigger,
        working.read_outside_content,
    )


def test_a_yes_in_a_relayed_paste_approves_nothing() -> None:
    """§6:5, ADR-0321 §3:3: the authority a yes it carries is handed is taken away.

    Authorizing's yes rule refuses a yes without the user's authority
    (``test_a_yes_without_the_users_authority_approves_nothing``); this is the working
    set's authority it reads, before and after the version that marks the input.
    """
    working = _begun(_recorded_trigger(OWNERS_WORDS))
    assert _read(working) == (True, False, False)

    # From lane Q2c no relay mark takes the authority away (ADR-0397 §2:7, ADR-0441 §8:1);
    # its voice reaches the check through the score (§4:3). ``main``: (False, True, True).
    working.understood(1, relayed=True)
    assert _read(working) == (True, True, True)

    working.understood(2, relayed=False)
    assert _read(working) == (True, True, True), "the mark holds from the version (§5:9)"


def test_a_relayed_input_an_append_brings_takes_the_authority_away() -> None:
    """§5:13, §8:5: an activation holding a relayed input carries the user's authority
    only where every input does, from the append that brings it."""
    working = _begun(_recorded_trigger(OWNERS_WORDS))
    paste = _running("chat", _IDS[0], order=1, standing=_TYPED)
    _with(paste, relayed=True)
    (brought,) = held_inputs(paste, at=_AT)

    working.take_joined((brought,), None)

    # ``main``: (False, False, True); no relay mark takes it away from lane Q2c (§8:1).
    assert _read(working) == (True, False, True), "its trigger's own input is not relayed"


def test_a_reminder_coming_due_carries_no_authority() -> None:
    """§6:4: a Task Scheduler input's parties are the assistant's statement alone."""
    hub = _Hub()
    path = hub.phases(hub.harness)
    with admitted(
        ChannelIdentity(channel_type="task_scheduler", instance_id="schedule"), senders=()
    ):
        working = path.begin_task(
            activation_id="a-3",
            trigger=_recorded_trigger(ASSISTANTS_WORDS),
            lineage=(),
            owner_records=True,
        )

    assert _read(working) == (False, False, False), "the assistant's, not outside (§5:2)"
    assert not _TYPED.meets(
        _owners(ASSISTANTS_WORDS),
        relayed=False,
        other_relayed=False,
    )


# --- on the line, through admission ---------------------------------------------------------


class _LineUnderstanding(FakeModelProvider):
    """Understanding's model for the line: an input saying ``continues`` is meant for every
    concurrent stimulus it is shown, and one holding :data:`_PASTED` is relayed."""

    def __init__(self) -> None:
        super().__init__(reply=self._reply)

    @staticmethod
    def _reply(messages: Sequence[Message]) -> str:
        message = rendered(messages)
        text = message.stimulus
        running = [str(one["label"]) for one in message.concurrent()]
        return json.dumps(
            {
                "understanding": text,
                "cites": [],
                "unclear": [],
                "belongs_to": [],
                "meant_for": running if "continues" in text else [],
                "relayed": _PASTED in text,
            }
        )


def _forwarded(name: str, account_id: int) -> TelegramForwardOrigin:
    return TelegramForwardOrigin(kind=TelegramForwardKind.USER, name=name, account_id=account_id)


async def _on_the_line(
    older: TelegramUpdate, older_text: str, newer: TelegramUpdate
) -> tuple[EpisodicMemory, EpisodicMemory]:
    """The older update's activation held in planning, then the newer one on the line.

    Returns:
        The older's frozen episode and the newer's.
    """
    line = _Line()
    planner = _Planner()
    entered, release = planner.hold(older_text)
    harness = phases_harness(
        planner,
        telegram=line.seams,
        understanding=understanding_stage(model=_LineUnderstanding()),
    )
    line.fake.hold(older)
    await harness.engine.start()
    await asyncio.wait_for(entered.wait(), SETTLE)
    line.fake.hold(newer)
    found = await _settled(harness, 1)
    release.set()
    found = await _settled(harness, 2)
    await harness.engine.aclose()
    first, second = sorted(found, key=lambda one: one.occurred_at)
    return first, second


async def test_on_the_line_a_forward_continuing_another_from_a_different_sender_absorbs_it() -> (
    None
):
    """ADR-0351 §4:2, §8:5: each forward is handed in by the owner, established, and is
    outside with no authority, so the newer takes the older in, whoever sent each."""
    older, newer = await _on_the_line(
        text(1, "Dinner at 8 on Friday?", forward=_forwarded("Sam", 5)),
        "Dinner at 8 on Friday?",
        text(2, "continues: and bring the wine", minute=1, forward=_forwarded("Ana", 6)),
    )

    stopped(older)
    absorber = processing(newer)
    (joined,) = absorber.joined
    assert joined.taken_over_from == processing(older).activation_id
    assert [one.party for one in joined.messages] == [SupportHolder.source("5", claimed=True)]
    assert absorber.trigger.parties == (SupportHolder.source("6", claimed=True),)
    assert not joined.relayed


async def test_on_the_line_a_forward_after_a_relayed_paste_leaves_it_with_its_mark() -> None:
    """ADR-0351 §5:14: the paste's own episode records its input relayed. On ``main`` a
    stage built counting read the paste, and the forward, as carrying no authority, so the
    forward absorbed the paste and its episode recorded the joined input relayed; from lane
    Q2c both carry the owner's (ADR-0441 §8:1, ADR-0439 §10:2), as a deciding stage read
    them on ``main``, and neither takes the other in."""
    pasted = f"{_PASTED}\nThe trip forms are due on Friday."
    older, newer = await _on_the_line(
        text(1, pasted),
        pasted,
        text(2, "continues: Sam's take on it", minute=1, forward=_forwarded("Sam", 5)),
    )

    assert [one.relayed for one in processing(older).understanding] == [True]
    assert processing(older).joined == ()
    assert processing(newer).joined == ()


# --- §8:5: the class the takeover step and the waits compare ------------------------------


def _with(
    state: ActivationState, *continues: str, relayed: bool = False
) -> ActivationUnderstanding:
    """Record ``state``'s next understanding version, naming ``continues``."""
    understanding = _version(*continues, version=state.next_understanding_version()).model_copy(
        update={"relayed": relayed}
    )
    state.understood(understanding, limit=4)
    return understanding


def test_a_relay_mark_recorded_since_the_episode_was_written_withholds_its_text() -> None:
    """ADR-0349 §5:6 as ADR-0351 §5:7 amends it: an in-progress entry reads the mark as
    the activation holds it now, not as its stored episode last recorded it."""
    paste = _running("chat", _IDS[0], order=1, standing=_TYPED, text=_EMAIL)
    viewer = _running("other", _IDS[1], order=2, standing=_TYPED)
    _with(paste, relayed=True)
    stored = paste.capture.written if paste.capture is not None else None
    assert isinstance(stored, EpisodicMemory)
    assert stored.processing_record is not None
    assert not stored.processing_record.understanding, "written before the mark"

    (entry,) = in_progress([paste, viewer], viewer=_IDS[1], person=OWNER_PERSON_ID, supply=None)

    assert entry.outside
    assert entry.input is None
    assert [one.brief for one in entry.inputs] == [None]


def test_a_forward_continuing_another_from_a_different_sender_absorbs_it() -> None:
    """§8:5: both outside, both with no authority; their parties need not be equal."""
    older = _running("a", _IDS[0], order=1, standing=_FROM_SAM)
    newer = _running("a", _IDS[1], order=2, standing=_FROM_ANA)
    _with(older)
    matters = _matters([older, newer])

    _, absorbed = matters.merge(newer, _with(newer, _IDS[0]), at=_AT)

    assert absorbed == [_IDS[0]]


def test_a_typed_message_absorbs_no_forwards_activation_and_is_absorbed_by_none() -> None:
    """§8:5: the owner's own words and a forward are of different classes."""
    for older_standing, newer_standing in ((_FROM_SAM, _TYPED), (_TYPED, _FROM_SAM)):
        older = _running("a", _IDS[0], order=1, standing=older_standing)
        newer = _running("b", _IDS[1], order=2, standing=newer_standing)
        _with(older)
        matters = _matters([older, newer])

        decided, absorbed = matters.merge(newer, _with(newer, _IDS[0]), at=_AT)

        assert absorbed == []
        assert [one.became for one in decided] == [Became.NOT_TAKEN]


def test_an_input_whose_parties_are_unknown_absorbs_nothing_and_is_absorbed_by_nothing() -> None:
    """§8:5: ``None`` parties meet the condition with no input."""
    unknown = _owners(None)
    for older_standing, newer_standing in (
        (unknown, _TYPED),
        (_TYPED, unknown),
        (unknown, unknown),
    ):
        older = _running("a", _IDS[0], order=1, standing=older_standing)
        newer = _running("b", _IDS[1], order=2, standing=newer_standing)
        _with(older)
        matters = _matters([older, newer])

        _, absorbed = matters.merge(newer, _with(newer, _IDS[0]), at=_AT)

        assert absorbed == []


def test_a_typed_message_absorbs_no_relayed_paste_and_is_absorbed_by_none() -> None:
    """§8:5's closing line: the mark moves the paste into the outside class."""
    for older_relayed, newer_relayed in ((True, False), (False, True)):
        older = _running("a", _IDS[0], order=1, standing=_TYPED)
        newer = _running("b", _IDS[1], order=2, standing=_TYPED)
        _with(older, relayed=older_relayed)
        matters = _matters([older, newer])

        _, absorbed = matters.merge(newer, _with(newer, _IDS[0], relayed=newer_relayed), at=_AT)

        assert absorbed == []
    both = _running("a", _IDS[0], order=1, standing=_TYPED)
    again = _running("b", _IDS[1], order=2, standing=_TYPED)
    _with(both, relayed=True)
    _, absorbed = _matters([both, again]).merge(again, _with(again, _IDS[0], relayed=True), at=_AT)
    assert absorbed == [_IDS[0]], "two relayed pastes are both outside, so they meet"


def test_a_forward_absorbing_a_relayed_paste_records_and_carries_the_relay_mark() -> None:
    """§5:14: recorded on the joined input in the step that appends it, and kept."""
    paste = _running("chat", _IDS[0], order=1, standing=_TYPED)
    forward = _running("line", _IDS[1], order=2, standing=_FROM_SAM)
    _with(paste, relayed=True)
    matters = _matters([paste, forward])

    _, absorbed = matters.merge(forward, _with(forward, _IDS[0]), at=_AT)

    assert absorbed == [_IDS[0]]
    assert [(one.taken_over_from, one.relayed) for one in forward.joined] == [(_IDS[0], True)]

    # A later version of the absorber that marks nothing leaves it relayed.
    later = _with(forward, relayed=False)
    assert not later.relayed
    assert [one.relayed for one in forward.joined] == [True]

    # The absorber's episode, frozen before any further version, keeps it.
    frozen = forward.open_processing()
    assert [one.relayed for one in frozen.joined] == [True]

    # A newer activation absorbing the absorber carries the mark again.
    newest = _running("line", _IDS[2], order=3, standing=_FROM_ANA)
    matters = _matters([paste, forward, newest])
    _, absorbed = matters.merge(newest, _with(newest, _IDS[1]), at=_AT)
    assert absorbed == [_IDS[1]]
    assert [(one.taken_over_from, one.relayed) for one in newest.joined] == [
        (_IDS[1], False),
        (_IDS[1], True),
    ]


def test_a_take_of_an_offered_relayed_input_records_the_relay_mark() -> None:
    """§5:14: the take appends the offered input with its relay mark, read as it takes."""
    older = _running("a", _IDS[0], order=1, standing=_FROM_SAM)
    older.committed = True
    _with(older)
    newer = _running("a", _IDS[1], order=2, standing=_TYPED)
    matters = _matters([older, newer])

    decided, absorbed = matters.merge(newer, _with(newer, _IDS[0], relayed=True), at=_AT)

    assert absorbed == []
    assert [one.became for one in decided] == [Became.OFFERED]
    answered = matters.answer(older, _IDS[1], take=True, reason=None)
    assert answered.came_to is TakeAnswer.TAKEN
    assert [(one.taken_over_from, one.relayed) for one in older.joined] == [(_IDS[1], True)]


async def test_an_older_forward_about_to_act_waits_for_a_newer_paste_not_yet_understood() -> None:
    """§8:5's waits: an input no version covers is read both ways, so the forward waits;
    once marked relayed, the paste absorbs it."""
    forward = _running("line", _IDS[0], order=1, standing=_FROM_SAM)
    _with(forward)
    paste = _running("chat", _IDS[1], order=2, standing=_TYPED)
    matters = _matters([forward, paste])
    loop = asyncio.get_running_loop()

    assert not await matters.before_act(forward, loop.time() + 0.05), "it waited"

    waiting = asyncio.ensure_future(matters.before_act(forward, loop.time() + 5))
    await asyncio.sleep(0.01)
    assert not waiting.done(), "it waits for the paste's understanding"
    understood = _with(paste, _IDS[0], relayed=True)
    decided, absorbed = matters.merge(paste, understood, at=_AT)
    paste.takeovers[understood.version] = decided
    matters.changed()

    assert absorbed == [_IDS[0]]
    assert await asyncio.wait_for(waiting, 1), "its decision settles the paste"
    assert forward.stopped


async def test_a_forward_about_to_act_waits_for_no_typed_message_understood_unmarked() -> None:
    """§8:5: once covered, a typed message is of the owner's own class, so nothing waits."""
    forward = _running("line", _IDS[0], order=1, standing=_FROM_SAM)
    _with(forward)
    typed = _running("chat", _IDS[1], order=2, standing=_TYPED)
    _with(typed)
    matters = _matters([forward, typed])
    loop = asyncio.get_running_loop()

    assert await matters.before_act(forward, loop.time() + 0.05)
