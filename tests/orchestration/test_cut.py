"""Each block's people, the cut, and their count (ADR-0394 §2:1, §4:1, §4:2, §6).

:func:`~ai_assistant.orchestration.cut.people_of` is the one place a block's people are
decided; :func:`~ai_assistant.orchestration.cut.take_cut` takes a work's cut through its
bound stores; :func:`~ai_assistant.orchestration.cut.counted_run` keeps it on the
activation's state and writes §6:3's two events while the mode counts.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from said_support import scored
from story_support import (
    AT,
    OWNER_ONLY,
    activation,
    episode,
    failing,
    memory_of,
    story,
)
from structlog.testing import capture_logs

from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNKNOWN,
    ActivationUnderstanding,
    Attestation,
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    DeletedMessage,
    EpisodicMemory,
    JoinedInput,
    Memory,
    MemorySource,
    MessageAuthor,
    NewConversation,
    PeopleSet,
    Placement,
    PlacementSetter,
    Provenance,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    Score,
    SemanticMemory,
    Stamp,
    StoryActor,
    StoryMember,
    StoryNote,
    StoryNoteAuthor,
    TextChannelPayload,
    TranscriptMessage,
    UnderstandingProducer,
    Viewers,
    WholeTextReply,
    converted_score,
    reach_score,
    said_score,
)
from ai_assistant.orchestration import cut, read_allowance
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.cut import (
    CUT_COUNTED,
    NO_BOUND_STORE,
    RUN_COUNTED,
    Block,
    BlockKind,
    BlockList,
    TakenCut,
    below,
    counted_run,
    handed_understanding,
    kept_back,
    people_kind,
    people_of,
    take_cut,
)
from ai_assistant.orchestration.matters import InProgressEntry
from ai_assistant.orchestration.story_links import ShortView
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE, FakeMemoryStore, FakeStoryStore
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import (
    NO_ONES_STAMPS,
    OWNERS_STAMPS,
    placed_home_stamps,
    with_its_parts,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.types import Sight
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.work_facts import ReadSender

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
#: A score narrowed to no one, as a person's act may set it (ADR-0217 §1's table).
NO_ONES: Final = Placement(reach=NO_ONE, set_by=PlacementSetter.OWNER_ACT, set_at=AT)


def _no_ones[R: EpisodicMemory | Memory](record: R) -> R:
    """``record`` below every cut: ADR-0417 §9's note converts a person's reach of no one
    to that person alone, so a record of no one is stamped :data:`NO_ONES_STAMPS`, an
    episode's parts' stamps taken in beside it (ADR-0417 §4:13), its privacy still no one's."""
    copied: object = record.model_copy(update={"score": NO_ONES_STAMPS})
    if isinstance(copied, EpisodicMemory):
        copied = with_its_parts(copied)
    return copied  # type: ignore[return-value]  # a copy of ``record``, of its own type


#: The text of the work's input, which no event may carry.
WORDS: Final = "the surprise party is on Friday"
WORK_ID: Final = "9b1c3f6e-2f44-4f0f-9d6a-2d1b7c1f4a10"


def _trigger(*labels: PeopleSet) -> RecordedChannelTrigger:
    return RecordedChannelTrigger(
        target=CHAT,
        channel=CHAT,
        payload=RecordedTextInput(text=WORDS),
        context=ChannelContext(),
        reply=WholeTextReply(),
        parties=(),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, labels),
    )


def _joined(*labels: PeopleSet) -> JoinedInput:
    return JoinedInput(
        joined_at=AT,
        channel=CHAT,
        messages=(
            RecordedInputMessage(
                text="and Saturday?",
                sent_at=AT,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING, labels),
            ),
        ),
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, labels),
    )


def _note(placement: Placement) -> StoryNote:
    return StoryNote(
        note_id=1,
        text="a note",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-1",
        outside=False,
        written_at=AT,
        # ADR-0417 §9's note: a person's reach of no one comes back that person alone.
        score=NO_ONES_STAMPS
        if placement.reach == NO_ONE
        else converted_score(OWNERS_SAY, LOWERS_NOTHING, placement),
    )


