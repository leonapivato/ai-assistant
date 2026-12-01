"""The streamed surface end to end, over the gateway's own listener (ADR-0175).

Driven through a real socket for ``test_gateway.py``'s reason and one more of its
own: ADR-0175 §1 makes a stream "the body of the response to one ordinary HTTP
request", so what is under test here *is* the framing on the wire — a chunked body,
a value per line, and an ending a reader can tell apart from a cut connection. None
of that is visible from a handler call.

Marked ``integration`` because a loopback socket is what they open.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from gateway_mint import bootstrap_value
from gateway_ports import free_port
from gateway_timing import Clock, Timers

from ai_assistant.core.config import Settings
from ai_assistant.core.errors import UnknownConversationError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ChatDevice,
    DataTier,
    DeviceAccess,
    NotificationCandidate,
    NotificationDelivery,
    SpokenAudioFormat,
    UserMessage,
)
from ai_assistant.interfaces.gateway import streams
from ai_assistant.interfaces.gateway.delivery import GATEWAY_PLAYS, DeliveryStream, write_stream
from ai_assistant.interfaces.gateway.http import Response
from ai_assistant.interfaces.gateway.server import (
    _ASSISTANT_PATHS,
    Gateway,
    _Ending,
    _OpenStream,
)
from ai_assistant.testing import OWNERS_SAY, FakeAssistantEngine
from ai_assistant.wire.errors import HubUnavailableError

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from ai_assistant.core.types import Identifier
    from ai_assistant.wire.overlay import OverlayAgent

pytestmark = pytest.mark.integration

_AT = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)

_BUNDLE = {
    "/": (b"<!doctype html><p>document", "text/html; charset=utf-8"),
    "/app.css": (b"body{}", "text/css; charset=utf-8"),
    "/app.js": (b"'use strict';", "text/javascript; charset=utf-8"),
}

#: The token ADR-0131 §4 mints, distinctive so a case can search a whole body for it.
_TOKEN = "9." + "c4" * 16


def _delivery(number: int = 1) -> NotificationDelivery:
    """One delivery, as ``next_notification`` hands it back."""
    return NotificationDelivery(
        delivery_id=_TOKEN if number == 1 else f"{number}." + f"{number:02x}" * 16,
        notification=NotificationCandidate(
            candidate_key=f"key-{number}",
            producer="calendar-reader",
            notification_class="calendar-upcoming",
            summary=f"notification {number}",
            detail="the detail",
            noticed_at=_AT,
            confidence=0.8,
            sensitivity=DataTier.PERSONAL,
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        ),
    )


class _Delivering(FakeAssistantEngine):
    """An engine whose polls are released one at a time (see ``test_delivery.py``)."""

    def __init__(self, answers: list[NotificationDelivery | None | Exception]) -> None:
        """Script one answer per poll."""
        super().__init__()
        self.answers = answers
        self.released = asyncio.Event()
        self.polling = asyncio.Event()

    async def next_notification(
        self,
        *,
        acknowledging: Identifier | None = None,
        plays: tuple[SpokenAudioFormat, ...] = (),
        budget: timedelta,
    ) -> NotificationDelivery | None:
        """Answer the next scripted poll once the test releases it."""
        self.calls.append(
            (
                "next_notification",
                {"acknowledging": acknowledging, "plays": plays, "budget": budget},
            )
        )
        self.polling.set()
        try:
            await self.released.wait()
        finally:
            self.released.clear()
            self.polling.clear()
        answer = self.answers.pop(0) if self.answers else None
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def answer_one_poll(self) -> None:
        """Let the outstanding poll return and the fan-out act on it."""
        await self.polling.wait()
        self.released.set()
        for _ in range(4):
            await asyncio.sleep(0)


@dataclass
class Harness:
    """A bound gateway, its port, and the engine behind it."""

    gateway: Gateway
    server: asyncio.Server
    settings: Settings
    engine: FakeAssistantEngine
    clock: Clock
    timers: Timers
    header_half: str = ""
    cookie_half: str = ""
    #: Every connection this harness opened. Held because a ``StreamWriter`` that is
    #: garbage collected closes its transport, which would end a stream under a test
    #: still reading it — a failure that looks exactly like the gateway hanging up.
    opened: list[asyncio.StreamWriter] = field(default_factory=list)

    @property
    def authority(self) -> str:
        """The `Host` this gateway admits."""
        return f"127.0.0.1:{self.settings.gateway_port}"

    async def connect(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """Open one connection to the gateway, and hold it open."""
        reader, writer = await asyncio.open_connection("127.0.0.1", self.settings.gateway_port)
        self.opened.append(writer)
        return reader, writer

    def head(
        self, method: str, path: str, *, admitted: bool = True, length: int | None = None
    ) -> str:
        """One request head, with whichever halves the case presents."""
        lines = [
            f"{method} {path} HTTP/1.1",
            f"Host: {self.authority}",
            f"Origin: http://{self.authority}",
        ]
        if length is not None:
            lines.append("Content-Type: application/json")
            lines.append(f"Content-Length: {length}")
        if admitted:
            lines.append(f"X-Assistant-Session: {self.header_half}")
            lines.append(f"Cookie: assistant_session={self.cookie_half}")
        return "\r\n".join(lines) + "\r\n\r\n"

    async def send(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        admitted: bool = True,
        connection: tuple[asyncio.StreamReader, asyncio.StreamWriter] | None = None,
    ) -> tuple[asyncio.StreamReader, dict[str, list[str]], int]:
        """Send one request and read back its head.

        Returns:
            The reader positioned at the body, the response headers, and the status.
        """
        reader, writer = connection or await self.connect()
        self.opened.append(writer)
        body = b"" if payload is None else json.dumps(payload).encode()
        head = self.head(
            method, path, admitted=admitted, length=None if payload is None else len(body)
        )
        writer.write(head.encode() + body)
        await writer.drain()
        raw = await reader.readuntil(b"\r\n\r\n")
        lines = raw.decode().split("\r\n")
        headers: dict[str, list[str]] = {}
        for line in lines[1:]:
            if not line:
                continue
            name, _, value = line.partition(":")
            headers.setdefault(name.lower(), []).append(value.strip())
        return reader, headers, int(lines[0].split(" ")[1])

    async def whole(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        admitted: bool = True,
    ) -> tuple[int, dict[str, Any]]:
        """Send one request answered whole, and parse its JSON body."""
        reader, headers, status = await self.send(method, path, payload, admitted=admitted)
        body = await reader.readexactly(int(headers.get("content-length", ["0"])[0]))
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {}
        return status, parsed if isinstance(parsed, dict) else {}


async def _values(reader: asyncio.StreamReader) -> AsyncIterator[dict[str, Any]]:
    """Read a chunked NDJSON body, one value at a time, until it ends.

    Stops on the zero-length chunk *or* on the connection going away, which is the
    partition ADR-0175 §2 makes a reader act on: a body that ended without a terminal
    value is a transport failure and nothing here manufactures one.
    """
    pending = ""
    while True:
        try:
            size_line = await reader.readuntil(b"\r\n")
        except asyncio.IncompleteReadError, ConnectionError:
            return
        size = int(size_line.strip(), 16)
        if size == 0:
            with contextlib.suppress(asyncio.IncompleteReadError, ConnectionError):
                await reader.readuntil(b"\r\n")
            return
        try:
            payload = await reader.readexactly(size)
            await reader.readexactly(2)
        except asyncio.IncompleteReadError, ConnectionError:
            return
        pending += payload.decode("utf-8")
        while "\n" in pending:
            framed, _, pending = pending.partition("\n")
            if framed:
                yield json.loads(framed)


async def _read_all(reader: asyncio.StreamReader) -> list[dict[str, Any]]:
    """Every value one stream carried."""
    return [value async for value in _values(reader)]


async def _settled() -> None:
    """Let the gateway finish the write a case has just read off the socket.

    Bytes reaching a reader is not the gateway's write *completing*: the value is
    offered to the stream, the connection handler resumes, the drain returns, and only
    then is the write recorded as done (ADR-0175 §4, ``_Ending.outstanding``). Those are
    a fixed, small number of event-loop turns, and a case that fires a timer in the same
    turn as its last read observes the gateway mid-step.

    An ordering rather than a duration, which is what ADR-0216 §7 asks of this corpus:
    ``asyncio.sleep(0)`` yields one turn and waits on no clock. ``_Delivering``'s own
    ``answer_one_poll`` spends four for the same reason; this spends more than any of
    these paths needs.
    """
    for _ in range(16):
        await asyncio.sleep(0)


@contextlib.asynccontextmanager
async def _harness(
    engine: FakeAssistantEngine | None = None,
    *,
    agent: OverlayAgent | None = None,
    **overrides: Any,
) -> AsyncIterator[Harness]:
    """Bind one gateway with a session already minted, and tear it down after."""
    settings = Settings(gateway_port=free_port(), **overrides)
    clock, timers = Clock(), Timers()
    behind = engine or FakeAssistantEngine()
    gateway = Gateway(
        settings=settings, engine=behind, now=clock, defer=timers, bundle=_BUNDLE, agent=agent
    )
    server = await gateway.start()
    harness = Harness(
        gateway=gateway,
        server=server,
        settings=settings,
        engine=behind,
        clock=clock,
        timers=timers,
    )
    try:
        value = bootstrap_value(gateway)
        reader, headers, status = await harness.send(
            "POST", "/session", {"bootstrap_value": value}, admitted=False
        )
        assert status == 200
        disclosed = json.loads(await reader.readexactly(int(headers["content-length"][0])))
        harness.header_half = disclosed["header_half"]
        harness.cookie_half = headers["set-cookie"][0].split(";")[0].partition("=")[2]
        yield harness
    finally:
        for writer in harness.opened:
            with contextlib.suppress(Exception):
                writer.close()
        gateway.close()
        server.close()
        with contextlib.suppress(Exception):
            await server.wait_closed()


@pytest.fixture
async def harness() -> AsyncIterator[Harness]:
    """A gateway on ADR-0168 §8's and ADR-0175 §8's own figures."""
    async with _harness() as one:
        yield one


# --- ADR-0175 §1, §3: what a stream is served to --------------------------------


async def test_an_unadmitted_stream_request_is_refused_and_never_reaches_the_engine(
    harness: Harness,
) -> None:
    """ADR-0168 §1's biconditional, on the stream shape ADR-0175 adds and ADR-0293 §11
    leaves. §3 serves a stream only to an admitted browser, and §7 restates it: "No
    stream is served on [an unadmitted connection], because no stream is served without
    the session that admits it"."""
    status, body = await harness.whole("GET", "/deliveries", admitted=False)

    assert status == 401
    assert body == {"fault": "no-live-session"}
    assert harness.engine.calls == []


