"""Every store a person's hub keeps, as ADR-0326 §7's upgrade check writes and reads it.

The upgrade check (``scripts/upgrade_check.py``) writes a data directory with the build
at a pull request's base and opens it with the build at its head. This module is the
half of it that knows the stores: for each one, which files it keeps under
``Settings.data_dir``, how to write records into it through its own API, and how to read
every record back as plain JSON. It is run by **both** builds: the base's copy of this
file writes and reads under the base's code, and the head's copy reads under the head's.

**A pull request that adds a store adds it here** (ADR-0326 §7:3). The check makes
forgetting hard twice over: a file the head's composition leaves under the data
directory that no entry of :data:`STORES` claims fails the check, and
``tests/upgrade/test_upgrade_stores.py`` fails on any ``*.db`` file name in the package
that no entry claims, a store only a setting opens included.

**A pull request that changes what a store reads back** — a field renamed, a value
reshaped, a record dropped by its upgrade under the owner's ruling (ADR-0326 §4:4) —
says so here, by raising that store's :attr:`Store.shape` and adding a carry from the
old shape (:attr:`Store.carries`). The carry is what "carried as the head's upgrades
carry it" (§7:2) means in the check: it turns what the base build read back into what
the head build must read back. A field *added* to a stored model needs no carry, since
the comparison lets the head read back more than the base did; anything else that
differs fails until a carry says it should.

**A step rewritten in place after its label moved and before any build reaching that
label was deployed owes a label carry** (:attr:`Store.label_carries`). A shape carry
fires on every base read back at an older shape, so it cannot say what such a step does
when the step changes no shape: a base written before the step leaves the file below
the step's label and the head's step runs over it, while a base written after it
(``main``, CI's base for the very pull request that rewrote it) leaves the file at the
label and the head does not step it. A label carry is applied only where the head's
step runs: :attr:`Store.label` reads the label the base left in the store's file, from a
copy of the data directory before the head opens it (the one thing read off a file
rather than through its store, which would step it), and each :class:`LabelCarry`
whose :attr:`LabelCarry.step` is above that label turns the base's read-back, carried
to the head's shape, into what the step reads back. A label that cannot be read fails
the check. Like a shape carry, it restates what the head's upgrade does to what this
module's writers write, and refuses, as a finding, a record it does not restate.

**Writes go through each store's public API, never hand-built SQLite** (the brief for
#3136), with records shaped the way the package's own contract suites shape them. Every
store is opened at the path :func:`ai_assistant.app.build_composition` (or, for the
device roster, ``service/hub.py``) opens it at, with the tuning
:func:`check_settings` gives the composition.

**The diagnostic record is not here** (ADR-0326 §8): the check neither writes nor opens
it, and the coverage rule ignores ``diagnostics/``. Nor are the instance lock and the
sockets (§2:2).
"""

from __future__ import annotations

import contextlib
import dataclasses
import enum
import json
import sqlite3
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

from pydantic import BaseModel

from ai_assistant.app.composition import (
    IDENTITIES_FILENAME,
    PERMISSION_LINES_FILENAME,
    PERSON_MODEL_FILENAME,
    PLACE_SETTINGS_FILENAME,
    PROFILE_FIELD_CHARS,
    THING_RECORDS_FILENAME,
    telegram_intake_path,
)
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    MAX_STORY_PAGE,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    Account,
    ActionRequest,
    ActivationEffect,
    ActivationUnderstanding,
    ApprovalCard,
    ApprovalGiver,
    ApprovalOutcomePush,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalStepAnswer,
    ApprovalTap,
    ApprovalWriteAnswer,
    Attestation,
    CallKind,
    CandidateDecline,
    ChannelContext,
    ChannelIdentity,
    ChatDevice,
    ControllerRule,
    ControllerStage,
    CostBasis,
    DataTier,
    DeviceAccess,
    DeviceRole,
    DueAfterTasks,
    DueAt,
    DueNow,
    DueOnRule,
    EpisodeProcessingRecord,
    EpisodicMemory,
    EvaluationTrace,
    FindingAnnotations,
    GrantScope,
    Idempotency,
    InputPart,
    InputSender,
    JoinedInput,
    LinkAct,
    LinkActHow,
    Memory,
    MemoryMark,
    MemoryOperation,
    MemoryOperationKind,
    MemorySource,
    MemorySupport,
    MemoryWriterName,
    MessageAuthor,
    NewMessage,
    NotificationCandidate,
    NotificationPreferences,
    ObservationAttempt,
    ObservationAttemptEnd,
    ObservationFinding,
    ObservationRecord,
    ObservationState,
    ObservationWrite,
    ObserverCall,
    ObserverStep,
    OccurrencePush,
    OccurrenceState,
    PeopleSet,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    PersonActHow,
    PersonModelAct,
    PinPart,
    Placement,
    PlacementSetter,
    ProcessingReason,
    ProcessingStatus,
    Profile,
    ProfileField,
    ProposedNarrowing,
    ProposedSuggestion,
    Provenance,
    ProvisioningState,
    QuestionPart,
    ReadingCertainty,
    ReadOutcome,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    RememberCallPart,
    RequestedCall,
    Reversibility,
    RiskLevel,
    RuleDay,
    RulePush,
    Say,
    ScheduledTaskAuthor,
    SecretName,
    SecretScope,
    Sight,
    SightMode,
    SituationLabel,
    SourceGrant,
    SourceReadRecord,
    StageEntry,
    StageOutcome,
    StartingTable,
    StoryActor,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    SuggestionKind,
    SupportDirection,
    SupportHolder,
    SupportOrigin,
    Sureness,
    TaskRuleKind,
    TaskSpawn,
    TaskWriteAnswer,
    TelegramOutcome,
    ThingKey,
    ThingKind,
    TicketClaim,
    ToolCost,
    ToolDefinition,
    ToolOutcome,
    TraceKind,
    TraceOutcome,
    UnderstandingOmission,
    UnderstandingProducer,
    Viewers,
    converted_score,
    derived_level,
    episode_taken_with_its_parts,
    reach_score,
    rests_on_recorded_external_content,
    rule_score,
    said_score,
    stamped_support,
    vouched,
)
from ai_assistant.evaluation import SqliteTraceStore
from ai_assistant.memory import (
    DefaultNotificationPolicy,
    SqliteIdentityStore,
    SqliteMemoryStore,
    SqliteNotificationOutbox,
    SqliteNotificationStore,
    SqliteStoryStore,
    SqliteTelegramIntakeRecord,
)
from ai_assistant.memory._channel_item_scores_upgrade import channel_item_scores_record
from ai_assistant.memory._legacy import LEGACY_KINDS, LEGACY_NOTE, legacy_wording
from ai_assistant.memory._requesters_upgrade import requesters_record
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.memory.person_model_store import SqlitePersonModelStore
from ai_assistant.models import HashingEmbedder
from ai_assistant.permissions import (
    SqliteAuditTrail,
    SqlitePermissionTableStore,
    SqlitePlaceSettingsStore,
    SqliteSourceGrantStore,
    SqliteSourceReadTrail,
    SqliteThingRecordStore,
)
from ai_assistant.planning import SqlitePlanStore
from ai_assistant.service.enrolment import ENROLMENTS_FILENAME, EnrolmentStore
from ai_assistant.testing import with_phase_declaration
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.scores import (
    OWNERS_SAY,
    OWNERS_STAMPS,
    message_score,
    placed_home_stamps,
    recall_as_recorded,
)
from ai_assistant.tools.booking import (
    CHARGED_AMOUNT_KEY,
    CHARGED_CURRENCY_KEY,
    DATE_ARGUMENT,
    ORIGIN_ARGUMENT,
    SqliteBookingStore,
)
from ai_assistant.tools.connection_store import ConnectionEntry, SqliteConnectionStore

if TYPE_CHECKING:
    from ai_assistant.core.protocols import TraceSink

#: A JSON value, as a snapshot holds one.
type Json = None | bool | int | float | str | list[Json] | dict[str, Json]

#: One store's records as read back: a stable key per record, its value as JSON.
type Records = dict[str, Json]

#: The Telegram line the check configures, so the composition opens its intake record.
TELEGRAM_CONNECTION: Final = "conn-telegram-upgrade"
TELEGRAM_CHAT_ID: Final = 424242

#: The booking provider the check configures, so the composition opens its store.
BOOKING_CONNECTION: Final = "conn-booking-upgrade"
BOOKING_ENDPOINT: Final = "https://bookings.example.invalid"
BOOKING_RETAINED: Final = 5

#: The walk the memory writer advances, so a recorded position is read back.
_WALK: Final = "upgrade-check"

#: How many items a listing read asks for: far more than any writer here writes, so a
#: read-back is whole.
_PAGE: Final = 500


def check_settings(directory: Path) -> Settings:
    """The settings both builds compose the data directory with.

    Every store the composition opens only on a setting is switched on: the Telegram
    line's intake record, the booking provider's store and the person-model store. The
    hashing embedder keeps the check offline and quick; the memory store's schema and its
    upgrades are the same code whichever embedder fills the vectors.

    Args:
        directory: The data directory, absolute and canonical.

    Returns:
        The settings. Nothing is read from the environment file; the caller runs with no
        ``ASSISTANT_*`` variable set (``scripts/upgrade_check.py`` clears them).
    """
    return Settings(
        _env_file=None,  # type: ignore[call-arg]  # pydantic-settings' init-only switch
        data_dir=directory,
        embedder=EmbedderKind.HASHING,
        telegram_connection=TELEGRAM_CONNECTION,
        telegram_user_id=TELEGRAM_CHAT_ID,
        booking_connection=BOOKING_CONNECTION,
        booking_endpoint=BOOKING_ENDPOINT,
        booking_available_from=date(2026, 10, 1),
        booking_available_to=date(2099, 12, 31),
        booking_price_amount=Decimal("120.00"),
        booking_price_currency="EUR",
        booking_billed_amount=Decimal("120.00"),
        booking_billed_currency="EUR",
        booking_retained_records=BOOKING_RETAINED,
        person_model=True,
    )


#: The values :func:`to_json` spells as text, each by its own conversion.
_AS_TEXT: Final[tuple[tuple[type, Callable[[object], Json]], ...]] = (
    (datetime, lambda value: cast("datetime", value).isoformat()),
    (date, lambda value: cast("date", value).isoformat()),
    (Decimal, str),
    (timedelta, lambda value: cast("timedelta", value).total_seconds()),
)


def to_json(value: object) -> Json:
    """``value`` as plain JSON: models dumped, dataclasses walked, instants as text.

    Args:
        value: What a store's read returned.

    Returns:
        The JSON value. Sets are sorted, so two reads of one set compare equal.

    Raises:
        TypeError: If ``value`` holds something this function has no spelling for.
    """
    if isinstance(value, enum.Enum):
        value = value.value
    if value is None or isinstance(value, bool | int | float | str):
        return value
    for kind, spell in _AS_TEXT:
        if isinstance(value, kind):
            return spell(value)
    if isinstance(value, BaseModel):
        return to_json(value.model_dump(mode="json"))
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    return _compound(value)


def _compound(value: object) -> Json:
    """A mapping, set or sequence as JSON, for :func:`to_json`."""
    if isinstance(value, Mapping):
        return {str(key): to_json(item) for key, item in value.items()}
    if isinstance(value, set | frozenset):
        return sorted((to_json(item) for item in value), key=json.dumps)
    if isinstance(value, Sequence):
        return [to_json(item) for item in value]
    msg = f"no JSON spelling for {type(value).__name__}"
    raise TypeError(msg)


def _keyed(prefix: str, items: Sequence[object], key: Callable[[Json], str]) -> Records:
    """``items`` as JSON, each under ``prefix`` and the key ``key`` reads off it."""
    records: Records = {}
    for item in items:
        value = to_json(item)
        records[f"{prefix}/{key(value)}"] = value
    return records


def _field(name: str) -> Callable[[Json], str]:
    """A key function reading one top-level field of a record."""

    def read(value: Json) -> str:
        assert isinstance(value, dict)  # noqa: S101  # every keyed read is a model
        return str(value[name])

    return read


@dataclass(frozen=True, slots=True)
class Moment:
    """The instant a write is stamped from, so every record is recent and none expires.

    Attributes:
        now: When the writer started, to the second.
    """

    now: datetime

    def ago(self, **delta: float) -> datetime:
        """An instant ``delta`` before :attr:`now`.

        Args:
            **delta: :class:`~datetime.timedelta`'s keywords.

        Returns:
            The instant.
        """
        return self.now - timedelta(**delta)


#: Writes one store's records into the data directory.
type Writer = Callable[[Path, Moment], Awaitable[None]]
#: Reads every record of one store back from the data directory.
type Reader = Callable[[Path], Awaitable[Records]]
#: Turns a store's read-back at one shape into what it reads back at the next.
type Carry = Callable[[Records], Records]


@dataclass(frozen=True, slots=True)
class Store:
    """One store a person's hub keeps, as the upgrade check covers it.

    Attributes:
        name: The store's name in a snapshot.
        files: The file names it keeps directly under the data directory, as
            :func:`fnmatch.fnmatch` patterns. Each also covers its SQLite sidecars.
        write: Writes its records through its own API.
        read: Reads every record back.
        shape: What its read-back looks like. Raised by a pull request whose head reads
            back something other than its base did, with a carry from the old value.
        carries: For each shape below :attr:`shape`, the carry to the next one.
        label: Reads the label the base left in the store's file, from a copy of the
            data directory; ``None`` for a store with no :attr:`label_carries`.
        label_carries: The steps rewritten in place before their label was deployed,
            each applied where the base left the file below its label.

    Raises:
        ValueError: If it has label carries and no way to read its label.
    """

    name: str
    files: tuple[str, ...]
    write: Writer
    read: Reader
    shape: int = 1
    carries: Mapping[int, Carry] = field(default_factory=dict)
    label: LabelReader | None = None
    label_carries: tuple[LabelCarry, ...] = ()

    def __post_init__(self) -> None:
        """Refuse label carries with no way to read the label they turn on."""
        if self.label_carries and self.label is None:
            msg = f"{self.name}: a label carry needs the store's label read"
            raise ValueError(msg)


#: Reads the label a store's file holds, from a copy of the data directory.
type LabelReader = Callable[[Path], int]


@dataclass(frozen=True, slots=True)
class LabelCarry:
    """A step rewritten in place after its label moved and before that label was deployed.

    Attributes:
        step: The label the step writes. A file the base left below it is one the
            head's step runs over; one at it or above was written after the step, and
            the head does not step it.
        carry: What the step reads back, from the base's read-back carried to the head's
            shape. It raises :class:`ValueError` on a record it does not restate.
        restates: The decision it restates, for the check's output.
    """

    step: int
    carry: Carry
    restates: str


def _one_label(path: Path, query: str) -> int:
    """The one positive integer ``query`` reads from the SQLite file at ``path``.

    Opened read-write without creating, so a missing file is refused rather than
    created; the caller passes a throwaway copy, whose journal SQLite may recover.

    Raises:
        ValueError: If the file holds no such label.
        sqlite3.Error: If it cannot be opened or queried.
    """
    if not path.is_file():
        msg = f"{path.name} is not a file"
        raise ValueError(msg)
    with contextlib.closing(sqlite3.connect(f"{path.as_uri()}?mode=rw", uri=True)) as conn:
        rows = conn.execute(query).fetchall()
    if len(rows) != 1 or len(rows[0]) != 1 or type(rows[0][0]) is not int or rows[0][0] < 1:
        msg = f"{path.name} holds no label: {query} reads {rows!r}"
        raise ValueError(msg)
    return int(rows[0][0])


def _record_format_label(file: str) -> LabelReader:
    """The label the memory and conversation stores keep: ``episode_record_format``."""

    def read(directory: Path) -> int:
        return _one_label(directory / file, "SELECT version FROM episode_record_format")

    return read


def _user_version_label(file: str) -> LabelReader:
    """The label a store keeps in ``PRAGMA user_version``, where 0 is none."""

    def read(directory: Path) -> int:
        return _one_label(directory / file, "PRAGMA user_version")

    return read


# --- ADR-0409 §5's step, as a label carry restates it ---------------------------------


#: The owner's say, as a read-back holds it: every text this module's writers write.
_OWNERS_SAY_READ: Final = to_json(Say(people=(OWNER_PERSON_ID,)))


#: The levels ADR-0409 §5:1 gives a text naming a person normal from: below normal, at
#: strong, or lowering nothing. A text at none is §5:2's, which no carry here restates.
_GIVEN_NORMAL: Final = frozenset({"lowers_nothing", "weak", "normal", "strong"})


