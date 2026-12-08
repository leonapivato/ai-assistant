"""The line's approval cards: the post, the edits and the tap (ADR-0361 §4, §9:3, §9:4).

Over the canonical fakes: the Bot API client, the plan store, the intake record and the
memory store. The card is posted through ``request_approval``'s runner, as acting runs it,
so the result's words and the call's delivery are read where the phases read them.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Final, Literal

import pytest
from sight_support import holder, in_a_work

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    TELEGRAM_MESSAGE_LIMIT,
    UNKNOWN,
    Account,
    ActionRequest,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalStepAnswer,
    ApprovalTap,
    CapabilityEffect,
    CapabilityResult,
    CostBasis,
    DataTier,
    DeliveryStatus,
    Idempotency,
    Link,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    RecordHome,
    RequestedCall,
    Reversibility,
    RiskLevel,
    Sureness,
    TelegramCallback,
    TelegramFailure,
    TicketState,
    ToolCall,
    ToolCost,
    ToolDefinition,
    ToolResult,
    Unknown,
    converted_score,
    telegram_length,
)
from ai_assistant.orchestration.approval_calls import (
    OUTSIDE_LINE,
    ApprovalAsker,
    ApprovalCalls,
    CardFacts,
    asking,
    card_text,
)
from ai_assistant.orchestration.approval_sensor import ApprovalsSensor
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.telegram import (
    APPROVE_LABEL,
    CARD_TOO_LONG_LINE,
    DENY_LABEL,
    TAP_NOT_ANSWERED_LINE,
    TelegramCards,
    line_channel,
)
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeIdentityStore,
    FakeMemoryStore,
    FakePlanStore,
    FakeTelegramBotClient,
    FakeTelegramIntakeRecord,
)
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps
from ai_assistant.testing.telegram import EDIT_MESSAGE_TEXT

if TYPE_CHECKING:
    from ai_assistant.core.protocols import IdentityStore
    from ai_assistant.core.types import FrozenJson

pytestmark = pytest.mark.anyio

AT: Final = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
DAY: Final = timedelta(hours=24)
CHAT: Final = 424242
REFERENCE: Final = "telegram-bot"
CHANNEL: Final = line_channel(REFERENCE, CHAT)

#: The configured account, the line's sender, as the identity store links it (ADR-0366).
_LINE_ACCOUNT: Final = Account(kind="telegram", identifier=str(CHAT))

_BOOK: Final = ToolDefinition(
    id="book",
    capability="book",
    description="Book a table for a date.",
    risk_level=RiskLevel.HIGH,
    reversibility=Reversibility.RECOVERABLE,
    side_effecting=True,
    reads=(DataTier.PERSONAL,),
    writes=(DataTier.PERSONAL,),
    discloses=(),
    cost=ToolCost(basis=CostBasis.FREE),
    idempotency=Idempotency.NONE,
    effect=CapabilityEffect.WORLD,
    leaves_hub=False,
    result=CapabilityResult.NO_OUTSIDE_TEXT,
    outcome_can_be_unknown=True,
    safe_to_repeat=False,
    parameters_schema={
        "type": "object",
        "properties": {"date": {"type": "string"}},
        "required": ["date"],
    },
)


class _Clock:
    """A wall clock a case moves."""

    def __init__(self) -> None:
        self.at = AT

    def __call__(self) -> datetime:
        return self.at


class _Rig:
    """The line's cards over the fakes, and ``request_approval``'s runner posting through them."""

    def __init__(
        self,
        *,
        plans: FakePlanStore | None = None,
        memory: FakeMemoryStore | None = None,
        identities: IdentityStore | None | Literal["owners"] = "owners",
    ):
        self.clock = _Clock()
        self.fake = FakeTelegramBotClient(chat_id=CHAT, first_message_id=500)
        self.intake = FakeTelegramIntakeRecord()
        self.plans = plans or FakePlanStore(now=self.clock)
        self.memory = memory or FakeMemoryStore(now=self.clock)
        # ADR-0377 §2:2: a tapper is read through the tapping account's link; the line's
        # account is linked to the owner unless a case names another store, or none.
        self.identities = (
            FakeIdentityStore(configured=(_LINE_ACCOUNT,)) if identities == "owners" else identities
        )
        self.woken = 0
        self.rests: list[float] = []
        self.cards = self.over(self.fake)
        self.runner = ApprovalCalls(
            stores=holder(plans=self.plans, memory=self.memory),
            expiry=DAY,
            now=self.clock,
            cards=self.cards,
        )
        self._updates = iter(range(1, 1000))
        self._asked = iter(range(1, 1000))

    def over(self, fake: FakeTelegramBotClient, *, person: str = OWNER_PERSON_ID) -> TelegramCards:
        """Cards over ``fake`` and this rig's stores, as a fresh process would build them."""
        cards = TelegramCards(
            client=fake,
            intake=self.intake,
            channel=CHANNEL,
            send_bound=timedelta(seconds=1),
            plans=self.plans,
            memory=self.memory,
            identities=self.identities,
            person=person,
            now=self.clock,
            sleep=self._rest,
        )
        cards.wake_with(self._wake)
        return cards

    def _wake(self) -> None:
        self.woken += 1

    async def _rest(self, seconds: float) -> None:
        self.rests.append(seconds)

    async def ask(
        self,
        *,
        date: str = "2026-11-02",
        read_outside: bool = False,
        tool: ToolDefinition = _BOOK,
        person: str = OWNER_PERSON_ID,
    ) -> tuple[ToolResult, ApprovalRequest]:
        """One ``request_approval`` call for ``tool``, ``person``'s, its card posted."""
        n = next(self._asked)
        arguments: dict[str, FrozenJson] = {
            "call": {"tool": "book", "arguments": {"date": date}},
            "why": "You asked me to book the table.",
        }
        request = ActionRequest(tool=REQUEST_APPROVAL, parameters=arguments)
        decision = PermissionDecision.from_request(
            request,
            PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="ruled by its call"),
            id=f"decision:{n}",
            decided_at=self.clock(),
            effect=f"effect:{n}",
        )
        effect = ActivationEffect(
            id=f"effect:{n}",
            activation_id="act-ask",
            round="round:ask",
            capability="request_approval",
            values_digest="0" * 64,
            decision_id=f"decision:{n}",
            claimed_at=self.clock(),
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )
        asker = ApprovalAsker(
            person=person,
            activation_id="act-ask",
            round_id="round:ask",
            requested={f"decision:{n}": RequestedCall(tool=tool, values={"date": date})},
            addressees={f"decision:{n}": (person,)},
            read_outside=read_outside,
        )
        # ADR-0383 §7:7: the runner reads and writes by the asking work's sight; ADR-0388
        # §6:2: a request is written only where that sight sees its person's domain, so
        # another person's request is asked by a work that person sent.
        senders = () if person == OWNER_PERSON_ID else (ReadSender.of(person, Sureness.NORMAL),)
        with in_a_work(*senders, at=self.clock()), asking(asker):
            answer = await self.runner.run_claiming(
                ToolCall(request=request, decision=decision),
                effect,
                match=None,
                deliberate_repeat=False,
            )
        assert isinstance(answer, ToolResult)
        return answer, (await self.requests(person))[-1]

    async def requests(self, person: str = OWNER_PERSON_ID) -> tuple[ApprovalRequest, ...]:
        return await self.plans.person_approval_requests(person, tuple(ApprovalRequestState))

    async def request(self, request_id: str) -> ApprovalRequest:
        (one,) = await self.plans.approval_requests([request_id])
        return one

    def tap(self, request: ApprovalRequest, *, approve: bool = True) -> TelegramCallback:
        """The callback a tap on one of ``request``'s buttons sends, from the owner."""
        (card,) = request.cards
        assert card.token is not None
        assert card.position is not None
        verb = "y" if approve else "n"
        update = self.fake.tap(
            next(self._updates), message_id=card.position, data=f"{card.token}:{verb}"
        )
        assert update.callback is not None
        return update.callback

    async def tapped(self, callback: TelegramCallback, update_id: int = 1) -> None:
        await self.cards.tap(callback, partial(self.intake.claim_reply, update_id))

    def shown(self, request: ApprovalRequest) -> str:
        (card,) = request.cards
        texts = dict(self.fake.messages)
        assert card.position is not None
        return texts[card.position]

    def edits(self) -> int:
        return sum(1 for one in self.fake.calls if one.method == EDIT_MESSAGE_TEXT)


