"""A work sheds only what would lower it, and a work that is no person's is checked as anyone.

ADR-0406, on the real cut and the real check, over the activation's state as the engine
builds it and the canonical fakes:

- **§2:1 to §2:3, the voices' ground** (:func:`~ai_assistant.orchestration.cut.
  holds_anyones_voice`, read by :meth:`~ai_assistant.orchestration.cut.TakenCut.below_on`
  and :class:`~ai_assistant.orchestration.cut.Keeping`): where the cut's voices hold
  anyone's voice, nothing is below the cut on either limb, nothing re-runs on that ground,
  and a join that brings anyone's voice in leaves nothing below it; where they hold none,
  both limbs stand as built. A relay mark is no part of the cut's voices, as built.
- **§2:4, what a work is shown without asking** (:meth:`~ai_assistant.orchestration.cut.
  ChosenBy.puts_in_front`): where the own inputs' voices hold anyone's voice, no item is
  left out on the voices' ground; the starting privacy still decides (ADR-0412 §3:5).
- **§4 and §5:1, the check**: ``runs_for`` and ``worked_out`` left with lane Q2c
  (ADR-0418 §10:3, ADR-0441 §8:1), and their tests here with them; ADR-0418 §6's check is
  held by ``test_authority_check`` and the outcome table of ``test_q2c_outcomes``.

The guard (the owner's own chats change only where a row of §7 says so) is pinned here at
the cut and the check, and through the engine and the production root beside it
(``test_engine_shed_only_what_lowers``, ``test_composition_authority_switch``).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import pytest
from sight_support import OWNERS_DEFAULT_CHAT
from story_support import AT, activation, memory_of
from test_cut_grounds import (
    BOTH,
    FORWARD,
    LEVEL_ALONE,
    OWNERS,
    OWNERS_INPUT,
    OWNERS_MESSAGE,
    REPLY_AFTER_SEARCH,
    SAY_ALONE,
    STRANGER,
    WORK_ID,
    _joined,
    _said,
    _stories,
    _version,
)
from test_rerun_grounds_decide import _first_pass, _keeping
from test_rerun_grounds_decide import _work as _owners_work
from test_shown_by_own_inputs import _fact, _World
from understanding_support import OWNERS_SIGHT

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNKNOWN,
    ChannelIdentity,
    ChannelInput,
    ClaimedAuthor,
    InputSender,
    NewConversation,
    PeopleSet,
    Placement,
    ProfileField,
    RecordedInputMessage,
    Say,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
    said_score,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    ChosenBy,
    CutMode,
    RerunGround,
    counted_run,
    handed_understanding,
    holds_anyones_voice,
    shown_chosen_by,
)
from ai_assistant.orchestration.phase_path import place_named
from ai_assistant.orchestration.said import NOTHING, Said
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing.parties import OWNER_READ, OWNER_SENDER, OWNERS_FACTS
from ai_assistant.testing.scores import rescored

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
UNIDENTIFIED: Final = ReadSender(InputSender(speaker=UNKNOWN))
LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:424242")

#: What the owner said in a chat they set to anyone: anyone may see it, and it names the
#: owner at normal (ADR-0406 §7's first three rows).
OWNERS_WORDS_THERE: Final = Block(
    kind=BlockKind.MESSAGE, people=ANYONE, said=Said(say=OWNERS, level=Sureness.NORMAL)
)
#: Another person's words: below a cut that does not name them, on the people limb.
SOMEONE_ELSES: Final = Block(
    kind=BlockKind.MEMORY,
    people=ANYONE,
    said=Said(say=Say(people=("person:sam",)), level=Sureness.NORMAL),
)
#: Every block a cut holding no anyone's voice sheds, one per limb and kind of lowering.
LOWERING: Final = (SAY_ALONE, LEVEL_ALONE, REPLY_AFTER_SEARCH, FORWARD, SOMEONE_ELSES)


def _strangers_work(*, decides: bool = True) -> ActivationState:
    """A sender the hub cannot identify, in the owner's chat set to anyone (#3911)."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello?")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(UNIDENTIFIED,),
        labels=(ANYONE,),
        check_decides=decides,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )


def _forward() -> ActivationState:
    """A forward of the owner's in their own chat: the owner at normal and anyone's voice."""
    forwarded = RecordedInputMessage(
        text="bring the tent",
        sent_at=AT,
        position=1,
        forwarded_from=ClaimedAuthor(name="Sam", account_id=7),
        sender=OWNER_SENDER,
        # ADR-0418 §5:6: the forwarder's link's sureness is read from the score it arrives with.
        score=said_score(OWNERS, Sureness.NORMAL),
    )
    own = RecordedInputMessage(
        text="see this",
        sent_at=AT,
        position=2,
        sender=OWNER_SENDER,
        score=said_score(OWNERS, Sureness.NORMAL),
    )
    return admit_channel(
        ChannelInput(target=LINE, payload=TextChannelPayload(text="see this")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_READ,),
        messages=(forwarded, own),
        labels=(OWNER,),
        check_decides=True,
    )


