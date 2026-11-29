"""A score for the tests to hand a write that mints a record (ADR-0393 §4:2).

Every member of the story, the conversation and the plan stores that mints a record takes
its score as a required field or input, with no default, so a test writing one must say
which; and a task and a request their mark (§5:4), which :data:`OWNERS_MARK` is. This
is the one most writes of this milestone carry: a record a work writes is scored for its
home's people while ADR-0393 §4:4 holds, and every home this milestone admits has the owner
as its people (§1:2, ADR-0369 §7:1), set by a write's rule and so ``DERIVED`` (§4:1), at
the instant the canonical fakes' clocks read. A test about which score a write carries
builds its own.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from ai_assistant.core.types import PeopleSet, Placement, PlacementSetter

__all__ = ["OWNERS_MARK", "OWNERS_SCORE"]

#: The owner's people, set by a write's rule at the fakes' instant.
OWNERS_SCORE: Final = Placement(
    reach=PeopleSet.owner(),
    set_by=PlacementSetter.DERIVED,
    set_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC),
)

#: The owner's people, as the mark a task or a request carries while ADR-0393 §4:4 holds
#: (§5:4): its home's people.
OWNERS_MARK: Final = PeopleSet.owner()
