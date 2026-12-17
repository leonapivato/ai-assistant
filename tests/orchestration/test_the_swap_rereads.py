"""The reads a work makes again after understanding's ask, and those it never makes again.

Lane PI-b3b's pins of ADR-0455 §5 (§5:1 to §5:3) and its rows X3, X4, X5, X6 and X13 (§9),
ADR-0457 §7:1 and §7:3, and ADR-0454 §3:3 and §3:4, driven through the engine on the phase
path unless the row is a stage's (X3, the tidy-up's run; X5, a work's stop call).

A work's sight carries a ``covers`` bound made from its starting privacy until understanding's
ask answers (ADR-0449 §4:1, ADR-0455 §4:1). Once it answers, the re-run's start reads the
channel window, the episode window and the person block again through the re-run's sight,
which holds no such bound, each bounded to what its first read could have held (ADR-0455 §5:1,
§5:2; ADR-0457 §7:1, §7:3); a join reads none of them again (§5:3). On ``main`` the sight
held no ``covers`` bound, every read was made once, and the keeping's bound, no one after the
ask, showed the second pass the windows and the block whole.

Every case is driven on this branch alone (*main: read*, as each row states it); each
docstring names the row or clause, what ``main`` does and what this change does.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from identity_support import owners_identities
from phases_support import (
    chat_turn,
    frozen,
    open_conversation,
    phases_harness,
    processing,
    replying,
    said,
    say,
    until,
)
from sight_support import OWNERS_DEFAULT_CHAT, SIGHT, covers_of
from story_support import OWNER_ONLY, activation, episode, story, work_of
from structured_support import structured
from telegram_support import CASE_START_WAIT, CHAT, REFERENCE, YieldingTelegram, text
from test_engine import AT
from test_phases_approvals import _frozen, _Planner, _Running, _tap, _until_requests
from test_phases_approvals import _harness as _approvals_harness
from test_telegram_reader import _line_episode
from test_the_profiles_parts import ADDRESS, ALONE, PANEL, _providers
from understanding_support import (
    EPISODE_LIMIT,
    STATED_PROPOSAL,
    bound_stores,
    recall_stage,
    understanding_stage,
)

from ai_assistant.core.errors import ConversationStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ActivationStop,
    ApprovalRequest,
    Placement,
    ProfileField,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    RequestedCall,
    Sight,
    SightMode,
    StoryActor,
    StoryNoteAuthor,
    Viewers,
    converted_score,
    said_score,
)
from ai_assistant.orchestration import cut as cut_module
from ai_assistant.orchestration import engine as engine_module
from ai_assistant.orchestration.activation_state import ActivationState, active_state
from ai_assistant.orchestration.approval_calls import CardFacts
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.person_block import PersonBlock, PersonBlocks
from ai_assistant.orchestration.story_links import StoryCandidates, StoryLinksStage
from ai_assistant.orchestration.story_tidy_up import STORY_TIDY_UP_PROMPT, StoryTidyUp, TidyUpResult
from ai_assistant.orchestration.telegram import (
    TelegramCards,
    TelegramInput,
    TelegramLineSeams,
    line_channel,
)
from ai_assistant.orchestration.understanding import RecentEpisodes, Windows, WindowsStage
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePersonModelStore,
    FakePlaceSettingsStore,
    FakePlanStore,
    FakeStoryStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
    FakeToolCallingCompleter,
    default_prompt,
)
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps, with_its_parts

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from test_engine import Harness

    from ai_assistant.core.protocols import MemoryStore
    from ai_assistant.core.types import EpisodicMemory, Message
    from ai_assistant.orchestration.chat import ChatInput
    from ai_assistant.orchestration.cut import ChosenBy
    from ai_assistant.orchestration.disclosure import TurnSupply
    from ai_assistant.orchestration.person_block import StartTest
    from ai_assistant.orchestration.said import Recorded
    from ai_assistant.orchestration.understanding import ChannelWindow, TranscriptWindow

pytestmark = pytest.mark.anyio

ANYONE: Final = Viewers.anyone()
OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
#: Understanding's first run asking to look narrower (ADR-0412 §4:3).
ASKING: Final = json.dumps({"understanding": "A question.", "look_narrower": True})
#: The owner's words in their own chat, at the owner alone, before the chat was set wider.
EARLIER: Final = "Remember the dentist on Tuesday."
#: The asking turn's words.
ASKED: Final = "What is planned this week?"
#: What arrives between the first reads and the re-run's start.
LATE_MESSAGE: Final = "And book the canoe as well."
LATE_EPISODE: Final = "A walk in the hills was planned."


# --- what each read was made through ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Read:
    """One read: what it was, the work it was made for and its sight's ``covers`` bounds."""

    what: str
    activation: str | None
    covers: tuple[Viewers, ...]


class _Reads:
    """Every read a case watches, in the order the engine made them."""

    def __init__(self) -> None:
        self.seen: list[_Read] = []

    def note(self, what: str, sight: Sight) -> None:
        self.seen.append(_Read(what, sight.activation, covers_of(sight)))

    def of(self, activation_id: str) -> list[_Read]:
        return [one for one in self.seen if one.activation == activation_id]


@dataclass(frozen=True, slots=True)
class _Chosen:
    """One choice of the episode window, and with ``admits`` the same choice unbounded."""

    activation: str | None
    again: bool
    ids: tuple[str, ...]
    unbounded: tuple[str, ...] | None


