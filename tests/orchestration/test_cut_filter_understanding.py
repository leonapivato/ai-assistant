"""What an understanding run is handed where the mode decides (ADR-0394 §2:2, §2:3).

:func:`~ai_assistant.orchestration.cut.keeping` gives what a run keeps back as the work's
state stands; :class:`~ai_assistant.orchestration.understanding.Shown` decides each record
the run would be handed against it, before anything renders, and the stage renders what
it hands back as it renders anything. Each kind of block understanding renders is shown
here kept and kept back, rendered through the stage: a record kept back is under no label,
in no count and in no view, and leaves no gap in a numbering. A work's own inputs are never
kept back, and with no keeping every record is handed as it was, the same object.

From PI-b3b the people limb keeps back only a kind no bound store returns, here another
work's entry (ADR-0449 §5:1, §5:2; ADR-0457 §2:1): a record of any other kind is shown
under the cut, and each case of what a record kept back leaves is driven on the voices'
limb (:data:`VOICES`), which still keeps every kind.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from said_support import scored
from sight_support import OWNERS_DEFAULT_CHAT
from story_support import AT, OWNER_ONLY, episode
from understanding_support import STATED_PROPOSAL, Rendered, TextAsStructured

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationRecall,
    ActivationUnderstanding,
    BeliefBand,
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    JoinedInput,
    MemoryKind,
    MessageAuthor,
    NewConversation,
    PeopleSet,
    Placement,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordedInputMessage,
    StoryNote,
    StoryNoteAuthor,
    StorySummaryLine,
    Sureness,
    TextChannelPayload,
    TranscriptMessage,
    UnderstandingProducer,
    WholeTextReply,
    converted_score,
    reach_score,
    said_score,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    CutMode,
    Keeping,
    TakenCut,
    keeping,
)
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.matters import InProgressEntry
from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock
from ai_assistant.orchestration.said import Recorded, Said
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.story_links import Candidates, ShortView
from ai_assistant.orchestration.understanding import (
    UNDERSTANDING_PROMPT,
    Fetched,
    KeptFrom,
    LineMessage,
    Shown,
    SuppliedWindow,
    TranscriptWindow,
    UnderstandingStage,
    understanding_blocks,
)
from ai_assistant.testing import OWNERS_SCORE, FakeModelProvider, default_prompt
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS, rescored

if TYPE_CHECKING:
    from ai_assistant.core.types import EpisodicMemory, LevelField, Memory
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.work_facts import ReadSender

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
EVENTS: Final = ChannelIdentity(channel_type="informational_event", instance_id="calendar")
BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
EMPTY: Final = SuppliedWindow(ChannelContext())
#: A cut of anyone, as a work in a chat set to anyone linked to nothing narrower takes.
CUT: Final = Keeping(bound=ANYONE, against="cut")
#: The same cut where the voices' ground decides, its say and level the owner's at normal:
#: a record naming the owner at weak is below it on strength (ADR-0409 §2:1, §2:5).
VOICES: Final = Keeping(
    bound=ANYONE, against="cut", said=Said(say=OWNERS_SAY, level=Sureness.NORMAL)
)
WORK_ID: Final = "0c3b9f4e-7a51-4d1f-8e2a-5b6c7d8e9f01"
CUES: Final = (RecallCue.ACTIVATION_INPUT,)


def _meant(meaning: str) -> tuple[ActivationUnderstanding, ...]:
    return (
        ActivationUnderstanding(
            version=1,
            recorded_at=AT,
            producer=UnderstandingProducer.INTERPRETATION,
            meaning=meaning,
            score=reach_score(None),
        ),
    )


def _message(position: int, text: str, *, owner: bool) -> TranscriptMessage:
    return TranscriptMessage(
        conversation_id="c-1",
        position=position,
        written_at=AT - timedelta(minutes=10 - position),
        author=MessageAuthor.USER,
        text=text,
        device_id="phone",
        message_id=f"m-{position}",
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE if owner else Placement()),
        replies_to=None if position == 1 else 1,
    )


def _weak[M: TranscriptMessage | EpisodicMemory | Memory](record: M) -> M:
    """``record`` naming the owner at weak: below :data:`VOICES` on strength alone."""
    return rescored(record, level=Sureness.WEAK)


def _item(record: EpisodicMemory | Memory) -> RecalledItem:
    return RecalledItem(
        kind=MemoryKind(record.kind),
        id=record.id,
        excerpt="x",
        provenance=RecallProvenance.USER,
        standing=BeliefBand.ASSERTED,
        rests_on_recorded_external_content=False,
        found_by=CUES,
        score=record.score,
    )


def _recall(*records: EpisodicMemory | Memory) -> ActivationRecall:
    return ActivationRecall(
        outcome=RecallOutcome.FOUND, cues=CUES, items=tuple(_item(one) for one in records)
    )


def _fetched(
    episodes: tuple[EpisodicMemory, ...] | None = (),
    recalled: tuple[EpisodicMemory | Memory, ...] = (),
) -> Fetched:
    ids = tuple(one.id for one in (*(episodes or ()), *recalled))
    return Fetched(episodes=episodes, recalled=recalled, fetched=ids, missing=())


def _note(
    note_id: int, text: str, placement: Placement, level: LevelField = LOWERS_NOTHING
) -> StoryNote:
    return StoryNote(
        note_id=note_id,
        text=text,
        author=StoryNoteAuthor.PLANNING,
        written_during="a-1",
        outside=False,
        written_at=AT,
        score=converted_score(OWNERS_SAY, level, placement),
    )


def _entry(activation_id: str, label: PeopleSet) -> InProgressEntry:
    return InProgressEntry(
        activation_id=activation_id,
        channel=CHAT,
        input=None,
        acted=False,
        parties=None,
        labels=(label,),
        score=ANYONE,
        # ADR-0417 §6:2: the inputs' score a running referent naming it carries.
        input_score=reach_score(None),
    )


async def _render(channel: ChannelIdentity = EVENTS, **handed: Any) -> Rendered:
    """The user message the stage renders from what it is handed."""
    model = FakeModelProvider(reply=STATED_PROPOSAL)
    stage = UnderstandingStage(
        model=TextAsStructured(model),
        excerpt_chars=2000,
        prompt=default_prompt(UNDERSTANDING_PROMPT),
    )
    given: dict[str, Any] = {
        "window": EMPTY,
        "audience": BOUNDED,
        "episodes": (),
        "version": 1,
        "now": lambda: AT,
        "deadline": asyncio.get_running_loop().time() + 60,
    }
    given.update(handed)
    await stage.understand("Is the trip on?", channel=channel, **given)
    return Rendered(model.calls[0].messages[1].content)


def _work(*labels: PeopleSet, senders: tuple[ReadSender, ...] = (OWNER_READ,)) -> ActivationState:
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=senders,
        labels=labels,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )


# --- what a run keeps back by -----------------------------------------------------------


def test_a_counting_engine_keeps_nothing_back() -> None:
    """§6:2: while the mode counts, every stage puts in front what it puts today."""
    assert keeping(_work(ANYONE, senders=()), CutMode.COUNT, say_check=SayCheckMode.COUNT) is None


def test_a_work_with_a_sender_is_bounded_by_its_floor_on_its_first_pass() -> None:
    """ADR-0412 §3:2, superseding §2:2: its first pass is bounded by its starting privacy,
    and what a fetch returned is never kept back for it; in the person's own private chat
    at its default privacy, which admits everything the person may see, nothing is."""
    assert keeping(_work(ANYONE), CutMode.DECIDE, say_check=SayCheckMode.COUNT) == Keeping(
        bound=ANYONE, against="floor"
    )
    assert keeping(_work(OWNER), CutMode.DECIDE, say_check=SayCheckMode.COUNT) is None


def test_a_work_with_no_sender_is_bounded_by_its_floor_on_its_first_pass() -> None:
    """§2:2's last limb, §2:5: a task's, an approval's outcome's or an event's work."""
    assert keeping(
        _work(ANYONE, senders=()), CutMode.DECIDE, say_check=SayCheckMode.COUNT
    ) == Keeping(bound=ANYONE, against="floor", fetch_floor=ANYONE)


