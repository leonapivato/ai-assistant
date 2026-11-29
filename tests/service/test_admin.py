"""The hub-local entry point for the owner's device acts (ADR-0124 §6, §8).

The record's own promises are in ``test_enrolment.py``; what is here is the door
they are performed through — that it exists on the hub's own machine, that it is
owner-only, that the credential crosses it once, and that a revocation performed
through it reaches the running hub's connections.
"""

from __future__ import annotations

import asyncio
import contextlib
import errno
import json
import sqlite3
import stat
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest

from ai_assistant.core.errors import ConversationStoreError, DeviceRefusal, DeviceRefusedError
from ai_assistant.core.types import (
    ChatDevice,
    DeviceAccess,
    DeviceRole,
    DevicesChangedChange,
    RecordHome,
)
from ai_assistant.service import admin, device
from ai_assistant.service.admin import (
    ADMIN_FRAME_BYTES,
    ADMIN_TIMEOUT,
    AdminListener,
    RemoveDevice,
)
from ai_assistant.service.device import _perform, _render
from ai_assistant.service.enrolment import (
    ENROLMENTS_FILENAME,
    LISTING_LIMIT,
    DeviceRegistry,
    EnrolmentStore,
)
from ai_assistant.service.exits import EXIT_DEPLOYMENT, EXIT_OK, EXIT_RESTART
from ai_assistant.service.overlay import MAX_OVERLAY_IDENTITY_BYTES
from ai_assistant.service.roster import HubRoster
from ai_assistant.testing import OWNERS_SCORE, FakeConversationStore
from ai_assistant.wire.address import ADMIN_SOCKET_FILENAME, SOCKET_FILENAME
from ai_assistant.wire.credential import is_well_formed, verifier_for
from ai_assistant.wire.errors import ProtocolError
from ai_assistant.wire.framing import read_frame, write_frame

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

_MOMENT: Final = datetime(2026, 8, 9, 12, 0, tzinfo=UTC)
_HUB_ID: Final = "nHUBAAAACNTRL"
_DEVICE: Final = "nLAPTOP1CNTRL"


def _clock() -> datetime:
    """A fixed instant, so a recorded date is an assertion rather than an approximation."""
    return _MOMENT


async def _nothing_to_remove(device: str) -> bool:
    """A removal from the chat space's sets that finds the device in none of them."""
    del device
    return False


@contextlib.asynccontextmanager
async def _admin(
    tmp_path: Path, *, remove_device: RemoveDevice = _nothing_to_remove
) -> AsyncIterator[tuple[AdminListener, DeviceRegistry]]:
    """One control socket, bound and unbound around the body."""
    store = EnrolmentStore(tmp_path / ENROLMENTS_FILENAME)
    registry = DeviceRegistry(store, hub_identity=_HUB_ID)
    listener = AdminListener(registry, data_dir=tmp_path, remove_device=remove_device, now=_clock)
    await listener.start()
    await listener.begin_serving()
    try:
        yield listener, registry
    finally:
        await listener.stop_accepting()
        await listener.aclose()
        store.close()


async def _act(listener: AdminListener, request: dict[str, Any]) -> Any:
    """Perform one act the way the console script does, and read the answer."""
    reader, writer = await asyncio.open_unix_connection(str(listener.path))
    try:
        await write_frame(
            writer, json.dumps(request).encode("utf-8"), max_frame_bytes=ADMIN_FRAME_BYTES
        )
        body = await read_frame(
            reader,
            max_frame_bytes=ADMIN_FRAME_BYTES,
            timeout=ADMIN_TIMEOUT,
            idle_timeout=ADMIN_TIMEOUT,
        )
    finally:
        writer.close()
        with contextlib.suppress(Exception):
            await writer.wait_closed()
    return json.loads(body)


async def test_the_control_socket_is_inside_the_data_directory_and_owner_only(
    tmp_path: Path,
) -> None:
    """ADR-0124 §6: the act is performed "at the hub — on the hub's own machine".

    A Unix socket in the data directory is what makes "on this machine" a property of
    the address family rather than of a check, and ``0600`` is ADR-0004 §4's posture
    applied to it — the same bit that makes ``hub.sock`` "reuse a ratified access
    control where a TCP loopback port has none" (ADR-0084 §1). Read off the file the
    listener bound, so a bind under a permissive umask that forgot the ``chmod``
    fails here.
    """
    async with _admin(tmp_path) as (listener, _):
        assert listener.path == tmp_path / ADMIN_SOCKET_FILENAME
        assert stat.S_IMODE(listener.path.stat().st_mode) == 0o600


async def test_the_socket_is_removed_when_the_hub_stops_accepting(tmp_path: Path) -> None:
    """The same rule ADR-0084 §1 gives ``hub.sock``: unlinked at the start of phase A.

    A stale control socket left behind would have the device command hang against
    nothing rather than saying the hub is not running, which is the failure ADR-0083's
    ruling 4 exists to prevent.
    """
    async with _admin(tmp_path) as (listener, _):
        assert listener.path.exists()
        await listener.stop_accepting()
        assert not listener.path.exists()


async def test_an_enrolment_discloses_the_credential_and_the_hub_identity(
    tmp_path: Path,
) -> None:
    """ADR-0124 §6: minted, "disclosed to the owner once at enrolment and never
    again", with "the hub's own overlay identity" beside it.

    The credential is checked to be a value of the scheme rather than merely
    non-empty, because a surface that returned a placeholder would satisfy the weaker
    assertion and hand the owner something no listener will ever admit.
    """
    async with _admin(tmp_path) as (listener, registry):
        reply = await _act(listener, {"act": "enrol", "identity": _DEVICE})
        assert reply["ok"]
        assert is_well_formed(reply["credential"])
        assert reply["hub_identity"] == _HUB_ID
        assert reply["rotated"] is False
        assert registry.verify(_DEVICE, reply["credential"]).enrolment_id is not None


async def test_the_credential_is_disclosed_once_and_no_act_reads_it_back(
    tmp_path: Path,
) -> None:
    """ADR-0124 §6: "never again", which is a property of the surface as well as of
    the store.

    A listing that carried the credential — or the verifier, which §7 forbids in a
    refusal for the same reason — would make "once" false without any change to what
    the record holds.
    """
    async with _admin(tmp_path) as (listener, _):
        minted = await _act(listener, {"act": "enrol", "identity": _DEVICE})
        listed = await _act(listener, {"act": "list"})
    rendered = json.dumps(listed)
    assert minted["credential"] not in rendered
    assert "verifier" not in rendered
    assert "credential" not in rendered


async def test_re_enrolling_reports_that_it_rotated(tmp_path: Path) -> None:
    """ADR-0124 §6's single act, reported so the surface can say what it did.

    An owner who runs the enrolment twice must be told the first credential is now
    dead — otherwise a device still holding it looks broken for a reason nobody
    recorded.
    """
    async with _admin(tmp_path) as (listener, registry):
        first = await _act(listener, {"act": "enrol", "identity": _DEVICE})
        second = await _act(listener, {"act": "enrol", "identity": _DEVICE})
        assert second["rotated"] is True
        assert second["credential"] != first["credential"]
        assert registry.verify(_DEVICE, first["credential"]).enrolment_id is None


