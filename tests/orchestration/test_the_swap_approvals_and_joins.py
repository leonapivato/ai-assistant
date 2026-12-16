"""The swap's pins for a request, a task, a card and a converted join, on the providers' fixture.

A work's sight carries a ``covers`` bound from its starting privacy met with each join's
(ADR-0449 §4:1; ``ActivationState._see``), and its writing sight, its bounds by requester and
by sender alone, is read by the two write checks (ADR-0452 §4:3, ADR-0455 §3:3). Each case runs
on ADR-0455 §8:1's fixture, a default chat with providers: the common providers' group has a
member and the line's carrier is linked and a member (``_providers``), so a default hub chat's
starting privacy is the owner and the providers, and the build scores a request and a task at
the work's mark, the owner alone (ADR-0449 §8's first source). The record of the owner alone a
work is or is not shown is a pin the owner set on the panel, a memory at the owner alone, which
the block shows, and planning's re-read tells as news (ADR-0360 §4:1, §4:4), only where the
memory store bound to the work's sight holds it; the look-ups are pinned at the stage, over the
stores ``test_lookups_person_matters_sight`` seeds with the owner's alone.

Each case names the row or clause it pins. ``main`` is read, not driven: this branch alone is
driven.
"""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import text_call
from identity_support import owners_identities
from phases_support import open_conversation, phases_harness, said, until
from sight_support import admitted, by_whom, covers_of
from tables_support import started_tables
from task_support import LIMITS, LINE, seams
from test_engine import AT
from test_lookups_person_matters_sight import _AS_TODAY, _NOTHING, _seeded
from test_phases_approvals import (
    _approving,
    _ask,
    _frozen,
    _held,
    _offer,
    _Policy,
    _results,
    _tap,
    _until_requests,
)
from test_phases_task_scheduler import _request, _started_by_a_task, _until_scheduled
from test_the_privacies_a_work_holds import _converted_block, _joined
from test_the_profiles_parts import ALONE, PANEL, PINNED, _authorizing, _providers
from understanding_support import recall_stage, understanding_stage

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ApprovalCard,
    MessageAuthor,
    ProposedCall,
    RoundResponse,
    SightMode,
    TranscriptMessage,
    Viewers,
    privacy_of,
    viewers_cover,
)
from ai_assistant.orchestration import approval_calls as approval_calls_module
from ai_assistant.orchestration import task_manager as task_manager_module
from ai_assistant.orchestration.activation_state import active_state, work_sight, writing_sight
from ai_assistant.orchestration.approval_calls import ApprovalsSeams, CardOutcome, CardPosted
from ai_assistant.orchestration.cut import CutMode, handed_understanding
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.orchestration.task_manager import TaskManagerLimits
from ai_assistant.testing import (
    FakeMemoryStore,
    FakePersonModelStore,
    FakePlaceSettingsStore,
    FakePlanStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNER_READ

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from test_engine import Harness

    from ai_assistant.core.protocols import PlanStore
    from ai_assistant.core.types import (
        ApprovalRequest,
        OfferedTool,
        PlaceSettings,
        PlanningExchange,
        Sight,
    )
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.approval_calls import CardFacts, CardPoster

pytestmark = pytest.mark.anyio

#: The owner alone: what the build scores a default-chat work's request and task at.
OWNER_ALONE: Final = Viewers.named((OWNER_PERSON_ID,))
#: The pinned memory's id.
PIN_ID: Final = "m-pinned"
#: The card the line's poster records.
CARD: Final = ApprovalCard(place=LINE, position=7)

type Script = Callable[[PlanningExchange], Awaitable[RoundResponse]]


def _approvals(cards: CardPoster | None = None) -> ApprovalsSeams:
    """The Approvals channel's seams, a short recheck, and ``cards`` the line's poster."""
    return ApprovalsSeams(
        expiry=timedelta(hours=24), recheck=timedelta(milliseconds=20), cards=cards
    )


def _spawn(**when: object) -> ProposedCall:
    return ProposedCall(
        call_id="spawn-1",
        name="spawn_task",
        arguments={"instruction": "say hello", **when},  # type: ignore[dict-item]  # JSON values
    )


async def _silent(_exchange: PlanningExchange) -> RoundResponse:
    return RoundResponse()


class _Planning(FakeToolCallingCompleter):
    """Planning, answered by one script per kind of work, every exchange kept by kind."""

    def __init__(
        self, person: Script, *, approval: Script = _silent, task: Script = _silent
    ) -> None:
        super().__init__(response=lambda _exchange, _tools: RoundResponse())
        self._scripts = {"person": person, "approval": approval, "task": task}
        self.seen: dict[str, list[PlanningExchange]] = {"person": [], "approval": [], "task": []}
        #: The writing sight of each round's work, as it stood when the round was planned.
        self.writing: list[Sight] = []
        #: The sight of each round's work, by kind, as it stood when the round was planned.
        self.sights: dict[str, list[Sight]] = {"person": [], "approval": [], "task": []}

    async def respond(
        self,
        exchange: PlanningExchange,
        tools: Sequence[OfferedTool],
        *,
        model: str | None = None,
    ) -> RoundResponse:
        await super().respond(exchange, tools, model=model)
        self.writing.append(writing_sight())
        kind = (
            "approval"
            if _approving(exchange)
            else "task"
            if _started_by_a_task(_request(exchange))
            else "person"
        )
        self.seen[kind].append(exchange)
        self.sights[kind].append(work_sight())
        return await self._scripts[kind](exchange)


@dataclass
class _Hub:
    """ADR-0455 §8:1's fixture, through the engine, with a pin of the owner alone."""

    harness: Harness
    planning: _Planning
    provider: str
    carrier: str

    @property
    def start(self) -> Viewers:
        """A default hub chat's starting privacy: the owner and the providers."""
        return Viewers.named((OWNER_PERSON_ID, self.provider, self.carrier))

    async def say(self, conversation: str | None = None) -> str:
        """The owner's message in a default hub chat, a new one unless ``conversation``."""
        if conversation is None:
            conversation = await open_conversation(self.harness)
        await self.harness.engine.write_message(conversation, message=said("m-1", "book it"))
        return conversation


async def _hub(
    person: Script,
    *,
    approval: Script = _silent,
    task: Script = _silent,
    limits: TaskManagerLimits = LIMITS,
    **knobs: Any,
) -> _Hub:
    store = FakeMemoryStore(now=lambda: AT)
    people = FakePersonModelStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    await store.add(memory(PIN_ID, PINNED, score=ALONE))
    pinned = await people.add_pin(OWNER_PERSON_ID, PIN_ID, act=PANEL, score=ALONE)
    assert pinned.kind.value == "written"
    identities = owners_identities()
    provider, carrier = await _providers(identities)
    knobs.setdefault("place_settings", FakePlaceSettingsStore())
    knobs.setdefault("plans", FakePlanStore(now=lambda: AT))
    knobs.setdefault("approvals", _approvals())
    planning = _Planning(person, approval=approval, task=task)
    harness = phases_harness(
        planning,
        memory=store,
        person_blocks=PersonBlocks(store=people, memory=store),
        identities=identities,
        understanding=understanding_stage(),
        recall=recall_stage(store),
        cut_mode=CutMode.DECIDE,
        task_scheduler=seams(limits=limits),
        phases={
            "policy": _Policy(),
            "round_limit": 8,
            "authorizing": _authorizing(),
            "tables": started_tables(),
        },
        **knobs,
    )
    # The harness wires the person-model store into its holder, as the composition root does.
    assert harness.engine._stores._people is people
    return _Hub(harness, planning, provider, carrier)


def _briefed(exchanges: Sequence[PlanningExchange]) -> str:
    """The briefing of the work's first round."""
    assert exchanges, "the premise: the work was planned"
    return exchanges[0].briefing


async def _tasks(harness: Harness) -> list[Any]:
    return list((await harness.plans.export()).scheduled_tasks)


# --- ADR-0452 §4:5 and §9's rows from PI-b3: the request, the task and the check's answers --


@dataclass
class _Checks:
    """Each write check's sights as it ran: its module, the work's sight, the writing sight."""

    ran: list[tuple[str, Sight, Sight]] = field(default_factory=list)

    def spy(self, monkeypatch: pytest.MonkeyPatch) -> _Checks:
        for module in (approval_calls_module, task_manager_module):
            real = module.writing_sight

            def spied(*, _real: Callable[[], Sight] = real, _name: str = module.__name__) -> Sight:
                self.ran.append((_name.rsplit(".", 1)[-1], work_sight(), _real()))
                return _real()

            monkeypatch.setattr(module, "writing_sight", spied)
        return self

    def of(self, module: str) -> list[tuple[Sight, Sight]]:
        return [(work, writing) for name, work, writing in self.ran if name == module]


#: The answers ADR-0452 §4:6 names, as ``ApprovalCalls`` and the Task Manager give them.
WAITS: Final = "not asked again: the same request already waits for its answer since "
ON_THE_PANEL: Final = "; it is on the approvals panel"
PENDING: Final = "it would take the person's pending scheduled tasks past the pending limit"


async def test_adr_0452_4_5_a_default_chat_work_asks_and_spawns_and_both_are_written_and_answered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0452 §4:5's test and §9's rows from PI-b3 "A request or task a default-chat work with
    providers writes, at the owner alone" and "What that check answers where an equal request
    waits, or a pending ... limit refuses, over a record the ``covers`` bound leaves out" (§4:3,
    §4:6). ``main`` (read): its guard read the owner's domain, which held both, so both were
    written and the same answers given. This branch (driven): a default-chat work with providers
    asks and spawns, each check reading the writing sight, the work's bounds by requester and
    by sender without its ``covers`` bound of the owner and the providers, and both are written
    at the owner alone. A later default-chat work, whose sight's store holds neither, asks the
    same call and is told it already waits, with its time and the panel, and its spawn is
    refused by the pending limit, counting the task its bound leaves out.

    The chain limit's answer is not pinned: a spawn's chain is its own firing task's
    (``decide_task_write``'s ``above``), whose privacy the firing starts at and so covers its
    bound, or a replaced task's, which from ADR-0457 §4:2 a spawn naming one the work's sight
    does not hold reads through that sight and is refused as never written."""
    checks = _Checks().spy(monkeypatch)
    told: list[list[dict[str, Any]]] = []

    async def person(exchange: PlanningExchange) -> RoundResponse:
        if not exchange.steps:
            return RoundResponse(calls=(_ask(), _spawn(delay_minutes=90)))
        if len(exchange.steps) == 1:
            told.append(_results(exchange))
        return RoundResponse()

    hub = await _hub(
        person, limits=TaskManagerLimits(chain_limit=10, pending_limit=1, listing_bound=20)
    )
    await hub.harness.engine.start()
    try:
        await hub.say()
        (request,) = await _until_requests(hub.harness, 1)
        await _frozen(hub.harness, str(request.activation_id))
        (task,) = await _tasks(hub.harness)
        await hub.say()
        await until(lambda: _settled(told, 2), what="the second work's answers")
        assert await _until_requests(hub.harness, 1) == (request,), "no duplicate written"
        assert await _tasks(hub.harness) == [task], "no second task written"
    finally:
        await hub.harness.engine.aclose()

    # Both written, at the owner alone, which does not cover the work's starting privacy.
    for score in (request.score, task.score):
        assert privacy_of(score) == OWNER_ALONE
        assert not viewers_cover(OWNER_ALONE, hub.start)
    first, second = told
    asked, spawned = first
    assert asked["outcome"] == "done"
    assert set(spawned.get("task", {})) == {"label", "read_back"}
    # Each check read the writing sight: the work's sight without its covers bound.
    (asking, _), (later, _) = checks.of("approval_calls")
    for work, writing in (*checks.of("approval_calls"), *checks.of("task_manager")):
        assert covers_of(work) == (hub.start,)
        assert covers_of(writing) == ()
        assert by_whom(work) == writing.bounds
    assert asking.activation == request.activation_id
    # §4:6: the later work's bound leaves both out, and the check answers over them.
    waits, refused = second
    assert waits["outcome"] == "not done"
    assert waits["because"].startswith(WAITS)
    assert waits["because"].endswith(ON_THE_PANEL)
    assert refused == {"outcome": "not done", "because": PENDING}
    unbound = hub.harness.plans
    assert isinstance(unbound, FakePlanStore)
    assert await unbound.bound(later).approval_requests([str(request.id)]) == ()
    assert await unbound.bound(later).scheduled_tasks([task.id]) == ()
    (later_writing,) = [w for s, w in checks.of("approval_calls") if s is later]
    assert await unbound.bound(later_writing).approval_requests([str(request.id)]) == (request,)


async def _settled(told: list[Any], count: int) -> bool:
    return len(told) >= count


# --- ADR-0452 §8:3's cases: one per route production reaches, with ADR-0455's row X7 --------


async def test_row_x7_and_8_3_a_join_of_its_own_approvals_outcome_shows_from_the_join() -> None:
    """ADR-0452 §8's first route, "A work that takes in its own approval's tap outcome, asked in
    a default chat with providers", split as ADR-0455's row X7 has it (§5:3). ``main`` (read):
    the floor is the owner alone, so the pin was shown. This branch (driven): the asking work's
    block, assembled before the join through the ``covers`` bound of the owner and the
    providers, leaves the pin out; the owner taps yes, the work takes the outcome in, its cut's
    privacy is met with the outcome's, the owner alone, and its sight's bound is made from it
    (§8:1); planning's re-read of pins, through that sight, tells the pin as "Now pinned"
    news (ADR-0360 §4:1, #4154). Row X7: "not shown" before the join, "a pin the block left
    out is shown as 'Now pinned' news" from it."""
    gate = asyncio.Event()
    after: list[tuple[PlanningExchange, ActivationState]] = []
    took: list[bool] = []

    async def person(exchange: PlanningExchange) -> RoundResponse:
        if not exchange.steps:
            return RoundResponse(calls=(_ask(),))
        if len(exchange.steps) == 1:
            await gate.wait()
            return RoundResponse(calls=(text_call("I asked for your yes.", call_id="m-2"),))
        offer = _offer(exchange)
        if offer is not None and not took:
            took.append(True)
            take = ProposedCall(
                call_id="take-1", name="answer_offer", arguments={"offer": offer, "take": True}
            )
            return RoundResponse(calls=(take,))
        if took:
            state = active_state()
            assert state is not None
            after.append((exchange, state))
        return RoundResponse()

    hub = await _hub(person)
    await hub.harness.engine.start()
    try:
        await hub.say()
        (request,) = await _until_requests(hub.harness, 1)
        asking = str(request.activation_id)
        await _tap(hub.harness, request)

        async def offered() -> bool:
            state = hub.harness.engine._running_state(asking)
            return state is not None and bool(state.offers)

        await until(offered, what="the outcome to be offered to the asking work")
        gate.set()
        await _frozen(hub.harness, asking)
    finally:
        await hub.harness.engine.aclose()

    assert privacy_of(request.score) == OWNER_ALONE, "the premise: the request's mark"
    assert PINNED not in _briefed(hub.planning.seen["person"]), "X7: not shown before the join"
    assert after, "the premise: a round was planned after the take"
    exchange, state = after[0]
    assert state.starting_privacy == hub.start
    assert state.cut_privacy == OWNER_ALONE, "the join met the outcome's privacy"
    sight = state.sight
    assert sight is not None
    assert covers_of(sight) == (OWNER_ALONE,)
    news = exchange.steps[-1].report.news
    assert "- Now pinned:" in news
    assert PINNED in news
    assert PINNED not in exchange.briefing, "the block is not assembled again (§5:3)"


async def test_8_3_an_approves_work_of_a_request_asked_in_a_default_chat_is_shown_the_pin() -> None:
    """ADR-0452 §8's route "An approve's work of a request asked there": its starting privacy
    is its request's, the owner alone (ADR-0449 §3:1). ``main`` (read): the floor is the owner
    alone, so the pin was shown. This branch (driven): the asking work, bound to the owner and
    the providers, is not shown the pin; the approve's work, its ``covers`` bound the owner
    alone, is (§8:1). Its ``covers`` bound is pinned as its request's privacy (ADR-0449
    §4:1, §3:1), its bounds by requester and by sender as the asking work's."""

    async def person(exchange: PlanningExchange) -> RoundResponse:
        return RoundResponse(calls=(_ask(),)) if not exchange.steps else RoundResponse()

    hub = await _hub(person)
    await hub.harness.engine.start()
    try:
        await hub.say()
        (request,) = await _until_requests(hub.harness, 1)
        await _frozen(hub.harness, str(request.activation_id))
        await _tap(hub.harness, request)

        async def pushed() -> bool:
            return (await _held(hub.harness, str(request.id))).pushed_to is not None

        await until(pushed, what="the outcome to be pushed")
        approve = (await _held(hub.harness, str(request.id))).pushed_to
        assert approve is not None
        await _frozen(hub.harness, approve)
    finally:
        await hub.harness.engine.aclose()

    assert privacy_of(request.score) == OWNER_ALONE, "the premise: the request's mark"
    assert PINNED not in _briefed(hub.planning.seen["person"])
    assert PINNED in _briefed(hub.planning.seen["approval"])
    (asking, *_), (approving, *_) = hub.planning.sights["person"], hub.planning.sights["approval"]
    assert covers_of(asking) == (hub.start,)
    assert covers_of(approving) == (privacy_of(request.score),)
    assert by_whom(approving) == by_whom(asking)


async def test_8_3_a_tasks_firing_of_a_task_spawned_in_a_default_chat_is_shown_the_pin() -> None:
    """ADR-0452 §8's route "A task's firing, of a task spawned there": its starting privacy is
    its instruction's score's, the owner alone (ADR-0420 §6:2). ``main`` (read): the floor is
    the owner alone, so the pin was shown. This branch (driven): the spawning work, bound to
    the owner and the providers, is not shown the pin; the task's firing, its ``covers`` bound
    the owner alone, is (§8:1). Its ``covers`` bound is pinned as its instruction's privacy
    (ADR-0449 §4:1, ADR-0420 §6:2)."""

    async def person(exchange: PlanningExchange) -> RoundResponse:
        return RoundResponse(calls=(_spawn(),)) if not exchange.steps else RoundResponse()

    hub = await _hub(person)
    await hub.harness.engine.start()
    try:
        await hub.say()
        await _until_scheduled(hub.harness, 1)
        (task,) = await _tasks(hub.harness)
    finally:
        await hub.harness.engine.aclose()

    assert privacy_of(task.score) == OWNER_ALONE, "the premise: the task's mark"
    assert PINNED not in _briefed(hub.planning.seen["person"])
    assert PINNED in _briefed(hub.planning.seen["task"])
    (spawning, *_), (firing, *_) = hub.planning.sights["person"], hub.planning.sights["task"]
    assert covers_of(spawning) == (hub.start,)
    assert covers_of(firing) == (privacy_of(task.score),)


class _FailsOnce:
    """The place settings, whose next read of the place :attr:`armed` names fails."""

    def __init__(self) -> None:
        self._store = FakePlaceSettingsStore()
        self.armed: str | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._store, name)

    async def settings(self, place: str) -> PlaceSettings | None:
        if place == self.armed:
            self.armed = None
            msg = "the place's settings cannot be read"
            raise PlaceSettingsStoreError(msg)
        return await self._store.settings(place)


@pytest.mark.parametrize("fault", [False, True], ids=["read", "fault"])
async def test_8_4_a_default_chat_message_a_fault_fixed_at_no_one_is_shown_the_pin(
    *, fault: bool
) -> None:
    """ADR-0452 §8:4 and §9's row "A default-chat work whose own message a fault fixed at no
    one, and a record of the owner alone". ``main`` (read): the floor is the owner alone, so
    the pin was shown. This branch (driven): where the place's settings cannot be read as the
    owner's message is written, it is fixed at viewers no one with its speaker among them, the
    owner alone (ADR-0448 §3:3, ADR-0417 §4:3); the work starts there and is shown the pin.
    Where they are read, the work starts at the owner and the providers and is not (ADR-0449
    §8:1, row W5p)."""

    async def person(exchange: PlanningExchange) -> RoundResponse:
        if exchange.steps:
            return RoundResponse()
        return RoundResponse(calls=(text_call("Booked.", call_id="m-1"),))

    settings = _FailsOnce()
    hub = await _hub(person, place_settings=settings)
    await hub.harness.engine.start()
    try:
        conversation = await open_conversation(hub.harness)
        settings.armed = f"conversation:{conversation}" if fault else None
        await hub.say(conversation)
        await until(lambda: _settled(hub.planning.seen["person"], 2), what="the work's rounds")
        page = await hub.harness.conversation_store.transcript(conversation, limit=10)
    finally:
        await hub.harness.engine.aclose()

    assert page is not None
    (message,) = [
        one
        for one in page.entries
        if isinstance(one, TranscriptMessage) and one.author is MessageAuthor.USER
    ]
    assert settings.armed is None, "the premise: the fault was read at the message's write"
    assert privacy_of(message.score) == (OWNER_ALONE if fault else hub.start)
    assert (PINNED in _briefed(hub.planning.seen["person"])) is fault


# --- ADR-0449's row U3 and ADR-0455's row X7, at the look-ups ---------------------------------


async def test_row_u3_and_x7_every_look_up_shows_the_owners_alone_from_a_narrowing_join() -> None:
    """ADR-0449's row U3, as ADR-0452 §8:1 amends it, and ADR-0455's row X7's "every look-up
    ... show[s] such records from the join", at the look-ups over the stores seeded with the
    owner's alone (a memory, an episode, a pin's memory and a chat). ``main`` (read): the floor
    is the owner alone, so each was found. This branch: a default-chat work with providers
    finds none; shown a converted block, its present privacy narrows to the owner alone and it
    still finds none, its bound being made from its cut's privacy (U3's "not shown"); once an
    input at the owner alone joins, its cut's privacy and its bound are the owner alone and
    every look-up finds them (§8:1; X7), as a work in a sensitive chat finds them from its
    start (U3's "shown")."""
    identities = owners_identities()
    provider, carrier = await _providers(identities)
    start = Viewers.named((OWNER_PERSON_ID, provider, carrier))
    world = await _seeded(SightMode.WITHHOLD)

    def sight(state: ActivationState) -> Sight:
        held = state.sight
        assert held is not None
        return held

    state = admitted(OWNER_READ, at=AT, starting_privacy=start)
    assert await world.looked_up(sight(state)) == _NOTHING
    handed_understanding(state, 1, (_converted_block(),))
    assert state.present_privacy == OWNER_ALONE
    assert covers_of(sight(state)) == (start,)
    assert await world.looked_up(sight(state)) == _NOTHING

    state.take_inputs([_joined(OWNER_ALONE)], merged=["act-0"])
    assert state.cut_privacy == OWNER_ALONE
    assert covers_of(sight(state)) == (OWNER_ALONE,)
    assert await world.looked_up(sight(state)) == _AS_TODAY

    sensitive = admitted(OWNER_READ, at=AT, starting_privacy=OWNER_ALONE)
    assert await world.looked_up(sight(sensitive)) == _AS_TODAY


# --- ADR-0457 §5:2 and row Y8: the card, through the work's sight -----------------------------


class _WatchedPlans(FakePlanStore):
    """The plan store, noting each call made on a bound view: its sight and its caller."""

    def __init__(self) -> None:
        super().__init__(now=lambda: AT)
        self.calls: list[tuple[Sight, str, str]] = []

    def __getattribute__(self, name: str) -> Any:
        value = object.__getattribute__(self, name)
        sight = object.__getattribute__(self, "__dict__").get("_sight")
        if sight is not None and not name.startswith("_") and name != "bound" and callable(value):
            caller = sys._getframe(1).f_code.co_qualname
            if not caller.startswith(("FakePlanStore.", "_WatchedPlans.")):
                object.__getattribute__(self, "calls").append((sight, name, caller))
        return value


@dataclass
class _Poster:
    """The line's card poster, recording each card through the store it is handed."""

    handed: list[PlanStore] = field(default_factory=list)

    async def post(
        self, request: ApprovalRequest, facts: CardFacts, *, plans: PlanStore
    ) -> CardPosted:
        del facts
        self.handed.append(plans)
        await plans.record_approval_card(str(request.id), CARD)
        return CardPosted(CardOutcome.SENT)


async def test_adr_0457_5_2_and_row_y8_the_card_is_recorded_through_the_works_sight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0457 §5:2's test and row Y8, on ADR-0455 §8:1's fixture. ``main`` (read, at
    PI-b3a): the card was posted and recorded through the writing sight's store. This branch
    (driven): a default-chat work with providers asks and spawns; its request, at the owner
    alone, is posted as a card, and the poster is handed the plan store bound to the work's
    sight, its ``covers`` bound the owner and the providers, which holds the request its
    activation asked (ADR-0383 §7:4), and records the card on it (§5:1). Nothing reaches the
    plan store bound to the writing sight but the two write checks: the request's write in
    ``ApprovalCalls.run_claiming`` and the task's in ``TaskManager._spawned``."""
    checks = _Checks().spy(monkeypatch)
    told: list[list[dict[str, Any]]] = []

    async def person(exchange: PlanningExchange) -> RoundResponse:
        if not exchange.steps:
            return RoundResponse(calls=(_ask(), _spawn(delay_minutes=90)))
        if len(exchange.steps) == 1:
            told.append(_results(exchange))
        return RoundResponse()

    plans = _WatchedPlans()
    poster = _Poster()
    hub = await _hub(person, plans=plans, approvals=_approvals(poster))
    await hub.harness.engine.start()
    try:
        await hub.say()
        (request,) = await _until_requests(hub.harness, 1)
        await _frozen(hub.harness, str(request.activation_id))
        held = await _held(hub.harness, str(request.id))
    finally:
        await hub.harness.engine.aclose()

    assert privacy_of(request.score) == OWNER_ALONE, "the premise: a §4:3 write"
    ((asked, _),) = told
    assert asked["outcome"] == "done"
    assert asked["card"] == "sent"
    assert held.cards == (CARD,), "recorded on the request"
    (handed,) = poster.handed
    assert isinstance(handed, FakePlanStore)
    sight = handed._withholding_sight()
    assert sight is not None
    assert covers_of(sight) == (hub.start,)
    assert sight.activation == request.activation_id
    writing = [one for _, _, one in checks.ran] + hub.planning.writing
    reached = {(name, caller) for at, name, caller in plans.calls if at in writing}
    assert reached == {
        ("write_approval_request", "ApprovalCalls.run_claiming"),
        ("write_scheduled_task", "TaskManager._spawned"),
    }
