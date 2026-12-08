"""Every block an understanding run renders, and its people (ADR-0394 §2:1).

:func:`~ai_assistant.orchestration.understanding.understanding_blocks` lists them from what
the stage is handed, record by record, before it renders; their people are
:func:`~ai_assistant.orchestration.cut.people_of`'s.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Final

from said_support import scored
from story_support import AT, OWNER_ONLY, episode

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelContext,
    ChannelContextItem,
    ChannelIdentity,
    DeletedMessage,
    JoinedInput,
    MessageAuthor,
    PeopleSet,
    Placement,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    StorySummaryLine,
    TranscriptMessage,
    WholeTextReply,
    converted_score,
    reach_score,
    said_score,
)
from ai_assistant.orchestration.cut import Block, BlockKind
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply, UnboundedAudienceSupply
from ai_assistant.orchestration.matters import InProgressEntry
from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock
from ai_assistant.orchestration.said import NOTHING
from ai_assistant.orchestration.story_links import ShortView
from ai_assistant.orchestration.understanding import (
    LineMessage,
    SuppliedWindow,
    TranscriptWindow,
    understanding_blocks,
)
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import OWNERS_STAMPS

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
UNBOUNDED: Final = UnboundedAudienceSupply(speakable_attested_sources=frozenset())
EMPTY: Final = SuppliedWindow(ChannelContext())


def _trigger(*labels: PeopleSet) -> RecordedChannelTrigger:
    return RecordedChannelTrigger(
        target=CHAT,
        channel=CHAT,
        payload=RecordedTextInput(text="Is the trip on?"),
        context=ChannelContext(),
        reply=WholeTextReply(),
        parties=(),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, labels),
    )


def _transcript(position: int, *, owner: bool) -> TranscriptMessage:
    return TranscriptMessage(
        conversation_id="c-1",
        position=position,
        written_at=AT - timedelta(minutes=5),
        author=MessageAuthor.USER,
        text="Find a campsite.",
        device_id="phone",
        message_id=f"m-{position}",
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE if owner else Placement()),
    )


def _line(position: int, people: PeopleSet | None) -> LineMessage:
    return LineMessage(
        position=position,
        written_at=AT,
        author=MessageAuthor.USER,
        text="a line message",
        people=None if people is None else scored(people),
    )


def _blocks(**handed: object) -> tuple[Block, ...]:
    given: dict[str, object] = {
        "trigger": _trigger(ANYONE),
        "joined": (),
        "window": EMPTY,
        "audience": BOUNDED,
        "episodes": (),
        "recalled": (),
        "stories": (),
        "running": (),
        "person": None,
    }
    given.update(handed)
    listed = understanding_blocks(**given)  # type: ignore[arg-type]  # each case's knobs
    # Each block's people and kind, which these cases are about; its say and level are
    # test_said.py's.
    return tuple(replace(one, said=NOTHING, lowers=None) for one in listed)


def test_the_work_s_own_inputs_are_one_block_each() -> None:
    joined = JoinedInput(
        joined_at=AT,
        channel=CHAT,
        messages=(
            RecordedInputMessage(
                text="and Saturday?",
                sent_at=AT,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING, (OWNER,)),
            ),
        ),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, (OWNER,)),
    )
    assert _blocks(trigger=_trigger(ANYONE), joined=(joined,)) == (
        Block(kind=BlockKind.INPUT, people=ANYONE),
        Block(kind=BlockKind.INPUT, people=OWNER),
    )


def test_what_a_channel_supplied_with_the_input_is_the_input() -> None:
    """The coordinator's reading 4: no block of its own, and never below the cut."""
    supplied = SuppliedWindow(
        ChannelContext(
            history=(ChannelContextItem(text="earlier"),),
            reply_to=ChannelContextItem(text="quoted"),
        )
    )
    assert _blocks(window=supplied) == (Block(kind=BlockKind.INPUT, people=ANYONE),)


def test_each_window_message_is_a_block_of_its_people() -> None:
    window = TranscriptWindow(
        conversation=CHAT,
        messages=(_transcript(1, owner=True), _line(2, ANYONE)),
        input_messages=(_line(4, None),),
        replied_to=(DeletedMessage(conversation_id="c-1", position=3), _line(5, None)),
    )
    assert _blocks(window=window) == (
        Block(kind=BlockKind.INPUT, people=ANYONE),
        Block(kind=BlockKind.MESSAGE, people=OWNER),
        Block(kind=BlockKind.MESSAGE, people=ANYONE),
        Block(kind=BlockKind.MESSAGE, people=ANYONE),
    )


def test_each_episode_and_recalled_record_is_one_block_wherever_it_is_shown() -> None:
    shared = episode("a-1", placement=OWNER_ONLY)
    fact = memory("m-1", "Eats no meat.", placement=OWNERS_SCORE)
    blocks = _blocks(episodes=(shared, episode("a-2")), recalled=(shared, fact))
    assert blocks[1:] == (
        Block(kind=BlockKind.EPISODE, people=OWNER),
        Block(kind=BlockKind.EPISODE, people=ANYONE),
        Block(kind=BlockKind.MEMORY, people=OWNER),
    )


