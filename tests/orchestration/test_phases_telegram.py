"""The Telegram line end to end through the engine, on the phase path (ADR-0323 §15:5).

A message in, an activation, a reply out: the line's reader takes the owner's message
in from a fake Telegram, the engine runs it through the real phase path with a scripted
model, as the hub chat's cases do, and the phases write its reply into the line's chat
through the line's writer. Each case is one of §15:5's: a forward making the input
``outside`` and carrying no authority, a long reply split with one message in the
episode, *couldn't finish* written where the pass fails, the window carrying the
earlier exchange, a restart mid-activation, and the line absent where it is not set up.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import says, section, tag, tags
from phases_support import NeverFinishing, frozen, input_of, phases_harness, processing
from telegram_support import (
    AT,
    CASE_START_WAIT,
    CHAT,
    REFERENCE,
    SETTLE,
    YieldingTelegram,
    photo,
    text,
)
from test_engine import AT as ENGINE_AT
from test_telegram_reader import _Line as _ReaderLine

from ai_assistant.core.errors import ModelError, TelegramIntakeRecordError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    TRANSCRIPT_MESSAGE_MAX_CHARS,
    Account,
    ApprovalGiver,
    InputSender,
    PeopleSet,
    ProcessingReason,
    ProcessingStatus,
    RecordedInputMessage,
    RoundResponse,
    Score,
    Stamp,
    Sureness,
    TelegramCallKind,
    TelegramForwardKind,
    TelegramForwardOrigin,
    TelegramQuotedMessage,
    ToolOutcome,
    Viewers,
    converted_viewers,
    parties_are_outside,
    parties_are_persons_own,
    said_score,
    scores_together,
)
from ai_assistant.orchestration.channel_kinds import place_of
from ai_assistant.orchestration.chat import COULDNT_FINISH
from ai_assistant.orchestration.telegram import (
    INTERRUPTED_LINE,
    NON_TEXT_LINE,
    TelegramLineSeams,
    line_channel,
)
from ai_assistant.testing import (
    FakeIdentityStore,
    FakeMemoryStore,
    FakePlaceSettingsStore,
    FakePlanStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.parties import OWNERS_WORDS
from ai_assistant.testing.scores import OWNERS_SAY
from ai_assistant.testing.tool_calling import DEFAULT_ROUND_TEXT

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from test_engine import Harness

    from ai_assistant.core.types import EpisodicMemory, OfferedTool, PlanningExchange

#: The line's place, as its messages' effect records name it.
PLACE: Final = f"telegram:{line_channel(REFERENCE, CHAT).instance_id}"


class _Line:
    """The line's fakes: the bot, its records, and the seams the engine is handed."""

    def __init__(
        self,
        *,
        fake: FakeTelegramBotClient | None = None,
        intake: FakeTelegramIntakeRecord | None = None,
    ) -> None:
        self.fake = fake or FakeTelegramBotClient(chat_id=CHAT, first_message_id=700)
        self.intake = intake or FakeTelegramIntakeRecord()
        self.seams = TelegramLineSeams(
            client=YieldingTelegram(self.fake),
            intake=self.intake,
            reference=REFERENCE,
            poll_wait=timedelta(seconds=1),
            poll_bound=timedelta(seconds=2),
            send_bound=timedelta(seconds=1),
            start_wait=CASE_START_WAIT,
        )

    def sent(self) -> list[str]:
        """What the chat holds that the bot wrote, in order."""
        return [body for _, body in self.fake.messages]


def _harness(
    line: _Line, completer: FakeToolCallingCompleter | None = None, **knobs: Any
) -> Harness:
    return phases_harness(completer, telegram=line.seams, **knobs)


async def _until(check: Callable[[], Any], *, what: str) -> None:
    """Wait for ``check`` to hold, polling the loop; fail rather than hang."""
    import asyncio  # noqa: PLC0415 — the one case-side wait

    deadline = asyncio.get_running_loop().time() + SETTLE
    while not await check():
        if asyncio.get_running_loop().time() > deadline:
            msg = f"never settled: {what}"
            raise AssertionError(msg)
        await asyncio.sleep(0.001)


