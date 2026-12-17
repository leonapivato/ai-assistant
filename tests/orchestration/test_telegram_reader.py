"""The Telegram line's reader, against a fake Telegram (ADR-0323 §4, §5, §6:10, §10).

Driven with a stand-in for the engine's activation, which takes the input in as the
engine's does, so each case reads what the reader brought in and what it told
Telegram. What comes in is a text message or a forward from the configured account in
its private chat with the bot (§5:1); anything else is ignored and recorded nowhere
(§5:2), and a non-text message is answered by rule (§5:3). Every input starts its own
activation once its start wait has passed (ADR-0332 §5:3), whatever runs (ADR-0349
§8:1-§8:2), and the reader keeps polling, paced, while anything runs (ADR-0332
§8:7-§8:8, amending §5:7). What the start wait holds the engine is told of (ADR-0349
§7:12). A bare ``/stop`` with its entity stops every activation running from the chat
and is answered by rule once (ADR-0332 §8, ADR-0349 §4:3). An update is confirmed
only once dealt with (§5:6), and one taken in or answered once is never taken in or
answered again (§5:9). After a restart the
activation it cut off gets the one fixed message (§6:10). The window is the line's
recent episodes (§10).
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Final, Literal

import pytest
from identity_support import owners_identities
from sight_support import SIGHT, sight_of
from story_support import episode
from telegram_support import (
    AT,
    CHAT,
    REFERENCE,
    SETTLE,
    YieldingTelegram,
    photo,
    stop_command,
    text,
)

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallOutcomeKind,
    ChannelIdentity,
    DeliveryStatus,
    EpisodicMemory,
    JoinedInput,
    MessageAuthor,
    PlanningRound,
    ProcessingReason,
    ProcessingStatus,
    ProposedCall,
    RecordedCall,
    RecordedDelivery,
    RecordedInputMessage,
    RecordHome,
    RequestedCall,
    Say,
    Score,
    SupportHolder,
    Sureness,
    TelegramCallKind,
    TelegramCallOutcome,
    TelegramFailure,
    TelegramForwardKind,
    TelegramForwardOrigin,
    TelegramIntake,
    TelegramIntakeKind,
    TelegramMessage,
    TelegramQuotedMessage,
    TelegramUpdate,
    ToolOutcome,
    Unknown,
    converted_score,
    derived_level,
    derived_say,
    reach_score,
    said_score,
)
from ai_assistant.orchestration.approval_calls import OUTSIDE_LINE, CardFacts
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.channel_kinds import place_of
from ai_assistant.orchestration.chat import CHAT_WINDOW_SIZE, COULDNT_FINISH, couldnt_finish_text
from ai_assistant.orchestration.matters import HeldInput
from ai_assistant.orchestration.said import Recorded, Said
from ai_assistant.orchestration.telegram import (
    DEFAULT_TELEGRAM_START_WAIT,
    INTERRUPTED_LINE,
    NON_TEXT_LINE,
    NOTHING_RUNNING_LINE,
    POLL_BACKOFF,
    RUNNING_POLL_PACE,
    STOPPED_LINE,
    TYPING_RENEWAL,
    UNAVAILABLE_BACKOFF,
    TelegramCards,
    TelegramInput,
    TelegramLineSeams,
    TelegramReader,
    TelegramWriter,
    is_stop_command,
    line_channel,
)
from ai_assistant.orchestration.understanding import LineMessage, TranscriptWindow, WrittenBy
from ai_assistant.orchestration.work_facts import LINE_ACCOUNT_KIND
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeIdentityStore,
    FakeMemoryStore,
    FakePlanStore,
    FakeStoryStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
)
from ai_assistant.testing.parties import OWNER_READ, OWNER_SENDER, OWNERS_WORDS
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps, with_its_parts
from ai_assistant.testing.telegram import GET_UPDATES, SEND_MESSAGE

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from ai_assistant.core.protocols import IdentityStore, PlanStore
    from ai_assistant.core.types import Sight


class _Hold(HeldInput):
    """A held input recording what the reader told of it, in order."""

    def __init__(self, place: ChannelIdentity, told: list[tuple[str, str | None]]) -> None:
        super().__init__(place=place)
        self._told = told
        told.append(("held", None))

    def admitted(self, activation_id: str) -> None:
        super().admitted(activation_id)
        self._told.append(("admitted", activation_id))

    def release(self) -> None:
        super().release()
        self._told.append(("released", self.activation_id))


def _bound_away(
    written: Callable[
        [str, Sequence[str], Sequence[int] | None], Awaitable[Mapping[int, WrittenBy]]
    ],
) -> Callable[
    [str, Sequence[str], Sequence[int] | None, PlanStore], Awaitable[Mapping[int, WrittenBy]]
]:
    """A case's ``written`` stand-in, taking the bound plan store the reader hands it."""

    async def bound(
        place: str, activations: Sequence[str], positions: Sequence[int] | None, plans: PlanStore
    ) -> Mapping[int, WrittenBy]:
        del plans
        return await written(place, activations, positions)

    return bound


class _Line:
    """A reader over the fakes, its activation a stand-in that takes the input in."""

    def __init__(  # noqa: PLR0913 — the fakes, the writers' links, and the two bounds a case varies
        self,
        *,
        client: FakeTelegramBotClient | None = None,
        intake: FakeTelegramIntakeRecord | None = None,
        memory: FakeMemoryStore | None = None,
        written: Callable[
            [str, Sequence[str], Sequence[int] | None], Awaitable[Mapping[int, WrittenBy]]
        ]
        | None = None,
        poll_bound: timedelta = timedelta(seconds=2),
        start_wait: timedelta = DEFAULT_TELEGRAM_START_WAIT,
        plans: FakePlanStore | None = None,
        identities: IdentityStore | None | Literal["owners"] = "owners",
        written_bound: Callable[
            [str, Sequence[str], Sequence[int] | None, PlanStore],
            Awaitable[Mapping[int, WrittenBy]],
        ]
        | None = None,
        sight: Sight | None = None,
    ) -> None:
        self.fake = client or FakeTelegramBotClient(chat_id=CHAT, first_message_id=900)
        # ADR-0420 §6:12: the hub's own lines are read from this store's records, the
        # cards' requests among its others, where a case hands it one.
        self.plans = plans if plans is not None else FakePlanStore(now=lambda: AT)
        self.intake = intake or FakeTelegramIntakeRecord()
        self.memory = memory or FakeMemoryStore(now=lambda: AT)
        self.telegram = YieldingTelegram(self.fake)
        # ADR-0377 §2, §5:1: who taps and who sends `/stop` are read through the links, the
        # line's account linked to the owner unless a case names another store, or none.
        self.identities = owners_identities() if identities == "owners" else identities
        # ADR-0361 §4: the line's approval cards, where a case hands it a plan store.
        self.cards = (
            None
            if plans is None
            else TelegramCards(
                client=self.telegram,
                intake=self.intake,
                channel=line_channel(REFERENCE, CHAT),
                send_bound=timedelta(seconds=1),
                plans=plans,
                memory=self.memory,
                identities=self.identities,
                person=OWNER_PERSON_ID,
                now=lambda: AT,
            )
        )
        self.seams = TelegramLineSeams(
            client=self.telegram,
            intake=self.intake,
            reference=REFERENCE,
            poll_wait=timedelta(0),
            poll_bound=poll_bound,
            send_bound=timedelta(seconds=1),
            start_wait=start_wait,
            cards=self.cards,
        )
        # ADR-0383 §7:9: the sight each input's window is read by, the owner's work's
        # unless a case names another.
        self.sight = sight if sight is not None else sight_of(at=AT)
        self.rests: list[float] = []
        self.inputs: list[TelegramInput] = []
        # Each input's window, read as the engine's activation reads it once admitted.
        self.windows: list[TranscriptWindow] = []
        self.marked: list[tuple[int, ...]] = []
        self.held_then: list[dict[int, TelegramIntake]] = []
        self.gate: asyncio.Event | None = None
        # Where set, each activation marks its input only once it is.
        self.marking: asyncio.Event | None = None
        # Where set, the reader's rests last until it is.
        self.pause: asyncio.Event | None = None
        self.entered = asyncio.Event()
        self.closing = False
        # ADR-0332 §8: what the reader handed the stop, which stops what runs.
        self.stops: list[str] = []
        # ADR-0349 §7:12: what the reader told of the input its start wait held.
        self.told: list[tuple[str, str | None]] = []
        self._ids = iter(f"act-{n}" for n in range(1, 100))
        self.reader = TelegramReader(
            seams=self.seams,
            writer=TelegramWriter(
                client=self.seams.client,
                intake=self.intake,
                channel=self.seams.channel,
                send_bound=self.seams.send_bound,
                sleep=self._rest,
            ),
            memory=self.memory,
            activate=self._activate,
            stop=self._stop,
            closing=lambda: self.closing,
            mint=lambda: next(self._ids),
            identities=self.identities,
            # ADR-0383 §7:9: the window is read through the holder, by the work's sight.
            stores=BoundStores(
                memory=self.memory,
                stories=FakeStoryStore(now=lambda: AT),
                plans=self.plans,
            ),
            written=written_bound
            if written_bound is not None
            else (None if written is None else _bound_away(written)),
            hold=lambda place: _Hold(place, self.told),
            sleep=self._rest,
        )
        self.task: asyncio.Task[None] | None = None

    async def _rest(self, seconds: float) -> None:
        self.rests.append(seconds)
        if self.pause is not None:
            await self.pause.wait()
        await asyncio.sleep(0.001)

    async def _stop(self, activation_id: str) -> bool:
        self.stops.append(activation_id)
        return True

    async def _activate(self, taken: TelegramInput) -> bool:
        self.inputs.append(taken)
        marked: list[int] = []
        if self.marking is not None:
            await self.marking.wait()
        await self.reader.take_in(taken, into=marked)
        # As the engine's activation does once its input is marked: the window, by the
        # work's sight (ADR-0383 §7:9).
        window = (await self.reader.windowed(taken, sight=self.sight)).window
        assert window is not None
        self.windows.append(window)
        self.marked.append(tuple(marked))
        self.held_then.append(dict(await self.intake.recorded(taken.update_ids)))
        self.entered.set()
        gate = self.gate
        if gate is not None:
            await gate.wait()
        return bool(marked)

    def start(self) -> None:
        self.task = asyncio.ensure_future(self.reader.run())

    async def until(self, check: Callable[[], bool], *, what: str) -> None:
        """Wait for ``check`` to hold, polling the loop; fail rather than hang."""
        deadline = asyncio.get_running_loop().time() + SETTLE
        while not check():
            if asyncio.get_running_loop().time() > deadline:
                msg = f"never settled: {what}"
                raise AssertionError(msg)
            await asyncio.sleep(0.001)

    async def stop(self) -> None:
        self.reader.close()
        assert self.task is not None
        await asyncio.gather(self.task, return_exceptions=True)

    def polls(self) -> list[Mapping[str, object]]:
        return [one.parameters for one in self.fake.calls if one.method == GET_UPDATES]

    def sent(self) -> list[str]:
        return [body for _, body in self.fake.messages]


