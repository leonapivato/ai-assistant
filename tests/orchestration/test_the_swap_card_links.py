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

from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from exchange_support import section, tags
from identity_support import owners_identities
from phases_support import frozen, phases_harness, processing, replying, until
from sight_support import SIGHT
from telegram_support import CASE_START_WAIT, CHAT, REFERENCE, YieldingTelegram, text
from test_engine import AT
from test_telegram_reader import _CONVERSATION, _calling_episode
from understanding_support import STATED_PROPOSAL, recall_stage, understanding_stage

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalRequest,
    CallOutcomeKind,
    EpisodicMemory,
    MemoryWrite,
    Placement,
    RecordedCall,
    RecordedTextInput,
    RecordHome,
    RequestedCall,
    Viewers,
    converted_score,
    privacy_of,
    scores_together,
)
from ai_assistant.orchestration.approval_calls import CardFacts
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.telegram import TelegramCards, TelegramLineSeams, line_channel
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePlaceSettingsStore,
    FakePlanStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
)
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

if TYPE_CHECKING:
    from ai_assistant.testing import FakeToolCallingCompleter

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

    def cards(self) -> TelegramCards:
        """The line's cards as one process builds them, over these stores and this client."""
        return TelegramCards(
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

    ``main`` and this branch's head (read; the head driven by the second read's probe):
    the card this process posted was shown, linked to ``act-ask`` (``episode="E…"`` in
    planning's place window, the item's link in understanding's); after a restart it was
    not shown. The cached case fails without the fix; the after-restart case holds on both,
    pinning that the two paths now answer alike."""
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