def _not_restated(where: str, what: str) -> ValueError:
    """The refusal of a record a label carry does not restate, as the check reports it."""
    return ValueError(
        f"{where}: {what}; the label carry restates ADR-0409 §5's step for the owner's "
        "texts alone and does not say what the head's step makes of this one"
    )


# --- traces.db ------------------------------------------------------------------------


def _traces(directory: Path) -> SqliteTraceStore:
    return SqliteTraceStore(path=directory / "traces.db")


async def _write_traces(directory: Path, moment: Moment) -> None:
    store = _traces(directory)
    try:
        await store.emit(
            EvaluationTrace(
                kind=TraceKind.OPERATION,
                seam="upgrade_check",
                occurred_at=moment.ago(minutes=5),
                outcome=TraceOutcome.OK,
            )
        )
    finally:
        store.close()


async def _read_traces(directory: Path) -> Records:
    store = _traces(directory)
    try:
        traces: list[EvaluationTrace] = []
        chunk = await store.walk(limit=_PAGE)
        while chunk.traces:
            traces.extend(chunk.traces)
            chunk = await store.walk(after=chunk.position, limit=_PAGE)
        return _keyed("trace", traces, _field("id"))
    finally:
        store.close()


# --- memory.db ------------------------------------------------------------------------


def _memory(
    directory: Path, traces: TraceSink, sight_mode: SightMode = SightMode.COUNT
) -> SqliteMemoryStore:
    return SqliteMemoryStore(
        path=directory / "memory.db",
        embedder=HashingEmbedder(),
        traces_sink=traces,
        sight_mode=sight_mode,
    )


#: The homes a memory store's bound read-back is taken in, each by the owner's act
#: naming it, ``export_domain``'s sight, which sees that home alone by the home a record's
#: score derives (ADR-0442 §8:4), under the key it is read back at. A run's sight read it
#: before ADR-0420's PI-a; from PI-a a run reads by its person bound alone (ADR-0442 §8:3,
#: §14's row A6), so it no longer sees one home alone.
_MEMORY_SEEN_HOMES: Final[dict[str, RecordHome]] = {
    "seen/owner": RecordHome.owners(),
    "seen/shared": RecordHome.shared(),
}


def _provenance(moment: Moment, source: MemorySource = MemorySource.OBSERVED) -> Provenance:
    certain = source is MemorySource.USER_ASSERTED
    return Provenance(
        source=source,
        confidence=1.0 if certain else 0.6,
        last_updated=moment.ago(minutes=30),
        attestation=(
            Attestation(reported_by="calendar", reported_at=moment.ago(minutes=30))
            if source is MemorySource.EXTERNAL
            else None
        ),
    )


#: The channel the activation episode was on, so its channel number is read back.
_CHANNEL: Final = ChannelIdentity(channel_type="conversation", instance_id="upgrade-chat")

#: Who sent the owner's messages the check records: the owner, as the hub's own machine
#: is while the links cannot be read, so marked (ADR-0374 §3:2, §5:1) and a later build
#: reads the mark back. A sender holds no sureness (ADR-0418 §5:6).
_SENDER: Final = InputSender(speaker=OWNER_PERSON_ID, links_unread=True)

#: The requesters of an owner's message's work (ADR-0418 §5:1, §5:4).
_OWNERS_REQUESTERS: Final = (OWNER_PERSON_ID,)


def _with_its_parts(episode: EpisodicMemory) -> EpisodicMemory:
    """``episode`` with its parts' scores taken into its own (ADR-0417 §4:13, §6)."""
    processing = episode.processing_record
    if processing is None:
        return episode
    return episode.model_copy(
        update={
            "score": episode_taken_with_its_parts(
                episode.score,
                processing,
                at_none=derived_level(episode.score) is Sureness.NONE,
                **recall_as_recorded(processing),
            )
        }
    )


def _activation_episode(moment: Moment) -> EpisodicMemory:
    """An ended activation's episode, with its processing record (ADR-0275)."""
    channel = _CHANNEL
    ended = moment.ago(minutes=20)
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(),
            placement=_scored(moment),
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        ),
        id="mem-episode-activation",
        content="The user asked when the dentist appointment is.",
        provenance=_provenance(moment),
        occurred_at=ended,
        # ADR-0393 §4:2: the score, required, so a later build reads one back.
        processing_record=EpisodeProcessingRecord(
            activation_id="act-upgrade-1",
            started_at=moment.ago(minutes=21),
            ended_at=ended,
            trigger=RecordedChannelTrigger(
                target=channel,
                channel=channel,
                payload=RecordedTextInput(text="When is the dentist?"),
                context=ChannelContext(),
                reply=None,
                parties=(SupportHolder.person(OWNER_PERSON_ID),),
                # ADR-0368 §2:6: who sent it, so a later build reads a sender back.
                senders=(_SENDER,),
                # ADR-0393 §5:2: its message's label, so a later build reads one back.
                score=said_score(OWNERS_SAY, LOWERS_NOTHING, (PeopleSet.owner(),)),
            ),
            # ADR-0393 §5:3: the work's floor, its input's label.
            status=ProcessingStatus.COMPLETED,
            reason=ProcessingReason.RETURNED,
            understanding_omitted=UnderstandingOmission.NOT_REACHED,
            stages=ended_pass(ended),
            # ADR-0418 §5:4: its requesters, so a later build reads them back.
            requesters=_OWNERS_REQUESTERS,
        ),
    )


#: The line a taken-over activation ran on, so a joined input names another place.
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="upgrade-line")

#: The owner, whose words every message the check records carries (ADR-0351 §3:2).
_OWNER: Final = SupportHolder.person(OWNER_PERSON_ID)


def _scored(moment: Moment) -> Placement:
    """A record's score as a work writes it while ADR-0393 §4:4 holds: the home's people."""
    return Placement(
        reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=moment.ago(minutes=30)
    )


def _stage(stage: ControllerStage, due: ControllerRule, at: datetime) -> StageEntry:
    return StageEntry(stage=stage, due=due, started_at=at, ended_at=at, outcome=StageOutcome.DONE)


