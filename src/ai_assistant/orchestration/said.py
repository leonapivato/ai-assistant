"""A block's say and level, and the fold a work keeps both by (ADR-0395 §5, §6:2).

ADR-0395's keeping, its §10's fifth item: no Protocol, no model and no ``core`` change
(§9). Everything here is orchestration's, and nothing here decides anything (§6:1).

**A block's say and level** (§5:3) are a :class:`Said`, decided where its people are
(:func:`~ai_assistant.orchestration.cut.said_of`, beside
:func:`~ai_assistant.orchestration.cut.people_of`): for a stored record or an input,
those recorded on it; for a view or a result code builds from records, theirs taken
together and the lowest; and §3's rows for the rest, each a constant here
(:data:`NOTHING`, :data:`FINDINGS`, :data:`UNRULED`). A reader that records a block's
people from the record it read records its say and level from the same record, as a
:class:`Recorded`.

**The fold** (§5:1, §5:4, §5:5) is :func:`folded`, over a work's steps in the order they
came: its inputs as it started, each join, each relay mark and each block of every run
that counts for it. The activation's state lists the steps
(:meth:`~ai_assistant.orchestration.activation_state.ActivationState.said_steps`); the
say and level it holds, and the event its episode's freezing writes (:func:`said_counted`),
are both read from the one fold, so the count cannot drift from the values written.

This module imports no other of orchestration's, so the readers that build the shapes a
block is rendered from may each import it.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Protocol

import structlog

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    PeopleSet,
    Say,
    Sureness,
    said_taken_together,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ai_assistant.core.types import LevelField, Placement, SayField, Sight

__all__ = [
    "FINDINGS",
    "NOTHING",
    "SAID_COUNTED",
    "UNREAD",
    "UNRULED",
    "Recorded",
    "Said",
    "SaidFold",
    "SaidKind",
    "SaidStep",
    "folded",
    "level_kind",
    "said_counted",
    "said_together",
    "say_kind",
]

_log = structlog.get_logger(__name__)

#: §6:2's event, written once when a work's episode freezes.
SAID_COUNTED: Final = "work_said_counted"


class _Carries(Protocol):
    """A record or an input that carries the say and level it was written under."""

    @property
    def say(self) -> SayField:
        """Its say, as recorded."""
        ...

    @property
    def level(self) -> LevelField:
        """Its level, as recorded."""
        ...


class _Scored(_Carries, Protocol):
    """A stored record that carries its score beside its say and level."""

    @property
    def placement(self) -> Placement:
        """Its score."""
        ...


@dataclass(frozen=True, slots=True)
class Said:
    """A block's say and level (ADR-0395 §5:3): each a value, or its form that changes none.

    Attributes:
        say: Its say, or :data:`~ai_assistant.core.types.ADDS_NO_ONE`.
        level: Its level, or :data:`~ai_assistant.core.types.LOWERS_NOTHING`.
    """

    say: SayField
    level: LevelField

    @classmethod
    def of(cls, record: _Carries) -> Said:
        """The say and level recorded on ``record`` (§3, §4): a stored record's, an input's."""
        return cls(say=record.say, level=record.level)

    def taken_with(self, other: Said) -> Said:
        """This and ``other`` taken together (ADR-0407 §5:2, :func:`said_together`)."""
        return said_together((self, other))


#: §3's row for a typed value, a value code sets and text the code ships for every work
#: alike, and §3:2's for an approval's outcome offered to the work that asked: adds no
#: one, lowers nothing (ADR-0371 §3:2, §5:2; ADR-0368 §4:1).
NOTHING: Final = Said(say=ADDS_NO_ONE, level=LOWERS_NOTHING)

#: §3's row for a digest's findings, its answer and its evidence: today's separate work
#: (ADR-0371 §4:5), adding no one and carrying weak.
FINDINGS: Final = Said(say=ADDS_NO_ONE, level=Sureness.WEAK)

#: §3's row for a source's text shown to a model by no rule of ADR-0371 §3: a stranger's
#: say at none (ADR-0371 §6:1).
UNRULED: Final = Said(say=Say.a_stranger(), level=Sureness.NONE)

#: What a reader could not read the say and level of, though the block was shown: a
#: stranger's at none, so a work is never counted as holding more than it might, as a
#: score that could not be read is no one's (ADR-0394 §2:1, §6:2).
UNREAD: Final = Said(say=Say.a_stranger(), level=Sureness.NONE)


def said_together(saids: Iterable[Said]) -> Said:
    """Every one of ``saids`` taken together: :data:`NOTHING` for none (§5:3).

    By the one fold (ADR-0407 §5:2, :func:`~ai_assistant.core.types.said_taken_together`):
    their says taken together, and the lowest of the levels of those naming a person, so
    a part holding anyone's voice alone adds a stranger and lowers no level a person is
    named at.
    """
    say, level = said_taken_together((one.say, one.level) for one in saids)
    return Said(say=say, level=level)


@dataclass(frozen=True, slots=True)
class Recorded:
    """A record's people, say and level, as the reader that read it recorded them.

    What a shape a block is rendered from carries where it holds less than the record:
    a line's message built from an episode, a place window's item, a summary's version.
    Its people are :func:`~ai_assistant.orchestration.cut.people_of`'s, and its say and
    level :func:`~ai_assistant.orchestration.cut.said_of`'s, each the record's (§5:3).

    Attributes:
        people: Who may see the record (ADR-0394 §2:1).
        said: Its say and level.
    """

    people: PeopleSet
    said: Said

    @classmethod
    def of(cls, record: _Scored) -> Recorded:
        """A stored record's score, say and level, as it is held."""
        return cls(people=record.placement.reach, said=Said.of(record))

    @classmethod
    def unread(cls) -> Recorded:
        """A record shown whose score, say and level could not be read: no one's, unread."""
        return cls(people=PeopleSet.no_one(), said=UNREAD)


