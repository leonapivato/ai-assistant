"""A yes typed in a conversation approves nothing, end to end (ADR-0361 §4:10, §8:5, §11).

The phases as the composition root wires them, driven through the engine across
several activations, for #3058's scenarios as ADR-0361 leaves them. Each case scripts
planning's rounds and understanding's reading, because the model's own judgment is QA's
to test live; what these cases pin is what the code owns: who carries the user's
authority, and that no input approves anything, whatever it says. The conversational
question path is retired (ADR-0361 §11): understanding is shown no question mark and
records no answer pointer, no message carries exact lines, no round records an asked
call, and no tool runs an approved action of a question's. A yes is a tap on a card
alone (§4); these phases wire no Approvals channel, so every call that needs the user
goes back to planning as one that cannot be asked about here.
"""

from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import says, shown_text
from identity_support import admitted
from phases_support import chat_turn, frozen, processing, until, written
from remember_support import RememberRunner
from story_support import CONVERSATION
from structured_support import structured
from tables_support import open_tables
from telegram_support import CASE_START_WAIT, CHAT, REFERENCE, YieldingTelegram, text
from test_engine import AT, Harness
from test_planning import _recorded_trigger
from understanding_support import TextAsStructured, bound_stores, recall_stage, windows_stage

from ai_assistant.core.errors import ClassifiedToolError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    SOLE_KIND,
    AskedCall,
    CapabilityEffect,
    CapabilityResult,
    ChannelIdentity,
    ChannelInput,
    ClaimedAuthor,
    CostBasis,
    DataTier,
    Idempotency,
    MessageAuthor,
    PermissionOutcome,
    PermissionRuling,
    ProposedCall,
    RecordHome,
    Reversibility,
    RiskLevel,
    RoundResponse,
    StoryActor,
    StoryMember,
    StoryMemberKind,
    SupportHolder,
    Sureness,
    TelegramForwardKind,
    TelegramForwardOrigin,
    TelegramQuotedMessage,
    TelegramUpdate,
    TextChannelPayload,
    ToolCost,
    ToolDefinition,
    ToolFailure,
    ToolFailureKind,
    TranscriptMessage,
    converted_score,
)
from ai_assistant.orchestration.acting import ActingStage, OwnRecordsByCapability
from ai_assistant.orchestration.activation_state import active_state
from ai_assistant.orchestration.approvals import RUN_APPROVED_LABEL, RUN_APPROVED_TOOL
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.chat import ChatWriter
from ai_assistant.orchestration.digesting import DIGESTING_PROMPT
from ai_assistant.orchestration.payloads import DEFAULT_MAX_PAYLOAD_BYTES
from ai_assistant.orchestration.phase_path import (
    Delivery,
    Fitted,
    PhasePath,
    PhaseTools,
    PhaseWorking,
    PlaceTarget,
    place_window,
)
from ai_assistant.orchestration.planning import PLANNING_PROMPT, PlaceAuthor
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.orchestration.story_links import StoryCandidates, StoryLinksStage
from ai_assistant.orchestration.telegram import TelegramLineSeams, line_channel
from ai_assistant.orchestration.understanding import (
    UNDERSTANDING_PROMPT,
    LineMessage,
    TranscriptWindow,
    UnderstandingStage,
)
from ai_assistant.orchestration.work_facts import NO_LINK, ReadSender
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePlanStore,
    FakeStoryStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
    FakeToolCallingCompleter,
    FakeToolImplementation,
    FakeWebSearcher,
    default_prompt,
)
from ai_assistant.testing.parties import OWNER_READ, OWNERS_WORDS
from ai_assistant.testing.scores import placed_home_stamps

#: Understanding's shipped template, as the composition root hands it the stage.
_UNDERSTANDING = default_prompt(UNDERSTANDING_PROMPT)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from ai_assistant.core.protocols import PermissionTableStore
    from ai_assistant.core.types import (
        ActionRequest,
        EpisodicMemory,
        FrozenJson,
        Message,
        OfferedTool,
        PermissionDecision,
        PlanningExchange,
    )
    from ai_assistant.orchestration.person_block import PersonBlocks