def _joined_episode(moment: Moment) -> EpisodicMemory:
    """An ended activation that took a join on its place and a takeover (ADR-0332 §3, §4).

    Its processing record carries ``joined``, an understanding version that
    ``continues`` another activation, and the takeover's stage and rule, so a later
    build's upgrade check reads back each shape ADR-0332 §7 adds to the record; and, as
    ADR-0349 §10:2 and §10:7 shape them, a version continuing two activations and two
    inputs taken from one activation side by side.
    """
    started, ended = moment.ago(minutes=9), moment.ago(minutes=8)
    joined_at = moment.ago(minutes=8, seconds=50)

    def understood(version: int, *, continues: tuple[str, ...] = ()) -> ActivationUnderstanding:
        return ActivationUnderstanding(
            version=version,
            recorded_at=joined_at,
            producer=UnderstandingProducer.INTERPRETATION,
            meaning="Book Riverside for Saturday, for four.",
            continues=continues,
            score=reach_score(None),
        )

    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(),
            placement=_scored(moment),
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        ),
        id="mem-episode-joined",
        content="The user booked Riverside for Saturday, for four.",
        provenance=_provenance(moment),
        occurred_at=ended,
        processing_record=EpisodeProcessingRecord(
            activation_id="act-upgrade-2",
            # ADR-0418 §5:9: no facts recorded, so Unknown, as the upgrade carries it.
            requesters=(UNKNOWN,),
            started_at=started,
            ended_at=ended,
            trigger=RecordedChannelTrigger(
                target=_CHANNEL,
                channel=_CHANNEL,
                payload=RecordedTextInput(text="Book Riverside for Friday"),
                context=ChannelContext(),
                reply=None,
                parties=(SupportHolder.person(OWNER_PERSON_ID),),
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
            status=ProcessingStatus.COMPLETED,
            reason=ProcessingReason.RETURNED,
            understanding=(
                understood(1),
                understood(2, continues=("act-upgrade-line",)),
                understood(3, continues=("act-upgrade-line", "act-upgrade-web")),
            ),
            stages=(
                _stage(ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, started),
                _stage(ControllerStage.TAKEOVER, ControllerRule.TAKEOVER_UNDECIDED, joined_at),
                _stage(ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, joined_at),
                _stage(ControllerStage.END, ControllerRule.NOTHING_DUE, ended),
            ),
            joined=(
                JoinedInput(
                    joined_at=joined_at,
                    channel=_CHANNEL,
                    messages=(
                        RecordedInputMessage(
                            text="Actually, Saturday",
                            sent_at=joined_at,
                            party=_OWNER,
                            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                        ),
                    ),
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
                JoinedInput(
                    joined_at=joined_at,
                    channel=_LINE,
                    messages=(
                        RecordedInputMessage(
                            text="for four",
                            sent_at=joined_at,
                            position=12,
                            party=_OWNER,
                            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                        ),
                    ),
                    taken_over_from="act-upgrade-line",
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
                # ADR-0349 §7:7: an absorbed activation brings every input it holds, each
                # naming it, so this one's second input stands beside its first.
                JoinedInput(
                    joined_at=joined_at,
                    channel=_CHANNEL,
                    messages=(
                        RecordedInputMessage(
                            text="at seven",
                            sent_at=joined_at,
                            party=_OWNER,
                            score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                        ),
                    ),
                    taken_over_from="act-upgrade-line",
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
            ),
        ),
    )


def _taken_over_episode(moment: Moment) -> EpisodicMemory:
    """An activation whose input was taken, frozen naming its taker (ADR-0352 §5:2, §6:5).

    It froze *stopped*, its end entry the stop's, carrying ``taken_over_by``: the joined
    episode's activation, which took its matter. A new record of its own, read back keyed
    by its id, so no read-back shape moves and the memory store owes no carry: a base
    that predates it reads back no such key, as #3440's records were added.
    """
    started, ended = moment.ago(minutes=9, seconds=30), moment.ago(minutes=8, seconds=50)
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(),
            placement=_scored(moment),
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        ),
        id="mem-episode-taken-over",
        content="The user asked for Saturday, which the booking took in.",
        provenance=_provenance(moment),
        occurred_at=ended,
        processing_record=EpisodeProcessingRecord(
            activation_id="act-upgrade-taken",
            # ADR-0418 §5:9: no facts recorded, so Unknown, as the upgrade carries it.
            requesters=(UNKNOWN,),
            started_at=started,
            ended_at=ended,
            trigger=RecordedChannelTrigger(
                target=_CHANNEL,
                channel=_CHANNEL,
                payload=RecordedTextInput(text="Actually, Saturday"),
                context=ChannelContext(),
                reply=None,
                parties=(SupportHolder.person(OWNER_PERSON_ID),),
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
            status=ProcessingStatus.INTERRUPTED,
            reason=ProcessingReason.STOPPED,
            understanding_omitted=UnderstandingOmission.NOT_REACHED,
            stages=(_stage(ControllerStage.END, ControllerRule.STOPPED, ended),),
            taken_over_by="act-upgrade-2",
        ),
    )


def _support(
    part: InputPart | RememberCallPart, origin: SupportOrigin, moment: Moment
) -> MemorySupport:
    """One support for a memory the check writes, added by ``remember`` (ADR-0328 §4).

    It carries the holder ADR-0345 §2's table gives it, as a writer records one, so a
    later build's upgrade check reads holders back.
    """
    return stamped_support(
        MemorySupport(
            points_at=part,
            origin=origin,
            direction=SupportDirection.FOR,
            backs_as_worded=True,
            when=moment.ago(minutes=20),
            added_at=moment.ago(minutes=19),
            added_by=MemoryWriterName.REMEMBER,
        ),
        None,
    )


def _memory_record(
    record_id: str, content: str, support: MemorySupport, **envelope: object
) -> Memory:
    """A memory resting on ``support``, created citing it (ADR-0328 §3, §5)."""
    return Memory.model_validate(
        {
            "home": RecordHome.owners(),
            "placement": Placement(
                reach=PeopleSet.owner(),
                set_by=PlacementSetter.DERIVED,
                set_at=support.added_at,
            ),
            # ADR-0395 §4:1: a remembered statement the owner's act wrote, at the owner's
            # say, lowering nothing (§3).
            "say": OWNERS_SAY,
            "level": LOWERS_NOTHING,
            **envelope,
            "id": record_id,
            "content": content,
            "supports": (support,),
            "operations": (
                MemoryOperation(
                    kind=MemoryOperationKind.CREATE,
                    cites=support.points_at,
                    at=support.added_at,
                    by=support.added_by,
                ),
            ),
        }
    )


def _pinned_memory(episode: EpisodicMemory, moment: Moment) -> Memory:
    """A memory the user said and then pinned, so a later base writes a pin's support.

    The pin's support (ADR-0338 §4:4) is ``for``, backs the memory as worded, is
    ``sure``, is dated at the pin's instant and was added by the observer (§4:6), so a
    later build's upgrade check reads back the ``pin`` part and the ``pinned`` origin.
    """
    said = _support(InputPart(episode=episode.id), SupportOrigin.USER_MESSAGE, moment)
    pinned = stamped_support(
        MemorySupport(
            points_at=PinPart(pin="pin-upgrade"),
            origin=SupportOrigin.PINNED,
            direction=SupportDirection.FOR,
            backs_as_worded=True,
            how_sure=ReadingCertainty.SURE,
            when=moment.ago(minutes=12),
            added_at=moment.ago(minutes=11),
            added_by=MemoryWriterName.OBSERVER,
        ),
        None,
    )
    created = _memory_record("mem-pinned", "The user is vegetarian.", said)
    return Memory.model_validate(
        created.model_dump()
        | {
            "supports": (said, pinned),
            "operations": (
                *created.operations,
                MemoryOperation(
                    kind=MemoryOperationKind.ADD_SUPPORT,
                    cites=pinned.points_at,
                    at=pinned.added_at,
                    by=MemoryWriterName.OBSERVER,
                ),
            ),
        }
    )


async def _write_memory(directory: Path, moment: Moment) -> None:
    traces = _traces(directory)
    store = _memory(directory, traces)
    episode = _with_its_parts(_activation_episode(moment))
    try:
        await store.add(
            _memory_record(
                "mem-said",
                "The user's sister is called Ada.",
                _support(InputPart(episode=episode.id), SupportOrigin.USER_MESSAGE, moment),
                # ADR-0345 §7, §8, §9: a label, a mark and the people a memory is about,
                # so a later build's upgrade check reads each back.
                subjects=("Ada",),
                involved=(OWNER_PERSON_ID,),
                labels=(
                    SituationLabel(
                        text="family",
                        added_at=moment.ago(minutes=18),
                        added_by=MemoryWriterName.OBSERVER,
                        episode=episode.id,
                    ),
                ),
                marks=(MemoryMark.OCCASION,),
            )
        )
        await store.add(
            _memory_record(
                "mem-remembered",
                "The user prefers mornings for appointments.",
                _support(
                    RememberCallPart(episode=episode.id, effect="effect-upgrade"),
                    SupportOrigin.REMEMBERED,
                    moment,
                ),
            )
        )
        await store.add(
            EpisodicMemory(
                score=message_score(
                    home=RecordHome.owners(),
                    placement=_scored(moment),
                    say=OWNERS_SAY,
                    level=LOWERS_NOTHING,
                ),
                id="mem-episode",
                content="The user moved to Lisbon.",
                provenance=_provenance(moment),
                occurred_at=moment.ago(days=2),
            )
        )
        await store.add(episode)
        await store.add(_with_its_parts(_joined_episode(moment)))
        await store.add(_with_its_parts(_taken_over_episode(moment)))
        await store.add(_pinned_memory(episode, moment))
        chunk = await store.walk_records(_WALK, limit=2)
        if chunk.position is not None:
            await store.advance_walk(_WALK, position=chunk.position)
    finally:
        store.close()
        traces.close()


def _validity_end(record: Mapping[str, Json]) -> str | None:
    """The validity end a record read back carries, as read, or ``None`` where it is open."""
    validity = record.get("validity")
    end = validity.get("valid_until") if isinstance(validity, dict) else None
    return end if isinstance(end, str) else None


def _memory_record_carry(records: Records) -> Records:
    """What a memory store read back before ADR-0328 reads back after it (§16).

    Each semantic, preference or procedural record becomes a memory at its id: its
    wording by §16:3, its envelope fields unchanged (§16:2), one legacy support that
    points at it and carries it whole (§16:4), and a create by ``migration`` at its
    ``last_updated`` (§16:6), followed by an end at its validity end where that had
    already passed, as the head's upgrade, run before this carry, also found. The
    support's ``added_at`` and ``when`` are the upgrade's instant and the cited
    episodes', which this carry leaves to the comparison, which lets the head read back
    more than is said here. The support's ``carries`` is the
    record as stored, which the read-back shows less of than the stored blob holds
    (its ``revision`` is the row's), so the carry names the record's id, kind and
    content in it. Every episode, the walk and the nearest hits are unchanged: a
    record's vector embeds its ``content``, and the records this check writes are worded
    as they were stored.
    """
    carried: Records = {}
    for key, value in records.items():
        if not key.startswith("record/") or not isinstance(value, dict):
            carried[key] = value
            continue
        kind = value.get("kind")
        if kind not in LEGACY_KINDS:
            carried[key] = value
            continue
        provenance = value.get("provenance")
        if not isinstance(provenance, dict):
            carried[key] = value
            continue
        # The core predicate over the validated provenance, as the head's upgrade reads
        # it (§16:4): a user's own assertion never rests on external content, whatever
        # its `derived_from_external` says (ADR-0106 §2's band guard).
        outside = rests_on_recorded_external_content(Provenance.model_validate(provenance))
        part: Json = {"part": "legacy", "record": value["id"]}
        support: dict[str, Json] = {
            "points_at": part,
            "origin": "legacy_outside" if outside else "legacy",
            "direction": "for",
            "note": LEGACY_NOTE,
            "backs_as_worded": True,
            "source_details": provenance.get("attestation"),
            "added_by": "migration",
            "carries": {"id": value["id"], "kind": kind, "content": value["content"]},
        }
        memory: dict[str, Json] = {
            name: value[name]
            for name in ("id", "validity", "expires_at", "about_person", "topics", "placement")
            if name in value
        }
        operations: list[Json] = [
            {
                "kind": "create",
                "cites": part,
                "note": LEGACY_NOTE,
                "at": provenance.get("last_updated"),
                "by": "migration",
            }
        ]
        end = _validity_end(value)
        if end is not None and datetime.fromisoformat(end) <= datetime.now(UTC):
            operations.append({"kind": "end", "cites": part, "at": end})
        memory |= {
            "kind": "memory",
            "content": legacy_wording(value),
            "supports": [support],
            "operations": operations,
            "status": "current" if len(operations) == 1 else "ended",
        }
        carried[key] = memory
    return carried


def _memory_placed_carry(records: Records) -> Records:
    """What a memory store read back before ADR-0345 reads back after it (§13).

    Each memory's ``about_person`` becomes ``subjects`` holding that one name, or
    ``None`` where it named none, and ``involved`` is ``None`` (§13:1); each of its
    topics becomes a label added by ``migration`` and suggested by no episode (§10:2),
    whose instant is the head's upgrade's, which this carry leaves to the comparison; and
    it gains no mark. Each support gains its holder, which the head reads back beside
    what is said here. Every episode, the walk and the nearest hits are unchanged.
    """
    carried: Records = {}
    for key, value in records.items():
        if not key.startswith("record/") or not isinstance(value, dict):
            carried[key] = value
            continue
        if value.get("kind") != "memory":
            carried[key] = value
            continue
        memory = dict(value)
        about = memory.pop("about_person", None)
        topics = memory.pop("topics", None)
        memory["subjects"] = None if about is None else [about]
        memory["involved"] = None
        memory["labels"] = [
            {"text": topic, "added_by": "migration", "episode": None}
            for topic in (topics if isinstance(topics, list) else [])
        ]
        memory["marks"] = []
        carried[key] = memory
    return carried


def _memory_continuing_carry(records: Records) -> Records:
    """What a memory store read back before ADR-0349 reads back after it (§10:6).

    Each episode's understanding versions read back ``continues`` as a sequence: one
    that named an activation as a one-element sequence of it, and one that named none as
    an empty sequence. Nothing else in the episode, no memory, the walk and the nearest
    hits move: an episode's search text, which its vector embeds, is not its
    understanding's ``continues``.
    """
    carried: Records = {}
    for key, value in records.items():
        processing = value.get("processing_record") if isinstance(value, dict) else None
        versions = processing.get("understanding") if isinstance(processing, dict) else None
        if not isinstance(value, dict) or not isinstance(versions, list):
            carried[key] = value
            continue
        understanding: list[Json] = []
        for version in versions:
            if isinstance(version, dict) and "continues" in version:
                held = version["continues"]
                named: Json = [] if held is None else [held] if isinstance(held, str) else held
                version = version | {"continues": named}  # noqa: PLW2901 — the carried version
            understanding.append(version)
        assert isinstance(processing, dict)  # noqa: S101  # read above, with its versions
        carried[key] = value | {"processing_record": processing | {"understanding": understanding}}
    return carried


def _memory_parties_carry(records: Records) -> Records:
    """What a memory store read back before ADR-0351 reads back after it (§9).

    Each episode's trigger reads back no ``origin``, which ADR-0351 §10:2 computes from
    the parties and stores nowhere; what it gains, ``parties``, each message's ``party``
    and each version's and joined input's ``relayed``, the comparison admits as added.
    Nothing else moves: no memory, no support (§9:4), the walk and the nearest hits,
    since an episode's search text, which its vector embeds, reads what the parties give,
    which is the origin it was recorded under.
    """
    carried: Records = {}
    for key, value in records.items():
        processing = value.get("processing_record") if isinstance(value, dict) else None
        trigger = processing.get("trigger") if isinstance(processing, dict) else None
        if not isinstance(trigger, dict) or "origin" not in trigger:
            carried[key] = value
            continue
        assert isinstance(value, dict)  # noqa: S101  # read above, with its trigger
        assert isinstance(processing, dict)  # noqa: S101  # read above, with its trigger
        kept = {name: one for name, one in trigger.items() if name != "origin"}
        carried[key] = value | {"processing_record": processing | {"trigger": kept}}
    return carried


#: ADR-0353 §9:5's retired fields, which the head's upgrade drops from every version.
_RETIRED_UNDERSTANDING: Final = (
    "meaning_ground",
    "references",
    "relationships",
    "unresolved",
    "answers",
)


def _memory_understood_carry(records: Records) -> Records:
    """What a memory store read back before ADR-0353 reads back after it (§9:6).

    Each episode's understanding versions read back without their retired fields, by
    the owner's ruling under ADR-0326 §4:4: the ground, the references, the
    relationships, the unresolved matters and the answer pointers. The referents of a
    version's references and relationships read back in its ``meaning_referents``, after
    its meaning's own, each added once and none it already holds; what each version
    gains, ``unclear``, the comparison admits as added. Nothing else moves: no memory,
    the walk and the nearest hits, since an episode's vector embeds its ``content``.
    """
    carried: Records = {}
    for key, value in records.items():
        processing = value.get("processing_record") if isinstance(value, dict) else None
        versions = processing.get("understanding") if isinstance(processing, dict) else None
        if not isinstance(value, dict) or not isinstance(versions, list):
            carried[key] = value
            continue
        understanding: list[Json] = []
        for version in versions:
            if not isinstance(version, dict):
                understanding.append(version)
                continue
            own = version.get("meaning_referents")
            kept: list[Json] = list(own) if isinstance(own, list) else []
            seen = [json.dumps(one, sort_keys=True) for one in kept]
            for name in ("references", "relationships"):
                held = version.get(name)
                for one in held if isinstance(held, list) else []:
                    referents = one.get("referents") if isinstance(one, dict) else None
                    for referent in referents if isinstance(referents, list) else []:
                        if (text := json.dumps(referent, sort_keys=True)) not in seen:
                            seen.append(text)
                            kept.append(referent)
            reshaped = {
                name: one for name, one in version.items() if name not in _RETIRED_UNDERSTANDING
            }
            understanding.append(reshaped | {"meaning_referents": kept})
        assert isinstance(processing, dict)  # noqa: S101  # read above, with its versions
        carried[key] = value | {"processing_record": processing | {"understanding": understanding}}
    return carried


def _memory_seen_carry(records: Records) -> Records:
    """What a memory store read back before its home columns reads back after them.

    Every record and read is as it was. The head also reads back, for each home of
    :data:`_MEMORY_SEEN_HOMES`, the ids a withholding store bound to the owner's act
    naming that home gives back: exactly the records the base wrote in that home, since the upgrade
    fills each row's home columns from its record (ADR-0383 §5:3, §7:3). Said here from
    each record's own home, so a head that left a column empty, and so withheld a record
    its sight sees, is caught.
    """
    carried = dict(records)
    for key, home in _MEMORY_SEEN_HOMES.items():
        wanted = to_json(home)
        ids = sorted(
            str(value["id"])
            for name, value in records.items()
            if name.startswith("record/")
            and isinstance(value, dict)
            and value.get("home") == wanted
        )
        carried[key] = to_json(ids)
    return carried


def _memory_called_carry(records: Records) -> Records:
    """What a memory store read back before ADR-0356 reads back after it (§13:5).

    Each episode's processing record reads back at ``schema_version`` 12, every stored
    field whole; what it gains, ``call_records``, empty on every record the base wrote,
    the comparison admits as added. Nothing else moves: no memory, the walk and the
    nearest hits.
    """
    carried: Records = {}
    for key, value in records.items():
        processing = value.get("processing_record") if isinstance(value, dict) else None
        if not isinstance(value, dict) or not isinstance(processing, dict):
            carried[key] = value
            continue
        carried[key] = value | {"processing_record": processing | {"schema_version": 12}}
    return carried


#: A record's home's people as the head reads a score back, for each home a record of the
#: check is written in (ADR-0393 §2, ADR-0369 §7:1): the owner, for the owner's domain and
#: the hub's shared things alike.
_HOME_PEOPLE: Final[Json] = to_json(PeopleSet.owner())


def _scored_back(placement: Json) -> Json:
    """A placement the base read back, as ADR-0393 §4:6's upgrade carries it.

    Its home's people, by name: with the setter and instant it had where its reach was
    ``owner``, and set by derivation with no instant otherwise, so none is anyone's.
    """
    if not isinstance(placement, dict) or isinstance(placement.get("reach"), dict):
        return placement
    if placement.get("reach") == "owner":
        return {**placement, "reach": _HOME_PEOPLE}
    return {"reach": _HOME_PEOPLE, "set_by": "derived", "set_at": None}


def _labelled_back(value: Json) -> Json:
    """A trigger or joined input the base read back, carrying the home's people's label."""
    return {**value, "labels": [_HOME_PEOPLE]} if isinstance(value, dict) else value


def _memory_scored_carry(records: Records) -> Records:
    """What a memory store read back before ADR-0393 reads back after it (§4:6, §8:1).

    Every episode and memory reads back its home's people as its score, as
    :func:`_scored_back` says; every episode's trigger and each joined input read back the
    home's people as their one label, and its processing record as its floor, with no
    mark. Nothing else moves: the walk, the channel's episodes, the nearest hits and what
    each home's bound store gives back.
    """
    carried: Records = {}
    for key, value in records.items():
        if not key.startswith("record/") or not isinstance(value, dict):
            carried[key] = value
            continue
        record: dict[str, Json] = {**value, "placement": _scored_back(value.get("placement"))}
        processing = record.get("processing_record")
        if isinstance(processing, dict):
            joined = processing.get("joined")
            carried_processing: dict[str, Json] = {
                **processing,
                "trigger": _labelled_back(processing.get("trigger")),
                "floor": _HOME_PEOPLE,
                "mark": None,
            }
            if isinstance(joined, list):
                carried_processing["joined"] = [_labelled_back(one) for one in joined]
            record["processing_record"] = carried_processing
        carried[key] = record
    return carried


def _memory_dropped_carry(records: Records) -> Records:
    """ADR-0417 §8:3: what the head's upgrade of a shape-9 memory store reads back.

    Under the owner's ruling recorded on issue #3998 (§8:6), and with no earlier step run
    (ADR-0428 §4:1), every table is dropped and the store left as first created: no
    record, so no run sees one, the walk resumes over none, the channel holds no episode
    and no record is searched for.
    """
    del records
    return {**{key: [] for key in _MEMORY_SEEN_HOMES}, "walk": [], "channel": []}


def _memory_requesters_carry(records: Records) -> Records:
    """ADR-0418 §5:9: what the head's upgrade of a shape-10 memory store reads back.

    Every record is carried whole (``memory._requesters_upgrade``): each episode's
    processing record reads back its ``requesters`` in place of its ``facts``, the persons
    its authority names with Unknown for an unidentified sender's, and Unknown for an
    authority of none or no facts; each joined input reads back no facts; and each stored
    sender reads back its ``speaker``, the person where its level is above none and Unknown
    otherwise, its trigger's senders held once each in the one order. Nothing else moves.
    """
    return {
        key: _requesters_back(value) if key.startswith("record/") else value
        for key, value in records.items()
    }


def _requesters_back(record: Json) -> Json:
    """One record's read-back, given what ADR-0418 §5:9's step writes of it."""
    if not isinstance(record, dict) or not isinstance(record.get("processing_record"), dict):
        return record
    converted = requesters_record(json.loads(json.dumps(record)))
    return cast("Json", converted)


def _memory_channel_item_scores_carry(records: Records) -> Records:
    """ADR-0417 §6:2, ADR-0446 §2: what the head's upgrade of a shape-11 memory store reads back.

    Every record is carried whole (``memory._channel_item_scores_upgrade``, issue #4081):
    each ``channel_item`` referent of an understanding version that holds a text and was
    stored with no score reads back with ADR-0446 §2's score: its trigger's stored score
    where it names an item the trigger supplied in its ``context``, and otherwise its
    version's score taken together with the episode's own; one holding no text, and one
    carrying a score, reads back as it was. Nothing else moves.
    """
    return {
        key: _channel_item_scores_back(value) if key.startswith("record/") else value
        for key, value in records.items()
    }


def _channel_item_scores_back(record: Json) -> Json:
    """One record's read-back, given what ADR-0417 §6:2's step writes of it."""
    if not isinstance(record, dict) or not isinstance(record.get("processing_record"), dict):
        return record
    converted = channel_item_scores_record(json.loads(json.dumps(record)))
    return cast("Json", converted)


async def _read_memory(directory: Path) -> Records:
    """Every record, the walk's resumption, and the nearest record to each one's content.

    The records alone would miss an upgrade that kept every row and lost the vector
    index ``search`` reads, or attached its vectors to the wrong rows. So each record is
    searched for by its own content, and the nearest hit is read back: the hashing
    embedder maps that text onto the record's own vector, so where the vectors are
    whole and in place, every record is its own nearest.
    """
    traces = _traces(directory)
    store = _memory(directory, traces, SightMode.WITHHOLD)
    try:
        exported = await store.export()
        records = _keyed("record", exported, _field("id"))
        # ADR-0383 §7:3: what a store bound to the owner's act naming each home gives
        # back (``_memory_seen_carry``): ``export_domain``'s sight, by the home a record's
        # score derives (ADR-0442 §8:4), as a run's sight read it before PI-a (row A6).
        for key, home in _MEMORY_SEEN_HOMES.items():
            seen = await store.bound(Sight.of_owners_act(home)).export()
            records[key] = to_json(sorted(record.id for record in seen))
        rest = await store.walk_records(_WALK, limit=_PAGE)
        records["walk"] = [record.id for record in rest.records]
        records["channel"] = to_json(await store.channel_episode_ids(_CHANNEL, limit=_PAGE))
        for record in exported:
            if record.content:
                found = await store.search(record.content, limit=1)
                records[f"nearest/{record.id}"] = [hit.id for hit in found.records]
        return records
    finally:
        store.close()
        traces.close()


# --- stories.db -----------------------------------------------------------------------


def _stories(directory: Path) -> SqliteStoryStore:
    return SqliteStoryStore(path=directory / "stories.db")


async def _write_stories(directory: Path, moment: Moment) -> None:
    # The store stamps every change with its own clock; ``moment`` gives each score its
    # instant (ADR-0393 §4:2), so a later build reads one back.
    store = _stories(directory)
    # ADR-0417 §6's rows: the owner's own act's score, and a work's at normal.
    owners = converted_score(OWNERS_SAY, LOWERS_NOTHING, _scored(moment))
    works = converted_score(OWNERS_SAY, Sureness.NORMAL, _scored(moment))
    try:
        made = await store.create(
            (StoryMember(kind=StoryMemberKind.ACTIVATION, id="act-upgrade-1"),),
            score=owners,
            actor=StoryActor.OWNER,
        )
        story = made.story_id
        assert story is not None, made  # noqa: S101  # a refusal is the writer's bug
        await store.link(
            story,
            (StoryMember(kind=StoryMemberKind.ACTIVATION, id="act-upgrade-2"),),
            actor=StoryActor.PLANNING,
            trigger="act-upgrade-2",
        )
        await store.append_note(
            story,
            "The appointment moved to Thursday.",
            author=StoryNoteAuthor.PLANNING,
            score=works,
            written_during="act-upgrade-2",
        )
        await store.append_note(
            story,
            "Ask about the bill.",
            author=StoryNoteAuthor.OWNER,
            score=owners,
        )
        # Two summaries, so the first is one a later write replaced, which this build
        # keeps (ADR-0347 §2) and a later build's upgrade check reads back.
        for lines, outside in (
            (("The dentist appointment.",), True),
            (("The dentist appointment, now Thursday.",), False),
        ):
            state = await store.current_summary(story)
            assert state is not None  # noqa: S101  # the story was just made
            await store.write_summary(
                story,
                StorySummaryDraft(
                    lines=tuple(StorySummaryLine(text=text) for text in lines),
                    outside=outside,
                    # A run's score, so a later build reads it back (ADR-0417 §6's row).
                    score=converted_score(
                        OWNERS_SAY, Sureness.WEAK if outside else LOWERS_NOTHING, _scored(moment)
                    ),
                ),
                as_of=state.as_of,
            )
        second = await store.create(
            (StoryMember(kind=StoryMemberKind.ACTIVATION, id="act-upgrade-3"),),
            score=works,
            actor=StoryActor.UNDERSTANDING,
            trigger="act-upgrade-3",
        )
        assert second.story_id is not None, second  # noqa: S101
    finally:
        store.close()


async def _read_stories(directory: Path) -> Records:
    """Every story's records, each version's kept summary, and the store's position.

    ``kept/<story>`` is the summary each version of the story's log wrote, as
    :meth:`~ai_assistant.core.protocols.StoryStore.summary_at` reads it, ``None`` where
    the store holds no text for it (ADR-0347 §2:4); ``position`` is where the store's
    one sequence stands (§2:5). Both are read from shape 2.
    """
    store = _stories(directory)
    try:
        records: Records = {}
        page = await store.stories(limit=MAX_STORY_PAGE)
        for header in page.stories:
            story = header.story_id
            records[f"story/{story}"] = to_json(header)
            records[f"view/{story}"] = to_json(await store.view(story, limit=MAX_STORY_PAGE))
            records[f"log/{story}"] = to_json(await store.log(story, limit=MAX_STORY_PAGE))
            records[f"notes/{story}"] = to_json(await store.notes(story, limit=MAX_STORY_PAGE))
            versions = await store.summary_versions(story, limit=MAX_STORY_PAGE)
            records[f"summaries/{story}"] = to_json(versions)
            records[f"summary/{story}"] = to_json(await store.current_summary(story))
            records[f"kept/{story}"] = [
                {
                    "version": one.version,
                    "summary": to_json(await store.summary_at(story, one.version)),
                }
                for one in (() if versions is None else versions.versions)
            ]
        records["position"] = await store.position()
        return records
    finally:
        store.close()


def _stories_kept_carry(records: Records) -> Records:
    """ADR-0347 §5:1: what the head's upgrade of a shape-1 story store reads back.

    The base kept each story's current summary alone, and the head's upgrade keeps it
    as the text of the version that wrote it, no earlier version gaining any: so each
    story's ``kept`` names every version its log holds, with the story's current
    summary at the version that wrote it and ``None`` at every other. The position is
    the counter the base's summary reads reported as their ``as_of``, which the upgrade
    leaves where it stood; with no story, nothing was ever written on it.

    Raises:
        TypeError: If a story's summary or version records are not what a shape-1
            read-back holds.
    """
    carried = dict(records)
    position: Json = 0
    for key, value in records.items():
        if not key.startswith("summary/"):
            continue
        story = key.removeprefix("summary/")
        versions = records.get(f"summaries/{story}")
        if not isinstance(value, dict) or not isinstance(versions, dict):
            msg = f"a shape-1 story read-back holds no summary and version log for {story}"
            raise TypeError(msg)
        current = value.get("summary")
        logged = versions.get("versions")
        if not isinstance(logged, list) or not (current is None or isinstance(current, dict)):
            msg = f"a shape-1 story read-back's summary records for {story} are not records"
            raise TypeError(msg)
        numbers = [one.get("version") if isinstance(one, dict) else None for one in logged]
        carried[f"kept/{story}"] = [
            {
                "version": number,
                "summary": (
                    current if current is not None and number == current.get("version") else None
                ),
            }
            for number in numbers
        ]
        position = value.get("as_of")
    carried["position"] = position
    return carried


def _stories_sure_carry(records: Records) -> Records:
    """ADR-0401 §3:1, ADR-0407 §11:1: what the head's step reads back from shape-2 stories.

    Every note and summary version is its story's home's people's at normal, whatever it
    was written at: the step gives each one's say and level again and moves nothing else.
    A story read-back holds a say and a level on a note or a version alone, and this
    writer's stories are all the owner's, whose say every one already holds, so every
    level becomes normal.
    """
    return {key: _normal_levels(value) for key, value in records.items()}


def _stories_dropped_carry(records: Records) -> Records:
    """ADR-0417 §8:3: what the head's upgrade of a shape-3 story store reads back.

    Under the owner's ruling recorded on issue #3998 (§8:6), every table is dropped and the
    store left as first created: no story, and the store's one sequence at its start.
    """
    carried = {key: value for key, value in records.items() if "/" not in key}
    carried["position"] = 0
    return carried


def _normal_levels(value: Json) -> Json:
    """``value`` with every level it holds normal, the owner's say being held already."""
    if isinstance(value, dict):
        return {
            key: "normal" if key == "level" else _normal_levels(one) for key, one in value.items()
        }
    if isinstance(value, list):
        return [_normal_levels(one) for one in value]
    return value


# --- audit.db -------------------------------------------------------------------------


def _audit(directory: Path) -> SqliteAuditTrail:
    return SqliteAuditTrail(path=directory / "audit.db")


def _tool(**overrides: object) -> ToolDefinition:
    fields: dict[str, object] = {
        "id": "send_email",
        "capability": "send_email",
        "description": "Send an email.",
        "risk_level": RiskLevel.LOW,
        "reversibility": Reversibility.REVERSIBLE,
        "side_effecting": True,
        "reads": (),
        "writes": (),
        "discloses": (),
        "cost": ToolCost(basis=CostBasis.FREE),
        "idempotency": Idempotency.NONE,
        # ADR-0418 §4:1, §4:4: the hub's declarations name their kinds and carry no default
        # grant, so the audit trail and the plan store a later head reads back hold one so.
        "kinds": (SOLE_KIND,),
    }
    fields.update(overrides)
    return ToolDefinition(**with_phase_declaration(fields))  # type: ignore[arg-type]


def _decision(
    decision_id: str, outcome: PermissionOutcome, at: datetime, tool: ToolDefinition
) -> PermissionDecision:
    return PermissionDecision.from_request(
        ActionRequest(tool=tool),
        PermissionRuling(outcome=outcome, reason=f"ruled {outcome}"),
        id=decision_id,
        decided_at=at,
    )


async def _write_audit(directory: Path, moment: Moment) -> None:
    store = _audit(directory)
    try:
        await store.record(
            _decision("d-upgrade-confirm", PermissionOutcome.CONFIRM, moment.ago(hours=2), _tool())
        )
        allowed = _decision(
            "d-upgrade-allow", PermissionOutcome.ALLOW, moment.ago(hours=1), _tool()
        )
        await store.record(allowed)
        claim = await store.claim_invocation(decision=allowed)
        await store.complete_invocation(
            claim_id=claim.id,
            outcome=ToolOutcome.SUCCEEDED,
            incurred_cost=ToolCost(basis=CostBasis.FREE),
        )
    finally:
        store.close()


async def _read_audit(directory: Path) -> Records:
    store = _audit(directory)
    try:
        records = _keyed("decision", await store.export(), _field("id"))
        for recorded in await store.export_invocations():
            records[f"invocation/{recorded.invocation.id}"] = to_json(recorded)
        return records
    finally:
        store.close()


# --- plans.db -------------------------------------------------------------------------


def _plans(directory: Path) -> SqlitePlanStore:
    return SqlitePlanStore(path=directory / "plans.db")


async def _write_plans(directory: Path, moment: Moment) -> None:
    store = _plans(directory)
    try:
        await store.record_stop("act-upgrade-stopped")
        await store.claim_activation_effect(
            ActivationEffect(
                id="effect-upgrade-1",
                activation_id="act-upgrade-1",
                round="r1",
                capability="book_stay",
                values_digest="a" * 64,
                decision_id="d-upgrade-allow",
                claimed_at=moment.ago(minutes=15),
                score=placed_home_stamps(RecordHome.owners(), _scored(moment)),
            ),
            match=None,
        )
        await store.finish_activation_effect("effect-upgrade-1", ToolOutcome.SUCCEEDED)
        await store.claim_activation_effect(
            ActivationEffect(
                id="effect-upgrade-2",
                activation_id="act-upgrade-1",
                round="r1",
                place="c-1",
                claimed_at=moment.ago(minutes=14),
                score=placed_home_stamps(RecordHome.owners(), _scored(moment)),
            ),
            match=None,
        )
        # ADR-0329 §16: an episode the observer attempted, which waits for a retry.
        await store.write_observation(
            ObservationRecord(
                episode="activation:act-upgrade-1",
                state=ObservationState.WAITING,
                attempts=(
                    ObservationAttempt(
                        started_at=moment.ago(minutes=10),
                        calls=(ObserverCall(step=ObserverStep.SCOUT, at=moment.ago(minutes=10)),),
                        end=ObservationAttemptEnd.FAILED,
                    ),
                ),
                next_attempt_at=moment.ago(minutes=5),
                findings=(
                    ObservationFinding(
                        id="finding-upgrade-1",
                        episode="activation:act-upgrade-1",
                        claim="The user prefers window seats.",
                        rests_on=(InputPart(episode="activation:act-upgrade-1"),),
                        score=OWNERS_STAMPS,
                    ),
                    # §12:6, §16:4: a finding whose commit failed part-way, carrying the
                    # supply's placement meet and what the commit wrote before failing.
                    ObservationFinding(
                        id="finding-upgrade-2",
                        episode="activation:act-upgrade-1",
                        claim="The user's sister is called Ada.",
                        rests_on=(InputPart(episode="activation:act-upgrade-1", message=0),),
                        written=(
                            ObservationWrite(
                                memory="memory-upgrade-ada",
                                operations=(MemoryOperationKind.CREATE,),
                            ),
                        ),
                        score=rule_score(
                            Placement(
                                reach=PeopleSet.owner(),
                                set_by=PlacementSetter.DERIVED,
                                set_at=moment.ago(minutes=10),
                            )
                        ),
                    ),
                    # ADR-0346 §4:5: a finding carrying the scout's annotations.
                    ObservationFinding(
                        id="finding-upgrade-3",
                        episode="activation:act-upgrade-1",
                        claim="Ada is the user's younger sister.",
                        rests_on=(InputPart(episode="activation:act-upgrade-1", message=0),),
                        annotations=FindingAnnotations(
                            subjects=("Ada", OWNER_PERSON_ID),
                            why="The user mentions Ada often.",
                            situations=("planning a family visit",),
                            narrowing=ProposedNarrowing(reach="owner", note="Family matters."),
                        ),
                        score=OWNERS_STAMPS,
                    ),
                ),
                # ADR-0346 §4:6: a candidate the scout declined, with its reason.
                declines=(
                    CandidateDecline(
                        candidate="effect-upgrade-1", reason="A booking detail, not worth keeping."
                    ),
                ),
                # ADR-0395 §4:1: a producer's say and level, so a later build reads them back.
                score=converted_score(OWNERS_SAY, Sureness.WEAK, _scored(moment)),
            ),
            expected_revision=0,
        )
        await _write_scheduled_tasks(store, moment)
        await _write_approval_requests(store, moment)
    finally:
        store.close()


#: The activation that spawns every scheduled task below, which holds no stop record.
_SPAWNER: Final = "act-upgrade-spawner"

#: The limits the tasks below are written under: ADR-0350 §12:5's defaults.
_CHAIN_LIMIT: Final = 10
_PENDING_LIMIT: Final = 50


async def _spawned(store: SqlitePlanStore, spawn: TaskSpawn, digest: str, moment: Moment) -> None:
    """Write ``spawn`` as :data:`_SPAWNER`'s call to the spawn capability (ADR-0350 §3:3).

    Raises:
        RuntimeError: If the store does not write it, which is the writer's own failure.
    """
    written = await store.write_scheduled_task(
        spawn,
        ActivationEffect(
            id=f"effect-{spawn.id}",
            activation_id=_SPAWNER,
            round="r1",
            capability="spawn",
            values_digest=digest * 64,
            decision_id=f"d-{spawn.id}",
            claimed_at=moment.ago(minutes=13),
            score=placed_home_stamps(RecordHome.owners(), _scored(moment)),
        ),
        match=None,
        chain_limit=_CHAIN_LIMIT,
        pending_limit=_PENDING_LIMIT,
    )
    if written.answer is not TaskWriteAnswer.WRITTEN:
        msg = f"the plan store did not write {spawn.id}: {written!r}"
        raise RuntimeError(msg)


def _task_spawn(task_id: str, moment: Moment, **parts: object) -> TaskSpawn:
    """A spawn for the owner, set in the check's conversation, as the actuator states it.

    The assistant's, by default, so it records no person, at none, and no connection
    (ADR-0368 §6:1).
    """
    return TaskSpawn.model_validate(
        {
            "id": task_id,
            # ADR-0418 §5:3, §5:5: the assistant's, so Unknown requests it.
            "requesters": (UNKNOWN,),
            "setting_connection": None,
            # ADR-0393 §4:2, §5:4: its score and its mark, so a later build reads both back.
            "placement": _scored(moment),
            "mark": PeopleSet.owner(),
            # ADR-0395 §4:1, §4:3: its instruction's say and level, so a later build reads
            # them back.
            "say": OWNERS_SAY,
            "level": LOWERS_NOTHING,
            "when": DueNow(),
            "instruction": f"Do the step {task_id}.",
            "set_in": _CHANNEL,
            "set_at": moment.ago(minutes=13),
            **parts,
        }
    )


async def _write_scheduled_tasks(store: SqlitePlanStore, moment: Moment) -> None:
    """ADR-0350 §12:3, ADR-0340 §9: a task of each when, through each state.

    Every instant is handed in, as a caller computes it: the store computes none
    (ADR-0340 §9:5), so a rule's instants need not fall on its days to be stored.

    Raises:
        RuntimeError: If the store does not write a task or push an occurrence.
    """
    # A one-off task due now, suggesting the line, pushed and settled done (§7:5-§7:6).
    await _spawned(
        store,
        _task_spawn(
            "task-upgrade-now",
            moment,
            places=(_LINE,),
            outside_content=True,
            level=Sureness.WEAK,
        ),
        "b",
        moment,
    )
    pushes = [await store.mark_occurrence_pushed("task-upgrade-now", 1, "act-upgrade-task-1")]
    await store.settle_occurrence("act-upgrade-task-1", OccurrenceState.DONE)
    # A one-off task due at an instant, still pending; and one waiting on it (§5:2, §5:4),
    # pending with no instant due.
    await _spawned(
        store,
        _task_spawn("task-upgrade-at", moment, when=DueAt(at=moment.now + timedelta(days=1))),
        "c",
        moment,
    )
    await _spawned(
        store,
        _task_spawn("task-upgrade-after", moment, when=DueAfterTasks(tasks=("task-upgrade-at",))),
        "d",
        moment,
    )
    # ADR-0340 §4: a task the person set on a weekly rule, missed twice and pushed late:
    # its first occurrence and the one between skipped, the latest pushed, and its
    # successor written pending, all in the push's one step (§4:6, §4:8, §9:3).
    await _spawned(
        store,
        _task_spawn(
            "task-upgrade-rule",
            moment,
            # ADR-0418 §5:3, ADR-0368 §6:4: set by the owner's own message in the
            # system's chat.
            requesters=(OWNER_PERSON_ID,),
            setting_connection=OWN_CHAT_CONNECTION,
            when=DueOnRule(
                repeats=TaskRuleKind.WEEKLY,
                days=(RuleDay.TUESDAY, RuleDay.THURSDAY),
                time_of_day=time(9, 30),
                zone="America/New_York",
                from_date=date(2026, 1, 5),
                until_date=date(2099, 12, 31),
            ),
            first_due_at=moment.ago(days=3),
        ),
        "e",
        moment,
    )
    pushes.append(
        await store.mark_occurrence_pushed(
            "task-upgrade-rule",
            1,
            "act-upgrade-task-2",
            rule=RulePush(
                skipped=(moment.ago(days=2),),
                latest=moment.ago(days=1),
                successor=moment.now + timedelta(days=1),
            ),
        )
    )
    if any(push is not OccurrencePush.PUSHED for push in pushes):
        msg = f"the plan store did not push every occurrence: {pushes!r}"
        raise RuntimeError(msg)


async def _write_approval_requests(store: SqlitePlanStore, moment: Moment) -> None:
    """ADR-0361 §8:2: a request waiting, and one approved by a tap on its card.

    The approved one carries its card and token, its ticket spent by the call it holds,
    and its outcome marked pushed, so a later head reads back each part a request holds.

    Raises:
        RuntimeError: If the store does not write a request or take a step on it.
    """
    for request_id, hotel in (("q-upgrade-waiting", "the Savoy"), ("q-upgrade-approved", "Ritz")):
        request = ApprovalRequest(
            id=request_id,
            addressees=(OWNER_PERSON_ID,),
            activation_id="act-upgrade-asking",
            round="r1",
            call=RequestedCall(tool=_tool(), values={"hotel": hotel}),
            why=f"You asked me to book {hotel}.",
            written_at=moment.ago(minutes=12),
            expires_at=moment.ago(minutes=12) + timedelta(hours=24),
            # ADR-0395 §4:1, §4:3: its call's say and level, so a later build reads them back.
            score=converted_score(OWNERS_SAY, Sureness.NORMAL, _scored(moment)),
        )
        written = await store.write_approval_request(
            request,
            ActivationEffect(
                id=f"effect-{request_id}",
                activation_id="act-upgrade-asking",
                round="r1",
                capability="request_approval",
                values_digest=("f" if hotel == "Ritz" else "e") * 64,
                decision_id=f"d-{request_id}",
                claimed_at=moment.ago(minutes=12),
                request=request_id,
                score=placed_home_stamps(RecordHome.owners(), _scored(moment)),
            ),
            match=None,
        )
        if written.answer is not ApprovalWriteAnswer.WRITTEN:
            msg = f"the plan store did not write {request_id}: {written!r}"
            raise RuntimeError(msg)
    await store.record_approval_card(
        "q-upgrade-approved", ApprovalCard(place=_LINE, position=7, token=_UPGRADE_CARD)
    )
    # ADR-0377 §4:1: the owner tapped, read through the line's link at normal, so a later
    # head reads back who tapped and how sure.
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD,
        at=moment.ago(minutes=11),
        speaker=OWNER_PERSON_ID,
        sureness=Sureness.NORMAL,
    )
    steps = [
        (
            await store.answer_approval_request(
                "q-upgrade-approved", ApprovalRequestState.APPROVED, tap
            )
        ).answer
        is ApprovalStepAnswer.CHANGED,
        await store.mark_approval_outcome_pushed("q-upgrade-approved", "act-upgrade-approval")
        is ApprovalOutcomePush.PUSHED,
        await store.claim_ticket_call(
            ActivationEffect(
                id="effect-upgrade-ticket",
                activation_id="act-upgrade-approval",
                round="r1",
                capability="send_email",
                values_digest="d" * 64,
                decision_id="d-upgrade-ticket",
                claimed_at=moment.ago(minutes=10),
                ticket="q-upgrade-approved",
                score=placed_home_stamps(RecordHome.owners(), _scored(moment)),
            ),
            match=None,
        )
        is TicketClaim.CLAIMED,
    ]
    if not all(steps):
        msg = f"the plan store did not take every step on the approved request: {steps!r}"
        raise RuntimeError(msg)


#: The opaque token minted for the approved request's card (ADR-0361 §4:10).
_UPGRADE_CARD: Final = "upgrade-card-1"


async def _read_plans(directory: Path) -> Records:
    store = _plans(directory)
    try:
        exported = await store.export()
        return {
            "stopped": to_json(exported.stopped_activations),
            **_keyed("effect", exported.activation_effects, _field("id")),
            "observations": to_json(exported.observations),
            # ADR-0350 §12:3: keyed, so a base that predates them reads back no key and
            # the head reads back none either; the shape does not move.
            **_keyed("task", exported.scheduled_tasks, _field("id")),
            # ADR-0361 §8:2: keyed, as the tasks are, so the shape does not move.
            **_keyed("approval", exported.approval_requests, _field("id")),
        }
    finally:
        store.close()


def _plans_requesters_carry(records: Records) -> Records:
    """ADR-0418 §5:9: what the head's upgrade of a shape-12 plan store reads back.

    Every task reads back its ``requesters`` in place of its ``person``, ``author``,
    ``author_person`` and ``setting_level``: the person its author names where its author
    is the person, Unknown where it is the assistant. Nothing else moves.
    """
    return {
        key: _task_requesters_back(value) if key.startswith("task/") else value
        for key, value in records.items()
    }


def _task_requesters_back(task: Json) -> Json:
    """One task's read-back, given what ADR-0418 §5:9's step writes of it."""
    if not isinstance(task, dict):
        return task
    held = {
        key: value
        for key, value in task.items()
        if key not in {"person", "author", "author_person", "setting_level"}
    }
    person = task.get("author_person")
    held["requesters"] = [person] if task.get("author") == "person" else ["unknown"]
    return held


def _plans_addressees_carry(records: Records) -> Records:
    """ADR-0418 §7:5: what the head's upgrade of a shape-13 plan store reads back.

    Every request reads back its ``addressees``, its person alone, in place of its
    ``person``; and its answer, where it was answered, its ``speaker`` and ``sureness`` in
    place of its tapper's ``person`` and ``level``, by ADR-0417 §2:3: a tap naming no one,
    or a person at none or at no recorded level, Unknown with no sureness, and ``strong``
    read as ``normal``. Nothing else moves.
    """
    return {
        key: _request_addressees_back(value) if key.startswith("approval/") else value
        for key, value in records.items()
    }


def _request_addressees_back(request: Json) -> Json:
    """One request's read-back, given what ADR-0418 §7:5's step writes of it."""
    if not isinstance(request, dict):
        return request
    held = {key: value for key, value in request.items() if key != "person"}
    held["addressees"] = [request.get("person")]
    answer = request.get("answer")
    if isinstance(answer, dict):
        tapper = answer.get("person")
        level = answer.get("level")
        spoken = {key: value for key, value in answer.items() if key not in {"person", "level"}}
        if tapper is None or level in {None, "none"}:
            spoken.update(speaker="unknown", sureness=None)
        else:
            spoken.update(speaker=tapper, sureness="normal" if level == "strong" else level)
        held["answer"] = spoken
    return held


def _plans_dropped_carry(records: Records) -> Records:
    """ADR-0417 §8:3: what the head's upgrade of a shape-11 plan store reads back.

    Under the owner's ruling recorded on issue #3998 (§8:6), every record table is dropped
    and the store left as first created: no stop record, effect, observation record, task
    or request.
    """
    del records
    return {"stopped": [], "observations": []}


def _plans_cascade_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0352 reads back after it (§2:6, §6:3-§6:4).

    The upgrade from label 17 applies each cascade record's reach once and drops it, and
    the export no longer carries ``cascades``, so no ``cascade/`` key is read back. The
    base's writer names its one cascade record for an activation outside every lineage,
    so the upgrade cancels no occurrence and writes no stop record, and every other
    record reads back as it was. Were a base's cascade record to reach a task, the head
    would read that task back changed and a stop record added, which this carry does not
    say, so the check would fail rather than pass it unread.
    """
    return {key: value for key, value in records.items() if not key.startswith("cascade/")}


def _plans_observations_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0329 reads back after it (§16:10).

    The upgrade from label 12 adds the observation table, empty, and changes no stop or
    effect record, so a file the base wrote reads back as it did, with no observation
    record beside it.
    """
    return {**records, "observations": []}


def _plans_finding_carry(records: Records) -> Records:
    """What a plan store read back before #3205 reads back after it (ADR-0329 §16:1).

    The upgrade from label 13 rewrites no row: every finding a record holds reads back
    as it was, with ``supply`` and ``written`` empty, since nothing was recorded of
    either before the fields existed. Saying so here, rather than leaning on the
    comparison letting the head read back more, holds the head to reading them back
    *empty* and not to whatever it might invent.
    """
    observations = records.get("observations")
    if not isinstance(observations, list):
        return records
    return {**records, "observations": [_with_empty_carry(one) for one in observations]}


def _with_empty_carry(record: Json) -> Json:
    """One observation record's read-back, each finding given the empty new fields."""
    if not isinstance(record, dict) or not isinstance(record.get("findings"), list):
        return record
    findings = cast("list[Json]", record["findings"])
    return {
        **record,
        "findings": [
            {**one, "supply": None, "written": []} if isinstance(one, dict) else one
            for one in findings
        ],
    }


def _plans_annotation_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0346 reads back after it (§4:5, §4:6).

    The upgrade from label 14 rewrites no row: every record reads back as it was, with
    no ``declines``, each finding with no ``annotations``, no ``further_candidates`` and
    nothing ``framed``,
    and each outcome with no
    ``unclear`` and nothing ``asked``, since nothing was recorded of any before the
    fields existed. Said here, as the carry from 13 says its own, so the head is held
    to reading them back empty.
    """
    observations = records.get("observations")
    if not isinstance(observations, list):
        return records
    return {**records, "observations": [_with_no_annotations(one) for one in observations]}


def _with_no_annotations(record: Json) -> Json:
    """One observation record's read-back, given ADR-0346's fields empty."""
    if not isinstance(record, dict):
        return record
    findings = record.get("findings")
    return {
        **record,
        "declines": [],
        "findings": [_finding_with_no_annotations(one) for one in findings]
        if isinstance(findings, list)
        else findings,
    }


def _finding_with_no_annotations(finding: Json) -> Json:
    """One finding's read-back, with no annotations and its outcome's new fields empty."""
    if not isinstance(finding, dict):
        return finding
    outcome = finding.get("outcome")
    if isinstance(outcome, dict):
        outcome = {**outcome, "unclear": [], "asked": []}
    return {
        **finding,
        "annotations": None,
        "further_candidates": [],
        "framed": [],
        "outcome": outcome,
    }


def _plans_tapper_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0377 §4:1 reads back after it (§4:3).

    The upgrade from label 20 rewrites every answered request's record and nothing else:
    its answer reads as the request's person's, at no recorded level. Said here rather
    than left to the comparison letting the head read back more, so the head is held to
    exactly those.
    """
    return {
        key: _with_tapper(value) if key.startswith("approval/") else value
        for key, value in records.items()
    }


def _with_tapper(request: Json) -> Json:
    """One approval request's read-back, given what the upgrade past 20 writes of it."""
    if not isinstance(request, dict):
        return request
    answer = request.get("answer")
    if not isinstance(answer, dict):
        return request
    return {**request, "answer": {**answer, "person": request.get("person"), "level": None}}


def _plans_setter_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0368 §6:3 reads back after it (§6:1, §6:4).

    The upgrade from label 19 rewrites every task's record and nothing else: a task the
    person set records the person it is for, at normal, and one the assistant set no
    person, at none; neither records a connection. Said here rather than left to the
    comparison letting the head read back more, so the head is held to exactly those.
    """
    return {
        key: _with_setter(value) if key.startswith("task/") else value
        for key, value in records.items()
    }


def _with_setter(task: Json) -> Json:
    """One scheduled task's read-back, given what the upgrade past 19 writes of it."""
    if not isinstance(task, dict):
        return task
    persons = task.get("author") == ScheduledTaskAuthor.PERSON.value
    return {
        **task,
        "author_person": task.get("person") if persons else None,
        "setting_level": (Sureness.NORMAL if persons else Sureness.NONE).value,
        "setting_connection": None,
    }


def _plans_home_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0383 §5:1 reads back after it (ADR-0386 §5).

    The upgrade from label 21 writes the owner's domain into every effect record and every
    observation record, and into nothing else: no task, request or stop record gains a
    home. Said here rather than left to the comparison letting the head read back more,
    so the head is held to the owner's domain on each and to no other home.
    """
    home = to_json(RecordHome.owners())
    carried = {
        key: {**value, "home": home}
        if key.startswith("effect/") and isinstance(value, dict)
        else value
        for key, value in records.items()
    }
    observations = carried.get("observations")
    if isinstance(observations, list):
        carried["observations"] = [
            {**one, "home": home} if isinstance(one, dict) else one for one in observations
        ]
    return carried


def _people_back(reach: Json) -> Json:
    """A reach the base read back as a word, as the head's people set reads it back."""
    if reach == "owner":
        return _HOME_PEOPLE
    if reach == "anyone":
        return to_json(PeopleSet.anyone())
    return reach


def _respelled_back(placement: Json) -> Json:
    """A score the base read back, its reach as the head's people set reads it back."""
    if not isinstance(placement, dict):
        return placement
    return {**placement, "reach": _people_back(placement.get("reach"))}


def _framed_back(framed: Json) -> Json:
    """A framed memory the base read back, its memory's score respelled."""
    if not isinstance(framed, dict):
        return framed
    memory = framed.get("memory")
    if not isinstance(memory, dict):
        return framed
    return {**framed, "memory": {**memory, "placement": _respelled_back(memory.get("placement"))}}


def _finding_back(finding: Json) -> Json:
    """A finding the base read back, its supply and each framed memory's score respelled."""
    if not isinstance(finding, dict):
        return finding
    carried: dict[str, Json] = dict(finding)
    if "supply" in finding:
        carried["supply"] = _respelled_back(finding.get("supply"))
    framed = finding.get("framed")
    if isinstance(framed, list):
        carried["framed"] = [_framed_back(one) for one in framed]
    return carried


def _plans_reach_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0393 §4:1 reads back after it.

    The store keeps each observation record's bytes as the base wrote them (the
    coordinator's ruling under the owner's delegation), and reads each score's reach, a
    finding's supply and a framed memory's placement, back as the people set its word
    names. Nothing else moves: an annotation's narrowing reads back its one word.
    """
    observations = records.get("observations")
    if not isinstance(observations, list):
        return records
    carried: list[Json] = []
    for one in observations:
        findings = one.get("findings") if isinstance(one, dict) else None
        if not isinstance(one, dict) or not isinstance(findings, list):
            carried.append(one)
            continue
        carried.append({**one, "findings": [_finding_back(each) for each in findings]})
    return {**records, "observations": carried}


def _plans_scored_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0393 §4:2 reads back after it (§4:6, §5:4).

    The upgrade from label 22 gives every effect, observation, task and request its home's
    people as its score, set by derivation with no instant, since none held a score of
    its own; and each task and request the person it is for as its mark. A task's and a
    request's home is its person; an effect's and an observation's its home, the shared
    things' people being the owner (ADR-0369 §7:1). Nothing else moves: an observation's
    findings already read back each reach as a people set.
    """
    carried: Records = {}
    for key, value in records.items():
        if isinstance(value, dict) and key.startswith(("task/", "approval/")):
            people = _people_of(value.get("person"))
            carried[key] = {**value, "placement": _untimed(people), "mark": people}
        elif isinstance(value, dict) and key.startswith("effect/"):
            carried[key] = {**value, "placement": _untimed(_home_people_of(value.get("home")))}
        else:
            carried[key] = value
    observations = carried.get("observations")
    if isinstance(observations, list):
        carried["observations"] = [
            {**one, "placement": _untimed(_home_people_of(one.get("home")))}
            if isinstance(one, dict)
            else one
            for one in observations
        ]
    return carried