# --- ADR-0175 §4, §5: the delivery stream ------------------------------------


async def test_a_delivery_reaches_the_browser_without_its_token() -> None:
    """§4 writes the delivery "unchanged", and §5: "A ``delivery_id`` never reaches a
    browser. It is placed in no value the gateway writes on a stream, in no response
    body, in no document and in no URL, and no browser request carries one."

    Searched over the raw body rather than over parsed keys, so a member added later
    that happened to carry the token fails here.
    """
    engine = _Delivering([_delivery(1)])
    async with _harness(engine) as one:
        reader, headers, status = await one.send("GET", "/deliveries")
        assert status == 200
        assert headers["content-type"] == ["application/x-ndjson"]

        await engine.answer_one_poll()
        value = await anext(_values(reader))

        assert value == {
            "kind": "notification",
            "notification_class": "calendar-upcoming",
            "summary": "notification 1",
            "detail": "the detail",
            # ADR-0206 §8's one added member, `null` here because this delivery carries
            # no rendering — "the member is never omitted, so a page reads one key
            # rather than testing for a key's presence".
            "spoken": None,
        }
        assert _TOKEN not in json.dumps(value)


async def test_a_delivery_streams_head_states_the_cadence_it_will_be_written_at() -> None:
    """Issue #1442, at the end that owes the figure.

    §4 obliges a write on every open delivery stream "at least once per
    ``gateway_notification_budget``" — a delivery where the poll returned one, "and
    otherwise a value carrying nothing but its own kind" — spent so that "the liveness
    of the gateway, of its hub connection and of the browser's own socket" is
    "observable at a bounded cadence". A browser could not observe it: the figure is
    gateway configuration (§8) and nothing the page read carried one, so a ``fetch``
    that never settled left the page reading "Watching for notifications" with its own
    control hidden and no deadline it could derive.

    **In the head and not in a value on the body.** ADR-0175 §2 leaves the framing to
    this lane, and ADR-0168 §5 closes the third candidate in terms ("returns nothing
    but the two session values §6 requires"), so the choice was head or body. §4 governs
    *values* — at most one pending per stream, and one still in flight when the next is
    due ends the stream — which is a rule about a browser that stopped reading, not
    about a preamble; a header takes no place in that ordering. The reader has it the
    moment ``fetch`` settles, before one value is read.

    **It is the configured figure and not a constant**, so a gateway tuned away from
    §8's twenty seconds states what it will actually do — and it is the same figure the
    poll is given, which is §8's "one figure paces both".

    Spelled out here rather than imported from ``streams``, so that a change to either
    half of the name or the unit fails against what a browser actually reads.
    """
    engine = _Delivering([None])
    budget = timedelta(seconds=7)
    async with _harness(engine, gateway_notification_budget=budget) as one:
        _, headers, status = await one.send("GET", "/deliveries")

        assert status == 200
        assert headers["x-assistant-keep-alive-microseconds"] == ["7000000"]
        await engine.polling.wait()
        assert engine.calls[-1] == (
            "next_notification",
            # ADR-0206 §2's fixed value, which the gateway supplies of its own on every
            # poll, and which ADR-0313 §3:6 makes empty: the poll asks for no rendering.
            {"acknowledging": None, "plays": (), "budget": budget},
        )