def test_after_the_first_pass_every_run_is_bounded_by_the_cut_as_it_stands() -> None:
    """§2:3: the cut met with each later join's label; a work with no sender fetches by its
    floor still (§2:4)."""
    sender = _work(ANYONE)
    sender.take_cut(TakenCut(people=ANYONE, links=0, unread=0, first_pass=()))
    assert keeping(sender, CutMode.DECIDE, say_check=SayCheckMode.COUNT) == Keeping(
        bound=ANYONE, against="cut"
    )
    nobody = _work(ANYONE, senders=())
    nobody.take_cut(TakenCut(people=ANYONE, links=0, unread=0, first_pass=()))
    assert keeping(nobody, CutMode.DECIDE, say_check=SayCheckMode.COUNT) == Keeping(
        bound=ANYONE, against="cut", fetch_floor=ANYONE
    )


def test_a_work_with_no_labelled_input_is_bounded_by_its_derived_floor() -> None:
    """ADR-0431 §3:1: a pass built with no labels still has a floor, the reach its score
    derives, anyone here, and is bounded by it; only no work at all bounds nothing."""
    assert keeping(_work(senders=()), CutMode.DECIDE, say_check=SayCheckMode.COUNT) == Keeping(
        bound=ANYONE, against="floor", fetch_floor=ANYONE
    )
    assert keeping(None, CutMode.DECIDE, say_check=SayCheckMode.COUNT) is None