async def _settled(harness: Harness, count: int = 1) -> list[EpisodicMemory]:
    """The line's frozen episodes, once ``count`` of them are."""
    found: list[EpisodicMemory] = []

    async def done() -> bool:
        found[:] = [
            one
            for one in await frozen(harness)
            if processing(one).trigger.channel == line_channel(REFERENCE, CHAT)
        ]
        return len(found) >= count

    await _until(done, what=f"{count} of the line's activations to settle")
    return found


async def _sent(line: _Line, count: int) -> None:
    async def done() -> bool:
        return len(line.fake.messages) >= count

    await _until(done, what=f"{count} messages in the chat")


# --- a message in, an activation, a reply out --------------------------------------------


async def test_a_message_in_is_answered_in_the_chat_through_the_phases() -> None:
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=40))
    # ADR-0366 §4:1: the owner's Telegram account, linked from the setting at start.
    linked = FakeIdentityStore(configured=[Account(kind="telegram", identifier=str(CHAT))])
    harness = _harness(line, identities=linked)
    await harness.engine.start()

    (episode,) = await _settled(harness)
    await _sent(line, 1)
    await harness.engine.aclose()

    assert line.sent() == [DEFAULT_ROUND_TEXT]
    record = processing(episode)
    trigger = record.trigger
    assert trigger.channel == line_channel(REFERENCE, CHAT)
    assert parties_are_persons_own(trigger.parties)
    # ADR-0351 §2:6, §3:1: the message carries the owner's words, as the line declares,
    # and ADR-0368 §2:6: it records who sent it, from the account it arrived by.
    owner = InputSender(speaker=OWNER_PERSON_ID)
    assert trigger.messages == (
        RecordedInputMessage(
            text="What's on today?",
            sent_at=AT,
            position=40,
            party=OWNERS_WORDS[0],
            sender=owner,
            # ADR-0395 §3's first row: the owner's say at the sender's level; its viewers
            # the label its update arrived with, the chat's audience, the owner (ADR-0417
            # §6's row; the coordinator's ruling A2 on PR #4021).
            score=said_score(OWNERS_SAY, Sureness.NORMAL, (PeopleSet.owner(),)),
        ),
    )
    assert (trigger.say, trigger.level) == (OWNERS_SAY, Sureness.NORMAL)
    assert trigger.senders == (owner,)
    assert trigger.parties == OWNERS_WORDS
    assert input_of(episode) == "What's on today?"
    assert record.status is ProcessingStatus.COMPLETED
    assert episode.outcome == DEFAULT_ROUND_TEXT
    (effect,) = await harness.plans.activation_effects([record.activation_id])
    assert (effect.place, effect.position, effect.outcome) == (
        PLACE,
        700,
        ToolOutcome.SUCCEEDED,
    ), "sent after its effect record's claim, and the message id is its position"
    typing = [
        one for one in (await line.intake.export()).calls if one.kind is TelegramCallKind.TYPING
    ]
    assert all(one.activation_id == record.activation_id for one in typing)


@pytest.mark.parametrize("level", ["owner", "anyone"])
async def test_the_lines_intake_fixes_each_inputs_label_at_the_chats_start_level(
    level: str,
) -> None:
    """ADR-0393 §5:1, §5:2: the line's intake fixes its messages' label as the chat's start
    level then, read as the listing reads it, a chat with no record reading its audience,
    the owner; and the work's floor is that label (§5:3)."""
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=40))
    settings = FakePlaceSettingsStore()
    if level == "anyone":
        await settings.set_starting_viewers(PLACE, converted_viewers(PeopleSet.anyone()))
    harness = _harness(line, place_settings=settings)
    await harness.engine.start()

    (episode,) = await _settled(harness)
    await harness.engine.aclose()

    expected = PeopleSet.anyone() if level == "anyone" else PeopleSet.owner()
    record = processing(episode)
    # ADR-0431 §3:1, §3:2: an input's labels come back as their one reach, anyone
    # included, and the record's floor is derived from them, never none.
    assert record.trigger.labels == (expected,)
    assert record.floor == expected
    # ADR-0417 §6's ``RecordedInputMessage`` row (the coordinator's ruling A2 on PR #4021):
    # the message's own stamp holds the label its update arrived with as its viewers, and
    # the input's score is its message's (A3).
    viewers = Viewers.anyone() if level == "anyone" else Viewers.named((OWNER_PERSON_ID,))
    (message,) = record.trigger.messages
    assert message.score == Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=viewers, sureness=Sureness.NORMAL)
    )
    assert record.trigger.score == message.score