# --- the fold -------------------------------------------------------------------------


class SaidKind(StrEnum):
    """The kind of what lowered a work's say or level, as §6:2's event names it.

    Closed, **added to and never renamed**. A stored record is named by its block's kind
    (:class:`~ai_assistant.orchestration.cut.BlockKind`), so its code is that kind's.
    """

    INPUT = "input"
    """One of the work's inputs, its own words: its trigger's or a joined one's, or the
    sureness an input's facts recorded when it joined."""
    FORWARDED = "forwarded"
    """Words an input's medium marks as forwarded or quoted (§3's rows for them)."""
    RELAY = "relay"
    """An input understanding marked relayed (§5:4)."""
    FINDINGS = "findings"
    """A digest's findings, shown to a later run of the work (§5:2)."""
    UNRULED = "unruled"
    """A source's text shown to a model by no rule of ADR-0371 §3."""


@dataclass(frozen=True, slots=True)
class SaidStep:
    """One step of a work's fold: what it is and its say and level.

    Attributes:
        kind: What lowered the work, should it: a :class:`SaidKind` or a block's kind.
        said: Its say and level.
    """

    kind: str
    said: Said


@dataclass(frozen=True, slots=True)
class SaidFold:
    """A work's say and level as its fold holds them, and what lowered each.

    Attributes:
        say: Its say: every step's taken together.
        level: Its level of context: the lowest of its sureness and every step naming a
            person's, none where the steps holding a voice name no person (ADR-0407 §5:2).
        say_lowered: How many steps changed the say, by kind, after the first that held one.
        level_lowered: How many steps lowered the level, by kind.
    """

    say: SayField
    level: LevelField
    say_lowered: Counter[str]
    level_lowered: Counter[str]


