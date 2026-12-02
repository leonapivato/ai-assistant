"""The cut's say, taken with its audience and counted (ADR-0398 §4:2, §6:2, §6:3).

:func:`~ai_assistant.orchestration.cut.take_cut` reads what a work's links give its cut's
say in the reads it takes the audience by; the activation's state takes it with its own
inputs' as they stand
(:attr:`~ai_assistant.orchestration.activation_state.ActivationState.cut_say`); a block is
below the cut on the say's ground by :func:`~ai_assistant.orchestration.cut.say_below`; and
two events count it, whatever the cut mode is. No block is below a work's cut for its level
(ADR-0407 §9:1): the cut has no level, and the events carry none (§16:3). Nothing here
decides: the re-run, the keeping and every rendering are as the audience alone has them.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import AT, OWNER_ONLY, activation, episode, failing, memory_of, story
from structlog.testing import capture_logs

from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    ActivationUnderstanding,
    ChannelIdentity,
    ChannelInput,
    JoinedInput,
    NewConversation,
    PeopleSet,
    RecordedInputMessage,
    RecordHome,
    Say,
    StoryActor,
    Sureness,
    TextChannelPayload,
    UnderstandingProducer,
    WholeTextReply,
)
from ai_assistant.orchestration import cut
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.cut import (
    GROUNDS_CUT_COUNTED,
    GROUNDS_RUN_COUNTED,
    Block,
    BlockKind,
    CutMode,
    TakenCut,
    counted_digest,
    counted_round,
    counted_run,
    handed_understanding,
    keeping,
    kept_back_on_say,
    say_below,
    take_cut,
)
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakeStoryStore
from ai_assistant.testing.parties import OWNER_SENDER

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.types import EpisodicMemory, LevelField, SayField, StoryMember
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
OWNERS: Final = Say.owner()
STRANGER: Final = Say.a_stranger()
BOTH: Final = Say.owner_with_a_stranger()
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
#: The text of the work's input, which no event may carry.
WORDS: Final = "the surprise party is on Friday"
WORK_ID: Final = "9b1c3f6e-2f44-4f0f-9d6a-2d1b7c1f4a10"

#: The owner's own words in their private chat: their say, at their sender's level.
OWNERS_MESSAGE: Final = Block(
    kind=BlockKind.MESSAGE, people=OWNER, said=Said(say=OWNERS, level=Sureness.NORMAL)
)
#: The assistant's reply in the chat, written after a web search: the work's say then,
#: the owner's, and its level then, weak (ADR-0395 §3; ADR-0398 §4's note).
REPLY_AFTER_SEARCH: Final = Block(
    kind=BlockKind.MESSAGE, people=OWNER, said=Said(say=OWNERS, level=Sureness.WEAK)
)
#: A forward whose writer nothing establishes: a stranger's say, at none (ADR-0395 §3).
FORWARD: Final = Block(
    kind=BlockKind.MESSAGE, people=OWNER, said=Said(say=STRANGER, level=Sureness.NONE)
)
#: Below on the say's ground alone: a stranger's say, at no lower level than the cut's.
SAY_ALONE: Final = Block(
    kind=BlockKind.MEMORY, people=OWNER, said=Said(say=BOTH, level=LOWERS_NOTHING)
)
#: At a lower level than the cut's, and the owner's say: below no cut (ADR-0407 §9:1).
LEVEL_ALONE: Final = Block(
    kind=BlockKind.MEMORY, people=OWNER, said=Said(say=OWNERS, level=Sureness.WEAK)
)
#: A profile field the owner set by their own act: their say, lowering nothing.
OWNERS_PROFILE: Final = Block(
    kind=BlockKind.PROFILE, people=OWNER, said=Said(say=OWNERS, level=LOWERS_NOTHING)
)
#: The work's own input: never below its cut, on any ground.
OWNERS_INPUT: Final = Block(
    kind=BlockKind.INPUT, people=OWNER, said=Said(say=STRANGER, level=Sureness.NONE)
)


def _work(*labels: PeopleSet) -> ActivationState:
    """The owner's message in their private chat: the owner's say, at normal."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_SENDER,),
        labels=labels or (OWNER,),
    )


def _joined(say: SayField, level: LevelField, *, relayed: bool = False) -> JoinedInput:
    return JoinedInput(
        joined_at=AT,
        channel=CHAT,
        messages=(RecordedInputMessage(text="and Saturday?", sent_at=AT, say=say, level=level),),
        labels=(OWNER,),
        relayed=relayed,
        say=say,
        level=level,
    )