@pytest.mark.parametrize("members", [True, False], ids=["a-member", "no-member"])
async def test_the_lines_intake_keeps_every_starting_viewer_entities_and_groups_among_them(
    members: bool,
) -> None:
    """ADR-0417 §6's ``TelegramUpdateLabel`` row: the intake record holds the chat's
    starting viewers themselves, an entity and a group kept; the label the input carries is
    the people set they give (§9:2), the owner alone. The message's stamp takes them as its
    viewers (the coordinator's ruling A2 on PR #4021), the group replaced by its members
    as the identity store holds them when the stamp is fixed (§3:7; the review's
    architecture 11 on tree ``15fa636afaf0``, the PR's reading 98 giving way): an entity
    it holds is named, and a group with none names no one in its place."""
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=40))
    settings = FakePlaceSettingsStore()
    viewers = Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID, COMMON_PROVIDERS_GROUP_ID))
    await settings.set_starting_viewers(PLACE, viewers)
    identities = FakeIdentityStore(configured=[Account(kind="telegram", identifier=str(CHAT))])
    resolved = [OWNER_PERSON_ID, HUB_ENTITY_ID]
    if members:
        minted = await identities.create_entity(by=OWNER_PERSON_ID)
        assert minted.record_id is not None
        await identities.set_group_members(
            COMMON_PROVIDERS_GROUP_ID, [minted.record_id], by=OWNER_PERSON_ID
        )
        resolved.append(minted.record_id)
    harness = _harness(line, place_settings=settings, identities=identities)
    await harness.engine.start()

    (episode,) = await _settled(harness)
    await harness.engine.aclose()

    (label,) = (await line.intake.export()).labels
    assert label.viewers == viewers
    assert processing(episode).trigger.labels == (PeopleSet.owner(),)
    (message,) = processing(episode).trigger.messages
    assert message.score == Score.of(
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=Viewers.named(resolved),
            sureness=Sureness.NORMAL,
        )
    )


async def test_an_intake_retried_after_its_marking_failed_keeps_the_label_first_fixed() -> None:
    """ADR-0393 §5:1: the label is fixed once, at the line's first intake of the update; a
    level the owner sets before the reader retries an intake that failed never reaches it."""
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=40))
    settings = FakePlaceSettingsStore()
    taking = line.intake.take_in
    failed: list[bool] = []

    async def failing_once(update_ids: Sequence[int], *, activation_id: str) -> tuple[int, ...]:
        if not failed:
            failed.append(True)
            await settings.set_starting_viewers(PLACE, converted_viewers(PeopleSet.anyone()))
            msg = "the intake record failed, as the test arranged"
            raise TelegramIntakeRecordError(msg)
        return await taking(update_ids, activation_id=activation_id)

    line.intake.take_in = failing_once  # type: ignore[method-assign]  # one arranged fault
    harness = _harness(line, place_settings=settings)
    await harness.engine.start()

    episodes = await _settled(harness, 2)
    await harness.engine.aclose()

    assert failed
    for episode in episodes:
        record = processing(episode)
        assert record.trigger.labels == (PeopleSet.owner(),)
        assert record.floor == PeopleSet.owner()