def test_an_input_is_never_kept_back_nor_a_fetch_by_the_cut() -> None:
    """§2:3's last sentence and §2:4: the cut keeps back neither; a no-sender floor does.

    Set beside another work's entry, a kind no bound store returns, which the same cut
    keeps back (ADR-0449 §5:1).
    """
    owners_input = Block(kind=BlockKind.INPUT, people=OWNER)
    owners_result = Block(kind=BlockKind.RESULT, people=OWNER, fetched=True)
    assert CUT.keeps(owners_input)
    assert CUT.keeps(owners_result)
    assert not CUT.keeps(Block(kind=BlockKind.WORK, people=OWNER))
    floor = Keeping(bound=ANYONE, against="cut", fetch_floor=ANYONE)
    assert not floor.keeps(owners_result)
    assert floor.keeps(owners_input)


def test_a_cut_that_could_not_be_read_keeps_nothing_back() -> None:
    """A cut narrowed to no one for a read it could not make: nothing is below it."""
    nobody = Keeping(bound=NO_ONE, against="cut")
    assert nobody.keeps(Block(kind=BlockKind.EPISODE, people=NO_ONE))
    assert nobody.keeps(Block(kind=BlockKind.EPISODE, people=OWNER))


# --- each block understanding renders, kept and kept back ---------------------------------


async def test_a_window_message_below_the_cut_is_under_no_label() -> None:
    """The place window's earlier messages, each decided by its score: one kept back, here
    on the voices' limb, is left out, the next takes ``H1``, and a reply to it names
    nothing."""
    window = TranscriptWindow(
        conversation=CHAT,
        messages=(
            _weak(_message(1, "Book the surprise for Ada.", owner=True)),
            _message(2, "And the campsite?", owner=False),
        ),
    )
    shown = Shown(VOICES)

    kept = shown.window(window)

    assert isinstance(kept, TranscriptWindow)
    assert [one.position for one in kept.messages] == [2]
    assert shown.kept_back == [BlockKind.MESSAGE]
    rendered = await _render(channel=CHAT, window=kept)
    knowledge = rendered.tags("Stimulus origin knowledge", "message")
    assert [(one.get("label"), one.text, one.get("replies_to")) for one in knowledge] == [
        ("H1", "And the campsite?", None)
    ]
    assert "surprise" not in rendered.content