async def test_no_browser_value_reaches_the_poll_however_a_request_carries_one() -> None:
    """ADR-0206 §2: ``plays`` is "a value the gateway supplies of its own, fixed and
    identical on every poll. No browser request carries it, no browser value reaches
    it, and no browser narrows, widens or reorders it."

    Driven over a delivery-stream request that carries one anyway — a ``plays`` in the
    body and a ``plays`` in the query — because "no browser value reaches it" is a
    claim about what happens when one is *offered*, not about a page that behaves. The
    poll is the gateway's own (ADR-0175 §6, ADR-0177 §1: "no browser request resolves
    to it, no browser argument reaches it"), so the request is answered exactly as one
    carrying nothing is and the argument is unchanged.
    """
    engine = _Delivering([None])
    async with _harness(engine) as one:
        _, _, status = await one.send(
            "GET", "/deliveries?plays=audio/mp4", {"plays": ["audio/mp4"]}
        )

        assert status == 200
        await engine.polling.wait()
        assert engine.calls[-1][1]["plays"] == GATEWAY_PLAYS


async def test_the_cadence_is_stated_on_the_delivery_stream_and_on_nothing_else() -> None:
    """The header is a claim about §4's obligation, and §4 obliges nothing elsewhere.

    A response answered whole carries no keep-alive, and a page that read a cadence off it
    would bound a response nobody promised to write on. So the header rides the one
    response §4 is about, which is also why it is a field on :class:`StreamHead` rather
    than a line :func:`render_stream_head` adds to every head.
    """
    async with _harness(_Delivering([None])) as one:
        _, whole, status = await one.send("POST", "/conversations", {})
        _, delivered, _ = await one.send("GET", "/deliveries")

        assert status == 200
        assert whole["content-type"] == ["application/json"]
        assert "x-assistant-keep-alive-microseconds" not in whole
        assert "x-assistant-keep-alive-microseconds" in delivered


async def test_a_quiet_poll_writes_the_keep_alive_so_the_stream_stays_legible() -> None:
    """§4: the gateway writes on every open stream "at least once per
    ``gateway_notification_budget``… and otherwise a value carrying nothing but its
    own kind".

    "A stream that writes nothing for an hour is a stream nothing can distinguish
    from one that has died, at either end."
    """
    engine = _Delivering([None])
    async with _harness(engine) as one:
        reader, _, _ = await one.send("GET", "/deliveries")

        await engine.answer_one_poll()
        value = await anext(_values(reader))

        assert value == {"kind": "alive"}


async def test_one_delivery_reaches_both_of_one_browsers_streams() -> None:
    """§4's fan-out, on the wire: "written to **every** delivery stream open at the
    moment it returned".

    "There is at most one live session", so what this rules is "one delivery to the
    several *connections* of one browser — its tabs" (§4's own reading of ADR-0168 §5
    and ADR-0174 §9).
    """
    engine = _Delivering([_delivery(1)])
    async with _harness(engine) as one:
        first, _, _ = await one.send("GET", "/deliveries")
        second, _, _ = await one.send("GET", "/deliveries")
        await engine.polling.wait()

        # Two streams, one poll: §12 checks this against ADR-0168 §1's biconditional
        # and finds a second stream "does not *originate* a further call, because
        # ADR-0131 §2 gives the device one slot". A reader taking "resolves to calls"
        # as "originates a call" would build two and be closed on the second.
        assert [name for name, _ in engine.calls] == ["next_notification"]

        await engine.answer_one_poll()

        assert (await anext(_values(first)))["summary"] == "notification 1"
        assert (await anext(_values(second)))["summary"] == "notification 1"


async def test_a_poll_the_gateway_cannot_complete_ends_the_stream_naming_it() -> None:
    """§4: "A poll the gateway cannot complete ends every open delivery stream with a
    terminal value reporting it, distinguishing a transport failure from a request
    the hub received and declined (ADR-0168 §9)"."""
    engine = _Delivering([HubUnavailableError("no hub is listening on that socket")])
    async with _harness(engine) as one:
        reader, _, _ = await one.send("GET", "/deliveries")

        await engine.answer_one_poll()
        values = await _read_all(reader)

        assert values == [
            {
                "kind": "fault",
                "fault": "hub-unreachable",
                "detail": "no hub is listening on that socket",
            }
        ]


async def test_the_hub_ceiling_refuses_a_delivery_stream_naming_the_limit() -> None:
    """§7: "The gateway's delivery connection counts against
    ``gateway_max_hub_connections`` exactly as any hub connection does, and a request
    that would need one beyond that ceiling is refused naming the limit."

    At a ceiling of one, "a gateway can serve a delivery stream or a turn and not
    both, refusing the other with a message naming the limit" — read here with the
    conversations listing as the other, since the Ask route retired (ADR-0309 §5:4).
    """
    engine = _Delivering([None])
    async with _harness(engine, gateway_max_hub_connections=1) as one:
        _watching, _, status = await one.send("GET", "/deliveries")
        assert status == 200
        await engine.polling.wait()

        refused_status, body = await one.whole("POST", "/conversations", {})

        assert refused_status == 503
        assert body == {"fault": "hub-connection-ceiling", "limit": "gateway_max_hub_connections"}