def _transcript(position: int, placement: Placement) -> TranscriptMessage:
    return TranscriptMessage(
        conversation_id="c-1",
        position=position,
        written_at=AT - timedelta(minutes=5),
        author=MessageAuthor.USER,
        text="Find a campsite.",
        device_id="phone",
        message_id=f"m-{position}",
        score=(
            # ADR-0417 §9: a reach of no one converts to its speaker alone, so a message
            # nobody sees is Unknown's stamp with no viewers.
            NO_ONES_STAMPS
            if not placement.reach.is_anyone and not placement.reach.people
            else converted_score(OWNERS_SAY, LOWERS_NOTHING, placement)
        ),
    )


def _view(*, summary: PeopleSet | None, lines: bool = True, **parts: Any) -> ShortView:
    from ai_assistant.core.types import StorySummaryLine  # noqa: PLC0415 — one case's line

    return ShortView(
        story_id="s-1",
        lines=(StorySummaryLine(text="A trip."),) if lines else (),
        notes=parts.get("notes", ()),
        episodes=parts.get("episodes", ()),
        written=summary is not None,
        summary_version=None if summary is None else 1,
        summary_score=None if summary is None else scored(summary),
        story_score=OWNERS_STAMPS,
    )


def _entry(*labels: PeopleSet, score: PeopleSet | None) -> InProgressEntry:
    return InProgressEntry(
        activation_id="a-9",
        channel=CHAT,
        input=None,
        acted=False,
        parties=None,
        labels=labels,
        score=score,
    )


# --- a block's people (§2:1) ------------------------------------------------------------


def test_an_input_s_people_are_the_meet_of_its_labels() -> None:
    assert people_of(_trigger(ANYONE, OWNER)) == OWNER
    assert people_of(_joined(OWNER)) == OWNER
    assert people_of(_trigger(ANYONE)) == ANYONE


def test_an_input_that_records_no_label_is_anyone_s_and_still_never_below() -> None:
    assert people_of(_trigger()) == ANYONE
    assert not kept_back(Block(kind=BlockKind.INPUT, people=NO_ONE), OWNER)


@pytest.mark.parametrize(
    ("placement", "people"), [(Placement(), ANYONE), (OWNERS_SCORE, OWNER), (NO_ONES, NO_ONE)]
)
def test_a_stored_record_s_people_are_its_score(placement: Placement, people: PeopleSet) -> None:
    # ADR-0417 §9's note: a person's reach of no one comes back that person alone, so the
    # no one's episode and memory are stamped so (:func:`_no_ones`).
    stored = (
        episode("a-1", placement=placement),
        memory("m-1", "Eats no meat.", placement=placement),
    )
    if people.is_no_one:
        stored = (_no_ones(stored[0]), _no_ones(stored[1]))
    assert [people_of(one) for one in stored] == [people, people]
    assert people_of(_transcript(1, placement)) == people
    assert people_of(_note(placement)) == people
    # ADR-0419 §2:4: a profile's people are its parts'; a person's reach of no one converts
    # to that person alone (ADR-0417 §9's note), so the no one's part is Unknown's.
    part = (
        Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.named(())))
        if people.is_no_one
        else converted_score(OWNERS_SAY, LOWERS_NOTHING, placement)
    )
    assert people_of(profile_of(name="Robin", score=part)) == people


def test_a_minted_record_and_a_deleted_message_s_marker_are_anyone_s() -> None:
    minted = SemanticMemory(
        id="minted-1",
        content="Riverside has space.",
        fact="Riverside has space.",
        provenance=Provenance(
            source=MemorySource.EXTERNAL,
            confidence=0.5,
            last_updated=AT,
            attestation=Attestation(reported_by="search", reported_at=AT),
        ),
    )
    assert people_of(minted) == ANYONE
    assert people_of(DeletedMessage(conversation_id="c-1", position=3)) == ANYONE


def test_a_people_set_its_reader_recorded_is_taken_as_recorded() -> None:
    assert people_of(OWNER) == OWNER
    assert people_of(NO_ONE) == NO_ONE


def test_a_short_view_s_people_are_the_meet_of_what_it_is_built_from() -> None:
    assert people_of(_view(summary=ANYONE)) == ANYONE
    assert people_of(_view(summary=OWNER)) == OWNER
    assert people_of(_view(summary=ANYONE, notes=(_note(OWNERS_SCORE),))) == OWNER
    assert people_of(_view(summary=ANYONE, episodes=(_no_ones(episode("a-1")),))) == NO_ONE


