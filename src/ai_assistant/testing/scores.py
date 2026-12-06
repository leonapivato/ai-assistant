"""A score for the tests to hand a write that mints a record (ADR-0393 §4:2).

Every member of the story, the conversation and the plan stores that mints a record takes
its score as a required field or input, with no default, so a test writing one must say
which; and a task and a request their mark (§5:4), which :data:`OWNERS_MARK` is. This
is the one most writes of this milestone carry: a record a work writes is scored for its
home's people while ADR-0393 §4:4 holds, and every home this milestone admits has the owner
as its people (§1:2, ADR-0369 §7:1), set by a write's rule and so ``DERIVED`` (§4:1), at
the instant the canonical fakes' clocks read. A test about which score a write carries
builds its own.

:data:`OWNERS_SAY` is the say most writes of the memory store carry in a test, the owner's
(ADR-0395 §3), beside :data:`~ai_assistant.core.types.LOWERS_NOTHING` as their level; a
test about which say or level a write carries builds its own.

:data:`OWNERS_STAMPS` is the score a store moved by ADR-0417's format step takes in a test
where it took those three before: the owner's stamp, the owner its viewers, at ``normal``,
which is what §9's conversion makes of :data:`OWNERS_SAY`, ``LOWERS_NOTHING`` and
:data:`OWNERS_SCORE`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    PeopleSet,
    Placement,
    PlacementSetter,
    Say,
    Score,
    Stamp,
    Sureness,
    Viewers,
    said_taken_together,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ai_assistant.core.types import LevelField, RecordedInputMessage, SayField

__all__ = [
    "OWNERS_MARK",
    "OWNERS_SAY",
    "OWNERS_SCORE",
    "OWNERS_STAMPS",
    "messages_level",
    "messages_say",
]

#: The owner's people, set by a write's rule at the fakes' instant.
OWNERS_SCORE: Final = Placement(
    reach=PeopleSet.owner(),
    set_by=PlacementSetter.DERIVED,
    set_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC),
)

#: The owner's people, as the mark a task or a request carries while ADR-0393 §4:4 holds
#: (§5:4): its home's people.
OWNERS_MARK: Final = PeopleSet.owner()

#: The owner's say (ADR-0395 §2:1): what a record the owner's words or the owner's own act
#: wrote carries.
OWNERS_SAY: Final = Say.owner()

#: The owner's stamp as a score (ADR-0417 §4): what a record the owner's own act writes
#: carries from the format step on, in a test.
OWNERS_STAMPS: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID,
        viewers=Viewers.named((OWNER_PERSON_ID,)),
        sureness=Sureness.NORMAL,
    )
)


def messages_say(messages: Iterable[RecordedInputMessage]) -> SayField:
    """An input's say as its recorded messages give it (ADR-0395 §3:3): theirs together."""
    return said_taken_together((one.say, one.level) for one in messages)[0]


def messages_level(messages: Iterable[RecordedInputMessage]) -> LevelField:
    """An input's level as its recorded messages give it (ADR-0395 §3:3, ADR-0407 §5:2).

    The lowest of the levels of the messages naming a person
    (:func:`~ai_assistant.core.types.said_taken_together`).
    """
    return said_taken_together((one.say, one.level) for one in messages)[1]