# --- ADR-0175 §7: what a stream does and does not do to its connection -------


async def test_the_read_deadline_does_not_cut_a_stream_it_is_shorter_than() -> None:
    """§7: "A connection on which a response the gateway has not finished writing is
    outstanding is **not idle**… and closes no connection while a stream on it is
    open."

    A reader holding only ADR-0168 §8 would end every stream ADR-0175 §1 defines
    thirty seconds after its request arrived — "which is not a stricter reading of the
    surface — it is a gateway on which the surface cannot exist". The deadline here is
    armed around the *read*, which begins once the previous response completed, so it
    is already the response-keyed rule §7 ratifies.
    """
    engine = _Delivering([None, _delivery(2)])
    async with _harness(engine, gateway_read_timeout=timedelta(milliseconds=20)) as one:
        reader, _, _ = await one.send("GET", "/deliveries")
        await engine.answer_one_poll()
        assert (await anext(_values(reader)))["kind"] == "alive"

        await asyncio.sleep(0.1)  # several deadlines' worth, with the stream open
        await engine.answer_one_poll()

        assert (await anext(_values(reader)))["summary"] == "notification 2"


async def test_an_open_stream_is_not_use_of_the_session_and_dies_with_it() -> None:
    """§7, two clauses at once.

    "An open stream is not use of the session that admitted it.
    ``gateway_session_idle_timeout`` is refreshed by a request the gateway admits and
    by nothing else — not by a stream's continued existence, not by a value the
    gateway writes on one, and not by a delivery poll." That bound exists so an
    unattended session dies, and a page left open is exactly the unattended case, so a
    stream must not be the thing that argues the owner is present (#1320's figure went
    the other way, and §7 keeps this one from following it).

    "A stream ends no later than the session that admitted it, and the gateway ends
    every stream a session held at the moment that session ends." A held-open stream
    sends no further request, so without that the gateway would learn of the session's
    death only from a request that never comes.

    **And §2's first clause on the way out, which is what this arm used to assert the
    opposite of** (#2498). It read ``assert await _read_all(reader) == []`` — a body
    that stopped carrying with no terminal value on it — and that empty read *was* the
    defect rather than the rule: ADR-0175 §2 gives a reader two endings and rules that
    the one without a terminal value "has a transport failure and the front end reports
    it as one". A browser duly reported one, telling the owner the gateway "may have
    stopped" and to start it — about the process the last two lines here show listening
    and answering. A session that ended is not a transport failure, so the gateway
    writes the terminal value naming the condition and *then* ends the stream. Both
    halves are asserted by reading to the end: the value, and that it was the only
    thing after the keep-alive.
    """
    engine = _Delivering([None, None])
    async with _harness(engine, gateway_session_idle_timeout=timedelta(minutes=5)) as one:
        reader, _, _ = await one.send("GET", "/deliveries")
        await engine.answer_one_poll()
        assert (await anext(_values(reader)))["kind"] == "alive"
        await _settled()

        one.clock.advance(timedelta(minutes=6))
        one.timers.fire_all()
        await asyncio.sleep(0)

        assert await _read_all(reader) == [{"kind": "fault", "fault": "no-live-session"}]
        status, body = await one.whole("POST", "/conversations", {})
        assert (status, body) == (401, {"fault": "no-live-session"})


class _Recording:
    """Everything one stream's writer was handed, and whether it was closed.

    A stub rather than a socket because the two arms below are about a *decision*
    :class:`_OpenStream` makes before it writes anything — and the state that decision
    turns on (a terminal value already framed, a delivery stream with a write
    outstanding) is reachable here directly and, through the listener, only by
    arranging for a browser to stop reading mid-drain. ADR-0216 §7's objection to a
    duration applies to that arrangement exactly.
    """

    def __init__(self) -> None:
        """Start with nothing written, nothing closed, and a drain that never ends."""
        self.written = b""
        self.closed = False
        #: Cleared while a write has not completed, and set by a case that wants one
        #: to. An ``Event`` rather than a future because these arms build the stub
        #: outside a running loop as often as inside one.
        self.drained = asyncio.Event()

    def write(self, data: bytes) -> None:
        """Take bytes, as a writer does."""
        self.written += data

    async def drain(self) -> None:
        """Wait exactly as long as the case says, which may be for ever.

        A browser that has stopped reading fills the socket's window and a real
        ``drain`` on it never returns. :attr:`draining` is that state, held open so a
        case can ask what the gateway does *while* a write has not completed rather
        than around it.
        """
        await self.drained.wait()

    def close(self) -> None:
        """Record that the stream was closed."""
        self.closed = True


def _lines(written: bytes) -> list[dict[str, Any]]:
    """Every NDJSON value in a chunked body, read off the bytes a stub recorded."""
    return [
        json.loads(line)
        for line in written.split(b"\r\n")
        if line.startswith(b"{") and line.endswith(b"}\n")
    ]


def _held(
    *, ending: _Ending, delivery: DeliveryStream | None = None
) -> tuple[_OpenStream, _Recording]:
    """One registered stream over a recording writer, and the recording."""
    recording = _Recording()
    return (
        _OpenStream(
            # The stub stands in for the writer alone; nothing under test reads anything
            # of a `StreamWriter` that it does not implement.
            writer=cast("asyncio.StreamWriter", recording),
            ending=ending,
            delivery=delivery,
        ),
        recording,
    )


def test_a_stream_that_already_carries_a_terminal_value_is_not_given_a_second() -> None:
    """§2 and §3, at the window a session's ending opens in a body's last drain.

    "Every stream ends in exactly one of two ways… the gateway wrote a **terminal**
    value, or the body ended without one". A body writes its terminal value and then
    awaits the drain; a session expiring inside that drain finds the value written and
    the response not yet complete, and appending a second terminal there would put a
    value on the wire that neither clause describes and no reader is told how to treat.

    :class:`_Ending` is set where the value is *framed*, which is the synchronous step
    before that drain, so the state this reads is the state as it is. Adversarial
    review, round 1, ``blocker``.
    """
    ending = _Ending()
    stream, recording = _held(ending=ending)
    already = ending.framing(streams.fault("hub-unreachable"))

    stream.end()

    assert recording.written == b""
    assert recording.closed
    assert already  # the body's own value, framed and therefore recorded


