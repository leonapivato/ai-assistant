"""The server half: one connection, driven against an ``AssistantEngine``.

The *listener* is the hub's (:mod:`ai_assistant.service.transport`) — where to
bind, when to start accepting, how many connections to hold — because those are
deployment facts and ADR-0083 §8 owns them. What lives here is the protocol
itself, which is the same on both sides of the socket and depends on ``core``
alone: the handshake, the frame loop, the dispatch onto whatever methods the
promoted surface declares (``wire.surface.METHODS``, read off the Protocol rather
than counted here), and the mapping from a declared failure to an error frame.

**Two classes of failure, and the boundary is the envelope** (ADR-0084 §3):

* **If no envelope decodes, the connection is closed without a response.** There
  is no correlation id to quote and "**no agreed encoding to reply in** — a peer
  that has already violated the framing is not one to write more framed bytes at".
* **A frame that decodes gets a typed error** — the handshake's own refusals, and
  the ordinary correlated failures of a call.

**The one exception is a second request arriving while one is outstanding**, which
closes. A correlated error would carry the *second* request's id, "which the
mismatch rule separately obliges the client to reject — so the refusal could never
be consumed. A rule whose own response violates the adjacent rule is not a rule."

**One request may now be answered by many frames** (ADR-0173 §1): a streaming method
writes zero or more chunk frames and then exactly one terminal frame, every one of
them carrying the request's own correlation id. The connection stays serial — there
is still one *request* — and the serial rule is enforced *while the stream runs*
rather than after it, because a hub that finished the stream and closed afterwards
would satisfy the letter of §1 and none of its point (:func:`_dispatch_stream`).
"""

from __future__ import annotations

import asyncio
import contextlib
import socket
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Protocol

import structlog