async def _linked_pass(state: ActivationState, blocks: tuple[Block, ...], said: Said) -> None:
    """The first pass, its version linking one episode carrying ``said``, its cut taken.

    The episode's privacy is anyone, so every work's sight holds it, a stranger's among
    them from ADR-0420's PI-a (ADR-0442 §14's row A1); one narrower its sight would not
    hold, which a store built to withhold, as production's is, never gave it on ``main``
    either (ADR-0420 §6:10).
    """
    version = _version(1, activation("a-linked"))
    state.understood(version, limit=8)
    handed_understanding(state, 1, blocks)
    sight = state.sight
    assert sight is not None
    memory = await memory_of(
        rescored(_said("a-linked", said.say, said.level), placement=Placement())
    )
    await counted_run(
        state,
        version,
        blocks,
        counting=False,
        stories=_stories().bound(sight),
        memory=memory.bound(sight),
    )


# --- one test of the cut's voices (§2:1) ------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "holds"),
    [
        pytest.param(Said(say=STRANGER, level=Sureness.NONE), True, id="anyone-alone"),
        pytest.param(Said(say=BOTH, level=Sureness.WEAK), True, id="the-owner-and-anyone"),
        pytest.param(Said(say=OWNERS, level=Sureness.NORMAL), False, id="the-owner-alone"),
        pytest.param(Said(say=OWNERS, level=Sureness.WEAK), False, id="the-owner-at-weak"),
        pytest.param(Said(say=Say(people=("person:sam",)), level=LOWERS_NOTHING), False, id="sam"),
        pytest.param(NOTHING, False, id="no-voice"),
    ],
)
def test_the_cut_s_voices_hold_anyone_s_voice_where_its_say_holds_a_stranger(
    said: Said, holds: bool
) -> None:
    """§2's "Reading it": ``Say.stranger`` on the cut's say, nothing else."""
    assert holds_anyones_voice(said) is holds


# --- §7's first three rows: a stranger in a chat set to anyone (#3911) -------------------------


async def test_a_stranger_s_work_keeps_the_owner_s_words_and_re_runs_nothing() -> None:
    """§2:1, §7's second row (and, as built, #3911's re-run): the cut is anyone's voice at
    none, so what the owner said there, naming the owner, is below it on no ground: no
    re-run, and every run after the cut keeps it. Another person's words, more of anyone's
    and the owner at weak are kept too: no voice is below anyone's."""
    state = _strangers_work()

    await _first_pass(state, (OWNERS_INPUT, OWNERS_WORDS_THERE), counting=False)

    assert state.cut_said == Said(say=STRANGER, level=Sureness.NONE)
    taken = state.taken_cut
    assert taken is not None
    assert taken.grounds_decide
    assert state.rerun_grounds == ()
    assert not state.rerun_owed
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    assert held.said == state.cut_said, "the voices' ground decides for the work"
    assert held.keeps(OWNERS_WORDS_THERE)
    # Each of them as anyone may see it, so the chat's privacy keeps none back (§2:4).
    for one in LOWERING:
        assert held.keeps(replace(one, people=ANYONE))


async def test_a_stranger_s_work_continuing_the_owner_s_story_keeps_every_voice() -> None:
    """§2:1, §7's first row: the first pass links the owner's story, so the cut names the
    owner beside anyone's voice, where built it also named the owner for the check; nothing
    is below it, another person's words included, and nothing re-runs."""
    state = _strangers_work()
    weak_there = Block(kind=BlockKind.MESSAGE, people=ANYONE, said=LEVEL_ALONE.said)

    await _linked_pass(
        state,
        (OWNERS_INPUT, OWNERS_WORDS_THERE, weak_there),
        Said(say=OWNERS, level=Sureness.NORMAL),
    )

    # The stranger's sureness, none, is the cut's level: the strength limb sheds nothing
    # there already (§2's table, first row).
    assert state.cut_said == Said(say=BOTH, level=Sureness.NONE)
    assert state.rerun_grounds == ()
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    assert held.keeps(OWNERS_WORDS_THERE)
    assert held.keeps(weak_there)
    assert held.keeps(replace(SOMEONE_ELSES, people=ANYONE))