def _tool(name: str, properties: Mapping[str, FrozenJson]) -> ToolDefinition:
    """A call in the world: not safe to repeat, its outcome can be unknown, high risk."""
    return ToolDefinition(
        id=name,
        capability=name,
        description=f"{name} for the user.",
        risk_level=RiskLevel.HIGH,
        reversibility=Reversibility.RECOVERABLE,
        side_effecting=True,
        reads=(DataTier.PERSONAL,),
        writes=(DataTier.PERSONAL,),
        discloses=(),
        cost=ToolCost(basis=CostBasis.FREE),
        # Its one kind (ADR-0423 §3:4): a declaration naming none has no table.
        kinds=(SOLE_KIND,),
        idempotency=Idempotency.NONE,
        effect=CapabilityEffect.WORLD,
        leaves_hub=True,
        result=CapabilityResult.NO_OUTSIDE_TEXT,
        outcome_can_be_unknown=True,
        safe_to_repeat=False,
        parameters_schema={
            "type": "object",
            "properties": dict(properties),
            "required": list(properties),
            "additionalProperties": False,
        },
    )


#: A booking: the policy confirms it, so it needs the user's yes.
_BOOK: Final = _tool("book", {"date": {"type": "string"}})
#: An email: the policy confirms it, and its body must show whole (§8:9).
_EMAIL: Final = _tool("send_email", {"to": {"type": "string"}, "body": {"type": "string"}})
#: A call the user's settings do not allow: the policy denies it.
_WIPE: Final = _tool("wipe_calendar", {"month": {"type": "string"}})

_TOOLS: Final = (_BOOK, _EMAIL, _WIPE)
_CAPABILITIES: Final = ("search_web", "remember_fact", "book", "send_email", "wipe_calendar")

#: What a digest of the search's result answers.
_DIGESTED: Final = json.dumps({"evidence": [{"text": "It opens at nine.", "source": "D1"}]})

#: The question's text, which understanding's reading finds the question by.
_ASKING: Final = "Shall I book a table for Friday?"


class _Policy:
    """The test hub's policy: a call in the world needs you, and a wipe is denied.

    It resolves the confirm a yes answers on route (a) (ADR-0321 §4:7), resting the
    allow on that confirm as the trail requires.
    """

    def __init__(self) -> None:
        self.resolved: list[PermissionDecision] = []

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        capability = str(request.tool.capability)
        if capability == _WIPE.capability:
            return PermissionRuling(outcome=PermissionOutcome.DENY, reason="test: not allowed")
        if request.tool.effect is CapabilityEffect.WORLD and capability != "search_web":
            return PermissionRuling(outcome=PermissionOutcome.CONFIRM, reason="test: the world")
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="test: allowed")

    async def resolve(self, confirmed: PermissionDecision, *, approved: bool) -> PermissionRuling:
        self.resolved.append(confirmed)
        if not approved:
            return PermissionRuling(outcome=PermissionOutcome.DENY, reason="test: declined")
        return PermissionRuling(
            outcome=PermissionOutcome.ALLOW, reason="test: your yes", authorised_by=confirmed.id
        )


# --- the scripts --------------------------------------------------------------------------

type _Respond = Callable[[PlanningExchange, Sequence[OfferedTool]], RoundResponse]


@dataclass(frozen=True)
class _Hooked:
    """A round whose response is given once ``hook`` has run, inside the activation."""

    hook: Callable[[], Awaitable[None]]
    response: RoundResponse


class _Planner(FakeToolCallingCompleter):
    """Planning's rounds, scripted in order across every activation of a case.

    A round's message is a ``text`` call (a round's own text is its notes alone, ADR-0356
    §7:3), whose round brings another (ADR-0315 §2:1). The round after one whose calls
    are all messages proposes nothing and so ends the work, as a round that only wrote
    once did: it takes no step of the script and is not counted among :attr:`calls`, so
    a case counts the rounds it scripts.
    """

    def __init__(self) -> None:
        super().__init__()
        self._steps: deque[RoundResponse | _Hooked] = deque()

    def then(self, *steps: RoundResponse | _Hooked) -> None:
        self._steps.extend(steps)

    async def respond(
        self,
        exchange: PlanningExchange,
        tools: Sequence[OfferedTool],
        *,
        model: str | None = None,
    ) -> RoundResponse:
        latest = exchange.steps[-1].response.calls if exchange.steps else ()
        if latest and all(one.name == "send_text" for one in latest):
            return RoundResponse()
        assert self._steps, "planning ran a round the case did not script"
        step = self._steps.popleft()
        if isinstance(step, _Hooked):
            await step.hook()
            step = step.response
        self._response = step
        return await super().respond(exchange, tools, model=model)

    def shown(self, index: int) -> str:
        """What round ``index``, counted across the case, was shown: its briefing and
        every report after an earlier round of its work (ADR-0356 §5)."""
        return shown_text(self.calls[index])

    def offered(self, index: int) -> set[str]:
        """The tools round ``index`` was offered, by name."""
        return {one.name for one in self.calls[index].tools}