async def test_a_delivery_stream_whose_drain_is_blocked_is_abandoned_without_a_value() -> None:
    """ADR-0175 §4's abandonment clause, reached by a session's ending (#2505).

    "On a **delivery** stream a write that has not completed when the next value is due
    on that stream is abandoned and the stream is ended", and "the gateway holds at most
    one value pending per stream and queues nothing behind one". A session's ending is
    the next value due, so it takes the same disposition
    ``DeliveryFanOut._end_all`` takes for a poll that could not complete.

    This is that state driven rather than described:
    :func:`~ai_assistant.interfaces.gateway.delivery.write_stream` running for real, one
    value written, and a ``drain`` that never returns because the browser has stopped
    reading. What the browser is left with is a body that ended without a terminal value,
    which §2 makes a transport failure and §4 prices at "a reconnect — which is free,
    because a session outlives its connections".

    **The clause admits a narrow reading that would have written the value here**, on
    which "pending" is :class:`.DeliveryStream`'s own slot — untouched by this path — and
    the abandonment clause is satisfied by anything that does not wait on a drain, which
    two synchronous writes and a close do not. Adversarial review raised the broad
    reading at rounds 1, 2 and 3; it is the conservative one and it costs #2498's own case
    nothing, because a page watching an idle stream drained its last keep-alive a poll
    budget ago. #2505 holds the question.
    """
    delivery = DeliveryStream()
    ending = _Ending()
    stream, recording = _held(ending=ending, delivery=delivery)
    body = asyncio.create_task(
        write_stream(
            cast("asyncio.StreamWriter", recording),
            delivery,
            frame=ending.framing,
            wrote=ending.wrote,
        )
    )
    assert delivery.offer(streams.alive())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert recording.written  # the value is on the wire and its drain has not returned
    assert ending.outstanding

    stream.end()

    # The ending waited on nothing — the drain is still blocked — and wrote nothing.
    assert not recording.drained.is_set()
    assert _lines(recording.written) == [{"kind": "alive"}]
    assert not recording.written.endswith(b"0\r\n\r\n")
    assert recording.closed
    # §4's disposition in full, which is also what releases the body: it stops waiting on
    # a browser rather than on a socket that is about to go.
    assert delivery.abandoned.is_set()
    await asyncio.wait_for(body, timeout=5)


async def test_a_drain_that_has_returned_is_never_read_as_a_write_still_outstanding() -> None:
    """The guard above must not fire on a browser that is keeping up.

    ``_Ending.outstanding`` is what ADR-0175 §4's abandonment clause is decided on, and a
    session's death reads it from a timer callback — so the question is not only whether
    it is cleared but *when*, relative to a loop turn that is not this code's. Reported
    from the parent of the drain, there is a window between the drain's future completing
    and the parent being rescheduled, and a timer firing inside it would find a completed
    write recorded as outstanding and withhold the ending from a healthy stream.
    :func:`~ai_assistant.interfaces.gateway.delivery._drained` closes it by construction:
    the drain returning and the record of it are one task step.

    This is that window, aimed at. The drain is released and the session is ended on the
    *very next turn* — the earliest moment any callback of the loop's could run after the
    drain resolved — and the ending is written, which it would not be if the report were
    a turn further out. Adversarial review, round 4, ``blocker``.
    """
    delivery = DeliveryStream()
    ending = _Ending()
    stream, recording = _held(ending=ending, delivery=delivery)
    body = asyncio.create_task(
        write_stream(
            cast("asyncio.StreamWriter", recording),
            delivery,
            frame=ending.framing,
            wrote=ending.wrote,
        )
    )
    assert delivery.offer(streams.alive())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    # Compared whole rather than read member by member, so that the two readings of the
    # record below are two facts about it and not one ``mypy`` has narrowed to a
    # constant between them.
    assert ending == _Ending(named=False, outstanding=True)

    recording.drained.set()
    await asyncio.sleep(0)
    assert ending == _Ending(named=False, outstanding=False), "the drain returned; this did not"

    stream.end()

    assert _lines(recording.written) == [
        {"kind": "alive"},
        {"kind": "fault", "fault": "no-live-session"},
    ]
    assert recording.written.endswith(b"0\r\n\r\n")
    assert delivery.abandoned.is_set()
    await asyncio.wait_for(body, timeout=5)


async def test_a_delivery_stream_whose_writes_have_all_left_is_named(
    harness: Harness,
) -> None:
    """The other side of the arm above, so that the guard is a guard and not a refusal.

    A stream the browser is keeping up with has no write outstanding, and takes §2's
    terminal value — which is #2498 and the whole point of the change. Without this,
    :meth:`_OpenStream._name_the_ending` could return early on every delivery stream and
    the arm above would still pass.

    Driven through the harness rather than the stub because "every write has left" is a
    fact about a real socket and a real drain, and the arm that matters is the one where
    the two are not arranged by the case.
    """
    engine = _Delivering([None, None])
    async with _harness(engine, gateway_session_idle_timeout=timedelta(minutes=5)) as one:
        reader, _, _ = await one.send("GET", "/deliveries")
        await engine.answer_one_poll()
        assert (await anext(_values(reader)))["kind"] == "alive"
        # The gateway's own write completing is what this arm is about, and it is a few
        # turns past the bytes arriving — so it is waited for rather than assumed.
        await _settled()

        one.clock.advance(timedelta(minutes=6))
        one.timers.fire_all()
        await asyncio.sleep(0)

        assert await _read_all(reader) == [{"kind": "fault", "fault": "no-live-session"}]


async def test_a_session_reaching_its_absolute_lifetime_names_the_ending_too() -> None:
    """§7's fourth clause is about the session ending, not about which bound ended it.

    "A stream ends no later than the session that admitted it, and the gateway ends
    every stream a session held at the moment that session ends." ADR-0168 §4 gives a
    session two bounds, and this is the other one: the request at nine minutes refreshes
    ``gateway_session_idle_timeout`` past the point the clock is moved to, so what falls
    due at eleven is ``gateway_session_ttl`` and only that.

    The value is the same, because the condition is: there is no live session. The
    *page* does not claim the hour passed — ``IDLE_WHILE_WATCHING`` names all three
    endings a session has, which is what adversarial review's round 1 found it saying
    only the first of.
    """
    engine = _Delivering([None, None, None])
    async with _harness(
        engine,
        gateway_session_ttl=timedelta(minutes=10),
        gateway_session_idle_timeout=timedelta(minutes=10),
    ) as one:
        reader, _, _ = await one.send("GET", "/deliveries")
        await engine.answer_one_poll()
        assert (await anext(_values(reader)))["kind"] == "alive"
        await _settled()

        one.clock.advance(timedelta(minutes=9))
        status, _ = await one.whole("POST", "/conversations", {})
        assert status == 200

        one.clock.advance(timedelta(minutes=2))
        one.timers.fire_all()
        await asyncio.sleep(0)

        assert await _read_all(reader) == [{"kind": "fault", "fault": "no-live-session"}]