def _card_words(answer: ToolResult) -> str:
    assert isinstance(answer.output, Mapping)
    return str(answer.output["card"])


# --- the post (§4:2-§4:4, §2:7) ---------------------------------------------------------


async def test_a_card_is_posted_with_approve_and_deny_and_recorded_with_its_token() -> None:
    """§4:2, §4:10: one message with two buttons, the card recorded with its opaque token,
    and the call's entry holding what was sent, where and how (§4:3)."""
    rig = _Rig()

    answer, request = await rig.ask(read_outside=True)

    assert _card_words(answer).startswith("sent")
    (card,) = request.cards
    assert card.place == CHANNEL
    assert card.position == 500
    assert card.token is not None
    assert "approval" not in card.token, "the token names no record (§4:10)"
    buttons = rig.fake.buttons[500]
    assert [one.label for one in buttons] == [APPROVE_LABEL, DENY_LABEL]
    assert {one.data for one in buttons} == {f"{card.token}:y", f"{card.token}:n"}
    text = rig.shown(request)
    assert text.splitlines()[1].startswith("book")
    assert OUTSIDE_LINE in text
    assert text.endswith("Waiting for your answer.")
    delivered = rig.runner.card_delivery("decision:1")
    assert delivered is not None
    assert (delivered.words, delivered.went, delivered.status) == (
        text,
        CHANNEL,
        DeliveryStatus.SENT,
    )


async def test_a_card_too_long_for_one_message_has_no_buttons_and_points_at_the_hub_page() -> None:
    """§4:4: posted with no buttons, saying the request is answered on the hub page."""
    rig = _Rig()

    answer, request = await rig.ask(date="x" * (TELEGRAM_MESSAGE_LIMIT + 10))

    assert _card_words(answer).startswith("sent")
    (card,) = request.cards
    assert card.token is None
    assert rig.fake.buttons == {}
    text = rig.shown(request)
    assert CARD_TOO_LONG_LINE in text
    assert telegram_length(text) <= TELEGRAM_MESSAGE_LIMIT