def _proposal(**fields: object) -> str:
    return json.dumps({"understanding": "The user answers."} | fields)


class _Reader:
    """Understanding's readings, one per activation, in order.

    A reading approves nothing, or is a yes: a reply in the shape a build before
    ADR-0353 read, whose ``answers`` points at the first question it was shown. No call
    renders a ``Q`` label any more, so the pointer names nothing the call rendered, and
    the reply's shape names no ``answers``, so such a reply does not parse and costs the
    one repair, whose reading approves nothing (ADR-0354 §8:3).
    """

    def __init__(self) -> None:
        self._readings: deque[bool] = deque()
        self.model = FakeModelProvider(reply=self._reply)

    def nothing(self) -> None:
        self._readings.append(False)

    def yes(self) -> None:
        self._readings.append(True)

    def _reply(self, messages: Sequence[Message]) -> str:
        del messages
        if self._readings and self._readings.popleft():
            return _proposal(answers=[{"question": "Q1", "parts": [1]}])
        return _proposal()


class _World:
    """What each call in the world did, by capability.

    A capability named in :attr:`unknown` fails its next call with its outcome
    unknown, once, as a call that may have committed does.
    """

    def __init__(self) -> None:
        self.ran: list[tuple[str, dict[str, FrozenJson]]] = []
        self.unknown: set[str] = set()

    def handler(self, capability: str) -> FakeToolImplementation:
        async def run(
            parameters: Mapping[str, FrozenJson], *, idempotency_key: str | None
        ) -> FrozenJson:
            del idempotency_key
            self.ran.append((capability, dict(parameters)))
            if capability in self.unknown:
                self.unknown.discard(capability)
                raise ClassifiedToolError(
                    ToolFailure(kind=ToolFailureKind.UNAVAILABLE, message="test: no answer"),
                    effect_may_have_committed=True,
                )
            return None

        return run

    def of(self, capability: str) -> list[dict[str, FrozenJson]]:
        return [values for name, values in self.ran if name == capability]


# --- the hub ------------------------------------------------------------------------------