async def test_a_revocation_through_the_socket_reaches_the_running_hubs_record(
    tmp_path: Path,
) -> None:
    """ADR-0124 §8's act, performed by the hub rather than beside it.

    This is why the entry point is a socket to the running process and not an offline
    tool that takes the instance lock: the acts have to reach a hub that is *serving*,
    because "revoking a device closes any connection that device currently holds" and
    a stopped hub has none to close.
    """
    expelled: list[tuple[str, str]] = []
    async with _admin(tmp_path) as (listener, registry):
        registry.when_expelled(lambda identity, reason: expelled.append((identity, reason)))
        await _act(listener, {"act": "enrol", "identity": _DEVICE})
        reply = await _act(listener, {"act": "revoke", "identity": _DEVICE})
        assert reply == {
            "ok": True,
            "enrolment": True,
            "registrations": 0,
            "roles": [],
            "memberships": False,
        }
        assert expelled == [(_DEVICE, "revoked")]


async def test_revoking_a_device_that_holds_nothing_says_so(tmp_path: Path) -> None:
    """Reported rather than refused, and reported honestly: the surface says nothing
    changed instead of claiming an act it did not perform."""
    async with _admin(tmp_path) as (listener, _):
        assert await _act(listener, {"act": "revoke", "identity": _DEVICE}) == {
            "ok": True,
            "enrolment": False,
            "registrations": 0,
            "roles": [],
            "memberships": False,
        }


async def test_the_listing_keeps_revoked_enrolments_and_dates_them(tmp_path: Path) -> None:
    """ADR-0124 §6: "a revocation is recorded rather than erasing the enrolment it
    revokes, so the record says what the owner actually decided and when".

    A listing that showed only live devices would make the record's own point
    unreadable — the owner could not tell "I never enrolled this" from "I revoked it".
    """
    async with _admin(tmp_path) as (listener, _):
        await _act(listener, {"act": "enrol", "identity": _DEVICE})
        await _act(listener, {"act": "revoke", "identity": _DEVICE})
        listed = await _act(listener, {"act": "list"})
    assert listed["hub_identity"] == _HUB_ID
    (device,) = listed["enrolments"]
    assert device["overlay_identity"] == _DEVICE
    assert device["enrolled_at"] == _MOMENT.isoformat()
    assert device["revoked_at"] == _MOMENT.isoformat()
    assert device["live"] is False


@pytest.mark.parametrize(
    "request_body",
    [
        {"act": "enrol"},
        {"act": "enrol", "identity": "   "},
        {"act": "enrol", "identity": 7},
        {"act": "purge", "identity": _DEVICE},
        {"identity": _DEVICE},
        {"act": [], "identity": _DEVICE},
        {"act": {}, "identity": _DEVICE},
    ],
)
async def test_a_malformed_act_is_refused_and_changes_nothing(
    request_body: dict[str, Any], tmp_path: Path
) -> None:
    """The surface refuses rather than guessing, and the record is untouched.

    ADR-0124 §6 puts a hard fence around what may create an enrolment — "no model,
    plan, tool, scheduler job, ``Settings`` value, migration or upgrade may create
    one" — so a request the hub cannot read must not become one by default.
    """
    async with _admin(tmp_path) as (listener, registry):
        reply = await _act(listener, request_body)
        assert reply["ok"] is False
        assert registry.enrolments() == ([], 0)


async def test_a_request_that_is_not_json_is_abandoned_without_taking_the_hub_down(
    tmp_path: Path,
) -> None:
    """One act's fault is never the resident process's, which is the same rule
    ``serve_connection`` keeps for a spoke (ADR-0084 §3)."""
    async with _admin(tmp_path) as (listener, registry):
        reader, writer = await asyncio.open_unix_connection(str(listener.path))
        try:
            await write_frame(writer, b"\xff\xfe not json", max_frame_bytes=ADMIN_FRAME_BYTES)
            body = await read_frame(
                reader,
                max_frame_bytes=ADMIN_FRAME_BYTES,
                timeout=ADMIN_TIMEOUT,
                idle_timeout=ADMIN_TIMEOUT,
            )
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
        assert json.loads(body)["ok"] is False
        # Still serving: the next act succeeds on the same listener.
        assert (await _act(listener, {"act": "enrol", "identity": _DEVICE}))["ok"]
        assert registry.enrolments()[1] == 1


