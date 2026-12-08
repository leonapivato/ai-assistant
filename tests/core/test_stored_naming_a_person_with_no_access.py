"""What a write may store once a person other than the owner may be named (ADR-0429 §5).

From lane PN, :func:`stamp_may_be_stored` admits viewers naming a person other than the
owner, a stamp's viewers among them, and still refuses a stamp whose speaker is a person
other than the owner (§5:1); :func:`people_set_may_be_written` admits a people set naming
any person (§5:2), and ``say_may_be_written`` and ``home_may_be_written`` refuse as built.

The widening is the lane's one risk, since every store judges its writes by these two
functions, so each is pinned on two sides here. **What it changes nothing for**: every value
that names no person other than the owner is judged as it was on ``main`` before PN, each
value's outcome there written down beside it rather than computed. **What it admits, and
what it still refuses**: each value naming another person, by name.
"""

from __future__ import annotations

from typing import Final

import pytest

from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    PeopleSet,
    PeopleSetKind,
    RecordHome,
    Say,
    Score,
    Stamp,
    Sureness,
    Viewers,
    ViewersKind,
    home_may_be_written,
    people_set_may_be_written,
    say_may_be_written,
    score_may_be_stored,
    stamp_may_be_stored,
)

#: A person other than the owner, as one ``create_person`` makes (ADR-0429 §3:1).
ROBIN: Final = "person:" + "a" * 32
#: A second, so a set may name two.
ALEX: Final = "person:" + "b" * 32
ENTITY: Final = "entity:" + "e" * 32
GROUP: Final = "group:" + "f" * 32


def _named(*names: str) -> Viewers:
    return Viewers.named(names)


# --- what it changes nothing for: every value naming no other person ---------------------

#: People sets naming no person but the owner, each with ``main``'s outcome before PN.
_PEOPLE_AS_BEFORE: Final = [
    pytest.param(PeopleSet.anyone(), True, id="anyone"),
    pytest.param(PeopleSet.owner(), True, id="the-owner"),
    pytest.param(PeopleSet.no_one(), True, id="no-one"),
    pytest.param(PeopleSet.named(groups=(GROUP,)), False, id="a-group"),
    pytest.param(
        PeopleSet.named(people=(OWNER_PERSON_ID,), groups=(GROUP,)), False, id="owner-and-group"
    ),
    pytest.param(PeopleSet.named(people=(f" {OWNER_PERSON_ID}",)), False, id="spaced"),
    pytest.param(PeopleSet.named(people=(ENTITY,)), False, id="an-entity-as-a-person"),
    pytest.param(
        PeopleSet.model_construct(kind=PeopleSetKind.ANYONE, people=(OWNER_PERSON_ID,), groups=()),
        False,
        id="anyone-naming",
    ),
    pytest.param(
        PeopleSet.model_construct(kind=PeopleSetKind.NAMED, people=[OWNER_PERSON_ID], groups=()),
        False,
        id="a-list",
    ),
    pytest.param(
        PeopleSet.model_construct(kind="named", people=(OWNER_PERSON_ID,), groups=()),
        False,
        id="bare-kind",
    ),
    pytest.param(
        PeopleSet.model_construct(
            kind=PeopleSetKind.NAMED, people=(OWNER_PERSON_ID, OWNER_PERSON_ID), groups=()
        ),
        False,
        id="the-owner-twice",
    ),
    pytest.param(Viewers.named((OWNER_PERSON_ID,)), False, id="viewers-for-a-set"),
]


@pytest.mark.parametrize(("people", "before"), _PEOPLE_AS_BEFORE)
def test_a_people_set_naming_no_other_person_is_judged_as_before(
    people: object, *, before: bool
) -> None:
    assert people_set_may_be_written(people) is before  # type: ignore[arg-type]  # values of another type among them