async def test_a_card_whose_post_fails_leaves_the_request_on_the_panel() -> None:
    """§2:7, §9:4: Telegram refused it, so the result says not sent, no card is recorded,
    and the request waits pending, as the panel reads it."""
    rig = _Rig()
    rig.fake.fail_next(TelegramFailure.REFUSED)

    answer, request = await rig.ask()

    assert _card_words(answer) == "not sent, so only the approvals panel shows it"
    assert request.cards == ()
    assert request.state is ApprovalRequestState.PENDING
    (pending,) = await rig.plans.person_approval_requests(
        OWNER_PERSON_ID, (ApprovalRequestState.PENDING,)
    )
    assert pending.id == request.id
    delivered = rig.runner.card_delivery("decision:1")
    assert delivered is not None
    assert delivered.status is DeliveryStatus.FAILED


async def test_a_card_on_a_line_not_connected_is_not_posted() -> None:
    """§2:7: not posted where the line is not connected, and nothing is sent."""
    rig = _Rig()
    rig.fake.disconnect()

    answer, request = await rig.ask()

    assert _card_words(answer) == "not sent, so only the approvals panel shows it"
    assert request.cards == ()
    assert rig.runner.card_delivery("decision:1") is None


async def test_a_card_whose_post_may_have_gone_is_unknown_and_never_sent_again() -> None:
    """ADR-0323 §6:4: unknown, never retried; the card is recorded with no position."""
    rig = _Rig()
    rig.fake.fail_next(TelegramFailure.UNKNOWN)

    answer, request = await rig.ask()

    assert _card_words(answer).startswith("unknown")
    (card,) = request.cards
    assert card.position is None
    assert len(rig.fake.calls) == 1


async def test_a_card_rate_limited_is_sent_again_as_a_send_is() -> None:
    """ADR-0323 §6:3: Telegram said it did not send it, and a retry can succeed."""
    rig = _Rig()
    rig.fake.fail_next(TelegramFailure.RATE_LIMITED, retry_after_seconds=2)

    answer, _ = await rig.ask()

    assert _card_words(answer).startswith("sent")
    assert rig.rests == [2.0]


# --- the tap (§4:7-§4:10) -----------------------------------------------------------------


async def test_a_tap_approves_answers_edits_the_card_and_wakes_the_sensor() -> None:
    """§4:9: the request is marked by the line's tap member at the tap's instant, the
    callback answered, the card edited to its state with its buttons gone, the sensor woken."""
    rig = _Rig()
    _, request = await rig.ask()
    rig.clock.at = AT + timedelta(minutes=3)

    await rig.tapped(rig.tap(request))

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.APPROVED
    # ADR-0377 §4:1: who tapped and the level, read through the account's link.
    assert held.answer == ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD,
        at=AT + timedelta(minutes=3),
        speaker=OWNER_PERSON_ID,
        sureness=Sureness.NORMAL,
    )
    assert held.ticket is TicketState.HELD
    assert rig.fake.answered == (("callback-1", "Approved."),)
    assert rig.shown(held).endswith("Approved: not used yet.")
    assert rig.fake.buttons == {}
    assert rig.woken == 1, "by the tap"


# --- who tapped, and how sure (ADR-0377 §2, §4) --------------------------------------------


async def _lowered(store: FakeIdentityStore, level: Sureness | Unknown) -> None:
    """Lower the line account's link to ``level``, by the owner's act (ADR-0373 §2:3)."""
    link = await store.find_link(_LINE_ACCOUNT)
    assert link is not None
    await store.lower(link.id, level, by=OWNER_PERSON_ID)


async def test_a_tap_records_its_link_at_the_level_it_now_stands_at() -> None:
    """§2:1, §4:1: read as a message by the account now would be: the configured link at
    normal answers (§3:1 as ADR-0413 §4:8 replaces it) and is recorded at normal; lowered,
    the same account's tap answers nothing (below)."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store)
    _, request = await rig.ask()

    await rig.tapped(rig.tap(request))

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.APPROVED
    assert held.answer is not None
    assert (held.answer.speaker, held.answer.sureness) == (OWNER_PERSON_ID, Sureness.NORMAL)
    assert rig.fake.answered == (("callback-1", "Approved."),)


async def _changes_nothing(rig: _Rig, request: ApprovalRequest, update_id: int) -> None:
    """ADR-0362 §4:4: no answer went, nothing was marked, edited, recorded or woken."""
    assert rig.fake.answered == ()
    assert await rig.request(str(request.id)) == request
    assert rig.edits() == 0
    assert rig.woken == 0
    assert await rig.intake.recorded([update_id]) == {}, "recorded nowhere (ADR-0323 §5:2)"


@pytest.mark.parametrize("approve", [True, False], ids=["approve", "deny"])
async def test_a_tap_whose_link_stands_at_none_is_an_unidentified_senders_and_dealt_with_so(
    approve: bool,
) -> None:
    """ADR-0377 §3:5, ADR-0368 §9:4: at none the tapper is unidentified, whatever person the
    link names; its tap changes nothing and nothing answers it, as another account's."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store)
    _, request = await rig.ask()
    await _lowered(store, UNKNOWN)

    await rig.tapped(rig.tap(request, approve=approve), 9)

    await _changes_nothing(rig, request, 9)


async def test_a_tap_by_an_account_no_link_ties_changes_nothing() -> None:
    """§2:1, §3:5, ADR-0366 §4:1, §5:6: no link, no person, at none: anyone else's tap."""
    rig = _Rig(identities=FakeIdentityStore())
    _, request = await rig.ask()

    await rig.tapped(rig.tap(request, approve=False), 9)

    await _changes_nothing(rig, request, 9)


