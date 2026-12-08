"""The approvals panel past the shared suite: the sensor's wake, and the card's facts.

The shared suite (``approvals_panel_contract``) holds the engine, the canonical fake and
the wire client to the panel's read and tap. What it cannot observe is what each
implementation does beside the store: the engine wakes the Approvals channel's sensor
once a tap's step has landed (ADR-0361 §3:4, §4:9), and a tap is a command, never
perceived, so it admits no activation (§4:7). And the facts a card shows beside its
request are read from the asking activation whether it still runs or has frozen, and
read the cautious way where its episode cannot be read (§2:11).
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from approvals_panel_contract import (
    APPROVALS_AT,
    BOOK,
    HUB_CHAT,
    hold_asking_episode,
    hold_request,
)
from test_engine_contract import _wire

from ai_assistant.core.channel_validation import most_sureness
from ai_assistant.core.device_context import serving_device
from ai_assistant.core.types import (
    HUB_DEVICE_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    ApprovalCardState,
    ApprovalChoice,
    ApprovalPanelTapAnswer,
    ApprovalRequestState,
    ChannelContext,
    Link,
    RecordedCall,
    RecordedChannelTrigger,
    RecordedTextInput,
    RequestingDevice,
    Sureness,
    ToolDefinition,
    WholeTextReply,
    said_score,
)
from ai_assistant.orchestration.approval_calls import CardFacts
from ai_assistant.orchestration.engine import (
    approval_card_facts,
    episode_card_facts,
    tap_on_approval_panel,
)
from ai_assistant.orchestration.work_facts import CHAT_ACCOUNT_KIND
from ai_assistant.testing import (
    FakeAssistantEngine,
    FakeIdentityStore,
    FakeMemoryStore,
    FakePlanStore,
)
from ai_assistant.testing.parties import OWNERS_WORDS
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import ApprovalRequest
    from ai_assistant.orchestration.engine import Engine


def _engine(
    woken: list[None],
    *,
    identities: FakeIdentityStore | None = None,
) -> tuple[Engine, FakePlanStore]:
    plans = FakePlanStore(now=lambda: APPROVALS_AT)
    engine = _wire(
        plans=plans,
        memory=FakeMemoryStore(now=lambda: APPROVALS_AT),
        now=lambda: APPROVALS_AT,
        identities=identities,
    )
    # The sensor's wake, observed: this subject wires no Approvals channel, so the
    # engine's own would wake nothing.
    engine.approvals_changed = lambda: woken.append(None)  # type: ignore[method-assign]
    return engine, plans


async def test_a_tap_that_lands_wakes_the_sensor_and_admits_nothing() -> None:
    """§3:4, §4:7, §4:9: the sensor pushes the outcome; the tap starts no activation."""
    woken: list[None] = []
    engine, plans = _engine(woken)
    await engine.start()
    try:
        await hold_request(plans, "approval:1")

        tapped = await engine.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)

        assert tapped.answer is ApprovalPanelTapAnswer.ANSWERED
        assert woken == [None]
        assert (await engine.episodes()).items == ()
    finally:
        await engine.aclose()


async def test_a_tap_past_the_expiry_wakes_the_sensor_to_end_it() -> None:
    """§3:5: the sensor ends it expired at its next look, as the line's tap has it."""
    woken: list[None] = []
    engine, plans = _engine(woken)
    await engine.start()
    try:
        await hold_request(plans, "approval:1", ago=timedelta(hours=25))

        tapped = await engine.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)

        assert tapped.answer is ApprovalPanelTapAnswer.EXPIRED
        assert woken == [None]
    finally:
        await engine.aclose()


async def test_a_tap_that_changes_nothing_wakes_nothing() -> None:
    woken: list[None] = []
    engine, plans = _engine(woken)
    await engine.start()
    try:
        await hold_request(plans, "approval:1")
        await engine.tap_approval("approval:1", choice=ApprovalChoice.DENY)
        woken.clear()

        again = await engine.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)
        unknown = await engine.tap_approval("approval:none", choice=ApprovalChoice.APPROVE)

        assert again.answer is ApprovalPanelTapAnswer.ALREADY_ANSWERED
        assert unknown.answer is ApprovalPanelTapAnswer.UNKNOWN
        assert woken == []
    finally:
        await engine.aclose()