#: Viewers and stamps naming no person but the owner, each with ``main``'s outcome.
_STORED_AS_BEFORE: Final = [
    pytest.param(Viewers.anyone(), True, id="anyone"),
    pytest.param(Viewers.no_one(), True, id="no-one"),
    pytest.param(_named(OWNER_PERSON_ID), True, id="the-owner"),
    pytest.param(_named(OWNER_PERSON_ID, ENTITY, GROUP, HUB_ENTITY_ID), True, id="all-kinds"),
    pytest.param(_named(COMMON_PROVIDERS_GROUP_ID), True, id="the-providers"),
    pytest.param(
        Stamp(speaker=OWNER_PERSON_ID, viewers=_named(OWNER_PERSON_ID), sureness=Sureness.NORMAL),
        True,
        id="the-owners-stamp",
    ),
    pytest.param(
        Stamp(speaker=ENTITY, viewers=_named(ENTITY, OWNER_PERSON_ID), sureness=Sureness.WEAK),
        True,
        id="an-entitys-stamp",
    ),
    pytest.param(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()), True, id="unknowns-stamp"),
    pytest.param(
        Viewers.model_construct(kind=ViewersKind.ANYONE, names=(OWNER_PERSON_ID,)),
        False,
        id="anyone-naming",
    ),
    pytest.param(
        Viewers.model_construct(kind=ViewersKind.NAMED, names=[OWNER_PERSON_ID]),
        False,
        id="a-list",
    ),
    pytest.param(
        Viewers.model_construct(kind=ViewersKind.NAMED, names=(ANYONE_GROUP_ID,)),
        False,
        id="the-anyone-group",
    ),
    pytest.param(
        Viewers.model_construct(kind=ViewersKind.NAMED, names=(OWNER_PERSON_ID, ENTITY)),
        False,
        id="out-of-order",
    ),
    pytest.param(
        Stamp.model_construct(
            speaker=OWNER_PERSON_ID,
            viewers=_named(OWNER_PERSON_ID, GROUP),
            sureness=Sureness.NORMAL,
        ),
        False,
        id="a-stamp-naming-a-group",
    ),
    pytest.param(
        Stamp.model_construct(
            speaker=OWNER_PERSON_ID, viewers=_named(OWNER_PERSON_ID), sureness=Sureness.STRONG
        ),
        False,
        id="a-stamp-at-strong",
    ),
    pytest.param(PeopleSet.owner(), False, id="a-people-set"),
]


@pytest.mark.parametrize(("value", "before"), _STORED_AS_BEFORE)
def test_viewers_or_a_stamp_naming_no_other_person_is_judged_as_before(
    value: object, *, before: bool
) -> None:
    assert stamp_may_be_stored(value) is before  # type: ignore[arg-type]  # values of another type among them


# --- what it admits (§5:1, §5:2) -------------------------------------------------------


@pytest.mark.parametrize(
    "people",
    [
        PeopleSet.named(people=(ROBIN,)),
        PeopleSet.named(people=(OWNER_PERSON_ID, ROBIN)),
        PeopleSet.named(people=(ROBIN, ALEX)),
    ],
    ids=["another-person", "the-owner-and-another", "two-others"],
)
def test_a_people_set_naming_another_person_may_be_written(people: PeopleSet) -> None:
    """§5:2: a people set naming any person, as §5:1 admits viewers."""
    assert people_set_may_be_written(people)


@pytest.mark.parametrize(
    "value",
    [
        _named(ROBIN),
        _named(OWNER_PERSON_ID, ROBIN, ENTITY, GROUP),
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=_named(OWNER_PERSON_ID, ROBIN),
            sureness=Sureness.NORMAL,
        ),
        Stamp(speaker=ENTITY, viewers=_named(ENTITY, ROBIN), sureness=Sureness.WEAK),
        Stamp(speaker=UNKNOWN, viewers=_named(ROBIN)),
        Stamp(
            speaker=HUB_ENTITY_ID, viewers=_named(ROBIN, HUB_ENTITY_ID), sureness=Sureness.NORMAL
        ),
    ],
    ids=[
        "viewers",
        "viewers-of-every-kind",
        "the-owners-stamp",
        "an-entitys-stamp",
        "unknowns-stamp",
        "the-hubs-stamp",
    ],
)
def test_viewers_naming_another_person_may_be_stored(value: Stamp | Viewers) -> None:
    """§5:1: viewers naming a person other than the owner, a stamp's among them."""
    assert stamp_may_be_stored(value)


# --- what it still refuses -------------------------------------------------------------


@pytest.mark.parametrize(
    "stamp",
    [
        Stamp(speaker=ROBIN, viewers=Viewers.anyone(), sureness=Sureness.NORMAL),
        Stamp(speaker=ROBIN, viewers=_named(ROBIN), sureness=Sureness.WEAK),
        Stamp(speaker=ROBIN, viewers=_named(OWNER_PERSON_ID, ROBIN), sureness=Sureness.NORMAL),
    ],
    ids=["at-anyone", "naming-them", "naming-the-owner-too"],
)
def test_a_stamp_another_person_speaks_is_refused(stamp: Stamp) -> None:
    """§5:1: until a later decision gives such a person a voice; a score holding it too."""
    assert not stamp_may_be_stored(stamp)
    assert not score_may_be_stored(Score.of(stamp))


def test_a_people_set_naming_another_person_and_a_group_is_refused() -> None:
    """§5:2 lifts the person limb alone (§11's row on ADR-0417 §10:3)."""
    assert not people_set_may_be_written(PeopleSet.named(people=(ROBIN,), groups=(GROUP,)))


def test_a_say_and_a_home_naming_another_person_are_refused_as_built() -> None:
    """§5:2: ``say_may_be_written`` and ``home_may_be_written`` refuse as built."""
    assert not say_may_be_written(Say(people=(ROBIN,)))
    assert not say_may_be_written(Say(people=(OWNER_PERSON_ID, ROBIN)))
    assert not home_may_be_written(RecordHome.person(ROBIN))