def test_a_short_view_showing_no_summary_line_is_not_bounded_by_its_summary() -> None:
    assert people_of(_view(summary=NO_ONE, lines=False)) == ANYONE
    assert people_of(_view(summary=None, lines=False)) == ANYONE


def test_another_work_s_entry_is_the_meet_of_its_labels_and_its_episode_s_score() -> None:
    """The coordinator's reading 3."""
    assert people_of(_entry(ANYONE, score=ANYONE)) == ANYONE
    assert people_of(_entry(ANYONE, score=OWNER)) == OWNER
    assert people_of(_entry(OWNER, score=None)) == OWNER
    assert people_of(_entry(score=None)) == ANYONE


# --- below, and the block list ------------------------------------------------------------


@pytest.mark.parametrize(
    ("people", "bound", "is_below"),
    [
        (OWNER, ANYONE, True),
        (NO_ONE, OWNER, True),
        (NO_ONE, ANYONE, True),
        (ANYONE, OWNER, False),
        (OWNER, OWNER, False),
        (ANYONE, ANYONE, False),
        (NO_ONE, NO_ONE, False),
    ],
)
def test_a_block_is_below_a_set_its_people_do_not_take_in(
    people: PeopleSet, bound: PeopleSet, is_below: bool
) -> None:
    """ADR-0372 §6:4: below where its people do not take in everyone in the set.

    The floor keeping tests it so over a kind no bound store returns, as built (ADR-0449
    §5:1), and never over a kind a bound store returns, which the work's ``covers`` bound
    holds to (§5:2): an episode is kept back by no cut."""
    assert below(people, bound) is is_below
    for kind in NO_BOUND_STORE:
        assert kept_back(Block(kind=kind, people=people), bound) is is_below
    assert not kept_back(Block(kind=BlockKind.EPISODE, people=people), bound)


def test_a_work_s_own_input_is_never_kept_back() -> None:
    """§2:3's last sentence."""
    assert not kept_back(Block(kind=BlockKind.INPUT, people=OWNER), ANYONE)


def test_a_people_set_s_kind_is_a_code() -> None:
    assert [people_kind(one) for one in (ANYONE, OWNER, NO_ONE, None)] == [
        "anyone",
        "owner",
        "no_one",
        "unset",
    ]
    assert people_kind(PeopleSet.named(people=("p-2",))) == "named"


def test_a_block_list_holds_each_record_once_in_the_order_met() -> None:
    held = BlockList()
    held.add("m-1", BlockKind.MEMORY, scored(OWNER))
    held.add("e-1", BlockKind.EPISODE, scored(ANYONE))
    held.add("m-1", BlockKind.MEMORY, scored(ANYONE))
    assert held.blocks == (
        Block(kind=BlockKind.MEMORY, people=OWNER),
        Block(kind=BlockKind.EPISODE, people=ANYONE),
    )


# --- the cut (§4:1, §4:2) -----------------------------------------------------------------


def _stories() -> FakeStoryStore:
    ids = iter(range(1, 100))
    return FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids)}")