def _version(version: int, *links: StoryMember) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning=WORDS,
        story_links=links,
    )


def _stories() -> FakeStoryStore:
    ids = iter(range(1, 100))
    return FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids)}")


async def _story(stories: FakeStoryStore, *members: StoryMember) -> str:
    outcome = await stories.create(
        members, home=RecordHome.owners(), actor=StoryActor.OWNER, placement=OWNERS_SCORE
    )
    assert outcome.story_id is not None
    return outcome.story_id


def _said(activation_id: str, say: SayField, level: LevelField) -> EpisodicMemory:
    """An activation's episode, the owner's, carrying ``say`` at ``level``."""
    return episode(activation_id, placement=OWNER_ONLY).model_copy(
        update={"say": say, "level": level}
    )


def _as_logged(event: Mapping[str, Any]) -> dict[str, Any]:
    """``event`` as the hub's log keeps it: through its redaction, as JSON renders it."""
    return dict(json.loads(json.dumps(dict(redact_sensitive(None, "info", dict(event))))))


def _kinds(**counts: int) -> list[list[Any]]:
    return [[kind.value, counts.get(kind.value, 0)] for kind in BlockKind]


async def _run(  # noqa: PLR0913 — the work, its version, its blocks, two stores and the mode
    state: ActivationState,
    version: ActivationUnderstanding,
    blocks: tuple[Block, ...],
    *,
    memory: FakeMemoryStore | None = None,
    stories: FakeStoryStore | None = None,
    counting: bool = True,
) -> list[dict[str, Any]]:
    """Run one understanding version through the count, as the engine does."""
    sight = state.sight
    assert sight is not None
    handed_understanding(state, version.version, blocks)
    with capture_logs() as logs:
        await counted_run(
            state,
            version,
            blocks,
            counting=counting,
            stories=(stories or _stories()).bound(sight),
            memory=(memory or FakeMemoryStore(now=lambda: AT)).bound(sight),
        )
    return [
        _as_logged(one)
        for one in logs
        if one["event"] in {GROUNDS_CUT_COUNTED, GROUNDS_RUN_COUNTED}
    ]


# --- the two "below" tests (§4:1, §4:2) ----------------------------------------------------


@pytest.mark.parametrize(
    ("say", "against", "is_below"),
    [
        pytest.param(OWNERS, OWNERS, False, id="the-owner-within-the-owner"),
        pytest.param(STRANGER, OWNERS, True, id="a-stranger-the-cut-does-not-hold"),
        pytest.param(BOTH, OWNERS, True, id="the-owner-with-a-stranger"),
        pytest.param(STRANGER, BOTH, False, id="a-stranger-the-cut-holds"),
        pytest.param(OWNERS, STRANGER, True, id="a-person-the-cut-does-not-name"),
        pytest.param(ADDS_NO_ONE, OWNERS, False, id="adds-no-one-is-below-no-say"),
        pytest.param(OWNERS, ADDS_NO_ONE, True, id="a-cut-holding-no-say"),
    ],
)
def test_a_say_is_below_the_cut_s_where_it_names_or_holds_what_the_cut_s_does_not(
    say: SayField, against: SayField, is_below: bool
) -> None:
    """§4:2: where its say names a person, or holds a stranger, that the cut's does not."""
    assert say_below(say, against) is is_below


@pytest.mark.parametrize("level", [Sureness.WEAK, Sureness.NONE], ids=["weak", "none"])
def test_a_block_at_a_lower_level_than_the_work_is_below_no_cut_for_that(level: Sureness) -> None:
    """ADR-0407 §9:1: no block is below a work's cut for its level. A block of the owner's
    say at a level lower than the work's is not below the cut's say, and a deciding keeping
    of a cut of the owner's say keeps it."""
    lower = Block(kind=BlockKind.MEMORY, people=OWNER, said=Said(say=OWNERS, level=level))

    assert not kept_back_on_say(lower, OWNERS)
    assert cut.Keeping(bound=OWNER, against="cut", say=OWNERS).keeps(lower)
    assert [one.value for one in cut.RerunGround] == ["audience", "say"]


def test_the_say_s_ground_keeps_back_neither_the_work_s_input_nor_a_fetch_s_return() -> None:
    """ADR-0394 §2:3, §2:4, as ADR-0398 §4:6 keeps them: an input, and a fetch's return."""
    fetched = Block(kind=BlockKind.RESULT, people=OWNER, fetched=True, said=FORWARD.said)
    for one in (OWNERS_INPUT, fetched):
        assert not kept_back_on_say(one, OWNERS)
    assert kept_back_on_say(FORWARD, OWNERS)


