"""ADR-0393 §4's closing note: with every pass's posture bounded, the upgrade shows no pass less.

Every record from before the upgrade is its home's people's, set by derivation (§4:6),
and every record a work writes is scored so while §4:4 holds. A pass's posture is bounded
at each of its five beginnings (``test_owner_records_from_posture``), and a bounded
posture withholds nothing on a record's score (``test_understanding``'s
``test_a_bounded_audience_withholds_nothing``): so a scored record reaches every pass as
the record it was before reached it. ``_speakable`` reads whether the score is anyone, so
an unbounded posture, which no pass is begun with, would withhold it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from ai_assistant.core.types import PeopleSet, Placement, PlacementSetter, RecordHome
from ai_assistant.orchestration.disclosure import (
    BoundedAudienceSupply,
    UnboundedAudienceSupply,
    admitted_to_understanding,
)
from ai_assistant.testing.memories import memory

_AT: Final = datetime(2026, 11, 29, 9, 0, tzinfo=UTC)

#: A record as the upgrade leaves one: its home's people, set by derivation, untimed.
_SCORED: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)


def test_a_record_the_upgrade_scored_reaches_a_bounded_pass_as_before() -> None:
    before = memory("m1", "The user prefers window seats.")
    after = before.model_copy(update={"placement": _SCORED})
    shared = memory("m2", "The house wifi is on the router.", home=RecordHome.shared())
    bounded = BoundedAudienceSupply(speakable_attested_sources=frozenset())

    assert admitted_to_understanding(bounded, [before]) == (before,)
    assert admitted_to_understanding(bounded, [after]) == (after,)
    scored = shared.model_copy(
        update={
            "placement": Placement(
                reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_AT
            )
        }
    )
    assert admitted_to_understanding(bounded, [scored]) == (scored,)


def test_the_score_is_read_as_whether_it_is_anyone() -> None:
    """``_speakable`` reads one thing of the score: whether it is anyone (§4's note)."""
    unbounded = UnboundedAudienceSupply(speakable_attested_sources=frozenset())
    said = memory("m1", "The user prefers window seats.")

    assert admitted_to_understanding(unbounded, [said]) == (said,)
    for reach in (PeopleSet.owner(), PeopleSet.no_one()):
        narrowed = said.model_copy(
            update={"placement": Placement(reach=reach, set_by=PlacementSetter.DERIVED)}
        )
        assert admitted_to_understanding(unbounded, [narrowed]) == ()
