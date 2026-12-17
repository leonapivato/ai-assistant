"""A line window's card whose asking episode the work's sight does not hold (BLK-1).

Pre-review second read, BLK-1: A-B3's fourth route. An approval request's card is its asking
activation's message, recorded by that episode's call entry, "so the line's window shows it"
(ADR-0361 §4:3), and its words show what the request does not record from that episode, where
the asking work came from and whether it read outside content (``CardFacts``). The line's
window is a read that "returns only a record within the ceiling and the work's bounds by
sender (§6:8) whose privacy covers the activation's present privacy" (ADR-0420 §6:3), and gives
"no count, no label and no name of a record left out" (§6:6); ADR-0442 §12:1 has the cards
"shown as built (``TelegramCards.on_line``)", whose read was built so that "a request, or the
episode its card's words are read from, that the sight does not see is no card here".

On this branch's head a card this process posted took its words from the process's own cache,
so the bound read of its asking episode was never made: it was shown, and linked to the asking
activation, which planning names by its ``E`` label and understanding by the item's link,
where the memory store bound to the work's sight returns no such episode. After a restart the
same card was not shown at all. From this change the cards answer alike: a card is shown, and
linked, only where the memory store bound to the work's sight returns its asking episode,
whether its words are the process's own or read from the entry.

Each case is driven through the engine on the phase path: the owner's line, set to anyone, its
cards wired, a request at anyone that the line work's sight holds, and its asking episode
never written, written at the owner alone, or held. ``main`` is read, never run: it has the
same cache, so its cached path is this branch's head's.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final, cast

import pytest
from exchange_support import section, tags
from identity_support import owners_identities
from phases_support import frozen, phases_harness, processing, replying, until
from sight_support import SIGHT
from tables_support import started_tables
from telegram_support import CASE_START_WAIT, CHAT, REFERENCE, YieldingTelegram, text
from test_engine import AT
from test_phases_approvals import _ask, _frozen, _Policy, _until_requests
from test_telegram_reader import _CONVERSATION, _calling_episode
from test_the_profiles_parts import _authorizing
from understanding_support import STATED_PROPOSAL, recall_stage, understanding_stage

from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalRequest,
    CallOutcomeKind,
    EpisodicMemory,
    LinkAct,
    LinkActHow,
    MemoryWrite,
    Placement,
    RecordedCall,
    RecordedTextInput,
    RecordHome,
    RequestedCall,
    RoundResponse,
    SightBoundKind,
    Viewers,
    converted_score,
    privacy_of,
    scores_together,
)
from ai_assistant.orchestration.approval_calls import ApprovalsSeams, CardFacts
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.place_acts import connection_account
from ai_assistant.orchestration.telegram import TelegramCards, TelegramLineSeams, line_channel
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePlaceSettingsStore,
    FakePlanStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.protocols import MemoryStore, PlanStore
    from ai_assistant.core.types import OfferedTool, PlanningExchange
    from ai_assistant.orchestration.bound_stores import Bound
    from ai_assistant.orchestration.understanding import LineMessage
    from ai_assistant.testing import FakeIdentityStore

pytestmark = pytest.mark.anyio

ANYONE: Final = Viewers.anyone()
OWNER_ALONE: Final = Viewers.named((OWNER_PERSON_ID,))
#: The owner's line, its starting viewers set to anyone.
LINE: Final = line_channel(REFERENCE, CHAT)
LINE_PLACE: Final = f"telegram:{LINE.instance_id}"
#: The owner's words on the line, whose work's window is read.
ASKED: Final = "What is on today?"
#: Where the asking work came from, as the card shows it.
FACTS: Final = CardFacts(origin=_CONVERSATION, read_outside=False)
#: The heading under which planning is shown the line's window: Telegram gives no history,
#: so the window is built from what the system remembers (ADR-0356 §5's table).
WINDOW: Final = "## Stimulus origin memory"
#: A line of the card's words, as each rendering shows it, however it indents the card.
WHY: Final = "Why: You asked me to book the table."
#: The asking activation, and its episode's address.
ASKING: Final = "act-ask"


class _Stores:
    """The line's stores, client and settings, shared by the earlier process and the engine's."""

    def __init__(self) -> None:
        self.memory = FakeMemoryStore(now=lambda: AT)
        self.plans = FakePlanStore(now=lambda: AT)
        self.identities = owners_identities()
        self.fake = FakeTelegramBotClient(chat_id=CHAT, first_message_id=500)
        self.client = YieldingTelegram(self.fake)
        self.intake = FakeTelegramIntakeRecord()
        self.settings = FakePlaceSettingsStore()

    def cards(self, kind: type[TelegramCards] = TelegramCards) -> TelegramCards:
        """The line's cards as one process builds them, over these stores and this client."""
        return kind(
            client=self.client,
            intake=self.intake,
            channel=LINE,
            send_bound=timedelta(seconds=1),
            plans=self.plans,
            memory=self.memory,
            identities=self.identities,
            person=OWNER_PERSON_ID,
            now=lambda: AT,
        )