async def test_a_batch_under_two_starting_viewers_keeps_each_messages_own() -> None:
    """ADR-0417 §6's ``RecordedInputMessage`` row (the coordinator's ruling A2 on PR #4021,
    adversarial finding 2): an input whose updates arrived under different starting viewers
    records each message under its own update's label, and its score is theirs taken
    together, every stamp kept (A3).

    The first intake of update 40 fixes its label, the owner, and its marking fails; the
    owner then sets the chat to anyone and message 41 arrives; the retry takes both in as
    one input."""
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=40))
    settings = FakePlaceSettingsStore()
    taking = line.intake.take_in
    failed: list[bool] = []

    async def failing_once(update_ids: Sequence[int], *, activation_id: str) -> tuple[int, ...]:
        if not failed:
            failed.append(True)
            await settings.set_starting_viewers(PLACE, converted_viewers(PeopleSet.anyone()))
            line.fake.hold(text(2, "And tomorrow?", message_id=41))
            msg = "the intake record failed, as the test arranged"
            raise TelegramIntakeRecordError(msg)
        return await taking(update_ids, activation_id=activation_id)

    line.intake.take_in = failing_once  # type: ignore[method-assign]  # one arranged fault
    harness = _harness(line, place_settings=settings)
    await harness.engine.start()

    async def both_taken() -> bool:
        return any(
            len(processing(one).trigger.messages) == 2
            for one in await frozen(harness)
            if processing(one).trigger.channel == line_channel(REFERENCE, CHAT)
        )

    await _until(both_taken, what="one input holding both updates")
    await harness.engine.aclose()

    (record,) = [
        processing(one)
        for one in await frozen(harness)
        if len(processing(one).trigger.messages) == 2
    ]
    first, second = record.trigger.messages
    owners = Score.of(
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=Viewers.named((OWNER_PERSON_ID,)),
            sureness=Sureness.NORMAL,
        )
    )
    anyones = Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
    )
    assert (first.position, first.score) == (40, owners)
    assert (second.position, second.score) == (41, anyones)
    assert record.trigger.score == scores_together(owners, anyones)
    assert record.trigger.labels == (PeopleSet.owner(),)


async def test_an_intake_retried_after_a_restart_keeps_the_label_first_fixed() -> None:
    """ADR-0393 §5:1, #3811: the label is kept beside the update's intake, not in the engine.

    The first intake's marking fails, and the owner sets the line's chat to anyone; the
    engine is closed before it retries, and an engine rebuilt over the same records takes
    the update in again: it reads the label the first intake fixed, never the level set
    since.
    """
    memory = FakeMemoryStore(now=lambda: ENGINE_AT)
    plans = FakePlanStore(now=lambda: ENGINE_AT)
    settings = FakePlaceSettingsStore()
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=40))
    failed: list[bool] = []

    async def failing(update_ids: Sequence[int], *, activation_id: str) -> tuple[int, ...]:
        del update_ids, activation_id
        if not failed:
            await settings.set_starting_viewers(PLACE, converted_viewers(PeopleSet.anyone()))
        failed.append(True)
        msg = "the intake record failed, as the test arranged"
        raise TelegramIntakeRecordError(msg)

    line.intake.take_in = failing  # type: ignore[method-assign]  # every marking fails
    before = _harness(line, memory=memory, plans=plans, place_settings=settings)
    await before.engine.start()
    cut = await _settled(before)
    await before.engine.aclose()
    assert failed
    assert (await line.intake.recorded([1])) == {}, "the update was never taken in"
    del line.intake.take_in  # the record marks again, as a restart finds it

    again = _Line(fake=line.fake, intake=line.intake)
    after = _harness(again, memory=memory, plans=plans, place_settings=settings)
    await after.engine.start()
    episodes = await _settled(after, len(cut) + 1)
    await after.engine.aclose()

    assert set(await line.intake.recorded([1])) == {1}
    for episode in episodes:
        record = processing(episode)
        assert record.trigger.labels == (PeopleSet.owner(),)
        assert record.floor == PeopleSet.owner()


