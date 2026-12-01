"""The plan store's upgrades of a record's say and level: ADR-0395's, then ADR-0401's.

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

**ADR-0401's** (§2, §3), past label 24, reads again the level of every record the file
holds and changes no say: the plan store holds no input, message or episode (§2:2-§2:4),
so every record it holds a level on is sure by §2:5, sure being the level that lowers
nothing (ADR-0395 §2:4): each task, each approval request, each observation record and
each memory an observation record holds as framed, "a memory whatever its supports".
:func:`sure_record` writes it, the marks stay stored as they are, and :func:`log_levels`
writes §3:2's one event. A task's ``setting_level`` (ADR-0368 §6:1) is its setting work's
sureness and an answer's tap ``level`` (ADR-0377 §4:1) the level its tap arrived by, not
a record's level, so neither is read again.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Final

import structlog
from pydantic import ValidationError

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    LevelField,
    ObservationRecord,
    RecordHome,
    Sureness,
    home_say,
)

_log = structlog.get_logger(__name__)

__all__ = [
    "SAID_NAMES",
    "STORE_CODE",
    "LevelCounts",
    "SaidCounts",
    "log_levels",
    "log_said",
    "said_observation",
    "said_request",
    "said_task",
    "sure_record",
    "weak_where",
]

#: The two names ADR-0393 §8:1 reserved beside each score, which ADR-0395 §4:1 fills: a
#: record stored before the step past label 23 carries neither.
SAID_NAMES: Final = ("say", "level")

#: The store's code in ADR-0395 §6:3's event.
STORE_CODE: Final = "plans"

#: How a level that lowers nothing is stored.
_LOWERS_NOTHING_JSON: Final = "lowers_nothing"

#: Every form a stored level field takes: a level, or lowers nothing (ADR-0395 §2:4).
_STORED_LEVELS: Final = frozenset({*(one.value for one in Sureness), _LOWERS_NOTHING_JSON})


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
    decoding the record as this build does, once each carries a say and a level.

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
        decoded = ObservationRecord.model_validate_json(json.dumps(record))
    except ValidationError:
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


@dataclass(slots=True)
class LevelCounts:
    """How many levels ADR-0401's step changed and how many it kept, by kind of record.

    §3:2's counts, by kind of record: ``task``, ``request``, ``observation`` and
    ``framed`` (a memory an observation record holds as framed). Codes alone, none a name
    the log's redaction masks.
    """

    changed: dict[str, int] = field(default_factory=dict)
    kept: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, *, changed: bool) -> None:
        """Count one ``kind`` whose level the step ``changed`` or kept."""
        held = self.changed if changed else self.kept
        held[kind] = held.get(kind, 0) + 1


def log_levels(counts: LevelCounts) -> None:
    """Write ADR-0401 §3:2's one event for the plan store's step.

    The store, and by kind of record how many levels the step changed and how many it
    kept: counts and codes alone, no text, no identifier and no person's words, in
    :func:`log_said`'s event's shape.

    Args:
        counts: The step's counts.
    """
    _log.info(
        "store_levels_upgraded",
        store=STORE_CODE,
        changed=dict(sorted(counts.changed.items())),
        kept=dict(sorted(counts.kept.items())),
    )


def sure_record(record: dict[str, Any]) -> tuple[bool, tuple[bool, ...]] | None:
    """Read again, in place, one stored record's level and each framed memory's as sure.

    ADR-0401 §2:5: a task, an approval request and an observation record are sure, and so
    is each memory an observation record's findings hold as framed, whatever its
    supports. Only the level is written, in its place; the say, the marks and every other
    byte stay as stored.

    Args:
        record: A task's, a request's or an observation record's blob as stored, decoded,
            carrying the level ADR-0395's step or a write gave it.

    Returns:
        Whether the step changed the record's level, and each framed memory's, in order;
        or ``None`` where the blob is in no shape a build at label 24 wrote: a level
        absent or in no stored form, or findings in no shape.
    """
    memories = _framed_memories(record)
    if memories is None:
        return None
    changed = _sure(record)
    framed = tuple(_sure(memory) for memory in memories)
    if changed is None or None in framed:
        return None
    return changed, tuple(one is True for one in framed)


def _sure(blob: dict[str, Any]) -> bool | None:
    """Write sure into ``blob``'s level, in place; whether it changed, or ``None``."""
    held = blob.get("level")
    if not isinstance(held, str) or held not in _STORED_LEVELS:
        return None
    blob["level"] = _LOWERS_NOTHING_JSON
    return held != _LOWERS_NOTHING_JSON
