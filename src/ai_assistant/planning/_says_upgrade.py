"""The plan store's upgrades of a record's say and level: ADR-0395's, then ADR-0407 §11's.

**ADR-0395's** (§4:5, §3's last row), past label 23, gives each record its say and level.

Mechanical, with no model and nothing dropped (ADR-0326 §4:1, §4:4), on the stored JSON:
every scheduled task, approval request and observation record, and each memory an
observation record's findings hold as framed, takes its home's people's say, never a
stranger's, and its level by the mark it carries:

- a **task** is weak where it carries the outside-content mark (ADR-0350 §3:8), and lowers
  nothing otherwise;
- a **request** carries no mark of outside content, so it lowers nothing;
- a **framed memory** is weak where it rests on outside content (ADR-0328 §7:6), as the
  memory store's upgrade reads a memory, and lowers nothing otherwise;
- an **observation record** is weak where a framed memory it holds is (ADR-0395 §3:3: a
  text holding parts carries the lowest of their levels as a whole), and lowers nothing
  otherwise. It carries no mark of its own, and the plan store reads no episode.

**The rule is the memory store's** (``ai_assistant.memory._says_upgrade``), which
``planning`` may not import: :func:`weak_where` restates its one rule from ADR-0395 §3's
last row, and :func:`log_said` its event's shape (§6:3), under the store's code ``plans``.
Each store's own tests hold its copy to the ADR.

**ADR-0401's step, under ADR-0407 §11's rule as ADR-0409 §5 rewrites it** (ADR-0401 §3,
ADR-0407 §11, §18, ADR-0409 §5, §6:1), past label 24, gives every record the file holds
its **voices**, its say as well as its level (ADR-0407 §17, on ADR-0391 §8:1), once, in
place, at the same label ADR-0401 gave it: the step never ran on a deployed build (§18).
:func:`voiced_record` writes it and :func:`log_voices` its one event (§11:4):

- **every task, approval request and observation record, and each memory an observation
  record holds as framed, is its home's people's at normal** (§11:1, :func:`homes_said`):
  a task's or a request's home is its person, an observation record's and a framed
  memory's their own ``home`` (ADR-0383 §3). A framed memory learnt from a web page is its
  home's people's too, as the owner ruled (§21, question 3). A writer refuses any person
  but the owner (§5:4), so a record whose home gives no say a write may carry, a guest's
  or a group's, keeps what it holds;
- **a task's setting** (ADR-0368 §6:1), the voice its work carries in advance, a person at
  a strength (§2:1), is a voice of the record too, so it takes normal where it names its
  home's person; an assistant's task carries no one's and keeps it;
- **what arrived names its person at normal** (ADR-0409 §5:1, §5:5, which replace ADR-0407
  §11:2). The plan store holds no input, no message and no episode: no record it stores
  holds a :class:`~ai_assistant.core.types.RecordedChannelTrigger`, a
  :class:`~ai_assistant.core.types.JoinedInput` or a recorded message, so nothing here is
  folded again, and it holds no held notification or outbox entry. Its one arrival is a
  request's answer, its tap, an input from its tapper (ADR-0402 §2:1), which names its
  tapper at normal where it names a person, whatever level it records and where it
  records none (ADR-0377 §4:3): at weak, at none, at strong or unrecorded alike
  (:func:`tapped_at`). A tap naming no one keeps anyone's voice, as it holds it.

The marks stay stored as they are, and no effect or stop record, which carry no voice, is
read.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Final

import structlog
from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    BuiltSureness,
    LevelField,
    RecordHome,
    Say,
    SayField,
    Sureness,
    home_say,
    say_may_be_written,
)
from ai_assistant.planning._built_shapes import observation_at_base
from ai_assistant.planning._home_columns import stored_home

_log = structlog.get_logger(__name__)

__all__ = [
    "HOMES_LEVEL",
    "SAID_NAMES",
    "STORE_CODE",
    "TAPPERS_LEVEL",
    "Said",
    "SaidCounts",
    "VoicesCounts",
    "homes_said",
    "log_said",
    "log_voices",
    "said_observation",
    "said_request",
    "said_task",
    "tapped_at",
    "voiced_record",
    "weak_where",
]

#: The two names ADR-0393 §8:1 reserved beside each score, which ADR-0395 §4:1 fills: a
#: record stored before the step past label 23 carries neither.
SAID_NAMES: Final = ("say", "level")

#: The store's code in ADR-0395 §6:3's event.
STORE_CODE: Final = "plans"

#: How a level that lowers nothing is stored.
_LOWERS_NOTHING_JSON: Final = "lowers_nothing"


def weak_where(outside: bool) -> LevelField:
    """Weak where the record is marked outside, lowers nothing otherwise (§3's last row).

    The memory store's rule, restated from the ADR: ``planning`` may not import
    ``memory``.
    """
    return Sureness.WEAK if outside else LOWERS_NOTHING


@dataclass(slots=True)
class SaidCounts:
    """How many of each kind of record the upgrade gave weak and how many lowers nothing.

    ADR-0395 §6:3's counts, by kind of record: ``task``, ``request``, ``observation`` and
    ``framed`` (a memory an observation record holds as framed). Codes alone, none a name
    the log's redaction masks (``memory`` is among its key parts, so a framed memory is
    ``framed``).
    """

    weak: dict[str, int] = field(default_factory=dict)
    lowers_nothing: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, level: LevelField) -> None:
        """Count one ``kind`` given ``level``."""
        held = self.weak if level is Sureness.WEAK else self.lowers_nothing
        held[kind] = held.get(kind, 0) + 1


def log_said(counts: SaidCounts) -> None:
    """Write ADR-0395 §6:3's one event for the plan store's upgrade.

    The store, and by kind of record how many the upgrade gave weak and how many lowers
    nothing: counts and codes alone, no record's text, no person's words and no identifier
    (§6:4), in the memory store's event's shape.

    Args:
        counts: The upgrade's counts.
    """
    _log.info(
        "store_said_upgraded",
        store=STORE_CODE,
        weak=dict(sorted(counts.weak.items())),
        lowers_nothing=dict(sorted(counts.lowers_nothing.items())),
    )


def said_task(record: dict[str, Any], home: RecordHome) -> LevelField | None:
    """Write §3's last row into one stored task's blob, after its mark; its level.

    Args:
        record: The blob as stored, decoded, carrying no say or level.
        home: The task's home, the person it is for.

    Returns:
        The level written, or ``None`` where the blob is in no shape a build wrote: its
        outside-content mark not a ``bool``, or its home having no say of its people.
    """
    outside = record.get("outside_content", False)
    if type(outside) is not bool:
        return None
    level = weak_where(outside)
    return level if _said_after(record, "mark", home, level) else None


def said_request(record: dict[str, Any], home: RecordHome) -> LevelField | None:
    """Write §3's last row into one stored request's blob, after its mark; its level.

    A request carries no mark of outside content, so it lowers nothing.

    Args:
        record: The blob as stored, decoded, carrying no say or level.
        home: The request's home, the person it is for.

    Returns:
        The level written, or ``None`` where its home has no say of its people.
    """
    return LOWERS_NOTHING if _said_after(record, "mark", home, LOWERS_NOTHING) else None


def said_observation(
    record: dict[str, Any], home: RecordHome
) -> tuple[LevelField, tuple[LevelField, ...]] | None:
    """Write §3's last row into one stored observation record's blob and its framed memories.

    Each framed memory takes its home's people's say, the record's home's, after its own
    ``home``, and weak where it rests on outside content; the record its say after its
    ``placement``, and weak where any framed memory is. The memories' marks are read by
    decoding the record as the build before ADR-0417's format step did
    (:func:`~ai_assistant.planning._built_shapes.observation_at_base`), once each carries a
    say and a level.

    Args:
        record: The blob as stored, decoded, carrying no say or level, nor any framed
            memory one.
        home: The record's home.

    Returns:
        The record's level and each framed memory's, in order; or ``None`` where the blob
        is in no shape a build wrote: a framed memory already carrying either, a home
        with no say of its people, or a record that does not decode once given them.
    """
    memories = _framed_memories(record)
    if memories is None or not _said_after(record, "placement", home, LOWERS_NOTHING):
        return None
    for memory in memories:
        if any(name in memory for name in SAID_NAMES) or not _said_after(
            memory, "home", home, LOWERS_NOTHING
        ):
            return None
    try:
        # Read as the build before ADR-0417's format step read it (§8:8).
        decoded = observation_at_base(record)
    except ValueError:  # a ValidationError among them
        return None
    framed = tuple(
        weak_where(one.memory.rests_on_outside_content)
        for finding in decoded.findings
        for one in finding.framed
    )
    level = Sureness.WEAK if Sureness.WEAK in framed else LOWERS_NOTHING
    record["level"] = _json_level(level)
    for memory, one in zip(memories, framed, strict=True):
        memory["level"] = _json_level(one)
    return level, framed


def _framed_memories(record: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Each framed memory's blob an observation record's findings hold, or ``None``."""
    findings = record.get("findings", [])
    if not isinstance(findings, list):
        return None
    held: list[dict[str, Any]] = []
    for finding in findings:
        framed = finding.get("framed", []) if isinstance(finding, dict) else None
        if not isinstance(framed, list):
            return None
        for one in framed:
            memory = one.get("memory") if isinstance(one, dict) else None
            if not isinstance(memory, dict):
                return None
            held.append(memory)
    return held


