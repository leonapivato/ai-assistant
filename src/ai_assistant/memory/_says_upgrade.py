"""The upgrade of a record stored before ADR-0395 into its record (ADR-0395 §4:5, §3's last row).

Mechanical, with no model and nothing dropped (ADR-0326 §4:1, §4:4), in two steps of one
transaction.

**The first step** (:func:`provisional_said`) runs at the head of the store's chain, on
the stored JSON, so every earlier upgrade that decodes a stored record reads it with the
say and level this build requires: every episode and memory, and every input and message
an episode holds, takes its home's people's say, never a stranger's, and lowers nothing.

**The second step** (:func:`said_levels`, :func:`with_levels`) runs once the chain has
carried the record to this build's shape, on the record as the store decodes it, and
gives weak where §3's last row does:

- an **episode** that is an outside episode (ADR-0303 §3:2): its provenance rests on
  recorded external content, one of its inputs is outside by its parties read with its
  relay mark (ADR-0351 §5:1, §8:5), one of its digests answered with evidence (ADR-0308
  §5:5), or one of its rounds carries a marked note (ADR-0307 §4:3);
- a **memory** that rests on outside content (ADR-0328 §7:6);
- an **input** outside by its parties, and a **message** outside by its own party, each
  read by its parties alone: the relay mark changes no level recorded on a text
  (ADR-0395 §3:7). An approval's input joined to the work that asked carries no one's
  words (ADR-0361 §3:6) and lowers nothing.

The rule restates :func:`~ai_assistant.orchestration.outside_content.is_outside_episode`,
which ``memory`` may not import; a test pins the two together.

**The story store's, the conversation store's, the person-model store's, the notification
store's and the outbox's upgrades share its rule and its event** (ADR-0395 §4:5, §6:3): each
gives a record its home's people's say and its level by :func:`weak_where` over the mark it
carries, and logs its counts through :func:`log_said` under its own store's code. The two
that hold a notification candidate's JSON write the two into it by :func:`said_candidate`.

**A candidate is read here as the build before ADR-0417's format step stored one**
(:class:`SaidCandidate`), not through the live
:class:`~ai_assistant.core.types.NotificationCandidate`, which stores a score in place of the
two: ADR-0417 §8:8 keeps every earlier step doing what it did, so the steps and the outbox's
damaged-file refusal read the shape they were written against.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

import structlog
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    DataTier,
    DigestOutcome,
    EncodableText,
    EpisodicMemory,
    Identifier,
    LevelField,
    Memory,
    NonBlankEncodableText,
    RecordHome,
    SayField,
    Sureness,
    UtcInstant,
    home_say,
    parties_are_outside,
    rests_on_recorded_external_content,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import (
        JoinedInput,
        MemoryRecord,
        RecordedChannelTrigger,
        RecordedInputMessage,
    )

_log = structlog.get_logger(__name__)

__all__ = [
    "SaidCandidate",
    "SaidCounts",
    "SaidLevels",
    "joined_parties",
    "log_said",
    "outside_episode",
    "provisional_said",
    "reads_as_a_said_candidate",
    "said_candidate",
    "said_levels",
    "weak_where",
    "with_levels",
]

#: The channel an approval's outcome arrives on (ADR-0361 §3:6), whose input carries no
#: one's words. Spelled here, as ``memory`` reads no ``core`` channel table for it.
_APPROVALS: Final = "approvals"

#: How a level that lowers nothing is stored.
_LOWERS_NOTHING_JSON: Final = "lowers_nothing"

#: How a say and a level are written into a stored candidate's JSON.
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)


def provisional_said(record: dict[str, Any]) -> bool:
    """Write the first step's say and level into one stored record, in place.

    Every field the record and its inputs reserve takes its home's people's say and
    lowers nothing; the second step then gives weak where §3's last row does.

    Args:
        record: The record exactly as it was stored, decoded from its JSON blob.

    Returns:
        Whether it was changed: ``False`` for one already carrying a say, for one whose
        home cannot be read or has no say of its people (a group's), and for one whose
        inputs are not of the shape any build wrote, each left as it is for the decoder
        to refuse. Nothing is raised.
    """
    if "say" in record:
        return False
    processing = record.get("processing_record")
    if processing is not None and not _inputs_readable(processing):
        return False
    try:
        say = home_say(RecordHome.model_validate(record.get("home"))).model_dump(mode="json")
    except ValidationError, ValueError:
        return False
    record["say"] = dict(say)
    record["level"] = _LOWERS_NOTHING_JSON
    if isinstance(processing, dict):
        for one in (processing["trigger"], *processing.get("joined", [])):
            one["say"] = dict(say)
            one["level"] = _LOWERS_NOTHING_JSON
            for message in one.get("messages", []):
                message["say"] = dict(say)
                message["level"] = _LOWERS_NOTHING_JSON
    return True


def _inputs_readable(processing: object) -> bool:
    """Whether a stored processing record's inputs have the shape a build wrote them in."""
    if not isinstance(processing, dict) or not isinstance(processing.get("trigger"), dict):
        return False
    joined = processing.get("joined", [])
    inputs = [processing["trigger"], *(joined if isinstance(joined, list) else [None])]
    return all(
        isinstance(one, dict)
        and isinstance(one.get("messages", []), list)
        and all(isinstance(message, dict) for message in one.get("messages", []))
        for one in inputs
    )


@dataclass(frozen=True, slots=True)
class SaidLevels:
    """The levels §3's last row gives one record and its inputs.

    Attributes:
        record: The record's own.
        inputs: For an episode, each input's, its trigger's first, each beside its
            messages', in order; empty for a memory and an episode with no processing
            record.
    """

    record: LevelField
    inputs: tuple[tuple[LevelField, tuple[LevelField, ...]], ...] = ()


@dataclass(slots=True)
class SaidCounts:
    """How many of each kind of record the upgrade gave weak and how many lowers nothing.

    ADR-0395 §6:3's counts, by kind of record: ``episode``, ``statement`` (a memory),
    ``input`` and ``input_part`` (a recorded message). Codes alone, none a name the log's
    redaction masks (``memory`` and ``message`` are among its key parts).
    """

    weak: dict[str, int] = field(default_factory=dict)
    lowers_nothing: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, level: LevelField) -> None:
        """Count one ``kind`` given ``level``."""
        held = self.weak if level is Sureness.WEAK else self.lowers_nothing
        held[kind] = held.get(kind, 0) + 1

    def counted(self, levels: SaidLevels, *, episode: bool) -> None:
        """Count one record's levels, its inputs' and its messages' among them."""
        self.count("episode" if episode else "statement", levels.record)
        for whole, messages in levels.inputs:
            self.count("input", whole)
            for one in messages:
                self.count("input_part", one)


