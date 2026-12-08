"""ADR-0420 §2:1 and §2:2: ``viewers_cover``, and its laws.

``outer`` covers ``inner`` where anyone is ``outer``; never where ``inner`` is anyone and
``outer`` is not; and otherwise exactly where every identifier ``inner`` names is one
``outer`` names, so that ``viewers_meet(outer, inner) == inner``. No ``core`` function
resolves a group (§2:2), so a group is compared by its identifier alone.
"""

from __future__ import annotations

import itertools
from typing import Final

import pytest

from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    Viewers,
    viewers_cover,
    viewers_meet,
)

OWNER: Final = OWNER_PERSON_ID
OTHER: Final = "person:" + "a" * 32
SEARCH: Final = "entity:" + "b" * 32
FAMILY: Final = "group:" + "d" * 32


def _named(*names: str) -> Viewers:
    return Viewers.named(names)


_VIEWERS: Final = (
    Viewers.anyone(),
    Viewers.no_one(),
    _named(OWNER),
    _named(OWNER, SEARCH),
    _named(OWNER, FAMILY),
    _named(FAMILY, OTHER),
    _named(SEARCH),
    _named(OWNER, COMMON_PROVIDERS_GROUP_ID),
    _named(HUB_ENTITY_ID, OWNER),
)


def test_cover_is_exactly_a_meet_that_gives_back_the_inner_side() -> None:
    """§2:1's last limb, over every pair, anyone and no one among them."""
    for outer, inner in itertools.product(_VIEWERS, repeat=2):
        assert viewers_cover(outer, inner) is (viewers_meet(outer, inner) == inner)


def test_anyone_covers_every_viewers_and_only_anyone_covers_anyone() -> None:
    """§2:1's first two limbs."""
    for one in _VIEWERS:
        assert viewers_cover(Viewers.anyone(), one)
        assert viewers_cover(one, Viewers.anyone()) is one.is_anyone


def test_cover_is_reflexive_and_transitive_with_no_one_covered_by_all() -> None:
    """§2:1: a preorder by the identifiers named, no one at its foot."""
    for one in _VIEWERS:
        assert viewers_cover(one, one)
        assert viewers_cover(one, Viewers.no_one())
    for one, other, third in itertools.product(_VIEWERS, repeat=3):
        if viewers_cover(one, other) and viewers_cover(other, third):
            assert viewers_cover(one, third)


def test_wider_covers_narrower_and_not_the_other_way() -> None:
    """§2:1: every identifier the inner side names is one the outer side names."""
    assert viewers_cover(_named(OWNER, SEARCH), _named(SEARCH))
    assert not viewers_cover(_named(SEARCH), _named(OWNER, SEARCH))
    assert not viewers_cover(_named(OWNER), _named(SEARCH))
    assert not viewers_cover(Viewers.no_one(), _named(OWNER))


def test_a_group_is_read_by_its_identifier_never_resolved() -> None:
    """§2:2: the code that reads a group resolves it first; ``core`` never does."""
    assert viewers_cover(_named(OWNER, FAMILY), _named(FAMILY))
    assert not viewers_cover(_named(OWNER, FAMILY), _named(OTHER))
    assert not viewers_cover(_named(OWNER, OTHER), _named(FAMILY))
    assert not viewers_cover(_named(OWNER, SEARCH), _named(OWNER, COMMON_PROVIDERS_GROUP_ID))


@pytest.mark.parametrize(("outer", "inner"), [(OWNER, Viewers.anyone()), (Viewers.anyone(), OWNER)])
def test_cover_takes_viewers_alone(outer: object, inner: object) -> None:
    """ADR-0417 §3:6: a speaker is not viewers, on either side."""
    with pytest.raises(TypeError, match="viewers meet only viewers"):
        viewers_cover(outer, inner)  # type: ignore[arg-type]