class _Windows(WindowsStage):
    """The windows stage as the harness builds it, noting each choice of the episode window.

    A choice made again (``admits``) is also made once more without it, through the same
    sight, so a case can tell what the bound left out from what the sight did."""

    def __init__(self, memory: MemoryStore, reads: _Reads) -> None:
        super().__init__(
            episodes=RecentEpisodes(memory=memory, limit=EPISODE_LIMIT).walk,
            stores=bound_stores(memory),
        )
        self.reads = reads
        self.chosen: list[_Chosen] = []

    async def assemble(
        self,
        channel: ChannelWindow,
        *,
        sight: Sight,
        audience: TurnSupply,
        episodes: bool,
        admits: Callable[[EpisodicMemory], bool] | None = None,
    ) -> Windows:
        windows = await super().assemble(
            channel, sight=sight, audience=audience, episodes=episodes, admits=admits
        )
        unbounded = None
        if admits is not None:
            whole = await super().assemble(
                channel, sight=sight, audience=audience, episodes=episodes
            )
            unbounded = whole.episode_ids or ()
        self.reads.note("episode window", sight)
        self.chosen.append(
            _Chosen(sight.activation, admits is not None, windows.episode_ids or (), unbounded)
        )
        return windows

    def of(self, activation_id: str) -> list[_Chosen]:
        return [one for one in self.chosen if one.activation == activation_id]


@dataclass(frozen=True, slots=True)
class _Assembled:
    """One assembly of the person block: its start test, its voices and what it gave."""

    activation: str | None
    covers: tuple[Viewers, ...]
    start: StartTest | None
    chosen_by: ChosenBy | None
    block: PersonBlock | None


