"""The viewers a person's command names, through every ``AssistantEngine`` (ADR-0443).

Thirteen members take the viewers as a required parameter with no default (§2): the seven
story writes and the six writes of the person panel. Each fixes the command's own stamp from
them, the owner at ``normal`` with the viewers named, every group resolved to its present
members when the stamp is fixed (§3:1, §5:2); and what each writes is §3's and §4's, row by
row of §10 (S1 to S11), for each of the three choices the page and the command line offer:
only me, me and the common providers, and anyone (§6:2). Viewers that leave the maker out,
or name a person the identity store does not hold, are refused before anything is written,
and the maker is not added (§5:1, §5:3).

The expected scores are built here from ``core``'s own functions, the store's narrowing
among them (:func:`~ai_assistant.core.types.narrowed_to_the_meet`, ADR-0436 §2), so the
suite holds the engine, the canonical fake and the wire client to one answer each, and the
fake scores as the engine does (§7:2).

A mixin, as ``person_model_contract`` is, so the engine, the canonical fake and the wire
client each bind it in the file that binds the rest of the suite.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest
from person_model_contract import PERSON_AT, PERSON_BUDGET, fact, person_model_stores
from story_surface_contract import act, episode

from ai_assistant.core.errors import IdentityStoreError, StartLevelRefusedError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    InputPart,
    PersonActHow,
    PersonModelAct,
    ProfileField,
    ProposedSuggestion,
    Score,
    Stamp,
    StoryNoteAuthor,
    SuggestionKind,
    SupportOrigin,
    Sureness,
    Viewers,
    derived_level,
    derived_say,
    holders_of,
    narrowed_to_the_meet,
    privacy_of,
    score_taken_in,
    scores_together,
    viewers_meet,
)
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.testing import FakeIdentityStore, FakeStoryStore

if TYPE_CHECKING:
    from ai_assistant.core.protocols import AssistantEngine, StoryStore
    from ai_assistant.testing import FakeMemoryStore, FakePersonModelStore

#: The three choices (ADR-0443 §6:2), as the viewers a command names: a group by its
#: identifier, which the engine resolves.
ONLY_ME: Final = Viewers.named([OWNER_PERSON_ID])
ME_AND_THE_PROVIDERS: Final = Viewers.named([OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID])
ANYONE: Final = Viewers.anyone()

#: Each choice by name, for a parametrized test.
CHOICES: Final = {
    "only me": ONLY_ME,
    "me and the providers": ME_AND_THE_PROVIDERS,
    "anyone": ANYONE,
}

#: A panel act's act, as the store records the owner's own write on the panel.
_PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)

#: A stranger's score: Unknown, seen by anyone, as a suggestion only a stranger spoke
#: carries (ADR-0443 §10's row S5).
A_STRANGERS: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))

#: A stranger's stamp held at the owner alone: a member episode's narrower privacy.
_A_STRANGER_AT_THE_OWNER: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=ONLY_ME))


#: The contract limit each subject is built at: room for a story's members and a person's
#: model with a few records.
COMMAND_VIEWERS_LIMIT: Final = 8192


@dataclass(frozen=True)
class CommandViewersStores:
    """The stores a subject is built over, each injected, and the person block over two."""

    people: FakePersonModelStore
    memory: FakeMemoryStore
    stories: FakeStoryStore
    identities: FakeIdentityStore
    blocks: PersonBlocks


def command_viewers_stores() -> CommandViewersStores:
    """Fresh stores for a subject: the person model's two, a story store and an identity
    store holding the owner and the common providers' group, with no member."""
    people, memory = person_model_stores()
    return CommandViewersStores(
        people=people,
        memory=memory,
        stories=FakeStoryStore(now=lambda: PERSON_AT),
        identities=FakeIdentityStore(now=lambda: PERSON_AT),
        blocks=PersonBlocks(store=people, memory=memory, budget_chars=PERSON_BUDGET),
    )


@dataclass(frozen=True)
class CommandViewersSubject:
    """An engine and the stores its thirteen members write, seeded from the test.

    Attributes:
        engine: The subject under test, with a person model and a story store wired.
        people: The person-model store, holding the owner as first created.
        memory: The memory store the pins and the story members point into.
        stories: The story store the story writes write.
        identities: The identity store the engine resolves a group by, holding the
            owner and the common providers' group, which has no member until a test
            sets one.
    """

    engine: AssistantEngine
    people: FakePersonModelStore
    memory: FakeMemoryStore
    stories: StoryStore
    identities: FakeIdentityStore