# --- the cut's say as taken (§4:2, §4:4, §4:5) ----------------------------------------


async def test_the_owner_s_private_chat_with_nothing_outside_holds_nothing_below() -> None:
    """§4's note: in the owner's private chats every record is the owner's or adds no one,
    so no block is below the cut on the say's ground; the event says so, and carries no
    level (ADR-0407 §16:3)."""
    state = _work(OWNER)

    events = await _run(state, _version(1), (OWNERS_INPUT, OWNERS_MESSAGE, OWNERS_PROFILE))

    assert state.cut_say == OWNERS
    (event,) = events
    assert event == {
        "event": GROUNDS_CUT_COUNTED,
        "log_level": "info",
        "stage": "understanding",
        "say": "owner",
        "links": 0,
        "unread": 0,
        "blocks": 3,
        "say_below": _kinds(),
        "rerun_beyond_audience": False,
        "reader": "work",
        "bounds": list(state.sight.codes) if state.sight is not None else [],
    }


@pytest.mark.parametrize("via_story", [None, False, True], ids=["no-link", "its-work", "its-story"])
async def test_a_reply_after_a_search_is_below_no_cut_whatever_the_work_links(
    via_story: bool | None,
) -> None:
    """ADR-0407 §9:1, replacing OUT-09's level ground: the reply after a search, the owner's
    at weak, is below no cut of a work at normal, whether or not the work links the search;
    it would re-run on no ground the audience does not already give."""
    stories = _stories()
    memory = await memory_of(_said("a-search", OWNERS, Sureness.WEAK))
    links: tuple[StoryMember, ...] = ()
    if via_story is not None:
        links = (
            story(await _story(stories, activation("a-search")))
            if via_story
            else activation("a-search"),
        )
    state = _work(OWNER)

    (event,) = await _run(
        state,
        _version(1, *links),
        (OWNERS_INPUT, REPLY_AFTER_SEARCH),
        memory=memory,
        stories=stories,
    )

    assert state.cut_say == OWNERS
    assert (event["say"], event["links"], event["unread"]) == ("owner", len(links), 0)
    assert event["say_below"] == _kinds()
    assert event["rerun_beyond_audience"] is False
    assert "cut_level" not in event
    assert "level_below" not in event


async def test_a_forward_in_the_first_pass_is_below_on_the_say_s_ground() -> None:
    """§4's note: a forward's work holds a stranger, shed by the say's ground."""
    state = _work(OWNER)

    (event,) = await _run(state, _version(1), (OWNERS_INPUT, FORWARD))

    assert event["say_below"] == _kinds(message=1)
    assert event["rerun_beyond_audience"] is True


async def test_a_story_s_say_is_its_episodes_through_its_story_members() -> None:
    """§4:4: its activation members' episodes' says taken together, each story member read
    so, and a merged story as its target."""
    stories = _stories()
    inner = await _story(stories, activation("a-2"))
    absorbed = await _story(stories, activation("a-3"))
    target = await _story(stories, activation("a-4"))
    merged = await stories.merge(absorbed, target, actor=StoryActor.OWNER, placement=OWNERS_SCORE)
    assert merged.refusal is None
    outer = await _story(stories, activation("a-1"), story(inner))
    memory = await memory_of(
        _said("a-1", OWNERS, Sureness.STRONG),
        _said("a-2", STRANGER, LOWERS_NOTHING),
        _said("a-3", OWNERS, Sureness.NORMAL),
        _said("a-4", OWNERS, Sureness.WEAK),
    )

    taken = await _taken((story(outer), story(absorbed)), memory, stories)

    # The stranger is the story member's.
    assert taken.linked == BOTH
    assert (taken.links, taken.unread) == (2, 0)


async def test_an_activation_link_gives_its_episode_s_say() -> None:
    memory = await memory_of(_said("a-1", STRANGER, Sureness.NONE))
    taken = await _taken((activation("a-1"),), memory, _stories())
    assert taken.linked == STRANGER