def folded(steps: Iterable[SaidStep], *, sureness: Sureness | None) -> SaidFold:
    """A work's say and level from its steps in order (§5:1), and what lowered each (§6:2).

    Every step and the work's sureness taken together, in one call to the one fold
    (ADR-0407 §5:2, :func:`~ai_assistant.core.types.said_taken_together`): the sureness
    is a level carrying no voice, taken in the same call as the steps naming a person,
    since a level folded first into texts naming no person is lost. So the say is every
    step's taken together, and the level the lowest of the sureness and the levels of
    the steps naming a person; a step holding anyone's voice alone adds a stranger and
    lowers no level a person is named at, and where the steps holding a voice name no
    person the level is none.

    The say starts as the first step's that holds one; each later step that changes it,
    taking in a person or a stranger it did not hold, lowered it. A step lowered the
    level where the fold with it is below the fold before it and the step names a person
    or carries no voice: a step naming no person lowers no level (§5:2), even where the
    work holds no person and so stands at none. The values do not depend on the order;
    only the counts do.

    Args:
        steps: The work's steps, in the order they came.
        sureness: The work's sureness when it started, or ``None`` with no facts recorded.

    Returns:
        The fold.
    """
    # Each distinct text once: the fold takes people as a set and levels by the lowest,
    # so a repeat changes nothing, and each step folds only the distinct texts.
    held: list[tuple[SayField, LevelField]] = []
    if sureness is not None:
        held.append((ADDS_NO_ONE, sureness))
    say, level = said_taken_together(held)
    say_lowered: Counter[str] = Counter()
    level_lowered: Counter[str] = Counter()
    for step in steps:
        text = (step.said.say, step.said.level)
        if text not in held:
            held.append(text)
        now_say, now_level = said_taken_together(held)
        if say is not ADDS_NO_ONE and now_say != say:
            say_lowered[step.kind] += 1
        if _lowered(level, now_level) and _counts_for_the_level(step.said.say):
            level_lowered[step.kind] += 1
        say, level = now_say, now_level
    return SaidFold(say=say, level=level, say_lowered=say_lowered, level_lowered=level_lowered)


def _lowered(before: LevelField, after: LevelField) -> bool:
    """Whether ``after`` is a level below ``before``, both levels."""
    return isinstance(before, Sureness) and isinstance(after, Sureness) and after < before


def _counts_for_the_level(say: SayField) -> bool:
    """Whether a text with ``say`` can lower a level: it names a person, or carries no voice."""
    return say is ADDS_NO_ONE or bool(say.people)


def say_kind(say: SayField) -> str:
    """A say's kind, as an event names it: the owner, a stranger, or both (§6:2).

    ``adds_no_one`` for a field that holds none, and ``named`` for any other say, which no
    write of this milestone carries (§2:5).
    """
    if say is ADDS_NO_ONE:
        return "adds_no_one"
    if say == Say.owner():
        return "owner"
    if say == Say.a_stranger():
        return "stranger"
    if say == Say.owner_with_a_stranger():
        return "both"
    return "named"


def level_kind(level: LevelField | None) -> str:
    """A level's code, ``lowers_nothing`` for the form that holds none, ``unset`` for none."""
    if level is None:
        return "unset"
    return "lowers_nothing" if level is LOWERS_NOTHING else level.value


def said_counted(
    fold: SaidFold, *, sureness: Sureness | None, sight: Sight | None, kinds: Iterable[str]
) -> None:
    """Write §6:2's event when a work's episode freezes: codes and numbers alone (§6:4).

    The work's kind and bounds as ADR-0383 §11:2 codes them; its say's kind; its sureness
    and its level of context (``context_level``), each by level; and how many steps
    lowered its say and how many its level, by kind, every kind named. Pairs of a kind's
    code and its count, never a mapping keyed by kind: the hub log's redaction masks every
    value under a key naming a message or a memory, a count included, so a kind is
    carried as a value. No record's text, no person's words and no identifier, and to
    the hub's log alone. No key is one the hub's log chain owns: ``add_log_level`` writes
    ``level`` over whatever an event carries there, so the work's level is
    ``context_level``.

    Args:
        fold: The work's fold as it stands at the freeze.
        sureness: The work's sureness when it started, or ``None`` with no facts recorded.
        sight: The work's sight, whose kind and bounds the event codes; ``None`` for none.
        kinds: Every kind the counts name, in order.
    """
    named = tuple(kinds)
    _log.info(
        SAID_COUNTED,
        reader="unset" if sight is None else sight.reader.value,
        bounds=[] if sight is None else list(sight.codes),
        say=say_kind(fold.say),
        sureness=level_kind(sureness),
        context_level=level_kind(fold.level),
        say_lowered=tuple((kind, fold.say_lowered.get(kind, 0)) for kind in named),
        level_lowered=tuple((kind, fold.level_lowered.get(kind, 0)) for kind in named),
    )