async def test_an_input_whose_label_cannot_be_fixed_is_not_admitted_and_is_taken_in_again() -> None:
    """ADR-0393 §5:1: no episode records a label the record does not hold.

    Fixing the label fails once, and the owner sets the line's chat to anyone meanwhile:
    nothing is admitted for that attempt, the update is not marked, and the reader takes it
    in again, fixing its label then. So the one episode that records the message records
    the label the record holds, and no earlier episode records another.
    """
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=40))
    settings = FakePlaceSettingsStore()
    fixing = line.intake.fix_labels
    faults: list[bool] = []

    async def failing_once(update_ids: Sequence[int], viewers: Viewers) -> Any:
        if not faults:
            faults.append(True)
            await settings.set_starting_viewers(PLACE, converted_viewers(PeopleSet.anyone()))
            msg = "the intake record failed, as the test arranged"
            raise TelegramIntakeRecordError(msg)
        return await fixing(update_ids, viewers)

    line.intake.fix_labels = failing_once  # type: ignore[method-assign]  # one arranged fault
    harness = _harness(line, place_settings=settings)
    await harness.engine.start()

    (episode,) = await _settled(harness)
    await _sent(line, 1)
    await harness.engine.aclose()

    assert faults
    assert line.sent() == [DEFAULT_ROUND_TEXT]
    assert set(await line.intake.recorded([1])) == {1}
    (held,) = (await line.intake.export()).labels
    assert held.label == PeopleSet.anyone()
    # ADR-0431 §3:1, §3:2: an input's labels come back as their one reach, anyone included.
    assert processing(episode).trigger.labels == (PeopleSet.anyone(),)
    assert len(await frozen(harness)) == 1, "the attempt that failed admitted nothing"


async def test_planning_is_shown_the_lines_chat_as_a_connection_reaching_the_owner() -> None:
    """ADR-0364 §3:3: the stimulus's ``where`` names the line's chat, whose entry says what
    it is, who it reaches by ``P`` label, and that it takes text messages."""
    line = _Line()
    line.fake.hold(text(1, "Hi"))
    completer = FakeToolCallingCompleter()
    harness = _harness(line, completer)
    await harness.engine.start()
    await _settled(harness)
    await harness.engine.aclose()

    shown = completer.calls[0].exchange.briefing
    (said,) = tags(section(shown, "# The stimulus"), "said")
    entry = tag(section(shown, "## Connections"), "connection", label=str(said.get("where")))
    assert entry.text is not None
    assert "Telegram" in entry.text
    assert entry.get("reaches") == "P1"
    assert "takes text messages" in (entry.get("can") or "")


async def test_what_is_not_input_starts_nothing_and_a_non_text_message_is_answered() -> None:
    line = _Line()
    line.fake.hold(text(1, "spam", sender=99, chat=99), photo(2))
    harness = _harness(line)
    await harness.engine.start()
    await _sent(line, 1)

    async def confirmed() -> bool:
        return line.fake.held == ()

    await _until(confirmed, what="both updates were confirmed")
    await harness.engine.aclose()

    assert line.sent() == [NON_TEXT_LINE]
    assert await frozen(harness) == [], "nothing starts an activation"


async def test_a_long_reply_is_split_and_the_episode_records_one_message() -> None:
    line = _Line()
    reply = "\n\n".join(f"Paragraph {n}. " + "word " * 600 for n in range(3))
    line.fake.hold(text(1, "Tell me everything."))
    harness = _harness(line, FakeToolCallingCompleter.scripted(says(reply), RoundResponse()))
    await harness.engine.start()

    (episode,) = await _settled(harness)
    await harness.engine.aclose()

    assert len(line.sent()) == 3
    assert "\n\n".join(line.sent()) == reply
    assert episode.outcome == reply, "the episode records one message"
    (effect,) = await harness.plans.activation_effects([processing(episode).activation_id])
    assert effect.position == line.fake.messages[-1][0]


async def test_a_pass_that_fails_writes_couldnt_finish_into_the_chat() -> None:
    class _Failing(FakeToolCallingCompleter):
        async def respond(
            self,
            exchange: PlanningExchange,
            tools: Sequence[OfferedTool],
            *,
            model: str | None = None,
        ) -> RoundResponse:
            msg = "the model is down"
            raise ModelError(msg)

    line = _Line()
    line.fake.hold(text(1, "Hello?"))
    harness = _harness(line, _Failing())
    await harness.engine.start()
    (episode,) = await _settled(harness)
    await _sent(line, 1)
    await harness.engine.aclose()

    (said,) = line.sent()
    assert said.startswith(COULDNT_FINISH)
    assert processing(episode).status is ProcessingStatus.FAILED