def test_a_line_message_is_decided_by_what_its_window_recorded() -> None:
    """A line's message by the people, say and level its window built; one that came with
    the input, one it quotes, is the input's and never below.

    Its people no longer keep it back under the cut (ADR-0449 §5:2, ADR-0457 §2:1); on
    ``main`` the floor keeping's people limb kept the owner's back. Its say and level do,
    on the voices' limb.
    """
    weak = Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK))
    window = TranscriptWindow(
        conversation=CHAT,
        messages=(
            LineMessage(
                position=1, written_at=AT, author=MessageAuthor.USER, text="a", people=weak
            ),
            LineMessage(
                position=2,
                written_at=AT,
                author=MessageAuthor.USER,
                text="b",
                people=scored(ANYONE),
            ),
        ),
        replied_to=(
            LineMessage(position=3, written_at=AT, author=MessageAuthor.USER, text="quoted"),
        ),
    )

    assert Shown(CUT).window(window) is window

    kept = Shown(VOICES).window(window)

    assert isinstance(kept, TranscriptWindow)
    assert [one.position for one in kept.messages] == [2]
    assert [one.position for one in kept.replied_to] == [3]


def test_a_supplied_window_is_the_input_s_and_handed_whole() -> None:
    """The coordinator's reading 4: what a channel supplied with an input is that input."""
    assert Shown(CUT).window(EMPTY) is EMPTY


async def test_episodes_and_recalled_records_below_the_cut_leave_no_gap_in_the_labels() -> None:
    """Each stored record by its score: the episode window's and recall's, decided once each,
    here on the voices' limb, and the labels the stage mints run on over what is kept."""
    private = _weak(episode("a-1", placement=OWNER_ONLY, text="Ada's surprise party"))
    public = episode("a-2", text="Riverside campsite")
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))
    plain = memory("m-2", "The canoe holds two.")
    every = _fetched(episodes=(private, public), recalled=(secret, plain))
    shown = Shown(VOICES)

    kept = shown.fetched(every)
    recall = shown.recall(_recall(secret, plain), every, kept)

    assert kept.episodes == (public,)
    assert kept.recalled == (plain,)
    assert kept.fetched == every.fetched
    assert shown.kept_back == [BlockKind.EPISODE, BlockKind.MEMORY]
    assert recall is not None
    assert [item.id for item in recall.items] == ["m-2"]
    rendered = await _render(episodes=kept.episodes, recall=recall, recalled=kept.recalled)
    assert rendered.labelled("Short-term memory") == ["P1"]
    assert rendered.labelled("Recalled memories") == ["M1"]
    assert "Ada" not in rendered.content


async def test_recall_whose_every_find_was_kept_back_says_only_that_nothing_is_shown() -> None:
    """Handed as a recall that kept nothing, it says only that nothing is shown (ADR-0353
    §8:2): never that anything was found and not shown, nor that recall found nothing. Kept
    back on the voices' limb."""
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))
    every = _fetched(recalled=(secret,))
    shown = Shown(VOICES)

    kept = shown.fetched(every)
    recall = shown.recall(_recall(secret), every, kept)

    assert recall == ActivationRecall(outcome=RecallOutcome.NOTHING_FOUND, cues=CUES)
    assert shown.kept_from == {KeptFrom.RECALLED}
    rendered = await _render(recall=recall, recalled=kept.recalled, kept_from=shown.kept_from)
    assert rendered.section("Recalled memories") == "Nothing is shown."


