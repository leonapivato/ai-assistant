"""The episode's writes: admission, appends, the freeze, and the restart's close.

ADR-0286 writes an activation's episode at admission (§2), replaces it with a record
that extends it as each stage ends (§3), and freezes it with the end entry (§4);
``record_turn`` follows the freeze (§4:4, as ADR-0287 left it). Any capture failure
before the freeze is confirmed ends capture and deletes the episode (§5). A restart
closes the episodes a dead process left open (§7).

**The episode is the work's own record** (ADR-0383 §7:4), so :class:`ActivationWriter`
reads and writes it through the memory store bound to the work's sight, and reads the
story store's position through the story store bound to it (§8:5: a store-wide figure,
which answers alike bound or not). **Recording the turn is a write of the work's own
turn**, made into the conversation its trigger came through outside the filter
(ADR-0387 §3:1): the writer holds the conversation store unbound for that write alone
(§7:4), and what it gives back reaches the work only as whether it was made (§3:4).
**The restart's close** (:class:`OpenEpisodes`) is the engine's start's, for no work,
and reads and writes unbound (ADR-0383 §7:8).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog

from ai_assistant.core.clock import checked_clock
from ai_assistant.core.episode_encoding import canonical_json, episode_content, episode_extends
from ai_assistant.core.errors import MemoryStoreConflictError, MemoryStoreStaleError
from ai_assistant.core.types import (
    Capture,
    ChannelIdentity,
    ControllerRule,
    ControllerStage,
    EpisodeCaptureReport,
    EpisodeProcessingRecord,
    EpisodicMemory,
    MemorySource,
    MemoryWrite,
    MemoryWriteMode,
    Modality,
    Placement,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecordedChannelTrigger,
    RecordedSpeechInput,
    StageOutcome,
    UnderstandingOmission,
    converted_score,
    episode_taken_with_its_parts,
    home_score,
    score_of,
    with_hubs_stamp,
)
from ai_assistant.orchestration.activation_state import EpisodeProgress
from ai_assistant.orchestration.controller import StageRecord
from ai_assistant.orchestration.cut import said_frozen

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime, timedelta

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import ConversationStore, MemoryStore
    from ai_assistant.core.types import MemoryRecord, RecordHome
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores

_log = structlog.get_logger(__name__)

#: How many open episodes the restart's close reads per page (ADR-0286 §7, §12:1).
_OPEN_PAGE = 100


def _on_its_conversation(trigger: RecordedChannelTrigger) -> RecordedChannelTrigger:
    """``trigger`` on the conversation it targets, where a dead pass had not yet named it.

    A conversational pass names the conversation its episode is written for once the
    conversation is resolved (ADR-0275 §4:5 as ADR-0283 reads it), so a process that
    died before that left an open episode on no channel, its target alone naming the
    conversation. The restart's close puts it on that place: ADR-0293 §9:2 has the
    current state show *interrupted* after a restart, and the place's episodes are
    where it is read, as forgetting the conversation walks them (§2:4). Setting an
    unset ``channel`` extends the record (ADR-0286 §3:3).
    """
    if trigger.channel is not None:
        return trigger
    target = trigger.target
    if not isinstance(target, ChannelIdentity) or target.channel_type != "conversation":
        return trigger
    return trigger.model_copy(update={"channel": target})


def capture_loss(stage: str, reason: str) -> None:
    """Log only code-owned vocabulary, never exception or activation material."""
    _log.warning("activation_capture_degraded", stage=stage, reason=reason)


@dataclass
class _Writes:
    """What a frozen episode's ``record_turn`` is known to have done."""

    #: ``record_turn`` was made: the conversation stands, and it knows the turn.
    verified: bool = False