class _Blocks(PersonBlocks):
    """The person blocks the composition root builds, noting each assembly."""

    def __init__(self, reads: _Reads, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.reads = reads
        self.assembled: list[_Assembled] = []

    async def assemble(
        self,
        person_id: str | None,
        *,
        supply: TurnSupply,
        sight: Sight,
        chosen_by: ChosenBy | None = None,
        start: StartTest | None = None,
    ) -> PersonBlock | None:
        block = await super().assemble(
            person_id, supply=supply, sight=sight, chosen_by=chosen_by, start=start
        )
        self.reads.note("person block", sight)
        self.assembled.append(
            _Assembled(sight.activation, covers_of(sight), start, chosen_by, block)
        )
        return block

    def of(self, activation_id: str) -> list[_Assembled]:
        return [one for one in self.assembled if one.activation == activation_id]


@dataclass(frozen=True, slots=True)
class _ChatRead:
    """One read of the hub chat's window, and with ``again`` the same read unbounded."""

    activation: str | None
    again: bool
    window: TranscriptWindow
    unbounded: TranscriptWindow | None


def _watch_chat(
    harness: Harness, reads: _Reads, monkeypatch: pytest.MonkeyPatch
) -> list[_ChatRead]:
    """Each read of the hub chat's window the engine makes, through its reader's ``windowed``."""
    reader = harness.engine._chat_reader
    assert reader is not None
    windowed = reader.windowed
    made: list[_ChatRead] = []

    async def watched(taken: ChatInput, *, sight: Sight, again: bool = False) -> ChatInput:
        read = await windowed(taken, sight=sight, again=again)
        unbounded = (await windowed(taken, sight=sight)).window if again else None
        assert read.window is not None
        reads.note("channel window", sight)
        made.append(_ChatRead(sight.activation, again, read.window, unbounded))
        return read

    monkeypatch.setattr(reader, "windowed", watched)
    return made


def _watch_recall(harness: Harness, reads: _Reads, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each of recall's runs, its first and its second, noted with the sight it searched by."""
    stage = harness.engine._recall
    assert stage is not None
    for name in ("recall", "recall_again"):
        run = getattr(stage, name)

        def watched(
            *args: Any, _run: Callable[..., Awaitable[Any]] = run, **kwargs: Any
        ) -> Awaitable[Any]:
            reads.note("recall", kwargs["sight"])
            return _run(*args, **kwargs)

        monkeypatch.setattr(stage, name, watched)


def _texts(window: TranscriptWindow) -> list[str]:
    return [one.text for one in window.messages]


class _Understanding(FakeModelProvider):
    """Understanding's model answering ``replies`` in turn, then as stated; before the
    ``call``-th call is answered, ``meanwhile`` runs, as something arriving while it runs."""

    def __init__(
        self, *replies: str, meanwhile: Mapping[int, Callable[[], Awaitable[None]]] | None = None
    ) -> None:
        queue = list(replies)

        def reply(_messages: Sequence[Message]) -> str:
            return queue.pop(0) if queue else STATED_PROPOSAL

        super().__init__(reply=reply)
        self._meanwhile = dict(meanwhile or {})
        #: The work each call was made in, in call order, and each work's state.
        self.whose: list[str | None] = []
        self.states: dict[str, ActivationState] = {}

    async def complete(self, messages: Sequence[Message], *, model: str | None = None) -> Message:
        then = self._meanwhile.pop(len(self.calls), None)
        if then is not None:
            await then()
        state = active_state()
        self.whose.append(None if state is None else state.activation_id)
        if state is not None and state.activation_id is not None:
            self.states[state.activation_id] = state
        return await super().complete(messages, model=model)

    def shown(self, activation_id: str) -> list[str]:
        """What each of ``activation_id``'s runs was shown, as rendered, in order."""
        return [
            str(call.messages[1].content)
            for call, whose in zip(self.calls, self.whose, strict=True)
            if whose == activation_id
        ]


class _Hub:
    """The owner's hub chat, its understanding asking, every re-read watched."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, model: _Understanding) -> None:
        self.memory = FakeMemoryStore(now=lambda: AT)
        self.people = FakePersonModelStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
        self.settings = FakePlaceSettingsStore()
        self.reads = _Reads()
        self.windows = _Windows(self.memory, self.reads)
        self.blocks = _Blocks(self.reads, store=self.people, memory=self.memory)
        self.model = model
        self.planning = replying()
        self.harness = phases_harness(
            self.planning,
            memory=self.memory,
            understanding=understanding_stage(model=model),
            recall=recall_stage(self.memory),
            windows=self.windows,
            person_blocks=self.blocks,
            place_settings=self.settings,
            cut_mode=CutMode.DECIDE,
        )
        self.chat = _watch_chat(self.harness, self.reads, monkeypatch)
        _watch_recall(self.harness, self.reads, monkeypatch)
        self.conversation = ""

    async def earlier_then_wider(self) -> str:
        """A turn in the owner's own chat, at the owner alone, then the chat set to anyone;
        the earlier turn's activation."""
        self.conversation = await open_conversation(self.harness)
        _, earlier = await chat_turn(self.harness, EARLIER, conversation=self.conversation)
        await self.settings.set_starting_viewers(f"conversation:{self.conversation}", ANYONE)
        return processing(earlier).activation_id

    async def ask(self) -> EpisodicMemory:
        """The asking turn, once its episode is frozen (a case may add frozen episodes of its
        own while it runs, so the turn is found by its input)."""
        await say(self.harness, self.conversation, ASKED, message_id="m-2")
        return await self.frozen_from(ASKED)

    async def frozen_from(self, words: str) -> EpisodicMemory:
        """The frozen episode of the work ``words`` started, once there is one."""
        found: list[EpisodicMemory] = []

        async def done() -> bool:
            found[:] = [one for one in await frozen(self.harness) if _input(one) == words]
            return bool(found)

        await until(done, what=f"the work of {words!r} to settle")
        return found[0]

    def chat_of(self, activation_id: str) -> list[_ChatRead]:
        return [one for one in self.chat if one.activation == activation_id]


def _input(episode: EpisodicMemory) -> str | None:
    """The text a work was admitted with, where its trigger is a text input."""
    payload = processing(episode).trigger.payload
    return payload.text if isinstance(payload, RecordedTextInput) else None


def _address(activation_id: str) -> str:
    return f"activation:{activation_id}"


# --- ADR-0455 §5:1, §5:2 and §5's note; ADR-0457 §7:1; row X6 --------------------------------


async def test_row_x6_after_the_ask_the_windows_are_read_again_bounded_to_the_first_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Row X6, ADR-0455 §5:1, §5:2 and §5's note, ADR-0457 §7:1 and its first bullet.

    ``main``: a re-run on the ask was shown the channel window and the episode window read
    once, whole, the keeping's bound no one. From PI-b3b, at the re-run's start the hub
    chat's reader reads the window again and the episode window is chosen again, each through
    the re-run's sight, which holds no ``covers`` bound, so each shows what the first pass's
    bound left out (the owner's earlier message and its episode, at the owner alone); each is
    bounded to what its first read could have held: a hub chat message written in between
    (the transcript read before the input's last position plus one) and an episode that
    ended after the first choice are in neither second read, though the same sight,
    unbounded, returns each, so a window may hold fewer records than its size. The message
    is the next work's input, as on ``main``. (§7:1's episode with no end: the case below.)"""
    arrived: list[bool] = []

    async def arrive() -> None:
        # The message is written as the person writes one: it waits for the next work
        # (ADR-0293 §6:2), and is not taken in by this one.
        arrived.append(True)
        await hub.harness.engine.write_message(hub.conversation, message=said("m-3", LATE_MESSAGE))
        late = AT + timedelta(minutes=1)
        await hub.memory.add(episode("late", at=late, text=LATE_EPISODE, placement=Placement()))

    hub = _Hub(monkeypatch, _Understanding(STATED_PROPOSAL, ASKING, meanwhile={1: arrive}))
    earlier = await hub.earlier_then_wider()

    asked = processing(await hub.ask())

    assert arrived, "the premise: the late records arrived during the first pass"
    assert asked.rerun is not None, "the premise: the ask re-ran the work"
    work = asked.activation_id
    first, again = hub.windows.of(work)
    assert (first.again, again.again) == (False, True)
    assert hub.reads.of(work)[0].covers == (ANYONE,)
    assert [one.covers for one in hub.reads.of(work) if one.what == "episode window"] == [
        (ANYONE,),
        (),
    ]
    # What the bound left out, the second choice shows.
    assert _address(earlier) not in first.ids
    assert _address(earlier) in again.ids
    # §7:1: no episode that ended after the first choice, though the sight holds it.
    assert again.unbounded is not None
    assert _address("late") in again.unbounded
    assert _address("late") not in again.ids
    # §5:2: the channel window, read again through the re-run's sight.
    read, read_again = hub.chat_of(work)
    assert (read.again, read_again.again) == (False, True)
    assert EARLIER not in _texts(read.window)
    assert EARLIER in _texts(read_again.window)
    assert read_again.unbounded is not None
    assert LATE_MESSAGE in _texts(read_again.unbounded)
    assert LATE_MESSAGE not in _texts(read_again.window)
    # What the re-run's understanding was shown.
    first_pass, second_pass = hub.model.shown(work)
    assert EARLIER not in _section(first_pass, WINDOW)
    assert EARLIER in _section(second_pass, WINDOW)
    # The late message is not in the window read again. It is the next work's input, which
    # may be running as the re-run is rendered and so be shown as a concurrent stimulus, as
    # on ``main``; the window's section alone is asserted (pre-review C-M2).
    assert LATE_MESSAGE not in _section(second_pass, WINDOW)
    assert LATE_EPISODE not in second_pass

    # The message written in between is the next work's input, as on ``main``.
    await hub.frozen_from(LATE_MESSAGE)

    # Row X6 (pre-review A-B1): planning is shown the read again too, its place window made
    # from it, as ``main`` showed planning the one read it made with no ``covers`` bound.
    planned = [
        call.exchange.briefing
        for call in hub.planning.calls
        if ASKED in _section(call.exchange.briefing, "# The stimulus")
    ]
    assert planned, "the premise: the asking work planned"
    for briefing in planned:
        assert EARLIER in _section(briefing, WINDOW)
        assert LATE_MESSAGE not in _section(briefing, WINDOW)


async def test_a_channel_read_again_that_fails_keeps_the_first_and_the_other_reads_are_made(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0455 §5's note ("keeps what the first read made"), pre-review A-m2; ``main`` read
    nothing again. Each read made again at the re-run's start is its own: where the hub
    chat's second read of the window fails, the window, the transcript and planning's place
    window stay the first read's, the narrower, and the episode window is still chosen
    again and the person block still read once more, each through the re-run's sight. Before
    this fix one failed read skipped the others."""
    hub = _Hub(monkeypatch, _Understanding(STATED_PROPOSAL, ASKING))
    reader = hub.harness.engine._chat_reader
    assert reader is not None
    windowed = reader.windowed

    async def failing(taken: ChatInput, *, sight: Sight, again: bool = False) -> ChatInput:
        if again:
            raise ConversationStoreError("the transcript could not be read")
        return await windowed(taken, sight=sight, again=again)

    monkeypatch.setattr(reader, "windowed", failing)
    earlier = await hub.earlier_then_wider()

    asked = processing(await hub.ask())

    assert asked.rerun is not None, "the premise: the ask re-ran the work"
    work = asked.activation_id
    first, again = hub.windows.of(work)
    assert (first.again, again.again) == (False, True)
    assert _address(earlier) in again.ids
    assert [one.covers for one in hub.blocks.of(work)] == [(ANYONE,), ()]
    _, second_pass = hub.model.shown(work)
    assert EARLIER not in _section(second_pass, WINDOW)
    planned = [
        call.exchange.briefing
        for call in hub.planning.calls
        if ASKED in _section(call.exchange.briefing, "# The stimulus")
    ]
    assert planned, "the premise: the asking work planned"
    for briefing in planned:
        assert EARLIER not in _section(briefing, WINDOW)


#: The heading of the channel window, in what understanding and planning are shown.
WINDOW: Final = "## Stimulus origin knowledge"
#: The heading the line's window is shown to understanding under: Telegram gives no history.
LINE_WINDOW: Final = "## Stimulus origin memory"


def _section(rendered: str, heading: str) -> str:
    """The text under ``heading`` in a rendered input, up to the next heading."""
    return rendered.split(f"{heading}\n", 1)[1].split("\n#", 1)[0]


@pytest.mark.parametrize(
    ("ended", "in_first", "admitted"),
    [
        pytest.param(AT - timedelta(minutes=1), False, True, id="ended-before"),
        pytest.param(AT, False, True, id="ended-at-the-choice"),
        pytest.param(AT + timedelta(seconds=1), True, False, id="ended-after-though-held"),
        pytest.param(None, True, True, id="not-ended-held"),
        pytest.param(None, False, False, id="not-ended-not-held"),
        pytest.param("none", True, True, id="no-record-held"),
        pytest.param("none", False, False, id="no-record-not-held"),
    ],
)
def test_adr_0457_7_1_which_episode_ended_after_the_first_choice(
    ended: datetime | str | None, *, in_first: bool, admitted: bool
) -> None:
    """ADR-0457 §7:1, at the predicate the engine hands the second choice (``main``: no
    second choice). An episode ended after the first choice's moment when its processing
    record's end is later than it, whatever the first choice held; one whose record is not
    ended, or that has none, is admitted only where the first choice held its id. Driven at
    the predicate: the selector returns no open episode to a window (the case above drives
    an ended one through the engine)."""
    record = episode("e-1", at=AT - timedelta(hours=1))
    processing_record = processing(record)
    if ended == "none":
        record = record.model_copy(update={"processing_record": None})
    else:
        assert not isinstance(ended, str)
        record = record.model_copy(
            update={"processing_record": processing_record.model_copy(update={"ended_at": ended})}
        )
    first = frozenset({record.id}) if in_first else frozenset()

    assert engine_module._chosen_before(record, AT, first) is admitted


# --- ADR-0454 §3:3, §3:4; ADR-0457 §7:3: the person block read once more -----------------------


async def test_adr_0457_7_3_the_person_block_is_read_once_more_at_the_re_runs_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0457 §7:3, ADR-0454 §3:3 and §3:4, ADR-0455 §5:1, §5:2.

    ``main``: the block was assembled once, before understanding, through a sight with no
    ``covers`` bound, and the ask lifted its start test's verdict. From PI-b3b the first
    assembly, through the bound from the chat's privacy (anyone), is not given the address
    at the owner alone; once the ask answers the block is assembled once more, at the
    re-run's start, through the re-run's sight (no ``covers`` bound), with the ``ChosenBy``
    the state holds and no start test, so ``PersonBlock.lifted`` returns it unchanged; it
    replaces the block the state held, so the re-run's understanding and planning are shown
    the address. The two windows and the block are read again before the re-run's recall
    searches, and nothing is assembled at any other run."""
    hub = _Hub(monkeypatch, _Understanding(STATED_PROPOSAL, ASKING))
    await hub.earlier_then_wider()
    written = await hub.people.set_field(
        OWNER_PERSON_ID, ProfileField.ADDRESS, ADDRESS, act=PANEL, score=ALONE
    )
    assert written.kind.value == "written"

    asked = processing(await hub.ask())

    assert asked.rerun is not None, "the premise: the ask re-ran the work"
    work = asked.activation_id
    first, again = hub.blocks.of(work)
    assert first.covers == (ANYONE,)
    assert first.start is not None
    assert again.covers == ()
    assert again.start is None
    assert again.chosen_by == first.chosen_by
    assert first.block is not None
    assert again.block is not None
    assert ADDRESS not in first.block.profile.model_dump_json()
    assert ADDRESS in again.block.profile.model_dump_json()
    assert again.block.lifted() is again.block
    first_pass, second_pass = hub.model.shown(work)
    assert ADDRESS not in first_pass
    assert ADDRESS in second_pass
    assert ADDRESS in hub.planning.calls[-1].exchange.briefing
    # Each read made again before the re-run's recall searches, which search through the
    # re-run's sight.
    reads = [(one.what, one.covers) for one in hub.reads.of(work)]
    rerun_recall = reads.index(("recall", ()))
    for again_read in ("channel window", "episode window", "person block"):
        assert reads.index((again_read, ())) < rerun_recall, again_read
    assert [one for one in reads if one[0] == "person block"] == [
        ("person block", (ANYONE,)),
        ("person block", ()),
    ]


# --- ADR-0455 §5:3, ADR-0457 §7:3: a join reads nothing again ----------------------------------


async def test_adr_0455_5_3_a_join_that_narrows_the_cuts_privacy_reads_nothing_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0455 §5:3 (its first route, ADR-0452 §8's table) and ADR-0457 §7:3's "at a join no
    block is assembled again".

    ``main``: a join read nothing again; the sight held no ``covers`` bound. From PI-b3b, in
    a default chat with providers (starting privacy the owner and the providers), the
    owner's yes to the work's own request is taken in as a joined input at the owner alone,
    which narrows the cut's privacy and the sight's ``covers`` bound made at that join; and
    still the person block is not assembled again, and the channel window, the episode
    window and recall's searches made before the join are not made again."""
    running = _Running()
    reads = _Reads()
    memory = FakeMemoryStore(now=lambda: AT)
    people = FakePersonModelStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    windows = _Windows(memory, reads)
    blocks = _Blocks(reads, store=people, memory=memory)
    identities = owners_identities()
    provider, carrier = await _providers(identities)
    harness = _approvals_harness(
        _Planner(running),
        memory=memory,
        person_blocks=blocks,
        identities=identities,
        windows=windows,
        understanding=understanding_stage(),
        recall=recall_stage(memory),
        cut_mode=CutMode.DECIDE,
    )
    _watch_chat(harness, reads, monkeypatch)
    _watch_recall(harness, reads, monkeypatch)
    joins: list[tuple[str | None, Viewers, Viewers, tuple[Viewers, ...]]] = []
    take_inputs = ActivationState.take_inputs

    def joined(state: ActivationState, *args: Any, **kwargs: Any) -> None:
        take_inputs(state, *args, **kwargs)
        assert state.sight is not None
        joins.append(
            (state.activation_id, state.starting_privacy, state.cut_privacy, covers_of(state.sight))
        )

    monkeypatch.setattr(ActivationState, "take_inputs", joined)
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (request,) = await _until_requests(harness, 1)
        asking = str(request.activation_id)
        await _tap(harness, request)

        async def offered() -> bool:
            state = harness.engine._running_state(asking)
            return state is not None and bool(state.offers)

        await until(offered, what="the yes to be offered to the asking work")
        before = list(reads.of(asking))
        running.gate.set()
        episode_of_asking = await _frozen(harness, asking)
    finally:
        await harness.engine.aclose()

    providers = Viewers.named((OWNER_PERSON_ID, provider, carrier))
    assert running.took, "the premise: the yes was taken in"
    assert len(processing(episode_of_asking).joined) == 1
    assert joins == [(asking, providers, OWNER, (OWNER,))], "the premise: the join narrows"
    assert {one.what for one in before} == {
        "channel window",
        "episode window",
        "person block",
        "recall",
    }
    assert all(one.covers == (providers,) for one in before)
    assert reads.of(asking) == before, "nothing read again from the join"
    assert len(blocks.of(asking)) == 1


# --- ADR-0455 §5:2 and its note on the line; ADR-0457 §7's first bullet ------------------------

#: The line's connection, its starting viewers set to anyone so the ask answers there.
LINE: Final = line_channel(REFERENCE, CHAT)
LINE_PLACE: Final = f"telegram:{LINE.instance_id}"
#: The owner's words on the line.
ASKED_ON_THE_LINE: Final = "What is on today?"
#: An episode of the line that froze between the first read and the re-run's start.
LATE_LINE: Final = "Lunch with the neighbours was settled."
LATE_LINE_POSITION: Final = 800
#: The owner's earlier words on the line, their episode at the owner alone, before the line
#: was set to anyone.
EARLIER_ON_THE_LINE: Final = "The plumber comes on Friday."
EARLIER_LINE_POSITION: Final = 30


@dataclass(frozen=True, slots=True)
class _LineRead:
    """One read of the line's window, and with ``read_at`` the same read unbounded."""

    activation: str | None
    read_at: datetime | None
    covers: tuple[Viewers, ...]
    window: TranscriptWindow
    unbounded: TranscriptWindow | None


async def _card(cards: TelegramCards, plans: FakePlanStore) -> int:
    """A card posted on the line for a request another work asked, written a minute after the
    engine's instant; its position in the line's chat."""
    request = ApprovalRequest(
        id="approval:late",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-ask",
        round="round:1",
        call=RequestedCall(
            tool=REQUEST_APPROVAL,
            values={"call": {"tool": "book", "arguments": {"date": "x"}}, "why": "w"},
        ),
        why="You asked me to book the table.",
        written_at=AT + timedelta(minutes=1),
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
        request="approval:late",
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await plans.write_approval_request(request, effect, match=None)
    await cards.post(request, CardFacts(origin=LINE, read_outside=False), plans=plans.bound(SIGHT))
    (posted,) = await plans.approval_requests(["approval:late"])
    (card,) = posted.cards
    assert card.position is not None
    return card.position


class _Line:
    """The owner's line, set to anyone, its cards wired, and each read of its window watched."""

    def __init__(self) -> None:
        self.memory = FakeMemoryStore(now=lambda: AT)
        self.plans = FakePlanStore(now=lambda: AT)
        self.identities = owners_identities()
        self.fake = FakeTelegramBotClient(chat_id=CHAT, first_message_id=700)
        intake = FakeTelegramIntakeRecord()
        client = YieldingTelegram(self.fake)
        self.cards = TelegramCards(
            client=client,
            intake=intake,
            channel=LINE,
            send_bound=timedelta(seconds=1),
            plans=self.plans,
            memory=self.memory,
            identities=self.identities,
            person=OWNER_PERSON_ID,
            now=lambda: AT,
        )
        self.seams = TelegramLineSeams(
            client=client,
            intake=intake,
            reference=REFERENCE,
            poll_wait=timedelta(seconds=1),
            poll_bound=timedelta(seconds=2),
            send_bound=timedelta(seconds=1),
            start_wait=CASE_START_WAIT,
            cards=self.cards,
        )
        self.settings = FakePlaceSettingsStore()
        self.reads: list[_LineRead] = []

    def harness(
        self,
        model: _Understanding,
        windows: _Windows,
        planning: FakeToolCallingCompleter | None = None,
    ) -> Harness:
        return phases_harness(
            planning,
            memory=self.memory,
            plans=self.plans,
            telegram=self.seams,
            identities=self.identities,
            place_settings=self.settings,
            understanding=understanding_stage(model=model),
            recall=recall_stage(self.memory),
            windows=windows,
            cut_mode=CutMode.DECIDE,
        )

    def watch(self, harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
        """Each read of the window through the line's reader's ``windowed``."""
        reader = harness.engine._telegram_reader
        assert reader is not None
        windowed = reader.windowed

        async def watched(
            taken: TelegramInput, *, sight: Sight, read_at: datetime | None = None
        ) -> TelegramInput:
            read = await windowed(taken, sight=sight, read_at=read_at)
            unbounded = None if read_at is None else (await windowed(taken, sight=sight)).window
            assert read.window is not None
            self.reads.append(
                _LineRead(sight.activation, read_at, covers_of(sight), read.window, unbounded)
            )
            return read

        monkeypatch.setattr(reader, "windowed", watched)

    async def earlier(self) -> None:
        """An earlier episode of the line, frozen an hour before, at the owner alone."""
        sent = AT - timedelta(hours=1)
        record = episode(
            "earlier-line", at=sent, channel=LINE, text=EARLIER_ON_THE_LINE, placement=OWNER_ONLY
        )
        made = record.processing_record
        assert made is not None
        message = RecordedInputMessage(
            text=EARLIER_ON_THE_LINE,
            sent_at=sent,
            position=EARLIER_LINE_POSITION,
            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
        )
        trigger = made.trigger.model_copy(update={"messages": (message,)})
        await self.memory.add(
            with_its_parts(
                record.model_copy(
                    update={"processing_record": made.model_copy(update={"trigger": trigger})}
                )
            )
        )

    async def asked_elsewhere(self) -> None:
        """The frozen episode of the work that asks the late card's request, ``act-ask``, in
        the owner's chat: a card is shown, and linked, only where the work's sight returns its
        asking episode (ADR-0420 §6:12; second read BLK-1)."""
        await self.memory.add(
            episode("act-ask", at=AT - timedelta(hours=2), text="Book a table for Friday.")
        )

    async def late(self) -> int:
        """An episode of the line frozen, and a card posted, after the first read's moment;
        the card's position."""
        late = _line_episode(
            "late-line",
            (
                RecordedInputMessage(
                    text=LATE_LINE,
                    sent_at=AT + timedelta(minutes=1),
                    position=LATE_LINE_POSITION,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
            channel=LINE,
        )
        ended = processing(late).ended_at
        assert ended is not None
        assert ended > AT, "the premise: it froze after the first read's moment"
        await self.memory.add(late)
        return await _card(self.cards, self.plans)


async def test_row_x6_on_the_line_an_episode_and_a_card_arriving_are_in_neither_second_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Row X6 for the line, ADR-0455 §5:2 and its note, ADR-0457 §7's first bullet.

    ``main``: the line's window was read once, whole. From PI-b3b, once understanding's ask
    answers in the owner's line chat set to anyone, the line's reader reads the window again
    at the re-run's start through the re-run's sight (no ``covers`` bound), handed the first
    read's moment, so an episode of the line that froze, and a card whose request was
    written, after that moment are in neither its second read nor the episode window chosen
    again, though the same sight, unbounded, returns each.

    The owner's earlier words on the line, their episode at the owner alone, are left out of
    the first read by its ``covers`` bound and shown by the second. Row X6 (pre-review A-B1,
    second read MIN-3): planning is shown the second read too, its place window made from it
    (``PhaseWorking.window_read_again``), as understanding is; without it planning's place
    stays the first read's."""
    line = _Line()
    await line.earlier()
    await line.asked_elsewhere()
    await line.settings.set_starting_viewers(LINE_PLACE, ANYONE)
    positions: list[int] = []

    async def arrive() -> None:
        positions.append(await line.late())

    windows = _Windows(line.memory, _Reads())
    model = _Understanding(ASKING, meanwhile={0: arrive})
    planning = replying()
    harness = line.harness(model, windows, planning)
    line.watch(harness, monkeypatch)
    line.fake.hold(text(1, ASKED_ON_THE_LINE, message_id=40))
    await harness.engine.start()
    try:

        async def asked() -> bool:
            return any(_input(one) == ASKED_ON_THE_LINE for one in await frozen(harness))

        await until(asked, what="the line's work to settle")
        (episode_of_work,) = [
            one for one in await frozen(harness) if _input(one) == ASKED_ON_THE_LINE
        ]
    finally:
        await harness.engine.aclose()

    work = processing(episode_of_work)
    assert work.rerun is not None, "the premise: the ask re-ran the work"
    (card_position,) = positions
    first, again = [one for one in line.reads if one.activation == work.activation_id]
    assert (first.read_at, first.covers) == (None, (ANYONE,))
    assert (again.read_at, again.covers) == (AT, ())
    assert again.unbounded is not None
    shown_unbounded = {one.position for one in again.unbounded.messages}
    shown_again = {one.position for one in again.window.messages}
    for position in (LATE_LINE_POSITION, card_position):
        assert position in shown_unbounded, position
        assert position not in shown_again, position
    _, chosen_again = windows.of(work.activation_id)
    assert chosen_again.again
    assert chosen_again.unbounded is not None
    assert _address("late-line") in chosen_again.unbounded
    assert _address("late-line") not in chosen_again.ids
    assert EARLIER_LINE_POSITION not in {one.position for one in first.window.messages}
    assert EARLIER_LINE_POSITION in shown_again
    first_pass, second_pass = model.shown(work.activation_id)
    late_words = (LATE_LINE, dict(line.fake.messages)[card_position])
    for words in late_words:
        assert words not in second_pass, words
    # Understanding is shown the line's window as what the system remembers of the origin.
    assert EARLIER_ON_THE_LINE not in _section(first_pass, LINE_WINDOW)
    assert EARLIER_ON_THE_LINE in _section(second_pass, LINE_WINDOW)
    _planned_from_the_second_read(planning, late_words)


def _planned_from_the_second_read(
    planning: FakeToolCallingCompleter, late_words: Sequence[str]
) -> None:
    """Row X6 (pre-review A-B1): planning's place window is made from the line's second read,
    so the situation names the owner's earlier stimulus on the line, which only the second
    read holds; made from the first, it says the system holds none. Nothing that arrived
    after the first read's moment is remembered."""
    planned = [call.exchange.briefing for call in planning.calls]
    assert planned, "the premise: the line's work planned"
    for briefing in planned:
        situation = _section(briefing, "## The situation")
        assert "the system holds none earlier than this one" not in situation
        assert "The owner's last stimulus: Thu 23 Jul 2026, 8:00 am, on Telegram." in situation
        remembered = _section(briefing, LINE_WINDOW)
        assert EARLIER_ON_THE_LINE in remembered
        for words in late_words:
            assert words not in remembered, words


# --- rows X4 and X13: the cut's link reads -----------------------------------------------------


def _linking(*, asks: bool) -> str:
    """Understanding's first run naming the one candidate story, asking to look narrower too."""
    reply: dict[str, Any] = json.loads(STATED_PROPOSAL) | {"belongs_to": ["S1"]}
    if asks:
        reply["look_narrower"] = True
    return json.dumps(reply)


@pytest.mark.parametrize(
    ("place", "asks", "returned"),
    [
        pytest.param("providers", True, ("a-plain",), id="x4-a-default-chat-with-providers"),
        pytest.param("anyone", False, ("a-plain",), id="x4-a-chat-at-anyone-not-asking"),
        pytest.param("anyone", True, ("a-plain", "a-secret"), id="x13-the-ask-answers"),
    ],
)
async def test_rows_x4_x13_the_cuts_link_reads_through_the_sight_as_the_ask_leaves_it(
    monkeypatch: pytest.MonkeyPatch, place: str, *, asks: bool, returned: tuple[str, ...]
) -> None:
    """Rows X4 and X13, ADR-0455 §4:1, ADR-0398 §4:4.

    A story at anyone is linked by understanding's first run; its member episodes are one at
    anyone and one at the owner alone. ``main``: the cut read each member's episode through a
    sight with no ``covers`` bound, so both voices counted. From PI-b3b: X4, where the ask
    does not answer (a default chat with providers, where an ask is read and answers nothing,
    or a chat at anyone not asking), the cut's link reads keep the bound, so the member at
    the owner alone is not given back and adds no voice; X13, where the ask answers, the
    sight is made again without the bound before the cut is taken, so both are given back,
    as on ``main``. (Row X14's voices' re-run is not driven: both episodes hold the owner's
    voice alone, so the cut's say is the same either way.)"""
    memory = FakeMemoryStore(now=lambda: AT)
    await memory.add(episode("a-plain", at=AT - timedelta(days=1), placement=Placement()))
    await memory.add(episode("a-secret", at=AT - timedelta(days=1), placement=OWNERS_SCORE))
    stories = FakeStoryStore(now=lambda: AT, new_id=lambda: "trip")
    created = await stories.create(
        [activation("a-plain"), activation("a-secret")],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), Placement()),
    )
    trip = created.story_id
    assert trip is not None
    identities = owners_identities()
    settings = FakePlaceSettingsStore()
    model = _Understanding(_linking(asks=asks))
    harness = phases_harness(
        memory=memory,
        stories=stories,
        identities=identities,
        place_settings=settings,
        understanding=understanding_stage(model=model),
        recall=recall_stage(memory),
        story_candidates=StoryCandidates(
            stores=bound_stores(memory, stories), limit=5, lines=3, notes=2, episodes=2
        ),
        story_links=StoryLinksStage(stores=bound_stores(memory, stories)),
        cut_mode=CutMode.DECIDE,
    )
    given_back: list[tuple[tuple[Viewers, ...], tuple[str, ...]]] = []
    scores = cut_module._episode_scores

    async def watched(memory: MemoryStore, activations: Sequence[str]) -> Mapping[str, Recorded]:
        found = await scores(memory, activations)
        given_back.append((covers_of(memory._sight), tuple(sorted(found))))  # type: ignore[attr-defined]
        return found

    monkeypatch.setattr(cut_module, "_episode_scores", watched)
    bound = ANYONE
    if place == "providers":
        provider, carrier = await _providers(identities)
        bound = Viewers.named((OWNER_PERSON_ID, provider, carrier))
    conversation = await open_conversation(harness)
    if place == "anyone":
        await settings.set_starting_viewers(f"conversation:{conversation}", ANYONE)

    _, linked = await chat_turn(harness, ASKED, conversation=conversation)

    record = processing(linked)
    assert record.understanding[0].story_links == (story(trip),), "the premise: linked"
    answers = place == "anyone" and asks
    assert (record.rerun is not None) is answers
    ((covers, found),) = given_back
    assert covers == (() if answers else (bound,))
    assert found == returned


# --- rows X3 and X5: a default-chat work with providers, at a stage ----------------------------

#: A default chat's starting privacy with providers: the owner and the group's members.
PROVIDERS_CHAT: Final = Viewers.named((OWNER_PERSON_ID, "entity:a-provider", "entity:the-carrier"))


@pytest.mark.parametrize(
    ("starting", "taken_in"),
    [
        pytest.param(PROVIDERS_CHAT, ("a-plain",), id="x3-a-default-chat-with-providers"),
        pytest.param(OWNERS_DEFAULT_CHAT, ("a-plain", "a-secret"), id="the-owners-own-chat"),
    ],
)
async def test_row_x3_a_tidy_up_asked_with_providers_leaves_out_what_is_the_owners_alone(
    starting: Viewers, taken_in: tuple[str, ...]
) -> None:
    """Row X3, ADR-0442 §8:1, ADR-0455 §7:1; driven at the tidy-up's run, by the sight
    planning's tidy-up call hands it (``Sight.of_tidy_up`` of the asking work's).

    ``main``: a tidy-up asked in a default chat with providers read the story's notes and
    episodes at the owner alone into the summary. From PI-b3b the asking work's sight carries
    the ``covers`` bound from its starting privacy, so an episode and a note at the owner alone
    are left out: neither shown nor taken in; in the owner's own chat they are read as on
    ``main``."""
    memory = FakeMemoryStore(now=lambda: AT)
    await memory.add(episode("a-plain", text="Camping at Riverside.", placement=Placement()))
    await memory.add(episode("a-secret", text="A dentist on Tuesday.", placement=OWNERS_SCORE))
    stories = FakeStoryStore(now=lambda: AT, new_id=lambda: "trip")
    created = await stories.create(
        [activation("a-plain"), activation("a-secret")],
        actor=StoryActor.UNDERSTANDING,
        score=placed_home_stamps(RecordHome.owners(), Placement()),
    )
    trip = created.story_id
    assert trip is not None
    notes = {}
    for words, placement in (("Mid-October.", Placement()), ("Bring the pills.", OWNERS_SCORE)):
        written = await stories.append_note(
            trip,
            words,
            author=StoryNoteAuthor.PLANNING,
            written_during="a-plain",
            outside=False,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, placement),
        )
        assert written.note is not None
        notes[words] = written.note.note_id
    model = FakeModelProvider(json.dumps({"lines": ["A camping trip."], "flags": []}))
    tidy_up = StoryTidyUp(
        model=structured(model),
        stores=BoundStores(memory=memory, stories=stories),
        excerpt_chars=2000,
        other_stories=5,
        decisions=5,
        budget=timedelta(seconds=10),
        threshold=0.0,
        prompt=default_prompt(STORY_TIDY_UP_PROMPT),
    )

    with work_of(OWNER_SENDER, starting_privacy=starting) as state:
        assert state.sight is not None
        assert covers_of(state.sight) == (starting,)
        outcome = await tidy_up.run(
            trip, sight=Sight.of_tidy_up(state.sight), tends=RecordHome.owners()
        )

    assert outcome.result is TidyUpResult.WRITTEN
    assert outcome.version is not None
    assert outcome.version.took_in_episodes == taken_in
    wide = starting == PROVIDERS_CHAT
    assert outcome.version.took_in_notes == (
        (notes["Mid-October."],) if wide else tuple(notes.values())
    )
    shown = str(model.calls[0].messages[1].content)
    assert "Camping at Riverside." in shown
    assert "Mid-October." in shown
    for owners_alone in ("A dentist on Tuesday.", "Bring the pills."):
        assert (owners_alone in shown) is not wide, owners_alone


@pytest.mark.parametrize(
    ("starting", "answer"),
    [
        pytest.param(
            PROVIDERS_CHAT, ActivationStop.NO_SUCH_ACTIVATION, id="x5-a-default-chat-with-providers"
        ),
        pytest.param(OWNERS_DEFAULT_CHAT, ActivationStop.ALREADY_ENDED, id="the-owners-own-chat"),
    ],
)
async def test_row_x5_a_stop_of_an_ended_work_its_bound_leaves_out_is_as_never_written(
    starting: Viewers, answer: ActivationStop
) -> None:
    """Row X5, ADR-0455 §7:1; driven at the engine's stop call, inside the stopping work.

    ``main``: a default-chat work with providers stopping an ended work whose episode is at
    the owner alone was answered ``already_ended``. From PI-b3b the stopping work's sight
    carries the ``covers`` bound from its starting privacy, which that episode does not
    cover, so it is answered ``no_such_activation``, as for an activation never written; in
    the owner's own chat as on ``main``. Nothing is written either way."""
    harness = phases_harness(
        memory=FakeMemoryStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD),
        plans=FakePlanStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD),
    )
    ended = "5d0c6a37-3c1e-4b8e-9e43-6f7a1c2b9d10"
    await harness.memory.add(episode(ended, placement=OWNERS_SCORE))

    with work_of(OWNER_SENDER, starting_privacy=starting) as state:
        assert state.sight is not None
        assert covers_of(state.sight) == (starting,)
        stopped = await harness.engine._matters.stop(ended)

    assert stopped is answer
    assert (await harness.plans.export()).stopped_activations == ()


@pytest.mark.parametrize(
    ("part", "asks", "privacy"),
    [
        pytest.param(True, True, OWNER, id="shown-after-the-ask"),
        pytest.param(True, False, ANYONE, id="not-shown-without-the-ask"),
        pytest.param(False, True, ANYONE, id="no-part"),
    ],
)
async def test_adr_0454_3_3_each_run_scores_the_profile_it_is_shown(
    monkeypatch: pytest.MonkeyPatch, *, part: bool, asks: bool, privacy: Viewers
) -> None:
    """ADR-0454 §3:3 with §3:4, ADR-0438 §2:2, §2:3.

    ``main``: the block was assembled once and the start test's verdict held on it, so a
    run before the ask scored the profile with the part cleared and one after it the profile
    whole. From PI-b3b, in a chat at anyone, the first assembly is never given the address at
    the owner alone (the ``covers`` bound), so a work that does not ask is neither shown it
    nor narrowed by it; where the ask answers, the block read once more shows it, and the
    work's score holds it: its present privacy narrows to the owner alone."""
    hub = _Hub(monkeypatch, _Understanding(*((ASKING,) if asks else ())))
    if part:
        await hub.people.set_field(
            OWNER_PERSON_ID, ProfileField.ADDRESS, ADDRESS, act=PANEL, score=ALONE
        )
    hub.conversation = await open_conversation(hub.harness)
    await hub.settings.set_starting_viewers(f"conversation:{hub.conversation}", ANYONE)

    asked = await hub.ask()

    assert (processing(asked).rerun is not None) is asks
    assert (ADDRESS in hub.model.shown(processing(asked).activation_id)[-1]) is (part and asks)
    state = hub.model.states[processing(asked).activation_id]
    assert state.present_privacy == privacy
