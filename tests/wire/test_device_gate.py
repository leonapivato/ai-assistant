"""The wire session seam and gate, through a served connection (ADR-0298 §1, §2, §6, §9).

A real :class:`~ai_assistant.wire.client.HubEngineClient` talks to a real
:func:`~ai_assistant.wire.server.serve_connection` over a socket, so what is
asserted is what crosses: the outbound name the client writes into the frame, the
requesting device the server decides from it and sets for the engine, and the
refusal a device receives as a reconstructed
:class:`~ai_assistant.core.errors.DeviceRefusedError`.

**Two regimes, and both are pinned.** Without a roster — every hub until the cutover
— every request runs as the hub's own machine and nothing is refused (§9:2). With
one, the roster decides the device and the route table's roster-only rows are
checked before dispatch (§2:1, §5:6). The second regime is built and tested here so
that the change passing a roster (§9:3) changes which device is decided and not
what the gate does with it.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import structlog
from approvals_panel_contract import APPROVALS_AT, hold_request

from ai_assistant.core.device_context import acting_for, current_requesting_device
from ai_assistant.core.errors import (
    DEVICE_REFUSAL_MESSAGE_BYTES,
    DeviceRefusal,
    DeviceRefusedError,
)
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_DEVICE_ID,
    HUB_REQUESTING_DEVICE,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    ApprovalChoice,
    ApprovalPanelTapAnswer,
    ApprovalRequestState,
    CallKind,
    ChatDevice,
    DeviceAccess,
    DeviceRole,
    PeopleSet,
    RecordHome,
    RequestingDevice,
    RowChangeKind,
    StartingTable,
    Sureness,
    ThingKey,
    ThingKind,
    Viewers,
    WithdrawLoweringOutcome,
    converted_viewers,
)
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.testing import (
    FakeAssistantEngine,
    FakeIdentityStore,
    FakePermissionTableStore,
    FakePersonModelStore,
    FakePlanStore,
)
from ai_assistant.testing.memories import memory
from ai_assistant.wire import envelope as env
from ai_assistant.wire.client import HubEngineClient
from ai_assistant.wire.codec import ENVELOPE_RESERVE_BYTES, canonical_payload
from ai_assistant.wire.credential import mint_credential
from ai_assistant.wire.errors import error_payload, raise_from_payload
from ai_assistant.wire.framing import read_frame, write_frame
from ai_assistant.wire.routes import ROWS, Route, check_request, route_of
from ai_assistant.wire.server import AdmissionRefusal, ConnectionLimits, serve_connection

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from ai_assistant.core.types import (
        Identifier,
    )


#: The viewers each command here names: the owner alone (ADR-0443 §5:1, §6:2).
ONLY_YOU: Final = Viewers.named([OWNER_PERSON_ID])

_PATIENT: Final = timedelta(seconds=5)
_FRAME: Final = 1 << 20
_LIMITS: Final = ConnectionLimits(max_frame_bytes=_FRAME, read_timeout=_PATIENT, build="test")
_PHONE: Final = RequestingDevice(device_id="phone", roles=frozenset({DeviceRole.COMMANDS}))
_BARE: Final = RequestingDevice(device_id="bare")
#: ``_PHONE`` as the engine is served it on the local socket: the wire server sets the
#: connecting device from the connection, whatever the roster's answer carried
#: (ADR-0378 §10, ADR-0298 §2:4).
_PHONE_THROUGH_HUB: Final = RequestingDevice(
    device_id="phone", roles=_PHONE.roles, connecting_device_id=HUB_DEVICE_ID
)
#: The owner's two configured accounts: the hub chat on the hub's own machine, and the line.
_HUB_CHAT: Final = Account(kind="conversation", identifier=HUB_DEVICE_ID)
_LINE: Final = Account(kind="telegram", identifier="424242")


@dataclass
class _Roster:
    """A :class:`~ai_assistant.wire.server.DeviceRoster` a case scripts and reads back.

    Attributes:
        devices: The device each name decides, ``None`` standing for no name. A name
            absent here is refused as not accepted.
        asked: Every ``(connecting, acting_for)`` pair the wire asked about.
    """

    devices: dict[str | None, RequestingDevice] = field(default_factory=dict)
    asked: list[tuple[str, str | None]] = field(default_factory=list)

    def requesting_device(self, *, connecting: str, acting_for: str | None) -> RequestingDevice:
        """Answer as scripted, recording the question."""
        self.asked.append((connecting, acting_for))
        if acting_for not in self.devices:
            msg = "that device is not accepted under this gateway"
            raise DeviceRefusedError(msg, reason=DeviceRefusal.NOT_ACCEPTED)
        return self.devices[acting_for]

    def knows(self, device_id: str) -> bool:
        """Every scripted device is known."""
        return any(device.device_id == device_id for device in self.devices.values())


class _Recording(FakeAssistantEngine):
    """An engine that writes down which device each call ran as."""

    def __init__(self) -> None:
        """Start with nothing seen."""
        super().__init__()
        self.seen: list[RequestingDevice] = []

    async def forget(self, record_id: Identifier) -> bool:
        """Record the requesting device, then forget as the fake does."""
        self.seen.append(current_requesting_device())
        return await super().forget(record_id)


@contextlib.asynccontextmanager
async def _client(
    engine: FakeAssistantEngine, roster: _Roster | None, tmp_path: Path
) -> AsyncIterator[HubEngineClient]:
    """Serve on a socket and hand back a client of it."""
    path = tmp_path / "hub.sock"

    async def _hub(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await serve_connection(engine, reader, writer, limits=_LIMITS, roster=roster)

    server = await asyncio.start_unix_server(_hub, path=str(path))
    try:
        yield HubEngineClient(path, read_timeout=_PATIENT)
    finally:
        server.close()
        with contextlib.suppress(Exception):
            await server.wait_closed()


# --- before the cutover (§9:2) -----------------------------------------------


async def test_without_a_roster_every_request_runs_as_the_hub(tmp_path: Path) -> None:
    """§9:2: until the cutover the requesting device of every request is ``hub``.

    Even a request that names a browser device: the name crosses, and nothing is
    decided from it until a roster is passed.
    """
    engine = _Recording()
    async with _client(engine, None, tmp_path) as client:
        await client.forget("rec-1")
        with acting_for("phone"):
            await client.forget("rec-2")
    assert engine.seen == [HUB_REQUESTING_DEVICE, HUB_REQUESTING_DEVICE]


# --- the name on the wire (§1:5) and the device it decides (§2) ---------------


async def test_the_client_writes_the_outbound_name_and_the_engine_runs_as_its_device(
    tmp_path: Path,
) -> None:
    """§1:5 and §2:1-2: the gateway's value reaches the frame, the roster decides.

    On the local socket the connecting device is ``hub`` (§2:1); the request that
    names no device is the connecting device's own. ADR-0378 §10: the engine is served
    the connecting device beside it, set by the wire server from the connection — the
    scripted roster's answer carries ``phone`` there, and the engine sees ``hub``.
    """
    engine = _Recording()
    roster = _Roster(devices={None: HUB_REQUESTING_DEVICE, "phone": _PHONE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("phone"):
            await client.forget("rec-1")
        await client.forget("rec-2")
    assert roster.asked == [(HUB_DEVICE_ID, "phone"), (HUB_DEVICE_ID, None)]
    assert _PHONE.connecting_device_id == "phone"
    assert engine.seen == [_PHONE_THROUGH_HUB, HUB_REQUESTING_DEVICE]
    assert [one.connecting_device_id for one in engine.seen] == [HUB_DEVICE_ID, HUB_DEVICE_ID]


async def test_a_name_breaking_its_conditions_is_refused_before_any_io(tmp_path: Path) -> None:
    """§1:3, on the client's side: refused locally, as ADR-0085 §9 refuses an argument."""
    engine = _Recording()
    path = tmp_path / "nothing-listening.sock"
    client = HubEngineClient(path, read_timeout=_PATIENT)
    with acting_for(" padded "), pytest.raises(ValueError, match="surrounding space"):
        await client.forget("rec-1")
    assert engine.seen == []