def test_a_record_the_audience_withholds_is_no_block() -> None:
    """§4: the stage renders only what the audience predicate admits."""
    blocks = _blocks(audience=UNBOUNDED, episodes=(episode("a-1", placement=OWNER_ONLY),))
    assert blocks == (Block(kind=BlockKind.INPUT, people=ANYONE),)


def test_each_candidate_and_each_other_work_is_a_block() -> None:
    view = ShortView(
        story_id="s-1",
        lines=(StorySummaryLine(text="A trip."),),
        notes=(),
        episodes=(),
        written=True,
        summary_version=1,
        summary_score=scored(OWNER),
        story_score=OWNERS_STAMPS,
    )
    entry = InProgressEntry(
        activation_id="a-9",
        channel=CHAT,
        input=None,
        acted=False,
        parties=None,
        labels=(ANYONE,),
        score=ANYONE,
        # ADR-0417 §6:2: the inputs' score a running referent naming it carries.
        input_score=reach_score(None),
    )
    assert _blocks(stories=(view,), running=(entry,))[1:] == (
        Block(kind=BlockKind.MATTER, people=OWNER),
        Block(kind=BlockKind.WORK, people=ANYONE),
    )


def test_the_person_block_s_profile_and_pins_are_blocks_and_its_style_memories_are_not() -> None:
    """ADR-0338 §7:2: understanding is shown the profile and the pinned memories alone."""
    pinned = memory("m-pin", "Eats no meat.", placement=OWNERS_SCORE)
    style = memory("m-style", "Likes short answers.")
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(name="Robin", score=OWNERS_STAMPS),
        kept=(KeptInMind(memory=pinned, pinned=True), KeptInMind(memory=style, pinned=False)),
    )
    assert _blocks(person=person)[1:] == (
        Block(kind=BlockKind.PROFILE, people=OWNER),
        Block(kind=BlockKind.MEMORY, people=OWNER),
    )


def test_the_profile_a_place_s_person_is_named_from_is_a_block() -> None:
    """ADR-0375 §6:3: in a work that is no person's, the name read from their profile."""
    blocks = _blocks(place_profile=profile_of(name="Robin", score=OWNERS_STAMPS))
    assert blocks[1:] == (Block(kind=BlockKind.PROFILE, people=OWNER),)


def test_a_memory_both_pinned_and_recalled_is_counted_as_the_pin_shows_it() -> None:
    """The stage renders the pin and leaves recall's copy out (ADR-0338 §7:2)."""
    pinned = memory("m-1", "Eats no meat.", placement=OWNERS_SCORE)
    recalled = memory("m-1", "Eats no meat.")
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        # A field set by the owner's own act, so the profile's people are the owner's: one
        # that sets none carries the hub's stamp alone, anyone's (ADR-0419 §2:4).
        profile=profile_of(name="Robin", score=OWNERS_STAMPS),
        kept=(KeptInMind(memory=pinned, pinned=True),),
    )
    blocks = _blocks(person=person, recalled=(recalled,))
    assert blocks[1:] == (
        Block(kind=BlockKind.PROFILE, people=OWNER),
        Block(kind=BlockKind.MEMORY, people=OWNER),
    )


def test_a_recalled_episode_a_window_message_links_to_is_no_block_of_its_own() -> None:
    """ADR-0276 §3: recall leaves out what the window's items link to, as the stage does."""
    window = TranscriptWindow(
        conversation=CHAT,
        messages=(_line(2, ANYONE),),
        links={2: "a-1"},
    )
    blocks = _blocks(window=window, recalled=(episode("a-1", placement=OWNER_ONLY),))
    assert blocks == (
        Block(kind=BlockKind.INPUT, people=ANYONE),
        Block(kind=BlockKind.MESSAGE, people=ANYONE),
    )


def test_a_matter_s_block_is_read_from_what_its_section_renders() -> None:
    """An episode with no meaning renders nothing in a matter, nor a note the pass may not
    be shown, so neither narrows the matter's block."""
    from ai_assistant.core.types import (  # noqa: PLC0415 — one case's note
        StoryNote,
        StoryNoteAuthor,
    )

    note = StoryNote(
        note_id=1,
        text="a note",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-1",
        outside=False,
        written_at=AT,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    unmeant = episode("a-1", placement=OWNER_ONLY)
    view = ShortView(
        story_id="s-1",
        lines=(),
        notes=(note,),
        episodes=(unmeant,),
        notes_withheld=True,
        story_score=OWNERS_STAMPS,
    )
    assert _blocks(stories=(view,))[1:] == (Block(kind=BlockKind.MATTER, people=ANYONE),)
    shown = ShortView(
        story_id="s-1", lines=(), notes=(note,), episodes=(unmeant,), story_score=OWNERS_STAMPS
    )
    assert _blocks(stories=(shown,))[1:] == (Block(kind=BlockKind.MATTER, people=OWNER),)