@pytest.mark.parametrize("wired", [True, False], ids=["store-fails", "none-wired"])
async def test_a_tap_whose_link_cannot_be_read_changes_nothing(wired: bool) -> None:
    """§2:1, ADR-0374 §2:2: no fault is read as a link, so the tapper is no one, at none,
    and the tap does nothing (ADR-0377's consequences). The line's account is not the hub's
    own machine, so nothing stands in for the link (ADR-0374 §3:1)."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store if wired else None)
    _, request = await rig.ask()
    if wired:
        store.fail_next()

    await rig.tapped(rig.tap(request), 9)

    await _changes_nothing(rig, request, 9)


# --- a tap answers only at normal or above (ADR-0377 §3:1 as ADR-0413 §4:8 replaces it) -----

#: A second call, which leaves the hub: whatever its kind's rows ask, a tap answers it only at
#: normal or above (ADR-0418 §10:2 keeps the built condition beside the ticket's check).
_SEND: Final = ToolDefinition.model_validate(
    {**_BOOK.model_dump(), "id": "send", "capability": "send"}
)


async def _below_level(rig: _Rig, request: ApprovalRequest, update_id: int) -> None:
    """§3:3, §3:4: the request as it was, no card edited, nothing woken; the callback
    answered with the one fixed text, its answer claimed on the intake record (§13:2)."""
    assert rig.fake.answered == (("callback-1", TAP_NOT_ANSWERED_LINE),)
    assert await rig.request(str(request.id)) == request
    assert rig.edits() == 0
    assert rig.woken == 0
    assert set(await rig.intake.recorded([update_id])) == {update_id}


# --- and a tap settles a request only from among its addressees (ADR-0418 §7:3) ---------------

#: A person the hub does not admit, whose identifier sorts before the owner's, so a request
#: addressed to both derives its person as this one (ADR-0441 §3:1).
_FIRST: Final = "person:a-first"


def _addressed_to(
    rig: _Rig, request: ApprovalRequest, addressees: tuple[str, ...]
) -> ApprovalRequest:
    """``request`` as the store holds it, asking ``addressees`` in place of its one person.

    Until Q2c no writer asks more than one person (ADR-0441 §2:3), so the case is put into
    the store directly, as a later writer would leave it.
    """
    asked = ApprovalRequest.model_validate({**request.model_dump(), "addressees": addressees})
    rig.plans._requests[str(request.id)] = asked
    return asked


async def test_a_tap_settles_a_request_that_asks_the_tapper_beside_another() -> None:
    """§7:3: the owner at normal is among the addressees, so the tap settles the request,
    though its derived person, the first addressee, is someone else; the answer records
    the owner as its speaker."""
    rig = _Rig()
    _, request = await rig.ask()
    asked = _addressed_to(rig, request, (_FIRST, OWNER_PERSON_ID))
    assert asked.person == _FIRST

    await rig.tapped(rig.tap(asked))

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.APPROVED
    assert held.answer is not None
    assert (held.answer.speaker, held.answer.sureness) == (OWNER_PERSON_ID, Sureness.NORMAL)
    assert rig.fake.answered == (("callback-1", "Approved."),)


async def test_a_tap_by_a_person_the_request_does_not_ask_changes_nothing() -> None:
    """§7:3: "any other answer settles nothing": the owner is not among the addressees."""
    rig = _Rig()
    _, request = await rig.ask()
    asked = _addressed_to(rig, request, (_FIRST,))

    await rig.tapped(rig.tap(asked), 9)

    await _changes_nothing(rig, asked, 9)


async def test_a_tap_from_an_addressee_below_normal_does_not_answer() -> None:
    """§7:3: among the addressees but arrived at weak, the tap settles nothing."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store)
    _, request = await rig.ask(tool=_SEND)
    asked = _addressed_to(rig, request, (_FIRST, OWNER_PERSON_ID))
    await _lowered(store, Sureness.WEAK)

    await rig.tapped(rig.tap(asked), 9)

    await _below_level(rig, asked, 9)


@pytest.mark.parametrize("approve", [True, False], ids=["approve", "deny"])
async def test_a_tap_from_the_person_below_the_calls_level_does_not_answer(approve: bool) -> None:
    """§3:1 as ADR-0413 §4:8 replaces it: at weak, a card is not answered, Approve and Deny
    alike (§10's "a Deny needs the same level as an Approve")."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store)
    _, request = await rig.ask(tool=_SEND)
    await _lowered(store, Sureness.WEAK)

    await rig.tapped(rig.tap(request, approve=approve), 9)

    await _below_level(rig, request, 9)


async def test_a_tap_at_the_calls_level_answers_it() -> None:
    """§3:1: the owner at normal answers a card, as on 348ff39e7."""
    rig = _Rig()
    _, request = await rig.ask(tool=_SEND)

    await rig.tapped(rig.tap(request))

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.APPROVED
    assert held.answer is not None
    assert (held.answer.speaker, held.answer.sureness) == (OWNER_PERSON_ID, Sureness.NORMAL)
    assert rig.fake.answered == (("callback-1", "Approved."),)
    assert rig.woken == 1


async def test_below_the_level_a_tap_on_an_expired_request_is_answered_with_its_state() -> None:
    """§3:1 weighs a tap that could answer: on a request past its expiry no tap can, so
    the store's step answers it with the request's state, as for any tap (§4:9, §3:5)."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store)
    _, request = await rig.ask(tool=_SEND)
    await _lowered(store, Sureness.WEAK)
    rig.clock.at = AT + DAY

    await rig.tapped(rig.tap(request))

    assert rig.fake.answered == (("callback-1", "This request has expired."),)
    assert (await rig.request(str(request.id))).answer is None


