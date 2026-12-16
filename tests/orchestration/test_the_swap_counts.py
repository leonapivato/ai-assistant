"""Every count a work is shown counts only what its sight holds (ADR-0420 §6:6; ADR-0457 §2).

From the swap (ADR-0455 §2:3) a work's sight carries a ``covers`` bound from its starting
privacy, and the floor keeping no longer keeps back what a bound store returns
(ADR-0449 §5:2). A count the keeping once kept back is shown, so it must count nothing the
sight does not hold: a matter's count of changes, shown where ``standing_whole`` once gated
it, counts the pending notes the story store bound to the work's sight returns and the
pending episodes the memory store bound to the same sight returns, and nothing else
(``StoryReads``'s view, ADR-0452 §6:2).
"""

from __future__ import annotations

from itertools import count
from typing import TYPE_CHECKING, Final

import pytest
from sight_support import OWNERS_DEFAULT_CHAT
from story_support import AT, OWNER_ONLY, activation, episode, work_of
from understanding_support import bound_stores

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    MemoryWrite,
    MemoryWriteMode,
    Score,
    SightMode,
    Stamp,
    StoryActor,
    StoryNoteAuthor,
    Viewers,
)
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.phase_path import StoryReads
from ai_assistant.orchestration.story_links import StoryCandidates
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import FakeMemoryStore, FakePlanStore, FakeStoryStore
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.core.types import Sight, Sureness

pytestmark = pytest.mark.anyio

_BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
_ANYONES: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))


def _owner(level: Sureness | None = None) -> ReadSender:
    from ai_assistant.core.types import Sureness  # noqa: PLC0415

    return ReadSender.of(OWNER_PERSON_ID, level or Sureness.NORMAL)


async def _changes(starting_privacy: Viewers) -> int:
    """A matter anyone may see, with a pending note and a pending episode anyone may see and
    one of each the owner's alone: the count of changes the owner's work is shown, its work
    starting at ``starting_privacy``."""
    ids = count(1)
    stories = FakeStoryStore(
        now=lambda: AT, new_id=lambda: f"{next(ids)}", sight_mode=SightMode.WITHHOLD
    )
    memory = FakeMemoryStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    plans = FakePlanStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    stores = bound_stores(memory, stories, plans=plans)
    candidates = StoryCandidates(stores=stores, limit=5, lines=3, notes=2, episodes=2)
    reads = StoryReads(stores=stores, short_views=candidates, episodes=2)

    shared = episode("a-shared").model_copy(update={"score": _ANYONES})
    owners = episode("a-owners", placement=OWNER_ONLY)
    await memory.write_atomic(
        [MemoryWrite(record=one, mode=MemoryWriteMode.INSERT_IF_ABSENT) for one in (shared, owners)]
    )
    made = await stories.create(
        [activation("a-shared"), activation("a-owners")], actor=StoryActor.OWNER, score=_ANYONES
    )
    assert made.story_id is not None
    for text, score in (("Anyone's note.", _ANYONES), ("The owner's note.", OWNERS_STAMPS)):
        noted = await stories.append_note(
            made.story_id,
            text,
            author=StoryNoteAuthor.PLANNING,
            score=score,
            written_during="a-shared",
        )
        assert noted.refusal is None
    with work_of(_owner(), starting_privacy=starting_privacy) as work:
        sight: Sight | None = work.sight
        assert sight is not None
        view = await reads.view(made.story_id, sight=sight, audience=_BOUNDED, owner_records=True)
    assert view is not None
    return view.changes


async def test_a_matters_count_of_changes_counts_only_what_the_works_sight_holds() -> None:
    """ADR-0420 §6:6, ADR-0457 §2: an owner's work in a place set to anyone, its ``covers``
    bound anyone, holds the matter and is shown a count of two changes, the note and the
    episode anyone may see, and nothing of the owner's alone, which the stores bound to its
    sight do not return; the same work at the owner's default chat's privacy counts all
    four. The view's count is the one planning shows as ``changes_since`` wherever nothing
    of the view is kept back, which from the swap is wherever the voices' limb keeps none."""
    assert await _changes(Viewers.anyone()) == 2
    assert await _changes(OWNERS_DEFAULT_CHAT) == 4