def _plans_sure_carry(records: Records) -> Records:
    """What a plan store read back before ADR-0407 §11's step reads back after it.

    The upgrade from label 24 (ADR-0401 §3:1, under ADR-0407 §11:1) gives every task,
    request and observation record, and each framed memory, its home's people's say at
    normal: a task's or a request's home is its person, an observation record's and a framed
    memory's their own ``home``, and the shared things' people are the owner. A home naming
    anyone but the owner gives a say no write may carry (ADR-0407 §5:4), so its record reads
    back as it did. A task whose author's person is the owner, its person, carries the
    owner's voice in advance at normal. A request's answer, its tap, names its tapper at
    normal where it names a person, whatever level it records and where it records none,
    and a tap naming no one keeps anyone's voice (ADR-0409 §5:5); no mark and nothing else
    moves, and an effect record carries no voice. A record the base read back with no say
    (one before ADR-0395) is left so, as the head may read back more.
    """
    carried: Records = {}
    for key, value in records.items():
        if isinstance(value, dict) and key.startswith(("task/", "approval/")):
            carried[key] = _plans_voiced(value)
        else:
            carried[key] = value
    observations = carried.get("observations")
    if isinstance(observations, list):
        carried["observations"] = [
            _plans_voiced(one) if isinstance(one, dict) else one for one in observations
        ]
    return carried