def test_the_command_prints_the_credential_and_says_it_is_shown_once(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The operator-facing half of ADR-0124 §6's "once".

    An owner who is not told that the value will not be shown again is an owner who
    closes the terminal, and the hub keeps only a verifier — so the instruction is
    part of the act rather than documentation elsewhere.
    """
    code = _render(
        {
            "ok": True,
            "credential": "a" * 43,
            "hub_identity": _HUB_ID,
            "overlay_identity": _DEVICE,
            "rotated": True,
        },
        "enrol",
    )
    printed = capsys.readouterr().out
    assert code == EXIT_OK
    assert "a" * 43 in printed
    assert _HUB_ID in printed
    assert "once and never again" in printed
    assert "revoked" in printed


def test_the_command_reports_a_refused_act_as_a_failure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A refusal exits non-zero and says why, rather than printing nothing and
    looking as though the act was performed."""
    code = _render({"ok": False, "error": "no such device act: 'purge'"}, "enrol")
    assert code == EXIT_DEPLOYMENT
    assert "purge" in capsys.readouterr().err


def test_the_command_says_a_revocation_is_prospective(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """ADR-0124 §8: "no surface may present it as though it did" retract what was
    already sent.

    "A surface that rendered it as 'this device no longer has your data' would be
    asserting something the hub cannot know and did not do." So the rendering says
    what a revocation *is* — a statement about the door.
    """
    code = _render({"ok": True, "enrolment": True, "registrations": 1, "roles": []}, "revoke")
    printed = capsys.readouterr().out
    assert code == EXIT_OK
    assert "already received, it keeps" in printed
    assert "no longer has your data" not in printed


def test_an_admin_timeout_is_short_because_both_ends_are_on_this_machine() -> None:
    """A figure named rather than left to the implementation (ADR-0083 §7's rule).

    It bounds a local act over a handful of SQLite rows; a long one would let a
    device command that met a wedged hub look like a hub that is thinking.
    """
    assert timedelta(seconds=1) <= ADMIN_TIMEOUT <= timedelta(seconds=30)


# --- the record grows without end, and the surface over it must not ----------


#: How far past the frame ceiling the long record below is driven. The ceiling
#: fixes a minimum record length exactly; this is the margin on top of it, so the
#: record is *past* the bound rather than a rounding away from it — the rows cost
#: one shared commit either way.
_PAST_THE_CEILING: Final[int] = 2


def _long_record_identity(index: int) -> str:
    """One device of the long record, named so that no two rows collide."""
    return f"n{index:012d}"


def _grow_the_record(path: Path, *, upto: int) -> None:
    """Grow an enrolment record to ``upto`` rows by copying the row it already holds.

    Every added row is the one :meth:`EnrolmentStore.enrol` wrote, re-inserted under
    a fresh identity, so what the listing reads back is the shape the enrolment act
    stores rather than a shape this test made up — the stamp format and the verifier
    come from the act itself. The schema is the store's own; only the column list is
    named here.

    **One commit, not ``upto`` of them.** Each enrolment act is its own durable
    transaction, which is right for an act an owner performs and is milliseconds of
    fsync a row when nine thousand of them are a fixture: those commits were the
    whole of the 47.7 s this test used to cost (#2191). What the caller pins is what
    a *listing* does over a long record — how the record got long is not the
    property, and the enrolment act's own promises are pinned in
    ``test_enrolment.py``.

    Args:
        path: The record's database file, already created by :class:`EnrolmentStore`.
        upto: How many rows the record holds when this returns.
    """
    with contextlib.closing(sqlite3.connect(path, isolation_level=None)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany(
            "INSERT INTO enrolments (overlay_identity, verifier, enrolled_at, revoked_at) "
            "SELECT ?, verifier, enrolled_at, revoked_at FROM enrolments ORDER BY id LIMIT 1",
            [(_long_record_identity(index),) for index in range(1, upto)],
        )
        conn.execute("COMMIT")


async def test_a_listing_stays_inside_one_frame_however_long_the_record_is(
    tmp_path: Path,
) -> None:
    """The record only ever grows, and the surface that reads it is what breaks first.

    ADR-0124 §6 keeps every revocation, so a device re-enrolled on a schedule leaves
    rows without end. An unbounded listing eventually builds a reply larger than the
    frame it has to travel in, and ``write_frame`` refuses it — so the act an owner
    uses to *check* the record would fail as a closed connection, which is both the
    least legible failure available and the one the record's own growth guarantees.

    Driven past the frame ceiling rather than near it, and by a length **derived**
    from the ceiling rather than guessed at: one enrolment is performed, the row it
    renders as is measured through the listing itself, and the record is grown past
    the length at which listing it whole could not fit in :data:`ADMIN_FRAME_BYTES`.
    A live row is the smallest a row renders as — a revoked one carries a second
    instant where this one carries ``null`` — so a record derived from it is long
    enough whatever the rows in it turn out to be. The last assertion re-derives the
    ceiling from the reply's own rows, so a row that grew or shrank cannot leave the
    record under the ceiling and this test quietly vacuous.
    """
    store = EnrolmentStore(tmp_path / ENROLMENTS_FILENAME)
    verifier = verifier_for("x" * 43)
    store.enrol(_long_record_identity(0), verifier=verifier, now=_MOMENT)
    registry = DeviceRegistry(store, hub_identity=_HUB_ID)
    listener = AdminListener(
        registry, data_dir=tmp_path, remove_device=_nothing_to_remove, now=_clock
    )
    await listener.start()
    await listener.begin_serving()
    try:
        one_row = await _act(listener, {"act": "list"})
        row_bytes = len(json.dumps(one_row["enrolments"][0]).encode())
        record_length = _PAST_THE_CEILING * (ADMIN_FRAME_BYTES // row_bytes + 1)
        _grow_the_record(store.path, upto=record_length)
        listed = await _act(listener, {"act": "list"})
    finally:
        await listener.stop_accepting()
        await listener.aclose()
        store.close()

    assert listed["ok"]
    assert len(json.dumps(listed).encode()) < ADMIN_FRAME_BYTES
    assert len(listed["enrolments"]) == LISTING_LIMIT
    assert listed["enrolments_omitted"] == record_length - LISTING_LIMIT
    rendered = len(json.dumps(listed["enrolments"]).encode())
    assert record_length * (rendered // LISTING_LIMIT) > ADMIN_FRAME_BYTES


async def test_a_listing_says_what_it_did_not_show(tmp_path: Path) -> None:
    """A bound is only honest if the surface reports it (ADR-0083's ruling 4).

    "A listing that quietly stopped at a limit" would read as a complete record, and
    an owner checking which devices they enrolled would draw a conclusion from a
    partial answer. So each section's ``*_omitted`` is on every reply — zero when
    nothing was — and the command prints it.
    """
    async with _admin(tmp_path) as (listener, _):
        await _act(listener, {"act": "enrol", "identity": _DEVICE})
        listed = await _act(listener, {"act": "list"})
    for section in ("enrolments", "devices", "registrations"):
        assert listed[f"{section}_omitted"] == 0


def test_the_command_says_how_many_enrolments_it_did_not_show(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The operator-facing half of the clause above."""
    code = _render(
        {
            "ok": True,
            "hub_identity": _HUB_ID,
            "enrolments": [
                {
                    "overlay_identity": _DEVICE,
                    "enrolled_at": _MOMENT.isoformat(),
                    "revoked_at": None,
                    "live": True,
                }
            ],
            "enrolments_omitted": 42,
            "devices": [{"device": _DEVICE, "kind": "hub_device", "roles": [], "admitted": True}],
            "devices_omitted": 7,
            "registrations": [],
            "registrations_omitted": 3,
        },
        "list",
    )
    assert code == EXIT_OK
    printed = capsys.readouterr().out
    assert "42 older enrolment(s) not shown" in printed
    assert "7 older device(s) not shown" in printed
    assert "3 older registration(s) not shown" in printed


async def test_a_hub_that_goes_away_mid_act_is_reported_rather_than_raised(
    tmp_path: Path,
) -> None:
    """The device command reports a transport failure; it does not traceback.

    ``read_frame`` reports a peer that closed as ``ConnectionClosedError``, which is
    this project's own hierarchy and is neither an ``OSError`` nor a ``ValueError``.
    A handler that named only those two would let it escape ``asyncio.run`` and
    print a stack trace — where ADR-0083's ruling 4 asks for a sentence and an exit
    code, and where the hub being mid-shutdown is the commonest way to meet it.
    """
    socket = tmp_path / ADMIN_SOCKET_FILENAME

    async def _hang_up(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        del reader
        writer.close()

    server = await asyncio.start_unix_server(_hang_up, path=str(socket))
    try:
        code = await _perform(socket, {"act": "list"}, loopback=tmp_path / SOCKET_FILENAME)
    finally:
        server.close()
        await server.wait_closed()
    assert code == EXIT_RESTART


async def test_a_reply_that_does_not_decode_is_reported_rather_than_raised(
    tmp_path: Path,
) -> None:
    """The same handler's other limb, and the pair is what makes it a rule.

    A hub answering with bytes that are not JSON is the same class of failure as one
    that never answered: the act's outcome is unknown either way, and the command
    says so instead of failing inside the decode.
    """
    socket = tmp_path / ADMIN_SOCKET_FILENAME

    async def _gibberish(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await read_frame(
            reader,
            max_frame_bytes=ADMIN_FRAME_BYTES,
            timeout=ADMIN_TIMEOUT,
            idle_timeout=ADMIN_TIMEOUT,
        )
        await write_frame(writer, b"\xff\xfe not json", max_frame_bytes=ADMIN_FRAME_BYTES)
        writer.close()

    server = await asyncio.start_unix_server(_gibberish, path=str(socket))
    try:
        code = await _perform(socket, {"act": "list"}, loopback=tmp_path / SOCKET_FILENAME)
    finally:
        server.close()
        await server.wait_closed()
    assert code == EXIT_RESTART


async def test_a_device_command_that_finds_no_hub_says_where_it_looked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Device acts are the running hub's, so "no hub" is the expected answer when it
    is stopped — and it names the socket and the command that starts one.

    Neither socket exists here, which is the state a stopped hub leaves: ADR-0083
    §4 unlinks the loopback socket at the start of phase A, so nothing answers on
    either door and the advice to start one is the right advice.
    """
    code = await _perform(
        tmp_path / ADMIN_SOCKET_FILENAME,
        {"act": "list"},
        loopback=tmp_path / SOCKET_FILENAME,
    )
    assert code == EXIT_RESTART
    printed = capsys.readouterr().err
    assert "no hub is listening" in printed
    assert "ai-assistant-hub" in printed


async def test_a_device_command_on_a_hub_whose_control_socket_is_gone_says_restart_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The other state an absent control socket can be, told apart rather than
    guessed at (#1441).

    Every hub binds the control socket before it opens ADR-0084 §1's door (ADR-0298
    §4:13), so a hub answering there with no ``admin.sock`` beside it had the socket
    removed from under it, or predates the roster. The message must not send the
    owner to start the hub that is answering the probe, and the code must not say
    "come back": running this again, unchanged, never succeeds.
    """

    async def _accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        del reader
        writer.close()

    loopback = tmp_path / SOCKET_FILENAME
    server = await asyncio.start_unix_server(_accept, path=str(loopback))
    try:
        code = await _perform(tmp_path / ADMIN_SOCKET_FILENAME, {"act": "list"}, loopback=loopback)
    finally:
        server.close()
        await server.wait_closed()

    assert code == EXIT_DEPLOYMENT
    printed = capsys.readouterr().err
    assert "restart the hub" in printed
    assert str(loopback) in printed
    assert "no hub is listening" not in printed
    assert "start it with 'ai-assistant-hub'" not in printed


async def test_a_control_socket_bound_but_not_yet_serving_is_restartable_not_fatal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The third state, which the loopback probe alone would misreport.

    ADR-0083 §14.2's "every door binds before any door accepts" makes the hub bind
    ``admin.sock`` *before* it opens ADR-0084 §1's door and begin serving it just
    *after* — and a Unix socket that is bound and not yet serving refuses rather
    than accepting. So there is a startup instant in which the loopback door
    answers and this one refuses, and a report deciding on the loopback probe alone
    would tell an owner whose hub is merely starting to restart it, fatally.

    The errno separates them at no cost: a refusal means the socket file is there,
    which this state has and a removed socket does not. The state is restartable,
    because the next attempt succeeds.
    """

    async def _accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        del reader
        writer.close()

    loopback = tmp_path / SOCKET_FILENAME
    control = tmp_path / ADMIN_SOCKET_FILENAME
    hub = await asyncio.start_unix_server(_accept, path=str(loopback))
    # Bound, deliberately never served: this is what the hub's own `start` does
    # before `begin_serving`, and it is the state under test.
    door = await asyncio.start_unix_server(_accept, path=str(control), start_serving=False)
    try:
        code = await _perform(control, {"act": "list"}, loopback=loopback)
    finally:
        for server in (hub, door):
            server.close()
            await server.wait_closed()

    assert code == EXIT_RESTART
    printed = capsys.readouterr().err
    assert "not answering yet" in printed
    assert "try again" in printed
    # Not the fatal message: the deployment is not misconfigured, it is starting.
    assert "there is no control socket" not in printed


async def test_a_loopback_peer_that_is_not_this_user_is_not_evidence_of_a_hub(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The probe authenticates its peer from the kernel before it counts as evidence.

    ADR-0084 §1: filesystem checks "are a walk over topology the operator controls,
    and a walk can be wrong — a bind mount, an ACL, a symlinked ancestor", so a
    client reads the peer's credentials rather than inferring from the path. Nothing
    is sent on this probe, so §1's "before sending anything" is not what compels the
    check here; the point is that the fatal branch tells an owner their hub's
    control socket is gone, and another user's process bound at that path must not
    be able to say that on the hub's behalf.

    Both limbs of ``check_peer_is_self`` raise ``ProtocolError`` — a foreign uid, and
    a platform exposing no peer-credential call at all — and §1 fixes the direction
    for both: fail closed. Here that costs nothing, because the message it falls
    back to says to start the hub, and a hub that starts takes the instance lock and
    rebinds this socket over whatever was squatting on it.
    """

    async def _accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        del reader
        writer.close()

    def _foreign(sock: object) -> None:
        del sock
        msg = "the process listening on this socket runs as uid 4242, not as uid 1000"
        raise ProtocolError(msg)

    monkeypatch.setattr(device, "check_peer_is_self", _foreign)

    loopback = tmp_path / SOCKET_FILENAME
    server = await asyncio.start_unix_server(_accept, path=str(loopback))
    try:
        code = await _perform(tmp_path / ADMIN_SOCKET_FILENAME, {"act": "list"}, loopback=loopback)
    finally:
        server.close()
        await server.wait_closed()

    assert code == EXIT_RESTART
    printed = capsys.readouterr().err
    assert "no hub is listening" in printed
    # Emphatically not the fatal branch: an unauthenticated peer must not be able to
    # tell an owner that their hub's control socket is gone.
    assert "there is no control socket" not in printed


async def test_a_kernel_failure_reading_peer_credentials_fails_closed_not_loudly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The peer check's other failure mode, which is an ``OSError`` and not a
    ``ProtocolError``.

    The uid is read with ``getsockopt`` — after the connect, so outside the handler
    that guards it — and it can fail on a connection the peer has already torn down.
    The probe promises ``False`` whenever peer identity cannot be established, and a
    traceback out of a diagnostic is exactly what ADR-0083's ruling 4 asks a sentence
    and an exit code in place of.
    """

    async def _accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        del reader
        writer.close()

    def _kernel_said_no(sock: object) -> None:
        del sock
        raise OSError(errno.ENOTCONN, "Transport endpoint is not connected")

    monkeypatch.setattr(device, "check_peer_is_self", _kernel_said_no)

    loopback = tmp_path / SOCKET_FILENAME
    server = await asyncio.start_unix_server(_accept, path=str(loopback))
    try:
        code = await _perform(tmp_path / ADMIN_SOCKET_FILENAME, {"act": "list"}, loopback=loopback)
    finally:
        server.close()
        await server.wait_closed()

    assert code == EXIT_RESTART
    assert "no hub is listening" in capsys.readouterr().err


async def test_something_that_is_not_a_socket_at_the_control_path_is_not_called_transient(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refusal does not mean "a socket that is not serving yet".

    Connecting to an ordinary *file* at that path — or a directory — refuses with
    the same ``ECONNREFUSED`` a bound-but-not-yet-serving socket does. Nothing about
    that resolves by waiting, so reporting it as the hub's startup instant would
    hand an owner advice that can never work.
    """

    async def _accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        del reader
        writer.close()

    loopback = tmp_path / SOCKET_FILENAME
    control = tmp_path / ADMIN_SOCKET_FILENAME
    control.write_text("not a socket", encoding="utf-8")
    server = await asyncio.start_unix_server(_accept, path=str(loopback))
    try:
        code = await _perform(control, {"act": "list"}, loopback=loopback)
    finally:
        server.close()
        await server.wait_closed()

    assert code == EXIT_DEPLOYMENT
    printed = capsys.readouterr().err
    assert "is not a socket" in printed
    assert "not answering yet" not in printed


async def test_a_client_that_hangs_up_mid_act_does_not_fault_the_hub(tmp_path: Path) -> None:
    """The mirror of the two cases above, on the hub's side.

    A device command interrupted between frames is the ordinary ending, not a fault:
    the hub logs it and goes on serving. Without the transport clause it would reach
    the catch-all and print a traceback for somebody pressing Ctrl-C.
    """
    async with _admin(tmp_path) as (listener, registry):
        reader, writer = await asyncio.open_unix_connection(str(listener.path))
        del reader
        writer.close()
        with contextlib.suppress(Exception):
            await writer.wait_closed()
        assert (await _act(listener, {"act": "enrol", "identity": _DEVICE}))["ok"]
        assert registry.enrolments()[1] == 1


async def test_an_over_long_identity_is_refused_and_leaves_no_enrolment_behind(
    tmp_path: Path,
) -> None:
    """The boundary the enrolment reply, not the request, actually binds.

    An identity can be short enough for the *request* to fit inside
    :data:`ADMIN_FRAME_BYTES` and long enough that the *reply* — which repeats it
    beside the credential — does not. Committing first and rendering second would
    leave the device enrolled under a credential nobody ever read, defeating
    ADR-0124 §6's "disclosed to the owner once at enrolment and never again" with
    a value nothing bounded.

    So the refusal comes before the act, and both halves are asserted: the owner
    reads a sentence naming the bound, and the record is untouched.
    """
    async with _admin(tmp_path) as (listener, registry):
        huge = "n" * (ADMIN_FRAME_BYTES - 200)
        reply = await _act(listener, {"act": "enrol", "identity": huge})
        assert reply["ok"] is False
        assert str(MAX_OVERLAY_IDENTITY_BYTES) in reply["error"]
        assert registry.enrolments() == ([], 0)


async def test_an_identity_at_the_bound_is_admitted_and_its_reply_fits(
    tmp_path: Path,
) -> None:
    """The discriminating half: a bound that refused everything would pass above.

    Driven *at* the bound rather than inside it, so an off-by-one that refused the
    longest permitted identity fails here — and the reply is measured, which is what
    makes the bound's own justification true rather than asserted.
    """
    async with _admin(tmp_path) as (listener, registry):
        longest = "n" * MAX_OVERLAY_IDENTITY_BYTES
        reply = await _act(listener, {"act": "enrol", "identity": longest})
        assert reply["ok"]
        assert len(json.dumps(reply).encode()) < ADMIN_FRAME_BYTES
        assert registry.verify(longest, reply["credential"]).enrolment_id is not None


def test_the_record_refuses_an_over_long_identity_before_it_writes_a_row(
    tmp_path: Path,
) -> None:
    """The invariant beneath the surface's message, held by the store itself.

    The surface's refusal is what an owner reads; this is what makes the guarantee
    true of any caller — including a future act that forgot to check, which is
    exactly how the bug this closes would come back.
    """
    store = EnrolmentStore(tmp_path / ENROLMENTS_FILENAME)
    try:
        with pytest.raises(ValueError, match=str(MAX_OVERLAY_IDENTITY_BYTES)):
            store.enrol(
                "n" * (MAX_OVERLAY_IDENTITY_BYTES + 1),
                verifier=verifier_for("x" * 43),
                now=_MOMENT,
            )
        assert store.recent_enrolments(limit=10) == ([], 0)
    finally:
        store.close()


async def test_a_full_listing_of_the_longest_identities_still_fits_one_frame(
    tmp_path: Path,
) -> None:
    """The two bounds are only a bound together, which is why this is one test.

    A limit on *rows* bounds the answer only if a row is bounded too: two hundred
    unbounded identities would overflow the frame exactly as one would. Driven at
    both maxima at once — the row limit and the identity bound — in all three of the
    listing's sections, every device holding every role and every registration
    revoked so each row renders at its longest, so the arithmetic is checked rather
    than assumed.
    """
    store = EnrolmentStore(tmp_path / ENROLMENTS_FILENAME)
    verifier = verifier_for("x" * 43)
    gateway = "g".ljust(MAX_OVERLAY_IDENTITY_BYTES, "g")
    for index in range(LISTING_LIMIT + 20):
        enrolled = f"{index:04d}".ljust(MAX_OVERLAY_IDENTITY_BYTES, "n")
        browser = f"{index:04d}".ljust(MAX_OVERLAY_IDENTITY_BYTES, "b")
        enrolment, _ = store.enrol(enrolled, verifier=verifier, now=_MOMENT)
        # Every enrolled device marked as a gateway too (ADR-0378 §2:5), so the
        # section of marks is past its bound as well.
        store.mark_gateway(enrolment.enrolment_id, now=_MOMENT)
        store.register(browser, gateway=gateway, now=_MOMENT)
        for role in DeviceRole:
            store.assign_role(enrolled, role)
        store.revoke_registration(browser, gateway=gateway, now=_MOMENT)
    registry = DeviceRegistry(store, hub_identity=_HUB_ID)
    listener = AdminListener(
        registry, data_dir=tmp_path, remove_device=_nothing_to_remove, now=_clock
    )
    await listener.start()
    await listener.begin_serving()
    try:
        listed = await _act(listener, {"act": "list"})
    finally:
        await listener.stop_accepting()
        await listener.aclose()
        store.close()
    for section, total in (
        ("enrolments", LISTING_LIMIT + 20),
        ("devices", 2 * (LISTING_LIMIT + 20)),
        ("registrations", LISTING_LIMIT + 20),
        ("gateways", LISTING_LIMIT + 20),
    ):
        assert len(listed[section]) == LISTING_LIMIT
        assert listed[f"{section}_omitted"] == total - LISTING_LIMIT
    assert len(json.dumps(listed).encode()) < ADMIN_FRAME_BYTES


# --- the roster's acts (ADR-0298 §4) ---------------------------------------------

_PHONE: Final = "nPHONE22CNTRL"


def _gateway(registry: DeviceRegistry) -> DeviceRegistry:
    """Enrol ``_DEVICE`` and mark it as a gateway, once, so it may name (ADR-0378 §2:1)."""
    if not registry.is_gateway(_DEVICE):
        registry.enrol(_DEVICE, now=_MOMENT)
        registry.mark_gateway(_DEVICE, now=_MOMENT)
    return registry


async def test_roles_are_given_and_taken_through_the_socket(tmp_path: Path) -> None:
    """ADR-0298 §4:12: roles are assigned "only by ``ai-assistant-device`` on the hub's
    own machine". Each reply says whether it changed anything and what the device
    holds now."""
    async with _admin(tmp_path) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        given = await _act(listener, {"act": "assign", "identity": _PHONE, "role": "commands"})
        again = await _act(listener, {"act": "assign", "identity": _PHONE, "role": "commands"})
        taken = await _act(listener, {"act": "withdraw", "identity": _PHONE, "role": "commands"})
    assert given == {"ok": True, "changed": True, "roles": ["commands"]}
    assert again == {"ok": True, "changed": False, "roles": ["commands"]}
    assert taken == {"ok": True, "changed": True, "roles": []}


@pytest.mark.parametrize(
    "request_body",
    [
        {"act": "assign", "identity": _PHONE},
        {"act": "assign", "identity": _PHONE, "role": "host"},
        {"act": "assign", "identity": _PHONE, "role": ["commands"]},
        {"act": "restore", "identity": _PHONE},
        {"act": "revoke", "identity": _PHONE, "gateway": "  "},
    ],
)
async def test_a_malformed_roster_act_is_refused_and_changes_nothing(
    request_body: dict[str, Any], tmp_path: Path
) -> None:
    """A role the roster does not hold, or a gateway that is not named, is refused in a
    sentence rather than guessed at."""
    async with _admin(tmp_path) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        reply = await _act(listener, request_body)
        assert reply["ok"] is False
        assert registry.roles_of(_PHONE) == frozenset()
        assert registry.registrations()[0][0].is_live


async def test_a_role_for_a_machine_nothing_admits_is_refused_in_a_sentence(
    tmp_path: Path,
) -> None:
    """The record's refusal reaches the owner as the reply's error, not a closed socket."""
    async with _admin(tmp_path) as (listener, _):
        reply = await _act(listener, {"act": "assign", "identity": _PHONE, "role": "commands"})
    assert reply["ok"] is False
    assert "not a device this hub admits" in reply["error"]


async def test_one_registration_is_revoked_and_restored_through_the_socket(
    tmp_path: Path,
) -> None:
    """ADR-0298 §4:8 and §4:9: "The owner revokes, at the hub with ``ai-assistant-device``,
    either one registration or a whole device", and only the owner's act restores a
    revoked registration."""
    async with _admin(tmp_path) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        revoked = await _act(listener, {"act": "revoke", "identity": _PHONE, "gateway": "hub"})
        refused = registry.accept_naming("hub", _PHONE, now=_MOMENT)
        restored = await _act(listener, {"act": "restore", "identity": _PHONE, "gateway": "hub"})
        accepted = registry.accept_naming("hub", _PHONE, now=_MOMENT)
    assert revoked == {"ok": True, "revoked": True, "memberships": False}
    assert not refused.accepted
    assert restored == {"ok": True, "restored": True, "roles": []}
    assert accepted.accepted


async def test_the_listing_shows_the_roster_and_every_registration(tmp_path: Path) -> None:
    """ADR-0298 §4:6: the owner "can see every machine each gateway has named" — the
    revoked registration as well as the live one — and each device's kind and roles."""
    async with _admin(tmp_path) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        registry.assign(_PHONE, DeviceRole.COMMANDS)
        registry.accept_naming("hub", _DEVICE, now=_MOMENT)
        registry.revoke_registration(_DEVICE, gateway="hub", now=_MOMENT)
        listed = await _act(listener, {"act": "list"})
    assert {one["device"]: one for one in listed["devices"]} == {
        _PHONE: {
            "device": _PHONE,
            "kind": "browser_device",
            "roles": ["commands"],
            "admitted": True,
            "gateway": False,
        },
        _DEVICE: {
            "device": _DEVICE,
            "kind": "browser_device",
            "roles": [],
            "admitted": False,
            "gateway": False,
        },
    }
    assert [(one["device"], one["gateway"], one["live"]) for one in listed["registrations"]] == [
        (_DEVICE, "hub", False),
        (_PHONE, "hub", True),
    ]


async def test_a_gateway_is_marked_and_unmarked_through_the_socket_and_listed(
    tmp_path: Path,
) -> None:
    """ADR-0378 §2:2: "The owner marks a device as a gateway, and withdraws the mark,
    only at the hub with ``ai-assistant-device``"; §2:5: the listing "lists which devices
    are marked as gateways, beside the registrations under each"."""
    async with _admin(tmp_path) as (listener, registry):
        registry.enrol(_DEVICE, now=_MOMENT)
        marked = await _act(listener, {"act": "mark-gateway", "identity": _DEVICE})
        again = await _act(listener, {"act": "mark-gateway", "identity": _DEVICE})
        named = registry.accept_naming(_DEVICE, _PHONE, now=_MOMENT)
        listed = await _act(listener, {"act": "list"})
        unmarked = await _act(listener, {"act": "unmark-gateway", "identity": _DEVICE})
        refused = registry.accept_naming(_DEVICE, _PHONE, now=_MOMENT)
        after = await _act(listener, {"act": "list"})
        browser = await _act(listener, {"act": "mark-gateway", "identity": _PHONE})
        hub_itself = await _act(listener, {"act": "mark-gateway", "identity": "hub"})
    assert marked == {"ok": True, "changed": True, "gateway": True}
    assert again == {"ok": True, "changed": False, "gateway": True}
    assert named.accepted
    assert listed["gateways"] == [{"device": _DEVICE, "marked_at": _MOMENT.isoformat()}]
    assert listed["gateways_omitted"] == 0
    assert {one["device"]: one["gateway"] for one in listed["devices"]} == {
        _DEVICE: True,
        _PHONE: False,
    }
    assert [(one["device"], one["gateway"]) for one in listed["registrations"]] == [
        (_PHONE, _DEVICE)
    ]
    assert unmarked == {"ok": True, "changed": True, "gateway": False}
    assert not refused.accepted
    assert after["gateways"] == []
    assert browser["ok"] is False
    assert "no live enrolment" in browser["error"]
    assert hub_itself["ok"] is False
    assert "needs no mark" in hub_itself["error"]


@pytest.mark.parametrize(
    ("act", "reply", "said"),
    [
        ("mark-gateway", {"ok": True, "changed": True, "gateway": True}, "Marked as a gateway"),
        ("mark-gateway", {"ok": True, "changed": False, "gateway": True}, "Already marked"),
        (
            "unmark-gateway",
            {"ok": True, "changed": True, "gateway": False},
            "gateway mark is withdrawn",
        ),
        ("unmark-gateway", {"ok": True, "changed": False, "gateway": False}, "was not marked"),
    ],
)
def test_the_command_renders_a_mark_and_its_withdrawal(
    capsys: pytest.CaptureFixture[str], act: str, reply: dict[str, Any], said: str
) -> None:
    """Each answer says what changed, and what the owner does next."""
    assert _render(reply, act) == EXIT_OK
    assert said in capsys.readouterr().out


def test_the_command_lists_the_gateways(capsys: pytest.CaptureFixture[str]) -> None:
    """``hub`` names by rule, and each marked device is listed with when it was marked."""
    _render(
        {
            "ok": True,
            "hub_identity": _HUB_ID,
            "devices": [
                {
                    "device": _DEVICE,
                    "kind": "hub_device",
                    "roles": [],
                    "admitted": True,
                    "gateway": True,
                }
            ],
            "gateways": [{"device": _DEVICE, "marked_at": _MOMENT.isoformat()}],
        },
        "list",
    )
    printed = capsys.readouterr().out
    assert "Gateways:" in printed
    assert "hub  the hub's own machine, by rule" in printed
    assert f"{_DEVICE}  marked {_MOMENT.isoformat()}" in printed
    assert f"{_DEVICE}  hub_device  no role  gateway" in printed


async def test_a_hub_with_no_remote_listener_refuses_an_enrolment_and_performs_roster_acts(
    tmp_path: Path,
) -> None:
    """ADR-0298 §4:13 binds this socket on every hub. A hub with no remote listener has
    no hub identity to disclose beside a credential, so its enrolment is refused in a
    sentence naming the setting — and the roster's acts work."""
    store = EnrolmentStore(tmp_path / ENROLMENTS_FILENAME)
    registry = DeviceRegistry(store, hub_identity=None)
    listener = AdminListener(
        registry, data_dir=tmp_path, remove_device=_nothing_to_remove, now=_clock
    )
    await listener.start()
    await listener.begin_serving()
    try:
        enrolled = await _act(listener, {"act": "enrol", "identity": _DEVICE})
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        given = await _act(listener, {"act": "assign", "identity": _PHONE, "role": "spokes"})
        listed = await _act(listener, {"act": "list"})
        assert registry.enrolments() == ([], 0)
    finally:
        await listener.stop_accepting()
        await listener.aclose()
        store.close()
    assert enrolled["ok"] is False
    assert "ASSISTANT_HUB_REMOTE_ADDRESS" in enrolled["error"]
    assert given["ok"] is True
    assert listed["hub_identity"] is None


@pytest.mark.parametrize("act", ["revoke", "assign", "withdraw"])
async def test_the_hubs_own_machine_is_refused_by_name(act: str, tmp_path: Path) -> None:
    """``hub`` is never revoked and its roles are not a row (ADR-0298 §3:2, §3:4)."""
    async with _admin(tmp_path) as (listener, _):
        reply = await _act(listener, {"act": act, "identity": "hub", "role": "commands"})
    assert reply["ok"] is False
    assert "hub's own machine" in reply["error"]


def test_the_command_renders_a_whole_devices_revocation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Each part the act revoked is said, so an owner can see it reached everything."""
    code = _render(
        {"ok": True, "enrolment": True, "registrations": 2, "roles": ["commands"]}, "revoke"
    )
    printed = capsys.readouterr().out
    assert code == EXIT_OK
    assert "enrolment is revoked" in printed
    assert "2 registration(s)" in printed
    assert "Roles cleared: commands." in printed


def test_the_command_says_a_revocation_that_found_nothing_changed_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Reported honestly rather than claimed."""
    _render({"ok": True, "enrolment": False, "registrations": 0, "roles": []}, "revoke")
    assert "nothing changed" in capsys.readouterr().out


async def test_a_restore_reports_the_roles_the_device_actually_holds(tmp_path: Path) -> None:
    """A device still admitted under another gateway keeps its roles across one
    registration's revocation and restoring, and the reply says so rather than
    claiming it holds none."""
    async with _admin(tmp_path) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        _gateway(registry).accept_naming(_DEVICE, _PHONE, now=_MOMENT)
        registry.assign(_PHONE, DeviceRole.COMMANDS)
        await _act(listener, {"act": "revoke", "identity": _PHONE, "gateway": "hub"})
        restored = await _act(listener, {"act": "restore", "identity": _PHONE, "gateway": "hub"})
    assert restored == {"ok": True, "restored": True, "roles": ["commands"]}


def test_the_command_prints_the_roles_a_restored_device_holds(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """ADR-0298 §4:11's "holds no role" is true only of a device the restore
    re-admitted, so the command prints what the hub says it holds."""
    _render({"ok": True, "restored": True, "roles": []}, "restore")
    assert "Roles: none" in capsys.readouterr().out
    _render({"ok": True, "restored": True, "roles": ["commands"]}, "restore")
    printed = capsys.readouterr().out
    assert "Roles: commands" in printed
    assert "no role" not in printed


def test_the_command_prints_what_a_device_holds_after_a_role_act(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The reply's roles are the device's, after the act."""
    _render({"ok": True, "changed": True, "roles": ["commands", "spokes"]}, "assign")
    assert "Roles: commands, spokes" in capsys.readouterr().out


def test_the_command_line_builds_each_roster_act(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each act's arguments reach the request the hub reads, and nothing else does."""
    sent: list[dict[str, Any]] = []

    async def _record(socket: Path, request: dict[str, Any], *, loopback: Path) -> int:
        del socket, loopback
        sent.append(request)
        return EXIT_OK

    monkeypatch.setattr(device, "_perform", _record)
    monkeypatch.setenv("ASSISTANT_DATA_DIR", "/tmp/ds1-roster-args")  # noqa: S108 - never opened
    for argv in (
        ["assign", _PHONE, "commands"],
        ["withdraw", _PHONE, "spokes"],
        ["revoke", _PHONE],
        ["revoke", _PHONE, "--gateway", "hub"],
        ["restore", _PHONE, "--gateway", "hub"],
        ["list"],
    ):
        assert device.main(argv) == EXIT_OK
    assert sent == [
        {"act": "assign", "identity": _PHONE, "role": "commands"},
        {"act": "withdraw", "identity": _PHONE, "role": "spokes"},
        {"act": "revoke", "identity": _PHONE},
        {"act": "revoke", "identity": _PHONE, "gateway": "hub"},
        {"act": "restore", "identity": _PHONE, "gateway": "hub"},
        {"act": "list"},
    ]


def test_the_command_line_refuses_a_role_the_roster_does_not_hold() -> None:
    """argparse refuses it before any socket is opened."""
    with pytest.raises(SystemExit) as raised:
        device.main(["assign", _PHONE, "host"])
    assert raised.value.code == 2


def test_the_help_says_a_device_does_nothing_until_given_a_role(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """ADR-0298 §9:4: at the cutover every enrolled and registered device "holds no
    role", and the hub checks every request from then on, so the help tells the owner
    that a device without a role is refused — and no longer that roles are not enforced.
    """
    with pytest.raises(SystemExit):
        device.main(["--help"])
    printed = " ".join(capsys.readouterr().out.split())
    assert "not yet enforced" not in printed
    assert "A device does nothing until it is given a role" in printed
    assert "The hub checks every request against these roles" in printed


# --- ADR-0298 §4:10: revocation removes the device from every set ----------------------


async def _sets_naming(device: str) -> FakeConversationStore:
    """A chat space whose "my devices" and one conversation's devices name ``device``."""
    space = FakeConversationStore()
    named = ChatDevice(device_id=device, access=DeviceAccess.READ_WRITE)
    await space.set_my_devices((named,))
    started = await space.start(home=RecordHome.owners(), placement=OWNERS_SCORE)
    await space.set_conversation_devices(started.id, (named,))
    return space


async def test_revoking_a_device_removes_it_from_every_set(tmp_path: Path) -> None:
    """ADR-0298 §4:10: revoking a device "removes it from 'my devices' and from every
    conversation's devices", each a change the other devices see (ADR-0296 §3:6).

    Over the canonical chat space, so what is asserted is the sets afterwards and the
    changes recorded, not that some function was called.
    """
    space = await _sets_naming(_PHONE)
    async with _admin(tmp_path, remove_device=space.remove_device) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        reply = await _act(listener, {"act": "revoke", "identity": _PHONE})

    assert reply["ok"] is True
    assert reply["memberships"] is True
    assert await space.my_devices() == ()
    (conversation,) = await space.recent()
    assert await space.conversation_devices(conversation.id) == ()
    removals = [
        change
        for change in (await space.changes(after=0)).changes
        if isinstance(change, DevicesChangedChange) and change.devices == ()
    ]
    assert len(removals) == 2


async def test_revoking_one_registration_keeps_a_device_something_else_admits(
    tmp_path: Path,
) -> None:
    """A phone listed at two gateways keeps its place in the conversations it reads when
    one of them is revoked — the rule the record keeps for roles, applied to the sets —
    and leaves them once the last registration goes."""
    space = await _sets_naming(_PHONE)
    async with _admin(tmp_path, remove_device=space.remove_device) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        _gateway(registry).accept_naming(_DEVICE, _PHONE, now=_MOMENT)
        first = await _act(listener, {"act": "revoke", "identity": _PHONE, "gateway": "hub"})
        kept = await space.my_devices()
        last = await _act(listener, {"act": "revoke", "identity": _PHONE, "gateway": _DEVICE})

    assert first == {"ok": True, "revoked": True, "memberships": False}
    assert [one.device_id for one in kept] == [_PHONE]
    assert last == {"ok": True, "revoked": True, "memberships": True}
    assert await space.my_devices() == ()


async def test_a_removal_that_fails_revokes_nothing(tmp_path: Path) -> None:
    """The memberships go first, so a removal that fails leaves no half-done state: the
    device is not revoked, the owner is told so, and the same act run again does both.

    The case that ordering closes (review of PR #2727): had the record moved first, a
    failed removal would leave a revoked phone still an end of its conversations, and
    a second gateway's naming would register it afresh — with no role, but with every
    membership the owner meant to take away.
    """
    space = await _sets_naming(_PHONE)
    attempts: list[str] = []

    async def _flaky(device: str) -> bool:
        attempts.append(device)
        if len(attempts) == 1:
            msg = "the conversation store could not be written"
            raise ConversationStoreError(msg)
        return await space.remove_device(device)

    async with _admin(tmp_path, remove_device=_flaky) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        failed = await _act(listener, {"act": "revoke", "identity": _PHONE})
        still = registry.is_known(_PHONE)
        again = await _act(listener, {"act": "revoke", "identity": _PHONE})
        renamed = _gateway(registry).accept_naming(_DEVICE, _PHONE, now=_MOMENT)

    assert failed["ok"] is False
    assert "nothing was revoked" in failed["error"]
    assert still, "a failed removal revoked nothing"
    assert again["ok"] is True
    assert again["registrations"] == 1
    assert again["memberships"] is True
    assert renamed.accepted, "another gateway may name it again (ADR-0298 §4:9)"
    assert await space.my_devices() == (), "and it comes back an end of nothing"


async def test_a_device_being_revoked_is_refused_and_named_in_no_set(tmp_path: Path) -> None:
    """While its memberships are removed the device cannot put itself back: the roster
    refuses its every request and knows it as no device, until the record has moved."""
    seen: list[tuple[bool, bool]] = []
    held: list[HubRoster] = []

    async def _observing(device: str) -> bool:
        roster = held[0]
        with pytest.raises(DeviceRefusedError) as refused:
            roster.requesting_device(connecting="hub", acting_for=device)
        seen.append((refused.value.reason is DeviceRefusal.NOT_ACCEPTED, roster.knows(device)))
        return False

    async with _admin(tmp_path, remove_device=_observing) as (listener, registry):
        held.append(HubRoster(registry))
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        await _act(listener, {"act": "revoke", "identity": _PHONE})
        withheld_after = registry.is_withheld(_PHONE)

    assert seen == [(True, False)]
    assert not withheld_after


async def test_the_hubs_own_machine_is_refused_before_any_set_is_touched(
    tmp_path: Path,
) -> None:
    """``hub`` is never revoked (ADR-0298 §3:4), and the refusal comes before the
    removal, so "my devices" is not emptied of the hub's own machine on the way."""
    called: list[str] = []

    async def _recording(device: str) -> bool:
        called.append(device)
        return True

    async with _admin(tmp_path, remove_device=_recording) as (listener, _):
        whole = await _act(listener, {"act": "revoke", "identity": "hub"})
        one = await _act(listener, {"act": "revoke", "identity": "hub", "gateway": "hub"})

    assert whole["ok"] is False
    assert one["ok"] is False
    assert called == []


def test_a_revocation_says_the_device_left_your_devices(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """ADR-0298 §4:10's second half, reported to the owner who asked for it."""
    code = _render(
        {"ok": True, "enrolment": False, "registrations": 0, "roles": [], "memberships": True},
        "revoke",
    )
    assert code == EXIT_OK
    assert "Removed from your devices" in capsys.readouterr().out


async def test_no_other_act_lands_while_a_revocation_awaits_the_store(tmp_path: Path) -> None:
    """Review round 2 of PR #2727: a revocation decides whether it empties the device's
    sets, then awaits the store. A restore landing in that gap would re-admit the
    device under another gateway and still have its memberships erased. Acts are one
    at a time, so the restore waits, and the outcome is the sequential one: revoked,
    then restored with no role and an end of nothing.
    """
    space = await _sets_naming(_PHONE)
    paused = asyncio.Event()
    entered = asyncio.Event()

    async def _paused(device: str) -> bool:
        entered.set()
        await paused.wait()
        return await space.remove_device(device)

    async with _admin(tmp_path, remove_device=_paused) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        _gateway(registry).accept_naming(_DEVICE, _PHONE, now=_MOMENT)
        registry.revoke_registration(_PHONE, gateway=_DEVICE, now=_MOMENT)
        revoking = asyncio.create_task(
            _act(listener, {"act": "revoke", "identity": _PHONE, "gateway": "hub"})
        )
        await entered.wait()
        restoring = asyncio.create_task(
            _act(listener, {"act": "restore", "identity": _PHONE, "gateway": _DEVICE})
        )
        for _ in range(20):
            await asyncio.sleep(0)
        assert not restoring.done(), "the restore waits for the revocation"
        paused.set()
        revoked = await revoking
        restored = await restoring

    assert revoked == {"ok": True, "revoked": True, "memberships": True}
    assert restored == {"ok": True, "restored": True, "roles": []}
    assert await space.my_devices() == ()


async def test_a_revocation_whose_reply_times_out_still_finishes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review round 3 of PR #2727: the connection's deadline must not stop a revocation
    between emptying the device's sets and revoking it, which would leave the device
    admitted, with its roles, and an end of nothing. The act runs on, holding the
    device withheld until the record has moved."""
    space = await _sets_naming(_PHONE)
    paused = asyncio.Event()
    entered = asyncio.Event()

    async def _slow(device: str) -> bool:
        entered.set()
        await paused.wait()
        return await space.remove_device(device)

    monkeypatch.setattr(admin, "ADMIN_TIMEOUT", timedelta(milliseconds=200))
    async with _admin(tmp_path, remove_device=_slow) as (listener, registry):
        registry.accept_naming("hub", _PHONE, now=_MOMENT)
        registry.assign(_PHONE, DeviceRole.COMMANDS)
        asking = asyncio.create_task(_act(listener, {"act": "revoke", "identity": _PHONE}))
        await entered.wait()
        with contextlib.suppress(Exception):
            await asking
        withheld_after_the_deadline = registry.is_withheld(_PHONE)
        paused.set()
        for _ in range(100):
            if not registry.is_withheld(_PHONE):
                break
            await asyncio.sleep(0)
        known = registry.is_known(_PHONE)
        roles = registry.roles_of(_PHONE)

    assert withheld_after_the_deadline
    assert not known
    assert roles == frozenset()
    assert await space.my_devices() == ()
