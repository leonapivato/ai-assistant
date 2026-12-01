"""What the plan store's step past label 22 does to a stored record's blob (ADR-0393 §4:6).

The step gives every effect, observation, task and request record its home's people as its
score, ``placement``, set by derivation with no instant, and each task and request the
person it is for as its ``mark`` (§5:4); and it respells each score an observation
record's findings carry from the word the file held (``anyone``, ``owner``) to the people
set it names, keeping its setter and instant. It changes nothing else. A legacy test
written before that step, which held a record to be carried byte for byte, holds it
instead to be carried with that alone changed: :func:`unscored` takes the step back out of
a blob the head left, checking it wrote exactly that, and :func:`scored` puts it into a
blob the file held, so a record the earlier build wrote reads as the head reads it.

**Every file at label 22 or below also takes the step past 23** (ADR-0395 §4:5), so
:func:`scored` puts that step in after this one, and :func:`unscored` takes it back out
first (:mod:`record_says`).
"""

from __future__ import annotations

import json
from typing import Any, Final

from record_says import said, unsaid

from ai_assistant.core.types import PeopleSet, RecordHome, home_people, home_score

#: The words a stored finding spelled a reach with, and the people sets they name.
_WORDS: Final[dict[str, Any]] = {
    "anyone": PeopleSet.anyone().model_dump(mode="json"),
    "owner": PeopleSet.owner().model_dump(mode="json"),
}


def _home_of(record: dict[str, Any]) -> RecordHome:
    """A blob's home: a task's or a request's person, or an effect's or an observation's."""
    if "home" in record:
        return RecordHome.model_validate(record["home"])
    return RecordHome.person(record["person"])


def _respelled(record: dict[str, Any], spell: dict[Any, Any]) -> None:
    """Respell, in place, each reach a stored observation's findings carry, by ``spell``."""
    for finding in record.get("findings", []):
        supply = finding.get("supply")
        if supply is not None:
            supply["reach"] = spell[_key(supply["reach"])]
        for one in finding.get("framed", []):
            placement = one["memory"]["placement"]
            placement["reach"] = spell[_key(placement["reach"])]


def _key(reach: Any) -> Any:
    """A reach as a key: a word as it is, a people set as its sorted items."""
    return reach if isinstance(reach, str) else tuple(sorted((k, str(v)) for k, v in reach.items()))


_SETS: Final[dict[Any, str]] = {_key(people): word for word, people in _WORDS.items()}


def scored(record: dict[str, Any]) -> dict[str, Any]:
    """A blob the file held, as the step past label 22 leaves it (a copy).

    Its home's people as its score, set by derivation with no instant; a task's and a
    request's person as its mark; and an observation's findings' words as people sets.
    """
    held = _copy(record)
    home = _home_of(held)
    held["placement"] = home_score(home, at=None).model_dump(mode="json")
    if "home" not in record:
        held["mark"] = home_people(home).model_dump(mode="json")
    _respelled(held, _WORDS)
    return said(held)


def unscored(record: dict[str, Any], *, respell: bool = True) -> dict[str, Any]:
    """A blob the head left, with the step past label 22 taken back out (a copy).

    ``respell`` false leaves an observation's findings' reaches as the people sets the
    head reads them as, for a test that compares them so.

    Raises:
        AssertionError: If its score is not its home's people, set by derivation with no
            instant, or a task's or a request's mark not the person it is for, which is
            what the step writes on every record.
    """
    held = unsaid(record)
    home = _home_of(held)
    assert held.pop("placement") == home_score(home, at=None).model_dump(mode="json"), record
    if "home" not in record:
        assert held.pop("mark") == home_people(home).model_dump(mode="json"), record
    if respell:
        _respelled(held, _SETS)
    return held


def _copy(record: dict[str, Any]) -> dict[str, Any]:
    """A deep copy of a decoded blob, which is JSON."""
    copied: dict[str, Any] = json.loads(json.dumps(record))
    return copied