def _plans_voiced(record: dict[str, Json]) -> Json:
    """``record`` with its voices, and each framed memory's, as §11:1 gives them."""
    held: dict[str, Json] = {**record}
    owners = _plans_owners(held)
    if "say" in held and owners:
        held["say"] = _PLANS_OWNERS_SAY
        held["level"] = _PLANS_NORMAL
    # A task's setting, whatever the base read back of its say: a base before ADR-0395
    # reads back none, and the head's step still writes the owner's setting at normal.
    if owners and "setting_level" in held and held.get("author_person") == OWNER_PERSON_ID:
        held["setting_level"] = _PLANS_NORMAL
    # ADR-0409 §5:5: a request's answer, its tap, names its tapper at normal where it
    # names a person, whatever level it records and where it records none.
    answer = held.get("answer")
    if isinstance(answer, dict) and answer.get("person") is not None:
        held["answer"] = {**answer, "level": _PLANS_NORMAL}
    findings = held.get("findings")
    if isinstance(findings, list):
        held["findings"] = [_plans_voiced_framed(one) for one in findings]
    return held


def _plans_voiced_framed(finding: Json) -> Json:
    """A finding with each framed memory's voices as §11:1 gives them, where it carries one."""
    if not isinstance(finding, dict) or not isinstance(finding.get("framed"), list):
        return finding
    framed: list[Json] = []
    for one in cast("list[Json]", finding["framed"]):
        memory = one.get("memory") if isinstance(one, dict) else None
        if (
            isinstance(one, dict)
            and isinstance(memory, dict)
            and "say" in memory
            and _plans_owners(memory)
        ):
            voiced = {"say": _PLANS_OWNERS_SAY, "level": _PLANS_NORMAL}
            one = {**one, "memory": {**memory, **voiced}}  # noqa: PLW2901 — the carried one
        framed.append(one)
    return {**finding, "framed": framed}


