"""What the plan store's step past label 24 does to a stored record's blob (ADR-0407 §11).

The step gives every task, request and observation record, and each memory an observation
record's findings hold as framed, its home's people's say at normal (§11:1): a task's and a
request's home is its person, an observation record's and a framed memory's their own
``home`` (ADR-0383 §3), and the hub's shared things' people are the owner. A home whose
say no write may carry, a guest's in this milestone (§5:4), leaves its record as it is. A
task whose author's person is its home's person carries that voice in advance at normal
(ADR-0368 §6:1, ADR-0407 §2:1); an assistant's task keeps what it holds. A request's
answer, its tap, an input from its tapper (ADR-0402 §2:1), names its tapper at normal
where it names a person, whatever level it records and where it records none, and a tap
naming no one keeps anyone's voice (ADR-0409 §5:5). It changes nothing else, and an
effect record, which carries no voice, not at all.

A legacy test written before the step, which held a record's say and level to be the ones
an earlier step gave, holds them instead to be these: :func:`voiced` puts the step into a
blob the file held, and :func:`unvoiced` takes the level it wrote back out of a blob the
head left, checking it wrote exactly that.

The rule is stated here from the ADR, not read from the store's upgrade, so a test using
it checks the upgrade rather than restating it.
"""

from __future__ import annotations

import json
from typing import Any, Final

from ai_assistant.core.types import RecordHome, home_say, say_may_be_written

#: The level §11:1 gives, as it is stored.
NORMAL: Final = "normal"


def _framed(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Each framed memory's blob an observation record's findings hold."""
    return [
        one["memory"] for finding in record.get("findings", []) for one in finding.get("framed", [])
    ]


def homes_say(blob: dict[str, Any]) -> dict[str, Any] | None:
    """The say §11:1 gives a blob, as stored; ``None`` where its home gives none a write may
    carry, so the step leaves it as it is.

    A task's or a request's home is its person's domain; an observation record's and a
    framed memory's, the ``home`` it holds.
    """
    home = (
        RecordHome.model_validate(blob["home"])
        if "home" in blob
        else RecordHome.person(blob["person"])
    )
    say = home_say(home)
    return say.model_dump(mode="json") if say_may_be_written(say) else None


def _sets_the_setting(record: dict[str, Any]) -> bool:
    """Whether the step gives a task's setting normal: a task whose author's person is its
    home's person, whose say a write may carry."""
    given = homes_say(record) if "instruction" in record else None
    return given is not None and given["people"] == [record.get("author_person")]


def _named_tap(record: dict[str, Any]) -> dict[str, Any] | None:
    """A request's answer where it names a person: the tap ADR-0409 §5:5 gives normal."""
    answer = record.get("answer") if "call" in record else None
    return answer if isinstance(answer, dict) and answer.get("person") is not None else None


def voiced(record: dict[str, Any]) -> dict[str, Any]:
    """A blob a file at label 24 held, as the step past 24 leaves it (a copy)."""
    held = _copy(record)
    if "say" not in held:
        return held
    for blob in (held, *_framed(held)):
        given = homes_say(blob)
        if given is not None:
            blob["say"] = given
            blob["level"] = NORMAL
    if _sets_the_setting(held):
        held["setting_level"] = NORMAL
    tap = _named_tap(held)
    if tap is not None:
        tap["level"] = NORMAL
    return held


def unvoiced(record: dict[str, Any]) -> dict[str, Any]:
    """A blob the head left, with every level taken out (a copy).

    The step writes normal over whatever level it found, so what it found cannot be read
    back from the blob it leaves: the level is taken out, and a test compares the rest. The
    say is left in, for the caller to check against the earlier step's, and so is a
    request's tap, checked here to name its tapper at normal where it names a person.

    Raises:
        AssertionError: If a say or a level, a task's setting, or a request's tap naming a
            person, the step writes is not its home's people's, or its tapper, at normal.
    """
    held = _copy(record)
    if "say" not in held:
        return held
    for blob in (held, *_framed(held)):
        given = homes_say(blob)
        level = blob.pop("level")
        if given is not None:
            assert (blob["say"], level) == (given, NORMAL), record
    if _sets_the_setting(held):
        assert held["setting_level"] == NORMAL, record
    tap = _named_tap(held)
    if tap is not None:
        assert tap["level"] == NORMAL, record
    return held


def _copy(record: dict[str, Any]) -> dict[str, Any]:
    """A deep copy of a decoded blob, which is JSON."""
    copied: dict[str, Any] = json.loads(json.dumps(record))
    return copied
