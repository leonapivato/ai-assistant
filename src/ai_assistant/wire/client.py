"""The client: an ``AssistantEngine`` whose implementation is a socket.

This is the **second implementation** ADR-0042 §1's revisit trigger named — "a
remote engine" — and it is why the surface is a Protocol at all. An adapter holding
one of these and an adapter holding the in-process
:class:`~ai_assistant.orchestration.engine.Engine` run the same code, which is what
"hub and spokes" means (ADR-0084 §5). The shared conformance suite is what makes
that a fact rather than an intention.

**It is stateless, by decision rather than by description** (ADR-0084 §7). Under a
resident hub a continuation token *could* outlive a command — the engine lives on —
and the client nonetheless does not persist one. "A client that cached tokens would
behave differently depending on whether the hub happened to restart between two commands, and 'it
works unless something invisible happened' is the opposite of legible."

**One connection per call**, which falls out of that statelessness rather than
being a separate choice. ADR-0084 §3 makes a connection serial — "a connection
carries one outstanding request at a time" — and notes that closing is the cheap
answer to a violation precisely because "the client is stateless (§7), so
reconnecting costs it nothing". Taking that literally buys three things: the
handshake's published frame size is never stale, two concurrent calls cannot
interleave on one stream, and there is no session for a hub restart to invalidate.
It costs two extra frames on a Unix socket per call, which is not a figure a CLI
can measure.

**A closed door is an instruction, never a fallback** (ADR-0084 §9). When nothing
is listening the client raises
:class:`~ai_assistant.wire.errors.HubUnavailableError` naming the socket path and
how to start the hub. It does not spawn the hub (ruling 3) and does not build an
in-process engine (ruling 5) — the latter now also mechanically impossible, since
``interfaces`` may no longer import ``app``.

**One call may read many frames, and that is the largest single cost ADR-0173
carries** (§11). :meth:`HubClient._call` writes one frame and reads exactly one;
:meth:`HubClient._stream_call` reads until a terminal frame, checking **every**
frame's correlation id rather than only the last, and resolving the union it hands
back by frame kind rather than by inspecting a payload (ADR-0173 §4). The connection
is still one per call and still serial — there is one *request* — and closing the
iterator is what hangs it up, which is why the contract states that obligation on
the caller rather than leaving it to be discovered.

**Two transports, one client** (ADR-0124 §1). Everything above holds on the remote
transport too, so :class:`HubClient` carries it and the two concrete clients differ
in exactly one method: how a connection is opened, who is authenticated on the
other end, and what the connect frame carries. That is also the whole of what
ADR-0124 §9 needs to be true — "the remote listener adds no member to the connect
exchange, changes no frame's encoding, and changes no method's arguments or
results" — and it is why ``PROTOCOL_VERSION`` does not move for the hop. The remote
half lives in :mod:`ai_assistant.wire.remote`.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import Collection
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.channel_validation import snapshot
from ai_assistant.core.device_context import current_acting_for
from ai_assistant.core.episode_encoding import check_detail, check_list
from ai_assistant.core.streams import closing_stream
from ai_assistant.core.types import (
    DEFAULT_PAGE_SIZE,
    Account,
    CallKind,
    ChatStreamChunk,
    EpisodeChunk,
    EpisodePage,
    ProcessingStatus,
    RowThreshold,
    Sureness,
    Viewers,
    approval_choice,
    chat_conversation_ids,
    check_chat_cursor,
    check_chat_position,
    check_story_page,
    checked_chat_devices,
    connection_spelling,
    describe_untrusted,
    group_members,
    identity_kind,
    lowering_level,
    named_domain,
    person_model_lists,
    place_viewers_arguments,
    profile_field,
    profile_value,
    provider_entity,
    secret_value,
    stamp_may_be_stored,
    story_members,
    story_move_members,
    story_note_ids,
    story_note_text,
    user_message,
)
from ai_assistant.wire import envelope as env
from ai_assistant.wire.codec import (
    ENVELOPE_RESERVE_BYTES,
    arguments_object,
    check_payload,
    grant_scope,
    identifier,
    non_blank_text,
    page_argument,
    positive_page_argument,
    project,
    usable_identity,
)
from ai_assistant.wire.errors import (
    ConnectionClosedError,
    HubUnavailableError,
    ProtocolError,
    raise_from_payload,
)
from ai_assistant.wire.framing import read_frame, write_frame
from ai_assistant.wire.peer import check_peer_is_self
from ai_assistant.wire.surface import chunk_adapter, return_adapter, terminal_adapter

if TYPE_CHECKING:
    import socket
    from collections.abc import AsyncIterator, Mapping, Sequence
    from datetime import timedelta
    from pathlib import Path

    from ai_assistant.core.types import (
        ActivationStop,
        ApprovalChoice,
        ApprovalPanel,
        ApprovalPanelTap,
        Belief,
        BeliefBand,
        BeliefSummary,
        ChannelIdentity,
        ChannelInput,
        ChannelResult,
        ChatChanges,
        ChatDevice,
        ChatStreamEnd,
        ConnectedAccount,
        ConnectionAct,
        ConversationDigest,
        ConversationSummary,
        DomainExportResult,
        EncodableText,
        GrantableSource,
        GrantScope,
        HeldNotification,
        Identifier,
        KindTable,
        LinkedAccount,
        LinkWrite,
        LowerLinkResult,
        MemoryKind,
        MessageReceipt,
        NonBlankEncodableText,
        NotificationDelivery,
        NotificationPreferences,
        PendingCandidate,
        PermissionDecision,
        PersonModelEdit,
        PersonModelList,
        PersonModelView,
        Placement,
        PlaceView,
        ProfileChange,
        ProfileField,
        RecordedInvocation,
        RecordHome,
        RowChange,
        SecretValue,
        SourceGrant,
        SourceReadRecord,
        SpendTotal,
        SpokenAudioFormat,
        SpokenReply,
        StoryHeader,
        StoryLogPage,
        StoryMember,
        StoryNoteId,
        StoryNoteOutcome,
        StoryOutcome,
        StoryPage,
        StoryStanding,
        StorySummaryView,
        StoryView,
        TranscriptPage,
        Unknown,
        UserMessage,
        WithdrawLoweringResult,
    )

#: The free-form name the connect frame carries, for the hub's logs (ADR-0084 §2).
DEFAULT_CLIENT_NAME: Final[str] = "assistant-cli"

#: How much of a frame the handshake may take before the hub is treated as stalled.
#: A ceiling on the *bootstrap* only: a response to a request is bounded by the
#: call's own semantics, not by a transport figure (:func:`read_frame`).
_HANDSHAKE_FRAME_BYTES: Final[int] = 64 * 1024


@dataclass(frozen=True, slots=True)
class Opened:
    """A connection a transport has opened, with the connect frame it will send.

    The one thing the two transports do not share, handed back as a value so that
    each of them decides its own order in local variables. That matters for exactly
    one member: ADR-0125 §3 puts the credential's single authorised unwrap
    "immediately before encoding the connect frame's credential member, and nowhere
    else", so the payload is built by whoever holds the secret rather than passed to
    a shared method as a plaintext argument.

    Attributes:
        reader: The open connection's reader.
        writer: Its writer. Whoever receives this owns hanging it up.
        connect_payload: The connect frame's members, already bounded by
            :func:`~ai_assistant.wire.envelope.connect_payload`.
    """

    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    connect_payload: dict[str, Any]


class HubClient:
    """Everything a client of the promoted surface does once it has a connection.

    Every method the promoted surface declares — the set
    :data:`~ai_assistant.wire.surface.METHODS` reads off
    :class:`~ai_assistant.core.protocols.AssistantEngine` rather than a count
    written here — plus the request/reply exchange, the handshake and the frame
    limits, all of which ADR-0124 §9 requires to be *identical* on both transports,
    since the hop "adds no member to the connect exchange, changes no frame's
    encoding, and changes no method's arguments or results".

    A subclass supplies :meth:`_open`, which is where the two differ: a Unix socket
    and a peer-credential check (:class:`HubEngineClient`, ADR-0084 §1), or an
    overlay address, an identity the local agent attests and a credential from the
    keyring (:class:`~ai_assistant.wire.remote.RemoteHubEngineClient`, ADR-0124 §4,
    §7).
    """

    def __init__(
        self,
        *,
        read_timeout: timedelta,
        client_name: str = DEFAULT_CLIENT_NAME,
    ) -> None:
        """Prepare a client. Nothing is opened here.

        The first connection is made by the first call, or by :meth:`probe`. A
        constructor that connected would make "is the hub up" a question asked at a
        moment no command chose.

        Args:
            read_timeout: How long a frame's body may stall before the connection
                is abandoned.
            client_name: The free-form identifier the connect frame carries.
        """
        self._read_timeout = read_timeout
        self._client_name = client_name

    @property
    def where(self) -> str:
        """How this client's destination reads in a message.

        Returns:
            The socket path or the overlay address and port.
        """
        raise NotImplementedError

    async def _open(self) -> Opened:
        """Open a connection, authenticate the hub, and build the connect frame.

        Returns:
            The connection and the frame to send on it.

        Raises:
            HubUnavailableError: If there is nothing to connect to.
            TransportError: If the hub on the other end is not one this client may
                talk to. Nothing has been sent at that point, which is the direction
                both ADR-0084 §1 and ADR-0124 §4 fix.
        """
        raise NotImplementedError

    async def probe(self) -> None:
        """Connect, handshake and hang up, so a closed door is reported early.

        A command that is about to render a prompt should learn that the hub is
        down *before* it does anything else, which is ADR-0084 §9's legibility rule
        at the adapter's own boundary. It is a separate method rather than
        constructor behaviour because the failure belongs to the command, not to
        holding a reference.

        Raises:
            HubUnavailableError: If nothing is listening.
            ProtocolError: On a version mismatch, or a hub running as another user.
        """
        reader, writer, _limit = await self._connect()
        await hang_up(writer)
        del reader

    # --- the promoted surface's methods ------------------------------------

    async def receive(
        self,
        input: ChannelInput,  # noqa: A002 — ADR-0274 §4 names the public parameter
        *,
        reply: SpokenReply | None,
        timeout: timedelta,  # noqa: ASYNC109 — relayed operation budget
    ) -> ChannelResult:
        """Process a channel input on the authenticated hub (ADR-0274 §9).

        Every combination but an event with text and no reply is refused here, before
        any I/O, as the engine refuses it (ADR-0293 §11, ADR-0313 §4:1).
        """
        supplied, capability = snapshot(input, reply)
        return await self._call(  # type: ignore[no-any-return]  # reflected result adapter
            "receive",
            input=supplied,
            reply=capability,
            timeout=timeout,
        )

    async def _stream_call(
        self, method: str, payload: dict[str, object], *, idle: timedelta | None = None
    ) -> AsyncIterator[Any]:
        """Read one streamed exchange: chunk frames, then one terminal frame.

        The order is :meth:`_call`'s, with the last step turned into a loop:
        connect and handshake, measure the arguments against the limit the hub
        published, send, then read frames until one of them is terminal.

        **Every frame's correlation id is checked, not just the first.** ADR-0084
        §3's mismatch rule is a rule about *frames*, and a stream is the first
        exchange on this transport where a desynchronisation could hide behind a
        frame that is not the last — so it is checked on each, and a mismatch is
        still the unrepairable state §3 makes it.

        **The union is resolved by frame kind and never by inspecting a payload**
        (ADR-0173 §4), so the kind stays the single discriminator §2 makes it.

        **The result is measured on this side too**, chunk and terminal alike:
        ADR-0173 §11 restates ADR-0085 §8c for a method with no single result, and
        the clause binds both halves so a client is never silently less capable than
        the engine it stands in for.

        ``idle`` is the change stream's: where it passes with no frame, the stream is
        hung up and :class:`_StreamIdleError` raised, so the caller can reopen it
        (ADR-0298 §7:13). ``None`` waits as long as the hub works, as a reply does.
        """
        relayed_for = _outbound_name()
        reader, writer, limit = await self._connect()
        try:
            check_payload(payload, max_bytes=limit, subject=f"the arguments to {method}()")
            correlation = str(uuid.uuid4())
            await write_frame(
                writer,
                env.encode_envelope(
                    env.Envelope(
                        kind=env.FrameKind.REQUEST,
                        id=correlation,
                        payload=payload,
                        method=method,
                        acting_for=relayed_for,
                    )
                ),
                max_frame_bytes=limit + ENVELOPE_RESERVE_BYTES,
            )
            while True:
                try:
                    async with asyncio.timeout(None if idle is None else idle.total_seconds()):
                        reply = await self._read(
                            reader,
                            limit=limit + ENVELOPE_RESERVE_BYTES,
                            idle=None,
                            expecting=method,
                        )
                except TimeoutError as exc:
                    msg = f"{method}() carried no frame for {idle}"
                    raise _StreamIdleError(msg) from exc
                if reply.id != correlation:
                    msg = (
                        f"the hub answered with correlation id {reply.id!r} while "
                        f"{correlation!r} was outstanding; a desynchronised stream cannot be "
                        f"repaired by guessing"
                    )
                    raise ProtocolError(msg)
                if reply.kind is env.FrameKind.ERROR:
                    _raise_reply_error(reply.payload)
                if reply.kind is env.FrameKind.CHUNK:
                    chunk = _validated(chunk_adapter(method), reply, method=method)
                    check_payload(chunk, max_bytes=limit, subject=f"a chunk from {method}()")
                    yield chunk
                    continue
                if reply.kind is not env.FrameKind.RESULT:
                    msg = f"the hub answered a request with a {reply.kind.value} frame"
                    raise ProtocolError(msg)
                result = _validated(terminal_adapter(method), reply, method=method)
                check_payload(result, max_bytes=limit, subject=f"the result of {method}()")
                yield result
                return
        finally:
            await hang_up(writer)

    async def stop_activation(self, activation_id: Identifier, /) -> ActivationStop:
        """Relay a stop of one running activation (ADR-0297 §5).

        **The client relays and decides nothing**: whether the activation was
        running, had ended or was never known is a fact about the hub's own process,
        the only place the running activations are held (ADR-0297 §3:1).

        Args:
            activation_id: The activation to stop, as the conversation's current state
                named it.

        Returns:
            Which of ADR-0297 §5's three answers the hub reached.

        Raises:
            ValueError: If ``activation_id`` is not an identifier, refused here before
                anything is sent, as the engine refuses it (ADR-0085 §9).
        """
        named = identifier(activation_id, name="activation_id")
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "stop_activation", activation_id=named
        )

    async def episodes(
        self,
        *,
        channel: ChannelIdentity | None = None,
        status: ProcessingStatus | None = None,
        cursor: NonBlankEncodableText | None = None,
        limit: int = 50,
    ) -> EpisodePage:
        """Read live episode summaries in descending capture order (ADR-0275)."""
        selected_channel, selected_status, _ = check_list(channel, status, cursor, limit)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "episodes", channel=selected_channel, status=selected_status, cursor=cursor, limit=limit
        )

    async def episode_chunk(
        self,
        episode_id: EncodableText,
        *,
        version: NonBlankEncodableText | None = None,
        offset: int = 0,
        max_bytes: int = 65536,
    ) -> EpisodeChunk | None:
        """Read canonical episode bytes, preserving the exact address (ADR-0275)."""
        check_detail(episode_id, version, offset, max_bytes)
        if version is not None and offset > 0:
            # Length is a live fact, so validate it through a version-checked
            # read before sending an offset the engine could reject as ValueError.
            # The wire carries only AssistantError subclasses. No content cache
            # survives this call; the requested chunk still rereads the record.
            first: EpisodeChunk | None = await self._call(
                "episode_chunk",
                _bound_payload=arguments_object(
                    episode_id=episode_id, version=version, offset=offset, max_bytes=max_bytes
                ),
                episode_id=episode_id,
                version=version,
                offset=0,
                max_bytes=1,
            )
            if first is None:
                return None
            if offset > first.total_bytes:
                raise ValueError("episode offset exceeds its current detail length")
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "episode_chunk",
            episode_id=episode_id,
            version=version,
            offset=offset,
            max_bytes=max_bytes,
        )

    # --- stories (ADR-0289 §4) ---------------------------------------------
    #
    # Each argument is refused here as the engine would refuse it, before any frame
    # is written: the wire carries only ``AssistantError`` subclasses, so a
    # ``ValueError`` raised on the hub would reach this caller as a closed connection
    # rather than as the refusal both implementations owe. Each write sends the viewers
    # the caller names, and nothing in their place (ADR-0443 §6:3): whether they stand
    # is the hub's, which refuses with ``StartLevelRefusedError``.

    async def create_story(
        self, members: Sequence[StoryMember], *, viewers: Viewers
    ) -> StoryOutcome:
        """Create a story holding ``members``, as the owner (ADR-0289 §§3-4)."""
        named = story_members(members)
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "create_story", members=named, viewers=chosen
        )

    async def link_story(
        self, story_id: Identifier, members: Sequence[StoryMember], *, viewers: Viewers
    ) -> StoryOutcome:
        """Add ``members`` to a story, as the owner (ADR-0289 §§3-4)."""
        target = identifier(story_id, name="story_id")
        named = story_members(members)
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "link_story", story_id=target, members=named, viewers=chosen
        )

    async def unlink_story(
        self, story_id: Identifier, members: Sequence[StoryMember], *, viewers: Viewers
    ) -> StoryOutcome:
        """Remove ``members`` from a story, as the owner (ADR-0289 §§3-4)."""
        target = identifier(story_id, name="story_id")
        named = story_members(members)
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "unlink_story", story_id=target, members=named, viewers=chosen
        )

    async def merge_stories(
        self, story_id: Identifier, into: Identifier, *, viewers: Viewers
    ) -> StoryOutcome:
        """Merge story ``story_id`` into story ``into``, as the owner (ADR-0289 §§3-4)."""
        absorbed = identifier(story_id, name="story_id")
        target = identifier(into, name="into")
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "merge_stories", story_id=absorbed, into=target, viewers=chosen
        )

    async def split_story(
        self,
        story_id: Identifier,
        members: Sequence[StoryMember],
        *,
        notes: Sequence[StoryNoteId] = (),
        viewers: Viewers,
    ) -> StoryOutcome:
        """Split ``members`` off a story into a new one, with the notes named (ADR-0303 §10:1)."""
        source = identifier(story_id, name="story_id")
        named = story_members(members)
        going = story_note_ids(notes)
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "split_story", story_id=source, members=named, notes=going, viewers=chosen
        )

    async def story(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryView | None:
        """Read a page of a story's members, resolved (ADR-0289 §4)."""
        target = identifier(story_id, name="story_id")
        check_story_page(cursor, limit)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "story", story_id=target, cursor=cursor, limit=limit
        )

    async def story_log(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryLogPage | None:
        """Read a page of a story's change log, oldest first (ADR-0289 §4)."""
        target = identifier(story_id, name="story_id")
        check_story_page(cursor, limit)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "story_log", story_id=target, cursor=cursor, limit=limit
        )

    async def stories(
        self, *, cursor: int | None = None, limit: int = DEFAULT_PAGE_SIZE
    ) -> StoryPage:
        """Read a page of every story, newest first (ADR-0289 §4)."""
        check_story_page(cursor, limit)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "stories", cursor=cursor, limit=limit
        )

    async def activation_stories(self, activation_id: Identifier) -> tuple[StoryHeader, ...]:
        """Read the stories an activation belongs to directly, newest first (ADR-0289 §4)."""
        named = identifier(activation_id, name="activation_id")
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "activation_stories", activation_id=named
        )

    # --- the story commands (ADR-0300 §8) -----------------------------------
    #
    # Refused here as the engine refuses them, before any frame is written, for the
    # reason the story methods above give.

    async def story_summary(self, story_id: Identifier) -> StorySummaryView | None:
        """Read a story's summary as the owner is shown it (ADR-0300 §8:3, §11)."""
        target = identifier(story_id, name="story_id")
        return await self._call("story_summary", story_id=target)  # type: ignore[no-any-return]

    async def story_standing(self, story_id: Identifier) -> StoryStanding | None:
        """Read where a story's matter stands, worked out for the owner (ADR-0300 §8:1)."""
        target = identifier(story_id, name="story_id")
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "story_standing", story_id=target
        )

    async def add_story_note(
        self, story_id: Identifier, text: str, *, viewers: Viewers
    ) -> StoryNoteOutcome:
        """Add a note to a story, written by the owner (ADR-0300 §8:3)."""
        target = identifier(story_id, name="story_id")
        written = story_note_text(text)
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "add_story_note", story_id=target, text=written, viewers=chosen
        )

    async def move_story_members(
        self,
        story_id: Identifier,
        to: Identifier,
        members: Sequence[StoryMember] = (),
        *,
        notes: Sequence[StoryNoteId] = (),
        viewers: Viewers,
    ) -> StoryOutcome:
        """Move activation members, notes, or both, between stories (ADR-0304 §9)."""
        source = identifier(story_id, name="story_id")
        target = identifier(to, name="to")
        named = story_move_members(source, target, members)
        going = story_note_ids(notes)
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "move_story_members",
            story_id=source,
            to=target,
            members=named,
            notes=going,
            viewers=chosen,
        )

    async def beliefs(
        self,
        *,
        bands: Sequence[BeliefBand] | None = None,
        kinds: Sequence[MemoryKind] | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> tuple[BeliefSummary, ...]:
        """One page of the memories held about the user (ADR-0328 §11:2, ADR-0074 §6).

        **The filters are materialised here, before the first ``await``**
        (ADR-0085 §3d): a caller that mutates the sequence it passed cannot change
        which page it gets. ``None`` and empty stay different — ``None`` selects
        every band, or memories alone, and an empty sequence selects nothing.

        Args:
            bands: Which bands to include, or ``None`` for every one.
            kinds: Which kinds to include, or ``None`` for memories alone.
            limit: How many records this page holds.
            offset: How many to skip.

        Returns:
            The page.
        """
        snapshot_bands = None if bands is None else tuple(bands)
        snapshot_kinds = None if kinds is None else tuple(kinds)
        page_argument(limit, name="limit")
        page_argument(offset, name="offset")
        return await self._call(  # type: ignore[no-any-return]
            "beliefs", bands=snapshot_bands, kinds=snapshot_kinds, limit=limit, offset=offset
        )

    async def belief(self, record_id: Identifier) -> Belief | None:
        """One memory in full, with its supports resolved, or an episode (ADR-0328 §15:2).

        Args:
            record_id: Which record.

        Returns:
            The belief, or ``None`` if nothing is held under that id.
        """
        named = identifier(record_id, name="record_id")
        return await self._call("belief", record_id=named)  # type: ignore[no-any-return]

    async def forget(self, record_id: Identifier) -> bool:
        """Destroy one belief.

        Args:
            record_id: Which record.

        Returns:
            Whether anything was held to destroy.
        """
        named = identifier(record_id, name="record_id")
        return await self._call("forget", record_id=named)  # type: ignore[no-any-return]

    async def pending_candidates(self) -> tuple[PendingCandidate, ...]:
        """The candidates the observer has not yet processed (ADR-0329 §18:2).

        **No local refusal to add**, the method taking no argument. The hub answers
        none while ``remember`` writes memories under ADR-0328 §13's interim, which
        is the hub's switch and no setting of this client's.

        Returns:
            The pending candidates, the most recent episode's first.
        """
        return await self._call("pending_candidates")  # type: ignore[no-any-return]

    # --- the hub page's approvals panel (ADR-0361 §4:6-§4:9, §8:4) ---------
    #
    # Both are the person's own, and neither names a person: on the hub page the person
    # is established by the device being admitted under ADR-0124 (§4:8). Both sit in the
    # route table's command row, so a device without the command role is refused by the
    # hub before dispatch, and nothing is read or marked.

    async def approvals(self, *, limit: int = DEFAULT_PAGE_SIZE) -> ApprovalPanel:
        """The person's requests, as the hub page's approvals panel shows them (§4:6).

        Args:
            limit: The most entries each of the two lists holds, refused here when
                malformed, as the engine refuses it (ADR-0085 §9).

        Returns:
            The panel: the pending requests and the most recently answered or expired.
        """
        page_argument(limit, name="limit")
        return await self._call("approvals", limit=limit)  # type: ignore[no-any-return]

    async def tap_approval(
        self, request_id: Identifier, /, *, choice: ApprovalChoice
    ) -> ApprovalPanelTap:
        """Relay the panel's tap on one request (ADR-0361 §4:7-§4:9).

        **The client relays and decides nothing**: which tap landed first, on the panel
        or the card, is the hub's store's to say.

        Args:
            request_id: The request, by the id :meth:`approvals` read.
            choice: Approve or Deny.

        Returns:
            What the tap came to, and the request as the panel now shows it.

        Raises:
            ValueError: If ``request_id`` is not an identifier, or ``choice`` is neither
                Approve nor Deny, refused here before anything is sent (ADR-0085 §9).
        """
        named = identifier(request_id, name="request_id")
        chosen = approval_choice(choice)
        return await self._call(  # type: ignore[no-any-return]
            "tap_approval", request_id=named, choice=chosen
        )

    # --- the owner's linked accounts (ADR-0373 §2 to §5) -------------------
    #
    # The client relays and decides nothing: which links stand, each one's level, and
    # every outcome are the hub's (§3:2). Each id is refused blank or unwritable here and
    # stripped, and a level that is neither weak nor Unknown refused (ADR-0417 §5:5),
    # before the socket is opened (ADR-0085 §9, ADR-0373 §2:7). Each sits in the route
    # table's command row, so a device without the command role is refused by the hub
    # before dispatch (§4:2).

    async def linked_accounts(self) -> tuple[LinkedAccount, ...]:
        """Every link to the owner's identity, with its level (ADR-0373 §2:2, §3).

        Returns:
            The entries, as the hub listed them, never truncated.
        """
        return await self._call("linked_accounts")  # type: ignore[no-any-return]

    async def lower_link(
        self, link_id: Identifier, *, level: Sureness | Unknown
    ) -> LowerLinkResult:
        """Lower one of the owner's links to weak or Unknown, by the owner's act.

        ADR-0373 §2:3, §2:4; ADR-0417 §5:5.

        Args:
            link_id: The link, by the id :meth:`linked_accounts` shows.
            level: What to lower it to: ``Sureness.WEAK`` or ``UNKNOWN``.

        Returns:
            What the hub did.

        Raises:
            ValueError: If ``link_id`` is not an identifier, or ``level`` is neither
                ``weak`` nor Unknown, refused here before anything is sent.
        """
        named = identifier(link_id, name="link_id")
        lowered = lowering_level(level)
        return await self._call(  # type: ignore[no-any-return]
            "lower_link", link_id=named, level=lowered
        )

    async def withdraw_lowering(self, lowering_id: Identifier) -> WithdrawLoweringResult:
        """Withdraw a lowering on one of the owner's links (ADR-0373 §2:6).

        Args:
            lowering_id: The lowering, by the id :meth:`linked_accounts` shows.

        Returns:
            What the hub did.

        Raises:
            ValueError: If ``lowering_id`` is not an identifier, refused here before
                anything is sent.
        """
        named = identifier(lowering_id, name="lowering_id")
        return await self._call(  # type: ignore[no-any-return]
            "withdraw_lowering", lowering_id=named
        )

    # --- providers and trust marks (ADR-0420 §8:8, §8:12) --------------------------
    #
    # The client relays and decides nothing but each argument's form, refused here before
    # the socket is opened as the engine refuses it (ADR-0085 §9); every outcome and
    # refusal is the hub's. Each sits in the route table's command row.

    async def create_entity(self) -> LinkWrite:
        """Relay the owner's minting of an entity (ADR-0420 §8:8).

        Returns:
            What the hub did.
        """
        return await self._call("create_entity")  # type: ignore[no-any-return]

    async def create_person(self, accounts: Collection[Account]) -> LinkWrite:
        """Relay the owner's making of a person with no access (ADR-0429 §3:4).

        Args:
            accounts: The person's accounts, each an email address or a Telegram account.

        Returns:
            What the hub did.

        Raises:
            ValueError: If ``accounts`` is malformed (ADR-0429 §3:2), refused here.
        """
        held = _person_accounts(accounts)
        return await self._call("create_person", accounts=held)  # type: ignore[no-any-return]

    async def link_entity(self, entity_id: Identifier, connection: str) -> LinkWrite:
        """Relay the owner's tying a held connection's account to an entity (§8:8).

        Args:
            entity_id: The entity, by its identifier.
            connection: The connection, as ADR-0376 §2:4 spells one.

        Returns:
            What the hub did.

        Raises:
            ValueError: If ``entity_id`` is not an entity's or is the hub's, or
                ``connection`` is not a connection's spelling, refused here.
        """
        entity = provider_entity(entity_id)
        named = connection_spelling(connection)
        return await self._call(  # type: ignore[no-any-return]
            "link_entity", entity_id=entity, connection=named
        )

    async def set_group_members(self, group_id: Identifier, members: Sequence[str]) -> LinkWrite:
        """Relay the owner's setting of a group's members (ADR-0420 §8:8, §8:9).

        Args:
            group_id: The group, by its identifier.
            members: Its members from now on, persons and entities.

        Returns:
            What the hub did.

        Raises:
            ValueError: If ``group_id`` names no group, or a member is no person's or
                entity's, refused here.
        """
        group, named = group_members(group_id, members)
        return await self._call(  # type: ignore[no-any-return]
            "set_group_members", group_id=group, members=named
        )

    async def mark_trusted(self, entity_id: Identifier) -> LinkWrite:
        """Relay the owner's trust mark on an entity (ADR-0420 §8:12).

        Args:
            entity_id: The entity, by its identifier.

        Returns:
            What the hub did.

        Raises:
            ValueError: If ``entity_id`` is not an entity's or is the hub's, refused here.
        """
        entity = provider_entity(entity_id)
        return await self._call("mark_trusted", entity_id=entity)  # type: ignore[no-any-return]

    async def withdraw_trust(self, entity_id: Identifier) -> LinkWrite:
        """Relay the owner's withdrawal of a trust mark on an entity (ADR-0420 §8:12).

        Args:
            entity_id: The entity, by its identifier.

        Returns:
            What the hub did.

        Raises:
            ValueError: If ``entity_id`` is not an entity's or is the hub's, refused here.
        """
        entity = provider_entity(entity_id)
        return await self._call("withdraw_trust", entity_id=entity)  # type: ignore[no-any-return]

    # --- the owner's permission tables (ADR-0418 §9) -----------------------------
    #
    # The client relays and decides nothing: which tables are held, and every outcome and
    # refusal, ``unknown_kind`` and ``unknown_speaker`` among them, are the hub's (§9:3).
    # A kind that is not one, a speaker that is not an identifier of ADR-0417 §3:1's
    # scheme, and a threshold that is not ``weak``, ``normal`` or ``confirmed`` are refused
    # here before the socket is opened, as the engine refuses them (ADR-0085 §9). Each sits
    # in the route table's command row, so a device without the command role is refused by
    # the hub before dispatch (§9:4). ``set_kind_audience`` is relayed the same way
    # (ADR-0444 §4:1), its ``unknown_viewer`` the hub's too, an audience that is not viewers
    # a write may store refused here.

    async def permission_tables(self) -> tuple[KindTable, ...]:
        """Every held kind's table, with its standing rows (ADR-0418 §9:2).

        Returns:
            The tables, as the hub listed them, never truncated.
        """
        return await self._call("permission_tables")  # type: ignore[no-any-return]

    async def add_row(self, *, kind: CallKind, speaker: Identifier) -> RowChange:
        """Make a row naming ``speaker`` on ``kind``, by the owner's act (§9:3).

        Raises:
            ValueError: If an argument is malformed, refused here before anything is sent.
        """
        return await self._call(  # type: ignore[no-any-return]
            "add_row", kind=_row_kind(kind), speaker=_row_speaker(speaker)
        )

    async def set_row_threshold(
        self, *, kind: CallKind, speaker: Identifier, threshold: Sureness
    ) -> RowChange:
        """Replace ``speaker``'s row on ``kind`` by one at ``threshold`` (§9:3).

        Raises:
            ValueError: If an argument is malformed, refused here before anything is sent.
        """
        return await self._call(  # type: ignore[no-any-return]
            "set_row_threshold",
            kind=_row_kind(kind),
            speaker=_row_speaker(speaker),
            threshold=_row_threshold(threshold, name="threshold"),
        )

    async def remove_row(self, *, kind: CallKind, speaker: Identifier) -> RowChange:
        """Remove ``speaker``'s standing row on ``kind``, by the owner's act (§9:3).

        Raises:
            ValueError: If an argument is malformed, refused here before anything is sent.
        """
        return await self._call(  # type: ignore[no-any-return]
            "remove_row", kind=_row_kind(kind), speaker=_row_speaker(speaker)
        )

    async def set_default_rows(
        self, *, kind: CallKind, unknown_may: bool, default_threshold: Sureness | None = None
    ) -> RowChange:
        """Set ``kind``'s default row and whether Unknown may, together (§9:3).

        Raises:
            ValueError: If an argument is malformed, refused here before anything is sent.
        """
        may: object = unknown_may
        if not isinstance(may, bool):
            msg = f"unknown_may must be a bool, got {describe_untrusted(may)}"
            raise ValueError(msg)
        return await self._call(  # type: ignore[no-any-return]
            "set_default_rows",
            kind=_row_kind(kind),
            default_threshold=None
            if default_threshold is None
            else _row_threshold(default_threshold, name="default_threshold"),
            unknown_may=may,
        )

    async def set_kind_audience(self, *, kind: CallKind, audience: Viewers) -> RowChange:
        """Set ``kind``'s stated audience, by the owner's act (ADR-0420 §3:9, ADR-0444 §4).

        Raises:
            ValueError: If an argument is malformed, refused here before anything is sent.
        """
        return await self._call(  # type: ignore[no-any-return]
            "set_kind_audience", kind=_row_kind(kind), audience=_kind_audience(audience)
        )

    # --- the person model, for the panels (ADR-0338 §8:1-§8:3) -------------
    #
    # Each id is refused blank or unwritable here and sent **verbatim** (ADR-0338
    # §10:4), and ``set_profile_field``'s field and value are refused here as the hub
    # refuses them, before the socket is opened (ADR-0085 §9). Whether the hub keeps a
    # person model is the hub's switch: where it is off, the hub answers each with
    # ``PersonModelOffError``. Each sits in the route table's command row, so a device
    # without the command role is refused by the hub before dispatch (§8:3).

    async def person_model(
        self,
        person_id: NonBlankEncodableText,
        *,
        lists: Sequence[PersonModelList] | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> PersonModelView | None:
        """One person's model, as the About you panel shows it (ADR-0338 §8:1).

        Args:
            person_id: The person, by id.
            lists: The lists the page fills, or ``None`` for every one.
            limit: How many entries each list's page holds at most.
            offset: How many of each list's entries to skip.

        Returns:
            Their model, or ``None`` where the hub holds no such person.
        """
        named = non_blank_text(person_id, name="person_id")
        selected = person_model_lists(lists)
        page_argument(limit, name="limit")
        page_argument(offset, name="offset")
        return await self._call(  # type: ignore[no-any-return]
            "person_model", person_id=named, lists=selected, limit=limit, offset=offset
        )

    async def profile_changes(
        self,
        person_id: NonBlankEncodableText,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> tuple[ProfileChange, ...]:
        """One page of a person's change log, the most recent first (ADR-0338 §3:5).

        Args:
            person_id: Whose log.
            limit: How many entries the page holds at most.
            offset: How many of the most recent to skip.

        Returns:
            The page.
        """
        named = non_blank_text(person_id, name="person_id")
        page_argument(limit, name="limit")
        page_argument(offset, name="offset")
        return await self._call(  # type: ignore[no-any-return]
            "profile_changes", person_id=named, limit=limit, offset=offset
        )

    async def set_profile_field(
        self,
        person_id: NonBlankEncodableText,
        *,
        field: ProfileField,
        value: EncodableText | None = None,
        viewers: Viewers,
    ) -> PersonModelEdit:
        """Set or clear one of a person's fields, on the panel (ADR-0338 §3).

        Args:
            person_id: Whose field.
            field: Which field.
            value: Its new value, or ``None`` to clear it.
            viewers: The viewers the command names (ADR-0443 §5), required.

        Returns:
            The hub's store's write.
        """
        named = non_blank_text(person_id, name="person_id")
        which = profile_field(field)
        held = profile_value(value)
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]
            "set_profile_field", person_id=named, field=which, value=held, viewers=chosen
        )

    async def pin_memory(
        self,
        person_id: NonBlankEncodableText,
        *,
        memory_id: NonBlankEncodableText,
        viewers: Viewers,
    ) -> PersonModelEdit:
        """Pin a memory, through the hub's one checked pin (ADR-0338 §4:2, §6:3).

        Args:
            person_id: Whose pin.
            memory_id: The memory, by id.
            viewers: The viewers the command names (ADR-0443 §5), required.

        Returns:
            The refusal before any write, or the store's write.
        """
        named, other = _person_ids(person_id, memory_id, name="memory_id")
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]
            "pin_memory", person_id=named, memory_id=other, viewers=chosen
        )

    async def unpin_memory(
        self,
        person_id: NonBlankEncodableText,
        *,
        memory_id: NonBlankEncodableText,
        viewers: Viewers,
    ) -> PersonModelEdit:
        """Unpin a memory, erasing nothing (ADR-0338 §4:7).

        Args:
            person_id: Whose pins.
            memory_id: The memory, by id.
            viewers: The viewers the command names (ADR-0443 §5), required.

        Returns:
            The store's write.
        """
        named, other = _person_ids(person_id, memory_id, name="memory_id")
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]
            "unpin_memory", person_id=named, memory_id=other, viewers=chosen
        )

    async def remove_style_mark(
        self,
        person_id: NonBlankEncodableText,
        *,
        mark_id: NonBlankEncodableText,
        viewers: Viewers,
    ) -> PersonModelEdit:
        """Remove a style mark (ADR-0338 §5:3).

        Args:
            person_id: Whose mark.
            mark_id: The mark, by id.
            viewers: The viewers the command names (ADR-0443 §5), required.

        Returns:
            The store's write.
        """
        named, other = _person_ids(person_id, mark_id, name="mark_id")
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]
            "remove_style_mark", person_id=named, mark_id=other, viewers=chosen
        )

    async def accept_person_suggestion(
        self,
        person_id: NonBlankEncodableText,
        *,
        suggestion_id: NonBlankEncodableText,
        viewers: Viewers,
    ) -> PersonModelEdit:
        """Accept a pending suggestion (ADR-0338 §8:8, §9:2, §9:5).

        Args:
            person_id: Whose.
            suggestion_id: The suggestion, by id.
            viewers: The viewers the command names (ADR-0443 §5), required.

        Returns:
            The store's write, or a pin suggestion's refusal before any write.
        """
        named, other = _person_ids(person_id, suggestion_id, name="suggestion_id")
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]
            "accept_person_suggestion", person_id=named, suggestion_id=other, viewers=chosen
        )

    async def dismiss_person_suggestion(
        self,
        person_id: NonBlankEncodableText,
        *,
        suggestion_id: NonBlankEncodableText,
        viewers: Viewers,
    ) -> PersonModelEdit:
        """Dismiss a pending suggestion (ADR-0338 §9:2, §12).

        Args:
            person_id: Whose.
            suggestion_id: The suggestion, by id.
            viewers: The viewers the command names (ADR-0443 §5), required.

        Returns:
            The store's write.
        """
        named, other = _person_ids(person_id, suggestion_id, name="suggestion_id")
        chosen = _command_viewers(viewers)
        return await self._call(  # type: ignore[no-any-return]
            "dismiss_person_suggestion", person_id=named, suggestion_id=other, viewers=chosen
        )

    async def unguard(self, record_id: Identifier) -> Placement | None:
        """Let one belief be spoken to anyone again (ADR-0217 §7).

        The placement that comes back is the record's **after** the act, so a hub
        that declined the widening — the setter is ``DERIVED``, and ADR-0204 §5's
        closing prohibition is not lifted by an act — answers with that placement
        rather than with an error, and a surface reads its reach and setter to say
        why nothing moved.

        Args:
            record_id: Which record.

        Returns:
            The placement it carries after the act, or ``None`` if nothing is held
            under that id.
        """
        named = identifier(record_id, name="record_id")
        return await self._call("unguard", record_id=named)  # type: ignore[no-any-return]

    async def notifications(
        self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> tuple[HeldNotification, ...]:
        """One page of the notifications the assistant is holding, oldest first.

        Args:
            limit: How many notifications this page holds.
            offset: How many to skip.

        Returns:
            The page.
        """
        return await self._page("notifications", limit=limit, offset=offset)  # type: ignore[no-any-return]

    async def dismiss_notification(self, notification_id: Identifier) -> bool:
        """Dispose of one notification without destroying it.

        Args:
            notification_id: Which notification.

        Returns:
            Whether an actionable notification was dismissed.
        """
        named = identifier(notification_id, name="notification_id")
        return await self._call("dismiss_notification", notification_id=named)  # type: ignore[no-any-return]

    async def forget_notification(self, notification_id: Identifier) -> bool:
        """Destroy one notification.

        Args:
            notification_id: Which notification.

        Returns:
            Whether anything was held to destroy.
        """
        named = identifier(notification_id, name="notification_id")
        return await self._call("forget_notification", notification_id=named)  # type: ignore[no-any-return]

    async def notification_preferences(self) -> NotificationPreferences:
        """The three standing settings that tune proactive contact.

        Returns:
            The settings in force, defaulted where the user has set nothing.
        """
        return await self._call("notification_preferences")  # type: ignore[no-any-return]

    async def set_notification_preferences(
        self, preferences: NotificationPreferences
    ) -> NotificationPreferences:
        """Write the standing settings, and re-arm what the change reaches.

        **The whole value goes over, not one field**, which is the contract's own
        shape rather than this client's — as is the last-write-wins it implies
        (see the Protocol).

        Args:
            preferences: The settings to hold from now on.

        Returns:
            The settings now in force, as the hub holds them.
        """
        return await self._call("set_notification_preferences", preferences=preferences)  # type: ignore[no-any-return]

    async def next_notification(
        self,
        *,
        acknowledging: Identifier | None = None,
        plays: tuple[SpokenAudioFormat, ...] = (),
        budget: timedelta,
    ) -> NotificationDelivery | None:
        """Park on the hub until a notification is due, or ``budget`` elapses.

        ADR-0131 §1's long poll, from the device's side. **This client already
        satisfies §2's isolation rule by construction**: :meth:`_call` opens a
        connection of its own for every call and hangs up in its ``finally``, so a
        poll never shares a connection with an ordinary request and a caller
        wanting a session while polling gets the second connection §2 requires
        without asking for one. A client that pooled connections would have to
        earn that back with a rule; this one cannot break it.

        **Nothing about the read deadline changes for a parked poll**, and that is
        also not new: :meth:`_read` already passes ``idle=None`` while a request is
        outstanding, because the hub is not idle while it is working. What
        ``hub_read_timeout`` still bounds is a *stalled frame* — bytes that started
        and stopped — which is the fault it was written for and is orthogonal to an
        answer that is legitimately late.

        Args:
            acknowledging: The ``delivery_id`` this device is confirming, or
                ``None``. Naming a superseded or unknown one is accepted and does
                nothing, so a device that reconnected may acknowledge blindly.
            plays: What this caller can render, in preference order (ADR-0206 §1).
                Empty — the default — asks for no rendering, so a device that
                cannot play audio omits it and this poll behaves exactly as it did
                before that ADR. Refused by the hub where it names something that
                is not a format, and refused **before** the acknowledgement is
                applied, so a poll carrying one retires nothing.
            budget: How long the hub may hold the request. Zero is an immediate
                poll. A value outside the hub's range comes back as
                :class:`~ai_assistant.core.errors.NotificationBudgetError`,
                reconstructed here from the hub's own refusal rather than guessed
                at locally — the ceiling is the hub's figure and this client is not
                told it. It bounds the hub's **waiting** and nothing else
                (ADR-0135 §3), so a poll that renders answers later than ``budget``
                — which is why nothing about the read deadline is derived from it.

        Returns:
            The notification to show and the token that retires it, or ``None``
            where the budget elapsed with nothing waiting. Where ``plays`` asked
            for a rendering, ``spoken`` carries it and ``spoken_rendering`` says
            why it is there or is not (ADR-0206 §6).
        """
        named = None if acknowledging is None else identifier(acknowledging, name="acknowledging")
        return await self._call(  # type: ignore[no-any-return]
            "next_notification", acknowledging=named, plays=plays, budget=budget
        )

    async def recent_conversations(
        self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> tuple[ConversationSummary, ...]:
        """One page of conversations, most recently active first.

        Args:
            limit: How many conversations this page holds.
            offset: How many to skip.

        Returns:
            The page.
        """
        return await self._page("recent_conversations", limit=limit, offset=offset)  # type: ignore[no-any-return]

    async def conversation(self, conversation_id: Identifier) -> ConversationDigest | None:
        """One conversation's digest.

        Args:
            conversation_id: Which conversation.

        Returns:
            The digest, or ``None`` if no such conversation is held.
        """
        named = identifier(conversation_id, name="conversation_id")
        return await self._call("conversation", conversation_id=named)  # type: ignore[no-any-return]

    async def forget_conversation(self, conversation_id: Identifier) -> bool:
        """Forget the episodes on a conversation's place, and leave it (ADR-0293 §2:4).

        Args:
            conversation_id: Which conversation.

        Returns:
            Whether an episode was forgotten.
        """
        named = identifier(conversation_id, name="conversation_id")
        return await self._call(  # type: ignore[no-any-return]
            "forget_conversation", conversation_id=named
        )

    # --- the chat space: acts in the medium and its reads (ADR-0293 §11) ----
    #
    # Each argument is refused here as the engine would refuse it, before any frame
    # is written: the wire carries only ``AssistantError`` subclasses, so a
    # ``ValueError`` raised on the hub would reach this caller as a closed connection
    # rather than as the refusal both implementations owe.

    async def start_conversation(self) -> ConversationSummary:
        """Start an empty conversation, shown on "my devices" (ADR-0293 §2:1)."""
        return await self._call("start_conversation")  # type: ignore[no-any-return]

    async def my_devices(self) -> tuple[ChatDevice, ...]:
        """Read "my devices" (ADR-0293 §3:1)."""
        return await self._call("my_devices")  # type: ignore[no-any-return]

    async def set_my_devices(self, devices: Sequence[ChatDevice]) -> bool:
        """Replace "my devices" (ADR-0293 §3:1)."""
        held = checked_chat_devices(devices)
        return await self._call("set_my_devices", devices=held)  # type: ignore[no-any-return]

    async def set_conversation_devices(
        self, conversation_id: Identifier, *, devices: Sequence[ChatDevice]
    ) -> bool:
        """Choose one conversation's devices (ADR-0293 §3:3)."""
        named = identifier(conversation_id, name="conversation_id")
        held = checked_chat_devices(devices)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "set_conversation_devices", conversation_id=named, devices=held
        )

    async def write_message(
        self, conversation_id: Identifier, *, message: UserMessage
    ) -> MessageReceipt:
        """Write the user's message, and answer *received* (ADR-0293 §4)."""
        named = identifier(conversation_id, name="conversation_id")
        sent = user_message(message)
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "write_message", conversation_id=named, message=sent
        )

    async def composing(self, conversation_id: Identifier) -> None:
        """Say the person is typing into a conversation's composer (ADR-0332 §5:9)."""
        named = identifier(conversation_id, name="conversation_id")
        await self._call("composing", conversation_id=named)

    async def delete_message(self, conversation_id: Identifier, *, position: int) -> bool:
        """Delete one message, leaving its marker (ADR-0293 §5:8)."""
        named = identifier(conversation_id, name="conversation_id")
        at = check_chat_position(position, name="position")
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "delete_message", conversation_id=named, position=at
        )

    async def delete_conversation(self, conversation_id: Identifier) -> bool:
        """Delete a conversation and its transcript, forgetting nothing (ADR-0293 §2:3)."""
        named = identifier(conversation_id, name="conversation_id")
        return await self._call(  # type: ignore[no-any-return]
            "delete_conversation", conversation_id=named
        )

    async def transcript(
        self,
        conversation_id: Identifier,
        *,
        before: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> TranscriptPage | None:
        """Read a conversation's recent messages, or older ones (ADR-0293 §5:13)."""
        named = identifier(conversation_id, name="conversation_id")
        below = None if before is None else check_chat_position(before, name="before")
        page_argument(limit, name="limit")
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "transcript", conversation_id=named, before=below, limit=limit
        )

    async def chat_changes(
        self,
        *,
        after: int,
        conversation_ids: Sequence[Identifier] | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> ChatChanges:
        """Read every change to the chat space after a cursor (ADR-0293 §5:11)."""
        cursor = check_chat_cursor(after, name="after")
        named = chat_conversation_ids(conversation_ids)
        page_argument(limit, name="limit")
        return await self._call(  # type: ignore[no-any-return]  # Method adapter validates.
            "chat_changes", after=cursor, conversation_ids=named, limit=limit
        )

    def follow_chat(self, *, after: int) -> AsyncIterator[ChatStreamChunk | ChatStreamEnd]:
        """Follow the hub's change stream from a cursor (ADR-0296 §4, ADR-0298 §7).

        One streamed exchange on a connection of its own, as every call here is, read
        with the dead-peer timeout as its idle deadline: where that passes with no
        frame — the hub writes a heartbeat at least every
        :data:`~ai_assistant.wire.envelope.CHANGE_STREAM_HEARTBEAT` — the stream is
        closed and reopened with the cursor (§7:13). **The cursor is the last change
        the caller applied**: it moves past a change once the caller asks for the
        chunk after it, so a change handed over and not yet taken is asked for again.
        Every other failure is the caller's to see, as on any call.

        Returns:
            An async iterator over the stream's chunks, roles and heartbeats among
            them, ending only with the hub's ``ChatStreamEnd``. Close it to stop
            following (:func:`contextlib.aclosing`).

        Raises:
            ValueError: If ``after`` is outside ``[0, 2**63)`` — refused here,
                before any I/O.
        """
        cursor = check_chat_cursor(after, name="after")
        project(arguments_object(after=cursor))
        return self._following(cursor)

    async def _following(self, cursor: int) -> AsyncIterator[ChatStreamChunk | ChatStreamEnd]:
        """Relay one change stream, reopening it from the cursor when it goes quiet."""
        while True:
            opened = self._stream_call(
                "follow_chat", arguments_object(after=cursor), idle=env.CHANGE_STREAM_DEAD_PEER
            )
            try:
                async with closing_stream(opened) as values:
                    async for value in values:
                        yield value
                        if isinstance(value, ChatStreamChunk) and value.change is not None:
                            cursor = value.change.seq
                    return
            except _StreamIdleError:
                continue

    # --- the four grant operations (ADR-0102 §12 item 4) --------------------

    async def grantable_sources(self) -> tuple[GrantableSource, ...]:
        """What the user may grant, with each source's location and live grant.

        **This is the response that carries §6's disclosure**, and a client that
        cannot show the user a ``location`` may not go on to call :meth:`grant`
        (ADR-0102 §6). The obligation is the client's and the hub cannot enforce it,
        which is why it is stated here as well as on the Protocol.

        Returns:
            One entry per grantable source the hub holds.
        """
        return await self._call("grantable_sources")  # type: ignore[no-any-return]

    async def grant(
        self, source: NonBlankEncodableText, *, scope: Sequence[GrantScope]
    ) -> SourceGrant:
        """Record the user's grant of one source, hub-side.

        **``source`` is validated and *not* normalised** — the local refusal
        ADR-0085 §9 requires, in the shape ADR-0102 §2 fixes. Reaching for
        :func:`~ai_assistant.wire.codec.identifier` here would strip the value
        before it was sent and make this client accept a call the in-process engine
        refuses, which is the substitutability failure §2 rejects the ``Identifier``
        annotation for.

        ``scope`` is **materialised before the first ``await``** and refused empty,
        duplicated or naming ``INGEST``, so a caller mutating the sequence it passed
        cannot change the grant that is recorded (ADR-0065, ADR-0097 §2), and a hub
        is never sent a use a new grant may not name (ADR-0294 §4).

        Args:
            source: The reader's declared identity, sent byte for byte.
            scope: The uses this grant authorises.

        Returns:
            The grant the hub recorded.
        """
        named = non_blank_text(source, name="source")
        uses = grant_scope(scope, name="scope")
        return await self._call("grant", source=named, scope=uses)  # type: ignore[no-any-return]

    async def revoke(self, source: NonBlankEncodableText) -> SourceGrant | None:
        """Withdraw the live grant on one source, hub-side.

        No admission check is applied here or on the hub (ADR-0102 §4): a source no
        reader declares is not refused for that, it simply has no live grant. Only
        the argument validation above is local.

        Args:
            source: The source to withdraw, sent byte for byte.

        Returns:
            The revoking record the hub appended, or ``None`` where no live grant
            covered the source.
        """
        named = non_blank_text(source, name="source")
        return await self._call("revoke", source=named)  # type: ignore[no-any-return]

    async def recent_grants(self, *, limit: int = DEFAULT_PAGE_SIZE) -> tuple[SourceGrant, ...]:
        """One page of what the user granted and withdrew, newest first.

        ``limit`` is refused unless it is **strictly positive**, which is stricter
        than :meth:`questions`' page rule and is ADR-0102 §10's own clause: the
        store behind this refuses a non-positive limit, and ADR-0085 §9 forbids
        either implementation from being silently more permissive than the other.

        Args:
            limit: How many records this page holds.

        Returns:
            The page.
        """
        positive_page_argument(limit, name="limit")
        return await self._call("recent_grants", limit=limit)  # type: ignore[no-any-return]

    async def standing_grants(self) -> tuple[SourceGrant, ...]:
        """Every grant the user currently authorises, read hub-side from the store.

        **No local refusal to add**, because the method takes no argument
        (ADR-0139 §8): there is nothing to validate before the round trip, so this
        is a bare ``_call``. The refusal that matters is the hub's — a live set too
        large for the frame comes back as ``OversizedValueError`` rather than as a
        truncated set (ADR-0139 §2), and it arrives as a typed error frame like any
        other.

        Returns:
            Every live grant, whatever readers the hub currently holds. The order
            carries no meaning.
        """
        return await self._call("standing_grants")  # type: ignore[no-any-return]

    # --- the wire ----------------------------------------------------------

    async def _page(self, method: str, *, limit: int, offset: int) -> Any:
        """Refuse a malformed page argument locally, then call (ADR-0085 §9)."""
        page_argument(limit, name="limit")
        page_argument(offset, name="offset")
        return await self._call(method, limit=limit, offset=offset)

    async def _call(
        self,
        method: str,
        *,
        _bound_payload: Mapping[str, object] | None = None,
        **arguments: object,
    ) -> Any:
        """Run one request against the hub, on a connection of its own.

        The order is fixed and each step earns its place: connect and handshake
        (which is where the hub's authoritative frame size arrives), *then* measure
        the arguments against the limit the hub published (ADR-0084 §3 — "the client
        enforces the number it was told"), then send, then read the one reply.

        Args:
            method: The ``AssistantEngine`` method being called.
            _bound_payload: The original call's complete arguments when this is
                a preliminary read. Checked against the negotiated limit before
                dispatch, including when the preliminary read returns missing.
            **arguments: Its arguments, named as the Python parameters are.

        Returns:
            The result, validated into the method's declared return type.

        Raises:
            AssistantError: Whatever the hub declined the call with, reconstructed.
            OversizedValueError: If the arguments, or the result, exceed the limit
                the hub published — enforced in **both** directions, so a client is
                never silently less capable than the engine it stands in for.
            TransportError: If there is no hub, or one that broke the protocol.
        """
        payload = arguments_object(**arguments)
        if method == "receive":
            # Required nullable member: null declares an input-only channel.
            payload["reply"] = arguments["reply"]
            payload = project(payload)
        # **Projected before the socket is opened**, which is where ADR-0085 §9's
        # "refused locally, before any I/O" bites for a value that has no wire form
        # at all. ``project`` is what raises on a lone surrogate or a non-finite
        # float (ADR-0087 §2b, §2c), and running it after ``connect`` would make the
        # error a caller sees depend on whether a hub happened to be up: a
        # ``ValueError`` in-process, a ``HubUnavailableError`` over the wire, for one
        # value both implementations must refuse the same way.
        #
        # The *size* check cannot move with it, and does not need to: the limit is
        # the hub's to publish (ADR-0084 §3), so it is measured once the handshake
        # has said what it is — still locally, and still before any request frame.
        project(payload)
        if _bound_payload is not None:
            project(_bound_payload)
        relayed_for = _outbound_name()
        reader, writer, limit = await self._connect()
        try:
            if _bound_payload is not None:
                check_payload(
                    _bound_payload, max_bytes=limit, subject=f"the arguments to {method}()"
                )
            check_payload(payload, max_bytes=limit, subject=f"the arguments to {method}()")
            correlation = str(uuid.uuid4())
            await write_frame(
                writer,
                env.encode_envelope(
                    env.Envelope(
                        kind=env.FrameKind.REQUEST,
                        id=correlation,
                        payload=payload,
                        method=method,
                        acting_for=relayed_for,
                    )
                ),
                max_frame_bytes=limit + ENVELOPE_RESERVE_BYTES,
            )
            reply = await self._read(
                reader, limit=limit + ENVELOPE_RESERVE_BYTES, idle=None, expecting=method
            )
            if reply.id != correlation:
                msg = (
                    f"the hub answered with correlation id {reply.id!r} while {correlation!r} "
                    f"was outstanding; a desynchronised stream cannot be repaired by guessing"
                )
                raise ProtocolError(msg)
            if reply.kind is env.FrameKind.ERROR:
                _raise_reply_error(reply.payload)
            if reply.kind is not env.FrameKind.RESULT:
                msg = f"the hub answered a request with a {reply.kind.value} frame"
                raise ProtocolError(msg)
            result = _validated(return_adapter(method), reply, method=method)
            # ADR-0087 §7: decode, validate, **then** measure — the same value, so
            # the same bytes and the same number the hub measured. The hub has
            # already refused an oversized result; measuring here is what makes the
            # clause true of *this* implementation rather than inherited from the
            # other one.
            check_payload(result, max_bytes=limit, subject=f"the result of {method}()")
        finally:
            await hang_up(writer)
        return result

    async def _connect(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter, int]:
        """Open a connection through the transport, then complete the handshake.

        Everything after :meth:`_open` is the same exchange on both transports,
        which is ADR-0124 §9's ground for not bumping ``PROTOCOL_VERSION``: "a peer
        at version 2 on either listener exchanges exactly the frames it exchanges
        today".

        Returns:
            The reader, the writer, and the contract limit the hub published — its
            effective frame size less ADR-0085 §8b's envelope reserve.

        Raises:
            HubUnavailableError: If nothing is listening.
            TransportError: If the hub is not one this client may talk to, claims
                another protocol version, or refuses the connect frame.
        """
        opened = await self._open()
        reader, writer = opened.reader, opened.writer
        try:
            correlation = str(uuid.uuid4())
            await write_frame(
                writer,
                env.encode_envelope(
                    env.Envelope(
                        kind=env.FrameKind.CONNECT,
                        id=correlation,
                        payload=opened.connect_payload,
                    )
                ),
                max_frame_bytes=_HANDSHAKE_FRAME_BYTES,
            )
            reply = await self._read(
                reader,
                limit=_HANDSHAKE_FRAME_BYTES,
                idle=self._read_timeout,
                expecting="the handshake",
            )
            if reply.kind is env.FrameKind.ERROR:
                _raise_handshake_error(reply.payload)
            if reply.kind is not env.FrameKind.CONNECT_ACK:
                msg = f"the hub answered a connect with a {reply.kind.value} frame"
                raise ProtocolError(msg)
            version, frame_bytes = env.read_connect_ack(reply.payload)
            if version != env.PROTOCOL_VERSION:
                msg = (
                    f"this client speaks protocol version {env.PROTOCOL_VERSION} and the hub "
                    f"at {self.where} speaks version {version}; the two halves ship "
                    f"together, so upgrade whichever of the two is behind"
                )
                raise ProtocolError(msg)
        except BaseException:
            await hang_up(writer)
            raise
        return reader, writer, frame_bytes - ENVELOPE_RESERVE_BYTES

    async def _read(
        self,
        reader: asyncio.StreamReader,
        *,
        limit: int,
        idle: timedelta | None,
        expecting: str,
    ) -> env.Envelope:
        """Read one frame and decode its envelope, or say what was lost.

        ADR-0084 §3: "A close with no response is reported as what the client was
        attempting when the connection went away" — which is why ``expecting`` is
        threaded down rather than left to a generic message.
        """
        try:
            body = await read_frame(
                reader, max_frame_bytes=limit, timeout=self._read_timeout, idle_timeout=idle
            )
        except ConnectionClosedError as exc:
            msg = (
                f"the hub closed the connection while {expecting} was outstanding, without "
                f"answering; the request may or may not have been carried out"
            )
            raise HubUnavailableError(msg) from exc
        return env.decode_envelope(body)

    # --- the six connection operations (ADR-0151 §16 item 5, ADR-0325 §5:5) -
    #
    # **Each one refuses before it does anything, unless this client is on
    # ADR-0084 §1's loopback socket** (:meth:`_refuse_off_loopback`). ADR-0151 §13
    # is normative that "No lane exposes these operations over any transport other
    # than ADR-0084 §1's loopback socket — in particular not over ADR-0124's remote
    # listener — before a ratified decision rules the credential's hop from an
    # enrolled device to the hub", and ``RemoteHubEngineClient`` subclasses this
    # class — so without the guard an enrolled device would inherit five methods
    # that unwrap a Tier 0 credential and put it across an overlay network, which
    # is exactly the hop §13 refuses until it is ruled.
    #
    # **The guard is on the class rather than the methods being moved down to
    # :class:`HubEngineClient`**, and the reason is ADR-0084 §4's substitutability.
    # Moving them would leave ``RemoteHubEngineClient`` no longer satisfying
    # ``AssistantEngine`` at all — which ADR-0084 §5 and ADR-0124 §1 each rely on,
    # and which ``interfaces/cli.py`` reads directly, since ``_client_for``
    # returns whichever client configuration names as one engine. Making a
    # ratified Protocol unsatisfiable by a ratified implementation is a contract
    # change owing its own ADR; refusing an operation the transport may not carry
    # is not.
    #
    # **The refusal is the client's half only.** A client that lacks a method is
    # not a check, so ``wire/server.py`` refuses the same five on any connection
    # the remote listener admitted — §13's prohibition binds the hub as well as
    # the spoke, and a non-conforming peer is exactly what the hub half is for.
    #
    # **This weakens no clause of ADR-0124 §9**, which is about frames: "the remote
    # listener adds no member to the connect exchange, changes no frame's encoding,
    # and changes no method's arguments or results". None of those moves.

    #: Whether this transport may carry ADR-0151 §1's connection operations.
    #: ``True`` here because ADR-0084 §1's ``0600`` socket is what every disclosure
    #: argument on that surface rests on, and overridden to ``False`` on
    #: :class:`~ai_assistant.wire.remote.RemoteHubEngineClient` — where ADR-0124 §3
    #: accepts a specific, enumerated disclosure to a coordination service, and a
    #: Tier 0 credential is not on that list.
    carries_connection_operations: ClassVar[bool] = True

    def _refuse_off_loopback(self, method: str) -> None:
        """Refuse a connection operation this transport may not carry (ADR-0151 §13).

        Called as the **first** statement of each of the six, so it runs before
        the credential is revalidated, before it is unwrapped, and before any
        socket is opened. Nothing derived from the secret exists by the time this
        raises.

        Args:
            method: The operation being refused, for the message.

        Raises:
            ProtocolError: If this client's transport is not ADR-0084 §1's
                loopback socket. A transport error rather than an
                ``AssistantError``, and that is its own docstring's case — "a
                credential this transport does not carry" — because no ratified
                code in ADR-0085 §10a's vocabulary means "not on this transport",
                and inventing one would be authoring contract surface this lane
                may not author.
        """
        if self.carries_connection_operations:
            return
        msg = (
            f"{method}() is not carried on this transport. ADR-0151 §13 keeps the "
            f"connection operations on the hub's local socket until a ratified decision "
            f"rules the credential's hop from an enrolled device to the hub, so no "
            f"credential is sent from here. Run it on the machine the hub is on"
        )
        raise ProtocolError(msg)

    # **The unwrap lives in the two methods below and nowhere else** (ADR-0151 §6,
    # ADR-0124 §7's shape). ADR-0087's canonical projection is deliberately **not**
    # extended to ``SecretStr``: ``project`` is a total dispatch that ends in
    # ``TypeError`` for a type it has no form for, and ``SecretStr`` is not a
    # ``str`` subclass, so a credential that reached it fails loudly here, before
    # the socket is opened. Teaching the codec to unwrap one is refused because it
    # is general where the need is specific — it would silently encode every secret
    # any promoted value ever came to carry, removing exactly the property ADR-0125
    # §3 bought, that "a disclosure requires somebody to write the unwrapping call,
    # which makes it deliberate and reviewable rather than accidental".
    #
    # **The hazard the by-hand unwrap forecloses is invisible, which is why it is
    # written down here.** A ``TypeAdapter`` over ``SecretValue`` serialises to
    # ``"**********"``. An implementation reaching for pydantic's serialiser rather
    # than this project's own projection would send ten asterisks as the
    # credential; the hub would validate them as a well-formed ``SecretValue``, the
    # provisioner would write them into the keyring, the record would go active,
    # and **every in-process test would pass**, because the in-process engine never
    # serialises anything. The failure would surface only at the first egress call,
    # as an authentication error against a credential nobody could find a fault in
    # by inspection.

    async def connect_account(
        self, *, identity: NonBlankEncodableText, credential: SecretValue
    ) -> ConnectedAccount:
        """Connect a fresh account, hub-side, under a reference the hub mints.

        **This client takes no reference and offers no way to propose one**
        (ADR-0151 §3). Every act after the first goes through
        :meth:`connected_accounts`, which is the price of a reference the corpus
        licenses to be logged, paid deliberately.

        **The three local refusals are this client's own, not the hub's**
        (ADR-0085 §9, ADR-0151 §5). They run before the socket is opened, so a
        credential is never sent for a call the hub would refuse — which is the
        whole reason the identity's bound lives in ``core`` as one constant both
        implementations name rather than in the store alone.

        Args:
            identity: The account's user-recognisable name, sent verbatim.
            credential: The account's secret. Unwrapped **once**, immediately
                below, after being revalidated through ``secret_value``.

        Returns:
            The record the hub wrote, ``ACTIVE`` at its minted reference.

        Raises:
            ValueError: If ``identity`` is blank or unwritable, or ``credential``
                is blank, unencodable or oversized.
            UnusableIdentityError: If ``identity`` is one ADR-0149 §4 does not
                admit. **No frame is sent and no credential leaves this process.**
            OversizedValueError: If the arguments exceed the limit the hub
                published. Nothing is truncated and nothing falls back to another
                route; raising ``hub_max_frame_bytes`` is the operator's remedy
                (ADR-0151 §11).
        """
        self._refuse_off_loopback("connect_account")
        secret = secret_value(credential)
        named = non_blank_text(identity, name="identity")
        usable_identity(named, credential=secret)
        return await self._call(  # type: ignore[no-any-return]
            "connect_account", identity=named, credential=secret.get_secret_value()
        )

    async def reprovision_account(
        self,
        reference: Identifier,
        *,
        identity: NonBlankEncodableText,
        credential: SecretValue,
    ) -> ConnectedAccount:
        """Replace the credential under a reference the hub returned, hub-side.

        Args:
            reference: The connection to re-provision, validated and normalised
                here as every id argument on this surface is (ADR-0085 §3c).
            identity: The account identity for the new revision, sent verbatim.
            credential: The replacement secret, unwrapped once immediately below.

        Returns:
            The record the hub wrote, ``ACTIVE`` at the new revision.

        Raises:
            ValueError: If ``reference`` or ``identity`` is blank or unwritable,
                or ``credential`` is blank, unencodable or oversized.
            UnusableIdentityError: On :meth:`connect_account`'s terms.
            OversizedValueError: On :meth:`connect_account`'s terms.
        """
        self._refuse_off_loopback("reprovision_account")
        secret = secret_value(credential)
        handle = identifier(reference, name="reference")
        named = non_blank_text(identity, name="identity")
        usable_identity(named, credential=secret)
        return await self._call(  # type: ignore[no-any-return]
            "reprovision_account",
            reference=handle,
            identity=named,
            credential=secret.get_secret_value(),
        )

    async def connect_keyless_account(self, *, identity: NonBlankEncodableText) -> ConnectedAccount:
        """Connect a source that needs no credential, hub-side, under a minted reference.

        **This client takes no reference and no credential and offers no way to send
        either** (ADR-0325 §5:1). The identity's refusals are this client's own and
        run before the socket is opened (ADR-0325 §4:3), on
        :meth:`connect_account`'s reason. Carried on the loopback socket only, like
        the other five connection operations (ADR-0325 §5:5, ADR-0151 §13).

        Args:
            identity: The name the user gives the connection, sent verbatim.

        Returns:
            The record the hub wrote, ``ACTIVE`` at revision 1 under its minted
            reference.

        Raises:
            ValueError: If ``identity`` is blank or unwritable.
            UnusableIdentityError: If ``identity`` is one ADR-0149 §4 does not
                admit. **No frame is sent.**
            ConnectionStoreError: If the hub's one write did not return. It carries
                no reference, and the outcome is not known: read
                :meth:`connected_accounts` (ADR-0325 §3:6).
            OversizedValueError: If the argument exceeds the limit the hub
                published.
        """
        self._refuse_off_loopback("connect_keyless_account")
        named = non_blank_text(identity, name="identity")
        usable_identity(named, credential=None)
        return await self._call("connect_keyless_account", identity=named)  # type: ignore[no-any-return]

    async def disconnect_account(self, reference: Identifier) -> ConnectedAccount | None:
        """Disconnect a reference hub-side, or report that nothing was removed.

        A ``None`` says one thing — no live record was removed by this call — and
        is **not** a report of a disconnection, a confirmation that a credential
        was deleted, or a statement that the reference does not exist
        (ADR-0151 §8).

        Args:
            reference: The connection to disconnect.

        Returns:
            The live record the hub removed, or ``None``.

        Raises:
            ValueError: If ``reference`` is blank or unwritable.
            ResidualCredentialError: If the reference **is** disconnected and a
                credential deletion failed. Never rendered as a failed
                disconnection.
        """
        self._refuse_off_loopback("disconnect_account")
        named = identifier(reference, name="reference")
        return await self._call("disconnect_account", reference=named)  # type: ignore[no-any-return]

    async def connected_accounts(self) -> tuple[ConnectedAccount, ...]:
        """Every connection with a live record, read hub-side from the store.

        **Unpaged, so a bare ``_call``.** The refusal that matters is the hub's —
        a live set too large for the frame is an ``OversizedValueError`` and no set
        at all, because a truncated answer to "what is connected" is a false answer
        rather than a partial one (ADR-0151 §9).

        Returns:
            Every live record, pending ones included and carrying ``PENDING``. No
            client presents such a record as a working connection.
        """
        self._refuse_off_loopback("connected_accounts")
        return await self._call("connected_accounts")  # type: ignore[no-any-return]

    async def recent_connection_acts(
        self, *, limit: int = DEFAULT_PAGE_SIZE
    ) -> tuple[ConnectionAct, ...]:
        """One page of what was done to connections, newest first.

        ``limit`` is refused when not strictly positive, locally, on
        :meth:`recent_grants`' reason (ADR-0151 §2a).

        Args:
            limit: The most acts to return.

        Returns:
            Up to ``limit`` acts. **The order carries no timing claim** — there is
            no instant on a connection record, so a position means only where the
            store recorded the act (ADR-0151 §9).

        Raises:
            TypeError: If ``limit`` is not an integer, or is a ``bool``.
            ValueError: If ``limit`` is not in ``[1, 2**63)``.
        """
        self._refuse_off_loopback("recent_connection_acts")
        positive_page_argument(limit, name="limit")
        return await self._call("recent_connection_acts", limit=limit)  # type: ignore[no-any-return]

    # --- the audit trail's two reads (ADR-0186 §1) -------------------------
    #
    # **Hand-written here because the client is, where the server is reflected**
    # (ADR-0186 §5). ``wire/surface.py`` reads the Protocol, so ``wire/server.py``'s
    # dispatch and both adapters grow with it by construction — but every promoted
    # method is its own ``async def`` here, so a client that grew none would raise
    # ``AttributeError`` before a frame was ever sent, and §5's "both listeners
    # carry both operations" would be satisfied by a hub nothing could ask.
    # ADR-0151 §11 states the precedent in the same form, with a different number.

    async def recent_decisions(
        self, *, limit: int = DEFAULT_PAGE_SIZE
    ) -> tuple[PermissionDecision, ...]:
        """One page of what the permission layer ruled, newest first (ADR-0186 §1).

        **Not a connection method**, so no :meth:`_refuse_off_loopback` and no entry
        in ``wire/server.py``'s ``CONNECTION_METHODS`` (ADR-0186 §5). The five that
        are withheld are withheld because they carry a Tier 0 credential, and a
        ``PermissionDecision`` carries none: every class of fact one holds already
        crossed ADR-0124's hop inside a ``Confirmation``'s ``ConfirmationEgress``,
        before the old path retired both (ADR-0309 §5).

        ``limit`` is refused when it is **not strictly positive**, locally and
        before a frame is sent, on :meth:`recent_grants`' reason (ADR-0186 §3) — the
        clause ``AssistantEngineContract`` holds all three implementations to, so a
        client that shipped ``limit=0`` to the hub would be exactly the silently
        more permissive implementation ADR-0085 §9 forbids.

        Args:
            limit: How many rows this page holds.

        Returns:
            The page, newest first, ties broken by ``id`` ascending — the first
            ``limit`` rows of :meth:`export_decisions`. **The order is a claim about
            when a ruling was made and about nothing else** (ADR-0186 §2), and a
            resolution may fall outside a bounded page (§7).

        Raises:
            TypeError: If ``limit`` is not an integer, or is a ``bool``.
            ValueError: If ``limit`` is not in ``[1, 2**63)``.
        """
        positive_page_argument(limit, name="limit")
        return await self._call("recent_decisions", limit=limit)  # type: ignore[no-any-return]

    async def export_decisions(self) -> tuple[PermissionDecision, ...]:
        """The whole trail, in :meth:`recent_decisions`' order (ADR-0186 §1).

        **No local refusal to add**, because the method takes no argument — the
        shape :meth:`standing_grants` already has: there is nothing to validate
        before the round trip, so this is a bare ``_call``. The refusal that matters
        is the hub's: a trail too large for the frame comes back as an
        ``OversizedValueError`` carrying the limit and the measured size rather than
        as a truncated artifact (ADR-0186 §3), and it arrives as a typed error frame
        like any other. The remedy is ``hub_max_frame_bytes``, the number the
        connect reply already published to this client.

        Returns:
            Every recorded decision, sorted hub-side. A row whose binding records no
            origin comes back carrying an ``OriginUnrecordedBinding`` with **no**
            ``planned_with_external_content`` key under it — the union
            re-discriminates structurally at this end, so the third origin state
            survives the wire with no discriminator member and nothing transcribed
            into a wire-side schema (ADR-0186 §5, ADR-0184 §3).
        """
        return await self._call("export_decisions")  # type: ignore[no-any-return]

    # --- the read trail's two reads (ADR-0186 §10) -------------------------
    #
    # Hand-written for the pair above's reason, unchanged: the server is reflected
    # off the Protocol and this class is not, so a client that grew no methods
    # would raise ``AttributeError`` before a frame was ever sent.

    async def recent_reads(self, *, limit: int = DEFAULT_PAGE_SIZE) -> tuple[SourceReadRecord, ...]:
        """One page of what this system read from a source (ADR-0186 §10).

        **Not a connection method**, so no :meth:`_refuse_off_loopback` and no entry
        in ``wire/server.py``'s ``CONNECTION_METHODS``. That is the mechanism's own
        default rather than an ADR-0186 §5 clause inherited — §10's inheritance list
        does not name §5 — and the only decision withholding anything from the
        remote listener is ADR-0151 §13, whose ground is a **Tier 0 credential**. A
        ``SourceReadRecord`` carries none, and by ADR-0185 §10's own exclusion no
        content either: it states the source's declared identity, the use, the
        instant the grant check resolved, the outcome, the grant it ran under and
        how many items the reading carried — and nothing of what was read. ADR-0186
        §5 reaches the same conclusion for the decision pair on the same reasoning.

        ``limit`` is refused when it is **not strictly positive**, locally and
        before a frame is sent (ADR-0186 §3, §10), which is the clause
        ``AssistantEngineContract`` holds all three implementations to.

        Args:
            limit: How many rows this page holds.

        Returns:
            The page, **newest-recorded first** — the first ``limit`` rows of
            :meth:`export_reads`. Recording order and never ``checked_at``
            (ADR-0185 §6), so a position is a claim about the order the hub wrote
            rows in and about nothing else.

        Raises:
            TypeError: If ``limit`` is not an integer, or is a ``bool``.
            ValueError: If ``limit`` is not in ``[1, 2**63)``.
        """
        positive_page_argument(limit, name="limit")
        return await self._call("recent_reads", limit=limit)  # type: ignore[no-any-return]

    async def export_reads(self) -> tuple[SourceReadRecord, ...]:
        """Every read attempt the trail still holds (ADR-0186 §10).

        **No local refusal to add**, because the method takes no argument — the
        shape :meth:`export_decisions` already has.

        **What comes back is a horizon and not a history**, which is the one place
        this pair is not the decision pair's mirror (ADR-0186 §10, ADR-0185 §9).
        The hub's store prunes oldest-first at ``source_read_trail_max_rows``, so
        this reconstructs every attempt **still held**; ADR-0004 §6's export right
        is satisfied to that extent and no further. A caller composing this with
        :meth:`export_decisions` states that horizon on the artifact's face:
        presenting a pruned half and an unpruned half as one record would claim a
        completeness half of it does not have.

        Returns:
            Every record still held, newest-recorded first, reversed hub-side.

        Raises:
            OversizedValueError: Raised by the hub, and arriving as a typed error
                frame, if the whole trail exceeds the contract limit — never a
                truncated artifact (ADR-0186 §3). The remedies are
                ``hub_max_frame_bytes``, the number the connect reply already
                published to this client, and the horizon setting itself.
        """
        return await self._call("export_reads")  # type: ignore[no-any-return]

    # --- the trail's two invocation reads (ADR-0192 §4) --------------------
    #
    # Hand-written for the two pairs above's reason, unchanged: the server is
    # reflected off the Protocol and this class is not.

    async def recent_invocations(
        self, *, limit: int = DEFAULT_PAGE_SIZE
    ) -> tuple[RecordedInvocation, ...]:
        """One page of what this system did on an authorisation (ADR-0192 §4).

        **Not a connection method**, so no :meth:`_refuse_off_loopback` and no entry
        in ``wire/server.py``'s ``CONNECTION_METHODS``. That is the mechanism's own
        default, and the only decision withholding anything from the remote listener
        is ADR-0151 §13, whose ground is a **Tier 0 credential**. A
        :class:`~ai_assistant.core.types.RecordedInvocation` carries none, and by
        ADR-0192 §2's own exclusion no content either: the row restates nothing its
        decision fixes, carries no argument value, no payload, no output, no failure
        message and no digest of any of them, and the join adds a tool identifier, a
        capability and a boolean that every ``recent_decisions`` row already crosses
        this hop carrying.

        ``limit`` is refused when it is **not strictly positive**, locally and
        before a frame is sent (ADR-0192 §4), which is the clause
        ``AssistantEngineContract`` holds all three implementations to — a client
        shipping ``limit=0`` to the hub would be exactly the silently more
        permissive implementation ADR-0085 §9 forbids.

        Args:
            limit: How many rows this page holds.

        Returns:
            The page, newest first, ties broken by the row's ``id`` ascending — the
            first ``limit`` rows of :meth:`export_invocations`. **A row is an act
            begun on an authorisation and never a statement that the tool callable
            was entered** (ADR-0192 §4), one attempt is up to two rows, and the
            absence of either half from a bounded page is a fact about the page.

        Raises:
            TypeError: If ``limit`` is not an integer, or is a ``bool``.
            ValueError: If ``limit`` is not in ``[1, 2**63)``.
        """
        positive_page_argument(limit, name="limit")
        return await self._call("recent_invocations", limit=limit)  # type: ignore[no-any-return]

    async def export_invocations(self) -> tuple[RecordedInvocation, ...]:
        """Every invocation row the trail holds (ADR-0192 §4).

        **No local refusal to add**, because the method takes no argument — the
        shape :meth:`export_decisions` already has. This is the read discharging
        ADR-0004 §6's portability obligation for **this row kind**; the decision
        export discharges it for the decision rows and, after ADR-0192 §2, for those
        alone, so a caller wanting the whole trail composes the two.

        **Unlike ``export_reads`` this store prunes nothing**, so what comes back is
        a history rather than a horizon (#108).

        Returns:
            Every invocation row, sorted hub-side, joined hub-side.

        Raises:
            OversizedValueError: Raised by the hub, and arriving as a typed error
                frame, if the whole trail exceeds the contract limit — never a
                truncated artifact (ADR-0192 §4). The remedy is
                ``hub_max_frame_bytes``, the number the connect reply already
                published to this client.
        """
        return await self._call("export_invocations")  # type: ignore[no-any-return]

    async def export_domain(self, domain: RecordHome, /) -> DomainExportResult:
        """Relay an export of one domain, whole (ADR-0385 §6).

        **The client relays and decides nothing** but the argument's form: whether the
        domain is one an owner's act may name, and everything read, is the hub's. The
        result crosses whole, as one frame, or the hub refuses it with
        ``OversizedValueError`` (§6:7, §6:10).

        Args:
            domain: The domain to export.

        Returns:
            What the hub did, with the export where it made one.

        Raises:
            ValueError: If ``domain`` is not a well-formed home, refused here before
                anything is sent, as the engine refuses it (ADR-0085 §9).
        """
        named = named_domain(domain)
        return await self._call("export_domain", domain=named)  # type: ignore[no-any-return]

    async def places(self) -> tuple[PlaceView, ...]:
        """Relay the owner's listing of places (ADR-0420 §8).

        **The client relays and decides nothing**: which places there are, and each one's
        audience, carrier and starting viewers, are the hub's.

        Returns:
            Each place, once, ordered by its place string.
        """
        return await self._call("places")  # type: ignore[no-any-return]

    async def set_starting_viewers(self, place: str, *, viewers: Viewers) -> PlaceView:
        """Relay the owner's setting of one place's starting viewers (ADR-0420 §8:1).

        **The client decides nothing** but the arguments' form: whether the hub has the
        place, and whether the viewers cover its audience with its carrier, are the hub's,
        which refuses with ``StartLevelRefusedError``.

        Args:
            place: The place, by its place string.
            viewers: Its starting viewers.

        Returns:
            The place as now held.

        Raises:
            ValueError: If ``place`` is not a place string, or ``viewers`` are not viewers
                a write may store, refused here before anything is sent, as the engine
                refuses them (ADR-0085 §9).
        """
        named, checked = place_viewers_arguments(place, viewers)
        return await self._call(  # type: ignore[no-any-return]
            "set_starting_viewers", place=named, viewers=checked
        )

    async def set_place_audience(self, place: str, *, audience: Viewers) -> PlaceView:
        """Relay the owner's setting of one place's audience (ADR-0420 §8:1).

        **The client decides nothing** but the arguments' form, as
        :meth:`set_starting_viewers` says.

        Args:
            place: The place, by its place string.
            audience: Its audience.

        Returns:
            The place as now held.

        Raises:
            ValueError: If ``place`` is not a place string, or ``audience`` is not viewers
                a write may store, refused here before anything is sent.
        """
        named, checked = place_viewers_arguments(place, audience)
        return await self._call(  # type: ignore[no-any-return]
            "set_place_audience", place=named, audience=checked
        )

    async def spend_totals(self) -> tuple[SpendTotal, ...]:
        """What each calendar period has cost, in ``SpendPeriod``'s fixed order.

        **No local refusal to add**, the method taking no argument — the shape
        ``export_decisions`` already has. Both entries come back whatever is
        configured, and each carries the bounds ADR-0194 §1's rule computed **in the
        hub's zone**, with the offsets in force at those two instants. A renderer
        prints each bound from the value's own offset: this client resolves no zone,
        reads no ``tzdata`` and consults no configuration of its own, which is what
        lets it render a value a hub on a different zone database computed
        correctly (ADR-0194 §5, §6).

        Returns:
            Exactly two totals, computed hub-side from one clock read and one row
            snapshot.

        Raises:
            SpendUndeterminedError: Raised by the hub, and arriving as a typed error
                frame, where the ledger could not produce the values at all. An
                indeterminate *period* is not that case and comes back as a value.
            HubUnavailableError: If no hub is listening, or the connection goes away
                mid-request. **Unwrapped, and never translated** to
                ``SpendUndeterminedError`` (ADR-0194 §6): a connection that was not
                there is not one of the six grounds §4 enumerates, and reporting it
                as one would tell a user their spend is indeterminate when the truth
                is that there is no hub.
            ProtocolError: On a malformed or truncated reply, likewise unwrapped.
            OversizedValueError: Raised by the hub if the pair exceeds the contract
                limit.
        """
        return await self._call("spend_totals")  # type: ignore[no-any-return]


class HubEngineClient(HubClient):
    """The hub on this machine, over ADR-0084 §1's Unix socket.

    Attributes:
        socket_path: Where the hub listens — ``<data_dir>/hub.sock``, derived from
            the one setting that locates both the data and the door (ADR-0084 §9).
    """

    def __init__(
        self,
        socket_path: Path,
        *,
        read_timeout: timedelta,
        client_name: str = DEFAULT_CLIENT_NAME,
    ) -> None:
        """Point a client at the hub on this machine.

        Args:
            socket_path: Where the hub listens.
            read_timeout: How long a frame's body may stall before the connection
                is abandoned.
            client_name: The free-form identifier the connect frame carries.
        """
        super().__init__(read_timeout=read_timeout, client_name=client_name)
        self.socket_path = socket_path

    @property
    def where(self) -> str:
        """The socket path, for a message."""
        return str(self.socket_path)

    async def _open(self) -> Opened:
        """Connect, read the peer's credentials from the kernel, and refuse a stranger.

        ADR-0084 §1's check, and it runs "after ``connect()`` and before sending
        anything" — "a direct check on *who is actually on the other end*, not an
        inference from who could have written where".

        **The connect frame carries no credential**, which ADR-0124 §7 leaves
        exactly where ADR-0084 §2 put it: "on the loopback transport… a non-empty
        credential is still refused with ``credential_not_supported``. The two
        listeners hold opposite rules, and a hub running both applies each rule to
        its own listener."

        Returns:
            The connection and a credential-free connect frame.

        Raises:
            HubUnavailableError: If nothing is listening on the socket.
            ProtocolError: If the hub runs as another user, or this platform cannot
                say who it runs as.
        """
        try:
            reader, writer = await asyncio.open_unix_connection(str(self.socket_path))
        except (FileNotFoundError, ConnectionRefusedError) as exc:
            msg = (
                f"no assistant hub is listening at {self.socket_path}. Start it with "
                f"'ai-assistant-hub' and leave it running, then try again. "
                f"(This client never starts one for you, and never falls back to "
                f"running the assistant in-process.)"
            )
            raise HubUnavailableError(msg) from exc
        except OSError as exc:
            msg = f"cannot reach the assistant hub at {self.socket_path}: {exc}"
            raise HubUnavailableError(msg) from exc
        try:
            raw: socket.socket | None = writer.get_extra_info("socket")
            if raw is None:  # pragma: no cover — asyncio always supplies one here
                msg = "the connection exposes no socket, so the hub cannot be authenticated"
                raise ProtocolError(msg)
            check_peer_is_self(raw)
            payload = env.connect_payload(client=self._client_name)
        except BaseException:
            await hang_up(writer)
            raise
        return Opened(reader=reader, writer=writer, connect_payload=payload)


def _outbound_name() -> str | None:
    """The ``acting_for`` this call's request frame carries, checked before any I/O.

    The value a gateway set around the call (ADR-0298 §1:5), read here and never the
    requesting device (§1:6). It is read when the call starts, which for a streamed
    call is its first iteration — inside the block a gateway holds around the whole
    iteration — and checked against §1:3 before a connection is opened, so a name
    the hub would close on is refused locally, as ADR-0085 §9 refuses a malformed
    argument.

    Returns:
        The name, or ``None`` where the call is the connecting device's own.

    Raises:
        ValueError: If the name breaks ADR-0298 §1:3.
    """
    name = current_acting_for()
    return None if name is None else env.checked_acting_for(name)


def _raise_handshake_error(payload: object) -> None:
    """Report a refused handshake as the transport failure it is.

    ADR-0085 §9 puts a version mismatch and a credential refusal among the
    conditions that "are not ``AssistantEngine`` failures and no Protocol method
    declares them", so neither is reconstructed as an exception from
    ``core/errors.py``.

    **The message is rendered as the hub wrote it, and the code is appended.**
    ADR-0124 §7 requires the remote listener to distinguish an unenrolled device, a
    revoked one and a credential that did not verify "in the error it returns **and
    in what the hub logs**", against the login-surface reflex of saying only "no" —
    "an owner who cannot tell 'I never enrolled this laptop' from 'I revoked it last
    week' from 'I pasted the wrong string' is ADR-0083's ruling 4 failure". The
    sentence carries the diagnosis; the token is what makes the owner's screen and
    the hub's log two records of one event. Neither ever carries the credential or
    the verifier (§7).

    **It does not switch on the code**, and that is deliberate rather than a gap
    (ADR-0124 §Context): a handshake refusal an older client cannot name still
    renders, because it renders from the message. The closed set lives on the *call*
    path, in :func:`_raise_reply_error`, where an unknown token would otherwise be
    handed to a reconstruction expecting a class name.

    Raises:
        ProtocolError: Always.
    """
    message = ""
    code = ""
    if isinstance(payload, dict):
        raw = payload.get("message")
        message = raw if isinstance(raw, str) else ""
        token = payload.get("code")
        code = token if isinstance(token, str) else ""
    rendered = message or "the hub refused the connection without saying why"
    raise ProtocolError(f"{rendered} [{code}]" if code else rendered)


class _StreamIdleError(Exception):
    """A stream read with an idle deadline carried no frame within it (ADR-0298 §7:13).

    Private: :meth:`HubClient.follow_chat` reopens the stream on it, and no caller
    sees it.
    """


def _raise_reply_error(payload: object) -> None:
    """Raise whatever an error frame carries, as the right kind of failure.

    A handshake-vocabulary code arriving on the *call* path is a protocol fault
    rather than a declared failure, and telling the two apart by the code is what
    the lowercase spelling of ADR-0084 §2's and §3's refusals is for.

    **The set is** :data:`~ai_assistant.wire.envelope.HANDSHAKE_REFUSALS` **rather
    than a literal here**, which is ADR-0124 §7's named enforcement point closed by
    construction: "a new refusal code that is not added to that set would reach an
    older client's reconstruction path as an unknown class". A literal would have
    to be found and edited by every lane that adds a refusal; a shared constant is
    edited where the refusal itself is declared.

    Raises:
        AssistantError: The declared failure, reconstructed (ADR-0085 §10a).
        ProtocolError: If the frame carries a handshake refusal instead.
    """
    if isinstance(payload, dict) and payload.get("code") in env.HANDSHAKE_REFUSALS:
        _raise_handshake_error(payload)
    raise_from_payload(payload)


def _validated(adapter: TypeAdapter[Any], reply: env.Envelope, *, method: str) -> Any:
    """Read one reply frame's payload into its declared shape, or report the breach.

    **A wrong-shaped payload is a protocol violation like the ones around it, and
    leaves as one.** ADR-0084 §3 sorts a peer's faults into answers, and the client's
    share of them are transport failures it raises itself; ADR-0085 §9 keeps them out
    of the engine's vocabulary, because they "are not ``AssistantEngine`` failures and
    no Protocol method declares them". A well-formed ``RESULT`` whose payload is not
    the declared shape is one of those: the frame decoded, the correlation id matched
    and the kind was the one due, so what the hub broke is the *surface's* declaration
    — the same class of fault as the frame-kind mismatch checked immediately above
    each call of this function, which raises :class:`ProtocolError`. Left bare, the
    validation raised pydantic's ``ValidationError`` instead, which is neither a
    ``TransportError`` nor an ``AssistantError`` and so escapes the
    ``(AssistantError, TransportError)`` catch every CLI adapter uses — a traceback
    where a rendered error was owed, for any promoted method rather than one in
    particular (issue #1592).

    **The message names the method and the frame kind, and quotes no payload.** What
    a result carries is the user's own material — a turn's answer, a belief, an
    episode — so ADR-0004 §5's rule that Tier 0/1 data never reaches a log holds it
    out of a message that is rendered to a screen and may be written to one.

    **Only pydantic's error *codes* are rendered — not the ``loc`` path that
    ``orchestration.conversations._refusals_in`` renders beside them.** That helper's
    ground is that a location "is a tuple of field names and indices", so it cannot
    carry the refused value; over *these* adapters that does not hold. The promoted
    result models are ``extra="forbid"``, so an ``extra_forbidden`` refusal puts the
    peer's own key into ``loc``, and a refusal inside a mapping puts the peer's own
    key there too. The code vocabulary is pydantic's own and closed, so a code names
    how the shape was broken while carrying nothing the hub chose.

    Args:
        adapter: The validator for the shape this frame is declared to carry.
        reply: The frame, already matched on correlation id and on kind.
        method: The method this exchange is for, named in the failure.

    Returns:
        The payload, validated into the declared type.

    Raises:
        ProtocolError: If the payload does not satisfy that type.
    """
    try:
        return adapter.validate_python(reply.payload)
    except ValidationError as exc:
        # ``ValidationError`` is never raised with an empty list, so this is the
        # whole message's detail rather than a possibly-empty tail.
        refused = ", ".join(sorted({str(each["type"]) for each in exc.errors()}))
        msg = (
            f"the hub answered {method}() with a {reply.kind.value} frame whose payload "
            f"is not the shape the surface declares for it, refused as: {refused}"
        )
        raise ProtocolError(msg) from exc


async def hang_up(writer: asyncio.StreamWriter) -> None:
    """Close one connection, tolerating a peer that has already gone.

    A stateless client holds nothing a close can lose, so a failure to shut a
    socket down cleanly is not a failure of the call it belonged to — and a close
    that reported one would replace the failure the caller actually needs to read
    with a footnote about the socket.
    """
    writer.close()
    with contextlib.suppress(Exception, asyncio.CancelledError):
        await writer.wait_closed()


def _person_ids(person_id: str, record_id: str, *, name: str) -> tuple[str, str]:
    """A person-model write's two ids, refused blank or unwritable and kept verbatim."""
    return non_blank_text(person_id, name="person_id"), non_blank_text(record_id, name=name)


def _command_viewers(viewers: object) -> Viewers:
    """A command's viewers, refused here as the engine refuses them (ADR-0443 §2:2).

    The engine's and the canonical fake's check
    (:func:`~ai_assistant.orchestration.command_viewers.command_viewers`), over ``core``
    alone, which is all the wire depends on (ADR-0084 §6): viewers a write may store,
    judged by their stored fields (ADR-0417 §10:2), so none of the three is more
    permissive (ADR-0085 §9). Whether they stand is the hub's.

    Raises:
        ValueError: If they are not viewers a write may store, before anything is sent.
    """
    if not isinstance(viewers, Viewers) or not stamp_may_be_stored(viewers):
        msg = (
            "a command's viewers are anyone, or the persons, entities and groups they name "
            f"(ADR-0417 §10:2), got {describe_untrusted(viewers)}"
        )
        raise ValueError(msg)
    return Viewers(kind=viewers.kind, names=viewers.names)


def _kind_audience(audience: object) -> Viewers:
    """A kind's stated audience, refused here as the engine refuses it (ADR-0444 §4:2).

    The engine's and the canonical fake's check
    (:func:`~ai_assistant.orchestration.permission_tables.audience_argument`), over ``core``
    alone: viewers a write may store, judged by their stored fields (ADR-0417 §10:2), so
    none of the three is more permissive (ADR-0085 §9). Whether each person is held is the
    hub's.

    Raises:
        ValueError: If they are not viewers a write may store, before anything is sent.
    """
    if not isinstance(audience, Viewers) or not stamp_may_be_stored(audience):
        msg = (
            "a kind's audience is anyone, or the persons, entities and groups it names "
            f"(ADR-0417 §10:2), got {describe_untrusted(audience)}"
        )
        raise ValueError(msg)
    return Viewers(kind=audience.kind, names=audience.names)


#: A row's threshold, as a row command takes it (ADR-0418 §2:6).
_ROW_THRESHOLD: Final = TypeAdapter[Sureness](RowThreshold)


def _row_kind(kind: object) -> CallKind:
    """A row command's kind, revalidated whole, or a ``ValueError`` before anything is sent."""
    if not isinstance(kind, CallKind):
        msg = f"kind must be a CallKind, got {describe_untrusted(kind)}"
        raise ValueError(msg)
    try:
        return CallKind.model_validate(kind.model_dump())
    except ValidationError as exc:
        msg = "kind is not a valid CallKind"
        raise ValueError(msg) from exc


def _row_speaker(speaker: str) -> str:
    """A row command's speaker, stripped: an identifier of ADR-0417 §3:1's scheme."""
    named = identifier(speaker, name="speaker")
    try:
        identity_kind(named)
    except (TypeError, ValueError) as exc:
        msg = "speaker must be a person's, an entity's or a group's identifier"
        raise ValueError(msg) from exc
    return named


def _row_threshold(threshold: object, *, name: str) -> Sureness:
    """A row command's threshold: ``weak``, ``normal`` or ``confirmed``."""
    try:
        return _ROW_THRESHOLD.validate_python(threshold)
    except ValidationError as exc:
        msg = f"{name} must be weak, normal or confirmed, got {describe_untrusted(threshold)}"
        raise ValueError(msg) from exc


#: The kinds of account a person with no access is linked by (ADR-0429 §3:2).
_PERSON_ACCOUNT_KINDS: Final = frozenset({"email", "telegram"})


def _person_accounts(accounts: object) -> tuple[Account, ...]:
    """``create_person``'s accounts, each once in the order first named (ADR-0429 §3:2).

    The engine's own check, made here before the socket is opened (ADR-0085 §9), since
    ``wire`` depends on ``core`` alone: a collection, not a ``str``, of one valid
    ``Account`` at least, each of the kind ``email`` or ``telegram``. The client contract
    holds it to the engine's refusals.

    Raises:
        ValueError: If it is malformed.
    """
    if isinstance(accounts, str | bytes) or not isinstance(accounts, Collection):
        msg = f"accounts are a collection of accounts, got {describe_untrusted(accounts)}"
        raise ValueError(msg)
    # Each once, in the order first named: a dict, so a long collection is read in one pass.
    held: dict[Account, None] = {}
    for one in accounts:
        if not isinstance(one, Account):
            msg = f"an account is an Account, got {describe_untrusted(one)}"
            raise ValueError(msg)
        try:
            account = Account.model_validate(one.model_dump())
        except ValidationError as exc:
            msg = "an account is not a valid Account"
            raise ValueError(msg) from exc
        if account.kind not in _PERSON_ACCOUNT_KINDS:
            msg = (
                "a person with no access is linked by an email address or a Telegram "
                f"account (ADR-0429 §3:2), not by a {describe_untrusted(account.kind)} one"
            )
            raise ValueError(msg)
        held.setdefault(account, None)
    if not held:
        msg = "accounts name one account at least (ADR-0429 §3:2)"
        raise ValueError(msg)
    return tuple(held)