def _plans_owners(record: dict[str, Json]) -> bool:
    """Whether a read-back record's home is the owner's: its person, or its ``home``."""
    home = record.get("home")
    if isinstance(home, dict):
        return home.get("kind") == "shared" or home.get("id") == OWNER_PERSON_ID
    return record.get("person") == OWNER_PERSON_ID


#: ADR-0407 §11:1's voices, as they read back: the owner's say, at normal.
_PLANS_OWNERS_SAY: Final = to_json(Say(people=(OWNER_PERSON_ID,)))
_PLANS_NORMAL: Final = "normal"


def _people_of(person: Json) -> Json:
    """The people set naming a task's or a request's person, as the head reads it back."""
    return to_json(PeopleSet.named(people=(person,))) if isinstance(person, str) else None


def _home_people_of(home: Json) -> Json:
    """A home's people, as the head reads them back: the shared things' are the owner's."""
    if isinstance(home, dict) and home.get("kind") == "shared":
        return _HOME_PEOPLE
    return _people_of(home.get("id") if isinstance(home, dict) else None)


def _untimed(people: Json) -> Json:
    """A score of ``people`` the upgrade wrote: set by derivation, with no instant."""
    return {"reach": people, "set_by": "derived", "set_at": None}


# --- conversations.db -----------------------------------------------------------------


def _conversations(directory: Path) -> SqliteConversationStore:
    settings = check_settings(directory)
    return SqliteConversationStore(
        path=directory / "conversations.db",
        retention=settings.episode_retention,
        tombstone_grace=settings.conversation_tombstone_grace,
    )


async def _write_conversations(directory: Path, moment: Moment) -> None:
    store = _conversations(directory)
    phone = ChatDevice(device_id="phone", access=DeviceAccess.READ_WRITE)
    try:
        await store.set_my_devices((phone,))
        # ADR-0417 §6's row: each message carries its score, and a conversation the home
        # and placement its minting score derives (§9:7), so a later build reads them back.
        placement = _scored(moment)
        score = converted_score(OWNERS_SAY, Sureness.NORMAL, placement)
        conversation = await store.start(score=score)
        await store.set_conversation_devices(
            conversation.id, (phone, ChatDevice(device_id="laptop", access=DeviceAccess.READ))
        )
        await store.record_turn(
            conversation.id, episode_id="mem-episode-activation", occurred_at=moment.ago(minutes=20)
        )
        await store.append_message(
            conversation.id,
            NewMessage(
                author=MessageAuthor.USER,
                score=score,
                text="When is the dentist?",
                device_id="phone",
                message_id="phone-msg-1",
            ),
        )
        await store.append_message(
            conversation.id,
            NewMessage(
                author=MessageAuthor.ASSISTANT,
                score=score,
                text="Thursday at nine.",
                replies_to=1,
                options=("Thanks", "Move it"),
            ),
        )
        await store.append_message(
            conversation.id,
            NewMessage(
                author=MessageAuthor.USER,
                score=score,
                text="Thanks",
                device_id="phone",
                message_id="phone-msg-2",
                replies_to=2,
            ),
        )
        await store.take_in(conversation.id, positions=(1,), activation_id="act-upgrade-1")
        # ADR-0458 §7:7: a message's vouch, kept beside the transcript, and a widening of
        # the message replying to it, so a later build reads both back.
        await store.vouch_message(conversation.id, 1, score=vouched(score, OWNER_PERSON_ID))
        await store.add_viewers(
            conversation.id,
            3,
            speakers=frozenset({OWNER_PERSON_ID}),
            viewers=Viewers.anyone(),
            by=OWNER_PERSON_ID,
        )
        removed = await store.start(score=score)
        await store.set_conversation_devices(removed.id, (phone,))
        await store.append_message(
            removed.id,
            NewMessage(
                author=MessageAuthor.USER,
                score=score,
                text="Never mind.",
                device_id="phone",
                message_id="phone-msg-3",
            ),
        )
        await store.stamp_deleted(removed.id)
    finally:
        store.close()


async def _read_conversations(directory: Path) -> Records:
    store = _conversations(directory)
    try:
        exported = await store.export()
        records = _keyed("conversation", exported.conversations, _field("id"))
        for message in exported.messages:
            records[f"message/{message.conversation_id}/{message.position}"] = to_json(message)
        for vouch in exported.vouches:
            records[f"vouch/{vouch.conversation_id}/{vouch.position}"] = to_json(vouch)
        for conversation in exported.conversations:
            records[f"devices/{conversation.id}"] = to_json(
                await store.conversation_devices(conversation.id)
            )
            records[f"untaken/{conversation.id}"] = to_json(
                await store.untaken_messages(conversation.id)
            )
        records["my_devices"] = to_json(await store.my_devices())
        # A conversation stamped deleted is absent from the export and held until its
        # grace runs out; that it is still held is what this reads.
        records["stamped"] = to_json(await store.stamped_conversation_ids())
        records["changes"] = to_json(await store.changes(after=0, limit=_PAGE))
        records["changes/phone"] = to_json(
            await store.device_changes("phone", after=0, limit=_PAGE)
        )
        return records
    finally:
        store.close()


def _conversations_dropped_carry(records: Records) -> Records:
    """ADR-0417 §8:3: what the head's upgrade of a shape-1 conversation store reads back.

    Under the owner's ruling recorded on issue #3998 (§8:6), and with no earlier step run
    (ADR-0428 §4:1), every table is dropped and the store left as first created: no
    conversation, no message, no device of "my devices", and the change stream empty at
    its start.
    """
    del records
    empty_page: Json = {"changes": [], "next_after": 0}
    return {"my_devices": [], "stamped": [], "changes": empty_page, "changes/phone": empty_page}


# --- grants.db ------------------------------------------------------------------------


def _grants(directory: Path) -> SqliteSourceGrantStore:
    return SqliteSourceGrantStore(path=directory / "grants.db")


async def _write_grants(directory: Path, moment: Moment) -> None:
    store = _grants(directory)
    try:
        await store.record(
            SourceGrant(
                id="grant-upgrade-1",
                source="calendar",
                scope=(GrantScope.INGEST, GrantScope.NOTIFY),
                decided_at=moment.ago(days=1),
            )
        )
        await store.record(
            SourceGrant(
                id="grant-upgrade-2",
                source="calendar",
                scope=(GrantScope.INGEST, GrantScope.NOTIFY),
                decided_at=moment.ago(hours=3),
                revokes="grant-upgrade-1",
            )
        )
    finally:
        store.close()


async def _read_grants(directory: Path) -> Records:
    store = _grants(directory)
    try:
        return _keyed("grant", await store.export(), _field("id"))
    finally:
        store.close()


# --- reads.db -------------------------------------------------------------------------


def _reads(directory: Path) -> SqliteSourceReadTrail:
    return SqliteSourceReadTrail(
        path=directory / "reads.db",
        max_rows=check_settings(directory).source_read_trail_max_rows,
    )


async def _write_reads(directory: Path, moment: Moment) -> None:
    store = _reads(directory)
    try:
        await store.record(
            SourceReadRecord(
                id="read-upgrade-1",
                source="calendar",
                use=GrantScope.NOTIFY,
                checked_at=moment.ago(minutes=40),
                outcome=ReadOutcome.COMPLETED,
                grant="grant-upgrade-1",
                produced=3,
            )
        )
        await store.record(
            SourceReadRecord(
                id="read-upgrade-2",
                source="calendar",
                use=GrantScope.INGEST,
                checked_at=moment.ago(minutes=10),
                outcome=ReadOutcome.REFUSED,
                grant=None,
                produced=0,
            )
        )
    finally:
        store.close()


async def _read_reads(directory: Path) -> Records:
    store = _reads(directory)
    try:
        return _keyed("read", await store.export(), _field("id"))
    finally:
        store.close()


# --- notifications.db and outbox.db ---------------------------------------------------


def _notifications(directory: Path, traces: TraceSink) -> SqliteNotificationStore:
    settings = check_settings(directory)
    return SqliteNotificationStore(
        path=directory / "notifications.db",
        traces_sink=traces,
        retention=settings.notification_retention,
        cap=settings.notification_queue_limit,
    )


def _candidate(key: str, moment: Moment) -> NotificationCandidate:
    return NotificationCandidate(
        candidate_key=key,
        producer="upcoming",
        notification_class="calendar",
        summary="The dentist is on Thursday at nine.",
        noticed_at=moment.ago(minutes=3),
        confidence=0.8,
        sensitivity=DataTier.PERSONAL,
        # ADR-0417 §6: a candidate carries its score, what its producer read, so a later
        # build reads it back; a calendar entry's, a stranger's at none (ADR-0395 §3's
        # producer row, by §9's conversion placed for the owner).
        score=converted_score(Say.a_stranger(), Sureness.NONE, _scored(moment)),
    )


async def _write_notifications(directory: Path, moment: Moment) -> None:
    traces = _traces(directory)
    store = _notifications(directory, traces)
    try:
        policy = DefaultNotificationPolicy(timezone=check_settings(directory).timezone)
        # ADR-0417 §6: the record carries its candidate's score with the rule's, the hub's
        # stamp for the owner's domain's people, so a later build reads it back.
        await store.admit(
            _candidate("upgrade-held", moment), score=rule_score(_scored(moment)), policy=policy
        )
    finally:
        store.close()
        traces.close()


async def _read_notifications(directory: Path) -> Records:
    traces = _traces(directory)
    store = _notifications(directory, traces)
    try:
        records = _keyed("held", await store.export(), _field("id"))
        records["preferences"] = to_json(await store.preferences())
        return records
    finally:
        store.close()
        traces.close()


def _outbox(directory: Path, records: SqliteNotificationStore) -> SqliteNotificationOutbox:
    settings = check_settings(directory)
    return SqliteNotificationOutbox(
        path=directory / "outbox.db",
        records=records,
        lease=settings.hub_notification_lease,
        max_entries=settings.hub_notification_outbox_entries,
        max_bytes=settings.hub_notification_outbox_bytes,
        candidate_ceiling=settings.hub_max_frame_bytes // 2,
    )


async def _write_outbox(directory: Path, moment: Moment) -> None:
    traces = _traces(directory)
    records = _notifications(directory, traces)
    store = _outbox(directory, records)
    try:
        await store.offer(_candidate("upgrade-queued", moment))
    finally:
        store.close()
        records.close()
        traces.close()


async def _read_outbox(directory: Path) -> Records:
    """The queued entries, by claiming each — a read that leases, on a throwaway copy.

    The outbox has no listing read: an entry is seen only by claiming it. The check
    reads every store from a copy of the directory it checks (``upgrade_check.py``),
    so the lease this takes is never in the directory under test.
    """
    traces = _traces(directory)
    records = _notifications(directory, traces)
    store = _outbox(directory, records)
    try:
        await store.recover_leases()
        claimed: Records = {}
        while (delivery := await store.claim()) is not None:
            value = to_json(delivery)
            assert isinstance(value, dict)  # noqa: S101  # a model dumps to an object
            value.pop("delivery_id", None)  # minted fresh by each claim
            claimed[f"entry/{delivery.notification.candidate_key}"] = value
        return claimed
    finally:
        store.close()
        records.close()
        traces.close()


#: The notification store's settings as a store first created reads them back.
_DEFAULT_NOTIFICATION_PREFERENCES_READ: Final = to_json(NotificationPreferences())


def _notifications_dropped_carry(records: Records) -> Records:
    """ADR-0417 §8:3: what the head's upgrade of a shape-1 notification store reads back.

    Under the owner's ruling recorded on issue #3998 (§8:6), every table is dropped and the
    store left as first created: no held record, and the settings' shipped defaults.
    """
    carried = {key: value for key, value in records.items() if not key.startswith("held/")}
    if "preferences" in carried:
        carried["preferences"] = _DEFAULT_NOTIFICATION_PREFERENCES_READ
    return carried


def _outbox_dropped_carry(records: Records) -> Records:
    """ADR-0417 §8:3: what the head's upgrade of a shape-1 outbox reads back: no entry.

    Under the owner's ruling recorded on issue #3998 (§8:6), the queue and its counters are
    dropped and the outbox left as first created.
    """
    return {key: value for key, value in records.items() if not key.startswith("entry/")}


# --- connections.db -------------------------------------------------------------------


def _connections(directory: Path) -> SqliteConnectionStore:
    return SqliteConnectionStore(path=directory / "connections.db")


def _slot(key: str) -> SecretName:
    return SecretName(scope=SecretScope.INTEGRATION, key=key)


async def _write_connections(directory: Path, moment: Moment) -> None:
    del moment  # the store stamps nothing
    store = _connections(directory)
    try:
        for reference in (TELEGRAM_CONNECTION, "conn-mail-upgrade"):
            await store.append(
                ConnectionEntry(
                    reference=reference,
                    revision=1,
                    identity="owner@example.com",
                    state=ProvisioningState.PENDING,
                    slot=_slot(f"{reference}-1"),
                ),
                expected_latest=None,
            )
            latest = await store.latest(reference)
            assert latest is not None  # noqa: S101  # just appended
            await store.append(
                ConnectionEntry(
                    reference=reference,
                    revision=2,
                    identity="owner@example.com",
                    state=ProvisioningState.ACTIVE,
                    slot=_slot(f"{reference}-2"),
                ),
                expected_latest=latest.sequence,
            )
        removed = await store.latest("conn-mail-upgrade")
        assert removed is not None  # noqa: S101
        await store.append(
            ConnectionEntry(
                reference="conn-mail-upgrade", revision=3, identity=None, state=None, slot=None
            ),
            expected_latest=removed.sequence,
        )
    finally:
        store.close()


async def _read_connections(directory: Path) -> Records:
    store = _connections(directory)
    try:
        acts = await store.recent(limit=_PAGE)
        records: Records = {
            "live": to_json(await store.live()),
            "slots": to_json(await store.slots()),
        }
        for act in acts:
            records[f"act/{act.reference}/{act.revision}"] = to_json(act)
        for reference in sorted({act.reference for act in acts}):
            records[f"entries/{reference}"] = to_json(await store.entries_for(reference))
        return records
    finally:
        store.close()


# --- telegram-<…>.db ------------------------------------------------------------------