async def _story(stories: FakeStoryStore, *members: StoryMember) -> str:
    outcome = await stories.create(
        members,
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert outcome.story_id is not None
    return outcome.story_id


async def _cut(
    links: tuple[StoryMember, ...],
    memory: FakeMemoryStore,
    stories: FakeStoryStore | None,
    *,
    floor: PeopleSet = ANYONE,
) -> TakenCut:
    sight = _work().sight
    assert sight is not None
    return await take_cut(
        floor,
        links,
        first_pass=(),
        stories=None if stories is None else stories.bound(sight),
        memory=memory.bound(sight),
    )


async def test_with_no_link_the_cut_is_the_floor() -> None:
    taken = await _cut((), FakeMemoryStore(now=lambda: AT), _stories(), floor=OWNER)
    assert (taken.people, taken.links, taken.unread) == (OWNER, 0, 0)


async def test_an_episode_link_leaves_the_cut_its_floor() -> None:
    """ADR-0412 §3:3: no linked episode's score is read for the cut."""
    memory = await memory_of(episode("a-1", placement=OWNER_ONLY))
    taken = await _cut((activation("a-1"),), memory, _stories())
    assert (taken.people, taken.links, taken.unread) == (ANYONE, 1, 0)


async def test_a_story_link_leaves_the_cut_its_floor() -> None:
    """ADR-0412 §3:3: no story's audience is read for the cut."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("a-2"))
    memory = await memory_of(episode("a-1"), episode("a-2", placement=OWNER_ONLY))
    taken = await _cut((story(trip),), memory, stories)
    assert (taken.people, taken.links) == (ANYONE, 1)


async def test_a_story_whose_members_are_anyone_s_leaves_the_floor() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    memory = await memory_of(episode("a-1"))
    assert (await _cut((story(trip),), memory, stories)).people == ANYONE


async def test_a_story_member_s_audience_narrows_nothing() -> None:
    """ADR-0412 §3:3: nor any story member's, however narrow."""
    stories = _stories()
    inner = await _story(stories, activation("a-2"))
    outer = await _story(stories, activation("a-1"), story(inner))
    memory = await memory_of(episode("a-1"), _no_ones(episode("a-2")))
    assert (await _cut((story(outer),), memory, stories)).people == ANYONE


async def test_a_member_the_bound_store_does_not_give_back_narrows_nothing() -> None:
    """§4:2: as one whose episode is gone (ADR-0289 §4:7)."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("gone"))
    memory = await memory_of(episode("a-1"))
    taken = await _cut((story(trip), story("story-never"), activation("gone-too")), memory, stories)
    assert (taken.people, taken.links, taken.unread) == (ANYONE, 3, 0)


async def test_a_record_at_an_episode_s_address_of_another_activation_narrows_nothing() -> None:
    memory = await memory_of(
        episode("a-2", placement=OWNER_ONLY).model_copy(update={"id": "activation:a-1"})
    )
    assert (await _cut((activation("a-1"),), memory, _stories())).people == ANYONE


async def test_the_cut_is_never_wider_than_the_floor() -> None:
    memory = await memory_of(episode("a-1"))
    assert (await _cut((activation("a-1"),), memory, _stories(), floor=OWNER)).people == OWNER


@pytest.mark.parametrize("method", ["view"])
async def test_a_story_store_that_cannot_be_read_leaves_the_cut_its_floor(method: str) -> None:
    """ADR-0412 §3:3: the links are read for no privacy, so a failed read narrows nothing;
    it is counted unread."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    memory = await memory_of(episode("a-1"))
    taken = await _cut((story(trip), activation("a-1")), memory, failing(stories, method))
    assert (taken.people, taken.links, taken.unread) == (ANYONE, 2, 2)


async def test_a_memory_store_that_cannot_be_read_leaves_the_cut_its_floor() -> None:
    from ai_assistant.core.errors import MemoryStoreError  # noqa: PLC0415 — one case's error

    memory = FakeMemoryStore(now=lambda: AT)

    async def fail(*_args: object, **_kwargs: object) -> Any:
        msg = "the memory store could not be read"
        raise MemoryStoreError(msg)

    bound = memory.bound(_sight())
    bound.get_many = fail  # type: ignore[method-assign]  # an unreadable file, on this one store

    taken = await take_cut(ANYONE, (activation("a-1"),), first_pass=(), stories=None, memory=bound)
    assert (taken.people, taken.unread) == (ANYONE, 1)


async def test_a_story_link_where_no_story_store_is_wired_leaves_the_cut_its_floor() -> None:
    memory = await memory_of(episode("a-1"))
    taken = await _cut((story("s-1"), activation("a-1")), memory, None)
    assert (taken.people, taken.unread) == (ANYONE, 1)


async def test_a_story_walk_past_its_limit_leaves_the_cut_its_floor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stories = _stories()
    inner = await _story(stories, activation("a-2"))
    outer = await _story(stories, activation("a-1"), story(inner))
    memory = await memory_of(episode("a-1"), episode("a-2"))
    monkeypatch.setattr(cut, "STORY_WALK_LIMIT", 1)
    taken = await _cut((story(outer),), memory, stories)
    assert (taken.people, taken.unread) == (ANYONE, 1)


async def test_with_no_link_a_passed_deadline_leaves_the_cut_its_floor() -> None:
    """§4:1: with no link it is the floor, and nothing is read that could not be."""
    import asyncio  # noqa: PLC0415 — one case's clock

    taken = await take_cut(
        OWNER,
        (),
        first_pass=(),
        stories=None,
        memory=FakeMemoryStore(now=lambda: AT).bound(_sight()),
        deadline=asyncio.get_running_loop().time() - 1,
    )
    assert (taken.people, taken.links, taken.unread) == (OWNER, 0, 0)


async def test_a_deadline_that_passes_leaves_the_cut_its_floor() -> None:
    import asyncio  # noqa: PLC0415 — one case's clock

    memory = await memory_of(episode("a-1"))
    taken = await take_cut(
        ANYONE,
        (activation("a-1"),),
        first_pass=(),
        stories=None,
        memory=memory.bound(_sight()),
        deadline=asyncio.get_running_loop().time() - 1,
    )
    assert (taken.people, taken.unread) == (ANYONE, 1)


def test_the_first_pass_was_below_its_cut_where_any_of_its_blocks_but_an_input_was() -> None:
    """§4:3's condition, which a later build's rule reads, as the floor keeping reads it
    from the swap (ADR-0457 §2:1): over a kind no bound store returns alone, so the owner's
    memory leaves the first pass not below and another work's entry of theirs does."""
    taken = TakenCut(
        people=ANYONE,
        links=0,
        unread=0,
        first_pass=(
            Block(kind=BlockKind.INPUT, people=OWNER),
            Block(kind=BlockKind.EPISODE, people=ANYONE),
        ),
    )
    assert not taken.first_pass_below(ANYONE)
    with_memory = TakenCut(
        people=ANYONE,
        links=0,
        unread=0,
        first_pass=(*taken.first_pass, Block(kind=BlockKind.MEMORY, people=OWNER)),
    )
    assert not with_memory.first_pass_below(ANYONE)
    with_work = TakenCut(
        people=ANYONE,
        links=0,
        unread=0,
        first_pass=(*with_memory.first_pass, OWNERS_WORK),
    )
    assert with_work.first_pass_below(ANYONE)
    assert not with_work.first_pass_below(OWNER)


# --- the cut on the activation's state, and the count (§4:1, §6:2 to §6:4) ---------------


def _work(*labels: PeopleSet, senders: tuple[ReadSender, ...] = (OWNER_READ,)) -> ActivationState:
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=senders,
        labels=labels or (OWNER,),
    )