class _Hub:
    """An engine with the phases wired as the composition root wires them, over fakes.

    The authorizer reads the yes's facts from the one plan store acting claims in, the
    built ``MemoryPolicy`` rules both at authorizing and at the write, and the remember
    runner reads the memory store for what a write-time conflict would replace.
    """

    def __init__(  # noqa: PLR0913 — one keyword per seam a case varies
        self,
        *,
        recall: bool = False,
        aged_out: bool = False,
        plans: FakePlanStore | None = None,
        stories_shown: bool = False,
        telegram: TelegramLineSeams | None = None,
        person: Callable[[FakeMemoryStore], PersonBlocks] | None = None,
        tables: PermissionTableStore | None = None,
    ) -> None:
        self.planner = _Planner()
        # ADR-0418 §10:2: the kinds' tables the check reads, where a case wires them.
        self.tables = tables
        self.reader = _Reader()
        self.world = _World()
        self.policy = _Policy()
        self.searcher = FakeWebSearcher(results=("The museum opens at nine every day.",))
        self.stories = FakeStoryStore(now=lambda: AT)
        self.memory = FakeMemoryStore(now=lambda: AT)
        self.harness = Harness(
            memory=self.memory,
            plans=plans,
            understanding=UnderstandingStage(
                model=TextAsStructured(self.reader.model), excerpt_chars=2000, prompt=_UNDERSTANDING
            ),
            recall=recall_stage(self.memory) if recall else None,
            # A question asked long enough ago has left the episode window, and is
            # found through recall alone.
            windows=(windows_stage(FakeMemoryStore(now=lambda: AT)) if aged_out else None),
            phases=self.phases,
            # Understanding is shown the candidate stories' short views (ADR-0300 §6).
            story_candidates=StoryCandidates(
                stores=bound_stores(self.memory, self.stories),
                limit=5,
                lines=3,
                notes=2,
                episodes=2,
            )
            if stories_shown
            else None,
            story_links=StoryLinksStage(stores=bound_stores(self.memory, self.stories))
            if stories_shown
            else None,
            telegram=telegram,
            # ADR-0338 §7:1, §8:4: the person block's assembly over the hub's memory
            # store, where a case wires a person-model store.
            person_blocks=None if person is None else person(self.memory),
        )
        for tool in _TOOLS:
            self.harness.invoker.register(tool, self.world.handler(str(tool.capability)))

    def phases(self, harness: Harness, *, writer: ChatWriter | None = None) -> PhasePath:
        tools = PhaseTools(
            registry=harness.invoker,
            invoker=harness.invoker,
            own_records=(REMEMBER_CANDIDATE,),
            searcher=self.searcher,
            search_query="query",
        )
        # ADR-0383 §9:1: the one holder, as the composition root builds it.
        holder = bound_stores(harness.memory, self.stories, plans=harness.plans)
        return PhasePath(
            planning_prompt=default_prompt(PLANNING_PROMPT),
            completer=self.planner,
            provider=structured(FakeModelProvider(reply=_DIGESTED)),
            authorizing=AuthorizingStage(
                registry=tools,
                policy=self.policy,
                trail=harness.trail,
                stores=holder,
                # Tables open to anyone where a case wires none (``tables_support``): from
                # lane Q2c a stage with none leaves every call not done.
                tables=self.tables if self.tables is not None else open_tables(registry=tools),
                now=lambda: AT,
            ),
            acting=ActingStage(
                stores=holder,
                invoker=tools,
                own_records=OwnRecordsByCapability({"remember_fact": RememberRunner()}),
                timeout=timedelta(seconds=5),
                now=lambda: AT,
            ),
            tools=tools,
            stores=holder,
            writer=writer
            or ChatWriter(
                conversations=harness.conversation_store,
                stores=bound_stores(harness.memory, conversations=harness.conversation_store),
                max_payload_bytes=DEFAULT_MAX_PAYLOAD_BYTES,
            ),
            capabilities=_CAPABILITIES,
            round_limit=4,
            round_wait=timedelta(seconds=5),
            excerpt_chars=2000,
            part_chars=4000,
            recall_cap=6,
            recall_digest_wait=timedelta(seconds=5),
            now=lambda: AT,
            digesting_prompt=default_prompt(DIGESTING_PROMPT),
            tables=self.tables,
        )

    async def turn(
        self, text: str, *, conversation: str | None = None, message_id: str = "m-1"
    ) -> tuple[str, EpisodicMemory]:
        """One message from the user, and the episode its activation froze."""
        return await chat_turn(self.harness, text, conversation=conversation, message_id=message_id)

    async def line_turn(
        self, fake: FakeTelegramBotClient, update: TelegramUpdate
    ) -> EpisodicMemory:
        """One update the line takes in, and the episode its activation froze."""
        before = {one.id for one in await frozen(self.harness)}
        fake.hold(update)
        found: list[EpisodicMemory] = []

        async def done() -> bool:
            found[:] = [one for one in await frozen(self.harness) if one.id not in before]
            return bool(found) and fake.held == ()

        await until(done, what="the line's activation to settle")
        (episode,) = found
        return episode

    async def said(self, conversation: str) -> list[TranscriptMessage]:
        """The assistant's messages in ``conversation``, oldest first."""
        return [
            one
            for one in await written(self.harness, conversation)
            if one.author is MessageAuthor.ASSISTANT
        ]

    async def linked(self, *activations: str) -> None:
        """One story holding these activations and the one running now (ADR-0321 §4:11)."""
        state = active_state()
        assert state is not None
        assert state.activation_id is not None
        await self.stories.create(
            [
                StoryMember(kind=StoryMemberKind.ACTIVATION, id=one)
                for one in (*activations, state.activation_id)
            ],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )


def _call(call_id: str, name: str, **arguments: object) -> ProposedCall:
    return ProposedCall(call_id=call_id, name=name, arguments=arguments)  # type: ignore[arg-type]  # JSON values


def _book(date: str = "Friday", **marks: object) -> RoundResponse:
    """A round proposing the booking, writing nothing."""
    return RoundResponse(calls=(_call("c1", "book", date=date, **marks),))


def _ask(text: str = _ASKING) -> RoundResponse:
    """A round whose message asks in prose alone: its ``text`` call names no asked call."""
    return says(text, call_id="ask")


def _run_approved(label: str = "A1") -> RoundResponse:
    """A round running the ticket ``label`` names, by its label alone (ADR-0361 §5:2)."""
    return RoundResponse(calls=(_call("c1", RUN_APPROVED_TOOL, **{RUN_APPROVED_LABEL: label}),))


_DONE: Final = says("Done.", call_id="done")
#: ADR-0364 §6:3: why a call needing approval is refused where nothing can ask for it.
_CANNOT_ASK: Final = "it needs approval, and nothing here can ask for it, so it will not run"


async def _asked(hub: _Hub) -> tuple[str, EpisodicMemory]:
    """The booking asked about in a conversation of its own: round 1 needs you, round 2 asks.

    Round 2 asks in prose alone, so the question is its text and no call is recorded as
    asked (ADR-0356 §7:5).
    """
    hub.reader.nothing()
    hub.planner.then(_book(), _ask())
    return await hub.turn("Book a table for Friday.")


def _asked_calls(episode: EpisodicMemory) -> list[tuple[AskedCall, ...]]:
    """What each of the episode's rounds recorded its message asking about."""
    return [one.asked for one in processing(episode).rounds]


# --- a booking (§8:1) ---------------------------------------------------------------------


async def test_a_booking_is_asked_and_a_yes_runs_nothing() -> None:
    """ADR-0361 §4:10, §8:5: the question is prose and records no asked call; a yes to it
    records no pointer, so planning is shown no ticket, and the booking proposed again
    goes back as needing the user."""
    hub = _Hub()
    conversation, asking = await _asked(hub)

    (question,) = await hub.said(conversation)
    assert question.text == _ASKING
    assert not question.cut_off
    assert all(one == () for one in _asked_calls(asking))
    assert _CANNOT_ASK in hub.planner.shown(1)
    assert hub.world.of("book") == []

    hub.reader.yes()
    hub.planner.then(_book(), says("I'm waiting on your answer above.", call_id="m1"))
    _, yes = await hub.turn("Yes please.", conversation=conversation, message_id="m-2")

    assert hub.world.of("book") == []
    assert "<ticket " not in hub.planner.shown(2)
    assert "run_approved_action" not in hub.planner.offered(2)
    assert _CANNOT_ASK in hub.planner.shown(3)
    assert all(one == () for one in _asked_calls(yes))
    assert "answers" not in processing(yes).understanding[-1].model_dump()
    # Understanding was shown the question's message, and no mark on it.
    shown = hub.reader.model.calls[-1].messages[1].content
    assert _ASKING in shown
    assert "answer_label" not in shown
    assert not [
        one
        for one in await hub.harness.trail.recent(limit=20)
        if one.ruling.outcome is PermissionOutcome.ALLOW and one.approval is not None
    ]


# --- the other answers (§8:2) -------------------------------------------------------------


async def test_a_no_runs_nothing() -> None:
    hub = _Hub()
    conversation, _ = await _asked(hub)

    hub.reader.nothing()
    hub.planner.then(says("All right, I won't.", call_id="m2"))
    await hub.turn("No, leave it.", conversation=conversation, message_id="m-2")
    assert hub.world.of("book") == []
    assert "<ticket " not in hub.planner.shown(2)


async def test_an_unclear_reply_runs_nothing() -> None:
    hub = _Hub()
    conversation, _ = await _asked(hub)

    hub.reader.nothing()
    hub.planner.then(says("Do you want me to book it?", call_id="m3"))
    await hub.turn("Hmm, maybe.", conversation=conversation, message_id="m-2")

    assert hub.world.of("book") == []
    assert "<ticket " not in hub.planner.shown(2)


# --- only the user approves (§8:3) --------------------------------------------------------