def _telegram(directory: Path) -> SqliteTelegramIntakeRecord:
    return SqliteTelegramIntakeRecord(
        path=telegram_intake_path(
            directory, reference=TELEGRAM_CONNECTION, chat_id=TELEGRAM_CHAT_ID
        )
    )


async def _write_telegram(directory: Path, moment: Moment) -> None:
    del moment  # the record stamps nothing
    store = _telegram(directory)
    try:
        poll = await store.claim_poll()
        await store.finish(poll.attempt, TelegramOutcome())
        # ADR-0393 §5:1: each update's label, fixed at its first intake, one still held
        # by an update its activation has not yet taken in.
        await store.fix_labels((101, 102, 104), Viewers.named((OWNER_PERSON_ID,)))
        await store.take_in((101, 102), activation_id="act-upgrade-1")
        await store.confirm_through(101)
        typing = await store.claim_typing("act-upgrade-1")
        await store.finish(typing, TelegramOutcome())
        reply = await store.claim_reply(101)
        if reply is not None:
            await store.finish(reply, TelegramOutcome())
    finally:
        store.close()


def _telegram_labels_carry(records: Records) -> Records:
    """ADR-0393 §5:1: what the head's upgrade of a shape-1 intake record reads back.

    The base held no update's label, so the head's upgrade holds none: the export gains
    its labels, empty, and every other record reads back as the base read it.
    """
    carried = dict(records)
    carried.setdefault("export/labels", [])
    return carried


def _telegram_viewers_carry(records: Records) -> Records:
    """ADR-0417 §8:4: what the head's upgrade of a shape-2 intake record reads back.

    Every label is carried as viewers, anyone as anyone and named people as named
    persons; every other record reads back as the base read it.
    """
    carried = dict(records)
    labels = carried.get("export/labels")
    if isinstance(labels, list):
        carried["export/labels"] = [_viewers_of_label(one) for one in labels]
    return carried


def _viewers_of_label(entry: Json) -> Json:
    """One read-back label entry with its people set carried as viewers (§8:4)."""
    if not isinstance(entry, dict):
        return entry
    label = entry.get("label")
    if not isinstance(label, dict):
        return entry
    people = label.get("people")
    viewers: Json
    if label.get("kind") == "anyone":
        viewers = {"kind": "anyone", "names": []}
    elif isinstance(people, list):
        names: list[Json] = [str(one) for one in sorted(str(one) for one in people)]
        viewers = {"kind": "named", "names": names}
    else:
        return entry
    return {"update_id": entry.get("update_id"), "viewers": viewers}


async def _read_telegram(directory: Path) -> Records:
    store = _telegram(directory)
    try:
        exported = to_json(await store.export())
        assert isinstance(exported, dict)  # noqa: S101  # a model dumps to an object
        return {f"export/{name}": value for name, value in exported.items()}
    finally:
        store.close()


# --- bookings.db ----------------------------------------------------------------------


def _bookings(directory: Path) -> SqliteBookingStore:
    return SqliteBookingStore(path=directory / "bookings.db", retained=BOOKING_RETAINED)


async def _write_bookings(directory: Path, moment: Moment) -> None:
    store = _bookings(directory)
    try:
        for days in (3, 4):
            await store.commit(
                {
                    ORIGIN_ARGUMENT: BOOKING_ENDPOINT,
                    DATE_ARGUMENT: (moment.now + timedelta(days=days)).date().isoformat(),
                    CHARGED_AMOUNT_KEY: "120.00",
                    CHARGED_CURRENCY_KEY: "EUR",
                }
            )
    finally:
        store.close()


async def _read_bookings(directory: Path) -> Records:
    store = _bookings(directory)
    try:
        records: Records = {"count": await store.commit_count()}
        for record in await store.records():
            records[f"record/{record[DATE_ARGUMENT]}"] = to_json(record)
        return records
    finally:
        store.close()


# --- person_model.db ------------------------------------------------------------------


def _person_model(directory: Path) -> SqlitePersonModelStore:
    return SqlitePersonModelStore(
        path=directory / PERSON_MODEL_FILENAME, field_chars=PROFILE_FIELD_CHARS
    )


async def _write_person_model(directory: Path, moment: Moment) -> None:
    # The store stamps its own instants; every record carries the owner's score (ADR-0417
    # §6), what §9's conversion makes of the owner's say at a work's placement.
    score = converted_score(OWNERS_SAY, LOWERS_NOTHING, _scored(moment))
    panel = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
    by_a_yes = PersonModelAct(
        how=PersonActHow.APPROVAL,
        by=OWNER_PERSON_ID,
        approval=QuestionPart(round="round-upgrade-1", part=1),
        episode_id="act-upgrade-1",
    )
    field = ProposedSuggestion(
        kind=SuggestionKind.FIELD,
        field=ProfileField.ADDRESS,
        value="Robin",
        episode_id="act-upgrade-1",
        part=InputPart(episode="act-upgrade-1"),
        origin=SupportOrigin.USER_MESSAGE,
    )
    store = _person_model(directory)
    try:
        owner = OWNER_PERSON_ID
        await store.set_field(owner, ProfileField.NAME, "Robin Vale", act=panel, score=score)
        await store.set_field(
            owner, ProfileField.TIME_ZONE, "Europe/Lisbon", act=by_a_yes, score=score
        )
        await store.set_field(owner, ProfileField.LANGUAGE, "Português", act=panel, score=score)
        removed = await store.add_pin(owner, "mem-upgrade-1", act=panel, score=score)
        if removed.record_id is not None:
            await store.remove_pin(owner, removed.record_id, score=score)
        await store.add_pin(owner, "mem-upgrade-2", act=by_a_yes, score=score)
        await store.add_style_mark(owner, "mem-upgrade-3", score=score)
        unmarked = await store.add_style_mark(owner, "mem-upgrade-4", score=score)
        if unmarked.record_id is not None:
            await store.remove_style_mark(owner, unmarked.record_id, score=score)
        await store.record_suggestion(owner, field, score=score)
        dismissed = await store.record_suggestion(
            owner,
            ProposedSuggestion(
                kind=SuggestionKind.PIN, memory_id="mem-upgrade-3", episode_id="act-upgrade-1"
            ),
            score=score,
        )
        if dismissed.record_id is not None:
            await store.dismiss_suggestion(owner, dismissed.record_id, score=score)
        accepted = await store.record_suggestion(
            owner,
            ProposedSuggestion(
                kind=SuggestionKind.PIN, memory_id="mem-upgrade-5", episode_id="act-upgrade-1"
            ),
            score=score,
        )
        if accepted.record_id is not None:
            await store.accept_suggestion(owner, accepted.record_id, by=owner, score=score)
    finally:
        store.close()


async def _read_person_model(directory: Path) -> Records:
    store = _person_model(directory)
    try:
        exported = to_json(await store.export())
        assert isinstance(exported, dict)  # noqa: S101  # a model dumps to an object
        return {f"export/{name}": value for name, value in exported.items()}
    finally:
        store.close()


#: What a profile read back holds beside its fields.
_PROFILE_NOT_FIELDS: Final = frozenset({"say", "level", "placement"})


def _person_model_voices_carry(records: Records) -> Records:
    """ADR-0409 §5: what the head's step reads back from a person model below label 4.

    Every change and suggestion is its home's people's at normal, its person's
    (ADR-0407 §11:1), and the profile takes its fields' (ADR-0400 §2:2): its home's
    people's at normal where a field holds a value (ADR-0409 §5's table). This module's
    writer writes only the owner's, every change and suggestion with the owner's say, and
    a profile with fields holding values, so each becomes the owner's at normal; nothing
    but a level moves. No text here arrived from anyone, so §5:2 has nothing to give.

    A record of another person's, one at none, and a profile with no field holding a
    value, which the step gives no one's say, are refused rather than restated, and the
    writer writes none. A record with no voices, one before ADR-0395, is left as the base
    read it.

    Raises:
        ValueError: On a record that holds any of those, or a say other than the owner's.
    """
    carried = dict(records)
    for key in ("export/changes", "export/suggestions"):
        held = records.get(key)
        if held is None:
            continue
        if not isinstance(held, list):
            raise _not_restated(key, "it is not a list")
        carried[key] = [
            _person_model_record_voiced(f"{key}[{index}]", one) for index, one in enumerate(held)
        ]
    profiles = records.get("export/profiles")
    if profiles is not None:
        if not isinstance(profiles, list):
            raise _not_restated("export/profiles", "it is not a list")
        carried["export/profiles"] = [
            _person_model_profile_voiced(f"export/profiles[{index}]", one)
            for index, one in enumerate(profiles)
        ]
    return carried


def _owners_at_normal(text: Json, where: str) -> Json:
    """``text``, the owner's, at normal, as ADR-0409 §5:1 gives a text naming a person.

    A text the base read back with neither a say nor a level (one before ADR-0395) is
    left so, as the head may read back more.

    Raises:
        ValueError: If it is not an object, holds a say other than the owner's, holds a
            level of none or no level, or holds one of the two fields without the other.
    """
    if not isinstance(text, dict):
        raise _not_restated(where, "it is not a record")
    if "say" not in text and "level" not in text:
        return text
    if text.get("say") != _OWNERS_SAY_READ:
        raise _not_restated(where, f"it holds the say {json.dumps(text.get('say'))}")
    level = text.get("level")
    if not isinstance(level, str) or level not in _GIVEN_NORMAL:
        raise _not_restated(where, f"it holds the level {json.dumps(level)}")
    return {**text, "level": "normal"}


def _voiceless(text: Json) -> bool:
    """Whether ``text`` is a record holding neither a say nor a level (before ADR-0395)."""
    return isinstance(text, dict) and "say" not in text and "level" not in text


def _person_model_record_voiced(where: str, record: Json) -> Json:
    """A change or a suggestion, the owner's at normal."""
    if _voiceless(record):
        return record
    if not isinstance(record, dict) or record.get("person_id") != OWNER_PERSON_ID:
        raise _not_restated(where, "it is not the owner's")
    return _owners_at_normal(record, where)


def _person_model_profile_voiced(where: str, entry: Json) -> Json:
    """A ``[person, profile]`` pair, the profile the owner's at normal."""
    if not isinstance(entry, list) or len(entry) != 2 or not isinstance(entry[1], dict):  # noqa: PLR2004  # a pair
        raise _not_restated(where, "it is not a person's profile")
    profile = entry[1]
    if _voiceless(profile):
        return entry
    if entry[0] != OWNER_PERSON_ID:
        raise _not_restated(where, "it is not the owner's profile")
    if all(value is None for name, value in profile.items() if name not in _PROFILE_NOT_FIELDS):
        raise _not_restated(where, "no field of it holds a value")
    return [entry[0], _owners_at_normal(profile, where)]


#: The records ADR-0417's format step drops from a person model (§8:3).
_PERSON_MODEL_DROPPED: Final = (
    "export/changes",
    "export/pins",
    "export/style_marks",
    "export/suggestions",
)

#: A profile that sets no field and carries the hub's stamp alone, as the head reads it back.
_UNSET_PROFILE_READ: Final = to_json(Profile.unset())


def _person_model_dropped_carry(records: Records) -> Records:
    """ADR-0417 §8:3: what the head's upgrade of a shape-1 person model reads back.

    Under the owner's ruling recorded on issue #3998 (§8:6), every record is dropped and
    the store left as first created: the owner kept, as created, with a profile that sets
    no field and carries the hub's stamp alone, and no change, pin, style mark or
    suggestion. The writer writes only the owner's records.

    Raises:
        ValueError: On a person other than the owner, which the step does not keep.
    """
    carried = dict(records)
    for key in _PERSON_MODEL_DROPPED:
        if key in carried:
            carried[key] = []
    persons = records.get("export/persons")
    if persons is not None and (
        not isinstance(persons, list)
        or any(not isinstance(one, dict) or one.get("id") != OWNER_PERSON_ID for one in persons)
    ):
        msg = "export/persons: the format step keeps the owner alone (ADR-0417 §8:3)"
        raise ValueError(msg)
    if "export/profiles" in carried:
        carried["export/profiles"] = [[OWNER_PERSON_ID, _UNSET_PROFILE_READ] for _ in persons or ()]
    return carried


# --- identities.db --------------------------------------------------------------------


def _identities(directory: Path) -> SqliteIdentityStore:
    # Opened with no configuration, so nothing is followed: the composition that opened
    # the directory first has already linked the accounts the check's settings name.
    return SqliteIdentityStore(path=directory / IDENTITIES_FILENAME)


async def _write_identities(directory: Path, moment: Moment) -> None:
    del moment  # the store stamps its own instants
    store = _identities(directory)
    by_the_owner = LinkAct(how=LinkActHow.DEVICE, by=OWNER_PERSON_ID)
    try:
        made = await store.link(
            OWNER_PERSON_ID,
            Account(kind="conversation", identifier="laptop.tailnet.example"),
            act=by_the_owner,
        )
        if made.record_id is not None:
            withdrawn = await store.lower(made.record_id, UNKNOWN, by=OWNER_PERSON_ID)
            if withdrawn.record_id is not None:
                await store.withdraw_lowering(withdrawn.record_id, by=OWNER_PERSON_ID)
            await store.lower(made.record_id, Sureness.WEAK, by=OWNER_PERSON_ID)
        revoked = await store.link(
            OWNER_PERSON_ID,
            Account(kind="conversation", identifier="phone.tailnet.example"),
            act=by_the_owner,
        )
        if revoked.record_id is not None:
            await store.end_link(revoked.record_id)
        # An entity, its account, a member of the common providers, and the owner's trust
        # mark on it, withdrawn and made again (ADR-0417 §5).
        entity = await store.create_entity(by=OWNER_PERSON_ID)
        if entity.record_id is not None:
            await store.link(
                entity.record_id,
                Account(kind="telegram", identifier="777000"),
                act=by_the_owner,
            )
            await store.set_group_members(
                COMMON_PROVIDERS_GROUP_ID, (entity.record_id,), by=OWNER_PERSON_ID
            )
            await store.mark_trusted(entity.record_id, by=OWNER_PERSON_ID)
            await store.withdraw_trust(entity.record_id, by=OWNER_PERSON_ID)
            await store.mark_trusted(entity.record_id, by=OWNER_PERSON_ID)
            # A connection's account tied to the entity by the owner's command, which no
            # following of the configuration or of a device's admission ends (ADR-0420
            # §8:8): a link a build before the identity store's version 3 cannot read.
            await store.link(
                entity.record_id,
                Account(kind="connection", identifier="account:search-upgrade"),
                act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
            )
    finally:
        store.close()


async def _read_identities(directory: Path) -> Records:
    store = _identities(directory)
    try:
        exported = await store.export()
        records: Records = {
            f"identity/{identity.id}": to_json(identity) for identity in exported.identities
        }
        records.update({f"group/{group.id}": to_json(group) for group in exported.groups})
        records.update(
            {
                f"trust_mark/{index}": to_json(mark)
                for index, mark in enumerate(exported.trust_marks)
            }
        )
        return records
    finally:
        store.close()


def _identities_entities_carry(records: Records) -> Records:
    """ADR-0417 §5, §8:5: what the head's step reads back from a shape-1 identity store.

    Every identity, link and lowering is carried whole, a lowering to none as one to
    Unknown, and the file gains the hub's entity and the common providers' group, with no
    member, each at the owner's identity's instant, which a store first created holds
    (§5:2, §5:4). An identity gains its kind and a maker of none, which the head may read
    back as fields added. A shape-1 store held no group and no trust mark.

    Raises:
        ValueError: If the base read back no owner's identity, or a lowering to a level
            the step does not carry.
    """
    owner = records.get(f"identity/{OWNER_PERSON_ID}")
    if not isinstance(owner, dict):
        msg = "identities: the base read back no owner's identity, which every file holds"
        raise ValueError(msg)
    created = owner["created_at"]
    carried: Records = {key: _lowerings_carried(value) for key, value in records.items()}
    carried[f"identity/{HUB_ENTITY_ID}"] = {
        "id": HUB_ENTITY_ID,
        "kind": "entity",
        "created_at": created,
        "created_by": None,
        "links": [],
    }
    carried[f"identity/{COMMON_PROVIDERS_GROUP_ID}"] = {
        "id": COMMON_PROVIDERS_GROUP_ID,
        "kind": "group",
        "created_at": created,
        "created_by": None,
        "links": [],
    }
    carried[f"group/{COMMON_PROVIDERS_GROUP_ID}"] = {
        "id": COMMON_PROVIDERS_GROUP_ID,
        "members": [],
        "changes": [],
    }
    return carried


