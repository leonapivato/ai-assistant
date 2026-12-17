"""A matter's view shows what is pending against the summary its sight holds (ADR-0452 §2:2).

#4182, pinned from the reader's side. A version the story store bound to a work's sight
does not hold is one never written (ADR-0452 §2:1, §2:2), so it took nothing in for that
work: :class:`~ai_assistant.orchestration.phase_path.StoryReads` shows a work whose sight
holds an older version and not the newest that older version as the summary, every note
and episode since it as pending, none as taken in after it was last tidied, and a count of
changes reckoned from it. Nothing the view gives tells it that a newer version exists.
"""

from __future__ import annotations

from itertools import count
from typing import TYPE_CHECKING, Final

import pytest
from story_support import AT, activation, episode, work_of
from understanding_support import bound_stores

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    InputSender,
    MemoryWrite,
    MemoryWriteMode,
    Score,
    SightMode,
    Stamp,
    StoryActor,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    Sureness,
    Viewers,
)
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.phase_path import StoryReads
from ai_assistant.orchestration.story_links import StoryCandidates
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import FakeMemoryStore, FakePlanStore, FakeStoryStore
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.orchestration.planning import PlanningStory

pytestmark = pytest.mark.anyio

_BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
_ANYONES: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
#: A work whose sight holds what anyone may see: it holds anyone's version, not the owner's.
_UNIDENTIFIED: Final = ReadSender(InputSender(speaker=UNKNOWN))
#: A work whose sight holds both versions.
_OWNER: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.NORMAL)


class _Matter:
    """A matter anyone may see: two episodes and two notes, each anyone's; anyone's summary
    took in the first of each, then one the owner's alone took in the second."""

    def __init__(self) -> None:
        ids = count(1)
        self.stories = FakeStoryStore(
            now=lambda: AT, new_id=lambda: f"{next(ids)}", sight_mode=SightMode.WITHHOLD
        )
        self.memory = FakeMemoryStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
        plans = FakePlanStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
        stores = bound_stores(self.memory, self.stories, plans=plans)
        candidates = StoryCandidates(stores=stores, limit=5, lines=3, notes=2, episodes=2)
        self.reads = StoryReads(stores=stores, short_views=candidates, episodes=2)
        self.story = ""
        self.notes: dict[str, int] = {}
        self.versions: dict[str, int] = {}

    async def seed(self) -> None:
        await self.memory.write_atomic(
            [
                MemoryWrite(
                    record=episode(name).model_copy(update={"score": _ANYONES}),
                    mode=MemoryWriteMode.INSERT_IF_ABSENT,
                )
                for name in ("a-first", "a-second")
            ]
        )
        made = await self.stories.create(
            [activation("a-first"), activation("a-second")],
            actor=StoryActor.OWNER,
            score=_ANYONES,
        )
        assert made.story_id is not None
        self.story = made.story_id
        for name in ("first", "second"):
            noted = await self.stories.append_note(
                self.story,
                f"The {name} note.",
                author=StoryNoteAuthor.PLANNING,
                score=_ANYONES,
                written_during="a-first",
            )
            assert noted.note is not None
            self.notes[name] = noted.note.note_id
        for name, score in (("first", _ANYONES), ("second", OWNERS_STAMPS)):
            state = await self.stories.current_summary(self.story)
            assert state is not None
            written = await self.stories.write_summary(
                self.story,
                StorySummaryDraft(
                    lines=(StorySummaryLine(text=f"The {name} summary."),),
                    outside=False,
                    score=score,
                    took_in_notes=(self.notes[name],),
                    took_in_episodes=(f"a-{name}",),
                ),
                as_of=state.as_of,
            )
            assert written.version is not None
            self.versions[name] = written.version.version

    async def view(self, sender: ReadSender) -> PlanningStory:
        with work_of(sender) as work:
            sight = work.sight
            assert sight is not None
            view = await self.reads.view(
                self.story, sight=sight, audience=_BOUNDED, owner_records=True
            )
        assert view is not None
        return view


async def test_a_work_holding_the_older_version_is_shown_what_came_since_it_as_pending() -> None:
    """The unidentified sender's work holds anyone's version and not the owner's: it is shown
    anyone's summary, the second note and the second episode as pending, only the first note
    as taken in, and two changes; nothing it is shown is withheld."""
    matter = _Matter()
    await matter.seed()
    view = await matter.view(_UNIDENTIFIED)
    assert view.summary_version == matter.versions["first"]
    assert [line.text for line in view.lines] == ["The first summary."]
    assert view.withheld is False
    assert [note.note_id for note in view.notes] == [matter.notes["second"]]
    assert view.older is not None
    assert [note.note_id for note in view.older] == [matter.notes["first"]]
    assert [record.id for record in view.newer] == [episode("a-second").id]
    assert view.changes == 2


async def test_a_work_holding_the_newest_version_is_shown_what_it_always_was() -> None:
    """The owner's work holds both versions: the owner's summary, both notes taken in, no
    episode newer than it, and no change."""
    matter = _Matter()
    await matter.seed()
    view = await matter.view(_OWNER)
    assert view.summary_version == matter.versions["second"]
    assert view.notes == ()
    assert view.older is not None
    assert [note.note_id for note in view.older] == [
        matter.notes["second"],
        matter.notes["first"],
    ]
    assert view.newer == ()
    assert view.changes == 0
