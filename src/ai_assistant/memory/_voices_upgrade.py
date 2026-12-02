"""The one step for records from before the authority switch (ADR-0407 §11, ADR-0409 §5).

Each of the memory, story, conversation and person-model stores runs it once, as an
upgrade under ADR-0326 §4, reading only its own file, and advances its label by one
(ADR-0401 §3:1, which ADR-0407 §11:1 keeps under its own rule and ADR-0409 §6:1 keeps at
the same labels). It gives every record the file holds the **voices** ADR-0409 §5 names,
its **say as well as its level** (ADR-0407 §17, on ADR-0391 §8:1). **No old record keeps
a person's strength below normal, and one at strong is given normal** (ADR-0409 §5:1):
every text naming a person leaves the step naming them at normal, and only words no
person was established for keep anyone's voice, alone and at none.

- **Every record is its home's people's at normal** (ADR-0407 §11:1): its home's
  people's say (:func:`~ai_assistant.core.types.home_say`) at :attr:`Sureness.NORMAL`
  (:func:`homes_said`), save what ADR-0409 §5:4 gives an episode. A memory learnt from a
  web page is its home's people's too, as the owner ruled (ADR-0407 §21, question 3). A
  writer still refuses any person but the owner (§5:4), and none writes a group's home or
  another person's, so a record whose home gives no say a write may carry is one no
  build wrote, and is left as it is.
- **A message** (ADR-0409 §5:1, §5:2, :func:`message_voices`) naming a person is that
  person at normal, a stranger beside them kept, whatever level it holds; one whose words
  no person was established for is **anyone's voice alone, at none**: one carrying
  ``forwarded_from``, the one medium mark a stored message holds; one whose party is
  outside or unknown; one whose sender was recorded at none, which a stored level of none
  on a message naming a person is, since a message's level is its sender's (ADR-0368
  §2:6); and one naming no person. Two kinds are read by their stored say and level
  alone, never by their party: **the hub chat's** (:func:`hub_chat_voices`), whose party
  is read at its take and its say and level at its write, the people its say names at
  normal, save one recorded at none or naming no person, which is anyone's; and **an
  approval's outcome's**, which carries no one's words (ADR-0361 §3:6) and whose people
  are its request's, the people its say names at normal. A forward is read first on
  every kind, so no reading gives a person's voice to one; no build records a forward on
  either kind. A message that adds no one keeps its say (:func:`at_normal`).
- **An input** (ADR-0409 §5:3) that records messages holds them **folded again** by
  ADR-0407 §5:2 (:func:`refold_inputs`, through
  :func:`~ai_assistant.core.types.said_taken_together`), so a person's message beside a
  forward is that person at normal with anyone's voice. One that records none, a task's
  occurrence, an approval's input and the hub chat's trigger among them, names its people
  at normal with anyone's voice where it holds one (:func:`at_normal`), save **a source's
  report**, an informational event's input, which is anyone's. A file the build before
  this one wrote folds an input's messages the old way, which the input's own validator
  now refuses, so the memory store does both **on the stored JSON, before anything
  validates the record**.
- **An episode** (ADR-0409 §5:4, :func:`episode_said`) takes its home's people at normal
  with its trigger's and each joined input's voices, as the inputs are left, by the same
  fold, and anyone's voice where its record marks one of its inputs relayed (ADR-0351
  §5:10, §5:14). Nothing else it was shown, called, digested or recalled adds to it.

Each limb reads a kind as it is stored, so no stored text is both "no person established"
and "a person at a lower strength" (ADR-0409 §5's last paragraph). The marks a record
carries, such as ``derived_from_external`` or a note's ``outside``, stay stored as they
are.

Each store writes one :func:`log_voices` event (ADR-0407 §11:4): the store, and by kind of
record how many it changed and how many it kept, codes and counts alone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

import structlog
from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.types import (
    EpisodicMemory,
    LevelField,
    Say,
    SayField,
    SupportHolder,
    Sureness,
    home_say,
    parties_are_outside,
    said_taken_together,
    say_may_be_written,
)

if TYPE_CHECKING:
    from ai_assistant.core.types import MemoryRecord, RecordHome

_log = structlog.get_logger(__name__)

__all__ = [
    "ANYONES",
    "HOMES_LEVEL",
    "Refolded",
    "Said",
    "VoicesCounts",
    "at_normal",
    "episode_said",
    "homes_said",
    "hub_chat_voices",
    "log_voices",
    "message_voices",
    "read_said",
    "record_voices",
    "refold_inputs",
    "said_json",
    "said_text",
]

#: The level every old text naming a person is given (ADR-0407 §11:1, ADR-0409 §5:1).
HOMES_LEVEL: Final = Sureness.NORMAL

#: How a stored say and level are read and written.
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)

type Said = tuple[SayField, LevelField]
"""A text's say field and level field."""

