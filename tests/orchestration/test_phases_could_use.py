"""What each work is offered and shown, end to end through the engine (ADR-0368 §8).

The phases narrow what a work is offered, at its first round, and what its Connections
section shows, to what its authority could use, over the same table store the authorizer's
check reads (ADR-0418 §6:21). For the owner at normal over the starting rows nothing
changes: every round's request, the exchange and the tools, is byte for byte what it is with
no table store wired, which is the path as it stood before the filter (a work's hub chat
message, and the work of the task it sets). An unidentified sender's work, Unknown, is
offered only what Unknown may, ``send_text``, whose kinds start as anyone, and nothing says
why; a call it makes to a capability it was not offered is still checked, and refused as
the check refuses it (§8:5).
An event's place is recorded as the owner's before the hub reads it (ADR-0381 §4:2).
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from channel_receiver_contract import event_input
from exchange_support import section
from phases_support import open_conversation, phases_harness, said, until, written
from structlog.testing import capture_logs
from tables_support import started_tables
from task_support import seams
from test_engine_phases import _BOOK
from test_phases_check import _linked, _texting_its_place
from test_phases_task_scheduler import _responder, _spawning, _until_scheduled
from test_phases_work_facts import _one_frozen

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    CallOutcomeKind,
    MessageAuthor,
    ProposedCall,
    RoundResponse,
    ThingKey,
    ThingKind,
    ThingRecord,
    ThingRecording,
    ToolDefinition,
    VoiceOutcome,
)
from ai_assistant.testing import (
    FakeIdentityStore,
    FakePermissionTableStore,
    FakeThingRecordStore,
    FakeToolCallingCompleter,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import OfferedTool, PlanningExchange
    from ai_assistant.testing.tool_calling import RoundCall

_EVENT_PLACE: Final = ThingKey(
    kind=ThingKind.CONNECTION, identifier="informational_event:thermostat-1"
)


#: The harness's booking tool, naming its kind as every tool does (ADR-0418 §4:2): one that
#: named none would be refused by the check, and so not offered.
_DECLARED_BOOK: Final = ToolDefinition.model_validate({**_BOOK.model_dump(), "kinds": (SOLE_KIND,)})


async def tables_as_started() -> FakePermissionTableStore:
    """A table store holding the starting tables of the calls the harness declares."""
    return started_tables()


async def _owners_rounds(*, filtered: bool) -> list[RoundCall]:
    """The owner's message at normal, which sets a task, and the task's work: every round."""
    completer = _responder(_spawning(connections="first place"), _texting_its_place)
    harness = phases_harness(
        completer,
        tools=(_DECLARED_BOOK,),
        task_scheduler=seams(),
        identities=_linked(),
        phases={
            "tables": await tables_as_started() if filtered else None,
            "things": FakeThingRecordStore() if filtered else None,
            "look_ups": True,
        },
    )
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "say hello soon"))
        await _until_scheduled(harness, 1)

        async def spoken() -> bool:
            return any(
                one.author is MessageAuthor.ASSISTANT and one.text == "hello"
                for one in await written(harness, conversation)
            )

        await until(spoken, what="the task's message")
    finally:
        await harness.engine.aclose()
    return completer.calls


async def test_the_owner_at_normal_over_the_starting_rows_is_offered_and_shown_as_before() -> None:
    """Nothing changes for the owner at normal: each round's request is byte-equal."""
    before = await _owners_rounds(filtered=False)
    after = await _owners_rounds(filtered=True)

    assert len(after) == len(before) >= 2
    for one, other in zip(before, after, strict=True):
        assert other.tools == one.tools
        assert other.exchange.model_dump_json() == one.exchange.model_dump_json()