def stamp_of(viewers: Viewers) -> Score:
    """The command's own stamp for ``viewers`` already resolved (ADR-0443 §3:1)."""
    return Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=viewers, sureness=Sureness.NORMAL))


async def provided(subject: CommandViewersSubject, *count: int) -> tuple[str, ...]:
    """Give the common providers' group ``count[0]`` new entities, one by default."""
    members = []
    for _ in range(count[0] if count else 1):
        made = await subject.identities.create_entity(by=OWNER_PERSON_ID)
        assert made.record_id is not None
        members.append(made.record_id)
    await subject.identities.set_group_members(
        COMMON_PROVIDERS_GROUP_ID, members, by=OWNER_PERSON_ID
    )
    return tuple(members)


async def resolved(subject: CommandViewersSubject, choice: Viewers) -> Viewers:
    """``choice`` as the engine resolves it, the group given one member where it names it."""
    if choice != ME_AND_THE_PROVIDERS:
        return choice
    members = await provided(subject)
    return Viewers.named([OWNER_PERSON_ID, *members])


class CommandViewersContract:
    """ADR-0443 §3 to §5, through every ``AssistantEngine`` implementation."""

    @pytest.fixture
    def command_viewers_subject(self) -> CommandViewersSubject:
        """Override: an implementation with a person model and stories, over these stores."""
        raise NotImplementedError

    # --- the person panel (rows S1 to S7) -------------------------------------------

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_field_set_takes_the_commands_own_stamp_into_its_change_and_part(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S1, §3:1: the change and the part the field sets."""
        subject = command_viewers_subject
        viewers = await resolved(subject, choice)

        await subject.engine.set_profile_field(
            OWNER_PERSON_ID, field=ProfileField.NAME, value="Robin", viewers=choice
        )

        exported = await subject.people.export()
        assert [one.score for one in exported.changes] == [stamp_of(viewers)]
        ((_, profile),) = exported.profiles
        assert [(part.field, part.score) for part in profile.parts] == [
            (ProfileField.NAME, stamp_of(viewers))
        ]

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_pin_takes_the_commands_own_stamp(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S2, §3:1."""
        subject = command_viewers_subject
        viewers = await resolved(subject, choice)
        await subject.memory.add(fact("m:diet", "Eats no meat."))

        await subject.engine.pin_memory(OWNER_PERSON_ID, memory_id="m:diet", viewers=choice)

        exported = await subject.people.export()
        assert [one.score for one in exported.pins] == [stamp_of(viewers)]

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_an_unpin_takes_the_pins_score_and_the_commands_own_stamp_together(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S3, §3:2."""
        subject = command_viewers_subject
        await subject.memory.add(fact("m:diet", "Eats no meat."))
        pinned = await subject.people.add_pin(
            OWNER_PERSON_ID, "m:diet", act=_PANEL, score=A_STRANGERS
        )
        assert pinned.record_id is not None
        viewers = await resolved(subject, choice)

        await subject.engine.unpin_memory(OWNER_PERSON_ID, memory_id="m:diet", viewers=choice)

        exported = await subject.people.export()
        (pin,) = exported.pins
        assert pin.removed_at is not None
        assert pin.score == scores_together(A_STRANGERS, stamp_of(viewers))

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_style_mark_removed_takes_its_score_and_the_commands_own_stamp_together(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S4, §3:2."""
        subject = command_viewers_subject
        await subject.memory.add(fact("m:style", "Short answers."))
        marked = await subject.people.add_style_mark(OWNER_PERSON_ID, "m:style", score=A_STRANGERS)
        assert marked.record_id is not None
        viewers = await resolved(subject, choice)

        await subject.engine.remove_style_mark(
            OWNER_PERSON_ID, mark_id=marked.record_id, viewers=choice
        )

        exported = await subject.people.export()
        (mark,) = exported.style_marks
        assert mark.score == scores_together(A_STRANGERS, stamp_of(viewers))

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_dismissed_suggestion_narrows_and_takes_no_stamp_of_the_commands(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S5, §4:1: a suggestion only a stranger spoke keeps its own voices."""
        subject = command_viewers_subject
        suggestion = await self._field_suggestion(subject)
        viewers = await resolved(subject, choice)

        await subject.engine.dismiss_person_suggestion(
            OWNER_PERSON_ID, suggestion_id=suggestion, viewers=choice
        )

        exported = await subject.people.export()
        (decided,) = exported.suggestions
        assert decided.score == narrowed_to_the_meet(A_STRANGERS, viewers)
        assert holders_of(decided.score) == holders_of(A_STRANGERS)
        assert privacy_of(decided.score) == viewers
        assert derived_level(decided.score) == derived_level(A_STRANGERS)
        assert derived_say(decided.score) == derived_say(A_STRANGERS)

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_field_accepted_carries_the_suggestions_score_narrowed_to_the_viewers(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Rows S6 and S5, §4:1 and §4:2: accepting is no review."""
        subject = command_viewers_subject
        suggestion = await self._field_suggestion(subject)
        viewers = await resolved(subject, choice)

        await subject.engine.accept_person_suggestion(
            OWNER_PERSON_ID, suggestion_id=suggestion, viewers=choice
        )

        exported = await subject.people.export()
        narrowed = narrowed_to_the_meet(A_STRANGERS, viewers)
        assert [one.score for one in exported.changes] == [narrowed]
        ((_, profile),) = exported.profiles
        assert [part.score for part in profile.parts] == [narrowed]
        (decided,) = exported.suggestions
        assert decided.score == narrowed
        assert holders_of(narrowed) == holders_of(A_STRANGERS)
        assert privacy_of(narrowed) == viewers

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_pin_suggestion_accepted_makes_a_pin_the_command_stamps(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S7, §4:3; the suggestion itself narrows by §4:1."""
        subject = command_viewers_subject
        await subject.memory.add(fact("m:diet", "Eats no meat."))
        recorded = await subject.people.record_suggestion(
            OWNER_PERSON_ID,
            ProposedSuggestion(
                kind=SuggestionKind.PIN, memory_id="m:diet", episode_id="activation:a1"
            ),
            score=A_STRANGERS,
        )
        assert recorded.record_id is not None
        viewers = await resolved(subject, choice)

        await subject.engine.accept_person_suggestion(
            OWNER_PERSON_ID, suggestion_id=recorded.record_id, viewers=choice
        )

        exported = await subject.people.export()
        assert [one.score for one in exported.pins] == [stamp_of(viewers)]
        (decided,) = exported.suggestions
        assert decided.score == narrowed_to_the_meet(A_STRANGERS, viewers)

    @staticmethod
    async def _field_suggestion(subject: CommandViewersSubject) -> str:
        recorded = await subject.people.record_suggestion(
            OWNER_PERSON_ID,
            ProposedSuggestion(
                kind=SuggestionKind.FIELD,
                field=ProfileField.ADDRESS,
                value="Rua Augusta 1",
                episode_id="activation:a1",
                part=InputPart(episode="activation:a1"),
                origin=SupportOrigin.USER_MESSAGE,
            ),
            score=A_STRANGERS,
        )
        assert recorded.record_id is not None
        return recorded.record_id

    # --- the stories (rows S8 to S11) -----------------------------------------------

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_note_takes_the_commands_own_stamp_and_leaves_its_story_as_it_is(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S8, §3:1; ADR-0433 §2:3."""
        subject = command_viewers_subject
        story = await self._story(subject, ANYONE)
        before = await subject.stories.header(story)
        viewers = await resolved(subject, choice)

        written = await subject.engine.add_story_note(story, "Leaning to Saturday", viewers=choice)

        assert written.note is not None
        assert written.note.author is StoryNoteAuthor.OWNER
        assert written.note.score == stamp_of(viewers)
        assert await subject.stories.header(story) == before

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_story_created_takes_the_stamp_and_its_member_episodes_scores(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S9, §3:1 and its note: ADR-0417 §6's ``StoryHeader`` row."""
        subject = command_viewers_subject
        # Each episode holds a stamp the other does not: the first a stranger's at the
        # owner alone, which narrows its privacy, so dropping either is seen.
        first = score_taken_in(episode("a1"), _A_STRANGER_AT_THE_OWNER)
        second = episode("a2", running=True)
        assert not set(first.score.stamps) <= set(second.score.stamps)
        assert not set(second.score.stamps) <= set(first.score.stamps)
        await subject.memory.add(first)
        await subject.memory.add(second)
        viewers = await resolved(subject, choice)

        story = await self._story(subject, choice, "a1", "a2")

        header = await subject.stories.header(story)
        assert header is not None
        assert header.score == scores_together(
            scores_together(stamp_of(viewers), first.score), second.score
        )
        assert set(first.score.stamps) <= set(header.score.stamps)
        assert set(second.score.stamps) <= set(header.score.stamps)
        assert privacy_of(header.score) == viewers_meet(ONLY_ME, viewers)

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    @pytest.mark.parametrize("write", ["link", "unlink", "merge", "move"])
    async def test_a_later_write_narrows_each_story_to_the_viewers_and_adds_no_speaker(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers, write: str
    ) -> None:
        """Row S10, §3:3: ADR-0433 §2:1, §2:2."""
        subject = command_viewers_subject
        await subject.memory.add(episode("a1"))
        await subject.memory.add(episode("a2"))
        story = await self._story(subject, ANYONE, "a1", "a2")
        other = await self._story(subject, ANYONE, "a2")
        before = await subject.stories.header(story)
        assert before is not None
        viewers = await resolved(subject, choice)

        match write:
            case "link":
                outcome = await subject.engine.link_story(story, [act("a2")], viewers=choice)
            case "unlink":
                outcome = await subject.engine.unlink_story(story, [act("a2")], viewers=choice)
            case "merge":
                outcome = await subject.engine.merge_stories(other, story, viewers=choice)
            case _:
                outcome = await subject.engine.move_story_members(
                    story, other, [act("a1")], viewers=choice
                )

        assert outcome.refusal is None, outcome
        after = await subject.stories.header(story)
        assert after is not None
        assert holders_of(after.score) == holders_of(before.score)
        assert privacy_of(after.score) == viewers
        if viewers.is_anyone:
            assert after.score == before.score

    @pytest.mark.parametrize("choice", CHOICES.values(), ids=CHOICES.keys())
    async def test_a_split_narrows_the_story_and_mints_its_score_narrowed_with_no_speaker(
        self, command_viewers_subject: CommandViewersSubject, choice: Viewers
    ) -> None:
        """Row S11, §3:3, §3:4: ADR-0436 §4:1."""
        subject = command_viewers_subject
        await subject.memory.add(episode("a1"))
        await subject.memory.add(episode("a2"))
        story = await self._story(subject, ANYONE, "a1", "a2")
        before = await subject.stories.header(story)
        assert before is not None
        viewers = await resolved(subject, choice)

        split = await subject.engine.split_story(story, [act("a2")], viewers=choice)

        assert split.story_id is not None, split
        after = await subject.stories.header(story)
        minted = await subject.stories.header(split.story_id)
        assert after is not None
        assert minted is not None
        assert holders_of(after.score) == holders_of(before.score)
        assert holders_of(minted.score) == holders_of(before.score)
        assert privacy_of(after.score) == privacy_of(minted.score) == viewers
        if viewers.is_anyone:
            assert after.score == minted.score == before.score

    async def _story(
        self, subject: CommandViewersSubject, viewers: Viewers, *activations: str
    ) -> str:
        if not activations:
            await subject.memory.add(episode("seed"))
            activations = ("seed",)
        outcome = await subject.engine.create_story(
            [act(one) for one in activations], viewers=viewers
        )
        assert outcome.story_id is not None, outcome
        return outcome.story_id

    # --- the viewers a command names (§5) ------------------------------------------

    async def test_viewers_that_leave_the_maker_out_are_refused_and_nothing_is_written(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5:1: refused, and the maker is not added."""
        subject = command_viewers_subject
        (entity,) = await provided(subject)
        await subject.memory.add(episode("a1"))

        for named in (Viewers.named([entity]), Viewers.no_one()):
            with pytest.raises(StartLevelRefusedError):
                await subject.engine.set_profile_field(
                    OWNER_PERSON_ID, field=ProfileField.NAME, value="Robin", viewers=named
                )
            with pytest.raises(StartLevelRefusedError):
                await subject.engine.create_story([act("a1")], viewers=named)

        exported = await subject.people.export()
        assert exported.changes == ()
        assert (await subject.stories.stories()).stories == ()

    async def test_the_providers_group_alone_with_no_owner_is_refused(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5:1, §5's note: the group resolved names no maker."""
        subject = command_viewers_subject
        await provided(subject)
        await subject.memory.add(fact("m:diet", "Eats no meat."))

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.pin_memory(
                OWNER_PERSON_ID,
                memory_id="m:diet",
                viewers=Viewers.named([COMMON_PROVIDERS_GROUP_ID]),
            )

        assert (await subject.people.export()).pins == ()

    async def test_a_group_is_resolved_when_the_stamp_is_fixed_and_never_after(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5:2: a member added later is not among an earlier write's viewers."""
        subject = command_viewers_subject
        (first,) = await provided(subject)
        await subject.engine.set_profile_field(
            OWNER_PERSON_ID, field=ProfileField.NAME, value="Robin", viewers=ME_AND_THE_PROVIDERS
        )
        later = await subject.identities.create_entity(by=OWNER_PERSON_ID)
        assert later.record_id is not None
        await subject.identities.set_group_members(
            COMMON_PROVIDERS_GROUP_ID, [first, later.record_id], by=OWNER_PERSON_ID
        )

        await subject.engine.set_profile_field(
            OWNER_PERSON_ID, field=ProfileField.NAME, value="Rob", viewers=ME_AND_THE_PROVIDERS
        )

        exported = await subject.people.export()
        assert [one.score for one in exported.changes] == [
            stamp_of(Viewers.named([OWNER_PERSON_ID, first])),
            stamp_of(Viewers.named([OWNER_PERSON_ID, first, later.record_id])),
        ]
        assert all(not privacy_of(one.score).groups for one in exported.changes)

    async def test_a_fault_reading_a_group_is_raised_and_nothing_is_written(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5:2: a group the store cannot read is never read as no members, which would
        save "me and the common providers" as the owner alone without a word."""
        subject = command_viewers_subject
        await provided(subject)
        await subject.memory.add(episode("a1"))

        subject.identities.fail_next()
        with pytest.raises(IdentityStoreError):
            await subject.engine.set_profile_field(
                OWNER_PERSON_ID,
                field=ProfileField.NAME,
                value="Robin",
                viewers=ME_AND_THE_PROVIDERS,
            )
        subject.identities.fail_next()
        with pytest.raises(IdentityStoreError):
            await subject.engine.create_story([act("a1")], viewers=ME_AND_THE_PROVIDERS)

        assert (await subject.people.export()).changes == ()
        assert (await subject.stories.stories()).stories == ()

    async def test_a_fault_reading_a_named_person_is_raised_and_nothing_is_written(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5:3: whether a person is held cannot be read, so nothing is written."""
        subject = command_viewers_subject
        subject.identities.hold_identity("person:a-housemate")
        await subject.memory.add(fact("m:diet", "Eats no meat."))

        subject.identities.fail_next()
        with pytest.raises(IdentityStoreError):
            await subject.engine.pin_memory(
                OWNER_PERSON_ID,
                memory_id="m:diet",
                viewers=Viewers.named([OWNER_PERSON_ID, "person:a-housemate"]),
            )

        assert (await subject.people.export()).pins == ()

    async def test_a_group_with_no_member_leaves_the_owner_alone(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5's note: the owner with an empty group is the owner alone."""
        subject = command_viewers_subject

        await subject.engine.set_profile_field(
            OWNER_PERSON_ID, field=ProfileField.NAME, value="Robin", viewers=ME_AND_THE_PROVIDERS
        )

        exported = await subject.people.export()
        assert [one.score for one in exported.changes] == [stamp_of(ONLY_ME)]

    async def test_a_person_the_identity_store_does_not_hold_is_refused(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5:3: refused before anything is written."""
        subject = command_viewers_subject
        await subject.memory.add(episode("a1"))
        story = await self._story(subject, ANYONE, "a1")
        before = await subject.stories.header(story)
        unheld = Viewers.named([OWNER_PERSON_ID, "person:nobody-held"])

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.add_story_note(story, "A note", viewers=unheld)
        with pytest.raises(StartLevelRefusedError):
            await subject.engine.split_story(story, [act("a1")], viewers=unheld)

        assert await subject.stories.header(story) == before
        assert len((await subject.stories.stories()).stories) == 1
        held = await subject.stories.notes(story)
        assert held is not None
        assert held.notes == ()

    async def test_a_person_created_may_be_named(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§5:3, ADR-0429 §5:1."""
        subject = command_viewers_subject
        subject.identities.hold_identity("person:a-housemate")
        named = Viewers.named([OWNER_PERSON_ID, "person:a-housemate"])

        await subject.engine.set_profile_field(
            OWNER_PERSON_ID, field=ProfileField.NAME, value="Robin", viewers=named
        )

        exported = await subject.people.export()
        assert [one.score for one in exported.changes] == [stamp_of(named)]

    async def test_viewers_that_are_not_viewers_are_refused_before_any_io(
        self, command_viewers_subject: CommandViewersSubject
    ) -> None:
        """§2:2: required, and of their type; a malformed one is the caller's fault."""
        subject = command_viewers_subject

        with pytest.raises(ValueError, match="viewers"):
            await subject.engine.set_profile_field(
                OWNER_PERSON_ID,
                field=ProfileField.NAME,
                value="Robin",
                viewers="me",  # type: ignore[arg-type]
            )

        assert (await subject.people.export()).changes == ()
