"""The plan store's records as the build before ADR-0417's format step stored them.

ADR-0417 §8:8 keeps every earlier upgrade doing what it did, and the format step that
follows drops what they carried. Two of those steps read a stored record through its type
rather than as JSON alone: the retirement of the cascade records reads and writes back the
scheduled tasks (ADR-0352 §2:6), and the says' step reads each observation record to find
its framed memories' marks (ADR-0395 §4:5). From the format step those types store a score
in place of their built fields (§6's plans rows), so they no longer read what those steps
upgrade.

This module is **a frozen private copy of the base build's shape** (``0fbb79a5e``) for
exactly those reads: each moved type's built fields, by the type that build held them as,
in the order it stored them (:data:`TASK_BUILT_FIELDS`, :data:`OBSERVATION_BUILT_FIELDS`,
:data:`FINDING_BUILT_FIELDS`). A record is read by setting those fields aside, judging each
by its base type, and reading the rest through the live type, whose every other field and
rule is the base build's; and a task is written back with them where that build wrote
them, so the steps convert and refuse exactly as they did. Nothing else reads it, and it is
removed with the steps that read it.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

import pydantic_core
from pydantic import TypeAdapter

from ai_assistant.core.types import (
    HUB_STAMP,
    LevelField,
    ObservationRecord,
    PeopleSet,
    Placement,
    RecordHome,
    SayField,
    ScheduledTask,
    Score,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

__all__ = [
    "FINDING_BUILT_FIELDS",
    "OBSERVATION_BUILT_FIELDS",
    "TASK_BUILT_FIELDS",
    "observation_at_base",
    "task_at_base",
    "task_text_at_base",
]

#: A scheduled task's built fields as the base build stored them, each by its type, in
#: its order, after :data:`_TASK_FIELDS_BEFORE`.
TASK_BUILT_FIELDS: Final[Mapping[str, TypeAdapter[Any]]] = {
    "placement": TypeAdapter(Placement),
    "mark": TypeAdapter(PeopleSet),
    "say": TypeAdapter(SayField),
    "level": TypeAdapter(LevelField),
}

#: The stored field a task's built fields followed.
_TASK_FIELDS_BEFORE: Final = "setting_connection"

#: An observation record's built fields as the base build stored them, each by its type.
OBSERVATION_BUILT_FIELDS: Final[Mapping[str, TypeAdapter[Any]]] = {
    "home": TypeAdapter(RecordHome),
    "placement": TypeAdapter(Placement),
    "say": TypeAdapter(SayField),
    "level": TypeAdapter(LevelField),
}

#: A finding's built field as the base build stored it, by its type; it had a default.
FINDING_BUILT_FIELDS: Final[Mapping[str, TypeAdapter[Any]]] = {
    "supply": TypeAdapter(Placement | None),
}

#: A framed memory's built fields as the base build stored them in a finding, each by its
#: type (ADR-0417 §6's ``Memory`` row); its relevance was stored under ``score``.
MEMORY_BUILT_FIELDS: Final[Mapping[str, TypeAdapter[Any]]] = {
    "home": TypeAdapter(RecordHome),
    "placement": TypeAdapter(Placement),
    "say": TypeAdapter(SayField),
    "level": TypeAdapter(LevelField),
}

#: The score a record read here is given in place of its built fields, as its JSON: read
#: for nothing, since the steps read the record's other fields alone.
_READ_FOR_NOTHING: Final = Score.of(HUB_STAMP).model_dump(mode="json")


def _set_aside(
    record: Mapping[str, Any], built: Mapping[str, TypeAdapter[Any]], *, required: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    """``record``'s other fields, and its built fields judged by their base types.

    Raises:
        ValueError: If a built field is missing where the base build required it, or is
            no value of its type (a ``ValidationError`` among them), or ``record`` already
            holds a score, which the base build never stored.
    """
    if "score" in record:
        msg = "a record the base build stored holds no score"
        raise ValueError(msg)
    held = {name: value for name, value in record.items() if name not in built}
    parts: dict[str, Any] = {}
    for name, adapter in built.items():
        if name in record:
            parts[name] = adapter.validate_json(json.dumps(record[name]))
        elif required:
            msg = f"a record the base build stored holds its {name}"
            raise ValueError(msg)
    return held, parts


#: A task's fields that said who set it before ADR-0418 §5 stored its requesters in their
#: place, in the order the base build stored them after its ``id``. A step reads such a task
#: with them set aside and requesters derived as ADR-0418 §5:9 derives them, and writes
#: them back where they stood (§5:5, §5:7).
_TASK_SETTER_FIELDS: Final = ("person", "author", "author_person", "setting_level")


#: Where :func:`task_at_base` keeps a task's setter fields among its built parts.
_SETTER_PARTS: Final = "_setter"


def _setter_aside(held: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """``held`` with its setter fields set aside and its requesters derived (§5:9)."""
    setter: dict[str, Any] = {name: held.pop(name) for name in _TASK_SETTER_FIELDS if name in held}
    if "requesters" not in held:
        person = setter.get("author_person")
        held["requesters"] = (
            [person]
            if setter.get("author") == "person" and isinstance(person, str)
            else ["unknown"]
        )
    return held, setter


def task_at_base(record: Mapping[str, Any]) -> tuple[ScheduledTask, dict[str, Any]]:
    """A task's stored blob read as the base build read it, and its built fields.

    Args:
        record: The blob, decoded from its JSON.

    Returns:
        The task through the live type, its score read for nothing, and its built fields
        as their base types read them.

    Raises:
        ValueError: If the blob is no task the base build read (a ``ValidationError``
            among them).
    """
    held, parts = _set_aside(record, TASK_BUILT_FIELDS, required=True)
    held, setter = _setter_aside(held)
    parts[_SETTER_PARTS] = setter
    task = ScheduledTask.model_validate_json(json.dumps({**held, "score": _READ_FOR_NOTHING}))
    return task, parts


def task_text_at_base(task: ScheduledTask, parts: Mapping[str, Any]) -> str:
    """A task's blob as the base build wrote it: ``task``'s fields and its built ``parts``.

    Each field in the base build's order, by the same serializer as that build's
    ``model_dump_json``, so the step writes back the bytes it wrote.

    Args:
        task: The task as a step decided it.
        parts: Its built fields, as :func:`task_at_base` read them.

    Returns:
        The blob's text.
    """
    written: dict[str, Any] = {}
    setter: Mapping[str, Any] = parts.get(_SETTER_PARTS, {})
    for name, value in task.model_dump(mode="json").items():
        if name in {"score", "requesters"}:
            continue
        written[name] = value
        if name == "id":
            written.update(setter)
        if name == _TASK_FIELDS_BEFORE:
            for built, adapter in TASK_BUILT_FIELDS.items():
                written[built] = adapter.dump_python(parts[built], mode="json")
    return pydantic_core.to_json(written).decode()


def observation_at_base(record: Mapping[str, Any]) -> ObservationRecord:
    """An observation record's stored blob read as the base build read it.

    Its built fields and each finding's are judged by their base types and set aside;
    the rest is read through the live types, whose other fields and rules are the base
    build's.

    Args:
        record: The blob, decoded from its JSON.

    Returns:
        The record, its scores read for nothing.

    Raises:
        ValueError: If the blob is no record the base build read (a ``ValidationError``
            among them).
    """
    held, _ = _set_aside(record, OBSERVATION_BUILT_FIELDS, required=True)
    findings = held.get("findings", [])
    if isinstance(findings, list):
        read: list[object] = []
        for finding in findings:
            if isinstance(finding, dict):
                kept, _ = _set_aside(finding, FINDING_BUILT_FIELDS, required=False)
                kept = _framed_at_base(kept)
                finding = {**kept, "score": _READ_FOR_NOTHING}  # noqa: PLW2901 — the finding as read
            read.append(finding)
        held["findings"] = read
    return ObservationRecord.model_validate_json(json.dumps({**held, "score": _READ_FOR_NOTHING}))


def _framed_at_base(finding: dict[str, Any]) -> dict[str, Any]:
    """``finding`` with each framed memory read as the base build stored it.

    A framed memory's built fields are judged by their base types and set aside, its
    relevance, stored under ``score`` at the base, moved to ``relevance``, and it is given
    the score read for nothing (ADR-0417 §6's ``Memory`` row, §9:1). Each is required, as
    the base build's ``Memory`` required each with no default (ADR-0326 §5:1, ADR-0417
    §8:8): its legacy withheld mark never stood in for a framed memory's ``placement``
    there, since a ``Memory`` refuses the ``provenance`` that mark is carried in.

    Raises:
        ValueError: If a framed memory's built field is missing or no value of its base
            type.
    """
    framed = finding.get("framed")
    if not isinstance(framed, list):
        return finding
    read: list[object] = []
    for one in framed:
        memory = one.get("memory") if isinstance(one, dict) else None
        if isinstance(one, dict) and isinstance(memory, dict):
            relevance = {"relevance": memory["score"]} if "score" in memory else {}
            unscored = {name: value for name, value in memory.items() if name != "score"}
            kept, _ = _set_aside(unscored, MEMORY_BUILT_FIELDS, required=True)
            one = {**one, "memory": {**kept, **relevance, "score": _READ_FOR_NOTHING}}  # noqa: PLW2901 — the framed memory as read
        read.append(one)
    return {**finding, "framed": read}