def _sight() -> Sight:
    sight = _work().sight
    assert sight is not None
    return sight


def _version(version: int, *links: StoryMember) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning=WORDS,
        story_links=links,
        score=reach_score(None),
    )


async def _run(  # noqa: PLR0913 — the work, its version, its blocks, two stores and the mode
    state: ActivationState,
    version: ActivationUnderstanding,
    blocks: tuple[Block, ...],
    *,
    memory: FakeMemoryStore | None = None,
    stories: FakeStoryStore | None = None,
    counting: bool = True,
) -> list[dict[str, Any]]:
    sight = state.sight
    assert sight is not None
    held = memory or FakeMemoryStore(now=lambda: AT)
    # As the engine does: the blocks kept as the model is handed them (§3:1), then counted.
    handed_understanding(state, version.version, blocks)
    with capture_logs() as logs:
        await counted_run(
            state,
            version,
            blocks,
            counting=counting,
            stories=(stories or _stories()).bound(sight),
            memory=held.bound(sight),
        )
    return [_as_logged(one) for one in logs if one["event"] in {CUT_COUNTED, RUN_COUNTED}]


def _as_logged(event: Mapping[str, Any]) -> dict[str, Any]:
    """``event`` as the hub's log keeps it: through its redaction, as JSON renders it."""
    return dict(json.loads(json.dumps(dict(redact_sensitive(None, "info", dict(event))))))


OWNERS_EPISODE: Final = Block(kind=BlockKind.EPISODE, people=OWNER)
OWNERS_INPUT: Final = Block(kind=BlockKind.INPUT, people=OWNER)
#: Another work's entry of the owner's: a kind no bound store returns, which the floor
#: keeping still tests and counts (ADR-0449 §5:1, ADR-0457 §2:1), where the owner's episode
#: beside it is counted by no cut and no floor (§5:2).
OWNERS_WORK: Final = Block(kind=BlockKind.WORK, people=OWNER)


def _zeros(**counts: int) -> list[list[Any]]:
    return [[kind.value, counts.get(kind.value, 0)] for kind in BlockKind]