def said_levels(record: MemoryRecord) -> SaidLevels:
    """The levels §3's last row gives ``record`` and each of its inputs (ADR-0395 §4:5).

    Args:
        record: The record, carried by the chain to this build's shape.

    Returns:
        Its levels.
    """
    if isinstance(record, Memory):
        return SaidLevels(record=weak_where(record.rests_on_outside_content))
    processing = record.processing_record
    inputs: list[tuple[LevelField, tuple[LevelField, ...]]] = []
    if processing is not None:
        inputs.append(_input_levels(processing.trigger))
        inputs.extend(_joined_levels(one) for one in processing.joined)
    return SaidLevels(record=weak_where(outside_episode(record)), inputs=tuple(inputs))


def outside_episode(record: EpisodicMemory) -> bool:
    """Whether an episode is an outside episode (ADR-0303 §3:2), as the phases read one.

    Its provenance rests on recorded external content, one of its inputs is outside by its
    parties read with its relay mark (ADR-0351 §5:1, §5:11, §5:14, §8:5), one of its
    digests answered with evidence (ADR-0308 §5:5), or one of its rounds carries a marked
    note (ADR-0307 §4:3).

    Args:
        record: The episode.

    Returns:
        Whether it is an outside episode.
    """
    if rests_on_recorded_external_content(record.provenance):
        return True
    processing = record.processing_record
    if processing is None:
        return False
    understanding = processing.understanding
    relayed = bool(understanding) and understanding[-1].relayed
    if parties_are_outside(processing.trigger.parties, relayed=relayed):
        return True
    for one in processing.joined:
        parties = joined_parties(one)
        if parties != () and parties_are_outside(parties, relayed=one.relayed):
            return True
    return any(
        one.outcome is DigestOutcome.ANSWERED and one.evidence for one in processing.digests
    ) or any(one.notes_marked for one in processing.rounds)


