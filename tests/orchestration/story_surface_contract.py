"""Shared story surface obligations from ADR-0289 §4 and ADR-0300 §8.

Run through the engine, the canonical fake engine and the wire client, each over an
injected memory store the suite seeds episodes into, so the existence check, the
resolved view and the payload fit are held to one answer on every implementation.
What the story store itself owes is ``tests/memory/story_store_contract.py``'s; this
suite asserts what the engine adds: the actor ``owner`` and no trigger on every
write, the activation check on create and link only, the view's resolution of
activation and story members, and the reads' pages fitting the payload limit; and,
for ADR-0300 §8's story commands, the owner's summary as ADR-0303 §10:2 shapes it and §3
withholds it, where
the matter stands for the owner, the owner's note, a move that checks no activation,
and a split or a move that carries exactly the notes it names (§10:1); and ADR-0304
§9's move of notes alone, logged on both stories as the owner's, refused ``no_notes``
where the story moved from holds none it names.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.core.errors import OversizedValueError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelContext,
    ChannelIdentity,
    ControllerRule,
    EpisodeProcessingRecord,
    EpisodicMemory,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecordedChannelTrigger,
    RecordedTextInput,
    RecordHome,
    Say,
    StoryActor,
    StoryChange,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    StoryRefusalReason,
    StoryRelation,
    StorySummaryDraft,
    StorySummaryLine,
    StorySummaryRefusalReason,
    StorySummaryViewNote,
    Sureness,
    UnderstandingOmission,
    Viewers,
    converted_score,
    said_score,
)
from ai_assistant.orchestration.payloads import canonical_payload
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.parties import (
    UNIDENTIFIED_WORDS,
)
from ai_assistant.testing.scores import message_score, with_its_parts

if TYPE_CHECKING:
    from ai_assistant.core.protocols import AssistantEngine, StoryStore
    from ai_assistant.testing import FakeMemoryStore


#: The viewers each command here names: the owner alone (ADR-0443 §5:1, §6:2).
ONLY_YOU: Final = Viewers.named([OWNER_PERSON_ID])
#: The payload limit every subject is built at: small enough that a page of a few
#: resolved members does not fit, so the fit is exercised rather than assumed.
STORY_LIMIT = 2048

#: The instant the injected stores read.
STORY_SURFACE_AT = datetime(2026, 10, 4, 12, tzinfo=UTC)

_CHANNEL = ChannelIdentity(channel_type="informational_event", instance_id="source")


@dataclass(frozen=True)
class StorySurfaceSubject:
    """An engine, the memory store its activation checks read, and its story store.

    The story store is the one the engine answers from, handed to the suite so it can
    write what no command writes: planning's notes and a tidy-up's summary.
    """

    engine: AssistantEngine
    memory: FakeMemoryStore
    stories: StoryStore


def episode(activation_id: str, *, running: bool = False) -> EpisodicMemory:
    """The episode at ``activation:<activation_id>``, frozen or still open."""
    at = STORY_SURFACE_AT
    return with_its_parts(
        EpisodicMemory(
            score=message_score(
                home=RecordHome.owners(),
                placement=Placement(
                    reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=at
                )
                if running
                else Placement(),
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            id=f"activation:{activation_id}",
            content="",
            occurred_at=at,
            provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=at),
            processing_record=EpisodeProcessingRecord(
                requesters=(UNKNOWN,),
                activation_id=activation_id,
                started_at=at,
                ended_at=None if running else at,
                trigger=RecordedChannelTrigger(
                    target=_CHANNEL,
                    channel=_CHANNEL,
                    payload=RecordedTextInput(text="input"),
                    context=ChannelContext(),
                    reply=None,
                    parties=UNIDENTIFIED_WORDS,
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
                status=None if running else ProcessingStatus.FAILED,
                reason=None if running else ProcessingReason.PROCESSING_FAILED,
                understanding_omitted=None if running else UnderstandingOmission.NOT_REACHED,
                stages=() if running else ended_pass(at, ControllerRule.STAGE_FAILED),
            ),
        )
    )


def act(activation_id: str) -> StoryMember:
    return StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation_id)


def sub(story_id: str) -> StoryMember:
    return StoryMember(kind=StoryMemberKind.STORY, id=story_id)


async def _seeded(subject: StorySurfaceSubject, *activation_ids: str) -> None:
    for activation_id in activation_ids:
        await subject.memory.add(episode(activation_id))


async def _created(subject: StorySurfaceSubject, *members: StoryMember) -> str:
    outcome = await subject.engine.create_story(members, viewers=ONLY_YOU)
    assert outcome.refusal is None, outcome
    assert outcome.story_id is not None
    return outcome.story_id


class StorySurfaceContract:
    """The nine story methods, through every ``AssistantEngine`` implementation."""

    @pytest.fixture
    def story_surface(self) -> StorySurfaceSubject:
        """Override: an implementation at ``STORY_LIMIT`` over a seedable memory store."""
        raise NotImplementedError

    async def test_a_story_the_owner_creates_or_splits_off_is_in_the_owners_domain(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """ADR-0383 §4:5, ADR-0386 §2:3: the owner's act outside a work, and a split's
        new story takes the home of the story it is split from."""
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        story_id = await _created(subject, act("a1"), act("a2"))
        split = await subject.engine.split_story(story_id, [act("a2")], viewers=ONLY_YOU)
        assert split.story_id is not None
        made = await subject.engine.story(story_id)
        split_off = await subject.engine.story(split.story_id)
        assert made is not None
        assert split_off is not None
        assert made.story.home == split_off.story.home == RecordHome.owners()

    async def test_a_created_story_resolves_its_members(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """Activation members resolve to their episodes; the write is the owner's."""
        subject = story_surface
        await _seeded(subject, "a1")
        await subject.memory.add(episode("running", running=True))
        story_id = await _created(subject, act("a1"), act("running"))
        view = await subject.engine.story(story_id)
        assert view is not None
        assert view.story.story_id == story_id
        assert view.member_count == 2
        assert [m.member for m in view.members] == [act("a1"), act("running")]
        first, second = view.members
        assert first.episode is not None
        assert first.episode.position.episode_id == "activation:a1"
        assert first.episode.status is ProcessingStatus.FAILED
        assert not first.forgotten
        assert second.episode is not None
        assert second.episode.status is None  # an open episode: its activation runs on
        assert all(m.actor is StoryActor.OWNER for m in view.members)
        log = await subject.engine.story_log(story_id)
        assert log is not None
        assert [line.change for line in log.lines] == [
            StoryChange.CREATED,
            StoryChange.ADDED,
            StoryChange.ADDED,
        ]
        assert all(line.actor is StoryActor.OWNER for line in log.lines)
        assert all(line.trigger is None for line in log.lines)

    async def test_create_or_link_naming_an_activation_with_no_record_is_refused(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1")
        outcome = await subject.engine.create_story([act("a1"), act("ghost")], viewers=ONLY_YOU)
        assert outcome.story_id is None
        assert outcome.refusal is not None
        assert outcome.refusal.reason is StoryRefusalReason.UNKNOWN_ACTIVATION
        assert outcome.refusal.member == act("ghost")
        assert (await subject.engine.stories()).stories == ()
        story_id = await _created(subject, act("a1"))
        linked = await subject.engine.link_story(story_id, [act("ghost")], viewers=ONLY_YOU)
        assert linked.refusal is not None
        assert linked.refusal.reason is StoryRefusalReason.UNKNOWN_ACTIVATION
        log = await subject.engine.story_log(story_id)
        assert log is not None
        assert len(log.lines) == 2

    async def test_merge_and_split_move_a_forgotten_activation(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """Only create and link check a record; a forgotten member moves and is marked."""
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        source = await _created(subject, act("a1"), act("a2"))
        target = await _created(subject, act("a2"))
        assert await subject.memory.delete("activation:a1")
        split = await subject.engine.split_story(source, [act("a1")], viewers=ONLY_YOU)
        assert split.refusal is None
        assert split.story_id is not None
        merged = await subject.engine.merge_stories(split.story_id, target, viewers=ONLY_YOU)
        assert merged.refusal is None
        assert merged.story_id == target
        view = await subject.engine.story(target)
        assert view is not None
        assert [m.member for m in view.members] == [act("a2"), act("a1")]
        forgotten = view.members[1]
        assert forgotten.forgotten
        assert forgotten.episode is None
        assert forgotten.member_count is None
        unlinked = await subject.engine.unlink_story(target, [act("a1")], viewers=ONLY_YOU)
        assert unlinked.logged == 1

    async def test_a_story_member_resolves_to_its_count_one_level_deep(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1", "a2", "a3")
        inner = await _created(subject, act("a1"), act("a2"))
        outer = await _created(subject, act("a3"))
        assert (await subject.engine.link_story(outer, [sub(inner)], viewers=ONLY_YOU)).logged == 1
        view = await subject.engine.story(outer)
        assert view is not None
        nested = view.members[1]
        assert nested.member == sub(inner)
        assert nested.member_count == 2
        assert nested.episode is None
        assert not nested.forgotten
        loop = await subject.engine.link_story(inner, [sub(outer)], viewers=ONLY_YOU)
        assert loop.refusal is not None
        assert loop.refusal.reason is StoryRefusalReason.LOOP
        assert loop.refusal.loop == (inner, outer)

    async def test_a_merged_story_reads_as_its_header(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        absorbed = await _created(subject, act("a1"))
        target = await _created(subject, act("a2"))
        await subject.engine.merge_stories(absorbed, target, viewers=ONLY_YOU)
        view = await subject.engine.story(absorbed)
        assert view is not None
        assert view.story.merged_into == target
        assert view.members == ()
        refused = await subject.engine.link_story(absorbed, [act("a2")], viewers=ONLY_YOU)
        assert refused.refusal is not None
        assert refused.refusal.reason is StoryRefusalReason.MERGED_STORY
        assert refused.refusal.merged_into == target
        assert await subject.engine.story("story:nowhere") is None
        assert await subject.engine.story_log("story:nowhere") is None

    async def test_the_activation_lookup_and_the_listing(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        first = await _created(subject, act("a1"))
        second = await _created(subject, act("a1"), act("a2"))
        found = await subject.engine.activation_stories("a1")
        assert [header.story_id for header in found] == [second, first]
        assert await subject.engine.activation_stories("nobody") == ()
        page = await subject.engine.stories(limit=1)
        assert [header.story_id for header in page.stories] == [second]
        assert page.next_cursor is not None
        rest = await subject.engine.stories(cursor=page.next_cursor, limit=1)
        assert [header.story_id for header in rest.stories] == [first]
        assert rest.next_cursor is None

    async def test_a_view_too_large_for_the_limit_is_shortened_and_resumes(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        ids = [f"activation-{n:02}" for n in range(12)]
        await _seeded(subject, *ids)
        story_id = await _created(subject, *(act(one) for one in ids))
        seen: list[StoryMember] = []
        cursor: int | None = None
        pages = 0
        while True:
            view = await subject.engine.story(story_id, cursor=cursor, limit=100)
            assert view is not None
            assert len(canonical_payload(view)) <= STORY_LIMIT
            assert view.members
            seen.extend(m.member for m in view.members)
            pages += 1
            if view.next_cursor is None:
                break
            cursor = view.next_cursor
        assert seen == [act(one) for one in ids]
        assert pages > 1
        log_lines = 0
        log_cursor: int | None = None
        while True:
            log = await subject.engine.story_log(story_id, cursor=log_cursor, limit=100)
            assert log is not None
            assert len(canonical_payload(log)) <= STORY_LIMIT
            log_lines += len(log.lines)
            if log.next_cursor is None:
                break
            log_cursor = log.next_cursor
        assert log_lines == 1 + len(ids)

    @pytest.mark.parametrize("operation", ["create_story", "link_story"])
    async def test_a_refusal_too_large_for_the_limit_is_refused_as_oversized(
        self, story_surface: StorySurfaceSubject, operation: str
    ) -> None:
        """An argument that fits can earn a refusal that does not; both engines refuse it.

        The refusal names the member back, so an activation id just under the argument
        limit makes an outcome over the result limit (ADR-0085 §8c).
        """
        subject = story_surface
        await _seeded(subject, "a1")
        story_id = await _created(subject, act("a1"))
        long_id = "x" * (STORY_LIMIT - 100)
        call = (
            subject.engine.create_story([act(long_id)], viewers=ONLY_YOU)
            if operation == "create_story"
            else subject.engine.link_story(story_id, [act(long_id)], viewers=ONLY_YOU)
        )
        with pytest.raises(OversizedValueError):
            await call
        assert [h.story_id for h in (await subject.engine.stories()).stories] == [story_id]

    async def test_malformed_arguments_are_refused_before_any_write(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1")
        with pytest.raises(ValueError, match="member"):
            await subject.engine.create_story(["a1"], viewers=ONLY_YOU)  # type: ignore[list-item]
        with pytest.raises(ValueError, match="story_id"):
            await subject.engine.link_story("  ", [act("a1")], viewers=ONLY_YOU)
        with pytest.raises(ValueError, match="limit"):
            await subject.engine.stories(limit=0)
        with pytest.raises(ValueError, match="cursor"):
            await subject.engine.story_log("story:x", cursor=-1)
        with pytest.raises(ValueError, match="activation_id"):
            await subject.engine.activation_stories("")
        assert (await subject.engine.stories()).stories == ()

    # --- the story commands (ADR-0300 §8) ---------------------------------------

    async def test_a_note_the_owner_adds_is_pending_on_the_summary(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """§8:3: written by ``owner``, recording no activation, unmarked, and pending.

        A record the owner's own act writes outside any work carries the owner's say and
        lowers nothing (ADR-0395 §3).
        """
        subject = story_surface
        await _seeded(subject, "a1")
        story_id = await _created(subject, act("a1"))
        outcome = await subject.engine.add_story_note(
            story_id, "Leaning against Saturday", viewers=ONLY_YOU
        )
        assert outcome.refusal is None
        note = outcome.note
        assert note is not None
        assert note.author is StoryNoteAuthor.OWNER
        assert note.written_during is None
        assert not note.outside
        # ADR-0417 §9's note: lowering nothing beside a person comes back normal.
        assert (note.say, note.level) == (Say.owner(), Sureness.NORMAL)
        assert note.text == "Leaning against Saturday"
        summary = await subject.engine.story_summary(story_id)
        assert summary is not None
        assert summary.story.story_id == story_id
        assert summary.version is None
        assert summary.tidied_at is None
        assert summary.lines == ()
        assert summary.notes == (StorySummaryViewNote(note=note, pending=True),)
        assert (summary.more_notes, summary.outside, summary.withheld) == (0, False, False)
        log = await subject.engine.story_log(story_id)
        assert log is not None
        assert len(log.lines) == 2  # a note is not a membership change

    async def test_a_note_to_no_story_or_a_merged_one_is_refused(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        absorbed = await _created(subject, act("a1"))
        kept = await _created(subject, act("a2"))
        await subject.engine.merge_stories(absorbed, kept, viewers=ONLY_YOU)
        missing = await subject.engine.add_story_note("story:nowhere", "a note", viewers=ONLY_YOU)
        assert missing.refusal is not None
        assert missing.refusal.reason is StorySummaryRefusalReason.UNKNOWN_STORY
        assert missing.refusal.story_id == "story:nowhere"
        merged = await subject.engine.add_story_note(absorbed, "a note", viewers=ONLY_YOU)
        assert merged.refusal is not None
        assert merged.refusal.reason is StorySummaryRefusalReason.MERGED_STORY
        assert merged.refusal.merged_into == kept
        summary = await subject.engine.story_summary(kept)
        assert summary is not None
        assert summary.notes == ()

    async def test_a_malformed_note_or_move_is_refused_before_any_write(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1")
        story_id = await _created(subject, act("a1"))
        other = await _created(subject, act("a1"))
        for text in ("", "   ", "x" * 2001):
            with pytest.raises(ValueError, match="note's text"):
                await subject.engine.add_story_note(story_id, text, viewers=ONLY_YOU)
        with pytest.raises(ValueError, match="story_id"):
            await subject.engine.add_story_note(" ", "a note", viewers=ONLY_YOU)
        with pytest.raises(ValueError, match="from one story to another"):
            await subject.engine.move_story_members(
                story_id, story_id, [act("a1")], viewers=ONLY_YOU
            )
        with pytest.raises(ValueError, match="activation members only"):
            await subject.engine.move_story_members(story_id, other, [sub(other)], viewers=ONLY_YOU)
        with pytest.raises(ValueError, match="story_id"):
            await subject.engine.story_summary("")
        with pytest.raises(ValueError, match="story_id"):
            await subject.engine.story_standing("")
        summary = await subject.engine.story_summary(story_id)
        assert summary is not None
        assert summary.notes == ()
        view = await subject.engine.story(story_id)
        assert view is not None
        assert [m.member for m in view.members] == [act("a1")]

    async def test_the_summary_shows_its_lines_its_mark_and_its_notes_newest_first(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """ADR-0303 §10:2: the tidied summary and its mark, and every note with whether pending."""
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        story_id = await _created(subject, act("a1"), act("a2"))
        stories = subject.stories
        from_email = await stories.append_note(
            story_id,
            "The campground's email gives Riverside",
            author=StoryNoteAuthor.PLANNING,
            written_during="a1",
            outside=True,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        own = await subject.engine.add_story_note(story_id, "No Fridays", viewers=ONLY_YOU)
        assert from_email.note is not None
        assert own.note is not None
        state = await stories.current_summary(story_id)
        assert state is not None
        written = await stories.write_summary(
            story_id,
            StorySummaryDraft(
                lines=(
                    StorySummaryLine(text="A camping trip; the campground's email gives Riverside"),
                    StorySummaryLine(text="No Fridays"),
                ),
                took_in_notes=tuple(note.note_id for note in state.pending_notes),
                took_in_episodes=("a1", "a2"),
                outside=True,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            as_of=state.as_of,
        )
        assert written.version is not None
        later = await stories.append_note(
            story_id,
            "Waiting on the canoe",
            author=StoryNoteAuthor.PLANNING,
            written_during="a2",
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        assert later.note is not None
        summary = await subject.engine.story_summary(story_id)
        assert summary is not None
        assert summary.version == written.version.version
        assert summary.tidied_at == written.version.written_at
        assert [line.text for line in summary.lines] == [
            "A camping trip; the campground's email gives Riverside",
            "No Fridays",
        ]
        assert (summary.outside, summary.withheld) == (True, False)
        assert summary.notes == (
            StorySummaryViewNote(note=later.note, pending=True),
            StorySummaryViewNote(note=own.note, pending=False),
            StorySummaryViewNote(note=from_email.note, pending=False),
        )
        assert summary.more_notes == 0

    async def test_a_summary_behind_which_an_episode_was_forgotten_is_still_shown(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """ADR-0304 §4:1, §4:3 and §5: the owner is shown a record placed for the owner.

        Nothing behind a summary decides whether it is shown, and forgetting reaches no
        story, so a forgotten episode the summary took in withholds nothing: its lines,
        its mark and its notes are shown as before (#2793, #2794).
        """
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        story_id = await _created(subject, act("a1"), act("a2"))
        own = await subject.engine.add_story_note(story_id, "No Fridays", viewers=ONLY_YOU)
        assert own.note is not None
        stories = subject.stories
        state = await stories.current_summary(story_id)
        assert state is not None
        written = await stories.write_summary(
            story_id,
            StorySummaryDraft(
                lines=(StorySummaryLine(text="A camping trip; no Fridays"),),
                took_in_notes=(own.note.note_id,),
                took_in_episodes=("a1", "a2"),
                outside=True,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            as_of=state.as_of,
        )
        assert written.version is not None
        shown = await subject.engine.story_summary(story_id)
        assert shown is not None
        assert (shown.withheld, shown.outside) == (False, True)
        assert await subject.memory.delete("activation:a2")
        summary = await subject.engine.story_summary(story_id)
        assert summary is not None
        assert (summary.withheld, summary.lines, summary.outside) == (False, shown.lines, True)
        assert summary.version == written.version.version
        assert summary.notes == (StorySummaryViewNote(note=own.note, pending=False),)

    async def test_a_merged_or_unknown_story_summary_and_standing(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        absorbed = await _created(subject, act("a1"))
        kept = await _created(subject, act("a2"))
        await subject.engine.add_story_note(absorbed, "Goes with the merge", viewers=ONLY_YOU)
        await subject.engine.merge_stories(absorbed, kept, viewers=ONLY_YOU)
        summary = await subject.engine.story_summary(absorbed)
        assert summary is not None
        assert summary.story.merged_into == kept
        assert (summary.version, summary.lines, summary.notes) == (None, (), ())
        moved = await subject.engine.story_summary(kept)
        assert moved is not None
        assert [shown.note.text for shown in moved.notes] == ["Goes with the merge"]
        standing = await subject.engine.story_standing(absorbed)
        assert standing is not None
        assert standing.story.merged_into == kept
        assert standing.recent == ()
        assert await subject.engine.story_summary("story:nowhere") is None
        assert await subject.engine.story_standing("story:nowhere") is None

    async def test_where_the_matter_stands_for_the_owner(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """§8:1 for the owner: every live episode, an open one in progress, and its parents."""
        subject = story_surface
        await _seeded(subject, "a1")
        await subject.memory.add(episode("running", running=True))
        inner = await _created(subject, act("a1"), act("running"))
        outer = await _created(subject, sub(inner))
        standing = await subject.engine.story_standing(inner)
        assert standing is not None
        assert standing.story.story_id == inner
        assert standing.done == ()
        assert {moment.activation_id for moment in standing.recent} == {"a1", "running"}
        progress = {moment.activation_id: moment.in_progress for moment in standing.recent}
        assert progress == {"a1": False, "running": True}
        # The suite's episodes are outside content, by their trigger's origin.
        assert all(moment.outside for moment in standing.recent)
        assert standing.earlier is None
        assert [(item.relation, item.story_id) for item in standing.related] == [
            (StoryRelation.PART_OF, outer)
        ]

    async def test_a_move_checks_no_activation_and_carries_no_note_it_does_not_name(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """ADR-0300 §3:14 as the owner, no record read; ADR-0303 §6:1's notes stay put."""
        subject = story_surface
        await _seeded(subject, "a1", "a2", "a3")
        source = await _created(subject, act("a1"), act("a2"))
        target = await _created(subject, act("a3"))
        during = await subject.stories.append_note(
            source,
            "Leaning against Saturday",
            author=StoryNoteAuthor.PLANNING,
            written_during="a1",
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        assert during.note is not None
        assert await subject.memory.delete("activation:a1")
        moved = await subject.engine.move_story_members(
            source, target, [act("a1")], viewers=ONLY_YOU
        )
        assert moved.refusal is None
        assert moved.story_id == target
        assert moved.logged == 2
        view = await subject.engine.story(target)
        assert view is not None
        assert [m.member for m in view.members] == [act("a3"), act("a1")]
        log = await subject.engine.story_log(target)
        assert log is not None
        assert log.lines[-1].change is StoryChange.ADDED
        assert all(line.actor is StoryActor.OWNER for line in log.lines)
        assert all(line.trigger is None for line in log.lines)
        summary = await subject.engine.story_summary(target)
        assert summary is not None
        assert summary.notes == ()
        stayed = await subject.engine.story_summary(source)
        assert stayed is not None
        assert [shown.note for shown in stayed.notes] == [during.note]
        refused = await subject.engine.move_story_members(
            source, target, [act("a3")], viewers=ONLY_YOU
        )
        assert refused.refusal is not None
        assert refused.refusal.reason is StoryRefusalReason.NOT_A_MEMBER
        assert refused.refusal.member == act("a3")
        unknown = await subject.engine.move_story_members(
            "story:nowhere", target, [act("a2")], viewers=ONLY_YOU
        )
        assert unknown.refusal is not None
        assert unknown.refusal.reason is StoryRefusalReason.UNKNOWN_STORY
        empty = await subject.engine.move_story_members(source, target, [], viewers=ONLY_YOU)
        assert empty.refusal is not None
        assert empty.refusal.reason is StoryRefusalReason.NO_MEMBERS

    async def test_a_split_or_a_move_carries_exactly_the_notes_it_names(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """ADR-0303 §6:1-§6:2, §10:1: the named notes go, pending; the rest stay put.

        A note written during a moved activation goes only where named, and a named
        note the story moved from does not hold is passed over, changing nothing.
        """
        subject = story_surface
        await _seeded(subject, "a1", "a2", "a3", "a4")
        source = await _created(subject, act("a1"), act("a2"), act("a3"))
        target = await _created(subject, act("a4"))
        stories = subject.stories
        during = await stories.append_note(
            source,
            "Riverside",
            author=StoryNoteAuthor.PLANNING,
            written_during="a1",
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
        own = await subject.engine.add_story_note(source, "No Fridays", viewers=ONLY_YOU)
        elsewhere = await subject.engine.add_story_note(target, "Canoe booked", viewers=ONLY_YOU)
        assert during.note is not None
        assert own.note is not None
        assert elsewhere.note is not None

        split = await subject.engine.split_story(
            source, [act("a1")], notes=[own.note.note_id, elsewhere.note.note_id], viewers=ONLY_YOU
        )
        assert split.refusal is None
        assert split.story_id is not None
        off = await subject.engine.story_summary(split.story_id)
        assert off is not None
        assert off.notes == (StorySummaryViewNote(note=own.note, pending=True),)
        kept = await subject.engine.story_summary(source)
        assert kept is not None
        assert [shown.note for shown in kept.notes] == [during.note]
        there = await subject.engine.story_summary(target)
        assert there is not None
        assert [shown.note for shown in there.notes] == [elsewhere.note]

        moved = await subject.engine.move_story_members(
            source,
            target,
            [act("a2")],
            notes=(during.note.note_id, own.note.note_id),
            viewers=ONLY_YOU,
        )
        assert moved.refusal is None
        assert moved.story_id == target
        arrived = await subject.engine.story_summary(target)
        assert arrived is not None
        assert arrived.notes == (
            StorySummaryViewNote(note=elsewhere.note, pending=True),
            StorySummaryViewNote(note=during.note, pending=True),
        )
        emptied = await subject.engine.story_summary(source)
        assert emptied is not None
        assert emptied.notes == ()
        off_again = await subject.engine.story_summary(split.story_id)
        assert off_again is not None
        assert [shown.note for shown in off_again.notes] == [own.note]

    async def test_a_note_moves_on_its_own_as_the_owner(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """ADR-0304 §9: no member named, the note goes pending and both logs record it."""
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        source = await _created(subject, act("a1"))
        target = await _created(subject, act("a2"))
        note = await subject.engine.add_story_note(
            source, "Fishing, not the dentist", viewers=ONLY_YOU
        )
        assert note.note is not None
        note_id = note.note.note_id
        moved = await subject.engine.move_story_members(
            source, target, notes=[note_id], viewers=ONLY_YOU
        )
        assert moved.refusal is None
        assert (moved.story_id, moved.logged) == (target, 2)
        for story_id, change, other in (
            (source, StoryChange.NOTE_MOVED_OUT, target),
            (target, StoryChange.NOTE_MOVED_IN, source),
        ):
            view = await subject.engine.story(story_id)
            assert view is not None
            assert len(view.members) == 1
            log = await subject.engine.story_log(story_id)
            assert log is not None
            last = log.lines[-1]
            assert (last.change, last.note, last.other_story) == (change, note_id, other)
            assert (last.actor, last.trigger) == (StoryActor.OWNER, None)
        arrived = await subject.engine.story_summary(target)
        assert arrived is not None
        assert arrived.notes == (StorySummaryViewNote(note=note.note, pending=True),)
        again = await subject.engine.move_story_members(
            source, target, notes=[note_id], viewers=ONLY_YOU
        )
        assert again.refusal is not None
        assert again.refusal.reason is StoryRefusalReason.NO_NOTES
        assert again.refusal.story_id == source
        none_named = await subject.engine.move_story_members(source, target, viewers=ONLY_YOU)
        assert none_named.refusal is not None
        assert none_named.refusal.reason is StoryRefusalReason.NO_MEMBERS

    async def test_a_malformed_note_named_by_a_split_or_a_move_is_refused_before_any_write(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        subject = story_surface
        await _seeded(subject, "a1", "a2")
        source = await _created(subject, act("a1"), act("a2"))
        target = await _created(subject, act("a2"))
        for notes in ([0], [-1], [2**63], ["1"], [True], "1"):
            with pytest.raises(ValueError, match="note"):
                await subject.engine.split_story(
                    source,
                    [act("a1")],
                    notes=notes,  # type: ignore[arg-type]
                    viewers=ONLY_YOU,
                )
            with pytest.raises(ValueError, match="note"):
                await subject.engine.move_story_members(
                    source,
                    target,
                    [act("a1")],
                    notes=notes,  # type: ignore[arg-type]
                    viewers=ONLY_YOU,
                )
        view = await subject.engine.story(source)
        assert view is not None
        assert [m.member for m in view.members] == [act("a1"), act("a2")]
        assert len((await subject.engine.stories()).stories) == 2

    async def test_a_summary_too_large_for_the_limit_is_refused_as_oversized(
        self, story_surface: StorySurfaceSubject
    ) -> None:
        """The summary is read whole (§8:3); one over the limit earns the size refusal."""
        subject = story_surface
        await _seeded(subject, "a1")
        story_id = await _created(subject, act("a1"))
        for index in range(3):
            written = await subject.engine.add_story_note(
                story_id, f"{index} " + "n" * 800, viewers=ONLY_YOU
            )
            assert written.note is not None
        with pytest.raises(OversizedValueError):
            await subject.engine.story_summary(story_id)