class _HeldIdentities:
    """Over a :class:`FakeIdentityStore`, ``store``: its first ``find_link`` after
    :meth:`hold` waits until a case lets it go, so a tap's tapper is read while another tap
    lands; later reads do not wait."""

    def __init__(self, store: FakeIdentityStore) -> None:
        self.store = store
        self.held = False
        self.reading = asyncio.Event()
        self.go = asyncio.Event()
        read = store.find_link

        async def find_link(account: Account) -> Link | None:
            if self.held and not self.reading.is_set():
                self.reading.set()
                await self.go.wait()
            return await read(account)

        store.find_link = find_link  # type: ignore[method-assign]  # the read a case holds

    def hold(self) -> None:
        self.held = True


async def test_below_the_level_a_tap_another_answered_meanwhile_is_answered_its_state() -> None:
    """§4:9: the owner's weak tap is read through its link; the request is denied meanwhile;
    the weak tap marks nothing and is answered with the state the first tap gave it."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store)
    _, request = await rig.ask(tool=_SEND)
    await _lowered(store, Sureness.WEAK)
    holding = _HeldIdentities(store)
    holding.hold()

    weak = asyncio.ensure_future(rig.tapped(rig.tap(request), 9))
    await holding.reading.wait()
    await rig.plans.answer_approval_request(
        str(request.id),
        ApprovalRequestState.DENIED,
        ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
    )
    holding.go.set()
    await weak

    assert rig.fake.answered == (("callback-1", "This request was already denied."),)
    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.DENIED
    assert held.answer is not None
    assert held.answer.who is ApprovalGiver.USER_TAP_ON_HUB_PANEL


async def test_below_the_level_a_tap_held_already_answers_nothing_again() -> None:
    """§5:9: a repeated fetch of a tap the intake record holds answered sends nothing."""
    store = FakeIdentityStore(configured=(_LINE_ACCOUNT,))
    rig = _Rig(identities=store)
    _, request = await rig.ask(tool=_SEND)
    await _lowered(store, Sureness.WEAK)
    callback = rig.tap(request)
    await rig.tapped(callback, 7)

    await rig.tapped(callback, 7)

    assert rig.fake.answered == (("callback-1", TAP_NOT_ANSWERED_LINE),)


async def test_a_deny_is_marked_and_answered() -> None:
    """§4:9: a deny grants no ticket (§5:9), and the card says denied."""
    rig = _Rig()
    _, request = await rig.ask()

    await rig.tapped(rig.tap(request, approve=False))

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.DENIED
    assert held.ticket is None
    assert rig.fake.answered == (("callback-1", "Denied."),)
    assert rig.shown(held).endswith("Denied.")


async def test_two_taps_racing_the_first_wins_and_the_later_is_answered_with_its_state() -> None:
    """§4:9, §9:4: Approve and Deny tapped at once; one store step lands first, and the
    other changes nothing and is answered with the request's state."""
    rig = _Rig()
    _, request = await rig.ask()
    approve, deny = rig.tap(request), rig.tap(request, approve=False)

    await asyncio.gather(rig.tapped(approve, 1), rig.tapped(deny, 2))

    held = await rig.request(str(request.id))
    answers = dict(rig.fake.answered)
    first, later = (
        ("callback-1", "callback-2")
        if held.state is ApprovalRequestState.APPROVED
        else ("callback-2", "callback-1")
    )
    assert answers[first] in {"Approved.", "Denied."}
    assert answers[later] == f"This request was already {held.state.value}."
    assert held.answer is not None


async def test_a_tap_after_the_first_is_answered_with_the_state_and_changes_nothing() -> None:
    """§4:9: the first tap won; a later one, on the other button, is answered with it."""
    rig = _Rig()
    _, request = await rig.ask()
    await rig.tapped(rig.tap(request), 1)
    answered = await rig.request(str(request.id))

    await rig.tapped(rig.tap(request, approve=False), 2)

    assert await rig.request(str(request.id)) == answered
    assert rig.fake.answered[-1] == ("callback-2", "This request was already approved.")


async def test_a_tap_after_expiry_is_answered_with_the_state_and_the_card_shows_it() -> None:
    """§3:5, §4:9: a tap at or past expiry changes nothing; it is answered so, the card
    shows the request expired, and the sensor is woken to end it."""
    rig = _Rig()
    _, request = await rig.ask()
    rig.clock.at = AT + DAY
    woken = rig.woken

    await rig.tapped(rig.tap(request))

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.PENDING, "the sensor's to end"
    assert held.answer is None
    assert rig.fake.answered == (("callback-1", "This request has expired."),)
    assert rig.shown(held).endswith("Expired: it was not answered in time.")
    assert rig.fake.buttons == {}
    assert rig.woken == woken + 1


async def test_a_tap_held_already_carries_nothing_out_again() -> None:
    """§5:9: a repeated fetch of a tap the intake record holds answered changes nothing."""
    rig = _Rig()
    _, request = await rig.ask()
    callback = rig.tap(request)
    await rig.tapped(callback, 7)

    await rig.tapped(callback, 7)

    assert len(rig.fake.answered) == 1


class _TokenReadFails(FakePlanStore):
    """A plan store whose read by card token fails while ``failing`` is set."""

    failing = False

    async def approval_request_by_token(self, token: str, /) -> ApprovalRequest | None:
        if self.failing:
            raise PlanningError("the store is down")
        return await super().approval_request_by_token(token)


