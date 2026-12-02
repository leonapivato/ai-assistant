"""The one step for records from before the authority switch (ADR-0407 §11, ADR-0401 §3).

Each of the memory, story, conversation and person-model stores runs it once, as an
upgrade under ADR-0326 §4, reading only its own file, and advances its label by one
(ADR-0401 §3:1, which ADR-0407 §11:1 keeps under its own rule). It gives every record
the file holds the **voices** §11 names, its **say as well as its level** (ADR-0407
§17, on ADR-0391 §8:1):

- **Every record is its home's people's at normal** (§11:1): its home's people's say
  (:func:`~ai_assistant.core.types.home_say`) at :attr:`Sureness.NORMAL`
  (:func:`homes_said`), save what §11:2 and §11:3 give. A memory learnt from a web page
  is its home's people's too, as the owner ruled (ADR-0407 §21, question 3). A writer
  still refuses any person but the owner (§5:4), so a record whose home gives no say a
  write may carry is left as it is.
- **What arrived keeps what it arrived with** (§11:2): an input's messages, and a
  user's transcript message, are not touched. An input that records messages holds
  them **folded again** by §5:2 (:func:`refold_inputs`, through
  :func:`~ai_assistant.core.types.said_taken_together`), so a person's message beside a
  forward is that person at their message's level with anyone's voice, never ``none``.
  A file the build before this one wrote folds them the old way, which the input's own
  validator now refuses, so the memory store refolds each input **on the stored JSON,
  before anything validates the record**. An input that records no messages keeps what
  it holds.
- **An episode takes its home's people at normal with its own inputs' voices** (§11:3),
  its trigger's and each joined input's as §11:2 leaves them, by the same fold
  (:func:`episode_said`). Nothing it was shown, called, digested or recalled adds to it,
  and the relay mark adds anyone's voice in its own work alone (§4:3), so it is not read.

The marks a record carries, such as ``derived_from_external`` or a note's ``outside``,
stay stored as they are.

Each store writes one :func:`log_voices` event (§11:4): the store, and by kind of record
how many it changed and how many it kept, codes and counts alone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

import structlog
from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.types import (
    EpisodicMemory,
    LevelField,
    SayField,
    Sureness,
    home_say,
    said_taken_together,
    say_may_be_written,
)

if TYPE_CHECKING:
    from ai_assistant.core.types import MemoryRecord, RecordHome

_log = structlog.get_logger(__name__)

__all__ = [
    "HOMES_LEVEL",
    "Said",
    "VoicesCounts",
    "episode_said",
    "homes_said",
    "log_voices",
    "read_said",
    "record_voices",
    "refold_inputs",
    "said_json",
    "said_text",
]

#: The level §11:1 gives a record its home's people's say at.
HOMES_LEVEL: Final = Sureness.NORMAL

#: How a stored say and level are read and written.
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)

type Said = tuple[SayField, LevelField]
"""A text's say field and level field."""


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


def episode_said(record: EpisodicMemory, home: Said) -> Said:
    """The voices §11:3 gives an episode: ``home`` with its own inputs', by §5:2's fold.

    Args:
        record: The episode, its inputs already folded again by :func:`refold_inputs`.
        home: Its home's people at normal (:func:`homes_said`).

    Returns:
        Its home's people at normal taken together with its trigger's and each joined
        input's say and level, in one call of the fold; its home's people at normal
        alone where it has no processing record.
    """
    processing = record.processing_record
    if processing is None:
        return home
    texts: list[Said] = [home, (processing.trigger.say, processing.trigger.level)]
    texts.extend((one.say, one.level) for one in processing.joined)
    return said_taken_together(texts)


def record_voices(record: MemoryRecord, home: Said) -> Said:
    """The voices §11 gives one record of the memory store.

    Args:
        record: An episode or a memory, decoded once its inputs are folded again.
        home: Its home's people at normal (:func:`homes_said`).

    Returns:
        An episode's by :func:`episode_said`; ``home`` for a memory, whatever its
        supports or its marks (§11:1).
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


def refold_inputs(stored: dict[str, Any]) -> list[tuple[Said, Said]] | None:
    """Fold each input of a stored episode again from its messages, in place (§11:2, §5:2).

    Runs on the record exactly as stored, before anything validates it: a build before
    this one folded an input's messages by the lowest of every message's level, so a
    person's message beside a forward is stored at ``none``, which
    :class:`~ai_assistant.core.types.RecordedChannelTrigger` and
    :class:`~ai_assistant.core.types.JoinedInput` now refuse. Each input that records
    messages takes their says together and the lowest of the levels of those naming a
    person (:func:`~ai_assistant.core.types.said_taken_together`); its messages are not
    touched, and an input that records none keeps what it holds.

    Args:
        stored: The record as stored, decoded from its JSON blob.

    Returns:
        Each input's say and level before and after, its trigger's first, for a record
        with a processing record; empty for one with none. ``None``, with nothing
        changed, where an input or a message is not of the shape any build wrote or
        holds a say or a level that does not read as one: that row is left for the
        decoder to refuse as before.
    """
    processing = stored.get("processing_record")
    if processing is None:
        return []
    inputs = _stored_inputs(processing)
    if inputs is None:
        return None
    folded: list[tuple[Said, Said]] = []
    for one, messages in inputs:
        before = read_said(one.get("say"), one.get("level"), column=False)
        said = [read_said(m.get("say"), m.get("level"), column=False) for m in messages]
        if before is None or None in said:
            return None
        held = [m for m in said if m is not None]
        folded.append((before, said_taken_together(held) if held else before))
    for (one, _), (before, after) in zip(inputs, folded, strict=True):
        if after != before:
            one["say"], one["level"] = said_json(after)
    return folded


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