async def test_a_work_s_cut_is_taken_at_its_first_pass_and_counted() -> None:
    state = _work(OWNER)

    events = await _run(state, _version(1), (OWNERS_INPUT, OWNERS_EPISODE))

    assert state.cut == OWNER
    assert state.taken_cut is not None
    assert state.taken_cut.first_pass == (OWNERS_INPUT, OWNERS_EPISODE)
    (event,) = events
    assert event == {
        "event": CUT_COUNTED,
        "log_level": "info",
        "stage": "understanding",
        "floor": "owner",
        "cut": "owner",
        "links": 0,
        "unread": 0,
        "would_rerun": False,
        "blocks": 2,
        "below": _zeros(),
        "sender": True,
        "reader": "work",
        "bounds": list(_sight().codes),
    }


async def test_a_wide_work_shown_a_narrower_record_would_have_re_run() -> None:
    """§4:3's condition, counted: a chat set to anyone, its first pass shown the owner's,
    over the kinds the floor keeping still tests (ADR-0457 §2:1): the owner's episode alone
    would not have re-run it, and is counted below nothing; another work's entry of theirs
    would have."""
    alone = _work(ANYONE)
    (event,) = await _run(alone, _version(1), (OWNERS_INPUT, OWNERS_EPISODE))
    assert (event["would_rerun"], event["below"]) == (False, _zeros())
    state = _work(ANYONE)
    events = await _run(state, _version(1), (OWNERS_INPUT, OWNERS_EPISODE, OWNERS_WORK))
    (event,) = events
    assert (event["floor"], event["cut"], event["would_rerun"]) == ("anyone", "anyone", True)
    assert event["below"] == _zeros(work=1)


async def test_a_story_link_narrows_no_cut_the_event_counts() -> None:
    """ADR-0412 §3:3: the link is counted, and the cut stays the floor."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    memory = await memory_of(episode("a-1", placement=OWNER_ONLY))
    state = _work(ANYONE)
    events = await _run(
        state,
        _version(1, story(trip)),
        (OWNERS_EPISODE, OWNERS_WORK),
        memory=memory,
        stories=stories,
    )
    assert state.cut == ANYONE
    (event,) = events
    assert (event["floor"], event["cut"], event["links"], event["would_rerun"]) == (
        "anyone",
        "anyone",
        1,
        True,
    )


async def test_a_work_with_no_sender_counts_its_first_pass_against_its_floor() -> None:
    """§2:2, §6:3: on a first pass a floor under §2:2 would have kept from the run, over
    the kinds the floor keeping still tests (ADR-0457 §2:1): another work's entry, and not
    the owner's episode."""
    state = _work(ANYONE, senders=())
    events = await _run(state, _version(1), (OWNERS_INPUT, OWNERS_EPISODE, OWNERS_WORK))
    cut_event, run_event = events
    assert cut_event["event"] == CUT_COUNTED
    assert cut_event["sender"] is False
    assert run_event == {
        "event": RUN_COUNTED,
        "log_level": "info",
        "stage": "understanding",
        "against": "floor",
        "bound": "anyone",
        "blocks": 3,
        "kept": _zeros(work=1),
        "reader": "work",
        "bounds": list(state.sight.codes) if state.sight is not None else [],
    }


async def test_a_later_run_is_counted_against_the_cut_as_it_stands() -> None:
    state = _work(ANYONE)
    await _run(state, _version(1), (OWNERS_INPUT,))
    assert state.cut == ANYONE

    events = await _run(state, _version(2), (OWNERS_INPUT, OWNERS_EPISODE, OWNERS_WORK))

    (event,) = events
    assert (event["event"], event["against"], event["bound"]) == (RUN_COUNTED, "cut", "anyone")
    # ADR-0457 §2:1: over the kinds the floor keeping still tests alone.
    assert event["kept"] == _zeros(work=1)
    assert state.taken_cut is not None
    assert state.taken_cut.first_pass == (OWNERS_INPUT,)


async def test_a_later_join_meets_the_cut_with_its_label() -> None:
    """§4:1's last sentence (ADR-0372 §6:6)."""
    state = _work(ANYONE)
    await _run(state, _version(1), ())
    state.take_inputs((_joined(OWNER),), merged=())
    assert state.cut == OWNER

    events = await _run(state, _version(2), (OWNERS_EPISODE,))

    (event,) = events
    assert (event["bound"], event["kept"]) == ("owner", _zeros())