async def test_a_gateway_on_the_way_down_names_the_ending_of_every_stream_it_held() -> None:
    """ADR-0168 §4's third ending, reached through the same callback (ADR-0175 §7).

    "Every session ends when the gateway process ends", and :meth:`Gateway.close`
    clears the table, "which announces every handle, so each session's streams end with
    it". The condition is the one the other two leave as well — there is no live
    session — so the ending is named rather than dropped, and a browser that reads the
    value before the process goes learns what happened instead of meeting §2's other
    ending. One that does not read in time meets that other ending, which is legible as
    what it is.
    """
    engine = _Delivering([None, None])
    async with _harness(engine) as one:
        reader, _, _ = await one.send("GET", "/deliveries")
        await engine.answer_one_poll()
        assert (await anext(_values(reader)))["kind"] == "alive"
        await _settled()

        one.gateway.close()
        await asyncio.sleep(0)

        assert await _read_all(reader) == [{"kind": "fault", "fault": "no-live-session"}]


# --- ADR-0175 §6: the conversation surface, and the enumeration --------------


async def test_the_browser_lists_conversations_most_recently_active_first(
    harness: Harness,
) -> None:
    """§6's ``recent_conversations``. ADR-0074 §2's sort key is activity and never
    "has a turn landed", and both instants cross so the page can render the
    difference rather than borrowing one reading for the other."""
    harness.engine.hold_conversation("c-old")
    harness.engine.hold_conversation("c-new")

    status, body = await harness.whole("POST", "/conversations", {})

    assert status == 200
    assert [one["id"] for one in body["conversations"]] == ["c-new", "c-old"]
    assert set(body["conversations"][0]) == {
        "id",
        "started_at",
        "last_active_at",
        "last_turn_at",
    }


async def test_a_page_of_conversations_can_be_asked_for(harness: Harness) -> None:
    """The two arguments ``recent_conversations`` takes, relayed rather than composed:
    the gateway "composes no behaviour the promoted engine surface does not offer"
    (ADR-0168 §1), so paging is the engine's and this is the request shape for it."""
    for name in ("c-1", "c-2", "c-3"):
        harness.engine.hold_conversation(name)

    _, body = await harness.whole("POST", "/conversations", {"limit": 1, "offset": 1})

    assert [one["id"] for one in body["conversations"]] == ["c-2"]


async def test_a_flag_where_a_page_size_belongs_is_refused(harness: Harness) -> None:
    """``bool`` is an ``int`` by inheritance, so ``{"limit": true}`` would otherwise be
    a page of one that nothing downstream could tell from a request for one — the
    same reading ``Settings`` refuses on every count it holds."""
    status, body = await harness.whole("POST", "/conversations", {"limit": True})

    assert status == 400
    assert body == {"fault": "malformed-request"}
    assert harness.engine.calls == []


async def test_the_browser_reads_a_conversations_count_and_span_before_destroying_it(
    harness: Harness,
) -> None:
    """§6's ``conversation``. ADR-0073 §5's show-then-confirm at the unit the user
    thinks in — "the count and the span, rather than a transcript nobody can read"
    (ADR-0074 §8)."""
    harness.engine.hold_conversation("c-1")

    status, body = await harness.whole("POST", "/conversation", {"conversation_id": "c-1"})

    assert status == 200
    assert set(body["conversation"]) == {
        "id",
        "started_at",
        "last_turn_at",
        "recorded_turns",
        "state",
        "devices",
    }


async def test_a_conversation_that_is_not_there_is_its_own_condition(harness: Harness) -> None:
    """``conversation`` answers ``None`` where the id names nothing live, which is a
    different fact from a hub that declined the request — and ADR-0168 §9 requires the
    conditions kept apart rather than flattened."""
    status, body = await harness.whole("POST", "/conversation", {"conversation_id": "c-absent"})

    assert status == 404
    assert body == {"fault": "no-such-conversation"}


async def test_the_browser_forgets_one_conversation(harness: Harness) -> None:
    """§6's ``forget_conversation``, which "widens what a script on the gateway's own
    origin can spend, and the honest accounting is that it widens it by less than what
    is already there": ADR-0168 §6's residual has covered ``converse`` since milestone
    13, and a turn could approve a tool, execute it and durably commit a non-idempotent
    effect.

    Since ADR-0293 §11:4 forgetting is memory-only: the episodes go and the
    conversation stays listed."""
    harness.engine.hold_conversation("c-1")
    await _answered(harness.engine, "c-1")

    status, body = await harness.whole("POST", "/conversation/forget", {"conversation_id": "c-1"})

    assert (status, body) == (200, {"destroyed": True})
    assert ("forget_conversation", {"conversation_id": "c-1"}) in harness.engine.calls
    assert await harness.engine.episode_memory.export() == []
    _, listed = await harness.whole("POST", "/conversations", {})
    assert [one["id"] for one in listed["conversations"]] == ["c-1"]


async def _answered(engine: FakeAssistantEngine, conversation_id: str) -> None:
    """Write one message into a held conversation, and let the fake's reader answer it.

    The episode the reader's activation captures is what forgetting destroys; a
    ``converse`` turn put one there until it retired (ADR-0309 §5:1).
    """
    await engine.set_my_devices([ChatDevice(device_id="phone", access=DeviceAccess.READ_WRITE)])
    await engine.write_message(
        conversation_id, message=UserMessage(device_id="phone", message_id="m-1", text="hello")
    )
    async with asyncio.timeout(10):
        while engine._chat_reads:
            await asyncio.gather(*engine._chat_reads)


async def test_a_conversation_the_hub_declined_is_reported_as_a_declined_request() -> None:
    """ADR-0168 §9 on the new shapes: a request the hub received and declined is
    distinguishable from a transport failure, and neither is presented as an answer."""

    class _Declining(FakeAssistantEngine):
        async def forget_conversation(self, conversation_id: Identifier) -> bool:
            msg = "no conversation of that name"
            raise UnknownConversationError(msg)

    async with _harness(_Declining()) as one:
        status, body = await one.whole("POST", "/conversation/forget", {"conversation_id": "c-1"})

        assert status == 422
        assert body["fault"] == "assistant-declined"