async def test_a_member_not_given_back_adds_no_one() -> None:
    """§4:4: as ADR-0394 §4:2 reads a story's audience."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("gone"))
    memory = await memory_of(_said("a-1", OWNERS, Sureness.NORMAL))

    taken = await _taken((story(trip), story("never"), activation("gone-too")), memory, stories)

    assert taken.linked == OWNERS
    assert taken.unread == 0


async def test_with_no_link_nothing_is_added() -> None:
    taken = await _taken((), FakeMemoryStore(now=lambda: AT), _stories())
    assert taken.linked is ADDS_NO_ONE


# --- a link whose read fails (the lane's reading, flagged) ------------------------------------


async def test_a_story_store_that_cannot_be_read_adds_no_one() -> None:
    """The safe side sheds more: the cut stays as narrow as the work's own inputs make it."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    memory = await memory_of(_said("a-1", STRANGER, Sureness.NONE))

    taken = await _taken((story(trip), activation("a-1")), memory, failing(stories, "view"))

    assert taken.linked is ADDS_NO_ONE
    assert (taken.unread, taken.unread_said) == (2, 2)


async def test_a_memory_store_that_cannot_be_read_adds_no_one() -> None:
    memory = FakeMemoryStore(now=lambda: AT)

    async def fail(*_args: object, **_kwargs: object) -> Any:
        msg = "the memory store could not be read"
        raise MemoryStoreError(msg)

    bound = memory.bound(_sight())
    bound.get_many = fail  # type: ignore[method-assign]  # an unreadable file, on this one store

    taken = await take_cut(OWNER, (activation("a-1"),), first_pass=(), stories=None, memory=bound)

    assert (taken.linked, taken.unread, taken.unread_said) == (ADDS_NO_ONE, 1, 1)


async def test_a_deadline_that_passes_adds_no_one() -> None:
    import asyncio  # noqa: PLC0415 — one case's clock

    memory = await memory_of(_said("a-1", STRANGER, Sureness.NONE))
    taken = await take_cut(
        OWNER,
        (activation("a-1"),),
        first_pass=(),
        stories=None,
        memory=memory.bound(_sight()),
        deadline=asyncio.get_running_loop().time() - 1,
    )
    assert (taken.linked, taken.unread) == (ADDS_NO_ONE, 1)


async def test_a_story_walk_past_its_limit_adds_nothing_of_what_it_reached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The story link is unread; an activation link beside it is still read."""
    stories = _stories()
    inner = await _story(stories, activation("a-2"))
    outer = await _story(stories, activation("a-1"), story(inner))
    memory = await memory_of(
        _said("a-1", STRANGER, Sureness.NONE),
        _said("a-2", STRANGER, Sureness.NONE),
        _said("a-3", OWNERS, Sureness.WEAK),
    )
    monkeypatch.setattr(cut, "STORY_WALK_LIMIT", 1)

    taken = await _taken((story(outer), activation("a-3")), memory, stories)

    assert taken.linked == OWNERS
    assert (taken.people, taken.unread, taken.unread_said) == (PeopleSet.no_one(), 1, 1)


async def test_a_story_read_whole_keeps_its_say_beside_one_past_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each story link counts by itself: one read whole within the shared limit adds its
    own, though another link's walk could not be read whole; the audience is no one."""
    stories = _stories()
    read_whole = await _story(stories, activation("a-1"))
    inner = await _story(stories, activation("a-3"))
    too_far = await _story(stories, activation("a-2"), story(inner))
    memory = await memory_of(
        _said("a-1", STRANGER, Sureness.WEAK),
        _said("a-2", OWNERS, Sureness.NONE),
        _said("a-3", OWNERS, Sureness.NONE),
    )
    monkeypatch.setattr(cut, "STORY_WALK_LIMIT", 2)

    taken = await _taken((story(read_whole), story(too_far)), memory, stories)

    assert taken.linked == STRANGER
    assert (taken.people, taken.unread, taken.unread_said) == (PeopleSet.no_one(), 2, 1)