async def test_the_cut_is_taken_once() -> None:
    state = _work(OWNER)
    await _run(state, _version(1), (OWNERS_EPISODE,))
    taken = state.taken_cut
    state.take_cut(TakenCut(people=NO_ONE, links=0, unread=0, first_pass=()))
    assert state.taken_cut is taken
    assert state.cut == OWNER


async def test_while_deciding_the_cut_is_taken_and_nothing_is_counted() -> None:
    state = _work(ANYONE)
    assert await _run(state, _version(1), (OWNERS_EPISODE,), counting=False) == []
    assert state.cut == ANYONE
    assert await _run(state, _version(2), (OWNERS_EPISODE,), counting=False) == []


async def test_a_work_whose_input_records_no_label_takes_its_cut_at_anyone() -> None:
    """ADR-0431 §3:1: every work has a floor, so a work built with no labelled input
    takes its cut at the reach its score derives, here anyone, and counts it."""
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_READ,),
    )
    (event,) = await _run(state, _version(1), (OWNERS_EPISODE, OWNERS_WORK))
    assert (event["floor"], event["cut"], event["would_rerun"]) == ("anyone", "anyone", True)
    assert state.taken_cut is not None
    assert state.cut == ANYONE


async def test_no_cut_is_taken_at_a_version_after_the_first() -> None:
    """A first pass whose version 1 was never recorded takes no cut later."""
    state = _work(OWNER)
    assert await _run(state, _version(2), (OWNERS_EPISODE,)) == []
    assert state.taken_cut is None


async def test_the_events_carry_no_text_and_no_identifier() -> None:
    """§6:4: codes and numbers alone."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    memory = await memory_of(episode("a-1", placement=OWNER_ONLY))
    state = _work(ANYONE, senders=())
    events = await _run(
        state,
        _version(1, story(trip), activation("a-1")),
        (OWNERS_EPISODE,),
        memory=memory,
        stories=stories,
    )
    events += await _run(state, _version(2), (OWNERS_EPISODE,))
    assert len(events) == 3
    written = repr(events)
    for forbidden in (WORDS, WORK_ID, trip, "a-1", "activation:", "c-1"):
        assert forbidden not in written
    codes = {"anyone", "owner", "no_one", "named", "unset", "understanding", "cut", "floor", "work"}
    for one in events:
        for key, value in one.items():
            if key in {"event", "log_level"}:
                continue
            if key in {"below", "kept"}:
                assert [kind for kind, _ in value] == [kind.value for kind in BlockKind]
                assert all(type(count) is int for _, count in value)
            elif isinstance(value, list):
                assert all(isinstance(code, str) and ":" not in code for code in value)
            else:
                assert isinstance(value, bool | int) or value in codes, (key, value)


async def test_a_stalled_read_takes_no_more_than_its_allowance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counting never spends the time the stages after it need (§6:2)."""
    import asyncio  # noqa: PLC0415 — one case's clock

    monkeypatch.setattr(read_allowance, "READ_ALLOWANCE", 0.05)
    stories = _stories()
    trip = await _story(stories, activation("a-1"))

    async def stalled(*_args: object, **_kwargs: object) -> Any:
        await asyncio.sleep(60)

    stories.view = stalled  # type: ignore[method-assign]  # a store that never answers
    loop = asyncio.get_running_loop()
    began = loop.time()
    taken = await take_cut(
        ANYONE,
        (story(trip),),
        first_pass=(),
        stories=stories.bound(_sight()),
        memory=FakeMemoryStore(now=lambda: AT).bound(_sight()),
        deadline=began + 60,
    )
    assert loop.time() - began < 5
    assert (taken.people, taken.unread) == (ANYONE, 1)


async def test_with_too_little_of_the_pass_left_the_cut_reads_nothing() -> None:
    """Under the floor no counting read begins, in no time."""
    import asyncio  # noqa: PLC0415 — one case's clock

    stories = _stories()
    trip = await _story(stories, activation("a-1"))

    async def stalled(*_args: object, **_kwargs: object) -> Any:
        await asyncio.sleep(60)

    stories.view = stalled  # type: ignore[method-assign]  # a store that never answers
    loop = asyncio.get_running_loop()
    began = loop.time()
    deadline = began + 0.4
    await take_cut(
        ANYONE,
        (story(trip),),
        first_pass=(),
        stories=stories.bound(_sight()),
        memory=FakeMemoryStore(now=lambda: AT).bound(_sight()),
        deadline=deadline,
    )
    assert loop.time() < deadline