def _lowerings_carried(identity: Json) -> Json:
    """``identity`` with each lowering to none carried as one to Unknown (ADR-0417 §8:5).

    Raises:
        ValueError: If a lowering holds a level the step does not carry.
    """
    if not isinstance(identity, dict) or not isinstance(identity.get("links"), list):
        return identity
    links: list[Json] = []
    for link in cast("list[Json]", identity["links"]):
        if not isinstance(link, dict) or not isinstance(link.get("lowerings"), list):
            links.append(link)
            continue
        lowerings: list[Json] = []
        for lowering in cast("list[Json]", link["lowerings"]):
            if isinstance(lowering, dict):
                level = lowering.get("level")
                if level not in {"none", "weak"}:
                    msg = f"identities: a lowering to {json.dumps(level)}, which no release wrote"
                    raise ValueError(msg)
                lowering = {**lowering, "level": "unknown" if level == "none" else level}  # noqa: PLW2901 — the carried copy
            lowerings.append(lowering)
        links.append({**link, "lowerings": lowerings})
    return {**identity, "links": links}


# --- permission_lines.db -------------------------------------------------------------
#
# The table store's file, the line store's before it (ADR-0418 §3:12). Shape 3 is the table
# store's read-back with each kind's stated audience and its history (ADR-0420 §3:10,
# ADR-0444 §3:2); shape 2 was the table store's before the audience, whose step writes no one
# on every held kind (ADR-0444 §12:2); shape 1 was the line store's, which its step drops
# (§3:13).

#: The identifiers the writer mints, in order, so every row reads back under a known key.
_ROW_IDS: Final = tuple(f"row:upgrade-{number}" for number in range(1, 9))

#: The kinds the writer holds: a kind with ordinary rows, one with Unknown's row, and one
#: written with none.
_EMAIL_KIND: Final = CallKind(capability="send_email", name=SOLE_KIND)
_REPLY_KIND: Final = CallKind(capability="send_text", name="reply")
_SPAWN_KIND: Final = CallKind(capability="spawn_task", name="with_rule")


def _permission_tables(
    directory: Path, *, minted: Sequence[str] = ()
) -> SqlitePermissionTableStore:
    ids = iter(minted)
    return SqlitePermissionTableStore(
        path=directory / PERMISSION_LINES_FILENAME, new_id=lambda: next(ids)
    )


async def _write_permission_tables(directory: Path, moment: Moment) -> None:
    del moment  # the store stamps its own instants
    store = _permission_tables(directory, minted=_ROW_IDS)
    try:
        # Three kinds' starting tables; then the owner's own row, raised, beside another
        # speaker's, removed; and the default rows changed, so a removed default row is
        # kept too.
        await store.write_starting_tables(
            [
                StartingTable(
                    kind=_EMAIL_KIND,
                    default_threshold=Sureness.CONFIRMED,
                    unknown_may=False,
                    audience=Viewers.no_one(),
                ),
                StartingTable(
                    kind=_REPLY_KIND,
                    default_threshold=Sureness.WEAK,
                    unknown_may=True,
                    audience=Viewers.no_one(),
                ),
                StartingTable(
                    kind=_SPAWN_KIND,
                    default_threshold=None,
                    unknown_may=False,
                    audience=Viewers.no_one(),
                ),
            ]
        )
        await store.add_row(_EMAIL_KIND, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
        await store.set_threshold(_EMAIL_KIND, OWNER_PERSON_ID, Sureness.NORMAL, by=OWNER_PERSON_ID)
        await store.add_row(_REPLY_KIND, "entity:upgrade-weather", by=OWNER_PERSON_ID)
        await store.remove_row(_REPLY_KIND, "entity:upgrade-weather", by=OWNER_PERSON_ID)
        await store.set_default_rows(
            _SPAWN_KIND, Sureness.NORMAL, unknown_may=False, by=OWNER_PERSON_ID
        )
        # One kind's stated audience set from no one to a group and a person, kept as named.
        await store.set_audience(
            _REPLY_KIND,
            Viewers.named([COMMON_PROVIDERS_GROUP_ID, OWNER_PERSON_ID]),
            by=OWNER_PERSON_ID,
        )
    finally:
        store.close()


async def _read_permission_tables(directory: Path) -> Records:
    store = _permission_tables(directory)
    try:
        tables = await store.tables()
        records: Records = {"tables": [to_json(one.kind) for one in tables]}
        for table in tables:
            for row in await store.history(table.kind):
                records[f"row/{row.id}"] = to_json(row)
            history = await store.audience_history(table.kind)
            records[f"audience/{table.kind.capability}/{table.kind.name}"] = {
                "audience": to_json(table.audience),
                "history": [to_json(one) for one in history],
            }
        return records
    finally:
        store.close()


def _permission_lines_dropped_carry(records: Records) -> Records:
    """ADR-0418 §3:13, on the owner's ruling recorded on issue #4008: the lines dropped.

    The table store's step drops every line a file the line store wrote holds, standing or
    removed, and holds no kind: the starting tables are written as the hub starts, which
    the check's composing does not. So what the head reads back is no line and no table.

    Raises:
        ValueError: If the base read back anything but lines and the standing list.
    """
    for key in records:
        if key != "standing" and not key.startswith("line/"):
            msg = f"permission_lines: the drop restates lines alone, not {key!r}"
            raise ValueError(msg)
    return {"tables": []}


def _permission_audiences_carry(records: Records) -> Records:
    """ADR-0444 §12:1, §12:2 (ADR-0420 §3:2, §12:3): no one on every held kind.

    The table store's step from its label 2 keeps every kind and row as it was and writes
    each held kind's stated audience as no one, made by the hub at the step's reading of the
    clock, which this carry leaves to the comparison: the head reads it back beside what is
    said here.

    Raises:
        ValueError: If the base read back anything but the tables and their rows.
    """
    tables = records.get("tables")
    if not isinstance(tables, list):
        msg = "permission_lines: the base read back no list of tables"
        raise ValueError(msg)
    for key in records:
        if key != "tables" and not key.startswith("row/"):
            msg = f"permission_lines: the audience's step restates tables and rows, not {key!r}"
            raise ValueError(msg)
    carried = dict(records)
    no_one = to_json(Viewers.no_one())
    for kind in tables:
        if not isinstance(kind, dict):
            msg = f"permission_lines: a table's kind is not a record: {kind!r}"
            raise ValueError(msg)
        carried[f"audience/{kind['capability']}/{kind['name']}"] = {
            "audience": no_one,
            "history": [{"kind": kind, "audience": no_one, "made_by": HUB_ENTITY_ID}],
        }
    return carried


# --- thing_records.db ----------------------------------------------------------------

#: The things the writer records beside those the composition's start recorded: a source
#: and an account connection no setting of the check names (ADR-0381 §2).
_WRITTEN_THINGS: Final = (
    ThingKey(kind=ThingKind.SOURCE, identifier="upgrade-notes"),
    ThingKey(kind=ThingKind.CONNECTION, identifier="account:conn-upgrade-thing"),
)


async def _write_thing_records(directory: Path, moment: Moment) -> None:
    del moment  # the store stamps its own instants
    # The composition's start has recorded every thing the check's settings hold, as the
    # owner's (§4:1); these two are written through the store's one write member.
    store = SqliteThingRecordStore(path=directory / THING_RECORDS_FILENAME)
    try:
        for key in _WRITTEN_THINGS:
            await store.record_whose(key, person=OWNER_PERSON_ID)
    finally:
        store.close()


async def _read_thing_records(directory: Path) -> Records:
    store = SqliteThingRecordStore(path=directory / THING_RECORDS_FILENAME)
    try:
        # Keyed by the thing, so a head whose start holds one thing more reads back more
        # and nothing else.
        return {
            f"record/{one.key.kind.value}/{one.key.identifier}": to_json(one)
            for one in await store.export()
        }
    finally:
        store.close()


# --- place_settings.db ---------------------------------------------------------------

#: The start levels the writer sets (ADR-0393 §3:1): a conversation opened to anyone, and
#: the line's chat opened and then returned to its audience, so its record is a replaced one.
_WRITTEN_LEVELS: Final = (
    ("conversation:upgrade-chat", Viewers.anyone()),
    ("telegram:upgrade-line", Viewers.anyone()),
    ("telegram:upgrade-line", Viewers.named((OWNER_PERSON_ID,))),
)


async def _write_place_settings(directory: Path, moment: Moment) -> None:
    del moment  # a place's settings carry no instant
    store = SqlitePlaceSettingsStore(path=directory / PLACE_SETTINGS_FILENAME)
    try:
        for place, level in _WRITTEN_LEVELS:
            await store.set_starting_viewers(place, level)
    finally:
        store.close()


def _place_settings_viewers_carry(records: Records) -> Records:
    """ADR-0417 §8:4: what the head's upgrade of a shape-1 place settings store reads back.

    Every place's start level is carried as its starting viewers, anyone as anyone and
    named people as named persons, and its audience is left unset.
    """
    return {key: _settings_of_level(value) for key, value in records.items()}


def _settings_of_level(value: Json) -> Json:
    """One read-back place's settings with its start level carried as viewers (§8:4)."""
    if not isinstance(value, dict):
        return value
    carried = _viewers_of_label({"update_id": None, "label": value.get("start_level")})
    if not isinstance(carried, dict) or "viewers" not in carried:
        return value
    return {"place": value.get("place"), "starting_viewers": carried["viewers"], "audience": None}


async def _read_place_settings(directory: Path) -> Records:
    store = SqlitePlaceSettingsStore(path=directory / PLACE_SETTINGS_FILENAME)
    try:
        # Keyed by the place, the store's own key.
        return {f"place/{one.place}": to_json(one) for one in await store.export()}
    finally:
        store.close()


# --- devices.db -----------------------------------------------------------------------


def _devices(directory: Path) -> EnrolmentStore:
    return EnrolmentStore(directory / ENROLMENTS_FILENAME)


async def _write_devices(directory: Path, moment: Moment) -> None:
    store = _devices(directory)
    try:
        phone, _ = store.enrol("phone.tailnet.example", verifier="v" * 64, now=moment.ago(days=3))
        store.enrol("laptop.tailnet.example", verifier="w" * 64, now=moment.ago(days=2))
        store.revoke("laptop.tailnet.example", now=moment.ago(days=1))
        store.register("phone-gateway", gateway="phone.tailnet.example", now=moment.ago(hours=5))
        store.assign_role("phone.tailnet.example", DeviceRole.SPOKES)
        # ADR-0378 §2: the phone is marked as a gateway, so a later head reads a mark back.
        store.mark_gateway(phone.enrolment_id, now=moment.ago(hours=6))
    finally:
        store.close()


async def _read_devices(directory: Path) -> Records:
    store = _devices(directory)
    try:
        enrolments, _ = store.recent_enrolments(limit=_PAGE)
        devices, _ = store.recent_devices(limit=_PAGE)
        registrations, _ = store.recent_registrations(limit=_PAGE)
        records: Records = {}
        records.update(_keyed("enrolment", enrolments, _field("enrolment_id")))
        records.update(_keyed("device", devices, _field("device_id")))
        records.update(_keyed("registration", registrations, _field("registration_id")))
        # One record per standing gateway mark (ADR-0378 §2), so a base from before the
        # mark, which holds none, reads back no record the head would call unwritten.
        marks = [
            {"device": device, "enrolment_id": enrolment_id, "marked_at": marked_at}
            for device, (enrolment_id, marked_at) in sorted(store.live_marks().items())
        ]
        records.update(_keyed("gateway_mark", marks, _field("device")))
        records["verifiers"] = to_json(store.live_verifiers())
        return records
    finally:
        store.close()


#: Every store a person's hub keeps, in the order the writer fills them.
STORES: Final[tuple[Store, ...]] = (
    Store("traces", ("traces.db",), _write_traces, _read_traces),
    Store(
        "memory",
        ("memory.db",),
        _write_memory,
        _read_memory,
        shape=12,
        carries={
            1: _memory_record_carry,
            2: _memory_placed_carry,
            3: _memory_continuing_carry,
            4: _memory_parties_carry,
            5: _memory_understood_carry,
            6: _memory_called_carry,
            7: _memory_seen_carry,
            8: _memory_scored_carry,
            9: _memory_dropped_carry,
            10: _memory_requesters_carry,
            11: _memory_channel_item_scores_carry,
        },
        label=_record_format_label("memory.db"),
    ),
    Store(
        "stories",
        ("stories.db",),
        _write_stories,
        _read_stories,
        shape=4,
        carries={1: _stories_kept_carry, 2: _stories_sure_carry, 3: _stories_dropped_carry},
    ),
    Store("audit", ("audit.db",), _write_audit, _read_audit),
    Store(
        "plans",
        ("plans.db",),
        _write_plans,
        _read_plans,
        shape=14,
        carries={
            1: _plans_observations_carry,
            2: _plans_finding_carry,
            3: _plans_annotation_carry,
            4: _plans_cascade_carry,
            5: _plans_setter_carry,
            6: _plans_tapper_carry,
            7: _plans_home_carry,
            8: _plans_reach_carry,
            9: _plans_scored_carry,
            10: _plans_sure_carry,
            11: _plans_dropped_carry,
            12: _plans_requesters_carry,
            13: _plans_addressees_carry,
        },
    ),
    Store(
        "conversations",
        ("conversations.db",),
        _write_conversations,
        _read_conversations,
        shape=2,
        carries={1: _conversations_dropped_carry},
        label=_record_format_label("conversations.db"),
    ),
    Store("grants", ("grants.db",), _write_grants, _read_grants),
    Store("reads", ("reads.db",), _write_reads, _read_reads),
    Store(
        "notifications",
        ("notifications.db",),
        _write_notifications,
        _read_notifications,
        shape=2,
        carries={1: _notifications_dropped_carry},
    ),
    Store(
        "outbox",
        ("outbox.db",),
        _write_outbox,
        _read_outbox,
        shape=2,
        carries={1: _outbox_dropped_carry},
    ),
    Store("connections", ("connections.db",), _write_connections, _read_connections),
    Store(
        "telegram",
        ("telegram-*.db",),
        _write_telegram,
        _read_telegram,
        shape=3,
        carries={1: _telegram_labels_carry, 2: _telegram_viewers_carry},
    ),
    Store("bookings", ("bookings.db",), _write_bookings, _read_bookings),
    Store(
        "person_model",
        (PERSON_MODEL_FILENAME,),
        _write_person_model,
        _read_person_model,
        shape=2,
        carries={1: _person_model_dropped_carry},
        label=_user_version_label(PERSON_MODEL_FILENAME),
        label_carries=(
            LabelCarry(
                4,
                _person_model_voices_carry,
                "ADR-0409 §5 (person model 3 to 4, ADR-0409 §6:1)",
            ),
        ),
    ),
    Store(
        "identities",
        (IDENTITIES_FILENAME,),
        _write_identities,
        _read_identities,
        shape=2,
        carries={1: _identities_entities_carry},
    ),
    Store(
        "permission_lines",
        (PERMISSION_LINES_FILENAME,),
        _write_permission_tables,
        _read_permission_tables,
        shape=3,
        carries={1: _permission_lines_dropped_carry, 2: _permission_audiences_carry},
    ),
    Store("thing_records", (THING_RECORDS_FILENAME,), _write_thing_records, _read_thing_records),
    Store(
        "place_settings",
        (PLACE_SETTINGS_FILENAME,),
        _write_place_settings,
        _read_place_settings,
        shape=2,
        carries={1: _place_settings_viewers_carry},
    ),
    Store("devices", (ENROLMENTS_FILENAME,), _write_devices, _read_devices),
)

#: What the data directory holds that is not a store (ADR-0326 §2:2, §8): the instance
#: lock, the two sockets, and the diagnostic record's directory.
NOT_STORES: Final = frozenset({"hub.lock", "hub.sock", "admin.sock", "diagnostics"})


def cast_records(value: object) -> Records:
    """``value`` as a store's records, as a snapshot file holds them.

    Args:
        value: One store's ``records`` from a decoded snapshot.

    Returns:
        The same object, typed.

    Raises:
        TypeError: If it is not an object.
    """
    if not isinstance(value, dict):
        msg = "a store's records are an object"
        raise TypeError(msg)
    return cast("Records", value)


__all__ = [
    "NOT_STORES",
    "STORES",
    "Json",
    "LabelCarry",
    "LabelReader",
    "Moment",
    "Records",
    "Store",
    "cast_records",
    "check_settings",
    "to_json",
]