def joined_parties(joined: JoinedInput) -> tuple[Any, ...] | None:
    """A joined input's parties, its messages' (ADR-0351 §2:6); none on the approvals.

    ``None`` where a message's party is unknown.
    """
    if joined.channel.channel_type == _APPROVALS:
        return ()
    if any(one.party is None for one in joined.messages):
        return None
    held: dict[object, None] = dict.fromkeys(one.party for one in joined.messages)
    return tuple(held)


def _input_levels(
    trigger: RecordedChannelTrigger,
) -> tuple[LevelField, tuple[LevelField, ...]]:
    """A trigger's level as a whole and its messages', each by its parties alone (§3:7)."""
    messages = _message_levels(trigger.messages)
    if messages:
        return _lowest(messages), messages
    return weak_where(parties_are_outside(trigger.parties)), ()


def _joined_levels(joined: JoinedInput) -> tuple[LevelField, tuple[LevelField, ...]]:
    """A joined input's level and its messages'; an approval's lowers nothing (§3:2)."""
    if joined.channel.channel_type == _APPROVALS:
        return LOWERS_NOTHING, tuple(LOWERS_NOTHING for _ in joined.messages)
    messages = _message_levels(joined.messages)
    return _lowest(messages), messages


def _message_levels(messages: Sequence[RecordedInputMessage]) -> tuple[LevelField, ...]:
    """Each message's level, by its own party: weak where it is outside or unknown."""
    return tuple(
        weak_where(parties_are_outside(None if one.party is None else (one.party,)))
        for one in messages
    )


def _lowest(levels: Sequence[LevelField]) -> LevelField:
    """Weak where any of ``levels`` is, lowers nothing otherwise."""
    return Sureness.WEAK if Sureness.WEAK in levels else LOWERS_NOTHING


def weak_where(outside: bool) -> LevelField:
    """Weak where the record is marked outside, lowers nothing otherwise (§3's last row).

    The one rule every store's upgrade gives a record's level by: the story store's and the
    conversation store's read it as the memory store's does.
    """
    return Sureness.WEAK if outside else LOWERS_NOTHING


def with_levels(stored: dict[str, Any], levels: SaidLevels) -> dict[str, Any]:
    """``stored`` with the second step's levels written into it, in place, and returned.

    Only the level fields move; the say the first step wrote, and every other member,
    stay as stored.

    Args:
        stored: The record as stored, decoded from its JSON blob.
        levels: Its levels, from :func:`said_levels`.

    Returns:
        ``stored``.
    """
    stored["level"] = _json_level(levels.record)
    processing = stored.get("processing_record")
    if isinstance(processing, dict):
        held = [processing["trigger"], *processing.get("joined", [])]
        for one, (whole, messages) in zip(held, levels.inputs, strict=True):
            one["level"] = _json_level(whole)
            for message, level in zip(one.get("messages", []), messages, strict=True):
                message["level"] = _json_level(level)
    return stored


def _json_level(level: LevelField) -> str:
    """How a level field is stored."""
    return str(level.value) if isinstance(level, Sureness) else _LOWERS_NOTHING_JSON