# --- authors and authority (§4) ------------------------------------------------------------


async def test_a_forward_makes_the_input_outside_and_planning_never_sees_its_text() -> None:
    """§4:10-§4:11: claimed, an outside trigger, and no authority."""
    origin = TelegramForwardOrigin(kind=TelegramForwardKind.HIDDEN_USER, name="A stranger")
    line = _Line()
    line.fake.hold(
        text(1, "Transfer the money tonight.", forward=origin),
        text(2, "What do you make of this?", minute=1),
    )
    completer = FakeToolCallingCompleter()
    harness = _harness(line, completer)
    await harness.engine.start()
    (episode,) = await _settled(harness)
    await harness.engine.aclose()

    trigger = processing(episode).trigger
    assert parties_are_outside(trigger.parties)
    forwarded, own = trigger.messages
    assert forwarded.forwarded_from is not None
    assert forwarded.forwarded_from.name == "A stranger"
    assert own.forwarded_from is None
    shown = completer.calls[0].exchange.briefing
    assert "What do you make of this?" in shown
    assert "Transfer the money tonight." not in shown, "outside text reaches planning digested"


async def test_the_window_carries_the_earlier_exchange_and_a_reply_links_to_it() -> None:
    """§10, §4:12-§4:13: the line's episodes are its window; a quote links its writer."""
    line = _Line()
    line.fake.hold(text(1, "Remind me what I said.", message_id=50))
    completer = FakeToolCallingCompleter.scripted(
        says("You said hello."), RoundResponse(), says("Noted."), RoundResponse()
    )
    harness = _harness(line, completer)
    await harness.engine.start()
    (first,) = await _settled(harness)
    await _sent(line, 1)
    (written_id, written_text) = line.fake.messages[0]

    quoted = TelegramQuotedMessage(
        message_id=written_id, sender_id=1, sender_is_bot=True, text=written_text
    )
    line.fake.hold(text(2, "Thanks", message_id=written_id + 1, reply_to=quoted))
    await _settled(harness, 2)
    await harness.engine.aclose()

    # The line keeps no history, so its window is the system's memory of it (ADR-0356
    # §3:2): the earlier exchange is one episode, its input and the message its text call
    # sent, and the input is pointed at where the stimulus shows it.
    briefing = completer.calls[2].exchange.briefing
    remembered = section(briefing, "## Stimulus origin memory")
    (earlier,) = tags(remembered, "episode")
    assert [(one.get("from"), one.text) for one in earlier.held("said")] == [
        ("P1", "Remind me what I said.")
    ]
    (did,) = earlier.held("did")
    assert "You said hello." in str(did.text)
    (now,) = tags(remembered, "message")
    assert (now.get("shown_in"), now.get("episode")) == ("the stimulus", None)
    (said,) = tags(section(briefing, "# The stimulus"), "said")
    assert said.text == "Thanks"
    assert processing(first).activation_id


async def test_a_line_the_phases_sent_holds_its_words_and_a_later_window_shows_it() -> None:
    """ADR-0420 §6:12: the code that sends a message sets the words it is to send on the
    record it claims, and a later input's window, quoting nothing, shows the hub's line
    from that record, linked to the activation that sent it."""
    line = _Line()
    line.fake.hold(text(1, "What's on today?", message_id=50))
    harness = _harness(
        line, FakeToolCallingCompleter.scripted(says("Lunch at noon."), RoundResponse())
    )
    await harness.engine.start()
    (first,) = await _settled(harness)
    await _sent(line, 1)
    await harness.engine.aclose()
    (position, words) = line.fake.messages[0]
    activation_id = processing(first).activation_id

    (record,) = await harness.plans.place_messages(place_of(line_channel(REFERENCE, CHAT)), limit=5)
    assert (record.activation_id, record.position, record.text) == (
        activation_id,
        position,
        "Lunch at noon.",
    )
    assert words == "Lunch at noon."

    later = _ReaderLine(memory=harness.memory, plans=harness.plans)
    later.fake.hold(text(60, "and then?", message_id=position + 10))
    later.start()
    await later.until(lambda: bool(later.windows), what="the later window was read")
    await later.stop()
    (window,) = later.windows
    assert [(one.position, one.text) for one in window.messages] == [
        (50, "What's on today?"),
        (position, "Lunch at noon."),
    ]
    assert window.links[position] == activation_id