async def test_the_fake_counts_the_wake_where_the_engine_runs_it() -> None:
    fake = FakeAssistantEngine()
    fake.approval_clock = lambda: APPROVALS_AT
    fake.plan_store = FakePlanStore(now=lambda: APPROVALS_AT)
    await hold_request(fake.plan_store, "approval:1")

    await fake.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)
    await fake.tap_approval("approval:1", choice=ApprovalChoice.DENY)

    assert fake.approvals_woken == 1


# --- who tapped, and how sure (ADR-0377 §2:4, §4:1) ---

#: The owner's phone, as the hub chat's account for that device (ADR-0298 §2:1).
_PHONE: Final = Account(kind=CHAT_ACCOUNT_KIND, identifier="phone")


async def _tapped_from(
    device: str,
    identities: FakeIdentityStore | None,
    *,
    through: str | None = None,
    tool: ToolDefinition = BOOK,
    woken: list[None] | None = None,
) -> tuple[ApprovalPanelTapAnswer, ApprovalRequest]:
    """A tap on the panel from ``device``, as the wire server serves it; what it recorded.

    ``through`` is the connecting device where a gateway named ``device`` (ADR-0378 §4:7).
    The request is for ``tool``'s call.
    """
    engine, plans = _engine([] if woken is None else woken, identities=identities)
    await engine.start()
    try:
        await hold_request(plans, "approval:1", tool=tool)
        requesting = RequestingDevice(device_id=device, connecting_device_id=through or device)
        with serving_device(requesting):
            tapped = await engine.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)
        (held,) = await plans.approval_requests(["approval:1"])
    finally:
        await engine.aclose()
    return tapped.answer, held


async def test_a_tap_records_the_requesting_devices_link_at_its_level() -> None:
    """§2:4, §4:1: the hub chat's account for the requesting device, read at the façade,
    as a message written from it is: at normal it answers and is recorded at normal; its
    lowering included, at weak it answers nothing (§3:1 as ADR-0413 §4:8 replaces it)."""
    answer, held = await _tapped_from("phone", FakeIdentityStore(configured=(_PHONE,)))

    assert answer is ApprovalPanelTapAnswer.ANSWERED
    assert held.state is ApprovalRequestState.APPROVED
    assert held.answer is not None
    assert (held.answer.speaker, held.answer.sureness) == (OWNER_PERSON_ID, Sureness.NORMAL)

    lowered, untouched = await _tapped_from("phone", await _phone_at(Sureness.WEAK))

    assert lowered is ApprovalPanelTapAnswer.NOT_ANSWERED
    assert untouched.answer is None


async def test_a_tap_from_a_device_no_link_ties_is_anyone_elses() -> None:
    """§2:1, §3:5: an account no link ties is no one's, at none, so its tap is dealt with
    as one on a request that is not the person's: nothing changes, nothing is shown."""
    answer, held = await _tapped_from("stranger", FakeIdentityStore(configured=(_PHONE,)))

    assert answer is ApprovalPanelTapAnswer.UNKNOWN
    assert held.state is ApprovalRequestState.PENDING
    assert held.answer is None


async def test_a_tap_from_a_device_whose_link_stands_at_none_is_anyone_elses() -> None:
    """§3:5, ADR-0368 §9:4: at none the tapper is unidentified, whoever the link names."""
    identities = FakeIdentityStore(configured=(_PHONE,))
    link = await identities.find_link(_PHONE)
    assert link is not None
    await identities.lower(link.id, UNKNOWN, by=OWNER_PERSON_ID)

    answer, held = await _tapped_from("phone", identities)

    assert answer is ApprovalPanelTapAnswer.UNKNOWN
    assert held.answer is None


async def test_where_the_links_cannot_be_read_the_hubs_machine_is_the_owners() -> None:
    """ADR-0374 §2:2, §3: no store wired; the hub's own machine is the owner's at the hub
    chat's most, and answers; any other device is no one's, at none, and changes nothing."""
    _, from_hub = await _tapped_from("hub", None)
    phone, from_phone = await _tapped_from("phone", None)

    assert from_hub.answer is not None
    assert (from_hub.answer.speaker, from_hub.answer.sureness) == (
        OWNER_PERSON_ID,
        most_sureness(CHAT_ACCOUNT_KIND),
    )
    assert phone is ApprovalPanelTapAnswer.UNKNOWN
    assert from_phone.answer is None


# --- a tap settles a request only from among its addressees (ADR-0418 §7:3) ---------------