# --- what comes in (§5:1-§5:3) ----------------------------------------------------------


async def test_a_text_from_the_owner_is_one_input_taken_in_and_then_confirmed() -> None:
    line = _Line()
    line.fake.hold(text(10, "What's on tomorrow?", message_id=55))
    line.start()

    await line.until(
        lambda: any(one.get("offset") == 11 for one in line.polls()),
        what="a later poll confirmed it",
    )
    await line.stop()

    (taken,) = line.inputs
    assert taken.text == "What's on tomorrow?"
    assert taken.channel == line.seams.channel
    # ADR-0351 §2:6, §3:1, §3:2: the message carries its sender's words, as the line
    # declares, once the engine found its sender from the link its account holds; before
    # that, no one's identified.
    assert taken.recorded == (
        RecordedInputMessage(
            text="What's on tomorrow?",
            sent_at=AT,
            position=55,
            party=SupportHolder.unknown(),
            # ADR-0395 §3's second row: no sender established yet, a stranger's at none.
            score=said_score(Say.a_stranger(), Sureness.NONE),
        ),
    )
    assert replace(taken, senders={55: OWNER_READ}).recorded == (
        RecordedInputMessage(
            text="What's on tomorrow?",
            sent_at=AT,
            position=55,
            party=OWNERS_WORDS[0],
            sender=OWNER_SENDER,
            # ADR-0395 §3's first row: the owner's say at the level its link stands at,
            # read beside the sender (ADR-0418 §5:6).
            score=said_score(OWNERS_SAY, Sureness.NORMAL),
        ),
    )
    assert line.marked == [(10,)], "taken in by its activation as it was admitted"
    (held,) = line.held_then[0].values()
    assert (held.kind, held.activation_id) == (TelegramIntakeKind.TAKEN_IN, taken.activation_id)
    assert line.rests[0] == DEFAULT_TELEGRAM_START_WAIT.total_seconds(), (
        "taken in once the start wait has passed (ADR-0332 §5:3)"
    )
    assert line.fake.held == ()
    assert (await line.intake.export()).intake == (), "dropped once Telegram forgot it"


async def test_everything_but_the_owners_own_chat_is_ignored_and_recorded_nowhere() -> None:
    """§5:2: another account, another chat, a bot, a group, or no message at all."""
    line = _Line()
    line.fake.hold(
        text(1, "hi", sender=7, chat=7),
        text(2, "hi", chat=-100, private=False),
        text(3, "hi", sender=7),
        text(4, "hi", bot=True),
        TelegramUpdate(update_id=5),
    )
    line.start()

    await line.until(lambda: line.fake.held == (), what="every update was confirmed")
    await line.stop()

    assert line.inputs == []
    assert line.sent() == [], "the bot answers none of them"
    exported = await line.intake.export()
    assert exported.intake == (), "recorded nowhere"
    assert {one.kind for one in exported.calls} == {TelegramCallKind.POLL}


async def test_a_non_text_message_is_answered_once_by_rule_and_starts_nothing() -> None:
    line = _Line()
    line.fake.hold(photo(3))
    line.start()

    await line.until(lambda: line.fake.held == (), what="the photo was confirmed")
    await line.stop()

    assert line.inputs == []
    assert line.sent() == [NON_TEXT_LINE]
    assert line.polls()[1]["offset"] == 4, "confirmed once the record shows it answered"


async def test_an_update_taken_in_once_is_never_taken_in_again() -> None:
    """§5:9: a duplicate fetch starts no second activation and sends no second line."""
    intake = FakeTelegramIntakeRecord()
    await intake.take_in([8], activation_id="act-earlier")
    await intake.claim_reply(9)
    line = _Line(intake=intake)
    line.fake.hold(text(8, "already in"), photo(9))
    line.start()

    await line.until(lambda: line.fake.held == (), what="both were confirmed as dealt with")
    await line.stop()

    assert line.inputs == []
    assert line.sent() == []


async def test_a_forward_is_taken_in_with_its_original_sender_claimed() -> None:
    origin = TelegramForwardOrigin(kind=TelegramForwardKind.USER, name="Sam", account_id=77)
    line = _Line()
    line.fake.hold(text(1, "Lunch at noon?", forward=origin), text(2, "Is that ok?", minute=1))
    line.start()

    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    (taken,) = line.inputs
    forwarded, own = taken.recorded
    assert forwarded.forwarded_from is not None
    assert (forwarded.forwarded_from.name, forwarded.forwarded_from.account_id) == ("Sam", 77)
    assert own.forwarded_from is None
    (window,) = line.windows
    assert set(window.forwarded) == {1}
    assert [one.author for one in window.input_messages] == [MessageAuthor.USER] * 2


# --- no place waits (ADR-0349 §8:1-§8:2, ADR-0332 §8:7-§8:8) ----------------------------


async def test_what_arrives_while_one_runs_starts_its_own_after_its_start_wait() -> None:
    """ADR-0349 §8:1-§8:2: its own start wait, then its own activation, beside the first."""
    line = _Line()
    line.gate = asyncio.Event()
    line.fake.hold(text(1, "first"))
    line.start()
    await asyncio.wait_for(line.entered.wait(), SETTLE)

    line.fake.hold(text(2, "second", minute=1), text(3, "third", minute=2))
    await line.until(lambda: len(line.inputs) == 2, what="the second was taken in")
    assert not line.gate.is_set(), "while the first still runs"
    assert line.reader.working == tuple(one.activation_id for one in line.inputs)
    assert line.rests.count(DEFAULT_TELEGRAM_START_WAIT.total_seconds()) == 2, (
        "a start wait of its own"
    )

    later = line.inputs[1]
    assert later.text == "second\n\nthird", "what arrived inside one start wait is one input"
    assert [one.sent_at for one in later.recorded] == [
        AT + timedelta(minutes=1),
        AT + timedelta(minutes=2),
    ], "each message keeps its own time (§5:4)"
    line.gate.set()
    await line.until(lambda: line.fake.held == (), what="everything was confirmed")
    await line.stop()
    assert line.reader.working == ()


async def test_an_input_its_activation_did_not_take_in_is_not_confirmed() -> None:
    """§5:6: input is confirmed once its activation is admitted and has marked it."""
    line = _Line()
    line.closing = True  # the engine is closing: nothing is admitted
    line.fake.hold(text(1, "hello"))

    await line.reader.run()

    assert line.inputs == []
    assert line.fake.held != (), "Telegram still holds it, for a restart to take in"


# --- polls (§11:10-§11:11) ----------------------------------------------------------------


async def test_a_poll_cut_off_by_the_close_is_finished_unknown() -> None:
    line = _Line()
    line.fake.hang_next()
    line.start()
    await line.until(lambda: bool(line.polls()), what="the poll was sent")

    await line.stop()

    assert line.task is not None
    assert line.task.cancelled()
    (poll,) = (await line.intake.export()).calls
    assert poll.kind is TelegramCallKind.POLL
    assert poll.outcome is TelegramCallOutcome.UNKNOWN, "never left open"


async def test_a_poll_that_is_not_done_rests_before_the_next() -> None:
    line = _Line()
    line.fake.fail_next(TelegramFailure.REFUSED)
    line.fake.fail_next(TelegramFailure.UNAVAILABLE)
    line.start()

    await line.until(lambda: len(line.polls()) >= 3, what="the reader polled again")
    await line.stop()

    assert line.rests[:2] == [
        POLL_BACKOFF.total_seconds(),
        UNAVAILABLE_BACKOFF.total_seconds(),
    ]


async def test_a_poll_at_its_bound_is_polled_again_at_once_and_takes_nothing_in() -> None:
    line = _Line(poll_bound=timedelta(milliseconds=20))
    line.fake.hang_next()
    line.fake.hold(text(1, "hello"))
    line.start()

    await line.until(lambda: bool(line.inputs), what="the next poll took it in")
    await line.stop()

    first = (await line.intake.export()).calls[0]
    assert first.outcome is TelegramCallOutcome.UNKNOWN
    assert line.rests == [DEFAULT_TELEGRAM_START_WAIT.total_seconds()], (
        "an unknown poll is polled again at once; the one rest is the start wait"
    )