# --- the refusal (§6) ---------------------------------------------------------


async def test_a_refused_request_is_answered_and_the_engine_is_never_called(
    tmp_path: Path,
) -> None:
    """§6:1: refused before its operation has changed anything, with its reason."""
    engine = _Recording()
    roster = _Roster(devices={"bare": _BARE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as refused:
            await client.forget("rec-1")
        with acting_for("revoked"), pytest.raises(DeviceRefusedError) as unnamed:
            await client.forget("rec-1")
    assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
    assert unnamed.value.reason is DeviceRefusal.NOT_ACCEPTED
    assert engine.seen == []


async def test_a_gateway_naming_the_hub_is_refused_before_the_roster_is_asked(
    tmp_path: Path,
) -> None:
    """§3:3: no gateway may name ``hub``, whatever the roster would have said — logged,
    as the roster logs every other naming it refuses (ADR-0378 §3:5)."""
    engine = _Recording()
    roster = _Roster(devices={"hub": HUB_REQUESTING_DEVICE})
    with structlog.testing.capture_logs() as captured:
        async with _client(engine, roster, tmp_path) as client:
            with acting_for(HUB_DEVICE_ID), pytest.raises(DeviceRefusedError) as refused:
                await client.forget("rec-1")
    assert refused.value.reason is DeviceRefusal.NOT_ACCEPTED
    assert roster.asked == []
    assert engine.seen == []
    (logged,) = [entry for entry in captured if entry["event"] == "device_naming_refused"]
    assert (logged["connecting"], logged["device"], logged["reason"]) == (
        HUB_DEVICE_ID,
        HUB_DEVICE_ID,
        "reserved",
    )


async def test_a_refusal_leaves_the_connection_open(tmp_path: Path) -> None:
    """§6's commentary: a gateway's connection serves other devices, so it stays up.

    Written by hand, because the shipped client opens a connection per call: one
    connection carries a refused request and then an admitted one.
    """
    engine = _Recording()
    roster = _Roster(devices={"phone": _PHONE})
    path = tmp_path / "hub.sock"

    async def _hub(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await serve_connection(engine, reader, writer, limits=_LIMITS, roster=roster)

    server = await asyncio.start_unix_server(_hub, path=str(path))
    try:
        peer = await _Peer.open(path)
        await peer.send(
            env.Envelope(
                kind=env.FrameKind.CONNECT, id="c-0", payload=env.connect_payload(client="gw")
            )
        )
        await peer.receive()
        answers = []
        for correlation, name in (("c-1", "revoked"), ("c-2", "phone")):
            await peer.send(_forget(correlation, acting_for=name))
            answers.append(await peer.receive())
        peer.writer.close()
    finally:
        server.close()
        with contextlib.suppress(Exception):
            await server.wait_closed()
    assert [answer.kind for answer in answers] == [env.FrameKind.ERROR, env.FrameKind.RESULT]
    assert answers[0].payload["code"] == "DeviceRefusedError"
    assert answers[0].payload["details"] == {"reason": "not_accepted"}
    assert engine.seen == [_PHONE_THROUGH_HUB]


async def test_the_remote_listeners_connecting_device_is_its_admitted_identity(
    tmp_path: Path,
) -> None:
    """§2:1: on the remote listener the connecting device is ``Admission.device``."""
    engine = _Recording()
    roster = _Roster(devices={None: _PHONE})
    path = tmp_path / "remote.sock"

    async def _hub(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await serve_connection(
            engine, reader, writer, limits=_LIMITS, admission=_Admitting(), roster=roster
        )

    server = await asyncio.start_unix_server(_hub, path=str(path))
    try:
        peer = await _Peer.open(path)
        await peer.send(
            env.Envelope(
                kind=env.FrameKind.CONNECT,
                id="c-0",
                payload=env.connect_payload(client="laptop", credential=mint_credential()),
            )
        )
        assert (await peer.receive()).kind is env.FrameKind.CONNECT_ACK
        await peer.send(_forget("c-1"))
        answer = await peer.receive()
        peer.writer.close()
    finally:
        server.close()
        with contextlib.suppress(Exception):
            await server.wait_closed()
    assert answer.kind is env.FrameKind.RESULT
    assert roster.asked == [("laptop.tailnet", None)]
    assert [one.connecting_device_id for one in engine.seen] == ["laptop.tailnet"]


async def test_a_panel_tap_from_a_device_not_admitted_changes_nothing(
    tmp_path: Path,
) -> None:
    """ADR-0361 §4:8, through a served connection: a tap from the hub page is carried out
    only from a device admitted under ADR-0124.

    A device without the command role is refused the panel's read and its tap before
    dispatch, so the request stays pending and no tap is recorded; the owner's device,
    its hub chat account and the connection's linked to the owner (ADR-0377 §2:4,
    §3:1), then answers it.
    """
    engine = FakeAssistantEngine()
    engine.plan_store = FakePlanStore(now=lambda: APPROVALS_AT)
    engine.approval_clock = lambda: APPROVALS_AT
    # ADR-0378 §4:7: the phone acting through the hub's own connection, so both devices'
    # hub chat accounts are read.
    engine.identities = FakeIdentityStore(
        configured=(_HUB_CHAT, Account(kind="conversation", identifier="phone"))
    )
    await hold_request(engine.plan_store, "approval:1")
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as read:
            await client.approvals()
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as tapped:
            await client.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)
        (held,) = await engine.plan_store.approval_requests(["approval:1"])
        assert held.state is ApprovalRequestState.PENDING
        assert held.answer is None
        assert engine.approvals_woken == 0
        with acting_for("phone"):
            answered = await client.tap_approval("approval:1", choice=ApprovalChoice.APPROVE)
    assert read.value.reason is DeviceRefusal.NOT_ALLOWED
    assert tapped.value.reason is DeviceRefusal.NOT_ALLOWED
    assert answered.answer is ApprovalPanelTapAnswer.ANSWERED
    assert [name for name, _ in engine.calls] == ["tap_approval"]


async def test_a_persons_model_is_refused_to_a_device_without_the_command_role(
    tmp_path: Path,
) -> None:
    """ADR-0338 §8:3, through a served connection: shown only to the person and the owner.

    The command role is the owner's devices' and the hub's one person is the owner
    (§2:1), so a device without it is refused the read and a pin before dispatch, and
    nothing is read or written; the owner's device reads the model.
    """
    engine = FakeAssistantEngine()
    people = FakePersonModelStore()
    engine.person_blocks = PersonBlocks(store=people, memory=engine.episode_memory)
    await engine.episode_memory.add(memory("m:diet", "Eats no meat."))
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as read:
            await client.person_model(OWNER_PERSON_ID)
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as pinned:
            await client.pin_memory(OWNER_PERSON_ID, memory_id="m:diet", viewers=ONLY_YOU)
        with acting_for("phone"):
            view = await client.person_model(OWNER_PERSON_ID)
    assert read.value.reason is DeviceRefusal.NOT_ALLOWED
    assert pinned.value.reason is DeviceRefusal.NOT_ALLOWED
    assert view is not None
    assert view.person.id == OWNER_PERSON_ID
    held = await people.read(OWNER_PERSON_ID)
    assert held is not None
    assert held.pins == ()
    assert [name for name, _ in engine.calls] == ["person_model"]


@pytest.mark.integration
async def test_a_device_refused_a_save_is_refused_so_whether_or_not_it_names_viewers(
    tmp_path: Path,
) -> None:
    """ADR-0443 §6:3 adds the hub's refusal of a save that names no viewers after the
    device is admitted, so a device without the command role is refused as before."""
    engine = FakeAssistantEngine()
    engine.person_blocks = PersonBlocks(store=FakePersonModelStore(), memory=engine.episode_memory)
    roster = _Roster(devices={"bare": _BARE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as refused:
            await client._call("pin_memory", person_id=OWNER_PERSON_ID, memory_id="m:diet")
    assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
    assert engine.calls == []


async def test_the_owners_links_are_refused_to_a_device_without_the_command_role(
    tmp_path: Path,
) -> None:
    """ADR-0373 §4:2, through a served connection: refused before dispatch, nothing written.

    A device the owner gave the command role lists the links; one without it is refused
    the listing, a lowering and a withdrawal, and the store is untouched.
    """
    engine = FakeAssistantEngine()
    identities = FakeIdentityStore(configured=(_LINE,))
    engine.identities = identities
    line = await identities.find_link(_LINE)
    assert line is not None
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as listed:
            await client.linked_accounts()
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as lowered:
            await client.lower_link(line.id, level=UNKNOWN)
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as withdrawn:
            await client.withdraw_lowering("lowering:1")
        with acting_for("phone"):
            shown = await client.linked_accounts()
    for refused in (listed, lowered, withdrawn):
        assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
    assert [one.link_id for one in shown] == [line.id]
    held = await identities.find_link(_LINE)
    assert held is not None
    assert held.lowerings == ()
    assert [name for name, _ in engine.calls] == ["linked_accounts"]


async def test_the_hubs_own_machine_withdraws_whatever_level_every_link_stands_at(
    tmp_path: Path,
) -> None:
    """ADR-0373 §5:1: on the local socket, the hub's machine always lists and withdraws.

    Every link the owner has, the hub chat's own included, is lowered to none, and the
    requests come from the hub's own machine over the local socket under a roster, as
    the ``assistant`` command line on the hub sends them: each is admitted by the route
    table's row alone (§4:5), and the lowerings are withdrawn.
    """
    engine = FakeAssistantEngine()
    identities = FakeIdentityStore(configured=(_HUB_CHAT, _LINE))
    engine.identities = identities
    roster = _Roster(devices={None: HUB_REQUESTING_DEVICE})
    async with _client(engine, roster, tmp_path) as client:
        made = [
            await client.lower_link(one.link_id, level=UNKNOWN)
            for one in await client.linked_accounts()
        ]
        lowered = await client.linked_accounts()
        restored = []
        for one in made:
            assert one.lowering is not None
            restored.append(await client.withdraw_lowering(one.lowering.id))
        after = await client.linked_accounts()
    assert {one.account for one in lowered} == {_HUB_CHAT, _LINE}
    assert {one.level for one in lowered} == {UNKNOWN}
    assert {one.outcome for one in restored} == {WithdrawLoweringOutcome.WITHDRAWN}
    assert {one.level for one in after} == {Sureness.NORMAL}
    assert {one for one, _ in roster.asked} == {HUB_DEVICE_ID}


_REPLY: Final = CallKind(capability="send_text", name="reply")


async def _tables_engine() -> FakeAssistantEngine:
    """A fake hub declaring ``send_text``, its reply kind's table held."""
    engine = FakeAssistantEngine()
    tables = FakePermissionTableStore()
    await tables.write_starting_tables(
        [
            StartingTable(
                kind=_REPLY,
                default_threshold=Sureness.WEAK,
                unknown_may=True,
                audience=Viewers.no_one(),
            )
        ]
    )
    engine.tables = tables
    engine.identities = FakeIdentityStore()
    engine.declared_tools = (TEXT_CALL,)
    return engine


async def test_the_owners_tables_are_refused_to_a_device_without_the_command_role(
    tmp_path: Path,
) -> None:
    """ADR-0418 §9:4, through a served connection: refused before dispatch, nothing written.

    A device the owner gave the command role lists and changes rows; one without it is
    refused the listing and each of the four row commands, and the store holds only what
    the device with the role made.
    """
    engine = await _tables_engine()
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as listed:
            await client.permission_tables()
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as added:
            await client.add_row(kind=_REPLY, speaker=OWNER_PERSON_ID)
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as set_at:
            await client.set_row_threshold(
                kind=_REPLY, speaker=OWNER_PERSON_ID, threshold=Sureness.NORMAL
            )
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as removed:
            await client.remove_row(kind=_REPLY, speaker=OWNER_PERSON_ID)
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as defaults:
            await client.set_default_rows(kind=_REPLY, default_threshold=None, unknown_may=False)
        with acting_for("phone"):
            made = await client.add_row(kind=_REPLY, speaker=OWNER_PERSON_ID)
            shown = await client.permission_tables()
    for refused in (listed, added, set_at, removed, defaults):
        assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
    assert made.kind is RowChangeKind.CHANGED
    (table,) = shown
    assert made.made[0] in table.rows
    assert [name for name, _ in engine.calls] == ["add_row", "permission_tables"]


def test_the_audience_command_is_in_the_command_row() -> None:
    """ADR-0444 §4:1: gated as the row commands are, pinned independently of the table."""
    assert route_of("set_kind_audience") is Route.COMMAND
    assert route_of("set_kind_audience") is route_of("add_row")


async def test_the_audience_command_is_refused_to_a_device_without_the_command_role(
    tmp_path: Path,
) -> None:
    """ADR-0444 §4:1, through a served connection: refused before dispatch as a row command
    is, the kind's stated audience left as it stood; the command role reaches it."""
    engine = await _tables_engine()
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    tables = engine.tables
    assert tables is not None
    before = await tables.audience_history(_REPLY)
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as refused:
            await client.set_kind_audience(kind=_REPLY, audience=Viewers.anyone())
        assert engine.calls == []
        assert await tables.audience_history(_REPLY) == before
        with acting_for("phone"):
            set_to = await client.set_kind_audience(kind=_REPLY, audience=Viewers.anyone())
    assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
    assert (set_to.kind, set_to.audience) == (RowChangeKind.CHANGED, Viewers.anyone())
    assert [name for name, _ in engine.calls] == ["set_kind_audience"]


async def test_the_hubs_own_machine_lists_and_changes_whatever_rows_stand(
    tmp_path: Path,
) -> None:
    """ADR-0418 §9:4: on the local socket, the hub's machine is admitted by the route
    table's row alone, whatever rows stand, even a kind left with none."""
    engine = await _tables_engine()
    roster = _Roster(devices={None: HUB_REQUESTING_DEVICE})
    async with _client(engine, roster, tmp_path) as client:
        emptied = await client.set_default_rows(
            kind=_REPLY, default_threshold=None, unknown_may=False
        )
        listed = await client.permission_tables()
        restored = await client.set_default_rows(
            kind=_REPLY, default_threshold=Sureness.WEAK, unknown_may=True
        )
    assert emptied.kind is RowChangeKind.CHANGED
    assert listed[0].rows == ()
    assert restored.kind is RowChangeKind.CHANGED
    assert {one for one, _ in roster.asked} == {HUB_DEVICE_ID}


def test_every_refusal_this_lane_writes_fits_unreduced_at_the_floor() -> None:
    """``DeviceRefusedError``'s required reason is safe because nothing reduces it.

    ADR-0085 §10a reduces an error payload that does not fit by dropping its
    details, and a reduced ``DeviceRefusedError`` could not be reconstructed. At
    ADR-0085 §8d's 1024-byte floor the contract limit is 512 bytes; every refusal
    the gate writes, for the longest method on the surface, fits there with its
    reason intact.
    """
    floor_limit = env.MIN_FRAME_BYTES - ENVELOPE_RESERVE_BYTES
    longest = "x" * max(len(name) for methods in ROWS.values() for name in methods)
    unknown = {"devices": (ChatDevice(device_id="stranger", access=DeviceAccess.READ),)}
    cases = [
        *((max(methods, key=len), {}, _BARE, None) for methods in ROWS.values()),
        ("next_notification", {}, _BARE, "x" * 128),
        ("set_conversation_devices", unknown, _PHONE, None),
        (longest, {}, _BARE, None),
    ]
    refusals: list[DeviceRefusedError] = []
    for method, arguments, device, name in cases:
        try:
            check_request(method, arguments, device=device, acting_for=name, knows=lambda _: False)
        except DeviceRefusedError as exc:
            refusals.append(exc)
    assert refusals
    for refusal in refusals:
        payload = error_payload(refusal, max_bytes=floor_limit)
        assert payload["reduced"] is False, str(refusal)
        assert payload["details"] == {"reason": refusal.reason.value}


@pytest.mark.parametrize("reason", list(DeviceRefusal))
@pytest.mark.parametrize("message", ["x" * DEVICE_REFUSAL_MESSAGE_BYTES, "\u0007" * 64])
def test_the_longest_refusal_crosses_unreduced_at_the_floor(
    message: str, reason: DeviceRefusal
) -> None:
    """The constructor's bound, against the wire's own measurement.

    A message at the bound — or one whose escapes take it to its 384 bytes, since the
    bound counts what the codec writes — fits ADR-0085 §8d's floor with its reason,
    and round-trips through the bytes to the reason the hub raised.
    """
    refusal = DeviceRefusedError(message, reason=reason)
    payload = error_payload(refusal, max_bytes=env.MIN_FRAME_BYTES - ENVELOPE_RESERVE_BYTES)
    assert payload["reduced"] is False
    with pytest.raises(DeviceRefusedError) as rebuilt:
        raise_from_payload(json.loads(canonical_payload(payload)))
    assert rebuilt.value.reason is reason
    assert rebuilt.value.details_elided is False


@pytest.mark.parametrize("message", ["x" * (DEVICE_REFUSAL_MESSAGE_BYTES + 1), "\u0007" * 65])
def test_a_refusal_too_long_to_cross_whole_is_refused_where_it_is_made(message: str) -> None:
    """A reduced payload would lose the required reason, so it is never built."""
    with pytest.raises(ValueError, match=str(DEVICE_REFUSAL_MESSAGE_BYTES)):
        DeviceRefusedError(message, reason=DeviceRefusal.NOT_ACCEPTED)


def test_only_the_wire_server_sets_the_requesting_device() -> None:
    """§2:4: the context value's setter is called by the wire server and nothing else."""
    source = Path(__file__).resolve().parents[2] / "src" / "ai_assistant"
    callers = sorted(
        str(module.relative_to(source))
        for module in source.rglob("*.py")
        if re.search(r"\bserving_device\(", module.read_text(encoding="utf-8"))
    )
    assert callers == ["core/device_context.py", "wire/server.py"]


# --- helpers -----------------------------------------------------------------


@dataclass
class _Peer:
    """One end of a socket, with the two frame operations a hand-written case needs."""

    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter

    @classmethod
    async def open(cls, path: Path) -> _Peer:
        """Connect to a served socket."""
        reader, writer = await asyncio.open_unix_connection(str(path))
        return cls(reader, writer)

    async def send(self, frame: env.Envelope) -> None:
        """Write one frame."""
        await write_frame(self.writer, env.encode_envelope(frame), max_frame_bytes=_FRAME)

    async def receive(self) -> env.Envelope:
        """Read one frame."""
        body = await read_frame(
            self.reader, max_frame_bytes=_FRAME, timeout=_PATIENT, idle_timeout=_PATIENT
        )
        return env.decode_envelope(body)


def _forget(correlation: str, *, acting_for: str | None = None) -> env.Envelope:
    """A ``forget`` request, relayed for ``acting_for`` where one is given."""
    return env.Envelope(
        kind=env.FrameKind.REQUEST,
        id=correlation,
        payload={"record_id": "rec-1"},
        method="forget",
        acting_for=acting_for,
    )


class _Admitting:
    """An :class:`~ai_assistant.wire.server.Admission` that admits one named device."""

    def admit(self, credential: str) -> AdmissionRefusal | None:
        """Admit."""
        return None

    def is_live(self) -> bool:
        """Always live."""
        return True

    def device(self) -> str:
        """The overlay identity admission established."""
        return "laptop.tailnet"

    def record_refusal(self, code: str) -> None:
        """Nothing is refused here."""


async def test_the_export_of_one_domain_is_refused_to_a_device_without_the_command_role(
    tmp_path: Path,
) -> None:
    """ADR-0385 §7:2, through a served connection: refused before dispatch, nothing read.

    A device the owner gave the command role exports a domain; one without it is refused
    before the engine is reached.
    """
    engine = FakeAssistantEngine()
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as refused:
            await client.export_domain(RecordHome.owners())
        with acting_for("phone"):
            exported = await client.export_domain(RecordHome.owners())
    assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
    assert exported.export is not None
    assert [name for name, _ in engine.calls] == ["export_domain"]


async def test_the_acts_on_a_place_are_refused_to_a_device_without_the_command_role(
    tmp_path: Path,
) -> None:
    """ADR-0393 §3:7, ADR-0298 §5:1: both in the command-or-query row, refused before dispatch.

    A device the owner gave the command role lists places and sets a level; one without it
    is refused before the engine is reached.
    """
    engine = FakeAssistantEngine()
    engine.held_things = (ThingKey(kind=ThingKind.CONNECTION, identifier="telegram:gate-line"),)
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as listing:
            await client.places()
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as setting:
            await client.set_starting_viewers(
                "telegram:gate-line", viewers=converted_viewers(PeopleSet.anyone())
            )
        with acting_for("phone"):
            listed = await client.places()
            answered = await client.set_starting_viewers(
                "telegram:gate-line", viewers=converted_viewers(PeopleSet.anyone())
            )
    assert listing.value.reason is DeviceRefusal.NOT_ALLOWED
    assert setting.value.reason is DeviceRefusal.NOT_ALLOWED
    assert [one.place for one in listed] == ["telegram:gate-line"]
    assert answered.starting_viewers == Viewers.anyone()
    assert [name for name, _ in engine.calls] == ["places", "set_starting_viewers"]


#: ADR-0420 §8:1, §8:8, §8:12's commands, each gated as ``set_start_level`` was: named here
#: rather than read from ``ROWS``, so moving one out of the command row fails this test.
_PA_COMMANDS: Final = (
    "set_starting_viewers",
    "set_place_audience",
    "create_entity",
    "link_entity",
    "set_group_members",
    "mark_trusted",
    "withdraw_trust",
)


@pytest.mark.parametrize("method", _PA_COMMANDS)
def test_each_place_and_provider_command_is_in_the_command_row(method: str) -> None:
    """ADR-0420 §8:1, ADR-0376 §6:2, §6:5: pinned independently of the table under test."""
    assert route_of(method) is Route.COMMAND


async def test_each_place_and_provider_command_is_refused_to_a_device_without_the_role(
    tmp_path: Path,
) -> None:
    """ADR-0420 §8:1, §8:8, §8:12 through a served connection: refused before dispatch, so
    nothing of the place settings or the identity store moves; the command role reaches each."""
    engine = FakeAssistantEngine()
    line = "telegram:gate-line"
    engine.held_things = (ThingKey(kind=ThingKind.CONNECTION, identifier=line),)
    engine.identities = FakeIdentityStore()
    entity = "entity:" + "a" * 32
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    owner = Viewers.named((OWNER_PERSON_ID,))
    async with _client(engine, roster, tmp_path) as client:
        acts = (
            lambda: client.set_starting_viewers(line, viewers=Viewers.anyone()),
            lambda: client.set_place_audience(line, audience=owner),
            client.create_entity,
            lambda: client.link_entity(entity, line),
            lambda: client.set_group_members(COMMON_PROVIDERS_GROUP_ID, [entity]),
            lambda: client.mark_trusted(entity),
            lambda: client.withdraw_trust(entity),
        )
        for act in acts:
            with acting_for("bare"), pytest.raises(DeviceRefusedError) as refused:
                await act()
            assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
        assert engine.calls == []
        assert await engine.place_settings.export() == ()
        before = await engine.identities.export()
        with acting_for("phone"):
            made = await client.create_entity()
    assert made.record_id is not None
    assert [name for name, _ in engine.calls] == ["create_entity"]
    assert len((await engine.identities.export()).identities) == len(before.identities) + 1


def test_create_person_is_in_the_command_row() -> None:
    """ADR-0429 §3:4: gated as ``create_entity`` is, pinned independently of the table."""
    assert route_of("create_person") is Route.COMMAND


async def test_create_person_is_refused_to_a_device_without_the_role(tmp_path: Path) -> None:
    """ADR-0429 §3:4 through a served connection: refused before dispatch, so nothing of
    the identity store moves; the command role reaches it, ``by`` the owner."""
    engine = FakeAssistantEngine()
    engine.identities = FakeIdentityStore()
    roster = _Roster(devices={"bare": _BARE, "phone": _PHONE})
    mail = Account(kind="email", identifier="robin@example.invalid")
    before = await engine.identities.export()
    async with _client(engine, roster, tmp_path) as client:
        with acting_for("bare"), pytest.raises(DeviceRefusedError) as refused:
            await client.create_person([mail])
        assert refused.value.reason is DeviceRefusal.NOT_ALLOWED
        assert engine.calls == []
        assert await engine.identities.export() == before
        with acting_for("phone"):
            made = await client.create_person([mail])
    assert made.record_id is not None
    assert [name for name, _ in engine.calls] == ["create_person"]
    held = await engine.identities.identity(made.record_id)
    assert held is not None
    assert held.created_by == OWNER_PERSON_ID