#: A person the hub does not admit, whose identifier sorts before the owner's, so a request
#: addressed to both derives its person as this one (ADR-0441 §3:1).
_FIRST: Final = "person:a-first"


async def _panel_tap_on(
    addressees: tuple[str, ...], identities: FakeIdentityStore
) -> tuple[ApprovalPanelTapAnswer, ApprovalRequest]:
    """The panel's tap from the owner's phone on a request asking ``addressees``.

    Until Q2c no writer asks more than one person (ADR-0441 §2:3), and whose panel shows a
    request asking several is a later decision's (§3, §14), so the tap is carried out over
    a store holding the request as a later writer would leave it, unbound.
    """
    from ai_assistant.core.types import ApprovalRequest  # noqa: PLC0415 — runtime, one case

    plans = FakePlanStore(now=lambda: APPROVALS_AT)
    request = await hold_request(plans, "approval:1")
    plans._requests["approval:1"] = ApprovalRequest.model_validate(
        {**request.model_dump(), "addressees": addressees}
    )

    async def facts_of(requests: Sequence[ApprovalRequest]) -> dict[str, CardFacts]:
        return {str(one.id): CardFacts(origin=None, read_outside=False) for one in requests}

    tapped, _ = await tap_on_approval_panel(
        plans,
        facts_of,
        "approval:1",
        ApprovalChoice.APPROVE,
        identities=identities,
        device=RequestingDevice(device_id="phone", connecting_device_id="phone"),
        now=APPROVALS_AT,
        max_bytes=1_000_000,
    )
    (held,) = await plans.approval_requests(["approval:1"])
    return tapped.answer, held


async def test_a_panel_tap_settles_a_request_that_asks_the_tapper_beside_another() -> None:
    """§7:3: the owner at normal is among the addressees, so the tap settles the request,
    though its derived person, the first addressee, is someone else."""
    answer, held = await _panel_tap_on(
        (_FIRST, OWNER_PERSON_ID), FakeIdentityStore(configured=(_PHONE,))
    )

    assert held.person == _FIRST
    assert answer is ApprovalPanelTapAnswer.ANSWERED
    assert held.state is ApprovalRequestState.APPROVED
    assert held.answer is not None
    assert (held.answer.speaker, held.answer.sureness) == (OWNER_PERSON_ID, Sureness.NORMAL)


async def test_a_panel_tap_by_a_person_the_request_does_not_ask_changes_nothing() -> None:
    """§7:3: "any other answer settles nothing", and nothing of the request is shown."""
    answer, held = await _panel_tap_on((_FIRST,), FakeIdentityStore(configured=(_PHONE,)))

    assert answer is ApprovalPanelTapAnswer.UNKNOWN
    assert held.state is ApprovalRequestState.PENDING
    assert held.answer is None


async def test_a_panel_tap_from_an_addressee_below_normal_does_not_answer() -> None:
    """§7:3: among the addressees but arrived at weak, the tap settles nothing."""
    answer, held = await _panel_tap_on((_FIRST, OWNER_PERSON_ID), await _phone_at(Sureness.WEAK))

    assert answer is ApprovalPanelTapAnswer.NOT_ANSWERED
    assert held.state is ApprovalRequestState.PENDING
    assert held.answer is None


#: A gateway the owner marked, linked to the owner as the phone is.
_GATEWAY: Final = Account(kind=CHAT_ACCOUNT_KIND, identifier="gateway-1")


async def test_a_tap_through_a_gateway_is_read_from_both_devices() -> None:
    """ADR-0378 §4:7: the identity both hub chat accounts tie, at the lower level: the
    gateway's lowered link puts a tap through it at weak, which answers nothing (§3:1 as
    ADR-0413 §4:8 replaces it); the phone alone, at normal, answers, keeping B5's shape
    (ADR-0377 §4:1)."""
    identities = FakeIdentityStore(configured=(_PHONE, _GATEWAY))
    link = await identities.find_link(_GATEWAY)
    assert link is not None
    await identities.lower(link.id, Sureness.WEAK, by=OWNER_PERSON_ID)

    answer, held = await _tapped_from("phone", identities, through="gateway-1")
    _, alone = await _tapped_from("phone", identities)

    assert answer is ApprovalPanelTapAnswer.NOT_ANSWERED
    assert held.answer is None
    assert alone.answer is not None
    assert (alone.answer.speaker, alone.answer.sureness) == (OWNER_PERSON_ID, Sureness.NORMAL)