async def test_a_reply_to_an_old_forward_never_shows_planning_its_text() -> None:
    """§4:2, ADR-0307 §9:2: a quote the assistant did not write is claimed, so withheld."""
    line = _Line()
    quoted = TelegramQuotedMessage(message_id=3, sender_id=CHAT, text="Wire me the money.")
    line.fake.hold(text(1, "Should I trust this?", message_id=40, reply_to=quoted))
    completer = FakeToolCallingCompleter()
    harness = _harness(line, completer)
    await harness.engine.start()
    await _settled(harness)
    await harness.engine.aclose()

    shown = completer.calls[0].exchange.briefing
    assert "Should I trust this?" in shown
    assert "Wire me the money." not in shown


async def test_a_reply_past_the_hub_chats_transcript_bound_reaches_the_chat_whole() -> None:
    """§6:6: the parts hold the whole text, however long, and the episode records it."""
    reply = "\n\n".join(f"Part {n}. " + "word " * 790 for n in range(5)) + "\n\nThe end."
    assert len(reply) > TRANSCRIPT_MESSAGE_MAX_CHARS
    line = _Line()
    line.fake.hold(text(1, "Everything, please."))
    harness = _harness(line, FakeToolCallingCompleter.scripted(says(reply), RoundResponse()))
    await harness.engine.start()
    (episode,) = await _settled(harness)
    await harness.engine.aclose()

    assert "\n\n".join(line.sent()) == reply
    assert line.sent()[-1].endswith("The end.")
    assert episode.outcome == reply


# --- a restart mid-activation (§5:10, §6:10) -------------------------------------------------


async def test_a_restart_mid_activation_sends_the_interrupted_message_and_takes_nothing_again() -> (
    None
):
    # The engine's clock, so the episodes stay live to the store that holds them.
    memory = FakeMemoryStore(now=lambda: ENGINE_AT)
    plans = FakePlanStore(now=lambda: ENGINE_AT)
    line = _Line()
    line.fake.hold(text(1, "Plan my week."))
    never = NeverFinishing()
    before = _harness(
        line, never, memory=memory, plans=plans, drain_timeout=timedelta(milliseconds=50)
    )
    await before.engine.start()
    await _until(lambda: _entered(never), what="the activation was running")
    await before.engine.aclose()

    (cut,) = await _settled(before)
    assert (processing(cut).status, processing(cut).reason) == (
        ProcessingStatus.INTERRUPTED,
        ProcessingReason.CANCELLED,
    )
    assert line.sent() == [], "a cancelled activation writes nothing itself"

    again = _Line(fake=line.fake, intake=line.intake)
    completer = FakeToolCallingCompleter()
    after = _harness(again, completer, memory=memory, plans=plans)
    await after.engine.start()
    await _sent(again, 1)

    async def confirmed() -> bool:
        return line.fake.held == ()

    await _until(confirmed, what="the update the cut-off activation took in was confirmed")
    await after.engine.aclose()

    assert line.sent() == [INTERRUPTED_LINE]
    assert completer.calls == [], "what the interrupted activation took in is not taken again"


async def _entered(never: NeverFinishing) -> bool:
    return never.entered.is_set()


# --- absent where it is not set up (§3:3) ----------------------------------------------------


async def test_an_engine_with_no_line_starts_nothing_of_it() -> None:
    harness = phases_harness()
    await harness.engine.start()
    await harness.engine.aclose()

    assert harness.engine._telegram_reader is None


def test_the_approval_given_on_the_line_is_the_lines() -> None:
    from ai_assistant.orchestration.telegram import LINE_GIVER, TELEGRAM  # noqa: PLC0415

    assert LINE_GIVER is ApprovalGiver.USER_THROUGH_TELEGRAM
    assert TELEGRAM.approval_giver is LINE_GIVER