#: Anyone's voice alone, at none: what words no person was established for are given
#: (ADR-0409 §5:2).
ANYONES: Final[Said] = (Say.a_stranger(), Sureness.NONE)

#: How a stored message's party is read.
_PARTY: Final[TypeAdapter[SupportHolder]] = TypeAdapter(SupportHolder)

#: The hub chat's channel type: its message is read by its stored say and level alone,
#: its party read at its take while its say and level are read at its write (ADR-0409 §5:2).
_HUB_CHAT: Final = "conversation"

#: An approval's channel type: its outcome's message carries no one's words (ADR-0361
#: §3:6), and is read by its stored say and level alone (ADR-0409 §5:2).
_APPROVALS: Final = "approvals"

#: The channel type whose input records no messages and always arrives as anyone's at
#: none, a connected source's report (ADR-0351 §3:5, ADR-0395 §3), which ADR-0409 §5:3
#: gives anyone's voice.
_A_SOURCES_REPORT: Final = "informational_event"


@dataclass(slots=True)
class VoicesCounts:
    """How many of each kind of record the step changed and how many it kept.

    ADR-0407 §11:4's counts. A record is changed where its say or its level moves. Kinds
    are codes alone, none a name the log's redaction masks (``memory`` and ``message``
    are among its key parts).
    """

    changed: dict[str, int] = field(default_factory=dict)
    kept: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, *, before: object, after: object) -> bool:
        """Count one ``kind`` given ``after`` where it held ``before``.

        Args:
            kind: The record's kind's code.
            before: Its say and level as stored, in whatever form the store holds them.
            after: Its say and level as the step gives them, in the same form.

        Returns:
            Whether they changed.
        """
        changed = before != after
        held = self.changed if changed else self.kept
        held[kind] = held.get(kind, 0) + 1
        return changed


def homes_said(home: RecordHome | None) -> Said | None:
    """The voices §11:1 gives a record of ``home``: its home's people at normal.

    Args:
        home: The record's home, as the store reads it; ``None`` where it reads none.

    Returns:
        Its home's people's say at :data:`HOMES_LEVEL`; ``None`` where the home does not
        read, is a group's, whose people no say names, or gives a say no write may carry
        (ADR-0407 §5:4): each such record is left as it is, for the read to judge.
    """
    if home is None:
        return None
    try:
        say = home_say(home)
    except ValueError:
        return None
    if not say_may_be_written(say):
        return None
    return say, HOMES_LEVEL


def at_normal(said: Said) -> Said:
    """An old text's say and level as ADR-0409 §5:1 gives them, by its say alone.

    A say naming a person is kept, a stranger beside them among it, at normal, whatever
    level it held: below normal, at strong, or lowering nothing (§5:1). A say naming no
    person, anyone's voice alone, is anyone's at none (§5:2). A text that adds no one names
    no person and holds no voice, so its say is kept; a level it holds is given normal, as
    every old record's is, so it lowers no person's strength in any fold it is taken in,
    and one lowering nothing is kept.

    Args:
        said: The text's say and level as stored.

    Returns:
        Its say and level after the step.
    """
    say, level = said
    if isinstance(say, Say):
        return (say, HOMES_LEVEL) if say.people else ANYONES
    return (say, HOMES_LEVEL) if isinstance(level, Sureness) else said


def hub_chat_voices(said: Said) -> Said:
    """A hub chat message's say and level after the step (ADR-0409 §5:2).

    Read by its stored say and level alone, never by its party: the people its say names
    at normal, save one recorded at none or naming no person, which is anyone's. The
    memory store's step reads a hub chat message an input holds by it, and the
    conversation store's a user's message.

    Args:
        said: The message's say and level as stored.

    Returns:
        Its say and level after the step.
    """
    if isinstance(said[0], Say) and said[1] is Sureness.NONE:
        return ANYONES
    return at_normal(said)