async def test_a_tap_through_a_gateway_no_link_ties_is_anyone_elses() -> None:
    """ADR-0378 §4:7: where either device has no standing link, no identified person, so
    the tap changes nothing (ADR-0377 §3:5)."""
    answer, held = await _tapped_from(
        "phone", FakeIdentityStore(configured=(_PHONE,)), through="gateway-1"
    )

    assert answer is ApprovalPanelTapAnswer.UNKNOWN
    assert held.answer is None


async def test_the_fake_reads_a_tap_through_a_gateway_as_the_engine_does() -> None:
    """The canonical fake reads both devices' accounts, as the engine does (§4:7)."""
    fake = FakeAssistantEngine()
    fake.approval_clock = lambda: APPROVALS_AT
    fake.plan_store = FakePlanStore(now=lambda: APPROVALS_AT)
    fake.identities = FakeIdentityStore(configured=(_PHONE,))
    await hold_request(fake.plan_store, "approval:1")

    with serving_device(RequestingDevice(device_id="phone", connecting_device_id="gateway-1")):
        tapped = await fake.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)

    assert tapped.answer is ApprovalPanelTapAnswer.UNKNOWN
    (held,) = await fake.plan_store.approval_requests(["approval:1"])
    assert held.answer is None


async def test_the_fake_reads_the_tapper_as_the_engine_does() -> None:
    """The canonical fake reads its :attr:`identities` through the requesting device."""
    fake = FakeAssistantEngine()
    fake.approval_clock = lambda: APPROVALS_AT
    fake.plan_store = FakePlanStore(now=lambda: APPROVALS_AT)
    fake.identities = FakeIdentityStore(configured=(_PHONE,))
    await hold_request(fake.plan_store, "approval:1")

    with serving_device(RequestingDevice(device_id="phone")):
        await fake.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)

    (held,) = await fake.plan_store.approval_requests(["approval:1"])
    assert held.answer is not None
    assert held.answer.speaker == OWNER_PERSON_ID
    assert held.answer.sureness is not None


# --- a tap answers only at normal or above (ADR-0377 §3:1 as ADR-0413 §4:8 replaces it) ---


async def _phone_at(level: Sureness) -> FakeIdentityStore:
    identities = FakeIdentityStore(configured=(_PHONE,))
    link = await identities.find_link(_PHONE)
    assert link is not None
    await identities.lower(link.id, level, by=OWNER_PERSON_ID)
    return identities


async def test_a_tap_below_normal_answers_nothing_and_wakes_nothing() -> None:
    """§3:1 to §3:4: the owner's phone at weak; the panel reads no row for the level."""
    woken: list[None] = []
    answer, held = await _tapped_from("phone", await _phone_at(Sureness.WEAK), woken=woken)

    assert answer is ApprovalPanelTapAnswer.NOT_ANSWERED
    assert held.state is ApprovalRequestState.PENDING
    assert held.answer is None
    assert woken == []


async def test_a_tap_at_normal_answers_it_as_today() -> None:
    """§3:1, #3678: the owner at normal answers."""
    answer, held = await _tapped_from("phone", FakeIdentityStore(configured=(_PHONE,)))

    assert answer is ApprovalPanelTapAnswer.ANSWERED
    assert held.state is ApprovalRequestState.APPROVED


class _HeldIdentities:
    """Over a :class:`FakeIdentityStore`, ``store``: its first ``find_link`` of ``only`` after
    :meth:`hold` waits until a case lets it go, so a tap's tapper is read while another tap
    lands; later reads do not wait."""

    def __init__(self, store: FakeIdentityStore, only: Account) -> None:
        self.store = store
        self.held = False
        self.reading = asyncio.Event()
        self.go = asyncio.Event()
        read = store.find_link

        async def find_link(account: Account) -> Link | None:
            if self.held and account == only and not self.reading.is_set():
                self.reading.set()
                await self.go.wait()
            return await read(account)

        store.find_link = find_link  # type: ignore[method-assign]  # the read a case holds

    def hold(self) -> None:
        self.held = True


