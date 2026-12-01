"""Shapes a block is rendered from, built from people alone, for the cut's tests.

A test of a block's people builds the shape a reader records them in with a say and level
that change nothing (ADR-0395 §2:4), so what it asserts of people is all it asserts.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ai_assistant.orchestration.cut import BuiltFrom
from ai_assistant.orchestration.said import NOTHING, Recorded

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ai_assistant.core.types import PeopleSet


def scored(people: PeopleSet) -> Recorded:
    """A record of ``people``, adding no one and lowering nothing."""
    return Recorded(people=people, said=NOTHING)


def parts(*people: PeopleSet) -> tuple[Recorded, ...]:
    """Records of each of ``people``, adding no one and lowering nothing."""
    return tuple(scored(one) for one in people)


def built(*people: PeopleSet) -> BuiltFrom:
    """A view built from records of each of ``people``."""
    return BuiltFrom(parts(*people))


def people_in(held: Iterable[Recorded]) -> tuple[PeopleSet, ...]:
    """The people of each record of ``held``, in order."""
    return tuple(one.people for one in held)