async def test_the_starting_privacy_still_bounds_what_a_stranger_s_work_is_put_in_front_of() -> (
    None
):
    """§2:4's last limb, ADR-0412 §3:2, §3:5: nothing is shed on the voices' ground, and a
    chat set to anyone still keeps the owner's own running work back from the stranger's.

    ADR-0449 §5:2, ADR-0457 §2:1: the keeping no longer keeps back the owner's profile or a
    pinned memory, kinds a bound store returns; the store bound to the work's sight holds
    them to its ``covers`` bound (ADR-0449 §4:1). On ``main`` the floor keeping's people
    limb kept them back."""
    state = _strangers_work()
    await _first_pass(state, (OWNERS_INPUT,), counting=False)
    held = _keeping(state, counting=False, decides=True)
    assert held is not None

    owners_work = Block(kind=BlockKind.WORK, people=OWNER, said=OWNERS_MESSAGE.said)
    owners_profile = Block(kind=BlockKind.PROFILE, people=OWNER, said=OWNERS_MESSAGE.said)
    owners_pin = Block(kind=BlockKind.MEMORY, people=OWNER, said=OWNERS_MESSAGE.said)
    assert not held.keeps(owners_work)
    assert held.keeps(owners_profile)
    assert held.keeps(owners_pin)
    assert held.keeps(OWNERS_WORDS_THERE)


# --- the guard: where the cut holds no anyone's voice, as built (§2:2) --------------------------


@pytest.mark.parametrize(
    ("block", "grounds"),
    [
        pytest.param(SAY_ALONE, (RerunGround.SAY,), id="the-people-limb"),
        pytest.param(LEVEL_ALONE, (RerunGround.LEVEL,), id="the-strength-limb"),
        pytest.param(REPLY_AFTER_SEARCH, (RerunGround.LEVEL,), id="a-reply-after-a-search"),
        pytest.param(FORWARD, (RerunGround.SAY,), id="anyone-s-voice"),
        pytest.param(SOMEONE_ELSES, (RerunGround.SAY,), id="another-person"),
        pytest.param(OWNERS_MESSAGE, (), id="the-owner-s-own"),
    ],
)
async def test_the_owner_s_work_holding_no_anyone_s_voice_sheds_as_built(
    block: Block, grounds: tuple[RerunGround, ...]
) -> None:
    """§2:2, the guard: the owner's own request, its cut the owner at normal alone; each
    limb stands as ADR-0409 §2 has it, one re-run where a block is below, none where it is
    not, and every run after the cut keeps it back."""
    state = _owners_work(OWNER, decides=True)

    await _first_pass(state, (OWNERS_INPUT, block), counting=False)

    assert state.cut_said == Said(say=OWNERS, level=Sureness.NORMAL)
    assert state.rerun_grounds == grounds
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    assert held.keeps(block) is not grounds


# --- §7's forward, web-search and join rows (§2:1, §2:3) ---------------------------------------


async def test_a_forward_keeps_a_block_naming_the_owner_at_weak_with_no_re_run() -> None:
    """§2:1, §7's forward row: its own input holds anyone's voice, so a block naming the
    owner at weak is kept, as was ADR-0409's re-run on the strength limb."""
    state = _forward()

    await _first_pass(state, (OWNERS_INPUT, LEVEL_ALONE), counting=False)

    assert state.cut_said == Said(say=BOTH, level=Sureness.NORMAL)
    assert state.rerun_grounds == ()
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    for one in (LEVEL_ALONE, REPLY_AFTER_SEARCH, SOMEONE_ELSES):
        assert held.keeps(one)


async def test_the_owner_continuing_a_web_search_keeps_the_owner_at_weak() -> None:
    """§2:1, §7's web-search row: the first pass links the search, whose episode holds
    anyone's voice alone at none, so the cut is the owner at normal and anyone: the owner's
    weak block is kept and nothing re-runs."""
    state = _owners_work(OWNER, decides=True)

    await _linked_pass(
        state, (OWNERS_INPUT, REPLY_AFTER_SEARCH), Said(say=STRANGER, level=Sureness.NONE)
    )

    assert state.cut_said == Said(say=BOTH, level=Sureness.NORMAL)
    assert state.rerun_grounds == ()
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    assert held.keeps(REPLY_AFTER_SEARCH)


async def test_a_join_bringing_anyone_s_voice_in_leaves_nothing_below_and_re_runs_nothing() -> None:
    """§2:3: before the join, the owner's work's cut sheds on both limbs; a join from a
    sender the hub cannot identify brings anyone's voice into the cut's voices, and for
    every run after it nothing is below the cut, and nothing re-runs."""
    state = _owners_work(OWNER, decides=True)
    await _first_pass(state, (OWNERS_INPUT, OWNERS_MESSAGE), counting=False)
    before = _keeping(state, counting=False, decides=True)
    assert before is not None
    assert [before.keeps(one) for one in LOWERING] == [False] * len(LOWERING)
    assert not state.rerun_owed

    state.take_inputs((_joined(STRANGER, Sureness.NONE),), merged=())

    said = state.cut_said
    assert said is not None
    assert holds_anyones_voice(said)
    assert not state.rerun_owed
    after = _keeping(state, counting=False, decides=True)
    assert after is not None
    assert [after.keeps(one) for one in LOWERING] == [True] * len(LOWERING)