async def test_below_the_level_a_tap_another_answered_meanwhile_gets_its_state() -> None:
    """§4:9, ``ApprovalPanelTap``'s request as it now stands: the phone's weak tap is read
    through its link while the hub's own machine denies the request; the weak tap marks
    nothing and is answered ``already_answered`` with the request denied, never
    ``not_answered``."""
    identities = FakeIdentityStore(
        configured=(_PHONE, Account(kind=CHAT_ACCOUNT_KIND, identifier=HUB_DEVICE_ID))
    )
    link = await identities.find_link(_PHONE)
    assert link is not None
    await identities.lower(link.id, Sureness.WEAK, by=OWNER_PERSON_ID)
    engine, plans = _engine([], identities=identities)
    await engine.start()
    try:
        await hold_request(plans, "approval:1", tool=BOOK)
        holding = _HeldIdentities(identities, _PHONE)
        holding.hold()
        with serving_device(RequestingDevice(device_id="phone")):
            weak = asyncio.ensure_future(
                engine.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)
            )
        await holding.reading.wait()
        denied = await engine.tap_approval("approval:1", choice=ApprovalChoice.DENY)
        holding.go.set()
        tapped = await weak
    finally:
        await engine.aclose()

    assert denied.answer is ApprovalPanelTapAnswer.ANSWERED
    assert tapped.answer is ApprovalPanelTapAnswer.ALREADY_ANSWERED
    assert tapped.entry is not None
    assert tapped.entry.state is ApprovalCardState.DENIED


async def test_the_fake_weighs_a_tap_below_normal_as_the_engine_does() -> None:
    """The canonical fake answers nothing for a tap below normal, as the engine does."""
    fake = FakeAssistantEngine()
    fake.approval_clock = lambda: APPROVALS_AT
    fake.plan_store = FakePlanStore(now=lambda: APPROVALS_AT)
    fake.identities = await _phone_at(Sureness.WEAK)
    await hold_request(fake.plan_store, "approval:1")

    with serving_device(RequestingDevice(device_id="phone")):
        tapped = await fake.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)

    assert tapped.answer is ApprovalPanelTapAnswer.NOT_ANSWERED
    assert fake.approvals_woken == 0


# --- the card's facts (§2:11) ---


def _trigger() -> RecordedChannelTrigger:
    return RecordedChannelTrigger(
        target=HUB_CHAT,
        channel=HUB_CHAT,
        payload=RecordedTextInput(text="book it"),
        context=ChannelContext(),
        reply=WholeTextReply(),
        parties=OWNERS_WORDS,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )


def _entry(round_id: str, *, marked: bool, capability: str = "request_approval") -> RecordedCall:
    return RecordedCall(
        round=round_id,
        call_id="c1",
        capability=capability,
        effect=True,
        recorded_at=APPROVALS_AT,
        marked=marked,
    )


async def _request() -> ApprovalRequest:
    return await hold_request(FakePlanStore(now=lambda: APPROVALS_AT), "approval:1")


async def test_a_running_activations_facts_are_its_trigger_and_its_rounds_entry() -> None:
    """What the engine reads where the asking work still runs: its own state."""
    request = await _request()

    unmarked = approval_card_facts(request, _trigger(), (_entry(request.round, marked=False),))
    marked = approval_card_facts(request, _trigger(), (_entry(request.round, marked=True),))

    assert unmarked == CardFacts(origin=HUB_CHAT, read_outside=False)
    assert marked == CardFacts(origin=HUB_CHAT, read_outside=True)


async def test_a_round_whose_entry_is_not_recorded_shows_the_outside_line() -> None:
    """Another round's entry, or another call's, says nothing of this request's round:
    the cautious reading, as the line's card reads an episode after a start."""
    request = await _request()

    facts = approval_card_facts(
        request,
        _trigger(),
        (_entry("round:other", marked=False), _entry(request.round, marked=False, capability="t")),
    )

    assert facts == CardFacts(origin=HUB_CHAT, read_outside=True)


async def test_an_unreadable_memory_store_shows_the_cautious_facts() -> None:
    """A store that fails still lets the panel show and answer the request."""
    request = await _request()
    memory = FakeMemoryStore(now=lambda: APPROVALS_AT, failure="the backing is down")
    await hold_asking_episode(memory)

    facts = await episode_card_facts(memory, (request,))

    assert facts == {"approval:1": CardFacts(origin=None, read_outside=True)}


async def test_a_frozen_episode_gives_its_trigger_and_its_entry() -> None:
    request = await _request()
    memory = FakeMemoryStore(now=lambda: APPROVALS_AT)
    await hold_asking_episode(memory)

    facts = await episode_card_facts(memory, (request,))

    assert facts == {"approval:1": CardFacts(origin=HUB_CHAT, read_outside=False)}