from ai_assistant.core.channel_validation import validate_combination
from ai_assistant.core.device_context import serving_device
from ai_assistant.core.errors import AssistantError, DeviceRefusal, DeviceRefusedError
from ai_assistant.core.streams import closing_stream
from ai_assistant.core.types import (
    HUB_DEVICE_ID,
    HUB_REQUESTING_DEVICE,
    ChatStreamChunk,
    RequestingDevice,
)
from ai_assistant.wire import envelope as env
from ai_assistant.wire.codec import ENVELOPE_RESERVE_BYTES
from ai_assistant.wire.envelope import CHANGE_STREAM_DEAD_PEER, CHANGE_STREAM_HEARTBEAT
from ai_assistant.wire.errors import (
    ConnectionClosedError,
    CredentialNotSupportedError,
    CredentialRejectedError,
    CredentialRequiredError,
    DeviceExpelledError,
    ProtocolError,
    UndecodableFrameError,
    error_payload,
)
from ai_assistant.wire.framing import read_frame, write_frame
from ai_assistant.wire.routes import check_request
from ai_assistant.wire.surface import (
    METHODS,
    STREAMING_METHODS,
    argument_adapter,
    audio_bearing,
    call_shape,
    chunk_type,
    parameters,
    required,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from datetime import timedelta

    from ai_assistant.core.protocols import AssistantEngine
    from ai_assistant.core.types import DeviceRole

_log = structlog.get_logger(__name__)

#: How many turns of the event loop the overlap watcher is given to observe a frame
#: that is already buffered (:func:`_settle`). **One is enough today** — measured:
#: with zero the refusal is missed, with one it fires — and three is headroom for a
#: watcher path that grows a suspension point, which is free because the loop stops
#: the moment the watcher settles. Zero is the case the tests pin, so a change that
#: removed the yielding would fail rather than become intermittent.
_SETTLE_TURNS: Final[int] = 3

#: What ADR-0084 §3's serial rule says when a peer breaks it. A constant because
#: three call sites now raise it — an ordinary dispatch, a streamed one that has
#: finished, and a streamed one caught mid-flight — and a rule stated three ways
#: reads as three rules.
_OVERLAPPED: Final[str] = (
    "a peer wrote a second frame while a request was outstanding; this connection is "
    "serial, and a correlated error would carry an id the client must itself reject, "
    "so the connection is closed instead — with no reply to either, since a peer that "
    "has broken the rule is not one to write more framed bytes at"
)


@dataclass(frozen=True, slots=True)
class ConnectionLimits:
    """What a served connection is held to (ADR-0084 §3).

    Grouped rather than passed one by one because they travel together everywhere:
    the listener reads all three from ``Settings``, and every function below needs
    the frame ceiling and the deadline in the same breath. It also keeps
    :attr:`payload_limit` derived in one place, so no caller can subtract the
    envelope reserve differently.

    Attributes:
        max_frame_bytes: The hub's effective frame ceiling — what the length prefix
            counts, envelope and payload together.
        read_timeout: How long a peer may stall, mid-frame or between frames.
        build: This build's identifier, published in the connect reply.
    """

    max_frame_bytes: int
    read_timeout: timedelta
    build: str

    @property
    def payload_limit(self) -> int:
        """The contract limit: the frame ceiling less ADR-0085 §8b's reserve."""
        return self.max_frame_bytes - ENVELOPE_RESERVE_BYTES


@dataclass(frozen=True, slots=True)
class AdmissionRefusal:
    """Why a device is not admitted, in the two things the refusal has to carry.

    Attributes:
        code: One of ADR-0124 §7's lowercase tokens.
        message: What an owner reads. It never includes the credential or the
            verifier (§7), and the three reasons are distinguished in it exactly as
            they are in the code.
    """

    code: str
    message: str


class Admission(Protocol):
    """The remote listener's half of ADR-0124's two-fact rule, per connection.

    **Both methods are synchronous, and that is the mechanism rather than a
    style.** ADR-0124 §8 requires the liveness check and the write it authorises to
    be "one step with respect to a revocation: an implementation in which a
    revocation may take effect between the two does not satisfy this clause" — and
    the clause's own commentary is explicit that placing a read *near* a write is
    not enough, because "whether anything may [interleave] is a property of where
    the awaits fall — not of how few lines apart the read and the write are
    written". A synchronous check followed by a synchronous ``write`` has no
    suspension point between them, on a system that "composes on one event loop",
    so no revocation can land in the gap because there is no gap.

    That is §8's **compare-and-claim on a generation the revocation bumps**, of the
    three mechanisms it names; ADR-0083 §6 leaves the choice to this lane with the
    store in hand, and this one is the one that costs no lock across I/O.

    **``wire`` declares the seam and the hub implements it**, because the enrolment
    record is deployment state (ADR-0083 §8) and ``wire`` depends on ``core``
    alone. It is a local ``Protocol``, not ``core/protocols.py`` surface: ADR-0124
    §10 decides none, and a listener's own collaborator is not a contract between
    subsystems (the precedent is :mod:`ai_assistant.service.scheduler`'s).
    """

    def admit(self, credential: str) -> AdmissionRefusal | None:
        """Decide ADR-0124 §7's two facts and claim the enrolment they name.

        Args:
            credential: A well-formed credential, already checked against the
                scheme by :func:`~ai_assistant.wire.envelope.read_remote_connect`.

        Returns:
            ``None`` to admit, or why not.
        """

    def is_live(self) -> bool:
        """Whether the enrolment this connection was admitted under is still live.

        Returns:
            Whether a frame may still be written to this device.
        """

    def device(self) -> str:
        """The identity ADR-0124 §4 established for this connection at admission.

        **Never read from a payload**, which ADR-0124 §4 forbids in terms — the hub
        "may not take that identity from anything the peer asserts" — and which is
        why ADR-0131 §4 gives ``next_notification`` no device argument and forbids
        a lane adding one. It is held per connection by the listener, and this is
        how the delivery rules that *are* per-device reach it.

        Returns:
            The overlay identity, stable for this connection's life.
        """

    def record_refusal(self, code: str) -> None:
        """Record a refusal this connection took, against the device it named.

        **Every refusal on the remote listener is recorded with its device, and the
        ones decided before :meth:`admit` are why this method exists.** ADR-0124 §6
        makes a hub-side record of each use one of the three replacements standing in
        for ADR-0004 §7's gate — "every use of the credential is recorded at the hub,
        each admission and each refusal with the device it named" — and §7 requires
        the reasons distinguished "in the error it returns **and in what the hub
        logs**". A credential that is absent, empty, of the wrong type or malformed is
        refused by the frame reader, before any verifier is consulted; without this
        the hub would answer that peer and record nothing about who it was.

        Args:
            code: The lowercase refusal token the peer is being sent. Never the
                credential and never the verifier (§7).
        """


#: The ``AssistantEngine`` method a delivery connection exists to carry
#: (ADR-0131 §1). Named here rather than derived because §2's two closes are rules
#: about *this* method and no other, and a predicate over the whole method set
#: would be a rule with no subject.
DELIVERY_METHOD: Final[str] = "next_notification"


class DeliveryRegistry(Protocol):
    """The hub's per-device delivery slot and its global capacity (ADR-0131 §3).

    **One registry per hub, constructed once and shared by every listener**, which
    is ADR-0131 §3's clause and the mistake it exists to forbid: "Give each its own
    registry and eight loopback polls and eight remote polls each pass a local
    ``hub_max_delivery_connections`` of 8, yielding sixteen delivery connections."
    That is ADR-0124 §7's warning — "a second listener is the natural place to
    double a budget by accident" — arriving one layer up, and the instrument is the
    one the tree already uses for the ceilings this sits beside,
    :class:`ai_assistant.service.transport.ConnectionBudget`.

    **``wire`` declares the seam and the hub implements it**, exactly as
    :class:`Admission` is: the registry is deployment state (ADR-0083 §8) and
    ``wire`` depends on ``core`` alone. It is a local ``Protocol``, not
    ``core/protocols.py`` surface — a listener's own collaborator is not a
    contract between subsystems.

    **Both methods are synchronous, and that is the mechanism rather than a
    style.** ADR-0131 §5 requires the global capacity check and its claim to
    happen "in the **same step** as §2's per-device check and claim, over both
    parts of the connection registry at once", because a bound checked separately
    is a bound that can be passed twice: with seven of eight slots held, two
    devices polling concurrently can each pass the capacity check and each claim
    its own per-device slot, leaving nine. A synchronous check-and-claim has no
    suspension point inside it, on a system that composes on one event loop, so
    there is no gap for a second claimant to land in.
    """

    def claim(self, device: str | None) -> bool:
        """Take this device's delivery slot and one unit of global capacity.

        Both or neither: "A poll dispatches only if it obtains both; one that
        obtains neither or only one claims nothing and its connection closes under
        §2" (ADR-0131 §5).

        Args:
            device: ADR-0124 §4's identity for this connection, or ``None`` on the
                loopback listener. ``None`` is an identity rather than a missing
                one: ADR-0131 §4 rules that "all loopback connections count as a
                single local device", which is not an approximation but the fact —
                ADR-0084 §1's ``0600`` bit means every loopback peer is the owner
                on the owner's own machine.

        Returns:
            Whether both claims were obtained.
        """

    def release(self, device: str | None) -> None:
        """Give back this connection's slot and its capacity unit, in one step.

        ADR-0131 §2a: "Neither is released without the other, and a closed
        connection holds neither." Stating the release over *any* cause of a close
        rather than over the detected-close path alone is what keeps a third way of
        closing from needing a fourth clause — so this is called from one place,
        the connection's own teardown.

        Args:
            device: The identity the claim was taken under.
        """


class DeviceRoster(Protocol):
    """The seam between the wire server and the device roster (ADR-0298 §10:7).

    **``wire`` declares the seam and the hub implements it**, as :class:`Admission`
    is: the roster is deployment state kept beside the enrolments (ADR-0298 §4:1),
    and ``wire`` depends on ``core`` alone. It is a local ``Protocol``, not
    ``core/protocols.py`` surface — §10:7 says so in terms.

    **Both methods are synchronous, for :class:`Admission`'s reason.** The decision
    of the requesting device, the check the wire server makes against its roles and
    the dispatch they authorise then have no suspension point between them, on a
    system that composes on one event loop, so no revocation lands between a role
    read and the request it allowed.

    **Passing one is the cutover** (ADR-0298 §9:3): it is what makes the wire server
    set a requesting device other than ``hub``. The hub passes its roster
    (:class:`ai_assistant.service.roster.HubRoster`) on both listeners. Without one
    the requesting device of every request is the hub's own machine (§9:2), so the
    checks run and refuse nothing — which is what a caller serving a fake engine,
    with no roster of its own, still gets.
    """

    def requesting_device(self, *, connecting: str, acting_for: str | None) -> RequestingDevice:
        """Decide a request's requesting device (ADR-0298 §2:1).

        The device ``acting_for`` names where the request carries the member and the
        hub accepts the name, registering a machine the gateway names for the first
        time (§4:2); otherwise the connecting device. Either way with the roles the
        roster records for it now (§2:3). The wire server has already refused a
        naming of ``hub`` (§3:3) before it asks.

        Args:
            connecting: The connecting device: the overlay identity
                :meth:`Admission.device` gives on the remote listener, and
                :data:`~ai_assistant.core.types.HUB_DEVICE_ID` on the local socket.
            acting_for: The frame's ``acting_for``, already held to §1:3, or
                ``None``.

        Returns:
            The requesting device.

        Raises:
            DeviceRefusedError: With :attr:`~ai_assistant.core.errors.DeviceRefusal.
                NOT_ACCEPTED` where the hub does not accept the name under that
                gateway (§6:2). A registration made in deciding it stands (§6:1).
            AssistantError: Any other declared failure of the decision — the
                roster failing to record a first naming — answered as an error frame
                before dispatch, the connection left open.
        """

    def knows(self, device_id: str) -> bool:
        """Whether the hub knows an id as a device (ADR-0298 §4:12).

        Args:
            device_id: An id a request names.

        Returns:
            Whether it is ``hub``, an enrolled hub device whose enrolment is live, or
            a browser device with a live registration.
        """


@dataclass(frozen=True, slots=True)
class _Session:
    """What a served connection needs to decide each request's device (ADR-0298 §2).

    Attributes:
        connecting: The connecting device: the admitted overlay identity on the
            remote listener, ``hub`` on the local socket (§2:1).
        roster: The roster seam, or ``None`` before the cutover (§9:2).
    """

    connecting: str
    roster: DeviceRoster | None


def _requesting_device(session: _Session, acting_for: str | None) -> RequestingDevice:
    """Decide one request's requesting device, and set the device it came through.

    ADR-0298 §2:1 decides the device; ADR-0378 §10 has the wire server alone set the
    **connecting device** on it, from the connection the request arrived on and never
    from a value the request carries (ADR-0298 §2:4). So whatever the roster
    answers, the value the engine is served carries this connection's device.

    Raises:
        DeviceRefusedError: If the request names ``hub`` (§3:3), or the roster does
            not accept the name it carries (§6:2).
    """
    if session.roster is None:
        return HUB_REQUESTING_DEVICE
    if acting_for == HUB_DEVICE_ID:
        # The roster logs every other naming it refuses under this event (ADR-0378
        # §3:5); this one is refused here, before the roster is asked.
        _log.warning(
            "device_naming_refused",
            connecting=session.connecting,
            device=acting_for,
            reason="reserved",
        )
        msg = "no gateway may name the hub's own machine; it reaches the hub on its own socket"
        raise DeviceRefusedError(msg, reason=DeviceRefusal.NOT_ACCEPTED)
    decided = session.roster.requesting_device(connecting=session.connecting, acting_for=acting_for)
    return RequestingDevice(
        device_id=decided.device_id,
        roles=decided.roles,
        connecting_device_id=session.connecting,
    )


def _admitted(
    session: _Session, method: str, frame: env.Envelope, arguments: dict[str, Any]
) -> RequestingDevice:
    """Decide a request's device and check its roster-only rows, before dispatch.

    ADR-0298 §5:6's half of the route table the wire server owns, run after the
    arguments are validated — a row can depend on the input's target (§5:2) — and
    before the engine is called, so a refusal has changed nothing (§6:1).

    Returns:
        The requesting device, for the dispatch to run as.

    Raises:
        DeviceRefusedError: If the request is refused under ADR-0298.
    """
    device = _requesting_device(session, frame.acting_for)
    roster = session.roster
    check_request(
        method,
        arguments,
        device=device,
        acting_for=frame.acting_for,
        knows=(lambda _: True) if roster is None else roster.knows,
    )
    return device


async def serve_connection(  # noqa: PLR0913 — the engine, the two stream halves, and one keyword per policy the listener supplies
    engine: AssistantEngine,
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    *,
    limits: ConnectionLimits,
    on_handshake: Callable[[], None] | None = None,
    admission: Admission | None = None,
    delivery: DeliveryRegistry | None = None,
    roster: DeviceRoster | None = None,
) -> None:
    """Drive one accepted connection to its end.

    Returns normally on every ordinary ending — a client that hung up, a peer that
    broke the protocol, a deadline that expired — because none of those is the
    *hub's* failure and a resident process must not treat a misbehaving spoke as a
    fault of its own (ADR-0084 §3's "the reason is robustness, not secrecy").

    **``admission`` is what makes this the same protocol on two listeners.**
    ADR-0124 §9 rests on that being literally true — "what differs between the two
    listeners is which connect frames are admitted, which is policy reported in the
    ratified error frame rather than a change to what a frame is" — so the frame
    loop, the dispatch and the error mapping below are one code path and only the
    connect frame's credential rule forks.

    Args:
        engine: The in-process engine this hub owns.
        reader: The connection's reader.
        writer: The connection's writer.
        limits: The frame ceiling, the deadline and the build identifier.
        on_handshake: Called once the handshake completes, so a listener can move
            this connection off its *pending* ceiling and onto its total. The
            listener owns both figures (ADR-0084 §3, ADR-0124 §7's shared budget)
            and the handshake happens here, so one of the two has to tell the other.
        admission: The remote listener's two-fact rule, or ``None`` on the loopback
            listener, where ADR-0084 §2's opposite rule stands unchanged.
        delivery: The hub's one delivery registry (ADR-0131 §3), or ``None`` where
            a caller serves no delivery — which makes every ``next_notification``
            close the connection under §2 rather than silently claiming nothing.
        roster: The device roster (ADR-0298 §10:7), which the hub passes on both
            listeners (§9:3), or ``None``, when every request's requesting device is
            the hub's own machine (§9:2).
    """
    claimed: list[str | None] = []
    try:
        if not await _handshake(reader, writer, limits=limits, admission=admission):
            return
        if on_handshake is not None:
            on_handshake()
        await _serve_requests(
            engine,
            reader,
            writer,
            limits=limits,
            admission=admission,
            delivery=delivery,
            claimed=claimed,
            roster=roster,
        )
    except DeviceExpelledError as exc:
        # Its own clause, above the protocol faults, because it is not one: the
        # owner revoked the device and §8's finality is being honoured. Logged at
        # info with its own event so an operator reading two logs can tell an
        # expulsion from a spoke that misbehaved.
        _log.info("hub_connection_expelled", reason=str(exc))
    except (ConnectionClosedError, UndecodableFrameError, ProtocolError) as exc:
        _log.info("hub_connection_closed", reason=str(exc), error_class=type(exc).__name__)
    except asyncio.CancelledError:
        raise
    except Exception:
        # One connection's fault must never be the resident process's. The engine
        # declares its failures and they are answered above as error frames; what
        # reaches here is an undeclared one — including the ``RuntimeError`` a
        # shutting-down engine raises, which a client is not meant to observe
        # (ADR-0085 §1) and which ADR-0084 §1 answers by having already unlinked
        # the socket.
        _log.exception("hub_connection_failed")
    finally:
        # **Released here and nowhere else**, which is ADR-0131 §2a's clause taken
        # literally: the claims track the *connection* and not the poll, and the
        # release is stated "over any other cause" of a close so that a third way
        # of closing does not need a fourth clause. A release keyed on the poll
        # completing would let eight devices each take a zero-budget poll, keep the
        # now-idle socket, and fill `hub_max_connections` while holding no delivery
        # slot the sub-bound could see.
        if delivery is not None:
            for device in claimed:
                delivery.release(device)
        await _hang_up(writer)


async def _handshake(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    *,
    limits: ConnectionLimits,
    admission: Admission | None,
) -> bool:
    """Run ADR-0084 §2's one-frame-each connect exchange, under §7's rule for it.

    **The credential rule is decided before the version is**, on both listeners,
    and that order is the one already in the tree rather than a new choice: a
    non-empty credential on loopback is refused before the version is looked at,
    and the remote listener keeps the shape. It is also the stronger posture — the
    hub says nothing about itself to a peer it has not admitted.

    Args:
        reader: The connection's reader.
        writer: The connection's writer.
        limits: The frame ceiling, the deadline and the build identifier.
        admission: ADR-0124 §7's two-fact rule, or ``None`` on loopback.

    Returns:
        Whether the connection may go on to carry requests.

    Raises:
        UndecodableFrameError: If the connect frame does not decode, which closes.
        DeviceExpelledError: If a revocation took effect before the reply was
            written, which closes without one (ADR-0124 §8).
    """
    body = await read_frame(
        reader,
        max_frame_bytes=limits.max_frame_bytes,
        timeout=limits.read_timeout,
        idle_timeout=limits.read_timeout,
    )
    frame = env.decode_envelope(body)
    if frame.kind is not env.FrameKind.CONNECT:
        msg = f"a connection opened with a {frame.kind.value} frame rather than a connect"
        raise UndecodableFrameError(msg)

    try:
        version, client = _read_connect(frame.payload, admission=admission)
    except (
        CredentialNotSupportedError,
        CredentialRequiredError,
        CredentialRejectedError,
        _AdmissionRefusedError,
    ) as exc:
        # §2's credential refusal: "a version mismatch and a non-empty credential
        # are members of an envelope that parsed, so they are reported properly and
        # only then does the connection close." ADR-0124 §7 gives its own refusals
        # "the decoded-frame treatment ADR-0084 §3 gives the handshake's own
        # refusals", which is the same sentence applied to four more codes.
        #
        # **Caught by their own types, never as a ``ProtocolError``.**
        # ``UndecodableFrameError`` is a ``ProtocolError`` too, and a broad clause
        # here quietly turned an oversized handshake — which must close with no
        # response — into a credential refusal. The narrow clause lets it propagate
        # to the close it is owed.
        code = _refusal_code(exc)
        if admission is not None:
            admission.record_refusal(code)
        await _refuse(writer, frame.id, code=code, message=str(exc), limits=limits)
        return False

    if version != env.PROTOCOL_VERSION:
        # Recorded like every other refusal on this listener (ADR-0124 §6). It is
        # reached *after* the credential verified, which is what makes it a use of
        # the credential and not merely a rejected frame — an operator otherwise
        # reads a connection that presented a good credential and then vanished.
        if admission is not None:
            admission.record_refusal(env.VERSION_MISMATCH)
        await _refuse(
            writer,
            frame.id,
            code=env.VERSION_MISMATCH,
            message=(
                f"this hub speaks protocol version {env.PROTOCOL_VERSION} and the client "
                f"speaks version {version}; the two halves are installed and upgraded "
                f"together, so finish the upgrade and restart both"
            ),
            limits=limits,
        )
        return False

    reply = env.encode_envelope(
        env.Envelope(
            kind=env.FrameKind.CONNECT_ACK,
            id=frame.id,
            payload=env.connect_ack_payload(
                build=limits.build, max_frame_bytes=limits.max_frame_bytes
            ),
        )
    )
    _check_live(admission)
    await write_frame(writer, reply, max_frame_bytes=limits.max_frame_bytes)
    _log.debug("hub_client_connected", client=client, protocol_version=version)
    return True


class _AdmissionRefusedError(Exception):
    """One device's admission refused, carrying ADR-0124 §7's code and message.

    Private and never seen outside this module: it exists so that the four ways a
    connect frame can be refused on the remote listener reach one ``except`` clause
    and one reply path, rather than forking the handshake into two shapes.
    """

    def __init__(self, refusal: AdmissionRefusal) -> None:
        """Wrap a refusal the hub already decided.

        Args:
            refusal: The code and the message it carries.
        """
        super().__init__(refusal.message)
        self.refusal = refusal


#: Which lowercase token each frame-level credential fault is reported under
#: (ADR-0124 §7). A malformed or non-string credential shares
#: ``credential_rejected`` with one that simply did not verify, deliberately: §7
#: refuses it "as a credential that did not verify", so a peer learns nothing from
#: the shape of its own mistake.
_CREDENTIAL_CODES: Final[dict[type[Exception], str]] = {
    CredentialNotSupportedError: env.CREDENTIAL_NOT_SUPPORTED,
    CredentialRequiredError: env.CREDENTIAL_REQUIRED,
    CredentialRejectedError: env.CREDENTIAL_REJECTED,
}


def _refusal_code(exc: Exception) -> str:
    """The error code one refused handshake is reported under."""
    if isinstance(exc, _AdmissionRefusedError):
        return exc.refusal.code
    return _CREDENTIAL_CODES[type(exc)]


def _read_connect(payload: object, *, admission: Admission | None) -> tuple[int, str]:
    """Apply whichever listener's credential rule governs this connection.

    The one fork ADR-0124 §9 permits, and it is a fork in *policy* rather than in
    the frame: both branches read the same members from the same payload, and the
    two listeners "hold opposite rules, and a hub running both applies each rule to
    its own listener" (§7).

    Args:
        payload: The connect frame's payload, as decoded.
        admission: The remote rule, or ``None`` for loopback's.

    Returns:
        The version the client claims, and its identifier.

    Raises:
        CredentialNotSupportedError: On loopback, if a credential was carried.
        CredentialRequiredError: On the remote listener, if none was.
        CredentialRejectedError: On the remote listener, if it was not a
            well-formed value of the scheme.
        _AdmissionRefusedError: If the two facts do not both hold.
    """
    if admission is None:
        return env.read_connect(payload)
    version, client, credential = env.read_remote_connect(payload)
    refusal = admission.admit(credential)
    if refusal is not None:
        raise _AdmissionRefusedError(refusal)
    return version, client


def _check_live(admission: Admission | None) -> None:
    """Refuse to write a frame to a device whose enrolment is no longer live.

    **Every call site puts this immediately before a write, with no ``await``
    between the two**, which is ADR-0124 §8's indivisibility discharged by ordering
    rather than by a lock across I/O: "an implementation that reads the record,
    awaits, and then writes has satisfied the letter of 'check immediately before'
    and none of the rule."

    It is called even where a claim a moment earlier already established liveness —
    at the connect reply — because the property being kept is a property of the
    *ordering*, and a check that is only correct while nobody inserts a suspension
    point above it is one an edit can silently remove. Here the cost is a dictionary
    lookup and the guarantee is local to the two lines.

    Args:
        admission: The connection's admission, or ``None`` on loopback, where no
            enrolment governs and there is nothing to revoke.

    Raises:
        DeviceExpelledError: If a revocation has taken effect.
    """
    if admission is not None and not admission.is_live():
        msg = (
            "this device's enrolment was revoked, so the frame that would have gone to it "
            "is abandoned and the connection is closed rather than served"
        )
        raise DeviceExpelledError(msg)


#: The six operations ADR-0151 §13 keeps off every transport but ADR-0084 §1's
#: loopback socket, until a ratified decision rules the credential's hop from an
#: enrolled device to the hub (ADR-0124 §3's accepted-disclosure list does not
#: include a Tier 0 credential, and every disclosure argument this surface rests on
#: is the ``0600`` socket's). ``connect_keyless_account`` is the sixth, by ADR-0325
#: §5:5: it carries no credential, and is held here anyway so the six connection
#: operations sit on one transport rule.
#:
#: **Enumerated rather than derived**, which is the one place this module departs
#: from ``wire/surface.py``'s reflection and does so deliberately: what makes a
#: method a *connection* operation is ADR-0151 §1's decision, not a property of its
#: signature, so there is nothing on the Protocol to read it off. A sixth operation
#: added by a later ADR belongs here the same day, and the test below pins the set
#: against ``METHODS`` so a rename cannot leave a stale name silently permitting one.
CONNECTION_METHODS: Final[frozenset[str]] = frozenset(
    {
        "connect_account",
        "reprovision_account",
        "connect_keyless_account",
        "disconnect_account",
        "connected_accounts",
        "recent_connection_acts",
    }
)


async def _serve_requests(  # noqa: PLR0913 — the engine, the two stream halves, and one keyword per policy the connection carries
    engine: AssistantEngine,
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    *,
    limits: ConnectionLimits,
    admission: Admission | None,
    delivery: DeliveryRegistry | None = None,
    claimed: list[str | None] | None = None,
    roster: DeviceRoster | None = None,
) -> None:
    """Read requests one at a time, and refuse a second one that overlaps.

    **The overlap check is why the next frame is read concurrently rather than
    after the reply.** Serving sequentially would *queue* a second request, which
    ADR-0084 §3 forbids in as many words — "not queued, not run concurrently" — and
    a server that queued would look conforming while giving a buggy client a
    concurrency the engine does not offer.

    The watcher runs with **no idle deadline**, because the hub is not idle while a
    request is in flight: a request may legitimately take longer than
    ``hub_read_timeout``, and closing a working connection because the reply was
    slow would be the deadline defeating the purpose it was added for. The idle
    deadline applies where the hub genuinely is idle — waiting for the *first*
    frame of the next request.

    **ADR-0124 §8's linearization is the pair of checks below**, and where each one
    sits is the decision rather than the code. The first is at **dispatch**, which
    §8 defends against the tempting alternative: fixing it at admission "would
    demand that the whole handshake be atomic against a revocation, which is a much
    larger obligation on an implementation and buys nothing: a device that completes
    a handshake and is then refused every request has learned only that it
    connected." The second is at the **write**, because "a request dispatched a
    moment before a revocation may be awaiting a model provider for seconds; if the
    rule stopped at dispatch, the hub would finish that work and write the answer to
    a device the owner has expelled."

    Both are also on the loopback listener's path and both are no-ops there
    (``admission is None``), which is what keeps this one code path rather than two.

    **ADR-0131 §2 adds a second connection-level rule and it is enforced in both
    directions**, which is the clause a draft of that ADR stated only about the
    client. A poll on a connection that has carried anything else closes, and
    anything else on a delivery connection closes — because the serial server
    accepts *sequential* frames happily, so a socket that completed another request
    and then polled would claim a delivery slot out of the capacity §5 reserves for
    isolated pollers, with §2's "carrying no other request for its lifetime"
    contradicted and nothing to contradict it. Both are closes rather than typed
    errors for the reason ADR-0084 §3 gives: a decoded frame gets a typed error
    "provided it is not itself a violation of the connection's own rules", and this
    is such a violation. ADR-0131 §9 records the partial supersession that costs.
    """
    is_delivery = False
    carried_other = False
    session = _Session(
        connecting=HUB_DEVICE_ID if admission is None else admission.device(), roster=roster
    )
    while True:
        try:
            frame = await _read_request(reader, limits=limits, idle=limits.read_timeout)
        except ConnectionClosedError:
            return

        _check_live(admission)
        polling = frame.method == DELIVERY_METHOD
        _refuse_a_misplaced_frame(
            frame,
            polling=polling,
            carried_other=carried_other,
            is_delivery=is_delivery,
            admission=admission,
        )
        if polling and not is_delivery:
            _claim_delivery(delivery, admission, claimed)
            is_delivery = True

        watcher = asyncio.ensure_future(_read_request(reader, limits=limits, idle=None))
        if frame.method in STREAMING_METHODS:
            # A streamed exchange writes its own frames, terminal one included, so
            # it does not come back with a reply to write here (ADR-0173 §1).
            try:
                await _dispatch_stream(
                    engine,
                    frame,
                    writer,
                    watcher,
                    limits=limits,
                    admission=admission,
                    session=session,
                )
            finally:
                overlapped = await _settle(watcher)
            if overlapped:
                raise ProtocolError(_OVERLAPPED)
            carried_other = True
            continue
        if polling:
            reply = await _dispatch_poll(
                engine, frame, watcher, limit=limits.payload_limit, session=session
            )
            if reply is None:
                return
        else:
            try:
                reply = await _dispatch(engine, frame, limit=limits.payload_limit, session=session)
            finally:
                overlapped = await _settle(watcher)
            if overlapped:
                raise ProtocolError(_OVERLAPPED)
            carried_other = True
        body = env.encode_envelope(reply)
        _check_live(admission)
        await write_frame(writer, body, max_frame_bytes=limits.max_frame_bytes)


def _refuse_a_misplaced_frame(
    frame: env.Envelope,
    *,
    polling: bool,
    carried_other: bool,
    is_delivery: bool,
    admission: Admission | None,
) -> None:
    """Close on a frame this connection's own rules do not admit.

    The three connection-level refusals, gathered so :func:`_serve_requests` reads
    as the frame loop it is. Each is a **close** rather than a typed error, for the
    reason ADR-0084 §3 gives: a decoded frame gets a typed error "provided it is not
    itself a violation of the connection's own rules", and each of these is one.

    Raises:
        ProtocolError: If a poll arrives on a connection that has carried anything
            else, if anything else arrives on a delivery connection (ADR-0131 §2),
            or if a connection operation arrives on the remote listener (ADR-0151
            §13).
    """
    if polling and carried_other:
        msg = (
            "a next_notification arrived on a connection that has already carried "
            "another request; ADR-0131 §2 gives a delivery connection to that alone, "
            "because a poll outstanding for a minute makes the owner's next request a "
            "violation of the serial rule — so this claims nothing and closes"
        )
        raise ProtocolError(msg)
    if is_delivery and not polling:
        msg = (
            f"a {frame.method!r} arrived on a delivery connection; ADR-0131 §2 gives "
            f"that connection to next_notification for its lifetime, and a client "
            f"wanting an ordinary session while polling opens a second connection"
        )
        raise ProtocolError(msg)
    if admission is not None and frame.method in CONNECTION_METHODS:
        # **ADR-0151 §13, held on the hub's side.** A client that simply lacks the
        # method is not a check — ``wire/client.py`` puts these five on the loopback
        # client for that reason, and this is the half that binds a peer which does
        # not use it. ``admission`` is exactly the discriminator: it is the remote
        # listener's two-fact rule and is ``None`` on the loopback listener
        # (:func:`serve_connection`).
        #
        # **Closed rather than answered with an error frame**, for
        # :func:`_dispatch`'s own reason: ADR-0085 §10a fixes the wire's error
        # vocabulary as "exactly the ``AssistantError`` subtree", so there is no
        # ratified code for "not on this transport" and inventing one would be this
        # lane authoring contract surface it may not author. It is the same answer a
        # peer gets for a method this build does not declare, which is what a method
        # not carried on this listener *is*.
        msg = (
            f"a {frame.method!r} arrived on the remote listener; ADR-0151 §13 keeps "
            f"the connection operations on ADR-0084 §1's loopback socket until a "
            f"ratified decision rules the credential's hop from an enrolled device, "
            f"so this connection carries no such method and closes"
        )
        raise ProtocolError(msg)


def _claim_delivery(
    delivery: DeliveryRegistry | None,
    admission: Admission | None,
    claimed: list[str | None] | None,
) -> None:
    """Take this connection's device slot and capacity unit, or close (§2, §5).

    **The check and the claim are one step, taken before the request is
    dispatched** (ADR-0131 §2). "Already has one outstanding" is a read, so a claim
    that depended on it without being the same step would let two delivery
    connections opened at once both observe no outstanding slot before either
    recorded one: both dispatch, the device holds two, neither is the second, and
    §2's rule fails without any implementation disobeying a word of it. Taking the
    claim *before* dispatch is also what makes "exactly one wins" decidable — after
    dispatch the losing poll would already be running and the rule would have to
    unwind it.

    **The offender closes and the incumbent does not**, which is the direction that
    cannot be used as a weapon: newest-poll-wins would let any process that can
    reach the listener evict the owner's real notifier by polling, and the eviction
    would look to the notifier exactly like an ordinary transport failure. Closing
    the second connection costs its caller nothing it can complain about — the
    client is stateless (ADR-0084 §7), so reconnecting is free, and the entry it was
    after is still in the outbox.

    Raises:
        ProtocolError: If no registry is wired, or either claim is unavailable.
    """
    if delivery is None or claimed is None:
        msg = (
            "a next_notification arrived on a listener that serves no delivery registry, "
            "so no slot could be claimed for it and ADR-0131 §2's one-connection rule "
            "could not be enforced; the connection is closed rather than served"
        )
        raise ProtocolError(msg)
    device = None if admission is None else admission.device()
    if not delivery.claim(device):
        msg = (
            "this device already holds a delivery connection, or the hub is at "
            "hub_max_delivery_connections; ADR-0131 §2 closes the connection that asked "
            "second and leaves the one already polling untouched, so a poller cannot "
            "evict the owner's notifier"
        )
        raise ProtocolError(msg)
    claimed.append(device)


async def _dispatch_poll(
    engine: AssistantEngine,
    frame: env.Envelope,
    watcher: asyncio.Future[env.Envelope],
    *,
    limit: int,
    session: _Session,
) -> env.Envelope | None:
    """Run a long poll, watching for the connection going away underneath it.

    **The existing path does not detect the close, and that is the one place this
    seam genuinely reaches into the request loop** (ADR-0131 §2a).
    :func:`_serve_requests` reads the next frame concurrently with the dispatch —
    which is how it catches an overlapping request — but settles that watcher only
    *after* ``_dispatch`` returns. For every request the hub has ever served that
    ordering is correct and invisible, because the dispatch is short. A long poll is
    the first for which it is not: the watcher observes the peer's clean close
    within milliseconds and nothing acts on it until the poll's budget has run out,
    so the device's slot stays held by a poll nobody is listening to, and the
    reconnect §2 calls free is closed as a second poll — the claim and the rule
    contradicting each other on the most ordinary failure a mobile device has.

    **Cancelling the dispatch is what "the poll ends without an answer" means**, and
    ADR-0131 §2a already prices both outcomes: "A close detected before that step
    runs cancels the poll and takes no entry. A close detected after it leaves the
    lease standing, and the entry returns to the outbox when the lease expires." The
    engine's selection is one indivisible durable step, so a cancellation either
    lands before it commits or after — never inside it — and both are conforming.

    Returns:
        The reply to write, or ``None`` where the connection went away and this
        connection is over.

    Raises:
        ProtocolError: If the peer wrote a frame while the poll was outstanding.
    """
    dispatch = asyncio.ensure_future(_dispatch(engine, frame, limit=limit, session=session))
    try:
        return await _await_poll(dispatch, watcher)
    finally:
        # **Every exit, including a cancellation from outside.** ``asyncio.wait``
        # cancels nothing it waits on, so a ``serve_connection`` task cancelled here
        # — which is what shutdown does — unwound past both and left the dispatch
        # running: the slot was released and the socket closed while an orphaned
        # ``next_notification`` could still claim and lease for a connection that no
        # longer existed. ADR-0131 §2a ends a poll on *any* close and takes no entry.
        # The non-poll branch of `_serve_requests` has had this shape all along; this
        # is the same guarantee on the branch that owns a second task.
        #
        # Reaching here with either still pending means an abnormal unwind — the
        # ordinary paths below have already settled both — so whatever they raise on
        # the way out is dropped rather than allowed to mask the original.
        for task in (dispatch, watcher):
            if not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task


async def _await_poll(
    dispatch: asyncio.Future[env.Envelope],
    watcher: asyncio.Future[env.Envelope],
) -> env.Envelope | None:
    """Wait out one poll, returning its reply or ``None`` where the connection went.

    Args:
        dispatch: The engine call this poll is running.
        watcher: The read that notices the peer writing or hanging up.

    Returns:
        The reply to write, or ``None`` where the connection went away.

    Raises:
        ProtocolError: If the peer wrote a frame while the poll was outstanding.
    """
    await asyncio.wait({dispatch, watcher}, return_when=asyncio.FIRST_COMPLETED)
    if not dispatch.done():
        # The watcher settled first, so the peer either hung up or wrote a frame.
        # Either way this poll has no future, and the dispatch is cancelled before
        # the distinction is drawn so that the engine is not left running for a
        # connection that has already ended.
        dispatch.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await dispatch
        if await _settle(watcher):
            msg = (
                "a peer wrote a second frame while a next_notification was outstanding; a "
                "delivery connection carries that request alone (ADR-0131 §2), and the "
                "serial rule is unchanged besides — so the connection is closed with no "
                "reply to either"
            )
            raise ProtocolError(msg)
        _log.debug("hub_delivery_poll_abandoned")
        return None
    reply = dispatch.result()
    if await _settle(watcher):
        msg = (
            "a peer wrote a second frame while a next_notification was outstanding; a "
            "delivery connection carries that request alone (ADR-0131 §2), and the serial "
            "rule is unchanged besides — so the connection is closed with no reply to either"
        )
        raise ProtocolError(msg)
    return reply


async def _settle(watcher: asyncio.Future[env.Envelope]) -> bool:
    """Stop watching for an overlapping frame, and say whether one arrived.

    A watcher that is still running has seen nothing, and cancelling it can only
    discard bytes a conforming client could not have sent — it may write again only
    after the reply, and the reply has not been written yet.

    **The subject is a *frame*, not a well-formed request, and that distinction is
    the whole of this function.** A peer that writes anything at all before its
    reply has violated the serial rule, so a watcher that ends in an
    :class:`~ai_assistant.wire.errors.UndecodableFrameError` is reporting a
    violation just as surely as one that ends with an envelope — and treating that
    as "no overlap" would be worse than missing it, because the malformed bytes have
    already been consumed: the reply would be written to a peer that has already
    violated the framing, and ADR-0084 §3 is explicit that such a peer "is not one
    to write more framed bytes at".

    **The one ending that is not a violation is a clean close.** A client that hung
    up while its request was running is the ordinary case — a cancelled command —
    and closing on it says nothing new.

    **The loop of bare yields is what makes the observation deterministic**, and it
    is not a sleep in disguise. A client that pipelined two requests writes both
    before the first reply, so by the time the dispatch returns the second frame is
    already in the reader's buffer — but the watcher only *sees* it once the event
    loop has given it a turn, and a dispatched call that never suspends (a
    ``forget`` that misses, say) returns without the loop ever running. Without
    these turns the refusal would fire or not depending on whether the method
    happened to await, which is a property of the method rather than of the
    protocol.

    Returns:
        Whether anything arrived while a request was outstanding.
    """
    overlapped = await _peek(watcher)
    if not watcher.done():
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await watcher
    return overlapped


async def _peek(watcher: asyncio.Future[env.Envelope]) -> bool:
    """Say whether the peer has written anything, **without** stopping the watch.

    :func:`_settle`'s observation, extracted because a stream asks the same question
    repeatedly and must not answer it by cancelling: ADR-0173 §1 obliges the hub to
    notice an overlapping request *while the stream is running* and stop writing, so
    the watcher has to survive being consulted between chunks.

    The loop of bare yields and the clean-close exemption are :func:`_settle`'s own,
    and its docstring carries the reasoning for both.

    Returns:
        Whether a frame — decodable or not — arrived while a request was
        outstanding. A clean close is not one.
    """
    for _ in range(_SETTLE_TURNS):
        if watcher.done():
            break
        await asyncio.sleep(0)
    if not watcher.done():
        return False
    if watcher.cancelled():  # pragma: no cover — nothing else cancels this future
        return False
    return not isinstance(watcher.exception(), ConnectionClosedError)


async def _read_request(
    reader: asyncio.StreamReader, *, limits: ConnectionLimits, idle: timedelta | None
) -> env.Envelope:
    """Read one frame and require it to be a request."""
    body = await read_frame(
        reader,
        max_frame_bytes=limits.max_frame_bytes,
        timeout=limits.read_timeout,
        idle_timeout=idle,
    )
    frame = env.decode_envelope(body)
    if frame.kind is not env.FrameKind.REQUEST:
        msg = f"a served connection carried a {frame.kind.value} frame where a request belongs"
        raise UndecodableFrameError(msg)
    return frame


async def _dispatch(
    engine: AssistantEngine, frame: env.Envelope, *, limit: int, session: _Session
) -> env.Envelope:
    """Run one request against the engine and render its answer as a frame.

    **The call is shaped by the Protocol's own signature, not splatted as keywords**
    (:func:`~ai_assistant.wire.surface.call_shape`). A keyword splat is only correct
    for a surface whose parameters all accept a name, and ADR-0244 §11 put one on it
    that does not — ``cancel_read``'s token is positional-only. The splat raised
    ``TypeError``, which is not an ``AssistantError``, so it went straight past the
    handler below and the connection closed with no reply: an act both surfaces
    offered and neither could perform, for every token (#2243).

    Args:
        engine: The engine to call.
        frame: The request.
        limit: The contract limit an error payload must fit inside.
        session: The connection's device facts (ADR-0298 §2). The request runs as
            the requesting device decided from them, set for the call's duration
            (§2:2), and a refusal under ADR-0298 is answered as an error frame
            before the engine is called (§6:1).

    Returns:
        The result or error frame to write back.

    Raises:
        UndecodableFrameError: If the request names no known method, carries
            arguments the surface does not declare, or leaves out one it requires.
            **Closing rather than replying is deliberate**: ADR-0085 §10a fixes the
            wire's error vocabulary as
            "exactly the ``AssistantError`` subtree", so there is no ratified code
            for "no such method", and inventing one would be this lane authoring
            contract surface it may not author. The two halves ship together
            (ADR-0084 §3), so a request naming a method this build does not have is
            a bug rather than a version to tolerate.
    """
    method = frame.method
    if method is None or method not in METHODS:
        msg = f"a request names {method!r}, which this build's engine surface does not declare"
        raise UndecodableFrameError(msg)
    arguments = _decode_arguments(method, frame.payload)
    positional, keyword = call_shape(method, arguments)
    try:
        device = _admitted(session, method, frame, arguments)
        _require_every_argument(method, arguments)
        with serving_device(device):
            result = await getattr(engine, method)(*positional, **keyword)
    except AssistantError as exc:
        return env.Envelope(
            kind=env.FrameKind.ERROR,
            id=frame.id,
            payload=error_payload(exc, max_bytes=limit),
        )
    return env.Envelope(kind=env.FrameKind.RESULT, id=frame.id, payload=result)


def _require_every_argument(method: str, arguments: dict[str, Any]) -> None:
    """Close on a request that leaves out an argument its method declares no default for.

    ADR-0443 §6:3 and ADR-0420 §9:2: the viewers a person's command names are required,
    and the hub fills none in, so a request without them is refused as bad input. Where
    the Protocol declares no default there is nothing to fill: the call could only fail
    as Python binds it, a ``TypeError`` that closed the connection as an undeclared fault
    (``hub_connection_failed``) before anything was read or written. This closes it as the
    undecodable frame it is, at the same point, **after** the device is admitted, so a
    device refused a method is refused as it always was, and before the engine is called,
    so nothing is written. Only an ordinary dispatch checks it: a streamed one keeps the
    path it had.

    Raises:
        UndecodableFrameError: If an argument with no default is absent.
    """
    missing = sorted(required(method) - set(arguments))
    if missing:
        msg = f"a request to {method}() leaves out arguments it requires: {missing}"
        raise UndecodableFrameError(msg)


async def _dispatch_stream(  # noqa: PLR0913 — the engine, the request, the write half, the overlap watcher, and one keyword per policy the connection carries
    engine: AssistantEngine,
    frame: env.Envelope,
    writer: asyncio.StreamWriter,
    watcher: asyncio.Future[env.Envelope],
    *,
    limits: ConnectionLimits,
    admission: Admission | None,
    session: _Session,
) -> None:
    """Run one streaming request, writing its frames as the engine yields them.

    **Zero or more chunk frames, then exactly one terminal frame** — a result or an
    error — every one of them carrying the request's own correlation id (ADR-0173
    §1). The kind is the discriminator and the only one: a chunk names no method, as
    no non-request frame does, and the union the engine yields is resolved here by
    what it *is* rather than by inspecting a payload.

    **The overlap check runs between frames, and that is this function's whole
    reason for taking the watcher** (ADR-0173 §1). The hub "notices that violation
    while the stream is running and stops writing: it does not finish the stream and
    close afterwards". A stream is the second long-running dispatch this transport
    has, and ADR-0131 §2a already records what the blind spot costs on the first —
    with nothing reading the socket, nothing observes what arrives on it. So the
    watcher is consulted before every write, and a peer that wrote gets no further
    chunk frames and no correlated error.

    **ADR-0124 §8's write-side liveness check binds every frame, not just the
    last.** Its ground is that "a request dispatched a moment before a revocation
    may be awaiting a model provider for seconds; if the rule stopped at dispatch,
    the hub would finish that work and write the answer to a device the owner has
    expelled" — which reaches harder here, because a stream writes many times over
    exactly that span.

    **Closing the engine's iterator is this function's obligation** (ADR-0173 §5),
    as every streaming method's contract states it. Every early exit — an expelled device,
    an overlapping request, a peer that hung up mid-write — leaves the turn running
    to its own completion (ADR-0173 §9) but must not leave the iterator unfinished.

    Raises:
        ProtocolError: If the peer wrote a frame while the stream was outstanding,
            or if the device was expelled part-way through it.
        UndecodableFrameError: As :func:`_dispatch`, for a request whose arguments
            the surface does not declare.
    """
    method = frame.method
    if method is None:  # pragma: no cover — `_read_request` admits only requests
        msg = "a streamed dispatch reached a frame that names no method"
        raise UndecodableFrameError(msg)
    arguments = _decode_arguments(method, frame.payload)
    positional, keyword = call_shape(method, arguments)
    chunk = chunk_type(method)

    async def emit(kind: env.FrameKind, payload: Any) -> None:
        # **Before the write, not after it**, which is what makes ADR-0173 §1's
        # clause bite: "no further chunk frames written after the violating request
        # was readable". A check afterwards would be satisfied by a hub that
        # streamed to completion and closed, which is the behaviour §1 refuses.
        if await _peek(watcher):
            raise ProtocolError(_OVERLAPPED)
        _check_live(admission)
        await write_frame(
            writer,
            env.encode_envelope(env.Envelope(kind=kind, id=frame.id, payload=payload)),
            max_frame_bytes=limits.max_frame_bytes,
        )

    try:
        device = _admitted(session, method, frame, arguments)
    except AssistantError as exc:
        # Refused before the engine is called, so no iterator exists to close and
        # the operation has changed nothing (ADR-0298 §6:1); the refusal is the
        # stream's one terminal frame, as any declared failure is. Any declared
        # failure, not only a refusal: the roster may fail to record a first
        # naming, which an ordinary dispatch answers the same way.
        await emit(env.FrameKind.ERROR, error_payload(exc, max_bytes=limits.payload_limit))
        return
    if chunk is ChatStreamChunk:
        # ADR-0298 §7:10: a change stream's chunks are the engine's, and its roles and
        # heartbeat the session layer's, which this one stream writes besides.
        await _serve_change_stream(
            engine,
            frame,
            writer,
            watcher,
            call=(method, positional, keyword),
            limits=limits,
            admission=admission,
            session=session,
            device=device,
        )
        return
    # **The whole stream runs as the requesting device** (ADR-0298 §2:2): the
    # engine's iterator is created, driven and closed inside the block.
    with serving_device(device):
        started: AsyncIterator[Any] = getattr(engine, method)(*positional, **keyword)
        async with closing_stream(started) as values:
            try:
                async for value in values:
                    # Which type is a chunk is the Protocol's answer, read off the
                    # annotation by `wire.surface` rather than named here (ADR-0173 §4).
                    await emit(
                        env.FrameKind.CHUNK if isinstance(value, chunk) else env.FrameKind.RESULT,
                        value,
                    )
            except AssistantError as exc:
                await emit(env.FrameKind.ERROR, error_payload(exc, max_bytes=limits.payload_limit))


def _roles_chunk(device: RequestingDevice) -> ChatStreamChunk:
    """The chunk telling a device its own roles (ADR-0298 §7:9)."""
    return ChatStreamChunk(roles=tuple(sorted(device.roles)))


def _bound_user_timeout(writer: asyncio.StreamWriter) -> None:
    """Set a TCP connection's user timeout to the dead-peer timeout (ADR-0298 §7:14).

    A heartbeat leaves unacknowledged data whenever the peer is gone, so the user
    timeout turns a silent peer into a closed connection within the timeout. Where
    the connection is not TCP — the local socket, on which the kernel reports a
    closed peer at once — or the platform offers no such option, nothing is set.
    """
    held = writer.get_extra_info("socket")
    option = getattr(socket, "TCP_USER_TIMEOUT", None)
    if held is None or option is None or held.family not in {socket.AF_INET, socket.AF_INET6}:
        return
    milliseconds = int(CHANGE_STREAM_DEAD_PEER.total_seconds() * 1000)
    with contextlib.suppress(OSError):
        held.setsockopt(socket.IPPROTO_TCP, option, milliseconds)


@dataclass(slots=True)
class _ChangeStreamWriter:
    """The session layer's half of one change stream (ADR-0298 §7:10).

    Writes the frames — the engine's chunks as relayed, and its own roles and
    heartbeats — and keeps the two instants the heartbeat and the roster's re-check
    are due from.
    """

    frame: env.Envelope
    writer: asyncio.StreamWriter
    watcher: asyncio.Future[env.Envelope]
    limits: ConnectionLimits
    admission: Admission | None
    session: _Session
    roles: frozenset[DeviceRole]
    written: float = 0.0
    checked: float = 0.0

    async def emit(self, kind: env.FrameKind, payload: Any) -> None:
        """Write one frame, as a stream does, abandoning a write that does not drain.

        Raises:
            ProtocolError: If the peer wrote a frame while the stream was open.
            ConnectionClosedError: If the write did not drain within the dead-peer
                timeout (ADR-0298 §7:14), the connection then aborted, or the peer
                had gone.
        """
        if await _peek(self.watcher):
            raise ProtocolError(_OVERLAPPED)
        _check_live(self.admission)
        try:
            async with asyncio.timeout(CHANGE_STREAM_DEAD_PEER.total_seconds()):
                await write_frame(
                    self.writer,
                    env.encode_envelope(env.Envelope(kind=kind, id=self.frame.id, payload=payload)),
                    max_frame_bytes=self.limits.max_frame_bytes,
                )
        except TimeoutError as exc:
            # Aborted rather than closed: a close waits for the buffered bytes to
            # drain, which is the wait that just timed out, so a peer that stopped
            # reading would hold the connection open through the hang-up as well.
            self.writer.transport.abort()
            msg = "a change stream's write did not drain within the dead-peer timeout"
            raise ConnectionClosedError(msg) from exc
        except asyncio.CancelledError:
            # A shutdown cancelling a write that has not drained abandons it too, for
            # the same reason: the hang-up after it would wait on the same bytes.
            self.writer.transport.abort()
            raise
        if kind is env.FrameKind.CHUNK:
            self.written = asyncio.get_running_loop().time()

    async def fail(self, exc: AssistantError) -> None:
        """End the stream with a declared failure as its terminal frame."""
        await self.emit(
            env.FrameKind.ERROR, error_payload(exc, max_bytes=self.limits.payload_limit)
        )

    async def relay(self, step: asyncio.Future[Any]) -> bool:
        """Write what the engine's finished step gave; ``False`` once the stream ended.

        **A stream for a device a gateway named asks the roster again before it
        writes what the engine gave** (ADR-0378 §3:4). Enrolling the named machine,
        or withdrawing the mark of the gateway that named it (§2:4), makes the roster
        refuse the naming; deciding the device again here, synchronously and with no
        suspension before the write, ends the stream with that refusal before it sends
        anything the engine recorded after the act. A stream naming no device is
        ended by its own device's revocation, which closes the connection (§7:15).
        """
        try:
            value = step.result()
        except StopAsyncIteration:
            return False
        except AssistantError as exc:
            await self.fail(exc)
            return False
        if self.frame.acting_for is not None:
            try:
                _requesting_device(self.session, self.frame.acting_for)
            except AssistantError as exc:
                await self.fail(exc)
                return False
        if not isinstance(value, ChatStreamChunk):
            await self.emit(env.FrameKind.RESULT, value)
            return False
        await self.emit(env.FrameKind.CHUNK, value)
        return True

    async def tick(self, now: float) -> bool:
        """Ask the roster again and write a heartbeat, where each is due.

        Returns:
            ``False`` once the stream ended: the roster no longer accepts its device.
        """
        interval = CHANGE_STREAM_HEARTBEAT.total_seconds()
        if now >= self.checked + interval:
            self.checked = now
            try:
                current = _requesting_device(self.session, self.frame.acting_for)
            except AssistantError as exc:
                await self.fail(exc)
                return False
            if current.roles != self.roles:
                self.roles = current.roles
                await self.emit(env.FrameKind.CHUNK, _roles_chunk(current))
        if asyncio.get_running_loop().time() >= self.written + interval:
            await self.emit(env.FrameKind.CHUNK, ChatStreamChunk(heartbeat=True))
        return True

    def due(self, now: float) -> float:
        """Seconds until the heartbeat or the roster's re-check is next due."""
        return max(
            min(self.written, self.checked) + CHANGE_STREAM_HEARTBEAT.total_seconds() - now, 0
        )


async def _serve_change_stream(  # noqa: PLR0913 — the engine, the request, the write half, the overlap watcher, and one keyword per policy the connection carries
    engine: AssistantEngine,
    frame: env.Envelope,
    writer: asyncio.StreamWriter,
    watcher: asyncio.Future[env.Envelope],
    *,
    call: tuple[str, tuple[Any, ...], dict[str, Any]],
    limits: ConnectionLimits,
    admission: Admission | None,
    session: _Session,
    device: RequestingDevice,
) -> None:
    """Serve one change stream: the engine's chunks, the device's roles and a heartbeat.

    ADR-0298 §7:10 divides the writing: **the changes, their snapshots and the
    current state are the engine's**, relayed here as they come, and **the device's
    roles and the heartbeat are the hub's session layer's**, written here over the
    roster. The roles are sent when the stream opens (§7:9); the roster is asked
    again every :data:`~ai_assistant.wire.envelope.CHANGE_STREAM_HEARTBEAT`, so a
    change of roles is sent within that, and a browser device whose registration the
    owner revoked has the stream ended with ``DeviceRefusedError`` (§7:16). A
    heartbeat is written whenever that interval passes with no chunk (§7:12).

    **The engine's next chunk is awaited in a task of its own and never cancelled
    for a heartbeat.** Cancelling an async generator's step ends the generator, so a
    deadline on each step would end the stream at the first quiet interval; instead
    the step stays pending across heartbeats and is cancelled once, when the stream
    ends, before the iterator is closed.

    **The stream ends** when its device hangs up, when it writes another frame
    (ADR-0084 §3's serial rule, a close), when the roster refuses its device, when a
    write does not drain within the dead-peer timeout (§7:14, a close), and when the
    engine ends it — with ``ChatStreamEnd`` on shutdown, or a declared failure.

    Raises:
        ProtocolError: If the peer wrote a frame while the stream was open.
        ConnectionClosedError: If a write did not drain within the dead-peer timeout.
    """
    method, positional, keyword = call
    _bound_user_timeout(writer)
    loop = asyncio.get_running_loop()
    stream = _ChangeStreamWriter(
        frame=frame,
        writer=writer,
        watcher=watcher,
        limits=limits,
        admission=admission,
        session=session,
        roles=device.roles,
        checked=loop.time(),
    )
    await stream.emit(env.FrameKind.CHUNK, _roles_chunk(device))
    with serving_device(device):
        started: AsyncIterator[Any] = getattr(engine, method)(*positional, **keyword)
        async with closing_stream(started) as values:
            step: asyncio.Future[Any] | None = None
            try:
                while True:
                    if step is None:
                        step = asyncio.ensure_future(anext(values))
                    await asyncio.wait(
                        {step, watcher},
                        timeout=stream.due(loop.time()),
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if watcher.done():
                        if await _peek(watcher):
                            raise ProtocolError(_OVERLAPPED)
                        return  # the device hung up: it ends its stream (§7:15)
                    if step.done():
                        taken, step = step, None
                        if not await stream.relay(taken):
                            return
                    if not await stream.tick(loop.time()):
                        return
            finally:
                if step is not None and not step.done():
                    step.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await step


def _decode_arguments(method: str, payload: object) -> dict[str, Any]:
    """Validate a request's argument object into the method's declared types.

    ADR-0087 §7's order, on the receiving side: **decode, then validate, then
    measure**. The engine measures — it enforces the contract limit itself, in both
    directions (ADR-0084 §4) — so what this owes is the validation that must
    precede it, "because a value with no canonical form must not reach the
    measurement step".

    **An argument the client did not send is absent, not ``null``** (ADR-0085 §10),
    so it simply does not appear here and the engine applies its own declared
    default — which is why the page-size default is a contract clause rather than a
    signature detail.

    Args:
        method: The method being called.
        payload: The request payload, as decoded.

    Returns:
        The arguments to call the engine with, by name.
        :func:`~ai_assistant.wire.surface.call_shape` turns them into the call
        shape the method's own signature declares — *what* the values are is
        decided here, *how* they are passed is decided there.

    Raises:
        UndecodableFrameError: If the payload is not an object, names an argument
            the method does not declare, or carries a value its declared type
            refuses. The last of those is a
            client that failed to refuse locally what ADR-0085 §9 obliges it to
            refuse locally, which is a bug on that side rather than a request to
            answer.
    """
    if not isinstance(payload, dict):
        msg = f"a request payload must be an object, got {type(payload).__name__}"
        raise UndecodableFrameError(msg)
    declared = set(parameters(method))
    unknown = sorted(set(payload) - declared)
    if unknown:
        msg = f"a request to {method}() names arguments it does not declare: {unknown}"
        raise UndecodableFrameError(msg)
    arguments = {name: _decoded_argument(method, name, value) for name, value in payload.items()}
    if method == "receive":
        refused = False
        try:
            validate_combination(arguments["input"], arguments["reply"])
        except ValueError, KeyError:
            refused = True
        if refused:
            raise UndecodableFrameError("unsupported channel input and reply combination") from None
    return arguments


def _decoded_argument(method: str, name: str, value: object) -> Any:
    """Validate one argument, refusing without echoing a recording (ADR-0200 §9).

    **A refused recording never travels inside the refusal.** The ordinary refusal
    quotes the validation failure, which is what an operator needs to see for a
    malformed page argument or an unencodable string. For an argument whose
    declared type can hold a :class:`~ai_assistant.core.types.SpokenAudio` that is
    exactly wrong: a pydantic ``ValidationError`` carries the rejected **input**
    whatever its message says, so quoting it would put the owner's voice into a
    refusal a caller renders and a log records — and a near-valid clip with one bad
    character is precisely the input an attacker or an unlucky browser produces.

    So that refusal quotes nothing and **chains nothing**. It is raised outside the
    handler rather than merely ``from None``: ``from None`` clears ``__cause__`` and
    suppresses the context in a rendered traceback, but the ``ValidationError``
    would still be reachable as ``__context__``, and the value with it.

    Which arguments those are is read off the Protocol's own annotations
    (:func:`~ai_assistant.wire.surface.audio_bearing`), so a second method taking a
    recording is covered the day it lands.

    Args:
        method: The method being called.
        name: The argument's name.
        value: The argument, as decoded.

    Returns:
        The value, validated into the method's declared type.

    Raises:
        UndecodableFrameError: If the declared type refuses the value.
    """
    try:
        return argument_adapter(method, name).validate_python(value)
    except Exception as exc:
        if name not in audio_bearing(method):
            msg = f"a request to {method}() carries a {name!r} its declared type refuses: {exc}"
            raise UndecodableFrameError(msg) from exc
    msg = (
        f"a request to {method}() carries a {name!r} its declared type refuses; the value "
        f"is a recording, so it is not echoed and this refusal chains nothing that could "
        f"carry it (ADR-0200 §9)"
    )
    raise UndecodableFrameError(msg)


async def _refuse(
    writer: asyncio.StreamWriter,
    correlation: str,
    *,
    code: str,
    message: str,
    limits: ConnectionLimits,
) -> None:
    """Report a handshake refusal properly, and only then close.

    "Ruling 4 would be poorly served by a silent close on a version mismatch, and
    it does not get one."
    """
    await write_frame(
        writer,
        env.encode_envelope(
            env.Envelope(
                kind=env.FrameKind.ERROR,
                id=correlation,
                payload={"code": code, "message": message, "details": None, "reduced": False},
            )
        ),
        max_frame_bytes=limits.max_frame_bytes,
    )
    _log.info("hub_connection_refused", reason=code)


async def _hang_up(writer: asyncio.StreamWriter) -> None:
    """Close one connection, tolerating a peer that has already gone."""
    writer.close()
    with contextlib.suppress(ConnectionError, OSError, asyncio.CancelledError):
        await writer.wait_closed()
