"""Call-local facts for one admitted activation, and how far its episode's writes got.

The episode is written at admission and extended as stages end (ADR-0286 §2, §3);
:class:`EpisodeProgress` is the writer's account of what it has stored so far.
"""

from __future__ import annotations

import asyncio
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final
from uuid import UUID

import structlog

from ai_assistant.core.channel_validation import declared_input
from ai_assistant.core.errors import (
    AssistantError,
    ModelTimeoutError,
    OversizedValueError,
    SpeechTimeoutError,
    UnderstandingError,
)
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    HUB_STAMP,
    UNKNOWN,
    ActivationRerun,
    AuthorityKind,
    ChannelIdentity,
    ControllerRule,
    EpisodeCaptureReport,
    EpisodeProcessingRecord,
    IdentityKind,
    JoinedInput,
    PeopleSet,
    ProcessingReason,
    ProcessingStatus,
    RecordedChannelTrigger,
    RecordedSpeechInput,
    RecordedTextInput,
    RequesterDoubt,
    Say,
    Score,
    Sight,
    SightReader,
    SpeechChannelPayload,
    Stamp,
    Sureness,
    TapOnCard,
    UnderstandingOmission,
    Unknown,
    Viewers,
    WorkFacts,
    canonical_senders,
    converted_score,
    converted_viewers,
    derived_home,
    home_people,
    home_score,
    identity_kind,
    labels_floor,
    people_meet,
    privacy_of,
    rule_score,
    said_score,
    said_taken_together,
    score_of,
    scores_together,
    sender_said,
    speakers_under,
    viewers_meet,
)
from ai_assistant.orchestration.channel_kinds import (
    NO_READS,
    SenderReads,
    places_inputs_came_from,
)
from ai_assistant.orchestration.controller import (
    DEFAULT_STAGE_RECORD_LIMIT,
    StageRecord,
)
from ai_assistant.orchestration.said import (
    Said,
    SaidFold,
    SaidKind,
    SaidStep,
    folded,
    said_together,
)
from ai_assistant.orchestration.work_facts import (
    ReadSender,
    facts_now,
    found_requesters,
    held_senders,
    logged_facts,
    record_started,
    tapper_said,
    work_home,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping, Sequence
    from datetime import datetime

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.types import (
        ActivationDigest,
        ActivationRecall,
        ActivationUnderstanding,
        ApprovalTap,
        ChannelInput,
        EpisodicMemory,
        InputSender,
        LevelField,
        Memory,
        Modality,
        Placement,
        PlanningLabel,
        PlanningRound,
        RecordedCall,
        RecordedInputMessage,
        RecordedMessageDevices,
        RecordedMessageScore,
        RecordHome,
        ReplyCapability,
        SayField,
        ScheduledTask,
        Speaker,
        StageEntry,
        ToolCall,
    )
    from ai_assistant.orchestration.channel_kinds import LinkRead
    from ai_assistant.orchestration.cut import Block, ChosenBy, RerunGround, RunBlocks, TakenCut
    from ai_assistant.orchestration.matters import InputStanding, Named, Offer
    from ai_assistant.orchestration.person_block import PersonBlock

_log = structlog.get_logger(__name__)

#: The stages whose runs a record names its shown by (ADR-0394 §3:2), as a run's blocks
#: name them (:attr:`~ai_assistant.orchestration.cut.RunBlocks.stage`): an understanding
#: version's run by its version, and a planning round's by its id. A digest's shown is
#: written by digesting from its own calls, as two digests of one result may run at once.
_UNDERSTANDING_RUN: Final = "understanding"
_PLANNING_RUN: Final = "planning"


class SaidCame(StrEnum):
    """Where a step of a work's say and level came (ADR-0397 §7:4's step).

    Closed, **added to and never renamed**: a code the freezing count names.
    """

    START = "start"
    """Its inputs as it started: its trigger's."""
    RUN = "run"
    """A block a run put in front of its model."""
    JOIN = "join"
    """An input that joined it."""
    RELAY = "relay"
    """A relay mark: the trigger's, or a joined input's own."""


class ShownSource(StrEnum):
    """What a work is shown at its start whose stamp is a kept step of its score (ADR-0445 §6:2).

    Each the hub's text at ``HUB_STAMP`` (ADR-0445 §2:2): no chat's own stamp is one, PT-b
    adding those (§2:3). Kept in memory alone, and stored by no record.
    """

    DECLARATIONS = "declarations"
    """Every declaration the running hub makes (ADR-0424 §2:1)."""
    CONNECTIONS = "connections"
    """Every connection that is no chat: the schedule, the approvals, each account
    connection and a place of a channel no kind declares (ADR-0424 §2:2, §2:3)."""
    SYSTEM_PROMPT = "system_prompt"
    """The system prompt (ADR-0420 §10:3's first limb)."""
    TIME = "time"
    """The time (ADR-0420 §10:3's first limb)."""
    HUB_TEXT = "hub_text"
    """Every block hub code writes from nothing private (ADR-0420 §10:3's first limb, ADR-0414
    §3:6); a block it builds from stored records is not one (ADR-0445 §2:4)."""
    RUN_APPROVED = "run_approved"
    """``run_approved``, offered on every round with no declaration (ADR-0445 §6:3)."""


@dataclass(frozen=True, slots=True)
class ShownStamp:
    """One kept step of the activation's score: what a work was shown, and its stamp.

    Attributes:
        source: What the work was shown.
        stamp: Its stamp, which the activation's score holds from the moment it was kept.
    """

    source: ShownSource
    stamp: Stamp


#: ADR-0445 §2:2, §6:2, §6:3: the hub's stamps, one kept step for each source, every
#: activation's from admission whether or not what it stamps is used (ADR-0420 §10:6). Each
#: is :data:`~ai_assistant.core.types.HUB_STAMP`, so the score holds it once.
HUBS_SHOWN: Final[tuple[ShownStamp, ...]] = tuple(
    ShownStamp(source=one, stamp=HUB_STAMP) for one in ShownSource
)


def _shown_at_admission() -> tuple[ShownStamp, ...]:
    """The kept steps every activation holds from admission (:data:`HUBS_SHOWN`)."""
    return HUBS_SHOWN


@dataclass(frozen=True, slots=True)
class PlacedSaidStep:
    """One step of :meth:`ActivationState.said_steps`, with where it came.

    Attributes:
        came: Where it came.
        reads_from: How many of the work's kept runs (:attr:`ActivationState.run_blocks`)
            hold what was put in front of a model before it, so every run from this one
            on holds only what was read after it: none for the start, the runs kept by
            then for a join or a relay mark, and the run's own and every earlier one for
            a block of a run.
        step: The step.
        rerun_began: Whether it came once the work's re-run had begun: the second pass's
            runs, and each join or relay mark kept after the re-run began.
    """

    came: SaidCame
    reads_from: int
    step: SaidStep
    rerun_began: bool = False


@dataclass(frozen=True, slots=True)
class _TakenIn:
    """One thing the fold takes in after the work's start (:meth:`ActivationState._taken_in`).

    Attributes:
        at: How many kept runs came before it, for an arrival; its own index, for a run.
        order: An arrival's order among the work's arrivals; ``-1`` for a run.
        joined: An arrival's input; ``None`` for a relay mark, and for a run.
        run: A run's blocks; ``None`` for an arrival.
    """

    at: int
    order: int = -1
    joined: JoinedInput | None = None
    run: RunBlocks | None = None


@dataclass(frozen=True, slots=True)
class WriteScore:
    """What a record a work writes is scored from, read at one moment (ADR-0438 §3).

    For the length of the build (§1:2): the build's score for the write (§3:2), ADR-0417
    §9's conversion of the work's say and level at the privacy the write takes, and, for
    a call run under a ticket, its tapper's voice at the same privacy beside it; taken
    together with the activation's score as the write takes it in (§3:1, §3:3), and no
    other stamp.

    Attributes:
        said: The work's say and level as its state holds them at the write
            (``ActivationState.said_now``).
        carried: The activation's score as the write takes it in
            (``ActivationState.carried_score``).
        beside: For a call run under a ticket, the say and level the build gives what it
            writes (``ActivationState.call_said``); ``None`` for every other write.
    """

    said: tuple[SayField, LevelField]
    carried: Score
    beside: tuple[SayField, LevelField] | None = None

    def built(self, placement: Placement) -> Score:
        """The build's score for the write at ``placement`` (ADR-0438 §3:2), as built.

        The work's say and level converted, taken together with the ticket's voice
        converted at the same privacy where the write is a ticketed call's (§4:1).
        """
        score = converted_score(*self.said, placement)
        if self.beside is not None:
            score = scores_together(score, converted_score(*self.beside, placement))
        return score

    def at(self, placement: Placement) -> Score:
        """The record's score at ``placement`` (ADR-0438 §3:1).

        The activation's score as the write takes it in, taken together with
        :meth:`built`.
        """
        return scores_together(self.carried, self.built(placement))


def _held_as_unknown(stamp: Stamp) -> Stamp:
    """``stamp`` with its speaker held as Unknown where it is a person's (ADR-0438 §3:3).

    At that stamp's own viewers; an entity's stamp, the hub's among them, and Unknown's
    stay as they are.
    """
    speaker = stamp.speaker
    if isinstance(speaker, str) and identity_kind(speaker) is IdentityKind.PERSON:
        return Stamp(speaker=UNKNOWN, viewers=stamp.viewers)
    return stamp


def _live_stamp(read: LinkRead) -> Stamp:
    """A sender as its reader read the link when its input was taken in (ADR-0441 §4:2).

    The speaker it was read as, at the sureness read then by ADR-0417 §2:3's conversion:
    ``strong`` as ``normal``, and a sender read at none, or read as Unknown, as Unknown's
    stamp. Its viewers are anyone, read by nothing (§4:4).
    """
    speaker = read.sender.speaker
    level = read.level
    if isinstance(speaker, Unknown) or level <= Sureness.NONE:
        return Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())
    sureness = Sureness.NORMAL if level >= Sureness.STRONG else level
    return Stamp(speaker=speaker, viewers=Viewers.anyone(), sureness=sureness)


class Commitment(StrEnum):
    """What acting's commitment step found before a round's act (ADR-0349 §7:14)."""

    COMMITTED = "committed"
    """The activation is committed, if it was not already, and the round runs."""

    STOPPED = "stopped"
    """The stop mark is set: the round runs nothing, and the pass ends on the stop
    (ADR-0297 §4)."""


@dataclass(frozen=True)
class CaptureFacts:
    """The policy facts a capture path supplies.

    The episode's ``content`` is not among them: it is derived from the processing
    record by one rule at the write (ADR-0284 §7:1).
    """

    modality: Modality
    supplied_withheld: bool
    derived_from_external: bool


@dataclass
class EpisodeProgress:
    """What one activation's episode writes are known to have done (ADR-0286 §2-§5, §8).

    The writer keeps it from the admission write until the capture settles, and reads
    nothing else to decide whether to continue: each write after the first is
    conditioned on the stored record carrying exactly :attr:`written`, or, after a
    write whose outcome is not known, exactly :attr:`uncertain` (§3:4).
    """

    #: ``activation:<activation_id>`` (ADR-0283 §2).
    address: str
    #: The admission write's one capture timestamp (§2:2, as ADR-0287 left it):
    #: ``occurred_at``, ``expires_at``, the placement's ``set_at`` and the instant
    #: ``record_turn`` carries all reuse it.
    captured_at: datetime
    #: The home of the work the capture is for, read as capture is tracked, before its
    #: first await (ADR-0383 §4:1): what forgetting a conversation judges a capture in
    #: flight by, so it marks those of the domain it forgets alone (ADR-0385 §5:4).
    home: RecordHome
    #: The record the store is known to carry: the last write that returned.
    written: EpisodicMemory | None = None
    #: The record a write whose outcome is not known carried, until a read settles it.
    uncertain: EpisodicMemory | None = None
    #: An episode may stand at the address, so ending capture owes its deletion.
    possible: bool = False
    #: Capture ended (§5): nothing further is written for this activation.
    ended: bool = False
    #: The freezing write is confirmed (§4).
    frozen: bool = False
    #: A record-scoped ``forget`` named this address while the capture was in flight
    #: (§8).
    forgotten: bool = False
    #: The conversation the activation was started from, as far as it is known: what
    #: forgetting a conversation marks its in-flight captures by (ADR-0293 §2:6).
    conversation_id: str | None = None


