"""A created story is checked and scored from one read of its members (ADR-0443 §3:1).

The story the owner's command creates takes the command's own stamp together with each
member episode's score (row S9). Its members are checked and scored from one snapshot of
the memory store: an episode forgotten between a check and a second read would otherwise
pass the check and drop its score, minting the story wider than an episode it holds (the
review's adversarial 1 on tree ``992f6121c397``).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from story_surface_contract import act, episode
from test_engine_contract import _wire

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    RecordHome,
    Score,
    Stamp,
    StoryRefusal,
    StoryRefusalReason,
    Sureness,
    Viewers,
    privacy_of,
    scores_together,
)
from ai_assistant.orchestration.stories import created_story
from ai_assistant.testing import FakeMemoryStore, FakeStoryStore

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ai_assistant.core.types import MemoryRecord

_AT: Final = datetime(2026, 10, 4, 12, tzinfo=UTC)

#: The command's own stamp for anyone (ADR-0443 §3:1).
_ANYONES: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
)


class _ForgottenAfterOneRead(FakeMemoryStore):
    """The canonical store, whose episodes are forgotten once the first batch is read.

    The interleaving a concurrent forget makes: the first read finds every episode, and
    every read after it finds none.
    """

    def __init__(self) -> None:
        super().__init__(now=lambda: _AT)
        self.reads = 0

    async def get_many(self, record_ids: Sequence[str]) -> Mapping[str, MemoryRecord]:
        self.reads += 1
        found = await super().get_many(record_ids)
        if self.reads > 1:
            return {key: value for key, value in found.items() if not key.startswith("activation:")}
        return found


async def test_one_read_checks_and_scores_every_member() -> None:
    """The episode read once is the one that both passes the check and is scored."""
    memory = _ForgottenAfterOneRead()
    private = episode("a1", running=True)
    await memory.add(private)

    created = await created_story(memory, [act("a1")], _ANYONES, home=RecordHome.owners())

    assert memory.reads == 1
    assert created == scores_together(_ANYONES, private.score)
    assert isinstance(created, Score)
    assert privacy_of(created) == Viewers.named([OWNER_PERSON_ID])


async def test_a_member_not_held_or_of_another_home_is_refused_from_the_same_read() -> None:
    memory = FakeMemoryStore(now=lambda: _AT)
    await memory.add(episode("a1"))

    unknown = await created_story(
        memory, [act("a1"), act("ghost")], _ANYONES, home=RecordHome.owners()
    )
    elsewhere = await created_story(memory, [act("a1")], _ANYONES, home=RecordHome.shared())
    unjudged = await created_story(memory, [act("a1")], _ANYONES, home=None)

    assert unknown == StoryRefusal(
        reason=StoryRefusalReason.UNKNOWN_ACTIVATION, member=act("ghost")
    )
    assert elsewhere == StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME)
    assert isinstance(unjudged, Score)


async def test_the_engine_keeps_a_private_member_forgotten_after_its_check() -> None:
    """Through the production engine: the story stays as private as the member it holds."""
    memory = _ForgottenAfterOneRead()
    stories = FakeStoryStore(now=lambda: _AT)
    private = episode("a1", running=True)
    await memory.add(private)
    built = _wire(memory=memory, stories=stories)
    await built.start()
    try:
        outcome = await built.create_story([act("a1")], viewers=Viewers.anyone())
    finally:
        await built.aclose()

    assert outcome.story_id is not None, outcome
    header = await stories.header(outcome.story_id)
    assert header is not None
    assert set(private.score.stamps) <= set(header.score.stamps)
    assert privacy_of(header.score) == Viewers.named([OWNER_PERSON_ID])