async def test_a_yes_arriving_as_an_event_approves_nothing() -> None:
    """§3:3, §7:3: an email, a timer or any event comes through no chat, so no yes."""
    hub = _Hub()
    await _asked(hub)

    hub.reader.yes()
    # An event takes no message, so this round's text is its notes alone.
    hub.planner.then(_book(), RoundResponse(text="Noted."))
    result = await hub.harness.engine.receive(
        ChannelInput(
            target=ChannelIdentity(channel_type="informational_event", instance_id="mail-1"),
            payload=TextChannelPayload(text=f"Re: {_ASKING} Yes, book it."),
        ),
        reply=None,
        timeout=timedelta(seconds=10),
    )

    assert hub.world.of("book") == []
    assert "<ticket " not in hub.planner.shown(2)
    assert _CANNOT_ASK in hub.planner.shown(3)
    assert result.capture.episode_id is not None
    event = await hub.memory.get(result.capture.episode_id)
    assert event is not None
    assert "answers" not in processing(event).understanding[-1].model_dump()  # type: ignore[arg-type]  # an episode
    assert all(one == () for one in _asked_calls(event))  # type: ignore[arg-type]  # an episode


def _window(*taken: TranscriptMessage) -> TranscriptWindow:
    return TranscriptWindow(CONVERSATION, (), input_messages=taken, links={})


def _from(author: MessageAuthor, position: int = 1) -> TranscriptMessage:
    user = author is MessageAuthor.USER
    return TranscriptMessage(
        conversation_id=CONVERSATION.instance_id,
        position=position,
        written_at=AT + timedelta(minutes=position),
        author=author,
        text="yes",
        device_id="phone" if user else None,
        message_id=f"m-{position}" if user else None,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )


#: An account the owner lowered to weak, and one no link ties (ADR-0366 §5:5, §4:1).
_AT_WEAK: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
_UNLINKED: Final = NO_LINK


@pytest.mark.parametrize(
    ("senders", "taken", "expected"),
    [
        pytest.param((OWNER_READ,), (MessageAuthor.USER,), True, id="the-owners-message"),
        pytest.param((_AT_WEAK,), (MessageAuthor.USER,), True, id="a-link-lowered-to-weak"),
        pytest.param((_UNLINKED,), (MessageAuthor.USER,), False, id="an-unidentified-sender"),
        pytest.param(
            (OWNER_READ, _UNLINKED), (MessageAuthor.USER,), False, id="one-unidentified-beside"
        ),
        pytest.param(None, (MessageAuthor.USER,), False, id="no-activation"),
        pytest.param((OWNER_READ,), (), False, id="nothing-taken-in"),
        pytest.param(
            (OWNER_READ,),
            (MessageAuthor.USER, MessageAuthor.ASSISTANT),
            False,
            id="a-message-not-the-users",
        ),
    ],
)
def test_only_an_identified_persons_own_chat_message_carries_their_authority(
    senders: tuple[ReadSender, ...] | None, taken: tuple[MessageAuthor, ...], expected: bool
) -> None:
    """§3:3, ADR-0368 §9:1: the work's facts, by the links, say whose authority it carries.

    No level gates anything here beyond identified or not (ADR-0367's, milestone 2).
    """
    hub = _Hub()
    path = hub.phases(hub.harness)
    messages = tuple(_from(author, position) for position, author in enumerate(taken, 1))

    def begun() -> PhaseWorking:
        return path.begin(
            activation_id="a-2",
            window=_window(*messages),
            conversation_id=CONVERSATION.instance_id,
            trigger=_recorded_trigger(OWNERS_WORDS),
            owner_records=True,
        )

    if senders is None:
        working = begun()
    else:
        with admitted(senders=senders):
            working = begun()

    assert (working.authority == OWNER_PERSON_ID) is expected


class _NoWrites:
    """A place writer no case here reaches: it only names the place."""

    def fitted(self, text: str) -> Fitted:
        return Fitted(text=text)

    async def deliver(self, fitted: Fitted, *, effect_id: str) -> Delivery:
        raise AssertionError


_LINE = line_channel(REFERENCE, CHAT)

#: A forward's party: its original sender, claimed (ADR-0351 §2:7).
_FORWARDED: Final = (SupportHolder.source("sam", claimed=True),)