async def test_a_matter_keeps_what_is_not_below_and_a_kept_back_summary_is_withheld() -> None:
    """Point 6's ruling: a summary kept back renders as today's withheld summary (ADR-0304
    §4:2); each note and latest episode by its own score, dropped silently. Each kept back
    on the voices' limb."""
    view = ShortView(
        story_id="s-1",
        header_score=ANYONE,
        lines=(StorySummaryLine(text="Ada's surprise party."),),
        notes=(
            _note(1, "Keep it from Ada.", OWNERS_SCORE, Sureness.WEAK),
            _note(2, "Bring a cake.", Placement()),
        ),
        episodes=(
            _weak(episode("a-1", placement=OWNER_ONLY, understanding=_meant("Plans Ada's party."))),
            episode("a-2", understanding=_meant("Orders a cake.")),
        ),
        written=True,
        summary_version=3,
        summary_score=Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK)),
        story_score=OWNERS_STAMPS,
    )
    shown = Shown(VOICES)

    stories = shown.stories(Candidates(views=(view,)))

    assert stories is not None
    (kept,) = stories.views
    assert (kept.lines, kept.withheld, kept.written) == ((), True, True)
    assert [note.note_id for note in kept.notes] == [2]
    assert [one.id for one in kept.episodes] == ["activation:a-2"]
    assert shown.kept_back == [BlockKind.SUMMARY, BlockKind.NOTE, BlockKind.EPISODE]
    rendered = await _render(stories=stories)
    (matter,) = rendered.containers("Matters")
    assert [(tag.name, tag.get("withheld"), tag.text) for tag in matter.tags] == [
        ("summary", "yes", None),
        ("note", None, "Bring a cake."),
        ("latest", None, "Orders a cake."),
    ]
    assert "Ada" not in rendered.content


def test_a_summary_whose_score_was_not_read_is_kept_back() -> None:
    """A summary version whose score could not be read in time is no one's, never wider:
    a stranger's say at none (``UNREAD``), below the voices' limb's owner's say."""
    view = ShortView(
        story_id="s-1",
        header_score=ANYONE,
        lines=(StorySummaryLine(text="A trip."),),
        notes=(),
        episodes=(),
        written=True,
        summary_version=1,
        story_score=OWNERS_STAMPS,
    )
    stories = Shown(VOICES).stories(Candidates(views=(view,)))
    assert stories is not None
    assert stories.views[0].withheld


async def test_a_matter_whose_own_record_is_below_the_cut_is_shown() -> None:
    """ADR-0449 §5:2, ADR-0457 §2:1: a matter is a kind a bound store returns, so a header
    below the cut, or one whose score was not carried and is no one's, is no longer kept
    back: each is rendered under its label, and none is counted. On ``main`` the floor
    keeping's people limb kept both back, and neither was shown at all."""
    kept = ShortView(
        story_id="s-2",
        header_score=ANYONE,
        lines=(),
        notes=(),
        episodes=(),
        written=False,
        story_score=OWNERS_STAMPS,
    )
    private = replace(kept, story_id="s-1", header_score=OWNER)
    unread = replace(kept, story_id="s-3", header_score=None)
    shown = Shown(CUT)

    stories = shown.stories(Candidates(views=(private, kept, unread)))

    assert stories is not None
    assert [one.story_id for one in stories.views] == ["s-1", "s-2", "s-3"]
    assert shown.kept_back == []
    assert shown.kept_from == frozenset()
    rendered = await _render(stories=stories)
    assert [one.label for one in rendered.containers("Matters")] == ["S1", "S2", "S3"]


def test_a_matter_whose_parts_are_all_kept_is_handed_as_it_was() -> None:
    view = ShortView(
        story_id="s-1",
        header_score=ANYONE,
        lines=(StorySummaryLine(text="A trip."),),
        notes=(),
        episodes=(episode("a-2", understanding=_meant("Plans a trip.")),),
        written=True,
        summary_version=1,
        summary_score=scored(ANYONE),
        story_score=OWNERS_STAMPS,
    )
    stories = Shown(CUT).stories(Candidates(views=(view,)))
    assert stories is not None
    assert stories.views[0] is view


async def test_another_work_below_the_cut_is_left_out_and_no_count_of_more_is_shown() -> None:
    """Point 6's ruling on counts: how many more run is the matters' count, made before any
    record is decided, so a bounded run shows none rather than one that tells of a work."""
    shown = Shown(CUT)

    running, more = shown.running((_entry("a-8", OWNER), _entry("a-9", ANYONE)), 3)

    assert [one.activation_id for one in running] == ["a-9"]
    assert more == 0
    assert shown.kept_back == [BlockKind.WORK]
    rendered = await _render(running=running, running_more=more)
    assert [one["label"] for one in rendered.concurrent()] == ["R1"]
    assert "more are running" not in rendered.section("Concurrent stimuli")