def _calling_unoffered(exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
    """A first round calling a capability it was not offered, then nothing."""
    if exchange.steps:
        return RoundResponse()
    return RoundResponse(
        calls=(
            ProposedCall(
                call_id="r1",
                name="remember_fact",
                arguments={
                    "fact": "The owner waters the plants on Sundays.",
                    "why": "worth keeping",
                    "rests_on_this_stimulus": True,
                },
            ),
        )
    )


async def test_an_unidentified_senders_work_is_offered_its_reply_alone_and_still_checked() -> None:
    """ADR-0368 §7:2, §8:1, §8:2, §8:4, §8:5, ADR-0418 §10:2: anyone's voice is Unknown,
    which reads Unknown's row alone, and no one is asked, so only ``send_text`` is offered;
    nothing says why, and a call it makes to what it was not offered is checked and refused
    as before, Unknown reading no row on its kind."""
    completer = FakeToolCallingCompleter(response=_calling_unoffered)
    harness = phases_harness(
        completer,
        # The phone is linked to no one, so its message's sender is unidentified.
        identities=FakeIdentityStore(),
        phases={"tables": await tables_as_started(), "things": FakeThingRecordStore()},
    )
    await open_conversation(harness)
    other = (await harness.engine.start_conversation()).id
    conversation = (await harness.engine.start_conversation()).id
    await harness.engine.write_message(conversation, message=said("m-1", "remember this"))

    episode = await _one_frozen(harness)

    first = completer.calls[0]
    assert [one.name for one in first.tools] == ["send_text"]
    shown = section(first.exchange.briefing, "## Connections")
    # The one conversation of the three the hub's chat holds that the work's sight holds:
    # its own, through the message it sees (ADR-0442 §9:2); the two empty ones are the
    # owner's alone. From ADR-0420 §6:10 the fake withholds as the production store,
    # built to withhold, already did. A text into it is one of ``send_text``'s kinds whose
    # rows start as anyone (ADR-0415 §5:7, §5:8), which Unknown may make. Nothing else is
    # shown.
    assert shown.count("<connection") == 1
    assert shown.count("a conversation in the system's own chat") == 1
    del other
    assert episode.processing_record is not None
    (entry,) = [one for one in episode.processing_record.call_records if one.call_id == "r1"]
    assert entry.outcome is CallOutcomeKind.REFUSED
    # ADR-0418 §6:16: the record keeps the check's outcome, Unknown's voice reading no row;
    # ADR-0445 §13's row 17: beside the hub's, a kept step of every score, skipped.
    assert entry.check is None
    assert entry.authority is not None
    assert [(one.speaker, one.outcome) for one in entry.authority.voices] == [
        (HUB_ENTITY_ID, VoiceOutcome.SKIPPED),
        (UNKNOWN, VoiceOutcome.SHORT_BY_SPEAKER),
    ]


class _Ordered:
    """The canonical fake, each write noted in ``order`` beside the rounds noted there."""

    def __init__(self, order: list[str]) -> None:
        self.held = FakeThingRecordStore()
        self.order = order

    async def whose(self, key: ThingKey) -> ThingRecord | None:
        return await self.held.whose(key)

    async def record_whose(self, key: ThingKey, *, person: str) -> ThingRecording:
        self.order.append(f"recorded {key.identifier}")
        return await self.held.record_whose(key, person=person)

    async def export(self) -> tuple[ThingRecord, ...]:
        return await self.held.export()


async def test_an_events_place_is_recorded_as_the_owners_before_it_is_read() -> None:
    """ADR-0381 §4:2: written where none stands, before planning is shown the event."""
    order: list[str] = []

    def planned(exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        if not exchange.steps:
            order.append("planned")
        return RoundResponse()

    things = _Ordered(order)
    harness = phases_harness(FakeToolCallingCompleter(response=planned), things=things)

    await harness.engine.receive(event_input(), reply=None, timeout=timedelta(seconds=10))
    await harness.engine.receive(event_input(), reply=None, timeout=timedelta(seconds=10))

    record = await things.whose(_EVENT_PLACE)
    assert record is not None
    assert str(record.person) == OWNER_PERSON_ID
    # Once per place while the hub runs, and before the first round.
    assert order == [f"recorded {_EVENT_PLACE.identifier}", "planned", "planned"]


async def test_a_record_that_cannot_be_written_leaves_the_place_no_ones_and_the_event_runs() -> (
    None
):
    """ADR-0381 §5:1: a failed write leaves no record, which lets nothing through."""
    things = FakeThingRecordStore()
    things.fail_next()
    harness = phases_harness(things=things)

    with capture_logs() as logs:
        await harness.engine.receive(event_input(), reply=None, timeout=timedelta(seconds=10))

    assert {"event": "thing_record_unwritten", "stage": "receive", "reason": "store"} in [
        {key: one[key] for key in ("event", "stage", "reason") if key in one} for one in logs
    ]


async def test_tables_that_cannot_be_read_offer_the_owner_only_the_reply() -> None:
    """The check would not run, so only what it would not reach is usable; logged by code."""
    tables = FakePermissionTableStore()
    tables.fail_next()
    completer = FakeToolCallingCompleter()
    harness = phases_harness(completer, identities=_linked(), phases={"tables": tables})
    conversation = await open_conversation(harness)

    with capture_logs() as logs:
        await harness.engine.write_message(conversation, message=said("m-1", "hello"))
        await _one_frozen(harness)

    assert [one.name for one in completer.calls[0].tools] == ["send_text"]
    assert {"event": "could_use_unread", "stage": "planning", "reason": "tables_unread"} in [
        {key: one[key] for key in ("event", "stage", "reason") if key in one} for one in logs
    ]


class _Stuck:
    """A store whose write never returns."""

    def __init__(self) -> None:
        self.held = FakeThingRecordStore()

    async def whose(self, key: ThingKey) -> ThingRecord | None:
        return await self.held.whose(key)

    async def record_whose(self, key: ThingKey, *, person: str) -> ThingRecording:
        del key, person
        await asyncio.Event().wait()
        raise AssertionError  # pragma: no cover - the wait above never returns

    async def export(self) -> tuple[ThingRecord, ...]:
        return await self.held.export()


async def test_a_write_that_never_returns_is_cut_short_by_the_events_own_deadline() -> None:
    """The write runs within the event's budget, so ``receive`` returns how the event
    ended, the place left with no record (ADR-0381 §5:1)."""
    things = _Stuck()
    harness = phases_harness(things=things)

    with capture_logs() as logs:
        result = await asyncio.wait_for(
            harness.engine.receive(event_input(), reply=None, timeout=timedelta(milliseconds=50)),
            timeout=5,
        )

    assert result.channel == event_input().target
    assert await things.whose(_EVENT_PLACE) is None
    assert {"event": "thing_record_unwritten", "stage": "receive", "reason": "deadline"} in [
        {key: one[key] for key in ("event", "stage", "reason") if key in one} for one in logs
    ]


class _Gated:
    """A store whose write waits on ``release`` and notes when it has begun."""

    def __init__(self) -> None:
        self.held = FakeThingRecordStore()
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def whose(self, key: ThingKey) -> ThingRecord | None:
        return await self.held.whose(key)

    async def record_whose(self, key: ThingKey, *, person: str) -> ThingRecording:
        self.entered.set()
        await self.release.wait()
        return await self.held.record_whose(key, person=person)

    async def export(self) -> tuple[ThingRecord, ...]:
        return await self.held.export()


async def test_shutdown_drains_a_write_in_flight_before_it_closes() -> None:
    """ADR-0042 §2: the write is tracked work, so ``aclose`` waits for it to finish."""
    things = _Gated()
    harness = phases_harness(things=things)
    receiving = asyncio.create_task(
        harness.engine.receive(event_input(), reply=None, timeout=timedelta(seconds=10))
    )
    await asyncio.wait_for(things.entered.wait(), timeout=5)

    closing = asyncio.create_task(harness.engine.aclose())
    await asyncio.sleep(0.05)
    assert not closing.done()
    things.release.set()
    await asyncio.wait_for(closing, timeout=5)

    assert await things.whose(_EVENT_PLACE) is not None
    receiving.cancel()
    await asyncio.gather(receiving, return_exceptions=True)