async def _asked(stores: _Stores, poster: TelegramCards, episode: str) -> str:
    """A request at anyone, ``ASKING``'s, its card posted by ``poster``; its asking episode
    as ``episode`` names it. The card's words."""
    request = ApprovalRequest(
        id="approval:1",
        addressees=(OWNER_PERSON_ID,),
        activation_id=ASKING,
        round="round:1",
        call=RequestedCall(
            tool=REQUEST_APPROVAL,
            values={"call": {"tool": "book", "arguments": {"date": "x"}}, "why": "w"},
        ),
        why="You asked me to book the table.",
        written_at=AT,
        expires_at=AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement()),
    )
    assert privacy_of(request.score) == ANYONE, "the premise: the request is at anyone"
    effect = ActivationEffect(
        id="effect:ask",
        activation_id=ASKING,
        round="round:1",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:ask",
        claimed_at=AT,
        request="approval:1",
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await stores.plans.write_approval_request(request, effect, match=None)
    posted = await poster.post(request, FACTS, plans=stores.plans.bound(SIGHT))
    assert posted.delivered is not None
    if episode != "never-written":
        asking = _calling_episode(
            ASKING,
            (),
            channel=_CONVERSATION,
            rounds=(("round:1", ("call-1",)),),
            entries=(
                RecordedCall(
                    round="round:1",
                    call_id="call-1",
                    capability="request_approval",
                    effect=True,
                    outcome=CallOutcomeKind.DONE,
                    delivered=posted.delivered,
                    recorded_at=AT,
                ),
            ),
        )
        if episode == "at-owner-alone":
            # A stamp at the owner alone beside those it holds narrows its privacy.
            owners = placed_home_stamps(RecordHome.owners(), OWNERS_SCORE)
            asking = asking.model_copy(update={"score": scores_together(asking.score, owners)})
        await stores.memory.write_atomic([MemoryWrite(record=asking)])
        stored = await stores.memory.get(f"activation:{ASKING}")
        assert isinstance(stored, EpisodicMemory)
        expected = OWNER_ALONE if episode == "at-owner-alone" else ANYONE
        assert privacy_of(stored.score) == expected, "the premise: the episode's privacy"
    return posted.delivered.words


class _Shown:
    """What the line work's planning and understanding were shown."""

    def __init__(self, planning: FakeToolCallingCompleter, understanding: FakeModelProvider):
        self.briefings = [
            one.exchange.briefing
            for one in planning.calls
            if ASKED in section(one.exchange.briefing, "# The stimulus")
        ]
        self.understood = [str(one.messages[1].content) for one in understanding.calls]

    def origin_memory(self) -> list[tuple[str, str | None]]:
        """Each tag of planning's place window holding the card's ``why`` line: its name, and
        the label of the episode it is or links to."""
        return [
            (one.name, one.get("label") if one.name == "episode" else one.get("episode"))
            for briefing in self.briefings
            for one in tags(section(briefing, WINDOW))
            if WHY in (one.text or "")
        ]


async def _line_work(path: str, episode: str) -> _Shown:
    """The line work's renderings, its card posted by this process or by an earlier one."""
    stores = _Stores()
    await stores.settings.set_starting_viewers(LINE_PLACE, ANYONE)
    engines = stores.cards()
    poster = engines if path == "cached" else stores.cards()
    assert WHY in await _asked(stores, poster, episode)
    seams = TelegramLineSeams(
        client=stores.client,
        intake=stores.intake,
        reference=REFERENCE,
        poll_wait=timedelta(seconds=1),
        poll_bound=timedelta(seconds=2),
        send_bound=timedelta(seconds=1),
        start_wait=CASE_START_WAIT,
        cards=engines,
    )
    planning = replying()
    understanding = FakeModelProvider(reply=STATED_PROPOSAL)
    harness = phases_harness(
        planning,
        memory=stores.memory,
        plans=stores.plans,
        telegram=seams,
        identities=stores.identities,
        place_settings=stores.settings,
        understanding=understanding_stage(model=understanding),
        recall=recall_stage(stores.memory),
        cut_mode=CutMode.DECIDE,
    )
    stores.fake.hold(text(1, ASKED, message_id=900))
    await harness.engine.start()
    try:

        async def settled() -> bool:
            for one in await frozen(harness):
                payload = processing(one).trigger.payload
                if isinstance(payload, RecordedTextInput) and payload.text == ASKED:
                    return True
            return False

        await until(settled, what="the line's work to settle")
    finally:
        await harness.engine.aclose()
    shown = _Shown(planning, understanding)
    assert shown.briefings, "the premise: planning ran for the line's work"
    assert shown.understood, "the premise: understanding ran for the line's work"
    return shown


_PATHS: Final = pytest.mark.parametrize("path", ["cached", "after-restart"])


@_PATHS
@pytest.mark.parametrize("episode", ["never-written", "at-owner-alone"])
async def test_a_card_whose_asking_episode_the_sight_does_not_hold_is_not_shown(
    path: str, episode: str
) -> None:
    """ADR-0361 §4:3 with ADR-0420 §6:3 and §6:6; ADR-0442 §12:1 (``on_line`` as built).

    The request is at anyone, held by the line work's sight (its ``covers`` bound anyone);
    its asking episode is never written (T7's first case) or at the owner alone, so the
    memory store bound to that sight does not return it. Neither planning nor understanding
    is shown the card, its words or a label of the asking episode, on either path.

    ``main``, driven (``git archive``, this case unchanged): never written, the cached
    card is shown and the after-restart card is not; at the owner alone, on both paths the
    card is shown to understanding and not in planning's place window. The prior head (the
    second read's probe): the card this process posted was shown and linked to ``act-ask``
    on both paths. Here the two paths answer alike, and neither stage is shown the card."""
    shown = await _line_work(path, episode)

    assert shown.origin_memory() == []
    for one in (*shown.briefings, *shown.understood):
        assert WHY not in one
        assert ASKING not in one


@_PATHS
async def test_a_card_whose_asking_episode_the_sight_holds_is_shown_and_linked(path: str) -> None:
    """The control: the asking episode at anyone, returned by the bound memory store. The card
    is shown to planning, linked to its asking episode by a label, and to understanding, on
    either path, as on ``main``."""
    shown = await _line_work(path, "held")

    assert set(shown.origin_memory()) == {("episode", "E1")}, "the card, within its asking episode"
    assert any(WHY in one for one in shown.understood)


# --- A card its work asked on the line, in the next window: open or ended, either path -------
#
# The worry this answers: a card is shown only where the memory store bound to the line work's
# sight returns its asking episode, and an asking activation's episode while it is still open is
# written at a placeholder (``activation_writer._scored``: the mark met with the home's people
# and every earlier write), not at the privacy it freezes at. Here a work asks for real, through
# the engine: the owner writes on the line, planning calls ``request_approval`` for a booking
# the policy needs the person for, and the card is posted on the line; the owner then writes
# again on the line while that asking activation is still running (its second round held) or
# once it has ended and frozen. The authorizer decides as the composition root's does, so the
# work's mark is recorded and its open writes carry the placeholder. "after-restart" is the
# uncached path, as above: the card posted by another ``TelegramCards`` over the same stores.

#: The owner's first words on the line, whose work asks.
BOOK: Final = "Book the table."
_STATES: Final = pytest.mark.parametrize("state", ["open", "ended"])


@dataclass(frozen=True)
class _Read:
    """One read of the line's cards for a work's window, through its bound stores."""

    activation: str | None
    covers: tuple[Viewers, ...]
    request: bool
    episode: bool
    shown: bool


class _Reading(TelegramCards):
    """The line's cards, noting, for each window read once the card is out, what the stores
    bound to the reading work's sight returned of the request and its asking episode."""

    request: ApprovalRequest | None = None

    def __init__(self, **seams: object) -> None:
        super().__init__(**seams)  # type: ignore[arg-type]  # the seams ``_Stores.cards`` hands
        self.reads: list[_Read] = []

    async def on_line(
        self, *, plans: Bound[PlanStore], memory: Bound[MemoryStore]
    ) -> dict[int, tuple[LineMessage, str]]:
        shown = await super().on_line(plans=plans, memory=memory)
        request = self.request
        if request is not None:
            sight = cast("FakePlanStore", plans)._sight
            assert sight is not None
            self.reads.append(
                _Read(
                    activation=sight.activation,
                    covers=tuple(
                        one.viewers
                        for one in sight.bounds
                        if one.kind is SightBoundKind.COVERS and one.viewers is not None
                    ),
                    request=bool(await plans.approval_requests([str(request.id)])),
                    episode=await memory.get(f"activation:{request.activation_id}") is not None,
                    shown=any(WHY in message.text for message, _ in shown.values()),
                )
            )
        return shown


class _Planning(FakeToolCallingCompleter):
    """The asking work asks in its first round and, where ``holds``, waits in its second until
    released; the later work proposes nothing. Notes whether the asking episode was open when
    the later work was planned, and its privacy then."""

    def __init__(self, memory: FakeMemoryStore, *, holds: bool) -> None:
        super().__init__(response=RoundResponse())
        self._memory = memory
        self.release = asyncio.Event()
        if not holds:
            self.release.set()
        self.waiting = asyncio.Event()
        self.asking: str | None = None
        self.open_when_planned: list[tuple[bool, Viewers]] = []

    async def respond(
        self,
        exchange: PlanningExchange,
        tools: Sequence[OfferedTool],
        *,
        model: str | None = None,
    ) -> RoundResponse:
        await super().respond(exchange, tools, model=model)
        stimulus = section(exchange.briefing, "# The stimulus")
        if BOOK in stimulus:
            if not exchange.steps:
                return RoundResponse(calls=(_ask(),))
            self.waiting.set()
            await self.release.wait()
        elif ASKED in stimulus and not exchange.steps and self.asking is not None:
            asking = await self._memory.get(f"activation:{self.asking}")
            assert isinstance(asking, EpisodicMemory)
            assert asking.processing_record is not None
            self.open_when_planned.append(
                (asking.processing_record.is_open, privacy_of(asking.score))
            )
        return RoundResponse()


async def _line_providers(identities: FakeIdentityStore) -> Viewers:
    """ADR-0455 §8:1's fixture on this line: a provider and the line's carrier, the carrier
    linked to this line's connection, both members of the common providers' group, in
    production's order (``test_the_profiles_parts._providers``, for this line's place).
    The line chat's starting privacy, the owner and the two entities."""
    provider = (await identities.create_entity(by=OWNER_PERSON_ID)).record_id
    carrier = (await identities.create_entity(by=OWNER_PERSON_ID)).record_id
    assert provider is not None
    assert carrier is not None
    await identities.link(
        carrier,
        connection_account(LINE_PLACE),
        act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
    )
    await identities.set_group_members(
        COMMON_PROVIDERS_GROUP_ID, (provider, carrier), by=OWNER_PERSON_ID
    )
    return Viewers.named((OWNER_PERSON_ID, provider, carrier))


@dataclass(frozen=True)
class _Asked:
    """What came of a work's ask on the line and the owner's next words there."""

    shown: _Shown
    reads: list[_Read]
    open_when_planned: list[tuple[bool, Viewers]]
    request: ApprovalRequest
    start: Viewers

    def later(self) -> list[_Read]:
        """The reads made for the later work's window, not the asking work's own."""
        later = [one for one in self.reads if one.activation != self.request.activation_id]
        assert later, "the premise: the later work's window read the line's cards"
        return later

    def linked(self, label: str) -> bool:
        """Whether ``label`` names, in each of planning's briefings, the asking work: its
        episode or, while it runs, its stimulus, holding the owner's words that asked."""
        for briefing in self.shown.briefings:
            named = [
                *tags(briefing, "episode", label=label),
                *tags(briefing, "stimulus", label=label),
            ]
            said = [words.text for one in named for words in one.held("said")]
            if BOOK not in said:
                return False
        return True


async def _asked_on_the_line(state: str, path: str, *, providers: bool) -> _Asked:
    """The owner asks on the line, the work posts its card, and the owner writes again while
    that work is still running (``open``) or once it has frozen (``ended``)."""
    stores = _Stores()
    start = await _line_providers(stores.identities) if providers else OWNER_ALONE
    engines = cast("_Reading", stores.cards(_Reading))
    poster = engines if path == "cached" else stores.cards()
    seams = TelegramLineSeams(
        client=stores.client,
        intake=stores.intake,
        reference=REFERENCE,
        poll_wait=timedelta(seconds=1),
        poll_bound=timedelta(seconds=2),
        send_bound=timedelta(seconds=1),
        start_wait=CASE_START_WAIT,
        cards=engines,
    )
    planning = _Planning(stores.memory, holds=state == "open")
    understanding = FakeModelProvider(reply=STATED_PROPOSAL)
    harness = phases_harness(
        planning,
        memory=stores.memory,
        plans=stores.plans,
        telegram=seams,
        identities=stores.identities,
        place_settings=stores.settings,
        understanding=understanding_stage(model=understanding),
        recall=recall_stage(stores.memory),
        cut_mode=CutMode.DECIDE,
        approvals=ApprovalsSeams(
            expiry=timedelta(hours=24), recheck=timedelta(milliseconds=20), cards=poster
        ),
        phases={
            "policy": _Policy(),
            "round_limit": 8,
            "authorizing": _authorizing(),
            "tables": started_tables(),
        },
    )
    stores.fake.hold(text(1, BOOK, message_id=890))
    await harness.engine.start()
    try:
        (request,) = await _until_requests(harness, 1)
        asking = str(request.activation_id)
        planning.asking = asking

        async def carded() -> bool:
            (held,) = await stores.plans.approval_requests([str(request.id)])
            return any(one.position is not None for one in held.cards)

        await until(carded, what="the card on the line")
        if state == "open":
            await asyncio.wait_for(planning.waiting.wait(), timeout=5)
        else:
            await _frozen(harness, asking)
        engines.request = request
        stores.fake.hold(text(2, ASKED, message_id=900))

        async def planned() -> bool:
            return bool(planning.open_when_planned)

        await until(planned, what="the line's later work to be planned")
        planning.release.set()

        async def settled() -> bool:
            for one in await frozen(harness):
                payload = processing(one).trigger.payload
                if isinstance(payload, RecordedTextInput) and payload.text == ASKED:
                    return True
            return False

        await until(settled, what="the line's later work to settle")
        await _frozen(harness, asking)
    finally:
        await harness.engine.aclose()
    asked = _Asked(
        shown=_Shown(planning, understanding),
        reads=engines.reads,
        open_when_planned=planning.open_when_planned,
        request=request,
        start=start,
    )
    assert asked.shown.briefings, "the premise: planning ran for the line's later work"
    assert asked.open_when_planned == [(state == "open", OWNER_ALONE)], (
        "the premise: the asking episode open, or frozen, at the owner alone"
    )
    return asked


@_PATHS
@_STATES
async def test_a_card_its_work_asked_on_the_owners_line_is_shown_and_linked_in_the_next_window(
    state: str, path: str
) -> None:
    """ADR-0361 §4:3; ADR-0420 §6:3; ADR-0442 §12:1 (``on_line`` as built, this branch's
    pre-review BLK-1 fix). The owner's line at the viewers a hub starts with: no provider
    linked, the common providers' group empty, so the line work's starting privacy and its
    ``covers`` bound are the owner alone. The asking work's request is at the owner alone,
    and so is its episode: while it runs, at the open writes' placeholder (the mark met with
    the home's people, the owner alone), and once frozen at its mark. The memory store bound
    to the later work's sight returns that episode either way, so the card is shown to
    planning, linked to the asking work by its label (the running work's stimulus while it
    runs, its episode once ended), and to understanding, on either path.

    Driven on this branch and on ``main`` (``git archive``): the same on both, all four
    cases. Each fails if the card were left out: no tag of planning's place window holds it,
    and understanding is not shown its words."""
    asked = await _asked_on_the_line(state, path, providers=False)

    for read in asked.later():
        assert (read.request, read.episode, read.shown) == (True, True, True)
    tag_name = "message" if state == "open" else "episode"
    assert set(asked.shown.origin_memory()) == {(tag_name, "E1")}, "the card, linked"
    assert asked.linked("E1"), "E1 is the asking work"
    assert any(WHY in one for one in asked.shown.understood if ASKED in one)


@_PATHS
@_STATES
async def test_8_3_a_card_its_work_asked_on_the_line_with_providers_is_not_in_the_next_window(
    state: str, path: str
) -> None:
    """A pin of ADR-0449 §8:1's outcome as it stands (§8:3), holding until the test §8:4
    names passes, which ADR-0455 §7:2 has hold this case: "the line chat's window shows a
    card of a request the earlier work asked, waiting". ADR-0455 §7:1, row X2: the line
    window's cards, in the owner's line chat with providers or the carrier, of requests
    other works asked at the owner alone: shown on ``main``, not shown from PI-b3b; the panel
    shows and taps them.

    On ADR-0455 §8:1's fixture the line chat is a default chat with providers (ADR-0449's
    words): its starting privacy, and its work's ``covers`` bound, the owner and the two
    entities. The asking work's request is a §3 write scored at its mark, the owner alone
    (§8's first source), and so is its episode (§8's third), open or frozen. The plan store
    bound to the later work's sight leaves the request out, so ``on_line`` has no card to
    show, before its read of the asking episode (which leaves that out too); neither planning
    nor understanding is shown it, on either path.

    Driven on this branch: not shown. On ``main`` (``git archive``), all four cases: shown,
    linked to ``E1``, as row X2's ``main`` column has it."""
    asked = await _asked_on_the_line(state, path, providers=True)

    assert privacy_of(asked.request.score) == OWNER_ALONE
    for read in asked.later():
        assert read.covers == (asked.start,)
        assert (read.request, read.episode, read.shown) == (False, False, False)
    assert asked.shown.origin_memory() == []
    for rendered in (*asked.shown.briefings, *asked.shown.understood):
        assert WHY not in rendered
