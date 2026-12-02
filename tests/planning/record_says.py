"""What the plan store's step past label 23 does to a stored record's blob (ADR-0395 §4:5).

The step gives every task, request and observation record, and each memory an observation
record's findings hold as framed, §3's last row: its home's people's say, after its
``mark`` (a task, a request), its ``placement`` (an observation record) or its ``home`` (a
framed memory); and weak where it carries the outside-content mark, lowering nothing
otherwise. An effect record carries neither (§4:1). It changes nothing else. A legacy test
written before that step, which held a record to be carried with only earlier steps'
changes, holds it instead to be carried with this one too: :func:`unsaid` takes the step
back out of a blob the head left, checking it wrote exactly that, and :func:`said` puts it
into a blob the file held.

The rule is stated here from the ADR, not read from the store's upgrade, so a test using
it checks the upgrade rather than restating it.

**Every file at label 23 or below also takes the step past 24** (ADR-0407 §11:1), which
gives every record this step gave a say and a level its home's people's at normal, so
:func:`said` puts that step in after this one, and :func:`unsaid` takes it back out first
(:mod:`record_voices`): what this step gave a level is then read through the head in its
event's counts alone.
"""

from __future__ import annotations

import json
from typing import Any, Final

from record_voices import unvoiced, voiced

from ai_assistant.core.types import Memory, RecordHome, home_say

#: How each level is stored.
_WEAK: Final = "weak"
_LOWERS_NOTHING: Final = "lowers_nothing"


def _home_of(record: dict[str, Any]) -> RecordHome:
    """A blob's home: a task's or a request's person, or an observation's own."""
    if "home" in record:
        return RecordHome.model_validate(record["home"])
    return RecordHome.person(record["person"])


def _kind(record: dict[str, Any]) -> str:
    """Which record a blob is: ``task``, ``request``, ``observation`` or ``effect``."""
    if "instruction" in record:
        return "task"
    if "call" in record:
        return "request"
    return "observation" if "episode" in record else "effect"


def _framed(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Each framed memory's blob an observation's findings hold."""
    return [
        one["memory"] for finding in record.get("findings", []) for one in finding.get("framed", [])
    ]


def _outside(memory: dict[str, Any], say: object) -> bool:
    """Whether a framed memory's blob rests on outside content (ADR-0328 §7:6)."""
    held = {**memory, "say": say, "level": _LOWERS_NOTHING}
    return Memory.model_validate(held).rests_on_outside_content


def _levels(record: dict[str, Any], say: object) -> tuple[str, list[str]]:
    """The level §3's last row gives the record, and each framed memory's."""
    kind = _kind(record)
    if kind == "task":
        return (_WEAK if record.get("outside_content", False) else _LOWERS_NOTHING), []
    if kind == "request":
        return _LOWERS_NOTHING, []
    framed = [_WEAK if _outside(one, say) else _LOWERS_NOTHING for one in _framed(record)]
    return (_WEAK if _WEAK in framed else _LOWERS_NOTHING), framed


def _after(record: dict[str, Any], name: str, fields: dict[str, Any]) -> dict[str, Any]:
    """``record`` with ``fields`` put after its member ``name``."""
    held: dict[str, Any] = {}
    for key, value in record.items():
        held[key] = value
        if key == name:
            held.update(fields)
    return held


def said(record: dict[str, Any]) -> dict[str, Any]:
    """A blob a file before label 24 held, as the steps past 23 and 24 leave it (a copy)."""
    held = _copy(record)
    kind = _kind(held)
    if kind == "effect":
        return held
    say = home_say(_home_of(held)).model_dump(mode="json")
    level, framed = _levels(held, say)
    memories = _framed(held)
    for memory, one in zip(memories, framed, strict=True):
        memory_said = _after(memory, "home", {"say": say, "level": one})
        memory.clear()
        memory.update(memory_said)
    after = "placement" if kind == "observation" else "mark"
    return voiced(_after(held, after, {"say": say, "level": level}))


def unsaid(record: dict[str, Any]) -> dict[str, Any]:
    """A blob the head left, with the steps past labels 23 and 24 taken back out (a copy).

    Raises:
        AssertionError: If its say, or a framed memory's, is not its home's people's, or
            its level, or a framed memory's, not normal where its home's say may be
            written, which is what the two steps write on every such record.
    """
    if _kind(record) == "effect":
        assert "say" not in record, record
        assert "level" not in record, record
        return _copy(record)
    held = unvoiced(record)
    say = home_say(_home_of(held)).model_dump(mode="json")
    assert held.pop("say") == say, record
    for memory in _framed(held):
        assert memory.pop("say") == say, record
    return held


def _copy(record: dict[str, Any]) -> dict[str, Any]:
    """A deep copy of a decoded blob, which is JSON."""
    copied: dict[str, Any] = json.loads(json.dumps(record))
    return copied