async def test_the_person_block_is_shown_only_where_its_profile_is_kept() -> None:
    """Every line of always in mind is read from the profile: kept back, here on the
    voices' limb, the block is not shown, its pinned memories with it."""
    pinned = memory("m-pin", "Eats no meat.")
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(
            name="Robin Vale", score=converted_score(OWNERS_SAY, Sureness.WEAK, OWNERS_SCORE)
        ),
        kept=(KeptInMind(memory=pinned, pinned=True),),
    )
    shown = Shown(VOICES)

    assert shown.person(person) is None
    assert shown.kept_back == [BlockKind.PROFILE, BlockKind.MEMORY]
    rendered = await _render(person=shown.person(person))
    assert "Robin" not in rendered.content
    assert "Eats no meat" not in rendered.content


async def test_a_pinned_memory_below_the_cut_is_left_out_and_the_next_takes_its_label() -> None:
    """Kept back on the voices' limb."""
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))
    plain = memory("m-2", "Eats no meat.")
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(
            name="Robin Vale", score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement())
        ),
        kept=(KeptInMind(memory=secret, pinned=True), KeptInMind(memory=plain, pinned=True)),
    )
    shown = Shown(VOICES)

    kept = shown.person(person)

    assert kept is not None
    assert kept.pinned == (plain,)
    assert shown.kept_back == [BlockKind.MEMORY]
    rendered = await _render(person=kept)
    assert rendered.labelled("Always in mind") == ["M1"]
    assert "Ada" not in rendered.content


def test_the_place_s_person_is_not_named_from_a_profile_kept_back() -> None:
    """ADR-0375 §6:3's name, read from a profile: kept back, here on the voices' limb, the
    place is named in ADR-0353 §4:1's words."""
    shown = Shown(VOICES)
    assert (
        shown.place_named(
            (
                "Robin",
                profile_of(
                    name="Robin", score=converted_score(OWNERS_SAY, Sureness.WEAK, OWNERS_SCORE)
                ),
            )
        )
        is None
    )
    named = (
        "Robin",
        profile_of(name="Robin", score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement())),
    )
    assert shown.place_named(named) is named


async def test_the_work_s_own_inputs_are_never_kept_back() -> None:
    """§2:3: a joined input labelled the owner's, under a cut of anyone, is rendered whole."""
    joined = JoinedInput(
        joined_at=AT,
        channel=CHAT,
        messages=(
            RecordedInputMessage(
                text="and the surprise for Ada?",
                sent_at=AT,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING, (OWNER,)),
            ),
        ),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, (OWNER,)),
    )
    blocks = understanding_blocks(
        trigger=None,
        joined=(joined,),
        window=EMPTY,
        audience=BOUNDED,
        episodes=(),
        recalled=(),
        stories=(),
        running=(),
        person=None,
    )
    assert (blocks[1].kind, blocks[1].people) == (BlockKind.INPUT, OWNER)
    assert all(CUT.keeps(one) for one in blocks)
    rendered = await _render(joined=(joined,))
    assert "and the surprise for Ada?" in rendered.stimulus