@pytest.mark.parametrize(
    "data",
    ["no-such-token:y", "no-such-token:n", "no-separator", "token:maybe", ":y", "", None],
    ids=["unknown-approve", "unknown-deny", "no-verb", "another-verb", "no-token", "empty", "none"],
)
async def test_a_tap_whose_token_resolves_to_no_request_is_not_answered(data: str | None) -> None:
    """ADR-0362 §4:4: an answer goes ahead only where the token resolves to a request, so
    a token no card carries, or data that is no token, is answered nothing and changes
    nothing; the callback's spinner times out on the phone."""
    rig = _Rig()
    _, request = await rig.ask()
    update = rig.fake.tap(9, message_id=500, data=data)
    assert update.callback is not None

    await rig.tapped(update.callback, 9)

    await _changes_nothing(rig, request, 9)


async def test_a_tap_whose_token_the_store_cannot_read_is_not_answered() -> None:
    """ADR-0362 §4:4: where the store cannot say the token resolves to a request, no
    answer goes ahead and nothing changes; a later tap, once it can, is carried out."""
    plans = _TokenReadFails(now=_Clock())
    rig = _Rig(plans=plans)
    _, request = await rig.ask()
    callback = rig.tap(request)
    plans.failing = True

    await rig.tapped(callback, 9)

    await _changes_nothing(rig, request, 9)
    plans.failing = False
    await rig.tapped(callback, 10)
    assert rig.fake.answered == (("callback-1", "Approved."),)
    assert (await rig.request(str(request.id))).state is ApprovalRequestState.APPROVED