def _said_after(record: dict[str, Any], after: str, home: RecordHome, level: LevelField) -> bool:
    """Write the home's people's say and ``level`` into ``record``, in place, after ``after``.

    After that member, where this build's model holds them, so a record carried
    serialises to the bytes the file holds; at the end where the record lacks it.

    Returns:
        Whether it was written: ``False`` where the home has no say of its people (a
        group's), left for the decoder to refuse.
    """
    try:
        say = home_say(home).model_dump(mode="json")
    except ValueError:
        return False
    fields = {"say": say, "level": _json_level(level)}
    held = dict(record)
    record.clear()
    for name, value in held.items():
        record[name] = value
        if name == after:
            record.update(fields)
    if after not in held:
        record.update(fields)
    return True


def _json_level(level: LevelField) -> str:
    """How a level field is stored."""
    return str(level.value) if isinstance(level, Sureness) else _LOWERS_NOTHING_JSON


#: The level ADR-0407 §11:1 gives a record its home's people's say at.
HOMES_LEVEL: Final = Sureness.NORMAL

#: The level ADR-0409 §5:5 gives an old request's tap where it names a person.
TAPPERS_LEVEL: Final = Sureness.NORMAL

#: How a stored say, level, task's setting and tap's level are read: as the store's own
#: decoder reads each, from its JSON, so a value no build wrote does not read.
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)
_SETTING: Final[TypeAdapter[Sureness]] = TypeAdapter(BuiltSureness)
_TAP_LEVEL: Final[TypeAdapter[Sureness | None]] = TypeAdapter(BuiltSureness | None)