def _said_on_the_line(position: int, author: MessageAuthor = MessageAuthor.USER) -> LineMessage:
    return LineMessage(
        position=position,
        written_at=AT + timedelta(minutes=position),
        author=author,
        text="yes",
    )


@pytest.mark.parametrize(
    ("senders", "forwarded", "expected"),
    [
        pytest.param((OWNER_READ,), (), True, id="the-owners-own-messages"),
        # A forward carries its author's authority (ADR-0397 §2:3), the count mode's reading
        # of it as carrying none having ended with the check's swap (ADR-0441 §8:1's row on
        # ``PhaseWorking``); on ``main`` a counting work read it as carrying none.
        pytest.param((OWNER_READ,), (2,), True, id="a-forward-among-them"),
        pytest.param((_UNLINKED,), (), False, id="an-unidentified-sender"),
    ],
)
def test_on_the_line_only_an_identified_persons_own_messages_none_forwarded_carry_authority(
    senders: tuple[ReadSender, ...], forwarded: tuple[int, ...], expected: bool
) -> None:
    """ADR-0323 §4:6, ADR-0368 §9:1: every message a person's, a forward among them."""
    hub = _Hub()
    path = hub.phases(hub.harness)
    taken = (_said_on_the_line(1), _said_on_the_line(2))
    window = TranscriptWindow(
        _LINE,
        (),
        input_messages=taken,
        forwarded={one: ClaimedAuthor(name="Sam") for one in forwarded},
    )

    with admitted(_LINE, senders=senders):
        working = path.begin_line(
            activation_id="a-2",
            window=window,
            target=PlaceTarget(channel=_LINE, writer=_NoWrites()),
            description="the line",
            trigger=_recorded_trigger(OWNERS_WORDS),
            owner_records=True,
        )

    assert (working.authority == OWNER_PERSON_ID) is expected
    assert working.conversation_id is None
    assert working.target is not None
    assert working.target.place == f"telegram:{_LINE.instance_id}"


def test_a_lines_older_history_is_bounded_by_the_activations_start() -> None:
    """ADR-0358 §9:1: where the line's window shows no episode, what started since this
    activation did is not older, so the older history's source carries that start."""
    from test_activation_state import _admitted  # noqa: PLC0415

    from ai_assistant.orchestration.activation_state import (  # noqa: PLC0415
        CURRENT_ACTIVATION,
        ActivationScope,
    )

    hub = _Hub()
    path = hub.phases(hub.harness)
    window = TranscriptWindow(_LINE, (), input_messages=(_said_on_the_line(1),))
    state = _admitted()
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        working = path.begin_line(
            activation_id="a-2",
            window=window,
            target=PlaceTarget(channel=_LINE, writer=_NoWrites()),
            description="the line",
            trigger=_recorded_trigger(OWNERS_WORDS),
            owner_records=True,
        )
    finally:
        CURRENT_ACTIVATION.reset(token)

    assert working.older is not None
    assert working.older.channel == _LINE
    assert working.older.episodes == frozenset()
    assert state.started_at is not None
    assert working.older.started == state.started_at


def test_a_forward_in_the_lines_window_is_someone_elses_whose_text_planning_never_sees() -> None:
    """ADR-0323 §4:10, ADR-0307 §9:2: a forward is ``other``'s in the place window."""
    window = TranscriptWindow(
        _LINE,
        (_said_on_the_line(1, MessageAuthor.ASSISTANT),),
        input_messages=(_said_on_the_line(2), _said_on_the_line(3)),
        forwarded={2: ClaimedAuthor(name="Sam")},
    )

    place = place_window(window, description="the line")

    assert [one.author for one in place.items] == [
        PlaceAuthor.ASSISTANT,
        PlaceAuthor.OTHER,
        PlaceAuthor.USER,
    ]


def test_an_event_never_carries_the_users_authority() -> None:
    hub = _Hub()
    events = ChannelIdentity(channel_type="informational_event", instance_id="mail")
    with admitted(events, senders=()):
        working = hub.phases(hub.harness).begin_event(
            activation_id="a-2", trigger=_recorded_trigger(OWNERS_WORDS), owner_records=True
        )

    assert working.authority is None
    assert working.conversation_id is None