class ActivationWriter:
    """Write one episode at its admission address, extend it, freeze it, fence it.

    Every read and write of the episode is of the memory store
    :class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to the work's
    sight (ADR-0383 §7:4, §7:7), which holds the episode its activation made. The
    conversation store is held unbound for ``record_turn`` alone (ADR-0387 §3:1, §7:4).
    """

    def __init__(
        self,
        *,
        conversations: ConversationStore,
        stores: BoundStores,
        retention: timedelta | None,
        now: Clock,
        reads_story_position: bool = False,
    ) -> None:
        """Receive only the lifecycle's injected store contracts and capture settings.

        Args:
            conversations: The conversation store, told unbound that the work's episode
                landed in the conversation its trigger came through, and used for
                nothing else (ADR-0387 §3:1, §7:4).
            stores: The holder that binds stores for a pass: the episode is read and
                written through its memory store, and the story store's position read
                through its story store, each bound to the work's sight.
            retention: The episodic horizon, ``None`` to keep forever.
            now: The capture clock.
            reads_story_position: Whether the holder holds the story store whose
                position the admission write records (ADR-0347 §4:1); with none, every
                episode records no position, which the observer reads as it reads an
                episode written before the field (§4:3).
        """
        self._conversations = conversations
        self._stores = stores
        self._reads_story_position = reads_story_position
        self._retention = retention
        self._now = checked_clock(now, owner="ActivationWriter")
        #: The captures in flight, by address, from the admission write until each
        #: settles — so a ``forget`` can reach one and a restart's close passes over it.
        self._in_flight: dict[str, list[EpisodeProgress]] = {}

    def forgetting(self, address: str) -> None:
        """Tell any capture in flight at ``address`` that its record is being forgotten.

        ``forget`` calls this **before** its deletion, in the same call (ADR-0286 §8:1,
        as ADR-0287 §4 keeps it). The capture's next write after the mark writes
        nothing: it deletes the episode by its id and ends capture (§8:2). A capture
        whose freeze is already confirmed calls no ``record_turn`` after the mark, and
        destroys its episode through the fence.

        The coordination is in-process, which is the whole of the hub's: one resident
        process per data directory owns both the writer and ``forget``. It reads no
        store, so neither a failing read nor an episode's ordinary expiry can stand in
        for the user's act.
        """
        for progress in self._in_flight.get(address, ()):
            progress.forgotten = True

    def forgetting_conversation(self, conversation_id: str, home: RecordHome) -> None:
        """Tell every capture in flight from ``conversation_id`` in ``home`` it is forgotten.

        ``forget_conversation`` calls this **before** it walks the conversation's place
        (ADR-0293 §2:6): a capture whose admission write is still on its way — which
        no read of the store can find yet — is forgotten at its next write exactly as
        :meth:`forgetting` forgets one by its address (ADR-0286 §8:2). Only the
        captures in flight now are marked; an activation admitted after the call is
        the user talking on, and its episode is written as usual.

        Only the captures of ``home``, the domain the forgetting acts on, are marked: a
        capture of another home on the place is not that domain's, and is neither
        found nor destroyed (ADR-0385 §5:4).
        """
        for held in self._in_flight.values():
            for progress in held:
                if progress.conversation_id == conversation_id and progress.home == home:
                    progress.forgotten = True

    def holds(self, address: str) -> bool:
        """Whether a capture of this process is in flight at ``address`` (ADR-0286 §7:2)."""
        return address in self._in_flight

    def _episodes(self, state: ActivationState) -> Bound[MemoryStore]:
        """The memory store bound to the work's sight, its episode among what it holds.

        Raises:
            RuntimeError: If the work has no sight, which a state
                :func:`~ai_assistant.orchestration.activation_state.admit_channel` built
                always has.
        """
        sight = state.sight
        if sight is None:
            msg = "a work's episode is read and written only by its sight (ADR-0383 §7:4)"
            raise RuntimeError(msg)
        return self._stores.memory(sight)

    async def admit(  # noqa: PLR0911 — each way the admission write is not made returns
        self, state: ActivationState, *, payload_limit: int
    ) -> None:
        """Insert the open episode at ``activation:<activation_id>`` (ADR-0286 §2).

        Called once the activation is admitted and before any of its processing runs.
        The record carries what admission holds — the trigger as admitted,
        ``started_at``, the story store's position, no stage entry — and the write takes
        the capture timestamp once (§2:2).

        **The story store's position is read once, here**, before the record is built
        (ADR-0347 §4:1), and recorded as ``stories_position``: every version of a story
        written before this activation's processing has a number at or below it. A read
        that fails records none, and capture goes on: the position only chooses which
        summary the observer shows of a story, and an episode with none shows its stories
        by identity alone (§4:3), as one written before the field does.

        **A capture forgotten while the read is out writes nothing** (§8:2): the capture is
        tracked before the read, so ``forgetting`` and ``forgetting_conversation`` reach
        it, and the insert is the next write after the mark.

        **A collision writes nothing and deletes nothing** (§2:4): the record at the
        address is not this activation's, so capture ends without touching it. Any
        other failure is indeterminate, and the next write's read settles it (§3:4).
        Never raises but for a cancellation.
        """
        address = state.episode_address
        if state.capture is not None or address is None or state.started_at is None:
            return
        try:
            memory = self._episodes(state)
        except RuntimeError:
            capture_loss("admission", "sight")
            return
        try:
            captured_at = self._now()
        except Exception:
            capture_loss("admission", "clock")
            return
        progress = EpisodeProgress(
            address=address,
            captured_at=captured_at,
            home=state.home,
            conversation_id=state.conversation_id,
        )
        state.capture = progress
        self._in_flight.setdefault(address, []).append(progress)
        # Tracked before the read awaits, so a forget landing while it is out marks this
        # capture (ADR-0293 §2:6), and the insert, the capture's next write, makes none.
        state.stories_position = await self._stories_position(state)
        if progress.forgotten:
            # ADR-0286 §8:2: the next write after the mark writes nothing.
            capture_loss("admission", "forgotten")
            progress.ended = True
            return
        try:
            episode = self._open(state, progress, payload_limit)
        except Exception:
            capture_loss("admission", "invalid_or_oversized")
            progress.ended = True
            return
        progress.uncertain = episode
        progress.possible = True
        try:
            await memory.write_atomic(
                [MemoryWrite(record=episode, mode=MemoryWriteMode.INSERT_IF_ABSENT)]
            )
        except MemoryStoreConflictError:
            progress.uncertain = None
            progress.possible = False
            progress.ended = True
            capture_loss("episode", "conflict")
            return
        except Exception:
            capture_loss("episode", "failed")
            return
        progress.written = episode
        progress.uncertain = None

    async def _stories_position(self, state: ActivationState) -> int | None:
        """The story store's position for the admission write, or ``None`` (ADR-0347 §4:1).

        Read through the story store bound to the work's sight: a store-wide figure, it
        answers alike bound or not (ADR-0383 §8:5), and no stage shows it.
        """
        sight = state.sight
        if not self._reads_story_position or sight is None:
            return None
        try:
            return await self._stores.stories(sight).position()
        except Exception:
            _log.warning("activation.stories_position_unread")
            return None

    async def append(
        self,
        state: ActivationState,
        *,
        payload_limit: int,
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> None:
        """Replace the open episode with the record the pass now stands at (ADR-0286 §3).

        Called as each stage ends, inside the pass's own deadline. Its failure never
        fails processing, replaces an answer or repeats a stage (§3:8): a capture
        failure ends capture and deletes the episode (§5), and the pass runs on.
        Never raises but for a cancellation.

        **Nothing is written in a re-run's window** (ADR-0404 §2:3): from the moment the cut
        finds the work's re-run owed until its record holds the re-run and a version after
        it (:attr:`~ai_assistant.orchestration.activation_state.ActivationState.
        episode_withheld`), so no first pass's version is stored, and the write that ends
        the window, or the freeze, carries every stage end since.
        """
        progress = state.capture
        if progress is None or progress.ended or progress.frozen:
            return
        memory = self._episodes(state)
        progress.conversation_id = state.conversation_id
        if state.episode_withheld:
            return
        try:
            revision = self._open(state, progress, payload_limit)
        except Exception:
            capture_loss("append", "invalid_or_oversized")
            await self._end(progress, memory, drain)
            return
        if progress.uncertain is None and revision == progress.written:
            return
        await self._replace(progress, memory, revision, stage="append", drain=drain)

    async def write(
        self,
        state: ActivationState,
        processing: EpisodeProcessingRecord,
        *,
        payload_limit: int,
        checked_output: Callable[[], EpisodeProcessingRecord],
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> EpisodeCaptureReport:
        """Freeze the episode, then call ``record_turn``.

        An activation cancelled at the admission barrier ran no processing and wrote
        no episode yet; its admission write is made first, here, so the freeze always
        follows one (§2:1).

        **The freezing write is the last append** (ADR-0286 §4:1): the end entry and
        its fields, with the fields capture derives from the pass — ``content``, the
        placement, ``Provenance.derived_from_external`` and the capture modality
        (§4:2). It is conditioned on the stored record as every append is (§3:4), and
        where its outcome is not known, one read confirms it or calls it a mismatch
        (§3:5).

        **Any capture failure before the freeze is confirmed ends capture** (§5:2):
        no ``record_turn``, and the episode deleted by its id through ``drain``,
        whatever the conversation's state.

        **Once the freeze is confirmed, ``record_turn`` follows** (§4:4, as ADR-0287
        left it). A ``None`` from it means the conversation was deleted, and **the
        episode is kept** (ADR-0293 §2:7, superseding ADR-0283 §7:2 and §7:4 and
        ADR-0286 §4:4 in their deletion): deleting a conversation forgets nothing, and
        its episodes stay on its place until the user forgets them. The report stays
        degraded, since the conversation never recorded the turn.

        **A record the user forgets while it is captured leaves nothing** (ADR-0286
        §8).
        """
        writes = _Writes()
        conversation_id = state.conversation_id
        try:
            if state.capture is None:
                # Cancelled at the admission barrier, so no processing ran and none
                # will: the admission write is still owed ahead of the freeze (§2:1).
                # It sits inside this scope, so a cancellation that lands after its
                # insert committed still ends the capture and deletes the episode.
                await self.admit(state, payload_limit=payload_limit)
            if state.capture is None:
                # The admission write could not be made, and logged why (§2).
                return state.degraded_report()
            return await self._freeze(
                state,
                state.capture,
                processing,
                writes,
                payload_limit=payload_limit,
                checked_output=checked_output,
                drain=drain,
            )
        finally:
            if state.capture is not None:
                # A capture is held only once its admission found the work's sight.
                await self._finished(
                    state.capture, self._episodes(state), conversation_id, writes, drain
                )

    async def _finished(
        self,
        progress: EpisodeProgress,
        memory: Bound[MemoryStore],
        conversation_id: str | None,
        writes: _Writes,
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> None:
        """Fence a frozen capture or end an unfrozen one, then stop tracking it."""
        try:
            if progress.frozen:
                if conversation_id is not None and not writes.verified:
                    await drain(self._fence(progress, memory))
            elif not progress.ended:
                # Cut short before the freeze was confirmed — cancelled, timed out or
                # raised: §5:2's capture failure.
                capture_loss("freeze", "unconfirmed")
                await self._end(progress, memory, drain)
        finally:
            self._settled(progress)

    async def abandon(
        self,
        state: ActivationState,
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> None:
        """End a capture finalization could not build a record for (ADR-0286 §5:2)."""
        progress = state.capture
        if progress is not None:
            await self._settle(progress, self._episodes(state), drain)

    async def _freeze(  # noqa: PLR0913 — the capture, its record, its writes and the three seams
        self,
        state: ActivationState,
        progress: EpisodeProgress,
        processing: EpisodeProcessingRecord,
        writes: _Writes,
        *,
        payload_limit: int,
        checked_output: Callable[[], EpisodeProcessingRecord],
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> EpisodeCaptureReport:
        if progress.ended:
            return state.degraded_report()
        memory = self._episodes(state)
        conversation_id = state.conversation_id
        if conversation_id is not None:
            # ADR-0275 §4:5 as ADR-0283 partially supersedes it: a conversational
            # channel names the conversation the episode is written for.
            state.resolved_conversation(conversation_id)
        try:
            preflight = processing.model_copy(update={"trigger": state.trigger})
            self._frozen(state, preflight, progress, payload_limit)
            processing = checked_output()
            episode = self._frozen(state, processing, progress, payload_limit)
        except Exception:
            capture_loss("preflight", "invalid_or_oversized")
            await self._end(progress, memory, drain)
            return state.degraded_report()
        confirmed = await self._replace(progress, memory, episode, stage="freeze", drain=drain)
        if confirmed is None:
            confirmed = await self._confirm(progress, memory, episode, drain)
        if not confirmed:
            return state.degraded_report()
        progress.frozen = True
        # ADR-0395 §6:2: one event when the work's episode freezes, once it is confirmed.
        said_frozen(state)
        return await self._recorded(state, progress, episode, writes)

    async def _recorded(
        self,
        state: ActivationState,
        progress: EpisodeProgress,
        episode: EpisodicMemory,
        writes: _Writes,
    ) -> EpisodeCaptureReport:
        """``record_turn``, once the freeze is confirmed (§4:4, as ADR-0287 left it)."""
        conversation_id = state.conversation_id
        if conversation_id is not None and not progress.forgotten:
            await self._record_turn(state, conversation_id, episode, writes)
        if conversation_id is None or writes.verified:
            return EpisodeCaptureReport(
                activation_id=state.activation_id, episode_id=episode.id, state="recorded"
            )
        return state.degraded_report()

    async def _replace(
        self,
        progress: EpisodeProgress,
        memory: Bound[MemoryStore],
        revision: EpisodicMemory,
        *,
        stage: str,
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> bool | None:
        """Replace the stored episode with ``revision``, conditioned on the read (§3:4).

        Answers ``True`` where the write returned, ``False`` where capture ended, and
        ``None`` where the write's outcome is not known: the next read then accepts
        ``revision`` as well as the record last written, since either is what that
        write leaves stored, and the write after it is conditioned on the read.
        """
        if progress.forgotten:
            # ADR-0286 §8:2: the next write after the mark writes nothing.
            capture_loss(stage, "forgotten")
            await self._end(progress, memory, drain)
            return False
        refusal: str | None
        try:
            stored = await memory.get(progress.address)
        except Exception:
            stored, refusal = None, "read_failed"
        else:
            refusal = _refusal(stored, _expected(stored, progress), revision)
        if stored is None or refusal is not None:
            capture_loss(stage, refusal or "mismatch")
            await self._end(progress, memory, drain)
            return False
        progress.uncertain = revision
        try:
            await memory.write_atomic(
                [
                    MemoryWrite(
                        record=revision,
                        mode=MemoryWriteMode.IF_UNCHANGED,
                        expected_revision=stored.revision,
                    )
                ]
            )
        except MemoryStoreStaleError:
            progress.uncertain = None
            capture_loss(stage, "mismatch")
            await self._end(progress, memory, drain)
            return False
        except Exception:
            capture_loss(stage, "failed")
            return None
        progress.written = revision
        progress.uncertain = None
        return True

    async def _confirm(
        self,
        progress: EpisodeProgress,
        memory: Bound[MemoryStore],
        episode: EpisodicMemory,
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> bool:
        """Settle a freezing write whose outcome is not known, by one read (§3:5)."""
        try:
            stored = await memory.get(progress.address)
        except Exception:
            capture_loss("freeze", "read_failed")
            await self._end(progress, memory, drain)
            return False
        if stored is None or not _carries(stored, episode):
            capture_loss("freeze", "mismatch")
            await self._end(progress, memory, drain)
            return False
        progress.written = episode
        progress.uncertain = None
        return True

    async def _settle(
        self,
        progress: EpisodeProgress,
        memory: Bound[MemoryStore],
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> None:
        """End an unfrozen capture and stop tracking it."""
        try:
            if not progress.frozen and not progress.ended:
                await self._end(progress, memory, drain)
        finally:
            self._settled(progress)

    async def _end(
        self,
        progress: EpisodeProgress,
        memory: Bound[MemoryStore],
        drain: Callable[[Awaitable[None]], Awaitable[None]],
    ) -> None:
        """End capture, and delete the episode by its id through the drain (§5:2)."""
        progress.ended = True
        if progress.possible:
            await drain(self._delete(progress, memory))

    async def _delete(self, progress: EpisodeProgress, memory: Bound[MemoryStore]) -> None:
        try:
            await memory.delete(progress.address)
        except Exception:
            # The episode stays open, and the next restart closes it (ADR-0286 §5).
            capture_loss("compensate_episode", "failed")
            return
        progress.possible = False

    async def _record_turn(
        self,
        state: ActivationState,
        conversation_id: str,
        episode: EpisodicMemory,
        writes: _Writes,
    ) -> None:
        """Tell the conversation its episode landed, which is the verification (§7:2).

        ADR-0387 §3:1: a write of the work's own turn into the conversation its trigger
        came through, ``conversation_id``, made outside the filter as the store makes it,
        with its own checks: a conversation gone refuses it, and the episode is kept
        (§6:1). The conversation it gives back reaches nothing: only whether the write
        was made is read (§3:4).
        """
        try:
            made = (
                await self._conversations.record_turn(
                    conversation_id,
                    episode_id=episode.id,
                    occurred_at=episode.occurred_at,
                    # ADR-0393 §4:4, §4:5: the work changes the conversation, which is
                    # met with the score the work's records carry, its episode's.
                    score=episode.score,
                )
                is not None
            )
        except Exception:
            # Indeterminate, so the fence re-reads the conversation (§7:4's posture).
            capture_loss("record_turn", "failed")
            return
        if not made:
            # The conversation was deleted; the episode is kept (ADR-0293 §2:7).
            return
        writes.verified = True
        state.recorded_episode_id = episode.id

    def _settled(self, progress: EpisodeProgress) -> None:
        """Stop tracking one capture once its fence has run."""
        held = self._in_flight.get(progress.address)
        if held is None:
            return
        held[:] = [one for one in held if one is not progress]
        if not held:
            del self._in_flight[progress.address]

    async def _fence(self, progress: EpisodeProgress, memory: Bound[MemoryStore]) -> None:
        """Destroy a frozen episode the user forgot while it was captured (ADR-0286 §8).

        **A forgotten capture is destroyed whatever its conversation's state**,
        because the user's act named the record itself. **Nothing else is**: where
        ``record_turn`` answered ``None``, or could not be told, the conversation's
        state decides nothing, because deleting a conversation forgets nothing
        (ADR-0293 §2:7, superseding ADR-0283 §7:2 and §7:4 in their deletion).
        """
        if not progress.forgotten:
            return
        try:
            await memory.delete(progress.address)
        except Exception:
            capture_loss("compensate_episode", "failed")

    def _open(
        self, state: ActivationState, progress: EpisodeProgress, payload_limit: int
    ) -> EpisodicMemory:
        """The open episode as the pass stands now (ADR-0286 §1, §3).

        Empty ``content`` and its score (:func:`_scored`): its home's people set ``DERIVED``
        while ADR-0393 §4:4 holds, and once it has ended the mark as it stands (§4:3),
        stamped with the admission write's reading (§1:3); no response, which the freezing
        write sets (§4); and ADR-0223's value as the pass last held it, ``False`` until it
        holds one (§4:3).
        """
        now = progress.captured_at
        said = state.episode_said()
        processing = state.open_processing()
        episode = EpisodicMemory(
            id=progress.address,
            content="",
            occurred_at=now,
            outcome=None,
            capture=Capture(modality=_trigger_modality(state)),
            expires_at=None if self._retention is None else now + self._retention,
            provenance=Provenance(
                source=MemorySource.OBSERVED,
                confidence=0.9,
                last_updated=now,
                derived_from_external=bool(state.derived_from_external),
            ),
            # ADR-0395 §5:6: the work's say and level at this write, folded with what
            # the episode already carries, so it never rises; one score with the
            # placement, and the hub's stamp, hub code writing it (ADR-0417 §6's row),
            # taken together with every part's score (§4:13, §6:2; ruling A3).
            score=state.episode_score(
                episode_taken_with_its_parts(
                    with_hubs_stamp(
                        converted_score(
                            *said, _scored(state, progress, now, frozen=False, withheld=False)
                        )
                    ),
                    processing,
                    at_none=state.episode_at_none(),
                    # The coordinator's ruling on PR #4021 (reading 93 corrected): each run
                    # of recall from the write at which the work's say has taken it in.
                    recall_taken=state.recall_handed,
                    second_recall_taken=state.second_recall_handed,
                    rerun_recall_taken=state.rerun_recall_handed,
                )
            ),
            processing_record=processing,
        )
        _bounded(episode, payload_limit)
        return episode

    def _frozen(
        self,
        state: ActivationState,
        processing: EpisodeProcessingRecord,
        progress: EpisodeProgress,
        payload_limit: int,
    ) -> EpisodicMemory:
        """The freezing revision: the record's end and what capture derives (§4:2)."""
        facts = state.facts
        now = progress.captured_at
        said = state.episode_said()
        episode = EpisodicMemory(
            id=progress.address,
            content="",
            occurred_at=now,
            outcome=state.response,
            capture=Capture(modality=_trigger_modality(state) if facts is None else facts.modality),
            expires_at=None if self._retention is None else now + self._retention,
            provenance=Provenance(
                source=MemorySource.OBSERVED,
                confidence=0.9,
                last_updated=now,
                derived_from_external=facts is not None and facts.derived_from_external,
            ),
            # ADR-0393 §4:4: until the mark is kept, every record a work writes is scored
            # for its home's people, whatever the derivation found of its supply; from
            # then, the mark at freezing, which ADR-0204's stamp meets (ADR-0394 §5:1).
            # ADR-0395 §5:6: as every write of the episode, its first included; one score
            # with the placement, and the hub's stamp (ADR-0417 §6's row), taken together
            # with every part's score (§4:13, §6:2; ruling A3).
            score=state.episode_score(
                episode_taken_with_its_parts(
                    with_hubs_stamp(
                        converted_score(
                            *said,
                            _scored(
                                state,
                                progress,
                                now,
                                frozen=True,
                                withheld=facts is not None and facts.supplied_withheld,
                            ),
                        )
                    ),
                    processing,
                    at_none=state.episode_at_none(),
                    # The coordinator's ruling on PR #4021 (reading 93 corrected): each run
                    # of recall from the write at which the work's say has taken it in.
                    recall_taken=state.recall_handed,
                    second_recall_taken=state.second_recall_handed,
                    rerun_recall_taken=state.rerun_recall_handed,
                )
            ),
            processing_record=processing,
        )
        # ADR-0284 §7:1: one rule sets every processing-record episode's search text,
        # on every channel, and nothing else composes it — a pure function of the
        # processing record just built, so it is derived from the episode itself.
        episode = episode.model_copy(update={"content": episode_content(episode)})
        _bounded(episode, payload_limit)
        return episode


class OpenEpisodes:
    """Close the episodes a dead process left open, at the engine's start (ADR-0286 §7).

    The engine's start, for no work (ADR-0383 §7:8): it walks the memory store's open
    episodes, freezes each and tells its conversation, every read and write unbound, as
    ADR-0387 §7 leaves the closing of open episodes. It passes over each episode a
    capture of this process holds (``holds``, :meth:`ActivationWriter.holds`).
    """

    def __init__(
        self,
        *,
        conversations: ConversationStore,
        memory: MemoryStore,
        now: Clock,
        holds: Callable[[str], bool],
    ) -> None:
        """Wire the close to the stores the start reads unbound, and the writer's account.

        Args:
            conversations: The conversation store, told of each closed episode that is on
                a conversation's channel.
            memory: The memory store holding the open episodes.
            now: The clock the close reads once per episode.
            holds: Whether a capture of this process is in flight at an address.
        """
        self._conversations = conversations
        self._memory = memory
        self._now = checked_clock(now, owner="ActivationWriter")
        self._holds = holds

    async def close_open(self, *, stage_limit: int, payload_limit: int) -> None:
        """Close every open episode no capture of this process holds (ADR-0286 §7).

        Each is frozen ``interrupted`` / ``hub_stopped`` by an end entry due
        ``hub_stopped`` with outcome ``done``, at this clock's one reading. The
        placement and ``Provenance.derived_from_external`` stay as stored, and
        ``record_turn`` is called only where the episode is on a
        conversation's channel; a ``None`` from it keeps the episode (ADR-0293 §2:7,
        superseding §7:3 in its deletion). The closed record is measured against
        ADR-0275 §9:1's bound as every write of an episode is (§3:6), and one that
        exceeds it is deleted by its id as a capture failure (§5:2).

        Raises:
            MemoryStoreError: If the store cannot be read or written (§7:4).
            ConversationStoreError: If ``record_turn`` fails.
        """
        after: int | None = None
        while True:
            page = await self._memory.open_episodes(after=after, limit=_OPEN_PAGE)
            for entry in page:
                if not self._holds(entry.record.id):
                    await self._close(
                        entry.record, stage_limit=stage_limit, payload_limit=payload_limit
                    )
            if len(page) < _OPEN_PAGE:
                return
            after = page[-1].number

    async def _close(self, stored: EpisodicMemory, *, stage_limit: int, payload_limit: int) -> None:
        processing = stored.processing_record
        if processing is None or not processing.is_open:  # pragma: no cover — the read's own
            return
        now = self._now()
        # The bound is the record's own where it already bit. Otherwise it is the
        # configured one, but never below the entries already stored: the record does
        # not carry its limit (ADR-0280 §6:6), and under a setting lowered since the
        # pass wrote them, a shorter bound is a revision that does not extend the
        # stored record (§3:3), which the store refuses at every start.
        limit = (
            len(processing.stages)
            if processing.stages_elided
            else max(stage_limit, len(processing.stages))
        )
        stages, elided = StageRecord(list(processing.stages)).bounded(
            limit, ending=(ControllerRule.HUB_STOPPED, now)
        )
        frozen = EpisodeProcessingRecord.model_validate(
            {
                **dict(processing),
                "trigger": _on_its_conversation(processing.trigger),
                "status": ProcessingStatus.INTERRUPTED,
                "reason": ProcessingReason.HUB_STOPPED,
                "ended_at": now,
                "stages": stages,
                "stages_elided": processing.stages_elided + elided,
                "understanding_omitted": _closed_omission(processing),
            }
        )
        closed = stored.model_copy(update={"processing_record": frozen})
        closed = closed.model_copy(update={"content": episode_content(closed)})
        try:
            _bounded(closed, payload_limit)
        except ValueError:
            # §3:6 on the freezing write the close is (§7:3): a capture failure, so
            # the episode is deleted by its id (§5:2) rather than left open for every
            # later start to fail on again.
            capture_loss("close", "invalid_or_oversized")
            await self._memory.delete(stored.id)
            return
        await self._memory.write_atomic(
            [
                MemoryWrite(
                    record=closed,
                    mode=MemoryWriteMode.IF_UNCHANGED,
                    expected_revision=stored.revision,
                )
            ]
        )
        channel = frozen.trigger.channel
        if channel is None or channel.channel_type != "conversation":
            return
        # A ``None`` is a deleted conversation, and the episode is kept (ADR-0293 §2:7).
        await self._conversations.record_turn(
            channel.instance_id,
            episode_id=stored.id,
            occurred_at=stored.occurred_at,
            # ADR-0393 §4:4, §4:5: met with the score the work's records carry.
            score=stored.score,
        )


def _scored(
    state: ActivationState,
    progress: EpisodeProgress,
    now: datetime,
    *,
    frozen: bool,
    withheld: bool,
) -> Placement:
    """A work's episode's score at one of its writes (ADR-0393 §4:3 to §4:5, ADR-0412 §6:1).

    The episode lands in the work's home (ADR-0383 §5:2), and while ADR-0393 §4:4 holds,
    every record a work writes is scored for the home's people of the record written, set
    by a write's rule and so ``DERIVED`` (§4:1), at the write's own reading: exactly the
    score every write of it carried before.

    Once §4:4 has ended, an **open** write is a placeholder, as built: the mark as it stands
    (§4:3), met with the home's people, since the type holds an open episode narrower than
    anyone, set by derivation (ADR-0286 §1:3, which stands); and each open write changes the
    one record the earlier ones wrote, so it carries the meet of the score that record had
    and its own (ADR-0393 §4:5, which stands for the open writes).

    **The freezing write sets the work's privacy at freezing in place of that placeholder,
    and does not meet it** (ADR-0412 §6:1, superseding ADR-0390 §3:2, ADR-0393 §4:5 and
    ADR-0394 §4:7 for that one write; #3906): the mark at freezing (ADR-0372 §3:3), which
    ``withheld``, ADR-0204's stamp of a supply that held what a channel of unbounded
    audience withholds, meets with the home's people (ADR-0394 §5:1's row, which stands).
    So the episode of a work that stayed at anyone is anyone at last, and one made private
    to its person is that person's.

    **A work that re-ran meets in the mark its first pass held at the finding** at every
    write, the freezing one included (ADR-0404 §4:2): its re-run's window withholds every
    open write (§2:3), so the freezing write may be the one that ends it, and the record
    holds the first pass's versions whatever it is scored. Once ADR-0412 §3:2 bounds a first
    pass by the work's starting privacy, that mark takes in the mark at freezing, and the
    meet takes nothing out.
    """
    home = state.home
    score = state.score_at(home, now)
    if not state.records_mark:
        return score
    sides = [score]
    if (first := state.first_pass_mark) is not None:
        sides.append(score_of(first, at=now))
    if withheld or not frozen:
        sides.append(home_score(home, at=now))
    if not frozen:
        sides.extend(
            one.placement for one in (progress.written, progress.uncertain) if one is not None
        )
    return Placement.narrowest_of(sides)


def _trigger_modality(state: ActivationState) -> Modality:
    return state.trigger.payload.modality


def _bounded(episode: EpisodicMemory, payload_limit: int) -> None:
    """ADR-0275 §9:1's bound, on the whole record a write would store (ADR-0286 §3:6)."""
    if len(canonical_json(episode)) > 8 * payload_limit + 65536:
        raise ValueError("activation record exceeds its capture bound")


def _refusal(
    stored: MemoryRecord | None, expected: EpisodicMemory | None, revision: EpisodicMemory
) -> str | None:
    """Why the writer may not continue from ``stored`` to ``revision``, or ``None`` (§3:4).

    Anything but exactly the record the writer expects is a mismatch, no record
    included. A revision that does not extend it is one the store's guard would refuse
    (§12:2): a writer that built one has a defect, and a retry would hide it (§5).
    """
    if stored is None or expected is None or not _carries(stored, expected):
        return "mismatch"
    if not episode_extends(expected, revision):
        return "not_an_extension"
    return None


def _expected(stored: MemoryRecord | None, progress: EpisodeProgress) -> EpisodicMemory | None:
    """The record the writer may continue from, where ``stored`` is exactly it (§3:4).

    That is the record it last wrote, or, after a write whose outcome it does not
    know, the record that write carried: a write cut short may or may not have landed,
    and either record is one this capture wrote. ``None`` where it is neither.
    """
    if stored is None:
        return None
    for candidate in (progress.uncertain, progress.written):
        if candidate is not None and _carries(stored, candidate):
            return candidate
    return None


def _carries(stored: MemoryRecord, expected: EpisodicMemory) -> bool:
    """Whether the stored record is exactly ``expected``, its store-authored fields aside."""
    return (
        stored.model_copy(update={"revision": expected.revision, "relevance": expected.relevance})
        == expected
    )


def _closed_omission(processing: EpisodeProcessingRecord) -> UnderstandingOmission | None:
    """ADR-0276 §5's classification, read off what the open record shows of the pass.

    A restart's close is the freezing write (ADR-0286 §7:3), which carries the
    omission (§4:1); it classifies by where the record shows the pass ended, never by
    its text. A recorded version outranks every omission; speech whose recorded
    transcript is blank yielded no words; a non-``done`` understanding entry is the
    stage's failure; anything else ended before the stage was entered.
    """
    if processing.understanding:
        return None
    payload = processing.trigger.payload
    if (
        isinstance(payload, RecordedSpeechInput)
        and payload.transcript is not None
        and not payload.transcript.strip()
    ):
        return UnderstandingOmission.NO_TEXT
    for entry in processing.stages:
        if entry.stage is ControllerStage.UNDERSTANDING and entry.outcome is not StageOutcome.DONE:
            return UnderstandingOmission.FAILED
    return UnderstandingOmission.NOT_REACHED