async def test_a_join_bringing_anyone_s_voice_in_takes_an_owed_re_run_away() -> None:
    """§2:3: a block of the first pass below the cut owes a re-run; once anyone's voice
    joins before it begins, nothing is below the cut, and nothing re-runs."""
    state = _owners_work(OWNER, decides=True)
    await _first_pass(state, (OWNERS_INPUT, LEVEL_ALONE), counting=False)
    owed = state.rerun_grounds

    state.take_inputs((_joined(STRANGER, Sureness.NONE),), merged=())

    assert owed == (RerunGround.LEVEL,)
    assert not state.rerun_grounds
    assert not state.rerun_owed


async def test_a_relay_mark_is_no_part_of_the_cut_s_voices_so_the_work_sheds_as_built() -> None:
    """§2's "Reading it", ADR-0406's FLAG, as built: a relay mark adds anyone's voice to the
    work's own voices and not to its cut's, so a relayed work shown the owner at weak still
    re-runs on the strength limb (ADR-0409 §2:2)."""
    state = _owners_work(OWNER, decides=True)

    await _first_pass(state, (OWNERS_INPUT, LEVEL_ALONE), counting=False, relayed=True)

    said = state.cut_said
    assert said is not None
    assert not holds_anyones_voice(said)
    assert isinstance(state.say, Say)
    assert state.say.stranger, "the work's own voices hold anyone's"
    assert state.rerun_grounds == (RerunGround.LEVEL,)


# --- §2:4: what a work is shown without asking ----------------------------------------------


def test_an_item_shown_without_asking_is_left_out_on_no_ground_where_anyone_s_voice_is_held() -> (
    None
):
    """§2:4: an item naming the owner at weak, holding anyone's voice or naming another
    person is put in front of a work whose own voices hold anyone's; as built otherwise."""
    weak = Said(say=OWNERS, level=Sureness.WEAK)
    others = (weak, Said(say=STRANGER, level=Sureness.NONE), SOMEONE_ELSES.said)
    for voices in (Said(say=BOTH, level=Sureness.NORMAL), Said(say=STRANGER, level=Sureness.NONE)):
        chosen = ChosenBy(said=voices, decides=True)
        assert all(chosen.puts_in_front(one) for one in others)
    plain = ChosenBy(said=Said(say=OWNERS, level=Sureness.NORMAL), decides=True)
    assert [plain.puts_in_front(one) for one in others] == [False, False, False]


async def test_a_forward_is_shown_a_pin_naming_the_owner_at_weak() -> None:
    """§7's forward row, ADR-0410 §2:2 as §2:4 reads it: the forward's own voices, fixed on
    its state, hold anyone's voice, so the pinned memory at weak is shown, which a plain
    request at normal is not shown."""
    state = _forward()
    chosen = shown_chosen_by(state, CutMode.DECIDE)
    assert chosen.said == Said(say=BOTH, level=Sureness.NORMAL)
    assert chosen.decides
    world = await _World().pinned(
        _fact("m:weak", "Call me Robbie.", level=Sureness.WEAK), _fact("m:diet", "Eats no meat.")
    )

    block = await world.block(chosen)
    plain = await world.block(ChosenBy(said=Said(say=OWNERS, level=Sureness.NORMAL), decides=True))

    assert [one.memory.id for one in block.kept] == ["m:weak", "m:diet"]
    assert [one.memory.id for one in plain.kept] == ["m:diet"]


async def test_a_stranger_s_voices_leave_out_no_name_and_the_keeping_keeps_its_profile() -> None:
    """§2:4, as ADR-0410 §5's unknown-sender row now reads: the stranger's own voices leave
    the owner's name out on no ground.

    ADR-0449 §5:2, ADR-0457 §2:1: the keeping no longer keeps back the profile the name is
    read from, a kind a bound store returns; the person-model store bound to the work's
    sight holds it to its ``covers`` bound (ADR-0449 §4:1). On ``main`` the floor keeping's
    people limb kept it back."""
    world = await _World().field(ProfileField.NAME, "Robin", level=Sureness.NORMAL)
    state = _strangers_work()
    chosen = shown_chosen_by(state, CutMode.DECIDE)
    assert chosen.said == Said(say=STRANGER, level=Sureness.NONE)

    named = await place_named(
        world.blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="test", chosen_by=chosen
    )

    assert named is not None
    name, profile = named
    assert name == "Robin"
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    assert held.keeps_source(BlockKind.PROFILE, profile)