type Said = tuple[SayField, LevelField]
"""A text's say field and level field."""


@dataclass(slots=True)
class VoicesCounts:
    """How many of each kind of record ADR-0407 §11's step changed and how many it kept.

    §11:4's counts, by kind of record: ``task``, ``request``, ``observation`` and
    ``framed`` (a memory an observation record holds as framed). A record is changed where
    its say, its level, for a task its setting, or for a request its tap's level moves
    (ADR-0409 §5:5). Codes alone, none a name the
    log's redaction masks (``memory`` is among its key parts, so a framed memory is
    ``framed``).
    """

    changed: dict[str, int] = field(default_factory=dict)
    kept: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, *, changed: bool) -> None:
        """Count one ``kind`` the step ``changed`` or kept."""
        held = self.changed if changed else self.kept
        held[kind] = held.get(kind, 0) + 1


def log_voices(counts: VoicesCounts) -> None:
    """Write ADR-0407 §11:4's one event for the plan store's step.

    The store, and by kind of record how many the step changed and how many it kept:
    counts and codes alone, no text, no identifier and no person's words, to the hub's log
    alone (ADR-0383 §11:3), in the event the memory, story, conversation and person-model
    stores write, so one count reads all five.

    Args:
        counts: The step's counts.
    """
    _log.info(
        "store_voices_upgraded",
        store=STORE_CODE,
        changed=dict(sorted(counts.changed.items())),
        kept=dict(sorted(counts.kept.items())),
    )


def homes_said(home: RecordHome) -> Said | None:
    """The voices ADR-0407 §11:1 gives a record of ``home``: its home's people at normal.

    Args:
        home: The record's home.

    Returns:
        Its home's people's say at :data:`HOMES_LEVEL`; ``None`` where the home is a
        group's, whose people no say names, or gives a say no write may carry (§5:4, a
        person the hub does not admit among them): such a record keeps what it holds.
    """
    try:
        say = home_say(home)
    except ValueError:
        return None
    if not say_may_be_written(say):
        return None
    return say, HOMES_LEVEL