async def test_a_bare_yes_with_nothing_to_connect_it_to_records_no_pointer() -> None:
    hub = _Hub()

    hub.reader.nothing()
    hub.planner.then(says("Yes to what?", call_id="m5"))
    _, bare = await hub.turn("Yes.")

    assert "answers" not in processing(bare).understanding[-1].model_dump()
    assert "<ticket " not in hub.planner.shown(0)
    assert hub.world.ran == []


# --- a deny (§8:7) ------------------------------------------------------------------------


async def test_a_deny_is_never_asked_about() -> None:
    hub = _Hub()
    hub.reader.nothing()
    hub.planner.then(
        RoundResponse(calls=(_call("c1", "wipe_calendar", month="May"),)),
        _ask("Your settings do not allow that."),
    )
    conversation, denied = await hub.turn("Wipe my calendar for May.")

    # ADR-0364 §6:1: refused with the policy's own why, which names no way to ask.
    assert '"because": "the permission policy denies this call"' in hub.planner.shown(1)
    assert "request_approval" not in hub.planner.shown(1)
    assert all(one == () for one in _asked_calls(denied))
    (said,) = await hub.said(conversation)
    assert said.text == "Your settings do not allow that."
    assert hub.world.ran == []


# --- the Telegram line (ADR-0323 §4:7-§4:9, §7) ---------------------------------------------


def _line() -> tuple[FakeTelegramBotClient, TelegramLineSeams]:
    fake = FakeTelegramBotClient(chat_id=CHAT, first_message_id=300)
    return fake, TelegramLineSeams(
        client=YieldingTelegram(fake),
        intake=FakeTelegramIntakeRecord(),
        reference=REFERENCE,
        poll_wait=timedelta(seconds=1),
        poll_bound=timedelta(seconds=2),
        send_bound=timedelta(seconds=1),
        start_wait=CASE_START_WAIT,
    )


async def _asked_on_the_line() -> tuple[_Hub, FakeTelegramBotClient, int, EpisodicMemory]:
    """The booking asked about on the line: the question is the chat's first message."""
    fake, seams = _line()
    hub = _Hub(telegram=seams)
    await hub.harness.engine.start()
    hub.reader.nothing()
    hub.planner.then(_book(), _ask())
    asking = await hub.line_turn(fake, text(1, "Book a table for Friday.", message_id=10))
    ((question_id, question),) = fake.messages
    assert question == _ASKING, "plain text, no buttons (§7:1)"
    return hub, fake, question_id, asking


def _reply(update_id: int, words: str, question_id: int, **marks: Any) -> TelegramUpdate:
    """The owner's reply to the question's message, which Telegram sends it with (§7:2)."""
    return text(
        update_id,
        words,
        message_id=question_id + update_id,
        reply_to=TelegramQuotedMessage(
            message_id=question_id, sender_id=1, sender_is_bot=True, text=_ASKING
        ),
        **marks,
    )


async def test_a_typed_yes_on_the_line_approves_nothing() -> None:
    """ADR-0361 §4:10: a typed reply to the question approves nothing, so nothing runs and
    planning is shown no ticket."""
    hub, fake, question_id, _ = await _asked_on_the_line()
    assert hub.world.of("book") == []

    hub.reader.yes()
    hub.planner.then(says("I'm waiting on your answer above.", call_id="m6"))
    yes = await hub.line_turn(fake, _reply(2, "Yes please.", question_id))
    await hub.harness.engine.aclose()

    assert hub.world.of("book") == []
    assert "<ticket " not in hub.planner.shown(2)
    assert "answers" not in processing(yes).understanding[-1].model_dump()


async def test_a_forward_saying_yes_on_the_line_approves_nothing() -> None:
    """§4:6-§4:7: an input taking in a forward carries no authority, so no yes."""
    hub, fake, question_id, _ = await _asked_on_the_line()
    forward = TelegramForwardOrigin(kind=TelegramForwardKind.USER, name="Sam", account_id=5)

    hub.reader.yes()
    hub.planner.then(_run_approved(), says("Noted.", call_id="m7"), _DONE)
    await hub.line_turn(fake, _reply(2, "Yes, book it.", question_id, forward=forward))
    await hub.harness.engine.aclose()

    assert hub.world.of("book") == []
    assert "<ticket " not in hub.planner.shown(2)
