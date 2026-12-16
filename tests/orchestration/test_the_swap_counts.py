"""What a work is shown of a matter counts and shows only what its sight holds (ADR-0420 §6:6).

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
    StorySummaryDraft,
    StorySummaryLine,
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
    """ADR-0461 (in draft): a matter's count of changes, now shown where ``main`` left it
    out below the cut, counts only what the work's sight holds (ADR-0420 §6:6, ADR-0457 §2).

    An owner's work in a place set to anyone, its ``covers`` bound anyone, holds the matter
    and is shown two changes, the note and the episode anyone may see, and nothing of the
    owner's alone, which the stores bound to its sight do not return; the same work at the
    owner's default chat's privacy counts all four. The view's count is the one planning
    shows as ``changes_since`` wherever the voices' limb keeps nothing of the view."""
    assert await _changes(Viewers.anyone()) == 2
    assert await _changes(OWNERS_DEFAULT_CHAT) == 4


async def _summary_shown(starting_privacy: Viewers) -> tuple[str, tuple[str, ...], bool]:
    """A matter anyone may see whose first summary is anyone's and whose second, replacing
    it, is the owner's alone: the version, lines and withheld flag the owner's work is shown,
    its work starting at ``starting_privacy``."""
    ids = count(1)
    stories = FakeStoryStore(
        now=lambda: AT, new_id=lambda: f"{next(ids)}", sight_mode=SightMode.WITHHOLD
    )
    memory = FakeMemoryStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    plans = FakePlanStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    stores = bound_stores(memory, stories, plans=plans)
    candidates = StoryCandidates(stores=stores, limit=5, lines=3, notes=2, episodes=2)
    reads = StoryReads(stores=stores, short_views=candidates, episodes=2)
    await memory.write_atomic(
        [
            MemoryWrite(
                record=episode("a-shared").model_copy(update={"score": _ANYONES}),
                mode=MemoryWriteMode.INSERT_IF_ABSENT,
            )
        ]
    )
    made = await stories.create([activation("a-shared")], actor=StoryActor.OWNER, score=_ANYONES)
    assert made.story_id is not None
    versions: dict[int, str] = {}
    for text, score in (("Anyone's summary.", _ANYONES), ("The owner's summary.", OWNERS_STAMPS)):
        state = await stories.current_summary(made.story_id)
        assert state is not None
        written = await stories.write_summary(
            made.story_id,
            StorySummaryDraft(lines=(StorySummaryLine(text=text),), outside=False, score=score),
            as_of=state.as_of,
        )
        assert written.version is not None
        versions[written.version.version] = text
    with work_of(_owner(), starting_privacy=starting_privacy) as work:
        sight: Sight | None = work.sight
        assert sight is not None
        view = await reads.view(made.story_id, sight=sight, audience=_BOUNDED, owner_records=True)
    assert view is not None
    assert view.summary_version is not None
    return versions[view.summary_version], tuple(one.text for one in view.lines), view.withheld


async def test_row_t4b_the_newest_summary_version_the_sight_holds_is_shown() -> None:
    """ADR-0461's row T4b (in draft): an owner's work in a place set to anyone, whose
    ``covers`` bound the owner's newer summary version does not cover, is shown the newest
    version its sight holds, anyone's, as an ordinary summary, with nothing withheld and no
    trace of the newer one (the story store bound to its sight leaves it out as never
    written, ADR-0452 §2:1, §2:2). On ``main`` the owner's version was read and, below the
    cut, the summary was tagged withheld. At the owner's default chat's privacy the
    owner's version is shown. The fixture holds no note, so no note was taken in by the
    version the sight does not hold: what a bound story store makes of such a note is its
    own issue and lane, not pinned here."""
    anyones = "Anyone's summary."
    owners = "The owner's summary."
    assert await _summary_shown(Viewers.anyone()) == (anyones, (anyones,), False)
    assert await _summary_shown(OWNERS_DEFAULT_CHAT) == (owners, (owners,), False)