def voiced_record(
    record: dict[str, Any], home: RecordHome, *, task: bool, request: bool
) -> tuple[bool, tuple[bool, ...]] | None:
    """Give one stored record, in place, the voices ADR-0407 §11 gives it (ADR-0409 §5).

    The record, and each memory an observation record's findings hold as framed, takes
    its home's people's say at normal (§11:1, :func:`homes_said`): a framed memory by its
    own home, whatever its supports, a memory learnt from a web page among them (§21,
    question 3). A task's setting, the voice its work carries in advance (ADR-0368 §6:1,
    ADR-0407 §2:1), takes normal too where it names its home's person, and an assistant's
    task, which carries no one's, keeps it. A request's answer is its tap, an input from
    its tapper (ADR-0402 §2:1): it names its tapper at normal where it names a person,
    whatever level it records and where it records none, and a tap naming no one keeps
    anyone's voice (ADR-0409 §5:5, :func:`tapped_at`). Only the say, the level, the
    setting and the tap's level are written, each in its place; the marks, the tapper and
    every other byte stay as stored.

    Args:
        record: A task's, a request's or an observation record's blob as stored, decoded,
            carrying the say and level ADR-0395's step or a write gave it.
        home: The record's home: a task's or a request's person's, an observation
            record's own.
        task: Whether the record is a task, whose setting the step reads too.
        request: Whether the record is a request, whose answer the step reads too.

    Returns:
        Whether the step changed the record, and each framed memory, in order; or
        ``None``, with nothing written, where the blob is in no shape a build at label 24
        wrote: a say, a level or a setting that does not read as one, a framed memory's
        home that does not read, or findings in no shape. A request's answer the step
        cannot read as a tap is left as stored, as the step before ADR-0409 left every
        answer, for the store's decoder to refuse on a read (ADR-0326 §5:1).
    """
    memories = _framed_memories(record)
    if memories is None:
        return None
    own = _voices(record, home)
    setting = _setting(record, home) if task else None
    tap = _tap(record) if request else None
    if own is None or (task and setting is None):
        return None
    framed: list[tuple[Said, Said]] = []
    for memory in memories:
        held = memory.get("home")
        memory_home = (
            stored_home(held.get("kind"), held.get("id"))
            if isinstance(held, dict) and set(held) == {"kind", "id"}
            else None
        )
        voices = None if memory_home is None else _voices(memory, memory_home)
        if voices is None:
            return None
        framed.append(voices)
    changed = _written(record, own)
    if setting is not None and setting[0] != setting[1]:
        record["setting_level"] = _SETTING.dump_python(setting[1], mode="json")
        changed = True
    if tap is not None and tap[0] != tap[1]:
        record["answer"]["level"] = _TAP_LEVEL.dump_python(tap[1], mode="json")
        changed = True
    return changed, tuple(
        _written(memory, voices) for memory, voices in zip(memories, framed, strict=True)
    )


def _voices(blob: dict[str, Any], home: RecordHome) -> tuple[Said, Said] | None:
    """A blob's stored say and level, and what §11:1 gives it; ``None`` where they do not read."""
    try:
        stored = (
            _SAY.validate_json(json.dumps(blob.get("say"))),
            _LEVEL.validate_json(json.dumps(blob.get("level"))),
        )
    except ValidationError:
        return None
    return stored, homes_said(home) or stored


def tapped_at(person: str | None, level: Sureness | None) -> Sureness | None:
    """The level ADR-0409 §5:5 gives an old tap naming ``person`` and recording ``level``.

    A request's answer is its tap, an input from its tapper (ADR-0402 §2:1): one naming a
    person names them at :data:`TAPPERS_LEVEL`, whatever level it records, weak, none or
    strong (§5:1), and where it records none (ADR-0377 §4:3); one naming no one keeps
    anyone's voice, at what it records.

    Args:
        person: Who the tap names, or ``None``.
        level: The level it records, or ``None`` where it records none.

    Returns:
        The level the step leaves on it.
    """
    return level if person is None else TAPPERS_LEVEL


def _tap(record: dict[str, Any]) -> tuple[Sureness | None, Sureness | None] | None:
    """A stored request's tap's level and what §5:5 gives it.

    ``None`` where the request has no answer, or one the step cannot read as a tap: an
    answer that is no object, a tapper that is no text, or a level in no stored form. Such
    an answer is left as stored, as the step before ADR-0409 §5:5 left every answer, so a
    damaged row behaves as it did: the store's decoder refuses it on a read.
    """
    answer = record.get("answer")
    if not isinstance(answer, dict):
        return None
    person = answer.get("person")
    if person is not None and type(person) is not str:
        return None
    try:
        held = _TAP_LEVEL.validate_json(json.dumps(answer.get("level")))
    except ValidationError:
        return None
    return held, tapped_at(person, held)


def _setting(record: dict[str, Any], home: RecordHome) -> tuple[Sureness, Sureness] | None:
    """A stored task's setting and what §11:1 gives it; ``None`` where it does not read.

    Normal where the task names its author's person and that person is its home's people's
    one, whose say a write may carry; kept otherwise: an assistant's task carries no one's
    voice in advance (ADR-0368 §6:1), so none is given it.
    """
    author = record.get("author_person")
    if author is not None and type(author) is not str:
        return None
    try:
        held = _SETTING.validate_json(json.dumps(record.get("setting_level")))
    except ValidationError:
        return None
    given = homes_said(home)
    if author is None or given is None or not isinstance(given[0], Say):
        return held, held
    return held, (HOMES_LEVEL if given[0].people == (author,) else held)


def _written(blob: dict[str, Any], voices: tuple[Said, Said]) -> bool:
    """Write ``voices``' second into ``blob``'s say and level, in place; whether it changed."""
    stored, given = voices
    if given == stored:
        return False
    blob["say"] = _SAY.dump_python(given[0], mode="json")
    blob["level"] = _LEVEL.dump_python(given[1], mode="json")
    return True
