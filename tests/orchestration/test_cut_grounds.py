"""The cut's say and level, taken with its audience and counted (ADR-0398 §4, ADR-0409 §2).

:func:`~ai_assistant.orchestration.cut.take_cut` reads what a work's links give its cut's
say and level in the reads it takes the audience by; the activation's state takes them
with its own inputs' and its sureness as they stand, by the one fold
(:attr:`~ai_assistant.orchestration.activation_state.ActivationState.cut_said`); a block is
below the cut on the voices' ground's people limb by
:func:`~ai_assistant.orchestration.cut.say_below` and on its strength limb by
:func:`~ai_assistant.orchestration.cut.strength_below` (ADR-0409 §2:1, §2:3, §2:4); and two
events count them, whatever the cut mode is (ADR-0409 §7:1). Nothing here decides: the
re-run, the keeping and every rendering are as the audience alone has them.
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
    rule_score,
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
    kept_back_on_strength,
    say_below,
    strength_below,
    take_cut,
)
from ai_assistant.orchestration.said import NOTHING, Said, said_together
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakeStoryStore
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import placed_home_stamps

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
#: Below on the strength limb alone: the owner's say, at weak (ADR-0409 §2:1).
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
        members,
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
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


@pytest.mark.parametrize(
    ("said", "against", "is_below"),
    [
        pytest.param(Said(say=OWNERS, level=Sureness.WEAK), Sureness.NORMAL, True, id="weak"),
        pytest.param(Said(say=OWNERS, level=Sureness.NONE), Sureness.WEAK, True, id="none"),
        pytest.param(Said(say=BOTH, level=Sureness.WEAK), Sureness.NORMAL, True, id="both"),
        pytest.param(Said(say=OWNERS, level=Sureness.NORMAL), Sureness.NORMAL, False, id="at"),
        pytest.param(Said(say=OWNERS, level=Sureness.STRONG), Sureness.NORMAL, False, id="above"),
        pytest.param(
            Said(say=STRANGER, level=Sureness.NONE), Sureness.NORMAL, False, id="anyone-alone"
        ),
        pytest.param(
            Said(say=ADDS_NO_ONE, level=Sureness.WEAK), Sureness.NORMAL, False, id="no-voice"
        ),
        pytest.param(
            Said(say=OWNERS, level=LOWERS_NOTHING), Sureness.STRONG, False, id="lowers-nothing"
        ),
        pytest.param(
            Said(say=OWNERS, level=Sureness.WEAK), LOWERS_NOTHING, False, id="a-cut-of-no-strength"
        ),
        pytest.param(
            Said(say=OWNERS, level=Sureness.NONE), LOWERS_NOTHING, False, id="none-against-nothing"
        ),
    ],
)
def test_a_block_is_below_the_cut_s_strength_where_it_names_a_person_at_a_lower_one(
    said: Said, against: LevelField, is_below: bool
) -> None:
    """ADR-0409 §2:1, §2:3, §2:4: below where the block names a person and its level is a
    strength below the cut's. Not as ``level_below`` was: anyone's voice alone, at none, is
    below no strength (the people limb's); a block carrying no voice, or whose level lowers
    nothing, is below none; and a cut whose level is not a strength has nothing below it."""
    assert strength_below(said, against) is is_below


def test_the_ground_names_the_strength_limb_level() -> None:
    """ADR-0409 §7:1: ``RerunGround.LEVEL`` is back, named ``level``; ADR-0412 §12:3 adds
    understanding's ask, ``ask``, and ``audience`` stays, retired, never renamed."""
    assert [one.value for one in cut.RerunGround] == ["audience", "say", "level", "ask"]


def test_neither_limb_keeps_back_the_work_s_own_input_or_what_a_fetch_returned() -> None:
    """ADR-0394 §2:3, §2:4, as ADR-0398 §4:6 and ADR-0409 §2:5 keep them: an input, and a
    fetch's return, whatever its strength."""
    weak = Said(say=OWNERS, level=Sureness.WEAK)
    fetched = Block(kind=BlockKind.RESULT, people=OWNER, fetched=True, said=weak)
    weak_input = Block(kind=BlockKind.INPUT, people=OWNER, said=weak)
    for one in (OWNERS_INPUT, weak_input, fetched):
        assert not kept_back_on_say(one, OWNERS)
        assert not kept_back_on_strength(one, Sureness.STRONG)
    assert kept_back_on_say(FORWARD, OWNERS)
    assert not kept_back_on_strength(FORWARD, Sureness.NORMAL), "anyone's alone: say's"
    assert kept_back_on_strength(LEVEL_ALONE, Sureness.NORMAL)


def test_a_deciding_keeping_sheds_a_weaker_voice_and_keeps_the_owner_at_normal() -> None:
    """ADR-0409 §2:1, §2:5: a keeping of a cut of the owner at normal keeps the owner's
    block at normal and one that lowers nothing, and sheds the owner's block at weak."""
    keeps = cut.Keeping(bound=OWNER, against="cut", said=Said(say=OWNERS, level=Sureness.NORMAL))

    assert keeps.keeps(OWNERS_MESSAGE)
    assert keeps.keeps(OWNERS_PROFILE)
    assert not keeps.keeps(LEVEL_ALONE)
    assert not keeps.keeps(FORWARD)


def test_a_keeping_of_a_cut_of_no_strength_sheds_nothing_on_strength() -> None:
    """ADR-0409 §2:3: a cut whose level lowers nothing has nothing below it on strength."""
    keeps = cut.Keeping(bound=OWNER, against="cut", said=Said(say=OWNERS, level=LOWERS_NOTHING))
    assert keeps.keeps(LEVEL_ALONE)


# --- the cut's say and level as taken (§4:2 to §4:5, ADR-0409 §2:2) --------------------------


async def test_the_owner_s_private_chat_with_nothing_outside_holds_nothing_below() -> None:
    """ADR-0409 §2's note: in the owner's own chats with nothing weak arrived, every record
    names the owner at normal or lowers nothing, so no block is below the cut on either
    limb; the event says so."""
    state = _work(OWNER)

    events = await _run(state, _version(1), (OWNERS_INPUT, OWNERS_MESSAGE, OWNERS_PROFILE))

    assert state.cut_said == Said(say=OWNERS, level=Sureness.NORMAL)
    (event,) = events
    assert event == {
        "event": GROUNDS_CUT_COUNTED,
        "log_level": "info",
        "stage": "understanding",
        "say": "owner",
        "cut_level": "normal",
        "links": 0,
        "unread": 0,
        "blocks": 3,
        "say_below": _kinds(),
        "level_below": _kinds(),
        "rerun_beyond_audience": False,
        "reader": "work",
        "bounds": list(state.sight.codes) if state.sight is not None else [],
    }


async def test_a_reply_after_a_search_in_a_work_that_links_no_story_is_below_its_level() -> None:
    """OUT-09, ADR-0409 §2: the cut is at the work's own input's strength, so the owner's
    weak reply is below it, and the work would have re-run on the strength limb where its
    audience would not."""
    state = _work(OWNER)

    (event,) = await _run(state, _version(1), (OWNERS_INPUT, REPLY_AFTER_SEARCH))

    assert (event["say"], event["cut_level"]) == ("owner", "normal")
    assert event["say_below"] == _kinds()
    assert event["level_below"] == _kinds(message=1)
    assert event["rerun_beyond_audience"] is True


@pytest.mark.parametrize("via_story", [False, True], ids=["the-search-s-work", "its-story"])
async def test_a_work_that_links_the_search_takes_its_weak_level_and_holds_nothing_below(
    via_story: bool,
) -> None:
    """OUT-10, ADR-0409 §2:2: a work continuing the search links an episode naming the owner
    at weak: the cut is weak, and nothing is below it."""
    stories = _stories()
    memory = await memory_of(_said("a-search", OWNERS, Sureness.WEAK))
    link = story(await _story(stories, activation("a-search"))) if via_story else None
    state = _work(OWNER)

    (event,) = await _run(
        state,
        _version(1, link or activation("a-search")),
        (OWNERS_INPUT, REPLY_AFTER_SEARCH),
        memory=memory,
        stories=stories,
    )

    assert state.cut_said == Said(say=OWNERS, level=Sureness.WEAK)
    assert (event["cut_level"], event["links"], event["unread"]) == ("weak", 1, 0)
    assert event["level_below"] == _kinds()
    assert event["rerun_beyond_audience"] is False


async def test_a_voice_free_level_a_link_gives_is_not_lost_to_anyone_s_voice() -> None:
    """ADR-0409 §2:2, ADR-0407 §5:2: the one fold is not associative over texts naming no
    person, so the links' episodes are folded in the same call as the work's own inputs and
    sureness, never first among themselves: an episode carrying no voice at weak beside one
    holding anyone's voice alone lowers the cut to weak, and the owner's block at weak is
    below it on no ground."""
    memory = await memory_of(
        _said("a-plain", ADDS_NO_ONE, Sureness.WEAK), _said("a-forward", STRANGER, Sureness.NONE)
    )
    state = _work(OWNER)

    (event,) = await _run(
        state,
        _version(1, activation("a-plain"), activation("a-forward")),
        (OWNERS_INPUT, LEVEL_ALONE),
        memory=memory,
    )

    assert state.cut_said == Said(say=BOTH, level=Sureness.WEAK)
    assert event["level_below"] == _kinds()
    assert event["rerun_beyond_audience"] is False


async def test_a_link_to_anyone_s_voice_alone_lowers_no_strength() -> None:
    """ADR-0407 §5:2 read into the cut (ADR-0409 §2:2): an episode holding anyone's voice
    alone, at none, adds a stranger to the cut's say and lowers no strength the owner is
    named at."""
    memory = await memory_of(_said("a-forward", STRANGER, Sureness.NONE))
    state = _work(OWNER)

    (event,) = await _run(
        state,
        _version(1, activation("a-forward")),
        (OWNERS_INPUT, REPLY_AFTER_SEARCH),
        memory=memory,
    )

    assert state.cut_said == Said(say=BOTH, level=Sureness.NORMAL)
    assert event["level_below"] == _kinds(message=1)


async def test_a_forward_in_the_first_pass_is_below_on_the_say_s_ground() -> None:
    """§4's note: a forward's work holds a stranger, shed by the say's ground."""
    state = _work(OWNER)

    (event,) = await _run(state, _version(1), (OWNERS_INPUT, FORWARD))

    assert event["say_below"] == _kinds(message=1)
    assert event["level_below"] == _kinds(), "anyone's alone is the people limb's"
    assert event["rerun_beyond_audience"] is True


async def test_a_story_s_say_and_level_are_its_episodes_through_its_story_members() -> None:
    """§4:4: its activation members' episodes' says and levels taken together by the one
    fold, each story member read so, and a merged story as its target."""
    stories = _stories()
    inner = await _story(stories, activation("a-2"))
    absorbed = await _story(stories, activation("a-3"))
    target = await _story(stories, activation("a-4"))
    merged = await stories.merge(
        absorbed,
        target,
        actor=StoryActor.OWNER,
        score=rule_score(OWNERS_SCORE),
    )
    assert merged.refusal is None
    outer = await _story(stories, activation("a-1"), story(inner))
    memory = await memory_of(
        _said("a-1", OWNERS, Sureness.STRONG),
        _said("a-2", STRANGER, LOWERS_NOTHING),
        _said("a-3", OWNERS, Sureness.NORMAL),
        _said("a-4", OWNERS, Sureness.WEAK),
    )

    taken = await _taken((story(outer), story(absorbed)), memory, stories)

    # The stranger is the story member's; weak is a-4's, the merge target's.
    assert said_together(taken.linked) == Said(say=BOTH, level=Sureness.WEAK)
    assert (taken.links, taken.unread) == (2, 0)


async def test_an_activation_link_gives_its_episode_s_say_and_level() -> None:
    memory = await memory_of(_said("a-1", STRANGER, Sureness.NONE))
    taken = await _taken((activation("a-1"),), memory, _stories())
    assert said_together(taken.linked) == Said(say=STRANGER, level=Sureness.NONE)


async def test_a_member_not_given_back_adds_no_one_and_lowers_nothing() -> None:
    """§4:4: as ADR-0394 §4:2 reads a story's audience."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"), activation("gone"))
    memory = await memory_of(_said("a-1", OWNERS, Sureness.NORMAL))

    taken = await _taken((story(trip), story("never"), activation("gone-too")), memory, stories)

    assert said_together(taken.linked) == Said(say=OWNERS, level=Sureness.NORMAL)
    assert taken.unread == 0


async def test_with_no_link_nothing_is_added_and_nothing_lowered() -> None:
    taken = await _taken((), FakeMemoryStore(now=lambda: AT), _stories())
    assert said_together(taken.linked) == NOTHING


# --- a link whose read fails (the lane's reading, flagged) ------------------------------------


async def test_a_story_store_that_cannot_be_read_adds_no_one_and_lowers_nothing() -> None:
    """The safe side sheds more: the cut stays as narrow as the work's own inputs make it."""
    stories = _stories()
    trip = await _story(stories, activation("a-1"))
    memory = await memory_of(_said("a-1", STRANGER, Sureness.NONE))

    taken = await _taken((story(trip), activation("a-1")), memory, failing(stories, "view"))

    assert said_together(taken.linked) == NOTHING
    assert (taken.unread, taken.unread_said) == (2, 2)


async def test_a_memory_store_that_cannot_be_read_adds_no_one_and_lowers_nothing() -> None:
    memory = FakeMemoryStore(now=lambda: AT)

    async def fail(*_args: object, **_kwargs: object) -> Any:
        msg = "the memory store could not be read"
        raise MemoryStoreError(msg)

    bound = memory.bound(_sight())
    bound.get_many = fail  # type: ignore[method-assign]  # an unreadable file, on this one store

    taken = await take_cut(OWNER, (activation("a-1"),), first_pass=(), stories=None, memory=bound)

    assert (taken.linked, taken.unread, taken.unread_said) == ((), 1, 1)


async def test_a_deadline_that_passes_adds_no_one_and_lowers_nothing() -> None:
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
    assert (taken.linked, taken.unread) == ((), 1)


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

    assert said_together(taken.linked) == Said(say=OWNERS, level=Sureness.WEAK)
    # ADR-0412 §3:3: the cut's audience is its floor, whatever could not be read.
    assert (taken.people, taken.unread, taken.unread_said) == (OWNER, 1, 1)


async def test_a_story_read_whole_keeps_its_say_and_level_beside_one_past_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each story link counts by itself: one read whole within the shared limit adds its
    own, though another link's walk could not be read whole; the audience is the floor
    (ADR-0412 §3:3)."""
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

    # ADR-0407 §5:2: anyone's voice alone is at none, whatever level it was stored at.
    assert said_together(taken.linked) == Said(say=STRANGER, level=Sureness.NONE)
    assert (taken.people, taken.unread, taken.unread_said) == (OWNER, 2, 1)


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

    assert said_together(taken.linked) == Said(say=BOTH, level=Sureness.WEAK)
    assert (taken.people, taken.unread, taken.unread_said) == (OWNER, 0, 0)


async def test_a_story_link_where_no_story_store_is_wired_adds_nothing() -> None:
    memory = await memory_of(_said("a-1", OWNERS, Sureness.WEAK))
    taken = await _taken((story("s-1"), activation("a-1")), memory, None)
    assert said_together(taken.linked) == Said(say=OWNERS, level=Sureness.WEAK)
    assert (taken.unread, taken.unread_said) == (1, 1)


async def test_an_unread_link_counts_as_unread_and_leaves_the_cut_at_the_inputs() -> None:
    stories = _stories()
    trip = await _story(stories, activation("a-search"))
    memory = await memory_of(_said("a-search", OWNERS, Sureness.WEAK))
    state = _work(OWNER)

    (event,) = await _run(
        state,
        _version(1, story(trip)),
        (OWNERS_INPUT, REPLY_AFTER_SEARCH),
        memory=memory,
        stories=failing(stories, "view"),
    )

    assert state.cut_said == Said(say=OWNERS, level=Sureness.NORMAL)
    assert (event["links"], event["unread"], event["cut_level"]) == (1, 1, "normal")
    assert event["level_below"] == _kinds(message=1)


# --- joins, the relay mark, and later runs (§4:5, §6:3) --------------------------------------


async def test_a_later_join_widens_the_say_lowers_the_level_and_makes_nothing_re_run() -> None:
    """§4:5, ADR-0409 §2:2: the joined input's say and level taken with the cut's; derived
    from the state, so nothing drifts, and a later join re-runs nothing."""
    state = _work(OWNER)
    await _run(state, _version(1), (OWNERS_INPUT, SAY_ALONE))
    assert state.cut_said == Said(say=OWNERS, level=Sureness.NORMAL)
    owed = state.rerun_owed

    state.take_inputs((_joined(BOTH, Sureness.WEAK),), merged=())

    assert state.cut_said == Said(say=BOTH, level=Sureness.WEAK)
    assert state.rerun_owed is owed is False
    events = await _run(state, _version(2), (SAY_ALONE, LEVEL_ALONE, FORWARD))
    (event,) = events
    assert (event["say"], event["cut_level"]) == ("both", "weak")
    assert event["kept"] == _kinds()


async def test_a_join_before_the_cut_is_taken_counts_as_one_after_it() -> None:
    state = _work(OWNER)
    state.take_inputs((_joined(OWNERS, Sureness.WEAK),), merged=())
    await _run(state, _version(1), (LEVEL_ALONE,))
    assert state.cut_said == Said(say=OWNERS, level=Sureness.WEAK)


async def test_a_stranger_s_join_lowers_no_strength_of_the_cut() -> None:
    """ADR-0407 §5:2: anyone's voice alone adds a stranger and lowers no level the owner is
    named at, so the cut stays at the owner's strength."""
    state = _work(OWNER)
    state.take_inputs((_joined(STRANGER, Sureness.NONE),), merged=())
    await _run(state, _version(1), (FORWARD,))
    assert state.cut_said == Said(say=BOTH, level=Sureness.NORMAL)


async def test_a_relay_mark_is_not_taken_into_the_cut_s_say_or_level() -> None:
    """A relay mark changes no say or level recorded on an input (ADR-0391 §8:2): the
    work's own say takes it, the cut's does not; it adds anyone's voice and lowers no level
    (ADR-0407 §4:3, §5:2)."""
    state = _work(OWNER)
    state.take_inputs((_joined(OWNERS, Sureness.NORMAL, relayed=True),), merged=())
    await _run(state, _version(1), ())

    assert state.cut_said == Said(say=OWNERS, level=Sureness.NORMAL)
    assert (state.say, state.level) == (BOTH, Sureness.NORMAL)


async def test_a_later_run_s_event_counts_what_each_limb_would_have_kept() -> None:
    """ADR-0409 §7:1: ``level_kept`` beside ``say_kept``, and ``kept`` counting either."""
    state = _work(OWNER)
    await _run(state, _version(1), (OWNERS_INPUT,))

    (event,) = await _run(state, _version(2), (OWNERS_INPUT, SAY_ALONE, LEVEL_ALONE, FORWARD))

    assert event == {
        "event": GROUNDS_RUN_COUNTED,
        "log_level": "info",
        "stage": "understanding",
        "say": "owner",
        "cut_level": "normal",
        "blocks": 4,
        "say_kept": _kinds(memory=1, message=1),
        "level_kept": _kinds(memory=1),
        "kept": _kinds(memory=2, message=1),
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
        ("planning", _kinds(memory=2)),
        ("digesting", _kinds(memory=1, message=1)),
    ]


async def test_no_cut_no_grounds_event() -> None:
    """Before the cut is taken, nothing is counted against its say or level."""
    state = _work(OWNER)
    with capture_logs() as logs:
        counted_round(state, (LEVEL_ALONE,), briefing=True, counting=True)
        counted_digest(state, (FORWARD,), counting=True)
    assert state.cut_said is None
    assert not [one for one in logs if one["event"] in {GROUNDS_CUT_COUNTED, GROUNDS_RUN_COUNTED}]


# --- nothing decides (§6:2) ------------------------------------------------------------------


@pytest.mark.parametrize("mode", [CutMode.COUNT, CutMode.DECIDE])
@pytest.mark.parametrize("block", [SAY_ALONE, LEVEL_ALONE], ids=["say-alone", "level-alone"])
async def test_a_block_below_on_one_limb_alone_makes_no_re_run_and_is_kept(
    mode: CutMode, block: Block
) -> None:
    """§6:2, ADR-0409 §7:2: ``rerun_owed`` answers on neither limb and no keeping leaves the
    block out, whatever the cut mode is, while the check counts; the ground still counts
    it."""
    state = _work(OWNER)

    (event,) = await _run(state, _version(1), (OWNERS_INPUT, block), counting=mode is CutMode.COUNT)

    assert event["rerun_beyond_audience"] is True
    assert state.rerun_owed is False
    held = keeping(state, mode, say_check=SayCheckMode.COUNT)
    if mode is CutMode.COUNT:
        assert held is None
    else:
        assert held is not None
        assert held.keeps(block)


async def test_the_taken_cut_with_its_say_and_level_is_taken_once() -> None:
    state = _work(OWNER)
    await _run(state, _version(1), ())
    taken = state.taken_cut
    state.take_cut(
        TakenCut(
            people=OWNER,
            links=0,
            unread=0,
            first_pass=(),
            linked=(Said(say=OWNERS, level=Sureness.WEAK),),
        )
    )
    assert state.taken_cut is taken
    assert state.cut_said == Said(say=OWNERS, level=Sureness.NORMAL)


# --- the events (§6:5) ------------------------------------------------------------------------


async def test_the_events_carry_no_text_and_no_identifier() -> None:
    """§6:5: codes, levels and counts alone, each kept whole through the log's redaction."""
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
    codes = {"owner", "stranger", "both", "none", "weak", "normal", "understanding", "work"}
    pairs = {"say_below", "level_below", "say_kept", "level_kept", "kept"}
    for one in events:
        assert {"cut_level"} <= set(one)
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