def _polled(line: _Line) -> bool:
    return bool(line.polls())


# --- after a restart (§5:10, §6:10) ---------------------------------------------------------


async def _cut_off(
    status: ProcessingStatus, reason: ProcessingReason, *, confirmed: bool = False
) -> tuple[FakeTelegramIntakeRecord, FakeMemoryStore]:
    """The line's last episode, closed as given; its update 4 still held unless ``confirmed``.

    A confirmed update has left the intake record (§5:6), as the reader confirms an
    activation's updates while it runs (ADR-0332 §8:7): the episode is what remains.
    """
    intake = FakeTelegramIntakeRecord()
    if not confirmed:
        await intake.take_in([4], activation_id="act-cut")
    memory = FakeMemoryStore(now=lambda: AT)
    record = episode("act-cut", channel=line_channel(REFERENCE, CHAT))
    assert record.processing_record is not None
    await memory.add(
        with_its_parts(
            record.model_copy(
                update={
                    "processing_record": record.processing_record.model_copy(
                        update={"status": status, "reason": reason}
                    )
                }
            )
        )
    )
    return intake, memory


async def test_after_a_restart_the_activation_it_cut_off_gets_one_fixed_message() -> None:
    intake, memory = await _cut_off(ProcessingStatus.INTERRUPTED, ProcessingReason.HUB_STOPPED)
    line = _Line(intake=intake, memory=memory)
    line.fake.hold(text(4, "the message it took in"))
    line.start()
    await line.until(lambda: len(line.polls()) >= 2, what="the reader polled")
    await line.stop()

    again = _Line(intake=intake, memory=memory, client=line.fake)
    again.start()
    await again.until(lambda: len(again.polls()) >= 4, what="the reader polled")
    await again.stop()

    assert line.sent() == [INTERRUPTED_LINE], "sent once, after the first restart alone"
    assert line.inputs == [] == again.inputs, "what it took in is not taken in again"
    restart = [
        one for one in (await intake.export()).calls if one.kind is TelegramCallKind.INTERRUPTED
    ]
    assert [one.activation_id for one in restart] == ["act-cut"]


async def test_a_restart_after_its_updates_were_confirmed_still_sends_it() -> None:
    """§6:10 under ADR-0332 §8:7: read from the newest episode, not the intake record."""
    intake, memory = await _cut_off(
        ProcessingStatus.INTERRUPTED, ProcessingReason.HUB_STOPPED, confirmed=True
    )
    line = _Line(intake=intake, memory=memory)
    line.start()
    await line.until(lambda: bool(line.polls()), what="the reader polled")
    await line.stop()

    assert line.sent() == [INTERRUPTED_LINE]


async def test_only_the_lines_newest_episode_is_the_one_a_restart_cut_off() -> None:
    """An older interrupted episode, behind one that finished, sends nothing."""
    intake, memory = await _cut_off(ProcessingStatus.INTERRUPTED, ProcessingReason.HUB_STOPPED)
    await memory.add(episode("act-later", channel=line_channel(REFERENCE, CHAT)))
    line = _Line(intake=intake, memory=memory)
    line.start()
    await line.until(lambda: bool(line.polls()), what="the reader polled")
    await line.stop()

    assert line.sent() == []


async def test_a_restart_that_cut_off_a_cancelled_activation_sends_it_too() -> None:
    intake, memory = await _cut_off(ProcessingStatus.INTERRUPTED, ProcessingReason.CANCELLED)
    line = _Line(intake=intake, memory=memory)
    line.start()
    await line.until(lambda: bool(line.polls()), what="the reader polled")
    await line.stop()

    assert line.sent() == [INTERRUPTED_LINE]


async def test_a_stopped_or_finished_activation_gets_no_restart_message() -> None:
    for status, reason in (
        (ProcessingStatus.INTERRUPTED, ProcessingReason.STOPPED),
        (ProcessingStatus.COMPLETED, ProcessingReason.RETURNED),
    ):
        intake, memory = await _cut_off(status, reason)
        line = _Line(intake=intake, memory=memory)
        line.start()
        await line.until(partial(_polled, line), what="the reader polled")
        await line.stop()

        assert line.sent() == [], f"{status}/{reason} writes nothing new (ADR-0295 §3:3)"


# --- the window (§10, §4:12-§4:13) ------------------------------------------------------------


def _line_episode(
    activation_id: str,
    channel_messages: tuple[RecordedInputMessage, ...],
    *,
    channel: ChannelIdentity,
    rounds: tuple[tuple[str, str], ...] = (),
) -> EpisodicMemory:
    """A frozen episode on the line, its trigger holding ``channel_messages``."""
    record = episode(
        activation_id, channel=channel, text="\n\n".join(one.text for one in channel_messages)
    )
    processing = record.processing_record
    assert processing is not None
    return with_its_parts(
        record.model_copy(
            update={
                "processing_record": processing.model_copy(
                    update={
                        "trigger": processing.trigger.model_copy(
                            update={"messages": channel_messages}
                        ),
                        "rounds": tuple(
                            PlanningRound(
                                id=round_id, recorded_at=AT, text=said, score=reach_score(None)
                            )
                            for round_id, said in rounds
                        ),
                    }
                )
            }
        )
    )


#: The line's place, as the records of its messages name it.
_LINE_PLACE: Final = place_of(line_channel(REFERENCE, CHAT))


async def _said(  # noqa: PLR0913 — one knob per field a case varies
    plans: FakePlanStore,
    activation_id: str,
    position: int,
    words: str | None,
    *,
    round_id: str | None = "round:1",
    place: str = _LINE_PLACE,
    at: datetime = AT,
    score: Score | None = None,
    outcome: ToolOutcome = ToolOutcome.SUCCEEDED,
) -> ActivationEffect:
    """One line the hub sent: its message's record, claimed with the words it was to send
    (ADR-0420 §6:12), ``None`` for one claimed before they were recorded, and done at
    ``position``; or, with another ``outcome``, finished not done or unknown and at none."""
    effect = ActivationEffect(
        id=f"effect:{activation_id}:{position}",
        activation_id=activation_id,
        round=round_id,
        place=place,
        claimed_at=at,
        score=score if score is not None else placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        text=words,
    )
    await plans.claim_activation_effect(effect, match=None)
    if outcome is ToolOutcome.SUCCEEDED:
        await plans.finish_activation_effect(effect.id, outcome, position=position)
    else:
        reason = "not sent" if outcome is ToolOutcome.FAILED else None
        await plans.finish_activation_effect(effect.id, outcome, reason=reason)
    return effect