def message_voices(message: dict[str, Any], said: Said, *, channel_type: str | None) -> Said | None:
    """A stored message's say and level after the step (ADR-0409 §5:1, §5:2).

    Anyone's voice alone, at none, where no person was established for its words: it
    carries ``forwarded_from``, read first on every kind; or, off the hub chat and an
    approval's outcome, its party is outside or unknown or its stored level, its sender's,
    is none. A hub chat message by :func:`hub_chat_voices`, an approval's outcome's by
    its say alone; every other by :func:`at_normal`. A message that adds no one keeps its
    say whatever else it carries.

    Args:
        message: The message as stored.
        said: Its stored say and level, as read.
        channel_type: Its input's channel type, as stored.

    Returns:
        Its say and level; ``None`` where its party does not read as one, a message no
        build wrote, which is left for the decoder to refuse.
    """
    party = message.get("party")
    try:
        held = None if party is None else _PARTY.validate_python(party)
    except ValidationError:
        return None
    if not isinstance(said[0], Say):
        return at_normal(said)
    if message.get("forwarded_from") is not None:
        return ANYONES
    if channel_type == _HUB_CHAT:
        return hub_chat_voices(said)
    unestablished = channel_type != _APPROVALS and (
        said[1] is Sureness.NONE or parties_are_outside(None if held is None else (held,))
    )
    return ANYONES if unestablished else at_normal(said)


def episode_said(record: EpisodicMemory, home: Said) -> Said:
    """The voices ADR-0409 §5:4 gives an episode: ``home`` with its own inputs'.

    Args:
        record: The episode, its inputs already given their voices by
            :func:`refold_inputs`.
        home: Its home's people at normal (:func:`homes_said`).

    Returns:
        Its home's people at normal taken together with its trigger's and each joined
        input's voices, and anyone's voice where its record marks one of its inputs
        relayed: the trigger's by an understanding version (ADR-0351 §5:10), a joined
        input's by its own mark (§5:14); in one call of the fold. Its home's people at
        normal alone where it has no processing record.
    """
    processing = record.processing_record
    if processing is None:
        return home
    texts: list[Said] = [home, (processing.trigger.say, processing.trigger.level)]
    texts.extend((one.say, one.level) for one in processing.joined)
    relayed = any(one.relayed for one in processing.understanding) or any(
        one.relayed for one in processing.joined
    )
    if relayed:
        texts.append(ANYONES)
    return said_taken_together(texts)


def record_voices(record: MemoryRecord, home: Said) -> Said:
    """The voices ADR-0409 §5 gives one record of the memory store.

    Args:
        record: An episode or a memory, decoded once its inputs are given theirs.
        home: Its home's people at normal (:func:`homes_said`).

    Returns:
        An episode's by :func:`episode_said`; ``home`` for a memory, whatever its
        supports or its marks (ADR-0407 §11:1).
    """
    if isinstance(record, EpisodicMemory):
        return episode_said(record, home)
    return home


def read_said(say: object, level: object, *, column: bool) -> Said | None:
    """A stored say and level, or ``None`` where either does not read as one.

    The step changes only a record some build wrote: a value that is not one, which every
    read of its record refuses as corrupt, is left exactly as it is, never given anyone's
    voice (ADR-0326 §4:4).

    Args:
        say: A column's JSON text where ``column``, else the value under a stored
            record's ``say`` key.
        level: Likewise, for the level.
        column: Whether the two are columns' JSON text.

    Returns:
        The two, or ``None``.
    """
    try:
        if column:
            if not isinstance(say, str | bytes) or not isinstance(level, str | bytes):
                return None
            return _SAY.validate_json(say), _LEVEL.validate_json(level)
        return _SAY.validate_python(say), _LEVEL.validate_python(level)
    except ValidationError:
        return None


def said_json(said: Said) -> tuple[Any, Any]:
    """A say and a level as a stored record's JSON holds them under its own keys."""
    return _SAY.dump_python(said[0], mode="json"), _LEVEL.dump_python(said[1], mode="json")


def said_text(said: Said) -> tuple[str, str]:
    """A say and a level as their columns hold them: each its JSON text."""
    return _SAY.dump_json(said[0]).decode(), _LEVEL.dump_json(said[1]).decode()


@dataclass(frozen=True, slots=True)
class Refolded:
    """What :func:`refold_inputs` gave a stored episode's inputs and messages.

    Attributes:
        inputs: Each input's say and level before and after, its trigger's first.
        messages: Each message's say and level before and after, input by input.
    """

    inputs: tuple[tuple[Said, Said], ...] = ()
    messages: tuple[tuple[Said, Said], ...] = ()


