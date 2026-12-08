"""The wire client passes the shared AssistantEngine suite, over a real socket.

**This is the deliverable that makes substitutability a fact rather than a
design.** ADR-0084 §5 promotes the engine surface to a Protocol on the ground that
a client satisfying it over a transport *is* the second implementation ADR-0042
§1's revisit trigger named, and §4 makes the conformance suite "what holds them to
it". Three implementations now run the same file: the concrete ``Engine``
(``tests/orchestration/test_engine_contract.py``), the canonical fake
(``test_fake_engine.py``), and this one.

**Nothing here is stubbed between the two halves.** Each subject is a client
talking to a real ``AF_UNIX`` socket, served by :func:`serve_connection` against a
:class:`~ai_assistant.testing.FakeAssistantEngine` in the same process — so every
call in the suite is really encoded to ADR-0087's bytes, framed, read back with a
length prefix, dispatched by name, and validated into its declared return type.
A double in the middle would let the suite pass over a path the wire never takes,
which is the failure the suite exists to catch in the direction nobody looks.

**The suite is imported rather than copied**, which is the whole point of a
*shared* suite: a clause either binds every implementation or binds none. It lives
beside the Protocol's first implementation, at
``tests/orchestration/assistant_engine_contract.py``. pytest puts only a test
module's *own* directory on the path, so ``tests/conftest.py`` pins
``tests/orchestration/`` for every module that imports a suite from it (issue
#3337).

**The size clause is held in both directions**, which is the one ADR-0084 §4
insisted on: an oversized *argument* is refused in the client, locally, against the
limit the hub published in the handshake, and an oversized *result* comes back as
the hub's own :class:`~ai_assistant.core.errors.OversizedValueError`, reconstructed
through ADR-0085 §10a's error frame with its ``limit``, ``size`` and ``field``
intact. ``tiny_engine`` below is what reaches both: the hub's frame size is set so
that ``hub_max_frame_bytes - 512`` is exactly the suite's own tiny limit, so the
number the client enforces is the number the backing engine enforces, by
derivation rather than by two constants agreeing.
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, ClassVar

import pytest
from approvals_panel_contract import APPROVALS_AT, APPROVALS_LIMIT, ApprovalsPanelSubject
from assistant_engine_contract import (
    _BELIEF_LIMIT,
    _DECISION_LIMIT,
    _INVOCATION_LIMIT,
    _NOT_CANONICAL,
    _OVERFULL_DECISIONS,
    _OVERFULL_GRANTS,
    _OVERFULL_READS,
    _SOURCE,
    _SPEND_LIMIT,
    _TINY_LIMIT,
    _UNHELD_SOURCE,
    _UNWRITABLE_LOCATION,
    _UNWRITABLE_SOURCE,
    SPEAKABLE_NOTIFICATION,
    SPEND_ZERO_CEILING,
    UNSPEAKABLE_NOTIFICATION,
    AssistantEngineContract,
    BeliefSubject,
    ConnectionSubject,
    DecisionSubject,
    DerivedPlacementSubject,
    InvocationSubject,
    ReadSubject,
    SpendSubject,
    backwards_clock,
    fake_belief_holder,
    near_ceiling_limit,
    overfull_invocation_rows,
    seeded_invocation_trail,
    seeded_read_trail,
    seeded_spend_ledger,
    seeded_trail,
)
from chat_surface_contract import (
    CHAT_LIMIT,
    CHAT_SURFACE_AT,
    ChatReaderSubject,
    ChatSurfaceSubject,
    chat_identities,
)
from command_viewers_contract import (
    COMMAND_VIEWERS_LIMIT,
    CommandViewersSubject,
    command_viewers_stores,
)
from domain_export_contract import (
    EXPORT_LIMIT,
    SMALL_EXPORT_LIMIT,
    DomainExportSubject,
    fake_domain_export,
)
from episode_inspection_contract import (
    INSPECTION_AT,
    INSPECTION_LIMIT,
    EpisodeInspectionSubject,
)
from linked_accounts_contract import CONFIGURED, LINKS_LIMIT, LinkedAccountsSubject
from pending_candidates_contract import PENDING_AT, PENDING_LIMIT, PendingCandidatesSubject
from permission_tables_contract import DECLARED, GUEST, TABLES_LIMIT, PermissionTablesSubject
from person_model_contract import (
    PERSON_BUDGET,
    PERSON_LIMIT,
    PersonModelSubject,
    person_model_stores,
)
from place_acts_contract import PLACES_LIMIT, PlaceActsSubject, fake_place_acts
from story_surface_contract import STORY_LIMIT, STORY_SURFACE_AT, StorySurfaceSubject

from ai_assistant.core.types import (
    GrantScope,
    PeopleSet,
    Placement,
    PlacementSetter,
)
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.testing import (
    FakeAssistantEngine,
    FakeIdentityStore,
    FakeMemoryStore,
    FakePermissionTableStore,
    FakePlanStore,
)
from ai_assistant.wire import (
    ENVELOPE_RESERVE_BYTES,
    HubEngineClient,
    serve_connection,
)
from ai_assistant.wire.envelope import MIN_FRAME_BYTES
from ai_assistant.wire.errors import HubUnavailableError
from ai_assistant.wire.server import ConnectionLimits

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from ai_assistant.core.protocols import AssistantEngine

#: Generous, because nothing in the suite is about a deadline and a tight one
#: would turn a slow machine into a flaky protocol failure.
_PATIENT = timedelta(seconds=30)

#: The frame size whose contract limit is exactly the suite's tiny limit. Derived
#: rather than written twice, so the hub and the client cannot drift apart here in
#: the one test that is about them agreeing.
_TINY_FRAME = _TINY_LIMIT + ENVELOPE_RESERVE_BYTES

#: The ordinary frame size: ADR-0084 §3's 16 MiB default.
_ORDINARY_FRAME = 16 * 1024 * 1024


class _DeliverySlots:
    """A :class:`~ai_assistant.wire.server.DeliveryRegistry` that admits everyone.

    ADR-0131 §3 puts the registry on the hub rather than in ``wire``, and §2's
    one-connection rule is enforced through it — so a listener handed none closes
    every ``next_notification`` rather than serving it. What this binding is for is
    the *payload* crossing the socket, not the slot arithmetic, which
    ``tests/wire/test_server_delivery.py`` owns and drives directly; so this admits
    unconditionally and records nothing.
    """

    def claim(self, device: str | None) -> bool:
        """Admit every claimant."""
        del device
        return True

    def release(self, device: str | None) -> None:
        """Nothing is held, so nothing is given back."""
        del device


class ServedHub:
    """A hub on a real socket, and the clients that talk to it.

    A small harness rather than a fixture body, because three fixtures below need
    the same three things — bind, serve, tear down — and a hub that outlived its
    test would leave a socket behind for the next one to connect to.
    """

    def __init__(self, backing: AssistantEngine, path: Path, *, max_frame_bytes: int) -> None:
        self.backing = backing
        self.path = path
        self._limits = ConnectionLimits(
            max_frame_bytes=max_frame_bytes, read_timeout=_PATIENT, build="test"
        )
        self._server: asyncio.Server | None = None
        #: How many connections this hub has accepted.
        #:
        #: **The instrument for "before any I/O"**, and the only one that really
        #: says it. The shared suite's negative control is the store's read log,
        #: which is untouched whether the client refused locally *or* shipped the
        #: argument to a hub that refused it first — so over this binding that
        #: assertion is satisfied by the silently more permissive implementation
        #: ADR-0085 §9 forbids. A client that sent a frame had to open a socket to
        #: send it, and this counts that.
        self.connections = 0

    async def start(self) -> HubEngineClient:
        """Bind and begin accepting, and return a client pointed at the socket."""
        self._server = await asyncio.start_unix_server(self._serve, path=str(self.path))
        return HubEngineClient(self.path, read_timeout=_PATIENT)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        await serve_connection(
            self.backing, reader, writer, limits=self._limits, delivery=_DeliverySlots()
        )

    async def aclose(self) -> None:
        """Stop accepting and remove the socket."""
        if self._server is not None:
            self._server.close()
            with contextlib.suppress(Exception):
                await self._server.wait_closed()
        self.path.unlink(missing_ok=True)


@contextlib.asynccontextmanager
async def serving(
    backing: AssistantEngine, path: Path, *, max_frame_bytes: int = _ORDINARY_FRAME
) -> AsyncIterator[HubEngineClient]:
    """Run one hub for the body of a ``with``, yielding a client of it."""
    hub = ServedHub(backing, path, max_frame_bytes=max_frame_bytes)
    try:
        yield await hub.start()
    finally:
        await hub.aclose()


@contextlib.asynccontextmanager
async def _pending(tmp_path: Path) -> AsyncIterator[PendingCandidatesSubject]:
    """A client of a hub whose fake engine reads the injected stores at the bound."""
    memory = FakeMemoryStore(now=lambda: PENDING_AT)
    plans = FakePlanStore(now=lambda: PENDING_AT)
    backing = FakeAssistantEngine(max_payload_bytes=PENDING_LIMIT)
    backing.episode_memory = memory
    backing.plan_store = plans
    async with serving(
        backing, tmp_path / "hub.sock", max_frame_bytes=PENDING_LIMIT + ENVELOPE_RESERVE_BYTES
    ) as client:
        yield PendingCandidatesSubject(engine=client, memory=memory, plans=plans)


@contextlib.asynccontextmanager
async def _approvals(tmp_path: Path) -> AsyncIterator[ApprovalsPanelSubject]:
    """A client of a hub whose fake engine reads the injected stores, clocked there."""
    memory = FakeMemoryStore(now=lambda: APPROVALS_AT)
    plans = FakePlanStore(now=lambda: APPROVALS_AT)
    backing = FakeAssistantEngine(max_payload_bytes=APPROVALS_LIMIT)
    backing.episode_memory = memory
    backing.plan_store = plans
    backing.approval_clock = lambda: APPROVALS_AT
    async with serving(
        backing, tmp_path / "hub.sock", max_frame_bytes=APPROVALS_LIMIT + ENVELOPE_RESERVE_BYTES
    ) as client:
        yield ApprovalsPanelSubject(engine=client, plans=plans, memory=memory)


@contextlib.asynccontextmanager
async def _linked(tmp_path: Path, *, store: bool = True) -> AsyncIterator[LinkedAccountsSubject]:
    """A client of a hub whose fake engine answers from the injected identity store."""
    identities = FakeIdentityStore(configured=CONFIGURED)
    backing = FakeAssistantEngine(max_payload_bytes=LINKS_LIMIT)
    if store:
        backing.identities = identities
    async with serving(
        backing,
        tmp_path / ("hub.sock" if store else "none.sock"),
        max_frame_bytes=LINKS_LIMIT + ENVELOPE_RESERVE_BYTES,
    ) as client:
        yield LinkedAccountsSubject(engine=client, identities=identities)


@contextlib.asynccontextmanager
async def _tables(tmp_path: Path, *, store: bool = True) -> AsyncIterator[PermissionTablesSubject]:
    """A client of a hub whose fake engine answers from the injected table store."""
    tables = FakePermissionTableStore()
    identities = FakeIdentityStore()
    identities.hold_identity(GUEST)
    backing = FakeAssistantEngine(max_payload_bytes=TABLES_LIMIT)
    if store:
        backing.tables = tables
    backing.declared_tools = DECLARED
    backing.identities = identities
    async with serving(
        backing,
        tmp_path / ("tables.sock" if store else "notables.sock"),
        max_frame_bytes=TABLES_LIMIT + ENVELOPE_RESERVE_BYTES,
    ) as client:
        yield PermissionTablesSubject(engine=client, tables=tables, identities=identities)


@contextlib.asynccontextmanager
async def _domain_export(tmp_path: Path, limit: int) -> AsyncIterator[DomainExportSubject]:
    """A client of a hub whose fake engine exports from its own six stores."""
    backing = fake_domain_export(limit)
    async with serving(
        backing.engine,
        tmp_path / f"export-{limit}.sock",
        max_frame_bytes=limit + ENVELOPE_RESERVE_BYTES,
    ) as client:
        yield replace(backing, engine=client)


@contextlib.asynccontextmanager
async def _place_acts(tmp_path: Path) -> AsyncIterator[PlaceActsSubject]:
    """A client of a hub whose fake engine answers from its own store of place settings."""
    backing = fake_place_acts()
    async with serving(
        backing.engine,
        tmp_path / "places.sock",
        max_frame_bytes=PLACES_LIMIT + ENVELOPE_RESERVE_BYTES,
    ) as client:
        yield replace(backing, engine=client)


@contextlib.asynccontextmanager
async def _person_model(tmp_path: Path, *, wired: bool) -> AsyncIterator[PersonModelSubject]:
    """A client of a hub whose fake engine holds the injected stores; wired or not."""
    people, memory = person_model_stores()
    backing = FakeAssistantEngine(max_payload_bytes=PERSON_LIMIT)
    backing.episode_memory = memory
    if wired:
        backing.person_blocks = PersonBlocks(
            store=people, memory=memory, budget_chars=PERSON_BUDGET
        )
    async with serving(
        backing,
        tmp_path / ("hub.sock" if wired else "off.sock"),
        max_frame_bytes=PERSON_LIMIT + ENVELOPE_RESERVE_BYTES,
    ) as client:
        yield PersonModelSubject(engine=client, people=people, memory=memory)


class TestHubEngineClientContract(AssistantEngineContract):
    """The client, held to the shared contract over a real socket."""

    #: ADR-0084 §3: a frame the hub cannot decode into the method's declared type
    #: closes the connection with no reply, so what a caller sees is this client
    #: reporting that the hub hung up rather than the hub's own refusal. The
    #: ordering clause the suite is about is unaffected — nothing was retired,
    #: leased or minted — and the next poll opens a fresh connection and finds the
    #: entry, which is what the case goes on to assert.
    refuses_a_malformed_argument_with: ClassVar[tuple[type[BaseException], ...]] = (
        ValueError,
        HubUnavailableError,
    )

    @pytest.fixture
    async def chat_surface(self, tmp_path: Path) -> AsyncIterator[ChatSurfaceSubject]:
        """The chat space over an authenticated local socket, on a hub not answering."""
        memory = FakeMemoryStore(now=lambda: CHAT_SURFACE_AT)
        backing = FakeAssistantEngine(max_payload_bytes=CHAT_LIMIT, chat_reader=False)
        backing.episode_memory = memory
        identities = chat_identities()
        backing.identities = identities
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=CHAT_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield ChatSurfaceSubject(engine=client, memory=memory, identities=identities)

    @pytest.fixture
    async def chat_reader_surface(self, tmp_path: Path) -> AsyncIterator[ChatReaderSubject]:
        """The chat space over an authenticated local socket, on a hub that answers."""
        memory = FakeMemoryStore(now=lambda: CHAT_SURFACE_AT)
        backing = FakeAssistantEngine(max_payload_bytes=CHAT_LIMIT)
        backing.episode_memory = memory
        identities = chat_identities()
        backing.identities = identities
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=CHAT_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield ChatReaderSubject(
                engine=client, memory=memory, chat=backing.chat, identities=identities
            )

    @pytest.fixture
    async def command_viewers_subject(self, tmp_path: Path) -> AsyncIterator[CommandViewersSubject]:
        """The thirteen members over an authenticated local socket, on a fake's stores."""
        stores = command_viewers_stores()
        backing = FakeAssistantEngine(max_payload_bytes=COMMAND_VIEWERS_LIMIT)
        backing.episode_memory = stores.memory
        backing.story_store = stores.stories
        backing.person_blocks = stores.blocks
        backing.identities = stores.identities
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=COMMAND_VIEWERS_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield CommandViewersSubject(
                engine=client,
                people=stores.people,
                memory=stores.memory,
                stories=stores.stories,
                identities=stores.identities,
            )

    @pytest.fixture
    async def story_surface(self, tmp_path: Path) -> AsyncIterator[StorySurfaceSubject]:
        """The story methods over an authenticated local socket."""
        memory = FakeMemoryStore(now=lambda: STORY_SURFACE_AT)
        backing = FakeAssistantEngine(max_payload_bytes=STORY_LIMIT)
        backing.episode_memory = memory
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=STORY_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield StorySurfaceSubject(engine=client, memory=memory, stories=backing.story_store)

    @pytest.fixture
    async def episode_inspection(self, tmp_path: Path) -> AsyncIterator[EpisodeInspectionSubject]:
        """The bounded owner reads over an authenticated local socket."""
        memory = FakeMemoryStore(now=lambda: INSPECTION_AT)
        backing = FakeAssistantEngine(max_payload_bytes=INSPECTION_LIMIT)
        backing.episode_memory = memory
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=INSPECTION_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield EpisodeInspectionSubject(engine=client, memory=memory)

    @pytest.fixture
    async def pending_candidates_subject(
        self, tmp_path: Path
    ) -> AsyncIterator[PendingCandidatesSubject]:
        """The panel's read over an authenticated local socket."""
        async with _pending(tmp_path) as subject:
            yield subject

    @pytest.fixture
    async def person_model_subject(self, tmp_path: Path) -> AsyncIterator[PersonModelSubject]:
        """The panels' members over an authenticated local socket, the store wired."""
        async with _person_model(tmp_path, wired=True) as subject:
            yield subject

    @pytest.fixture
    async def person_model_off(self, tmp_path: Path) -> AsyncIterator[PersonModelSubject]:
        """The same, the hub's switch off: the client has no switch of its own."""
        async with _person_model(tmp_path, wired=False) as subject:
            yield subject

    @pytest.fixture
    async def approvals_subject(self, tmp_path: Path) -> AsyncIterator[ApprovalsPanelSubject]:
        """The panel's members over an authenticated local socket."""
        async with _approvals(tmp_path) as subject:
            yield subject

    @pytest.fixture
    async def linked_accounts_subject(self, tmp_path: Path) -> AsyncIterator[LinkedAccountsSubject]:
        """The three members over an authenticated local socket, as the hub's machine."""
        async with _linked(tmp_path) as subject:
            yield subject

    @pytest.fixture
    async def linked_accounts_storeless(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """The same, the hub holding no identity store."""
        async with _linked(tmp_path, store=False) as subject:
            yield subject.engine

    @pytest.fixture
    async def permission_tables_subject(
        self, tmp_path: Path
    ) -> AsyncIterator[PermissionTablesSubject]:
        """The five members over an authenticated local socket, as the hub's machine."""
        async with _tables(tmp_path) as subject:
            yield subject

    @pytest.fixture
    async def permission_tables_storeless(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """The same, the hub holding no table store."""
        async with _tables(tmp_path, store=False) as subject:
            yield subject.engine

    @pytest.fixture
    async def place_acts_subject(self, tmp_path: Path) -> AsyncIterator[PlaceActsSubject]:
        """The two acts over an authenticated local socket, as the hub's machine."""
        async with _place_acts(tmp_path) as subject:
            yield subject

    @pytest.fixture
    async def domain_export_subject(self, tmp_path: Path) -> AsyncIterator[DomainExportSubject]:
        """The export over an authenticated local socket, as the hub's machine."""
        async with _domain_export(tmp_path, EXPORT_LIMIT) as subject:
            yield subject

    @pytest.fixture
    async def domain_export_small(self, tmp_path: Path) -> AsyncIterator[DomainExportSubject]:
        """The same, the hub publishing the small limit."""
        async with _domain_export(tmp_path, SMALL_EXPORT_LIMIT) as subject:
            yield subject

    @pytest.fixture
    async def engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub at the ordinary contract limit."""
        async with serving(FakeAssistantEngine(), tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def tiny_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose published limit is small enough to reach.

        **The backing engine is given the same limit the hub publishes**, which is
        what makes this subject test the clause rather than half of it: the client
        refuses an oversized argument locally against the number it was told, and
        the engine refuses an oversized result against the same number one frame
        further in. If the two were configured independently the suite could pass
        with the client enforcing nothing.
        """
        backing = FakeAssistantEngine(max_payload_bytes=_TINY_LIMIT)
        async with serving(backing, tmp_path / "hub.sock", max_frame_bytes=_TINY_FRAME) as client:
            yield client

    @pytest.fixture
    async def beliefs(self, tmp_path: Path) -> AsyncIterator[BeliefSubject]:
        """A client of a hub whose engine holds the beliefs, read back over the wire."""
        backing = FakeAssistantEngine()
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield BeliefSubject(engine=client, hold=fake_belief_holder(backing))

    @pytest.fixture
    async def tiny_beliefs(self, tmp_path: Path) -> AsyncIterator[BeliefSubject]:
        """:meth:`beliefs`' subject on :meth:`tiny_engine`'s hub, for its reason."""
        backing = FakeAssistantEngine(max_payload_bytes=_BELIEF_LIMIT)
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=_BELIEF_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield BeliefSubject(engine=client, hold=fake_belief_holder(backing))

    @pytest.fixture
    async def speaking_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub holding one placed candidate.

        **This binding is the one that puts ADR-0206 §6's two members on a socket.**
        The other two exercise the clauses in one process; here ``plays`` is encoded
        into a request frame and validated against the method's own signature by
        ``wire/surface.py``, and ``spoken`` and ``spoken_rendering`` are projected
        into a result frame and reconstructed through ``NotificationDelivery``'s
        ``extra="forbid"`` validation on the way back. A member whose serialized
        spelling drifted from §6's would fail here and nowhere else.
        """
        backing = FakeAssistantEngine()
        await backing.notification_outbox.offer(SPEAKABLE_NOTIFICATION)
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def withholding_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub holding one candidate ADR-0206 §3 does not place."""
        backing = FakeAssistantEngine()
        await backing.notification_outbox.offer(UNSPEAKABLE_NOTIFICATION)
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def near_ceiling_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose own limit only a rendering bursts.

        **The limit is the hub's alone and the frame stays ordinary**, which is the
        shape ADR-0206 §6's fourth case actually has: the hub measures the whole
        projected delivery against *its* contract limit and drops the rendering, and
        what reaches the client is an ordinary delivery it has no reason to refuse.
        Narrowing the frame too would make a client-side refusal the thing under
        test, which is a different clause.
        """
        backing = FakeAssistantEngine(max_payload_bytes=near_ceiling_limit(SPEAKABLE_NOTIFICATION))
        await backing.notification_outbox.offer(SPEAKABLE_NOTIFICATION)
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def connections(self, tmp_path: Path) -> AsyncIterator[ConnectionSubject]:
        """A client of a hub, and the provisioner on the hub's side of the socket.

        **This is the binding the connection clauses were written for.** Two of
        them can only fail here: the identity's byte-for-byte crossing, which an
        ``Identifier`` annotation would have silently stripped in
        ``wire/surface.py``'s argument validation before ``wire/server.py``
        dispatched; and the local refusals, which the client owes in its own right
        so that no credential is put on a socket for a call the hub would refuse
        (ADR-0085 §9, ADR-0151 §5).

        The provisioner read here is the hub's, reached from the test process
        rather than over the wire — which is the point: a negative control has to
        be read from where the writes would have landed.
        """
        backing = FakeAssistantEngine()
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield ConnectionSubject(engine=client, provisioner=backing.connections)

    @pytest.fixture
    async def tiny_connections(self, tmp_path: Path) -> AsyncIterator[ConnectionSubject]:
        """A client of a hub whose published limit is small enough to reach.

        **The binding that proves the other two are enforcing anything.** This one
        really serialises, so it would refuse an oversized credential even if the
        clause were never implemented in-process — which is exactly why the clause
        is in the shared suite rather than here: what it catches is the *other* two
        agreeing with each other and not with this one.
        """
        backing = FakeAssistantEngine(max_payload_bytes=_TINY_LIMIT)
        async with serving(backing, tmp_path / "hub.sock", max_frame_bytes=_TINY_FRAME) as client:
            yield ConnectionSubject(engine=client, provisioner=backing.connections)

    @pytest.fixture
    async def granting_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub holding a single grantable source with a location.

        **This is the subject that makes ADR-0102 §2's argument real.** The suite's
        whitespace clause — a ``source`` differing from a held reader's name only by
        surrounding whitespace is refused rather than matched — is the one clause
        the wire implementation alone could have failed, because ``wire/surface.py``
        validates each argument against the Protocol's own annotation *before*
        ``wire/server.py`` dispatches. Had ``source`` been annotated ``Identifier``,
        that validation would have stripped the value and the hub would have matched
        it, while the in-process engine refused the same call.
        """
        backing = FakeAssistantEngine()
        backing.hold_source(_SOURCE, location="/srv/calendar.ics")
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def defective_source_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub holding a grantable source and two that are not.

        **This binding is why the clause belongs in the shared suite**: the wire is
        where an unshowable location would otherwise surface as a dropped socket
        rather than a typed answer, since ``wire/server.py`` turns an
        ``AssistantError`` into an error frame and lets anything else close the
        connection. Hub-side filtering is what keeps the value out of the encoder,
        and only a bound client proves it.
        """
        backing = FakeAssistantEngine()
        backing.hold_source(_SOURCE, location="/srv/calendar.ics")
        backing.hold_source(_UNWRITABLE_SOURCE, location=_UNWRITABLE_LOCATION)
        backing.hold_source(_NOT_CANONICAL, location="/srv/mail")
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def back_dated_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose clock steps **backwards** on every reading.

        The clock lives entirely hub-side, which is ADR-0102 §5's whole point — a
        client supplies no ``decided_at`` — so this fixture arranges the state on the
        backing engine and the client observes it through the wire like any other.
        """
        backing = FakeAssistantEngine()
        backing.hold_source(_SOURCE, location="/srv/calendar.ics")
        backing.grant_clock = backwards_clock()
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def disagreeing_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose two grant answers disagree (ADR-0139 §1).

        Arranged entirely hub-side, as it arises: the store is the hub's and a
        client has no way to put a grant in it for a source no reader declares.
        What the binding proves is that the disagreement survives the wire — that
        ``standing_grants`` carries a record whose source is absent from the
        enumeration, rather than being filtered on its way out.
        """
        backing = FakeAssistantEngine()
        backing.hold_source(_SOURCE, location="/srv/calendar.ics")
        backing.hold_grant(_UNHELD_SOURCE, scope=(GrantScope.INGEST,))
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield client

    @pytest.fixture
    async def overfull_granting_engine(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a tiny-framed hub whose live set does not fit the frame.

        **ADR-0139 §8 requires this case against the wire implementation as well**,
        and this is why: the refusal has to arrive as a typed error frame a client
        renders as a refusal. An unmeasured result here would be a set too large for
        the frame, which the transport turns into a dropped connection rather than
        into an answer — a client left unable to distinguish "too big to say" from
        "the hub went away", which is the same failure the no-paging clause refuses
        one layer down.
        """
        backing = FakeAssistantEngine(max_payload_bytes=_TINY_LIMIT)
        for index in range(_OVERFULL_GRANTS):
            backing.hold_grant(f"source-{index}", scope=(GrantScope.NOTIFY,))
        async with serving(backing, tmp_path / "hub.sock", max_frame_bytes=_TINY_FRAME) as client:
            yield client

    @pytest.fixture
    async def derived_placement(self, tmp_path: Path) -> AsyncIterator[DerivedPlacementSubject]:
        """A client of a hub holding a belief the derivation placed (ADR-0217 §3).

        Arranged hub-side and acted on over the wire, which is what this binding adds:
        the refusal ADR-0217 §7 states is a **returned placement** rather than an error,
        so it has to survive the round trip as a value. An implementation that reduced
        it to an error at the boundary would leave a client unable to tell a declined
        act from a failed one, which is the outcome §7 rejects a raise for.
        """
        backing = FakeAssistantEngine()
        held = backing.hold(
            "rec-derived",
            content="the user's consultant said the merger is off",
            placement=Placement(
                reach=PeopleSet.owner(),
                set_by=PlacementSetter.DERIVED,
                set_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
            ),
        )
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield DerivedPlacementSubject(engine=client, record_id=held.id)

    @pytest.fixture
    async def decisions(self, tmp_path: Path) -> AsyncIterator[DecisionSubject]:
        """A client of a hub whose engine reads a seeded trail, and that trail.

        Arranged entirely hub-side, as it arises: the trail is the hub's and a
        client has no way to put a ruling in one — ADR-0186 §4 refuses a promoted
        ``record`` precisely so that it cannot. The trail is read from the test
        process rather than over the wire, which is what makes it a negative
        control: §3's refusals must happen **before a frame is sent**, and only a
        log read from where the read would have landed says so.
        """
        trail = await seeded_trail()
        backing = FakeAssistantEngine()
        backing.trail = trail
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield DecisionSubject(engine=client, trail=trail)

    @pytest.fixture
    async def unordered_decisions(self, tmp_path: Path) -> AsyncIterator[DecisionSubject]:
        """A client of a hub whose trail hands back an unordered ``export``.

        **What this binding proves is that the sort happens hub-side**, where
        ADR-0186 §2 puts it, rather than in whichever implementation the suite
        happened to reach first. A client that sorted a relayed export of its own
        would pass the in-process bindings' version of this case and would still be
        wrong: the artifact a second consumer of the same hub reads is the one the
        engine produced.
        """
        trail = await seeded_trail(ordered_export=False)
        backing = FakeAssistantEngine()
        backing.trail = trail
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield DecisionSubject(engine=client, trail=trail)

    @pytest.fixture
    async def overfull_decisions(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose published limit the whole trail exceeds.

        **The binding that proves the other two are enforcing anything.** This one
        really serialises, so the frame is the bound rather than an in-process
        measurement of a payload nobody will encode — and the hub publishes the same
        number the backing engine measures against, so the refusal the client
        renders is the refusal the engine made.
        """
        trail = await seeded_trail(
            rows=tuple((f"d-{index}", index) for index in range(_OVERFULL_DECISIONS))
        )
        backing = FakeAssistantEngine(max_payload_bytes=_DECISION_LIMIT)
        backing.trail = trail
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=_DECISION_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield client

    @pytest.fixture
    async def reads(self, tmp_path: Path) -> AsyncIterator[ReadSubject]:
        """A client of a hub whose engine reads a seeded read trail, and that trail.

        Arranged hub-side on :attr:`decisions`' terms, and here it is not even a
        refusal that keeps a client out of the store: ADR-0186 §10's pair is two
        reads and no writer, because a read row is authored on the seam that gated
        it (ADR-0185 §5). The trail is read from the test process rather than over
        the wire, which is what makes it a negative control: §3's refusals must
        happen **before a frame is sent**, and only a log read from where the read
        would have landed says so.
        """
        trail = await seeded_read_trail()
        backing = FakeAssistantEngine()
        backing.reads = trail
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield ReadSubject(engine=client, trail=trail)

    @pytest.fixture
    async def invocations(self, tmp_path: Path) -> AsyncIterator[InvocationSubject]:
        """A client of a hub whose engine reads a seeded invocation trail, and that trail.

        Arranged entirely hub-side on :attr:`decisions`' terms, and it arises that
        way for a reason of ADR-0192's own: a client has no way to put an
        invocation row in one either, because both appends are on
        ``InvocationLedger`` behind the tool seam and ``open_invocations`` is
        deliberately unpromoted. The trail is read from the test process rather than
        over the wire, which is what makes it a negative control: §4's refusals must
        happen **before a frame is sent**, and only a log read from where the read
        would have landed says so.
        """
        trail = await seeded_invocation_trail()
        backing = FakeAssistantEngine()
        backing.trail = trail
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield InvocationSubject(engine=client, trail=trail)

    @pytest.fixture
    async def spending(self, tmp_path: Path) -> AsyncIterator[SpendSubject]:
        """A client of a hub whose engine reads a ledger with a zero ceiling.

        Arranged entirely hub-side on :attr:`invocations`' terms, and for a reason
        of ADR-0194's own: a client has no way to configure a ceiling or append a
        row either, the settings being the composition root's and both appends
        sitting behind the tool seam. The zero ceiling makes the wire the thing
        under test — ADR-0194 §11 requires that value to survive the round trip as
        the bytes ``"0"``, and a codec normalising it would be invisible at every
        other value.
        """
        ledger = await seeded_spend_ledger(
            day_ceiling=SPEND_ZERO_CEILING, month_ceiling=SPEND_ZERO_CEILING
        )
        backing = FakeAssistantEngine()
        backing.trail = ledger
        backing.spend = ledger
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield SpendSubject(engine=client, ledger=ledger)

    @pytest.fixture
    async def unconfigured_spending(self, tmp_path: Path) -> AsyncIterator[SpendSubject]:
        """A client of a hub whose engine reads a ledger with no currency configured."""
        ledger = await seeded_spend_ledger(currency=None)
        backing = FakeAssistantEngine()
        backing.trail = ledger
        backing.spend = ledger
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield SpendSubject(engine=client, ledger=ledger)

    @pytest.fixture
    async def indeterminate_spending(self, tmp_path: Path) -> AsyncIterator[SpendSubject]:
        """A client of a hub whose ledger holds an open claim, day ceiling only."""
        ledger = await seeded_spend_ledger(day_ceiling=Decimal("10"), open_claim=True)
        backing = FakeAssistantEngine()
        backing.trail = ledger
        backing.spend = ledger
        async with serving(backing, tmp_path / "hub.sock") as client:
            yield SpendSubject(engine=client, ledger=ledger)

    @pytest.fixture
    async def overfull_spending(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose published limit the pair of totals exceeds."""
        ledger = await seeded_spend_ledger()
        backing = FakeAssistantEngine(max_payload_bytes=_SPEND_LIMIT)
        backing.trail = ledger
        backing.spend = ledger
        # The **hub's** frame limit stays legal while the backing engine's payload
        # limit is the small one: ADR-0085 §8c's refusal is measured where the value
        # is produced, and it arrives here as a typed error frame. A frame size below
        # ADR-0085 §8d's floor is refused at the handshake, so it could not be the
        # instrument even if it were the tidier one.
        async with serving(backing, tmp_path / "hub.sock", max_frame_bytes=MIN_FRAME_BYTES) as (
            client
        ):
            yield client

    @pytest.fixture
    async def overfull_invocations(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose published limit the whole invocation trail exceeds.

        :attr:`overfull_decisions`' binding, one row kind over: this one really
        serialises, so the frame is the bound rather than an in-process measurement,
        and the hub publishes the same number the backing engine measures against.
        """
        trail = await seeded_invocation_trail(rows=overfull_invocation_rows())
        backing = FakeAssistantEngine(max_payload_bytes=_INVOCATION_LIMIT)
        backing.trail = trail
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=_INVOCATION_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield client

    @pytest.fixture
    async def overfull_reads(self, tmp_path: Path) -> AsyncIterator[AssistantEngine]:
        """A client of a hub whose published limit the whole read trail exceeds.

        :attr:`overfull_decisions`' binding, one store over: this one really
        serialises, so the frame is the bound rather than an in-process measurement,
        and the hub publishes the same number the backing engine measures against.
        """
        trail = await seeded_read_trail(
            rows=tuple((f"r-{index}", index) for index in range(_OVERFULL_READS))
        )
        backing = FakeAssistantEngine(max_payload_bytes=_TINY_LIMIT)
        backing.reads = trail
        async with serving(
            backing,
            tmp_path / "hub.sock",
            max_frame_bytes=_TINY_LIMIT + ENVELOPE_RESERVE_BYTES,
        ) as client:
            yield client


@pytest.mark.parametrize("bad", [0, -1, 2**63, True, 1.5, "1", None], ids=str)
async def test_a_malformed_invocation_limit_never_opens_a_socket(
    tmp_path: Path, bad: object
) -> None:
    """ADR-0192 §4: ``limit`` is refused "locally and before any I/O", at this client.

    **The case the shared suite cannot express**, and the reason is worth stating
    rather than leaving to be rediscovered. That suite's negative control is the
    store's read log, and over this binding the log is empty either way: a client
    that shipped ``limit=0`` down the socket would meet a hub whose engine refuses
    it before touching the trail, so the shared assertion passes for exactly the
    silently more permissive implementation ADR-0085 §9 forbids and ADR-0192 §4
    names again in its own terms.

    What says *locally* over a real transport is that **no connection was ever
    accepted**. The client connects lazily, on its first call, so a frame it wanted
    to send would have opened one — and :attr:`ServedHub.connections` counts that
    from the accepting side, where a client cannot be mistaken about it.

    Run over every value ADR-0192 §9 enumerates — a ``bool``, a non-integer, zero, a
    negative and ``2**63`` — because the refusals are two different guards and only
    the type one is reached by three of them.
    """
    hub = ServedHub(FakeAssistantEngine(), tmp_path / "hub.sock", max_frame_bytes=_ORDINARY_FRAME)
    client = await hub.start()
    try:
        with pytest.raises((TypeError, ValueError)):
            # The wrong *type* is half the point of the case, so the annotation is
            # deliberately violated here.
            await client.recent_invocations(limit=bad)  # type: ignore[arg-type]

        assert hub.connections == 0, "the refusal was not local: a frame reached the hub"
    finally:
        await hub.aclose()