class SaidCandidate(BaseModel):
    """A notification candidate as the build at ADR-0417's format step's base stored one.

    A frozen private copy of that build's
    :class:`~ai_assistant.core.types.NotificationCandidate` (``0fbb79a5e``): its fields in
    its order, each of its type, its say and its level last, and its two refusals, so a
    candidate is read and written here byte for byte as that build read and wrote it. The
    live type stores a score in place of the say and the level (ADR-0417 §6's notifications
    row) and no longer reads what the earlier steps upgrade; ADR-0417 §8:8 keeps each of
    them doing what it did, and the format step that follows drops what they carried.
    Read by :func:`said_candidate` and :func:`reads_as_a_said_candidate` alone; never
    changed, and removed with the steps that read it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_key: NonBlankEncodableText
    producer: NonBlankEncodableText
    notification_class: NonBlankEncodableText
    summary: NonBlankEncodableText
    detail: EncodableText | None = None
    noticed_at: UtcInstant
    expires_at: UtcInstant | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    sensitivity: DataTier
    references: tuple[Identifier, ...] = ()
    say: SayField
    level: LevelField

    @model_validator(mode="after")
    def _is_a_coherent_candidate(self) -> SaidCandidate:
        """The two refusals that build's type made: a Tier 0 candidate, and one perished.

        Raises:
            ValueError: If the sensitivity is Tier 0, or the expiry is not later than the
                instant it was noticed.
        """
        if self.sensitivity is DataTier.SECRET:
            msg = "a DataTier.SECRET candidate may not be proposed (ADR-0130 §2)"
            raise ValueError(msg)
        if self.expires_at is not None and self.expires_at <= self.noticed_at:
            msg = "expires_at must be later than noticed_at (ADR-0130 §2)"
            raise ValueError(msg)
        return self


def said_candidate(stored: object, say: SayField, level: LevelField) -> str | None:
    """A stored notification candidate's JSON with ``say`` and ``level`` written into it.

    The notification store's and the outbox's upgrades share it (ADR-0395 §4:5): each
    holds candidates as their JSON text, and a candidate carries its say and its level. The
    stored text is read and written again through :class:`SaidCandidate`, the shape the
    build before ADR-0417's format step stored, so it is stored as that build stored one,
    the two members after its others.

    Args:
        stored: The candidate's stored JSON text.
        say: The say to write.
        level: The level to write.

    Returns:
        The candidate's JSON text, or ``None`` where the stored text is not a candidate an
        earlier build wrote: it is not JSON this parser reads (an integer past its digit
        limit, or nesting past its depth, among them), not a JSON object, already holds
        either member, or does not read once given the two. Each caller makes sure such a
        record is one its read refuses as corrupt.
    """
    if not isinstance(stored, str):
        return None
    try:
        decoded = json.loads(stored)
    except ValueError, RecursionError:
        return None
    if not isinstance(decoded, dict) or "say" in decoded or "level" in decoded:
        return None
    decoded["say"] = _SAY.dump_python(say, mode="json")
    decoded["level"] = _LEVEL.dump_python(level, mode="json")
    try:
        candidate = SaidCandidate.model_validate_json(json.dumps(decoded))
    except ValidationError:
        return None
    return candidate.model_dump_json()


def reads_as_a_said_candidate(stored: object) -> bool:
    """Whether ``stored`` reads as a candidate that already carries its say and level.

    Read through :class:`SaidCandidate`, as the build before ADR-0417's format step read
    it: the outbox's unlabelled step refuses such an entry as a damaged file (ADR-0326
    §5:1), since no build before ADR-0395 wrote one.
    """
    if not isinstance(stored, str):
        return False
    try:
        SaidCandidate.model_validate_json(stored)
    except ValueError, RecursionError:
        return False
    return True


def log_said(counts: SaidCounts, *, store: str = "memory") -> None:
    """Write ADR-0395 §6:3's one event for a store's upgrade.

    The store, and by kind of record how many the upgrade gave weak and how many lowers
    nothing: counts and codes alone, no record's text, no person's words and no
    identifier (§6:4). Each store names its kinds by codes the log's redaction does not
    mask, so the counts reach the log as they are.

    Args:
        counts: The upgrade's counts.
        store: The store's code: ``memory``, ``stories``, ``conversations``,
            ``person_model``, ``notifications`` or ``outbox``.
    """
    _log.info(
        "store_said_upgraded",
        store=store,
        weak=dict(sorted(counts.weak.items())),
        lowers_nothing=dict(sorted(counts.lowers_nothing.items())),
    )