def refold_inputs(stored: dict[str, Any]) -> Refolded | None:
    """Give each stored input and message its voices, in place (ADR-0409 §5:2, §5:3).

    Runs on the record exactly as stored, before anything validates it: a build before
    this one folded an input's messages by the lowest of every message's level, so a
    person's message beside a forward is stored at ``none``, which
    :class:`~ai_assistant.core.types.RecordedChannelTrigger` and
    :class:`~ai_assistant.core.types.JoinedInput` now refuse. Each message is given its
    voices by :func:`message_voices`; then each input that records messages takes their
    says together and the lowest of the levels of those naming a person, as ADR-0407 §5:2
    folds them (:func:`~ai_assistant.core.types.said_taken_together`). A source's report
    that records none is anyone's, and any other input that records none names its people
    at normal (:func:`at_normal`).

    Args:
        stored: The record as stored, decoded from its JSON blob.

    Returns:
        Each input's and each message's say and level before and after; empty for a
        record with no processing record. ``None``, with nothing changed, where an input
        or a message is not of the shape any build wrote, or holds a say, a level or a
        party that does not read as one: that row is left for the decoder to refuse as
        before.
    """
    processing = stored.get("processing_record")
    if processing is None:
        return Refolded()
    inputs = _stored_inputs(processing)
    if inputs is None:
        return None
    folded: list[tuple[Said, Said]] = []
    messages: list[tuple[dict[str, Any], Said, Said]] = []
    for one, held in inputs:
        before = read_said(one.get("say"), one.get("level"), column=False)
        channel_type = _channel_type(one)
        given = _messages_given(held, channel_type=channel_type)
        if before is None or given is None:
            return None
        messages.extend(given)
        voices = [after for _, _, after in given]
        folded.append((before, _input_given(before, voices, channel_type=channel_type)))
    for message, said, after in messages:
        if after != said:
            message["say"], message["level"] = said_json(after)
    for (one, _), (before, after) in zip(inputs, folded, strict=True):
        if after != before:
            one["say"], one["level"] = said_json(after)
    return Refolded(
        inputs=tuple(folded),
        messages=tuple((said, after) for _, said, after in messages),
    )


def _input_given(before: Said, voices: list[Said], *, channel_type: str | None) -> Said:
    """An input's say and level as ADR-0409 §5:3 gives them.

    Its messages' folded, where it records any. A source's report, an informational
    event's input, which records none and always arrives as anyone's at none, is anyone's
    (ADR-0395's upgrade gave one a person's say); any other input that records none names
    its people at normal, with anyone's voice where it holds one (:func:`at_normal`).
    """
    if voices:
        return said_taken_together(voices)
    if channel_type == _A_SOURCES_REPORT:
        return ANYONES
    return at_normal(before)


def _messages_given(
    messages: list[dict[str, Any]], *, channel_type: str | None
) -> list[tuple[dict[str, Any], Said, Said]] | None:
    """Each stored message beside its say and level as stored and as the step gives them.

    ``None`` where one holds a say, a level or a party that does not read as one.
    """
    given: list[tuple[dict[str, Any], Said, Said]] = []
    for message in messages:
        said = read_said(message.get("say"), message.get("level"), column=False)
        after = None if said is None else message_voices(message, said, channel_type=channel_type)
        if said is None or after is None:
            return None
        given.append((message, said, after))
    return given


def _channel_type(one: dict[str, Any]) -> str | None:
    """A stored input's channel type: a joined input's channel, a trigger's target's.

    ``None`` where neither holds one as text, as no build wrote: nothing else of the
    caller's own is hashed or compared, and the decoder refuses that row as before.
    """
    for name in ("channel", "target"):
        held = one.get(name)
        if isinstance(held, dict) and "channel_type" in held:
            kind = held["channel_type"]
            return kind if type(kind) is str else None
    return None


def _stored_inputs(
    processing: object,
) -> list[tuple[dict[str, Any], list[dict[str, Any]]]] | None:
    """A stored processing record's inputs, its trigger's first, each beside its messages.

    ``None`` where they are not of the shape a build wrote them in: a trigger that is not
    a JSON object, joined inputs that are not a list of them, or messages that are not a
    list of them. An input that records no messages is read beside an empty list.
    """
    if not isinstance(processing, dict) or not isinstance(processing.get("trigger"), dict):
        return None
    joined = processing.get("joined", [])
    if not isinstance(joined, list):
        return None
    held: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for one in (processing["trigger"], *joined):
        if not isinstance(one, dict):
            return None
        messages = one.get("messages", [])
        if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
            return None
        held.append((one, messages))
    return held


def log_voices(counts: VoicesCounts, *, store: str) -> None:
    """Write ADR-0407 §11:4's one event for a store's step.

    The store, and by kind of record how many the step changed and how many it kept:
    counts and codes alone, no text, no identifier and no person's words, to the hub's
    log alone (ADR-0383 §11:3).

    Args:
        counts: The step's counts.
        store: The store's code: ``memory``, ``stories``, ``conversations`` or
            ``person_model``.
    """
    _log.info(
        "store_voices_upgraded",
        store=store,
        changed=dict(sorted(counts.changed.items())),
        kept=dict(sorted(counts.kept.items())),
    )