async def test_the_window_is_the_lines_recent_episodes_and_a_reply_brings_its_quote_in() -> None:
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    await memory.add(
        _line_episode(
            "act-a",
            (
                RecordedInputMessage(
                    text="Book Friday?",
                    sent_at=AT,
                    position=20,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            channel=channel,
        )
    )
    # ADR-0420 §6:12: the hub's line is read from its record of what was sent.
    plans = FakePlanStore(now=lambda: AT)
    await _said(plans, "act-a", 21, "Shall I book Friday?")
    # An episode on another bot's channel, or of another account, is not this window's.
    for elsewhere in (line_channel("conn-x", CHAT), line_channel(REFERENCE, CHAT + 1)):
        await memory.add(
            _line_episode(
                f"act-{elsewhere.instance_id}",
                (
                    RecordedInputMessage(
                        text="elsewhere",
                        sent_at=AT,
                        position=5,
                        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                    ),
                ),
                channel=elsewhere,
            )
        )

    line = _Line(memory=memory, plans=plans)
    quoted = TelegramQuotedMessage(
        message_id=21, sender_id=1, sender_is_bot=True, text="Shall I book Friday?"
    )
    line.fake.hold(text(30, "yes", message_id=30, reply_to=quoted))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    window = line.windows[0]
    assert window.conversation == channel
    assert [(one.position, one.author, one.text) for one in window.messages] == [
        (20, MessageAuthor.USER, "Book Friday?"),
        (21, MessageAuthor.ASSISTANT, "Shall I book Friday?"),
    ]
    assert window.links == {20: "act-a", 21: "act-a"}
    # ADR-0361 §8:5: the window carries no question mark.
    assert not hasattr(window, "asked")
    (input_message,) = window.input_messages
    assert (input_message.position, input_message.replies_to) == (30, 21)


async def test_the_window_shows_a_message_that_joined_an_earlier_activation() -> None:
    """ADR-0332 §3:16: a joined message is the activation's input, so the window shows it.

    One a takeover brought from another place is that place's, and is not shown.
    """
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    earlier = _line_episode(
        "act-a",
        (
            RecordedInputMessage(
                text="book Riverside",
                sent_at=AT,
                position=20,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        channel=channel,
    )
    processing = earlier.processing_record
    assert processing is not None
    joined = (
        JoinedInput(
            joined_at=AT,
            channel=channel,
            messages=(
                RecordedInputMessage(
                    text="actually Saturday",
                    sent_at=AT,
                    position=21,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        ),
        JoinedInput(
            joined_at=AT,
            channel=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
            messages=(
                RecordedInputMessage(
                    text="for two",
                    sent_at=AT,
                    position=3,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            taken_over_from="act-z",
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        ),
    )
    await memory.add(
        with_its_parts(
            earlier.model_copy(
                update={"processing_record": processing.model_copy(update={"joined": joined})}
            )
        )
    )
    line = _Line(memory=memory)
    line.fake.hold(text(30, "and a table outside", message_id=30))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    window = line.windows[0]
    assert [(one.position, one.author, one.text) for one in window.messages] == [
        (20, MessageAuthor.USER, "book Riverside"),
        (21, MessageAuthor.USER, "actually Saturday"),
    ]
    assert window.links == {20: "act-a", 21: "act-a"}


async def test_a_reply_to_a_message_older_than_the_window_is_brought_in_from_its_quote() -> None:
    line = _Line()
    quoted = TelegramQuotedMessage(message_id=3, sender_id=CHAT, text="my old note")
    line.fake.hold(text(40, "about this", message_id=40, reply_to=quoted))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    window = line.windows[0]
    (replied,) = window.replied_to
    assert isinstance(replied, LineMessage)
    assert (replied.position, replied.author, replied.text) == (
        3,
        MessageAuthor.USER,
        "my old note",
    )
    assert window.links == {}, "nothing links a message the window's records do not name"
    assert window.claimed == {3}, "a quote the assistant did not write is claimed (§4:2)"


async def test_a_fixed_line_telegram_refused_is_still_answered_and_never_sent_again() -> None:
    """§5:3, §5:9: the record holds it answered, so it is confirmed and not re-sent."""
    line = _Line()
    line.telegram.failing_sends.append(TelegramFailure.REFUSED)
    line.fake.hold(photo(1))
    line.start()
    await line.until(lambda: line.fake.held == (), what="the photo was dealt with")
    await line.stop()

    sends = [one for one in line.fake.calls if one.method == SEND_MESSAGE]
    assert len(sends) == 1
    assert line.sent() == []


async def test_a_reply_to_the_last_part_of_a_long_message_finds_its_question_whole() -> None:
    """§4:13, §6:2: the message's position is its last part's, and the window holds it whole."""
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    long_text = "\n\n".join("p" * 3990 for _ in range(5)) + "\n\nWould you prefer Tuesday?"
    await memory.add(
        _line_episode(
            "act-long",
            (
                RecordedInputMessage(
                    text="Tell me everything.",
                    sent_at=AT,
                    position=20,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            channel=channel,
        )
    )
    plans = FakePlanStore(now=lambda: AT)
    await _said(plans, "act-long", 26, long_text)

    line = _Line(memory=memory, plans=plans)
    quoted = TelegramQuotedMessage(
        message_id=26, sender_id=1, sender_is_bot=True, text="Would you prefer Tuesday?"
    )
    line.fake.hold(text(30, "Tuesday", message_id=30, reply_to=quoted))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    window = line.windows[0]
    (said,) = [one for one in window.messages if one.position == 26]
    assert said.text == long_text, "the whole message, its question at its end"
    assert said.text.endswith("Would you prefer Tuesday?")
    assert window.input_messages[0].replies_to == 26


# --- the hub's lines, from their records of what was sent (ADR-0420 §6:12) ----------------

#: A hub conversation, where a message call of a line's activation may also go.
_CONVERSATION = ChannelIdentity(channel_type="conversation", instance_id="c-1")


def _sent(
    round_id: str,
    call_id: str,
    words: str,
    *,
    went: ChannelIdentity,
    status: DeliveryStatus = DeliveryStatus.SENT,
) -> RecordedCall:
    """A ``text`` call's entry: what it sent, where and how (ADR-0356 §8:4)."""
    outcome = {
        DeliveryStatus.SENT: CallOutcomeKind.DONE,
        DeliveryStatus.FAILED: CallOutcomeKind.NOT_DONE,
        DeliveryStatus.UNKNOWN: CallOutcomeKind.UNKNOWN,
    }[status]
    reason = None if status is DeliveryStatus.SENT else "it did not go"
    return RecordedCall(
        round=round_id,
        call_id=call_id,
        capability="text",
        effect=True,
        outcome=outcome,
        reason=reason,
        delivered=RecordedDelivery(words=words, went=went, status=status, reason=reason),
        recorded_at=AT,
    )


def _calling_episode(
    activation_id: str,
    channel_messages: tuple[RecordedInputMessage, ...],
    *,
    channel: ChannelIdentity,
    rounds: tuple[tuple[str, tuple[str, ...]], ...],
    entries: tuple[RecordedCall, ...],
) -> EpisodicMemory:
    """A frozen episode on the line in ADR-0356's shape: rounds with no text, and entries.

    Each round is its id and its calls' ids, every one a ``text`` call; ``entries`` are
    the episode's call entries, in the order they were appended.
    """
    record = _line_episode(activation_id, channel_messages, channel=channel)
    processing = record.processing_record
    assert processing is not None
    return with_its_parts(
        record.model_copy(
            update={
                "processing_record": processing.model_copy(
                    update={
                        "rounds": tuple(
                            PlanningRound(
                                id=round_id,
                                recorded_at=AT,
                                calls=tuple(
                                    ProposedCall(call_id=one, name="text", arguments={"words": "x"})
                                    for one in calls
                                ),
                                score=reach_score(None),
                            )
                            for round_id, calls in rounds
                        ),
                        "call_records": entries,
                    }
                )
            }
        )
    )


async def _taken_window(
    memory: FakeMemoryStore,
    plans: FakePlanStore,
    *,
    at: int = 40,
    written: Callable[
        [str, Sequence[str], Sequence[int] | None], Awaitable[Mapping[int, WrittenBy]]
    ]
    | None = None,
    quoted: TelegramQuotedMessage | None = None,
) -> TranscriptWindow:
    """The window the line builds over ``memory`` and ``plans``, for an input at ``at``."""
    line = _Line(memory=memory, plans=plans, written=written)
    line.fake.hold(text(at, "and then?", message_id=at, reply_to=quoted))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()
    return line.windows[0]


async def _window_of(
    memory: FakeMemoryStore, plans: FakePlanStore, *, at: int = 40
) -> tuple[tuple[int, MessageAuthor, str], ...]:
    """The window's messages, each its position, author and words."""
    window = await _taken_window(memory, plans, at=at)
    return tuple((one.position, one.author, one.text) for one in window.messages)


def _plan_saturday(
    activation_id: str = "act-a",
    *,
    rounds: tuple[tuple[str, tuple[str, ...]], ...] = (("round:1", ("call-1",)),),
    entries: tuple[RecordedCall, ...] = (),
) -> EpisodicMemory:
    """The line's episode of an activation the person's ``Plan Saturday`` at 20 started."""
    return _calling_episode(
        activation_id,
        (
            RecordedInputMessage(
                text="Plan Saturday",
                sent_at=AT,
                position=20,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        channel=line_channel(REFERENCE, CHAT),
        rounds=rounds,
        entries=entries,
    )


async def test_row_c2_a_line_whose_record_holds_no_words_is_not_shown() -> None:
    """ADR-0442 §14's row C2, ADR-0420 §6:12: "an effect holding no words is not shown".

    A line whose record was claimed before the words were recorded, as the base's code
    claimed every record, is not shown; the person's message of its episode still is,
    from the episode, and a line holding its words is.

    **The expectation changed under row C2.** This was
    ``test_the_window_shows_what_a_text_call_sent_and_an_older_rounds_text``: ``main``
    showed ``(11, ASSISTANT, "Shall I book Friday?")``, its words read from the older
    round's text; from PI-c its record holds no words, and it is not shown. Test-only
    before the fresh deploy (ADR-0428, ADR-0417 §9:5).
    """
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    await memory.add(
        _line_episode(
            "act-old",
            (
                RecordedInputMessage(
                    text="Book Friday?",
                    sent_at=AT,
                    position=10,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            rounds=(("round:1", "Shall I book Friday?"),),
            channel=channel,
        )
    )
    await memory.add(
        _calling_episode(
            "act-new",
            (
                RecordedInputMessage(
                    text="And Saturday?",
                    sent_at=AT,
                    position=20,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            channel=channel,
            rounds=(("round:1", ("call-1",)),),
            entries=(_sent("round:1", "call-1", "Saturday is free too.", went=channel),),
        )
    )
    plans = FakePlanStore(now=lambda: AT)
    await _said(plans, "act-old", 11, None)
    await _said(plans, "act-new", 21, "Saturday is free too.")

    window = await _window_of(memory, plans)

    assert window == (
        (10, MessageAuthor.USER, "Book Friday?"),
        (20, MessageAuthor.USER, "And Saturday?"),
        (21, MessageAuthor.ASSISTANT, "Saturday is free too."),
    )


async def test_a_rounds_messages_are_its_calls_sent_into_the_line_in_the_rounds_order() -> None:
    """Several ``text`` calls in one round: each line at its position, in its own words.

    A call whose message went into another place, or failed, wrote nothing into the
    line's chat, so it is no message there; each line's words are its own record's
    (ADR-0420 §6:12), whatever order the episode's entries were appended in.
    """
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    await memory.add(
        _plan_saturday(
            rounds=(("round:1", ("call-1", "call-2", "call-3", "call-4")),),
            entries=(
                _sent("round:1", "call-4", "Then dinner at eight.", went=channel),
                _sent("round:1", "call-2", "Noted in the hub.", went=_CONVERSATION),
                _sent(
                    "round:1", "call-3", "never went", went=channel, status=DeliveryStatus.FAILED
                ),
                _sent("round:1", "call-1", "Lunch at noon first.", went=channel),
            ),
        )
    )
    plans = FakePlanStore(now=lambda: AT)
    await _said(plans, "act-a", 21, "Lunch at noon first.")
    await _said(plans, "act-a", 22, "Noted in the hub.", place=place_of(_CONVERSATION))
    await _said(plans, "act-a", 99, "never went", outcome=ToolOutcome.FAILED)
    await _said(plans, "act-a", 23, "Then dinner at eight.")

    window = await _window_of(memory, plans)

    assert window == (
        (20, MessageAuthor.USER, "Plan Saturday"),
        (21, MessageAuthor.ASSISTANT, "Lunch at noon first."),
        (23, MessageAuthor.ASSISTANT, "Then dinner at eight."),
    )


async def test_d2_a_round_whose_entries_and_done_records_do_not_pair_shows_each_in_its_words() -> (
    None
):
    """D2, ruled ADR-0420 §6:12's own by the coordinator (2026-12-08): something is now shown
    that was not.

    Two entries sent and one record done in a round: ``main`` paired a round's records with
    its entries by their counts, and where they did not pair it showed none of that round,
    since which entry had no message could not be told. ``main``'s window was
    ``((20, USER, "Plan Saturday"), (23, ASSISTANT, "All booked."))``; this was
    ``test_a_round_whose_messages_and_entries_do_not_pair_shows_none_of_them``. From PI-c
    each line done is read from its own record, in the words it holds, so the one done at
    22 is shown too, never with another line's words.
    """
    memory = FakeMemoryStore(now=lambda: AT)
    channel = line_channel(REFERENCE, CHAT)
    await memory.add(
        _plan_saturday(
            rounds=(("round:1", ("call-1", "call-2")), ("round:2", ("call-3",))),
            entries=(
                _sent("round:1", "call-1", "Lunch at noon first.", went=channel),
                _sent("round:1", "call-2", "Then dinner at eight.", went=channel),
                _sent("round:2", "call-3", "All booked.", went=channel),
            ),
        )
    )
    plans = FakePlanStore(now=lambda: AT)
    await _said(plans, "act-a", 22, "Then dinner at eight.")
    await _said(plans, "act-a", 23, "All booked.", round_id="round:2")

    window = await _window_of(memory, plans)

    assert window == (
        (20, MessageAuthor.USER, "Plan Saturday"),
        (22, MessageAuthor.ASSISTANT, "Then dinner at eight."),
        (23, MessageAuthor.ASSISTANT, "All booked."),
    )


async def test_d1_the_couldnt_finish_line_is_shown_in_the_words_that_were_sent() -> None:
    """D1, ruled ADR-0420 §6:12's own by the coordinator (2026-12-08): the same line shown
    with the words that were sent.

    The *couldn't finish* message names no round (ADR-0307 §10). ``main`` showed it as the
    fixed text alone, ``"I couldn't finish this."`` (``COULDNT_FINISH``), whatever was
    sent; what is sent lists the effects that happened before it stopped
    (``couldnt_finish_text``). From PI-c the window shows the words its record holds.
    """
    memory = FakeMemoryStore(now=lambda: AT)
    await memory.add(_plan_saturday())
    sent = couldnt_finish_text(("book_stay: done",))
    plans = FakePlanStore(now=lambda: AT)
    await _said(plans, "act-a", 21, sent, round_id=None)

    window = await _window_of(memory, plans)

    assert window == (
        (20, MessageAuthor.USER, "Plan Saturday"),
        (21, MessageAuthor.ASSISTANT, sent),
    )
    assert sent != COULDNT_FINISH
    assert sent.startswith(COULDNT_FINISH)


async def test_row_c1_a_line_whose_episode_is_not_returned_is_shown_from_its_record() -> None:
    """ADR-0442 §14's row C1, ADR-0420 §6:12 and §5's note: something is now shown that was not.

    A line sent by a work whose episode the window does not return, here a ticket's text
    sent by the approval's own work, whose episode is no episode of the line's, was never
    shown on ``main``, which found the hub's lines through the episodes the window returns.
    From PI-c it is shown from its record, which the work's sight holds; it is linked to
    nothing, since the sight returns no episode of its activation (ADR-0414 §10:15), and
    dated by its record's claim. A line whose episode is returned is linked to it and dated
    by its activation's end, as ``main`` dated it.
    """
    memory = FakeMemoryStore(now=lambda: AT)
    asking = _plan_saturday()
    await memory.add(asking)
    assert asking.processing_record is not None
    plans = FakePlanStore(now=lambda: AT)
    await _said(plans, "act-a", 21, "Shall I tell them?", at=AT - timedelta(hours=2))
    await _said(plans, "act-yes", 22, "Running late.", at=AT - timedelta(hours=1))

    window = await _taken_window(memory, plans)

    shown = {one.position: one for one in window.messages}
    assert [(one.position, one.text) for one in window.messages] == [
        (20, "Plan Saturday"),
        (21, "Shall I tell them?"),
        (22, "Running late."),
    ]
    assert dict(window.links) == {20: "act-a", 21: "act-a"}
    assert shown[21].written_at == asking.processing_record.ended_at, "its activation's end"
    assert shown[22].written_at == AT - timedelta(hours=1), "its record's claim"


async def test_row_c1_a_line_now_shown_can_push_an_older_line_out_of_the_window() -> None:
    """ADR-0442 §14's row C1: the window shows the newest it can, so a line now shown from
    its record takes the place of the oldest line ``main`` showed in a full window."""
    memory = FakeMemoryStore(now=lambda: AT)
    await memory.add(_plan_saturday())
    plans = FakePlanStore(now=lambda: AT)
    for position in range(21, 21 + CHAT_WINDOW_SIZE - 1):
        await _said(plans, "act-a", position, f"line {position}")
    newest = 21 + CHAT_WINDOW_SIZE - 1
    without = await _window_of(memory, plans, at=200)
    await _said(plans, "act-yes", newest, "Running late.")

    window = await _window_of(memory, plans, at=200)

    assert len(without) == len(window) == CHAT_WINDOW_SIZE
    assert without[0] == (20, MessageAuthor.USER, "Plan Saturday")
    assert window[0] == (21, MessageAuthor.ASSISTANT, "line 21")
    assert window[-1] == (newest, MessageAuthor.ASSISTANT, "Running late.")


async def test_a_line_is_read_on_its_own_score_not_its_episodes() -> None:
    """ADR-0420 §6:12: "each read as a record of its own under §6:3 on its own score, not on
    its episode's": who may see the line, and its say and level, are its record's."""
    memory = FakeMemoryStore(now=lambda: AT)
    episode_ = _plan_saturday()
    await memory.add(episode_)
    plans = FakePlanStore(now=lambda: AT)
    effect = await _said(
        plans,
        "act-a",
        21,
        "Saturday is free.",
        score=converted_score(OWNERS_SAY, Sureness.WEAK, OWNERS_SCORE),
    )

    window = await _taken_window(memory, plans)

    (line,) = [one for one in window.messages if one.position == 21]
    assert isinstance(line, LineMessage)
    own = Recorded(
        people=effect.placement.reach,
        said=Said(say=derived_say(effect.score), level=derived_level(effect.score)),
    )
    assert line.people == own
    assert line.people != Recorded(people=episode_.placement.reach, said=Said.of(episode_))


async def test_a_quoted_line_outside_the_window_links_to_its_writer_by_its_position() -> None:
    """§4:13: a line the bot wrote that the input quotes from outside the window is linked
    to the activation that wrote it, read by its position from the window's activations,
    those of the episodes the sight returns (ADR-0414 §10:15)."""
    memory = FakeMemoryStore(now=lambda: AT)
    await memory.add(_plan_saturday())
    plans = FakePlanStore(now=lambda: AT)
    asked: list[tuple[str, list[str], list[int] | None]] = []

    async def written(
        place: str, activations: Sequence[str], positions: Sequence[int] | None
    ) -> Mapping[int, WrittenBy]:
        asked.append((place, list(activations), None if positions is None else list(positions)))
        return {5: WrittenBy(activation_id="act-a", round="round:1")}

    quoted = TelegramQuotedMessage(
        message_id=5, sender_id=1, sender_is_bot=True, text="Which day suits?"
    )
    window = await _taken_window(memory, plans, written=written, quoted=quoted)

    (replied,) = window.replied_to
    assert isinstance(replied, LineMessage)
    assert (replied.position, replied.author) == (5, MessageAuthor.ASSISTANT)
    assert window.links[5] == "act-a"
    assert asked == [(_LINE_PLACE, ["act-a"], [5])]


# --- holding while one runs (ADR-0332 §2:4, until ADR-0349 §1:4's step 3) ----------------


async def _running(line: _Line) -> str:
    """The line with its first activation admitted and held."""
    line.gate = asyncio.Event()
    line.fake.hold(text(1, "book Riverside"))
    line.start()
    await asyncio.wait_for(line.entered.wait(), SETTLE)
    return line.inputs[0].activation_id


async def _held(line: _Line, update_id: int) -> TelegramIntake | None:
    return (await line.intake.recorded([update_id])).get(update_id)


async def _until_held(line: _Line, update_id: int) -> TelegramIntake:
    deadline = asyncio.get_running_loop().time() + SETTLE
    while (held := await _held(line, update_id)) is None:
        if asyncio.get_running_loop().time() > deadline:
            msg = f"update {update_id} was never recorded"
            raise AssertionError(msg)
        await asyncio.sleep(0.001)
    return held


async def test_while_updates_handed_to_a_running_one_wait_unmarked_the_polls_are_paced() -> None:
    """ADR-0332 §8:8: an update handed and not yet marked comes back in every poll."""
    line = _Line()
    line.marking = asyncio.Event()
    line.gate = asyncio.Event()
    line.fake.hold(text(1, "book Riverside"))
    line.start()
    await line.until(lambda: len(line.inputs) == 1, what="the first was admitted")
    rests = len(line.rests)
    polls = len(line.polls())
    await line.until(lambda: len(line.rests) > rests + 5, what="the reader went on polling")

    assert len(line.inputs) == 1, "what a running one was handed is never taken in again"
    assert await _held(line, 1) is None, "not yet marked"
    typing = TYPING_RENEWAL.total_seconds()  # the writer's, which rests on the same sleep
    paced = [one for one in line.rests[rests:] if one != typing]
    assert set(paced) == {RUNNING_POLL_PACE.total_seconds()}
    assert len(line.polls()) - polls <= len(paced) + 1, "a rest before every poll"

    line.marking.set()
    line.gate.set()
    await line.until(lambda: line.fake.held == (), what="it was confirmed once marked")
    await line.stop()
    assert len(line.inputs) == 1


async def test_a_start_wait_as_long_as_the_pace_is_not_cut_short_by_an_activations_end() -> None:
    """ADR-0332 §5:3, ADR-0349 §8:2: only the pace ends with an activation; a start wait
    of the same length runs its whole length."""
    line = _Line(start_wait=RUNNING_POLL_PACE)
    first = await _running(line)
    line.pause = asyncio.Event()
    mark = len(line.rests)
    line.fake.hold(text(2, "and the weather?"))
    await line.until(lambda: len(line.told) == 3, what="its start wait to begin")
    await line.until(
        lambda: RUNNING_POLL_PACE.total_seconds() in line.rests[mark:],
        what="its start wait's rest, while the first runs",
    )

    assert line.gate is not None
    line.gate.set()
    await line.until(lambda: first not in line.reader.working, what="the first to end")
    for _ in range(20):
        await asyncio.sleep(0.001)
    assert len(line.inputs) == 1, "the start wait has not passed, so nothing is taken in"

    line.pause.set()
    await line.until(lambda: len(line.inputs) == 2, what="taken in once it passed")
    await line.stop()


async def test_a_stop_leaves_a_message_still_in_its_start_wait_to_start() -> None:
    """ADR-0349 §4:3: it stops what runs; an input not yet taken in is not running."""
    line = _Line()
    running = await _running(line)
    line.fake.hold(text(2, "actually Saturday"), stop_command(3))

    await line.until(lambda: STOPPED_LINE in line.sent(), what="the stop was answered")
    assert line.stops == [running]
    await line.until(lambda: len(line.inputs) == 2, what="the message was taken in")
    assert line.inputs[1].update_ids == (2,)
    assert line.stops == [running], "and it was not stopped"

    assert line.gate is not None
    line.gate.set()
    await line.stop()


async def test_a_stop_stops_every_activation_running_from_the_chat() -> None:
    """ADR-0349 §4:3, §1:5: each by the one stop, and "Stopped." once."""
    line = _Line()
    first = await _running(line)
    line.fake.hold(text(2, "and the weather?"))
    await line.until(lambda: len(line.inputs) == 2, what="the second was taken in")
    second = line.inputs[1].activation_id

    line.fake.hold(stop_command(3))
    await line.until(lambda: STOPPED_LINE in line.sent(), what="the stop was answered")
    assert line.stops == [first, second], "each running one, oldest first"
    assert line.sent() == [STOPPED_LINE]

    assert line.gate is not None
    line.gate.set()
    await line.until(lambda: line.fake.held == (), what="everything was confirmed")
    await line.stop()
    assert line.sent() == [STOPPED_LINE], "answered once"


async def test_one_stop_that_fails_leaves_the_others_to_be_made() -> None:
    """ADR-0349 §4:3: each running one is stopped by a stop of its own."""
    line = _Line()
    first = await _running(line)
    line.fake.hold(text(2, "and the weather?"))
    await line.until(lambda: len(line.inputs) == 2, what="the second was taken in")
    second = line.inputs[1].activation_id
    stopping = line.reader._stop

    async def failing(activation_id: str) -> bool:
        if activation_id == first:
            msg = "the stop could not be made"
            raise RuntimeError(msg)
        return await stopping(activation_id)

    line.reader._stop = failing
    line.fake.hold(stop_command(3))
    await line.until(lambda: STOPPED_LINE in line.sent(), what="the stop was answered")
    assert line.stops == [second], "the second was stopped all the same"

    assert line.gate is not None
    line.gate.set()
    await line.stop()


async def test_a_stop_none_of_whose_stops_can_be_made_answers_neither_fixed_line() -> None:
    """ADR-0332 §8:5: something ran, so it is not "Nothing was running.", and nothing was
    stopped, so it is not "Stopped.": it fails as a stop that cannot be made does."""
    line = _Line()
    await _running(line)

    async def failing(activation_id: str) -> bool:
        del activation_id
        msg = "the stop could not be made"
        raise RuntimeError(msg)

    line.reader._stop = failing
    line.fake.hold(stop_command(2))
    await _until_held(line, 2)
    rests = len(line.rests)
    await line.until(lambda: len(line.rests) > rests + 3, what="the reader went on")

    assert line.sent() == [], "neither fixed line"
    assert line.stops == []
    assert line.gate is not None
    line.gate.set()
    await line.stop()


async def test_the_engine_is_told_what_the_start_wait_holds_until_its_activation_ends() -> None:
    """ADR-0349 §7:12: held from the poll that began the wait, admitted, then let go."""
    line = _Line()
    first = await _running(line)
    assert line.told == [("held", None), ("admitted", first)], "held while it runs"

    assert line.gate is not None
    line.gate.set()
    await line.until(lambda: line.told[-1] == ("released", first), what="it was let go")
    await line.stop()


async def test_a_start_wait_the_close_cuts_off_lets_its_hold_go() -> None:
    """ADR-0349 §7:12: nothing it held will be taken in, so the engine is told so."""
    line = _Line()
    line.pause = asyncio.Event()
    line.fake.hold(text(1, "hi"))
    line.start()
    await line.until(lambda: bool(line.told), what="the start wait to begin")
    line.closing = True
    await line.stop()

    assert line.inputs == []
    assert line.told == [("held", None), ("released", None)]


# --- the line's /stop (ADR-0332 §8) -----------------------------------------------------


async def test_a_bare_stop_stops_what_runs_and_is_answered_once_by_rule() -> None:
    """§8:4-§8:6: recorded answered, the activation stopped, "Stopped." sent once."""
    line = _Line()
    running = await _running(line)
    line.fake.hold(stop_command(2))

    await line.until(lambda: STOPPED_LINE in line.sent(), what="the stop was answered")
    held = await _until_held(line, 2)
    for _ in range(20):
        await asyncio.sleep(0.001)

    assert line.stops == [running], "it stopped the activation running from the chat"
    assert held.kind is TelegramIntakeKind.ANSWERED
    assert line.sent() == [STOPPED_LINE], "answered once, however often a poll returns it"
    assert len(line.inputs) == 1, "a stop command is not input: it starts nothing"

    assert line.gate is not None
    line.gate.set()
    await line.until(lambda: line.fake.held == (), what="everything was confirmed")
    await line.stop()
    assert len(line.inputs) == 1, "and starts nothing"


async def test_a_stop_with_nothing_running_is_answered_nothing_was_running() -> None:
    """§8:5: the fixed line where none ran, and nothing is stopped."""
    line = _Line()
    line.fake.hold(stop_command(1))
    line.start()
    await line.until(lambda: line.fake.held == (), what="it was confirmed")
    await line.stop()

    assert line.sent() == [NOTHING_RUNNING_LINE]
    assert line.stops == []
    assert line.inputs == []


async def test_two_stops_alike_but_for_the_entity_are_a_stop_and_a_message() -> None:
    """§1:4, §8:1-§8:2: only the one Telegram marked as a ``bot_command`` is a stop."""
    line = _Line()
    line.fake.hold(stop_command(1), text(2, "/stop"))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the message was taken in")
    await line.stop()

    assert line.sent() == [NOTHING_RUNNING_LINE], "the marked one is answered as a stop"
    (taken,) = line.inputs
    assert taken.update_ids == (2,), "the unmarked one is a message like any other"
    assert taken.text == "/stop"


def test_only_a_bare_marked_unforwarded_stop_is_one() -> None:
    """§8:2: a forward, ``/stop@`` a name, the text unmarked or only mentioning it."""
    origin = TelegramForwardOrigin(kind=TelegramForwardKind.USER, name="Sam", account_id=77)

    def message(update: TelegramUpdate) -> TelegramMessage:
        assert update.message is not None
        return update.message

    assert is_stop_command(message(stop_command(1)))
    for update in (
        text(1, "/stop", command="/stop", forward=origin),
        text(1, "/stop@AetherBot", command="/stop@AetherBot"),
        text(1, "/stop"),
        text(1, "/stop now", command="/stop"),
        text(1, "please /stop"),
        text(1, "/stopping", command="/stopping"),
    ):
        assert not is_stop_command(message(update))


async def test_a_stop_behind_a_full_page_waits_and_is_acted_on_when_a_poll_returns_it() -> None:
    """§1:4, §8:4: past one page of updates not yet confirmed, it waits with them.

    The page is its own activation's input (ADR-0349 §8:1), left unconfirmed until that
    activation marks it; then a poll returns the stop, which stops both (§4:3).
    """
    line = _Line()
    first = await _running(line)
    line.marking = asyncio.Event()
    line.fake.hold(*(text(n, f"m{n}") for n in range(2, 102)), stop_command(102))
    await line.until(lambda: len(line.inputs) == 2, what="the page was taken in")
    polls = len(line.polls())
    await line.until(lambda: len(line.polls()) > polls + 3, what="the reader went on polling")
    assert line.stops == [], "a full page waits in front of it, so no poll returned it"
    assert line.sent() == []

    line.marking.set()
    await line.until(lambda: STOPPED_LINE in line.sent(), what="the stop was answered")
    second = line.inputs[1].activation_id
    assert second != first
    assert line.stops == [first, second], "it stops what runs when a poll first returns it"
    assert len(line.inputs[1].updates) == 100
    assert line.gate is not None
    line.gate.set()
    await line.stop()


# --- the line's /stop is read through the link (ADR-0377 §5) ---------------------------------

#: The line's account, as the identity store links it (ADR-0366 §2:5).
_LINE_ACCOUNT: Final = Account(kind=LINE_ACCOUNT_KIND, identifier=str(CHAT))


async def _lowered_to(level: Sureness | Unknown) -> FakeIdentityStore:
    """The owner's accounts, the line's link lowered to ``level`` by the owner's act."""
    store = owners_identities()
    link = await store.find_link(_LINE_ACCOUNT)
    assert link is not None
    await store.lower(link.id, level, by=OWNER_PERSON_ID)
    return store


async def _stop_not_carried_out(line: _Line, running: str | None) -> None:
    """§5:4: it stops nothing, is not input, is recorded nowhere and is not answered; it
    is dealt with, so it is confirmed, as another account's update is (ADR-0323 §5:2)."""
    stop_id = 9
    line.fake.hold(stop_command(stop_id))
    await line.until(
        lambda: any(one.get("offset") == stop_id + 1 for one in line.polls()),
        what="it was confirmed",
    )
    assert line.stops == []
    assert line.sent() == []
    assert (await line.intake.recorded([stop_id])) == {}
    assert all(stop_id not in one.update_ids for one in line.inputs), "and is no input"
    if running is not None:
        assert line.gate is not None
        line.gate.set()
    await line.stop()


@pytest.mark.parametrize("running", [True, False], ids=["while-one-runs", "nothing-running"])
async def test_a_stop_whose_link_stands_at_none_does_nothing(running: bool) -> None:
    """§5:2, §5:4: at none its sender is unidentified (the owner's pick, 2026-11-24)."""
    line = _Line(identities=await _lowered_to(UNKNOWN))
    if running:
        activation = await _running(line)
    else:
        activation = None
        line.start()

    await _stop_not_carried_out(line, activation)


async def test_a_stop_from_an_account_no_link_ties_does_nothing() -> None:
    """§5:1, §5:4: no link, no identified sender."""
    line = _Line(identities=FakeIdentityStore())
    activation = await _running(line)

    await _stop_not_carried_out(line, activation)


@pytest.mark.parametrize("wired", [True, False], ids=["store-fails", "none-wired"])
async def test_a_stop_whose_link_cannot_be_read_does_nothing(wired: bool) -> None:
    """ADR-0374 §2:2, ADR-0377's consequences: where the identity store cannot be read, a
    `/stop` on the line does nothing; the line's account is not the hub's own machine."""
    store = owners_identities()
    line = _Line(identities=store if wired else None)
    activation = await _running(line)
    if wired:
        store.fail_next()

    await _stop_not_carried_out(line, activation)


async def test_a_stop_at_weak_is_carried_out() -> None:
    """§5:2: identified, at weak or above, is enough: a stop only takes away."""
    line = _Line(identities=await _lowered_to(Sureness.WEAK))
    running = await _running(line)
    line.fake.hold(stop_command(2))

    await line.until(lambda: STOPPED_LINE in line.sent(), what="the stop was answered")

    assert line.stops == [running]
    assert line.gate is not None
    line.gate.set()
    await line.stop()


async def test_a_stop_read_at_its_poll_is_read_at_the_level_that_then_stands() -> None:
    """§5's note: a `/stop` that waited is read at the level standing when a poll returns
    it: lowered to none after an earlier stop was carried out, the next does nothing."""
    store = owners_identities()
    line = _Line(identities=store)
    line.fake.hold(stop_command(1))
    line.start()
    await line.until(lambda: line.sent() == [NOTHING_RUNNING_LINE], what="the first stop")
    link = await store.find_link(_LINE_ACCOUNT)
    assert link is not None
    await store.lower(link.id, UNKNOWN, by=OWNER_PERSON_ID)

    line.fake.hold(stop_command(2))
    await line.until(
        lambda: any(one.get("offset") == 3 for one in line.polls()), what="it was confirmed"
    )
    await line.stop()

    assert line.sent() == [NOTHING_RUNNING_LINE], "the second answered nothing"
    assert (await line.intake.recorded([2])) == {}


async def test_a_stop_from_another_account_linked_to_the_owner_is_still_gated_out() -> None:
    """§2:3, ADR-0323 §5:1-§5:2: the line's gate stays in front of the link: a `/stop`
    from an account other than the configured one is no stop, however its link reads."""
    store = FakeIdentityStore(
        configured=(
            _LINE_ACCOUNT,
            Account(kind=LINE_ACCOUNT_KIND, identifier=str(CHAT + 1)),
        )
    )
    line = _Line(identities=store)
    await _running(line)
    line.fake.hold(text(9, "/stop", command="/stop", sender=CHAT + 1))
    await line.until(
        lambda: any(one.get("offset") == 10 for one in line.polls()), what="it was confirmed"
    )

    assert line.stops == []
    assert line.sent() == []
    assert line.gate is not None
    line.gate.set()
    await line.stop()


# --- ADR-0361 §4: an approval request's card, and the tap on it ----------------------------


async def _card_on_the_line(line: _Line, plans: FakePlanStore) -> ApprovalRequest:
    """A request written by ``act-ask``'s round ``round:1``, its card posted on the line."""
    request = ApprovalRequest(
        id="approval:1",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-ask",
        round="round:1",
        call=RequestedCall(
            tool=REQUEST_APPROVAL,
            values={"call": {"tool": "book", "arguments": {"date": "x"}}, "why": "w"},
        ),
        why="You asked me to book the table.",
        written_at=AT,
        expires_at=AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    effect = ActivationEffect(
        id="effect:ask",
        activation_id="act-ask",
        round="round:1",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:ask",
        claimed_at=AT,
        request="approval:1",
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await plans.write_approval_request(request, effect, match=None)
    assert line.cards is not None
    await line.cards.post(
        request,
        CardFacts(origin=line.seams.channel, read_outside=False),
        plans=plans.bound(SIGHT),
    )
    (posted,) = await plans.approval_requests(["approval:1"])
    return posted


async def test_a_tap_from_the_owner_is_a_command_that_answers_the_request() -> None:
    """ADR-0361 §4:7-§4:9: a callback is no input; carried out, answered, and confirmed."""
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(plans=plans)
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    line.fake.tap(10, message_id=card.position or 0, data=f"{card.token}:y")
    line.start()

    await line.until(lambda: bool(line.fake.answered), what="the tap was answered")
    await line.until(
        lambda: any(one.get("offset") == 11 for one in line.polls()), what="it was confirmed"
    )
    await line.stop()

    assert line.inputs == [], "a tap starts and joins nothing (§4:7)"
    (held,) = await plans.approval_requests(["approval:1"])
    assert held.state is ApprovalRequestState.APPROVED
    assert line.fake.answered == (("callback-1", "Approved."),)


async def test_two_taps_in_one_poll_the_first_wins() -> None:
    """§4:9, §9:4: Approve, then Deny, handed back together; the second changes nothing."""
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(plans=plans)
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    line.fake.tap(10, message_id=card.position or 0, data=f"{card.token}:y")
    line.fake.tap(11, message_id=card.position or 0, data=f"{card.token}:n")
    line.start()

    await line.until(lambda: len(line.fake.answered) == 2, what="both taps were answered")
    await line.stop()

    (held,) = await plans.approval_requests(["approval:1"])
    assert held.state is ApprovalRequestState.APPROVED
    assert line.fake.answered == (
        ("callback-1", "Approved."),
        ("callback-2", "This request was already approved."),
    )


@pytest.mark.parametrize(
    ("sender", "chat", "private"),
    [(CHAT + 1, CHAT, True), (CHAT, CHAT + 1, True), (CHAT, CHAT, False)],
    ids=["another-account", "another-chat", "a-group"],
)
async def test_a_tap_from_anyone_else_changes_nothing(
    sender: int, chat: int, private: bool
) -> None:
    """§4:8, §9:4: dealt with as ADR-0323 §5:2 deals with another account's update: it
    changes nothing, is answered nothing and recorded nowhere, and is confirmed."""
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(plans=plans)
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    line.fake.tap(
        10,
        message_id=card.position or 0,
        data=f"{card.token}:y",
        sender=sender,
        chat=chat,
        private=private,
    )
    line.start()

    await line.until(
        lambda: any(one.get("offset") == 11 for one in line.polls()), what="it was confirmed"
    )
    await line.stop()

    (held,) = await plans.approval_requests(["approval:1"])
    assert held.state is ApprovalRequestState.PENDING
    assert held.answer is None
    assert line.fake.answered == ()
    assert (await line.intake.recorded([10])) == {}


async def test_a_tap_from_the_owner_on_no_known_card_is_confirmed_and_not_answered() -> None:
    """ADR-0362 §4:4: an answer goes ahead only where the token resolves to a request, so
    the owner's tap on a token no card carries changes nothing, is answered nothing and
    recorded nowhere, and is confirmed as an update that is no input (ADR-0323 §5:6)."""
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(plans=plans)
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    line.fake.tap(10, message_id=card.position or 0, data="no-such-token:y")
    line.start()

    await line.until(
        lambda: any(one.get("offset") == 11 for one in line.polls()), what="it was confirmed"
    )
    await line.stop()

    (held,) = await plans.approval_requests(["approval:1"])
    assert held.state is ApprovalRequestState.PENDING
    assert line.fake.answered == ()
    assert (await line.intake.recorded([10])) == {}


async def test_the_lines_window_shows_a_card_as_its_asking_activations_message() -> None:
    """ADR-0361 §4:3, ADR-0323 §10: a card posted, then the next activation's window.

    The card is at its Telegram position, in the words its call's entry holds, linked to
    the activation that asked (ADR-0442 §12:1: as built); a ``text`` call in the same round
    is shown from its own record (ADR-0420 §6:12), and the card never takes its place.
    """
    memory = FakeMemoryStore(now=lambda: AT)
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(memory=memory, plans=plans)
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    card_words = dict(line.fake.messages)[card.position or 0]
    channel = line.seams.channel
    asking = _calling_episode(
        "act-ask",
        (
            RecordedInputMessage(
                text="Book the table",
                sent_at=AT,
                position=20,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        channel=channel,
        rounds=(("round:1", ("call-1", "call-2")),),
        entries=(
            _sent("round:1", "call-1", "I'll ask you first.", went=channel),
            RecordedCall(
                round="round:1",
                call_id="call-2",
                capability="request_approval",
                effect=True,
                outcome=CallOutcomeKind.DONE,
                delivered=RecordedDelivery(
                    words=card_words, went=channel, status=DeliveryStatus.SENT
                ),
                recorded_at=AT,
            ),
        ),
    )
    await memory.add(asking)
    await _said(plans, "act-ask", 21, "I'll ask you first.")
    line.fake.hold(text(40, "and then?", message_id=990))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    window = tuple((one.position, one.author, one.text) for one in line.windows[0].messages)
    assert window == (
        (20, MessageAuthor.USER, "Book the table"),
        (21, MessageAuthor.ASSISTANT, "I'll ask you first."),
        (card.position, MessageAuthor.ASSISTANT, card_words),
    )
    assert line.windows[0].links[card.position or 0] == "act-ask"


async def test_the_lines_window_shows_a_card_the_hub_chat_asked_for_and_nothing_else_of_it() -> (
    None
):
    """ADR-0361 §4:2-§4:3: a card goes to the line whatever place asked, so the window
    shows a card a hub-chat activation posted, linked to it, and none of its input, which
    was never the line's (review round 1)."""
    memory = FakeMemoryStore(now=lambda: AT)
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(memory=memory, plans=plans)
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    card_words = dict(line.fake.messages)[card.position or 0]
    asking = _calling_episode(
        "act-ask",
        (
            RecordedInputMessage(
                text="Book the table",
                sent_at=AT,
                position=3,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
        channel=_CONVERSATION,
        rounds=(("round:1", ("call-1",)),),
        entries=(
            RecordedCall(
                round="round:1",
                call_id="call-1",
                capability="request_approval",
                effect=True,
                outcome=CallOutcomeKind.DONE,
                delivered=RecordedDelivery(
                    words=card_words, went=line.seams.channel, status=DeliveryStatus.SENT
                ),
                recorded_at=AT,
            ),
        ),
    )
    await memory.add(asking)
    line.fake.hold(text(40, "and then?", message_id=990))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    window = line.windows[0]
    assert tuple((one.position, one.author, one.text) for one in window.messages) == (
        (card.position, MessageAuthor.ASSISTANT, card_words),
    )
    assert window.links[card.position or 0] == "act-ask"


async def test_two_cards_of_one_round_each_show_their_own_request() -> None:
    """ADR-0361 §4:3: a card is linked to its request by its own record, never by order,
    so two cards one round posted out of its order each show their own words (review
    round 2)."""
    memory = FakeMemoryStore(now=lambda: AT)
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(memory=memory, plans=plans)
    # A card is shown only where the sight returns its asking episode (second read BLK-1).
    await memory.add(episode("act-ask", text="Book both"))
    asked: list[ApprovalRequest] = []
    for n, date in ((1, "2026-11-02"), (2, "2026-11-03")):
        request = ApprovalRequest(
            id=f"approval:{n}",
            addressees=(OWNER_PERSON_ID,),
            activation_id="act-ask",
            round="round:1",
            call=RequestedCall(
                tool=REQUEST_APPROVAL,
                values={"call": {"tool": "book", "arguments": {"date": date}}, "why": "w"},
            ),
            why=f"Booking {date}.",
            written_at=AT,
            expires_at=AT + timedelta(hours=24),
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        effect = ActivationEffect(
            id=f"effect:{n}",
            activation_id="act-ask",
            round="round:1",
            capability="request_approval",
            values_digest="0" * 64,
            decision_id=f"decision:{n}",
            claimed_at=AT,
            request=f"approval:{n}",
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
        await plans.write_approval_request(request, effect, match=None)
        asked.append(request)
    assert line.cards is not None
    facts = CardFacts(origin=line.seams.channel, read_outside=False)
    for request in reversed(asked):
        await line.cards.post(request, facts, plans=plans.bound(SIGHT))
    line.fake.hold(text(40, "and then?", message_id=990))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    sent = dict(line.fake.messages)
    shown = {one.position: one.text for one in line.windows[0].messages}
    for request in await plans.approval_requests(["approval:1", "approval:2"]):
        (card,) = request.cards
        assert card.position is not None
        assert shown[card.position] == sent[card.position]
        assert f"Why: {request.why}" in shown[card.position]


async def test_the_window_shows_a_card_as_posted_when_its_edit_did_not_land() -> None:
    """ADR-0361 §4:3, §4:5: an edit is no message, so the window shows the card in the
    words it was posted with, even where its edit was refused (review round 3)."""
    memory = FakeMemoryStore(now=lambda: AT)
    plans = FakePlanStore(now=lambda: AT)
    line = _Line(memory=memory, plans=plans)
    # A card is shown only where the sight returns its asking episode (second read BLK-1).
    await memory.add(episode("act-ask", text="Book the table"))
    request = await _card_on_the_line(line, plans)
    (card,) = request.cards
    posted = dict(line.fake.messages)[card.position or 0]
    await plans.answer_approval_request(
        "approval:1",
        ApprovalRequestState.DENIED,
        ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
    )
    line.fake.fail_next(TelegramFailure.REFUSED)
    assert line.cards is not None
    await line.cards.refresh()
    assert dict(line.fake.messages)[card.position or 0] == posted, "the edit did not land"
    line.fake.hold(text(40, "and then?", message_id=990))
    line.start()
    await line.until(lambda: bool(line.inputs), what="the input was taken in")
    await line.stop()

    shown = {one.position: one.text for one in line.windows[0].messages}
    assert shown[card.position or 0] == posted
    assert posted.endswith("Waiting for your answer.")


async def test_after_a_start_the_window_shows_each_card_by_its_entry() -> None:
    """A fresh process reads a card's posted words from its call's entry, each matched to
    its own request, two of one round included (review round 3)."""
    memory = FakeMemoryStore(now=lambda: AT)
    plans = FakePlanStore(now=lambda: AT)
    first = _Line(memory=memory, plans=plans)
    facts = CardFacts(origin=_CONVERSATION, read_outside=True)
    entries: list[RecordedCall] = []
    for n, date in ((1, "2026-11-02"), (2, "2026-11-03")):
        request = ApprovalRequest(
            id=f"approval:{n}",
            addressees=(OWNER_PERSON_ID,),
            activation_id="act-ask",
            round="round:1",
            call=RequestedCall(
                tool=REQUEST_APPROVAL,
                values={"call": {"tool": "book", "arguments": {"date": date}}, "why": "w"},
            ),
            why=f"Booking {date}.",
            written_at=AT,
            expires_at=AT + timedelta(hours=24),
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        effect = ActivationEffect(
            id=f"effect:{n}",
            activation_id="act-ask",
            round="round:1",
            capability="request_approval",
            values_digest="0" * 64,
            decision_id=f"decision:{n}",
            claimed_at=AT,
            request=f"approval:{n}",
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
        await plans.write_approval_request(request, effect, match=None)
        assert first.cards is not None
        posted = await first.cards.post(request, facts, plans=plans.bound(SIGHT))
        assert posted.delivered is not None
        entries.append(
            RecordedCall(
                round="round:1",
                call_id=f"call-{n}",
                capability="request_approval",
                effect=True,
                outcome=CallOutcomeKind.DONE,
                delivered=posted.delivered,
                recorded_at=AT,
            )
        )
    await memory.add(
        _calling_episode(
            "act-ask",
            (
                RecordedInputMessage(
                    text="Book both",
                    sent_at=AT,
                    position=3,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            channel=_CONVERSATION,
            rounds=(("round:1", ("call-1", "call-2")),),
            entries=tuple(entries),
        )
    )
    restarted = _Line(memory=memory, plans=plans, client=first.fake)
    restarted.fake.hold(text(40, "and then?", message_id=990))
    restarted.start()
    await restarted.until(lambda: bool(restarted.inputs), what="the input was taken in")
    await restarted.stop()

    sent = dict(first.fake.messages)
    shown = {one.position: one.text for one in restarted.windows[0].messages}
    for request in await plans.approval_requests(["approval:1", "approval:2"]):
        (card,) = request.cards
        assert card.position is not None
        assert shown[card.position] == sent[card.position]
        assert OUTSIDE_LINE in shown[card.position]