@dataclass
class ActivationState:
    """Mutable facts confined to the worker owning one admission."""

    trigger: RecordedChannelTrigger
    activation_id: str | None
    started_at: datetime | None
    conversation_id: str | None
    facts: CaptureFacts | None = None
    #: The response the episode records (its ``outcome``): the phases' last message,
    #: set when the pass captures.
    response: str | None = None
    spoken_degraded: bool = False
    no_words: bool = False
    #: The phases ended the pass without finishing it, having returned rather than
    #: raised: the round limit or the loop guard ended it, or its last message was
    #: refused or lost with none recorded after it (ADR-0317 §3:2-§3:4). Never set for
    #: an activation that ended silent, which has finished (§2). The *couldn't finish*
    #: message is owed, so the pass is classified ``failed / processing_failed``
    #: (ADR-0275 §5:3's sixth row, ADR-0317 §3:5) and the current state reads
    #: *couldn't finish* beside that message (ADR-0293 §8:3). A stop still classifies
    #: first: a stop is no failure (ADR-0297 §4).
    unfinished: bool = False
    #: The episode's id once its conversation recorded the turn (ADR-0283 §7:1): set
    #: when ``ConversationStore.record_turn`` returned the conversation, so the
    #: episode is on the channel. ``None`` for a standalone capture and for a
    #: conversational one that never got that far.
    recorded_episode_id: str | None = None
    understanding: tuple[ActivationUnderstanding, ...] = ()
    understanding_elided: int = 0
    understanding_omitted: UnderstandingOmission | None = None
    understanding_unparseable: bool = False
    #: ADR-0281 §6: recall's decision, held once the stage ends and written with the
    #: stage's append (ADR-0286 §3). ``None`` where recall made no decision on the pass.
    recall: ActivationRecall | None = None
    #: ADR-0308 §2, §7: recall's second decision, made on what understanding found, held
    #: once that run ends and written with its stage's append, as the first's is.
    recall_second_run: ActivationRecall | None = None
    #: ADR-0307 §2:3-§2:4, §5:7: the planning rounds and the labels they and the
    #: digests assigned, and ADR-0308 §5:2's digests, each added as its recorder is
    #: called and written with the append that follows (ADR-0286 §3).
    rounds: tuple[PlanningRound, ...] = ()
    labels: tuple[PlanningLabel, ...] = ()
    digests: tuple[ActivationDigest, ...] = ()
    #: ADR-0356 §8:2, §8:6: one entry for each call a round proposed, each added once its
    #: outcome is known, or with none at the freeze, and written with the append that
    #: follows, as a round is.
    call_records: tuple[RecordedCall, ...] = ()
    #: Whether a recorder is extending the episode, and the owner's next append, owed
    #: to the recorders that added to the record since its current one began. The
    #: writer's append reads, then writes conditioned on what it read, so two at once
    #: would end capture (ADR-0286 §3:4): the recorder extending it owns the appends,
    #: and a recorder that finds it owned awaits the owner's next append, which carries
    #: its addition, resolved ``True`` once it returned, or ``False`` where the owner
    #: stopped first. No lock is taken (ADR-0306 §5:17).
    extending: bool = field(default=False, repr=False, compare=False)
    extension: asyncio.Future[bool] | None = field(default=None, repr=False, compare=False)
    #: ADR-0280 §6: the stages the controller ran, readable while the pass runs and
    #: written as each ends (ADR-0286 §3), bounded at ``stage_limit`` entries.
    stages: StageRecord = field(default_factory=StageRecord)
    stage_limit: int = DEFAULT_STAGE_RECORD_LIMIT
    #: ADR-0280 §3: the pass's working set — the decisions its stages made, which
    #: the rules read. Held here while the pass runs and never persisted; its shape
    #: is the engine's, which is the one component that knows each decision's type.
    working: object | None = None
    #: ADR-0223's value for this pass's episode, once the pass holds it: computed over
    #: its own supply (§3:2) or retained from a parked turn (§3:3). ``None`` until
    #: then. ADR-0286 §4:3 carries the latest value into every append after that.
    derived_from_external: bool | None = None
    #: The writer's account of this activation's episode, from its admission write.
    capture: EpisodeProgress | None = field(default=None, repr=False)
    #: ADR-0347 §4:1: the story store's position, read by the admission write and
    #: recorded on the episode beside ``started_at``. ``None`` until that write reads
    #: it, and where it could not; never changed once read, as the record keeps it.
    stories_position: int | None = None
    #: ADR-0297 §3: the stop mark, set by :meth:`stop` and never cleared. The
    #: controller reads it before each evaluation of the rules and once each stage's
    #: result is in hand (§4), and a resume reads it before it composes.
    stopped: bool = field(default=False, init=False)
    #: ADR-0332 §3:2, ADR-0349 §3:5: the committed mark, set by acting's commitment step
    #: (:meth:`commit`) before its first call that is not a pure read, or the round's
    #: message, and by an absorption or a take of this activation (§7:7, §7:21); never
    #: cleared. Once set, nothing absorbs it.
    committed: bool = field(default=False, init=False)
    #: ADR-0349 §7:7, §7:21: the inputs it took in beside its trigger's, in the order it
    #: took them in, each naming the activation it was absorbed from or whose offered
    #: input it took; recorded on the episode's ``joined``.
    joined: tuple[JoinedInput, ...] = field(default=(), init=False)
    #: How many of :attr:`joined` a merge brought, each covered by the understanding
    #: version that named it or the meaning its offer carried (§7:9).
    merge_covered: int = field(default=0, init=False)
    #: The order the engine admitted it in, by which "started before" is read (§7:5).
    order: int = field(default=0, init=False)
    #: ADR-0349 §7:5: who wrote the trigger's input, as the links identify its senders,
    #: and what it carries; set when the pass begins. ``None`` until then, and on an
    #: activation no person sent: it shares nothing (§5:3-§5:5).
    standing: InputStanding | None = None
    #: ADR-0368 §2: the three facts — whom it is for, whose authority it carries and its
    #: level — as :func:`admit_channel` derived them from its requesters and its trigger's
    #: score when it started, never by a model (§2:4), and stored by no record (ADR-0418
    #: §5:7). As each input joins they stand as :attr:`work_facts` derives them. ``None``
    #: for a state built without them, or where deciding them failed: no reader reads such
    #: a work as any person's (§9:1, §9:5).
    started_facts: WorkFacts | None = None
    #: ADR-0418 §5:1, §5:4: the work's requesters, found once by :func:`admit_channel`
    #: when it starts and never changed, a join adding none; written on the episode's
    #: record. Its facts are derived from them and its inputs' scores (§5:7). ``None`` for a
    #: state built without them, which records Unknown, the lowest voice (ADR-0413 §2:3).
    requesters: tuple[Speaker, ...] | None = None
    #: ADR-0402 §2:1, §2:2: for a tap's outcome's work, the facts its tap gives it, its
    #: tapper's authority at the level the tap came by, which are its :attr:`started_facts`
    #: (§1:2, the count mode's reading having left with the check's swap, ADR-0441 §8:1);
    #: ``None`` for every other work, an expiry's included, and where deciding them failed.
    tapped_facts: WorkFacts | None = None
    #: ADR-0407 §10:2: the tap that answered each ticket this work has held, by its
    #: request, as the round's tickets were read (:meth:`hold_taps`), never by a model:
    #: what a call run under one contributes carries its tapper's voice alone
    #: (:meth:`call_said`). Only added to, so a ticket spent stays readable.
    ticket_taps: dict[str, ApprovalTap] = field(default_factory=dict, init=False)
    #: ADR-0397 §7:1, §7:6: whether the check's mode decides, the work's **one reading** of
    #: it, handed in by :func:`admit_channel` from the engine's mode at every place the
    #: engine admits a work, and never changed. Read by the cut's keeping and what a call
    #: under a ticket writes (ADR-0441 §8:2), and by nothing the check reads: its facts are
    #: the deciding limb's whatever it is (§8:1). Its sight takes no bound from its say,
    #: whatever the mode (ADR-0407 §7:2).
    check_decides: bool = False
    #: The trigger's messages, each kept apart and dated, as the pass took them in: what
    #: an absorption or a take brings (ADR-0349 §7:7, §7:21). The line records the same
    #: on its trigger (ADR-0323 §5:4); the hub chat's trigger records none, so its
    #: messages are held here.
    input_messages: tuple[RecordedInputMessage, ...] = ()
    #: Its inputs' senders as their readers read the links, its trigger's and each joined
    #: input's: what the sender line names, live and never stored (ADR-0439 §5:4, §5:5),
    #: carried into a work that absorbs or takes its inputs (:meth:`held_reads`).
    sender_reads: SenderReads = field(default=NO_READS, repr=False, compare=False)
    #: The clock it was admitted by, the engine's: what a take of an offer reads when
    #: it was taken, which each input it appends records as when it joined (ADR-0332
    #: §3, ADR-0349 §7:21), as the absorption step's own instant stamps an absorption's.
    #: ``None`` for a state built without one, whose takes keep the offer's instant.
    clock: Clock | None = field(default=None, repr=False, compare=False)
    #: ADR-0393 §4:4's end, as the engine was built (ADR-0394 §3:4, ADR-0396 §8:2): whether
    #: this work's mark is recorded, the one answer
    #: :func:`~ai_assistant.orchestration.mark_recording.mark_recorded` gives, handed in at
    #: admission and never changed. ``False`` while either mode counts: every record the
    #: work writes is then scored for its home's people, no shown and no mark is written,
    #: and every stored byte is what it was before. ``True`` only where both decide, and then
    #: each write the work makes is scored as ADR-0393 §4:3 rules, read here by every write
    #: and worked out by none.
    records_mark: bool = False
    #: ADR-0361 §6:3: for an approval's activation, the asking activation its input is
    #: meant for by code's link, which its understanding's ``continues`` names and the
    #: takeover step offers the input to without reading §7:5's third condition (§6:4).
    #: ``None`` for every other activation.
    meant_for: str | None = None
    #: ADR-0382 §2:1-§2:2, ADR-0387 §2:2: for an approval's work, each place an input of
    #: the asking activation came from, as code read them from that activation for the
    #: work's place list, kept for the work; none where it could not be read (ADR-0382
    #: §4:4), and none for every other work. Read by :attr:`own_places` alone.
    asked_places: tuple[str, ...] = ()
    #: ADR-0349 §7:7: the activation that absorbed this one, where one did.
    absorbed_by: str | None = field(default=None, init=False)
    #: §7:21: the older activation that took this one's offered input, where one did.
    handed_to: str | None = field(default=None, init=False)
    #: §7:10: each activation it absorbed or whose offered input it took, and in turn each
    #: one those had, in the order they were taken in: whose findings planning is shown.
    merged: tuple[str, ...] = field(default=(), init=False)
    #: §7:25: each activation it waits on, reached under §7:17, in the order reached.
    waits_on: tuple[str, ...] = field(default=(), init=False)
    #: §7:20-§7:23: the older activation its own open offer is made to, while it is open.
    offered_to: str | None = field(default=None, init=False)
    #: §7:23: each decline of its offer, by the older that declined, with the reason.
    declined: tuple[tuple[str, str], ...] = field(default=(), init=False)
    #: §7:19: the offers open to this activation, by the offering activation, in the
    #: order they were made.
    offers: dict[str, Offer] = field(default_factory=dict, init=False, repr=False)
    #: §7:22: the offers ever made to it that it did not take, open, declined or
    #: withdrawn, each counted toward ``held_input_limit`` from when it was made.
    offers_untaken: int = field(default=0, init=False)
    #: ADR-0349 §10:4: the takeover decision for each understanding version that named an
    #: activation in ``continues``: each one named and what became of it. The working
    #: set's, never persisted.
    takeovers: dict[int, list[Named]] = field(default_factory=dict, init=False, repr=False)
    #: §10:4's last sentence: each take this activation made of an offer, recorded in its
    #: decisions too.
    took: list[Named] = field(default_factory=list, init=False, repr=False)
    #: ADR-0338 §7:1: the activation's person block, assembled once, before understanding,
    #: and read by every planning round, which writes back what §7:10 drops from it.
    #: ``None`` for an activation that is no person's, before assembly, or where no
    #: person-model store is wired.
    person_block: PersonBlock | None = field(default=None, init=False)
    #: Whether the block's assembly was made, whatever it gave: it is made once.
    person_block_assembled: bool = field(default=False, init=False)
    #: ADR-0410 §2:2, §2:3: the voices what the work is shown without asking is chosen by,
    #: read once, at the block's assembly or, in a work that is no person's, as its first
    #: understanding run is built, and read by every later run. Set by
    #: :func:`~ai_assistant.orchestration.cut.shown_chosen_by` alone; ``None`` until then.
    shown_chosen_by: ChosenBy | None = field(default=None, init=False)
    #: ADR-0383 §6:4 to §6:6: the work's sight, made by code when its facts are first
    #: recorded and made again each time they are recorded again, never wider. Read through
    #: :attr:`sight`; made by :meth:`_see` alone, and by no stage (§9:2).
    _sight: Sight | None = field(default=None, init=False, repr=False)
    #: ADR-0455 §3:3: the writing sight, the work's bounds by requester and by sender alone
    #: (ADR-0452 §4:3), made by :meth:`_see` beside the work's sight each time it makes that
    #: one, and by no stage (ADR-0383 §9:2). Read through :func:`writing_sight` alone, by
    #: the write checks ADR-0452 §4:3 names and the plan store they write through.
    _writing_sight: Sight | None = field(default=None, init=False, repr=False)
    #: Every memory of the person block the activation was given, to understanding or to
    #: a planning round, kept whatever is dropped from the block later (§7:10): what
    #: capture's placement inherits from (ADR-0309 §5:10, ADR-0217 §3), even where no
    #: round is planned.
    person_given: tuple[Memory, ...] = field(default=(), init=False)
    #: ADR-0394 §4:1: the work's cut as code took it, once its first pass's understanding
    #: was recorded, with that pass's blocks; ``None`` until then. Set by :meth:`take_cut`
    #: alone, once, and read through :attr:`cut`, which meets it with each later join.
    taken_cut: TakenCut | None = field(default=None, init=False)
    #: ADR-0394 §3:1: each run's blocks, an understanding version's and a planning round's,
    #: in the order run, which the keeping meets the mark with. Added by :meth:`ran` alone.
    run_blocks: tuple[RunBlocks, ...] = field(default=(), init=False)
    #: ADR-0394 §3:2, ADR-0372 §6:8: how many of :attr:`run_blocks`, from the first, count
    #: for nothing toward the mark: none, until a re-run says the runs kept by then were its
    #: first pass's (:meth:`rerun_mark`, the one place that sets it).
    _runs_discounted: int = field(default=0, init=False, repr=False)
    #: ADR-0394 §3:3: how many of :attr:`run_blocks` were kept when the cut was taken, so a
    #: run kept after it is one that follows the cut; ``None`` until the cut is taken. Set
    #: by :meth:`take_cut` alone, once.
    _runs_at_cut: int | None = field(default=None, init=False, repr=False)
    #: The briefing's blocks and the cut they were last counted against (the
    #: coordinator's reading 6): counted again when a join narrows the cut.
    briefing: tuple[tuple[Block, ...], PeopleSet] | None = field(default=None, init=False)
    #: ADR-0394 §4:3, §4:6: how many understanding versions the work had recorded when it
    #: re-ran, elided ones counted, each its first pass's; ``None`` until it re-runs. Set
    #: by :meth:`rerun_begins` alone, once.
    rerun_replaced: int | None = field(default=None, init=False)
    #: ADR-0412 §4:3: understanding's first run asked to look narrower, in a work where the
    #: ask answers (:func:`~ai_assistant.orchestration.cut.ask_answers`): one of the grounds
    #: the re-run is owed on. Set by :meth:`asked_narrower` alone, once; never stored.
    narrower_asked: bool = field(default=False, init=False)
    #: ADR-0412 §4:3, §4:4: the work re-ran on understanding's ask, so from its re-run's
    #: beginning its second pass and every later stage is put in front of what its sight
    #: admits, with no bound from its starting privacy
    #: (:func:`~ai_assistant.orchestration.cut.keeping`). Set by :meth:`rerun_begins`
    #: alone, once; never stored (ADR-0398 §4:7).
    looks_narrower: bool = field(default=False, init=False)
    #: ADR-0394 §4:3, ADR-0349 §7:15: where the mode decides, the work's first pass is
    #: recorded and it may yet re-run: from the record of its first version until code has
    #: taken its cut and found no re-run owed, or until its re-run begins. A work in this
    #: state is not settled for the waits on it. Set by the engine; never while it counts.
    rerun_pending: bool = field(default=False, init=False)
    #: ADR-0455 §5:2, ADR-0457 §7: the channel's second read of its window, for the input
    #: it brought in, bounded to what its first read could have held: its reader's
    #: ``windowed`` handed again the input and the first read's moment, through the sight it
    #: is handed, giving its ``TranscriptWindow``. Set by the engine once a channel's reader
    #: has read the window; read once,
    #: at a re-run's start after understanding's ask; never stored. ``None`` for a work
    #: whose window no reader brought in.
    window_again: Callable[[Sight], Awaitable[object]] | None = field(
        default=None, init=False, repr=False
    )
    #: ADR-0394 §4:6: the re-run as the episode records it, unset until the second pass's
    #: run of recall ends and then set once (:meth:`rerun_recalled`).
    rerun: ActivationRerun | None = field(default=None, init=False)
    #: ADR-0395 §5:1: whether the work's say has taken in what its first run of recall
    #: (:attr:`recall`) showed, recall's second run (:attr:`recall_second_run`) and its
    #: re-run's (:attr:`rerun`): each set once a run that counts for the say is handed that
    #: run's records, whether or not the run then records a version, and never unset. Each
    #: write of its episode takes the run in from then (:meth:`ran`; ADR-0435 §2:2).
    #: Never stored.
    recall_handed: bool = field(default=False, init=False)
    second_recall_handed: bool = field(default=False, init=False)
    rerun_recall_handed: bool = field(default=False, init=False)
    #: ADR-0404 §2:2, §4:2: the say, the level and the mark the work's first pass held when
    #: the cut found its re-run owed, its run of understanding taken in; ``None`` until
    #: then, and for every work whose re-run is never found owed. Set by
    #: :meth:`rerun_found` alone, once.
    _first_pass: tuple[SayField, LevelField, PeopleSet | None] | None = field(
        default=None, init=False, repr=False
    )
    #: ADR-0395 §5:1, §5:4: what came to the work beside its runs, in the order it came,
    #: each with how many of :attr:`run_blocks` were kept by then, so the fold takes each
    #: in where it came (:meth:`said_steps`): an input that joined, and ``None`` for the
    #: first understanding version that marks the trigger's input relayed. A relay mark
    #: holds for the rest of the work (ADR-0351 §5:9), a re-run's second pass included, so
    #: it is added once and never taken out. Added by :meth:`take_inputs` and
    #: :meth:`understood` alone.
    _arrivals: tuple[tuple[int, JoinedInput | None], ...] = field(
        default=(), init=False, repr=False
    )
    #: Whether :attr:`_arrivals` holds the trigger's relay mark.
    _relayed: bool = field(default=False, init=False, repr=False)
    #: ADR-0418 §8:3, ADR-0438 §7:3: the stamps every lowering an understanding version
    #: recorded adds, each kept once from the version that recorded it, a kept step of
    #: :attr:`activation_score` (:attr:`lowered`). Held on the activation (ADR-0413 §7:5),
    #: so a later version's ``none``, an elided version and a re-run take none out: a
    #: lowering only lowers (§7:2). Added by :meth:`understood`, and by :meth:`take_inputs`
    #: for a work whose inputs it takes in.
    _lowered: tuple[Stamp, ...] = field(default=(), init=False, repr=False)
    #: ADR-0445 §6:2, ADR-0438 §7:3: the stamps of what the work is shown at its start, each
    #: a kept step of :attr:`activation_score` from admission (:attr:`shown_stamps`). Set as
    #: the state is made, which is the work's admission, and never taken out, so a re-run
    #: keeps them: no run's block is one, and §2:6's discount does not reach them.
    _shown: tuple[ShownStamp, ...] = field(
        default_factory=_shown_at_admission, init=False, repr=False
    )
    #: ADR-0420 §6:2, ADR-0449 §2:2, §3:1: the work's starting privacy, fixed by
    #: :func:`admit_channel` alone, once, when it admits the work, and never changed after.
    #: Read through :attr:`starting_privacy`; ``None`` only on a state built without
    #: admission, which reads its trigger's.
    _starting_privacy: Viewers | None = field(default=None, init=False, repr=False)
    #: ADR-0397 §7:4: how many of :attr:`_arrivals` were kept when the work's re-run
    #: began, so a count tells a join or a relay mark of the first pass from one of the
    #: second; ``None`` until it re-runs. Set by :meth:`rerun_begins` alone, once.
    _arrivals_at_rerun: int | None = field(default=None, init=False, repr=False)
    #: ADR-0395 §5:6: the say and level the work's episode carries as its last write
    #: took them, each write's met with the one before; ``None`` before its first write.
    #: Set by :meth:`episode_said` alone.
    _episode_said: tuple[SayField, LevelField] | None = field(default=None, init=False, repr=False)
    _episode_score: Score | None = field(default=None, init=False, repr=False)
    #: The finalization reading was taken (ADR-0280 §6:2): an activation the
    #: controller never ended gains its end entry there, so for a stop it has ended
    #: from that reading on, whether or not the record carries the entry yet.
    _finalized: bool = field(default=False, init=False, repr=False)
    _last_understanding_version: int = field(default=0, init=False, repr=False)
    #: How many inputs each recorded understanding version covers: those the activation
    #: held when the stage that recorded it began (ADR-0332 §3:9, §3:10).
    _covered: dict[int, int] = field(default_factory=dict, init=False, repr=False)

    def gave_person_memories(self, memories: Sequence[Memory]) -> None:
        """Hold memories of the person block the activation was given (ADR-0338 §7:1).

        Args:
            memories: What a stage was shown of the block, each held once.
        """
        held = {id(one) for one in self.person_given}
        self.person_given = (*self.person_given, *(one for one in memories if id(one) not in held))

    @property
    def ended(self) -> bool:
        """Its end entry is appended, by the controller or at finalization (ADR-0297 §3:2)."""
        return self.stages.ended or self._finalized

    def stop(self) -> bool:
        """Set the stop mark, unless the activation has ended (ADR-0297 §3:3).

        The test and the set are **one synchronous step with no await between them**,
        and every end entry is appended in a synchronous step of its own on the same
        event loop, so the two are totally ordered: either the mark is set first and
        the pass's end entry will be the stop's, or the end entry was appended first
        and this finds the activation ended. A mark already set on an activation
        still running is found set, which is a repeated stop's retry of the record
        (§3:7); once the end entry is appended, the activation has ended whatever the
        mark says.

        Returns:
            Whether the activation was still running, its mark now set — ``False``
            exactly where its end entry was already appended, and nothing changed.
        """
        if self.ended:
            return False
        self.stopped = True
        return True

    @property
    def place(self) -> ChannelIdentity | None:
        """The place the activation was started from, where its target names one.

        The hub chat's conversation, the line's chat, an event's channel, the schedule:
        what caused it, and nothing more (ADR-0349 §2:1).
        """
        target = self.trigger.target
        return target if isinstance(target, ChannelIdentity) else None

    @property
    def own_places(self) -> tuple[str, ...]:
        """The work's own places, each once in order (ADR-0387 §2), decided here alone.

        The place each input it holds came through, its trigger's and each joined
        input's, absorbed or taken, as its inputs record them (§2:1, ADR-0367 §4:7); and,
        in an approval's work, each place its request was asked from (§2:2,
        :attr:`asked_places`). No other place is its own, not a task's suggested places
        and not any other connection it is shown (§2:3). Code reads them from the work's
        inputs, never from a model's output or an input's text (§2:4).

        The writes of the work's own turn go into these places outside the filter, and
        whether one still stands is answered outside it (§3:1, §4:2); every other place
        is reached through the store bound to the work's sight (§3:2, §4:3).
        """
        held = places_inputs_came_from(self.trigger, self.joined)
        return tuple(dict.fromkeys((*held, *self.asked_places)))

    def owns(self, place: str) -> bool:
        """Whether ``place`` is one of the work's :attr:`own_places` (ADR-0387 §2:4)."""
        return place in self.own_places

    @property
    def recorded_mark(self) -> PeopleSet | None:
        """The mark the work's writes are scored from (ADR-0393 §4:3): ``None`` while §4:4 holds.

        The work's :attr:`mark` as it stands, once ADR-0393 §4:4 has ended
        (:attr:`records_mark`); ``None`` while it holds, and for a work with no floor,
        which has no mark (ADR-0394 §3:2): every write of either is scored as before.
        """
        return self.mark if self.records_mark else None

    def score_for(self, home: RecordHome) -> Placement:
        """The score a record this work writes in ``home`` carries (ADR-0393 §4:3, §4:4).

        :meth:`score_at`, at a reading of the clock the work was admitted by; a state built
        without one has no reading, and its score no instant.

        Args:
            home: The home of the record written: a story's, a note's or a message's.

        Returns:
            The score.
        """
        return self.score_at(home, self._reading())

    def score_at(self, home: RecordHome, at: datetime | None) -> Placement:
        """The score a record this work writes in ``home`` at ``at`` carries (ADR-0393 §4:3).

        While §4:4 holds, and for a work with no mark, the home's people of the record
        written, set by a write's rule and so ``DERIVED`` (§4:1): exactly the score every
        record a work wrote before. Once it has ended, every record a work writes other
        than a message it sends takes its mark then (ADR-0372 §3:3), set by the write's
        rule: anyone where the mark is anyone, and otherwise the named set it is.

        Args:
            home: The home of the record written.
            at: The write's own clock reading, or ``None`` for none.

        Returns:
            The score.
        """
        mark = self.recorded_mark
        if mark is None:
            return home_score(home, at=at)
        return score_of(mark, at=at)

    def sent_score(
        self, home: RecordHome, audience: PeopleSet, *, on_a_yes: bool = False
    ) -> Placement:
        """The score a message this work sends into a place carries (ADR-0412 §6:1, §5:5).

        While §4:4 holds, and for a work with no mark, the home's people of the message, as
        every record a work writes (ADR-0393 §4:4). Once it has ended, the mark the work
        carries when it sends it, its privacy then, not met with the place's audience
        (ADR-0412 §6:1, superseding ADR-0396 §8:3 and ADR-0372 §3:2 there): a private
        message keeps its privacy wherever it is said, and an ordinary one in a place set
        wider keeps the work's. A message sent on a yes beyond its mark takes the place's
        audience (ADR-0412 §5:5, ADR-0396 §8:3's last limb), the work's mark staying as it
        was. The meet with each stored record the message names is the store's, in the step
        that writes it (ADR-0390 §5:5).

        Args:
            home: The home of the message.
            audience: The audience of the place it goes into, as its kind declares it: read
                for a message sent on a yes alone.
            on_a_yes: Whether it is sent on a yes, under its ticket (ADR-0396 §4:7).

        Returns:
            The score, at a reading of the work's clock.
        """
        mark = self.recorded_mark
        at = self._reading()
        if mark is None:
            return home_score(home, at=at)
        return score_of(audience if on_a_yes else mark, at=at)

    def mark_for(self, home: RecordHome) -> PeopleSet:
        """The mark a task or a request this work sets or asks records (ADR-0394 §3:5).

        The work's mark on its state when acting runs the call that sets it or asks; the
        home's people of the record while ADR-0393 §4:4 holds (§5:4), and for a work with
        no mark.

        Args:
            home: The home of the task or the request.

        Returns:
            The mark it records.
        """
        mark = self.recorded_mark
        return home_people(home) if mark is None else mark

    def _reading(self) -> datetime | None:
        """A reading of the clock the work was admitted by, or ``None`` with no clock."""
        return None if self.clock is None else self.clock()

    @property
    def inputs_held(self) -> int:
        """How many inputs it holds: its trigger's, and each a merge brought (ADR-0349 §9:2)."""
        return 1 + len(self.joined)

    def held_reads(self) -> Mapping[tuple[ChannelIdentity, int], LinkRead]:
        """Every sender read it holds, as a work taking its inputs in holds them.

        Its trigger's messages', under its place, as :func:`~ai_assistant.orchestration.
        matters.held_inputs` names its trigger's input, then each joined input's: the
        reads the sender line is built from (ADR-0439 §5:4), live and never stored.
        """
        if self.place is None:
            return dict(self.sender_reads.joined)
        return self.sender_reads.held(self.place, self.input_messages)

    def take_inputs(
        self,
        inputs: Sequence[JoinedInput],
        *,
        merged: Sequence[str],
        tapped: Sureness | None = None,
        reads: Mapping[tuple[ChannelIdentity, int], LinkRead] | None = None,
        lowered: Sequence[Stamp] = (),
    ) -> None:
        """Take in what a merge brings, in the step that stops the other (§7:7, §7:21).

        Each of ``inputs`` names the activation it came from, and is covered by the
        understanding version or the offer's meaning that brought it (§7:9), so no
        understanding runs again for it. ``merged`` are the activations whose findings
        planning is shown from here on (§7:10).

        No input records facts (ADR-0418 §5:7) and none adds a requester (§5:4): the
        work's facts as they stand are derived from its requesters and its inputs' scores
        (:attr:`work_facts`), so an input holding a requester's stamp at a lower sureness,
        a tap's outcome among them (ADR-0402 §3:1), lowers its level, and none adds to its
        authority (ADR-0368 §2:5). They are logged as they stand once the inputs joined.

        ``tapped`` is kept for its callers and read by nothing: a tap's outcome's input
        holds its tapper's stamp at the level the tap came by, which lowers this work's.
        ``reads`` are the inputs' senders as their readers read the links, which the
        sender line names (ADR-0439 §5:4): kept beside its own, never stored.
        ``lowered`` are the stamps the stopped work's understanding added to its score
        (:attr:`lowered`, ADR-0418 §8:3): kept as this work's own from here on, since no
        understanding runs again for what it brings, so a lowered request lowers whatever
        takes it in (ADR-0413 §7:2).
        """
        self.joined = (*self.joined, *inputs)
        self._keep_lowered(lowered)
        if reads:
            self.sender_reads = replace(
                self.sender_reads, joined={**self.sender_reads.joined, **reads}
            )
        # ADR-0395 §5:1: each joins the fold where it came, after every run kept by now.
        self._arrivals = (*self._arrivals, *((len(self.run_blocks), one) for one in inputs))
        self.merge_covered += len(inputs)
        self.merged = (*self.merged, *(one for one in merged if one not in self.merged))
        del tapped
        # One ``work_facts_recorded`` line per input that joined, as the facts stood once it
        # had, over every sender held by then.
        kept = self._kept_join_facts()[len(self.joined) - len(inputs) :]
        held = list(held_senders(self.trigger, self.joined[: len(self.joined) - len(inputs)]))
        for one, facts in zip(inputs, kept, strict=True):
            held.extend(one.senders)
            if facts is not None:
                logged_facts(facts, held, activation_id=self.activation_id, at="join")
        # ADR-0383 §6:6: the facts are recorded again, so the sight is made again, as the
        # meet of the one it had, and its senders now include the inputs that joined.
        self._see(at="join")

    def commit(self) -> Commitment:
        """Acting's commitment step, before a round's act (ADR-0349 §7:14).

        One synchronous step with no await between the check and the mark: where the
        stop mark is set, the round runs nothing; otherwise the activation is marked
        committed, if it was not already.

        Returns:
            What the step found.
        """
        if self.stopped:
            return Commitment.STOPPED
        self.committed = True
        return Commitment.COMMITTED

    def covers(self, version: int) -> int:
        """How many inputs the recorded understanding ``version`` covers (§3:9)."""
        return self._covered.get(version, 0)

    def recorded_round(
        self, planning_round: PlanningRound, labels: tuple[PlanningLabel, ...]
    ) -> None:
        """Add a planning round and the labels it assigned, after those recorded (§2:3).

        Once ADR-0393 §4:4 has ended the round records its shown (ADR-0394 §3:2, §3:3):
        the meet of the people of every block its rendering put in front of its model,
        which is the exchange planning hands each round, every earlier round's rendering
        held unchanged in it, and what this round's added; while §4:4 holds, none.

        Either way its score is the work's say and level as they stood when the round ran,
        converted with that shown as its reach (:meth:`run_score`, ADR-0417 §6's row): the
        round is recorded as it ends, every block its model was handed taken in by then, so
        the score planning wrote it with is kept while §4:4 holds.
        """
        if self.records_mark:
            planning_round = planning_round.model_copy(
                update={"score": self.run_score(self._planning_shown(planning_round.id))}
            )
        self.rounds = (*self.rounds, planning_round)
        self.labels = (*self.labels, *labels)

    def recorded_calls(self, entries: Sequence[RecordedCall]) -> None:
        """Add calls' entries, after those recorded (ADR-0356 §8:6)."""
        self.call_records = (*self.call_records, *entries)

    def recorded_digest(self, digest: ActivationDigest, labels: tuple[PlanningLabel, ...]) -> None:
        """Add a digest and the labels it took, after those recorded (ADR-0308 §5:2).

        The digest carries its shown as digesting wrote it from its own calls (ADR-0394
        §3:2), and only once ADR-0393 §4:4 has ended; while it holds, none is kept: a
        digest given narrower viewers keeps each speaker of its score, at that speaker's
        own sureness, with anyone as viewers (:func:`speakers_under`), so who spoke in the
        run is kept and only the shown is not (ADR-0417 §6's row).
        """
        if not self.records_mark and not privacy_of(digest.score).is_anyone:
            digest = digest.model_copy(
                update={"score": speakers_under(digest.score, Viewers.anyone())}
            )
        self.digests = (*self.digests, digest)
        self.labels = (*self.labels, *labels)

    def _planning_shown(self, round_id: str) -> PeopleSet:
        """A round's shown: every planning run's blocks kept up to and including its own.

        A round's model is handed the exchange whole, the briefing and every earlier
        round's report in it, each kept as the run that added it was handed it.
        """
        met = PeopleSet.anyone()
        for one in self.run_blocks:
            if one.stage != _PLANNING_RUN:
                continue
            met = people_meet(met, one.shown)
            if one.run == round_id:
                break
        return met

    def holds_external(self, *, value: bool) -> None:
        """Record ADR-0223's value as the pass now holds it (ADR-0286 §4:3)."""
        self.derived_from_external = value

    def omit(self, omission: UnderstandingOmission) -> None:
        """Record the branch that ended the pass without an understanding (ADR-0276 §5).

        The first branch taken is the one recorded: each value names where the pass
        ended, and a later step of a pass that already ended there cannot move it.
        A version recorded on this state outranks every omission at capture.
        """
        if self.understanding_omitted is None:
            self.understanding_omitted = omission

    def understanding_failed(self, failure: BaseException) -> None:
        """The stage was entered and raised: ``failed``, whatever the class (ADR-0276 §5).

        ``understanding_unparseable`` keeps ADR-0276 §6's reason when the event path
        maps the raise outward, so the record is the same on both paths.
        """
        self.omit(UnderstandingOmission.FAILED)
        if isinstance(failure, UnderstandingError):
            self.understanding_unparseable = True

    def next_understanding_version(self) -> int:
        """The version the next recorded understanding takes: one greater than the last."""
        return self._last_understanding_version + 1

    def understood(
        self, understanding: ActivationUnderstanding, *, limit: int, inputs: int = 1
    ) -> None:
        """Accumulate one version on the carrier, bounded at ``limit`` (ADR-0276 §7).

        ``inputs`` is how many inputs the version covers: those the activation held when
        the stage that recorded it began (ADR-0332 §3:9), which acting's commitment step
        reads (§3:5).

        Where more than ``limit`` versions have been recorded, the history keeps
        version 1 and the latest ``limit - 1``, in version order, and
        ``understanding_elided`` counts the versions dropped. The latest is never
        elided.

        Raises:
            ValueError: If ``understanding`` is not the next version, or ``limit`` is
                below 2 — a bound that keeps version 1 and the latest needs both.
        """
        if limit < 2:  # noqa: PLR2004 — version 1 and the latest
            msg = "the understanding history keeps version 1 and the latest (ADR-0276 §7)"
            raise ValueError(msg)
        if understanding.version != self.next_understanding_version():
            msg = "an understanding version is one greater than the last recorded"
            raise ValueError(msg)
        self._last_understanding_version = understanding.version
        self._covered[understanding.version] = inputs
        if understanding.relayed and not self._relayed:
            # ADR-0395 §5:4 as ADR-0407 §4:3 reads it: from the version that marks the input
            # relayed, it adds anyone's voice, and its sender's keeps its strength; the run
            # that recorded it is kept by now.
            self._relayed = True
            self._arrivals = (*self._arrivals, (len(self.run_blocks), None))
        # ADR-0418 §8:3: from the version that records it, the lowering's stamps stand in
        # the activation's score; ``none`` adds nothing.
        self._keep_lowered(self._lowering(understanding.unsure_of_requester))
        if self.records_mark:
            # ADR-0394 §3:2, §3:3: once §4:4 has ended, the version records its run's
            # shown, the meet of the people of every block its model was handed.
            understanding = understanding.model_copy(
                update={"score": self.run_score(self._understanding_shown(understanding.version))}
            )
        history = (*self.understanding, understanding)
        if len(history) > limit:
            self.understanding_elided += len(history) - limit
            history = (history[0], *history[len(history) - (limit - 1) :])
        self.understanding = history

    def _understanding_shown(self, version: int) -> PeopleSet:
        """A version's shown: the blocks of the run that recorded it, as its model was handed.

        The last run kept for the version is the one that recorded it: a run that recorded
        nothing is kept for the version it would have recorded, and the next run takes the
        same number. A version with no run kept, as a pass built with no blocks has, was
        shown nothing that names anyone, and its shown is anyone's.
        """
        run = str(version)
        for one in reversed(self.run_blocks):
            if one.stage == _UNDERSTANDING_RUN and one.run == run:
                return one.shown
        return PeopleSet.anyone()

    def resolved_conversation(self, conversation_id: str) -> None:
        """Use only the lifecycle's validated association, never a guessed neighbor."""
        self.conversation_id = conversation_id
        self.trigger = self.trigger.model_copy(
            update={
                "channel": ChannelIdentity(channel_type="conversation", instance_id=conversation_id)
            }
        )

    def processing(
        self, ended_at: datetime, failure: BaseException | None
    ) -> EpisodeProcessingRecord:
        """Build an immutable terminal record only when admission metadata is complete."""
        # ADR-0297 §3:2: the finalization reading ends the activation for a stop. Set
        # before anything here can raise, in the same synchronous step as the reading
        # of the mark below, so a stop either lands first and this reading is the
        # stop's, or finds the activation ended.
        self._finalized = True
        if self.activation_id is None or self.started_at is None:
            raise ValueError("activation admission metadata is incomplete")
        status, reason = terminal_status(self, failure)
        stages, stages_elided = self._stage_record(ended_at, failure)
        return EpisodeProcessingRecord(
            activation_id=self.activation_id,
            started_at=self.started_at,
            ended_at=ended_at,
            trigger=self.trigger,
            status=status,
            reason=reason,
            output_degraded=self.spoken_degraded,
            understanding=self.understanding,
            understanding_omitted=self._omission(),
            understanding_elided=self.understanding_elided,
            stages=stages,
            recall=self.recall,
            recall_second_run=self.recall_second_run,
            stages_elided=stages_elided,
            rounds=self.rounds,
            labels=self.labels,
            digests=self.digests,
            joined=self.joined,
            stories_position=self.stories_position,
            taken_over_by=self.taken_over_by if reason is ProcessingReason.STOPPED else None,
            call_records=self.call_records,
            requesters=self.requesters or (UNKNOWN,),
            # ADR-0417 §6's row: the floor is derived from the inputs' scores, and the mark
            # at freezing is taken into the episode's score, not held here.
            rerun=self.rerun,
        )

    @property
    def floor(self) -> PeopleSet | None:
        """The work's floor: the meet of its inputs' floors (ADR-0393 §5:3, ADR-0372 §5:1).

        Its trigger's labels met with each joined input's, so it is written with the facts
        at admission and met again at each join, never widened (§5:5). ``None`` where no
        input records a label.
        """
        return labels_floor(
            (*self.trigger.labels, *(label for one in self.joined for label in one.labels))
        )

    def ran(self, blocks: RunBlocks) -> None:
        """Keep one run's blocks, after every earlier run's (ADR-0394 §3:1).

        Nothing it was shown makes the work's sight again: its sight takes no bound from
        its say (ADR-0407 §7:2).

        A run that counts for the work's say (ADR-0395 §5:1, §5:2) and is handed a run of
        recall's records marks that run taken in (:attr:`recall_handed`): an understanding
        version's and a planning round's are handed the run its pass holds, the first
        until the re-run's ends and the re-run's after it (ADR-0394 §4:6); only a planning
        round is handed recall's second run (ADR-0308 §3), understanding never reading it
        (§2:8).

        Args:
            blocks: The run's blocks.
        """
        self.run_blocks = (*self.run_blocks, blocks)
        if not blocks.counts_for_said:
            return
        if self.rerun is not None:
            self.rerun_recall_handed = True
        elif self.recall is not None:
            self.recall_handed = True
        if blocks.stage == _PLANNING_RUN and self.recall_second_run is not None:
            self.second_recall_handed = True

    @property
    def sureness(self) -> Sureness | None:
        """The work's sureness when it started (ADR-0368 §2:3): ``None`` with no facts.

        A tap's outcome's work's is the level the tap came by, from this build
        (:attr:`tapped_facts`, ADR-0402 §2:2), so its say and level take it before the
        check's switch as after (ADR-0395 §5:1). Read by the say and level and the counts
        alone: nothing that decides reads it.
        """
        facts = self.started_facts if self.tapped_facts is None else self.tapped_facts
        return None if facts is None else facts.level

    @property
    def tap_lowers(self) -> Sureness | None:
        """The level a take of this work's input lowers the taking work's to (ADR-0402 §3:1).

        The level its tap came by, where it is a tap's outcome's work; ``None`` otherwise.
        """
        tapped = self.tapped_facts
        return None if tapped is None else tapped.level

    def _kept_join_facts(self) -> tuple[WorkFacts | None, ...]:
        """The facts each joined input's step folds at its join, by :attr:`joined`'s order.

        The work's facts as they stood once that input joined (:func:`facts_now` over its
        inputs' scores so far), a tap's outcome's work's from the facts its tap gives it,
        which are the facts it records (ADR-0402 §1:2, §2:2). A work that recorded no facts
        folds none.
        """
        base = self.started_facts
        if base is None:
            return (None,) * len(self.joined)
        scores = [self.trigger.score]
        reads = list(self.sender_reads.trigger.values())
        kept: list[WorkFacts | None] = []
        for one in self.joined:
            scores.append(one.score)
            reads.extend(self.sender_reads.of_joined(one).values())
            kept.append(self._standing(base, scores, reads))
        return tuple(kept)

    def _standing(
        self, base: WorkFacts, scores: Sequence[Score], reads: Sequence[LinkRead]
    ) -> WorkFacts:
        """``base`` as it stands over its inputs' ``scores`` (:func:`facts_now`).

        Its level is also no higher than any of its requesters' links as their readers read
        them when each input was taken in (``reads``, live and unstored): ADR-0439 §8:2's
        bound holds through every join, as the built facts read each joined input's senders
        at the level they were taken in at (ADR-0368 §4:1).
        """
        facts = facts_now(
            base,
            self.requesters or (UNKNOWN,),
            scores,
            in_advance=base.authority.kind is AuthorityKind.IN_ADVANCE,
        )
        return _read_no_higher(facts, reads)

    def said_steps(self) -> Iterator[SaidStep]:
        """Every step of the work's say and level, in the order each came (ADR-0395 §5:1).

        Its inputs as it started, its trigger's; then, in the order they came, each input
        that joined with the sureness its facts recorded when it joined (ADR-0368 §2:5),
        each relay mark (§5:4), and each block of every run that counts for it, as the run
        handed its model its rendering. The runs that count are those that count toward
        the mark (:attr:`counted_runs`) save a digest's
        (:attr:`~ai_assistant.orchestration.cut.RunBlocks.counts_for_said`, §5:2), so a
        re-run counts afresh from its start and its second pass, its first pass's runs
        counting for nothing (§5:5), while its inputs, each join and a relay mark, which
        are no run's, still count. No other step is taken (§5:1).

        An input is taken message by message where it records its messages, so forwarded
        words are told from its writer's own (§6:2), and then whole, which is its say and
        level as recorded (§3:3).
        """
        for placed in self.placed_said_steps():
            yield placed.step

    def _taken_in(self, *, every_run: bool = False) -> Iterator[_TakenIn]:
        """What the fold takes in after the work's start, in the order it came (§5:1).

        The one walk :meth:`placed_said_steps` and :attr:`activation_score` both read
        (ADR-0438 §2:2): each arrival, an input that joined or a relay mark, after the runs
        kept by the time it came; and each run that counts for the say now
        (:attr:`~ai_assistant.orchestration.cut.RunBlocks.counts_for_said`), from the
        first not discounted by a re-run (§5:5). Derived each time from what was kept.

        Args:
            every_run: Whether to walk every kept run, a re-run's first pass's included.
        """
        discounted = 0 if every_run else self._runs_discounted
        for index in range(len(self.run_blocks) + 1):
            for order, (at, one) in enumerate(self._arrivals):
                if at == index:
                    yield _TakenIn(at=index, order=order, joined=one)
            if index < len(self.run_blocks) and index >= discounted:
                run = self.run_blocks[index]
                if run.counts_for_said:
                    yield _TakenIn(at=index, run=run)

    def placed_said_steps(self, *, every_run: bool = False) -> Iterator[PlacedSaidStep]:
        """:meth:`said_steps`, each step with where it came (ADR-0397 §7:4).

        The same steps in the same order, the one walk both read, each with whether it
        came at the start, a run, a join or a relay mark, and from which kept run on
        every run holds only what was read after it. Derived each time from what was
        kept; nothing here changes it.

        Args:
            every_run: Whether to walk every kept run's blocks, a re-run's first pass's
                included, as they came, in place of only those that count for the say
                now (:attr:`counted_runs`): the work's say as it stood before its re-run.
        """
        start = _input_steps(self.trigger.messages, Said.of(self.trigger))
        yield from _placed(start, came=SaidCame.START, reads_from=0)
        rerun = self._runs_discounted if self.rerun_replaced is not None else None
        arrivals = self._arrivals_at_rerun
        # Each arrival that is an input, by its arrival's order, with the facts its step
        # folds (:meth:`_kept_join_facts`): arrivals and :attr:`joined` are appended
        # together, in one order.
        orders = [order for order, (_, one) in enumerate(self._arrivals) if one is not None]
        kept = dict(zip(orders, self._kept_join_facts(), strict=False))
        for taken in self._taken_in(every_run=every_run):
            index = taken.at
            run = taken.run
            if run is None:
                order = taken.order
                one = taken.joined
                steps = (_RELAY,) if one is None else _joined_steps(one, facts=kept.get(order))
                began = arrivals is not None and order >= arrivals
                yield from _placed(steps, came=SaidCame.JOIN, reads_from=index, rerun_began=began)
                continue
            blocks = (SaidStep(kind=one.said_as, said=one.said) for one in run.blocks)
            began = rerun is not None and index >= rerun
            yield from _placed(blocks, came=SaidCame.RUN, reads_from=index + 1, rerun_began=began)

    @property
    def activation_score(self) -> Score:
        """The activation's score as it stands (ADR-0438 §2): the union of what the fold took in.

        One :class:`~ai_assistant.core.types.Score` (§2:1), derived each time from what the
        state keeps, by the walk :attr:`said_fold` is (:meth:`_taken_in`), so it never
        drifts from what the fold took in (§2:2): the trigger's score from admission, each
        joined input's score from its join, and each block of every run that counts for
        the say from the moment that run is handed its rendering, by its contribution
        (:attr:`~ai_assistant.orchestration.cut.Block.contribution`, §2:3). What the fold
        takes in that holds no stamp is not in it (§2:5): the work's sureness when it
        started, the sureness a joined input's facts record, a tap's level and a relay
        mark. A re-run counts it afresh as the fold is (§2:6): its trigger and its joins
        still count, and no run the re-run discounted does; a digest's run contributes
        nothing, its findings counting where a later run is shown them.

        **Understanding's lowering is a kept step of it** (ADR-0438 §7:3, ADR-0418 §8:3):
        from the version that records ``weak``, (r, anyone, ``weak``) for each requester r
        that is a person or an entity; from the version that records ``unknown``, (Unknown,
        anyone). Held on the activation (ADR-0413 §7:5) and never taken out, a re-run's
        included: no run's block is it, so §2:6's discount does not reach it. A work that
        takes another's inputs in takes that work's lowering with them (:meth:`take_inputs`).

        **The stamps of what the work is shown at its start are kept steps of it** (ADR-0445
        §2:2, §6:2, ADR-0420 §10:6, ADR-0438 §7:3): from admission, the hub's stamp for
        every declaration, every connection that is no chat, the system prompt, the time,
        every block hub code writes from nothing private and ``run_approved``
        (:attr:`shown_stamps`), whether or not what it stamps is used. Held on the
        activation and never taken out, a re-run's included. ``HUB_STAMP`` names no person,
        its viewers are anyone, and every score holds a stamp of another speaker, its
        trigger's, so it moves no derived value of the score (ADR-0445 §2's note); a story
        it starts may narrow otherwise later (ADR-0450 §2:1).

        Taken together as :func:`~ai_assistant.core.types.scores_together` takes two
        scores, every stamp once. Kept in memory alone; no model is shown or sets it.
        """
        stamps = list(self.trigger.score.stamps)
        for taken in self._taken_in():
            if taken.run is not None:
                for block in taken.run.blocks:
                    stamps.extend(block.contribution.stamps)
            elif taken.joined is not None:
                stamps.extend(taken.joined.score.stamps)
        stamps.extend(self._lowered)
        stamps.extend(one.stamp for one in self._shown)
        return Score(stamps=tuple(stamps))

    # --- the privacies the work holds (ADR-0449 §2:2); the start test's read by PI-b2 -----

    @property
    def present_privacy(self) -> Viewers:
        """The work's present privacy (ADR-0420 §2:3, ADR-0442 §4:1).

        ``privacy_of`` :attr:`activation_score` as it stands, **and of nothing beside it**:
        what that score leaves out, a digest's run before its findings are shown, a re-run's
        first pass, a relay mark and a level with no stamp (ADR-0438 §2:5, §2:6), is not read
        into it, and the live stamps :meth:`checked_score` adds are not either (their viewers
        are anyone). So it follows the score: a shown block narrows it, and a re-run, which
        counts the score afresh, may widen it again. A shown block that ADR-0438 §2:3 converts
        leaves entities out, so in a default chat whose starting viewers name entities such a
        block narrows it to the persons alone (ADR-0449 §8); it reports the score as it is.

        Built by PI-b1 and read by nothing (ADR-0449 §2:2): PO-d is its first reader (ADR-0420
        §4:11, ADR-0444 §2:5). Derived each time; never stored.
        """
        return privacy_of(self.activation_score)

    @property
    def starting_privacy(self) -> Viewers:
        """The work's starting privacy (ADR-0420 §6:2; ADR-0449 §2:2, §3:1).

        Fixed when :func:`admit_channel` admitted the work, and never changed after: a block
        it is shown, a join, its cut and its re-run move nothing here.

        - **A work an input started**, the hub chat's, the line's and an informational
          event's, an unidentified sender's and a stranger's among them: the privacy of the
          stamps of the inputs that started it, as each arrived from its place's starting
          viewers. Its trigger holds its messages' scores taken together, every stamp of
          each kept (ADR-0417 §4:13, §6's row), so this is ``privacy_of`` its trigger's score
          as admitted, the meet of every message's.
        - **A task's firing**: its instruction's score's privacy, which its trigger's score is
          as admitted (ADR-0417 §6's row, ADR-0414 §16:3).
        - **An approve's work**: its request's score's privacy, read from the request in hand
          when the work was admitted, and not its trigger's (ADR-0449 §3:1, ADR-0414 §5:9).

        Built by PI-b1 (ADR-0449 §2:2): PI-b3's ``covers`` bound is made from it met with
        each join's (§4:1, :attr:`cut_privacy`), and ADR-0420 §10:4's test reads it
        (:func:`~ai_assistant.orchestration.start_check.changes_nothing_at_start`), as the
        person block's start test reads it from PI-b2
        (:func:`~ai_assistant.orchestration.person_block.start_test`, ADR-0454 §2:2).
        A state built without admission reads its trigger's, as a work an input started does.

        It follows its trigger's score, which holds every message its reader read as waiting
        when the work was admitted, so it also meets a message that was then never marked
        taken in and reaches no stage: narrower than the inputs that started it, never wider,
        as its trigger's score and its floor are on ``main``.

        For the length of the build, where the score it is read from is one the build
        converted at a people set, which names no entity, it leaves every entity out: an
        informational event's start level, and a task's instruction and an approve's request,
        each scored at its writer's mark, so a task's firing or an approve's work of one asked
        in a default chat with providers starts at the owner alone (ADR-0452 §8:1, its
        table's routes; ADR-0449 §8). It reports the value as the build scores it.
        """
        held = self._starting_privacy
        return privacy_of(self.trigger.score) if held is None else held

    @property
    def cut_privacy(self) -> Viewers:
        """The starting privacy met with each join's: the cut's privacy once it is taken.

        ADR-0420 §7:2, ADR-0449 §2:2: :attr:`starting_privacy` met with the privacy of each
        input that joined, ``privacy_of`` its score as it joined (each stamp fixed when it
        arrived, an input taken from another work keeping its own), in the order of
        :attr:`joined`. **No link narrows it**, and nothing a run is shown: it reads its
        start and its joins alone. So it is the starting privacy at the start, is met again
        at each join and only narrows, is the same value when the cut is taken as just
        before it, and is the same on a re-run's second pass as on its first, since a join
        is no run and a re-run discounts none.

        For the length of the build a joined input whose score the build converted at a
        people set, which names no entity, an approval's tap outcome among them, narrows it
        with every entity left out, as ADR-0449 §8 records of the build's conversions and
        ADR-0452 §8:1 accepts for the length of the build (its table's routes). It keeps
        meeting joins after the cut is taken, and the privacy ground reads it as it stands
        when the ground is read (ADR-0455 §6:4).

        Built by PI-b1 (ADR-0449 §2:2); read by :meth:`_see`, which makes the work's
        ``covers`` bound from it as it stands each time the sight is made, from PI-b3b (§4:1,
        ADR-0455 §4). Derived each time from what was kept; never stored.
        """
        privacy = self.starting_privacy
        for one in self.joined:
            privacy = viewers_meet(privacy, privacy_of(one.score))
        return privacy

    @property
    def shown_stamps(self) -> tuple[ShownStamp, ...]:
        """The kept steps of what the work was shown at its start (ADR-0445 §6:2).

        One for each source :class:`ShownSource` names, each ``HUB_STAMP``, held from
        admission; a re-run and a join take none out. Kept in memory alone.
        """
        return self._shown

    @property
    def start_score(self) -> Score:
        """The work as it starts, on the voices side: the start ADR-0420 §10:4's test reads.

        ADR-0414 §15:7: "the voices of the input that started it: its requesters' and
        whatever that input itself carries, not the voices of what recall then brings". Its
        trigger's score as admitted, taken together, by ``scores_together``, with the live
        stamp of each of its trigger's senders as its reader read the link when the input
        was taken in (:attr:`sender_reads`, ADR-0441 §4:2), the stamps :meth:`checked_score`
        hands the authority check for them, which ADR-0453 §3:3 lets the start test read for
        the length of the build. So a requester found from a sender holds a voice here at the
        sureness the check reads it at, whether or not the trigger's score holds a stamp of
        theirs, and is read at the lower of the two where it holds both (§15:8, "at a sureness
        no lower than theirs there"). A chat's stamp or a profile part that passes the test
        only by a live stamp is not kept or shown at the start (ADR-0453 §3:1, §3:4), which the
        lanes that read this value build. No joined input's sender, relay mark,
        run's block or kept step is in it: it is never :attr:`activation_score`, which from
        the hub's stamps holds kept stamps of what the work is shown, and which must not
        count as held.

        **When it is fixed.** Its trigger's score, at admission; its trigger's senders'
        reads, which the engine sets once as the work's turn begins (``Engine._phases_turn``,
        ``Engine._line_turn``), before any stage runs, and never changes after (a join's
        reads are kept beside them). A work no person sent, a task's firing or an approve's
        work, holds no read: its start is its trigger's score. Derived each time from those
        two; never stored.

        Built by PI-b1 (ADR-0449 §2:2): it is the ``start`` that
        :func:`~ai_assistant.orchestration.start_check.changes_nothing_at_start` is handed,
        read from PI-b2 by the person block's start test
        (:func:`~ai_assistant.orchestration.person_block.start_test`, ADR-0454 §2:2).
        """
        live = tuple(_live_stamp(one) for one in self.sender_reads.trigger.values())
        if not live:
            return self.trigger.score
        return scores_together(self.trigger.score, Score(stamps=live))

    @property
    def lowered(self) -> tuple[Stamp, ...]:
        """The stamps understanding's lowerings add to the activation's score (§8:3).

        Its own versions', and those of every work whose inputs it took in
        (:meth:`take_inputs`), each once; empty where none lowered. Kept in memory alone.
        """
        return self._lowered

    def _lowering(self, doubt: RequesterDoubt) -> tuple[Stamp, ...]:
        """The stamps one doubt adds (ADR-0418 §8:3).

        For ``weak``, each requester that is a person or an entity at ``weak``, for anyone;
        Unknown, which holds no sureness, is lowered by nothing. For ``unknown``, Unknown
        for anyone. For ``none``, nothing. No other stamp: the requesters stay the
        requesters (ADR-0413 §7:2), and the viewers are anyone, so privacy does not move.
        """
        if doubt is RequesterDoubt.WEAK:
            return tuple(
                Stamp(speaker=one, viewers=Viewers.anyone(), sureness=Sureness.WEAK)
                for one in self.requesters or ()
                if not isinstance(one, Unknown)
            )
        if doubt is RequesterDoubt.UNKNOWN:
            return (Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()),)
        return ()

    def _keep_lowered(self, stamps: Sequence[Stamp]) -> None:
        """Keep ``stamps`` among :attr:`lowered`, each once, never taking one out."""
        self._lowered = (*self._lowered, *(one for one in stamps if one not in self._lowered))

    def checked_score(self) -> Score:
        """The score ``check_authority`` is handed for a call this work makes now (ADR-0441 §4).

        :attr:`activation_score` as it stands, taken together, by ``scores_together``, with
        the live stamps of §4:2 and §4:3 (§4:1): for each sender of each input the work took
        in whom it holds as its reader read the link when the input was taken in
        (:attr:`sender_reads`), a stamp of the speaker that sender was read as, at the
        sureness read then, ``strong`` read as ``normal`` and one read at none, or as
        Unknown, as Unknown's stamp (ADR-0417 §2:3); and one Unknown stamp where a relay
        mark stands in the work (ADR-0407 §4:3, ADR-0413 §7:7, §8:1). A sender is thereby
        read at the lower of its stamps in its inputs' scores and how it was read when taken
        in (ADR-0439 §8:2), and every requester found from the senders holds a stamp in it.

        **Live, never kept** (§4:4): each live stamp's viewers are anyone, and it is stored
        nowhere, carried into no write and handed to no check but ``check_authority``. It
        changes neither the activation's score, nor any stored score, nor any write's
        carried score; derived each time from what the state keeps, as that score is.
        """
        reads = (*self.sender_reads.trigger.values(), *self.sender_reads.joined.values())
        live = [_live_stamp(one) for one in reads]
        if self._relayed or any(one.relayed for one in self.joined):
            # §4:3: a relay mark standing in the work, its trigger's or a joined input's.
            live.append(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
        score = self.activation_score
        if not live:
            return score
        return scores_together(score, Score(stamps=tuple(live)))

    def carried_score(self) -> Score:
        """The activation's score as a write the work makes now takes it in (ADR-0438 §3:3).

        :attr:`activation_score` as it stands; at a write at which the work stands at none,
        the level its state holds being none as the fold keeps it (:meth:`said_now`), never
        a level derived from a union of stamps, each person's stamp in it held as Unknown at
        that stamp's viewers (ADR-0417 §2:3), as ADR-0434 §3:1 holds an episode's parts'.
        A work holding :data:`~ai_assistant.core.types.LOWERS_NOTHING` does not stand at
        none.
        """
        score = self.activation_score
        if self.said_now()[1] is not Sureness.NONE:
            return score
        return Score(stamps=tuple(_held_as_unknown(one) for one in score.stamps))

    def written_now(self) -> WriteScore:
        """What a record this work writes now is scored from (ADR-0438 §3:1, §3:2).

        Its say and level as its state holds them (:meth:`said_now`), the build's, and the
        activation's score as the write takes it in (:meth:`carried_score`), read at one
        moment.
        """
        return WriteScore(said=self.said_now(), carried=self.carried_score())

    def call_written(self, call: ToolCall) -> WriteScore:
        """What a record ``call`` writes now is scored from (ADR-0438 §3:2, §4:1).

        :meth:`written_now`, with, for a call run under a ticket, what the build gives it
        beside (:meth:`call_said`): its tapper's voice alone at the tap's strength, which
        the record takes together with the work's say and level, never in their place
        (ADR-0414 §5:2). For every other call :meth:`call_said` is the work's own, and
        nothing is held beside.
        """
        said = self.said_now()
        voiced = self.call_said(call)
        return WriteScore(
            said=said, carried=self.carried_score(), beside=None if voiced == said else voiced
        )

    @property
    def said_fold(self) -> SaidFold:
        """The work's say and level as its steps hold them now, and what lowered each.

        :func:`~ai_assistant.orchestration.said.folded` over :meth:`said_steps` and its
        sureness, taken together in one call to the one fold (ADR-0407 §5:2, §5:3): a
        step holding anyone's voice alone adds a stranger to the say and lowers no level a
        person is named at. Derived each time from what was kept, as :attr:`mark` is, so
        it never drifts from what was rendered. Kept in memory alone, and no model is
        shown, sets or changes it (§5:7).
        """
        return folded(self.said_steps(), sureness=self.sureness)

    @property
    def say(self) -> SayField:
        """The work's say (ADR-0395 §5:1): every step of :meth:`said_steps` taken together.

        Its inputs' says taken together, then taken together with each block a run puts in
        front of its model at the moment it hands the model its rendering, with each joined
        input, and with a stranger from the version that marks an input relayed (§5:4,
        ADR-0407 §4:3); so it is never narrowed but by a re-run (§5:5), and it is what
        every record the work writes takes when written (§5:6). Nothing reads it to decide
        anything (§6:1).
        """
        return self.said_fold.say

    @property
    def level(self) -> LevelField:
        """The work's level of context: the strength of the people in its say (ADR-0407 §5).

        The lowest of its sureness when it started and every step of :meth:`said_steps`
        that names a person or carries no voice (ADR-0407 §5:2): its inputs' levels, the
        sureness each joined input's facts recorded when it joined (ADR-0368 §2:5), and
        each block a run puts in front of its model as it is handed it. A step holding
        anyone's voice alone, a forward's words, a relay mark (ADR-0407 §4:3) or a
        stranger's block, lowers none of it; anyone's voice is checked at none whatever
        this is (ADR-0407 §3:3). Where the steps holding a voice name no person, it is
        none, until one naming a person is taken. Otherwise it never rises but by a re-run
        (§5:5).
        """
        return self.said_fold.level

    def said_now(self) -> tuple[SayField, LevelField]:
        """The say and level a record this work writes takes when written (ADR-0395 §5:6).

        Read at the write, from the fold as it stands: every run that led to the write has
        handed its model its rendering by then, and so has been taken in.
        """
        fold = self.said_fold
        return fold.say, fold.level

    def run_score(self, shown: PeopleSet | None = None) -> Score:
        """The score a run of this work carries as it is recorded (ADR-0417 §6's row, §9:8).

        An understanding version, a planning round or a digest: the work's say and level
        as they stand when the run is recorded (:meth:`said_now`), every block its model
        was handed taken in by then, converted by ADR-0417 §9's conversion with the run's
        shown as the reach (ADR-0394 §3:2), anyone where it records none, as while ADR-0393
        §4:4 holds. Never the score of a reach alone: who spoke in the work is kept.

        Args:
            shown: The run's shown, or ``None`` where it records none.

        Returns:
            The score.
        """
        say, level = self.said_now()
        reach = PeopleSet.anyone() if shown is None else shown
        return converted_score(say, level, score_of(reach, at=None))

    def hold_taps(self, taps: Iterable[tuple[str, ApprovalTap]]) -> None:
        """Keep the tap that answered each ticket the work holds, by its request (§10:2).

        Read where the round's tickets are read, from each request as the plan store holds
        it: a request's answer is written once, when it is tapped, so a later read changes
        nothing kept here.
        """
        for request, tap in taps:
            self.ticket_taps.setdefault(request, tap)

    def call_said(self, call: ToolCall) -> tuple[SayField, LevelField]:
        """The say and level what ``call`` contributes carries when written (ADR-0407 §4:5).

        The work's own when written (:meth:`said_now`), save for a call run under a ticket
        once the check's mode decides (§16:1 switches §10:2 with the check,
        :attr:`check_decides`): its tapper's voice alone, at the strength the tap came by,
        read as the tapper's own act is (§10:2,
        :func:`~ai_assistant.core.types.sender_said`): the person saw the exact call. The
        ticket's request names the tap, kept as the round's tickets were read
        (:meth:`hold_taps`). Where none is kept, which authorizing never lets reach acting,
        the work's own: never fewer voices than the work holds.
        """
        approval = call.decision.approval
        if not self.check_decides or approval is None or not isinstance(approval.how, TapOnCard):
            return self.said_now()
        tap = self.ticket_taps.get(str(approval.how.request))
        if tap is None:
            _log.warning("ticket_tap_unheld", stage="acting")
            return self.said_now()
        return tapper_said(tap)

    def episode_said(self) -> tuple[SayField, LevelField]:
        """The say and level a write of this work's episode carries (ADR-0395 §5:6).

        The work's own when written (:meth:`said_now`), each met with what its episode's
        earlier writes carried, held here: the two taken together by the one fold
        (ADR-0407 §5:2, :func:`~ai_assistant.core.types.said_taken_together`). So the
        episode carries every write's, its first included, and its level for the people
        it names never rises, whatever the work's own does later.

        A re-run episode's write (:attr:`rerun_episode`) takes the work's own as its
        second pass counts it afresh, met with what the earlier writes carried; and no
        write of it is made from the finding until then but the freezing write
        (:attr:`episode_withheld`), so nothing its first pass's run was shown is met in
        (ADR-0404 §2:1, §2:3). Every other write once the re-run was found owed meets the
        first pass's in too (:meth:`rerun_found`): an episode whose pass ended before its
        record held both carries its first pass's (§2:2).
        """
        say, level = self.said_now()
        first = self._first_pass
        if first is not None and not self.rerun_episode:
            say, level = said_taken_together(((first[0], first[1]), (say, level)))
        held = self._episode_said
        if held is not None:
            say, level = said_taken_together((held, (say, level)))
        self._episode_said = (say, level)
        return say, level

    def episode_at_none(self) -> bool:
        """Whether the work stands at none at a write of its episode.

        The level its state holds as the fold ADR-0395 §5:1 keeps it (:meth:`said_now`),
        never one derived from a union of stamps; the hub's own work, holding
        :data:`~ai_assistant.core.types.LOWERS_NOTHING`, does not (ADR-0434 §3:1,
        §3:2).
        """
        return self.said_now()[1] is Sureness.NONE

    def episode_score(self, built: Score) -> Score:
        """The score a write of this work's episode stores: ``built``, no person taken out.

        Every write is built whole. At a write at which the work stands at none
        (:meth:`episode_at_none`), which takes its parts' persons' stamps as Unknown, the
        score holds besides, for each person the last write's score holds, one stamp of
        that person at their lowest sureness in it with this write's own privacy as
        viewers (:func:`~ai_assistant.core.types.speakers_under`, the person added where
        ADR-0417 §4:3 forces it). So no write takes a person out of the episode's score or
        moves its home toward the shared things (ADR-0431 §2:4), and the viewers at every
        write are the build's: a work at none from its start holds no person, and its
        writes are exactly ``built``, its freeze widening to the mark as built (ADR-0435 §3, in
        place of ADR-0434
        §3:3).
        """
        held = self._episode_score
        score = built
        if held is not None and self.episode_at_none():
            persons = tuple(
                one
                for one in held.stamps
                if isinstance(one.speaker, str)
                and identity_kind(one.speaker) is IdentityKind.PERSON
            )
            if persons:
                score = scores_together(
                    built, speakers_under(Score(stamps=persons), privacy_of(built))
                )
        self._episode_score = score
        return score

    def rerun_found(self) -> None:
        """Keep what the first pass held as the cut finds the work's re-run owed (ADR-0404 §2).

        Its say and level, its run of understanding taken in (:meth:`said_now`), and its
        mark (:attr:`mark`), as they stand at the finding: what an episode whose pass ends
        before its record holds its re-run and a version after it carries (§2:2), and the
        mark the write that ends §2:3's window meets in, as the withheld writes would have
        (§4:2). Set once, where the re-run is owed; nothing else changes. Called by the
        engine where the mode decides, as the cut is taken.
        """
        if self._first_pass is None and self.rerun_owed:
            say, level = self.said_now()
            self._first_pass = (say, level, self.mark)

    @property
    def first_pass_mark(self) -> PeopleSet | None:
        """The mark the first pass held at the finding of its re-run (ADR-0404 §4:2): or ``None``.

        ``None`` for a work whose re-run was never found owed, and for one with no floor.
        """
        return None if self._first_pass is None else self._first_pass[2]

    @property
    def rerun_versioned(self) -> bool:
        """Its re-run has begun and its second pass has recorded a version (ADR-0404 §3:2).

        A version recorded after the re-run began: one beyond the versions it replaced,
        elided ones counted.
        """
        replaced = self.rerun_replaced
        return (
            replaced is not None and len(self.understanding) + self.understanding_elided > replaced
        )

    @property
    def rerun_episode(self) -> bool:
        """Its episode's record holds its re-run and a version recorded after it (ADR-0404 §2:1).

        A **re-run episode**: :attr:`rerun`, set as the second pass's run of recall ends,
        and a version its second pass recorded (:attr:`rerun_versioned`).
        """
        return self.rerun is not None and self.rerun_versioned

    @property
    def episode_withheld(self) -> bool:
        """No open write of its episode is made now (ADR-0404 §2:3).

        From the moment the cut found its re-run owed (:meth:`rerun_found`) until its
        episode is a re-run episode (:attr:`rerun_episode`). The freezing write is made
        whatever this says, and carries every stage end since.
        """
        return self._first_pass is not None and not self.rerun_episode

    @property
    def meaning_replaced(self) -> bool:
        """Its latest version is one its re-run replaces, or may yet (ADR-0404 §3:2).

        From the moment the cut found its re-run owed until its second pass records a
        version (:attr:`rerun_versioned`): no model is shown its meaning meanwhile. And,
        where the mode decides, while its first pass's version is recorded and the cut that
        finds whether its re-run is owed is still being taken (:attr:`rerun_pending`, the
        cut's reads awaited): what may be replaced the moment they return is not shown
        either.
        """
        if self.rerun_pending and self.rerun_replaced is None:
            return True
        return self._first_pass is not None and not self.rerun_versioned

    def take_cut(self, taken: TakenCut) -> None:
        """Keep the work's cut as code took it (ADR-0394 §4:1): once, and never again.

        Taken once its first pass's understanding is recorded; a second taking is not
        kept, so nothing but a join (:attr:`cut`) ever changes it.

        Args:
            taken: The cut as taken, with its first pass's blocks.
        """
        if self.taken_cut is None:
            self.taken_cut = taken
            self._runs_at_cut = len(self.run_blocks)

    @property
    def cut_said(self) -> Said | None:
        """The cut's say and level as they stand (ADR-0409 §2:2): ``None`` until it is taken.

        ADR-0398 §4:2's say and §4:3's level read through ADR-0407 §5:2: the work's own
        inputs' says and levels, as :meth:`said_steps` takes them, its sureness when it
        started, and what its first pass's links gave (:attr:`TakenCut.linked`), all taken
        together in one call to the one fold, so a level carrying no voice is never folded
        first into texts naming no person and lost. Each input that joined, before the cut
        was taken or after it, counts with its say, its level and the sureness its facts
        recorded when it joined (§4:5), so a join only widens the say and lowers the level,
        and makes nothing re-run. A relay mark (ADR-0395 §5:4) is no input's say or level
        as recorded on it (ADR-0391 §8:2), so it is not taken. Derived each time from what
        was kept, as :attr:`cut` is, so nothing drifts. Only where the voices' ground
        decides for the work (:attr:`TakenCut.grounds_decide`) is it read to decide: whether
        the re-run is owed (:attr:`rerun_grounds`) and what each run after the cut keeps
        back (§4:6, ADR-0409 §2:5); in every other build nothing decides on it (§6:2).
        """
        taken = self.taken_cut
        if taken is None:
            return None
        return said_together((*self._own_said_texts(), *taken.linked))

    @property
    def own_said(self) -> Said:
        """The voices of the work's own inputs with its sureness, and no link's (ADR-0410 §2:2).

        :attr:`cut_said`'s fold without what the first pass's links gave: the steps of the
        inputs it holds now, its trigger's and each joined one's, and its sureness when it
        started, taken together in one call to the one fold (ADR-0407 §5:2), read as the
        cut reads them (ADR-0409 §2:2). What a work is shown without asking is chosen by
        it, once (:func:`~ai_assistant.orchestration.cut.shown_chosen_by`). Derived each time
        from what was kept.
        """
        return said_together(self._own_said_texts())

    def _own_said_texts(self) -> tuple[Said, ...]:
        """The own inputs' says and levels, then the sureness, as the cut's fold takes them."""
        sureness = self.sureness
        started = () if sureness is None else (Said(say=ADDS_NO_ONE, level=sureness),)
        return (*(one.said for one in self._own_input_steps()), *started)

    def _own_input_steps(self) -> Iterator[SaidStep]:
        """The steps of the work's own inputs: its trigger's, then each joined one's.

        As :meth:`said_steps` takes them, save each relay mark (ADR-0395 §5:4), which is
        no input's say or level as recorded.
        """
        yield from _input_steps(self.trigger.messages, Said.of(self.trigger))
        for one, facts in zip(self.joined, self._kept_join_facts(), strict=True):
            yield from _joined_steps(one, facts=facts, relay=False)

    @property
    def cut(self) -> PeopleSet | None:
        """The work's cut as it stands (ADR-0394 §4:1): ``None`` until it is taken.

        The cut as taken met with the floor as it stands, which is met again at each join
        with the joined input's labels (ADR-0393 §5:3), so a later join meets the cut with
        that input's label (ADR-0372 §6:6), and nothing widens it.
        """
        if self.taken_cut is None:
            return None
        floor = self.floor
        taken = self.taken_cut.people
        return taken if floor is None else people_meet(taken, floor)

    @property
    def counted_runs(self) -> tuple[RunBlocks, ...]:
        """The runs that count toward the mark (ADR-0394 §3:2, ADR-0372 §6:8).

        Every run kept, in the order run, save those a re-run said were its first pass's
        (:meth:`rerun_mark`).
        """
        return self.run_blocks[self._runs_discounted :]

    def rerun_mark(self) -> None:
        """Count nothing kept so far toward the mark: the re-run's step, and no other's.

        Where a work re-ran, its first pass's shown counts for nothing and the mark is met
        afresh from the floor (ADR-0394 §4:4, ADR-0372 §6:8): every run kept by now is the
        first pass's, and only runs kept after this count. Nothing but a re-run takes
        anything out of what a mark has met (ADR-0394 §3:6); the floor, and each join's
        label with it, still stands.
        """
        self._runs_discounted = len(self.run_blocks)

    @property
    def rerun_owed(self) -> bool:
        """Whether the work's re-run is owed (ADR-0394 §4:3), whatever the mode.

        Its cut is taken, it has not re-run, and a ground answers (:attr:`rerun_grounds`):
        its first pass was put in front of a block below its cut's say or level, or
        understanding asked to look narrower (ADR-0412 §3:4, §4:3). A join
        only narrows the cut, and a block that takes in everyone in a cut takes in everyone
        in any narrower one, so a join never puts a block of the first pass below it: a
        later join makes nothing re-run (ADR-0372 §6:6), whether or not the work re-ran.
        """
        return bool(self.rerun_grounds)

    @property
    def rerun_grounds(self) -> tuple[RerunGround, ...]:
        """Each ground on which the work's re-run is owed: none where it is not.

        Its cut is taken and it has not re-run; then, where the voices' ground decides for
        the work (:attr:`TakenCut.grounds_decide`), its people limb's and its strength
        limb's (ADR-0398 §4:6, ADR-0409 §2:1), each against the cut's say and level as they
        stand (:attr:`cut_said`); and understanding's ask, where it asked and the ask
        answers (:attr:`narrower_asked`, ADR-0412 §4:3). A join only widens the cut's say
        and lowers its level, so it never puts a block of the first pass below them and
        makes nothing re-run (§4:5). The audience's ground retires (ADR-0412 §3:4): where
        the voices' ground does not decide and understanding did not ask, none answers.
        """
        taken = self.taken_cut
        if taken is None or self.cut is None or self.rerun_replaced is not None:
            return ()
        said = self.cut_said if taken.grounds_decide else None
        return taken.below_on(said, asked=self.narrower_asked)

    def rerun_begins(self) -> int:
        """Begin the work's re-run, its second pass (ADR-0394 §4:3, §4:4): once.

        Every understanding version recorded by now, elided ones counted, is its first
        pass's, replaced by the re-run; and the mark is met afresh from the floor, nothing
        kept so far counting toward it (:meth:`rerun_mark`). No recorded version changes.
        Its sight is made again (ADR-0449 §4:1, ADR-0455 §4:1): from its inputs, as at a
        join, with its ``covers`` bound made from :attr:`cut_privacy` as it stands, and none
        where understanding's ask answered; it takes no bound from its say (ADR-0407 §7:2).
        Nothing of the grounds it re-runs on is recorded (ADR-0398 §4:7).

        Returns:
            How many versions it replaced.

        Raises:
            RuntimeError: If it already re-ran, or no version is recorded: a work re-runs
                once, after its first pass's understanding.
        """
        replaced = len(self.understanding) + self.understanding_elided
        if self.rerun_replaced is not None or replaced < 1:
            msg = "a work re-runs once, after its first pass's understanding (ADR-0394 §4:3)"
            raise RuntimeError(msg)
        self.looks_narrower = self.narrower_asked
        self.rerun_replaced = replaced
        self.rerun_pending = False
        self._arrivals_at_rerun = len(self._arrivals)
        self.rerun_mark()
        # ADR-0449 §4:1, ADR-0455 §4:1: made again at the re-run's start.
        self._see(at="rerun")
        return replaced

    def asked_narrower(self) -> None:
        """Keep understanding's ask, its first run's, where the ask answers (ADR-0412 §4:3).

        Called by the engine as the work's first pass's version is recorded and before its
        cut is taken, only where :func:`~ai_assistant.orchestration.cut.ask_answers` says
        the ask answers; the re-run is then owed on it (:attr:`rerun_grounds`). Once, and
        never after the cut is taken: understanding asks on its first run alone (§4:4).

        **The moment the ask answers** (ADR-0455 §4:1, ADR-0449 §4:1): the work's sight is
        made again here, without its ``covers`` bound, so the cut's reads of its links are
        made through it, and is made again, still without it, at the re-run's start.
        """
        if self.taken_cut is None:
            self.narrower_asked = True
            self._see(at="ask")

    def rerun_recalled(self, recall: ActivationRecall) -> None:
        """Record the re-run once its run of recall ends (ADR-0394 §4:6): set once.

        Beside :attr:`recall`, which keeps the first pass's, with how many versions the
        re-run replaced.

        Raises:
            RuntimeError: If the work has not begun its re-run, or the re-run is recorded.
        """
        if self.rerun_replaced is None or self.rerun is not None:
            msg = "a re-run is recorded once, when its run of recall ends (ADR-0394 §4:6)"
            raise RuntimeError(msg)
        self.rerun = ActivationRerun(recall=recall, replaced=self.rerun_replaced)

    @property
    def mark(self) -> PeopleSet | None:
        """The work's mark as it stands (ADR-0394 §3:2, §3:3): ``None`` with no floor.

        The floor, met at each join with the joined input's label, met with the shown of
        every run that counts (:attr:`counted_runs`), each run's met as its model is handed
        its rendering (§3:1). Derived each time from what was kept, so it never drifts from
        what was rendered and narrows by every run kept later. Kept in memory alone:
        nothing here writes it, and no model reads, sets or changes it (§3:6).
        """
        met = self.floor
        if met is None:
            return None
        for one in self.counted_runs:
            met = people_meet(met, one.shown)
        return met

    @property
    def written_mark(self) -> PeopleSet | None:
        """The mark an open write of the episode records (ADR-0394 §3:3): or ``None``.

        Once ADR-0393 §4:4 has ended, the mark as it stands after each run that follows
        the cut: one kept after the cut was taken. No mark is written before the cut is
        taken, nor while the re-run it makes owed has not begun, so none is written that the
        re-run would widen (ADR-0393 §5:5): a re-run is owed from the cut alone, and begins
        before any run that follows it. ``None`` while §4:4 holds and for a work with no
        floor.
        """
        at_cut = self._runs_at_cut
        if self.recorded_mark is None or at_cut is None or self.rerun_owed:
            return None
        if len(self.run_blocks) <= at_cut:
            return None
        return self.mark

    @property
    def frozen_mark(self) -> PeopleSet | None:
        """The mark the freezing write of the episode records (ADR-0394 §3:3): or ``None``.

        Once ADR-0393 §4:4 has ended, the mark at freezing, where the cut was taken; none
        where it was not, since no mark is written before the cut is taken; ``None`` while
        §4:4 holds and for a work with no floor.
        """
        if self.taken_cut is None:
            return None
        return self.recorded_mark

    @property
    def taken_over_by(self) -> str | None:
        """The activation that took this one's matter, where one did (ADR-0352 §5:2).

        The one that absorbed it (ADR-0349 §7:7), or the one that took its offered input
        (§7:21), as the takeover decisions set them, each in the step that set its stop
        mark. ``None`` for every other activation, one a person stopped included.
        """
        return self.absorbed_by or self.handed_to

    def open_processing(self) -> EpisodeProcessingRecord:
        """The open record as the pass stands now (ADR-0286 §1, §3).

        It carries what the pass has recorded into the record's own fields — the
        trigger as it stands, the understanding versions, the recall results and the
        stage entries ended so far, each under its bound — and no status, reason, end
        time, omission or end entry. ``output_degraded`` stays unset here: the freezing
        write sets it, and an unset field may take a value then (§3:3).

        Raises:
            ValueError: If admission metadata is incomplete.
        """
        if self.activation_id is None or self.started_at is None:
            raise ValueError("activation admission metadata is incomplete")
        entries = self.stages.entries
        if self.stages.ended:
            entries = entries[:-1]
        stages, stages_elided = StageRecord(list(entries)).bounded(self.stage_limit)
        return EpisodeProcessingRecord(
            activation_id=self.activation_id,
            started_at=self.started_at,
            trigger=self.trigger,
            understanding=self.understanding,
            understanding_elided=self.understanding_elided,
            stages=stages,
            recall=self.recall,
            recall_second_run=self.recall_second_run,
            stages_elided=stages_elided,
            rounds=self.rounds,
            labels=self.labels,
            digests=self.digests,
            joined=self.joined,
            stories_position=self.stories_position,
            call_records=self.call_records,
            requesters=self.requesters or (UNKNOWN,),
            # ADR-0417 §6's row: the floor is derived from the inputs' scores, and the mark
            # as it stands is taken into the episode's score, not held here.
            rerun=self.rerun,
        )

    @property
    def held_senders(self) -> tuple[InputSender, ...]:
        """Every sender of every input it holds: its trigger's, then each joined input's.

        What every reader of its facts reads beside them, for whether it holds an
        unidentified sender (ADR-0368 §9:1, §9:5).
        """
        return held_senders(self.trigger, self.joined)

    @property
    def work_facts(self) -> WorkFacts | None:
        """The three facts as they stand (ADR-0368 §2:4), derived (ADR-0418 §5:7).

        Those it started with, its level lowered to its requesters' lowest stamps across
        its inputs' scores, the trigger's and each joined input's (:func:`facts_now`).
        """
        started = self.started_facts
        if started is None or not self.joined:
            return started
        reads = self.sender_reads
        return self._standing(
            started,
            (self.trigger.score, *(one.score for one in self.joined)),
            (
                *reads.trigger.values(),
                *(read for one in self.joined for read in reads.of_joined(one).values()),
            ),
        )

    @property
    def sight(self) -> Sight | None:
        """The work's sight, what every read its stages make is bound by (ADR-0383 §6, §7:7).

        Made from its requesters and every sender of every input it holds, by code alone
        (ADR-0420 §6:8; an ``anyone`` bound where its facts were not recorded, ADR-0452
        §5), and read here by every stage that reads a store for the work;
        none makes or changes it (§9:2). ``None`` only for a state :func:`admit_channel`
        did not build, which records no facts.
        """
        return self._sight

    def _see(self, *, at: str) -> None:
        """Make the work's sight, and its writing sight, from its requesters and senders.

        :meth:`~ai_assistant.core.types.Sight.of_work` from :attr:`requesters`,
        :attr:`held_senders` and the activation, met with the sight it had in that sight's
        bounds by requester and by sender, so those never widen within the work (ADR-0383
        §6:6, ADR-0420 §6:8). **Its ``covers`` bound** (ADR-0449 §4:1, ADR-0455 §4) is made
        each time from :attr:`cut_privacy` as it stands, the starting privacy met with each
        join's, never from a present privacy a shown block has narrowed and never met with
        an earlier bound; and none is made from the moment understanding's ask answers
        (:attr:`narrower_asked`). It is made at the work's start, at each join, at the ask
        (:meth:`asked_narrower`) and at the re-run's start (:meth:`rerun_begins`).

        **The writing sight** (ADR-0455 §3:3) is made beside it each time, from the same
        requesters, senders and sight it had, by the same constructor handed no privacy:
        the work's bounds by requester and by sender alone, which ADR-0452 §4:3's write
        checks read through :func:`writing_sight`.

        **A work whose facts were not recorded** (ADR-0368 §2:4, a defect already logged
        as ``work_facts_unrecorded``) has a work's sight all the same (ADR-0388 §5:1):
        ``of_work`` given no requesters makes an anyone bound alone and its activation, so
        it holds its own records, its episode, its effects and the requests it asked
        (ADR-0383 §7:4), and what anyone may see (ADR-0420 §6:7; ADR-0452 §5:1). Made again
        once its facts are recorded, it keeps that bound, so it never widens (ADR-0388
        §5:2, ADR-0452 §5:2).
        ``work_sight_degraded`` still says so, with the reason ``facts``.

        **A work whose activation id was not minted** (``activation_capture_degraded``)
        has no work's sight, since nothing can be its own: it reads by
        :meth:`~ai_assistant.core.types.Sight.of_unminted_work`'s sight, the bounds
        :meth:`~ai_assistant.core.types.Sight.of_producer` makes from its requesters and
        senders, or an anyone bound alone where it has no facts either, with nothing its
        own (ADR-0442 §8:2, ADR-0449 §7:1, ADR-0455 §3:1), and ``work_sight_degraded`` says
        so, with the reason ``identifier``, or ``facts`` where it has no facts either. That
        sight carries the ``covers`` bound as a work's does (ADR-0449 §7:1); its writing
        sight none.

        Args:
            at: The step it is made at, as ``work_sight_degraded`` names it.
        """
        facts = self.work_facts
        had = self._sight
        # ADR-0449 §4:1, ADR-0455 §3:2, §4: the ``covers`` bound's privacy and the ask.
        covers = self.cut_privacy
        asked = self.narrower_asked
        if facts is None:
            _log.warning("work_sight_degraded", at=at, reason="facts")
        # ADR-0418 §5:1: the requesters found once at its start; a state built without
        # them, as the build stores it, Unknown (``open_processing``).
        requesters = None if facts is None else (self.requesters or (UNKNOWN,))
        if self.activation_id is not None:
            # ADR-0388 §5:1, §5:3: given no facts, a work's sight of an anyone bound alone.
            self._sight = Sight.of_work(
                requesters,
                self.held_senders,
                activation=self.activation_id,
                had=had,
                covers=covers,
                ask_answered=asked,
            )
            # ADR-0455 §3:3: the writing sight, handed no privacy, ever.
            self._writing_sight = Sight.of_work(
                requesters,
                self.held_senders,
                activation=self.activation_id,
                had=had,
                covers=None,
                ask_answered=False,
            )
            return
        if facts is not None:
            _log.warning("work_sight_degraded", at=at, reason="identifier")
        if had is not None and had.reader is not SightReader.PRODUCER:
            # A work's sight it had stands, and its writing sight with it: reading facts
            # it no longer holds never widens it (§6:6).
            return
        senders = () if facts is None else self.held_senders
        # ADR-0449 §7:1, ADR-0455 §3:1: the borrowed sight carries the ``covers`` bound.
        self._sight = Sight.of_unminted_work(
            requesters, senders, had=had, covers=covers, ask_answered=asked
        )
        # ADR-0455 §3:3: the writing sight, handed no privacy, ever.
        self._writing_sight = Sight.of_unminted_work(
            requesters, senders, had=had, covers=None, ask_answered=False
        )

    @property
    def home(self) -> RecordHome:
        """The home every record this work writes takes (ADR-0383 §4:1, §4:4).

        Whom the work is for, as its facts stand (:func:`work_home`): the same for every
        write it makes, since a join never changes whom a work is for, so the write that
        freezes its episode leaves the home the open episode was written with (§4:6).
        """
        return work_home(self.work_facts)

    @property
    def episode_home(self) -> RecordHome:
        """The home the work's captured episode derives: its last written score's (§9:2).

        ADR-0431 §2:1: a record's home is the one its score derives, and an episode's
        score holds every stamp an earlier write of it stored (:meth:`episode_score`), so
        an unidentified sender's work, whose home is the owner's (:attr:`home`), may hold
        an episode of the shared things. What a link naming the episode is judged against
        (ADR-0383 §4:7; the review's adversarial 1 on tree ``15fa636afaf0``). Before any
        write of it, or where its score derives none, the work's :attr:`home`.
        """
        held = self._episode_score
        if held is None:
            return self.home
        try:
            return derived_home(held)
        except ValueError:
            return self.home

    def _stage_record(
        self, ended_at: datetime, failure: BaseException | None
    ) -> tuple[tuple[StageEntry, ...], int]:
        """The stage record as capture writes it (ADR-0280 §5, §6).

        An activation the controller never ended — cancelled at the admission
        barrier, or ended at the speech edge — gains its end entry here, at the
        finalization reading: ``interrupted`` for a cancellation, ``no_text_input``
        for speech with no words or whose transcription failed, and
        ``ended_before_controller`` for any other end ahead of the controller.

        **A marked pass ends with the stop's end entry** (ADR-0297 §4), ahead of
        every other reading, a cancellation's included — at the point ADR-0280 §5:4
        appends ``interrupted``, for an activation ended before the controller was
        entered.

        The state itself is not changed, so a second finalization reading builds the
        same record, and no exception, status or reason moves.
        """
        if self.stopped:
            rule = ControllerRule.STOPPED
        elif isinstance(failure, asyncio.CancelledError):
            rule = ControllerRule.INTERRUPTED
        elif self.understanding_omitted is UnderstandingOmission.NO_TEXT:
            rule = ControllerRule.NO_TEXT_INPUT
        else:
            rule = ControllerRule.ENDED_BEFORE_CONTROLLER
        return self.stages.bounded(self.stage_limit, ending=(rule, ended_at))

    def _omission(self) -> UnderstandingOmission | None:
        """ADR-0276 §5's classification, by where the pass ended and never by its text.

        A pass that recorded a version records no omission, whatever ended it.
        Otherwise the branch the pass took — ``no_text``, ``failed`` — or
        ``not_reached`` for everything that ended ahead of the stage's entry: a
        cancellation, an expired deadline, a failure in any step before it.
        """
        if self.understanding:
            return None
        if self.understanding_omitted is not None:
            return self.understanding_omitted
        return UnderstandingOmission.NOT_REACHED

    def reserved_report(self) -> EpisodeCaptureReport:
        """Bound the receipt before capture, at the address fixed at admission.

        ADR-0283 §2: every episode's id is ``activation:<activation_id>``, on every
        channel, so the receipt is sized at the very address capture writes and no
        placeholder is sized.
        """
        return EpisodeCaptureReport(
            activation_id=self.activation_id, episode_id=self.episode_address, state="degraded"
        )

    @property
    def episode_address(self) -> str | None:
        """The episode's id, ``activation:<activation_id>`` (ADR-0283 §2), once admitted."""
        return None if self.activation_id is None else f"activation:{self.activation_id}"

    def degraded_report(self) -> EpisodeCaptureReport:
        """Name the episode only where its conversation recorded it, never claiming more."""
        return EpisodeCaptureReport(
            activation_id=self.activation_id, episode_id=self.recorded_episode_id, state="degraded"
        )


@dataclass
class ActivationScope:
    """One worker's holder of its admission, readable in a tracked child."""

    state: ActivationState | None = None


CURRENT_ACTIVATION: ContextVar[ActivationScope | None] = ContextVar("activation", default=None)


def active_state() -> ActivationState | None:
    """Read only this worker's admission, including one established by its child."""
    scope = CURRENT_ACTIVATION.get()
    return None if scope is None else scope.state


def running_run_score(shown: PeopleSet | None = None) -> Score:
    """The score a run of the running work carries (:meth:`ActivationState.run_score`).

    What understanding, planning and digesting write a run with as it ends. Where no work
    runs, nothing records the run (its recorder records only into a running work's
    episode), and it carries the hub's stamp alone, with ``shown`` as viewers: no one
    spoke in a work, since none ran.

    Args:
        shown: The run's shown, or ``None`` where it records none.

    Returns:
        The score.
    """
    state = active_state()
    if state is None:
        return rule_score(score_of(PeopleSet.anyone() if shown is None else shown, at=None))
    return state.run_score(shown)


def work_sight() -> Sight:
    """The sight this worker's work carries, for a stage that reads a store (ADR-0383 §7:7).

    Read, never made (§9:2): :attr:`ActivationState.sight` of :func:`active_state`.

    Raises:
        RuntimeError: Where no admitted work is running here, which has no sight: no read
            of a store is made for it (§6:3).
    """
    state = active_state()
    sight = None if state is None else state.sight
    if sight is None:
        msg = "a stage reads a store only by its work's sight (ADR-0383 §7:7)"
        raise RuntimeError(msg)
    return sight


def writing_sight() -> Sight:
    """The writing sight this worker's work carries (ADR-0455 §3:3, ADR-0452 §4:3).

    **The one accessor** for it, read by the write checks ADR-0452 §4:3 names, a request's
    (``ApprovalCalls._writing``) and a task's (``TaskManager.spawn``), and by the plan
    store they write through, and by no other code, save the Task Manager's read of the
    person's zone (ADR-0457 §5:4): it is the work's bounds by requester and by sender
    alone, which sees more than the work's sight where that carries a ``covers`` bound.
    Made by :meth:`ActivationState._see` alone and read, never made (ADR-0383 §9:2).

    Raises:
        RuntimeError: Where no admitted work is running here, which has no sight.
    """
    state = active_state()
    sight = None if state is None else state._writing_sight
    if sight is None:
        msg = "a work's write is checked only by its writing sight (ADR-0455 §3:3)"
        raise RuntimeError(msg)
    return sight


def admit_channel(  # noqa: PLR0913 — the input, its reply, the two metadata seams, the stage bound, the messages it took in, who sent them, through which devices, a task's occurrence's task, a tap's outcome's tap, the check's mode, its messages' labels, and its starting privacy
    input: ChannelInput,  # noqa: A002 — channel contract parameter
    reply: ReplyCapability | None,
    *,
    clock: Clock,
    id_factory: Callable[[], str],
    stage_limit: int = DEFAULT_STAGE_RECORD_LIMIT,
    messages: Sequence[RecordedInputMessage] = (),
    carries_outside_mark: bool = False,
    senders: Sequence[ReadSender] = (),
    message_devices: Sequence[RecordedMessageDevices] = (),
    message_scores: Sequence[RecordedMessageScore] = (),
    task: ScheduledTask | None = None,
    tap: ApprovalTap | None = None,
    check_decides: bool = False,
    labels: Sequence[PeopleSet] = (),
    said: tuple[SayField, LevelField] | None = None,
    records_mark: bool = False,
    message_viewers: Sequence[Viewers] = (),
    starting_privacy: Viewers | None = None,
) -> ActivationState:
    """Allocate capture metadata after channel validation, without making it admission policy.

    The trigger's ``parties`` are what the channel's kind declares of its input
    (ADR-0351 §3:1), read from the one declaration beside the dispatch table and fixed
    on the episode here (§2:8), and each of its ``messages`` carries the party the kind
    declares for it: its sender's words for one the sender wrote, the person its link
    names or unknown where none is identified (§3:2), and a forward's original sender,
    claimed, for a forward (§2:6, §2:7). ``declared_input`` refuses a channel type that
    declares none; the dispatch table has already refused every such type by the time
    this runs.

    A channel that is not a conversation is on its own channel from admission, as an
    event's is, so its episode is read by it (ADR-0283 §1, ADR-0323 §10); a
    conversation's is named once its lifecycle has resolved it (ADR-0275 §4:5).
    ``messages`` are each message the input took in, recorded on the trigger
    (ADR-0323 §5:4); none for a channel that records none. ``carries_outside_mark`` is
    whether the input carries the outside-content mark, as an occurrence of a scheduled
    task carrying it does (ADR-0350 §3:8): its kind declares its parties for that, with
    unknown beside the assistant's statement (ADR-0351 §3:6).

    **Who sent it** (ADR-0368 §2:6): the trigger records its senders, its reader's finding
    from the accounts it arrived by: those its ``messages`` each record, and ``senders``,
    for an input whose trigger records no messages, as the hub chat's does, whose parties
    are read from them; none for an input no person sent. **The three facts** it starts
    with are recorded from the trigger here (§2:4), a task's occurrence's from the task its
    input names too, ``task``, whose author's authority its work carries in advance
    (§6:1), and logged
    (:func:`~ai_assistant.orchestration.work_facts.log_facts`): every reader reads them
    (ADR-0368 §9:1, §9:5), and a work whose facts could not be decided records none,
    which no reader reads as any person's.

    **A tap's outcome** (ADR-0402 §2:1, §2:2): ``tap`` is, for an approval a person's tap
    approved or denied, its request's answer, whose tapper's authority its work carries at
    the level the tap came by (:attr:`ActivationState.tapped_facts`), the facts recorded
    here (§1:2); ``None`` for every other input, an expiry's included.

    **Whether the check's mode decides** (ADR-0397 §7:1, §7:6): ``check_decides``, the
    engine's one reading of its mode, handed in at every place it admits a work and kept
    on the state as the work's one reading of it (:attr:`ActivationState.check_decides`),
    for the readers that keep it (ADR-0441 §8:2). The facts recorded here read none of it:
    a tap's are the ones recorded, and a forward's input records its author's authority,
    whatever it is (ADR-0397 §2:3, ADR-0441 §8:1). The work's sight takes no bound from its
    say in either (ADR-0407 §7:2).

    **Through which devices** (ADR-0378 §7:1): ``message_devices`` are, for an input whose
    trigger records no messages, as the hub chat's, each message's device it came through
    beside the device it is written from, fixed on the trigger beside its senders.
    ``message_scores`` are, for such an input, each message's score as read, by position
    (ADR-0417 §6's row, §6:2, §4:14).

    **Its messages' labels** (ADR-0393 §5:1, §5:2): ``labels`` are the audience labels its
    intake fixed for its messages when the hub first took each in, or, for an input no
    person sent, its place's start level when it arrived, recorded on the trigger. The
    work's floor is their meet, written with the facts here and met again at each join
    (§5:3, :attr:`ActivationState.floor`). Nothing reads either to decide anything yet.

    **Its say and level** (ADR-0395 §3, §4:2), set by code here from what it arrived with:
    where it records messages, their says taken together and the lowest of their levels,
    each message's set by :func:`~ai_assistant.core.types.message_said` at admission;
    otherwise ``said``, which its caller gives: for an input no person sent, from the rows
    for it (a task's occurrence, an approval's outcome), and for the hub chat's, whose
    trigger records no messages, its messages' taken together as the transcript write
    set them when they arrived (§3:1), so the input and its messages are one decision;
    and otherwise its senders' (:func:`~ai_assistant.core.types.sender_said`), or, where
    it has none, a stranger's at none, as a source's text shown by no rule of ADR-0371
    §3 is, an informational event's among them.

    **Its score** (ADR-0417 §6's memory rows, §9:8; the coordinator's rulings A2 and A3 on
    PR #4021): each message it records takes its sender's stamps under the viewers its
    input's label held when it arrived, ``message_viewers``, one for each message in
    order; where they are not given, its ``labels``' meet for every message, as the one
    label an input carries, and anyone where it has none
    (:func:`~ai_assistant.core.channel_validation.arrived_message_score`); and the
    trigger's score is its messages' scores taken together, every stamp of each kept.
    A task's occurrence, recording none, takes its task's instruction's score as the
    task holds it, every stamp kept (§6's row). The hub chat's input, recording none,
    takes its ``message_scores`` taken together, every stamp of each kept (§6's row, the
    review's architecture 8 on tree ``15fa636afaf0``; the PR's reading 99 gives way for
    it). Any other input that records none is scored from its say and level with its
    ``labels``' meet as the reach, as built.

    **Whether its mark is recorded** (ADR-0393 §4:4, ADR-0394 §3:4): ``records_mark``, the
    engine's one answer, fixed as it was built, which every write the work makes reads
    (:attr:`ActivationState.records_mark`).

    **Its starting privacy** (ADR-0420 §6:2; ADR-0449 §2:2, §3:1): ``starting_privacy``,
    where its caller gives it, which an approve's work's does, its request's score's privacy;
    otherwise ``privacy_of`` its trigger's score as admitted here, the privacy of the stamps
    of the inputs that started it, a task's firing's its instruction's. Fixed here, once,
    and read by the person block's start test (:attr:`ActivationState.starting_privacy`;
    ADR-0454 §2:2).
    """
    arrival = tuple(message_viewers)
    floor = labels_floor(labels)
    if messages and not arrival and floor is not None:
        arrival = (converted_viewers(floor),) * len(messages)
    parties, recorded = declared_input(
        input.target,
        messages,
        senders=tuple(one.sender for one in senders),
        carries_outside_mark=carries_outside_mark,
        viewers=arrival,
    )
    on_its_channel = (
        isinstance(input.target, ChannelIdentity) and input.target.channel_type != "conversation"
    )
    payload = (
        RecordedSpeechInput(media_type=input.payload.audio.media_type, transcript=None)
        if isinstance(input.payload, SpeechChannelPayload)
        else RecordedTextInput(text=input.payload.text)
    )
    activation_id, started_at = _metadata(clock, id_factory)
    arrived = arrived_said(recorded, senders, said)
    state = ActivationState(
        trigger=RecordedChannelTrigger(
            target=input.target,
            channel=(
                input.target
                if on_its_channel and isinstance(input.target, ChannelIdentity)
                else None
            ),
            payload=payload,
            context=input.context,
            reply=reply,
            parties=parties,
            messages=recorded,
            senders=canonical_senders(
                (
                    *(one.sender for one in senders),
                    *(one.sender for one in recorded if one.sender is not None),
                )
            ),
            message_devices=tuple(message_devices),
            message_scores=tuple(message_scores),
            score=_arrived_score((*recorded, *message_scores), task, arrived, labels),
        ),
        activation_id=activation_id,
        started_at=started_at,
        conversation_id=(
            input.target.instance_id
            if isinstance(input.target, ChannelIdentity) and not on_its_channel
            else None
        ),
        stage_limit=stage_limit,
        clock=clock,
        records_mark=records_mark,
        check_decides=check_decides,
    )
    # ADR-0418 §5:1: the requesters, found once, here, and never changed.
    requesters = found_requesters(state.trigger, task=task, tap=tap)
    state.requesters = requesters
    # ADR-0418 §5:6, ADR-0439 §8:2: the live work starts no higher than
    # its senders were read at when taken in; nothing of it is stored.
    state.started_facts = _as_taken_in(
        record_started(
            state.trigger,
            requesters,
            activation_id=activation_id,
            task=task,
            tap=tap,
        ),
        senders,
    )
    if tap is not None:
        # ADR-0402 §1:2: the tap's facts are the ones recorded.
        state.tapped_facts = state.started_facts
    # ADR-0420 §6:2, ADR-0449 §3:1: the starting privacy, fixed here and never after.
    state._starting_privacy = (
        privacy_of(state.trigger.score) if starting_privacy is None else starting_privacy
    )
    # ADR-0383 §6:6: the work's sight is made when its facts are first recorded.
    state._see(at="start")
    return state


def arrived_said(
    messages: Sequence[RecordedInputMessage],
    senders: Sequence[ReadSender],
    said: tuple[SayField, LevelField] | None,
) -> tuple[SayField, LevelField]:
    """An arriving input's say and level as a whole (ADR-0395 §3, §3:3, §4:2).

    Its messages' taken together where it records any; otherwise ``said``, given for an
    input no person sent; otherwise its senders' taken together; and otherwise a
    stranger's at none. Taken together as ADR-0407 §5:2 folds texts
    (:func:`~ai_assistant.core.types.said_taken_together`).

    Args:
        messages: The messages it records, each carrying its own.
        senders: Who sent an input that records no messages.
        said: The say and level its caller gives an input that records no messages: one
            no person sent, or the hub chat's, from its messages as stored.

    Returns:
        The say and the level.
    """
    if messages:
        return said_taken_together((one.say, one.level) for one in messages)
    if said is not None:
        return said
    if senders:
        return said_taken_together(sender_said(one.sender.speaker, one.sureness) for one in senders)
    return Say.a_stranger(), Sureness.NONE


def _arrived_score(
    messages: Sequence[RecordedInputMessage | RecordedMessageScore],
    task: ScheduledTask | None,
    said: tuple[SayField, LevelField],
    labels: Sequence[PeopleSet],
) -> Score:
    """An arriving input's score (ADR-0417 §6's ``RecordedChannelTrigger`` row, §9:8).

    Its messages' scores taken together where it records any, or where it holds its
    messages' scores as read (the hub chat's), every stamp of each kept (§4:13); a task's
    occurrence's, its task's instruction's score as the task holds it, every stamp kept
    (§6's row: ADR-0414 §16:3, §10:11); and any other input recording none, ``said``
    converted with ``labels``' meet as its reach, as built.
    """
    if messages:
        score = messages[0].score
        for one in messages[1:]:
            score = scores_together(score, one.score)
        return score
    if task is not None:
        return task.score
    return said_score(said[0], said[1], labels)


def _as_taken_in(facts: WorkFacts | None, senders: Sequence[ReadSender]) -> WorkFacts | None:
    """``facts`` at the level its senders were read at when its input was taken in, where lower.

    A sender holds no sureness (ADR-0418 §5:6), and the input's score holds its messages'
    scores as they arrived (ADR-0417 §6's row). A link lowered between a message's arrival
    and its take-in is read again by its reader at take-in, and the live work starts at the
    lower of the two, unstored, as the built facts started at the take-in level: so its
    level only falls against the arrival's, as on ``main``. Nothing is added to any score,
    and the stored record's derived facts read its scores alone (ADR-0439 §8:1 to §8:3).
    """
    if facts is None or facts.authority.kind is not AuthorityKind.SENDERS:
        return facts
    persons = set(facts.authority.persons)
    read = [
        one.sureness
        for one in senders
        if one.sureness is not None and one.sender.speaker in persons
    ]
    if not read or min(read) >= facts.level:
        return facts
    return WorkFacts(for_whom=facts.for_whom, authority=facts.authority, level=min(read))


def _read_no_higher(facts: WorkFacts, reads: Sequence[LinkRead]) -> WorkFacts:
    """``facts`` at the lowest level its persons' links were read at, where lower (§8:2)."""
    if facts.authority.kind is not AuthorityKind.SENDERS:
        return facts
    persons = set(facts.authority.persons)
    read = [one.level for one in reads if one.sender.speaker in persons]
    if not read or min(read) >= facts.level:
        return facts
    return WorkFacts(for_whom=facts.for_whom, authority=facts.authority, level=min(read))


def canonical_activation_id(minted: object) -> bool:
    """Whether ``minted`` is canonical UUID4 text, which an activation id is (ADR-0275 §6:1)."""
    if not isinstance(minted, str):
        return False
    try:
        value = UUID(minted)
    except ValueError:
        return False
    return value.version == 4 and str(value) == minted  # noqa: PLR2004 — mandated UUID version


def _metadata(clock: Clock, id_factory: Callable[[], str]) -> tuple[str | None, datetime | None]:
    activation_id = None
    started_at = None
    try:
        minted = id_factory()
        if not canonical_activation_id(minted):
            raise ValueError("activation IDs require canonical UUID4 text")
        activation_id = minted
    except Exception:
        _log.warning("activation_capture_degraded", stage="admission", reason="identifier")
    try:
        started_at = clock()
    except Exception:
        _log.warning("activation_capture_degraded", stage="admission", reason="clock")
    return activation_id, started_at


def terminal_status(  # noqa: PLR0911 — ADR-0275's ordered terminal branches, and ADR-0276 §6's row among them
    state: ActivationState, failure: BaseException | None
) -> tuple[ProcessingStatus, ProcessingReason]:
    """Apply ADR-0275's ordered terminal conditions without interpreting response prose.

    ADR-0275 §5:3's table without rows 5, 8, 9 and 10, which classified the old
    path's composition failure and its parks and questions, and with row 6 reading
    "another declared operational error" alone (ADR-0318 §5:2).

    A pass whose end entry is the stop's — whose mark is set, which is the same fact
    (ADR-0297 §3:3) — is ``interrupted / stopped``, ahead of every other row, the
    cancellation row included (ADR-0297 §4).

    A phases pass that returned unfinished (:attr:`ActivationState.unfinished`) is
    ``failed / processing_failed``: it could not finish, so the state shows *couldn't
    finish* beside the message saying so (ADR-0293 §8:3, ADR-0317 §3:5). One that
    returned silent has finished, and is ``completed / returned`` (ADR-0317 §2:3).
    """
    if state.stopped:
        return ProcessingStatus.INTERRUPTED, ProcessingReason.STOPPED
    if isinstance(failure, asyncio.CancelledError):
        return ProcessingStatus.INTERRUPTED, ProcessingReason.CANCELLED
    if isinstance(failure, ModelTimeoutError | SpeechTimeoutError):
        return ProcessingStatus.FAILED, ProcessingReason.TIMEOUT
    # No failure classifies as a transcription failure since ADR-0313 §3:1 retired
    # `converse_spoken`, whose `TranscriptionFailedError` was the one that did.
    # ADR-0276 §6: immediately below transcription failure and above output oversize.
    # The flag carries the reason through the event path's outward mapping.
    if isinstance(failure, UnderstandingError) or (
        failure is not None and state.understanding_unparseable
    ):
        return ProcessingStatus.FAILED, ProcessingReason.UNDERSTANDING_FAILED
    if isinstance(failure, OversizedValueError):
        return ProcessingStatus.FAILED, ProcessingReason.OUTPUT_OVERSIZED
    if isinstance(failure, AssistantError) or (failure is None and state.unfinished):
        return ProcessingStatus.FAILED, ProcessingReason.PROCESSING_FAILED
    if failure is not None:
        return ProcessingStatus.FAILED, ProcessingReason.INTERNAL_ERROR
    if state.no_words:
        return ProcessingStatus.COMPLETED, ProcessingReason.NO_CONTENT
    return ProcessingStatus.COMPLETED, ProcessingReason.RETURNED


#: ADR-0395 §5:4's step: from the version that marks an input relayed, it counts with a
#: stranger taken together with its say. A text holding anyone's voice alone holds none
#: (ADR-0407 §5:1), and lowers no level a person is named at (§5:2), so the mark adds
#: anyone's voice to that input in that work alone and its sender's voice keeps its
#: strength (§4:3).
_RELAY: Final = SaidStep(
    kind=SaidKind.RELAY.value, said=Said(say=Say.a_stranger(), level=Sureness.NONE)
)


def _placed(
    steps: Iterable[SaidStep], *, came: SaidCame, reads_from: int, rerun_began: bool = False
) -> Iterator[PlacedSaidStep]:
    """``steps``, each placed where it came: a relay mark as one, wherever it is held."""
    for step in steps:
        at = SaidCame.RELAY if step is _RELAY else came
        yield PlacedSaidStep(came=at, reads_from=reads_from, step=step, rerun_began=rerun_began)


def _input_steps(messages: Sequence[RecordedInputMessage], whole: Said) -> Iterator[SaidStep]:
    """An input's steps: each message its own, its writer's words first, then it whole.

    Words its medium marks as forwarded or quoted are named so (§6:2); the input whole is
    its say and level as recorded, its messages' taken together and the lowest (§3:3).
    """
    own = [one for one in messages if one.forwarded_from is None]
    forwarded = [one for one in messages if one.forwarded_from is not None]
    for one in own:
        yield SaidStep(kind=SaidKind.INPUT.value, said=Said.of(one))
    for one in forwarded:
        yield SaidStep(kind=SaidKind.FORWARDED.value, said=Said.of(one))
    yield SaidStep(kind=SaidKind.INPUT.value, said=whole)


def _joined_steps(
    joined: JoinedInput, *, facts: WorkFacts | None, relay: bool = True
) -> Iterator[SaidStep]:
    """A joined input's steps: its words, the sureness at its join, its own relay mark.

    ADR-0368 §2:5's sureness at the join, ``facts``' level (the facts it recorded, or a
    tap's outcome's work's kept ones, :meth:`ActivationState._kept_join_facts`), and §5:4's
    mark where an absorption or a take appended it relayed (ADR-0351 §5:14), each input by
    its own mark; without ``relay``, its mark is left out, as the cut's say and level take
    it (ADR-0398 §4:2, §4:3).
    """
    yield from _input_steps(joined.messages, Said.of(joined))
    if facts is not None:
        yield SaidStep(kind=SaidKind.INPUT.value, said=Said(say=ADDS_NO_ONE, level=facts.level))
    if relay and joined.relayed:
        yield _RELAY