@pytest.mark.parametrize(
    "path",
    [
        "/learn",
        "/dismiss_notification",
        "/resume",
        "/pending_confirmations",
        "/connected_accounts",
        "/observe",
        "/nonsense",
    ],
)
async def test_an_operation_this_gateway_does_not_serve_reaches_nothing(
    harness: Harness, path: str
) -> None:
    """ADR-0175 §6's third clause, which ADR-0177 §1 leaves standing and acts under.

    A request for one "is not an admitted assistant request the gateway declines to
    forward — it is a request the surface has no shape for, which is the same thing a
    request for ``/nonsense`` is" (ADR-0175 §12), so it lands in ADR-0168 §6's residual
    fourth class and the engine is not reached.

    **Three different reasons are asserted by one test and they are worth telling
    apart.** ``learn`` is admitted by *nothing*: ADR-0177 §1 leaves it out by name and
    §11 gives it a trigger, so a shape for it here would be the lane inventing an
    operation. ``/observe`` was served until ADR-0285 §6 removed the route, so a
    request for it is now one the surface has no shape for, whatever the engine behind
    it still answers. ``/resume`` and ``/pending_confirmations`` name operations this
    gateway served at other paths until ADR-0309 §5 retired the confirmations panel and
    its routes, and every other path below names an operation it *does* serve, at a
    different path: a shape is a method and a path together (ADR-0168 §6), so a path
    that merely names an operation is no more admitted than ``/nonsense``. Each way the
    answer is §6's fourth class, which is the property that makes an enumeration
    checkable: a path nothing serves behaves identically to a path nothing has heard of.
    """
    status, body = await harness.whole("POST", path, {})

    assert status == 404
    assert body == {"fault": "no-such-path"}
    assert harness.engine.calls == []


#: The routes ADR-0309 §5 retires with the confirmations, questions, goals and
#: authorizations panels, at the paths this gateway served them under.
_RETIRED_WITH_THEIR_PANELS: Final = (
    "/confirmations",
    "/confirmation/resume",
    "/confirmation/cancel-read",
    "/questions",
    "/questions/interrupted",
    "/question/answer",
    "/question/forget",
    "/goals",
    "/clarification/withdraw",
    "/goal/abandon",
    "/authorizations",
    "/authorization/revoke",
)


@pytest.mark.parametrize("path", _RETIRED_WITH_THEIR_PANELS)
async def test_a_route_retired_with_its_panel_is_a_path_nothing_serves(
    harness: Harness, path: str
) -> None:
    """ADR-0309 §5: the old panels go "and their routes with them".

    Whatever the engine behind the gateway still answers, a request for one of these is
    the residual fourth class ADR-0168 §6 gives a path the surface has no shape for, and
    the engine is not reached.
    """
    status, body = await harness.whole("POST", path, {})

    assert status == 404
    assert body == {"fault": "no-such-path"}
    assert harness.engine.calls == []


def test_the_surface_resolves_onto_what_it_serves_and_the_gateways_own_poll() -> None:
    """ADR-0177 §1's enumeration, read off the router.

    Every operation §1 admits and no later decision has retired is served here, and each
    addition since §1 arrived by the route §1's third clause fixes, a ratified decision's
    own text. **ADR-0296's ``- Status:`` line records "§1:1's enumeration, which gains
    the acts in the medium and the change stream"**, ADR-0293 §11:2's acts, the read of
    the changes after a cursor, and since ADR-0298 §7 built it the change stream itself.
    **ADR-0297 §6:4 rules that "the command line and the gateway's stop control land
    last"**, which places ``stop_activation`` here by the governing decision's own text;
    the header record it owes ADR-0177 is issue #2714. **ADR-0329 §18:2's read "which the
    panel calls"** places ``pending_candidates`` here the same way, and its header record
    is issue #3201. **ADR-0332 §5:10 rules that "the gateway serves it at ``POST
    /chat/composing``"**, and §5:9 makes ``composing`` "an act in the medium", so it
    arrives under ADR-0296's record as well as by its own text. Every other clause of §1
    binds each of them exactly as it binds §1's own.

    **What has left is named by the decision that took it.** ADR-0309 §5:4 retires the
    Ask panel's ``converse`` and ADR-0313 §3:4 push-to-talk's ``converse_spoken``; and
    ADR-0309 §5 retires the confirmations panel (the CONFIRM pair and ADR-0244 §13's
    ``cancel_read``), the questions panel (the deferred-question operations), the goals
    panel (ADR-0250's ``goals``, ``withdraw_clarification`` and ``abandon_goal``) and the
    authorizations panel (``standing_authorizations`` and ``revoke_authorization``), each
    with its routes.

    **The count is not written down here, and that is ADR-0177's own instruction rather
    than an omission.** Its third dated note retires the figure — "do not read that as
    the number to fix next time … a later lane adding to the promoted surface owes this
    document nothing at all" — because what §1's clause obliges is that a method is
    outside the browser's reach until an ADR puts it inside, which the set below states
    exactly. A number in this docstring would be the stale citation this corpus rules
    against, refreshed by hand on every lane. ``next_notification`` —
    the gateway's **own** poll — is none of them "because no browser request resolves
    to it: the gateway's own poll originates it under ADR-0175 §4, no browser request
    names it, and no browser argument reaches it" (§1's second clause, bound
    unchanged). ``learn`` is the one method of the promoted surface on neither side of
    that, left out by name with a trigger of its own (§11).

    Asserted as a set equality rather than a subset, which is the whole point of an
    enumeration: a lane that adds a route without a ratified decision fails here, and
    so does a lane that adds one this ADR admits *and* forgets it exists.
    """
    assert set(_ASSISTANT_PATHS.values()) == {
        # ADR-0293 §11 retires `converse_streaming`, ADR-0309 §5:4 `converse`,
        # ADR-0313 §3:4 `converse_spoken`, and ADR-0309 §5 the confirmations (with
        # `cancel_read`), questions, goals and authorizations panels' operations.
        "recent_conversations",
        "conversation",
        "forget_conversation",
        "grantable_sources",
        "grant",
        "revoke",
        "recent_grants",
        "standing_grants",
        "beliefs",
        "belief",
        "forget",
        "notifications",
        "dismiss_notification",
        "forget_notification",
        "notification_preferences",
        "set_notification_preferences",
        "connect_account",
        "reprovision_account",
        "disconnect_account",
        "connected_accounts",
        "recent_connection_acts",
        # ADR-0296's record on ADR-0177 §1:1: "the acts in the medium (ADR-0293
        # §11:2) and the change stream", whose first build is one read after a cursor.
        "start_conversation",
        "my_devices",
        "set_my_devices",
        "set_conversation_devices",
        "write_message",
        "delete_message",
        "delete_conversation",
        "transcript",
        "chat_changes",
        # ADR-0332 §5:9-§5:10: "an act in the medium that writes nothing into it",
        # served at `POST /chat/composing`.
        "composing",
        # ...and the change stream itself, now that the hub serves one (ADR-0298 §7).
        "follow_chat",
        # ADR-0297 §6:4: the gateway's stop control beside "working…" (#2714).
        "stop_activation",
        # ADR-0329 §18:2: "AssistantEngine gains a read of the pending candidates,
        # which the panel calls" places it here by the same route (#3201).
        "pending_candidates",
        # ADR-0338 §8:2: the About you panel and the belief panel's pin and unpin, one
        # path per member §8:1 adds, by the same route.
        "person_model",
        "profile_changes",
        "set_profile_field",
        "pin_memory",
        "unpin_memory",
        "remove_style_mark",
        "accept_person_suggestion",
        "dismiss_person_suggestion",
        # ADR-0361 §11: "ADR-0177 §1:1's enumeration, in the addition alone: the panel's
        # query and its tap command" (§8:4), served by the approvals panel.
        "approvals",
        "tap_approval",
        "delivery-stream",
    }