async def test_a_later_link_read_from_stories_already_read_is_read_whole(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The walks share their reads: a story already read costs nothing more."""
    stories = _stories()
    inner = await _story(stories, activation("a-1"))
    outer = await _story(stories, story(inner), activation("a-2"))
    memory = await memory_of(
        _said("a-1", STRANGER, LOWERS_NOTHING), _said("a-2", OWNERS, Sureness.WEAK)
    )
    monkeypatch.setattr(cut, "STORY_WALK_LIMIT", 2)

    taken = await _taken((story(outer), story(inner)), memory, stories)

    assert taken.linked == BOTH
    assert (taken.people, taken.unread, taken.unread_said) == (OWNER, 0, 0)


async def test_a_story_link_where_no_story_store_is_wired_adds_nothing() -> None:
    memory = await memory_of(_said("a-1", OWNERS, Sureness.WEAK))
    taken = await _taken((story("s-1"), activation("a-1")), memory, None)
    assert taken.linked == OWNERS
    assert (taken.unread, taken.unread_said) == (1, 1)


async def test_an_unread_link_counts_as_unread_and_leaves_the_cut_at_the_inputs() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-search"))
    memory = await memory_of(_said("a-search", STRANGER, Sureness.NONE))
    state = _work(OWNER)

    (event,) = await _run(
        state,
        _version(1, story(trip)),
        (OWNERS_INPUT, FORWARD),
        memory=memory,
        stories=failing(stories, "view"),
    )

    assert state.cut_say == OWNERS
    assert (event["links"], event["unread"]) == (1, 1)
    assert event["say_below"] == _kinds(message=1)


# --- joins, the relay mark, and later runs (§4:5, §6:3) --------------------------------------


async def test_a_later_join_widens_the_say_and_makes_nothing_re_run() -> None:
    """§4:5: the joined input's say taken with the cut's; derived from the state, so nothing
    drifts. Its level lowers nothing of the cut, which has none (ADR-0407 §9:1)."""
    state = _work(OWNER)
    await _run(state, _version(1), (OWNERS_INPUT, SAY_ALONE))
    assert state.cut_say == OWNERS
    owed = state.rerun_owed

    # ADR-0407 §5:2: anyone's voice alone is at none, so the weak join names the owner too.
    state.take_inputs((_joined(BOTH, Sureness.WEAK),), merged=())

    assert state.cut_say == BOTH
    assert state.rerun_owed is owed is False
    events = await _run(state, _version(2), (SAY_ALONE, LEVEL_ALONE, FORWARD))
    (event,) = events
    assert event["say"] == "both"
    assert event["say_kept"] == _kinds()
    assert event["kept"] == _kinds()


async def test_a_join_before_the_cut_is_taken_counts_as_one_after_it() -> None:
    state = _work(OWNER)
    # ADR-0407 §5:2: anyone's voice alone is at none.
    state.take_inputs((_joined(STRANGER, Sureness.NONE),), merged=())
    await _run(state, _version(1), (FORWARD,))
    assert state.cut_say == BOTH


async def test_a_relay_mark_is_not_taken_into_the_cut_s_say() -> None:
    """A relay mark changes no say recorded on an input (ADR-0391 §8:2): the work's own say
    takes it, the cut's does not; it adds anyone's voice and lowers no level (ADR-0407
    §4:3, §5:2)."""
    state = _work(OWNER)
    state.take_inputs((_joined(OWNERS, Sureness.NORMAL, relayed=True),), merged=())
    await _run(state, _version(1), ())

    assert state.cut_say == OWNERS
    assert (state.say, state.level) == (BOTH, Sureness.NORMAL)


async def test_a_later_run_s_event_counts_what_the_say_s_ground_would_have_kept() -> None:
    """ADR-0407 §16:3: the block at a lower level alone is kept, and the event carries no
    level."""
    state = _work(OWNER)
    await _run(state, _version(1), (OWNERS_INPUT,))

    (event,) = await _run(state, _version(2), (OWNERS_INPUT, SAY_ALONE, LEVEL_ALONE, FORWARD))

    assert event == {
        "event": GROUNDS_RUN_COUNTED,
        "log_level": "info",
        "stage": "understanding",
        "say": "owner",
        "blocks": 4,
        "say_kept": _kinds(memory=1, message=1),
        "kept": _kinds(memory=1, message=1),
        "reader": "work",
        "bounds": list(state.sight.codes) if state.sight is not None else [],
    }


async def test_a_planning_round_and_a_digest_are_later_runs() -> None:
    state = _work(OWNER)
    await _run(state, _version(1), ())

    with capture_logs() as logs:
        counted_round(state, (SAY_ALONE, LEVEL_ALONE), briefing=True, counting=False)
        counted_digest(state, (FORWARD, LEVEL_ALONE), counting=False)

    grounds = [_as_logged(one) for one in logs if one["event"] == GROUNDS_RUN_COUNTED]
    assert [(one["stage"], one["kept"]) for one in grounds] == [
        ("planning", _kinds(memory=1)),
        ("digesting", _kinds(message=1)),
    ]


async def test_no_cut_no_grounds_event() -> None:
    """Before the cut is taken, nothing is counted against its say."""
    state = _work(OWNER)
    with capture_logs() as logs:
        counted_round(state, (LEVEL_ALONE,), briefing=True, counting=True)
        counted_digest(state, (FORWARD,), counting=True)
    assert state.cut_say is None
    assert not [one for one in logs if one["event"] in {GROUNDS_CUT_COUNTED, GROUNDS_RUN_COUNTED}]


# --- nothing decides (§6:2) ------------------------------------------------------------------


@pytest.mark.parametrize("mode", [CutMode.COUNT, CutMode.DECIDE])
@pytest.mark.parametrize("block", [SAY_ALONE, LEVEL_ALONE], ids=["say-alone", "level-alone"])
async def test_a_block_below_on_the_say_alone_makes_no_re_run_and_is_kept(
    mode: CutMode, block: Block
) -> None:
    """§6:2: ``rerun_owed`` answers on no ground of ADR-0398 §4 and no keeping leaves the
    block out, whatever the cut mode is, while the check counts; the say's ground still
    counts it, and a block at a lower level alone is not even counted (ADR-0407 §9:1)."""
    state = _work(OWNER)

    (event,) = await _run(state, _version(1), (OWNERS_INPUT, block), counting=mode is CutMode.COUNT)

    assert event["rerun_beyond_audience"] is (block is SAY_ALONE)
    assert state.rerun_owed is False
    held = keeping(state, mode, say_check=SayCheckMode.COUNT)
    if mode is CutMode.COUNT:
        assert held is None
    else:
        assert held is not None
        assert held.keeps(block)


async def test_the_taken_cut_with_its_say_is_taken_once() -> None:
    state = _work(OWNER)
    await _run(state, _version(1), ())
    taken = state.taken_cut
    state.take_cut(
        TakenCut(
            people=OWNER,
            links=0,
            unread=0,
            first_pass=(),
            linked=STRANGER,
        )
    )
    assert state.taken_cut is taken
    assert state.cut_say == OWNERS


# --- the events (§6:5) ------------------------------------------------------------------------


async def test_the_events_carry_no_text_and_no_identifier() -> None:
    """§6:5: codes and counts alone, each kept whole through the log's redaction; no
    level (ADR-0407 §16:3)."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    memory = await memory_of(_said("a-1", STRANGER, Sureness.WEAK))
    state = _work(ANYONE)
    events = await _run(
        state,
        _version(1, story(trip), activation("a-1")),
        (OWNERS_INPUT, FORWARD),
        memory=memory,
        stories=stories,
    )
    events += await _run(state, _version(2), (LEVEL_ALONE,))
    assert [one["event"] for one in events] == [GROUNDS_CUT_COUNTED, GROUNDS_RUN_COUNTED]
    written = repr(events)
    for forbidden in (WORDS, WORK_ID, trip, "a-1", "activation:", "c-1", "person:"):
        assert forbidden not in written
    assert "[redacted]" not in written
    codes = {"owner", "stranger", "both", "understanding", "work"}
    pairs = {"say_below", "say_kept", "kept"}
    for one in events:
        assert not {"cut_level", "level_below", "level_kept"} & set(one)
        for key, value in one.items():
            if key in {"event", "log_level"}:
                continue
            if key in pairs:
                assert [kind for kind, _ in value] == [kind.value for kind in BlockKind]
                assert all(type(count) is int for _, count in value)
            elif isinstance(value, list):
                assert all(isinstance(code, str) and ":" not in code for code in value)
            else:
                assert isinstance(value, bool | int) or value in codes, (key, value)


async def test_the_grounds_are_counted_whatever_the_cut_mode() -> None:
    """ADR-0398 §6:1 adds no mode: it counts in every build in which the check decision's
    mode does not decide, so its events are written with the cut mode deciding too."""
    state = _work(OWNER)
    first = await _run(state, _version(1), (REPLY_AFTER_SEARCH,), counting=False)
    later = await _run(state, _version(2), (REPLY_AFTER_SEARCH,), counting=False)
    assert [one["event"] for one in (*first, *later)] == [
        GROUNDS_CUT_COUNTED,
        GROUNDS_RUN_COUNTED,
    ]


# --- helpers that read a store -----------------------------------------------------------------


def _sight() -> Any:
    sight = _work().sight
    assert sight is not None
    return sight


async def _taken(
    links: tuple[StoryMember, ...],
    memory: FakeMemoryStore,
    stories: FakeStoryStore | None,
) -> TakenCut:
    sight = _sight()
    return await take_cut(
        OWNER,
        links,
        first_pass=(),
        stories=None if stories is None else stories.bound(sight),
        memory=memory.bound(sight),
    )