async def _guests_request(rig: _Rig, person: str) -> ApprovalRequest:
    """Another person's request, its card posted: seeded in the store, as no work writes it.

    ADR-0393 §2:3: a request is scored and marked for its home's people, and no write may
    carry a set naming a person but the owner, so ``request_approval`` writes no other
    person's request in this milestone. The store holds one only as a case seeds it, with
    a score and a mark a write may carry.
    """
    request = ApprovalRequest(
        id="approval:guest",
        addressees=(person,),
        activation_id="act-ask",
        round="round:ask",
        call=RequestedCall(tool=_BOOK, values={"date": "2026-11-02"}),
        why="You asked me to book the table.",
        written_at=rig.clock(),
        expires_at=rig.clock() + DAY,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    effect = ActivationEffect(
        id="effect:guest",
        activation_id="act-ask",
        round="round:ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:guest",
        claimed_at=rig.clock(),
        request="approval:guest",
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    written = await rig.plans.write_approval_request(request, effect, match=None)
    assert written.request is not None
    await rig.cards.post(
        written.request, CardFacts(origin=None, read_outside=False), plans=rig.plans
    )
    return await rig.request("approval:guest")


async def test_a_tap_on_another_persons_request_is_not_answered() -> None:
    """ADR-0362 §4:4, ADR-0377 §3:5: an answer goes ahead only where the tapper, read
    through the link, is the request's person; another person's request is answered
    nothing, whatever person the cards were built for (ADR-0377 §8)."""
    rig = _Rig()
    request = await _guests_request(rig, "person:guest")
    as_the_guests = rig.over(rig.fake, person="person:guest")

    await rig.tapped(rig.tap(request), 9)
    await as_the_guests.tap(rig.tap(request), partial(rig.intake.claim_reply, 10))

    await _changes_nothing(rig, request, 9)
    assert await rig.intake.recorded([10]) == {}


async def test_a_tap_on_a_known_card_after_an_unknown_one_is_still_answered() -> None:
    """A tap that resolved to nothing leaves the next tap on a known card as it was."""
    rig = _Rig()
    _, request = await rig.ask()
    known = rig.tap(request)
    unknown = rig.fake.tap(9, message_id=500, data="no-such-token:y")
    assert unknown.callback is not None
    await rig.tapped(unknown.callback, 9)

    await rig.tapped(known, 10)

    assert rig.fake.answered == ((known.callback_id, "Approved."),)
    assert (await rig.request(str(request.id))).state is ApprovalRequestState.APPROVED


async def test_a_tap_whose_answer_was_rate_limited_is_answered_again() -> None:
    """ADR-0323 §6:3, §13:2: each try is claimed on the intake record, as a fixed reply's."""
    rig = _Rig()
    _, request = await rig.ask()
    callback = rig.tap(request)
    rig.fake.fail_next(TelegramFailure.RATE_LIMITED, retry_after_seconds=1)

    await rig.tapped(callback)

    assert rig.fake.answered == (("callback-1", "Approved."),)


# --- the edits (§4:5) ---------------------------------------------------------------------


async def test_the_card_is_edited_on_each_state_change_and_not_when_nothing_changed() -> None:
    """§4:5: approved, and after a yes used or not used; each change edited once."""
    rig = _Rig()
    _, used = await rig.ask(date="2026-11-02")
    _, voided = await rig.ask(date="2026-11-03")
    await rig.cards.refresh()
    assert rig.edits() == 0, "nothing changed since each card was posted"
    tap = ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN)
    for one in (used, voided):
        step = await rig.plans.answer_approval_request(
            str(one.id), ApprovalRequestState.APPROVED, tap
        )
        assert step.answer is ApprovalStepAnswer.CHANGED

    await rig.cards.refresh()

    assert rig.shown(await rig.request(str(used.id))).endswith("Approved: not used yet.")
    await rig.plans.void_approval_ticket(str(voided.id))
    await rig.cards.refresh()
    await rig.cards.refresh()

    assert rig.shown(await rig.request(str(voided.id))).endswith("Approved, not used.")
    assert rig.edits() == 3


async def test_an_expiry_and_a_deny_on_the_panel_are_shown_on_their_cards() -> None:
    """§4:5: expired, and denied from the other surface; the buttons go with them."""
    rig = _Rig()
    _, expiring = await rig.ask(date="2026-11-02")
    _, denied = await rig.ask(date="2026-11-03")
    await rig.plans.answer_approval_request(
        str(denied.id),
        ApprovalRequestState.DENIED,
        ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
    )
    rig.clock.at = AT + DAY
    await rig.plans.expire_approval_request(str(expiring.id), AT + DAY)

    await rig.cards.refresh()

    assert rig.shown(await rig.request(str(expiring.id))).endswith(
        "Expired: it was not answered in time."
    )
    assert rig.shown(await rig.request(str(denied.id))).endswith("Denied.")
    assert rig.fake.buttons == {}


def _sensor(rig: _Rig, pushed: list[str]) -> ApprovalsSensor:
    """The Approvals channel's sensor over the rig's stores, its push recorded."""

    async def push(request: ApprovalRequest, activation_id: str | None) -> None:
        del activation_id
        pushed.append(str(request.id))

    return ApprovalsSensor(
        plans=rig.plans,
        memory=rig.memory,
        push=push,
        is_running=lambda _activation: False,
        closing=lambda: False,
        recheck=timedelta(seconds=30),
        now=rig.clock,
    )


async def test_an_expiry_the_sensor_ends_at_a_look_is_shown_on_its_card_with_no_work() -> None:
    """ADR-0403 §2:1-§2:2: the sensor's look ends it expired and pushes it nowhere; the
    card is still edited to say so, waiting on no work."""
    rig = _Rig()
    _, request = await rig.ask()
    pushed: list[str] = []
    rig.clock.at = AT + DAY

    await _sensor(rig, pushed).look()
    await rig.cards.refresh()

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.EXPIRED
    assert held.pushed_to is None
    assert pushed == [], "no work is admitted for it"
    assert rig.shown(held).endswith("Expired: it was not answered in time.")
    assert rig.fake.buttons == {}


async def test_at_a_start_an_expiry_the_sensor_ends_is_shown_on_its_card_with_no_work() -> None:
    """ADR-0403 §2:3: after days down, the first pass and look of a fresh sensor end it
    expired and push it nowhere; a fresh line's cards still show it expired."""
    rig = _Rig()
    _, request = await rig.ask()
    pushed: list[str] = []
    rig.clock.at = AT + timedelta(days=3)
    sensor = _sensor(rig, pushed)

    assert await sensor.settle_restart()
    await sensor.look()
    await rig.over(rig.fake).refresh()

    held = await rig.request(str(request.id))
    assert held.state is ApprovalRequestState.EXPIRED
    assert held.pushed_to is None
    assert pushed == [], "no work is admitted for it"
    assert rig.shown(held).endswith("Expired: it was not answered in time.")
    assert rig.fake.buttons == {}


async def test_a_failed_edit_changes_nothing_in_the_store_and_a_retryable_one_is_tried_again() -> (
    None
):
    """§4:5: an edit that fails changes nothing in the store; one Telegram may retry is
    tried again at the next read, and one it refused is not sent again."""
    rig = _Rig()
    _, request = await rig.ask()
    await rig.plans.answer_approval_request(
        str(request.id),
        ApprovalRequestState.DENIED,
        ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
    )
    before = await rig.request(str(request.id))
    rig.fake.fail_next(TelegramFailure.NOT_WRITTEN)

    await rig.cards.refresh()

    assert await rig.request(str(request.id)) == before
    assert rig.shown(before).endswith("Waiting for your answer.")
    await rig.cards.refresh()
    assert rig.shown(before).endswith("Denied.")
    await rig.cards.refresh()
    assert rig.edits() == 2


async def test_after_a_start_a_card_whose_request_changed_meanwhile_is_edited() -> None:
    """§4:5: a fresh process reads the person's recent requests once; a card whose request
    changed while the hub was down is edited, its facts read from the asking episode."""
    rig = _Rig()
    _, request = await rig.ask(read_outside=False)
    await rig.plans.answer_approval_request(
        str(request.id),
        ApprovalRequestState.APPROVED,
        ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
    )
    restarted = rig.over(rig.fake)

    await restarted.refresh()

    text = rig.shown(await rig.request(str(request.id)))
    assert text.endswith("Approved: not used yet.")
    assert OUTSIDE_LINE in text, "no episode says otherwise: the cautious reading"


async def test_a_card_posted_while_a_refresh_reads_stays_watched() -> None:
    """A card posted while the refresh's read is out is not in that read, and is still
    edited when its request changes (review round 1)."""
    rig = _Rig()
    _, first = await rig.ask(date="2026-11-02")
    reading = asyncio.Event()
    release = asyncio.Event()
    read = rig.plans.approval_requests

    async def held_read(request_ids: Sequence[str], /) -> tuple[ApprovalRequest, ...]:
        found = await read(request_ids)
        reading.set()
        await release.wait()
        return found

    rig.plans.approval_requests = held_read  # type: ignore[method-assign]  # the read held open
    refreshing = asyncio.ensure_future(rig.cards.refresh())
    await reading.wait()
    _, second = await rig.ask(date="2026-11-03")
    release.set()
    await refreshing
    rig.plans.approval_requests = read  # type: ignore[method-assign]
    await rig.plans.answer_approval_request(
        str(second.id),
        ApprovalRequestState.DENIED,
        ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
    )

    await rig.cards.refresh()

    assert rig.shown(await rig.request(str(second.id))).endswith("Denied.")
    assert first.id != second.id


async def test_after_days_down_a_card_still_pending_at_the_stop_shows_it_expired() -> None:
    """A card pending when the hub stopped is watched after a start whatever its age, so
    the expiry the sensor records at its first look is shown (review round 1)."""
    rig = _Rig()
    _, request = await rig.ask()
    rig.clock.at = AT + timedelta(days=3)
    restarted = rig.over(rig.fake)

    await restarted.refresh()
    await rig.plans.expire_approval_request(str(request.id), rig.clock.at)
    await restarted.refresh()

    assert rig.shown(await rig.request(str(request.id))).endswith(
        "Expired: it was not answered in time."
    )
    assert rig.fake.buttons == {}


async def test_a_card_at_the_limit_whose_state_outgrows_it_shows_the_short_card() -> None:
    """§4:4-§4:5: a pending card of one full message that expires shows the card too long
    to post, with no buttons, rather than keeping its pending text (review round 1)."""
    rig = _Rig()
    probe = ApprovalRequest(
        id="approval:probe",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-ask",
        round="round:ask",
        call=RequestedCall(tool=_BOOK, values={"date": ""}),
        why="You asked me to book the table.",
        written_at=AT,
        expires_at=AT + DAY,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    base = telegram_length(card_text(probe, CardFacts(origin=None, read_outside=False), now=AT))
    _, request = await rig.ask(date="x" * (TELEGRAM_MESSAGE_LIMIT - base))
    assert telegram_length(rig.shown(request)) == TELEGRAM_MESSAGE_LIMIT
    assert rig.fake.buttons, "posted whole, with its buttons"
    rig.clock.at = AT + DAY

    await rig.cards.refresh()

    text = rig.shown(request)
    assert CARD_TOO_LONG_LINE in text
    assert text.endswith("Expired: it was not answered in time.")
    assert rig.fake.buttons == {}


async def test_after_days_down_a_card_the_sensor_ended_first_is_still_put_right() -> None:
    """After a start every card is checked, whatever its age: one whose request the sensor
    expired before the line's first read is edited too (review round 2)."""
    rig = _Rig()
    _, request = await rig.ask()
    rig.clock.at = AT + timedelta(days=10)
    await rig.plans.expire_approval_request(str(request.id), rig.clock.at)
    restarted = rig.over(rig.fake)

    await restarted.refresh()

    assert rig.shown(await rig.request(str(request.id))).endswith(
        "Expired: it was not answered in time."
    )
    assert rig.fake.buttons == {}


async def test_a_starts_checks_of_settled_cards_are_made_a_few_at_each_read() -> None:
    """A start never holds the loop on a long run of edits: newest first, a few a read."""
    rig = _Rig()
    asked = [(await rig.ask(date=f"2026-11-{day:02d}"))[1] for day in range(1, 13)]
    for one in asked:
        await rig.plans.answer_approval_request(
            str(one.id),
            ApprovalRequestState.DENIED,
            ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
        )
    restarted = rig.over(rig.fake)

    await restarted.refresh()
    first = rig.edits()
    await restarted.refresh()

    assert first == 8
    assert rig.edits() == 12
    assert rig.shown(await rig.request(str(asked[-1].id))).endswith("Denied.")
    assert rig.shown(await rig.request(str(asked[0].id))).endswith("Denied.")


async def test_edits_failing_again_and_again_stay_within_a_reads_bound() -> None:
    """A read makes at most eight edits, retries included, so edits that keep failing
    never grow into a run that holds the reader's loop (review round 3)."""
    rig = _Rig()
    asked = [(await rig.ask(date=f"2026-11-{day:02d}"))[1] for day in range(1, 25)]
    for one in asked:
        await rig.plans.answer_approval_request(
            str(one.id),
            ApprovalRequestState.DENIED,
            ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
        )
    restarted = rig.over(rig.fake)
    for _ in range(100):
        rig.fake.fail_next(TelegramFailure.NOT_WRITTEN)

    made: list[int] = []
    for _ in range(4):
        before = rig.edits()
        await restarted.refresh()
        made.append(rig.edits() - before)

    assert made == [8, 8, 8, 8]


async def test_pending_cards_never_starve_a_starts_check_of_a_settled_one() -> None:
    """Eight pending cards and one denied before its edit: after a start the denied card
    is put right within two reads, and later reads cost nothing (review round 4)."""
    rig = _Rig()
    asked = [(await rig.ask(date=f"2026-11-{day:02d}"))[1] for day in range(1, 10)]
    denied = asked[0]
    await rig.plans.answer_approval_request(
        str(denied.id),
        ApprovalRequestState.DENIED,
        ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
    )
    restarted = rig.over(rig.fake)

    await restarted.refresh()
    await restarted.refresh()
    settled = rig.edits()
    await restarted.refresh()

    assert rig.shown(await rig.request(str(denied.id))).endswith("Denied.")
    assert rig.edits() == settled, "the pending cards, checked once, cost no further edit"