# --- what a peer that goes away at the wrong moment must not cost ------------


class _GoneWriter:
    """A connection the peer closed before the stream's head could be written.

    The narrowest possible subject: ``_write_stream`` is the only place that decides
    what a failed *head* costs, and the failure it turns on is a ``drain`` that
    raises — which no real socket can be made to do on cue.
    """

    def __init__(self) -> None:
        """Start open, and record whether the gateway closed it."""
        self.closed = False
        self.written = b""

    def write(self, payload: bytes) -> None:
        """Take the bytes; the peer is gone but the transport does not say so yet."""
        self.written += payload

    async def drain(self) -> None:
        """Fail the way a reset connection fails."""
        msg = "peer went away"
        raise ConnectionResetError(msg)

    def close(self) -> None:
        """Record the close."""
        self.closed = True


class _ExpiringWriter:
    """A connection whose head write outlives the session that admitted the request.

    The window round 2 of this PR's review found: a ``drain`` may yield — a paused
    transport is enough — and a session's death is a scheduled callback, so between
    the head and the body the session can end. Firing the timers from inside the
    drain is that ordering made deterministic.
    """

    def __init__(self, one: Harness) -> None:
        """Start open, over a harness whose clock and timers a test drives."""
        self.one = one
        self.written = b""
        self.closed = False
        self.drains = 0

    def write(self, payload: bytes) -> None:
        """Take the bytes."""
        self.written += payload

    async def drain(self) -> None:
        """Let the admitting session die while the head is still going out.

        The death is scheduled on the loop rather than run inline, because that is
        where it comes from in a running gateway: ``gateway_session_idle_timeout``
        arrives as a ``call_later`` callback, outside any task. Running it inline
        would be a task ending its own stream, which is a shape the gateway does not
        produce and whose guard would make this case pass for the wrong reason.
        """
        self.drains += 1
        if self.drains == 1:
            self.one.clock.advance(timedelta(minutes=6))
            asyncio.get_running_loop().call_soon(self.one.timers.fire_all)
            await asyncio.sleep(0)
            await asyncio.sleep(0)

    def close(self) -> None:
        """Record the close."""
        self.closed = True


def _decide(one: Harness) -> Any:
    """Decide one delivery stream, as the router would, and hand back the stream.

    The delivery stream is the one stream this gateway serves since ADR-0293 §11
    retired the streamed turn.
    """
    handle = one.gateway._sessions.handle(one.header_half)
    assert handle is not None
    decided = one.gateway._delivery_stream(handle)
    assert not isinstance(decided, Response)
    return decided


async def _fail_the_head(one: Harness) -> bool:
    """Decide one delivery stream, then lose the peer before its head lands."""
    return await one.gateway._write_stream(
        asyncio.StreamReader(),
        _GoneWriter(),  # type: ignore[arg-type] # a writer is what it writes
        _decide(one),
        closing=False,
    )


async def test_a_delivery_stream_whose_head_never_landed_leaves_no_poll_running() -> None:
    """§4: the gateway holds a poll "while and only while at least one delivery stream
    is open" — a rule an error path must not be able to break.

    A stream registered and then never written to is a reader that never existed, and
    a poll held for it would take an entry, mint a ``delivery_id`` and start a lease
    (ADR-0131 §2a) on nobody's behalf. The ceiling is again the observable: at one, a
    poll still running is a request refused.
    """
    engine = _Delivering([None])
    async with _harness(engine, gateway_max_hub_connections=1) as one:
        assert await _fail_the_head(one) is False

        status, _ = await one.whole("POST", "/conversations", {})

        assert status == 200


async def test_a_session_that_dies_while_the_head_is_written_still_ends_the_stream() -> None:
    """§7: "A stream ends no later than the session that admitted it."

    The ordering that makes the clause reachable: the stream is registered before the
    first awaited write, so it cannot miss its own session's death. Registered one
    line later — after the head has drained — a drain that yields lets the session's
    scheduled death run first, find no stream against that handle, and leave the one
    that follows with nothing that will ever end it.

    Driven in its own task because ending a stream cancels the task driving it. The
    death lands during the *head*, before the body starts, which is what makes the claim
    about registration: the stream was found and ended on a handle it had already been
    associated with.
    """
    engine = _Delivering([None])
    async with _harness(engine, gateway_session_idle_timeout=timedelta(minutes=5)) as one:
        decided = _decide(one)
        writer = _ExpiringWriter(one)

        driving = asyncio.ensure_future(
            one.gateway._write_stream(
                asyncio.StreamReader(),
                writer,  # type: ignore[arg-type] # a writer is what it writes
                decided,
                closing=False,
            )
        )
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.wait_for(driving, timeout=5)

        assert driving.cancelled()
        assert writer.closed