async def test_every_block_a_bounded_run_is_handed_is_kept() -> None:
    """The blocks listed from what :class:`Shown` hands back are those the run renders, and
    none is below: the mark meets only what the model was shown (§3:1).

    Another work's entry below the cut is kept back and listed nowhere; every record of a
    kind a bound store returns is listed, the owner's among them (ADR-0449 §5:2, ADR-0457
    §2:1). On ``main`` the floor keeping's people limb kept each of the owner's back.
    """
    window = TranscriptWindow(
        conversation=CHAT,
        messages=(_message(1, "x", owner=True), _message(2, "y", owner=False)),
    )
    every = _fetched(
        episodes=(episode("a-1", placement=OWNER_ONLY), episode("a-2")),
        recalled=(memory("m-1", "x", placement=OWNERS_SCORE), memory("m-2", "y")),
    )
    view = ShortView(
        story_id="s-1",
        header_score=ANYONE,
        lines=(StorySummaryLine(text="A trip."),),
        notes=(_note(1, "n", OWNERS_SCORE),),
        episodes=(episode("a-3", placement=OWNER_ONLY, understanding=_meant("m")),),
        written=True,
        summary_version=1,
        summary_score=scored(OWNER),
        story_score=OWNERS_STAMPS,
    )
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(
            name="Robin", score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement())
        ),
        kept=(KeptInMind(memory=memory("m-3", "z", placement=OWNERS_SCORE), pinned=True),),
    )
    shown = Shown(CUT)
    kept = shown.fetched(every)
    stories = shown.stories(Candidates(views=(view,)))
    running, _ = shown.running((_entry("a-8", OWNER),), 0)

    blocks = understanding_blocks(
        trigger=None,
        joined=(),
        window=shown.window(window),
        audience=BOUNDED,
        episodes=kept.episodes,
        recalled=kept.recalled,
        stories=() if stories is None else stories.views,
        running=running,
        person=shown.person(person),
    )

    assert all(CUT.keeps(one) for one in blocks)
    assert shown.kept_back == [BlockKind.WORK]
    assert [(one.kind, one.people) for one in blocks] == [
        (BlockKind.INPUT, ANYONE),
        (BlockKind.MESSAGE, OWNER),
        (BlockKind.MESSAGE, ANYONE),
        (BlockKind.PROFILE, ANYONE),
        (BlockKind.MEMORY, OWNER),  # the pinned memory
        (BlockKind.EPISODE, OWNER),
        (BlockKind.EPISODE, ANYONE),
        (BlockKind.MEMORY, OWNER),
        (BlockKind.MEMORY, ANYONE),
        (BlockKind.MATTER, OWNER),  # its note, summary and latest episode the owner's
    ]


# --- the counting mode -------------------------------------------------------------------


async def test_with_no_keeping_every_record_is_handed_as_it_was() -> None:
    """While the mode counts, and for a run it does not bound, nothing a run is handed
    changes: every method hands back the very object it was given, so the stage renders
    byte for byte what it renders today."""
    window = TranscriptWindow(conversation=CHAT, messages=(_message(1, "x", owner=True),))
    every = _fetched(
        episodes=(episode("a-1", placement=OWNER_ONLY),),
        recalled=(memory("m-1", "x", placement=OWNERS_SCORE),),
    )
    recall = _recall(*every.recalled)
    candidates = Candidates(
        views=(
            ShortView(
                story_id="s-1",
                lines=(),
                notes=(),
                episodes=(),
                summary_score=scored(NO_ONE),
                story_score=OWNERS_STAMPS,
            ),
        )
    )
    running = (_entry("a-8", OWNER),)
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(score=OWNERS_STAMPS),
    )
    named = (
        "Robin",
        profile_of(name="Robin", score=OWNERS_STAMPS),
    )
    shown = Shown(None)

    assert shown.window(window) is window
    assert shown.fetched(every) is every
    assert shown.recall(recall, every, every) is recall
    assert shown.stories(candidates) is candidates
    assert shown.running(running, 4) == (running, 4)
    assert shown.running(running, 4)[0] is running
    assert shown.person(person) is person
    assert shown.place_named(named) is named
    assert shown.kept_back == []
    assert shown.kept_from == frozenset(), "no note or clause is told of any part"
    before = await _render(channel=CHAT, window=window, recall=recall, recalled=every.recalled)
    after = await _render(
        channel=CHAT,
        window=shown.window(window),
        recall=shown.recall(recall, every, shown.fetched(every)),
        recalled=shown.fetched(every).recalled,
        kept_from=shown.kept_from,
    )
    assert after.content == before.content
